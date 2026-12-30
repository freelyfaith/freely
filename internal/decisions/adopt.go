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
	authorities := []string{m.Reviewer, l.scopes[plan.Scope].Reviewer}
	if who, ok := l.scopeAdjudicator[p.Ref]; ok {
		authorities = append(authorities, who)
	}
	if who, ok := l.planAdjudicator[planID]; ok {
		authorities = append(authorities, who)
	}
	if slices.Contains(authorities, steward) {
		return "", refuse("independent_materiality_required")
	}
	if err := l.requireCurrentPlan(plan, planID); err != nil {
		return "", err
	}
	// Replanning must not hide an unresolved materiality conflict on this proposal.
	for previous, heads := range l.materialityHeads {
		if len(heads) > 1 && l.plans[previous].Proposal == p.Ref {
			return "", refuse("conflicting_prior_materiality")
		}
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
	authorities = slices.DeleteFunc(sorted(authorities), func(a string) bool { return a == "" })
	l.adoptedAuthority[p.Ref] = slices.Compact(authorities)
	if parent != "" {
		l.states[parent] = "superseded"
		q.State = "superseded"
		l.questions[inquiry] = q
	}
	l.transitions[head] = transition{before, planID, materialityID}
	return head, nil
}
