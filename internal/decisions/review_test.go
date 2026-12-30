package decisions

// Blockers, withdrawal, rendering review and dependency-history tiers.
// Expectations are worked out by hand from RFD 0002, as in ledger_test.go.

import (
	"fmt"
	"reflect"
	"slices"
	"testing"
)

var renderer = Grant{"rr", "rendering_reviewer", []string{"P", "Q"}, []string{"S"}, true}

// qualify submits a review of artifact with the current selection as predecessor.
func qualify(l *Ledger, artifact, content string, tier int) (string, error) {
	var prior *string
	if selected, found := l.reviewHeads[artifact]; found {
		prior = &selected
	}
	return l.Qualify(artifact, content, "rr", l.Head(), tier, prior, "approved", "")
}

// based has D@1 = A governing occurrences a and b of profile P.
func based(t *testing.T, extra ...Grant) *Ledger {
	t.Helper()
	l := ledger(t, append(extra, renderer)...)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a", "b")
	return l
}

func succeed(t *testing.T, l *Ledger, ref, value, parent string, included ...string) planned {
	t.Helper()
	inquiry := accepted(t, l, "inquiry:"+ref, parent)
	return adoptNew(t, l, prop(ref, value, parent), inquiry, included...)
}

func block(t *testing.T, l *Ledger, ref string, occurrences ...string) string {
	t.Helper()
	return must(l.ReportBlock(ref, occurrences, "r1", "fixture concern", l.Head()))
}

func TestBlockingFindingFencesOnlyItsScope(t *testing.T) {
	l := based(t)
	before := l.Head()
	inquiry := accepted(t, l, "q1", "D@1")
	report := func(ref string, ids []string, reviewer, reason, expected string) func() error {
		return func() error { return second(l.ReportBlock(ref, ids, reviewer, reason, expected)) }
	}
	refused(t, l, "stale_governance", report("absent", nil, "nobody", "", "old"))
	refused(t, l, "unknown_proposal", report("absent", nil, "nobody", "", before))
	refused(t, l, "unauthorized:source_reviewer", report("D@1", nil, "agent", "", before))
	for _, ids := range [][]string{nil, {"a", "a"}, {"c"}, {"a", "z"}} {
		refused(t, l, "invalid_blocking_scope", report("D@1", ids, "r1", "fixture", before))
	}
	refused(t, l, "invalid_blocking_scope", report("D@1", []string{"a"}, "r1", " \x1c", before))
	ok(t, l.Propose(prop("pending", "B", "")))
	refused(t, l, "invalid_blocking_scope", report("pending", []string{"a"}, "r1", "fixture", before))
	refused(t, l, "unsupported_fixture_encoding", report("D@1", []string{"a"}, "r1", "π", before))

	occurrences := []string{"a"}
	f := must(l.ReportBlock("D@1", occurrences, "r1", "fixture concern", before))
	stored := deep(l)
	occurrences[0] = "b"
	if deep(l) != stored {
		t.Fatal("supplied occurrences alias the stored finding")
	}
	proposalDigest := must(Digest(l.proposals["D@1"]))
	want := hand(`{"occurrences":["a"],"profile":"P","proposal_digest":"` + proposalDigest + `","reason":"fixture concern","reviewer":"r1","source":"S","target":"D@1"}`)
	if f != want {
		t.Fatalf("finding %s", f)
	}
	blocked := l.Head()
	if blocked == before || !reflect.DeepEqual(l.snapshots[blocked].Disposition, []string{"block", f, "r1", "", ""}) ||
		*l.snapshots[blocked].Predecessor != before {
		t.Fatalf("snapshot %+v", l.snapshots[blocked])
	}
	refused(t, l, "duplicate_blocking_finding", report("D@1", []string{"a"}, "r1", "fixture concern", blocked))
	refused(t, l, "blocking_finding", func() error { return second(l.ResolveCurrent(blocked, "P", "S", "a", "")) })
	for _, c := range [][2]string{{"P", "b"}, {"P", "c"}, {"Q", "a"}} {
		must(l.ResolveCurrent(blocked, c[0], "S", c[1], ""))
	}
	must(l.Resolve(before, "P", "S", "a", "")) // explicit history
	refused(t, l, "blocking_finding", func() error { return second(qualify(l, "P:ab", "x", Full)) })
	must(qualify(l, "P:c", "x", Full))
	must(qualify(l, "Q:a", "x", Full))

	reviewer := "r2"
	refused(t, l, "unresolved_blocking_finding", func() error {
		return l.Consider(inquiry, "steward", "retained", "fixture", &reviewer)
	})
}

func TestBlockDispositionGates(t *testing.T) {
	l := based(t, Grant{"r2", "steward", []string{"P"}, []string{"S"}, true})
	f := block(t, l, "D@1", "a")
	head := l.Head()
	resolve := func(finding, steward, reviewer, reason, expected, disposition string) func() error {
		return func() error { return l.ResolveBlock(finding, steward, reviewer, reason, expected, disposition) }
	}
	refused(t, l, "stale_governance", resolve("absent", "agent", "agent", "", "old", "bogus"))
	refused(t, l, "inactive_blocking_finding", resolve("absent", "agent", "agent", "r", head, "bogus"))
	refused(t, l, "inactive_blocking_finding", resolve(f, "steward", "r2", " ", head, "retained"))
	refused(t, l, "unauthorized:steward", resolve(f, "agent", "agent", "r", head, "bogus"))
	refused(t, l, "unauthorized:source_reviewer", resolve(f, "steward", "agent", "r", head, "bogus"))
	refused(t, l, "independent_block_review_required", resolve(f, "steward", "r1", "r", head, "bogus")) // reporter
	refused(t, l, "independent_block_review_required", resolve(f, "r2", "r2", "r", head, "bogus"))      // self
	refused(t, l, "invalid_block_disposition", resolve(f, "steward", "r2", "r", head, "bogus"))
	refused(t, l, "withdrawal_requires_full_scope", resolve(f, "steward", "r2", "r", head, "withdrawn"))
	refused(t, l, "missing_successor", resolve(f, "steward", "r2", "r", head, "resolved_by_successor"))
	refused(t, l, "unsupported_fixture_encoding", resolve(f, "steward", "r2", "π", head, "retained"))

	ok(t, l.ResolveBlock(f, "steward", "r2", "warranted", head, "retained"))
	snap := l.snapshots[l.head]
	if l.head == head || snap.Blockers == nil || len(snap.Blockers) != 0 || *snap.Predecessor != head ||
		!reflect.DeepEqual(snap.Disposition, []string{"retained", f, "steward", "r2", "warranted"}) {
		t.Fatalf("resolution %+v", snap)
	}
	if got := must(l.ResolveCurrent(l.head, "P", "S", "a", "")); !reflect.DeepEqual(got, []string{"D@1"}) {
		t.Fatal(got)
	}
}

func TestWithdrawalLeavesABlockingTombstone(t *testing.T) {
	l := based(t)
	f := block(t, l, "D@1", "b", "a")
	ok(t, l.ResolveBlock(f, "steward", "r2", "withdraw", l.Head(), "withdrawn"))
	snap := l.snapshots[l.head]
	if l.states["D@1"] != "withdrawn" || snap.Active == nil || len(snap.Active) != 0 ||
		!reflect.DeepEqual(snap.Blockers, []string{f}) {
		t.Fatalf("tombstone %+v", snap)
	}
	refused(t, l, "blocking_finding", func() error { return second(l.ResolveCurrent(l.head, "P", "S", "a", "")) })
	refused(t, l, "inactive_target", func() error {
		return l.ResolveBlock(f, "steward", "r2", "r", l.head, "retained")
	})
	refused(t, l, "withdrawal_requires_full_scope", func() error {
		return l.ResolveBlock(f, "steward", "r2", "r", l.head, "withdrawn")
	})

	q := accepted(t, l, "q1", "D@1") // only because the tombstone still blocks
	x := adoptNew(t, l, prop("D@2", "B", "D@1"), q, "a")
	if got := l.plans[x.plan].Affected; !reflect.DeepEqual(got, []PlanTier{{"P:ab", Full}}) {
		t.Fatal(got)
	}
	refused(t, l, "blocking_finding", func() error { return second(l.ResolveCurrent(l.head, "P", "S", "a", "")) })
	refused(t, l, "successor_does_not_cover_block", func() error {
		return l.ResolveBlock(f, "steward", "r2", "r", l.head, "resolved_by_successor")
	})
	succeed(t, l, "D@3", "B", "D@2", "a", "b")
	// A later revision in the chain is still a successor of the blocked D@1.
	ok(t, l.ResolveBlock(f, "steward", "r2", "r", l.head, "resolved_by_successor"))
	if got := must(l.ResolveCurrent(l.head, "P", "S", "a", "")); !reflect.DeepEqual(got, []string{"D@3"}) {
		t.Fatal(got)
	}
}

func TestSuccessorResolvesAWithdrawnBlock(t *testing.T) {
	l := based(t)
	f := block(t, l, "D@1", "a", "b")
	ok(t, l.ResolveBlock(f, "steward", "r2", "withdraw", l.Head(), "withdrawn"))
	q := accepted(t, l, "q1", "D@1")
	adoptNew(t, l, prop("D@2", "B", "D@1"), q, "a", "b")
	ok(t, l.ResolveBlock(f, "steward", "r2", "addressed", l.Head(), "resolved_by_successor"))
	if got := must(l.ResolveCurrent(l.head, "P", "S", "a", "")); !reflect.DeepEqual(got, []string{"D@2"}) {
		t.Fatal(got)
	}
}

func TestQualifyGatesAndExactSelection(t *testing.T) {
	l := based(t)
	head := l.Head()
	call := func(artifact, content, reviewer, expected string, tier int, prior *string, disposition, reason string) func() error {
		return func() error {
			return second(l.Qualify(artifact, content, reviewer, expected, tier, prior, disposition, reason))
		}
	}
	empty, unknown := "", "unknown"
	refused(t, l, "stale_governance", call("absent", "", "nobody", "old", 0, nil, "bogus", ""))
	refused(t, l, "unknown_artifact", call("absent", "", "nobody", head, 0, nil, "bogus", ""))
	refused(t, l, "unauthorized:rendering_reviewer", call("P:ab", "", "steward", head, 0, nil, "bogus", ""))
	for _, bad := range []struct {
		content, disposition, reason string
		tier                         int
	}{
		{" ", "approved", "", Full}, {"x", "approved", "", 0}, {"x", "approved", "", 4}, {"x", "bogus", "r", Full},
		{"x", "rejected", " ", Full}, {"x", "deferred", "", Full}, {"x", "request_changes", "", Full},
	} {
		refused(t, l, "invalid_review_tier_or_content",
			call("P:ab", bad.content, "rr", head, bad.tier, nil, bad.disposition, bad.reason))
	}
	for _, prior := range []*string{&empty, &unknown} {
		refused(t, l, "stale_or_missing_selected_review", call("P:ab", "x", "rr", head, Full, prior, "approved", ""))
	}
	refused(t, l, "missing_valid_predecessor_review", call("P:ab", "x", "rr", head, Targeted, nil, "approved", ""))
	refused(t, l, "unsupported_fixture_encoding", call("P:ab", "π", "rr", head, Full, nil, "approved", ""))

	first := must(l.Qualify("P:ab", "text", "rr", head, Full, nil, "approved", ""))
	proposalDigest, scope := must(Digest(l.proposals["D@1"])), l.scopeHeads["D@1"][0]
	policy := `[["D@1","` + proposalDigest + `","` + scope + `"]]`
	artifact := hand(`{"id":"P:ab","occurrences":["a","b"],"profile":"P","source":"S"}`)
	binding := hand(`{"artifact":"` + artifact + `","occurrences":[["a",` + policy + `],["b",` + policy + `]],"source_digest":"` + l.sourceDigest + `"}`)
	want := hand(`{"artifact":"P:ab","binding":"` + binding + `","content":"text","disposition":"approved","prior":null,"reason":"","reviewer":"rr","snapshot":"` + head + `","tier":3,"transitions":[]}`)
	if first != want {
		t.Fatalf("review digest %s", first)
	}
	refused(t, l, "stale_or_missing_selected_review", call("P:ab", "new", "rr", head, Full, nil, "approved", ""))
	rejected := must(l.Qualify("P:ab", "text", "rr", head, Full, &first, "rejected", "finding"))
	refused(t, l, "stale_or_missing_selected_review", call("P:ab", "new", "rr", head, Full, &first, "approved", ""))
	refused(t, l, "missing_valid_predecessor_review", call("P:ab", "new", "rr", head, Targeted, &rejected, "approved", ""))
	prior := rejected
	third := must(l.Qualify("P:ab", "new", "rr", head, Full, &prior, "approved", ""))
	before := deep(l)
	prior = "forged"
	if deep(l) != before {
		t.Fatal("supplied prior aliases the stored review")
	}
	if l.reviewHeads["P:ab"] != third || len(l.reviews) != 3 || l.reviews[first].Disposition != "approved" {
		t.Fatal("history lost")
	}
}

func TestSelectedReviewChangeInvalidatesThePlan(t *testing.T) {
	l := based(t)
	first := must(qualify(l, "P:ab", "x", Full))
	q := accepted(t, l, "q1", "D@1")
	x := prepare(t, l, prop("D@2", "B", "D@1"), "a", "b")
	revised := must(qualify(l, "P:ab", "corrected", Full))
	refused(t, l, "stale_impact_plan", func() error { return second(l.Adopt(x.plan, x.materiality, "steward", l.head, q)) })
	old := must(l.ImpactReport(x.plan, ""))
	fresh := must(l.PreviewImpact("D@2", x.scope, l.head, true))
	if *old.AffectedArtifacts[0].PriorSelectedReview != first || *fresh.PriorReviews[0].Review != revised ||
		old.Status != "historical_or_stale" {
		t.Fatal("plan does not bind the selected review")
	}
}

func TestRenderingReviewerIsNotAnAdoptingAuthority(t *testing.T) {
	var extra []Grant
	for _, r := range []string{"r1", "r2", "r3"} {
		extra = append(extra, Grant{r, "rendering_reviewer", []string{"P"}, []string{"S"}, true})
	}
	l := based(t, extra...) // D@1: r1 scope, r2 materiality
	approve := func(reviewer, artifact string, tier int) func() error {
		return func() error {
			var prior *string
			if s, found := l.reviewHeads[artifact]; found {
				prior = &s
			}
			return second(l.Qualify(artifact, "x", reviewer, l.head, tier, prior, "approved", ""))
		}
	}
	for _, who := range []string{"r1", "r2"} {
		refused(t, l, "independent_rendering_review_required", approve(who, "P:ab", Full))
	}
	must(qualify(l, "P:ab", "x", Full))
	// The successor drops b but keeps a; then drops the artifact altogether.
	q := accepted(t, l, "q1", "D@1")
	ok(t, l.Propose(prop("D@2", "A", "D@1")))
	scope := must(confirm(l, "D@2", "r3", nil, "c"))
	id := must(must(l.PreviewImpact("D@2", scope, l.head, true)).ID())
	must(l.Adopt(id, must(l.ConfirmMateriality(id, "r4", nil, nil)), "steward", l.head, q))
	// No policy now governs P:ab, yet the change's source authority stays excluded.
	refused(t, l, "independent_rendering_review_required", approve("r3", "P:ab", Full))
	// Independence applies to every approving tier, not only full review.
	for _, tier := range []int{Mechanical, Targeted} {
		refused(t, l, "independent_rendering_review_required", approve("r3", "P:ab", tier))
	}
	// Contributing a negative judgment is legitimate without independence.
	prior := l.reviewHeads["P:ab"]
	must(l.Qualify("P:ab", "x", "r3", l.head, Full, &prior, "rejected", "fixture"))
}

func TestHistoryWalkIsDependencySpecific(t *testing.T) {
	l := based(t)
	first := must(qualify(l, "P:ab", "x", Full))
	other := must(qualify(l, "P:c", "c", Full))
	refused(t, l, "missing_valid_predecessor_review", func() error { return second(qualify(l, "P:ab", "x", Targeted)) })

	succeed(t, l, "D@2", "B", "D@1", "a", "b")
	changed := l.head
	q := prop("Q@1", "Q", "")
	q.Profile = "Q"
	adoptNew(t, l, q, "", "a")
	style := prop("style", "s", "")
	style.Rule = "style"
	adoptNew(t, l, style, "", "c")
	refused(t, l, "review_tier_downgrade", func() error { return second(qualify(l, "P:ab", "x", Mechanical)) })
	targeted := must(qualify(l, "P:ab", "y", Targeted))
	got := l.reviews[targeted]
	if len(got.Transitions) != 1 || got.Transitions[0].Head != changed || *got.Prior != first {
		t.Fatalf("%+v", got)
	}
	// P:c was touched only by the style rule, once.
	if tier, history, err := l.minimumTier(l.artifacts["P:c"], other); err != nil || tier != Full || len(history) != 1 {
		t.Fatal(tier, history, err)
	}
}

func TestChangeThenRevertKeepsTheObligation(t *testing.T) {
	l := based(t)
	first := must(qualify(l, "P:ab", "x", Full))
	succeed(t, l, "D@2", "B", "D@1", "a", "b")
	succeed(t, l, "D@3", "A", "D@2", "a", "b")
	for _, tier := range []int{Mechanical, Targeted} {
		refused(t, l, "review_tier_downgrade", func() error { return second(qualify(l, "P:ab", "x", tier)) })
	}
	full := must(qualify(l, "P:ab", "x", Full))
	if got := l.reviews[full]; len(got.Transitions) != 2 || *got.Prior != first {
		t.Fatalf("%+v", got)
	}
}

func TestEquivalentChangeCarriesForwardOnlyUnchangedContent(t *testing.T) {
	l := based(t)
	must(qualify(l, "P:ab", "x", Full))
	succeed(t, l, "D@2", "A", "D@1", "a", "b")
	refused(t, l, "changed_content_cannot_carry_forward", func() error { return second(qualify(l, "P:ab", "y", Mechanical)) })
	must(qualify(l, "P:ab", "x", Mechanical))
}

func TestBlockAndResolutionAreBothInHistory(t *testing.T) {
	l := based(t)
	must(qualify(l, "P:ab", "x", Full))
	c := must(qualify(l, "P:c", "c", Full))
	f := block(t, l, "D@1", "a")
	ok(t, l.ResolveBlock(f, "steward", "r2", "warranted", l.Head(), "retained"))
	refused(t, l, "review_tier_downgrade", func() error { return second(qualify(l, "P:ab", "x", Targeted)) })
	full := must(qualify(l, "P:ab", "x", Full))
	want := []TransitionRef{{Head: *l.snapshots[l.head].Predecessor}, {Head: l.head}}
	if got := l.reviews[full].Transitions; !reflect.DeepEqual(got, want) {
		t.Fatalf("%+v", got)
	}
	if _, history, _ := l.minimumTier(l.artifacts["P:c"], c); len(history) != 0 {
		t.Fatal(history)
	}
}

func TestWithdrawalAndSuccessorAreEachInHistory(t *testing.T) {
	l := based(t)
	first := must(qualify(l, "P:ab", "x", Full))
	f := block(t, l, "D@1", "a", "b")
	ok(t, l.ResolveBlock(f, "steward", "r2", "withdraw", l.Head(), "withdrawn"))
	withdrawn := l.head
	q := accepted(t, l, "q1", "D@1")
	adoptNew(t, l, prop("D@2", "B", "D@1"), q, "a", "b")
	ok(t, l.ResolveBlock(f, "steward", "r2", "addressed", l.Head(), "resolved_by_successor"))
	tier, history, err := l.minimumTier(l.artifacts["P:ab"], first)
	if err != nil || tier != Full || len(history) != 4 || history[1] != (TransitionRef{Head: withdrawn}) {
		t.Fatal(tier, history, err)
	}
}

// The RFD 0002 section 10 cascade, built here rather than exported from Python.
func divineNames(t *testing.T) (*Ledger, []string) {
	t.Helper()
	ids := make([]string, 1000)
	for i := range ids {
		ids[i] = fmt.Sprintf("synthetic-%04d", i)
	}
	artifacts := []Artifact{}
	for _, p := range []string{"P", "Q"} {
		for i := range 250 {
			artifacts = append(artifacts, Artifact{passage(p, i), p, "S", ids[4*i : 4*i+4]})
		}
	}
	l := must(NewLedger(map[string][]string{"S": ids}, grants(renderer), artifacts))
	name := prop("Q@1", "Q-NAME", "")
	name.Profile = "Q"
	adoptOver(t, l, name, "", ids)
	return l, ids
}

func passage(profile string, i int) string { return fmt.Sprintf("%s:passage-%03d", profile, i) }

func passages(profile string, from, to int) []string {
	out := []string{}
	for i := from; i < to; i++ {
		out = append(out, passage(profile, i))
	}
	return out
}

func adoptOver(t *testing.T, l *Ledger, p Proposal, inquiry string, included []string) planned {
	t.Helper()
	ok(t, l.Propose(p))
	excluded := []string{}
	for _, o := range l.universes["S"] {
		if !slices.Contains(included, o) {
			excluded = append(excluded, o)
		}
	}
	scope := must(l.ConfirmScope(p.Ref, included, excluded, nil, "r1", nil))
	id := must(must(l.PreviewImpact(p.Ref, scope, l.Head(), true)).ID())
	m := must(l.ConfirmMateriality(id, "r2", nil, nil))
	must(l.Adopt(id, m, "steward", l.Head(), inquiry))
	return planned{scope, id, m}
}

func ids(rows []PlanTier, tier int) []string {
	out := []string{}
	for _, row := range rows {
		if row.Tier == tier {
			out = append(out, row.ID)
		}
	}
	return out
}

func TestDivineNameReviewsSurviveUnrelatedAdoptions(t *testing.T) {
	for _, c := range []struct {
		value string
		tier  int
	}{{"NAME-B", Targeted}, {"NAME-A", Mechanical}} {
		t.Run(c.value, func(t *testing.T) {
			l, occurrences := divineNames(t)
			adoptOver(t, l, prop("D@1", "NAME-A", ""), "", occurrences[:990])
			affected := passages("P", 0, 248)
			for _, a := range slices.Concat(passages("P", 0, 250), passages("Q", 0, 250)) {
				must(qualify(l, a, "text:"+a, Full))
			}
			q := accepted(t, l, "q1", "D@1")
			x := adoptOver(t, l, prop("D@2", c.value, "D@1"), q, occurrences[:990])
			changed := l.Head()
			plan := l.plans[x.plan]
			delta := []string{}
			for _, d := range plan.Delta {
				delta = append(delta, d.Occurrence)
			}
			if !slices.Equal(delta, occurrences[:990]) || !slices.Equal(ids(plan.Affected, c.tier), affected) ||
				len(plan.Affected) != 248 {
				t.Fatalf("delta %d affected %d", len(delta), len(plan.Affected))
			}
			other := prop("Q:style", "s", "")
			other.Profile, other.Rule = "Q", "style"
			adoptOver(t, l, other, "", occurrences[:4])
			excluded := prop("P:style", "s", "")
			excluded.Rule = "style"
			adoptOver(t, l, excluded, "", occurrences[999:])
			content := func(a string) string {
				if c.tier == Targeted {
					return "new:" + a
				}
				return "text:" + a
			}
			for _, a := range affected[1:] { // the first stays unreviewed
				got := l.reviews[must(qualify(l, a, content(a), c.tier))].Transitions
				if len(got) != 1 || got[0].Head != changed {
					t.Fatalf("%s: %+v", a, got)
				}
			}
			// A second relevant change composes into a full review.
			q2 := accepted(t, l, "q2", "D@2")
			adoptOver(t, l, prop("D@3", c.value, "D@2"), q2, occurrences[:990])
			refused(t, l, "review_tier_downgrade", func() error {
				return second(qualify(l, affected[0], content(affected[0]), Targeted))
			})
			must(qualify(l, affected[0], content(affected[0]), Full))
		})
	}
}

func TestDivineNameMixedScopeShift(t *testing.T) {
	l, occurrences := divineNames(t)
	adoptOver(t, l, prop("D@1", "NAME-A", ""), "", occurrences[:990])
	const rescoped, carried = "P:passage-000", "P:passage-001"
	for _, a := range []string{rescoped, carried} {
		must(qualify(l, a, "text", Full))
	}
	q := accepted(t, l, "q1", "D@1")
	x := adoptOver(t, l, prop("D@2", "NAME-A", "D@1"), q, occurrences[4:])
	plan := l.plans[x.plan]
	delta := []string{}
	for _, d := range plan.Delta {
		delta = append(delta, d.Occurrence)
	}
	full := []string{"P:passage-000", "P:passage-247", "P:passage-248", "P:passage-249"}
	if !slices.Equal(delta, occurrences) || len(plan.Affected) != 250 || !slices.Equal(ids(plan.Affected, Full), full) ||
		!slices.Equal(ids(plan.Affected, Mechanical), passages("P", 1, 247)) {
		t.Fatalf("delta %d affected %+v", len(delta), plan.Affected)
	}
	for i, o := range occurrences {
		want := []string{}
		if i >= 4 {
			want = []string{"D@2"}
		}
		if got := must(l.ResolveCurrent(l.Head(), "P", "S", o, "")); !slices.Equal(got, want) {
			t.Fatal(o, got)
		}
		if got := must(l.ResolveCurrent(l.Head(), "Q", "S", o, "")); !slices.Equal(got, []string{"Q@1"}) {
			t.Fatal(o, got)
		}
	}
	// Review gates follow the per-artifact tiers computed above.
	must(qualify(l, carried, "text", Mechanical))
	for _, tier := range []int{Mechanical, Targeted} {
		refused(t, l, "review_tier_downgrade", func() error { return second(qualify(l, rescoped, "text", tier)) })
	}
	must(qualify(l, rescoped, "text", Full))
}
