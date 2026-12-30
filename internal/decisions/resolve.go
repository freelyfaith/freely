package decisions

import "slices"

// resolve returns the governing refs for one occurrence, ordered by rule key.
// There is no precedence: a second active policy on the same rule blocks.
func (l *Ledger) resolve(snap Snapshot, profile, source, occurrence, rule string, ignoreBlockers bool) ([]string, error) {
	if !l.profiles[profile] {
		return nil, refuse("unknown_profile")
	}
	if !slices.Contains(l.universes[source], occurrence) {
		return nil, refuse("unknown_occurrence")
	}
	if !l.profileSources[[2]string{profile, source}] {
		return nil, refuse("unknown_profile_source")
	}
	if !ignoreBlockers {
		for _, id := range snap.Blockers {
			f := l.findings[id]
			if f.Profile == profile && f.Source == source && slices.Contains(f.Occurrences, occurrence) {
				return nil, refuse("blocking_finding")
			}
		}
	}
	byRule := map[string]string{}
	for _, binding := range snap.Active {
		p, s := l.proposals[binding[0]], l.scopes[binding[1]]
		if p.Profile != profile || p.Source != source || (rule != "" && p.Rule != rule) {
			continue
		}
		if slices.Contains(s.Unresolved, occurrence) {
			return nil, refuse("unresolved_scope")
		}
		if slices.Contains(s.Included, occurrence) {
			if _, taken := byRule[p.Rule]; taken {
				return nil, refuse("conflicting_policy")
			}
			byRule[p.Rule] = binding[0]
		}
	}
	refs := []string{}
	for _, k := range keys(byRule) {
		refs = append(refs, byRule[k])
	}
	return refs, nil
}

// Resolve reads any recorded snapshot, including historical ones. It is not a
// current assignment; use ResolveCurrent or Assignment for new work.
func (l *Ledger) Resolve(snapshot, profile, source, occurrence, rule string) ([]string, error) {
	snap, ok := l.snapshots[snapshot]
	if !ok {
		return nil, refuse("unknown_snapshot")
	}
	return l.resolve(snap, profile, source, occurrence, rule, false)
}

// ResolveCurrent refuses a stale expected head.
func (l *Ledger) ResolveCurrent(expected, profile, source, occurrence, rule string) ([]string, error) {
	if err := l.checkHead(expected); err != nil {
		return nil, err
	}
	return l.Resolve(expected, profile, source, occurrence, rule)
}

// Assignment returns the current governing directives with their exact identities.
func (l *Ledger) Assignment(expected, profile, source, occurrence, rule string) (Assignment, error) {
	refs, err := l.ResolveCurrent(expected, profile, source, occurrence, rule)
	if err != nil {
		return Assignment{}, err
	}
	active := map[string]string{}
	for _, binding := range l.snapshots[expected].Active {
		active[binding[0]] = binding[1]
	}
	out := Assignment{Status: "no_applicable_policy", Governance: expected, Profile: profile, Source: source,
		Occurrence: occurrence, Decisions: []Decision{}}
	for _, ref := range refs {
		p := l.proposals[ref]
		d, err := Digest(p)
		if err != nil {
			return Assignment{}, err
		}
		out.Status = "resolved"
		out.Decisions = append(out.Decisions, Decision{ref, d, active[ref], p.Rule, p.Value})
	}
	return out, nil
}
