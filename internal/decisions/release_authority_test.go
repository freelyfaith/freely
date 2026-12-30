package decisions

// RFD 0002 §8 and §8.1 (T45-T47): late block lifts, recorded authority and
// profile identity. The altered bundles both languages must refuse are among
// those release_records_test.go reads.

import (
	"encoding/json"
	"slices"
	"testing"
)

const ungoverned = "independent_governing_judgment_required"

func lateWorld(t *testing.T) *Ledger {
	return releaseWorld(t, g("s", "steward"), g("s", "source_reviewer"), g("r4", "source_reviewer"),
		g("r5", "source_reviewer"), g("r6", "source_reviewer"), contributor("auth1"), g("auth1", "source_reviewer"))
}

// adoptScoped adopts p over included with scoper confirming its scope.
func adoptScoped(t *testing.T, l *Ledger, p Proposal, scoper string, included ...string) {
	t.Helper()
	ok(t, l.Propose(p))
	sid := must(confirm(l, p.Ref, scoper, nil, included...))
	plan := must(must(l.PreviewImpact(p.Ref, sid, l.Head(), true)).ID())
	must(l.Adopt(plan, must(l.ConfirmMateriality(plan, "r2", nil, nil)), "steward", l.Head(), ""))
}

// besideSibling has s take part in D@9, beside D@1, and raises a finding on D@1
// after everything a release would count.
func besideSibling(t *testing.T, value, rule, part string) (*Ledger, map[string]string, string) {
	t.Helper()
	l := lateWorld(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	p, scoper := prop("D@9", value, ""), "r1"
	p.Rule = rule
	if part == "scoped" {
		scoper = "s"
	}
	adoptScoped(t, l, p, scoper, "c")
	refs := approveAll(t, l)
	if part != "scoped" { // the decision s reported on
		on := map[string]string{"D@1": "a", "D@9": "c"}[part]
		id := must(l.ReportBlock(part, []string{on}, "s", "first", l.Head()))
		ok(t, l.ResolveBlock(id, "steward", "r4", "synthetic", l.Head(), "retained"))
	}
	return l, refs, must(l.ReportBlock("D@1", []string{"a"}, "r5", "synthetic", l.Head()))
}

// A lift after every counted position is judged by all the ledger knows.
func TestCompilerJudgesALateLiftByTheWholeLog(t *testing.T) {
	for name, c := range map[string]struct{ value, rule, part string }{
		"the same value, scoped": {"A", "term", "scoped"}, "respaced, scoped": {"  A ", "term", "scoped"},
		"the same value, reported": {"A", "term", "D@9"}, "never distinguished, scoped": {"Z", "term", "scoped"},
		"never distinguished, reported":   {"Z", "term", "D@9"},
		"the finding's own, of two rules": {"Z", "other", "D@1"},
	} {
		t.Run(name, func(t *testing.T) {
			l, refs, id := besideSibling(t, c.value, c.rule, c.part)
			refused(t, l, "independent_block_disposition_required", func() error {
				return l.ResolveBlock(id, "s", "r4", "synthetic", l.Head(), "retained")
			})
			liftUnchecked(l, id, "s", "r4")
			refused(t, l, ungoverned, compileErr(l, refs))
		})
	}
}

func TestARecordedDistinctionLetsALateLiftRelease(t *testing.T) {
	for _, part := range []string{"scoped", "D@9"} {
		l, refs, id := besideSibling(t, "Z", "term", part)
		must(l.DetermineDistinct("D@1", "D@9", "r6", "synthetic"))
		ok(t, l.ResolveBlock(id, "s", "r4", "synthetic", l.Head(), "retained"))
		manifest := must(compileBoth(l, refs))
		must(ReplayFrozen(must(l.ExportRelease(manifest)), manifest))
	}
}

func TestOnlyWhatPrecededALateLiftCounts(t *testing.T) {
	// A distinction made afterwards does not excuse it.
	l, refs, id := besideSibling(t, "Z", "term", "scoped")
	cut := len(l.participation)
	liftUnchecked(l, id, "s", "r4")
	l.blockCuts[l.head] = cut
	must(l.DetermineDistinct("D@1", "D@9", "r6", "synthetic"))
	refused(t, l, ungoverned, compileErr(l, refs))
	// Taking part afterwards does not taint it.
	l = lateWorld(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	refs = approveAll(t, l)
	id = must(l.ReportBlock("D@1", []string{"a"}, "r5", "synthetic", l.Head()))
	ok(t, l.ResolveBlock(id, "s", "r4", "synthetic", l.Head(), "retained"))
	ok(t, l.Propose(prop("D@9", "Z", "")))
	must(confirm(l, "D@9", "s", nil, "c"))
	must(compileBoth(l, refs))
}

// D@8 was distinct from D@1 at the lift. D@7, written later, makes it a revision of D@1.
func TestALineageCompletedAfterALateLiftDoesNotJoinIt(t *testing.T) {
	l := lateWorld(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	refs := approveAll(t, l)
	ok(t, l.Propose(prop("D@8", "Z", "D@7")))
	must(confirm(l, "D@8", "s", nil, "c"))
	must(l.DetermineDistinct("D@1", "D@8", "r6", "synthetic"))
	id := must(l.ReportBlock("D@1", []string{"a"}, "r5", "synthetic", l.Head()))
	ok(t, l.ResolveBlock(id, "s", "r4", "synthetic", l.Head(), "retained"))
	ok(t, l.Propose(prop("D@7", "Y", "D@1")))
	must(compileBoth(l, refs))
}

func TestCompilerJudgesTheReviewerOfALateLift(t *testing.T) {
	l := lateWorld(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	refs := approveAll(t, l)
	p := prop("D@9", "Z", "")
	p.Author = "auth1"
	ok(t, l.Propose(p))
	id := must(l.ReportBlock("D@1", []string{"a"}, "r5", "synthetic", l.Head()))
	refused(t, l, "independent_block_review_required", func() error {
		return l.ResolveBlock(id, "steward", "auth1", "synthetic", l.Head(), "retained")
	})
	liftUnchecked(l, id, "steward", "auth1")
	refused(t, l, ungoverned, compileErr(l, refs))
}

// --- recorded authority ---------------------------------------------------------

type frozenAuthority struct {
	Independence struct {
		Log       []Participation `json:"log"`
		Authority authority       `json:"authority"`
	} `json:"independence"`
	Artifacts []map[string]string `json:"artifacts"`
}

func decoded(t *testing.T, raw []byte) (b frozenAuthority) {
	t.Helper()
	var independence struct {
		Independence json.RawMessage `json:"independence"`
	}
	ok(t, json.Unmarshal(raw, &independence))
	ok(t, json.Unmarshal(independence.Independence, &b.Independence))
	return b
}

func keepRoles(l *Ledger, roles ...string) {
	l.grants = slices.DeleteFunc(slices.Clone(l.grants), func(g Grant) bool { return !slices.Contains(roles, g.Role) })
}

// The ledger has no operation that changes an appointment, so these replace the table.
func TestAReleaseKeepsTheGrantsItsJudgmentsWereMadeUnder(t *testing.T) {
	l := governedRelease(t)
	id := must(l.ReportBlock("D@1", []string{"a"}, "r3", "synthetic", l.Head()))
	ok(t, l.ResolveBlock(id, "steward", "r4", "synthetic", l.Head(), "retained"))
	refs := approveAll(t, l)
	keepRoles(l, "release")
	manifest := must(compileBoth(l, refs))
	frozen := must(l.ExportRelease(manifest))
	must(ReplayFrozen(frozen, manifest))
	e := decoded(t, frozen).Independence
	if len(e.Authority.Log) != len(e.Log) || len(e.Authority.Grants) != 7 {
		t.Fatalf("%d entries, %d grants", len(e.Authority.Log), len(e.Authority.Grants))
	}
	for i, id := range e.Authority.Log {
		if g := e.Authority.Grants[id]; g.Actor != e.Log[i].Actor || !slices.Equal(g.Profiles, []string{"P", "Q"}) {
			t.Errorf("%v was made under %v", e.Log[i], g)
		}
	}
}

func TestAGrantGivenAfterwardsCoversNoEarlierJudgment(t *testing.T) {
	for _, role := range []string{"source_reviewer", "steward", "rendering_reviewer", "contributor"} {
		t.Run(role, func(t *testing.T) {
			l := governedRelease(t)
			refs := approveAll(t, l)
			for entry, held := range l.entryGrants {
				if held != nil && held.Role == role {
					l.entryGrants[entry] = nil
				}
			}
			for id, held := range l.actGrants {
				if held[0] != nil && held[0].Role == role {
					l.actGrants[id] = []*Grant{nil}
				}
			}
			refused(t, l, "judgment_authority_not_recorded", compileErr(l, refs))
		})
	}
}

// --- four identities --------------------------------------------------------------

func releasedRows(t *testing.T, l *Ledger, refs map[string]string) map[string]map[string]string {
	t.Helper()
	var out struct {
		Artifacts []map[string]string `json:"artifacts"`
	}
	ok(t, json.Unmarshal(must(l.Replay(must(compileBoth(l, refs)))), &out))
	rows := map[string]map[string]string{}
	for _, row := range out.Artifacts {
		rows[row["artifact"]] = row
	}
	return rows
}

func differ(t *testing.T, what string, before, after map[string]string, want ...string) {
	t.Helper()
	if len(before) != 7 || before["profile"] != "P" {
		t.Fatalf("%v", before)
	}
	got := []string{}
	for _, k := range keys(before) {
		if before[k] != after[k] {
			got = append(got, k)
		}
	}
	if !slices.Equal(got, want) {
		t.Errorf("%s: %v changed, want %v", what, got, want)
	}
}

func TestAProfileChangeAsksAgainOnlyAboutWhatDependsOnIt(t *testing.T) {
	l := governedRelease(t)
	refs := approveAll(t, l)
	first := releasedRows(t, l, refs)
	other := prop("E@1", "A", "")
	other.Rule = "other"
	adoptNew(t, l, other, "", "c")
	refused(t, l, "stale_rendering_binding", compileErr(l, refs))
	ok(t, reviewBy(l, "P:c", "rr", approved))
	refs["P:c"] = l.reviewHeads["P:c"]
	second := releasedRows(t, l, refs)
	differ(t, "untouched", first["P:ab"], second["P:ab"], "profile_revision")
	differ(t, "touched", first["P:c"], second["P:c"], "dependencies", "profile_revision", "review")
	l.grants = append(l.grants, contributor("new"))
	third := releasedRows(t, l, refs)
	differ(t, "an appointment", second["P:c"], third["P:c"], "profile_revision")
}

func TestCarryingARenderingForwardDoesNotReviseIt(t *testing.T) {
	l := governedRelease(t)
	refs := approveAll(t, l)
	first := releasedRows(t, l, refs)
	content := l.reviews[refs["P:ab"]].Content
	if first["P:ab"]["fixture_content"] != first["P:c"]["fixture_content"] ||
		first["P:ab"]["rendering_revision"] == first["P:c"]["rendering_revision"] {
		t.Error("the same content in two places is one rendering")
	}
	adoptNew(t, l, prop("D@2", "A", "D@1"), accepted(t, l, "q", "D@1"), "a")
	again := func(content string, tier int) map[string]string {
		prior := l.reviewHeads["P:ab"]
		refs["P:ab"] = must(l.Qualify("P:ab", content, "rr", l.Head(), tier, &prior, approved, ""))
		return releasedRows(t, l, refs)["P:ab"]
	}
	carried := again(content, Mechanical)
	differ(t, "carried", first["P:ab"], carried, "dependencies", "profile_revision", "review")
	differ(t, "rewritten", carried, again(content+" again", Full), "fixture_content", "rendering_revision", "review")
}
