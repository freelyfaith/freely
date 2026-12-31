package decisions

// The history validator (RFD 0002 §8.1). Compilation and frozen replay accept
// frozen evidence only if a ledger could have written it, and only then ask
// whether each judgment in it was independent. Callers run these inside guard.
// The rules follow the records: each record is compared with every other one that
// the same act wrote or read.
//
// Log entry: with the proposal, what had to be recorded before it, what closed
// it, the entry written with it, and its own independence (newHistory); a block
// entry also with the transition that wrote it, a retention entry with the time
// its decision was in force.
//
// Snapshot: with its predecessor and the act that produced it (checkTransition),
// and the time of that act with every recorded log position (clock).
//
// Plan: with its base, successor, scope, the proposal it supersedes, the
// governance it changed, the artifacts that change reaches and the reviews then
// selected.
//
// Materiality: with its plan, its reviewer's or adjudicator's entry and position.
//
// Block and lift: with the decision its finding was about, the entries it wrote
// where it stood, and whether these people could lift it then
// (checkRecordedBlocks). Format 2 recorded neither finding nor position, so one
// decision must exist that fits (checkBlocks).
//
// Review: with its snapshot's governance and blocks, its position, its
// predecessor, the plans that name it and the transitions it lists.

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

// done is when one actor first did something.
type done struct {
	at    int
	actor string
}

// preceded is what the log must already show about the same proposal.
var preceded = map[string][]string{
	assessed: {scoped}, adjudicated: {scoped}, adopted: {scoped, assessed},
	reported: {adopted}, blockDisposed: {reported}, blockReviewed: {reported},
	retained: {adopted}, retentionReviewed: {adopted},
	reopenAuthorized: {adjudicated}, reopenReviewed: {adjudicated},
}

// paired is one act by two people, writing two entries in this order.
var paired = map[string]string{blockDisposed: blockReviewed, retained: retentionReviewed,
	reopenAuthorized: reopenReviewed}

var pairedWith = map[string]string{blockReviewed: blockDisposed, retentionReviewed: retained,
	reopenReviewed: reopenAuthorized}

// entryRequirement is what the actor of an entry had to satisfy at that point.
var entryRequirement = map[string]string{
	adopted: "adoption", adjudicated: "adjudication", retained: "retention_disposition",
	retentionReviewed: "retention_review", blockDisposed: "block_disposition",
	blockReviewed: "block_review", reopenReviewed: "settlement_reopening",
}

// history is a validated participation log, indexed so that every later question
// is cheap. The log keeps the first of identical entries, so an entry stands
// where its act was first performed and is judged there: never stricter than the
// live gate.
type history struct {
	proposals  map[string]Proposal
	log        []Participation
	position   map[Participation]int
	first      map[[2]string][]done // (ref, kind) -> first position by each of the first two actors
	authors    map[string]int
	acts       map[actsBy][]act
	split      map[[2]string]int // ordered pair of refs -> where they were distinguished
	splits     map[string][]int  // ref -> where it was distinguished from another
	superseded map[string]int    // ref -> where its successor was adopted
}

func pair(a, b string) [2]string { return [2]string{min(a, b), max(a, b)} }

func newHistory(log []Participation, proposals map[string]Proposal, code string) *history {
	h := &history{proposals: proposals, log: log, position: map[Participation]int{}, first: map[[2]string][]done{},
		authors: map[string]int{}, acts: map[actsBy][]act{}, split: map[[2]string]int{},
		splits: map[string][]int{}, superseded: map[string]int{}}
	for _, ref := range keys(proposals) {
		require(proposals[ref].Ref == ref && ref != "")
	}
	for i, p := range log {
		h.index(i, p)
	}
	for i, p := range log {
		h.check(i, p, code)
	}
	return h
}

func (h *history) index(i int, p Participation) {
	_, seen := h.position[p]
	require(!seen && (slices.Contains(sourceParticipation, p.Kind) || slices.Contains(stewardParticipation, p.Kind)))
	if p.Kind == authored {
		require(at(h.proposals, p.Proposal).Author == p.Actor) // once: no entry repeats
		h.authors[p.Proposal] = i
	}
	_, known := h.authors[p.Proposal]
	other := p.Other == ""
	if p.Kind == distinguished {
		_, other = h.authors[p.Other]
	}
	require(known && other)
	first := [2]string{p.Proposal, p.Kind}
	require(p.Kind != adopted || len(h.first[first]) == 0)
	h.position[p] = i
	if by := h.first[first]; len(by) == 0 || (len(by) == 1 && by[0].actor != p.Actor) {
		h.first[first] = append(by, done{i, p.Actor})
	}
	by := actsBy{p.Actor, keyOf(h.proposals[p.Proposal]), p.Kind}
	h.acts[by] = append(h.acts[by], act{i, p.Proposal})
	switch parent := value(h.proposals[p.Proposal].Supersedes); {
	case p.Kind == adopted && parent != "":
		_, twice := h.superseded[parent]
		require(keyOf(at(h.proposals, parent)) == keyOf(h.proposals[p.Proposal]) &&
			h.happened(parent, adopted, i) && !twice)
		h.superseded[parent] = i
	case p.Kind == distinguished:
		key := pair(p.Proposal, p.Other)
		if _, again := h.split[key]; again { // one determination per pair, both directions together
			require(h.log[i-1] == Participation{p.Other, p.Actor, p.Kind, p.Proposal})
			return
		}
		h.split[key] = i
		h.splits[p.Proposal] = append(h.splits[p.Proposal], i)
		h.splits[p.Other] = append(h.splits[p.Other], i)
	}
}

func (h *history) check(i int, p Participation, code string) {
	for _, needed := range preceded[p.Kind] {
		require(h.happened(p.Proposal, needed, i))
	}
	switch p.Kind {
	case scoped, assessed, adjudicated: // closed by adoption
		require(!h.happened(p.Proposal, adopted, i))
	case reported, retained, retentionReviewed: // only while in force
		end, ended := h.superseded[p.Proposal]
		require(!ended || i < end)
	}
	if second, ok := paired[p.Kind]; ok {
		require(h.byAnother(p.Proposal, second, p.Actor, i+2))
	}
	if first, ok := pairedWith[p.Kind]; ok {
		require(h.byAnother(p.Proposal, first, p.Actor, i))
	}
	if p.Kind == distinguished {
		a, b := h.proposals[p.Proposal], h.proposals[p.Other]
		x, y := restated(a.Value), restated(b.Value)
		_, both := h.position[Participation{p.Other, p.Actor, p.Kind, p.Proposal}]
		require(both && keyOf(a) == keyOf(b) && x != y && !h.ancestors(p.Proposal, i)[p.Other])
		for _, kind := range requirements["distinctness"] {
			for _, prior := range h.acts[actsBy{p.Actor, keyOf(a), kind}] {
				if value := restated(h.proposals[prior.ref].Value); prior.at < i && (value == x || value == y) {
					deny(code)
				}
			}
		}
		return
	}
	requirement, judged := entryRequirement[p.Kind]
	if judged && h.disqualified(p.Actor, requirement, []string{p.Proposal}, i, i) {
		deny(code)
	}
	// A finding is not reviewed away by the only person who raised one.
	if p.Kind == blockReviewed && !h.byAnother(p.Proposal, reported, p.Actor, i) {
		deny(code)
	}
}

func (h *history) before(ref, actor, kind string, cut int) bool {
	i, found := h.position[Participation{ref, actor, kind, ""}]
	return found && i < cut
}

// happened reports whether anyone had done this before cut.
func (h *history) happened(ref, kind string, cut int) bool {
	by := h.first[[2]string{ref, kind}]
	return len(by) > 0 && by[0].at < cut
}

// byAnother reports whether anyone but actor had done this before cut.
func (h *history) byAnother(ref, kind, actor string, cut int) bool {
	return slices.ContainsFunc(h.first[[2]string{ref, kind}], func(d done) bool {
		return d.at < cut && d.actor != actor
	})
}

func (h *history) authoredBefore(ref string, cut int) bool {
	i, found := h.authors[ref]
	return found && i < cut
}

func (h *history) distinctions(ref string, cut int) int {
	return sort.SearchInts(h.splits[ref], cut)
}

// whole reports whether cut falls between acts, as far as the log can tell.
func (h *history) whole(cut int) bool {
	if cut <= 0 || cut >= len(h.log) {
		return cut >= 0 && cut <= len(h.log)
	}
	next := h.log[cut]
	return next.Kind != distinguished || h.split[pair(next.Proposal, next.Other)] != cut-1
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
// lineage of any of refs. latest differs from cut when the act's own position is
// only known to lie between them: a distinction made in between may have lifted
// the bar.
func (h *history) disqualified(actor, requirement string, refs []string, cut, latest int) bool {
	for _, ref := range refs {
		for _, x := range h.involved(actor, requirement, ref, cut) {
			// Everything on one rule key applies unless distinguished from it.
			if split, found := h.split[pair(x, ref)]; !found || split >= latest || h.inseparable(x, ref, cut) {
				return true
			}
		}
	}
	return false
}

// involved is the proposals on ref's rule key in which actor took a barring part.
func (h *history) involved(actor, requirement, ref string, cut int) []string {
	out := []string{}
	for _, kind := range requirements[requirement] {
		for _, prior := range h.acts[actsBy{actor, keyOf(h.proposals[ref]), kind}] {
			if prior.at >= cut {
				break
			}
			out = append(out, prior.ref)
		}
	}
	return out
}

// inseparable reports what no distinction can separate: a proposal, its revisions
// and its value restated.
func (h *history) inseparable(x, ref string, cut int) bool {
	return x == ref || restated(h.proposals[x].Value) == restated(h.proposals[ref].Value) || h.ancestors(ref, cut)[x] || h.ancestors(x, cut)[ref]
}

// clock is what recorded log positions say about when each transition took place.
// A mark says that while the snapshot at that depth was current, the log had that
// length. Both only grow. So entries written by the transition to depth d stand at
// or after since[d] and before until[d]; the latter is open when nothing recorded
// follows, and the log may then end before them.
type clock struct{ since, until []int }

const open = -1

type mark struct{ depth, position int }

func newClock(marks []mark, length int) clock {
	c := clock{make([]int, length+1), slices.Repeat([]int{open}, length+1)}
	for _, m := range marks {
		if m.depth+1 <= length {
			c.since[m.depth+1] = max(c.since[m.depth+1], m.position)
		}
		if c.until[m.depth] == open || m.position < c.until[m.depth] {
			c.until[m.depth] = m.position
		}
	}
	for d := 1; d <= length; d++ {
		c.since[d] = max(c.since[d], c.since[d-1])
	}
	for d := length - 1; d >= 0; d-- {
		if c.until[d] == open || (c.until[d+1] != open && c.until[d+1] < c.until[d]) {
			c.until[d] = c.until[d+1]
		}
	}
	for d := range c.since {
		require(c.until[d] == open || c.since[d] <= c.until[d])
	}
	return c
}

// within reports whether position can fall between the transitions to two depths.
func (c clock) within(position, start, end int) bool {
	return c.since[start] <= position && (end == open || c.until[end] == open || position < c.until[end])
}

func overlaps(a, b []string) bool {
	in := set(a)
	return slices.ContainsFunc(b, func(x string) bool { return in[x] })
}

func governs(e proof, ref, sid string, artifact Artifact) bool {
	scope, p := at(e.Scopes, sid), at(e.Proposals, ref)
	return p.Profile == artifact.Profile && p.Source == artifact.Source &&
		overlaps(artifact.Occurrences, scope.Included)
}

func touches(f Finding, artifact Artifact) bool {
	return f.Profile == artifact.Profile && f.Source == artifact.Source &&
		overlaps(artifact.Occurrences, f.Occurrences)
}

type chosenRule struct{ ref, scope string }

// bindingAt recomputes what a review of the artifact was bound to at a snapshot.
func bindingAt(raw any, e proof, snap Snapshot, artifact Artifact) string {
	governed, wanted := map[string]map[string]chosenRule{}, set(artifact.Occurrences)
	for _, active := range snap.Active {
		ref, sid := active[0], active[1]
		if !governs(e, ref, sid, artifact) {
			continue
		}
		for _, o := range e.Scopes[sid].Included {
			if wanted[o] {
				if governed[o] == nil {
					governed[o] = map[string]chosenRule{}
				}
				governed[o][e.Proposals[ref].Rule] = chosenRule{ref, sid}
			}
		}
	}
	occurrences, digests := []any{}, map[string]string{}
	for _, o := range sorted(artifact.Occurrences) {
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
	return digestOf(map[string]any{"artifact": aid, "source_digest": snap.SourceDigest, "occurrences": occurrences})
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
		_, stays := next[parent]
		require(slices.Equal(added, []string{ref}) && len(removed) <= 1 &&
			(len(removed) == 0 || removed[0] == parent) && !stays && slices.Equal(blockers, held))
		require((d[4] != "") == (parent != "")) // superseding answers an accepted inquiry; nothing else names one
		successor := maps.Clone(part(raw, "ancestry", name).(map[string]any))
		successor["disposition"] = []any{}
		require(plan.Base == value(snap.Predecessor) && plan.Scope == next[ref] &&
			plan.ProposalDigest == digestOf(part(raw, "proposals", ref)) &&
			digestOf(part(raw, "adoptions", name, "plan", "successor")) == digestOf(successor))
	case "block":
		expected := append(slices.Clone(held), subject)
		slices.Sort(expected)
		require(len(added) == 0 && len(removed) == 0 && !slices.Contains(held, subject) &&
			slices.Equal(blockers, expected) && d[3] == "" && d[4] == "")
	case "retained", "resolved_by_successor":
		require(len(added) == 0 && len(removed) == 0 && slices.Contains(held, subject) &&
			slices.Equal(blockers, without))
	default:
		require(kind == "withdrawn" && len(added) == 0 && len(removed) == 1 && slices.Contains(held, subject) &&
			slices.Equal(blockers, held))
	}
}

func checkMateriality(record provenAdoption, planDigest string) {
	plan, judgment := record.Plan, record.Materiality
	require(judgment.Plan == planDigest && len(judgment.Tiers) == len(plan.Affected) &&
		len(plan.PriorReviews) == len(plan.Affected))
	for i, least := range plan.Affected {
		confirmed := judgment.Tiers[i]
		require((i == 0 || plan.Affected[i-1].ID < least.ID) && confirmed.ID == least.ID &&
			plan.PriorReviews[i].Artifact == least.ID &&
			Mechanical <= least.Tier && least.Tier <= confirmed.Tier && confirmed.Tier <= Full)
	}
}

// checkScope requires a scope that took effect to decide every occurrence of its
// source exactly once.
func checkScope(s Scope, p Proposal, proposalDigest string, universe []string, sourceDigest string) {
	require(s.Profile == p.Profile && s.Source == p.Source && s.SourceDigest == sourceDigest &&
		s.ProposalDigest == proposalDigest && strictlySorted(s.Included) && strictlySorted(s.Excluded) &&
		len(s.Unresolved) == 0 && slices.Equal(sorted(slices.Concat(s.Included, s.Excluded)), universe))
}

type inForce struct{ ref, value string }

// checkChange applies an adoption to governance (occurrence -> rule -> decision)
// and compares its plan. It returns occurrence -> the least tier its change
// demands.
func checkChange(plan provenPlan, p Proposal, included, parentIncluded []string,
	governance map[string]map[string]inForce) map[string]int {
	covers, covered, least := set(included), set(parentIncluded), map[string]int{}
	touched := sorted(slices.Concat(included, parentIncluded))
	refs := func(rules map[string]inForce) []string {
		out := []string{}
		for _, rule := range keys(rules) {
			out = append(out, rules[rule].ref)
		}
		return out
	}
	delta := []PlanDelta{}
	for _, o := range slices.Compact(touched) {
		old, next := governance[o], map[string]inForce{}
		for rule, chosen := range old {
			if !covered[o] || chosen.ref != value(p.Supersedes) {
				next[rule] = chosen
			}
		}
		if covers[o] {
			_, conflict := next[p.Rule]
			require(!conflict) // two decisions of one rule never overlap in force
			next[p.Rule] = inForce{p.Ref, p.Value}
		}
		delta = append(delta, PlanDelta{o, refs(old), refs(next)})
		least[o] = Mechanical
		for rule, chosen := range old {
			if next[rule].value != chosen.value {
				least[o] = Targeted
			}
		}
		if p.Material || !slices.Equal(keys(old), keys(next)) {
			least[o] = Full
		}
		governance[o] = next
	}
	require(slices.EqualFunc(plan.Delta, delta, func(a, b PlanDelta) bool {
		return a.Occurrence == b.Occurrence && slices.Equal(a.Old, b.Old) && slices.Equal(a.New, b.New)
	}) && (len(plan.Affected) > 0) == (len(delta) > 0))
	return least
}

// naming is one adoption that changed an artifact's governance: whether its plan
// lists the artifact and the review it names.
type naming struct {
	depth  int
	listed bool
	named  *string
}

type standing struct {
	depth int
	ref   string
}

func sameRef(a, b *string) bool { return (a == nil) == (b == nil) && value(a) == value(b) }

// checkNamedReviews requires the review each plan found selected for one artifact
// to be the one then in force. made is the artifact's recorded reviews, oldest
// first, and prior what the oldest replaced.
func checkNamedReviews(plans []naming, made []standing, prior *string) {
	registered, unrecorded := false, map[string]bool{}
	var last *string
	for _, p := range plans {
		earlier := sort.Search(len(made), func(i int) bool { return made[i].depth >= p.depth })
		if !p.listed { // only an artifact not yet registered escapes a plan
			require(!registered && earlier == 0)
			continue
		}
		registered = true
		if earlier > 0 {
			require(p.named != nil && *p.named == made[earlier-1].ref)
		} else if !sameRef(p.named, last) { // a replaced selection never returns, nor does having none
			require(p.named != nil && prior != nil && !unrecorded[*p.named])
			unrecorded[*p.named], last = true, p.named
		}
	}
	require(prior == nil || !unrecorded[*prior] || sameRef(last, prior))
}

// transitions decides which transitions a review had to take into account.
type transitions struct {
	raw      any
	e        proof
	findings map[string]Finding
	lifted   map[string]place
	tiers    map[string]map[string]int
	order    []string
	depth    map[string]int
}

func newTransitions(raw any, e proof, findings map[string]Finding, lifted map[string]place,
	order []string) *transitions {
	t := &transitions{raw, e, findings, lifted, map[string]map[string]int{}, order, map[string]int{}}
	for h, record := range e.Adoptions {
		t.tiers[h] = record.Materiality.tiers()
	}
	for d, h := range order {
		t.depth[h] = d
	}
	return t
}

// place is what the bundle tells of where a finding lay: the scopes it can lie in,
// and whether it covered the whole of its scope.
type place struct {
	scopes []Scope
	whole  bool
}

// reached reports whether a finding touched artifact, where that can be told.
func (p place) reached(artifact Artifact) (touched, known bool) {
	yes, no, holds := false, false, set(artifact.Occurrences)
	for _, s := range p.scopes {
		shared := 0
		for _, o := range s.Included {
			if holds[o] {
				shared++
			}
		}
		switch {
		case s.Profile != artifact.Profile || s.Source != artifact.Source || shared == 0:
			no = true
		case p.whole || shared == len(s.Included):
			yes = true
		default:
			return false, false
		}
	}
	return yes, yes != no
}

// relevant is the entry a review lists for h, nil if it lists none. Format 2 leaves
// out a finding no longer in force: known is false where the scopes it can lie
// in do not settle whether raising or lifting it reached this artifact.
func (t *transitions) relevant(h string, artifact Artifact) (entry []any, known bool) {
	snap := t.e.Ancestry[h]
	moved := false
	switch kind, subject := snap.Disposition[0], snap.Disposition[1]; kind {
	case "adopt":
		if _, ok := t.tiers[h][artifact.ID]; ok {
			return []any{h, subject, snap.Disposition[2]}, true
		}
		return nil, true
	case "withdrawn":
		now := activeOf(snap)
		for _, was := range t.e.Ancestry[value(snap.Predecessor)].Active {
			_, stays := now[was[0]]
			moved = moved || (!stays && governs(t.e, was[0], was[1], artifact))
		}
	default:
		if finding, ok := t.findings[subject]; ok {
			moved = touches(finding, artifact)
		} else if moved, known = t.lifted[subject].reached(artifact); !known {
			return nil, false
		}
	}
	if moved {
		return []any{h, nil, nil}, true
	}
	return nil, true
}

// listed reports whether a review lists exactly what changed since depth start.
// With start open the replaced review is not recorded: the list then has to be
// complete from its own first entry on.
func (t *transitions) listed(ref string, artifact Artifact, start int) bool {
	where, given, last := at(t.depth, t.e.Reviews[ref].Snapshot), map[int][]any{}, 0
	for i, x := range part(t.raw, "reviews", ref, "transitions").([]any) {
		entry := x.([]any)
		d, ok := t.depth[entry[0].(string)]
		if !ok || d <= last || d > where {
			return false
		}
		if i == 0 && start == open {
			start = d - 1
		}
		if d <= start {
			return false
		}
		given[d], last = entry, d
	}
	if start == open {
		return true
	}
	for d := start + 1; d <= where; d++ {
		wanted, known := t.relevant(t.order[d], artifact)
		if _, claimed := given[d]; !known && claimed {
			wanted = []any{t.order[d], nil, nil}
		}
		if !slices.Equal(given[d], wanted) {
			return false
		}
	}
	return true
}

// blockAct is one act about a finding: who raised it, or who lifted it.
type blockAct struct {
	depth                 int
	kind, first, reviewer string
}

type writing struct {
	depth   int
	targets map[string]bool
}

// blockEntries is the log entries a block act writes, unless they stand there already.
func blockEntries(disposition []string, target string) []Participation {
	if disposition[0] == "block" {
		return []Participation{{target, disposition[2], reported, ""}}
	}
	return []Participation{{target, disposition[2], blockDisposed, ""}, {target, disposition[3], blockReviewed, ""}}
}

// blockEnd is the log length after a block act made when it was cut.
func blockEnd(position map[Participation]int, cut int, entries []Participation) int {
	end := cut
	for _, entry := range entries {
		if where, stands := position[entry]; !stands || where >= cut {
			end++
		}
	}
	return end
}

// span is the log length before and after the act that made the snapshot at depth.
type span struct{ depth, start, end int }

// checkRecordedBlocks judges each block act by its finding, whose ID the chain
// names and which commits to the decision it concerned, and by the log as it
// stood. Nothing is inferred. It returns what checkBlocks does, and where each act
// stands.
func checkRecordedBlocks(e proof, order []string, past *history, findings map[string]Finding,
	code string) (map[string]place, []span) {
	lifted, spans, wrote := map[string]place{}, []span{}, map[Participation]bool{}
	for d, h := range order {
		did := e.Ancestry[h].Disposition
		if d == 0 || did[0] == "adopt" {
			continue
		}
		record, cut, before := at(findings, did[1]), at(e.Blocks.Cuts, h), activeOf(e.Ancestry[order[d-1]])
		covers := func(sid string) bool {
			included := set(e.Scopes[sid].Included)
			return !slices.ContainsFunc(record.Occurrences, func(o string) bool { return !included[o] })
		}
		if did[0] == "resolved_by_successor" {
			require(slices.ContainsFunc(keys(before), func(ref string) bool {
				return past.ancestors(ref, cut)[record.Target] && covers(before[ref])
			}))
		} else {
			sid := at(before, record.Target)
			require(covers(sid))
			if did[0] == "withdrawn" {
				_, stays := activeOf(e.Ancestry[h])[record.Target]
				require(!stays && len(record.Occurrences) == len(e.Scopes[sid].Included))
			}
			if _, known := lifted[did[1]]; !known {
				lifted[did[1]] = place{scopes: []Scope{e.Scopes[sid]}}
			}
		}
		// Entries stand where the act was made, unless an earlier act had written the same.
		entries := blockEntries(did, record.Target)
		end := blockEnd(past.position, cut, entries)
		require(end <= len(past.log))
		fresh := slices.DeleteFunc(slices.Clone(entries), func(p Participation) bool { return wrote[p] })
		require(slices.Equal(past.log[cut:end], fresh))
		for _, entry := range entries {
			wrote[entry] = true
		}
		spans = append(spans, span{d, cut, end})
		steward, reviewer := did[2], did[3]
		if did[0] == "block" {
			require(did[2] == record.Reviewer)
		} else if about := []string{record.Target}; reviewer == steward || reviewer == record.Reviewer ||
			past.disqualified(steward, "block_disposition", about, cut, cut) ||
			past.disqualified(reviewer, "block_review", about, cut, cut) {
			deny(code)
		}
	}
	for _, p := range past.log {
		require(wrote[p] || (p.Kind != reported && p.Kind != blockDisposed && p.Kind != blockReviewed))
	}
	return lifted, spans
}

// checkBlocks is that check for format 2. It requires each finding to concern one
// decision that fits everything done about it. A finding no longer in force is not in the bundle, so its
// decision is inferred: one must exist that was in force, whose log has each
// actor's entry in time, and in whose lineage those who lifted the block were
// independent. It returns where each finding can have lain.
func checkBlocks(e proof, order, raised []string, blocks map[string][]blockAct, past *history, c clock,
	findings map[string]Finding, code string) map[string]place {
	wrote, revised := map[[2]string][]writing{}, map[string]map[string]bool{}
	revises := func(ref string) map[string]bool {
		if _, ok := revised[ref]; !ok {
			revised[ref] = past.ancestors(ref, len(past.log))
		}
		return revised[ref]
	}
	type entry struct {
		depth     int
		who, kind string
	}
	concerned, written := map[string]map[string]bool{}, map[string][]entry{}
	for _, id := range raised {
		acts := blocks[id]
		record, bundled := findings[id]
		reporting := acts[0].first
		require(!bundled || record.Reviewer == reporting)
		var possible map[string]bool // nil until the first act
		if bundled {
			possible = map[string]bool{record.Target: true}
		}
		entries := []entry{}
		for _, a := range acts {
			before, fits := activeOf(e.Ancestry[order[a.depth-1]]), map[string]bool{}
			switch a.kind {
			case "block", "retained":
				for ref := range before {
					fits[ref] = true
				}
			case "withdrawn":
				after := activeOf(e.Ancestry[order[a.depth]])
				for ref := range before {
					if _, stays := after[ref]; !stays {
						fits[ref] = true
					}
				}
			default:
				for ref, sid := range before {
					covers := set(e.Scopes[sid].Included)
					if !bundled || !slices.ContainsFunc(record.Occurrences, func(o string) bool { return !covers[o] }) {
						maps.Copy(fits, revises(ref))
					}
				}
			}
			if possible == nil {
				possible = fits
			}
			maps.DeleteFunc(possible, func(ref string, _ bool) bool { return !fits[ref] })
			if bundled && (a.kind == "block" || a.kind == "withdrawn") {
				included := e.Scopes[at(before, record.Target)].Included
				covers := set(included)
				require(!slices.ContainsFunc(record.Occurrences, func(o string) bool { return !covers[o] }) &&
					(a.kind == "block" || len(record.Occurrences) == len(included)))
			}
			if a.kind == "block" {
				require(a.first == reporting)
				entries = append(entries, entry{a.depth, a.first, reported})
			} else {
				entries = append(entries, entry{a.depth, a.first, blockDisposed}, entry{a.depth, a.reviewer, blockReviewed})
			}
		}
		maps.DeleteFunc(possible, func(ref string, _ bool) bool {
			return slices.ContainsFunc(entries, func(x entry) bool {
				return c.until[x.depth] != open && !past.before(ref, x.who, x.kind, c.until[x.depth])
			})
		})
		require(len(possible) > 0)
		maps.DeleteFunc(possible, func(ref string, _ bool) bool {
			return slices.ContainsFunc(acts, func(a blockAct) bool {
				if a.kind == "block" {
					return false
				}
				if a.reviewer == reporting || a.reviewer == a.first {
					return true
				}
				barred := func(who, requirement string) bool {
					since, until := c.since[a.depth], c.until[a.depth]
					if until != open {
						return past.disqualified(who, requirement, []string{ref}, since, until)
					}
					// A distinction made since is not recorded.
					return slices.ContainsFunc(past.involved(who, requirement, ref, since),
						func(x string) bool { return past.inseparable(x, ref, since) })
				}
				return barred(a.first, "block_disposition") || barred(a.reviewer, "block_review")
			})
		})
		concerned[id], written[id] = possible, entries
	}

	// The chain also orders acts the log does not: it keeps only the first of
	// identical entries, and may end before the last. A steward who had raised a
	// finding, or reviewed the lifting of one, had taken part in its decision.
	parts := map[string]map[string]int{} // actor -> finding -> depth of the first such part
	for _, id := range raised {
		for _, a := range blocks[id] {
			who := a.reviewer
			if a.kind == "block" {
				who = a.first
			}
			if parts[who] == nil {
				parts[who] = map[string]int{}
			}
			if _, already := parts[who][id]; !already {
				parts[who][id] = a.depth
			}
		}
	}
	// No distinction the log shows could have separated the two by then.
	joined := func(x, ref string, depth int) bool {
		if keyOf(past.proposals[x]) != keyOf(past.proposals[ref]) {
			return false
		}
		until := c.until[depth]
		where, split := past.split[pair(x, ref)]
		return past.inseparable(x, ref, c.since[depth]) || (until != open && (!split || where >= until))
	}
	tookPart := func(steward, id, ref string, depth int) bool {
		for other, when := range parts[steward] {
			if when >= depth {
				continue
			}
			apart := func(x string) bool { return !joined(x, ref, depth) }
			if other == id || !slices.ContainsFunc(keys(concerned[other]), apart) {
				return true
			}
		}
		return false
	}
	lifted := map[string]place{}
	for _, id := range raised {
		acts, possible := blocks[id], maps.Clone(concerned[id])
		maps.DeleteFunc(possible, func(ref string, _ bool) bool {
			return slices.ContainsFunc(acts, func(a blockAct) bool {
				return a.kind != "block" && tookPart(a.first, id, ref, a.depth)
			})
		})
		if len(possible) == 0 {
			deny(code)
		}
		for _, x := range written[id] {
			by := [2]string{x.who, x.kind}
			wrote[by] = append(wrote[by], writing{x.depth, possible})
		}
		before := activeOf(e.Ancestry[order[acts[0].depth-1]])
		lay := place{whole: slices.ContainsFunc(acts, func(a blockAct) bool { return a.kind == "withdrawn" })}
		for ref := range possible {
			lay.scopes = append(lay.scopes, e.Scopes[before[ref]])
		}
		lifted[id] = lay
	}
	for i, p := range past.log {
		if p.Kind == reported || p.Kind == blockDisposed || p.Kind == blockReviewed {
			require(slices.ContainsFunc(wrote[[2]string{p.Actor, p.Kind}], func(w writing) bool {
				return w.targets[p.Proposal] && c.within(i, w.depth, w.depth)
			}))
		}
	}
	return lifted
}

// checkRenderingIndependence is format 2a's check: it recorded what governed
// each review and nothing about adoptions. Its log must still show each recorded
// decision adopted before the review, and what governs in the release snapshot,
// where it was adopted before a review of the artifact, governed that review. A
// later review had seen all its predecessor had.
func checkRenderingIndependence(raw any, b replayBundle, code string) {
	e := b.Independence
	h := newHistory(e.Log, e.Proposals, code)
	counted, active := set(b.Manifest.Reviews), activeOf(b.Snapshot)
	release := proof{Scopes: b.Scopes, Proposals: b.Proposals}
	for _, ref := range b.Manifest.Reviews {
		for {
			review := at(e.Reviews, ref)
			require(digestOf(part(raw, "reviews", ref)) == ref && review.Disposition == approved)
			cut := at(e.Cuts, ref)
			require(h.whole(cut))
			governed, artifact := set(at(e.Governed, ref)), at(b.Artifacts, review.Artifact)
			current := map[string]string{}
			for decision, sid := range active {
				if governs(release, decision, sid, artifact) {
					current[decision] = sid
				}
			}
			for decision := range governed {
				require(h.happened(decision, adopted, cut) && h.proposals[decision].Profile == artifact.Profile &&
					h.proposals[decision].Source == artifact.Source)
			}
			for decision, sid := range current {
				if governed[decision] {
					require(h.before(decision, b.Scopes[sid].Reviewer, scoped, cut))
				} else {
					require(!counted[ref] && !h.happened(decision, adopted, cut))
				}
			}
			if h.disqualified(review.Reviewer, "rendering_approval", keys(governed), cut, cut) {
				deny(code)
			}
			if review.Tier >= Full || review.Prior == nil {
				break
			}
			require(at(e.Cuts, *review.Prior) <= cut)
			for _, decision := range at(e.Governed, *review.Prior) {
				require(governed[decision])
			}
			ref = *review.Prior
		}
	}
}

// snapshotOrder is the history to head, genesis first. Each link answers to its
// digest, so it cannot loop.
func snapshotOrder(raw any, e proof, head string) []string {
	order := []string{}
	for h := &head; h != nil; h = at(e.Ancestry, *h).Predecessor {
		require(digestOf(part(raw, "ancestry", *h)) == *h)
		order = append(order, *h)
	}
	slices.Reverse(order)
	return order
}

// checkIndependence refuses unless the evidence is a genuine history and its
// judgments were independent. raw is the generic evidence its digests are taken
// over, artifacts are the released ones, omitted the IDs a partial release
// discloses and findings those still in force. It returns what validReviewTiers needs.
func checkIndependence(raw any, e proof, head string, artifacts map[string]Artifact, omitted, counted []string,
	universes map[string][]string, findings map[string]Finding, reviewCode, decisionCode string) *transitions {
	if e.Blocks != nil { // from format 3: every block act's finding and log position
		findings = maps.Clone(findings)
		for id, f := range e.Blocks.Findings {
			require(digestOf(part(raw, "blocks", "findings", id)) == id)
			findings[id] = f
		}
	}
	order := snapshotOrder(raw, e, head)
	depth := map[string]int{}
	for d, h := range order {
		depth[h] = d
	}
	root := e.Ancestry[order[0]]
	require(len(root.Active) == 0 && len(root.Blockers) == 0 && len(root.Disposition) == 0)
	digests := map[string]string{}
	for ref := range e.Proposals {
		digests[ref] = digestOf(part(raw, "proposals", ref))
	}
	for _, sid := range keys(e.Scopes) {
		scope := e.Scopes[sid]
		p := at(e.Proposals, scope.Proposal)
		require(digestOf(part(raw, "scopes", sid)) == sid)
		checkScope(scope, p, digests[scope.Proposal], at(universes, p.Source), root.SourceDigest)
	}
	for _, h := range order {
		for _, binding := range e.Ancestry[h].Active {
			require(at(e.Scopes, binding[1]).Proposal == binding[0])
		}
	}
	for _, f := range findings {
		target := at(e.Proposals, f.Target)
		require(f.ProposalDigest == digests[f.Target] && strictlySorted(f.Occurrences) && len(f.Occurrences) > 0 &&
			f.Profile == target.Profile && f.Source == target.Source)
	}
	past := newHistory(e.Log, e.Proposals, decisionCode)

	// The chain, act by act.
	type spot struct{ profile, source, occurrence string }
	released := map[[2]string]bool{}
	owners := map[spot][]string{} // released artifacts holding an occurrence
	for _, a := range keys(artifacts) {
		artifact := artifacts[a]
		released[[2]string{artifact.Profile, artifact.Source}] = true
		for o := range set(artifact.Occurrences) {
			where := spot{artifact.Profile, artifact.Source, o}
			owners[where] = append(owners[where], a)
		}
	}
	adoptedAt, ended, refs, marks := map[string]int{}, map[string]int{}, []string{}, []mark{}
	governance, inquiries := map[[2]string]map[string]map[string]inForce{}, map[string]bool{}
	blocks, raised := map[string][]blockAct{}, []string{}
	plans := map[string][]naming{}
	for i, h := range order[1:] {
		d, snap, before := i+1, e.Ancestry[h], e.Ancestry[order[i]]
		adopting := len(snap.Disposition) > 0 && snap.Disposition[0] == "adopt"
		if adopting {
			at(e.Adoptions, h)
		}
		checkTransition(raw, e, h, before, snap)
		old, did := activeOf(before), snap.Disposition
		if !adopting {
			if blocks[did[1]] == nil {
				raised = append(raised, did[1])
			}
			blocks[did[1]] = append(blocks[did[1]], blockAct{d, did[0], did[2], did[3]})
			if did[0] == "withdrawn" {
				after := activeOf(snap)
				for ref, sid := range old {
					if _, stays := after[ref]; stays {
						continue
					}
					ended[ref] = d
					p := e.Proposals[ref]
					for _, o := range e.Scopes[sid].Included {
						delete(governance[[2]string{p.Profile, p.Source}][o], p.Rule)
					}
				}
			}
			continue
		}
		record := e.Adoptions[h]
		plan, cut, ref := record.Plan, record.Cut, record.Plan.Proposal
		require(digestOf(part(raw, "adoptions", h, "plan")) == did[1] &&
			digestOf(part(raw, "adoptions", h, "materiality")) == did[2])
		checkMateriality(record, did[1])
		where, found := past.position[Participation{ref, did[3], adopted, ""}]
		require(found && where == cut)
		adoptedAt[ref], refs = d, append(refs, ref)
		marks = append(marks, mark{d - 1, cut}, mark{d, cut + 1})
		p, parentIncluded := e.Proposals[ref], []string{}
		if parent := value(p.Supersedes); parent != "" {
			require(!inquiries[did[4]])
			inquiries[did[4]] = true
			if sid, stood := old[parent]; stood { // otherwise it was withdrawn before
				parentIncluded = e.Scopes[sid].Included
				ended[parent] = d
			}
		}
		slot := [2]string{p.Profile, p.Source}
		if governance[slot] == nil {
			governance[slot] = map[string]map[string]inForce{}
		}
		least := checkChange(plan, p, e.Scopes[plan.Scope].Included, parentIncluded, governance[slot])
		require(strictlySorted(plan.Distinctness) && len(plan.Distinctness) == past.distinctions(ref, cut))
		reached := map[string]int{}
		for o, tier := range least {
			for _, a := range owners[spot{p.Profile, p.Source, o}] {
				reached[a] = max(reached[a], tier)
			}
		}
		listed := map[string]*string{}
		for _, affected := range plan.Affected { // on the released profile and source: released or disclosed
			_, declared := artifacts[affected.ID]
			require(!released[slot] || declared || slices.Contains(omitted, affected.ID))
		}
		for i, affected := range plan.Affected {
			if _, released := artifacts[affected.ID]; released {
				require(reached[affected.ID] > 0 && affected.Tier >= reached[affected.ID])
				listed[affected.ID] = plan.PriorReviews[i].Review
			}
		}
		for a := range reached {
			named, ok := listed[a]
			plans[a] = append(plans[a], naming{d, ok, named})
		}
	}
	entries := 0
	for _, p := range past.log {
		if p.Kind == adopted {
			entries++
		}
	}
	require(entries == len(adoptedAt))

	// The counted reviews and the predecessors they rely on.
	lines := map[string][]string{}
	for _, ref := range counted {
		artifact := at(e.Reviews, ref).Artifact
		require(lines[artifact] == nil)
		for {
			review := at(e.Reviews, ref)
			require(digestOf(part(raw, "reviews", ref)) == ref && review.Disposition == approved)
			lines[artifact] = append(lines[artifact], ref)
			cut, where := at(e.Cuts, ref), at(depth, review.Snapshot)
			marks = append(marks, mark{where, cut})
			// A predecessor of another artifact is none: validReviewChain refuses it.
			if review.Tier >= Full || review.Prior == nil || at(e.Reviews, *review.Prior).Artifact != artifact {
				break
			}
			ref = *review.Prior
		}
	}

	// Who confirmed what each adoption counted.
	for _, ref := range refs {
		d := adoptedAt[ref]
		record := e.Adoptions[order[d]]
		sid, materiality := record.Plan.Scope, e.Ancestry[order[d]].Disposition[2]
		for _, j := range []struct{ record, reviewer, kind string }{
			{sid, e.Scopes[sid].Reviewer, scoped},
			{materiality, record.Materiality.Reviewer, assessed},
		} {
			chosen, selected := record.Adjudications[j.record]
			if !selected {
				require(past.before(ref, j.reviewer, j.kind, record.Cut))
				if past.disqualified(j.reviewer, "source_confirmation", []string{ref}, record.Cut, record.Cut) {
					deny(decisionCode)
				}
				continue
			}
			// Nobody adjudicates twice in a lineage, so the act is where its entry
			// stands, and newHistory has judged it there.
			where, found := past.position[Participation{ref, chosen.Who, adjudicated, ""}]
			require(found && where == chosen.Cut)
			if j.kind == assessed { // its plan was made on this adoption's own predecessor
				marks = append(marks, mark{d - 1, chosen.Cut})
			}
			// What was selected was already recorded, or the adjudicator wrote it over others.
			if j.kind == assessed && j.reviewer == chosen.Who {
				require(past.happened(ref, assessed, chosen.Cut))
			} else {
				require(past.before(ref, j.reviewer, j.kind, chosen.Cut))
			}
		}
	}
	spans, lifted := []span{}, map[string]place{}
	if e.Blocks != nil {
		lifted, spans = checkRecordedBlocks(e, order, past, findings, decisionCode)
		for _, s := range spans {
			marks = append(marks, mark{s.depth - 1, s.start}, mark{s.depth, s.end})
		}
	}
	for _, ref := range refs {
		d := adoptedAt[ref]
		spans = append(spans, span{d, e.Adoptions[order[d]].Cut, e.Adoptions[order[d]].Cut + 1})
	}
	for _, m := range marks {
		require(past.whole(m.position))
	}
	c := newClock(marks, len(order))
	for _, s := range spans { // what an act wrote divides before from after
		require(c.since[s.depth] == s.start && c.until[s.depth] == s.end)
	}
	if e.Blocks == nil {
		lifted = checkBlocks(e, order, raised, blocks, past, c, findings, decisionCode)
	}
	for i, p := range past.log {
		if p.Kind == retained || p.Kind == retentionReviewed {
			end, over := ended[p.Proposal]
			if !over {
				end = open
			}
			require(c.within(i, adoptedAt[p.Proposal], end))
		}
	}

	listing := newTransitions(raw, e, findings, lifted, order)
	for _, first := range counted {
		a := e.Reviews[first].Artifact
		artifact, line := at(artifacts, a), lines[a]
		governed := []standing{}
		for _, ref := range refs {
			if d := adoptedAt[ref]; governs(e, ref, e.Adoptions[order[d]].Plan.Scope, artifact) {
				governed = append(governed, standing{d, ref})
			}
		}
		made := []standing{}
		for _, ref := range line {
			review := e.Reviews[ref]
			where, snap := depth[review.Snapshot], e.Ancestry[review.Snapshot]
			require(review.Binding == bindingAt(raw, e, snap, artifact))
			earlier := []string{}
			for _, g := range governed {
				if g.depth <= where {
					earlier = append(earlier, g.ref)
				}
			}
			if cut := e.Cuts[ref]; past.disqualified(review.Reviewer, "rendering_approval", earlier, cut, cut) {
				deny(reviewCode)
			}
			made = append(made, standing{where, ref})
		}
		slices.Reverse(made)
		oldest := e.Reviews[made[0].ref]
		checkNamedReviews(plans[a], made, oldest.Prior)
		if oldest.Tier != Full {
			continue
		}
		require(listing.listed(made[0].ref, artifact, open) && (oldest.Prior != nil || len(oldest.Transitions) == 0))
		if len(oldest.Transitions) == 0 {
			continue
		}
		// Exactly the plans made since the replaced review name it.
		since, by := []int{}, []int{}
		for _, t := range oldest.Transitions {
			if d := depth[t.Head]; e.Ancestry[t.Head].Disposition[0] == "adopt" {
				since = append(since, d)
			}
		}
		for _, p := range plans[a] {
			if p.listed && p.named != nil && *p.named == *oldest.Prior && p.depth <= made[0].depth {
				by = append(by, p.depth)
			}
		}
		require(slices.Equal(since, by))
	}
	return listing
}

// validReviewTiers requires a review below full to answer exactly one change,
// listed, at no lower a tier than it required. Whether a finding raised and lifted
// in between reached the artifact cannot always be told, so this is a lower bound
// on what qualification required.
func validReviewTiers(listing *transitions, artifacts map[string]Artifact, counted []string) bool {
	e := listing.e
	for _, ref := range counted {
		for review := at(e.Reviews, ref); review.Tier < Full; review = at(e.Reviews, ref) {
			require(review.Prior != nil)
			artifact, prior := at(artifacts, review.Artifact), at(e.Reviews, *review.Prior)
			if len(review.Transitions) != 1 || !listing.listed(ref, artifact, at(listing.depth, prior.Snapshot)) {
				return false
			}
			tier, adoption := listing.tiers[review.Transitions[0].Head][artifact.ID]
			if !adoption || review.Tier < tier {
				return false
			}
			ref = *review.Prior
		}
	}
	return true
}
