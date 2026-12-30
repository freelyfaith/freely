package decisions

// RFD 0002 §3.3 (T32-T35): lineage survival, settled scope and contextual
// independence. Expectations are worked out by hand from the RFD, as in
// ledger_test.go. The tests named "Attack" preserve defects the earlier
// reference accepted.

import (
	"reflect"
	"testing"
)

// world is the shared ledger (universe a, b, c; artifacts P:ab, P:c, Q:a) with
// six source reviewers r1-r6 and the renderer rr.
func world(t *testing.T, extra ...Grant) *Ledger {
	t.Helper()
	base := []Grant{g("r5", "source_reviewer"), g("r6", "source_reviewer"), renderer}
	return ledger(t, append(base, extra...)...)
}

func g(actor, role string) Grant { return Grant{actor, role, []string{"P", "Q"}, []string{"S"}, true} }

func contributor(actor string) Grant { return g(actor, "contributor") }

// planBy proposes, has scoper confirm scope and records a plan.
func planBy(t *testing.T, l *Ledger, p Proposal, scoper string, included ...string) (string, string) {
	t.Helper()
	ok(t, l.Propose(p))
	scope := must(confirm(l, p.Ref, scoper, nil, included...))
	return scope, preview(l, p.Ref, scope)
}

func preview(l *Ledger, ref, scope string) string {
	return must(must(l.PreviewImpact(ref, scope, l.Head(), true)).ID())
}

func previewErr(l *Ledger, ref, scope string) func() error {
	return func() error { return second(l.PreviewImpact(ref, scope, l.Head(), true)) }
}

func assess(l *Ledger, plan, reviewer string, tiers map[string]int) string {
	return must(l.ConfirmMateriality(plan, reviewer, tiers, nil))
}

func adoptErr(l *Ledger, plan, m, steward string) func() error {
	return func() error { return second(l.Adopt(plan, m, steward, l.Head(), "")) }
}

func reviewBy(l *Ledger, artifact, reviewer, disposition string) error {
	var prior *string
	if selected, found := l.reviewHeads[artifact]; found {
		prior = &selected
	}
	return second(l.Qualify(artifact, "x", reviewer, l.head, Full, prior, disposition, "fixture"))
}

func full() map[string]int { return map[string]int{"P:ab": Full} }

func TestAttackRenamedProposalKeepsConflictAndEscalation(t *testing.T) {
	for _, rejected := range []bool{false, true} {
		l := world(t)
		_, plan := planBy(t, l, prop("D@1", "A", ""), "r1", "a")
		high := assess(l, plan, "r1", full())
		low := assess(l, plan, "r2", nil)
		if rejected {
			ok(t, l.Dispose("D@1", "steward", "rejected", "fixture"))
		}
		_, again := planBy(t, l, prop("D@1-renamed", "A", ""), "r1", "a")
		if len(l.plans[again].InheritedMateriality) != 2 ||
			!reflect.DeepEqual(l.plans[again].Affected, []PlanTier{{"P:ab", Full}}) {
			t.Fatalf("escalation lost: %+v", l.plans[again])
		}
		m := assess(l, again, "r3", nil)
		refused(t, l, "conflicting_prior_materiality", adoptErr(l, again, m, "steward"))
		// The old conflict stays adjudicable even on a rejected proposal.
		must(l.AdjudicateMateriality(plan, high, []string{low, high}, "r4", "fixture"))
		must(l.Adopt(again, m, "steward", l.head, ""))
	}
}

func TestEscalationSurvivesSiblingsAndSuccessors(t *testing.T) {
	l := world(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	q := accepted(t, l, "q1", "D@1")
	_, plan := planBy(t, l, prop("D@2", "B", "D@1"), "r1", "a")
	assess(l, plan, "r2", full())
	ok(t, l.Dispose("D@2", "steward", "rejected", "fixture"))
	// A different value resubmitted by a different reviewer still inherits.
	_, again := planBy(t, l, prop("D@2b", "C", "D@1"), "r3", "a")
	if !reflect.DeepEqual(l.plans[again].Affected, []PlanTier{{"P:ab", Full}}) {
		t.Fatalf("%+v", l.plans[again])
	}
	refused(t, l, "invalid_tier_downgrade_or_coverage", func() error {
		return second(l.ConfirmMateriality(again, "r4", map[string]int{"P:ab": Targeted}, nil))
	})
	must(l.Adopt(again, assess(l, again, "r4", nil), "steward", l.head, q))
}

func TestDroppingTheMaterialFlagDoesNotDropTheEscalation(t *testing.T) {
	l := world(t)
	adoptNew(t, l, prop("D@0", "A", ""), "", "a")
	accepted(t, l, "q1", "D@0")
	flagged := prop("D@1", "B", "D@0")
	flagged.Material = true
	ok(t, l.Propose(flagged))
	ok(t, l.Dispose("D@1", "steward", "rejected", "fixture"))
	_, again := planBy(t, l, prop("D@1-again", "B", "D@0"), "r1", "a")
	if got := l.plans[again].Affected; !reflect.DeepEqual(got, []PlanTier{{"P:ab", Full}}) {
		t.Fatalf("flag dropped: %v", got)
	}

	// A flagged proposal scoped elsewhere, or determined distinct, does not bind.
	l = world(t)
	adoptNew(t, l, prop("D@0", "A", ""), "", "a")
	accepted(t, l, "q1", "D@0")
	flagged = prop("flagged", "C", "")
	flagged.Material = true
	ok(t, l.Propose(flagged))
	must(confirm(l, "flagged", "r2", nil, "c"))
	scope, plan := planBy(t, l, prop("D@1", "B", "D@0"), "r1", "a")
	expect := func(id string, tier int) {
		t.Helper()
		if got := l.plans[id].Affected; !reflect.DeepEqual(got, []PlanTier{{"P:ab", tier}}) {
			t.Fatalf("want %d, got %v", tier, got)
		}
	}
	expect(plan, Targeted)
	must(confirm(l, "flagged", "r4", nil, "a")) // competing, and one reading overlaps
	expect(preview(l, "D@1", scope), Full)
	must(l.DetermineDistinct("D@1", "flagged", "r3", "different"))
	expect(preview(l, "D@1", scope), Targeted)
}

func TestHonouredEscalationAndUnrelatedWorkAreUnaffected(t *testing.T) {
	l := world(t)
	_, plan := planBy(t, l, prop("D@1", "A", ""), "r1", "a")
	must(l.Adopt(plan, assess(l, plan, "r2", full()), "steward", l.head, ""))
	accepted(t, l, "q1", "D@1")
	_, next := planBy(t, l, prop("D@2", "B", "D@1"), "r1", "a")
	if !reflect.DeepEqual(l.plans[next].Affected, []PlanTier{{"P:ab", Targeted}}) {
		t.Fatalf("adopted member's escalation re-inherited: %+v", l.plans[next])
	}
	assess(l, next, "r3", full())
	style := prop("style", "A", "")
	style.Rule = "style"
	other := prop("Q@1", "A", "")
	other.Profile = "Q"
	for _, c := range []struct {
		p        Proposal
		occurs   string
		affected []PlanTier
	}{
		{style, "a", []PlanTier{{"P:ab", Full}}},
		{other, "a", []PlanTier{{"Q:a", Full}}},
		{prop("elsewhere", "B", ""), "c", []PlanTier{{"P:c", Full}}}, // same key, no overlap
	} {
		_, id := planBy(t, l, c.p, "r4", c.occurs)
		if len(l.plans[id].InheritedMateriality) != 0 || !reflect.DeepEqual(l.plans[id].Affected, c.affected) {
			t.Fatalf("%s inherited: %+v", c.p.Ref, l.plans[id])
		}
	}
}

func TestUnresolvedAndCompetingScopeSurviveANewRef(t *testing.T) {
	l := world(t)
	ok(t, l.Propose(prop("D@1", "A", "")))
	must(l.ConfirmScope("D@1", nil, []string{"b", "c"}, []string{"a"}, "r1", nil))
	ok(t, l.Dispose("D@1", "steward", "rejected", "fixture"))
	ok(t, l.Propose(prop("D@1b", "A", "")))
	scope := must(confirm(l, "D@1b", "r2", nil, "a"))
	refused(t, l, "unresolved_lineage_scope", previewErr(l, "D@1b", scope))
	// An occurrence the member left open but this proposal does not include is free.
	ok(t, l.Propose(prop("free", "A", "")))
	preview(l, "free", must(confirm(l, "free", "r3", nil, "c")))

	l = world(t)
	ok(t, l.Propose(prop("D@1", "A", "")))
	must(confirm(l, "D@1", "r1", nil, "a"))
	must(confirm(l, "D@1", "r2", nil))
	_, plan := planBy(t, l, prop("D@1b", "A", ""), "r3", "a")
	m := assess(l, plan, "r3", nil)
	refused(t, l, "conflicting_prior_scope", adoptErr(l, plan, m, "steward"))
}

func TestBlockSurvivesAndReachesLaterSuccessors(t *testing.T) {
	l := based(t)
	f := block(t, l, "D@1", "a")
	succeed(t, l, "D@2", "B", "D@1", "a", "b")
	q := accepted(t, l, "q2", "D@2")
	refused(t, l, "unresolved_blocking_finding", func() error {
		reviewer := "r3"
		return l.Consider(q, "steward", "retained", "r", &reviewer)
	})
	x := prepare(t, l, prop("D@3", "C", "D@2"), "a", "b")
	must(l.Adopt(x.plan, x.materiality, "steward", l.head, q))
	refused(t, l, "blocking_finding", func() error { return second(l.ResolveCurrent(l.head, "P", "S", "a", "")) })
	ok(t, l.ResolveBlock(f, "steward", "r3", "r", l.head, "resolved_by_successor"))
}

// settle has r1 and r2 disagree about b and r3 select r1's partition.
func settle(t *testing.T, l *Ledger) (string, string, string) {
	t.Helper()
	ok(t, l.Propose(prop("D@1", "A", "")))
	a := must(confirm(l, "D@1", "r1", nil, "a"))
	b := must(confirm(l, "D@1", "r2", nil, "a", "b"))
	must(l.AdjudicateScope("D@1", a, []string{a, b}, "r3", "fixture"))
	views := must(l.ScopeSettlements("D@1"))
	if len(views) != 1 || !views[0].Live || !reflect.DeepEqual(views[0].Contested, []Contested{{"b", "excluded"}}) {
		t.Fatalf("settlement %+v", views)
	}
	return a, b, views[0].ID
}

func TestAttackSettledScopeCannotBeReversed(t *testing.T) {
	l := world(t)
	a, _, _ := settle(t, l)
	reclassify := func(ref, reviewer string, replaces *string) func() error {
		return func() error { return second(confirm(l, ref, reviewer, replaces, "a", "b")) }
	}
	refused(t, l, "settled_scope_conflict", reclassify("D@1", "r1", &a))
	refused(t, l, "settled_scope_conflict", reclassify("D@1", "r4", nil))
	ok(t, l.Propose(prop("D@1b", "B", "")))
	refused(t, l, "settled_scope_conflict", reclassify("D@1b", "r4", nil))
	ok(t, l.Dispose("D@1", "steward", "rejected", "fixture"))
	refused(t, l, "settled_scope_conflict", reclassify("D@1b", "r4", nil))
	must(confirm(l, "D@1", "r1", &a, "a", "c")) // c was never contested
	// Unrelated rule and profile are not locked.
	style := prop("style", "A", "")
	style.Rule = "style"
	other := prop("Q@1", "A", "")
	other.Profile = "Q"
	for _, p := range []Proposal{style, other} {
		ok(t, l.Propose(p))
		must(confirm(l, p.Ref, "r4", nil, "a", "b"))
	}
	must(l.DetermineDistinct("D@1b", "D@1", "r4", "materially different"))
	must(confirm(l, "D@1b", "r5", nil, "a", "b"))
}

func TestScopeConfirmedBeforeSettlementCannotBePlanned(t *testing.T) {
	l := world(t)
	ok(t, l.Propose(prop("early", "A", "")))
	early := must(confirm(l, "early", "r4", nil, "a", "b"))
	settle(t, l)
	refused(t, l, "settled_scope_conflict", previewErr(l, "early", early))
}

func TestAuthorizedReopeningRestoresTheConflict(t *testing.T) {
	l := world(t)
	a, b, id := settle(t, l)
	reopen := func(settlement, steward, reviewer, reason string) func() error {
		return func() error { return l.ReopenScopeSettlement(settlement, steward, reviewer, reason) }
	}
	refused(t, l, "unknown_settlement", reopen("absent", "steward", "r4", "r"))
	refused(t, l, "unauthorized:steward", reopen(id, "agent", "r4", "r"))
	refused(t, l, "unauthorized:source_reviewer", reopen(id, "steward", "steward", "r"))
	refused(t, l, "invalid_reopening", reopen(id, "steward", "r4", " "))
	refused(t, l, "independent_reconsideration_required", reopen(id, "steward", "r2", "r"))
	ok(t, l.ReopenScopeSettlement(id, "steward", "r4", "new evidence"))
	refused(t, l, "invalid_reopening", reopen(id, "steward", "r4", "r"))
	refused(t, l, "conflicting_scope", previewErr(l, "D@1", a))
	for _, involved := range []string{"r1", "r2", "r3", "r4"} {
		refused(t, l, "independent_adjudication_required", func() error {
			return second(l.AdjudicateScope("D@1", b, []string{a, b}, involved, "r"))
		})
	}
	must(l.AdjudicateScope("D@1", b, []string{a, b}, "r5", "fresh"))
	if views := must(l.ScopeSettlements("D@1")); len(views) != 2 || views[0].Live || !views[1].Live {
		t.Fatalf("history not retained: %+v", views)
	}
	plan := preview(l, "D@1", b)
	must(l.Adopt(plan, assess(l, plan, "r1", nil), "steward", l.head, ""))
}

func TestDistinctnessReleasesOnlyWhatItNames(t *testing.T) {
	l := world(t, contributor("human"), g("human", "source_reviewer"))
	_, plan := planBy(t, l, prop("D@1", "A", ""), "r1", "a")
	assess(l, plan, "r1", full())
	scope, other := planBy(t, l, prop("other", "B", ""), "r2", "a")
	ok(t, l.Propose(prop("same", "A", "")))
	ok(t, l.Propose(prop("next", "B", "D@1")))
	mine := prop("mine", "C", "")
	mine.Author = "human"
	ok(t, l.Propose(mine))
	distinct := func(ref, prior, reviewer, reason string) func() error {
		return func() error { return second(l.DetermineDistinct(ref, prior, reviewer, reason)) }
	}
	refused(t, l, "invalid_distinctness", distinct("same", "D@1", "r3", "r"))
	refused(t, l, "invalid_distinctness", distinct("next", "D@1", "r3", "r"))
	refused(t, l, "invalid_distinctness", distinct("D@1", "next", "r3", "r"))
	refused(t, l, "invalid_distinctness", distinct("other", "D@1", "r3", " "))
	refused(t, l, "unauthorized:source_reviewer", distinct("other", "D@1", "steward", "r"))
	refused(t, l, "independent_distinctness_required", distinct("other", "D@1", "r1", "r"))
	refused(t, l, "independent_distinctness_required", distinct("D@1", "other", "r1", "r"))
	refused(t, l, "independent_distinctness_required", distinct("mine", "D@1", "human", "r"))
	record := must(l.DetermineDistinct("other", "D@1", "r3", "different"))
	refused(t, l, "duplicate_distinctness", distinct("D@1", "other", "r4", "r"))
	refused(t, l, "stale_impact_plan", func() error { return second(l.ConfirmMateriality(other, "r2", nil, nil)) })
	fresh := preview(l, "other", scope)
	if p := l.plans[fresh]; len(p.InheritedMateriality) != 0 || !reflect.DeepEqual(p.Distinctness, []string{record}) {
		t.Fatalf("%+v", p)
	}
	report := must(l.ImpactReport(fresh, ""))
	want := []ReportDistinct{{record, Distinctness{"other", "D@1", "r3", "different"}}}
	if !reflect.DeepEqual(report.Distinctness, want) {
		t.Fatalf("%+v", report.Distinctness)
	}
	must(l.Adopt(fresh, assess(l, fresh, "r2", nil), "steward", l.head, ""))
}

func TestDistinctnessCannotWipeOwnEscalation(t *testing.T) {
	l := world(t)
	adoptNew(t, l, prop("D@0", "A", ""), "", "a")
	scope, plan := planBy(t, l, prop("D@1", "B", "D@0"), "r1", "a")
	assess(l, plan, "r1", full())
	ok(t, l.Propose(prop("noise", "C", "")))
	must(l.DetermineDistinct("D@1", "noise", "r3", "fixture"))
	if got := l.plans[preview(l, "D@1", scope)].Affected; !reflect.DeepEqual(got, []PlanTier{{"P:ab", Full}}) {
		t.Fatalf("own escalation wiped: %v", got)
	}
}

func TestAttackOverruledAndInheritedAuthorsCannotAdopt(t *testing.T) {
	var extra []Grant
	for _, r := range []string{"r1", "r2", "r3", "r4", "r5"} {
		extra = append(extra, g(r, "steward"))
	}
	l := world(t, extra...)
	ok(t, l.Propose(prop("D@1", "A", "")))
	a := must(confirm(l, "D@1", "r1", nil, "a"))
	b := must(confirm(l, "D@1", "r2", nil, "a", "b"))
	must(l.AdjudicateScope("D@1", a, []string{a, b}, "r3", "fixture"))
	plan := preview(l, "D@1", a)
	low := assess(l, plan, "r4", nil)
	high := assess(l, plan, "r2", full())
	must(l.AdjudicateMateriality(plan, high, []string{low, high}, "r5", "fixture"))
	for _, who := range []string{"r1", "r2", "r3", "r4", "r5"} { // r4 authored only the overruled judgment
		refused(t, l, "independent_materiality_required", adoptErr(l, plan, high, who))
	}
	// The same authorities stay excluded on a renamed copy that inherits them.
	_, again := planBy(t, l, prop("D@1b", "A", ""), "r6", "a")
	m := assess(l, again, "r6", nil)
	for _, who := range []string{"r1", "r2", "r3", "r4", "r5"} {
		refused(t, l, "independent_materiality_required", adoptErr(l, again, m, who))
	}
	must(l.Adopt(again, m, "steward", l.head, ""))
}

func TestCountedSourceJudgmentsAreNotTheAuthors(t *testing.T) {
	human := []Grant{contributor("human"), g("human", "source_reviewer")}
	mine := func(ref, value string) Proposal {
		p := prop(ref, value, "")
		p.Author = "human"
		return p
	}
	l := world(t, human...)
	_, plan := planBy(t, l, mine("D@1", "A"), "human", "a")
	m := assess(l, plan, "r2", nil)
	refused(t, l, "independent_source_confirmation_required", adoptErr(l, plan, m, "steward"))
	// A reworded copy under another author is still the same lineage.
	_, copied := planBy(t, l, prop("D@1-copy", "A ", ""), "human", "a")
	cm := assess(l, copied, "r3", nil)
	refused(t, l, "independent_source_confirmation_required", adoptErr(l, copied, cm, "steward"))

	// An independent adjudicator selecting the author's judgment counts.
	l = world(t, human...)
	ok(t, l.Propose(mine("D@1", "A")))
	a := must(confirm(l, "D@1", "human", nil, "a"))
	b := must(confirm(l, "D@1", "r2", nil))
	must(l.AdjudicateScope("D@1", a, []string{a, b}, "r3", "fixture"))
	id := preview(l, "D@1", a)
	must(l.Adopt(id, assess(l, id, "r1", nil), "steward", l.head, ""))

	// Replacing the adjudicated record loses that independent selection.
	l = world(t, human...)
	ok(t, l.Propose(mine("D@1", "A")))
	a = must(confirm(l, "D@1", "human", nil, "a"))
	b = must(confirm(l, "D@1", "r2", nil))
	must(l.AdjudicateScope("D@1", a, []string{a, b}, "r3", "fixture"))
	wider := must(confirm(l, "D@1", "human", &a, "a", "b"))
	id = preview(l, "D@1", wider)
	refused(t, l, "independent_source_confirmation_required", adoptErr(l, id, assess(l, id, "r1", nil), "steward"))
}

func TestAttackRejectionDoesNotResetExcludedAuthority(t *testing.T) {
	l := world(t, g("r2", "rendering_reviewer"))
	adoptNew(t, l, prop("D@1", "A", ""), "", "a", "b") // r1 scope, r2 materiality
	succeed(t, l, "D@2", "B", "D@1", "a", "b")
	succeed(t, l, "D@3", "C", "D@2", "a", "b")
	approve := func() error { return reviewBy(l, "P:ab", "r2", "approved") }
	refused(t, l, "independent_rendering_review_required", approve)
	for _, negative := range []string{"rejected", "request_changes", "deferred"} {
		ok(t, reviewBy(l, "P:ab", "r2", negative)) // contributing needs no independence
		refused(t, l, "independent_rendering_review_required", approve)
	}
}

func TestAdoptionAndRetentionDisqualifyRendering(t *testing.T) {
	l := world(t, g("steward", "rendering_reviewer"), g("s2", "steward"), g("s2", "rendering_reviewer"),
		g("r3", "rendering_reviewer"))
	adoptNew(t, l, prop("D@1", "A", ""), "", "a", "b")
	refused(t, l, "independent_rendering_review_required", func() error { return reviewBy(l, "P:ab", "steward", "approved") })
	q := accepted(t, l, "q1", "D@1")
	ok(t, reviewBy(l, "P:ab", "s2", "approved"))
	ok(t, reviewBy(l, "P:ab", "r3", "approved"))
	reviewer := "r3"
	ok(t, l.Consider(q, "s2", "retained", "r", &reviewer))
	for _, who := range []string{"s2", "r3"} {
		refused(t, l, "independent_rendering_review_required", func() error { return reviewBy(l, "P:ab", who, "approved") })
	}
}

func TestQualifiedParticipantsStayEligibleElsewhere(t *testing.T) {
	l := world(t, g("r1", "rendering_reviewer"), g("r2", "rendering_reviewer"), g("r4", "rendering_reviewer"))
	adoptNew(t, l, prop("D@1", "A", ""), "", "a", "b")
	other := prop("Q@1", "A", "")
	other.Profile = "Q"
	_, plan := planBy(t, l, other, "r2", "a")
	must(l.Adopt(plan, assess(l, plan, "r3", nil), "steward", l.head, ""))
	ok(t, reviewBy(l, "Q:a", "r1", "approved")) // judged only profile P
	ok(t, reviewBy(l, "P:c", "r1", "approved")) // nothing has governed c
	ok(t, reviewBy(l, "P:ab", "r4", "rejected"))
	ok(t, reviewBy(l, "P:ab", "r4", "approved")) // rejecting is not an exclusion
	// A materially different proposal stops contributing once determined distinct.
	ok(t, l.Propose(prop("alt", "B", "")))
	must(confirm(l, "alt", "r4", nil, "a"))
	refused(t, l, "independent_rendering_review_required", func() error { return reviewBy(l, "P:ab", "r4", "approved") })
	must(l.DetermineDistinct("alt", "D@1", "r5", "different"))
	ok(t, reviewBy(l, "P:ab", "r4", "approved"))
}

func TestAdjudicatorsAndBlockAndRetentionRoles(t *testing.T) {
	l := world(t, contributor("human"), g("human", "source_reviewer"), g("s2", "steward"),
		g("s2", "source_reviewer"), g("r2", "steward"))
	p := prop("D@1", "A", "")
	p.Author = "human"
	_, plan := planBy(t, l, p, "r1", "a")
	must(l.Adopt(plan, assess(l, plan, "r3", nil), "s2", l.head, ""))
	q := accepted(t, l, "q1", "D@1")
	retain := func(steward, reviewer string) func() error {
		return func() error { return l.Consider(q, steward, "retained", "r", &reviewer) }
	}
	for _, who := range []string{"human", "s2"} { // the author and the adopting steward
		refused(t, l, "independent_retention_review_required", retain("steward", who))
	}
	finding := must(l.ReportBlock("D@1", []string{"a"}, "r2", "r", l.head))
	resolve := func(steward, reviewer string) func() error {
		return func() error { return l.ResolveBlock(finding, steward, reviewer, "r", l.head, "retained") }
	}
	refused(t, l, "independent_block_review_required", resolve("steward", "human"))
	refused(t, l, "independent_block_review_required", resolve("steward", "r2"))
	refused(t, l, "independent_block_disposition_required", resolve("r2", "r4"))
	ok(t, resolve("steward", "r4")())
	refused(t, l, "independent_retention_disposition_required", retain("r2", "r4"))
	ok(t, retain("steward", "r1")()) // having confirmed the original scope is allowed

	succeed(t, l, "D@2", "B", "D@1", "a")
	ok(t, l.Propose(prop("D@3", "C", "D@2")))
	a := must(confirm(l, "D@3", "r5", nil, "a"))
	b := must(confirm(l, "D@3", "r6", nil, "a", "b"))
	for _, involved := range []string{"r1", "r2", "r3", "r4"} {
		refused(t, l, "independent_adjudication_required", func() error {
			return second(l.AdjudicateScope("D@3", a, []string{a, b}, involved, "r"))
		})
	}
}
