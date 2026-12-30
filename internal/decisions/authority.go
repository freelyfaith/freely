package decisions

// Recorded authority (RFD 0002 §8.1). A role is checked when an act is made; the
// grant that allowed it is kept with the act and frozen with a release that
// counts it, so that a later appointment, or the end of one, changes neither. It
// is the ledger's own record of whom it let act: evidence for a synthetic
// exercise, not proof that anyone was appointed.

import "slices"

// roleOf is the role the actor of a participation entry held.
func roleOf(kind string) string {
	switch {
	case kind == authored:
		return "contributor"
	case slices.Contains(stewardParticipation, kind):
		return "steward"
	}
	return "source_reviewer"
}

// held is the grant that lets actor act now, in the form a release freezes, or nil.
func (l *Ledger) held(actor, role, profile, source string, humanRequired bool) *Grant {
	for _, g := range l.grants {
		if g.Actor == actor && g.Role == role && slices.Contains(g.Profiles, profile) &&
			slices.Contains(g.Sources, source) && (g.Human || !humanRequired) {
			g.Profiles, g.Sources = slices.Compact(sorted(g.Profiles)), slices.Compact(sorted(g.Sources))
			return &g
		}
	}
	return nil
}

func (l *Ledger) grant(actor, role, profile, source string, humanRequired bool) error {
	if l.held(actor, role, profile, source, humanRequired) == nil {
		return refuse("unauthorized:" + role)
	}
	return nil
}

type acting struct{ actor, role string }

// authorize keeps the grants the record or snapshot id was made under. A repeated
// act keeps those of the first.
func (l *Ledger) authorize(id, profile, source string, who ...acting) {
	if _, made := l.actGrants[id]; made {
		return
	}
	grants := []*Grant{}
	for _, w := range who {
		grants = append(grants, l.held(w.actor, w.role, profile, source, true))
	}
	l.actGrants[id] = grants
}

// authority names, for every log entry and every counted record, the grants it was
// made under. Acts holds one for each person who made the record.
type authority struct {
	Log    []string            `json:"log"`
	Acts   map[string][]string `json:"acts"`
	Grants map[string]Grant    `json:"grants"`
}

// authorityEvidence gathers the grants behind e. An act nobody was authorized to
// make names none, and is refused.
func (l *Ledger) authorityEvidence(e evidence, partial string) (authority, error) {
	out := authority{Log: []string{}, Acts: map[string][]string{}, Grants: map[string]Grant{}}
	name := func(g *Grant) (string, error) {
		if g == nil {
			return "", nil
		}
		id, err := Digest(*g)
		out.Grants[id] = *g
		return id, err
	}
	for _, entry := range e.Log {
		id, err := name(l.entryGrants[entry])
		if err != nil {
			return out, err
		}
		out.Log = append(out.Log, id)
	}
	acts := slices.Concat(keys(e.Scopes), keys(e.Reviews))
	for h, snap := range e.Ancestry {
		switch {
		case len(snap.Disposition) == 0:
		case snap.Disposition[0] == "adopt":
			acts = append(acts, snap.Disposition[2])
		default:
			acts = append(acts, h)
		}
	}
	if partial != "" {
		acts = append(acts, partial)
	}
	for _, ref := range acts {
		out.Acts[ref] = []string{}
		for _, g := range l.actGrants[ref] {
			id, err := name(g)
			if err != nil {
				return out, err
			}
			out.Acts[ref] = append(out.Acts[ref], id)
		}
	}
	return out, nil
}

// recheckLift judges a lift by its finding's own decision and the whole log as it
// stood. The frozen log may end before it, and does not say which decision a
// lifted finding concerned.
func (l *Ledger) recheckLift(head string) error {
	d := l.snapshots[head].Disposition
	finding, steward, reviewer := l.findings[d[1]], d[2], d[3]
	log := l.participation
	if cut, known := l.blockCuts[head]; known {
		log = log[:min(cut, len(log))]
	}
	proposals := map[string]Proposal{}
	for _, p := range log {
		if p.Kind == authored {
			proposals[p.Proposal] = l.proposals[p.Proposal]
		}
	}
	subjects := familyOf(proposals, log, finding.Target)
	if disqualified(log, steward, "block_disposition", subjects) ||
		disqualified(log, reviewer, "block_review", subjects, party{reporter, finding.Reviewer}, party{disposingSteward, steward}) {
		return refuse("independent_governing_judgment_required")
	}
	return nil
}

// checkAuthority refuses unless each judgment names a grant, frozen with it, that
// covered it. partial is the partial authorization's ID, or empty, and lifted says
// where each finding can have lain.
func checkAuthority(raw any, e proof, artifacts map[string]Artifact, partialID string, partial *PartialScope,
	lifted map[string]place, code string) {
	check := func(condition bool) {
		if !condition {
			deny(code)
		}
	}
	grants, acts, used, human := e.Authority.Grants, e.Authority.Acts, map[string]bool{}, map[string]bool{}
	for id, g := range grants {
		check(digestOf(part(raw, "authority", "grants", id)) == id && strictlySorted(g.Profiles) && strictlySorted(g.Sources))
		was, seen := human[g.Actor]
		check(!seen || was == g.Human)
		human[g.Actor] = g.Human
	}
	covers := func(id string, who acting, profile, source string) bool {
		used[id] = true
		g, found := grants[id]
		return found && g.Actor == who.actor && g.Role == who.role && slices.Contains(g.Profiles, profile) &&
			slices.Contains(g.Sources, source) && (g.Human || who.role == "contributor")
	}
	check(len(e.Authority.Log) == len(e.Log))
	for i, entry := range e.Log {
		p := at(e.Proposals, entry.Proposal)
		check(covers(e.Authority.Log[i], acting{entry.Actor, roleOf(entry.Kind)}, p.Profile, p.Source))
	}
	// Acts whose own record is counted; the log keeps only the first of identical entries.
	type judgment struct {
		who             acting
		profile, source string
	}
	type blockMade struct {
		head string
		who  []acting
	}
	counted, blocks, made := map[string]judgment{}, map[string][]blockMade{}, map[string]bool{}
	for sid, s := range e.Scopes {
		counted[sid] = judgment{acting{s.Reviewer, "source_reviewer"}, s.Profile, s.Source}
	}
	for id, r := range e.Reviews {
		a := at(artifacts, r.Artifact)
		counted[id] = judgment{acting{r.Reviewer, "rendering_reviewer"}, a.Profile, a.Source}
	}
	for h, snap := range e.Ancestry {
		if len(snap.Disposition) == 0 {
			continue
		}
		d := snap.Disposition
		switch d[0] {
		case "adopt":
			record := at(e.Adoptions, h)
			p := at(e.Proposals, record.Plan.Proposal)
			counted[d[2]] = judgment{acting{record.Materiality.Reviewer, "source_reviewer"}, p.Profile, p.Source}
			continue
		case "block":
			blocks[d[1]] = append(blocks[d[1]], blockMade{h, []acting{{d[2], "source_reviewer"}}})
		default:
			blocks[d[1]] = append(blocks[d[1]], blockMade{h, []acting{{d[2], "steward"}, {d[3], "source_reviewer"}}})
		}
		made[h] = true
	}
	if partial != nil {
		counted[partialID] = judgment{acting{partial.Steward, "steward"}, partial.Profile, partial.Source}
	}
	for id := range acts {
		if _, known := counted[id]; !known && !made[id] {
			deny("unreferenced_frozen_dependency")
		}
	}
	for id, j := range counted {
		check(len(acts[id]) == 1 && covers(acts[id][0], j.who, j.profile, j.source))
	}
	for finding, steps := range blocks {
		for _, b := range steps {
			check(len(acts[b.head]) == len(b.who))
		}
		// One decision the finding can have concerned accounts for everyone who acted on it.
		check(slices.ContainsFunc(lifted[finding].scopes, func(s Scope) bool {
			for _, b := range steps {
				for i, who := range b.who {
					if !covers(acts[b.head][i], who, s.Profile, s.Source) {
						return false
					}
				}
			}
			return true
		}))
	}
	exact(grants, keys(used))
}

// checkCustodian requires the custodian, who acts on the released snapshot, to be
// among the appointments the released profile's record holds.
func checkCustodian(m Manifest, record profileRecord, code string) {
	if !slices.ContainsFunc(record.Grants, func(g profileGrant) bool {
		return g.Actor == m.Custodian && g.Role == "release" && g.Human && slices.Contains(g.Sources, m.Source)
	}) {
		deny(code)
	}
}

// identities names four things a released rendering must not confuse (RFD 0002
// §8.1): the profile's stable name; its complete revision, which any change to it
// moves; the digest of only what governs this artifact, which decides whether to
// review again; and the rendering itself, which carrying it forward leaves alone.
func identities(m Manifest, binding, artifact, content string) map[string]any {
	revision := ""
	for _, p := range m.Profiles {
		if p[0] == m.Profile {
			revision = p[1]
		}
	}
	return map[string]any{"profile": m.Profile, "profile_revision": revision, "dependencies": binding,
		"rendering_revision": digestOf(map[string]any{"artifact": artifact, "content": content})}
}
