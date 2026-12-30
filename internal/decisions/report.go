package decisions

import "slices"

// ReportArtifact is one affected artifact in an impact report.
type ReportArtifact struct {
	ID                  string   `json:"id"`
	MinimumTier         int      `json:"minimum_tier"`
	ConfirmedTier       *int     `json:"confirmed_tier"`
	PriorSelectedReview *string  `json:"prior_selected_review"`
	AffectedOccurrences []string `json:"affected_occurrences"`
}

// ImpactReport is the reviewable form of a recorded plan. Status "prospective"
// means only that the plan still reproduces; it is not approval.
type ImpactReport struct {
	Status               string           `json:"status"`
	Plan                 string           `json:"plan"`
	Governance           string           `json:"governance"`
	Index                string           `json:"index"`
	Proposal             string           `json:"proposal"`
	ProposalDigest       string           `json:"proposal_digest"`
	Scope                string           `json:"scope"`
	Source               string           `json:"source"`
	Profile              string           `json:"profile"`
	InheritedMateriality []string         `json:"inherited_materiality"`
	IncludedOccurrences  []string         `json:"included_occurrences"`
	ExcludedOccurrences  []string         `json:"excluded_occurrences"`
	UnresolvedOccurrence []string         `json:"unresolved_occurrences"`
	AffectedOccurrences  []string         `json:"affected_occurrences"`
	Delta                []PlanDelta      `json:"delta"`
	AffectedArtifacts    []ReportArtifact `json:"affected_artifacts"`
	ReviewerMinutes      *int             `json:"reviewer_minutes"` // unknown, never invented
	Distinctness         []ReportDistinct `json:"distinctness"`
}

// ReportDistinct is a distinctness determination the plan relied on.
type ReportDistinct struct {
	ID string `json:"id"`
	Distinctness
}

// ImpactReport describes a recorded plan; materialityID may be empty.
func (l *Ledger) ImpactReport(planID, materialityID string) (ImpactReport, error) {
	stored, ok := l.plans[planID]
	if !ok {
		return ImpactReport{}, refuse("unknown_plan")
	}
	plan := stored.clone()
	p := l.proposals[plan.Proposal]
	scope := l.scopes[plan.Scope]
	var confirmed map[string]int
	if materialityID != "" {
		if err := effective(l.materialityHeads[planID], materialityID, "materiality"); err != nil {
			return ImpactReport{}, err
		}
		confirmed = l.materiality[materialityID].tiers()
	}
	status := "prospective"
	if err := l.requireCurrentPlan(plan, planID); err != nil {
		status = "historical_or_stale"
	}
	r := ImpactReport{
		Status: status, Plan: planID, Governance: plan.Base, Index: plan.Index, Proposal: plan.Proposal,
		ProposalDigest: plan.ProposalDigest, Scope: plan.Scope, Source: p.Source, Profile: p.Profile,
		InheritedMateriality: plan.InheritedMateriality, IncludedOccurrences: slices.Clone(scope.Included),
		ExcludedOccurrences: slices.Clone(scope.Excluded), UnresolvedOccurrence: slices.Clone(scope.Unresolved),
		AffectedOccurrences: []string{}, Delta: plan.Delta, AffectedArtifacts: []ReportArtifact{},
		Distinctness: []ReportDistinct{},
	}
	for _, id := range plan.Distinctness {
		r.Distinctness = append(r.Distinctness, ReportDistinct{id, l.distinctness[id]})
	}
	changed := map[string]bool{}
	for _, d := range plan.Delta {
		r.AffectedOccurrences = append(r.AffectedOccurrences, d.Occurrence)
		changed[d.Occurrence] = true
	}
	minimum := map[string]int{}
	for _, t := range plan.Affected {
		minimum[t.ID] = t.Tier
	}
	for _, prior := range plan.PriorReviews {
		row := ReportArtifact{ID: prior.Artifact, MinimumTier: minimum[prior.Artifact],
			PriorSelectedReview: prior.Review, AffectedOccurrences: []string{}}
		if confirmed != nil {
			tier := confirmed[prior.Artifact]
			row.ConfirmedTier = &tier
		}
		for _, o := range l.artifacts[prior.Artifact].Occurrences {
			if changed[o] {
				row.AffectedOccurrences = append(row.AffectedOccurrences, o)
			}
		}
		r.AffectedArtifacts = append(r.AffectedArtifacts, row)
	}
	return r, nil
}
