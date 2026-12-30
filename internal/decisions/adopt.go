package decisions

import "slices"

// Adopt atomically makes a reviewed proposal effective. It changes governance
// only, never rendering approval. inquiry is empty unless the proposal supersedes.
func (l *Ledger) Adopt(planID, materialityID, steward, expected, inquiry string) (string, error) {
	if err := l.checkHead(expected); err != nil {
		return "", err
	}
	plan, ok := l.plans[planID]
	m, known := l.materiality[materialityID]
	if !ok || !known || m.Plan != planID {
		return "", refuse("missing_bound_materiality")
	}
	p := l.proposals[plan.Proposal]
	if err := l.grant(steward, "steward", p.Profile, p.Source, true); err != nil {
		return "", err
	}
	if err := effective(l.scopeHeads[p.Ref], plan.Scope, "scope"); err != nil {
		return "", err
	}
	if err := effective(l.materialityHeads[planID], materialityID, "materiality"); err != nil {
		return "", err
	}
	if l.disqualified(steward, "adoption", l.family(p.Ref)) {
		return "", refuse("independent_materiality_required")
	}
	// The judgments counted here must not be an author's own, unless an
	// independent adjudicator selected that exact record.
	for _, counted := range [][2]string{{plan.Scope, l.scopes[plan.Scope].Reviewer}, {materialityID, m.Reviewer}} {
		if !l.adjudicates(counted[0]) && l.disqualified(counted[1], "source_confirmation", l.family(p.Ref)) {
			return "", refuse("independent_source_confirmation_required")
		}
	}
	if err := l.requireCurrentPlan(plan, planID); err != nil {
		return "", err
	}
	if err := l.unresolvedElsewhere(plan); err != nil {
		return "", err
	}
	var q Question
	found := false
	if inquiry != "" {
		q, found = l.questions[inquiry]
	}
	parent := value(p.Supersedes)
	if parent != "" && (!found || q.Target != parent || q.State != "accepted") {
		return "", refuse("accepted_reconsideration_required")
	}
	if parent == "" && inquiry != "" {
		return "", refuse("inquiry_mismatch")
	}
	before := l.head
	next := plan.Successor.clone()
	next.Disposition = []string{"adopt", planID, materialityID, steward, inquiry}
	head, err := Digest(next)
	if err != nil {
		return "", err
	}
	l.snapshots[head], l.head = next, head
	l.states[p.Ref] = "adopted"
	record := adoption{Cut: len(l.participation), Adjudications: map[string]selection{}}
	for _, id := range []string{plan.Scope, materialityID} {
		if chosen, found := l.adjudicated[id]; found {
			record.Adjudications[id] = chosen
		}
	}
	l.adoptions[head] = record
	l.participate(Participation{p.Ref, steward, adopted, ""})
	if parent != "" {
		l.states[parent] = "superseded"
		q.State = "superseded"
		l.questions[inquiry] = q
	}
	l.transitions[head] = transition{before, planID, materialityID}
	return head, nil
}

// unresolvedElsewhere refuses adoption while this proposal, or an unadopted
// member of its lineage, holds an open conflict that overlaps the change.
func (l *Ledger) unresolvedElsewhere(plan Plan) error {
	ref := plan.Proposal
	// Replanning must not hide an unresolved materiality conflict on this proposal.
	for previous, heads := range l.materialityHeads {
		if len(heads) > 1 && l.plans[previous].Proposal == ref {
			return refuse("conflicting_prior_materiality")
		}
	}
	lineage := l.lineage(ref)
	affected := func(judgment string) bool {
		return slices.ContainsFunc(l.materiality[judgment].Tiers, func(t PlanTier) bool {
			return slices.ContainsFunc(plan.Affected, func(a PlanTier) bool { return a.ID == t.ID })
		})
	}
	for previous, heads := range l.materialityHeads {
		member := l.plans[previous].Proposal
		if len(heads) > 1 && lineage[member] && l.open(member) && slices.ContainsFunc(heads, affected) {
			return refuse("conflicting_prior_materiality")
		}
	}
	for member := range lineage {
		heads := l.scopeHeads[member]
		if !l.open(member) || len(heads) < 2 {
			continue
		}
		for _, d := range plan.Delta {
			first := classification(l.scopes[heads[0]], d.Occurrence)
			if slices.ContainsFunc(heads[1:], func(h string) bool {
				return classification(l.scopes[h], d.Occurrence) != first
			}) {
				return refuse("conflicting_prior_scope")
			}
		}
	}
	return nil
}
