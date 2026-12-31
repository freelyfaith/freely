package decisions

// RFD 0002 §3.3 and §8 (T09, T10, T18, T20, T24, T25, T36): partial
// authorization, release compile, frozen export and ledger-free replay.
// Expectations are written from the RFD. The world is universe a, b, c with
// artifacts P:ab, P:c and Q:a.

import (
	"bytes"
	"encoding/json"
	"reflect"
	"slices"
	"strings"
	"testing"
)

const custodian = "custodian"

var custody = []Grant{g(custodian, "release")}

func releaseWorld(t *testing.T, extra ...Grant) *Ledger {
	t.Helper()
	return world(t, append(append([]Grant{}, custody...), extra...)...)
}

// governed adopts D@1 over a with r1 as scope and materiality reviewer.
func governedRelease(t *testing.T, extra ...Grant) *Ledger {
	t.Helper()
	l := releaseWorld(t, extra...)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	return l
}

func approveAll(t *testing.T, l *Ledger) map[string]string {
	t.Helper()
	refs := map[string]string{}
	for _, a := range []string{"P:ab", "P:c"} {
		ok(t, reviewBy(l, a, "rr", approved))
		refs[a] = l.reviewHeads[a]
	}
	return refs
}

func compileBoth(l *Ledger, refs map[string]string) (string, error) {
	return l.CompileCandidate(l.Head(), "P", "S", []string{"P:ab", "P:c"}, []string{refs["P:ab"], refs["P:c"]},
		custodian, nil, nil)
}

func compileErr(l *Ledger, refs map[string]string) func() error {
	return func() error { return second(compileBoth(l, refs)) }
}

func replayErr(payload []byte, manifest string) string {
	if _, err := ReplayFrozen(payload, manifest); err != nil {
		return err.Error()
	}
	return ""
}

// edited applies mutate to a parsed bundle. With recommit the manifest is made
// to commit to the altered evidence and the new manifest ID is returned.
func edited(t *testing.T, frozen []byte, manifest string, recommit bool, mutate func(map[string]any)) ([]byte, string) {
	t.Helper()
	var b map[string]any
	d := json.NewDecoder(bytes.NewReader(frozen))
	d.UseNumber()
	ok(t, d.Decode(&b))
	mutate(b)
	if recommit {
		m := obj(b, "manifest")
		m["independence"] = must(Digest(b["independence"]))
		manifest = must(Digest(m))
	}
	var written any
	again := json.NewDecoder(bytes.NewReader(must(json.Marshal(b))))
	again.UseNumber()
	ok(t, again.Decode(&written))
	return canonical(written), manifest
}

func obj(v map[string]any, keys ...string) map[string]any {
	for _, k := range keys {
		v = v[k].(map[string]any)
	}
	return v
}

func anyKey(v map[string]any) string { return keys(v)[0] }

func TestReleaseCompilesExportsAndReplaysWithoutTheLedger(t *testing.T) {
	l := governedRelease(t)
	refs := approveAll(t, l)
	manifest := must(compileBoth(l, refs))
	frozen := must(l.ExportRelease(manifest))
	replayed := must(l.Replay(manifest))
	if !strings.Contains(string(replayed), `"kind":"synthetic_rehearsal_only"`) {
		t.Fatalf("%s", replayed)
	}
	// Returned bytes do not alias the stored bundle.
	frozen[0], replayed[0] = 'x', 'x'
	frozen = must(l.ExportRelease(manifest))
	// Later governance does not change the archived release (T10).
	q := accepted(t, l, "q1", "D@1")
	adoptNew(t, l, prop("D@2", "B", "D@1"), q, "a")
	if got := must(ReplayFrozen(frozen, manifest)); !bytes.Equal(got, must(l.Replay(manifest))) || got[0] != '{' {
		t.Fatalf("%s", got)
	}
	// The stale approval cannot be compiled again.
	refused(t, l, "stale_rendering_binding", compileErr(l, refs))
	refused(t, l, "unknown_or_invalid_manifest", func() error { return second(l.ExportRelease("absent")) })
	refused(t, l, "unknown_or_invalid_manifest", func() error { return second(l.Replay("absent")) })
}

func TestReleaseGates(t *testing.T) {
	l := governedRelease(t)
	refs := approveAll(t, l)
	compile := func(expected, custody string, declared, reviews []string, reason, scope *string) func() error {
		return func() error {
			return second(l.CompileCandidate(expected, "P", "S", declared, reviews, custody, reason, scope))
		}
	}
	both, one := []string{"P:ab", "P:c"}, []string{"P:c"}
	all := []string{refs["P:ab"], refs["P:c"]}
	empty, why := "", "because"
	refused(t, l, "stale_governance", compile("old", custodian, both, all, nil, nil))
	refused(t, l, "unauthorized:release", compile(l.head, "rr", both, all, nil, nil))
	refused(t, l, "invalid_release_scope", compile(l.head, custodian, []string{"Q:a"}, all, nil, nil))
	refused(t, l, "invalid_release_scope", compile(l.head, custodian, []string{"P:c", "P:c"}, all, nil, nil))
	refused(t, l, "implicit_omission", compile(l.head, custodian, one, all[1:], &why, nil))
	refused(t, l, "implicit_omission", compile(l.head, custodian, one, all[1:], nil, &empty))
	refused(t, l, "invalid_partial_scope", compile(l.head, custodian, both, all, &why, nil))
	refused(t, l, "invalid_release_review", compile(l.head, custodian, both, []string{all[0], all[0]}, nil, nil))
	refused(t, l, "missing_or_extra_review", compile(l.head, custodian, both, all[:1], nil, nil))
	ok(t, reviewBy(l, "P:c", "rr", "rejected"))
	refused(t, l, "non_effective_rendering_review", compile(l.head, custodian, both, all, nil, nil))
}

func TestPartialReleaseNeedsExactAuthorizedOmissions(t *testing.T) {
	l := governedRelease(t)
	refs := approveAll(t, l)
	selected := []string{"P:ab"}
	authorize := func(steward, reason string, declared ...string) (string, error) {
		return l.AuthorizePartial(l.head, "P", "S", declared, steward, reason)
	}
	refused(t, l, "unauthorized:steward", func() error { return second(authorize("agent", "x", selected...)) })
	refused(t, l, "invalid_partial_scope", func() error { return second(authorize("steward", " ", selected...)) })
	refused(t, l, "invalid_partial_scope", func() error { return second(authorize("steward", "x", "P:ab", "P:c")) })
	scope := must(authorize("steward", "omit c", selected...))
	compile := func(declared []string, ref string, reason *string) (string, error) {
		return l.CompileCandidate(l.head, "P", "S", declared, []string{ref}, custodian, reason, &scope)
	}
	other := "another reason"
	refused(t, l, "invalid_or_stale_partial_scope", func() error { return second(compile([]string{"P:c"}, refs["P:c"], nil)) })
	refused(t, l, "invalid_or_stale_partial_scope", func() error { return second(compile(selected, refs["P:ab"], &other)) })
	manifest := must(compile(selected, refs["P:ab"], nil))
	frozen := must(l.ExportRelease(manifest))
	var b map[string]any
	ok(t, json.Unmarshal(frozen, &b))
	if got := obj(b, "partial")["omitted_occurrences"]; !reflect.DeepEqual(got, []any{"c"}) {
		t.Fatalf("omitted %v", got)
	}
	if got := obj(b, "manifest")["partial_reason"]; got != "omit c" {
		t.Fatalf("reason %v", got)
	}
	must(ReplayFrozen(frozen, manifest))
	// Any selected revision change makes the authorized assembly stale.
	ok(t, reviewBy(l, "P:ab", "rr", approved))
	refused(t, l, "invalid_or_stale_partial_scope", func() error {
		return second(compile(selected, l.reviewHeads["P:ab"], nil))
	})
}

func TestPartialStewardCannotBeTheCustodian(t *testing.T) {
	l := governedRelease(t, g("both", "steward"), g("both", "release"))
	ok(t, reviewBy(l, "P:ab", "rr", approved))
	scope := must(l.AuthorizePartial(l.head, "P", "S", []string{"P:ab"}, "both", "omit c"))
	refused(t, l, "invalid_or_stale_partial_scope", func() error {
		return second(l.CompileCandidate(l.head, "P", "S", []string{"P:ab"}, []string{l.reviewHeads["P:ab"]},
			"both", nil, &scope))
	})
}

func TestDuplicateCoverageAndBlocksRefuseRelease(t *testing.T) {
	l := governedRelease(t)
	refs := approveAll(t, l)
	ok(t, l.RegisterArtifact(Artifact{"P:dup", "P", "S", []string{"a"}}))
	ok(t, reviewBy(l, "P:dup", "rr", approved))
	refused(t, l, "ambiguous_source_coverage", func() error {
		return second(l.CompileCandidate(l.head, "P", "S", []string{"P:ab", "P:c", "P:dup"},
			[]string{refs["P:ab"], refs["P:c"], l.reviewHeads["P:dup"]}, custodian, nil, nil))
	})

	l = governedRelease(t)
	refs = approveAll(t, l)
	must(l.ReportBlock("D@1", []string{"a"}, "r2", "concern", l.head))
	refused(t, l, "blocking_finding", compileErr(l, refs))
}

// The release re-checks independence itself: these records are placed past
// Qualify, Adopt and AdjudicateScope directly, as a defective gate would.
func TestCompilerRechecksAnInjectedNonIndependentReview(t *testing.T) {
	l := governedRelease(t, g("steward", "rendering_reviewer"))
	refs := approveAll(t, l)
	good := must(compileBoth(l, refs))
	forged := l.reviews[refs["P:ab"]]
	forged.Reviewer, forged.Prior = "steward", clonePtr(ptr(refs["P:ab"]))
	refs["P:ab"] = inject(l, forged)
	refused(t, l, "independent_rendering_review_required", compileErr(l, refs))
	must(l.Replay(good))
}

func ptr(s string) *string { return &s }

func inject(l *Ledger, r Review) string {
	id := must(Digest(r))
	l.reviews[id], l.reviewHeads[r.Artifact] = r, id
	return id
}

func TestCompilerChecksThePredecessorALowerTierReliesOn(t *testing.T) {
	l := governedRelease(t, g("steward", "rendering_reviewer"))
	refs := approveAll(t, l)
	must(compileBoth(l, refs))
	forged := l.reviews[refs["P:ab"]]
	forged.Reviewer, forged.Prior = "steward", ptr(refs["P:ab"])
	bad := inject(l, forged)
	l.reviewCuts[bad] = l.reviewCuts[refs["P:ab"]] // recorded where qualify would have
	q := accepted(t, l, "q1", "D@1")
	adoptNew(t, l, prop("D@2", "A", "D@1"), q, "a")
	carried := must(l.Qualify("P:ab", "x", "rr", l.head, Mechanical, &bad, approved, ""))
	ok(t, reviewBy(l, "P:c", "rr", approved))
	if *l.reviews[carried].Prior != bad {
		t.Fatal("carry-forward lost its predecessor")
	}
	refused(t, l, "independent_rendering_review_required",
		compileErr(l, map[string]string{"P:ab": carried, "P:c": l.reviewHeads["P:c"]}))
}

func TestCompilerRechecksTheSourceSideOfGoverningDecisions(t *testing.T) {
	const code = "independent_governing_judgment_required"
	human := []Grant{contributor("human"), g("human", "source_reviewer"), g("r2", "steward")}
	release := func(l *Ledger) func() error {
		return compileErr(l, approveAll(t, l))
	}
	authoredBy := func(who string) Proposal {
		p := prop("D@1", "A", "")
		p.Author = who
		return p
	}
	// A steward who also judged materiality: the adopted entry is real, the
	// judgment is backdated as if the adoption gate had not looked.
	l := releaseWorld(t, human...)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	// Just after D@1 was scoped.
	l.participation = slices.Insert(l.participation, 2, Participation{"D@1", "steward", assessed, ""})
	for head, record := range l.adoptions {
		record.Cut++
		l.adoptions[head] = record
	}
	refused(t, l, code, release(l))

	// An author's own scope or materiality judgment, counted.
	for _, who := range []string{"r1", "r2"} {
		l = releaseWorld(t, append(human, contributor(who))...)
		_, plan := planBy(t, l, authoredBy(who), "r1", "a")
		m := assess(l, plan, "r2", nil)
		// The adoption gate does not see who authored it.
		l.participation[0].Actor = "agent"
		must(l.Adopt(plan, m, "steward", l.head, ""))
		l.participation[0].Actor = who
		refused(t, l, code, release(l))
	}

	// The adjudicator who made a judgment count had judged it already.
	l = releaseWorld(t, human...)
	ok(t, l.Propose(authoredBy("agent")))
	a := must(confirm(l, "D@1", "r1", nil, "a"))
	b := must(confirm(l, "D@1", "r2", nil, "a", "c"))
	must(l.AdjudicateScope("D@1", a, []string{a, b}, "r3", "x"))
	plan := preview(l, "D@1", a)
	must(l.Adopt(plan, assess(l, plan, "r4", nil), "steward", l.head, ""))
	for head, record := range l.adoptions {
		chosen := record.Adjudications[a]
		chosen.Who = "r1"
		record.Adjudications = map[string]selection{a: chosen}
		l.adoptions[head] = record
	}
	l.participate(Participation{"D@1", "r1", adjudicated, ""})
	for i, p := range l.participation {
		if p == (Participation{"D@1", "r1", adjudicated, ""}) {
			// Move it to just before the adjudication position.
			l.participation = append(l.participation[:i], l.participation[i+1:]...)
			cut := 0
			for _, record := range l.adoptions {
				cut = record.Adjudications[a].Cut
			}
			l.participation = append(l.participation[:cut], append([]Participation{p}, l.participation[cut:]...)...)
		}
	}
	for head, record := range l.adoptions {
		record.Cut++
		l.adoptions[head] = record
	}
	refused(t, l, code, release(l))
}

func TestSuccessorReleaseChecksTheCurrentDecisionOnly(t *testing.T) {
	l := governedRelease(t)
	q := accepted(t, l, "q1", "D@1")
	ok(t, l.Propose(prop("D@2", "B", "D@1")))
	scope := must(confirm(l, "D@2", "r2", nil, "a"))
	plan := preview(l, "D@2", scope)
	must(l.Adopt(plan, assess(l, plan, "r3", nil), "steward", l.head, q))
	manifest := must(compileBoth(l, approveAll(t, l)))
	must(l.Replay(manifest))
}

func TestReplayRefusesAlteredMissingAndExtraRecords(t *testing.T) {
	l := governedRelease(t)
	must(l.ReportBlock("D@1", []string{"a"}, "r2", "concern", l.head))
	finding := l.snapshots[l.head].Blockers[0]
	ok(t, l.ResolveBlock(finding, "steward", "r3", "resolved", l.head, "retained"))
	manifest := must(compileBoth(l, approveAll(t, l)))
	frozen := must(l.ExportRelease(manifest))
	if got := replayErr(frozen, strings.Repeat("0", 64)); got != "invalid_historical_manifest" {
		t.Fatal(got)
	}
	for _, payload := range []string{"", "{", "[]", `{"manifest":{}}`, string(frozen) + "{}"} {
		if got := replayErr([]byte(payload), manifest); got != "invalid_or_missing_frozen_dependency" &&
			got != "invalid_historical_manifest" {
			t.Errorf("%.20q: %s", payload, got)
		}
	}
	alter := func(record, field string) func(map[string]any) {
		return func(b map[string]any) { obj(b, record, anyKey(obj(b, record)))[field] = "tampered" }
	}
	drop := func(record string) func(map[string]any) {
		return func(b map[string]any) { delete(obj(b, record), anyKey(obj(b, record))) }
	}
	extra := func(record string) func(map[string]any) {
		return func(b map[string]any) {
			table := obj(b, record)
			if len(table) == 0 {
				table["extra"] = map[string]any{"target": "x", "proposal_digest": "x", "profile": "P", "source": "S",
					"occurrences": []any{}, "reviewer": "x", "reason": "x"}
				return
			}
			table["extra"] = table[anyKey(table)]
		}
	}
	for name, c := range map[string]struct {
		code   string
		mutate func(map[string]any)
	}{
		"manifest":    {"invalid_historical_manifest", func(b map[string]any) { obj(b, "manifest")["custodian"] = "x" }},
		"snapshot":    {"invalid_historical_manifest", func(b map[string]any) { obj(b, "snapshot")["source_digest"] = "x" }},
		"universes":   {"invalid_historical_source", func(b map[string]any) { obj(b, "source_universes")["S"] = []any{"a"} }},
		"profiles":    {"invalid_historical_schema", func(b map[string]any) { b["profiles"] = []any{"Q"} }},
		"proposal":    {"invalid_historical_policy", alter("proposals", "value")},
		"scope":       {"invalid_historical_policy", alter("scopes", "reviewer")},
		"artifact":    {"invalid_historical_independence", alter("artifacts", "profile")},
		"review":      {"invalid_historical_artifact", alter("reviews", "content")},
		"partial":     {"invalid_or_missing_frozen_dependency", func(b map[string]any) { b["partial"] = map[string]any{} }},
		"no proposal": {"invalid_or_missing_frozen_dependency", drop("proposals")},
		"no scope":    {"invalid_or_missing_frozen_dependency", drop("scopes")},
		// The independence re-check reads the artifacts first.
		"no artifact":    {"invalid_historical_independence", drop("artifacts")},
		"no review":      {"invalid_or_missing_frozen_dependency", drop("reviews")},
		"no snapshot":    {"invalid_or_missing_frozen_dependency", func(b map[string]any) { delete(b, "snapshot") }},
		"no evidence":    {"invalid_historical_independence", func(b map[string]any) { delete(b, "independence") }},
		"evidence log":   {"invalid_historical_independence", func(b map[string]any) { obj(b, "independence")["log"] = []any{} }},
		"evidence extra": {"invalid_historical_independence", func(b map[string]any) { obj(b, "independence")["extra"] = 1 }},
		"float":          {"unsupported_fixture_encoding", func(b map[string]any) { b["extra"] = 1.5 }},
		"extra top":      {"unreferenced_frozen_dependency", func(b map[string]any) { b["extra"] = 1 }},
		"extra proposal": {"unreferenced_frozen_dependency", extra("proposals")},
		"extra scope":    {"unreferenced_frozen_dependency", extra("scopes")},
		"extra finding":  {"unreferenced_frozen_dependency", extra("findings")},
		"extra artifact": {"unreferenced_frozen_dependency", func(b map[string]any) {
			obj(b, "artifacts")["extra"] = obj(b, "artifacts")["P:c"]
		}},
		"extra review": {"unreferenced_frozen_dependency", extra("reviews")},
	} {
		payload, _ := edited(t, frozen, manifest, false, c.mutate)
		if got := replayErr(payload, manifest); got != c.code {
			t.Errorf("%s: %q, want %q", name, got, c.code)
		}
	}
}

func TestReplayRechecksRecommittedEvidence(t *testing.T) {
	l := governedRelease(t)
	manifest := must(compileBoth(l, approveAll(t, l)))
	frozen := must(l.ExportRelease(manifest))
	evidence := func(b map[string]any) map[string]any { return obj(b, "independence") }
	log := func(e map[string]any) []any { return e["log"].([]any) }
	shift := func(e map[string]any, from, by int) {
		for k, v := range obj(e, "cuts") {
			if n := count(v); n > from {
				obj(e, "cuts")[k] = n + by
			}
		}
		for k := range obj(e, "adoptions") {
			record := obj(e, "adoptions", k)
			if n := count(record["cut"]); n > from {
				record["cut"] = n + by
			}
		}
	}
	insert := func(who, kind string) func(map[string]any) {
		return func(b map[string]any) {
			e := evidence(b)
			// Just after D@1 was scoped.
			e["log"] = slices.Insert(log(e), 2, any([]any{"D@1", who, kind, ""}))
			shift(e, 0, 1)
		}
	}
	drop := func(kind string) func(map[string]any) {
		return func(b map[string]any) {
			e := evidence(b)
			for i, entry := range log(e) {
				if entry.([]any)[2] == kind {
					e["log"] = append(append([]any{}, log(e)[:i]...), log(e)[i+1:]...)
					shift(e, i, -1)
					return
				}
			}
			t.Fatal("no entry " + kind)
		}
	}
	type c struct {
		code   string
		mutate func(map[string]any)
	}
	cases := []c{
		{"non_independent_historical_review", func(b map[string]any) {
			e := evidence(b)
			e["log"] = append(log(e), []any{"D@1", "steward", retained, ""}, []any{"D@1", "rr", retentionReviewed, ""})
			for k := range obj(e, "cuts") {
				obj(e, "cuts")[k] = len(log(e))
			}
		}},
		{"non_independent_historical_decision", insert("steward", scoped)},
		{"non_independent_historical_decision", insert("agent", adjudicated)},
		{"invalid_historical_independence", drop(adopted)},
		{"invalid_historical_independence", drop(authored)},
		{"invalid_historical_independence", drop(scoped)},
		{"invalid_historical_independence", drop(assessed)},
		{"invalid_historical_independence", func(b map[string]any) {
			delete(obj(evidence(b), "ancestry"), obj(b, "manifest")["snapshot"].(string))
		}},
		{"invalid_historical_independence", func(b map[string]any) { evidence(b)["scopes"] = map[string]any{} }},
		{"invalid_historical_independence", func(b map[string]any) { evidence(b)["adoptions"] = map[string]any{} }},
		{"invalid_historical_independence", func(b map[string]any) {
			for k := range obj(evidence(b), "cuts") {
				obj(evidence(b), "cuts")[k] = 0
			}
		}},
		{"invalid_historical_independence", func(b map[string]any) { obj(evidence(b), "proposals", "D@1")["rule"] = "other" }},
		{"invalid_historical_independence", func(b map[string]any) {
			for _, s := range obj(evidence(b), "ancestry") {
				if s := s.(map[string]any); s["predecessor"] == nil {
					s["source_digest"] = strings.Repeat("0", 64)
				}
			}
		}},
	}
	for i, c := range cases {
		payload, id := edited(t, frozen, manifest, true, c.mutate)
		if got := replayErr(payload, id); got != c.code {
			t.Errorf("case %d: %q, want %q", i, got, c.code)
		}
		if got := replayErr(payload, manifest); got != "invalid_historical_manifest" {
			t.Errorf("case %d under the original ID: %q", i, got)
		}
	}
}

func count(v any) int {
	switch n := v.(type) {
	case json.Number:
		return int(must(n.Int64()))
	case int:
		return n
	}
	panic("not a number")
}

func TestReplayTiesASelectionToItsPosition(t *testing.T) {
	l := releaseWorld(t)
	ok(t, l.Propose(prop("D@1", "A", "")))
	a := must(confirm(l, "D@1", "r1", nil, "a"))
	b := must(confirm(l, "D@1", "r2", nil, "a", "c"))
	must(l.AdjudicateScope("D@1", a, []string{a, b}, "r3", "x"))
	plan := preview(l, "D@1", a)
	must(l.Adopt(plan, assess(l, plan, "r4", nil), "steward", l.head, ""))
	manifest := must(compileBoth(l, approveAll(t, l)))
	payload, id := edited(t, must(l.ExportRelease(manifest)), manifest, true, func(bundle map[string]any) {
		for _, record := range obj(bundle, "independence", "adoptions") {
			record.(map[string]any)["adjudications"].(map[string]any)[a].([]any)[1] = 1
		}
	})
	if got := replayErr(payload, id); got != "invalid_historical_independence" {
		t.Fatal(got)
	}
}

// A forger who re-addresses everything still cannot release a blocked occurrence.
func TestReplayRefusesAForgedBlockedSnapshot(t *testing.T) {
	l := governedRelease(t)
	manifest := must(compileBoth(l, approveAll(t, l)))
	finding := map[string]any{"target": "D@1", "profile": "P", "source": "S", "occurrences": []any{"a"},
		"proposal_digest": must(Digest(l.proposals["D@1"])), "reviewer": "r2", "reason": "forged"}
	payload, id := edited(t, must(l.ExportRelease(manifest)), manifest, true, func(b map[string]any) {
		fid := must(Digest(finding))
		obj(b, "findings")[fid] = finding
		var snap map[string]any
		ok(t, json.Unmarshal(must(json.Marshal(b["snapshot"])), &snap))
		snap["predecessor"], snap["blockers"] = obj(b, "manifest")["snapshot"], []any{fid}
		snap["disposition"] = []any{"block", fid, "r2", "", ""} // a history a ledger could write
		head := must(Digest(snap))
		b["snapshot"], obj(b, "independence", "ancestry")[head] = snap, snap
		obj(b, "independence", "blocks", "cuts")[head] = len(logEntries(b))
		obj(b, "independence")["log"] = append(logEntries(b), []any{"D@1", "r2", "reported", ""})
		obj(b, "manifest")["snapshot"] = head
	})
	if got := replayErr(payload, id); got != "invalid_historical_blocker" {
		t.Fatal(got)
	}
}
