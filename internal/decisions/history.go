package decisions

// The history validator (RFD 0002 §8.1). Compilation and frozen replay accept
// frozen evidence only if a ledger could have written it, and only then ask
// whether each judgment in it was independent. Callers run these inside guard.
// Invariants:
//
// Log: no entry twice; a proposal is authored, by its author, before anything
// else is recorded about it; kinds are known; a proposal is adopted once;
// distinctions are recorded both ways between different values of one rule that
// are not revisions of one another; adjudications and distinctions were
// independent where they stand.
//
// Chain: it starts empty; adoption activates only its own proposal and removes
// at most what that supersedes; no other transition activates anything.
//
// Adoption: its plan was made on the predecessor for exactly this successor; its
// materiality covers what the plan affects, at no lower tier; its 'adopted'
// entry is at its recorded position, positions rise along the chain, and every
// 'adopted' entry belongs to one.
//
// Withdrawal (it changes what governs): where it moved a released artifact, its
// steward and reviewer were independent at the position of their log entries.
//
// Review: its position follows every adoption up to its snapshot and precedes
// every later one; its binding is the one at that snapshot; it follows its
// predecessor; and where a plan found none selected, none precedes it.

import (
	"maps"
	"slices"
	"sort"
)

type ruleKey struct{ profile, source, rule string }

func keyOf(p Proposal) ruleKey { return ruleKey{p.Profile, p.Source, p.Rule} }

type actsBy struct {
	actor string
	key   ruleKey
	kind  string
}

type act struct {
	at  int
	ref string
}

// history is a validated participation log, indexed so that every later question
// is cheap.
type history struct {
	proposals map[string]Proposal
	log       []Participation
	position  map[Participation]int
	first     map[[2]string]int // (ref, kind) -> where that first happened
	authors   map[string]int
	acts      map[actsBy][]act
	split     map[[2]string]int // ordered pair of refs -> where they were distinguished
}

func pair(a, b string) [2]string { return [2]string{min(a, b), max(a, b)} }

func newHistory(log []Participation, proposals map[string]Proposal, code string) *history {
	h := &history{proposals: proposals, log: log, position: map[Participation]int{}, first: map[[2]string]int{},
		authors: map[string]int{}, acts: map[actsBy][]act{}, split: map[[2]string]int{}}
	for _, ref := range keys(proposals) {
		require(proposals[ref].Ref == ref)
	}
	for i, p := range log {
		_, seen := h.position[p]
		require(!seen && (slices.Contains(sourceParticipation, p.Kind) || slices.Contains(stewardParticipation, p.Kind)))
		if p.Kind == authored {
			require(at(proposals, p.Proposal).Author == p.Actor) // once: no entry repeats
			h.authors[p.Proposal] = i
		}
		_, known := h.authors[p.Proposal]
		other := p.Other == ""
		if p.Kind == distinguished {
			_, other = h.authors[p.Other]
		}
		require(known && other)
		first := [2]string{p.Proposal, p.Kind}
		_, again := h.first[first]
		require(p.Kind != adopted || !again)
		h.position[p] = i
		if !again {
			h.first[first] = i
		}
		by := actsBy{p.Actor, keyOf(proposals[p.Proposal]), p.Kind}
		h.acts[by] = append(h.acts[by], act{i, p.Proposal})
		if p.Kind == distinguished {
			if _, done := h.split[pair(p.Proposal, p.Other)]; !done {
				h.split[pair(p.Proposal, p.Other)] = i
			}
		}
	}
	for i, p := range log {
		switch p.Kind {
		case adjudicated:
			if h.disqualified(p.Actor, "adjudication", []string{p.Proposal}, i) {
				deny(code)
			}
		case distinguished:
			a, b := proposals[p.Proposal], proposals[p.Other]
			x, y := restated(a.Value), restated(b.Value)
			_, paired := h.position[Participation{p.Other, p.Actor, p.Kind, p.Proposal}]
			require(paired && keyOf(a) == keyOf(b) && x != y && !h.ancestors(p.Proposal, i)[p.Other] &&
				!h.ancestors(p.Other, i)[p.Proposal])
			for _, kind := range requirements["distinctness"] {
				for _, done := range h.acts[actsBy{p.Actor, keyOf(a), kind}] {
					if value := restated(proposals[done.ref].Value); done.at < i && (value == x || value == y) {
						deny(code)
					}
				}
			}
		}
	}
	return h
}

func (h *history) before(ref, actor, kind string, cut int) bool {
	i, found := h.position[Participation{ref, actor, kind, ""}]
	return found && i < cut
}

func (h *history) happened(ref, kind string, cut int) bool {
	i, found := h.first[[2]string{ref, kind}]
	return found && i < cut
}

func (h *history) authoredBefore(ref string, cut int) bool {
	i, found := h.authors[ref]
	return found && i < cut
}

func (h *history) ancestors(ref string, cut int) map[string]bool {
	seen := map[string]bool{}
	for parent := value(h.proposals[ref].Supersedes); parent != "" && h.authoredBefore(parent, cut) &&
		parent != ref && !seen[parent] && keyOf(h.proposals[parent]) == keyOf(h.proposals[ref]); parent = value(h.proposals[parent].Supersedes) {
		seen[parent] = true
	}
	return seen
}

// disqualified reports whether actor took a barring part, before cut, in the
// lineage of any of refs.
func (h *history) disqualified(actor, requirement string, refs []string, cut int) bool {
	for _, ref := range refs {
		require(h.authoredBefore(ref, cut))
		key := keyOf(h.proposals[ref])
		for _, kind := range requirements[requirement] {
			for _, done := range h.acts[actsBy{actor, key, kind}] {
				if done.at >= cut {
					break
				}
				// Everything on one rule key applies unless distinguished from it.
				x := done.ref
				split, found := h.split[pair(x, ref)]
				if x == ref || !found || split >= cut || h.ancestors(ref, cut)[x] || h.ancestors(x, cut)[ref] {
					return true
				}
			}
		}
	}
	return false
}

// governingOf is the decisions of one snapshot that govern any of the artifact's
// occurrences.
func governingOf(scopes map[string]Scope, proposals map[string]Proposal, snap Snapshot,
	artifact Artifact) map[string]string {
	found, occurrences := map[string]string{}, set(artifact.Occurrences)
	for _, binding := range snap.Active {
		ref, sid := binding[0], binding[1]
		scope, p := at(scopes, sid), at(proposals, ref)
		if p.Profile == artifact.Profile && p.Source == artifact.Source &&
			slices.ContainsFunc(scope.Included, func(o string) bool { return occurrences[o] }) {
			found[ref] = sid
		}
	}
	return found
}

type chosenRule struct{ ref, scope string }

// resolvedOf is occurrence -> rule -> decision under one snapshot, indexed once.
func resolvedOf(e proof, snap Snapshot, artifact Artifact) map[string]map[string]chosenRule {
	governed, wanted := governingOf(e.Scopes, e.Proposals, snap, artifact), set(artifact.Occurrences)
	out := map[string]map[string]chosenRule{}
	for _, ref := range keys(governed) {
		sid, rule := governed[ref], e.Proposals[ref].Rule
		for _, o := range e.Scopes[sid].Included {
			if wanted[o] {
				if out[o] == nil {
					out[o] = map[string]chosenRule{}
				}
				out[o][rule] = chosenRule{ref, sid}
			}
		}
	}
	return out
}

func activeOf(snap Snapshot) map[string]string {
	out := map[string]string{}
	for _, binding := range snap.Active {
		out[binding[0]] = binding[1]
	}
	return out
}

// checkTransition refuses a snapshot no single ledger act could have produced
// from before. raw is the generic evidence and name the snapshot's digest.
func checkTransition(raw any, e proof, name string, before, snap Snapshot) {
	d := snap.Disposition
	require(len(d) == 5 && snap.SourceDigest == before.SourceDigest)
	kind, subject := d[0], d[1]
	old, next := activeOf(before), activeOf(snap)
	require(len(next) == len(snap.Active))
	added, removed := []string{}, []string{}
	for ref, sid := range next {
		if was, ok := old[ref]; !ok || was != sid {
			added = append(added, ref)
		}
	}
	for ref, sid := range old {
		if now, ok := next[ref]; !ok || now != sid {
			removed = append(removed, ref)
		}
	}
	held, blockers := before.Blockers, snap.Blockers
	without := slices.DeleteFunc(slices.Clone(held), func(f string) bool { return f == subject })
	switch kind {
	case "adopt":
		plan := at(e.Adoptions, name).Plan
		ref := plan.Proposal
		parent := value(at(e.Proposals, ref).Supersedes)
		_, was := old[ref]
		_, stays := next[parent]
		require(slices.Equal(added, []string{ref}) && !was && len(removed) <= 1 &&
			(len(removed) == 0 || removed[0] == parent) && !stays && slices.Equal(blockers, held))
		successor := maps.Clone(part(raw, "ancestry", name).(map[string]any))
		successor["disposition"] = []any{}
		require(plan.Base == value(snap.Predecessor) && plan.Scope == next[ref] &&
			plan.ProposalDigest == digestOf(part(raw, "proposals", ref)) &&
			digestOf(part(raw, "adoptions", name, "plan", "successor")) == digestOf(successor))
	case "block":
		expected := append(slices.Clone(held), subject)
		slices.Sort(expected)
		require(len(added) == 0 && len(removed) == 0 && !slices.Contains(held, subject) &&
			slices.Equal(blockers, expected))
	case "retained", "resolved_by_successor":
		require(len(added) == 0 && len(removed) == 0 && slices.Contains(held, subject) &&
			slices.Equal(blockers, without))
	default:
		require(kind == "withdrawn" && len(added) == 0 && len(removed) == 1 && slices.Contains(held, subject) &&
			slices.Equal(blockers, held))
	}
}

func checkMateriality(record provenAdoption, planDigest string) {
	affected, tiers := map[string]int{}, record.Materiality.tiers()
	planned, selected := []string{}, []string{}
	for _, t := range record.Plan.Affected {
		affected[t.ID] = t.Tier
		planned = append(planned, t.ID)
	}
	for _, r := range record.Plan.PriorReviews {
		selected = append(selected, r.Artifact)
	}
	require(record.Materiality.Plan == planDigest && len(tiers) == len(affected) && slices.Equal(selected, planned))
	for id, tier := range affected {
		confirmed, ok := tiers[id]
		require(ok && confirmed >= tier)
	}
}

// checkRenderingIndependence is format 2a's check: it recorded what governed
// each review and nothing about adoptions. Its log must still show each recorded
// decision scoped and adopted before the review, and what governs in the release
// snapshot governed every counted one.
func checkRenderingIndependence(raw any, b replayBundle, code string) {
	e := b.Independence
	h := newHistory(e.Log, e.Proposals, code)
	counted := set(b.Manifest.Reviews)
	for _, ref := range b.Manifest.Reviews {
		for {
			review := at(e.Reviews, ref)
			require(digestOf(part(raw, "reviews", ref)) == ref && review.Disposition == approved)
			cut := at(e.Cuts, ref)
			require(cut <= len(h.log))
			governed := at(e.Governed, ref)
			for _, decision := range governed {
				require(h.happened(decision, adopted, cut) &&
					(h.happened(decision, scoped, cut) || h.happened(decision, adjudicated, cut)))
			}
			if counted[ref] {
				current := governingOf(b.Scopes, b.Proposals, b.Snapshot, at(b.Artifacts, review.Artifact))
				for _, decision := range keys(current) {
					require(slices.Contains(governed, decision))
				}
				for _, decision := range keys(current) {
					require(h.before(decision, at(b.Scopes, current[decision]).Reviewer, scoped, cut) ||
						h.happened(decision, adjudicated, cut))
				}
			}
			if h.disqualified(review.Reviewer, "rendering_approval", governed, cut) {
				deny(code)
			}
			if review.Tier >= Full || review.Prior == nil {
				break
			}
			require(at(e.Cuts, *review.Prior) <= cut)
			ref = *review.Prior
		}
	}
}

// checkIndependence refuses unless the evidence is a genuine history and its
// judgments were independent: the recorded participation, each counted review
// and the predecessors it relies on, then every adoption that changed what
// governs a released artifact. raw is the generic evidence its digests are taken
// over, and artifacts are the released ones.
func checkIndependence(raw any, e proof, head string, artifacts map[string]Artifact, counted []string,
	reviewCode, decisionCode string) {
	order := []string{}
	for h := &head; h != nil; h = at(e.Ancestry, *h).Predecessor {
		require(digestOf(part(raw, "ancestry", *h)) == *h)
		order = append(order, *h)
	}
	chain := slices.Clone(order) // head first
	slices.Reverse(order)        // genesis first
	for _, sid := range keys(e.Scopes) {
		require(digestOf(part(raw, "scopes", sid)) == sid)
	}
	for _, h := range chain {
		for _, binding := range e.Ancestry[h].Active {
			ref, sid := binding[0], binding[1]
			scope := at(e.Scopes, sid)
			at(e.Proposals, ref)
			require(scope.Proposal == ref && digestOf(part(raw, "proposals", ref)) == scope.ProposalDigest)
		}
	}
	past := newHistory(e.Log, e.Proposals, decisionCode)

	depth := map[string]int{}
	for n, h := range order {
		depth[h] = n
	}
	root := e.Ancestry[order[0]]
	require(len(root.Active) == 0 && len(root.Blockers) == 0 && len(root.Disposition) == 0)
	adopting, refs := map[string]string{}, []string{} // proposal -> its snapshot, in chain order
	depths, cuts := []int{}, []int{}
	for _, h := range order[1:] {
		snap := e.Ancestry[h]
		adopt := len(snap.Disposition) > 0 && snap.Disposition[0] == "adopt"
		if adopt {
			at(e.Adoptions, h)
		}
		checkTransition(raw, e, h, at(e.Ancestry, value(snap.Predecessor)), snap)
		if !adopt {
			continue
		}
		record := e.Adoptions[h]
		require(digestOf(part(raw, "adoptions", h, "plan")) == snap.Disposition[1] &&
			digestOf(part(raw, "adoptions", h, "materiality")) == snap.Disposition[2])
		checkMateriality(record, snap.Disposition[1])
		ref := record.Plan.Proposal
		_, twice := adopting[ref]
		where, found := past.position[Participation{ref, snap.Disposition[3], adopted, ""}]
		require(!twice && (len(cuts) == 0 || record.Cut > cuts[len(cuts)-1]) && found && where == record.Cut)
		adopting[ref] = h
		refs = append(refs, ref)
		depths, cuts = append(depths, depth[h]), append(cuts, record.Cut)
	}
	entries := 0
	for _, p := range past.log {
		if p.Kind == adopted {
			entries++
		}
	}
	require(entries == len(adopting))

	byArtifact := map[string][]Review{}
	for _, ref := range keys(e.Reviews) {
		byArtifact[e.Reviews[ref].Artifact] = append(byArtifact[e.Reviews[ref].Artifact], e.Reviews[ref])
	}
	for _, ref := range refs {
		h := adopting[ref]
		for _, selected := range e.Adoptions[h].Plan.PriorReviews {
			// A named review cannot descend from this adoption: it would have to
			// contain the digest of the plan that names it.
			if selected.Review == nil { // nothing had been reviewed when this was planned
				for _, r := range byArtifact[selected.Artifact] {
					require(at(depth, r.Snapshot) >= depth[h])
				}
			}
		}
	}

	governing := func(h string, artifact Artifact) map[string]string {
		return governingOf(e.Scopes, e.Proposals, at(e.Ancestry, h), artifact)
	}
	bindingAt := func(h string, artifact Artifact) string {
		governed, digests := resolvedOf(e, e.Ancestry[h], artifact), map[string]string{}
		occurrences := []any{}
		ordered := slices.Clone(artifact.Occurrences)
		slices.Sort(ordered)
		for _, o := range ordered {
			entries := []any{}
			for _, rule := range keys(governed[o]) {
				chosen := governed[o][rule]
				if _, ok := digests[chosen.ref]; !ok {
					digests[chosen.ref] = digestOf(part(raw, "proposals", chosen.ref))
				}
				entries = append(entries, []any{chosen.ref, digests[chosen.ref], chosen.scope})
			}
			occurrences = append(occurrences, []any{o, entries})
		}
		aid, err := Digest(artifact)
		require(err == nil)
		return digestOf(map[string]any{"artifact": aid, "source_digest": e.Ancestry[h].SourceDigest,
			"occurrences": occurrences})
	}
	for _, ref := range counted {
		for {
			review := at(e.Reviews, ref)
			require(digestOf(part(raw, "reviews", ref)) == ref && review.Disposition == approved)
			artifact := at(artifacts, review.Artifact)
			cut, where := at(e.Cuts, ref), at(depth, review.Snapshot)
			later := sort.SearchInts(depths, where+1) // adoptions up to the snapshot, then after it
			require(cut >= 0 && cut <= len(past.log) && (later == 0 || cuts[later-1] < cut) &&
				(later == len(cuts) || cuts[later] >= cut) && review.Binding == bindingAt(review.Snapshot, artifact))
			governed := map[string]bool{}
			for _, h := range order[:where+1] {
				for decision := range governing(h, artifact) {
					governed[decision] = true
				}
			}
			if past.disqualified(review.Reviewer, "rendering_approval", keys(governed), cut) {
				deny(reviewCode)
			}
			if review.Tier >= Full || review.Prior == nil {
				break
			}
			require(at(e.Cuts, *review.Prior) <= cut && at(depth, at(e.Reviews, *review.Prior).Snapshot) <= where)
			ref = *review.Prior
		}
	}

	released := map[[2]string]map[string]bool{}
	for _, artifact := range artifacts {
		key := [2]string{artifact.Profile, artifact.Source}
		if released[key] == nil {
			released[key] = map[string]bool{}
		}
		for _, o := range artifact.Occurrences {
			released[key][o] = true
		}
	}
	releasedBy := func(ref, sid string) bool {
		occurrences := released[[2]string{e.Proposals[ref].Profile, e.Proposals[ref].Source}]
		return slices.ContainsFunc(e.Scopes[sid].Included, func(o string) bool { return occurrences[o] })
	}

	for _, h := range order[1:] {
		snap := e.Ancestry[h]
		if snap.Disposition[0] != "withdrawn" {
			continue
		}
		steward, reviewer, after := snap.Disposition[2], snap.Disposition[3], activeOf(snap)
		for ref, sid := range activeOf(e.Ancestry[value(snap.Predecessor)]) {
			if after[ref] == sid || !releasedBy(ref, sid) {
				continue
			}
			require(steward != reviewer)
			for _, j := range []struct{ actor, kind, requirement string }{
				{steward, blockDisposed, "block_disposition"},
				{reviewer, blockReviewed, "block_review"},
			} {
				where, found := past.position[Participation{ref, j.actor, j.kind, ""}]
				require(found)
				// An entry recorded once stands no later than this act: never stricter than live.
				if past.disqualified(j.actor, j.requirement, []string{ref}, where) {
					deny(decisionCode)
				}
			}
		}
	}

	changed := []string{}
	for _, ref := range refs {
		h := adopting[ref]
		record, snap := e.Adoptions[h], e.Ancestry[h]
		cut, sid := record.Cut, record.Plan.Scope
		for _, j := range []struct{ reviewer, kind string }{
			{at(e.Scopes, sid).Reviewer, scoped},
			{record.Materiality.Reviewer, assessed},
		} {
			require(past.before(ref, j.reviewer, j.kind, cut) || past.before(ref, j.reviewer, adjudicated, cut))
		}
		before, after := activeOf(e.Ancestry[value(snap.Predecessor)]), activeOf(snap)
		moved := func(side, other map[string]string) bool {
			for r, s := range side {
				if other[r] != s && releasedBy(r, s) {
					return true
				}
			}
			return false
		}
		if moved(before, after) || moved(after, before) {
			changed = append(changed, ref)
		}
	}
	slices.Sort(changed)
	for _, ref := range changed {
		h := adopting[ref]
		record, d := e.Adoptions[h], e.Ancestry[h].Disposition
		steward, materiality := d[3], d[2]
		cut, sid := record.Cut, record.Plan.Scope
		if past.disqualified(steward, "adoption", []string{ref}, cut) {
			deny(decisionCode)
		}
		for _, j := range []struct{ record, reviewer string }{
			{sid, at(e.Scopes, sid).Reviewer},
			{materiality, record.Materiality.Reviewer},
		} {
			if chosen, ok := record.Adjudications[j.record]; ok {
				// Appended at that position, or already there from an earlier act.
				require(chosen.Cut >= 0 && chosen.Cut <= cut && past.before(ref, chosen.Who, adjudicated, chosen.Cut+1))
				if past.disqualified(chosen.Who, "adjudication", []string{ref}, chosen.Cut) {
					deny(decisionCode)
				}
			} else if past.disqualified(j.reviewer, "source_confirmation", []string{ref}, cut) {
				deny(decisionCode)
			}
		}
	}
}

// validReviewTiers requires a review below full to claim no less than the one
// change since its predecessor requires. Recorded transitions only: a block
// raised and lifted in between leaves no finding in the bundle, so this is a
// lower bound on what qualification required.
func validReviewTiers(e proof, artifacts map[string]Artifact, counted []string) bool {
	for _, ref := range counted {
		for {
			review := at(e.Reviews, ref)
			if review.Tier >= Full {
				break
			}
			require(review.Prior != nil)
			ref = *review.Prior
			artifact := at(artifacts, review.Artifact)
			since, required := at(e.Reviews, ref).Snapshot, []int{}
			for h := &review.Snapshot; h == nil || *h != since; {
				if h == nil {
					return false
				}
				snap := at(e.Ancestry, *h)
				if snap.Predecessor == nil {
					return false
				}
				old := resolvedOf(e, at(e.Ancestry, *snap.Predecessor), artifact)
				next := resolvedOf(e, snap, artifact)
				same := maps.EqualFunc(old, next, maps.Equal[map[string]chosenRule, map[string]chosenRule])
				if len(snap.Disposition) > 0 && snap.Disposition[0] == "adopt" {
					// What the changed rules themselves demand, whatever was recorded.
					least := 0
					for _, o := range artifact.Occurrences {
						was, now := old[o], next[o]
						if maps.Equal(was, now) {
							continue
						}
						sameRules, sameValues := len(was) == len(now), true
						for rule, chosen := range was {
							other, ok := now[rule]
							sameRules = sameRules && ok
							if ok && e.Proposals[chosen.ref].Value != e.Proposals[other.ref].Value {
								sameValues = false
							}
						}
						switch {
						case !sameRules:
							least = Full
						case !sameValues:
							least = max(least, Targeted)
						default:
							least = max(least, Mechanical)
						}
					}
					if tier, ok := at(e.Adoptions, *h).Materiality.tiers()[artifact.ID]; ok {
						required = append(required, max(tier, least))
					} else if least > 0 {
						return false
					}
				} else if !same {
					required = append(required, Full)
				}
				h = snap.Predecessor
			}
			if len(required) != 1 || review.Tier < required[0] {
				return false
			}
		}
	}
	return true
}
