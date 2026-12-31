package decisions

// Ledger-free replay of a frozen bundle (RFD 0002 §8). parse.go admits only a
// strictly formed bundle; this file decides whether what it says holds. Digests
// are taken over the bundle's own values, never over a re-encoding of a struct.

import (
	"encoding/json"
	"maps"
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

// inForce is the findings that block something in the released snapshot. Any other
// is unreferenced and is never consulted.
func (b replayBundle) inForce() map[string]Finding {
	out := map[string]Finding{}
	for _, id := range b.Snapshot.Blockers {
		out[id] = at(b.Findings, id)
	}
	return out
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
	Blocks    *blockRecords             `json:"blocks"`    // from format 3 on
	Authority authority                 `json:"authority"` // from format 3 on
}

type provenAdoption struct {
	Cut           int                  `json:"cut"`
	Adjudications map[string]selection `json:"adjudications"`
	Plan          provenPlan           `json:"plan"`
	Materiality   Materiality          `json:"materiality"`
}

type provenPlan struct {
	Base           string        `json:"base"`
	Proposal       string        `json:"proposal"`
	Scope          string        `json:"scope"`
	ProposalDigest string        `json:"proposal_digest"`
	PriorReviews   []PriorReview `json:"prior_reviews"`
	Delta          []PlanDelta   `json:"delta"`
	Affected       []PlanTier    `json:"affected"`
	Distinctness   []string      `json:"distinctness"`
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
		if digestOf(part(raw, "source_universes")) != b.Snapshot.SourceDigest {
			deny("invalid_historical_source")
		}
		for _, ids := range b.SourceUniverses {
			if !strictlySorted(ids) {
				deny("invalid_historical_source")
			}
		}
		for _, id := range b.Snapshot.Blockers {
			at(b.Findings, id)
			if digestOf(part(raw, "findings", id)) != id {
				deny("invalid_historical_finding")
			}
		}
	})
	if err != nil {
		return nil, err
	}
	var listing *transitions // recorded from format 2 on
	if format != "1" {
		err = guard("invalid_historical_independence", func() {
			const review, decision = "non_independent_historical_review", "non_independent_historical_decision"
			evidence := part(raw, "independence")
			if format == "2a" {
				checkRenderingIndependence(evidence, b, review)
				return
			}
			// Only declared artifacts: an unreferenced one is never consulted.
			declared := map[string]Artifact{}
			for _, a := range b.Manifest.Declared {
				declared[a] = at(b.Artifacts, a)
			}
			omitted := []string{}
			if b.Partial != nil {
				omitted = b.Partial.Omitted
			}
			listing = checkIndependence(evidence, b.Independence, b.Manifest.Snapshot, declared, omitted, b.Manifest.Reviews,
				b.SourceUniverses, b.inForce(), review, decision)
		})
		if err != nil {
			return nil, err
		}
	}
	err = guard("invalid_or_missing_frozen_dependency", func() {
		rows := reconstruct(raw, b, format, listing)
		checkClosure(raw, b, format)
		if format == "3" {
			const code = "historical_authority_not_recorded"
			checkAuthority(part(raw, "independence"), b.Independence, b.Artifacts, value(b.Manifest.PartialScope), b.Partial,
				listing.lifted, code)
			_, records := releasedProfiles(b, format)
			checkCustodian(b.Manifest, records[b.Manifest.Profile], code)
		}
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

func reconstruct(raw any, b replayBundle, format string, listing *transitions) []any {
	m, snap := b.Manifest, b.Snapshot
	check := func(condition bool, code string) {
		if !condition {
			deny(code)
		}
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
		row := map[string]any{"artifact": a, "fixture_content": review.Content, "review": rid}
		if format == "3" {
			maps.Copy(row, identities(m, binding, aid, review.Content))
		}
		rows = append(rows, row)
	}
	recorded, reviews := format != "1", b.Reviews
	if recorded {
		reviews = b.Independence.Reviews
	}
	check(validReviewChain(reviews, m.Reviews, recorded) &&
		(listing == nil || validReviewTiers(listing, b.Artifacts, m.Reviews)),
		"invalid_historical_review")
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
		checkEvidenceClosure(b.Independence, b.Manifest, b.Findings, format)
	}
}

func checkEvidenceClosure(e proof, m Manifest, inForce map[string]Finding, format string) {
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
		if format == "3" {
			acts, lifted, position := []string{}, []string{}, map[Participation]int{}
			for i, entry := range e.Log {
				position[entry] = i
			}
			for _, h := range chain {
				if did := e.Ancestry[h].Disposition; len(did) > 0 && did[0] != "adopt" {
					acts = append(acts, h)
					if !slices.Contains(e.Ancestry[m.Snapshot].Blockers, did[1]) {
						lifted = append(lifted, did[1])
					}
				}
			}
			exact(e.Blocks.Cuts, acts)
			exact(e.Blocks.Findings, lifted)
			for _, h := range acts {
				did := e.Ancestry[h].Disposition
				finding, ok := e.Blocks.Findings[did[1]]
				if !ok {
					finding = at(inForce, did[1])
				}
				needed = max(needed, blockEnd(position, e.Blocks.Cuts[h], blockEntries(did, finding.Target)))
			}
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
	uncommitted, profiles, eligibility := []any{"profiles"}, "not_committed", "not_reevaluated_by_replay"
	if format == "3" {
		uncommitted, profiles, eligibility = []any{}, "committed", "recorded_grants_checked_not_authenticated"
	}
	supplementary := []any{}
	for _, name := range keys(b.Supplementary) {
		supplementary = append(supplementary, name)
	}
	independence := map[string]string{"1": "not_recorded", "2a": "rendering_reviews_only", "2": "rechecked",
		"3": "rechecked_with_recorded_block_acts"}
	integrity := map[string]any{"status": "matches_expected_manifest_id",
		"expected_manifest": expectedManifest, "release_format": format, "uncommitted_sections": uncommitted,
		"unverified_supplementary": supplementary}
	if b.Partial != nil {
		// The bundle carries no artifact index to recompute these from.
		integrity["recorded_not_verified"] = []any{"partial.index", "partial.omitted"}
	}
	return map[string]any{
		"content_integrity": integrity,
		"authenticity":      "not_established_no_signatures",
		"approval": map[string]any{"basis": "recorded_fixture_checks_only",
			"eligibility": eligibility, "independence": independence[format],
			"profile_revisions": profiles, "real_world_qualification": "not_established"},
	}
}
