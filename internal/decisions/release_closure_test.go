package decisions

// RFD 0002 §8.1 (T37-T40): release closure, profile commitment and historical
// formats. The fixtures under tests/fixtures/releases were exported by the
// reference at the commit each file names, not by the code under test.

import (
	"bytes"
	"encoding/json"
	"maps"
	"os"
	"reflect"
	"strings"
	"testing"
)

const unreferenced = "unreferenced_frozen_dependency"

type mutation = func(map[string]any)

// releasedBoth adopts one decision in each profile and releases P.
func get(v any, key string) any { return v.(map[string]any)[key] }

func equal(a, b any) bool { return reflect.DeepEqual(a, b) }

// spare is a well-formed record nothing refers to.
func spare(table map[string]any) any {
	if len(table) == 0 {
		return map[string]any{"target": "x", "proposal_digest": "x", "profile": "P", "source": "S",
			"occurrences": []any{}, "reviewer": "x", "reason": "x"}
	}
	return table[anyKey(table)]
}

func addSpare(path ...string) mutation {
	return func(b map[string]any) { obj(b, path...)["unused"] = spare(obj(b, path...)) }
}

// ownKey adds a second evidence record that answers to its own digest or key.
func ownKey(section string) mutation {
	return func(b map[string]any) {
		table := obj(b, "independence", section)
		record := maps.Clone(obj(table, anyKey(table)))
		if section == "proposals" {
			record["ref"] = "unused"
			table["unused"] = record
			return
		}
		record["reviewer"] = "nobody"
		table[must(Digest(record))] = record
	}
}

func releasedBoth(t *testing.T, extra ...Grant) (*Ledger, string, []byte) {
	t.Helper()
	l := governedRelease(t, extra...)
	q := prop("Q@1", "A", "")
	q.Profile = "Q"
	adoptNew(t, l, q, "", "a")
	manifest := must(compileBoth(l, approveAll(t, l)))
	return l, manifest, must(l.ExportRelease(manifest))
}

// readdressed applies mutate, recommits every digest the manifest holds
// directly, and returns the bundle with its new manifest ID.
func readdressed(t *testing.T, frozen []byte, mutate mutation) ([]byte, string) {
	t.Helper()
	raw, _ := edited(t, frozen, "", false, func(b map[string]any) {
		mutate(b)
		m := obj(b, "manifest")
		if _, has := m["independence"]; has {
			m["independence"] = must(Digest(b["independence"]))
		}
		if _, has := m["format"]; has {
			records, pairs := obj(b, "profiles"), []any{}
			for _, name := range keys(records) {
				pairs = append(pairs, []any{name, must(Digest(records[name]))})
			}
			m["profiles"] = pairs
		}
	})
	v := must(decodeJSON(raw))
	return raw, digestOf(get(v, "manifest"))
}

func altered(t *testing.T, name, code string, frozen []byte, manifest string, mutate mutation) {
	t.Helper()
	payload, _ := edited(t, frozen, manifest, false, mutate)
	if got := replayErr(payload, manifest); got != code {
		t.Errorf("%s: %q, want %q", name, got, code)
	}
}

func recommitted(t *testing.T, name, code string, frozen []byte, mutate mutation) {
	t.Helper()
	payload, manifest := readdressed(t, frozen, mutate)
	if got := replayErr(payload, manifest); got != code {
		t.Errorf("%s: %q, want %q", name, got, code)
	}
}

func add(path []string, key string, value any) mutation {
	return func(b map[string]any) { obj(b, path...)[key] = value }
}

func firstAdoption(b map[string]any) map[string]any {
	adoptions := obj(b, "independence", "adoptions")
	return obj(adoptions, anyKey(adoptions))
}

func TestReleaseRefusesExtraRecordsInEveryCollection(t *testing.T) {
	_, manifest, frozen := releasedBoth(t)
	for _, section := range []string{"proposals", "scopes", "findings", "artifacts", "reviews"} {
		altered(t, section, unreferenced, frozen, manifest, addSpare(section))
	}
	altered(t, "unknown section", unreferenced, frozen, manifest, add(nil, "notes", map[string]any{}))
	doubled := bytes.Replace(frozen, []byte(`"partial":null`), []byte(`"partial":{"a":1},"partial":null`), 1)
	if got := replayErr(doubled, manifest); got != "non_canonical_release_encoding" || bytes.Equal(doubled, frozen) {
		t.Errorf("duplicate key: %q", got)
	}
	evidence := []string{"independence"}
	for name, mutate := range map[string]mutation{
		"log": func(b map[string]any) {
			e := obj(b, "independence")
			e["log"] = append(e["log"].([]any), []any{"D@1", "steward", retained, ""},
				[]any{"D@1", "nobody", retentionReviewed, ""})
		},
		"cuts":            add([]string{"independence", "cuts"}, "unused", 0),
		"reviews":         addSpare("independence", "reviews"),
		"ancestry":        addSpare("independence", "ancestry"),
		"scopes":          ownKey("scopes"),
		"adoptions":       addSpare("independence", "adoptions"),
		"adoption record": func(b map[string]any) { firstAdoption(b)["note"] = "x" },
		"adjudications": func(b map[string]any) {
			obj(firstAdoption(b), "adjudications")["unused"] = []any{"x", 0}
		},
		"proposals": ownKey("proposals"),
		"section":   add(evidence, "extra", map[string]any{}),
	} {
		recommitted(t, "evidence "+name, unreferenced, frozen, mutate)
	}
}

func TestSupplementaryMaterialIsOutsideTheVerifiedClosure(t *testing.T) {
	_, manifest, frozen := releasedBoth(t)
	plain := must(ReplayFrozen(frozen, manifest))
	payload, _ := edited(t, frozen, manifest, false, add(nil, "supplementary",
		map[string]any{"reviews": map[string]any{"forged": 1}, "a-note": "synthetic"}))
	out := must(ReplayFrozen(payload, manifest))
	want := strings.Replace(string(plain), `"unverified_supplementary":[]`,
		`"unverified_supplementary":["a-note","reviews"]`, 1)
	if string(out) != want {
		t.Errorf("%s", out)
	}
	altered(t, "stand-in", "invalid_or_missing_frozen_dependency", frozen, manifest, func(b map[string]any) {
		b["supplementary"] = map[string]any{"reviews": b["reviews"]}
		b["reviews"] = map[string]any{}
	})
	altered(t, "not an object", "invalid_historical_schema", frozen, manifest, add(nil, "supplementary", []any{"x"}))
}

func TestManifestCommitsToEveryProfileRevision(t *testing.T) {
	_, manifest, frozen := releasedBoth(t)
	v := must(decodeJSON(frozen))
	m, records := get(v, "manifest"), get(v, "profiles")
	want := []any{[]any{"P", digestOf(get(records, "P"))}, []any{"Q", digestOf(get(records, "Q"))}}
	if !equal(get(m, "profiles"), want) || !equal(get(m, "format"), json.Number("3")) {
		t.Fatalf("%v", m)
	}
	if _, same, _ := releasedBoth(t); same != manifest {
		t.Fatal("identical inputs gave a different release")
	}
	other := g("extra", "steward")
	other.Profiles = []string{"Q"}
	unreleased := g("extra", "steward")
	unreleased.Profiles = []string{"Z"}
	for _, grant := range []Grant{other, unreleased} {
		if _, changed, _ := releasedBoth(t, grant); changed == manifest {
			t.Errorf("%v left the release identity unchanged", grant.Profiles)
		}
	}
}

func TestProfileSubstitutionIsRefused(t *testing.T) {
	_, manifest, frozen := releasedBoth(t)
	const code = "invalid_historical_profile"
	record := func(b map[string]any, name string) map[string]any { return obj(b, "profiles", name) }
	clearDecisions := func(b map[string]any) { record(b, "Q")["decisions"] = []any{} }
	altered(t, "grant added", code, frozen, manifest, func(b map[string]any) {
		p := record(b, "P")
		p["grants"] = append(p["grants"].([]any),
			map[string]any{"actor": "intruder", "role": "steward", "human": true, "sources": []any{"S"}})
	})
	// Still sorted and consistent: only the revision digest can notice.
	altered(t, "authority edited in place", code, frozen, manifest, func(b map[string]any) {
		grant := record(b, "P")["grants"].([]any)[0].(map[string]any)
		grant["human"] = grant["human"] != true
	})
	altered(t, "decisions", code, frozen, manifest, clearDecisions)
	altered(t, "added", code, frozen, manifest, func(b map[string]any) { obj(b, "profiles")["Z"] = record(b, "Q") })
	altered(t, "swapped", code, frozen, manifest, func(b map[string]any) {
		p := obj(b, "profiles")
		p["P"], p["Q"] = p["Q"], p["P"]
	})
	altered(t, "released removed", "invalid_historical_scope", frozen, manifest,
		func(b map[string]any) { delete(obj(b, "profiles"), "P") })
	altered(t, "other removed", code, frozen, manifest, func(b map[string]any) { delete(obj(b, "profiles"), "Q") })
	altered(t, "manifest list", "invalid_historical_manifest", frozen, manifest,
		func(b map[string]any) { obj(b, "manifest")["profiles"] = []any{} })

	// A forger who recommits still has to agree with the snapshot.
	recommitted(t, "cleared", code, frozen, clearDecisions)
	recommitted(t, "other decision", code, frozen, func(b map[string]any) {
		record(b, "P")["decisions"].([]any)[0].([]any)[2] = "D@0"
	})
	recommitted(t, "active profile dropped", code, frozen, func(b map[string]any) { delete(obj(b, "profiles"), "Q") })
	recommitted(t, "misnamed", code, frozen, func(b map[string]any) { record(b, "Q")["profile"] = "P" })
	recommitted(t, "unknown field", unreferenced, frozen, func(b map[string]any) { record(b, "Q")["note"] = "x" })
}

func TestCrossProfileApprovalsCannotBeSubstituted(t *testing.T) {
	l, manifest, frozen := releasedBoth(t)
	ok(t, reviewBy(l, "Q:a", "rr", approved))
	scope := must(l.AuthorizePartial(l.head, "Q", "S", []string{"Q:a"}, "steward", "only a"))
	release := must(l.CompileCandidate(l.head, "Q", "S", []string{"Q:a"}, []string{l.reviewHeads["Q:a"]},
		custodian, nil, &scope))
	q := must(l.ExportRelease(release))
	refused(t, l, "missing_or_extra_review", func() error {
		return second(l.CompileCandidate(l.head, "P", "S", []string{"P:ab", "P:c"},
			[]string{l.reviewHeads["Q:a"], l.reviewHeads["P:c"]}, custodian, nil, nil))
	})
	refused(t, l, "missing_or_extra_review", func() error {
		return second(l.CompileCandidate(l.head, "Q", "S", []string{"Q:a"}, []string{l.reviewHeads["P:ab"]},
			custodian, nil, &scope))
	})

	// The whole of Q's approved selection, presented as a release of P.
	payload, id := readdressed(t, q, func(b map[string]any) {
		obj(b, "manifest")["profile"], obj(b, "partial")["profile"] = "P", "P"
		obj(b, "manifest")["partial_scope"] = must(Digest(b["partial"]))
	})
	if got := replayErr(payload, id); got != "invalid_historical_artifact" {
		t.Error(got)
	}
	if got := replayErr(payload, release); got != "invalid_historical_manifest" {
		t.Error(got)
	}
	other := must(decodeJSON(q))
	altered(t, "evidence", "invalid_historical_independence", frozen, manifest,
		add(nil, "independence", get(other, "independence")))
	altered(t, "artifacts", "invalid_historical_independence", frozen, manifest,
		add(nil, "artifacts", get(other, "artifacts")))
}

func TestStaleDecisionReferencesAreRefused(t *testing.T) {
	l := governedRelease(t)
	old := approveAll(t, l)
	first := must(compileBoth(l, old))
	before := must(decodeJSON(must(l.ExportRelease(first))))
	q := accepted(t, l, "q1", "D@1")
	adoptNew(t, l, prop("D@2", "B", "D@1"), q, "a")
	refused(t, l, "stale_rendering_binding", compileErr(l, old))
	frozen := must(l.ExportRelease(must(compileBoth(l, approveAll(t, l)))))

	recommitted(t, "superseded revision", "invalid_historical_profile", frozen,
		add([]string{"profiles"}, "P", get(get(before, "profiles"), "P")))

	stale := get(get(before, "manifest"), "reviews").([]any)[0].(string)
	recommitted(t, "stale approval", "invalid_historical_binding", frozen, func(b map[string]any) {
		reviews := obj(b, "manifest")["reviews"].([]any)
		replaced := reviews[0].(string)
		reviews[0] = stale
		delete(obj(b, "reviews"), replaced)
		obj(b, "reviews")[stale] = get(get(before, "reviews"), stale)
		for _, table := range []string{"reviews", "cuts"} {
			delete(obj(b, "independence", table), replaced)
			obj(b, "independence", table)[stale] = get(get(get(before, "independence"), table), stale)
		}
	})
}

type historicalRelease struct {
	Name       string `json:"name"`
	ManifestID string `json:"manifest_id"`
	Bundle     string `json:"bundle"`
	Replay     string `json:"replay"`
}

func historical(t *testing.T, format string) []historicalRelease {
	t.Helper()
	var file struct {
		Releases []historicalRelease `json:"releases"`
	}
	ok(t, json.Unmarshal(must(os.ReadFile("../../tests/fixtures/releases/format-"+format+".json")), &file))
	if len(file.Releases) == 0 {
		t.Fatal("no historical releases for format " + format)
	}
	return file.Releases
}

func assurance(format, manifest, independence, profiles string, uncommitted ...any) map[string]any {
	if uncommitted == nil {
		uncommitted = []any{}
	}
	eligibility := "not_reevaluated_by_replay"
	if format == "3" {
		eligibility = "recorded_grants_checked_not_authenticated"
	}
	return map[string]any{
		"content_integrity": map[string]any{"status": "matches_expected_manifest_id", "expected_manifest": manifest,
			"release_format": format, "uncommitted_sections": uncommitted, "unverified_supplementary": []any{}},
		"authenticity": "not_established_no_signatures",
		"approval": map[string]any{"basis": "recorded_fixture_checks_only", "eligibility": eligibility,
			"independence": independence, "profile_revisions": profiles, "real_world_qualification": "not_established"},
	}
}

func checkAssurance(t *testing.T, out []byte, want map[string]any) {
	t.Helper()
	var got map[string]any
	ok(t, json.Unmarshal(out, &got))
	if !reflect.DeepEqual(got["assurance"], want) {
		t.Errorf("assurance %v", got["assurance"])
	}
}

func TestEarlierReleaseFormatsReconstructWithTheirOwnAssurance(t *testing.T) {
	for format, independence := range map[string]string{
		"1": "not_recorded", "2a": "rendering_reviews_only", "2": "rechecked",
	} {
		for _, release := range historical(t, format) {
			out, err := ReplayFrozen([]byte(release.Bundle), release.ManifestID)
			if err != nil {
				t.Errorf("format %s %s: %v", format, release.Name, err)
				continue
			}
			got, old := must(decodeJSON(out)), must(decodeJSON([]byte(release.Replay)))
			for _, key := range []string{"kind", "manifest", "artifacts"} {
				if !equal(get(got, key), get(old, key)) {
					t.Errorf("format %s %s: %s changed", format, release.Name, key)
				}
			}
			want := assurance(format, release.ManifestID, independence, "not_committed", "profiles")
			if scope := get(get(got, "manifest"), "partial_scope"); scope != nil && scope != "" {
				want["content_integrity"].(map[string]any)["recorded_not_verified"] =
					[]any{"partial.index", "partial.omitted"}
			}
			checkAssurance(t, out, want)
		}
	}
	_, manifest, frozen := releasedBoth(t)
	checkAssurance(t, must(ReplayFrozen(frozen, manifest)),
		assurance("3", manifest, "rechecked_with_recorded_block_acts", "committed"))
}

func TestEarlierReleaseFormatsAreClosedToo(t *testing.T) {
	for _, format := range []string{"1", "2a", "2"} {
		release := historical(t, format)[0]
		frozen, manifest := []byte(release.Bundle), release.ManifestID
		for _, section := range []string{"proposals", "scopes", "findings", "artifacts", "reviews"} {
			altered(t, format+" "+section, unreferenced, frozen, manifest, addSpare(section))
		}
		altered(t, format+" section", unreferenced, frozen, manifest, add(nil, "notes", map[string]any{}))
		if format != "1" {
			recommitted(t, format+" cuts", unreferenced, frozen, add([]string{"independence", "cuts"}, "unused", 0))
		}
	}
	release := historical(t, "1")[0]
	altered(t, "evidence on format 1", unreferenced, []byte(release.Bundle), release.ManifestID,
		add(nil, "independence", map[string]any{}))

	release = historical(t, "2a")[0]
	recommitted(t, "2a participant", "non_independent_historical_review", []byte(release.Bundle),
		func(b map[string]any) {
			rid := obj(b, "manifest")["reviews"].([]any)[0].(string)
			e := obj(b, "independence")
			e["log"] = append(e["log"].([]any), []any{"D@1", "steward", retained, ""},
				[]any{"D@1", obj(b, "reviews", rid)["reviewer"], retentionReviewed, ""})
			obj(e, "cuts")[rid] = len(e["log"].([]any))
		})
}

func TestACurrentReleaseCannotBeReadAsAnEarlierOne(t *testing.T) {
	_, manifest, frozen := releasedBoth(t)
	for _, drop := range [][]string{{"format", "profiles"}, {"format", "profiles", "independence"}} {
		payload, _ := edited(t, frozen, manifest, false, func(b map[string]any) {
			for _, key := range drop {
				delete(obj(b, "manifest"), key)
			}
			b["profiles"] = []any{"P", "Q"}
			if len(drop) == 3 {
				delete(b, "independence")
			}
		})
		if got := replayErr(payload, manifest); got != "invalid_historical_manifest" {
			t.Error(got)
		}
	}
	for name, mutate := range map[string]mutation{
		"newer":      func(m map[string]any) { m["format"] = 4 },
		"mistyped":   func(m map[string]any) { m["format"] = "3" },
		"extra":      func(m map[string]any) { m["note"] = "x" },
		"no format":  func(m map[string]any) { delete(m, "format") },
		"no steward": func(m map[string]any) { delete(m, "custodian") },
	} {
		payload, _ := edited(t, frozen, manifest, false, func(b map[string]any) { mutate(obj(b, "manifest")) })
		v := must(decodeJSON(payload))
		if got := replayErr(payload, digestOf(get(v, "manifest"))); got != "unknown_release_format" {
			t.Errorf("%s: %q", name, got)
		}
	}
}
