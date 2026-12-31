package decisions

// Materiality is one qualified reviewer's tier judgment for one exact plan.
type Materiality struct {
	Plan     string     `json:"plan"`
	Reviewer string     `json:"reviewer"`
	Tiers    []PlanTier `json:"tiers"`
	Replaces *string    `json:"replaces"`
}

func (m Materiality) tiers() map[string]int {
	out := map[string]int{}
	for _, t := range m.Tiers {
		out[t.ID] = t.Tier
	}
	return out
}

// lowers reports whether chosen falls below any tier recorded in m.
func lowers(chosen map[string]int, m Materiality) bool {
	for _, t := range m.Tiers {
		if chosen[t.ID] < t.Tier {
			return true
		}
	}
	return false
}

// ConfirmMateriality records tiers for exactly the plan's affected artifacts,
// never below the computed minimum. A nil tiers map confirms the minimum.
func (l *Ledger) ConfirmMateriality(planID, reviewer string, tiers map[string]int, replaces *string) (string, error) {
	plan, ok := l.plans[planID]
	if !ok {
		return "", refuse("unknown_plan")
	}
	p := l.proposals[plan.Proposal]
	if err := l.grant(reviewer, "source_reviewer", p.Profile, p.Source, true); err != nil {
		return "", err
	}
	if err := l.requireCurrentPlan(plan, planID); err != nil {
		return "", err
	}
	if tiers != nil && len(tiers) != len(plan.Affected) {
		return "", refuse("invalid_tier_downgrade_or_coverage")
	}
	judgment := Materiality{Plan: planID, Reviewer: reviewer, Tiers: []PlanTier{}, Replaces: clonePtr(replaces)}
	confirmed := map[string]int{}
	for _, minimum := range plan.Affected {
		tier, ok := minimum.Tier, true
		if tiers != nil {
			tier, ok = tiers[minimum.ID]
		}
		if !ok || tier < Mechanical || tier > Full || tier < minimum.Tier {
			return "", refuse("invalid_tier_downgrade_or_coverage")
		}
		confirmed[minimum.ID] = tier
		judgment.Tiers = append(judgment.Tiers, PlanTier{minimum.ID, tier})
	}
	if replaces != nil {
		if previous, ok := l.materiality[*replaces]; ok && lowers(confirmed, previous) {
			return "", refuse("invalid_tier_downgrade_or_coverage")
		}
	}
	id, next, err := confirmRecord(l.materiality, l.materialityHeads[planID], judgment, replaces)
	if err != nil {
		return "", err
	}
	l.materiality[id], l.materialityHeads[planID] = judgment, next
	l.participate(Participation{p.Ref, reviewer, assessed, ""})
	l.authorize(id, p.Profile, p.Source, acting{reviewer, "source_reviewer"})
	return id, nil
}

// AdjudicateMateriality resolves an exact conflict, even on a stale plan; this
// settles evidence and never makes that plan adoptable again. The selection may
// not fall below any competing judgment.
func (l *Ledger) AdjudicateMateriality(planID, selected string, expected []string, reviewer, reason string) (string, error) {
	return l.AdjudicateMaterialityAt(planID, &selected, expected, nil, reviewer, reason)
}

// AdjudicateMaterialityAt either selects one competing judgment (tiers nil) or,
// with no selection, records a new one at or above all of them. The latter
// covers judgments that each exceed the other somewhere, which no selection
// could settle without lowering a tier.
func (l *Ledger) AdjudicateMaterialityAt(planID string, selected *string, expected []string,
	tiers map[string]int, reviewer, reason string) (string, error) {
	plan, ok := l.plans[planID]
	var id string
	var chosen Materiality
	known := true
	if tiers == nil {
		id = value(selected)
		chosen, known = l.materiality[id]
	}
	if !ok || !known {
		return "", refuse("unknown_plan_or_judgment")
	}
	p := l.proposals[plan.Proposal]
	if err := l.grant(reviewer, "source_reviewer", p.Profile, p.Source, true); err != nil {
		return "", err
	}
	if !l.open(p.Ref) {
		return "", refuse("not_proposed")
	}
	if tiers != nil {
		if selected != nil {
			return "", refuse("stale_or_invalid_conflict")
		}
		if len(tiers) != len(plan.Affected) {
			return "", refuse("invalid_tier_downgrade_or_coverage")
		}
		chosen = Materiality{Plan: planID, Reviewer: reviewer, Tiers: []PlanTier{}}
		for _, affected := range plan.Affected {
			tier, ok := tiers[affected.ID]
			if !ok || tier < Mechanical || tier > Full {
				return "", refuse("invalid_tier_downgrade_or_coverage")
			}
			chosen.Tiers = append(chosen.Tiers, PlanTier{affected.ID, tier})
		}
	}
	current := l.materialityHeads[planID]
	for _, r := range current {
		if lowers(chosen.tiers(), l.materiality[r]) {
			return "", refuse("invalid_tier_downgrade_or_coverage")
		}
	}
	candidate := id
	if tiers != nil {
		var err error
		if id, err = Digest(chosen); err != nil {
			return "", err
		}
		// A new judgment is not among the competitors, which must still be exact.
		if len(current) > 0 {
			candidate = current[0]
		}
	}
	if err := l.adjudicable(current, candidate, expected, reviewer, reason, p.Ref); err != nil {
		return "", err
	}
	l.materiality[id], l.materialityHeads[planID] = chosen, []string{id}
	if tiers != nil {
		l.authorize(id, p.Profile, p.Source, acting{reviewer, "source_reviewer"})
	}
	l.selectAdjudicated(p.Ref, id, reviewer)
	return id, nil
}
