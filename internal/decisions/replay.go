package decisions

// Ledger-free replay of a frozen bundle (RFD 0002 §8). parse.go admits only a
// strictly formed bundle; this file decides whether what it says holds. Digests
// are taken over the bundle's own values, never over a re-encoding of a struct.

import (
	"encoding/json"
	"slices"
	"strings"
)

type replayBundle struct {
	Manifest        Manifest                   `json:"manifest"`
	SourceUniverses map[string][]string        `json:"source_universes"`
	Profiles        json.RawMessage            `json:"profiles"` // a list before format 3
	Snapshot        Snapshot                   `json:"snapshot"`
	Proposals       map[string]Proposal        `json:"proposals"`
	Scopes          map[string]Scope           `json:"scopes"`
	Findings        map[string]Finding         `json:"findings"`
	Artifacts       map[string]Artifact        `json:"artifacts"`
	Reviews         map[string]Review          `json:"reviews"`
	Partial         *PartialScope              `json:"partial"`
	Independence    proof                      `json:"independence"`
	Supplementary   map[string]json.RawMessage `json:"supplementary"`
}

// proof is the participation evidence as replay reads it.
type proof struct {
	Log       []Participation           `json:"log"`
	Cuts      map[string]int            `json:"cuts"`
	Reviews   map[string]Review         `json:"reviews"`
	Governed  map[string][]string       `json:"governed"` // format 2a only
	Ancestry  map[string]Snapshot       `json:"ancestry"`
	Scopes    map[string]Scope          `json:"scopes"`
	Adoptions map[string]provenAdoption `json:"adoptions"`
	Proposals map[string]Proposal       `json:"proposals"`
}

type provenAdoption struct {
	Cut           int                  `json:"cut"`
	Adjudications map[string]selection `json:"adjudications"`
	Plan          struct {
		Proposal string `json:"proposal"`
		Scope    string `json:"scope"`
	} `json:"plan"`
	Materiality struct {
		Plan     string `json:"plan"`
		Reviewer string `json:"reviewer"`
	} `json:"materiality"`
}

// ReplayFrozen verifies a frozen manifest and its dependencies without a live
// ledger and returns the reconstructed fixture bytes with a statement of what
// was checked. expectedManifest must be held outside the bundle. This is content
// integrity, not authenticity, renewed authority or scholarly approval.
func ReplayFrozen(payload []byte, expectedManifest string) (out []byte, err error) {
	raw, err := parseBundle(payload)
	if err != nil {
		return nil, err
	}
	var b replayBundle
	format := ""
	err = guard("invalid_or_missing_frozen_dependency", func() {
		m := part(raw, "manifest")
		if digestOf(m) != expectedManifest {
			deny("invalid_historical_manifest")
		}
		if digestOf(part(raw, "snapshot")) != part(m, "snapshot") {
			deny("invalid_historical_manifest")
		}
		format = formatOf(raw)
		top := raw.(map[string]any)
		if format != "1" {
			evidence, present := top["independence"]
			if !present || digestOf(evidence) != part(m, "independence") {
				deny("invalid_historical_independence")
			}
		}
		shaped := map[string]any{"supplementary": map[string]any{}}
		for name, v := range top {
			shaped[name] = v
		}
		checkShape(shaped, bundleShape(format))
		require(json.Unmarshal(payload, &b) == nil)
	})
	if err != nil {
		return nil, err
	}
	if format != "1" {
		err = guard("invalid_historical_independence", func() {
			const review, decision = "non_independent_historical_review", "non_independent_historical_decision"
			evidence := part(raw, "independence")
			if format == "2a" {
				checkRenderingIndependence(evidence, b.Independence, b.Manifest.Reviews, review)
				return
			}
			// Only declared artifacts: an unreferenced one is never consulted.
			declared := map[string]Artifact{}
			for _, a := range b.Manifest.Declared {
				declared[a] = at(b.Artifacts, a)
			}
			checkIndependence(evidence, b.Independence, b.Manifest.Snapshot, declared, b.Manifest.Reviews, review, decision)
		})
		if err != nil {
			return nil, err
		}
	}
	err = guard("invalid_or_missing_frozen_dependency", func() {
		rows := reconstruct(raw, b, format)
		checkClosure(raw, b, format)
		out = canonical(map[string]any{"kind": "synthetic_rehearsal_only", "manifest": part(raw, "manifest"),
			"artifacts": rows, "assurance": assuranceOf(format, expectedManifest, b)})
	})
	if err != nil {
		return nil, err
	}
	return out, nil
}

// --- release closure, profiles and formats (RFD 0002 §8.1) ---------------------
// Format 1 has no participation evidence; 2a and 2 commit it but not the profile
// list; 3 commits both. Earlier formats are reconstructed, never upgraded.

func formatOf(raw any) string {
	m, ok := part(raw, "manifest").(map[string]any)
	require(ok)
	const first = "artifacts custodian declared partial_reason partial_scope profile reviews snapshot source"
	const second = "artifacts custodian declared independence partial_reason partial_scope profile reviews snapshot source"
	const third = "artifacts custodian declared format independence partial_reason partial_scope profile profiles reviews snapshot source"
	switch fields := strings.Join(keys(m), " "); {
	case fields == third && m["format"] == json.Number("3"):
		return "3"
	case fields == second:
		if evidence, ok := raw.(map[string]any)["independence"].(map[string]any); ok {
			if _, older := evidence["governed"]; older {
				return "2a"
			}
		}
		return "2"
	case fields == first:
		return "1"
	}
	deny("unknown_release_format")
	return ""
}

// strictlySorted reports an ordered list with no repeat.
func strictlySorted(xs []string) bool {
	for i := 1; i < len(xs); i++ {
		if xs[i] <= xs[i-1] {
			return false
		}
	}
	return true
}

func set(xs []string) map[string]bool {
	out := map[string]bool{}
	for _, x := range xs {
		out[x] = true
	}
	return out
}

// releasedProfiles returns the profile names, and the records from format 3 on.
func releasedProfiles(b replayBundle, format string) ([]string, map[string]profileRecord) {
	if format != "3" {
		var names []string
		require(json.Unmarshal(b.Profiles, &names) == nil)
		return names, nil
	}
	var records map[string]profileRecord
	require(json.Unmarshal(b.Profiles, &records) == nil)
	return keys(records), records
}

// checkProfiles requires the bundle's profile records to be exactly those the
// manifest commits to.
func checkProfiles(raw any, b replayBundle, records map[string]profileRecord) {
	check := func(condition bool) {
		if !condition {
			deny("invalid_historical_profile")
		}
	}
	names := []string{}
	for _, pair := range b.Manifest.Profiles {
		names = append(names, pair[0])
	}
	check(strictlySorted(names) && len(records) == len(names))
	for _, name := range names {
		_, ok := records[name]
		check(ok)
	}
	decisions := map[string][][4]string{}
	for _, binding := range b.Snapshot.Active {
		ref, sid := binding[0], binding[1]
		p := at(b.Proposals, ref)
		_, listed := records[p.Profile]
		check(listed)
		decisions[p.Profile] = append(decisions[p.Profile], [4]string{p.Source, p.Rule, ref, sid})
	}
	for _, pair := range b.Manifest.Profiles {
		name, r := pair[0], records[pair[0]]
		check(digestOf(part(raw, "profiles", name)) == pair[1] && r.Profile == name)
		sources := []string{}
		for i, g := range r.Grants {
			check(i == 0 || compareGrants(r.Grants[i-1], g) < 0)
			check(strictlySorted(g.Sources))
			sources = append(sources, g.Sources...)
		}
		slices.Sort(sources)
		check(slices.Equal(r.Sources, slices.Compact(sources)))
		slices.SortFunc(decisions[name], func(a, b [4]string) int { return slices.Compare(a[:], b[:]) })
		check(slices.Equal(r.Decisions, decisions[name]))
	}
}

// checkPartial requires the recorded authorization to be for this release and
// by someone else. Its omitted artifact IDs and dependency index cannot be
// recomputed: a bundle does not carry the artifact index.
func checkPartial(raw any, b replayBundle) {
	check := func(condition bool) {
		if !condition {
			deny("invalid_historical_partial")
		}
	}
	m, p := b.Manifest, b.Partial
	if value(m.PartialScope) == "" { // absent, or recorded as the empty string compile was given
		check(p == nil && value(m.PartialReason) == "")
		return
	}
	check(p != nil && digestOf(part(raw, "partial")) == *m.PartialScope)
	check(p.Snapshot == m.Snapshot && p.Profile == m.Profile && p.Source == m.Source &&
		slices.Equal(p.Declared, m.Declared))
	check(m.PartialReason != nil && p.Reason == *m.PartialReason && !blank(p.Reason) && p.Steward != m.Custodian)
	declared := set(m.Declared)
	check(strictlySorted(p.Omitted) && !slices.ContainsFunc(p.Omitted, func(a string) bool { return declared[a] }))
	check(strictlySorted(p.OmittedOccurrences) && len(p.Omitted)+len(p.OmittedOccurrences) > 0)
}

// validReviewChain requires a review below Full to rest on an approved review of
// the same artifact. Format 1 recorded only the predecessor's ID.
func validReviewChain(reviews map[string]Review, counted []string, predecessorsRecorded bool) bool {
	for _, ref := range counted {
		for {
			review := at(reviews, ref)
			if review.Tier < Mechanical || review.Tier > Full {
				return false
			}
			if review.Tier == Full {
				break
			}
			if review.Prior == nil {
				return false
			}
			if !predecessorsRecorded {
				break
			}
			ref = *review.Prior
			old, ok := reviews[ref]
			if !ok || old.Artifact != review.Artifact || old.Disposition != approved ||
				(review.Tier == Mechanical && review.Content != old.Content) {
				return false
			}
		}
	}
	return true
}

func reconstruct(raw any, b replayBundle, format string) []any {
	m, snap := b.Manifest, b.Snapshot
	check := func(condition bool, code string) {
		if !condition {
			deny(code)
		}
	}
	check(digestOf(part(raw, "source_universes")) == snap.SourceDigest, "invalid_historical_source")
	for _, ids := range b.SourceUniverses {
		check(strictlySorted(ids), "invalid_historical_source")
	}
	profiles, records := releasedProfiles(b, format)
	universe, known := b.SourceUniverses[m.Source]
	check(slices.Contains(profiles, m.Profile) && known && (format == "3" || strictlySorted(profiles)) &&
		len(m.Declared) > 0 && strictlySorted(m.Declared), "invalid_historical_scope")
	active := map[string]string{}
	for _, binding := range snap.Active {
		active[binding[0]] = binding[1]
	}
	check(len(active) == len(snap.Active), "invalid_historical_policy")
	for _, binding := range snap.Active {
		ref, sid := binding[0], binding[1]
		p, s := at(b.Proposals, ref), at(b.Scopes, sid)
		check(p.Ref == ref && digestOf(part(raw, "scopes", sid)) == sid &&
			s.ProposalDigest == digestOf(part(raw, "proposals", ref)) && s.SourceDigest == snap.SourceDigest &&
			s.Proposal == ref && len(s.Unresolved) == 0, "invalid_historical_policy")
	}
	if format == "3" {
		checkProfiles(raw, b, records)
	}
	for _, id := range snap.Blockers {
		at(b.Findings, id)
		check(digestOf(part(raw, "findings", id)) == id, "invalid_historical_finding")
	}
	checkPartial(raw, b)
	check(len(m.Declared) == len(m.Artifacts) && len(m.Declared) == len(m.Reviews), "invalid_historical_artifact")

	// What each occurrence is blocked and governed by, indexed once.
	source, blocked := set(universe), map[string]bool{}
	for _, id := range snap.Blockers {
		if f := b.Findings[id]; f.Profile == m.Profile && f.Source == m.Source {
			for _, o := range f.Occurrences {
				blocked[o] = true
			}
		}
	}
	type rule struct {
		key string
		ref []any
	}
	governing := map[string][]rule{}
	for _, binding := range snap.Active {
		ref, sid := binding[0], binding[1]
		p, s := b.Proposals[ref], b.Scopes[sid]
		if p.Profile == m.Profile && p.Source == m.Source {
			entry := rule{p.Rule, []any{ref, digestOf(part(raw, "proposals", ref)), sid}}
			for o := range set(s.Included) {
				governing[o] = append(governing[o], entry)
			}
		}
	}
	rows, covered := []any{}, map[string]bool{}
	for i, a := range m.Declared {
		aid, rid := m.Artifacts[i], m.Reviews[i]
		artifact, review := at(b.Artifacts, a), at(b.Reviews, rid)
		check(digestOf(part(raw, "artifacts", a)) == aid && artifact.ID == a &&
			digestOf(part(raw, "reviews", rid)) == rid && review.Artifact == a && review.Disposition == approved &&
			artifact.Profile == m.Profile && artifact.Source == m.Source, "invalid_historical_artifact")
		occurrences := []any{}
		ordered := slices.Clone(artifact.Occurrences)
		slices.Sort(ordered)
		for _, o := range ordered {
			check(!covered[o] && source[o], "invalid_historical_coverage")
			covered[o] = true
			check(!blocked[o], "invalid_historical_blocker")
			byRule := map[string]any{}
			for _, r := range governing[o] {
				_, twice := byRule[r.key]
				check(!twice, "invalid_historical_conflict")
				byRule[r.key] = r.ref
			}
			refs := []any{}
			for _, key := range keys(byRule) {
				refs = append(refs, byRule[key])
			}
			occurrences = append(occurrences, []any{o, refs})
		}
		binding := digestOf(map[string]any{"artifact": aid, "source_digest": snap.SourceDigest,
			"occurrences": occurrences})
		check(review.Binding == binding, "invalid_historical_binding")
		rows = append(rows, map[string]any{"artifact": a, "fixture_content": review.Content, "review": rid})
	}
	recorded, reviews := format != "1", b.Reviews
	if recorded {
		reviews = b.Independence.Reviews
	}
	check(validReviewChain(reviews, m.Reviews, recorded), "invalid_historical_review")
	omitted := []string{}
	for _, o := range universe {
		if !covered[o] {
			omitted = append(omitted, o)
		}
	}
	if value(m.PartialScope) == "" {
		check(len(omitted) == 0, "invalid_historical_coverage")
	} else {
		check(slices.Equal(omitted, b.Partial.OmittedOccurrences), "invalid_historical_coverage")
	}
	return rows
}

// checkClosure refuses any record the manifest does not reach, directly or
// transitively. "supplementary" is the one designated place for other material;
// nothing reads it. Records reached only through a digest cannot gain fields
// unnoticed.
func checkClosure(raw any, b replayBundle, format string) {
	refs, scopes := []string{}, []string{}
	for _, binding := range b.Snapshot.Active {
		refs, scopes = append(refs, binding[0]), append(scopes, binding[1])
	}
	exact(b.Proposals, refs)
	exact(b.Scopes, scopes)
	exact(b.Findings, b.Snapshot.Blockers)
	exact(b.Artifacts, b.Manifest.Declared)
	exact(b.Reviews, b.Manifest.Reviews)
	if format != "1" {
		checkEvidenceClosure(b.Independence, b.Manifest, format)
	}
}

func checkEvidenceClosure(e proof, m Manifest, format string) {
	referenced := func(condition bool) {
		if !condition {
			deny("unreferenced_frozen_dependency")
		}
	}
	seen, reviews := map[string]bool{}, []string{}
	for _, ref := range m.Reviews {
		for !seen[ref] {
			seen[ref], reviews = true, append(reviews, ref)
			review := at(e.Reviews, ref)
			if review.Tier >= Full || review.Prior == nil {
				break
			}
			ref = *review.Prior
		}
	}
	exact(e.Reviews, reviews)
	exact(e.Cuts, reviews)
	needed := 0
	for _, ref := range reviews {
		needed = max(needed, e.Cuts[ref])
	}
	if format == "2a" {
		exact(e.Governed, reviews)
	} else {
		chain, sids := []string{}, []string{}
		for head := &m.Snapshot; head != nil; head = at(e.Ancestry, *head).Predecessor {
			chain = append(chain, *head)
		}
		exact(e.Ancestry, chain)
		adopted := []string{}
		for _, h := range chain {
			snap := e.Ancestry[h]
			for _, binding := range snap.Active {
				sids = append(sids, binding[1])
			}
			if len(snap.Disposition) > 0 && snap.Disposition[0] == "adopt" {
				adopted = append(adopted, h)
			}
		}
		exact(e.Scopes, sids)
		exact(e.Adoptions, adopted)
		for _, h := range adopted {
			record, disposition := e.Adoptions[h], e.Ancestry[h].Disposition
			require(len(disposition) > 2)
			for _, id := range keys(record.Adjudications) {
				referenced(id == record.Plan.Scope || id == disposition[2])
			}
			needed = max(needed, record.Cut+1)
		}
	}
	referenced(len(e.Log) <= needed)
	authors := []string{}
	for _, entry := range e.Log {
		if entry.Kind == authored {
			authors = append(authors, entry.Proposal)
		}
	}
	exact(e.Proposals, authors)
}

// assuranceOf states what a successful replay does and does not establish.
func assuranceOf(format, expectedManifest string, b replayBundle) map[string]any {
	uncommitted, profiles := []any{"profiles"}, "not_committed"
	if format == "3" {
		uncommitted, profiles = []any{}, "committed"
	}
	supplementary := []any{}
	for _, name := range keys(b.Supplementary) {
		supplementary = append(supplementary, name)
	}
	independence := map[string]string{"1": "not_recorded", "2a": "rendering_reviews_only", "2": "rechecked",
		"3": "rechecked"}
	return map[string]any{
		"content_integrity": map[string]any{"status": "matches_expected_manifest_id",
			"expected_manifest": expectedManifest, "release_format": format, "uncommitted_sections": uncommitted,
			"unverified_supplementary": supplementary},
		"authenticity": "not_established_no_signatures",
		"approval": map[string]any{"basis": "recorded_fixture_checks_only",
			"eligibility": "not_reevaluated_by_replay", "independence": independence[format],
			"profile_revisions": profiles, "real_world_qualification": "not_established"},
	}
}

// --- independence ---------------------------------------------------------------

// seen is the log and the proposals known at one position.
func (p proof) seen(cut int) ([]Participation, map[string]Proposal) {
	require(cut >= 0 && cut <= len(p.Log))
	known := map[string]Proposal{}
	for _, entry := range p.Log[:cut] {
		if entry.Kind == authored {
			known[entry.Proposal] = at(p.Proposals, entry.Proposal)
		}
	}
	return p.Log[:cut], known
}

func familyAt(known map[string]Proposal, log []Participation, ref string) map[string]bool {
	at(known, ref)
	return familyOf(known, log, ref)
}

// checkRenderingIndependence is format 2a's check: it recorded what governed
// each review and nothing about adoptions.
func checkRenderingIndependence(raw any, e proof, counted []string, code string) {
	for _, ref := range counted {
		for {
			review := at(e.Reviews, ref)
			require(digestOf(part(raw, "reviews", ref)) == ref && review.Disposition == approved)
			log, known := e.seen(at(e.Cuts, ref))
			subjects := map[string]bool{}
			for _, governed := range at(e.Governed, ref) {
				for member := range familyAt(known, log, governed) {
					subjects[member] = true
				}
			}
			if disqualified(log, review.Reviewer, "rendering_approval", subjects) {
				deny(code)
			}
			if review.Tier >= Full || review.Prior == nil {
				break
			}
			ref = *review.Prior
		}
	}
}

// checkIndependence refuses unless every counted judgment under a release was
// independent: each counted review and the predecessors it relies on, then the
// adopting steward and counted source judgments of every governing decision. It
// is shared by compilation and frozen replay; callers run it inside guard. raw
// is the generic evidence its digests are taken over.
func checkIndependence(raw any, e proof, head string, artifacts map[string]Artifact, counted []string,
	reviewCode, decisionCode string) {
	chain := []string{}
	for h := &head; h != nil; h = at(e.Ancestry, *h).Predecessor {
		require(digestOf(part(raw, "ancestry", *h)) == *h)
		chain = append(chain, *h)
	}
	inChain := set(chain)
	snapshot := func(h string) Snapshot {
		require(inChain[h])
		return e.Ancestry[h]
	}
	disposition := func(h string, i int) string {
		d := snapshot(h).Disposition
		require(i < len(d))
		return d[i]
	}
	adopting := map[string]string{} // proposal -> the snapshot that made it effective
	for _, h := range chain {
		if d := e.Ancestry[h].Disposition; len(d) == 0 || d[0] != "adopt" {
			continue
		}
		record := at(e.Adoptions, h)
		require(digestOf(part(raw, "adoptions", h, "plan")) == disposition(h, 1) &&
			digestOf(part(raw, "adoptions", h, "materiality")) == disposition(h, 2) &&
			record.Materiality.Plan == disposition(h, 1))
		adopting[record.Plan.Proposal] = h
	}
	governing := func(h string, artifact Artifact) map[string]string {
		found, occurrences := map[string]string{}, set(artifact.Occurrences)
		for _, binding := range snapshot(h).Active {
			ref, sid := binding[0], binding[1]
			scope, p := at(e.Scopes, sid), at(e.Proposals, ref)
			require(digestOf(part(raw, "scopes", sid)) == sid &&
				digestOf(part(raw, "proposals", ref)) == scope.ProposalDigest)
			if p.Profile == artifact.Profile && p.Source == artifact.Source &&
				slices.ContainsFunc(scope.Included, func(o string) bool { return occurrences[o] }) {
				found[ref] = sid
			}
		}
		return found
	}
	logged := func(log []Participation, ref, actor, kind string) bool {
		return slices.Contains(log, Participation{ref, actor, kind, ""})
	}
	for _, ref := range counted {
		for {
			review := at(e.Reviews, ref)
			require(digestOf(part(raw, "reviews", ref)) == ref && review.Disposition == approved)
			artifact := at(artifacts, review.Artifact)
			log, known := e.seen(at(e.Cuts, ref))
			for current := range governing(review.Snapshot, artifact) {
				require(logged(log, current, disposition(at(adopting, current), 3), adopted))
			}
			subjects := map[string]bool{}
			for h := &review.Snapshot; h != nil; h = snapshot(*h).Predecessor {
				for _, governed := range keys(governing(*h, artifact)) {
					for member := range familyAt(known, log, governed) {
						subjects[member] = true
					}
				}
			}
			if disqualified(log, review.Reviewer, "rendering_approval", subjects) {
				deny(reviewCode)
			}
			if review.Tier >= Full || review.Prior == nil {
				break
			}
			ref = *review.Prior
		}
	}

	decisions := map[string]string{}
	for _, name := range keys(artifacts) {
		for ref, sid := range governing(chain[0], artifacts[name]) {
			decisions[ref] = sid
		}
	}
	for _, ref := range keys(decisions) {
		sid, h := decisions[ref], at(adopting, ref)
		record := at(e.Adoptions, h)
		require(record.Plan.Scope == sid)
		steward, materiality := disposition(h, 3), disposition(h, 2)
		log, known := e.seen(record.Cut)
		require(logged(log, ref, at(e.Proposals, ref).Author, authored) &&
			logged(e.Log[record.Cut:], ref, steward, adopted))
		family := familyAt(known, log, ref)
		if disqualified(log, steward, "adoption", family) {
			deny(decisionCode)
		}
		for _, j := range []struct{ record, reviewer, kind string }{
			{sid, at(e.Scopes, sid).Reviewer, scoped},
			{materiality, record.Materiality.Reviewer, assessed},
		} {
			require(logged(log, ref, j.reviewer, j.kind) || logged(log, ref, j.reviewer, adjudicated))
			if chosen, ok := record.Adjudications[j.record]; ok {
				before, then := e.seen(chosen.Cut)
				require(logged(e.Log[:min(chosen.Cut+1, len(e.Log))], ref, chosen.Who, adjudicated))
				if disqualified(before, chosen.Who, "adjudication", familyAt(then, before, ref)) {
					deny(decisionCode)
				}
			} else if disqualified(log, j.reviewer, "source_confirmation", family) {
				deny(decisionCode)
			}
		}
	}
}
