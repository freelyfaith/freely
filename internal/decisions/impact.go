package decisions

import "slices"

func (l *Ledger) withdrawnWithBlock(ref string) bool {
	return l.states[ref] == "withdrawn" && slices.ContainsFunc(l.snapshots[l.head].Blockers,
		func(f string) bool { return l.findings[f].Target == ref })
}

// PreviewImpact computes the counterfactual plan against the current head. When
// record is false the plan is not stored and cannot be confirmed or adopted.
func (l *Ledger) PreviewImpact(ref, scopeID, expectedHead string, record bool) (Plan, error) {
	plan, err := l.buildPlan(ref, scopeID, expectedHead)
	if err != nil {
		return Plan{}, err
	}
	if record {
		id, err := plan.ID()
		if err != nil {
			return Plan{}, err
		}
		l.plans[id] = plan
	}
	return plan.clone(), nil
}

// buildPlan is the pure part of PreviewImpact.
func (l *Ledger) buildPlan(ref, scopeID, expectedHead string) (Plan, error) {
	var none Plan
	if err := l.checkHead(expectedHead); err != nil {
		return none, err
	}
	p, err := l.proposal(ref)
	if err != nil {
		return none, err
	}
	if !l.pending(ref) {
		return none, refuse("not_proposed")
	}
	scope, ok := l.scopes[scopeID]
	if !ok || scope.Proposal != ref {
		return none, refuse("scope_proposal_mismatch")
	}
	if err := effective(l.scopeHeads[ref], scopeID, "scope"); err != nil {
		return none, err
	}
	if len(scope.Unresolved) > 0 {
		return none, refuse("unresolved_scope")
	}
	if err := l.checkSettled(ref, scope); err != nil {
		return none, err
	}
	lineage := l.lineage(ref)
	base := l.snapshots[l.head]
	active := map[string]string{}
	for _, binding := range base.Active {
		active[binding[0]] = binding[1]
	}
	if parent := value(p.Supersedes); parent != "" {
		old, err := l.proposal(parent)
		if err != nil {
			return none, err
		}
		if old.Profile != p.Profile || old.Source != p.Source || old.Rule != p.Rule {
			return none, refuse("invalid_supersession")
		}
		if _, ok := active[parent]; ok {
			delete(active, parent)
		} else if !l.withdrawnWithBlock(parent) {
			return none, refuse("invalid_supersession")
		}
	}
	active[ref] = scopeID
	head := l.head
	after := Snapshot{Active: [][2]string{}, SourceDigest: base.SourceDigest,
		Blockers: append([]string{}, base.Blockers...), Predecessor: &head, Disposition: []string{}}
	for _, k := range keys(active) {
		after.Active = append(after.Active, [2]string{k, active[k]})
	}

	delta, tiers, err := l.delta(base, after, p)
	if err != nil {
		return none, err
	}
	affected, covered := map[string]int{}, map[string]bool{}
	for id, a := range l.artifacts {
		if a.Profile != p.Profile || a.Source != p.Source {
			continue
		}
		for _, o := range a.Occurrences {
			if tier, ok := tiers[o]; ok {
				covered[o] = true
				affected[id] = max(affected[id], tier)
			}
		}
	}
	if len(covered) != len(tiers) {
		return none, refuse("incomplete_artifact_index")
	}
	// What a lineage member leaves open cannot be decided around it.
	decided := slices.Clone(scope.Included)
	for _, d := range delta {
		decided = append(decided, d.Occurrence)
	}
	for member := range lineage {
		for _, head := range l.scopeHeads[member] {
			if l.open(member) && slices.ContainsFunc(l.scopes[head].Unresolved,
				func(o string) bool { return slices.Contains(decided, o) }) {
				return none, refuse("unresolved_lineage_scope")
			}
		}
	}
	distinctness := []string{}
	for _, id := range keys(l.distinctness) {
		if d := l.distinctness[id]; d.Ref == ref || d.Prior == ref {
			distinctness = append(distinctness, id)
		}
	}
	index := l.Index()
	inherited := l.inherit(ref, index, distinctness, lineage, affected)
	proposalDigest, err := Digest(p)
	if err != nil {
		return none, err
	}
	plan := Plan{Base: l.head, Index: index, Proposal: ref, Scope: scopeID, Successor: after,
		ProposalDigest: proposalDigest, ScopeAuthority: l.scopeAuthority[ref],
		InheritedMateriality: inherited, PriorReviews: []PriorReview{}, Delta: delta, Affected: []PlanTier{},
		Distinctness: distinctness}
	for _, id := range keys(affected) {
		var prior *string
		if review, ok := l.reviewHeads[id]; ok {
			prior = &review
		}
		plan.PriorReviews = append(plan.PriorReviews, PriorReview{id, prior})
		plan.Affected = append(plan.Affected, PlanTier{id, affected[id]})
	}
	return plan, nil
}

// delta compares old and new resolution over the whole source universe and
// gives each changed occurrence its minimum tier.
func (l *Ledger) delta(base, after Snapshot, p Proposal) ([]PlanDelta, map[string]int, error) {
	decisions := func(refs []string) []Decision {
		out := []Decision{}
		for _, r := range refs {
			out = append(out, Decision{Ref: r, Rule: l.proposals[r].Rule, Value: l.proposals[r].Value})
		}
		return out
	}
	delta, tiers := []PlanDelta{}, map[string]int{}
	for _, o := range l.universes[p.Source] {
		old, err := l.resolve(base, p.Profile, p.Source, o, "", true)
		if err != nil {
			return nil, nil, err
		}
		new, err := l.resolve(after, p.Profile, p.Source, o, "", true)
		if err != nil {
			return nil, nil, err
		}
		if slices.Equal(old, new) {
			continue
		}
		delta = append(delta, PlanDelta{o, old, new})
		tiers[o] = minimum(decisions(old), decisions(new), p.Material || l.flagged(p.Ref, o))
	}
	return delta, tiers, nil
}

// flagged reports an author-set escalation on an unadopted lineage member. It
// binds unless that member's current scope excludes the occurrence.
func (l *Ledger) flagged(ref, occurrence string) bool {
	for member := range l.lineage(ref) {
		if !l.proposals[member].Material || !l.open(member) {
			continue
		}
		heads := l.scopeHeads[member]
		if len(heads) == 0 || slices.ContainsFunc(heads, func(h string) bool {
			return !slices.Contains(l.scopes[h].Excluded, occurrence)
		}) {
			return true
		}
	}
	return false
}

// inherit carries qualified tiers onto still-affected artifacts from every
// judgment on an unadopted lineage member and every earlier plan of this
// proposal, so neither replanning nor re-proposing can downgrade. An adopted
// member's judgments were consumed by its own transition.
func (l *Ledger) inherit(ref, index string, distinctness []string, lineage map[string]bool,
	affected map[string]int) []string {
	applies := func(m Materiality) bool {
		return slices.ContainsFunc(m.Tiers, func(t PlanTier) bool { _, ok := affected[t.ID]; return ok })
	}
	siblings := []string{}
	for _, id := range keys(l.materiality) {
		judgment := l.materiality[id]
		if member := l.plans[judgment.Plan].Proposal; lineage[member] && l.open(member) && applies(judgment) {
			siblings = append(siblings, id)
		}
	}
	// A judgment on a plan of this proposal with the same context is a competing
	// claim on this very plan, not history.
	sameContext := func(previous Plan) bool {
		theirs := []string{}
		for _, id := range previous.InheritedMateriality {
			if l.plans[l.materiality[id].Plan].Proposal != ref {
				theirs = append(theirs, id)
			}
		}
		return previous.Base == l.head && previous.Index == index && previous.ScopeAuthority == l.scopeAuthority[ref] &&
			slices.Equal(previous.Distinctness, distinctness) && slices.Equal(theirs, siblings)
	}
	inherited := []string{}
	for _, id := range keys(l.materiality) {
		judgment := l.materiality[id]
		if previous := l.plans[judgment.Plan]; !slices.Contains(siblings, id) &&
			(previous.Proposal != ref || sameContext(previous)) {
			continue
		}
		if !applies(judgment) {
			continue
		}
		for _, t := range judgment.Tiers {
			if tier, ok := affected[t.ID]; ok {
				affected[t.ID] = max(tier, t.Tier)
			}
		}
		inherited = append(inherited, id)
	}
	return inherited
}

// requireCurrentPlan refuses any plan that would not be reproduced exactly now.
// Refusals from rebuilding (for example a contested scope) keep their own code.
func (l *Ledger) requireCurrentPlan(plan Plan, planID string) error {
	if plan.Base != l.head || plan.Index != l.Index() {
		return refuse("stale_impact_plan")
	}
	now, err := l.buildPlan(plan.Proposal, plan.Scope, l.head)
	if err != nil {
		return err
	}
	id, err := now.ID()
	if err != nil {
		return err
	}
	if id != planID {
		return refuse("stale_impact_plan")
	}
	return nil
}
