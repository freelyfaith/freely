package decisions

// Ledger-free replay of a frozen bundle. The reference replays untrusted JSON in
// a dynamic language, so this file reads the bundle generically and fails where
// the reference's indexing, comparison and iteration would, giving the same
// refusal code per region. Two refusals are Go's own and cannot affect a bundle
// either implementation produces: unsupported_fixture_encoding (floats, lone
// surrogates, non-UTF-8 encodings) and unreferenced_frozen_dependency (records
// nothing in the manifest refers to).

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

// ReplayFrozen verifies a frozen manifest and its dependencies without a live
// ledger and returns the reconstructed fixture bytes. expectedManifest must be
// held outside the bundle. It is historical integrity, not renewed authority.
func ReplayFrozen(payload []byte, expectedManifest string) (out []byte, err error) {
	if err := unsupportedEncoding(payload); err != nil {
		return nil, err
	}
	b, err := decodeJSON(payload)
	if err != nil {
		if err.Error() == "unsupported_fixture_encoding" {
			return nil, err
		}
		return nil, refuse("invalid_or_missing_frozen_dependency")
	}
	var m, snap any
	err = guard("invalid_or_missing_frozen_dependency", func() {
		m = get(b, "manifest")
		if digestOf(m) != expectedManifest || !equal(digestOf(get(b, "snapshot")), get(m, "snapshot")) {
			deny("invalid_historical_manifest")
		}
		snap = get(b, "snapshot")
	})
	if err != nil {
		return nil, err
	}
	// The commitment itself is read outside the evidence check, as the reference does.
	err = guard("invalid_or_missing_frozen_dependency", func() {
		if !holds(b, "independence") || !equal(digestOf(get(b, "independence")), get(m, "independence")) {
			deny("invalid_historical_independence")
		}
	})
	if err != nil {
		return nil, err
	}
	err = guard("invalid_historical_independence", func() {
		if err := checkIndependence(get(b, "independence"), get(m, "snapshot"), get(b, "artifacts"), get(m, "reviews"),
			"non_independent_historical_review", "non_independent_historical_decision"); err != nil {
			deny(err.Error())
		}
	})
	if err != nil {
		return nil, err
	}
	err = guard("invalid_or_missing_frozen_dependency", func() { out = reconstruct(b, m, snap) })
	if err != nil {
		return nil, err
	}
	if err := guard("invalid_or_missing_frozen_dependency", func() { onlyReferenced(b, m, snap) }); err != nil {
		return nil, err
	}
	return out, nil
}

func reconstruct(b, m, snap any) []byte {
	if !equal(digestOf(get(b, "source_universes")), get(snap, "source_digest")) {
		deny("invalid_historical_source")
	}
	if !holds(get(b, "profiles"), get(m, "profile")) || !holds(get(b, "source_universes"), get(m, "source")) {
		deny("invalid_historical_scope")
	}
	active := pairs(get(snap, "active"))
	for _, pair := range active {
		r, sid := pair[0], pair[1]
		p, s := get(get(b, "proposals"), r), get(get(b, "scopes"), sid)
		if !equal(get(p, "ref"), r) || !equal(digestOf(s), sid) || !equal(get(s, "proposal_digest"), digestOf(p)) ||
			!equal(get(s, "source_digest"), get(snap, "source_digest")) || !equal(get(s, "proposal"), r) ||
			truthy(get(s, "unresolved")) {
			deny("invalid_historical_policy")
		}
	}
	for _, id := range each(get(snap, "blockers")) {
		if !equal(digestOf(get(get(b, "findings"), id)), id) {
			deny("invalid_historical_finding")
		}
	}
	partial := get(m, "partial_scope")
	if truthy(partial) {
		part := get(b, "partial")
		if !equal(digestOf(part), partial) || !equal(get(part, "declared"), get(m, "declared")) ||
			!equal(get(part, "snapshot"), get(m, "snapshot")) {
			deny("invalid_historical_partial")
		}
	} else if get(b, "partial") != nil {
		deny("invalid_historical_partial")
	}
	rows, covered := []any{}, []any{}
	declared, digests, reviews := each(get(m, "declared")), each(get(m, "artifacts")), each(get(m, "reviews"))
	for i := 0; i < len(declared) || i < len(digests) || i < len(reviews); i++ {
		require(i < len(declared) && i < len(digests) && i < len(reviews))
		a, aid, rid := declared[i], digests[i], reviews[i]
		artifact, review := get(get(b, "artifacts"), a), get(get(b, "reviews"), rid)
		if !equal(digestOf(artifact), aid) || !equal(get(artifact, "id"), a) || !equal(digestOf(review), rid) ||
			!equal(get(review, "artifact"), a) || !equal(get(review, "disposition"), approved) ||
			!equal([]any{get(artifact, "profile"), get(artifact, "source")}, []any{get(m, "profile"), get(m, "source")}) {
			deny("invalid_historical_artifact")
		}
		occurrences := []any{}
		for _, o := range ordered(get(artifact, "occurrences")) {
			if member(hashed(o), covered) || !holds(get(get(b, "source_universes"), get(m, "source")), o) {
				deny("invalid_historical_coverage")
			}
			covered = append(covered, o)
			rules, refs := []any{}, []any{}
			for _, fid := range each(get(snap, "blockers")) {
				f := get(get(b, "findings"), fid)
				if equal([]any{get(f, "profile"), get(f, "source")}, []any{get(m, "profile"), get(m, "source")}) &&
					holds(get(f, "occurrences"), o) {
					deny("invalid_historical_blocker")
				}
			}
			for _, pair := range active {
				p, s := get(get(b, "proposals"), pair[0]), get(get(b, "scopes"), pair[1])
				if !equal([]any{get(p, "profile"), get(p, "source")}, []any{get(m, "profile"), get(m, "source")}) ||
					!holds(get(s, "included"), o) {
					continue
				}
				rule := hashed(get(p, "rule"))
				if member(rule, rules) {
					deny("invalid_historical_conflict")
				}
				rules = append(rules, rule)
				refs = append(refs, []any{pair[0], digestOf(p), pair[1]})
			}
			byRule := []any{}
			for _, rule := range ordered(rules) {
				byRule = append(byRule, refs[slices.IndexFunc(rules, func(x any) bool { return equal(x, rule) })])
			}
			occurrences = append(occurrences, []any{o, byRule})
		}
		binding := digestOf(map[string]any{"artifact": aid, "source_digest": get(snap, "source_digest"),
			"occurrences": occurrences})
		if !equal(get(review, "binding"), binding) {
			deny("invalid_historical_binding")
		}
		rows = append(rows, map[string]any{"artifact": a, "fixture_content": get(review, "content"), "review": rid})
	}
	omitted := []any{}
	for _, o := range each(get(get(b, "source_universes"), get(m, "source"))) {
		if !member(hashed(o), covered) {
			omitted = append(omitted, o)
		}
	}
	if !truthy(partial) && len(omitted) > 0 {
		deny("invalid_historical_coverage")
	}
	if truthy(partial) {
		allowed := []any{}
		for _, o := range each(get(get(b, "partial"), "omitted_occurrences")) {
			allowed = append(allowed, hashed(o))
		}
		if !subset(omitted, allowed) || !subset(allowed, omitted) {
			deny("invalid_historical_coverage")
		}
	}
	return canonical(map[string]any{"kind": "synthetic_rehearsal_only", "manifest": m, "artifacts": rows})
}

// onlyReferenced refuses records that no digest in the manifest reaches. It runs
// after every reference check, so it can only refuse what the reference accepts.
func onlyReferenced(b, m, snap any) {
	// The reference never reads a map nothing points into, so an absent or
	// wrongly shaped one is this check's to refuse too.
	exactly := func(record any, wanted []any) {
		entries, ok := record.(map[string]any)
		if !ok {
			deny("unreferenced_frozen_dependency")
		}
		for key := range entries {
			if !member(key, wanted) {
				deny("unreferenced_frozen_dependency")
			}
		}
	}
	sections := []any{"manifest", "source_universes", "profiles", "snapshot", "proposals", "scopes", "findings",
		"artifacts", "reviews", "partial", "independence"}
	exactly(b, sections)
	top := func(name string) any {
		x, _ := b.(map[string]any)
		return x[name]
	}
	refs, scopes := []any{}, []any{}
	for _, pair := range pairs(get(snap, "active")) {
		refs, scopes = append(refs, pair[0]), append(scopes, pair[1])
	}
	exactly(top("proposals"), refs)
	exactly(top("scopes"), scopes)
	exactly(top("findings"), each(get(snap, "blockers")))
	exactly(top("artifacts"), each(get(m, "declared")))
	exactly(top("reviews"), each(get(m, "reviews")))
}

// checkIndependence refuses unless every counted judgment under a release was
// independent: each counted review and the predecessors it relies on, then the
// adopting steward and counted source judgments of every governing decision. It
// is shared by compilation and frozen replay.
func checkIndependence(proof, head, artifacts, reviewIDs any, reviewCode, decisionCode string) error {
	return guard("invalid_historical_independence", func() {
		log := []any{}
		for _, entry := range each(get(proof, "log")) {
			log = append(log, each(entry))
		}
		proposals := get(proof, "proposals")
		chain, heads := map[string]any{}, []string{}
		for head != nil {
			snap := get(get(proof, "ancestry"), head)
			require(equal(digestOf(snap), head))
			h := text(head)
			chain[h], heads = snap, append(heads, h)
			head = get(snap, "predecessor")
		}
		at := func(h any) any {
			snap, ok := chain[text(h)]
			require(ok)
			return snap
		}
		disposition := func(h string, i int) any { return get(get(chain[h], "disposition"), json.Number(strconv.Itoa(i))) }
		adopting := map[string]string{} // proposal -> the snapshot that made it effective
		for _, h := range heads {
			d := get(chain[h], "disposition")
			if first := each(d); len(first) == 0 || !equal(first[0], "adopt") {
				continue
			}
			record := get(get(proof, "adoptions"), h)
			require(equal(digestOf(get(record, "plan")), disposition(h, 1)) &&
				equal(digestOf(get(record, "materiality")), disposition(h, 2)) &&
				equal(get(get(record, "materiality"), "plan"), disposition(h, 1)))
			adopting[text(hashed(get(get(record, "plan"), "proposal")))] = h
		}
		adoptedAt := func(ref any) string {
			h, ok := adopting[text(hashed(ref))]
			require(ok)
			return h
		}
		governing := func(snap, artifact any) []([2]any) {
			found := [][2]any{}
			for _, pair := range each(get(snap, "active")) {
				x := each(pair)
				require(len(x) == 2)
				scope, p := get(get(proof, "scopes"), x[1]), get(proposals, x[0])
				require(equal(digestOf(scope), x[1]) && equal(digestOf(p), get(scope, "proposal_digest")))
				if equal([]any{get(p, "profile"), get(p, "source")}, []any{get(artifact, "profile"), get(artifact, "source")}) &&
					intersects(get(artifact, "occurrences"), get(scope, "included")) {
					found = append(found, [2]any{hashed(x[0]), x[1]})
				}
			}
			return found
		}
		// seen is the participation log and the proposals known at one position.
		seen := func(cut any) ([]any, []Participation, map[string]any) {
			n := integer(cut)
			require(n >= 0 && n <= len(log))
			prefix, entries, known := log[:n], []Participation{}, map[string]any{}
			for _, raw := range prefix {
				x := raw.([]any)
				require(len(x) == 4)
				entries = append(entries, Participation{text(x[0]), text(x[1]), text(x[2]), text(x[3])})
				if equal(x[2], authored) {
					known[text(hashed(x[0]))] = get(proposals, x[0])
				}
			}
			return prefix, entries, known
		}
		family := func(known map[string]any, entries []Participation, ref any) map[string]bool {
			r := text(hashed(ref))
			return familyOf(lineageRecords(known, entries, r), entries, r)
		}
		// The shared rule, preceded by the reference's lookup of every one of the
		// actor's entries in the subject set.
		barred := func(raw []any, entries []Participation, actor any, requirement string, subjects map[string]bool) bool {
			for _, entry := range raw {
				if x := entry.([]any); equal(x[1], actor) {
					hashed(x[0])
				}
			}
			return disqualified(entries, text(actor), requirement, subjects)
		}
		logged := func(entries []any, ref, actor any, kind string) bool {
			return member([]any{ref, actor, kind, ""}, entries)
		}
		for _, ref := range each(reviewIDs) {
			for ref != nil {
				review := get(get(proof, "reviews"), ref)
				require(equal(digestOf(review), ref) && equal(get(review, "disposition"), approved))
				artifact := get(artifacts, get(review, "artifact"))
				prefix, entries, known := seen(get(get(proof, "cuts"), ref))
				h := get(review, "snapshot")
				for _, current := range governing(at(h), artifact) {
					require(logged(prefix, current[0], disposition(adoptedAt(current[0]), 3), adopted))
				}
				past := []any{}
				for h != nil {
					for _, g := range governing(at(h), artifact) {
						past = append(past, g[0])
					}
					h = get(at(h), "predecessor")
				}
				subjects := map[string]bool{}
				for _, governed := range past {
					for member := range family(known, entries, governed) {
						subjects[member] = true
					}
				}
				if barred(prefix, entries, get(review, "reviewer"), "rendering_approval", subjects) {
					deny(reviewCode)
				}
				if integer(get(review, "tier")) >= Full {
					break
				}
				ref = get(review, "prior")
			}
		}

		require(len(heads) > 0)
		release := chain[heads[0]]
		decisions := map[string][2]any{}
		all := []any{}
		switch x := artifacts.(type) {
		case map[string]any:
			for _, k := range keys(x) {
				all = append(all, x[k])
			}
		default:
			require(false)
		}
		for _, artifact := range all {
			for _, g := range governing(release, artifact) {
				decisions[text(g[0])] = g
			}
		}
		for _, key := range keys(decisions) {
			ref, sid := decisions[key][0], decisions[key][1]
			h := adoptedAt(ref)
			record := get(get(proof, "adoptions"), h)
			require(equal(get(get(record, "plan"), "scope"), sid))
			steward, materiality := disposition(h, 3), disposition(h, 2)
			judgments := []struct {
				record, reviewer any
				kind             string
			}{
				{sid, get(get(get(proof, "scopes"), sid), "reviewer"), scoped},
				{materiality, get(get(record, "materiality"), "reviewer"), assessed},
			}
			cut := get(record, "cut")
			prefix, entries, known := seen(cut)
			require(logged(prefix, ref, get(get(proposals, ref), "author"), authored) &&
				logged(log[integer(cut):], ref, steward, adopted))
			subjects := family(known, entries, ref)
			if barred(prefix, entries, steward, "adoption", subjects) {
				deny(decisionCode)
			}
			for _, j := range judgments {
				require(logged(prefix, ref, j.reviewer, j.kind) || logged(prefix, ref, j.reviewer, adjudicated))
				adjudications := get(record, "adjudications")
				if holds(adjudications, j.record) {
					chosen := each(get(adjudications, j.record))
					require(len(chosen) == 2)
					adjudicator := chosen[0]
					before, earlier, then := seen(chosen[1])
					require(logged(log[:min(integer(chosen[1])+1, len(log))], ref, adjudicator, adjudicated))
					if barred(before, earlier, adjudicator, "adjudication", family(then, earlier, ref)) {
						deny(decisionCode)
					}
				} else if barred(prefix, entries, j.reviewer, "source_confirmation", subjects) {
					deny(decisionCode)
				}
			}
		}
	})
}

// lineageRecords reads the fields lineage depends on, failing only where the
// reference would read them: rule keys once there is another proposal to
// compare, and supersedes along ref's chain and those of separated proposals.
func lineageRecords(known map[string]any, log []Participation, ref string) map[string]Proposal {
	_, found := known[ref]
	require(found)
	out := map[string]Proposal{}
	for name, v := range known {
		p := Proposal{}
		if len(known) > 1 {
			p = Proposal{Profile: text(get(v, "profile")), Source: text(get(v, "source")), Rule: text(get(v, "rule"))}
		}
		if x, ok := v.(map[string]any); ok && truthy(x["supersedes"]) {
			parent := text(x["supersedes"])
			p.Supersedes = &parent
		}
		out[name] = p
	}
	chain := func(from string) {
		for _, name := range append([]string{from}, ancestorsOf(out, from)...) {
			hashed(get(known[name], "supersedes"))
		}
	}
	chain(ref)
	for _, entry := range log {
		if entry.Kind != distinguished {
			continue
		}
		for _, pair := range [2][2]string{{entry.Proposal, entry.Other}, {entry.Other, entry.Proposal}} {
			if _, known := out[pair[1]]; known && pair[0] == ref && !slices.Contains(ancestorsOf(out, ref), pair[1]) {
				chain(pair[1])
			}
		}
	}
	return out
}

// --- reference value semantics -------------------------------------------------

type denial struct{ code string } // an explicit refusal
type fault struct{}               // the reference would raise here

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

func hashed(v any) any {
	switch v.(type) {
	case []any, map[string]any:
		require(false)
	}
	return v
}

// text is a value as a comparable string; non-strings cannot collide with one.
func text(v any) string {
	if s, ok := v.(string); ok {
		return s
	}
	return "\x00" + string(canonical(v))
}

func integer(v any) int {
	switch x := v.(type) {
	case bool:
		if x {
			return 1
		}
		return 0
	case json.Number:
		n, err := strconv.Atoi(string(x))
		if err == nil {
			return n
		}
		// Out of range keeps its sign, which is all the comparisons need.
		if strings.HasPrefix(string(x), "-") {
			return -1 << 62
		}
		return 1 << 62
	}
	require(false)
	return 0
}

func numeral(v any) (string, bool) {
	switch x := v.(type) {
	case bool:
		if x {
			return "1", true
		}
		return "0", true
	case json.Number:
		return string(x), true
	}
	return "", false
}

func equal(a, b any) bool {
	if n, ok := numeral(a); ok {
		m, ok := numeral(b)
		return ok && n == m
	}
	switch x := a.(type) {
	case nil:
		return b == nil
	case string:
		y, ok := b.(string)
		return ok && x == y
	case []any:
		y, ok := b.([]any)
		return ok && slices.EqualFunc(x, y, equal)
	case map[string]any:
		y, ok := b.(map[string]any)
		if !ok || len(x) != len(y) {
			return false
		}
		for k, v := range x {
			if w, found := y[k]; !found || !equal(v, w) {
				return false
			}
		}
		return true
	}
	return false
}

func truthy(v any) bool {
	switch x := v.(type) {
	case nil:
		return false
	case bool:
		return x
	case json.Number:
		return x != "0"
	case string:
		return x != ""
	case []any:
		return len(x) > 0
	case map[string]any:
		return len(x) > 0
	}
	return true
}

func get(v, key any) any {
	if x, ok := v.(map[string]any); ok {
		k, ok := key.(string)
		require(ok)
		w, found := x[k]
		require(found)
		return w
	}
	switch v.(type) {
	case []any, string:
		items := each(v)
		_, numeric := numeral(key)
		require(numeric)
		i := integer(key)
		if i < 0 {
			i += len(items)
		}
		require(i >= 0 && i < len(items))
		return items[i]
	}
	require(false)
	return nil
}

// each is what iterating a value yields.
func each(v any) []any {
	switch x := v.(type) {
	case []any:
		return x
	case string:
		out := []any{}
		for _, r := range x {
			out = append(out, string(r))
		}
		return out
	case map[string]any:
		out := []any{}
		for _, k := range keys(x) {
			out = append(out, k)
		}
		return out
	}
	require(false)
	return nil
}

func member(v any, items []any) bool {
	return slices.ContainsFunc(items, func(w any) bool { return equal(v, w) })
}

func holds(container, v any) bool {
	switch x := container.(type) {
	case []any:
		return member(v, x)
	case map[string]any:
		k, ok := hashed(v).(string)
		_, found := x[k]
		return ok && found
	case string:
		s, ok := v.(string)
		require(ok)
		return strings.Contains(x, s)
	}
	require(false)
	return false
}

func subset(a, b []any) bool {
	return !slices.ContainsFunc(a, func(v any) bool { return !member(v, b) })
}

func intersects(a, b any) bool {
	items := each(a)
	for _, v := range items {
		hashed(v)
	}
	found := false
	for _, v := range each(b) {
		found = member(hashed(v), items) || found
	}
	return found
}

func pairs(v any) [][2]any {
	out := [][2]any{}
	for _, raw := range each(v) {
		x := each(raw)
		require(len(x) == 2)
		key := hashed(x[0])
		if i := slices.IndexFunc(out, func(p [2]any) bool { return equal(p[0], key) }); i >= 0 {
			out[i][1] = x[1]
		} else {
			out = append(out, [2]any{key, x[1]})
		}
	}
	return out
}

// ordered sorts strings or integers; mixed kinds cannot be ordered.
func ordered(v any) []any {
	out := slices.Clone(each(v))
	if len(out) < 2 {
		return out
	}
	_, strs := out[0].(string)
	for _, x := range out {
		if _, ok := x.(string); ok != strs {
			require(false)
		}
		if !strs {
			integer(x)
		}
	}
	slices.SortStableFunc(out, func(a, b any) int {
		if strs {
			return strings.Compare(a.(string), b.(string))
		}
		return integer(a) - integer(b)
	})
	return out
}

// --- canonical bytes -------------------------------------------------------------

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

// decodeJSON reads exactly one document. Integers keep their text; a float is
// refused because the restricted encoding cannot reproduce it.
func decodeJSON(raw []byte) (any, error) {
	if !utf8.Valid(raw) {
		return nil, refuse("invalid_json")
	}
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	var v any
	if err := d.Decode(&v); err != nil {
		return nil, err
	}
	if _, err := d.Token(); err != io.EOF {
		return nil, refuse("trailing_json")
	}
	return integers(v)
}

func integers(v any) (any, error) {
	var err error
	switch x := v.(type) {
	case json.Number:
		if strings.ContainsAny(string(x), ".eE") {
			return nil, refuse("unsupported_fixture_encoding")
		}
		if x == "-0" {
			return json.Number("0"), nil
		}
	case []any:
		for i := range x {
			if x[i], err = integers(x[i]); err != nil {
				return nil, err
			}
		}
	case map[string]any:
		for k := range x {
			if x[k], err = integers(x[k]); err != nil {
				return nil, err
			}
		}
	}
	return v, nil
}

// unsupportedEncoding refuses a byte-order mark, UTF-16/32 and unpaired
// surrogate escapes, which the reference reads differently or cannot re-encode.
func unsupportedEncoding(raw []byte) error {
	unsupported := refuse("unsupported_fixture_encoding")
	for _, mark := range [][]byte{{0xef, 0xbb, 0xbf}, {0xff, 0xfe}, {0xfe, 0xff}} {
		if bytes.HasPrefix(raw, mark) {
			return unsupported
		}
	}
	if len(raw) > 1 && (raw[0] == 0 || raw[1] == 0) {
		return unsupported
	}
	escape := func(i int) (uint64, bool) {
		if i+6 > len(raw) || raw[i] != '\\' || raw[i+1] != 'u' {
			return 0, false
		}
		n, err := strconv.ParseUint(string(raw[i+2:i+6]), 16, 16)
		return n, err == nil
	}
	for i := 0; i < len(raw); i++ {
		if raw[i] != '\\' {
			continue
		}
		n, ok := escape(i)
		switch {
		case ok && n >= 0xd800 && n < 0xdc00:
			if low, ok := escape(i + 6); !ok || low < 0xdc00 || low > 0xdfff {
				return unsupported
			}
			i += 11
		case ok && n >= 0xdc00 && n <= 0xdfff:
			return unsupported
		default:
			i++ // skip the escaped character
		}
	}
	return nil
}
