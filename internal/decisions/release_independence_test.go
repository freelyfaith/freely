package decisions

// One test per finding of the second release review (RFD 0002 §8.1, T42),
// mirroring tests/test_release_independence.py. A forger recommits every digest
// and an injected record bypasses the live gate, so only the release check under
// test can refuse.

import (
	"bytes"
	"maps"
	"slices"
	"testing"
)

const (
	unproven    = "invalid_historical_independence"
	badReview   = "non_independent_historical_review"
	badDecision = "non_independent_historical_decision"
)

func logEntries(b map[string]any) []any { return obj(b, "independence")["log"].([]any) }

// rereview rewrites the counted review of the first declared artifact, keeping
// its recorded position unless the mutation moves it.
func rereview(changes map[string]any) mutation { return replaceReview(changes) }

// repredecessor rewrites the predecessor the first counted review relies on.
func repredecessor(changes map[string]any) mutation {
	return func(b map[string]any) {
		relying := obj(b, "independence", "reviews", counted(b, 0))
		old := relying["prior"].(string)
		reviews, cuts := obj(b, "independence", "reviews"), obj(b, "independence", "cuts")
		record := maps.Clone(obj(reviews, old))
		maps.Copy(record, changes)
		id := must(Digest(record))
		delete(reviews, old)
		reviews[id] = record
		cuts[id] = cuts[old]
		delete(cuts, old)
		replaceReview(map[string]any{"prior": id})(b)
	}
}

func recut(at int) mutation {
	return func(b map[string]any) { obj(b, "independence", "cuts")[counted(b, 0)] = at }
}

func entryIs(entry any, ref, actor, kind string) bool {
	x := entry.([]any)
	return x[0] == ref && x[1] == actor && x[2] == kind
}

// dropEntry removes participation and keeps every recorded position pointing at
// the same act.
func dropEntry(t *testing.T, ref, actor, kind string) mutation {
	return func(b map[string]any) {
		e := obj(b, "independence")
		i := slices.IndexFunc(logEntries(b), func(x any) bool { return entryIs(x, ref, actor, kind) })
		if i < 0 {
			t.Fatal("no entry", ref, actor, kind)
		}
		moved := func(v any) any {
			if n := count(v); n > i {
				return n - 1
			}
			return v
		}
		e["log"] = slices.Delete(logEntries(b), i, i+1)
		for k, v := range obj(e, "cuts") {
			obj(e, "cuts")[k] = moved(v)
		}
		for k := range obj(e, "adoptions") {
			record := obj(e, "adoptions", k)
			record["cut"] = moved(record["cut"])
			for _, chosen := range obj(record, "adjudications") {
				chosen.([]any)[1] = moved(chosen.([]any)[1])
			}
		}
	}
}

func renameActor(ref, actor, kind string) mutation {
	return func(b map[string]any) {
		for _, x := range logEntries(b) {
			if entryIs(x, ref, actor, kind) {
				x.([]any)[1] = "nobody"
			}
		}
	}
}

// rehead applies change to the release snapshot and re-addresses it everywhere.
func rehead(t *testing.T, change func(b, snap map[string]any)) mutation {
	return func(b map[string]any) {
		m, snap := obj(b, "manifest"), obj(b, "snapshot")
		old := m["snapshot"].(string)
		var record any
		if format := m["format"]; format != nil {
			record = obj(b, "independence", "adoptions")[old]
		}
		change(b, snap)
		head := must(Digest(snap))
		m["snapshot"] = head
		if m["format"] == nil {
			return
		}
		ancestry, adoptions := obj(b, "independence", "ancestry"), obj(b, "independence", "adoptions")
		delete(ancestry, old)
		ancestry[head] = snap
		if record != nil {
			delete(adoptions, old)
			adoptions[head] = record
		}
	}
}

// ownRelease releases over the ledger's effective reviews of both artifacts.
func ownRelease(t *testing.T, l *Ledger) []byte {
	t.Helper()
	manifest := must(compileBoth(l, approveAll(t, l)))
	return must(l.ExportRelease(manifest))
}

func TestAnApprovalMovedToAnUngovernedSnapshotIsRefused(t *testing.T) { // C1
	l := releaseWorld(t, g("r1", "rendering_reviewer"))
	root := l.head
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	refs := approveAll(t, l)
	frozen := must(l.ExportRelease(must(compileBoth(l, refs))))
	recommitted(t, "scoper", badReview, frozen, rereview(map[string]any{"reviewer": "r1"}))
	// No history puts the approval before D@1 and after it.
	recommitted(t, "scoper at root", unproven, frozen,
		rereview(map[string]any{"reviewer": "r1", "snapshot": root}))
	recommitted(t, "eligible at root", unproven, frozen, rereview(map[string]any{"snapshot": root}))
	forged := l.reviews[refs["P:ab"]]
	forged.Reviewer, forged.Snapshot = "r1", root
	refs["P:ab"] = injectAt(l, refs["P:ab"], forged)
	refused(t, l, unproven, compileErr(l, refs))
}

// injectAt records a forged review where qualify would have recorded the real one.
func injectAt(l *Ledger, real string, forged Review) string {
	id := inject(l, forged)
	l.reviewCuts[id] = l.reviewCuts[real]
	return id
}

// equalBinding has r1 scope what once governed P:ab; nothing governs it at the
// root or now.
func equalBinding(t *testing.T) (*Ledger, string, map[string]string) {
	t.Helper()
	l := releaseWorld(t, g("r1", "rendering_reviewer"))
	root := l.head
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	q := accepted(t, l, "q1", "D@1")
	ok(t, l.Propose(prop("D@2", "B", "D@1")))
	scope := must(confirm(l, "D@2", "r3", nil, "c"))
	must(l.Adopt(preview(l, "D@2", scope), assess(l, preview(l, "D@2", scope), "r3", nil), "steward", l.head, q))
	return l, root, approveAll(t, l)
}

func TestAnEqualBindingDoesNotHideASupersededDecision(t *testing.T) { // C1
	l, root, refs := equalBinding(t)
	if binding := must(l.binding(l.snapshots[root], l.artifacts["P:ab"])); binding != l.reviews[refs["P:ab"]].Binding {
		t.Fatal("the scenario needs an equal binding")
	}
	frozen := must(l.ExportRelease(must(compileBoth(l, refs))))
	recommitted(t, "replay", unproven, frozen, rereview(map[string]any{"reviewer": "r1", "snapshot": root}))
	// Moving its position too contradicts D@1's plan: nothing was selected.
	recommitted(t, "replay at zero", unproven, frozen, func(b map[string]any) {
		rereview(map[string]any{"reviewer": "r1", "snapshot": root})(b)
		recut(0)(b)
	})
	forged := l.reviews[refs["P:ab"]]
	forged.Reviewer, forged.Snapshot = "r1", root
	refs["P:ab"] = injectAt(l, refs["P:ab"], forged)
	refused(t, l, unproven, compileErr(l, refs))
}

func TestAReviewPositionFollowsWhatItsSnapshotAdopted(t *testing.T) { // C1
	l, _, refs := equalBinding(t)
	frozen := must(l.ExportRelease(must(compileBoth(l, refs))))
	first := slices.Index(l.participation, Participation{"D@1", "r1", scoped, ""})
	recommitted(t, "lowered", unproven, frozen, func(b map[string]any) {
		rereview(map[string]any{"reviewer": "r1"})(b)
		recut(first)(b)
	})
}

func TestAPredecessorReviewIsTiedTheSameWay(t *testing.T) { // C1
	l := releaseWorld(t, g("r1", "rendering_reviewer"))
	root := l.head
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	ok(t, reviewBy(l, "P:ab", "rr", approved))
	ok(t, reviewBy(l, "P:c", "rr", approved))
	old, other := l.reviewHeads["P:ab"], l.reviewHeads["P:c"]
	q := accepted(t, l, "q1", "D@1")
	adoptNew(t, l, prop("D@2", "A", "D@1"), q, "a")
	carried := must(qualify(l, "P:ab", "x", Mechanical))
	refs := map[string]string{"P:ab": carried, "P:c": other}
	frozen := must(l.ExportRelease(must(compileBoth(l, refs))))
	recommitted(t, "scoper", badReview, frozen, repredecessor(map[string]any{"reviewer": "r1"}))
	recommitted(t, "moved", unproven, frozen,
		repredecessor(map[string]any{"reviewer": "r1", "snapshot": root}))
	forged := l.reviews[old]
	forged.Reviewer, forged.Snapshot = "r1", root
	bad := injectAt(l, old, forged)
	relying := l.reviews[carried]
	relying.Prior = &bad
	refs["P:ab"] = injectAt(l, carried, relying)
	refused(t, l, unproven, compileErr(l, refs))
}

func TestEveryAdoptionNeedsItsParticipationInTheLog(t *testing.T) { // I1
	l := releaseWorld(t, contributor("auth1"), g("stew2", "steward"))
	p := prop("D@1", "A", "")
	p.Author = "auth1"
	_, plan := planBy(t, l, p, "r1", "a")
	must(l.Adopt(plan, assess(l, plan, "r2", nil), "stew2", l.head, ""))
	q := accepted(t, l, "q1", "D@1")
	adoptNew(t, l, prop("D@2", "B", "D@1"), q, "a")
	frozen := ownRelease(t, l)
	for actor, kind := range map[string]string{"auth1": authored, "r1": scoped, "r2": assessed, "stew2": adopted} {
		if actor != "r2" { // r2 judged D@2 as well, so only D@1's entry goes
			recommitted(t, "renamed "+kind, unproven, frozen, renameActor("D@1", actor, kind))
		}
		recommitted(t, "dropped "+kind, unproven, frozen, dropEntry(t, "D@1", actor, kind))
	}
	recommitted(t, "renamed assessed", unproven, frozen, renameActor("D@1", "r2", assessed))
}

func TestEveryLoggedAdjudicationIsIndependentWhereItStands(t *testing.T) { // I1
	l := releaseWorld(t)
	ok(t, l.Propose(prop("D@1", "A", "")))
	a := must(confirm(l, "D@1", "r1", nil, "a"))
	b := must(confirm(l, "D@1", "r2", nil, "a", "c"))
	must(l.AdjudicateScope("D@1", a, []string{a, b}, "r3", "x"))
	plan := preview(l, "D@1", a)
	must(l.Adopt(plan, assess(l, plan, "r4", nil), "steward", l.head, ""))
	recommitted(t, "competing scoper", badDecision, ownRelease(t, l), func(b map[string]any) {
		for _, x := range logEntries(b) {
			if entryIs(x, "D@1", "r3", adjudicated) {
				x.([]any)[1] = "r2"
			}
		}
		for k := range obj(b, "independence", "adoptions") {
			obj(b, "independence", "adoptions", k)["adjudications"] = map[string]any{}
		}
	})
}

func TestEvidenceRecordsAnswerToTheirDigestAndKey(t *testing.T) { // I2
	l := governedRelease(t)
	q := prop("Q@1", "A", "")
	q.Profile = "Q"
	adoptNew(t, l, q, "", "a")
	again := accepted(t, l, "q1", "Q@1")
	next := prop("Q@2", "B", "Q@1")
	next.Profile = "Q"
	adoptNew(t, l, next, again, "a")
	z := prop("Z", "A", "")
	z.Rule = "zz"
	ok(t, l.Propose(z))
	frozen := ownRelease(t, l)
	appended := func(ref, kind, other string) mutation {
		return func(b map[string]any) {
			e := obj(b, "independence")
			e["log"] = append(logEntries(b), []any{ref, "nobody", kind, other})
		}
	}
	old := func(e map[string]any) map[string]any {
		for _, s := range e {
			if s.(map[string]any)["proposal"] == "Q@1" {
				return s.(map[string]any)
			}
		}
		t.Fatal("no scope of Q@1")
		return nil
	}
	for name, mutate := range map[string]mutation{
		"scope content": func(b map[string]any) { old(obj(b, "independence", "scopes"))["excluded"] = []any{"forged"} },
		"proposal key":  func(b map[string]any) { obj(b, "independence", "proposals", "Z")["ref"] = "other" },
		"superseded proposal content": func(b map[string]any) {
			obj(b, "independence", "proposals", "Q@1")["value"] = "forged"
		},
		"unknown kind":     appended("D@1", "bogus", ""),
		"unknown proposal": appended("ghost", scoped, ""),
		"unknown other":    appended("D@1", distinguished, "ghost"),
		"unexpected other": appended("D@1", scoped, "Z"),
		"second author":    appended("D@1", authored, ""),
	} {
		recommitted(t, name, unproven, frozen, mutate)
	}
}

func TestASnapshotHistoryThatLoopsIsRefusedNotFollowed(t *testing.T) { // I2
	_, _, frozen := releasedBoth(t)
	recommitted(t, "loop", unproven, frozen, func(b map[string]any) {
		head := obj(b, "manifest")["snapshot"].(string)
		obj(b, "independence", "ancestry", head)["predecessor"] = head
	})
}

// distinguishable has a D@0 that differs from D@1 and was scoped by r3.
func distinguishable(t *testing.T, extra ...Grant) *Ledger {
	t.Helper()
	l := releaseWorld(t, extra...)
	ok(t, l.Propose(prop("D@0", "Z", "")))
	must(confirm(l, "D@0", "r3", nil, "a"))
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	return l
}

func TestAnExclusionIsNotLiftedByANonIndependentDistinction(t *testing.T) { // I3
	l := distinguishable(t, g("r3", "rendering_reviewer"))
	refused(t, l, "independent_distinctness_required",
		func() error { return second(l.DetermineDistinct("D@1", "D@0", "r1", "x")) })
	// The scope reviewer's determination, written past the live gate.
	l.participate(Participation{"D@1", "r1", distinguished, "D@0"})
	l.participate(Participation{"D@0", "r1", distinguished, "D@1"})
	ok(t, reviewBy(l, "P:ab", "r3", approved))
	ok(t, reviewBy(l, "P:c", "rr", approved))
	refused(t, l, "independent_governing_judgment_required", compileErr(l, maps.Clone(l.reviewHeads)))
}

func TestReplayRechecksEachDistinction(t *testing.T) { // I3
	l := distinguishable(t)
	must(l.DetermineDistinct("D@1", "D@0", "r4", "synthetic"))
	frozen := ownRelease(t, l)
	recommitted(t, "by the author", badDecision, frozen, func(b map[string]any) {
		for _, x := range logEntries(b) {
			if x.([]any)[2] == distinguished {
				x.([]any)[1] = "agent"
			}
		}
	})
	recommitted(t, "same value", unproven, frozen, func(b map[string]any) {
		obj(b, "independence", "proposals", "D@0")["value"] = "A"
	})
}

func byScoper(b map[string]any) {
	m := obj(b, "manifest")
	for i := range m["reviews"].([]any) {
		old := counted(b, i)
		review := maps.Clone(obj(b, "reviews", old))
		review["reviewer"] = "source-reviewer"
		id := must(Digest(review))
		m["reviews"].([]any)[i] = id
		for _, table := range []map[string]any{obj(b, "reviews"), obj(b, "independence", "reviews")} {
			delete(table, old)
			table[id] = review
		}
		for _, name := range []string{"cuts", "governed"} {
			table := obj(b, "independence", name)
			table[id] = table[old]
			delete(table, old)
		}
	}
}

func TestFormat2aListsEveryDecisionGoverningTheArtifact(t *testing.T) { // I4
	frozen := []byte(historical(t, "2a")[0].Bundle)
	recommitted(t, "scoper", badReview, frozen, byScoper)
	recommitted(t, "scoper with nothing governed", unproven, frozen, func(b map[string]any) {
		byScoper(b)
		governed := obj(b, "independence", "governed")
		for k := range governed {
			governed[k] = []any{}
		}
	})
}

func TestSyntaxThenNumbersThenEncoding(t *testing.T) { // I5
	_, manifest, _ := releasedBoth(t)
	const invalid = "invalid_or_missing_frozen_dependency"
	for raw, code := range map[string]string{
		`{"a":1.5,`: invalid, `[1.5,NaN]`: invalid, `[1.5] x`: invalid,
		`[-0,1.5]`: "unsupported_fixture_encoding", `[-0]`: "non_canonical_release_encoding",
		`{"a":1.5,"a":1}`: "unsupported_fixture_encoding",
	} {
		if got := replayErr([]byte(raw), manifest); got != code {
			t.Errorf("%s: %q, want %q", raw, got, code)
		}
	}
}

func TestAReviewTierCannotUndercutAnAdoptedMateriality(t *testing.T) { // M1
	l := governedRelease(t)
	old := approveAll(t, l)
	q := accepted(t, l, "q1", "D@1")
	_, plan := planBy(t, l, prop("D@2", "B", "D@1"), "r1", "a")
	must(l.Adopt(plan, assess(l, plan, "r2", map[string]int{"P:ab": Full}), "steward", l.head, q))
	ok(t, reviewBy(l, "P:ab", "rr", approved))
	refs := map[string]string{"P:ab": l.reviewHeads["P:ab"], "P:c": old["P:c"]}
	frozen := must(l.ExportRelease(must(compileBoth(l, refs))))
	p := old["P:ab"]
	recommitted(t, "lowered", "invalid_historical_review", frozen, func(b map[string]any) {
		e := obj(b, "independence")
		obj(e, "reviews")[p] = must(parsed(l.reviews[p]))
		obj(e, "cuts")[p] = l.reviewCuts[p]
		rereview(map[string]any{"tier": Targeted, "prior": p, "transitions": []any{}})(b)
	})
	forged := l.reviews[refs["P:ab"]]
	forged.Tier, forged.Prior = Targeted, &p
	refs["P:ab"] = inject(l, forged)
	refused(t, l, "invalid_release_review", compileErr(l, refs))
}

func TestEachGenuineLowerTierStillReleases(t *testing.T) { // M1 control
	for tier, value := range map[int]string{Mechanical: "A", Targeted: "B", Full: "B"} {
		l := governedRelease(t)
		refs := approveAll(t, l)
		q := accepted(t, l, "q1", "D@1")
		adoptNew(t, l, prop("D@2", value, "D@1"), q, "a")
		other := prop("Q@1", "A", "")
		other.Profile = "Q"
		adoptNew(t, l, other, "", "a")
		refs["P:ab"] = must(qualify(l, "P:ab", "x", tier))
		manifest := must(compileBoth(l, refs))
		must(ReplayFrozen(must(l.ExportRelease(manifest)), manifest))
	}
}

func TestAPartialReleaseSaysItsOmissionsAreOnlyRecorded(t *testing.T) { // M3
	l := releaseWorld(t)
	ok(t, reviewBy(l, "P:ab", "rr", approved))
	part := must(l.AuthorizePartial(l.head, "P", "S", []string{"P:ab"}, "steward", "synthetic selection"))
	manifest := must(l.CompileCandidate(l.head, "P", "S", []string{"P:ab"}, []string{l.reviewHeads["P:ab"]},
		custodian, nil, &part))
	integrity := func(payload []byte, manifest string) map[string]any {
		out := must(decodeJSON(must(ReplayFrozen(payload, manifest))))
		return get(get(out, "assurance"), "content_integrity").(map[string]any)
	}
	got := integrity(must(l.ExportRelease(manifest)), manifest)["recorded_not_verified"]
	if !equal(got, []any{"partial.index", "partial.omitted"}) {
		t.Error("partial:", got)
	}
	_, full, frozen := releasedBoth(t)
	if _, has := integrity(frozen, full)["recorded_not_verified"]; has {
		t.Error("a full release omits nothing")
	}
}

func TestSourceUniversesAreSorted(t *testing.T) { // M4
	frozen := []byte(historical(t, "1")[0].Bundle)
	recommitted(t, "reversed", "invalid_historical_source", frozen, rehead(t, func(b, snap map[string]any) {
		universes := obj(b, "source_universes")
		slices.Reverse(universes[anyKey(universes)].([]any))
		snap["source_digest"] = must(Digest(universes))
	}))
}

func TestAnActiveScopeLeavesNothingUnresolved(t *testing.T) { // M4
	for _, release := range historical(t, "1") {
		if len(obj(must(decodeJSON([]byte(release.Bundle))).(map[string]any), "scopes")) == 0 {
			continue
		}
		recommitted(t, "unresolved", "invalid_historical_policy", []byte(release.Bundle),
			rehead(t, func(b, snap map[string]any) {
				active := snap["active"].([]any)[0].([]any)
				scopes := obj(b, "scopes")
				scope := obj(scopes, active[1].(string))
				scope["unresolved"] = []any{"zz"}
				delete(scopes, active[1].(string))
				active[1] = must(Digest(scope))
				scopes[active[1].(string)] = scope
			}))
		return
	}
	t.Fatal("no format 1 release with a scope")
}

func TestFormat2aGovernedHoldsNothingExtra(t *testing.T) { // M4
	recommitted(t, "extra", unreferenced, []byte(historical(t, "2a")[0].Bundle),
		add([]string{"independence", "governed"}, "unused", []any{}))
}

func TestAMechanicalReviewKeepsTheContent(t *testing.T) { // M4
	l := governedRelease(t)
	refs := approveAll(t, l)
	q := accepted(t, l, "q1", "D@1")
	adoptNew(t, l, prop("D@2", "A", "D@1"), q, "a")
	refs["P:ab"] = must(qualify(l, "P:ab", "x", Mechanical))
	frozen := must(l.ExportRelease(must(compileBoth(l, refs))))
	recommitted(t, "changed", "invalid_historical_review", frozen, rereview(map[string]any{"content": "changed"}))
	forged := l.reviews[refs["P:ab"]]
	forged.Content = "changed"
	refs["P:ab"] = inject(l, forged)
	refused(t, l, "invalid_release_review", compileErr(l, refs))
}

func TestGrantSourcesAreSorted(t *testing.T) { // M4
	_, _, frozen := releasedBoth(t)
	recommitted(t, "doubled", "invalid_historical_profile", frozen, func(b map[string]any) {
		grant := obj(b, "profiles", "P")["grants"].([]any)[0].(map[string]any)
		grant["sources"] = append(grant["sources"].([]any), "S")
	})
}

func TestOmittedArtifactsAreSorted(t *testing.T) { // M4
	l := releaseWorld(t)
	ok(t, reviewBy(l, "P:ab", "rr", approved))
	part := must(l.AuthorizePartial(l.head, "P", "S", []string{"P:ab"}, "steward", "synthetic selection"))
	manifest := must(l.CompileCandidate(l.head, "P", "S", []string{"P:ab"}, []string{l.reviewHeads["P:ab"]},
		custodian, nil, &part))
	recommitted(t, "doubled", "invalid_historical_partial", must(l.ExportRelease(manifest)),
		func(b map[string]any) {
			omitted := obj(b, "partial")["omitted"].([]any)
			obj(b, "partial")["omitted"] = append(omitted, omitted...)
			obj(b, "manifest")["partial_scope"] = must(Digest(b["partial"]))
		})
}

func TestAnAdoptionAnswersToTheScopeThatGoverns(t *testing.T) { // M4
	l := governedRelease(t)
	refs := approveAll(t, l)
	q := prop("Q@1", "A", "")
	q.Profile = "Q"
	adoptNew(t, l, q, "", "a")
	frozen := must(l.ExportRelease(must(compileBoth(l, refs))))
	recommitted(t, "swapped", unproven, frozen, rehead(t, func(b, snap map[string]any) {
		for _, x := range snap["active"].([]any) {
			active := x.([]any)
			if active[0] != "D@1" {
				continue
			}
			old := active[1].(string)
			other := maps.Clone(obj(b, "independence", "scopes", old))
			other["reviewer"] = "nobody"
			id := must(Digest(other))
			obj(b, "independence", "scopes")[id] = other
			scopes := obj(b, "scopes")
			delete(scopes, old)
			scopes[id] = other
			active[1] = id
		}
	}))
}

// readopted re-addresses a changed adoption plan and everything that follows it,
// including later plans and judgments that name an earlier snapshot or plan.
func readopted(t *testing.T, frozen []byte, ref string, change func(b, plan map[string]any)) ([]byte, string) {
	t.Helper()
	payload, _ := edited(t, frozen, "", false, func(b map[string]any) {
		for head := range obj(b, "independence", "adoptions") {
			if plan := obj(b, "independence", "adoptions", head, "plan"); plan["proposal"] == ref {
				change(b, plan)
			}
		}
	})
	for {
		e := obj(must(decodeJSON(payload)).(map[string]any), "independence")
		renames := map[string]string{}
		for _, table := range []string{"ancestry", "reviews"} {
			for key, record := range obj(e, table) {
				renames[key] = must(Digest(record))
			}
		}
		for head := range obj(e, "adoptions") {
			disposition := obj(e, "ancestry", head)["disposition"].([]any)
			renames[disposition[1].(string)] = must(Digest(obj(e, "adoptions", head, "plan")))
			renames[disposition[2].(string)] = must(Digest(obj(e, "adoptions", head, "materiality")))
		}
		maps.DeleteFunc(renames, func(old, id string) bool { return old == id })
		if len(renames) == 0 {
			break
		}
		old := keys(renames)[0]
		payload = bytes.ReplaceAll(payload, []byte(old), []byte(renames[old]))
	}
	// The snapshot section is the head of the ancestry, already renamed with it.
	return readdressed(t, payload, func(map[string]any) {})
}

func TestASupersededAdoptionNamesAScopeItsSnapshotMadeEffective(t *testing.T) { // M4
	l := governedRelease(t)
	q := accepted(t, l, "q1", "D@1")
	adoptNew(t, l, prop("D@2", "B", "D@1"), q, "a")
	payload, manifest := readopted(t, ownRelease(t, l), "D@1", func(b, plan map[string]any) {
		scopes := obj(b, "independence", "scopes")
		other := maps.Clone(obj(scopes, plan["scope"].(string)))
		other["excluded"] = []any{"forged"}
		plan["scope"] = must(Digest(other))
		scopes[plan["scope"].(string)] = other
	})
	if got := replayErr(payload, manifest); got != unproven {
		t.Errorf("redirected: %q", got)
	}
	// Control: re-addressing alone, through a successor, changes nothing refused.
	l = governedRelease(t)
	q = accepted(t, l, "q1", "D@1")
	adoptNew(t, l, prop("D@2", "B", "D@1"), q, "a")
	payload, manifest = readopted(t, ownRelease(t, l), "D@1", func(_, plan map[string]any) { plan["scope_authority"] = "x" })
	must(ReplayFrozen(payload, manifest))
}

func TestAnAdoptionsMaterialityBelongsToItsPlan(t *testing.T) { // M4
	l := releaseWorld(t)
	refs := approveAll(t, l)
	// Adopted after the reviews, so no review names the snapshot that is re-addressed.
	q := prop("Q@1", "A", "")
	q.Profile = "Q"
	adoptNew(t, l, q, "", "a")
	frozen := must(l.ExportRelease(must(compileBoth(l, refs))))
	recommitted(t, "plan", unproven, frozen, rehead(t, func(b, snap map[string]any) {
		head := obj(b, "manifest")["snapshot"].(string)
		materiality := obj(b, "independence", "adoptions", head, "materiality")
		materiality["plan"] = "other"
		snap["disposition"].([]any)[2] = must(Digest(materiality))
	}))
}
