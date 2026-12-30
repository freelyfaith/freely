package decisions

// RFD 0002 §8.1 (T43): frozen evidence must be a history a ledger could have
// written, mirroring ReleaseHistoryTests in tests/test_release_independence.py.

import (
	"encoding/json"
	"maps"
	"slices"
	"testing"
)

// records is every content-addressed value of a bundle, by where it sits.
func records(b map[string]any) map[[3]string]any {
	out, e := map[[3]string]any{}, obj(b, "independence")
	for side, place := range map[string]map[string]any{"bundle": b, "evidence": e} {
		for _, name := range []string{"proposals", "scopes", "findings", "artifacts", "reviews", "ancestry", "profiles"} {
			if table, ok := place[name].(map[string]any); ok {
				for key, v := range table {
					out[[3]string{side, name, key}] = v
				}
			}
		}
	}
	adoptions, _ := e["adoptions"].(map[string]any)
	for head := range adoptions {
		for _, name := range []string{"plan", "materiality"} {
			out[[3]string{"adoption", name, head}] = obj(adoptions, head)[name]
		}
	}
	for _, name := range []string{"snapshot", "partial", "independence"} {
		out[[3]string{"top", name, ""}] = b[name]
	}
	return out
}

func renameAll(v any, names map[string]string) any {
	now := func(s string) string {
		if n, ok := names[s]; ok {
			return n
		}
		return s
	}
	switch x := v.(type) {
	case map[string]any:
		out := map[string]any{}
		for k, child := range x {
			out[now(k)] = renameAll(child, names)
		}
		return out
	case []any:
		out := []any{}
		for _, child := range x {
			out = append(out, renameAll(child, names))
		}
		return out
	case string:
		return now(x)
	}
	return v
}

// rechained applies mutate and re-addresses every altered record and every
// reference to it, up to the manifest, reaching the checks behind the digests.
func rechained(t *testing.T, name, code string, frozen []byte, mutate mutation) {
	t.Helper()
	before := must(decodeJSON(frozen)).(map[string]any)
	raw, _ := edited(t, frozen, "", false, mutate)
	after, moved := must(decodeJSON(raw)).(map[string]any), map[string]string{}
	for range 64 { // one link of a history per round
		now, names := records(after), map[string]string{}
		for place, v := range records(before) {
			if n, ok := moved[place[2]]; ok {
				place[2] = n
			}
			if other, ok := now[place]; ok && digestOf(v) != digestOf(other) {
				names[digestOf(v)] = digestOf(other)
			}
		}
		if len(names) == 0 {
			break
		}
		before, after, moved = after, renameAll(after, names).(map[string]any), names
	}
	payload, manifest := readdressed(t, canonical(after), func(map[string]any) {})
	if got := replayErr(payload, manifest); got != code {
		t.Errorf("%s: %q, want %q", name, got, code)
	}
}

func adoptionOf(b map[string]any, ref string) (snap, record map[string]any) {
	adoptions := obj(b, "independence", "adoptions")
	for head := range adoptions {
		if obj(adoptions, head, "plan")["proposal"] == ref {
			return obj(b, "independence", "ancestry", head), obj(adoptions, head)
		}
	}
	panic("no adoption of " + ref)
}

func entriesWhere(b map[string]any, keep func(x []any) bool) []any {
	return slices.DeleteFunc(slices.Clone(logEntries(b)), func(x any) bool { return !keep(x.([]any)) })
}

func allCuts(b map[string]any, at int) {
	cuts := obj(b, "independence", "cuts")
	for k := range cuts {
		cuts[k] = at
	}
}

func succeeded(t *testing.T, l *Ledger, ref, value, parent string, included ...string) {
	t.Helper()
	adoptNew(t, l, prop(ref, value, parent), accepted(t, l, "q:"+ref, parent), included...)
}

func TestAnAdoptionIsLoggedExactlyOnce(t *testing.T) { // N1
	l := releaseWorld(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	frozen := ownRelease(t, l)
	rechained(t, "replay", unproven, frozen, func(b map[string]any) {
		log := logEntries(b)
		entry := log[len(log)-1]
		obj(b, "independence")["log"] = append(append([]any{log[0], entry}, log[1:len(log)-1]...), entry)
		allCuts(b, len(log)+1)
		_, record := adoptionOf(b, "D@1")
		record["cut"] = len(log)
	})
	l.participation = append(l.participation, Participation{"D@1", "steward", adopted, ""}) // before the next reviews
	refused(t, l, unproven, compileErr(l, approveAll(t, l)))
}

func TestTheLogFollowsTheOrderOfTheChain(t *testing.T) { // N2
	l := governedRelease(t)
	succeeded(t, l, "D@2", "B", "D@1", "a")
	rechained(t, "reordered", unproven, ownRelease(t, l), func(b map[string]any) {
		second := entriesWhere(b, func(x []any) bool { return x[0] == "D@2" })
		first := entriesWhere(b, func(x []any) bool { return x[0] == "D@1" })
		obj(b, "independence")["log"] = append(second, first...)
		_, later := adoptionOf(b, "D@2")
		_, earlier := adoptionOf(b, "D@1")
		later["cut"], earlier["cut"] = len(second)-1, len(second)+len(first)-1
	})
}

func TestOnlyAnAdoptionActivatesADecision(t *testing.T) { // N3
	l := governedRelease(t)
	succeeded(t, l, "D@2", "B", "D@1", "a")
	rechained(t, "relabelled", unproven, ownRelease(t, l), func(b map[string]any) {
		snap, _ := adoptionOf(b, "D@1")
		adoptions := obj(b, "independence", "adoptions")
		delete(adoptions, must(Digest(snap)))
		snap["disposition"] = []any{"retained", "x", "steward", "y", "z"}
		obj(b, "independence")["log"] = entriesWhere(b, func(x []any) bool {
			return x[0] != "D@1" || x[2] == authored
		})
		allCuts(b, 5)
		_, record := adoptionOf(b, "D@2")
		record["cut"] = 4
	})
}

func TestAPlanNamesTheTransitionItProduced(t *testing.T) { // N3
	l := governedRelease(t)
	frozen := ownRelease(t, l)
	for field, v := range map[string]any{"base": "x", "proposal_digest": "x", "scope": "x",
		"successor": map[string]any{"active": []any{}, "source_digest": "x", "blockers": []any{},
			"predecessor": nil, "disposition": []any{}}} {
		rechained(t, field, unproven, frozen, func(b map[string]any) {
			_, record := adoptionOf(b, "D@1")
			obj(record, "plan")[field] = v
		})
	}
}

func TestMaterialityCoversWhatThePlanAffects(t *testing.T) { // N5
	l := governedRelease(t)
	approveAll(t, l)
	succeeded(t, l, "D@2", "B", "D@1", "a")
	must(qualify(l, "P:ab", "x", Targeted))
	manifest := must(compileBoth(l, maps.Clone(l.reviewHeads)))
	rechained(t, "lowered", unproven, must(l.ExportRelease(manifest)), func(b map[string]any) {
		_, record := adoptionOf(b, "D@2")
		tiers := obj(record, "materiality")["tiers"].([]any)
		for _, pair := range tiers {
			pair.([]any)[1] = Mechanical
		}
	})
}

func TestARemovalOfGovernanceIsRechecked(t *testing.T) { // N6
	l := releaseWorld(t, contributor("auth1"), g("auth1", "source_reviewer"))
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	p := prop("D@2", "B", "D@1")
	p.Author = "auth1"
	adoptNew(t, l, p, accepted(t, l, "q1", "D@1"), "c")
	ok(t, reviewBy(l, "P:ab", "rr", approved))
	part := must(l.AuthorizePartial(l.head, "P", "S", []string{"P:ab"}, "steward", "synthetic selection"))
	manifest := must(l.CompileCandidate(l.head, "P", "S", []string{"P:ab"}, []string{l.reviewHeads["P:ab"]},
		custodian, nil, &part))
	rechained(t, "by the author", badDecision, must(l.ExportRelease(manifest)), func(b map[string]any) {
		_, record := adoptionOf(b, "D@2")
		obj(record, "materiality")["reviewer"] = "auth1"
		for _, x := range logEntries(b) {
			if entry := x.([]any); entry[0] == "D@2" && entry[2] == assessed {
				entry[1] = "auth1"
			}
		}
	})
}

func TestAWithdrawalIsRechecked(t *testing.T) { // N6
	l := releaseWorld(t, contributor("auth1"), g("auth1", "steward"), g("auth1", "source_reviewer"))
	p := prop("D@1", "A", "")
	p.Author = "auth1"
	adoptNew(t, l, p, "", "a")
	finding := must(l.ReportBlock("D@1", []string{"a"}, "r2", "synthetic", l.Head()))
	ok(t, l.ResolveBlock(finding, "steward", "r3", "synthetic", l.Head(), "withdrawn"))
	succeeded(t, l, "D@2", "B", "D@1", "a")
	ok(t, l.ResolveBlock(finding, "steward", "r3", "synthetic", l.Head(), "resolved_by_successor"))
	frozen := ownRelease(t, l)
	for slot, kind := range map[int]string{2: blockDisposed, 3: blockReviewed} {
		rechained(t, kind, badDecision, frozen, func(b map[string]any) {
			for _, snap := range obj(b, "independence", "ancestry") {
				d := snap.(map[string]any)["disposition"].([]any)
				if len(d) == 0 || d[0] != "withdrawn" {
					continue
				}
				was := d[slot]
				d[slot] = "auth1"
				for _, x := range logEntries(b) {
					if entryIs(x, "D@1", was.(string), kind) {
						x.([]any)[1] = "auth1"
					}
				}
			}
		})
		rechained(t, kind+" unlogged", unproven, frozen, func(b map[string]any) {
			obj(b, "independence")["log"] = entriesWhere(b, func(x []any) bool { return x[2] != kind })
		})
	}
}

func TestAScopeRecordNamesTheDecisionItScopes(t *testing.T) {
	l := governedRelease(t)
	succeeded(t, l, "D@2", "B", "D@1", "a")
	frozen := ownRelease(t, l)
	rechained(t, "superseded scope", unproven, frozen, func(b map[string]any) {
		_, record := adoptionOf(b, "D@1")
		obj(b, "independence", "scopes", obj(record, "plan")["scope"].(string))["proposal"] = "D@2"
	})
}

func TestNoDistinctionBetweenADecisionAndItsRevision(t *testing.T) {
	l := governedRelease(t)
	succeeded(t, l, "D@2", "B", "D@1", "a")
	recommitted(t, "revision", unproven, ownRelease(t, l), func(b map[string]any) {
		obj(b, "independence")["log"] = append(logEntries(b),
			[]any{"D@2", "r4", distinguished, "D@1"}, []any{"D@1", "r4", distinguished, "D@2"})
	})
}

func TestALowerTierStandsOnExactlyOneChange(t *testing.T) {
	l := governedRelease(t)
	old := approveAll(t, l)
	succeeded(t, l, "D@2", "B", "D@1", "a")
	succeeded(t, l, "D@3", "C", "D@2", "a")
	ok(t, reviewBy(l, "P:ab", "rr", approved))
	manifest := must(compileBoth(l, map[string]string{"P:ab": l.reviewHeads["P:ab"], "P:c": old["P:c"]}))
	prior := old["P:ab"]
	rechained(t, "two changes", "invalid_historical_review", must(l.ExportRelease(manifest)),
		func(b map[string]any) {
			rid := counted(b, 0)
			for _, table := range []map[string]any{obj(b, "reviews"), obj(b, "independence", "reviews")} {
				review := obj(table, rid)
				review["tier"], review["prior"], review["transitions"] = Targeted, prior, []any{}
			}
			obj(b, "independence", "reviews")[prior] = must(parsed(l.reviews[prior]))
			obj(b, "independence", "cuts")[prior] = l.reviewCuts[prior]
		})
}

func TestFormat2aIsTheSameHistory(t *testing.T) { // N4
	frozen := []byte(historical(t, "2a")[0].Bundle)
	recommitted(t, "adopted twice", unproven, frozen, func(b map[string]any) {
		log := logEntries(b)
		obj(b, "independence")["log"] = append(log, log[len(log)-1])
	})
	for name, change := range map[string]mutation{
		"cut": func(b map[string]any) { allCuts(b, 1) },
		"renamed": func(b map[string]any) {
			for _, x := range logEntries(b) {
				if x.([]any)[1] == "source-reviewer" {
					x.([]any)[1] = "nobody"
				}
			}
		},
		"dropped": func(b map[string]any) {
			e := obj(b, "independence")
			e["log"] = entriesWhere(b, func(x []any) bool { return x[2] == authored || x[2] == adopted })
			allCuts(b, len(logEntries(b)))
		},
	} {
		recommitted(t, name, unproven, frozen, change)
	}
}

func refuses(t *testing.T, name, code string, act func()) {
	t.Helper()
	got := ""
	if err := guard(unproven, act); err != nil {
		got = err.Error()
	}
	if got != code {
		t.Errorf("%s: %q, want %q", name, got, code)
	}
}

func TestEachLogRule(t *testing.T) {
	proposals := map[string]Proposal{"A": prop("A", "a", ""), "B": prop("B", "b", "")}
	log := []Participation{{"A", "agent", authored, ""}, {"B", "agent", authored, ""},
		{"A", "r1", scoped, ""}, {"A", "r1", assessed, ""}, {"A", "steward", adopted, ""}}
	both := []Participation{{"A", "r2", distinguished, "B"}, {"B", "r2", distinguished, "A"}}
	refuses(t, "genuine", "", func() { newHistory(slices.Concat(log, both), proposals, badDecision) })
	for name, extra := range map[string][]Participation{
		"repeated":      log[2:3],
		"adopted twice": {{"A", "r2", adopted, ""}},
		"one direction": both[:1],
	} {
		refuses(t, name, unproven, func() { newHistory(slices.Concat(log, extra), proposals, badDecision) })
	}
}

func TestEachTransitionRule(t *testing.T) {
	proposals := map[string]Proposal{"A": prop("A", "a", "")}
	wire := func(v any) any { return must(decodeJSON(must(json.Marshal(v)))) }
	before := Snapshot{Active: [][2]string{{"X", "x"}}, SourceDigest: "s", Blockers: []string{"f"},
		Disposition: []string{}}
	base := must(Digest(before))
	step := func(kind, subject string, active [][2]string, blockers []string) Snapshot {
		return Snapshot{Active: active, SourceDigest: "s", Blockers: blockers, Predecessor: &base,
			Disposition: []string{kind, subject, "", "", ""}}
	}
	check := func(name, code string, snap Snapshot) {
		successor := snap
		successor.Disposition = []string{}
		record := provenAdoption{}
		record.Plan.Proposal, record.Plan.Base, record.Plan.Scope = "A", base, "a"
		record.Plan.ProposalDigest = digestOf(wire(proposals["A"]))
		raw := wire(map[string]any{"proposals": proposals, "ancestry": map[string]any{"h": snap},
			"adoptions": map[string]any{"h": map[string]any{"plan": map[string]any{"successor": successor}}}})
		e := proof{Proposals: proposals, Adoptions: map[string]provenAdoption{"h": record}}
		refuses(t, name, code, func() { checkTransition(raw, e, "h", before, snap) })
	}
	x, both, none := [][2]string{{"X", "x"}}, [][2]string{{"A", "a"}, {"X", "x"}}, [][2]string{}
	f, fg, g := []string{"f"}, []string{"f", "g"}, []string{"g"}
	check("adopt", "", step("adopt", "", both, f))
	check("block", "", step("block", "g", x, fg))
	check("retained", "", step("retained", "f", x, []string{}))
	check("withdrawn", "", step("withdrawn", "f", none, f))
	elsewhere, longer := step("block", "g", x, fg), step("block", "g", x, fg)
	elsewhere.SourceDigest, longer.Disposition = "other", append(longer.Disposition, "")
	reviewed, inquired := step("block", "g", x, fg), step("block", "g", x, fg)
	reviewed.Disposition, inquired.Disposition = []string{"block", "g", "", "x", ""}, []string{"block", "g", "", "", "x"}
	for name, snap := range map[string]Snapshot{
		"block reviewed":    reviewed,
		"block inquired":    inquired,
		"another source":    elsewhere,
		"another act":       longer,
		"listed twice":      step("adopt", "", [][2]string{{"A", "a"}, {"A", "a"}, {"X", "x"}}, f),
		"block adds":        step("block", "g", both, fg),
		"block held":        step("block", "f", x, []string{"f", "f"}),
		"retained adds":     step("retained", "f", both, []string{}),
		"retained keeps":    step("retained", "f", x, f),
		"withdrawn adds":    step("withdrawn", "f", [][2]string{{"A", "a"}}, f),
		"withdrawn unheld":  step("withdrawn", "g", none, f),
		"unknown act":       step("unknown", "f", none, f),
		"also removes":      step("adopt", "", [][2]string{{"A", "a"}}, f),
		"also adds":         step("adopt", "", append(slices.Clone(both), [2]string{"Y", "y"}), f),
		"also lifts":        step("adopt", "", both, []string{}),
		"block removes":     step("block", "g", none, fg),
		"block replaces":    step("block", "g", x, g),
		"retained removes":  step("retained", "f", none, []string{}),
		"retained unheld":   step("retained", "g", x, f),
		"withdrawn nothing": step("withdrawn", "f", x, f),
		"withdrawn lifts":   step("withdrawn", "f", none, []string{}),
	} {
		check(name, unproven, snap)
	}
}

func successorRelease(t *testing.T) (map[string]string, []byte) {
	t.Helper()
	l := governedRelease(t)
	old := approveAll(t, l)
	other := prop("E@1", "A", "")
	other.Rule = "other"
	ok(t, l.Propose(other)) // recorded, never adopted
	succeeded(t, l, "D@2", "B", "D@1", "a")
	latest := must(qualify(l, "P:ab", "x", Targeted))
	manifest := must(compileBoth(l, map[string]string{"P:ab": latest, "P:c": old["P:c"]}))
	return old, must(l.ExportRelease(manifest))
}

func TestHistoryStartsEmptyAndAccountsForEveryAdoption(t *testing.T) {
	old, frozen := successorRelease(t)
	rechained(t, "disposed root", unproven, frozen, func(b map[string]any) {
		for _, snap := range obj(b, "independence", "ancestry") {
			if s := snap.(map[string]any); s["predecessor"] == nil {
				s["disposition"] = []any{"retained", "x", "y", "z", "w"}
			}
		}
	})
	recommitted(t, "extra adopted entry", unproven, frozen, func(b map[string]any) {
		obj(b, "independence")["log"] = append(logEntries(b), []any{"E@1", "steward", adopted, ""})
	})
	// After the next adoption, claiming the snapshot before it.
	recommitted(t, "approved later", unproven, frozen, func(b map[string]any) {
		obj(b, "independence", "cuts")[old["P:c"]] = len(logEntries(b))
	})
}

func TestAWithdrawalHasTwoPeople(t *testing.T) {
	l := releaseWorld(t)
	adoptNew(t, l, prop("D@1", "A", ""), "", "a")
	finding := must(l.ReportBlock("D@1", []string{"a"}, "r2", "synthetic", l.Head()))
	ok(t, l.ResolveBlock(finding, "steward", "r3", "synthetic", l.Head(), "withdrawn"))
	succeeded(t, l, "D@2", "B", "D@1", "a")
	ok(t, l.ResolveBlock(finding, "steward", "r3", "synthetic", l.Head(), "resolved_by_successor"))
	rechained(t, "one person", unproven, ownRelease(t, l), func(b map[string]any) {
		for _, snap := range obj(b, "independence", "ancestry") {
			d := snap.(map[string]any)["disposition"].([]any)
			if len(d) > 0 && d[0] == "withdrawn" {
				d[3] = "steward"
			}
		}
		for _, x := range logEntries(b) {
			if entryIs(x, "D@1", "r3", blockReviewed) {
				x.([]any)[1] = "steward"
			}
		}
	})
}

func TestFormat2aDecisionsWereAdopted(t *testing.T) {
	recommitted(t, "unadopted", unproven, []byte(historical(t, "2a")[0].Bundle), func(b map[string]any) {
		obj(b, "independence")["log"] = entriesWhere(b, func(x []any) bool { return x[2] != adopted })
		allCuts(b, len(logEntries(b)))
	})
}
