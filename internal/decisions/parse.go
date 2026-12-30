package decisions

// Strict reading of a frozen bundle (RFD 0002 §8.1). A bundle is read only if it
// is exactly its canonical encoding, its records have exactly their fields and
// its values exactly their types. Nothing after this point converts between
// types, so what is compared is what was written.

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"io"
	"slices"
	"strconv"
	"strings"
	"unicode/utf8"
)

// MaxBundleBytes bounds a frozen bundle.
const MaxBundleBytes = 8 << 20

const (
	maxDepth   = 32
	maxInteger = 1 << 53
)

// parseBundle returns the generic value of a canonical bundle. A repeated key,
// extra spacing or another spelling of the same value would let two byte
// strings, one of them hiding a record, share a manifest ID.
func parseBundle(payload []byte) (any, error) {
	invalid := refuse("invalid_or_missing_frozen_dependency")
	if len(payload) > MaxBundleBytes {
		return nil, refuse("release_bundle_too_large")
	}
	if !utf8.Valid(payload) || tooDeep(payload) {
		return nil, invalid
	}
	v, err := decodeJSON(payload)
	if err != nil {
		if code := err.Error(); code == "unsupported_fixture_encoding" || code == "non_canonical_release_encoding" {
			return nil, err
		}
		return nil, invalid
	}
	if !bytes.Equal(canonical(v), payload) {
		return nil, refuse("non_canonical_release_encoding")
	}
	return v, nil
}

func tooDeep(raw []byte) bool {
	depth, quoted, escaped := 0, false, false
	for _, c := range raw {
		switch {
		case escaped:
			escaped = false
		case quoted:
			escaped, quoted = c == '\\', c != '"'
		case c == '"':
			quoted = true
		case c == '[' || c == '{':
			if depth++; depth > maxDepth {
				return true
			}
		case c == ']' || c == '}':
			depth--
		}
	}
	return false
}

// decodeJSON reads exactly one document whose numbers are bounded integers. The
// whole text must be JSON before any number is judged, and a number out of range
// is reported before one merely spelled another way.
func decodeJSON(raw []byte) (any, error) {
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	var v any
	if err := d.Decode(&v); err != nil {
		return nil, err
	}
	if _, err := d.Token(); err != io.EOF {
		return nil, refuse("trailing_json")
	}
	return v, numbers(raw)
}

// numbers judges every number in the text, including one a repeated key discards.
func numbers(raw []byte) error {
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	spelledOtherwise := false
	for {
		token, err := d.Token()
		if err == io.EOF {
			break
		}
		if err != nil {
			return err
		}
		if x, ok := token.(json.Number); ok {
			if n, err := strconv.ParseInt(string(x), 10, 64); err != nil || n > maxInteger || n < -maxInteger {
				return refuse("unsupported_fixture_encoding")
			}
			spelledOtherwise = spelledOtherwise || x == "-0"
		}
	}
	if spelledOtherwise {
		return refuse("non_canonical_release_encoding")
	}
	return nil
}

// --- shapes -------------------------------------------------------------------

type kind int

const (
	isString kind = iota
	isInteger
	isBoolean
	isAnything
)

type (
	optional struct{ of any }
	listOf   struct{ of any }
	mapOf    struct{ of any }
	tuple    []any
	record   map[string]any
)

// named gives each space-separated field the same shape, then adds the others.
func named(names string, shape any, others ...record) record {
	out := record{}
	for _, name := range strings.Fields(names) {
		out[name] = shape
	}
	for _, other := range others {
		for name, s := range other {
			out[name] = s
		}
	}
	return out
}

var (
	stringList = listOf{isString}
	maybe      = optional{isString}

	proposalShape = named("ref profile source rule value rationale author", isString,
		named("supersedes relation relation_target", maybe), record{"material": isBoolean})
	scopeShape = named("proposal profile source reviewer proposal_digest source_digest", isString,
		named("included excluded unresolved", stringList), record{"replaces": maybe})
	snapshotShape = record{"active": listOf{tuple{isString, isString}}, "source_digest": isString,
		"blockers": stringList, "predecessor": maybe, "disposition": stringList}
	findingShape = named("target proposal_digest profile source reviewer reason", isString,
		record{"occurrences": stringList})
	artifactShape = named("id profile source", isString, record{"occurrences": stringList})
	reviewShape   = named("artifact content binding reviewer snapshot disposition reason", isString,
		record{"tier": isInteger, "prior": maybe, "transitions": listOf{tuple{isString, maybe, maybe}}})
	partialShape = named("snapshot profile source steward reason index", isString,
		named("declared omitted omitted_occurrences", stringList))
	planShape = named("base index proposal scope proposal_digest scope_authority", isString, record{
		"successor": snapshotShape, "inherited_materiality": stringList,
		"prior_reviews": listOf{tuple{isString, maybe}},
		"delta":         listOf{tuple{isString, stringList, stringList}},
		"affected":      listOf{tuple{isString, isInteger}}, "distinctness": stringList})
	materialityShape = named("plan reviewer", isString,
		record{"tiers": listOf{tuple{isString, isInteger}}, "replaces": maybe})
	profileShape = record{"profile": isString, "sources": stringList,
		"decisions": listOf{tuple{isString, isString, isString, isString}},
		"grants":    listOf{record{"actor": isString, "role": isString, "human": isBoolean, "sources": stringList}}}
	grantShape = named("actor role", isString, named("profiles sources", stringList), record{"human": isBoolean})
	logShape   = listOf{tuple{isString, isString, isString, isString}}
)

func bundleShape(format string) record {
	manifest := named("snapshot profile source custodian", isString,
		named("declared reviews artifacts", stringList), named("partial_reason partial_scope", maybe))
	out := record{"manifest": manifest, "source_universes": mapOf{stringList}, "profiles": stringList,
		"snapshot": snapshotShape, "proposals": mapOf{proposalShape}, "scopes": mapOf{scopeShape},
		"findings": mapOf{findingShape}, "artifacts": mapOf{artifactShape}, "reviews": mapOf{reviewShape},
		"partial": optional{partialShape}, "supplementary": mapOf{isAnything}}
	if format == "1" {
		return out
	}
	manifest["independence"] = isString
	evidence := record{"log": logShape, "cuts": mapOf{isInteger}, "reviews": mapOf{reviewShape},
		"proposals": mapOf{proposalShape}}
	if format == "2a" {
		evidence["governed"] = mapOf{stringList}
	} else {
		evidence["ancestry"], evidence["scopes"] = mapOf{snapshotShape}, mapOf{scopeShape}
		evidence["adoptions"] = mapOf{record{"cut": isInteger, "adjudications": mapOf{tuple{isString, isInteger}},
			"plan": planShape, "materiality": materialityShape}}
	}
	out["independence"] = evidence
	if format == "3" {
		evidence["blocks"] = record{"cuts": mapOf{isInteger}, "findings": mapOf{findingShape}}
		evidence["authority"] = record{"log": stringList, "acts": mapOf{stringList}, "grants": mapOf{grantShape}}
		manifest["format"], manifest["profiles"] = isInteger, listOf{tuple{isString, isString}}
		out["profiles"] = mapOf{profileShape}
	}
	return out
}

// exact refuses extra names as unreferenced and absent ones as missing.
func exact[V any](got map[string]V, wanted []string) {
	for _, name := range keys(got) {
		if !slices.Contains(wanted, name) {
			deny("unreferenced_frozen_dependency")
		}
	}
	for _, name := range wanted {
		if _, ok := got[name]; !ok {
			deny("invalid_or_missing_frozen_dependency")
		}
	}
}

func checkShape(v, shape any) {
	typed := func(ok bool) {
		if !ok {
			deny("invalid_historical_schema")
		}
	}
	switch s := shape.(type) {
	case kind:
		switch s {
		case isString:
			_, ok := v.(string)
			typed(ok)
		case isBoolean:
			_, ok := v.(bool)
			typed(ok)
		case isInteger:
			x, ok := v.(json.Number)
			typed(ok && !strings.HasPrefix(string(x), "-"))
		}
	case record:
		x, ok := v.(map[string]any)
		typed(ok)
		exact(x, keys(s))
		for _, name := range keys(s) {
			checkShape(x[name], s[name])
		}
	case optional:
		if v != nil {
			checkShape(v, s.of)
		}
	case mapOf:
		x, ok := v.(map[string]any)
		typed(ok)
		for _, name := range keys(x) {
			checkShape(x[name], s.of)
		}
	case listOf:
		x, ok := v.([]any)
		typed(ok)
		for _, item := range x {
			checkShape(item, s.of)
		}
	case tuple:
		x, ok := v.([]any)
		typed(ok && len(x) == len(s))
		for i, item := range x {
			checkShape(item, s[i])
		}
	}
}

// --- refusals and canonical bytes ----------------------------------------------

type denial struct{ code string } // an explicit refusal
type fault struct{}               // a record the check needs is not there

func deny(code string) { panic(denial{code}) }

func require(condition bool) {
	if !condition {
		panic(fault{})
	}
}

// guard turns a panic into a refusal; faultCode is the region's catch-all.
func guard(faultCode string, fn func()) (err error) {
	defer func() {
		switch x := recover().(type) {
		case nil:
		case denial:
			err = refuse(x.code)
		case fault:
			err = refuse(faultCode)
		default:
			panic(x)
		}
	}()
	fn()
	return nil
}

// at returns the entry a record needs.
func at[V any](m map[string]V, key string) V {
	v, ok := m[key]
	require(ok)
	return v
}

// part walks a generic value that has already passed its shape.
func part(v any, path ...string) any {
	for _, name := range path {
		m, ok := v.(map[string]any)
		require(ok)
		v = at(m, name)
	}
	return v
}

func digestOf(v any) string {
	sum := sha256.Sum256(canonical(v))
	return hex.EncodeToString(sum[:])
}

// canonical writes decoded JSON as the reference does: sorted keys, compact,
// non-ASCII unescaped.
func canonical(v any) []byte {
	var out bytes.Buffer
	encode(&out, v)
	return out.Bytes()
}

func encode(out *bytes.Buffer, v any) {
	switch x := v.(type) {
	case nil:
		out.WriteString("null")
	case bool:
		out.WriteString(strconv.FormatBool(x))
	case json.Number:
		out.WriteString(string(x))
	case string:
		quote(out, x)
	case []any:
		out.WriteByte('[')
		for i, w := range x {
			if i > 0 {
				out.WriteByte(',')
			}
			encode(out, w)
		}
		out.WriteByte(']')
	case map[string]any:
		out.WriteByte('{')
		for i, k := range keys(x) {
			if i > 0 {
				out.WriteByte(',')
			}
			quote(out, k)
			out.WriteByte(':')
			encode(out, x[k])
		}
		out.WriteByte('}')
	}
}

func quote(out *bytes.Buffer, s string) {
	const hexDigits = "0123456789abcdef"
	out.WriteByte('"')
	for _, r := range s {
		switch r {
		case '"', '\\':
			out.WriteByte('\\')
			out.WriteRune(r)
		case '\b':
			out.WriteString(`\b`)
		case '\f':
			out.WriteString(`\f`)
		case '\n':
			out.WriteString(`\n`)
		case '\r':
			out.WriteString(`\r`)
		case '\t':
			out.WriteString(`\t`)
		default:
			if r < 0x20 {
				out.WriteString(`\u00`)
				out.WriteByte(hexDigits[r>>4])
				out.WriteByte(hexDigits[r&15])
			} else {
				out.WriteRune(r)
			}
		}
	}
	out.WriteByte('"')
}
