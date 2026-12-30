package decisions

// StateDigest is the canonical observable ledger state compared, call by call,
// with prototype/go_trace_conformance.py. Keep both definitions identical.
func (l *Ledger) StateDigest() (string, error) {
	transitions := map[string][]any{}
	for head, t := range l.transitions {
		transitions[head] = t.record()
	}
	none := []string{}
	return Digest(map[string]any{
		"head": l.head, "index": l.Index(), "artifacts": keys(l.artifacts),
		"records": map[string]any{
			"proposals": keys(l.proposals), "scopes": keys(l.scopes), "plans": keys(l.plans),
			"materiality": keys(l.materiality), "snapshots": keys(l.snapshots), "findings": keys(l.findings),
			"reviews": keys(l.reviews), "distinctness": keys(l.distinctness),
			"settlements": keys(l.settlements), "reopenings": keys(l.reopenings),
			// Not ported yet; a trace is truncated before it could create these.
			"partial_scopes": none, "manifests": none,
		},
		"states": l.states, "scope_heads": l.scopeHeads, "scope_authority": l.scopeAuthority,
		"materiality_heads": l.materialityHeads, "review_heads": l.reviewHeads,
		"adjudicated": l.adjudicated, "adoptions": l.adoptions, "participation": l.participation, "review_cuts": l.reviewCuts,
		"transitions": transitions, "questions": l.questions,
		"observations": l.observations, "observation_ids": keys(l.observationIDs),
		"blockers": l.snapshots[l.head].Blockers,
	})
}

// record mirrors the reference's (before, plan, judgment) tuple, where a
// transition without an impact plan holds None rather than "".
func (t transition) record() []any {
	optional := func(s string) any {
		if s == "" {
			return nil
		}
		return s
	}
	return []any{t.before, optional(t.plan), optional(t.materiality)}
}
