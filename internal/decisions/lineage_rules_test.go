package decisions

// RFD 0002 §3.3: one named test per rule that no other test would miss, and the
// incomparable-judgment case (T33). Expectations are worked out from the RFD.

import (
	"reflect"
	"testing"
)

func TestIncomparableJudgmentsAreResolvableOnStaleAndRejectedPlans(t *testing.T) {
	for _, rejected := range []bool{false, true} {
		l := world(t)
		adoptNew(t, l, prop("D@0", "A", ""), "", "a", "c")
		q := accepted(t, l, "q1", "D@0")
		_, plan := planBy(t, l, prop("D@1", "B", "D@0"), "r1", "a", "c")
		x := assess(l, plan, "r3", map[string]int{"P:ab": Full, "P:c": Targeted})
		y := assess(l, plan, "r4", map[string]int{"P:ab": Targeted, "P:c": Full})
		both := []string{x, y}
		if rejected {
			ok(t, l.Dispose("D@1", "steward", "rejected", "fixture"))
		} else {
			other := prop("Q@1", "A", "")
			other.Profile = "Q"
			adoptNew(t, l, other, "", "a")
		}
		top := map[string]int{"P:ab": Full, "P:c": Full}
		adj := func(selected *string, expected []string, tiers map[string]int, reviewer, reason string) func() error {
			return func() error {
				return second(l.AdjudicateMaterialityAt(plan, selected, expected, tiers, reviewer, reason))
			}
		}
		for _, selected := range both {
			refused(t, l, "invalid_tier_downgrade_or_coverage", adj(&selected, both, nil, "r5", "r"))
		}
		for _, low := range []map[string]int{{"P:ab": Full, "P:c": Targeted}, {"P:ab": Full},
			{"P:ab": Full, "P:c": Full, "Q:a": Full}, {"P:ab": Full, "P:c": 4}} {
			refused(t, l, "invalid_tier_downgrade_or_coverage", adj(nil, both, low, "r5", "r"))
		}
		refused(t, l, "unknown_plan_or_judgment", adj(nil, both, nil, "r5", "r"))
		refused(t, l, "stale_or_invalid_conflict", adj(&x, both, top, "r5", "r"))
		refused(t, l, "stale_or_invalid_conflict", adj(nil, both[:1], top, "r5", "r"))
		refused(t, l, "independent_adjudication_required", adj(nil, both, top, "r3", "r"))
		refused(t, l, "independent_adjudication_required", adj(nil, both, top, "r5", " "))
		id := must(l.AdjudicateMaterialityAt(plan, nil, both, top, "r5", "synthetic maximum"))
		if !reflect.DeepEqual(l.materialityHeads[plan], []string{id}) || !l.adjudicates(id) {
			t.Fatalf("not resolved: %v", l.materialityHeads[plan])
		}
		_, again := planBy(t, l, prop("D@1b", "B", "D@0"), "r6", "a", "c")
		if got := l.plans[again].Affected; !reflect.DeepEqual(got, []PlanTier{{"P:ab", Full}, {"P:c", Full}}) {
			t.Fatalf("tiers not inherited: %v", got)
		}
		must(l.Adopt(again, assess(l, again, "r6", nil), "steward", l.head, q))
	}
}

func settledBy(t *testing.T, l *Ledger, author, scoper string) (string, string) {
	t.Helper()
	p := prop("D@1", "A", "")
	p.Author = author
	ok(t, l.Propose(p))
	a := must(confirm(l, "D@1", scoper, nil, "a"))
	b := must(confirm(l, "D@1", "r2", nil, "a", "b"))
	must(l.AdjudicateScope("D@1", a, []string{a, b}, "r3", "fixture"))
	return a, must(l.ScopeSettlements("D@1"))[0].ID
}

func TestReopeningDiscardsTheIndependentSelection(t *testing.T) {
	l := world(t)
	a, id := settledBy(t, l, "agent", "r1")
	if !l.adjudicates(a) {
		t.Fatal("selection not recorded")
	}
	ok(t, l.ReopenScopeSettlement(id, "steward", "r4", "fixture"))
	if l.adjudicates(a) {
		t.Fatal("selection kept after reopening")
	}
}

func TestAuthorCannotReviewAReopening(t *testing.T) {
	l := world(t, contributor("human"), g("human", "source_reviewer"))
	_, id := settledBy(t, l, "human", "r1")
	refused(t, l, "independent_reconsideration_required", func() error {
		return l.ReopenScopeSettlement(id, "steward", "human", "r")
	})
}

func TestAuthorizingStewardCannotReviewTheirOwnReopening(t *testing.T) {
	l := world(t, g("both", "steward"), g("both", "source_reviewer"))
	_, id := settledBy(t, l, "agent", "r1")
	refused(t, l, "independent_reconsideration_required", func() error {
		return l.ReopenScopeSettlement(id, "both", "both", "r")
	})
}

func TestAdjudicationCannotSelectAgainstASettlement(t *testing.T) {
	l := world(t)
	ok(t, l.Propose(prop("D@1b", "A", "")))
	narrow := must(confirm(l, "D@1b", "r4", nil))
	wide := must(confirm(l, "D@1b", "r5", nil, "a"))
	ok(t, l.Propose(prop("D@1", "A", "")))
	a := must(confirm(l, "D@1", "r1", nil, "a"))
	b := must(confirm(l, "D@1", "r2", nil))
	must(l.AdjudicateScope("D@1", a, []string{a, b}, "r3", "fixture"))
	refused(t, l, "settled_scope_conflict", func() error {
		return second(l.AdjudicateScope("D@1b", narrow, []string{narrow, wide}, "r6", "r"))
	})
	must(l.AdjudicateScope("D@1b", wide, []string{narrow, wide}, "r6", "r"))
}

func TestJudgingARestatementBarsDeterminingDistinctness(t *testing.T) {
	for _, c := range [][2]string{{"copy-of-prior", "A"}, {"copy-of-ref", "B"}} {
		l := world(t)
		ok(t, l.Propose(prop("D@1", "A", "")))
		ok(t, l.Propose(prop("other", "B", "")))
		ok(t, l.Propose(prop(c[0], c[1], "")))
		must(confirm(l, c[0], "r4", nil, "a"))
		refused(t, l, "independent_distinctness_required", func() error {
			return second(l.DetermineDistinct("other", "D@1", "r4", "r"))
		})
		must(l.DetermineDistinct("other", "D@1", "r5", "r"))
	}
}

func TestWhitespaceIsNotAMaterialDifference(t *testing.T) {
	l := world(t)
	ok(t, l.Propose(prop("D@1", "use A here", "")))
	distinct := func(ref, prior, reviewer string) func() error {
		return func() error { return second(l.DetermineDistinct(ref, prior, reviewer, "r")) }
	}
	for _, c := range [][2]string{{"padded", "  use A here "}, {"spaced", "use   A\there\x1c"}} {
		ok(t, l.Propose(prop(c[0], c[1], "")))
		refused(t, l, "invalid_distinctness", distinct(c[0], "D@1", "r4"))
	}
	ok(t, l.Propose(prop("cased", "use a here", "")))
	ok(t, distinct("cased", "D@1", "r4")())
	// A restatement differing only in spacing still carries its participants.
	ok(t, l.Propose(prop("other", "B", "")))
	must(confirm(l, "padded", "r5", nil, "a"))
	refused(t, l, "independent_distinctness_required", distinct("other", "D@1", "r5"))
}

func TestRenderingIndependenceFollowsHistoryAfterThePolicyIsRemoved(t *testing.T) {
	l := world(t, g("r2", "rendering_reviewer"), g("r4", "rendering_reviewer"))
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	succeed(t, l, "D@2", "B", "D@1")
	succeed(t, l, "D@3", "C", "D@2")
	if got := must(l.ResolveCurrent(l.Head(), "P", "S", "a", "")); len(got) != 0 {
		t.Fatalf("policy still effective: %+v", got)
	}
	refused(t, l, "independent_rendering_review_required", func() error { return reviewBy(l, "P:ab", "r2", "approved") })
	ok(t, reviewBy(l, "P:ab", "r4", "approved"))
}
