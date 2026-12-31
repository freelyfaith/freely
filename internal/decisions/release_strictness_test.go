package decisions

// RFD 0002 §8.1 strict reading (T41): one named test per independent-review
// finding. Each forger recommits every digest it holds, so only the rule under
// test can refuse.

import (
	"bytes"
	"fmt"
	"strings"
	"testing"
	"time"
)

const (
	schema       = "invalid_historical_schema"
	notCanonical = "non_canonical_release_encoding"
)

func each(table map[string]any, mutate func(map[string]any)) {
	for _, v := range table {
		mutate(v.(map[string]any))
	}
}

func counted(b map[string]any, i int) string {
	return obj(b, "manifest")["reviews"].([]any)[i].(string)
}

func TestNumbersAndBooleansAreNotActors(t *testing.T) { // I1
	_, _, frozen := releasedBoth(t)
	for _, c := range [][2]any{{1, true}, {1, 1}, {0, false}, {1, "\x001"}} {
		recommitted(t, fmt.Sprintf("actor %v/%v", c[0], c[1]), schema, frozen, func(b map[string]any) {
			rid := counted(b, 0)
			obj(b, "reviews", rid)["reviewer"] = c[0]
			obj(b, "independence", "reviews", rid)["reviewer"] = c[0]
			e := obj(b, "independence")
			e["log"] = append(e["log"].([]any), []any{"D@1", c[1], "scoped", ""})
		})
	}
	for _, tier := range []any{true, "3"} {
		recommitted(t, fmt.Sprintf("tier %#v", tier), schema, frozen,
			func(b map[string]any) { each(obj(b, "reviews"), func(r map[string]any) { r["tier"] = tier }) })
	}
	for _, cut := range []any{true, -1, nil, "1"} {
		recommitted(t, fmt.Sprintf("cut %#v", cut), schema, frozen, func(b map[string]any) {
			for k := range obj(b, "independence", "cuts") {
				obj(b, "independence", "cuts")[k] = cut
			}
		})
	}
	for _, field := range []string{"profile", "source", "rule"} {
		recommitted(t, field, schema, frozen,
			func(b map[string]any) { each(obj(b, "proposals"), func(p map[string]any) { p[field] = 1 }) })
	}
}

func TestADispositionIsAListOfStrings(t *testing.T) { // I2
	l := releaseWorld(t)
	manifest := must(compileBoth(l, approveAll(t, l)))
	frozen := must(l.ExportRelease(manifest))
	for _, value := range []any{map[string]any{}, map[string]any{"a": 1}, map[string]any{"adopt": 1}, "", "adopt",
		nil, 0, []any{nil}, []any{[]any{"adopt"}}} {
		recommitted(t, fmt.Sprintf("disposition %#v", value), schema, frozen, func(b map[string]any) {
			snap := obj(b, "snapshot")
			snap["disposition"] = value
			old := obj(b, "manifest")["snapshot"].(string)
			head := must(Digest(snap))
			obj(b, "manifest")["snapshot"] = head
			ancestry := obj(b, "independence", "ancestry")
			delete(ancestry, old)
			ancestry[head] = snap
		})
	}
}

func TestOnlyTheCanonicalBytesAreRead(t *testing.T) { // I3
	_, manifest, frozen := releasedBoth(t)
	content := bytes.Index(frozen, []byte(`"content":"`))
	replaced := func(old, with string) []byte { return bytes.Replace(frozen, []byte(old), []byte(with), 1) }
	join := func(parts ...[]byte) []byte { return bytes.Join(parts, nil) }
	for name, payload := range map[string][]byte{
		"duplicate section":  join([]byte(`{"reviews":{"x":"LIE"},`), frozen[1:]),
		"duplicate nested":   join(frozen[:content], []byte(`"content":"LIE",`), frozen[content:]),
		"duplicate manifest": join([]byte(`{"manifest":{"custodian":"nobody"},`), frozen[1:]),
		"escaped duplicate":  join([]byte(`{"\u006danifest":{},`), frozen[1:]),
		"escaped spelling":   replaced(`"manifest"`, `"\u006danifest"`),
		"spacing":            replaced(`":`, `": `),
		"trailing newline":   join(frozen, []byte("\n")),
		"lone surrogate":     replaced(`"partial":null`, `"partial":"\ud800"`),
		"negative zero":      replaced(`"partial":null`, `"partial":-0`),
	} {
		if got := replayErr(payload, manifest); got != notCanonical || bytes.Equal(payload, frozen) {
			t.Errorf("%s: %q", name, got)
		}
	}
}

func TestAPartialAuthorizationMustMatchItsRelease(t *testing.T) { // I4
	l := governedRelease(t)
	ok(t, reviewBy(l, "P:ab", "rr", approved))
	scope := must(l.AuthorizePartial(l.head, "P", "S", []string{"P:ab"}, "steward", "omit c"))
	manifest := must(l.CompileCandidate(l.head, "P", "S", []string{"P:ab"}, []string{l.reviewHeads["P:ab"]},
		custodian, nil, &scope))
	frozen := must(l.ExportRelease(manifest))
	must(ReplayFrozen(frozen, manifest))
	recommit := func(b map[string]any) {
		obj(b, "manifest")["partial_scope"] = must(Digest(b["partial"]))
	}
	for _, c := range []struct {
		key   string
		value any
	}{{"steward", custodian}, {"profile", "Q"}, {"source", "other"}, {"reason", ""}, {"reason", "another"},
		{"omitted", []any{}}, {"omitted", []any{"P:ab"}}} {
		recommitted(t, fmt.Sprintf("%s %v", c.key, c.value), "invalid_historical_partial", frozen,
			func(b map[string]any) {
				obj(b, "partial")[c.key] = c.value
				if list, ok := c.value.([]any); ok && len(list) == 0 {
					obj(b, "partial")["omitted_occurrences"] = []any{}
				}
				recommit(b)
			})
	}
	recommitted(t, "blank", "invalid_historical_partial", frozen, func(b map[string]any) {
		obj(b, "partial")["reason"], obj(b, "manifest")["partial_reason"] = " \t", " \t"
		recommit(b)
	})
}

// replaceReview rewrites the first counted review everywhere it appears.
func replaceReview(changes map[string]any) mutation {
	return func(b map[string]any) {
		old := counted(b, 0)
		review := map[string]any{}
		for k, v := range obj(b, "reviews", old) {
			review[k] = v
		}
		for k, v := range changes {
			review[k] = v
		}
		id := must(Digest(review))
		obj(b, "manifest")["reviews"].([]any)[0] = id
		for _, table := range []map[string]any{obj(b, "reviews"), obj(b, "independence", "reviews")} {
			delete(table, old)
			table[id] = review
		}
		cuts := obj(b, "independence", "cuts")
		cuts[id] = cuts[old]
		delete(cuts, old)
	}
}

func TestALowerTierNeedsAnApprovedPredecessor(t *testing.T) { // I5
	_, _, frozen := releasedBoth(t)
	other := counted(must(decodeJSON(frozen)).(map[string]any), 1)
	for name, changes := range map[string]map[string]any{
		"none":             {"tier": Targeted},
		"mechanical none":  {"tier": Mechanical},
		"another artifact": {"tier": Targeted, "prior": other},
	} {
		payload, id := readdressed(t, frozen, replaceReview(changes))
		if got := replayErr(payload, id); got != "invalid_historical_review" && got != "invalid_historical_independence" {
			t.Errorf("%s: %q", name, got)
		}
	}
	for _, tier := range []int{0, 4, 99} {
		recommitted(t, fmt.Sprintf("tier %d", tier), "invalid_historical_review", frozen,
			replaceReview(map[string]any{"tier": tier}))
	}
}

func TestCompileRefusesTheSameInjectedReviews(t *testing.T) { // I5
	for _, c := range []struct {
		tier  int
		other bool
	}{{Targeted, false}, {Mechanical, true}, {0, false}, {99, false}} {
		l := governedRelease(t)
		refs := approveAll(t, l)
		forged := l.reviews[refs["P:ab"]]
		forged.Tier, forged.Prior = c.tier, nil
		if c.other {
			forged.Prior = ptr(refs["P:c"])
		}
		refs["P:ab"] = inject(l, forged)
		refused(t, l, "invalid_release_review", compileErr(l, refs))
	}
}

func TestRecordsAndEvidenceMapsHaveExactKeys(t *testing.T) { // I6
	l := governedRelease(t)
	q := accepted(t, l, "q1", "D@1")
	adoptNew(t, l, prop("D@2", "B", "D@1"), q, "a")
	manifest := must(compileBoth(l, approveAll(t, l)))
	frozen := must(l.ExportRelease(manifest))
	for _, table := range []string{"adoptions", "scopes", "reviews", "cuts", "ancestry", "proposals"} {
		payload, id := readdressed(t, frozen,
			func(b map[string]any) { obj(b, "independence")[table] = map[string]any{} })
		if got := replayErr(payload, id); !strings.HasPrefix(got, "invalid_historical") &&
			got != "invalid_or_missing_frozen_dependency" {
			t.Errorf("%s: %q", table, got)
		}
	}
	extra := func(r map[string]any) { r["extra"] = 1 }
	for name, mutate := range map[string]mutation{
		"review":          func(b map[string]any) { each(obj(b, "reviews"), extra) },
		"evidence review": func(b map[string]any) { each(obj(b, "independence", "reviews"), extra) },
		"plan": func(b map[string]any) {
			each(obj(b, "independence", "adoptions"), func(r map[string]any) { extra(obj(r, "plan")) })
		},
		"materiality": func(b map[string]any) {
			each(obj(b, "independence", "adoptions"), func(r map[string]any) { extra(obj(r, "materiality")) })
		},
	} {
		recommitted(t, name, unreferenced, frozen, mutate)
	}
}

func TestTheProfileListHasATypeAndAnOrder(t *testing.T) { // I7
	release := historical(t, "2")[0]
	frozen, manifest := []byte(release.Bundle), release.ManifestID
	for _, c := range []struct {
		value any
		code  string
	}{{"xPx", schema}, {map[string]any{"P": map[string]any{"note": "approved"}}, schema}, {[]any{"P", 1}, schema},
		{[]any{"P", "P"}, "invalid_historical_scope"}, {[]any{"Q", "P"}, "invalid_historical_scope"}} {
		altered(t, fmt.Sprintf("%v", c.value), c.code, frozen, manifest,
			func(b map[string]any) { b["profiles"] = c.value })
	}
	_, _, current := releasedBoth(t)
	grants := func(b map[string]any) []any { return obj(b, "profiles", "P")["grants"].([]any) }
	for name, mutate := range map[string]mutation{
		"duplicate grant": func(b map[string]any) {
			obj(b, "profiles", "P")["grants"] = append(grants(b), grants(b)[len(grants(b))-1])
		},
		"reordered grants": func(b map[string]any) {
			g := grants(b)
			g[0], g[1] = g[1], g[0]
		},
		"unsupported source": func(b map[string]any) {
			p := obj(b, "profiles", "P")
			p["sources"] = append(p["sources"].([]any), "zz")
		},
	} {
		recommitted(t, name, "invalid_historical_profile", current, mutate)
	}
}

func TestNumbersDepthAndSizeAreBounded(t *testing.T) { // M1
	_, manifest, frozen := releasedBoth(t)
	const invalid, unsupported = "invalid_or_missing_frozen_dependency", "unsupported_fixture_encoding"
	for raw, code := range map[string]string{
		strings.Repeat("9", 5000): unsupported, "9007199254740993": unsupported, "1.5": unsupported,
		"1e400": unsupported, "NaN": invalid, "-Infinity": invalid,
		strings.Repeat("[", 40) + strings.Repeat("]", 40):         invalid,
		strings.Repeat("[", 200000) + strings.Repeat("]", 200000): invalid,
	} {
		payload := bytes.Replace(frozen, []byte(`"partial":null`), []byte(`"partial":`+raw), 1)
		if got := replayErr(payload, manifest); got != code {
			t.Errorf("%.20s: %q", raw, got)
		}
	}
	if got := replayErr(bytes.Repeat([]byte(" "), MaxBundleBytes+1), manifest); got != "release_bundle_too_large" {
		t.Error(got)
	}
}

func TestAShortAdoptionDispositionIsRefused(t *testing.T) { // M3
	l := governedRelease(t)
	refs := approveAll(t, l)
	snap := l.snapshots[l.head]
	snap.Disposition = []string{"adopt"}
	l.snapshots[l.head] = snap
	refused(t, l, "invalid_release_history", compileErr(l, refs))
}

func TestALargeReleaseReplaysQuickly(t *testing.T) { // M4
	ids := make([]string, 64000)
	for i := range ids {
		ids[i] = fmt.Sprintf("u%06d", i)
	}
	grants := []Grant{{"rr", "rendering_reviewer", []string{"P"}, []string{"S"}, true},
		{custodian, "release", []string{"P"}, []string{"S"}, true}}
	l := must(NewLedger(map[string][]string{"S": ids}, grants, []Artifact{{"P:all", "P", "S", ids}}))
	ok(t, reviewBy(l, "P:all", "rr", approved))
	manifest := must(l.CompileCandidate(l.head, "P", "S", []string{"P:all"}, []string{l.reviewHeads["P:all"]},
		custodian, nil, nil))
	frozen := must(l.ExportRelease(manifest))
	started := time.Now()
	must(ReplayFrozen(frozen, manifest))
	if took := time.Since(started); took > 5*time.Second {
		t.Fatal(took)
	}
}
