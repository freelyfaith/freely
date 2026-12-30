package decisions

import "slices"

// Question is a reconsideration inquiry. It never changes what governs.
type Question struct {
	ID     string `json:"id"`
	Target string `json:"target"`
	Actor  string `json:"actor"`
	Reason string `json:"reason"`
	State  string `json:"state"`
}

// Observation is (target ref, proposal digest, actor, reason).
type Observation [4]string

// Request records an attributed observation against an active decision. It
// joins the target's live inquiry if there is one and returns that inquiry ID.
func (l *Ledger) Request(questionID, ref, reason, actor string) (string, error) {
	p, err := l.proposal(ref)
	if err != nil {
		return "", err
	}
	if err := l.grant(actor, "contributor", p.Profile, p.Source, false); err != nil {
		return "", err
	}
	if (!l.active(ref) && !l.withdrawnWithBlock(ref)) || blank(reason) || l.observationIDs[questionID] {
		return "", refuse("invalid_reconsideration")
	}
	subject, joined := questionID, false
	for id, q := range l.questions { // at most one open or accepted inquiry per target
		if q.Target == ref && (q.State == "open" || q.State == "accepted") {
			subject, joined = id, true
		}
	}
	proposalDigest, err := Digest(p)
	if err != nil {
		return "", err
	}
	observation := Observation{ref, proposalDigest, actor, reason}
	if slices.Contains(l.observations[subject], observation) {
		return "", refuse("duplicate_reconsideration")
	}
	if err := encodable(questionID, observation); err != nil {
		return "", err
	}
	if !joined {
		l.questions[questionID] = Question{questionID, ref, actor, reason, "open"}
	}
	l.observationIDs[questionID] = true
	l.observations[subject] = append(slices.Clone(l.observations[subject]), observation)
	return subject, nil
}

func (l *Ledger) active(ref string) bool {
	return slices.ContainsFunc(l.snapshots[l.head].Active, func(b [2]string) bool { return b[0] == ref })
}

// Observations lists every attributed observation on an inquiry.
func (l *Ledger) Observations(questionID string) ([]Observation, error) {
	if _, ok := l.questions[questionID]; !ok {
		return nil, refuse("unknown_inquiry")
	}
	return slices.Clone(l.observations[questionID]), nil
}

// Consider accepts, declines or retains. Retention needs a second, independent
// qualified source reviewer and no unresolved blocking finding.
func (l *Ledger) Consider(questionID, actor, decision, reason string, sourceReviewer *string) error {
	q, ok := l.questions[questionID]
	if !ok {
		return refuse("unknown_inquiry")
	}
	p := l.proposals[q.Target]
	if err := l.grant(actor, "steward", p.Profile, p.Source, true); err != nil {
		return err
	}
	allowed := (q.State == "open" && (decision == "accepted" || decision == "declined")) ||
		(q.State == "accepted" && decision == "retained")
	if blank(reason) || !allowed {
		return refuse("invalid_inquiry_transition")
	}
	if !l.active(q.Target) && (decision == "retained" || !l.withdrawnWithBlock(q.Target)) {
		return refuse("inactive_target")
	}
	if decision == "retained" {
		for _, f := range l.snapshots[l.head].Blockers {
			if l.findings[f].Target == q.Target {
				return refuse("unresolved_blocking_finding")
			}
		}
		if sourceReviewer == nil {
			return refuse("unauthorized:source_reviewer")
		}
		if err := l.grant(*sourceReviewer, "source_reviewer", p.Profile, p.Source, true); err != nil {
			return err
		}
		if *sourceReviewer == actor {
			return refuse("independent_retention_review_required")
		}
	}
	if err := encodable(actor, reason, sourceReviewer); err != nil {
		return err
	}
	q.State = decision
	l.questions[questionID] = q
	return nil
}
