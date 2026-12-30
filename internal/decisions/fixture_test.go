package decisions

import (
	"strings"
	"testing"
)

func mustDigest(t *testing.T, value any) string {
	t.Helper()
	d, err := Digest(value)
	if err != nil {
		t.Fatal(err)
	}
	return d
}

func small(t *testing.T) Fixture {
	t.Helper()
	universes := map[string][]string{"S": {"a", "b"}}
	source := mustDigest(t, universes)
	p := Proposal{Ref: "D@1", Profile: "P", Source: "S", Rule: "term", Value: "A", Rationale: "fixture", Author: "agent"}
	s := Scope{Proposal: p.Ref, Profile: "P", Source: "S", Included: []string{"a"}, Excluded: []string{"b"}, Unresolved: []string{}, Reviewer: "fixture reviewer", ProposalDigest: mustDigest(t, p), SourceDigest: source}
	scope := mustDigest(t, s)
	snap := Snapshot{Active: [][2]string{{p.Ref, scope}}, SourceDigest: source, Blockers: []string{}, Disposition: []string{}}
	return Fixture{
		Kind: FixtureKind, Universes: universes, Profiles: []string{"P", "Q"},
		ProfileSources: [][2]string{{"P", "S"}, {"Q", "S"}},
		Head:           mustDigest(t, snap), Snapshot: snap,
		Proposals: map[string]Proposal{p.Ref: p}, States: map[string]string{p.Ref: "adopted"},
		Scopes: map[string]Scope{scope: s}, ScopeHeads: map[string][]string{p.Ref: {scope}},
		PriorMateriality: []string{p.Ref}, Settled: []string{}, Findings: map[string]Finding{},
		Artifacts: []Artifact{{"P:a", "P", "S", []string{"a"}}, {"P:b", "P", "S", []string{"b"}}, {"Q:a", "Q", "S", []string{"a"}}},
	}
}

func current(f Fixture, profile, occurrence string) Request {
	return Request{Operation: "resolve", ExpectedHead: f.Head, Profile: profile, Source: "S", Occurrence: occurrence}
}

func TestExactScopeAndHead(t *testing.T) {
	f := small(t)
	a, err := f.Resolve(current(f, "P", "a"))
	if err != nil || a.Status != "resolved" || len(a.Decisions) != 1 || a.Decisions[0].Ref != "D@1" || a.Decisions[0].ScopeDigest != f.Snapshot.Active[0][1] {
		t.Fatalf("assignment %+v, %v", a, err)
	}
	for _, r := range []Request{current(f, "P", "b"), current(f, "Q", "a")} {
		a, err := f.Resolve(r)
		if err != nil || a.Status != "no_applicable_policy" || len(a.Decisions) != 0 {
			t.Fatalf("unexpected scope spill: %+v, %v", a, err)
		}
	}
	r := current(f, "P", "a")
	r.ExpectedHead = "old"
	if _, err = f.Resolve(r); err == nil || err.Error() != "stale_governance" {
		t.Fatalf("expected stale refusal, got %v", err)
	}
	if _, err = f.Resolve(current(f, "P", "missing")); err == nil || err.Error() != "unknown_occurrence" {
		t.Fatalf("unknown scope isn't nonapplicability: %v", err)
	}
}

func TestTamperAndUnsupportedKind(t *testing.T) {
	f := small(t)
	r := current(f, "P", "a")
	p := f.Proposals["D@1"]
	p.Value = "changed with same logical label"
	f.Proposals["D@1"] = p
	if _, err := f.Resolve(r); err == nil || err.Error() != "invalid_scope_digest" {
		t.Fatalf("mutated payload accepted: %v", err)
	}
	f = small(t)
	f.States["D@1"] = "proposed"
	if _, err := f.Resolve(current(f, "P", "a")); err == nil || err.Error() != "invalid_effective_selection" {
		t.Fatalf("unadopted policy accepted: %v", err)
	}
	f = small(t)
	f.Kind = "production"
	if _, err := f.Resolve(current(f, "P", "a")); err == nil || err.Error() != "unsupported_fixture_kind" {
		t.Fatalf("real authority input accepted: %v", err)
	}
}

func TestPreviewDoesNotMutate(t *testing.T) {
	f := small(t)
	p := Proposal{Ref: "D@2", Profile: "P", Source: "S", Rule: "term", Value: "B", Rationale: "fixture", Author: "agent"}
	old := "D@1"
	p.Supersedes = &old
	s := Scope{Proposal: p.Ref, Profile: "P", Source: "S", Included: []string{"a", "b"}, Excluded: []string{}, Unresolved: []string{}, Reviewer: "fixture reviewer", ProposalDigest: mustDigest(t, p), SourceDigest: f.Snapshot.SourceDigest}
	sid := mustDigest(t, s)
	f.Proposals[p.Ref], f.Scopes[sid], f.States[p.Ref], f.ScopeHeads[p.Ref] = p, s, "proposed", []string{sid}
	before := mustDigest(t, f)
	r := Request{Operation: "preview", ExpectedHead: f.Head, Proposal: p.Ref, Scope: sid}
	result, err := f.Preview(r)
	if err != nil || len(result.Affected) != 2 || result.Affected[0] != (Affected{"P:a", Targeted}) || result.Affected[1] != (Affected{"P:b", Full}) {
		t.Fatalf("wrong tier/scope %+v, %v", result, err)
	}
	if mustDigest(t, f) != before {
		t.Fatal("preview mutated fixture")
	}
	f.PriorMateriality = append(f.PriorMateriality, p.Ref)
	if _, err = f.Preview(r); err == nil || err.Error() != "unsupported_materiality_history" {
		t.Fatalf("unsupported prior escalation allowed: %v", err)
	}
}

func TestRestrictedDigestAndDecode(t *testing.T) {
	if _, err := Digest(map[string]string{"a": "π"}); err == nil {
		t.Fatal("unsupported non-ASCII payload")
	}
	var r Request
	for _, raw := range []string{`{"operation":"resolve","unexpected":"x"}`, `{} {}`} {
		if err := Decode(strings.NewReader(raw), &r); err == nil {
			t.Fatalf("accepted malformed input %s", raw)
		}
	}
}
