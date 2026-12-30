package decisions

// Lineage, settlement and independence (RFD 0002 §3.3). Applicability between
// two proposals on one rule key is the default: only a recorded distinctness
// determination separates them. Every independence decision goes through
// disqualified and the one table below.

import (
	"encoding/json"
	"slices"
	"strings"
)

// Participation is one retained act on a proposal. Other names the second
// proposal of a distinctness determination and is otherwise empty.
type Participation struct {
	Proposal, Actor, Kind, Other string
}

// UnmarshalJSON reads the reference's tuple.
func (p *Participation) UnmarshalJSON(raw []byte) error {
	var x [4]string
	err := json.Unmarshal(raw, &x)
	p.Proposal, p.Actor, p.Kind, p.Other = x[0], x[1], x[2], x[3]
	return err
}

// MarshalJSON matches the reference's tuple.
func (p Participation) MarshalJSON() ([]byte, error) {
	return json.Marshal([]string{p.Proposal, p.Actor, p.Kind, p.Other})
}

// Participation kinds.
const (
	authored          = "authored"
	scoped            = "scoped"
	assessed          = "assessed"
	adjudicated       = "adjudicated"
	distinguished     = "distinguished"
	reopenReviewed    = "reopen_reviewed"
	reported          = "reported"
	blockReviewed     = "block_reviewed"
	retentionReviewed = "retention_reviewed"
	adopted           = "adopted"
	retained          = "retained"
	blockDisposed     = "block_disposed"
	reopenAuthorized  = "reopen_authorized"
)

// Named parties of the act being checked, not stored participation.
const (
	disposingSteward   = "disposing_steward"
	reporter           = "reporter"
	rejectedPosition   = "rejected_position"
	authorizingSteward = "authorizing_steward"
)

var (
	sourceParticipation = []string{authored, scoped, assessed, adjudicated, distinguished,
		reopenReviewed, reported, blockReviewed, retentionReviewed}
	stewardParticipation = []string{adopted, retained, blockDisposed, reopenAuthorized}
)

// requirements lists what disqualifies an actor from satisfying each one.
// Holding a role makes an actor eligible to contribute; this table decides
// whether the contribution may satisfy an independent verification requirement.
var requirements = map[string][]string{
	"adoption":              sourceParticipation,
	"source_confirmation":   {authored},
	"adjudication":          sourceParticipation,
	"rendering_approval":    slices.Concat(sourceParticipation, stewardParticipation),
	"retention_review":      {authored, adopted, disposingSteward},
	"retention_disposition": sourceParticipation,
	"block_review":          {authored, reporter, disposingSteward},
	"block_disposition":     sourceParticipation,
	"distinctness": slices.DeleteFunc(slices.Concat(sourceParticipation, stewardParticipation),
		func(kind string) bool { return kind == distinguished }),
	"settlement_reopening": {authored, rejectedPosition, authorizingSteward},
}

type party struct{ reason, actor string }

// disqualified reports whether actor cannot independently satisfy requirement
// for the given proposals.
func disqualified(log []Participation, actor, requirement string, subjects map[string]bool, parties ...party) bool {
	barred := requirements[requirement]
	for _, p := range log {
		if p.Actor == actor && subjects[p.Proposal] && slices.Contains(barred, p.Kind) {
			return true
		}
	}
	return slices.ContainsFunc(parties, func(p party) bool {
		return p.actor == actor && slices.Contains(barred, p.reason)
	})
}

func (l *Ledger) disqualified(actor, requirement string, subjects map[string]bool, parties ...party) bool {
	return disqualified(l.participation, actor, requirement, subjects, parties...)
}

func (l *Ledger) participate(p Participation) {
	if !slices.Contains(l.participation, p) {
		l.participation = append(l.participation, p)
		on, role := l.proposals[p.Proposal], roleOf(p.Kind)
		l.entryGrants[p] = l.held(p.Actor, role, on.Profile, on.Source, role != "contributor")
	}
}

// The lineage rules are pure functions of retained records, shared by the
// ledger and frozen replay.

func sameKey(proposals map[string]Proposal, a, b string) bool {
	p, q := proposals[a], proposals[b]
	return p.Profile == q.Profile && p.Source == q.Source && p.Rule == q.Rule
}

// ancestorsOf is the supersedes chain of ref within its rule key.
func ancestorsOf(proposals map[string]Proposal, ref string) []string {
	seen := []string{}
	for parent := value(proposals[ref].Supersedes); parent != ""; parent = value(proposals[parent].Supersedes) {
		if _, known := proposals[parent]; !known || parent == ref || slices.Contains(seen, parent) ||
			!sameKey(proposals, parent, ref) {
			break
		}
		seen = append(seen, parent)
	}
	return seen
}

// lineageOf is the other proposals whose findings and participation apply to ref.
func lineageOf(proposals map[string]Proposal, log []Participation, ref string) map[string]bool {
	separated := map[string]bool{}
	for _, p := range log {
		if p.Kind != distinguished {
			continue
		}
		if p.Proposal == ref {
			separated[p.Other] = true
		}
		if p.Other == ref {
			separated[p.Proposal] = true
		}
	}
	mine := ancestorsOf(proposals, ref)
	out := map[string]bool{}
	for other := range proposals {
		if other != ref && sameKey(proposals, other, ref) && (!separated[other] ||
			slices.Contains(mine, other) || slices.Contains(ancestorsOf(proposals, other), ref)) {
			out[other] = true
		}
	}
	for _, a := range mine {
		out[a] = true
	}
	return out
}

// familyOf is lineage plus ref itself.
func familyOf(proposals map[string]Proposal, log []Participation, ref string) map[string]bool {
	out := lineageOf(proposals, log, ref)
	out[ref] = true
	return out
}

func (l *Ledger) sameKey(a, b string) bool { return sameKey(l.proposals, a, b) }

func (l *Ledger) ancestors(ref string) []string { return ancestorsOf(l.proposals, ref) }

func (l *Ledger) distinct(a, b string) bool {
	for _, d := range l.distinctness {
		if (d.Ref == a && d.Prior == b) || (d.Ref == b && d.Prior == a) {
			return true
		}
	}
	return false
}

func (l *Ledger) lineage(ref string) map[string]bool {
	return lineageOf(l.proposals, l.participation, ref)
}

func (l *Ledger) family(ref string) map[string]bool {
	return familyOf(l.proposals, l.participation, ref)
}

// equivalentsOf is ref and every proposal restating the same value on its rule key.
func equivalentsOf(proposals map[string]Proposal, ref string) map[string]bool {
	out := map[string]bool{}
	for other, q := range proposals {
		if sameKey(proposals, other, ref) && restated(q.Value) == restated(proposals[ref].Value) {
			out[other] = true
		}
	}
	return out
}

func (l *Ledger) equivalents(ref string) map[string]bool { return equivalentsOf(l.proposals, ref) }

// selection is who adjudicated a record, and how much participation preceded it.
type selection struct {
	Who string
	Cut int
}

// MarshalJSON matches the reference's tuple.
func (s selection) MarshalJSON() ([]byte, error) { return json.Marshal([]any{s.Who, s.Cut}) }

// UnmarshalJSON reads the reference's tuple.
func (s *selection) UnmarshalJSON(raw []byte) error {
	var x [2]json.RawMessage
	if err := json.Unmarshal(raw, &x); err != nil {
		return err
	}
	if err := json.Unmarshal(x[0], &s.Who); err != nil {
		return err
	}
	return json.Unmarshal(x[1], &s.Cut)
}

// adoption freezes what was known when a steward adopted, so that a release can
// re-check the act as it stood.
type adoption struct {
	Cut           int                  `json:"cut"`
	Adjudications map[string]selection `json:"adjudications"`
}

func (l *Ledger) adjudicates(record string) bool {
	_, found := l.adjudicated[record]
	return found
}

// selectAdjudicated records an independent adjudicator's act.
func (l *Ledger) selectAdjudicated(ref, record, reviewer string) {
	l.adjudicated[record] = selection{reviewer, len(l.participation)}
	l.participate(Participation{ref, reviewer, adjudicated, ""})
}

// restated is a value as compared for material difference: spacing is ignored,
// case is not. It splits on the characters blank treats as space.
func restated(value string) string {
	return strings.Join(strings.FieldsFunc(value, space), " ")
}

// Distinctness records that two proposals on one rule key differ materially.
type Distinctness struct {
	Ref      string `json:"ref"`
	Prior    string `json:"prior"`
	Reviewer string `json:"reviewer"`
	Reason   string `json:"reason"`
}

// DetermineDistinct separates two proposals' lineage and returns the record ID.
// Equivalent values and revisions of one another can never be separated.
func (l *Ledger) DetermineDistinct(ref, prior, reviewer, reason string) (string, error) {
	p, err := l.proposal(ref)
	if err != nil {
		return "", err
	}
	q, err := l.proposal(prior)
	if err != nil {
		return "", err
	}
	if err := l.grant(reviewer, "source_reviewer", p.Profile, p.Source, true); err != nil {
		return "", err
	}
	if ref == prior || !l.sameKey(ref, prior) || restated(p.Value) == restated(q.Value) || slices.Contains(l.ancestors(ref), prior) ||
		slices.Contains(l.ancestors(prior), ref) || blank(reason) {
		return "", refuse("invalid_distinctness")
	}
	if l.distinct(ref, prior) {
		return "", refuse("duplicate_distinctness")
	}
	// Separation works both ways, so independence is required from both sides.
	subjects := l.equivalents(ref)
	for other := range l.equivalents(prior) {
		subjects[other] = true
	}
	if l.disqualified(reviewer, "distinctness", subjects) {
		return "", refuse("independent_distinctness_required")
	}
	record := Distinctness{ref, prior, reviewer, reason}
	id, err := Digest(record)
	if err != nil {
		return "", err
	}
	l.distinctness[id] = record
	l.participate(Participation{ref, reviewer, distinguished, prior})
	l.participate(Participation{prior, reviewer, distinguished, ref})
	return id, nil
}

// Contested is an occurrence and the classification an adjudication chose for
// it: "included", "excluded" or "unresolved".
type Contested struct {
	Occurrence, Classification string
}

// MarshalJSON matches the reference's tuple.
func (c Contested) MarshalJSON() ([]byte, error) {
	return json.Marshal([]string{c.Occurrence, c.Classification})
}

// Settlement is the outcome of one adjudicated scope conflict.
type Settlement struct {
	Proposal    string      `json:"proposal"`
	Competing   []string    `json:"competing"`
	Selected    string      `json:"selected"`
	Adjudicator string      `json:"adjudicator"`
	Reviewers   []string    `json:"reviewers"`
	Reason      string      `json:"reason"`
	Contested   []Contested `json:"contested"`
	Sequence    int         `json:"sequence"`
}

// Reopening is an authorized reconsideration of one settlement.
type Reopening struct {
	Settlement string `json:"settlement"`
	Steward    string `json:"steward"`
	Reviewer   string `json:"reviewer"`
	Reason     string `json:"reason"`
}

// SettlementView is a settlement binding a proposal, live or reopened.
type SettlementView struct {
	ID          string      `json:"id"`
	Proposal    string      `json:"proposal"`
	Adjudicator string      `json:"adjudicator"`
	Selected    string      `json:"selected"`
	Competing   []string    `json:"competing"`
	Contested   []Contested `json:"contested"`
	Live        bool        `json:"live"`
}

func classification(s Scope, occurrence string) string {
	switch {
	case slices.Contains(s.Included, occurrence):
		return "included"
	case slices.Contains(s.Excluded, occurrence):
		return "excluded"
	}
	return "unresolved"
}

func (l *Ledger) reopened(settlement string) bool {
	for _, r := range l.reopenings {
		if r.Settlement == settlement {
			return true
		}
	}
	return false
}

// applicableSettlements lists settlement IDs binding ref, oldest first.
func (l *Ledger) applicableSettlements(ref string) []string {
	family := l.family(ref)
	out := []string{}
	for id, s := range l.settlements {
		if family[s.Proposal] {
			out = append(out, id)
		}
	}
	slices.SortFunc(out, func(a, b string) int { return l.settlements[a].Sequence - l.settlements[b].Sequence })
	return out
}

// checkSettled refuses a scope that reclassifies a settled occurrence.
func (l *Ledger) checkSettled(ref string, scope Scope) error {
	for _, id := range l.applicableSettlements(ref) {
		if l.reopened(id) {
			continue
		}
		for _, c := range l.settlements[id].Contested {
			if classification(scope, c.Occurrence) != c.Classification {
				return refuse("settled_scope_conflict")
			}
		}
	}
	return nil
}

// ScopeSettlements lists the settlements binding ref through its lineage.
func (l *Ledger) ScopeSettlements(ref string) ([]SettlementView, error) {
	if _, err := l.proposal(ref); err != nil {
		return nil, err
	}
	out := []SettlementView{}
	for _, id := range l.applicableSettlements(ref) {
		s := l.settlements[id]
		out = append(out, SettlementView{ID: id, Proposal: s.Proposal, Adjudicator: s.Adjudicator,
			Selected: s.Selected, Competing: slices.Clone(s.Competing), Contested: slices.Clone(s.Contested),
			Live: !l.reopened(id)})
	}
	return out, nil
}

// ReopenScopeSettlement lifts one settlement's lock with a steward and an
// independent source reviewer. While the proposal is not yet adopted the
// competing confirmations become an open conflict again, needing a fresh
// independent adjudication. History is retained.
func (l *Ledger) ReopenScopeSettlement(settlement, steward, reviewer, reason string) error {
	record, ok := l.settlements[settlement]
	if !ok {
		return refuse("unknown_settlement")
	}
	ref := record.Proposal
	p, err := l.proposal(ref)
	if err != nil {
		return err
	}
	if err := l.grant(steward, "steward", p.Profile, p.Source, true); err != nil {
		return err
	}
	if err := l.grant(reviewer, "source_reviewer", p.Profile, p.Source, true); err != nil {
		return err
	}
	if l.reopened(settlement) || blank(reason) {
		return refuse("invalid_reopening")
	}
	// A position is rejected when it classified a contested occurrence differently.
	parties := []party{{authorizingSteward, steward}}
	for _, r := range record.Competing {
		if slices.ContainsFunc(record.Contested, func(c Contested) bool {
			return classification(l.scopes[r], c.Occurrence) != c.Classification
		}) {
			parties = append(parties, party{rejectedPosition, l.scopes[r].Reviewer})
		}
	}
	if l.disqualified(reviewer, "settlement_reopening", l.family(ref), parties...) {
		return refuse("independent_reconsideration_required")
	}
	reopening := Reopening{settlement, steward, reviewer, reason}
	id, err := Digest(reopening)
	if err != nil {
		return err
	}
	authority, err := Digest([]any{l.scopeAuthority[ref], settlement, steward, reviewer, reason})
	if err != nil {
		return err
	}
	l.reopenings[id] = reopening
	delete(l.adjudicated, record.Selected)
	if l.open(ref) {
		restored := slices.Clone(l.scopeHeads[ref])
		for _, r := range record.Competing {
			if r != record.Selected && !slices.Contains(restored, r) {
				restored = append(restored, r)
			}
		}
		l.scopeHeads[ref] = sorted(restored)
	}
	l.scopeAuthority[ref] = authority
	l.participate(Participation{ref, steward, reopenAuthorized, ""})
	l.participate(Participation{ref, reviewer, reopenReviewed, ""})
	return nil
}

// governed is every decision that has governed the artifact's occurrences up to
// head, following snapshot ancestry.
func (l *Ledger) governed(head string, a Artifact) []string {
	refs := map[string]bool{}
	for head != "" {
		snap := l.snapshots[head]
		for _, binding := range snap.Active {
			p := l.proposals[binding[0]]
			if p.Profile == a.Profile && p.Source == a.Source && slices.ContainsFunc(a.Occurrences,
				func(o string) bool { return slices.Contains(l.scopes[binding[1]].Included, o) }) {
				refs[binding[0]] = true
			}
		}
		head = value(snap.Predecessor)
	}
	return keys(refs)
}

// mayApprove reports whether reviewer is independent of every decision that has
// governed the artifact, however long ago and whatever they reviewed since.
func (l *Ledger) mayApprove(reviewer string, a Artifact) bool {
	subjects := map[string]bool{}
	for _, ref := range l.governed(l.head, a) {
		for member := range l.family(ref) {
			subjects[member] = true
		}
	}
	return !l.disqualified(reviewer, "rendering_approval", subjects)
}
