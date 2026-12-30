package decisions

// Propose records an immutable, non-effective proposal. Agents may propose.
func (l *Ledger) Propose(p Proposal) error {
	if err := l.grant(p.Author, "contributor", p.Profile, p.Source, false); err != nil {
		return err
	}
	if _, exists := l.proposals[p.Ref]; exists {
		return refuse("immutable_proposal")
	}
	if p.Relation != nil || p.RelationTarget != nil {
		return refuse("unsupported_relation")
	}
	if _, known := l.universes[p.Source]; !known || blank(p.Ref) || blank(p.Rule) || blank(p.Value) {
		return refuse("invalid_proposal")
	}
	if err := encodable(p); err != nil {
		return err
	}
	p.Supersedes = clonePtr(p.Supersedes)
	l.proposals[p.Ref] = p
	l.states[p.Ref] = "proposed"
	l.participate(Participation{p.Ref, p.Author, authored, ""})
	return nil
}

// Dispose rejects or defers a pending proposal. It never changes governance.
func (l *Ledger) Dispose(ref, actor, state, reason string) error {
	p, err := l.proposal(ref)
	if err != nil {
		return err
	}
	if err := l.grant(actor, "steward", p.Profile, p.Source, true); err != nil {
		return err
	}
	if !l.pending(ref) || (state != "rejected" && state != "deferred") || blank(reason) {
		return refuse("invalid_disposition")
	}
	if err := encodable(actor, reason); err != nil {
		return err
	}
	l.states[ref] = state
	return nil
}
