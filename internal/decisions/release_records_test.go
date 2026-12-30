package decisions

// RFD 0002 §8.1 (T44): every record of a release agrees with the others its act
// touched. The altered bundles are built, named and explained in
// tests/test_release_records.py, which also checks that the file read here holds
// exactly what it builds.

import (
	"encoding/json"
	"maps"
	"os"
	"slices"
	"testing"
)

type forgeries struct {
	Cases []struct {
		Name       string  `json:"name"`
		Refusal    *string `json:"refusal"`
		ManifestID string  `json:"manifest_id"`
		Bundle     string  `json:"bundle"`
	} `json:"cases"`
	Logs []struct {
		Name      string              `json:"name"`
		Refusal   *string             `json:"refusal"`
		Log       []Participation     `json:"log"`
		Proposals map[string]Proposal `json:"proposals"`
	} `json:"logs"`
	NamedReviews []struct {
		Name    string  `json:"name"`
		Genuine bool    `json:"genuine"`
		Prior   *string `json:"prior"`
		Plans   []struct {
			Depth  int     `json:"depth"`
			Listed bool    `json:"listed"`
			Named  *string `json:"named"`
		} `json:"plans"`
		Made []struct {
			Depth int    `json:"depth"`
			Ref   string `json:"ref"`
		} `json:"made"`
	} `json:"named_reviews"`
	Reached []struct {
		Name     string   `json:"name"`
		Touched  *bool    `json:"touched"`
		Whole    bool     `json:"whole"`
		Artifact Artifact `json:"artifact"`
		Scopes   []Scope  `json:"scopes"`
	} `json:"reached"`
	Scopes []struct {
		Name     string   `json:"name"`
		Genuine  bool     `json:"genuine"`
		Proposal Proposal `json:"proposal"`
		Scope    Scope    `json:"scope"`
		Universe []string `json:"universe"`
	} `json:"scopes"`
}

func forged(t *testing.T) forgeries {
	t.Helper()
	var f forgeries
	ok(t, json.Unmarshal(must(os.ReadFile("../../tests/fixtures/releases/forged-histories.json")), &f))
	if len(f.Cases) < 100 || len(f.Logs) < 30 || len(f.NamedReviews) < 13 || len(f.Scopes) < 11 ||
		len(f.Reached) < 12 {
		t.Fatal("cases are missing")
	}
	return f
}

func TestRecordsThatContradictEachOtherAreRefused(t *testing.T) {
	for _, c := range forged(t).Cases {
		t.Run(c.Name, func(t *testing.T) {
			if got := replayErr([]byte(c.Bundle), c.ManifestID); got != value(c.Refusal) {
				t.Errorf("%q, want %q", got, value(c.Refusal))
			}
		})
	}
}

func TestEachRuleOfTheLog(t *testing.T) {
	for _, c := range forged(t).Logs {
		refuses(t, c.Name, value(c.Refusal), func() { newHistory(c.Log, c.Proposals, badDecision) })
	}
}

func unless(genuine bool) string {
	if genuine {
		return ""
	}
	return unproven
}

func TestEachRuleAboutTheReviewAPlanNames(t *testing.T) {
	for _, c := range forged(t).NamedReviews {
		plans, made := []naming{}, []standing{}
		for _, p := range c.Plans {
			plans = append(plans, naming{p.Depth, p.Listed, p.Named})
		}
		for _, m := range c.Made {
			made = append(made, standing{m.Depth, m.Ref})
		}
		refuses(t, c.Name, unless(c.Genuine), func() { checkNamedReviews(plans, made, c.Prior) })
	}
}

func TestWhetherALiftedFindingReachedAnArtifact(t *testing.T) {
	for _, c := range forged(t).Reached {
		touched, known := place{c.Scopes, c.Whole}.reached(c.Artifact)
		if known != (c.Touched != nil) || (known && touched != *c.Touched) {
			t.Errorf("%s: touched %v, known %v", c.Name, touched, known)
		}
	}
}

func TestEachRuleOfAScope(t *testing.T) {
	for _, c := range forged(t).Scopes {
		refuses(t, c.Name, unless(c.Genuine), func() {
			checkScope(c.Scope, c.Proposal, must(Digest(c.Proposal)), c.Universe, "s")
		})
	}
}

// Checked on its own: elsewhere the decision that came in between refuses it first.
func TestAPredecessorOfFormat2aStandsBeforeItsSuccessor(t *testing.T) {
	for want, later := range map[string]bool{"": false, unproven: true} {
		releases := historical(t, "2a")
		raw := must(decodeJSON([]byte(releases[len(releases)-1].Bundle))).(map[string]any)
		var b replayBundle
		ok(t, json.Unmarshal(canonical(raw), &b))
		b.Snapshot.Active, b.Scopes, b.Proposals = nil, nil, nil
		for _, review := range b.Independence.Reviews {
			if later && review.Tier < Full {
				b.Independence.Log = append(b.Independence.Log, Participation{"D@2", "steward", retained, ""},
					Participation{"D@2", "nobody", retentionReviewed, ""})
				b.Independence.Cuts[*review.Prior] = len(b.Independence.Log)
			}
		}
		refuses(t, "lower tier", want, func() {
			checkRenderingIndependence(raw["independence"], b, "non_independent_historical_review")
		})
	}
}

// liftUnchecked is what ResolveBlock writes for a finding on D@1, without its checks.
func liftUnchecked(l *Ledger, id, steward, reviewer string) {
	cut := len(l.participation)
	l.participate(Participation{"D@1", steward, blockDisposed, ""})
	l.participate(Participation{"D@1", reviewer, blockReviewed, ""})
	before := l.head
	snap := l.snapshots[before].clone()
	snap.Blockers = slices.DeleteFunc(snap.Blockers, func(x string) bool { return x == id })
	snap.Predecessor = &before
	snap.Disposition = []string{"retained", id, steward, reviewer, "synthetic"}
	l.head = must(Digest(snap))
	l.snapshots[l.head], l.transitions[l.head], l.blockCuts[l.head] = snap, transition{before: before}, cut
}

// The log cannot order these acts, or does not hold them; the chain does.
func TestCompilerRefusesAStewardLiftingWhatItTookPartIn(t *testing.T) {
	type act struct{ finding, who, reviewer string } // reviewer is blank for a report
	for name, c := range map[string]struct {
		reviewedAfter bool
		acts          []act
	}{
		"S1 its own finding": {false, []act{{"1", "s", ""}, {"1", "s", "r4"}}},
		"S2 its own, having lifted another": {true,
			[]act{{"1", "r5", ""}, {"1", "s", "r4"}, {"2", "s", ""}, {"2", "s", "r4"}}},
		"S4 another, having reported one": {false,
			[]act{{"1", "s", ""}, {"2", "r5", ""}, {"1", "steward", "r4"}, {"2", "s", "r4"}}},
		"S5 another, having reviewed a lift": {false,
			[]act{{"1", "r5", ""}, {"2", "r5", ""}, {"1", "steward", "s"}, {"2", "s", "r4"}}},
	} {
		t.Run(name, func(t *testing.T) {
			l := releaseWorld(t, g("s", "steward"), g("s", "source_reviewer"),
				g("r4", "source_reviewer"), g("r5", "source_reviewer"))
			adoptNew(t, l, prop("D@1", "A", ""), "", "a")
			refs, ids := approveAll(t, l), map[string]string{}
			for i, a := range c.acts {
				if a.reviewer == "" {
					ids[a.finding] = must(l.ReportBlock("D@1", []string{"a"}, a.who, a.finding, l.Head()))
					continue
				}
				if i == len(c.acts)-1 {
					if err := l.ResolveBlock(ids[a.finding], a.who, a.reviewer, "synthetic", l.Head(), "retained"); err == nil {
						t.Fatal("the live gate let it pass")
					}
				}
				liftUnchecked(l, ids[a.finding], a.who, a.reviewer)
			}
			if c.reviewedAfter {
				refs = approveAll(t, l)
			}
			refused(t, l, "independent_governing_judgment_required", compileErr(l, refs))
		})
	}
}

// A block lifted past a gate that did not look at who took part.
func TestCompilerRefusesABlockLiftedByAParticipant(t *testing.T) {
	for name, who := range map[string][2]string{
		"its reporter": {"steward", "r5"}, "the author": {"steward", "auth1"}, "a source participant": {"r1", "r4"},
	} {
		t.Run(name, func(t *testing.T) {
			l := releaseWorld(t, contributor("auth1"), g("auth1", "source_reviewer"), g("r1", "steward"),
				g("r4", "source_reviewer"), g("r5", "source_reviewer"))
			p := prop("D@1", "A", "")
			p.Author = "auth1"
			adoptNew(t, l, p, "", "a")
			id := must(l.ReportBlock("D@1", []string{"a"}, "r5", "synthetic", l.Head()))
			liftUnchecked(l, id, who[0], who[1])
			refused(t, l, "independent_governing_judgment_required", compileErr(l, approveAll(t, l)))
		})
	}
}

func TestAnArtifactRegisteredAfterAnAdoptionStillReleases(t *testing.T) {
	l := governedRelease(t)
	ok(t, l.RegisterArtifact(Artifact{ID: "P:late", Profile: "P", Source: "S", Occurrences: []string{"a"}}))
	ok(t, reviewBy(l, "P:late", "rr", approved))
	part := must(l.AuthorizePartial(l.head, "P", "S", []string{"P:late"}, "steward", "synthetic"))
	manifest := must(l.CompileCandidate(l.head, "P", "S", []string{"P:late"}, []string{l.reviewHeads["P:late"]},
		custodian, nil, &part))
	must(ReplayFrozen(must(l.ExportRelease(manifest)), manifest))
}

// The log of a release runs to the last block act, and no further.
func TestActsAfterEverythingCountedAreNotRequired(t *testing.T) {
	l := governedRelease(t)
	refs := approveAll(t, l)
	other := prop("E@1", "A", "")
	other.Rule = "other"
	adoptNew(t, l, other, "", "c")
	must(l.ReportBlock("E@1", []string{"c"}, "r2", "synthetic", l.Head()))
	later := prop("F@1", "A", "")
	later.Rule = "unused"
	ok(t, l.Propose(later))
	part := must(l.AuthorizePartial(l.head, "P", "S", []string{"P:ab"}, "steward", "synthetic"))
	manifest := must(l.CompileCandidate(l.head, "P", "S", []string{"P:ab"}, []string{refs["P:ab"]}, custodian, nil, &part))
	frozen := must(l.ExportRelease(manifest))
	b := must(decodeJSON(frozen)).(map[string]any)
	if log := logEntries(b); log[len(log)-1].([]any)[2] != reported {
		t.Fatal("the log was not cut")
	}
	must(ReplayFrozen(frozen, manifest))
}

// The log keeps the first of identical entries; later acts still find it.
func TestTheSamePeopleMayRepeatAnAct(t *testing.T) {
	l := governedRelease(t)
	for _, reason := range []string{"one", "two"} {
		id := must(l.ReportBlock("D@1", []string{"a"}, "r2", reason, l.Head()))
		ok(t, l.ResolveBlock(id, "steward", "r3", reason, l.Head(), "retained"))
		p := prop("E@"+reason, "A", "")
		p.Rule = reason
		adoptNew(t, l, p, "", "a")
	}
	manifest := must(compileBoth(l, maps.Clone(approveAll(t, l))))
	must(ReplayFrozen(must(l.ExportRelease(manifest)), manifest))
}
