package decisions

import (
	"encoding/json"
	"slices"
)

// Review is one immutable human disposition of exact rendering content, bound to
// the policy that governed its artifact when it was made.
type Review struct {
	Artifact    string          `json:"artifact"`
	Content     string          `json:"content"`
	Binding     string          `json:"binding"`
	Reviewer    string          `json:"reviewer"`
	Tier        int             `json:"tier"`
	Prior       *string         `json:"prior"`
	Snapshot    string          `json:"snapshot"`
	Disposition string          `json:"disposition"`
	Reason      string          `json:"reason"`
	Transitions []TransitionRef `json:"transitions"`
}

// TransitionRef names a transition that changed an artifact's dependencies.
// Plan and Materiality are empty for block and withdrawal transitions.
type TransitionRef struct {
	Head, Plan, Materiality string
}

func (t TransitionRef) MarshalJSON() ([]byte, error) {
	return json.Marshal(transition{t.Head, t.Plan, t.Materiality}.record())
}

const approved = "approved"

// binding commits to the artifact and the exact decisions governing each of its
// occurrences in snap. It refuses where resolution does, including on blockers.
func (l *Ledger) binding(snap Snapshot, a Artifact) (string, error) {
	artifact, err := Digest(a)
	if err != nil {
		return "", err
	}
	active := activeScopes(snap)
	rows := [][2]any{}
	for _, o := range a.Occurrences { // stored sorted
		refs, err := l.resolve(snap, a.Profile, a.Source, o, "", false)
		if err != nil {
			return "", err
		}
		governing := [][3]string{}
		for _, ref := range refs {
			d, err := Digest(l.proposals[ref])
			if err != nil {
				return "", err
			}
			governing = append(governing, [3]string{ref, d, active[ref]})
		}
		rows = append(rows, [2]any{o, governing})
	}
	return Digest(map[string]any{"artifact": artifact, "source_digest": snap.SourceDigest, "occurrences": rows})
}

// minimumTier walks from the exact prior approval to the current head, ignoring
// transitions that do not alter this artifact's dependencies. Exactly one
// relevant plan carries its qualified tier; anything else is Full. The returned
// transitions are oldest first.
func (l *Ledger) minimumTier(a Artifact, selected string) (int, []TransitionRef, error) {
	none := []TransitionRef{}
	prior, ok := l.reviews[selected]
	if !ok || prior.Artifact != a.ID || prior.Disposition != approved {
		return Full, none, nil
	}
	then, err := l.binding(l.snapshots[prior.Snapshot], a)
	if err != nil {
		return 0, nil, err
	}
	if prior.Binding != then {
		return Full, none, nil
	}
	relevant, tier := []TransitionRef{}, Full
	for h := l.head; h != prior.Snapshot; {
		t, known := l.transitions[h]
		if !known { // unverifiable ancestry
			return Full, none, nil
		}
		if t.plan != "" {
			if planTier, ok := l.materiality[t.materiality].tiers()[a.ID]; ok {
				relevant, tier = append(relevant, TransitionRef{h, t.plan, t.materiality}), planTier
			}
		} else {
			changed, err := l.altered(l.snapshots[t.before], l.snapshots[h], a)
			if err != nil {
				return 0, nil, err
			}
			if changed {
				relevant, tier = append(relevant, TransitionRef{Head: h}), Full
			}
		}
		h = t.before
	}
	if len(relevant) != 1 {
		tier = Full
	}
	slices.Reverse(relevant)
	return tier, relevant, nil
}

// altered reports whether a block or withdrawal transition touched the artifact.
func (l *Ledger) altered(before, after Snapshot, a Artifact) (bool, error) {
	for _, pair := range [2][2]Snapshot{{before, after}, {after, before}} {
		for _, id := range pair[0].Blockers {
			f := l.findings[id]
			if !slices.Contains(pair[1].Blockers, id) && f.Profile == a.Profile && f.Source == a.Source &&
				slices.ContainsFunc(a.Occurrences, func(o string) bool { return slices.Contains(f.Occurrences, o) }) {
				return true, nil
			}
		}
	}
	for _, o := range a.Occurrences {
		old, err := l.resolve(before, a.Profile, a.Source, o, "", true)
		if err != nil {
			return false, err
		}
		new, err := l.resolve(after, a.Profile, a.Source, o, "", true)
		if err != nil {
			return false, err
		}
		if !slices.Equal(old, new) {
			return true, nil
		}
	}
	return false, nil
}

// Qualify records a rendering reviewer's disposition of exact content and makes
// it the artifact's selected review. prior must name the current selection (nil
// when there is none). disposition is "approved", "rejected", "request_changes"
// or "deferred". A tier below Full needs an eligible prior approval.
func (l *Ledger) Qualify(artifactID, content, reviewer, expected string, tier int, prior *string,
	disposition, reason string) (string, error) {
	if err := l.checkHead(expected); err != nil {
		return "", err
	}
	a, ok := l.artifacts[artifactID]
	if !ok {
		return "", refuse("unknown_artifact")
	}
	if err := l.grant(reviewer, "rendering_reviewer", a.Profile, a.Source, true); err != nil {
		return "", err
	}
	negative := disposition == "rejected" || disposition == "request_changes" || disposition == "deferred"
	if blank(content) || tier < Mechanical || tier > Full || (disposition != approved && !negative) ||
		(negative && blank(reason)) {
		return "", refuse("invalid_review_tier_or_content")
	}
	current, err := l.binding(l.snapshots[l.head], a)
	if err != nil {
		return "", err
	}
	// Every replacement names the exact current selection: no last write wins.
	selected, hasSelection := l.reviewHeads[a.ID]
	if (prior == nil) == hasSelection || (prior != nil && *prior != selected) {
		return "", refuse("stale_or_missing_selected_review")
	}
	old := l.reviews[selected]
	minimum, transitions, err := l.minimumTier(a, selected)
	if err != nil {
		return "", err
	}
	if disposition == approved {
		if err := l.independent(reviewer, a, transitions); err != nil {
			return "", err
		}
	}
	if tier < Full {
		if !hasSelection || old.Disposition != approved || len(transitions) == 0 {
			return "", refuse("missing_valid_predecessor_review")
		}
		if tier < minimum {
			return "", refuse("review_tier_downgrade")
		}
		if tier == Mechanical && (content != old.Content || minimum != Mechanical) {
			return "", refuse("changed_content_cannot_carry_forward")
		}
	}
	review := Review{Artifact: a.ID, Content: content, Binding: current, Reviewer: reviewer, Tier: tier,
		Prior: clonePtr(prior), Snapshot: l.head, Disposition: disposition, Reason: reason, Transitions: transitions}
	id, err := Digest(review)
	if err != nil {
		return "", err
	}
	l.reviews[id], l.reviewHeads[a.ID] = review, id
	return id, nil
}

// independent refuses a reviewer who was a source authority for adopting any
// decision now governing the artifact, or any plan in its reviewed interval.
func (l *Ledger) independent(reviewer string, a Artifact, transitions []TransitionRef) error {
	refs := []string{}
	for _, o := range a.Occurrences {
		governing, err := l.resolve(l.snapshots[l.head], a.Profile, a.Source, o, "", false)
		if err != nil {
			return err
		}
		refs = append(refs, governing...)
	}
	for _, t := range transitions {
		if t.Plan != "" {
			refs = append(refs, l.plans[t.Plan].Proposal)
		}
	}
	for _, ref := range refs {
		if slices.Contains(l.adoptedAuthority[ref], reviewer) {
			return refuse("independent_rendering_review_required")
		}
	}
	return nil
}
