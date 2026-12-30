package decisions

// Release assembly, frozen export and replay (RFD 0002 §8). A manifest here is a
// synthetic rehearsal record; it authorizes nothing outside the fixture.

import (
	"cmp"
	"encoding/json"
	"slices"
	"strings"
)

// PartialScope is a steward's authorization of one exact selection and omission
// set, bound to the head and dependency index it was made against.
type PartialScope struct {
	Snapshot           string   `json:"snapshot"`
	Profile            string   `json:"profile"`
	Source             string   `json:"source"`
	Declared           []string `json:"declared"`
	Omitted            []string `json:"omitted"`
	OmittedOccurrences []string `json:"omitted_occurrences"`
	Steward            string   `json:"steward"`
	Reason             string   `json:"reason"`
	Index              string   `json:"index"`
}

// Manifest names everything one release counted.
type Manifest struct {
	Snapshot      string   `json:"snapshot"`
	Profile       string   `json:"profile"`
	Source        string   `json:"source"`
	Declared      []string `json:"declared"`
	Reviews       []string `json:"reviews"`
	PartialReason *string  `json:"partial_reason"`
	Artifacts     []string `json:"artifacts"`
	Custodian     string   `json:"custodian"`
	PartialScope  *string  `json:"partial_scope"`
	Independence  string   `json:"independence"` // digest of the frozen participation evidence
	Format        int      `json:"format"`       // release format (RFD 0002 §8.1)
	// Profiles lists every profile with its revision digest.
	Profiles [][2]string `json:"profiles"`
}

// releaseFormat is the format compiled now. Earlier ones are only replayed.
const releaseFormat = 3

// profileRecord is the exact profile revision a release commits to: a synthetic
// stand-in for RFD 0003 composition, holding only a profile's sources, authority
// grants and effective decisions.
type profileRecord struct {
	Profile   string         `json:"profile"`
	Sources   []string       `json:"sources"`
	Grants    []profileGrant `json:"grants"`
	Decisions [][4]string    `json:"decisions"` // source, rule, proposal, scope
}

type profileGrant struct {
	Actor   string   `json:"actor"`
	Role    string   `json:"role"`
	Human   bool     `json:"human"`
	Sources []string `json:"sources"`
}

func compareGrants(a, b profileGrant) int {
	human := func(g profileGrant) int {
		if g.Human {
			return 1
		}
		return 0
	}
	return cmp.Or(strings.Compare(a.Actor, b.Actor), strings.Compare(a.Role, b.Role),
		cmp.Compare(human(a), human(b)), slices.Compare(a.Sources, b.Sources))
}

func (l *Ledger) profileRecord(name string, snap Snapshot) profileRecord {
	r := profileRecord{Profile: name, Sources: []string{}, Grants: []profileGrant{}, Decisions: [][4]string{}}
	for _, g := range l.grants {
		if slices.Contains(g.Profiles, name) {
			sources := sorted(g.Sources)
			r.Grants = append(r.Grants, profileGrant{g.Actor, g.Role, g.Human, sources})
			r.Sources = append(r.Sources, sources...)
		}
	}
	slices.SortFunc(r.Grants, compareGrants)
	r.Grants = slices.CompactFunc(r.Grants, func(a, b profileGrant) bool { return compareGrants(a, b) == 0 })
	slices.Sort(r.Sources)
	r.Sources = slices.Compact(r.Sources)
	for _, binding := range snap.Active {
		if p := l.proposals[binding[0]]; p.Profile == name {
			r.Decisions = append(r.Decisions, [4]string{p.Source, p.Rule, binding[0], binding[1]})
		}
	}
	slices.SortFunc(r.Decisions, func(a, b [4]string) int { return slices.Compare(a[:], b[:]) })
	return r
}

// frozenAdoption is an adoption as evidence: what was known at the act, with the
// exact plan and materiality judgment it adopted.
type frozenAdoption struct {
	adoption
	Plan        Plan        `json:"plan"`
	Materiality Materiality `json:"materiality"`
}

type evidence struct {
	Log       []Participation           `json:"log"`
	Cuts      map[string]int            `json:"cuts"`
	Reviews   map[string]Review         `json:"reviews"`
	Ancestry  map[string]Snapshot       `json:"ancestry"`
	Scopes    map[string]Scope          `json:"scopes"`
	Adoptions map[string]frozenAdoption `json:"adoptions"`
	Proposals map[string]Proposal       `json:"proposals"`
	Blocks    blockRecords              `json:"blocks"`
	Authority authority                 `json:"authority"`
}

// blockRecords is every block act of the history: how long the log was before it,
// and the finding it was about, unless that is still in force and so in the bundle.
type blockRecords struct {
	Cuts     map[string]int     `json:"cuts"`
	Findings map[string]Finding `json:"findings"`
}

type bundle struct {
	Manifest        Manifest                 `json:"manifest"`
	SourceUniverses map[string][]string      `json:"source_universes"`
	Profiles        map[string]profileRecord `json:"profiles"`
	Snapshot        Snapshot                 `json:"snapshot"`
	Proposals       map[string]Proposal      `json:"proposals"`
	Scopes          map[string]Scope         `json:"scopes"`
	Findings        map[string]Finding       `json:"findings"`
	Artifacts       map[string]Artifact      `json:"artifacts"`
	Reviews         map[string]Review        `json:"reviews"`
	Partial         *PartialScope            `json:"partial"`
	Independence    evidence                 `json:"independence"`
}

// selection checks a declared release scope and reports what it leaves out.
func (l *Ledger) selection(profile, source string, declared []string) (selected, omitted, occurrences []string, err error) {
	selected = sorted(declared)
	expected := map[string]bool{}
	for id, a := range l.artifacts {
		if a.Profile == profile && a.Source == source {
			expected[id] = true
		}
	}
	invalid := len(selected) == 0 || !sortedUniqueIDs(selected)
	for _, id := range selected {
		invalid = invalid || !expected[id]
	}
	if invalid {
		return nil, nil, nil, refuse("invalid_release_scope")
	}
	covered := map[string]bool{}
	for _, id := range selected {
		for _, o := range l.artifacts[id].Occurrences {
			if covered[o] {
				return nil, nil, nil, refuse("ambiguous_source_coverage")
			}
			covered[o] = true
		}
	}
	omitted, occurrences = []string{}, []string{}
	for _, id := range keys(expected) {
		if !slices.Contains(selected, id) {
			omitted = append(omitted, id)
		}
	}
	for _, o := range l.universes[source] {
		if !covered[o] {
			occurrences = append(occurrences, o)
		}
	}
	return selected, omitted, occurrences, nil
}

// AuthorizePartial records a steward's exact selection and omission set and
// returns its ID.
func (l *Ledger) AuthorizePartial(expected, profile, source string, declared []string, steward, reason string) (string, error) {
	if err := l.checkHead(expected); err != nil {
		return "", err
	}
	if err := l.grant(steward, "steward", profile, source, true); err != nil {
		return "", err
	}
	selected, omitted, occurrences, err := l.selection(profile, source, declared)
	if err != nil {
		return "", err
	}
	if blank(reason) || (len(omitted) == 0 && len(occurrences) == 0) {
		return "", refuse("invalid_partial_scope")
	}
	scope := PartialScope{Snapshot: expected, Profile: profile, Source: source, Declared: selected,
		Omitted: omitted, OmittedOccurrences: occurrences, Steward: steward, Reason: reason, Index: l.Index()}
	ref, err := Digest(scope)
	if err != nil {
		return "", err
	}
	l.partialScopes[ref] = scope
	l.authorize(ref, profile, source, acting{steward, "steward"})
	return ref, nil
}

// CompileCandidate assembles current approved reviews into a manifest, freezes
// its dependencies and returns the manifest ID. It re-checks the independence of
// every counted judgment itself rather than trusting that the gates did.
// partialReason and partialScope are nil for a complete release.
func (l *Ledger) CompileCandidate(expected, profile, source string, declared, reviewRefs []string, custodian string,
	partialReason, partialScope *string) (string, error) {
	if err := l.checkHead(expected); err != nil {
		return "", err
	}
	if err := l.grant(custodian, "release", profile, source, true); err != nil {
		return "", err
	}
	selected, omitted, occurrences, err := l.selection(profile, source, declared)
	if err != nil {
		return "", err
	}
	var partial *PartialScope
	reason := clonePtr(partialReason)
	if len(omitted) > 0 || len(occurrences) > 0 {
		if value(partialScope) == "" {
			if len(omitted) > 0 {
				return "", refuse("implicit_omission")
			}
			return "", refuse("incomplete_declared_source_coverage")
		}
		part, ok := l.partialScopes[*partialScope]
		if !ok || part.Snapshot != expected || part.Profile != profile || part.Source != source ||
			!slices.Equal(part.Declared, selected) || !slices.Equal(part.Omitted, omitted) ||
			!slices.Equal(part.OmittedOccurrences, occurrences) || part.Index != l.Index() ||
			part.Steward == custodian || (partialReason != nil && *partialReason != part.Reason) {
			return "", refuse("invalid_or_stale_partial_scope")
		}
		partial, reason = &part, &part.Reason
	} else if value(partialScope) != "" || value(partialReason) != "" {
		return "", refuse("invalid_partial_scope")
	}
	approvals, order := map[string]string{}, []string{}
	for _, ref := range reviewRefs {
		review, ok := l.reviews[ref]
		if _, repeated := approvals[review.Artifact]; !ok || repeated {
			return "", refuse("invalid_release_review")
		}
		approvals[review.Artifact] = ref
		order = append(order, review.Artifact)
	}
	if !slices.Equal(keys(approvals), selected) {
		return "", refuse("missing_or_extra_review")
	}
	for _, artifact := range order {
		ref := approvals[artifact]
		review := l.reviews[ref]
		current, err := l.binding(l.snapshots[l.head], l.artifacts[artifact])
		if err != nil {
			return "", err
		}
		if review.Binding != current {
			return "", refuse("stale_rendering_binding")
		}
		if l.reviewHeads[artifact] != ref || review.Disposition != approved {
			return "", refuse("non_effective_rendering_review")
		}
	}
	counted, artifactDigests, artifacts := []string{}, []string{}, map[string]Artifact{}
	for _, id := range selected {
		d, err := Digest(l.artifacts[id])
		if err != nil {
			return "", err
		}
		counted, artifactDigests = append(counted, approvals[id]), append(artifactDigests, d)
		artifacts[id] = l.artifacts[id]
	}
	gathered, err := l.independenceEvidence(counted)
	if err != nil {
		return "", err
	}
	if gathered.Authority, err = l.authorityEvidence(gathered, value(partialScope)); err != nil {
		return "", err
	}
	snap, findings := l.snapshots[l.head], map[string]Finding{}
	for _, id := range snap.Blockers {
		findings[id] = l.findings[id]
	}
	if err := l.recheck(gathered, artifacts, omitted, counted, findings, value(partialScope), partial); err != nil {
		return "", err
	}
	proofDigest, err := Digest(gathered)
	if err != nil {
		return "", err
	}
	// The bundle is captured at authorization; replay never consults live heads.
	records, revisions := map[string]profileRecord{}, [][2]string{}
	for _, name := range keys(l.profiles) {
		records[name] = l.profileRecord(name, snap)
		revision, err := Digest(records[name])
		if err != nil {
			return "", err
		}
		revisions = append(revisions, [2]string{name, revision})
	}
	manifest := Manifest{Snapshot: l.head, Profile: profile, Source: source, Declared: selected, Reviews: counted,
		PartialReason: reason, Artifacts: artifactDigests, Custodian: custodian, PartialScope: clonePtr(partialScope),
		Independence: proofDigest, Format: releaseFormat, Profiles: revisions}
	ref, err := Digest(manifest)
	if err != nil {
		return "", err
	}
	b := bundle{Manifest: manifest, SourceUniverses: l.universes, Profiles: records, Snapshot: snap,
		Proposals: map[string]Proposal{}, Scopes: map[string]Scope{}, Findings: findings,
		Artifacts: artifacts, Reviews: map[string]Review{}, Partial: partial, Independence: gathered}
	for _, binding := range snap.Active {
		b.Proposals[binding[0]] = l.proposals[binding[0]]
		b.Scopes[binding[1]] = l.scopes[binding[1]]
	}
	for _, id := range counted {
		b.Reviews[id] = l.reviews[id]
	}
	generic, err := parsed(b)
	if err != nil {
		return "", err
	}
	frozen := canonical(generic)
	if _, err := ReplayFrozen(frozen, ref); err != nil { // validate before recording
		return "", err
	}
	l.manifests[ref], l.frozen[ref] = manifest, frozen
	return ref, nil
}

// independenceEvidence is the frozen proof input for the reviews counted now and
// the decisions they rest on. It carries the whole snapshot ancestry, so replay
// derives what governed instead of being told.
func (l *Ledger) independenceEvidence(counted []string) (evidence, error) {
	everything := len(l.participation)
	e := evidence{Cuts: map[string]int{}, Reviews: map[string]Review{}, Ancestry: map[string]Snapshot{},
		Scopes: map[string]Scope{}, Adoptions: map[string]frozenAdoption{}, Proposals: map[string]Proposal{},
		Blocks: blockRecords{map[string]int{}, map[string]Finding{}}}
	position := map[Participation]int{}
	for i, entry := range l.participation {
		position[entry] = i
	}
	length := 0
	for _, ref := range counted {
		for more := true; more; {
			if _, done := e.Reviews[ref]; done {
				break
			}
			review, ok := l.reviews[ref]
			if !ok || review.Disposition != approved {
				return e, refuse("invalid_release_review")
			}
			cut, known := l.reviewCuts[ref]
			if !known { // a record with no saved position is judged against everything
				cut = everything
			}
			e.Reviews[ref], e.Cuts[ref], length = review, cut, max(length, cut)
			more = review.Tier < Full && review.Prior != nil
			ref = value(review.Prior)
		}
	}
	for head := l.head; head != ""; head = value(l.snapshots[head].Predecessor) {
		snap := l.snapshots[head]
		e.Ancestry[head] = snap
		for _, binding := range snap.Active {
			e.Scopes[binding[1]] = l.scopes[binding[1]]
		}
		if len(snap.Disposition) > 0 && snap.Disposition[0] == "adopt" {
			if len(snap.Disposition) < 3 {
				return e, refuse("invalid_release_history")
			}
			plan, materiality := snap.Disposition[1], snap.Disposition[2]
			record, known := l.adoptions[head]
			if !known {
				record = adoption{Cut: everything, Adjudications: map[string]selection{}}
			}
			e.Adoptions[head] = frozenAdoption{record, l.plans[plan], l.materiality[materiality]}
			length = max(length, record.Cut+1)
		} else if len(snap.Disposition) > 0 {
			id := snap.Disposition[1]
			cut, known := l.blockCuts[head]
			if !known {
				cut = everything
			}
			e.Blocks.Cuts[head] = cut
			if !slices.Contains(l.snapshots[l.head].Blockers, id) {
				e.Blocks.Findings[id] = l.findings[id]
			}
			length = max(length, blockEnd(position, cut, blockEntries(snap.Disposition, l.findings[id].Target)))
		}
	}
	e.Log = slices.Clone(l.participation[:min(length, everything)])
	for _, entry := range e.Log {
		if entry.Kind == authored {
			e.Proposals[entry.Proposal] = l.proposals[entry.Proposal]
		}
	}
	return e, nil
}

// recheck runs the rules replay will apply, over the evidence about to be frozen:
// release never relies on an earlier gate.
func (l *Ledger) recheck(gathered evidence, artifacts map[string]Artifact, omitted, counted []string,
	findings map[string]Finding, partialID string, partial *PartialScope) error {
	raw, err := parsed(gathered)
	if err != nil {
		return err
	}
	encoded, err := json.Marshal(gathered)
	if err != nil {
		return err
	}
	var read proof
	if err := json.Unmarshal(encoded, &read); err != nil {
		return err
	}
	chained := false
	var listing *transitions
	if err := guard("invalid_historical_independence", func() {
		listing = checkIndependence(raw, read, l.head, artifacts, omitted, counted, l.universes, findings,
			"independent_rendering_review_required", "independent_governing_judgment_required")
		chained = validReviewChain(read.Reviews, counted, true) &&
			validReviewTiers(listing, artifacts, counted)
	}); err != nil {
		return err
	}
	if !chained {
		return refuse("invalid_release_review")
	}
	return guard("invalid_historical_independence", func() {
		checkAuthority(raw, read, artifacts, partialID, partial, listing.lifted, "judgment_authority_not_recorded")
	})
}

// ExportRelease returns a copy of the frozen bundle of a manifest.
func (l *Ledger) ExportRelease(manifest string) ([]byte, error) {
	frozen, ok := l.frozen[manifest]
	if !ok {
		return nil, refuse("unknown_or_invalid_manifest")
	}
	return slices.Clone(frozen), nil
}

// Replay reconstructs a release from its frozen bundle.
func (l *Ledger) Replay(manifest string) ([]byte, error) {
	frozen, err := l.ExportRelease(manifest)
	if err != nil {
		return nil, err
	}
	return ReplayFrozen(frozen, manifest)
}

// parsed turns typed records into the generic form the replay checks read.
func parsed(v any) (any, error) {
	raw, err := json.Marshal(v)
	if err != nil {
		return nil, err
	}
	return decodeJSON(raw)
}
