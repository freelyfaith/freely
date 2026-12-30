package decisions

import (
	"encoding/json"
	"slices"
)

// PlanDelta, PlanTier and PriorReview encode as arrays, matching the
// reference's tuples so plan IDs are identical.
type PlanDelta struct {
	Occurrence string
	Old, New   []string
}

func (d PlanDelta) MarshalJSON() ([]byte, error) {
	return json.Marshal([]any{d.Occurrence, d.Old, d.New})
}

// UnmarshalJSON reads the reference's tuple.
func (d *PlanDelta) UnmarshalJSON(raw []byte) error {
	var x [3]json.RawMessage
	if err := json.Unmarshal(raw, &x); err != nil {
		return err
	}
	if err := json.Unmarshal(x[0], &d.Occurrence); err != nil {
		return err
	}
	if err := json.Unmarshal(x[1], &d.Old); err != nil {
		return err
	}
	return json.Unmarshal(x[2], &d.New)
}

// PlanTier is an affected artifact and its minimum or confirmed tier.
type PlanTier struct {
	ID   string
	Tier int
}

func (t PlanTier) MarshalJSON() ([]byte, error) { return json.Marshal([]any{t.ID, t.Tier}) }

// UnmarshalJSON reads the reference's tuple.
func (t *PlanTier) UnmarshalJSON(raw []byte) error {
	var x [2]json.RawMessage
	if err := json.Unmarshal(raw, &x); err != nil {
		return err
	}
	if err := json.Unmarshal(x[0], &t.ID); err != nil {
		return err
	}
	return json.Unmarshal(x[1], &t.Tier)
}

// PriorReview is an affected artifact and its selected review at planning time.
type PriorReview struct {
	Artifact string
	Review   *string
}

func (r PriorReview) MarshalJSON() ([]byte, error) { return json.Marshal([]any{r.Artifact, r.Review}) }

// UnmarshalJSON reads the reference's tuple.
func (r *PriorReview) UnmarshalJSON(raw []byte) error {
	var x [2]json.RawMessage
	if err := json.Unmarshal(raw, &x); err != nil {
		return err
	}
	if err := json.Unmarshal(x[0], &r.Artifact); err != nil {
		return err
	}
	return json.Unmarshal(x[1], &r.Review)
}

// Plan is a counterfactual impact plan bound to an exact head, artifact index,
// proposal, scope and scope authority. It grants nothing by itself.
type Plan struct {
	Base                 string        `json:"base"`
	Index                string        `json:"index"`
	Proposal             string        `json:"proposal"`
	Scope                string        `json:"scope"`
	Successor            Snapshot      `json:"successor"`
	ProposalDigest       string        `json:"proposal_digest"`
	ScopeAuthority       string        `json:"scope_authority"`
	InheritedMateriality []string      `json:"inherited_materiality"`
	PriorReviews         []PriorReview `json:"prior_reviews"`
	Delta                []PlanDelta   `json:"delta"`
	Affected             []PlanTier    `json:"affected"`
	Distinctness         []string      `json:"distinctness"` // determinations naming this proposal
}

// ID is the content address of the plan.
func (p Plan) ID() (string, error) { return Digest(p) }

func (s Snapshot) clone() Snapshot {
	s.Active = slices.Clone(s.Active)
	s.Blockers = slices.Clone(s.Blockers)
	s.Predecessor = clonePtr(s.Predecessor)
	s.Disposition = slices.Clone(s.Disposition)
	return s
}

func (p Plan) clone() Plan {
	p.Successor = p.Successor.clone()
	p.InheritedMateriality = slices.Clone(p.InheritedMateriality)
	p.PriorReviews = slices.Clone(p.PriorReviews)
	for i := range p.PriorReviews {
		p.PriorReviews[i].Review = clonePtr(p.PriorReviews[i].Review)
	}
	p.Delta = slices.Clone(p.Delta)
	for i := range p.Delta {
		p.Delta[i].Old, p.Delta[i].New = slices.Clone(p.Delta[i].Old), slices.Clone(p.Delta[i].New)
	}
	p.Affected = slices.Clone(p.Affected)
	p.Distinctness = slices.Clone(p.Distinctness)
	return p
}
