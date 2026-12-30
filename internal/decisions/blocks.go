package decisions

import "slices"

// ReportBlock records a qualified material concern on exact active scope and
// returns its finding ID. It fences those occurrences in every later snapshot
// until a qualified disposition; earlier snapshots remain readable history.
func (l *Ledger) ReportBlock(ref string, occurrences []string, reviewer, reason, expected string) (string, error) {
	if err := l.checkHead(expected); err != nil {
		return "", err
	}
	p, err := l.proposal(ref)
	if err != nil {
		return "", err
	}
	if err := l.grant(reviewer, "source_reviewer", p.Profile, p.Source, true); err != nil {
		return "", err
	}
	snap := l.snapshots[l.head]
	scopeID, governing := activeScopes(snap)[ref]
	ids := sorted(occurrences)
	invalid := !governing || len(ids) == 0 || !sortedUniqueIDs(ids) || blank(reason)
	for _, o := range ids {
		invalid = invalid || !slices.Contains(l.scopes[scopeID].Included, o)
	}
	if invalid {
		return "", refuse("invalid_blocking_scope")
	}
	proposalDigest, err := Digest(p)
	if err != nil {
		return "", err
	}
	finding := Finding{Target: ref, ProposalDigest: proposalDigest, Profile: p.Profile, Source: p.Source,
		Occurrences: ids, Reviewer: reviewer, Reason: reason}
	id, err := Digest(finding)
	if err != nil {
		return "", err
	}
	if slices.Contains(snap.Blockers, id) {
		return "", refuse("duplicate_blocking_finding")
	}
	next := snap.clone()
	next.Blockers = sorted(append(next.Blockers, id))
	head, next, err := l.successor(next, "block", id, reviewer, "", "")
	if err != nil {
		return "", err
	}
	l.findings[id] = finding
	l.blockCuts[head] = len(l.participation)
	l.authorize(head, p.Profile, p.Source, acting{reviewer, "source_reviewer"})
	l.participate(Participation{ref, reviewer, reported, ""})
	l.advance(head, next)
	return id, nil
}

// ResolveBlock disposes of an active finding with a steward and an independent
// source reviewer. disposition is "retained", "withdrawn" or
// "resolved_by_successor". Withdrawal removes the whole policy but keeps the
// finding as a blocking tombstone; nothing falls back to another rule.
func (l *Ledger) ResolveBlock(findingID, steward, reviewer, reason, expected, disposition string) error {
	if err := l.checkHead(expected); err != nil {
		return err
	}
	snap := l.snapshots[l.head]
	if !slices.Contains(snap.Blockers, findingID) || blank(reason) {
		return refuse("inactive_blocking_finding")
	}
	f := l.findings[findingID]
	if err := l.grant(steward, "steward", f.Profile, f.Source, true); err != nil {
		return err
	}
	if err := l.grant(reviewer, "source_reviewer", f.Profile, f.Source, true); err != nil {
		return err
	}
	if l.disqualified(reviewer, "block_review", l.family(f.Target),
		party{reporter, f.Reviewer}, party{disposingSteward, steward}) {
		return refuse("independent_block_review_required")
	}
	if l.disqualified(steward, "block_disposition", l.family(f.Target)) {
		return refuse("independent_block_disposition_required")
	}
	active := activeScopes(snap)
	scopeID, governing := active[f.Target]
	next := snap.clone()
	switch disposition {
	case "withdrawn":
		if !governing || !slices.Equal(f.Occurrences, l.scopes[scopeID].Included) {
			return refuse("withdrawal_requires_full_scope")
		}
		next.Active = slices.DeleteFunc(next.Active, func(b [2]string) bool { return b[0] == f.Target })
	case "retained", "resolved_by_successor":
		if disposition == "retained" && !governing {
			return refuse("inactive_target")
		}
		if disposition == "resolved_by_successor" {
			// Any later revision in the chain is a successor, not only the next.
			found, covered := false, false
			for _, b := range snap.Active {
				if !slices.Contains(l.ancestors(b[0]), f.Target) {
					continue
				}
				found = true
				covered = covered || !slices.ContainsFunc(f.Occurrences,
					func(o string) bool { return !slices.Contains(l.scopes[b[1]].Included, o) })
			}
			if !found {
				return refuse("missing_successor")
			}
			if !covered {
				return refuse("successor_does_not_cover_block")
			}
		}
		next.Blockers = slices.DeleteFunc(next.Blockers, func(b string) bool { return b == findingID })
	default:
		return refuse("invalid_block_disposition")
	}
	head, next, err := l.successor(next, disposition, findingID, steward, reviewer, reason)
	if err != nil {
		return err
	}
	if disposition == "withdrawn" {
		l.states[f.Target] = "withdrawn"
	}
	l.blockCuts[head] = len(l.participation)
	l.authorize(head, f.Profile, f.Source, acting{steward, "steward"}, acting{reviewer, "source_reviewer"})
	l.participate(Participation{f.Target, steward, blockDisposed, ""})
	l.participate(Participation{f.Target, reviewer, blockReviewed, ""})
	l.advance(head, next)
	return nil
}

// successor computes, without mutating, a policy-plan-free successor of the
// current head.
func (l *Ledger) successor(next Snapshot, disposition ...string) (string, Snapshot, error) {
	before := l.head
	next.Predecessor, next.Disposition = &before, disposition
	head, err := Digest(next)
	return head, next, err
}

// advance keeps an ancestry link even though no plan is involved: a return to an
// earlier effective set must not erase intervening history.
func (l *Ledger) advance(head string, next Snapshot) {
	l.transitions[head] = transition{before: l.head}
	l.snapshots[head], l.head = next, head
}

func activeScopes(snap Snapshot) map[string]string {
	out := map[string]string{}
	for _, b := range snap.Active {
		out[b[0]] = b[1]
	}
	return out
}
