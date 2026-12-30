package decisions

import "slices"

type confirmation interface {
	Scope | Materiality
	confirmedBy() string
}

func (s Scope) confirmedBy() string       { return s.Reviewer }
func (m Materiality) confirmedBy() string { return m.Reviewer }

// confirmRecord computes the record ID and the effective selection that would result,
// without mutating. A distinct confirmation is a competing claim; only the same
// reviewer may replace their own uncontested one.
func confirmRecord[T confirmation](records map[string]T, current []string, record T, replaces *string) (string, []string, error) {
	ref, err := Digest(record)
	if err != nil {
		return "", nil, err
	}
	if _, known := records[ref]; known && !slices.Contains(current, ref) {
		return "", nil, refuse("superseded_confirmation")
	}
	if replaces != nil {
		if len(current) != 1 || current[0] != *replaces || records[*replaces].confirmedBy() != record.confirmedBy() {
			return "", nil, refuse("stale_or_unauthorized_replacement")
		}
		return ref, []string{ref}, nil
	}
	next := slices.Clone(current)
	if !slices.Contains(next, ref) {
		next = append(next, ref)
	}
	return ref, sorted(next), nil
}

// adjudicable validates an independent disposition of exactly the current
// conflict on a proposal. The adjudicator may have no judgment anywhere in its
// lineage.
func (l *Ledger) adjudicable(current []string, selected string, expected []string, reviewer, reason, proposal string) error {
	if len(current) < 2 || !slices.Equal(sorted(expected), current) || !slices.Contains(current, selected) {
		return refuse("stale_or_invalid_conflict")
	}
	if blank(reason) || l.disqualified(reviewer, "adjudication", l.family(proposal)) {
		return refuse("independent_adjudication_required")
	}
	return encodable(reviewer, reason)
}

// effective requires selected to be the single uncontested current record.
func effective(current []string, selected, kind string) error {
	if len(current) > 1 {
		return refuse("conflicting_" + kind)
	}
	if len(current) != 1 || current[0] != selected {
		return refuse("stale_" + kind)
	}
	return nil
}

// ConfirmScope records a qualified exact partition of the source universe.
func (l *Ledger) ConfirmScope(ref string, included, excluded, unresolved []string, reviewer string, replaces *string) (string, error) {
	p, err := l.proposal(ref)
	if err != nil {
		return "", err
	}
	if err := l.grant(reviewer, "source_reviewer", p.Profile, p.Source, true); err != nil {
		return "", err
	}
	if !l.open(ref) {
		return "", refuse("not_proposed")
	}
	in, ex, un := sorted(included), sorted(excluded), sorted(unresolved)
	ids := sorted(slices.Concat(in, ex, un))
	if !slices.Equal(ids, l.universes[p.Source]) {
		return "", refuse("incomplete_or_overlapping_scope")
	}
	proposalDigest, err := Digest(p)
	if err != nil {
		return "", err
	}
	scope := Scope{Proposal: ref, Profile: p.Profile, Source: p.Source, Included: in, Excluded: ex, Unresolved: un,
		Reviewer: reviewer, ProposalDigest: proposalDigest, SourceDigest: l.sourceDigest, Replaces: clonePtr(replaces)}
	before := l.scopeHeads[ref]
	id, next, err := confirmRecord(l.scopes, before, scope, replaces)
	if err != nil {
		return "", err
	}
	if err := l.checkSettled(ref, scope); err != nil {
		return "", err
	}
	authority := l.scopeAuthority[ref]
	if !slices.Equal(before, next) {
		var prior any
		if authority != "" {
			prior = authority
		}
		if authority, err = Digest([]any{prior, next, id}); err != nil {
			return "", err
		}
		l.scopeAuthority[ref] = authority
	}
	l.scopes[id], l.scopeHeads[ref] = scope, next
	l.participate(Participation{ref, reviewer, scoped, ""})
	l.authorize(id, p.Profile, p.Source, acting{reviewer, "source_reviewer"})
	return id, nil
}

// AdjudicateScope selects one of the exact competing scope confirmations.
func (l *Ledger) AdjudicateScope(ref, selected string, expected []string, reviewer, reason string) (string, error) {
	p, err := l.proposal(ref)
	if err != nil {
		return "", err
	}
	if err := l.grant(reviewer, "source_reviewer", p.Profile, p.Source, true); err != nil {
		return "", err
	}
	if !l.open(ref) {
		return "", refuse("not_proposed")
	}
	current := l.scopeHeads[ref]
	if err := l.adjudicable(current, selected, expected, reviewer, reason, ref); err != nil {
		return "", err
	}
	chosen := l.scopes[selected]
	if err := l.checkSettled(ref, chosen); err != nil {
		return "", err
	}
	contested, reviewers := []Contested{}, []string{}
	for _, o := range l.universes[p.Source] {
		if slices.ContainsFunc(current, func(r string) bool {
			return classification(l.scopes[r], o) != classification(chosen, o)
		}) {
			contested = append(contested, Contested{o, classification(chosen, o)})
		}
	}
	for _, r := range current {
		reviewers = append(reviewers, l.scopes[r].Reviewer)
	}
	settlement := Settlement{Proposal: ref, Competing: slices.Clone(current), Selected: selected,
		Adjudicator: reviewer, Reviewers: slices.Compact(sorted(reviewers)), Reason: reason,
		Contested: contested, Sequence: len(l.settlements)}
	settlementID, err := Digest(settlement)
	if err != nil {
		return "", err
	}
	authority, err := Digest([]any{l.scopeAuthority[ref], selected, reviewer, reason})
	if err != nil {
		return "", err
	}
	l.settlements[settlementID] = settlement
	l.scopeHeads[ref] = []string{selected}
	l.selectAdjudicated(ref, selected, reviewer)
	l.scopeAuthority[ref] = authority
	return selected, nil
}
