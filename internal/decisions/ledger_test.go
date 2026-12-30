package decisions

// Expectations here are worked out by hand from RFD 0002 and are deliberately
// not exported from the Python reference (that comparison is `trace-check`).

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"reflect"
	"slices"
	"strconv"
	"strings"
	"testing"
)

func hand(s string) string {
	sum := sha256.Sum256([]byte(s))
	return hex.EncodeToString(sum[:])
}

func must[T any](v T, err error) T {
	if err != nil {
		panic(err)
	}
	return v
}

func ok(t *testing.T, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
}

func grants(extra ...Grant) []Grant {
	both := []string{"P", "Q"}
	g := func(actor, role string, human bool) Grant { return Grant{actor, role, both, []string{"S"}, human} }
	return append([]Grant{
		g("agent", "contributor", false), g("agent", "steward", false), g("agent", "source_reviewer", false),
		g("steward", "steward", true), g("r1", "source_reviewer", true), g("r2", "source_reviewer", true),
		g("r3", "source_reviewer", true), g("r4", "source_reviewer", true),
	}, extra...)
}

// P:ab covers two occurrences, P:c one; Q:a is another profile.
func ledger(t *testing.T, extra ...Grant) *Ledger {
	t.Helper()
	l, err := NewLedger(map[string][]string{"S": {"c", "a", "b"}}, grants(extra...), []Artifact{
		{"P:ab", "P", "S", []string{"b", "a"}}, {"P:c", "P", "S", []string{"c"}}, {"Q:a", "Q", "S", []string{"a"}},
	})
	ok(t, err)
	return l
}

func prop(ref, value, parent string) Proposal {
	p := Proposal{Ref: ref, Profile: "P", Source: "S", Rule: "term", Value: value, Rationale: "fixture", Author: "agent"}
	if parent != "" {
		p.Supersedes = &parent
	}
	return p
}

func confirm(l *Ledger, ref, reviewer string, replaces *string, included ...string) (string, error) {
	excluded := []string{}
	for _, o := range []string{"a", "b", "c"} {
		if !contains(included, o) {
			excluded = append(excluded, o)
		}
	}
	return l.ConfirmScope(ref, included, excluded, nil, reviewer, replaces)
}

type planned struct {
	scope, plan, materiality string
}

// prepare proposes, has r1 confirm scope, previews and has r2 confirm materiality.
func prepare(t *testing.T, l *Ledger, p Proposal, included ...string) planned {
	t.Helper()
	ok(t, l.Propose(p))
	scope := must(confirm(l, p.Ref, "r1", nil, included...))
	plan := must(l.PreviewImpact(p.Ref, scope, l.Head(), true))
	id := must(plan.ID())
	return planned{scope, id, must(l.ConfirmMateriality(id, "r2", nil, nil))}
}

func adoptNew(t *testing.T, l *Ledger, p Proposal, inquiry string, included ...string) planned {
	t.Helper()
	x := prepare(t, l, p, included...)
	must(l.Adopt(x.plan, x.materiality, "steward", l.Head(), inquiry))
	return x
}

func accepted(t *testing.T, l *Ledger, id, target string) string {
	t.Helper()
	must(l.Request(id, target, "reopen "+id, "agent"))
	ok(t, l.Consider(id, "steward", "accepted", "fixture", nil))
	return id
}

// deep renders a value following every pointer, so a change behind a stored
// pointer shows. fmt's %v would print only the unchanged address.
func deep(v any) string {
	var b strings.Builder
	var walk func(reflect.Value)
	walk = func(v reflect.Value) {
		switch v.Kind() {
		case reflect.Pointer, reflect.Interface:
			if v.IsNil() {
				b.WriteString("nil")
				return
			}
			b.WriteByte('&')
			walk(v.Elem())
		case reflect.Struct:
			b.WriteByte('{')
			for i := range v.NumField() {
				b.WriteString(v.Type().Field(i).Name + ":")
				walk(v.Field(i))
				b.WriteByte(' ')
			}
			b.WriteByte('}')
		case reflect.Slice, reflect.Array:
			b.WriteByte('[')
			for i := range v.Len() {
				walk(v.Index(i))
				b.WriteByte(' ')
			}
			b.WriteByte(']')
		case reflect.Map:
			entries := []string{}
			for it := v.MapRange(); it.Next(); {
				outer := b
				b = strings.Builder{}
				walk(it.Key())
				b.WriteByte(':')
				walk(it.Value())
				entries = append(entries, b.String())
				b = outer
			}
			slices.Sort(entries)
			b.WriteString("map" + strings.Join(entries, " "))
		case reflect.String:
			b.WriteString(strconv.Quote(v.String()))
		case reflect.Int:
			b.WriteString(strconv.FormatInt(v.Int(), 10))
		case reflect.Uint8: // frozen bundle bytes
			b.WriteString(strconv.FormatUint(v.Uint(), 10))
		case reflect.Bool:
			b.WriteString(strconv.FormatBool(v.Bool()))
		default:
			panic("deep: unsupported kind " + v.Kind().String())
		}
	}
	walk(reflect.ValueOf(v))
	return b.String()
}

// refused asserts the exact code and that no internal state at all changed.
func refused(t *testing.T, l *Ledger, code string, fn func() error) {
	t.Helper()
	before := deep(l)
	err := fn()
	if err == nil || err.Error() != code {
		t.Fatalf("want refusal %s, got %v", code, err)
	}
	if deep(l) != before {
		t.Fatalf("refusal %s mutated the ledger", code)
	}
}

func second[T any](_ T, err error) error { return err }

func TestEffectiveAuthority(t *testing.T) {
	l := ledger(t)
	source := hand(`{"S":["a","b","c"]}`)
	genesis := hand(`{"active":[],"blockers":[],"disposition":[],"predecessor":null,"source_digest":"` + source + `"}`)
	if l.Head() != genesis {
		t.Fatalf("genesis head %s", l.Head())
	}
	ok(t, l.Propose(prop("D@1", "A", "")))
	scope := must(confirm(l, "D@1", "r1", nil, "b", "a"))
	proposal := hand(`{"author":"agent","material":false,"profile":"P","rationale":"fixture","ref":"D@1","relation":null,"relation_target":null,"rule":"term","source":"S","supersedes":null,"value":"A"}`)
	wantScope := hand(`{"excluded":["c"],"included":["a","b"],"profile":"P","proposal":"D@1","proposal_digest":"` + proposal + `","replaces":null,"reviewer":"r1","source":"S","source_digest":"` + source + `","unresolved":[]}`)
	if scope != wantScope {
		t.Fatalf("scope digest %s", scope)
	}
	plan := must(l.PreviewImpact("D@1", scope, genesis, true))
	if !reflect.DeepEqual(plan.Affected, []PlanTier{{"P:ab", Full}}) || len(plan.Delta) != 2 {
		t.Fatalf("impact %+v", plan)
	}
	// A plan and even a confirmed materiality judgment govern nothing.
	m := must(l.ConfirmMateriality(must(plan.ID()), "r2", nil, nil))
	if got := must(l.ResolveCurrent(genesis, "P", "S", "a", "")); len(got) != 0 {
		t.Fatalf("unadopted policy governs: %v", got)
	}
	head := must(l.Adopt(must(plan.ID()), m, "steward", genesis, ""))
	for _, c := range []struct {
		profile, occurrence, status string
		decisions                   []Decision
	}{
		{"P", "a", "resolved", []Decision{{"D@1", proposal, wantScope, "term", "A"}}},
		{"P", "c", "no_applicable_policy", []Decision{}},
		{"Q", "a", "no_applicable_policy", []Decision{}},
	} {
		got := must(l.Assignment(head, c.profile, "S", c.occurrence, ""))
		want := Assignment{c.status, head, c.profile, "S", c.occurrence, c.decisions}
		if !reflect.DeepEqual(got, want) {
			t.Fatalf("assignment %+v want %+v", got, want)
		}
	}
	// History remains inspectable but is not current.
	if got := must(l.Resolve(genesis, "P", "S", "a", "")); len(got) != 0 {
		t.Fatal("history rewritten")
	}
	refused(t, l, "stale_governance", func() error { return second(l.Assignment(genesis, "P", "S", "a", "")) })
	refused(t, l, "unknown_profile", func() error { return second(l.ResolveCurrent(head, "typo", "S", "a", "")) })
	refused(t, l, "unknown_occurrence", func() error { return second(l.ResolveCurrent(head, "P", "S", "z", "")) })
	refused(t, l, "unknown_snapshot", func() error { return second(l.Resolve("nope", "P", "S", "a", "")) })
}

func TestNoPrecedenceBetweenOverlappingPolicies(t *testing.T) {
	l := ledger(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a", "b")
	// Newer and narrower does not win.
	ok(t, l.Propose(prop("D@2", "B", "")))
	scope := must(confirm(l, "D@2", "r1", nil, "a"))
	refused(t, l, "conflicting_policy", func() error { return second(l.PreviewImpact("D@2", scope, l.Head(), true)) })
	relation := prop("X", "B", "")
	kind, target := "excepts", "D@1"
	relation.Relation, relation.RelationTarget = &kind, &target
	refused(t, l, "unsupported_relation", func() error { return l.Propose(relation) })
}

func TestConfirmationAuthority(t *testing.T) {
	l := ledger(t)
	ok(t, l.Propose(prop("D@1", "A", "")))
	s1 := must(confirm(l, "D@1", "r1", nil, "a"))
	plan := must(l.PreviewImpact("D@1", s1, l.Head(), true))
	id := must(plan.ID())
	m1 := must(l.ConfirmMateriality(id, "r2", nil, nil))

	refused(t, l, "stale_or_unauthorized_replacement", func() error { return second(confirm(l, "D@1", "r2", &s1, "a", "b")) })
	refused(t, l, "stale_or_unauthorized_replacement", func() error { return second(l.ConfirmMateriality(id, "r3", nil, &m1)) })

	s2 := must(confirm(l, "D@1", "r2", nil, "a", "b")) // competing, not a silent replacement
	refused(t, l, "conflicting_scope", func() error { return second(l.PreviewImpact("D@1", s1, l.Head(), true)) })
	refused(t, l, "conflicting_scope", func() error { return second(l.Adopt(id, m1, "steward", l.Head(), "")) })
	for _, involved := range []string{"r1", "r2"} {
		refused(t, l, "independent_adjudication_required", func() error {
			return second(l.AdjudicateScope("D@1", s1, []string{s1, s2}, involved, "fixture"))
		})
	}
	refused(t, l, "stale_or_invalid_conflict", func() error {
		return second(l.AdjudicateScope("D@1", s1, []string{s1}, "r3", "fixture"))
	})
	s3 := must(confirm(l, "D@1", "r3", nil, "c"))
	refused(t, l, "stale_or_invalid_conflict", func() error {
		return second(l.AdjudicateScope("D@1", s1, []string{s1, s2}, "r4", "fixture"))
	})
	must(l.AdjudicateScope("D@1", s1, []string{s3, s2, s1}, "r4", "fixture"))
	refused(t, l, "superseded_confirmation", func() error { return second(confirm(l, "D@1", "r2", nil, "a", "b")) })
	// Selecting the original scope again does not revive the old plan.
	refused(t, l, "stale_impact_plan", func() error { return second(l.Adopt(id, m1, "steward", l.Head(), "")) })
}

func TestMaterialityAuthority(t *testing.T) {
	l := ledger(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	q := accepted(t, l, "q1", "D@1")
	x := prepare(t, l, prop("D@2", "B", "D@1"), "a") // computed minimum is Targeted
	high := must(l.ConfirmMateriality(x.plan, "r3", map[string]int{"P:ab": Full}, nil))
	for _, m := range []string{x.materiality, high} {
		refused(t, l, "conflicting_materiality", func() error { return second(l.Adopt(x.plan, m, "steward", l.Head(), q)) })
	}
	both := []string{x.materiality, high}
	refused(t, l, "independent_adjudication_required", func() error {
		return second(l.AdjudicateMateriality(x.plan, high, both, "r3", "fixture"))
	})
	refused(t, l, "invalid_tier_downgrade_or_coverage", func() error {
		return second(l.AdjudicateMateriality(x.plan, x.materiality, both, "r4", "below the escalation"))
	})
	for _, tiers := range []map[string]int{{}, {"P:ab": Mechanical}, {"P:ab": Full, "P:c": Full}, {"P:ab": 4}} {
		refused(t, l, "invalid_tier_downgrade_or_coverage", func() error {
			return second(l.ConfirmMateriality(x.plan, "r4", tiers, nil))
		})
	}
	must(l.AdjudicateMateriality(x.plan, high, both, "r4", "conservative"))
	// The escalating reviewer cannot walk it back either, although Targeted meets the minimum.
	refused(t, l, "invalid_tier_downgrade_or_coverage", func() error {
		return second(l.ConfirmMateriality(x.plan, "r3", map[string]int{"P:ab": Targeted}, &high))
	})
	refused(t, l, "stale_materiality", func() error { return second(l.Adopt(x.plan, x.materiality, "steward", l.Head(), q)) })
	must(l.Adopt(x.plan, high, "steward", l.Head(), q))
}

func TestStaleHeadIndexAndUnrelatedAdoption(t *testing.T) {
	l := ledger(t)
	old := l.Head()
	x := prepare(t, l, prop("D@1", "A", ""), "a")
	q := prop("Q@1", "A", "")
	q.Profile = "Q"
	adoptNew(t, l, q, "", "a")
	refused(t, l, "stale_governance", func() error { return second(l.Adopt(x.plan, x.materiality, "steward", old, "")) })
	refused(t, l, "stale_impact_plan", func() error { return second(l.Adopt(x.plan, x.materiality, "steward", l.Head(), "")) })
	refused(t, l, "stale_impact_plan", func() error { return second(l.ConfirmMateriality(x.plan, "r3", nil, nil)) })

	fresh := must(l.PreviewImpact("D@1", x.scope, l.Head(), true))
	id := must(fresh.ID())
	m := must(l.ConfirmMateriality(id, "r2", nil, nil))
	ok(t, l.RegisterArtifact(Artifact{"P:extra", "P", "S", []string{"a"}}))
	refused(t, l, "stale_impact_plan", func() error { return second(l.Adopt(id, m, "steward", l.Head(), "")) })
	if got := must(l.ImpactReport(id, m)).Status; got != "historical_or_stale" {
		t.Fatal(got)
	}
}

func TestEscalationSurvivesReplanning(t *testing.T) {
	l := ledger(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a", "b")
	q := accepted(t, l, "q1", "D@1")
	x := prepare(t, l, prop("D@2", "B", "D@1"), "a", "b")
	high := must(l.ConfirmMateriality(x.plan, "r3", map[string]int{"P:ab": Full}, nil))
	ok(t, l.RegisterArtifact(Artifact{"P:extra", "P", "S", []string{"a"}}))
	fresh := must(l.PreviewImpact("D@2", x.scope, l.Head(), true))
	// P:ab inherits Full; the new artifact keeps the computed value-change tier.
	if !reflect.DeepEqual(fresh.Affected, []PlanTier{{"P:ab", Full}, {"P:extra", Targeted}}) || len(fresh.InheritedMateriality) != 2 {
		t.Fatalf("lost escalation: %+v", fresh)
	}
	id := must(fresh.ID())
	refused(t, l, "invalid_tier_downgrade_or_coverage", func() error {
		return second(l.ConfirmMateriality(id, "r1", map[string]int{"P:ab": Targeted, "P:extra": Targeted}, nil))
	})
	m := must(l.ConfirmMateriality(id, "r1", nil, nil))
	refused(t, l, "conflicting_prior_materiality", func() error { return second(l.Adopt(id, m, "steward", l.Head(), q)) })
	must(l.AdjudicateMateriality(x.plan, high, []string{high, x.materiality}, "r4", "fixture"))
	refused(t, l, "stale_impact_plan", func() error { return second(l.Adopt(x.plan, high, "steward", l.Head(), q)) })
	must(l.Adopt(id, m, "steward", l.Head(), q))
}

func TestStewardIsNotASourceAuthority(t *testing.T) {
	var extra []Grant
	extra = append(extra, Grant{"r5", "source_reviewer", []string{"P"}, []string{"S"}, true})
	for _, r := range []string{"r1", "r2", "r3", "r4", "r5"} {
		extra = append(extra, Grant{r, "steward", []string{"P"}, []string{"S"}, true})
	}
	l := ledger(t, extra...)
	ok(t, l.Propose(prop("D@1", "A", "")))
	s1 := must(confirm(l, "D@1", "r1", nil, "a"))
	s2 := must(confirm(l, "D@1", "r2", nil, "a", "b"))
	must(l.AdjudicateScope("D@1", s1, []string{s1, s2}, "r3", "fixture"))
	plan := must(l.PreviewImpact("D@1", s1, l.Head(), true))
	id := must(plan.ID())
	low := must(l.ConfirmMateriality(id, "r2", nil, nil))
	high := must(l.ConfirmMateriality(id, "r4", nil, nil))
	if low == high {
		t.Fatal("distinct reviewers, same record")
	}
	must(l.AdjudicateMateriality(id, high, []string{low, high}, "r5", "fixture"))
	// r1: scope reviewer; r3: scope adjudicator; r4: materiality reviewer; r5: materiality adjudicator.
	for _, actor := range []string{"r1", "r3", "r4", "r5"} {
		refused(t, l, "independent_materiality_required", func() error { return second(l.Adopt(id, high, actor, l.Head(), "")) })
	}
	refused(t, l, "unauthorized:steward", func() error { return second(l.Adopt(id, high, "agent", l.Head(), "")) })
	must(l.Adopt(id, high, "steward", l.Head(), ""))
}

func TestAgentCannotUseHumanGates(t *testing.T) {
	l := ledger(t)
	ok(t, l.Propose(prop("D@1", "A", "")))
	refused(t, l, "unauthorized:source_reviewer", func() error { return second(confirm(l, "D@1", "agent", nil, "a")) })
	refused(t, l, "unauthorized:steward", func() error { return l.Dispose("D@1", "agent", "rejected", "fixture") })
	scope := must(confirm(l, "D@1", "r1", nil, "a"))
	id := must(must(l.PreviewImpact("D@1", scope, l.Head(), true)).ID())
	refused(t, l, "unauthorized:source_reviewer", func() error { return second(l.ConfirmMateriality(id, "agent", nil, nil)) })
	m := must(l.ConfirmMateriality(id, "r2", nil, nil))
	refused(t, l, "unauthorized:steward", func() error { return second(l.Adopt(id, m, "agent", l.Head(), "")) })
}

func TestInquiryMustTargetTheSupersededDecision(t *testing.T) {
	l := ledger(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	style := prop("style@1", "A", "")
	style.Rule = "style"
	adoptNew(t, l, style, "", "a")
	x := prepare(t, l, prop("D@2", "B", "D@1"), "a")
	wrong := accepted(t, l, "wrong", "style@1")
	open := must(l.Request("open", "D@1", "fixture", "agent"))
	for _, inquiry := range []string{"", "absent", wrong, open} {
		refused(t, l, "accepted_reconsideration_required", func() error {
			return second(l.Adopt(x.plan, x.materiality, "steward", l.Head(), inquiry))
		})
	}
	reviewer, same := "r1", "steward"
	ok(t, l.Consider(open, "steward", "accepted", "fixture", nil))
	refused(t, l, "unauthorized:source_reviewer", func() error { return l.Consider(open, "steward", "retained", "fixture", nil) })
	refused(t, l, "unauthorized:source_reviewer", func() error { return l.Consider(open, "steward", "retained", "fixture", &same) })
	must(l.Adopt(x.plan, x.materiality, "steward", l.Head(), open))
	refused(t, l, "invalid_inquiry_transition", func() error { return l.Consider(open, "steward", "retained", "fixture", &reviewer) })
	if got := must(l.ResolveCurrent(l.Head(), "P", "S", "a", "term")); !reflect.DeepEqual(got, []string{"D@2"}) {
		t.Fatal(got)
	}
}

func TestReturnedAndSuppliedValuesDoNotAlias(t *testing.T) {
	universes := map[string][]string{"S": {"a", "b", "c"}}
	gs := grants()
	occurrences := []string{"a"}
	l := must(NewLedger(universes, gs, []Artifact{{"P:a", "P", "S", occurrences}}))
	universes["S"][0], gs[0].Profiles[0], occurrences[0] = "z", "Z", "z"

	p := prop("D@1", "A", "")
	ok(t, l.Propose(p))
	// No operation selects a review yet; inject one so its pointer is exercised.
	l.reviewHeads["P:a"] = "selected-review"
	included := []string{"a"}
	scope := must(l.ConfirmScope("D@1", included, []string{"b", "c"}, nil, "r1", nil))
	included[0] = "z"
	preview := must(l.PreviewImpact("D@1", scope, l.Head(), true))
	id := must(preview.ID())
	before := deep(l)
	unchanged := func(what string) {
		t.Helper()
		if deep(l) != before {
			t.Fatalf("%s aliases ledger state", what)
		}
	}
	preview.Affected[0].Tier = Mechanical
	preview.Delta[0].New[0] = "forged"
	preview.PriorReviews[0].Artifact = "forged"
	preview.Successor.Active[0] = [2]string{"forged", "forged"}
	unchanged("returned plan slices")
	*preview.Successor.Predecessor = "forged"
	unchanged("returned plan predecessor")
	*preview.PriorReviews[0].Review = "forged"
	unchanged("returned plan prior review")
	report := must(l.ImpactReport(id, ""))
	report.Delta[0].New[0] = "forged"
	report.IncludedOccurrences[0] = "forged"
	report.AffectedArtifacts[0].AffectedOccurrences[0] = "forged"
	*report.AffectedArtifacts[0].PriorSelectedReview = "forged"
	unchanged("impact report")
	m := must(l.ConfirmMateriality(id, "r2", nil, nil))
	head := must(l.Adopt(id, m, "steward", l.Head(), ""))
	got := must(l.ResolveCurrent(head, "P", "S", "a", ""))
	got[0] = "forged"
	q := must(l.Request("q", "D@1", "fixture", "agent"))
	observations := must(l.Observations(q))
	observations[0][3] = "forged"
	if must(l.Observations(q))[0][3] != "fixture" || must(l.ResolveCurrent(head, "P", "S", "a", ""))[0] != "D@1" {
		t.Fatal("returned values alias ledger state")
	}
}

// Pointers supplied by a caller must be copied into immutable records.
func TestSuppliedPointersDoNotAlias(t *testing.T) {
	l := ledger(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	p := prop("D@2", "B", "D@1")
	ok(t, l.Propose(p))
	first := must(confirm(l, "D@2", "r1", nil, "a"))
	replaces := first
	must(confirm(l, "D@2", "r1", &replaces, "a", "b"))
	scope := l.scopeHeads["D@2"][0]
	id := must(must(l.PreviewImpact("D@2", scope, l.Head(), true)).ID())
	m := must(l.ConfirmMateriality(id, "r2", nil, nil))
	replacement := m
	must(l.ConfirmMateriality(id, "r2", map[string]int{"P:ab": Full}, &replacement))
	before := deep(l)
	*p.Supersedes, replaces, replacement = "forged", "forged", "forged"
	if deep(l) != before {
		t.Fatal("supplied pointers alias stored records")
	}
}

// The reference records None, not "", for a transition without a plan.
func TestTransitionWithoutPlanEncodesNull(t *testing.T) {
	got := string(must(json.Marshal(transition{before: "b"}.record())))
	if got != `["b",null,null]` {
		t.Fatal(got)
	}
	got = string(must(json.Marshal(transition{"b", "p", "m"}.record())))
	if got != `["b","p","m"]` {
		t.Fatal(got)
	}
}

func TestNonASCIIIsRefusedWithoutMutation(t *testing.T) {
	l := ledger(t)
	refused(t, l, "unsupported_fixture_encoding", func() error { return l.Propose(prop("D@π", "A", "")) })
	ok(t, l.Propose(prop("D@1", "A", "")))
	refused(t, l, "unsupported_fixture_encoding", func() error { return l.Dispose("D@1", "steward", "rejected", "π") })
	adoptNew(t, l, prop("D@2", "A", ""), "", "a")
	refused(t, l, "unsupported_fixture_encoding", func() error { return second(l.Request("q", "D@2", "π", "agent")) })
	q := must(l.Request("q", "D@2", "fixture", "agent"))
	refused(t, l, "unsupported_fixture_encoding", func() error { return l.Consider(q, "steward", "accepted", "π", nil) })
	refused(t, l, "unsupported_fixture_encoding", func() error {
		return l.RegisterArtifact(Artifact{"π", "P", "S", []string{"a"}})
	})
}

// Blocking findings cannot be reported until the next task, but resolution must
// already honour them rather than silently ignore a snapshot that carries one.
func TestResolutionHonoursSnapshotBlockers(t *testing.T) {
	l := ledger(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	l.findings["f"] = Finding{Target: "D@1", Profile: "P", Source: "S", Occurrences: []string{"a"}}
	snap := l.snapshots[l.head]
	snap.Blockers = []string{"f"}
	l.snapshots[l.head] = snap
	refused(t, l, "blocking_finding", func() error { return second(l.ResolveCurrent(l.head, "P", "S", "a", "")) })
}
