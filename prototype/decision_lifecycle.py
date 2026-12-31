"""Engineering-only reference model for RFD 0002. No actual Scripture or authority."""
from __future__ import annotations

from dataclasses import asdict, dataclass, is_dataclass, replace
from hashlib import sha256
from bisect import bisect_left
import json


class Refusal(ValueError):
    """Deterministic gate refusal; never silently fall back."""


MECHANICAL, TARGETED, FULL = 1, 2, 3


def encoded(value) -> bytes:
    if is_dataclass(value):
        value = asdict(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value) -> str:
    return sha256(encoded(value)).hexdigest()


@dataclass(frozen=True)
class Grant:
    actor: str
    role: str
    profiles: tuple[str, ...]
    sources: tuple[str, ...]
    human: bool = True


@dataclass(frozen=True)
class Proposal:
    ref: str
    profile: str
    source: str
    rule: str
    value: str
    rationale: str
    supersedes: str | None = None
    material: bool = False  # fixture flag can only escalate the minimum
    author: str = "agent"
    relation: str | None = None
    relation_target: str | None = None


@dataclass(frozen=True)
class Scope:
    proposal: str
    profile: str
    source: str
    included: tuple[str, ...]
    excluded: tuple[str, ...]
    unresolved: tuple[str, ...]
    reviewer: str
    proposal_digest: str
    source_digest: str
    replaces: str | None = None


@dataclass(frozen=True)
class Snapshot:
    active: tuple[tuple[str, str], ...]  # (proposal ref, exact scope digest)
    source_digest: str
    blockers: tuple[str, ...] = ()
    predecessor: str | None = None
    disposition: tuple[str, ...] = ()


@dataclass(frozen=True)
class Artifact:
    id: str
    profile: str
    source: str
    occurrences: tuple[str, ...]


@dataclass(frozen=True)
class Impact:
    base: str
    index: str
    proposal: str
    scope: str
    successor: Snapshot
    proposal_digest: str
    scope_authority: str
    inherited_materiality: tuple[str, ...]
    prior_reviews: tuple[tuple[str, str | None], ...]
    # occurrence, old refs, new refs; all are scoped by proposal profile/source
    delta: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...]
    # artifact id, minimum tier; deduplicated
    affected: tuple[tuple[str, int], ...]
    # recorded distinctness determinations naming this proposal
    distinctness: tuple[str, ...] = ()


@dataclass(frozen=True)
class Materiality:
    plan: str
    reviewer: str
    tiers: tuple[tuple[str, int], ...]
    replaces: str | None = None


@dataclass(frozen=True)
class Review:
    artifact: str
    content: str
    binding: str
    reviewer: str
    tier: int
    prior: str | None = None
    snapshot: str = ""
    disposition: str = "approved"
    reason: str = ""
    transitions: tuple[tuple[str, str | None, str | None], ...] = ()


@dataclass(frozen=True)
class Finding:
    target: str
    proposal_digest: str
    profile: str
    source: str
    occurrences: tuple[str, ...]
    reviewer: str
    reason: str


@dataclass(frozen=True)
class PartialScope:
    snapshot: str
    profile: str
    source: str
    declared: tuple[str, ...]
    omitted: tuple[str, ...]
    omitted_occurrences: tuple[str, ...]
    steward: str
    reason: str
    index: str


@dataclass(frozen=True)
class Question:
    id: str
    target: str
    actor: str
    reason: str
    state: str = "open"


@dataclass(frozen=True)
class Manifest:
    snapshot: str
    profile: str
    source: str
    declared: tuple[str, ...]
    reviews: tuple[str, ...]
    partial_reason: str | None
    artifacts: tuple[str, ...]
    custodian: str
    partial_scope: str | None = None
    independence: str = ""  # digest of the frozen participation evidence
    format: int = 3  # release format (RFD 0002 §8.1)
    profiles: tuple[tuple[str, str], ...] = ()  # every profile with its revision digest


@dataclass(frozen=True)
class Distinctness:
    ref: str
    prior: str
    reviewer: str
    reason: str


@dataclass(frozen=True)
class Settlement:
    """The outcome of one adjudicated scope conflict (RFD 0002 §3.3)."""
    proposal: str
    competing: tuple[str, ...]
    selected: str
    adjudicator: str
    reviewers: tuple[str, ...]
    reason: str
    contested: tuple[tuple[str, str], ...]  # (occurrence, chosen classification)
    sequence: int


@dataclass(frozen=True)
class Reopening:
    settlement: str
    steward: str
    reviewer: str
    reason: str


# --- lineage and independence (RFD 0002 §3.3) --------------------------------
# Pure functions of retained records, shared by the ledger and frozen replay.
# `proposals` maps ref -> Proposal payload as a dict. A participation entry is
# (proposal ref, actor, kind, other ref); `other` is used by distinctness only.

SOURCE_PARTICIPATION = frozenset({
    "authored", "scoped", "assessed", "adjudicated", "distinguished", "reopen_reviewed",
    "reported", "block_reviewed", "retention_reviewed"})
STEWARD_PARTICIPATION = frozenset({"adopted", "retained", "block_disposed", "reopen_authorized"})
PARTICIPATION_KINDS = SOURCE_PARTICIPATION | STEWARD_PARTICIPATION

# requirement -> participation kinds, or named parties of the act, that disqualify.
# Holding a role makes an actor eligible to contribute; this table decides whether
# the contribution may satisfy a requirement for independent verification.
INDEPENDENCE = {
    "adoption": SOURCE_PARTICIPATION,
    "source_confirmation": frozenset({"authored"}),
    "adjudication": SOURCE_PARTICIPATION,
    "rendering_approval": SOURCE_PARTICIPATION | STEWARD_PARTICIPATION,
    "retention_review": frozenset({"authored", "adopted", "disposing_steward"}),
    "retention_disposition": SOURCE_PARTICIPATION,
    "block_review": frozenset({"authored", "reporter", "disposing_steward"}),
    "block_disposition": SOURCE_PARTICIPATION,
    "distinctness": (SOURCE_PARTICIPATION | STEWARD_PARTICIPATION) - {"distinguished"},
    "settlement_reopening": frozenset({"authored", "rejected_position", "authorizing_steward"}),
}


def independence(actor, requirement, subjects, participation, parties=()):
    """Reasons `actor` cannot independently satisfy `requirement` for `subjects`.

    `parties` names other participants in the same act as (reason, actor) pairs.
    """
    reasons = {kind for ref, who, kind, _ in participation if who == actor and ref in subjects}
    reasons.update(reason for reason, who in parties if who == actor)
    return tuple(sorted(reasons & INDEPENDENCE[requirement]))


def _key(p):
    return (p["profile"], p["source"], p["rule"])


def _ancestors(proposals, ref):
    seen, parent = [], proposals[ref]["supersedes"]
    while (parent and parent in proposals and parent != ref and parent not in seen
           and _key(proposals[parent]) == _key(proposals[ref])):
        seen.append(parent)
        parent = proposals[parent]["supersedes"]
    return seen


def _lineage(proposals, participation, ref):
    """Other proposals whose findings and participation apply to `ref`.

    Applicability is the default. Only a recorded distinctness determination
    separates two proposals, and never a revision from what it supersedes.
    """
    distinct = {frozenset((a, b)) for a, _, kind, b in participation if kind == "distinguished"}
    mine = _ancestors(proposals, ref)
    return {other for other, p in proposals.items()
            if other != ref and _key(p) == _key(proposals[ref])
            and (frozenset((ref, other)) not in distinct or other in mine
                 or ref in _ancestors(proposals, other))} | set(mine)


def _family(proposals, participation, ref):
    return _lineage(proposals, participation, ref) | {ref}


def _restated(value):
    """A value as compared for material difference: spacing is ignored, case is not."""
    return " ".join(value.split())


def _equivalents(proposals, ref):
    """`ref` and every proposal restating the same value on the same rule key."""
    p = proposals[ref]
    return {other for other, q in proposals.items()
            if _key(q) == _key(p) and _restated(q["value"]) == _restated(p["value"])}


def _rendering_reasons(proposals, participation, governed, actor):
    subjects = set()
    for ref in governed:
        subjects |= _family(proposals, participation, ref)
    return independence(actor, "rendering_approval", subjects, participation)


def _classification(scope, occurrence):
    return next(kind for kind in ("included", "excluded", "unresolved")
                if occurrence in getattr(scope, kind))


def _require(condition):
    if not condition:
        raise Refusal("invalid_historical_independence")


# --- history validator (RFD 0002 §8.1) -----------------------------------------
# Compile and replay accept frozen evidence only if a ledger could have written
# it, and only then ask whether each judgment in it was independent. The rules
# follow the records: each record is compared with every other one that the same
# act wrote or read.
#
# Log entry     with the proposal, what had to be recorded before it, what closed
#               it, the entry written with it, and its own independence (_History);
#               a block entry also with the transition that wrote it, a retention
#               entry with the time its decision was in force.
# Snapshot      with its predecessor and the act that produced it
#               (_check_transition), and the time of that act with every recorded
#               log position (_Clock).
# Plan          with its base, successor, scope, the proposal it supersedes, the
#               governance it changed, the artifacts that change reaches and the
#               reviews then selected.
# Materiality   with its plan, its reviewer's or adjudicator's entry and position.
# Block, lift   with one decision that was in force, has every actor's entry in
#               time and could be lifted by these people (_check_blocks).
# Review        with its snapshot's governance and blocks, its position, its
#               predecessor, the plans that name it and the transitions it lists.

# kind -> what the log must already show about the same proposal
_PRECEDED = {
    "authored": (), "distinguished": (), "scoped": (), "assessed": ("scoped",), "adjudicated": ("scoped",),
    "adopted": ("scoped", "assessed"), "reported": ("adopted",), "block_disposed": ("reported",),
    "block_reviewed": ("reported",), "retained": ("adopted",), "retention_reviewed": ("adopted",),
    "reopen_authorized": ("adjudicated",), "reopen_reviewed": ("adjudicated",)}
_BEFORE_ADOPTION = frozenset({"scoped", "assessed", "adjudicated"})
_WHILE_IN_FORCE = frozenset({"reported", "retained", "retention_reviewed"})
# One act, two people, two entries in this order.
_PAIRED = {"block_disposed": "block_reviewed", "retained": "retention_reviewed",
           "reopen_authorized": "reopen_reviewed"}
_PAIRED_WITH = {second: first for first, second in _PAIRED.items()}
# kind -> the requirement its actor had to satisfy at that point
_ENTRY_REQUIREMENT = {
    "adopted": "adoption", "adjudicated": "adjudication", "retained": "retention_disposition",
    "retention_reviewed": "retention_review", "block_disposed": "block_disposition",
    "block_reviewed": "block_review", "reopen_reviewed": "settlement_reopening"}


class _History:
    """A validated participation log, indexed so that every later question is cheap.

    The log keeps the first of identical entries, so an entry stands where its
    act was first performed and is judged there: never stricter than the live gate.
    """

    def __init__(self, entries, proposals, refusal_code):
        self.proposals = proposals
        self.log = [tuple(entry) for entry in entries]
        self.position = {}  # entry -> where it is
        self.first = {}     # (ref, kind) -> its first position by each of the first two actors
        self.authored = {}
        self.acts = {}      # (actor, rule key, kind) -> [(position, ref)]
        self.split = {}     # pair of refs -> where they were distinguished
        self.splits = {}    # ref -> [where it was distinguished from another]
        self.superseded = {}  # ref -> where its successor was adopted
        for ref in sorted(proposals):
            _require(proposals[ref]["ref"] == ref and ref != "")
        for at, entry in enumerate(self.log):
            self._index(at, entry)
        for at, entry in enumerate(self.log):
            self._check(at, entry, refusal_code)

    def _index(self, at, entry):
        ref, actor, kind, other = entry
        _require(entry not in self.position and kind in PARTICIPATION_KINDS)
        if kind == "authored":
            _require(self.proposals[ref]["author"] == actor)  # once: no entry repeats
            self.authored[ref] = at
        _require(ref in self.authored
                 and (other in self.authored if kind == "distinguished" else other == ""))
        _require(kind != "adopted" or (ref, kind) not in self.first)
        self.position[entry] = at
        seen = self.first.setdefault((ref, kind), [])
        if len(seen) < 2 and all(who != actor for _, who in seen):
            seen.append((at, actor))
        self.acts.setdefault((actor, _key(self.proposals[ref]), kind), []).append((at, ref))
        if kind == "adopted" and self.proposals[ref]["supersedes"]:
            parent = self.proposals[ref]["supersedes"]
            _require(_key(self.proposals[parent]) == _key(self.proposals[ref])
                     and self.happened(parent, "adopted", at) and parent not in self.superseded)
            self.superseded[parent] = at
        if kind == "distinguished":
            pair = frozenset((ref, other))
            if pair in self.split:  # one determination per pair, both directions together
                _require(self.log[at - 1] == (other, actor, kind, ref))
            else:
                self.split[pair] = at
                self.splits.setdefault(ref, []).append(at)
                self.splits.setdefault(other, []).append(at)

    def _check(self, at, entry, refusal_code):
        ref, actor, kind, other = entry
        _require(all(self.happened(ref, needed, at) for needed in _PRECEDED[kind]))
        if kind in _BEFORE_ADOPTION:
            _require(not self.happened(ref, "adopted", at))
        if kind in _WHILE_IN_FORCE:
            _require(at < self.superseded.get(ref, len(self.log)))
        if kind in _PAIRED:
            _require(self.happened(ref, _PAIRED[kind], at + 2, actor))
        if kind in _PAIRED_WITH:
            _require(self.happened(ref, _PAIRED_WITH[kind], at, actor))
        if kind == "distinguished":
            p, q = self.proposals[ref], self.proposals[other]
            values = {_restated(p["value"]), _restated(q["value"])}
            _require((other, actor, kind, ref) in self.position and _key(p) == _key(q)
                     and len(values) == 2 and other not in self.ancestors(ref, at))
            barred = any(
                _restated(self.proposals[x]["value"]) in values
                for reason in INDEPENDENCE["distinctness"]
                for when, x in self.acts.get((actor, _key(p), reason), ()) if when < at)
        else:
            barred = kind in _ENTRY_REQUIREMENT and self.disqualified(
                actor, _ENTRY_REQUIREMENT[kind], (ref,), at)
        # A finding is not reviewed away by the only person who raised one.
        if barred or (kind == "block_reviewed" and not self.happened(ref, "reported", at, actor)):
            raise Refusal(refusal_code)

    def before(self, ref, actor, kind, cut):
        return self.position.get((ref, actor, kind, ""), cut) < cut

    def happened(self, ref, kind, cut, other_than=None):
        """Whether anyone, or anyone but `other_than`, had done this before `cut`."""
        return any(at < cut and who != other_than for at, who in self.first.get((ref, kind), ()))

    def distinctions(self, ref, cut):
        return sum(at < cut for at in self.splits.get(ref, ()))

    def whole(self, cut):
        """Whether `cut` falls between acts, as far as the log can tell."""
        return cut <= len(self.log) and not (
            0 < cut < len(self.log) and self.log[cut][2] == "distinguished"
            and self.split[frozenset((self.log[cut][0], self.log[cut][3]))] == cut - 1)

    def ancestors(self, ref, cut):
        seen, parent = set(), self.proposals[ref]["supersedes"]
        while (parent and self.authored.get(parent, cut) < cut and parent != ref and parent not in seen
               and _key(self.proposals[parent]) == _key(self.proposals[ref])):
            seen.add(parent)
            parent = self.proposals[parent]["supersedes"]
        return seen

    def disqualified(self, actor, requirement, refs, cut, latest=None):
        """Whether `actor` took a barring part, before `cut`, in the lineage of any of `refs`.

        `latest` is given when the act's own position is only known to lie between
        `cut` and `latest`: a distinction made in between may have lifted the bar.
        """
        latest = cut if latest is None else latest
        for ref in refs:
            key = _key(self.proposals[ref])
            for kind in INDEPENDENCE[requirement]:
                for at, x in self.acts.get((actor, key, kind), ()):
                    if at >= cut:
                        break
                    # Everything on one rule key applies unless distinguished from it.
                    if self.split.get(frozenset((x, ref)), latest) >= latest or self.inseparable(x, ref, cut):
                        return True
        return False

    def inseparable(self, x, ref, cut):
        """What no distinction can separate: a proposal, its revisions and its value restated."""
        return (x == ref or _restated(self.proposals[x]["value"]) == _restated(self.proposals[ref]["value"])
                or x in self.ancestors(ref, cut) or ref in self.ancestors(x, cut))


class _Clock:
    """What recorded log positions say about when each transition took place.

    A mark (depth, position) means: while the snapshot at that depth was current,
    the log had that length. Both only grow. So entries written by the transition
    to depth d stand at or after `since(d)` and before `until(d)`; the latter is
    None when nothing recorded follows, and the log may then end before them.
    """

    def __init__(self, marks, length):
        self._since, self._until = [0] * (length + 1), [None] * (length + 1)
        for depth, position in marks:
            if depth + 1 <= length:
                self._since[depth + 1] = max(self._since[depth + 1], position)
            if self._until[depth] is None or position < self._until[depth]:
                self._until[depth] = position
        for d in range(1, length + 1):
            self._since[d] = max(self._since[d], self._since[d - 1])
        for d in range(length - 1, -1, -1):
            if self._until[d] is None or (self._until[d + 1] is not None and self._until[d + 1] < self._until[d]):
                self._until[d] = self._until[d + 1]
        _require(all(until is None or since <= until for since, until in zip(self._since, self._until)))

    def since(self, depth):
        return self._since[depth]

    def until(self, depth):
        return self._until[depth]

    def in_time(self, position, depth):
        """An entry the transition to `depth` wrote, or found already written."""
        until = self._until[depth]
        return until is None or (position is not None and position < until)

    def within(self, position, start, end):
        """`position` can fall between the transitions to depths `start` and `end`."""
        until = None if end is None else self._until[end]
        return self._since[start] <= position and (until is None or position < until)


def _chain(ancestry, head):
    """The history from `head`. Each link answers to its digest, so it cannot loop."""
    chain = {}
    while head is not None:
        _require(digest(ancestry[head]) == head)
        chain[head] = ancestry[head]
        head = chain[head]["predecessor"]
    return chain


def _governs(evidence, ref, sid, artifact):
    p = evidence["proposals"][ref]
    return ((p["profile"], p["source"]) == (artifact["profile"], artifact["source"])
            and not set(artifact["occurrences"]).isdisjoint(evidence["scopes"][sid]["included"]))


def _governing(evidence, snap, artifact):
    """The decisions of one snapshot that govern any of the artifact's occurrences."""
    return {ref: sid for ref, sid in snap["active"] if _governs(evidence, ref, sid, artifact)}


def _binding_at(evidence, snap, artifact):
    wanted, governed, digests = set(artifact["occurrences"]), {}, {}
    for ref, sid in _governing(evidence, snap, artifact).items():
        rule = evidence["proposals"][ref]["rule"]
        for o in wanted.intersection(evidence["scopes"][sid]["included"]):
            governed.setdefault(o, {})[rule] = (ref, sid)
    occurrences = []
    for o in sorted(artifact["occurrences"]):
        refs = []
        for _, (ref, sid) in sorted(governed.get(o, {}).items()):
            if ref not in digests:
                digests[ref] = digest(evidence["proposals"][ref])
            refs.append((ref, digests[ref], sid))
        occurrences.append([o, refs])
    return digest({"artifact": digest(artifact), "source_digest": snap["source_digest"],
                   "occurrences": occurrences})


def _touches(finding, artifact):
    return ((finding["profile"], finding["source"]) == (artifact["profile"], artifact["source"])
            and not set(finding["occurrences"]).isdisjoint(artifact["occurrences"]))


def _check_transition(before, snap, record, proposals):
    """Refuse a snapshot no single ledger act could have produced from `before`."""
    disposition = snap["disposition"]
    _require(len(disposition) == 5 and snap["source_digest"] == before["source_digest"])
    kind, subject = disposition[0], disposition[1]
    old, new = dict(before["active"]), dict(snap["active"])
    _require(len(new) == len(snap["active"]))
    added = {ref for ref, sid in new.items() if old.get(ref) != sid}
    removed = {ref for ref, sid in old.items() if new.get(ref) != sid}
    blockers, held = list(snap["blockers"]), list(before["blockers"])
    if kind == "adopt":
        plan = record["plan"]
        ref = plan["proposal"]
        parent = proposals[ref]["supersedes"]
        _require(added == {ref} and removed <= {parent} and parent not in new
                 and blockers == held)
        # Superseding answers an accepted inquiry; nothing else names one.
        _require(bool(disposition[4]) == bool(parent))
        _require(plan["base"] == snap["predecessor"] and plan["scope"] == new[ref]
                 and plan["proposal_digest"] == digest(proposals[ref])
                 and digest(plan["successor"]) == digest({**snap, "disposition": []}))
    elif kind == "block":
        _require(not added and not removed and subject not in held and blockers == sorted([*held, subject])
                 and list(disposition[3:]) == ["", ""])
    elif kind in ("retained", "resolved_by_successor"):
        _require(not added and not removed and subject in held
                 and blockers == [f for f in held if f != subject])
    else:
        _require(kind == "withdrawn" and not added and len(removed) == 1
                 and subject in held and blockers == held)


def _check_materiality(record, plan_digest):
    plan, judgment = record["plan"], record["materiality"]
    planned, confirmed = [a for a, _ in plan["affected"]], [a for a, _ in judgment["tiers"]]
    _require(judgment["plan"] == plan_digest and _strictly_sorted(planned) and confirmed == planned
             and [a for a, _ in plan["prior_reviews"]] == planned
             and all(MECHANICAL <= least <= tier <= FULL
                     for (_, least), (_, tier) in zip(plan["affected"], judgment["tiers"])))


def _check_scope(scope, proposal, universe, source_digest):
    """A scope that took effect decides every occurrence of its source exactly once."""
    _require(all(scope[k] == proposal[k] for k in ("profile", "source"))
             and scope["source_digest"] == source_digest and scope["proposal_digest"] == digest(proposal)
             and _strictly_sorted(scope["included"]) and _strictly_sorted(scope["excluded"])
             and not scope["unresolved"]
             and sorted([*scope["included"], *scope["excluded"]]) == list(universe))


def _check_change(plan, proposal, included, parent_included, governance):
    """Apply an adoption to `governance` (occurrence -> rule -> ref) and compare its plan.

    Returns occurrence -> the least tier its change demands.
    """
    ref, rule, parent = proposal["ref"], proposal["rule"], proposal["supersedes"]
    covers, covered = set(included), set(parent_included)
    delta, least = [], {}
    for o in sorted(covers | covered):
        old = governance.get(o, {})
        new = {r: x for r, x in old.items() if o not in covered or x[0] != parent}
        if o in covers:
            _require(rule not in new)  # two decisions of one rule never overlap in force
            new[rule] = (ref, proposal["value"])
        delta.append([o, [old[r][0] for r in sorted(old)], [new[r][0] for r in sorted(new)]])
        if proposal["material"] or old.keys() != new.keys():
            least[o] = FULL
        else:
            least[o] = TARGETED if any(old[r][1] != new[r][1] for r in old) else MECHANICAL
        governance[o] = new
    _require(plan["delta"] == delta and bool(plan["affected"]) == bool(delta))
    return least


def _check_named_reviews(plans, made, prior):
    """The review each plan found selected for one artifact is the one then in force.

    `plans` holds (depth, whether the plan lists the artifact, the review it names)
    for each adoption that changed the artifact's governance; `made` the artifact's
    recorded reviews, oldest first, as (depth, id); `prior` what the oldest replaced.
    """
    depths = [depth for depth, _ in made]
    registered, last, unrecorded = False, None, set()
    for depth, listed, named in plans:
        standing = bisect_left(depths, depth)
        if not listed:  # only an artifact not yet registered escapes a plan
            _require(not registered and not standing)
            continue
        registered = True
        if standing:
            _require(named == made[standing - 1][1])
        elif named != last:  # a replaced selection never returns, nor does having none
            _require(named is not None and prior is not None and named not in unrecorded)
            unrecorded.add(named)
            last = named
    _require(prior not in unrecorded or last == prior)


class _Transitions:
    """Which transitions a review had to take into account (RFD 0002 §7)."""

    def __init__(self, evidence, findings, lifted):
        self.evidence, self.findings, self.lifted = evidence, findings, lifted
        self.tiers = {h: dict(a["materiality"]["tiers"]) for h, a in evidence["adoptions"].items()}

    def relevant(self, h, artifact):
        """The entry a review lists for `h`, None if it lists none, or "unknown".

        Format 2 leaves out a finding no longer in force. Whether raising or lifting
        it reached this artifact is known only where the scopes it can lie in settle it.
        """
        snap = self.evidence["ancestry"][h]
        kind, subject, materiality = snap["disposition"][:3]
        if kind == "adopt":
            return [h, subject, materiality] if artifact["id"] in self.tiers[h] else None
        if kind == "withdrawn":
            now = dict(snap["active"])
            moved = any(ref not in now and _governs(self.evidence, ref, sid, artifact)
                        for ref, sid in self.evidence["ancestry"][snap["predecessor"]]["active"])
        elif subject in self.findings:
            moved = _touches(self.findings[subject], artifact)
        else:
            moved = self._reached(subject, artifact)
            if moved is None:
                return "unknown"
        return [h, None, None] if moved else None

    def _reached(self, finding, artifact):
        targets, whole = self.lifted[finding]
        answers = set()
        for scope in targets:
            shared = set(scope["included"]) & set(artifact["occurrences"])
            if (scope["profile"], scope["source"]) != (artifact["profile"], artifact["source"]) or not shared:
                answers.add(False)
            elif whole or len(shared) == len(scope["included"]):
                answers.add(True)
            else:
                return None
        return answers.pop() if len(answers) == 1 else None

    def listed(self, review, artifact, order, depth, start=None):
        """Whether a review lists exactly what changed since depth `start`.

        Without `start` the replaced review is not recorded: the list then has to
        be complete from its own first entry on.
        """
        at, given = depth[review["snapshot"]], {}
        for entry in review["transitions"]:
            where = depth.get(entry[0])
            if where is None or not 0 < where <= at or (given and where <= max(given)):
                return False
            given[where] = list(entry)
        if start is None:
            if not given:
                return True
            start = min(given) - 1
        elif given and min(given) <= start:
            return False
        for d in range(start + 1, at + 1):
            wanted = self.relevant(order[d], artifact)
            if wanted == "unknown":
                wanted = [order[d], None, None] if d in given else None
            if given.get(d) != wanted:
                return False
        return True


def _block_entries(disposition, target):
    """The log entries a block act writes, unless they stand there already."""
    act, _, first, second, _ = disposition
    return ([(target, first, "reported", "")] if act == "block" else
            [(target, first, "block_disposed", ""), (target, second, "block_reviewed", "")])


def _block_end(position, cut, entries):
    """The log length after a block act made when it was `cut`; an entry already there is not repeated."""
    return cut + sum(position.get(entry, cut) >= cut for entry in entries)


def _check_recorded_blocks(evidence, blocks, chain, order, history, findings, refusal_code):
    """Judge each block act by its finding and by the log as it stood (format 3).

    The finding's ID, which the chain names, commits to the decision it concerned,
    so nothing is inferred. Returns what _check_blocks does, and (depth, start, end)
    for each act: the log had length `start` before it and `end` after.
    """
    scopes, cuts = evidence["scopes"], evidence["blocks"]["cuts"]
    spans, wrote = [], set()
    for depth, finding, act, first, second in sorted(
            (depth, finding, *act) for finding, acts in blocks.items() for depth, *act in acts):
        record, cut = findings[finding], cuts[order[depth]]
        target, concerned = record["target"], set(record["occurrences"])
        before = dict(chain[order[depth - 1]]["active"])
        if act == "resolved_by_successor":
            _require(any(target in history.ancestors(ref, cut) and concerned <= set(scopes[sid]["included"])
                         for ref, sid in before.items()))
        else:
            covered = set(scopes[before[target]]["included"])
            _require(concerned <= covered)
            if act == "withdrawn":
                _require(concerned == covered and target not in dict(chain[order[depth]]["active"]))
        # Entries stand where the act was made, unless an earlier act had written the same.
        entries = _block_entries(chain[order[depth]]["disposition"], target)
        end = _block_end(history.position, cut, entries)
        _require(end <= len(history.log) and history.log[cut:end] == [entry for entry in entries if entry not in wrote])
        wrote.update(entries)
        spans.append((depth, cut, end))
        if act == "block":
            _require(first == record["reviewer"])
        elif (second in (first, record["reviewer"])
                or history.disqualified(first, "block_disposition", (target,), cut)
                or history.disqualified(second, "block_review", (target,), cut)):
            raise Refusal(refusal_code)
    _require(all(entry in wrote for entry in history.log
                 if entry[2] in ("reported", "block_disposed", "block_reviewed")))
    lifted = {}
    for finding, acts in blocks.items():
        before = dict(chain[order[acts[0][0] - 1]]["active"])
        lifted[finding] = [scopes[before[findings[finding]["target"]]]], False  # the finding itself says what it covered
    return lifted, spans


def _check_blocks(blocks, chain, order, history, clock, findings, scopes, refusal_code):
    """Each finding concerns one decision that fits everything done about it (format 2).

    `blocks` maps a finding to its acts in order: (depth, act, first actor, second).
    A finding no longer in force is not in the bundle, so its decision is inferred:
    one must exist that was in force, whose log has each actor's entry in time, and
    in whose lineage those who lifted the block were independent. Returns, for each
    finding, the scopes it can lie in and whether it covered the whole of its scope.
    """
    wrote, revised, concerned, written = {}, {}, {}, {}

    def revises(ref):
        if ref not in revised:
            revised[ref] = history.ancestors(ref, len(history.log))
        return revised[ref]

    for finding, acts in blocks.items():
        record = findings.get(finding)
        possible = None if record is None else {record["target"]}
        for depth, act, _, _ in acts:
            before = dict(chain[order[depth - 1]]["active"])
            if act in ("block", "retained"):
                fits = set(before)
            elif act == "withdrawn":
                fits = set(before) - set(dict(chain[order[depth]]["active"]))
            else:
                fits = {t for r in before for t in revises(r)
                        if record is None or set(record["occurrences"]) <= set(scopes[before[r]]["included"])}
            possible = fits if possible is None else possible & fits
            if record is not None and act in ("block", "withdrawn"):
                covered = set(scopes[before[record["target"]]]["included"])
                _require(set(record["occurrences"]) <= covered
                         and (act == "block" or set(record["occurrences"]) == covered))
        reporter = acts[0][2]
        _require(all(who == reporter for _, act, who, _ in acts if act == "block")
                 and (record is None or record["reviewer"] == reporter))
        entries = [(depth, who, kind) for depth, act, first, second in acts
                   for who, kind in (((first, "reported"),) if act == "block" else
                                     ((first, "block_disposed"), (second, "block_reviewed")))]
        possible = {t for t in possible if all(
            clock.in_time(history.position.get((t, who, kind, "")), depth) for depth, who, kind in entries)}
        _require(possible)

        def independent(t):
            for depth, act, steward, reviewer in acts:
                if act == "block":
                    continue
                if reviewer in (reporter, steward):
                    return False
                since, until = clock.since(depth), clock.until(depth)
                for who, requirement in ((steward, "block_disposition"), (reviewer, "block_review")):
                    if until is None:  # a distinction made since is not recorded
                        if any(at < since and history.inseparable(x, t, since)
                               for kind in INDEPENDENCE[requirement]
                               for at, x in history.acts.get((who, _key(history.proposals[t]), kind), ())):
                            return False
                    elif history.disqualified(who, requirement, (t,), since, until):
                        return False
            return True

        concerned[finding] = {t for t in possible if independent(t)}
        written[finding] = entries

    # The chain also orders acts the log does not: it keeps only the first of
    # identical entries, and may end before the last. A steward who had raised a
    # finding, or reviewed the lifting of one, had taken part in its decision.
    parts = {}  # actor -> {finding: depth of the first such part}
    for finding, acts in blocks.items():
        for depth, act, first, second in acts:
            parts.setdefault(first if act == "block" else second, {}).setdefault(finding, depth)

    def joined(x, t, depth):
        """No distinction the log shows could have separated the two by then."""
        if _key(history.proposals[x]) != _key(history.proposals[t]):
            return False
        since, until = clock.since(depth), clock.until(depth)
        return (history.inseparable(x, t, since)
                or (until is not None and history.split.get(frozenset((x, t)), until) >= until))

    def took_part(steward, finding, t, depth):
        return any(when < depth and (other == finding or all(joined(x, t, depth) for x in concerned[other]))
                   for other, when in parts.get(steward, {}).items())

    lifted = {}
    for finding, acts in blocks.items():
        possible = {t for t in concerned[finding] if not any(
            act != "block" and took_part(steward, finding, t, depth) for depth, act, steward, _ in acts)}
        if not possible:
            raise Refusal(refusal_code)
        for depth, who, kind in written[finding]:
            wrote.setdefault((who, kind), []).append((depth, possible))
        before = dict(chain[order[acts[0][0] - 1]]["active"])
        lifted[finding] = ([scopes[before[t]] for t in possible], any(act == "withdrawn" for _, act, _, _ in acts))
    for at, (ref, actor, kind, _) in enumerate(history.log):
        if kind in ("reported", "block_disposed", "block_reviewed"):
            _require(any(ref in targets and clock.within(at, depth, depth)
                         for depth, targets in wrote.get((actor, kind), ())))
    return lifted


def _check_independence(evidence, head, artifacts, omitted, review_ids, universes, findings,
                        review_code, decision_code):
    """Refuse unless the evidence is a genuine history and its judgments were independent.

    `artifacts` are the released ones, `omitted` the IDs a partial release discloses
    and `findings` those still in force. Returns what _valid_review_tiers needs.
    """
    recorded = "blocks" in evidence  # from format 3: every block act's finding and log position
    if recorded:
        for fid, finding in evidence["blocks"]["findings"].items():
            _require(digest(finding) == fid)
        findings = {**evidence["blocks"]["findings"], **findings}
    proposals, scopes, adoptions = evidence["proposals"], evidence["scopes"], evidence["adoptions"]
    chain = _chain(evidence["ancestry"], head)
    order = list(reversed(chain))  # genesis first
    depth = {h: n for n, h in enumerate(order)}
    root = chain[order[0]]
    _require(not root["active"] and not root["blockers"] and not root["disposition"])
    for sid in sorted(scopes):
        scope = scopes[sid]
        proposal = proposals[scope["proposal"]]
        _require(digest(scope) == sid)
        _check_scope(scope, proposal, universes[proposal["source"]], root["source_digest"])
    for snap in chain.values():
        _require(all(scopes[sid]["proposal"] == ref for ref, sid in snap["active"]))
    for finding in findings.values():
        target = proposals[finding["target"]]
        _require(finding["proposal_digest"] == digest(target) and _strictly_sorted(finding["occurrences"])
                 and all(finding[k] == target[k] for k in ("profile", "source")) and bool(finding["occurrences"]))
    history = _History(evidence["log"], proposals, decision_code)

    # The chain, act by act.
    owners = {}  # (profile, source, occurrence) -> released artifacts
    for a, artifact in artifacts.items():
        for o in artifact["occurrences"]:
            owners.setdefault((artifact["profile"], artifact["source"], o), set()).add(a)
    released = {(a["profile"], a["source"]) for a in artifacts.values()}
    adopted_at, ended, marks = {}, {}, []  # proposal -> depth; (depth, log length)
    governance, inquiries, blocks = {}, set(), {}
    plans = {a: [] for a in artifacts}
    for d, h in enumerate(order[1:], 1):
        snap, before = chain[h], chain[order[d - 1]]
        kind = snap["disposition"][0] if snap["disposition"] else None
        record = adoptions[h] if kind == "adopt" else None
        _check_transition(before, snap, record, proposals)
        old = dict(before["active"])
        _, subject, first, second, last = snap["disposition"]
        if kind != "adopt":
            blocks.setdefault(subject, []).append((d, kind, first, second))
            if kind == "withdrawn":
                ref, = set(old) - set(dict(snap["active"]))
                ended[ref] = d
                p = proposals[ref]
                for o in scopes[old[ref]]["included"]:
                    del governance[p["profile"], p["source"]][o][p["rule"]]
            continue
        plan, cut = record["plan"], record["cut"]
        ref = plan["proposal"]
        proposal, parent = proposals[ref], proposals[ref]["supersedes"]
        _require(digest(plan) == subject and digest(record["materiality"]) == first)
        _check_materiality(record, subject)
        _require(history.position.get((ref, second, "adopted", "")) == cut)
        adopted_at[ref] = d
        marks += [(d - 1, cut), (d, cut + 1)]
        if parent:
            _require(last not in inquiries)
            inquiries.add(last)
            ended.setdefault(parent, d)  # unless withdrawn before
        where = governance.setdefault((proposal["profile"], proposal["source"]), {})
        least = _check_change(plan, proposal, scopes[plan["scope"]]["included"],
                              scopes[old[parent]]["included"] if parent in old else (), where)
        _require(_strictly_sorted(plan["distinctness"])
                 and len(plan["distinctness"]) == history.distinctions(ref, cut))
        reached = {}
        for o, tier in least.items():
            for a in owners.get((proposal["profile"], proposal["source"], o), ()):
                reached[a] = max(reached.get(a, 0), tier)
        tiers, named = dict(plan["affected"]), dict(plan["prior_reviews"])
        # An artifact on the released profile and source is released or disclosed.
        _require((proposal["profile"], proposal["source"]) not in released
                 or all(a in artifacts or a in omitted for a in tiers))
        _require(all(a in reached for a in tiers if a in artifacts)
                 and all(tiers.get(a, FULL) >= tier for a, tier in reached.items()))
        for a in reached:
            plans[a].append((d, a in tiers, named.get(a)))
    _require(sum(kind == "adopted" for _, _, kind, _ in history.log) == len(adopted_at))

    # The counted reviews and the predecessors they rely on.
    reviews, cuts, counted = evidence["reviews"], evidence["cuts"], {}
    for ref in review_ids:
        line = counted.setdefault(reviews[ref]["artifact"], [])
        _require(not line)
        while ref is not None:
            review = reviews[ref]
            _require(digest(review) == ref and review["disposition"] == "approved")
            line.append(ref)
            marks.append((depth[review["snapshot"]], cuts[ref]))
            prior = review["prior"] if review["tier"] < FULL else None
            if prior is not None and reviews[prior]["artifact"] != review["artifact"]:
                break  # no predecessor at all: _valid_review_chain refuses it
            ref = prior

    # Who confirmed what each adoption counted.
    for ref, d in adopted_at.items():
        record, disposition = adoptions[order[d]], chain[order[d]]["disposition"]
        cut, sid, materiality = record["cut"], record["plan"]["scope"], record["materiality"]
        for record_id, reviewer, kind in ((sid, scopes[sid]["reviewer"], "scoped"),
                                          (disposition[2], materiality["reviewer"], "assessed")):
            if record_id not in record["adjudications"]:
                _require(history.before(ref, reviewer, kind, cut))
                if history.disqualified(reviewer, "source_confirmation", (ref,), cut):
                    raise Refusal(decision_code)
                continue
            # Nobody adjudicates twice in a lineage, so the act is where its entry stands,
            # and _History has judged it there.
            adjudicator, when = record["adjudications"][record_id]
            _require(history.position.get((ref, adjudicator, "adjudicated", "")) == when)
            if kind == "assessed":  # its plan was made on this adoption's own predecessor
                marks.append((d - 1, when))
            # What was selected was already recorded, or the adjudicator wrote it over others.
            _require(history.happened(ref, kind, when) if kind == "assessed" and reviewer == adjudicator
                     else history.before(ref, reviewer, kind, when))
    spans = [(d, adoptions[order[d]]["cut"], adoptions[order[d]]["cut"] + 1) for d in adopted_at.values()]
    if recorded:
        lifted, acts = _check_recorded_blocks(evidence, blocks, chain, order, history, findings, decision_code)
        for d, start, end in acts:
            marks += [(d - 1, start), (d, end)]
        spans += acts
    _require(all(history.whole(position) for _, position in marks))
    clock = _Clock(marks, len(order))
    for d, start, end in spans:  # what an act wrote divides before from after
        _require((clock.since(d), clock.until(d)) == (start, end))

    if not recorded:
        lifted = _check_blocks(blocks, chain, order, history, clock, findings, scopes, decision_code)
    for at, (ref, _, kind, _) in enumerate(history.log):
        if kind in ("retained", "retention_reviewed"):
            _require(clock.within(at, adopted_at[ref], ended.get(ref)))

    transitions = _Transitions(evidence, findings, lifted)
    for a, line in counted.items():
        artifact = artifacts[a]
        governed = [(d, ref) for ref, d in adopted_at.items()
                    if _governs(evidence, ref, adoptions[order[d]]["plan"]["scope"], artifact)]
        for ref in line:
            review = reviews[ref]
            at, snap = depth[review["snapshot"]], chain[review["snapshot"]]
            _require(review["binding"] == _binding_at(evidence, snap, artifact))
            past = sorted(r for d, r in governed if d <= at)
            if history.disqualified(review["reviewer"], "rendering_approval", past, cuts[ref]):
                raise Refusal(review_code)
        oldest = reviews[line[-1]]
        _check_named_reviews(plans[a], [(depth[reviews[r]["snapshot"]], r) for r in reversed(line)],
                             oldest["prior"])
        if oldest["tier"] == FULL:
            _require(transitions.listed(oldest, artifact, order, depth)
                     and (oldest["prior"] is not None or not oldest["transitions"]))
            # Exactly the plans made since the replaced review name it.
            since = {depth[h] for h, plan, _ in oldest["transitions"] if plan is not None}
            _require(not oldest["transitions"] or since == {
                d for d, listed, named in plans[a]
                if listed and named == oldest["prior"] and d <= depth[oldest["snapshot"]]})
    return transitions


def _valid_review_tiers(evidence, head, artifacts, counted, transitions):
    """A review below full answers exactly one change, listed, at no lower a tier than it required.

    Whether a finding raised and lifted in between reached the artifact cannot
    always be told, so this is a lower bound on what qualification required.
    """
    order = list(reversed(_chain(evidence["ancestry"], head)))
    depth = {h: n for n, h in enumerate(order)}
    for ref in counted:
        while (review := evidence["reviews"][ref])["tier"] < FULL:
            ref = review["prior"]
            artifact, listed = artifacts[review["artifact"]], review["transitions"]
            if (len(listed) != 1 or listed[0][1] is None
                    or not transitions.listed(review, artifact, order, depth,
                                              depth[evidence["reviews"][ref]["snapshot"]])
                    or review["tier"] < transitions.tiers[listed[0][0]][artifact["id"]]):
                return False
    return True


# participation kind -> the role its actor held; every other kind is a source reviewer's
_ROLE = {"authored": "contributor", **dict.fromkeys(STEWARD_PARTICIPATION, "steward")}


def _check_authority(evidence, artifacts, partial, lifted, code):
    """Refuse unless each judgment names a grant, frozen with it, that covered it.

    `lifted` gives the scope each finding lay in. The grants are the ledger's own
    record of whom it let act: evidence for a synthetic exercise, not proof that
    anyone was appointed.
    """
    proposals, authority = evidence["proposals"], evidence["authority"]
    grants, acts, used = authority["grants"], authority["acts"], set()
    for gid, g in grants.items():
        _check(digest(g) == gid and _strictly_sorted(g["profiles"]) and _strictly_sorted(g["sources"]), code)
    _check(len({(g["actor"], g["human"]) for g in grants.values()}) == len({g["actor"] for g in grants.values()}),
           code)

    def covers(gid, actor, role, record):
        used.add(gid)
        g = grants.get(gid)
        return (g is not None and (g["actor"], g["role"]) == (actor, role)
                and record["profile"] in g["profiles"] and record["source"] in g["sources"]
                and (g["human"] or role == "contributor"))

    _check(len(authority["log"]) == len(evidence["log"])
           and all(covers(gid, actor, _ROLE.get(kind, "source_reviewer"), proposals[ref])
                   for gid, (ref, actor, kind, _) in zip(authority["log"], evidence["log"])), code)
    # Acts whose own record is counted; the log keeps only the first of identical entries.
    counted, blocks = {}, {}  # record -> who acted, as what, on what; finding -> [(snapshot, who acted, as what)]
    for sid, scope in evidence["scopes"].items():
        counted[sid] = scope["reviewer"], "source_reviewer", scope
    for record in evidence["adoptions"].values():
        judgment = record["materiality"]
        counted[digest(judgment)] = judgment["reviewer"], "source_reviewer", proposals[record["plan"]["proposal"]]
    for rid, review in evidence["reviews"].items():
        counted[rid] = review["reviewer"], "rendering_reviewer", artifacts[review["artifact"]]
    if partial is not None:
        counted[digest(partial)] = partial["steward"], "steward", partial
    for h, snap in evidence["ancestry"].items():
        if snap["disposition"] and snap["disposition"][0] != "adopt":
            kind, finding, first, second, _ = snap["disposition"]
            blocks.setdefault(finding, []).append((h, [(first, "source_reviewer")] if kind == "block" else
                                                   [(first, "steward"), (second, "source_reviewer")]))
    _check(set(acts) <= {*counted, *(h for made in blocks.values() for h, _ in made)},
           "unreferenced_frozen_dependency")
    _check(all(len(acts.get(ref, ())) == 1 and covers(acts[ref][0], *act) for ref, act in counted.items()), code)
    for finding, made in blocks.items():
        _check(all(len(acts.get(h, ())) == len(who) for h, who in made), code)
        scope, = lifted[finding][0]
        _check(all(covers(gid, *actor, scope) for h, who in made for gid, actor in zip(acts[h], who)), code)
    _exact(grants, used)


class Ledger:
    """In-memory fixture ledger; objects are frozen. No persistent transaction/auth layer."""

    def __init__(self, universes, grants, artifacts):
        self.universes = {s: tuple(sorted(ids)) for s, ids in universes.items()}
        if any(not ids or len(set(ids)) != len(ids) for ids in self.universes.values()):
            raise Refusal("invalid_source_universe")
        self.grants = tuple(grants)
        if any(len({g.human for g in self.grants if g.actor == actor}) != 1
               for actor in {g.actor for g in self.grants}):
            raise Refusal("inconsistent_actor_identity")
        self.profiles = {profile for g in self.grants for profile in g.profiles}
        self.profile_sources = {(p, s) for g in self.grants for p in g.profiles for s in g.sources}
        self.source_digest = digest(self.universes)
        self.artifacts = {}
        self._proposals = {}
        self._states = {}
        self._scopes = {}
        self._scope_heads = {}
        self._scope_authority = {}
        self._materiality_heads = {}
        self._adjudicated = {}  # record -> (adjudicator, participation recorded before)
        self._adoptions = {}  # adopting snapshot -> participation and selections then
        self._participation = []  # append-only, never deduplicated away by later records
        self._distinctness = {}
        self._settlements = {}
        self._reopenings = {}
        self._block_cuts = {}  # snapshot -> participation recorded before the block act that made it
        self._entry_grants = {}  # participation entry -> the grant it was made under
        self._act_grants = {}  # record or snapshot -> the grants of those who made it, as held then
        self._review_cuts = {}  # participation recorded when each review was made
        self._review_heads = {}
        self._findings = {}
        self._partial_scopes = {}
        self._observations = {}
        self._observation_ids = set()
        self._frozen = {}
        self._questions = {}
        self._reviews = {}
        self._plans = {}
        self._materiality = {}
        self._manifests = {}
        self._transitions = {}
        self.events = []  # fixture audit summary, not a production append-only event store
        self._snapshots = {}
        self.head = self._save_snapshot(Snapshot((), self.source_digest))
        for a in artifacts:
            self.register_artifact(a)

    def _save_snapshot(self, snap):
        ref = digest(snap)
        self._snapshots[ref] = snap
        return ref

    def _grant(self, actor, role, profile, source, human=True):
        if self._held(actor, role, profile, source, human) is None:
            raise Refusal("unauthorized:" + role)

    def _held(self, actor, role, profile, source, human=True):
        """The grant that lets `actor` act now, in the form a release freezes."""
        for g in self.grants:
            if (g.actor == actor and g.role == role and profile in g.profiles
                    and source in g.sources and (g.human or not human)):
                return replace(g, profiles=tuple(sorted(set(g.profiles))), sources=tuple(sorted(set(g.sources))))
        return None

    def _authorized(self, ref, record, *actors):
        """Keep the grants an act was made under. A repeated act keeps those of the first."""
        self._act_grants.setdefault(ref, tuple(
            self._held(actor, role, record.profile, record.source) for actor, role in actors))

    def _proposal(self, ref):
        if ref not in self._proposals:
            raise Refusal("unknown_proposal")
        return self._proposals[ref]

    def _artifact(self, ref):
        if ref not in self.artifacts:
            raise Refusal("unknown_artifact")
        return self.artifacts[ref]

    def _participate(self, ref, actor, kind, other=""):
        entry = (ref, actor, kind, other)
        if entry not in self._participation:
            self._participation.append(entry)
            p, role = self._proposals[ref], _ROLE.get(kind, "source_reviewer")
            self._entry_grants[entry] = self._held(actor, role, p.profile, p.source, role != "contributor")

    def _payloads(self):
        return {ref: asdict(p) for ref, p in self._proposals.items()}

    def _lineage_of(self, ref):
        return _lineage(self._payloads(), self._participation, ref)

    def _independent(self, actor, requirement, ref, parties=()):
        """Reasons for disqualification over the applicable lineage of `ref`."""
        subjects = self._lineage_of(ref) | {ref}
        return independence(actor, requirement, subjects, self._participation, parties)

    def register_artifact(self, artifact):
        if (artifact.profile, artifact.source) not in self.profile_sources:
            raise Refusal("unknown_profile")
        artifact = replace(artifact, occurrences=tuple(sorted(artifact.occurrences)))
        if artifact.id in self.artifacts:
            raise Refusal("artifact_identity_already_exists")
        if not artifact.occurrences or len(set(artifact.occurrences)) != len(artifact.occurrences):
            raise Refusal("invalid_artifact_scope")
        if not set(artifact.occurrences) <= set(self.universes.get(artifact.source, ())):
            raise Refusal("invalid_artifact_scope")
        self.artifacts[artifact.id] = artifact

    @property
    def index(self):
        return digest([(asdict(a), self._review_heads.get(a.id))
                       for a in sorted(self.artifacts.values(), key=lambda a: a.id)])

    def propose(self, proposal):
        self._grant(proposal.author, "contributor", proposal.profile, proposal.source, human=False)
        if proposal.ref in self._proposals:
            raise Refusal("immutable_proposal")
        if proposal.relation is not None or proposal.relation_target is not None:
            raise Refusal("unsupported_relation")
        if proposal.source not in self.universes or not proposal.ref.strip() or not proposal.rule.strip() or not proposal.value.strip():
            raise Refusal("invalid_proposal")
        self._proposals[proposal.ref] = proposal
        self._states[proposal.ref] = "proposed"
        self._participate(proposal.ref, proposal.author, "authored")
        self.events.append(("propose", proposal.ref, digest(proposal)))

    def dispose(self, ref, actor, state, reason):
        p = self._proposal(ref)
        self._grant(actor, "steward", p.profile, p.source)
        if self._states[ref] not in ("proposed", "deferred") or state not in ("rejected", "deferred") or not reason.strip():
            raise Refusal("invalid_disposition")
        self._states[ref] = state
        self.events.append((state, ref, actor, reason))

    def confirm_scope(self, ref, included, excluded, unresolved, reviewer, replaces=None):
        p = self._proposal(ref)
        self._grant(reviewer, "source_reviewer", p.profile, p.source)
        # Evidence on a rejected proposal stays reviewable; it is never adoptable.
        if self._states[ref] not in ("proposed", "deferred", "rejected"):
            raise Refusal("not_proposed")
        parts = [tuple(sorted(x)) for x in (included, excluded, unresolved)]
        ids = [i for part in parts for i in part]
        if len(ids) != len(set(ids)) or set(ids) != set(self.universes[p.source]):
            raise Refusal("incomplete_or_overlapping_scope")
        scope = Scope(ref, p.profile, p.source, *parts, reviewer, digest(p), self.source_digest, replaces)
        before = self._scope_heads.get(ref, ())
        result = self._record_confirmation(self._scopes, self._scope_heads, ref, scope, replaces,
                                           lambda: self._check_settled(ref, scope))
        if before != self._scope_heads[ref]:
            self._scope_authority[ref] = digest((self._scope_authority.get(ref), self._scope_heads[ref], result))
        self._participate(ref, reviewer, "scoped")
        self._authorized(result, p, (reviewer, "source_reviewer"))
        return result

    def _record_confirmation(self, records, heads, subject, record, replaces, gate=None):
        ref = digest(record)
        current = heads.get(subject, ())
        if ref in records and ref not in current:
            raise Refusal("superseded_confirmation")
        if replaces is not None:
            if current != (replaces,) or records[replaces].reviewer != record.reviewer:
                raise Refusal("stale_or_unauthorized_replacement")
            next_heads = (ref,)
        else:
            # Distinct confirmations are competing claims until explicitly adjudicated.
            next_heads = tuple(sorted(set(current) | {ref}))
        if gate:
            gate()
        records[ref] = record
        heads[subject] = next_heads
        self.events.append(("confirm", subject, ref, replaces, next_heads))
        return ref

    def _adjudicable(self, current, selected, expected, reviewer, reason, proposal):
        if len(current) < 2 or tuple(sorted(expected)) != current or selected not in current:
            raise Refusal("stale_or_invalid_conflict")
        if not reason.strip() or self._independent(reviewer, "adjudication", proposal):
            raise Refusal("independent_adjudication_required")

    def _adjudicate(self, heads, subject, selected, current, reviewer, reason, proposal):
        heads[subject] = (selected,)
        self._adjudicated[selected] = (reviewer, len(self._participation))
        self._participate(proposal, reviewer, "adjudicated")
        self.events.append(("adjudicate", subject, current, selected, reviewer, reason))
        return selected

    def adjudicate_scope(self, ref, selected, expected, reviewer, reason):
        p = self._proposal(ref)
        self._grant(reviewer, "source_reviewer", p.profile, p.source)
        if self._states[ref] not in ("proposed", "deferred", "rejected"):
            raise Refusal("not_proposed")
        current = self._scope_heads.get(ref, ())
        self._adjudicable(current, selected, expected, reviewer, reason, ref)
        chosen = self._scopes[selected]
        self._check_settled(ref, chosen)
        contested = tuple(
            (o, _classification(chosen, o)) for o in self.universes[p.source]
            if len({_classification(self._scopes[r], o) for r in current}) > 1)
        settlement = Settlement(ref, current, selected, reviewer,
                                tuple(sorted({self._scopes[r].reviewer for r in current})),
                                reason, contested, len(self._settlements))
        self._settlements[digest(settlement)] = settlement
        result = self._adjudicate(self._scope_heads, ref, selected, current, reviewer, reason, ref)
        self._scope_authority[ref] = digest((self._scope_authority[ref], selected, reviewer, reason))
        return result

    def _reopened(self, settlement_id):
        return any(r.settlement == settlement_id for r in self._reopenings.values())

    def _applicable_settlements(self, ref):
        family = self._lineage_of(ref) | {ref}
        return sorted((s.sequence, sid, s) for sid, s in self._settlements.items() if s.proposal in family)

    def _check_settled(self, ref, scope):
        for _, sid, settlement in self._applicable_settlements(ref):
            if not self._reopened(sid) and any(
                    _classification(scope, o) != chosen for o, chosen in settlement.contested):
                raise Refusal("settled_scope_conflict")

    def scope_settlements(self, ref):
        """Settlements binding `ref` through its lineage, including reopened ones."""
        self._proposal(ref)
        return [{"id": sid, "proposal": s.proposal, "adjudicator": s.adjudicator,
                 "selected": s.selected, "competing": list(s.competing),
                 "contested": [list(c) for c in s.contested], "live": not self._reopened(sid)}
                for _, sid, s in self._applicable_settlements(ref)]

    def reopen_scope_settlement(self, settlement, steward, reviewer, reason):
        """Authorized reconsideration: lift one lock and, if still open, restore the conflict."""
        record = self._settlements.get(settlement)
        if record is None:
            raise Refusal("unknown_settlement")
        ref = record.proposal
        p = self._proposal(ref)
        self._grant(steward, "steward", p.profile, p.source)
        self._grant(reviewer, "source_reviewer", p.profile, p.source)
        if self._reopened(settlement) or not reason.strip():
            raise Refusal("invalid_reopening")
        # A position is rejected when it classified a contested occurrence differently.
        losers = [("rejected_position", self._scopes[r].reviewer) for r in record.competing
                  if any(_classification(self._scopes[r], o) != chosen for o, chosen in record.contested)]
        if self._independent(reviewer, "settlement_reopening", ref,
                             (*losers, ("authorizing_steward", steward))):
            raise Refusal("independent_reconsideration_required")
        reopening = Reopening(settlement, steward, reviewer, reason)
        self._reopenings[digest(reopening)] = reopening
        self._adjudicated.pop(record.selected, None)
        if self._states[ref] in ("proposed", "deferred", "rejected"):
            restored = (set(record.competing) - {record.selected}) | set(self._scope_heads[ref])
            self._scope_heads[ref] = tuple(sorted(restored))
        self._scope_authority[ref] = digest(
            (self._scope_authority[ref], settlement, steward, reviewer, reason))
        self._participate(ref, steward, "reopen_authorized")
        self._participate(ref, reviewer, "reopen_reviewed")
        self.events.append(("reopen", settlement, steward, reviewer, reason))

    def determine_distinct(self, ref, prior, reviewer, reason):
        """Record that two proposals on one rule key are materially different."""
        p, q = self._proposal(ref), self._proposal(prior)
        self._grant(reviewer, "source_reviewer", p.profile, p.source)
        payloads = self._payloads()
        if (ref == prior or _key(payloads[ref]) != _key(payloads[prior]) or _restated(p.value) == _restated(q.value)
                or prior in _ancestors(payloads, ref) or ref in _ancestors(payloads, prior)
                or not reason.strip()):
            raise Refusal("invalid_distinctness")
        if any({d.ref, d.prior} == {ref, prior} for d in self._distinctness.values()):
            raise Refusal("duplicate_distinctness")
        # Separation works both ways, so independence is required from both sides.
        subjects = _equivalents(payloads, ref) | _equivalents(payloads, prior)
        if independence(reviewer, "distinctness", subjects, self._participation):
            raise Refusal("independent_distinctness_required")
        record = Distinctness(ref, prior, reviewer, reason)
        record_id = digest(record)
        self._distinctness[record_id] = record
        self._participate(ref, reviewer, "distinguished", prior)
        self._participate(prior, reviewer, "distinguished", ref)
        self.events.append(("distinct", record_id, ref, prior, reviewer))
        return record_id

    def _effective(self, heads, subject, selected, kind):
        current = heads.get(subject, ())
        if len(current) > 1:
            raise Refusal("conflicting_" + kind)
        if current != (selected,):
            raise Refusal("stale_" + kind)

    def _resolve(self, snap, profile, source, occurrence, rule=None, ignore_blockers=False):
        if profile not in self.profiles:
            raise Refusal("unknown_profile")
        if occurrence not in self.universes.get(source, ()):
            raise Refusal("unknown_occurrence")
        if (profile, source) not in self.profile_sources:
            raise Refusal("unknown_profile_source")
        if not ignore_blockers:
            for finding_id in snap.blockers:
                f = self._findings[finding_id]
                if (f.profile, f.source) == (profile, source) and occurrence in f.occurrences:
                    raise Refusal("blocking_finding")
        by_rule = {}
        for ref, scope_id in snap.active:
            p, s = self._proposals[ref], self._scopes[scope_id]
            if (p.profile, p.source) != (profile, source) or (rule and p.rule != rule):
                continue
            if occurrence in s.unresolved:
                raise Refusal("unresolved_scope")
            if occurrence in s.included:
                if p.rule in by_rule:
                    # Conservative prototype: no relation precedence; all overlap conflicts block.
                    raise Refusal("conflicting_policy")
                by_rule[p.rule] = ref
        return tuple(by_rule[k] for k in sorted(by_rule))

    def resolve(self, snapshot, profile, source, occurrence, rule=None):
        if snapshot not in self._snapshots:
            raise Refusal("unknown_snapshot")
        return self._resolve(self._snapshots[snapshot], profile, source, occurrence, rule)

    def resolve_current(self, expected, profile, source, occurrence, rule=None):
        self._check_head(expected)
        return self.resolve(expected, profile, source, occurrence, rule)

    def assignment(self, expected, profile, source, occurrence, rule=None):
        """Current-only governing directives; historical inspection is separate."""
        refs = self.resolve_current(expected, profile, source, occurrence, rule)
        active = dict(self._snapshots[expected].active)
        return {"status": "resolved" if refs else "no_applicable_policy",
                "governance": expected, "profile": profile, "source": source,
                "occurrence": occurrence,
                "decisions": [{"ref": r, "proposal_digest": digest(self._proposal(r)),
                               "scope_digest": active[r], "rule": self._proposal(r).rule,
                               "value": self._proposal(r).value} for r in refs]}

    def _binding(self, snap, artifact):
        active = dict(snap.active)
        return digest({"artifact": digest(artifact), "source_digest": snap.source_digest,
                       "occurrences": [
                           [o, [(ref, digest(self._proposal(ref)), active[ref])
                                for ref in self._resolve(snap, artifact.profile, artifact.source, o)]]
                           for o in sorted(artifact.occurrences)
                       ]})

    def _check_head(self, expected):
        if expected != self.head:
            raise Refusal("stale_governance")

    def preview_impact(self, ref, scope_id, expected_head, *, record=True):
        self._check_head(expected_head)
        p = self._proposal(ref)
        if self._states[ref] not in ("proposed", "deferred"):
            raise Refusal("not_proposed")
        s = self._scopes.get(scope_id)
        if not s or s.proposal != ref:
            raise Refusal("scope_proposal_mismatch")
        self._effective(self._scope_heads, ref, scope_id, "scope")
        if s.unresolved:
            raise Refusal("unresolved_scope")
        self._check_settled(ref, s)
        lineage = self._lineage_of(ref)
        base = self._snapshots[self.head]
        active = dict(base.active)
        if p.supersedes:
            old = self._proposal(p.supersedes)
            if (old.profile, old.source, old.rule) != (p.profile, p.source, p.rule):
                raise Refusal("invalid_supersession")
            if p.supersedes in active:
                del active[p.supersedes]
            elif not self._withdrawn_with_block(p.supersedes):
                raise Refusal("invalid_supersession")
        active[ref] = scope_id
        after = Snapshot(tuple(sorted(active.items())), base.source_digest, base.blockers, self.head)
        delta, per_occurrence = [], {}
        # An author-set escalation survives re-proposal like any other. It binds
        # unless the member's current scope excludes the occurrence.
        flagged = [r for r in lineage if self._proposals[r].material
                   and self._states[r] in ("proposed", "deferred", "rejected")]

        def material(o):
            return p.material or any(
                not self._scope_heads.get(r)
                or any(o not in self._scopes[h].excluded for h in self._scope_heads[r])
                for r in flagged)
        for o in self.universes[p.source]:
            old_refs = self._resolve(base, p.profile, p.source, o, ignore_blockers=True)
            new_refs = self._resolve(after, p.profile, p.source, o, ignore_blockers=True)
            if old_refs == new_refs:
                continue
            delta.append((o, old_refs, new_refs))
            old_rules = {self._proposal(r).rule: self._proposal(r).value for r in old_refs}
            new_rules = {self._proposal(r).rule: self._proposal(r).value for r in new_refs}
            if material(o) or old_rules.keys() != new_rules.keys():
                per_occurrence[o] = FULL
            elif old_rules != new_rules:
                per_occurrence[o] = TARGETED
            else:
                per_occurrence[o] = MECHANICAL
        affected, covered = {}, set()
        for a in self.artifacts.values():
            if (a.profile, a.source) != (p.profile, p.source):
                continue
            changed = set(a.occurrences).intersection(per_occurrence)
            if changed:
                covered.update(changed)
                affected[a.id] = max(per_occurrence[o] for o in changed)
        if covered != set(per_occurrence):
            raise Refusal("incomplete_artifact_index")
        # What a lineage member leaves open cannot be decided around it.
        decided = set(s.included) | set(per_occurrence)
        for member in lineage:
            if self._states[member] in ("proposed", "deferred", "rejected") and any(
                    decided.intersection(self._scopes[head].unresolved)
                    for head in self._scope_heads.get(member, ())):
                raise Refusal("unresolved_lineage_scope")
        distinctness = tuple(sorted(i for i, d in self._distinctness.items() if ref in (d.ref, d.prior)))

        def siblings(plan_judgments, owner):
            return tuple(j for j in plan_judgments
                         if self._plans[self._materiality[j].plan].proposal != owner)

        # Judgments on unadopted lineage members bind this plan; adopted members'
        # judgments were consumed by their own transition.
        lineage_judgments = tuple(
            j for j, judgment in sorted(self._materiality.items())
            if (member := self._plans[judgment.plan].proposal) in lineage
            and self._states[member] in ("proposed", "deferred", "rejected")
            and any(a in affected for a, _ in judgment.tiers))
        inherited = []
        context = (self.head, self.index, self._scope_authority[ref], distinctness, lineage_judgments)
        for judgment_id, judgment in sorted(self._materiality.items()):
            previous = self._plans[judgment.plan]
            if judgment_id not in lineage_judgments and (
                    previous.proposal != ref
                    or (previous.base, previous.index, previous.scope_authority, previous.distinctness,
                        siblings(previous.inherited_materiality, ref)) == context):
                continue
            applicable = {a: t for a, t in judgment.tiers if a in affected}
            if applicable:
                inherited.append(judgment_id)
                for a, tier in applicable.items():
                    affected[a] = max(affected[a], tier)
        plan = Impact(self.head, self.index, ref, scope_id, after, digest(p), self._scope_authority[ref],
                      tuple(inherited), tuple((a, self._review_heads.get(a)) for a in sorted(affected)),
                      tuple(delta), tuple(sorted(affected.items())), distinctness)
        if record:
            self._plans[digest(plan)] = plan
        return plan

    def impact_report(self, plan_id, materiality_id=None):
        if plan_id not in self._plans:
            raise Refusal("unknown_plan")
        plan = self._plans[plan_id]
        p = self._proposal(plan.proposal)
        scope = self._scopes[plan.scope]
        minimum = dict(plan.affected)
        confirmed = None
        if materiality_id:
            self._effective(self._materiality_heads, plan_id, materiality_id, "materiality")
            confirmed = dict(self._materiality[materiality_id].tiers)
        try:
            self._require_current_plan(plan, plan_id)
            status = "prospective"
        except Refusal:
            status = "historical_or_stale"
        return {
            "status": status, "plan": plan_id, "governance": plan.base, "index": plan.index,
            "proposal": plan.proposal, "proposal_digest": plan.proposal_digest,
            "scope": plan.scope, "source": p.source, "profile": p.profile,
            "inherited_materiality": list(plan.inherited_materiality),
            "distinctness": [{"id": i, **asdict(self._distinctness[i])} for i in plan.distinctness],
            "included_occurrences": list(scope.included), "excluded_occurrences": list(scope.excluded),
            "unresolved_occurrences": list(scope.unresolved),
            "affected_occurrences": [o for o, _, _ in plan.delta],
            "delta": plan.delta,
            "affected_artifacts": [
                {"id": a, "minimum_tier": minimum[a],
                 "confirmed_tier": confirmed[a] if confirmed is not None else None,
                 "prior_selected_review": prior,
                 "affected_occurrences": sorted(set(self._artifact(a).occurrences) &
                                                {o for o, _, _ in plan.delta})}
                for a, prior in plan.prior_reviews],
            "reviewer_minutes": None,
        }

    def _require_current_plan(self, plan, plan_id):
        if (plan.base != self.head or plan.index != self.index
                or digest(self.preview_impact(plan.proposal, plan.scope, self.head, record=False)) != plan_id):
            raise Refusal("stale_impact_plan")

    def confirm_materiality(self, plan_id, reviewer, tiers=None, replaces=None):
        if plan_id not in self._plans:
            raise Refusal("unknown_plan")
        plan = self._plans[plan_id]
        p = self._proposal(plan.proposal)
        self._grant(reviewer, "source_reviewer", p.profile, p.source)
        self._require_current_plan(plan, plan_id)
        minimum = dict(plan.affected)
        confirmed = dict(minimum if tiers is None else tiers)
        if confirmed.keys() != minimum.keys() or any(confirmed[k] not in (MECHANICAL, TARGETED, FULL)
                                                   or confirmed[k] < minimum[k] for k in minimum):
            raise Refusal("invalid_tier_downgrade_or_coverage")
        judgment = Materiality(plan_id, reviewer, tuple(sorted(confirmed.items())), replaces)
        if replaces is not None and replaces in self._materiality:
            previous = dict(self._materiality[replaces].tiers)
            if any(confirmed.get(a, 0) < t for a, t in previous.items()):
                raise Refusal("invalid_tier_downgrade_or_coverage")
        result = self._record_confirmation(self._materiality, self._materiality_heads,
                                           plan_id, judgment, replaces)
        self._participate(p.ref, reviewer, "assessed")
        self._authorized(result, p, (reviewer, "source_reviewer"))
        return result

    def adjudicate_materiality(self, plan_id, selected, expected, reviewer, reason, tiers=None):
        """Select one competing judgment, or record a new one at or above all of them.

        `tiers` with no `selected` covers judgments that each exceed the other
        somewhere, which no selection could settle without lowering a tier.
        """
        if plan_id not in self._plans or (tiers is None and selected not in self._materiality):
            raise Refusal("unknown_plan_or_judgment")
        plan = self._plans[plan_id]
        p = self._proposal(plan.proposal)
        self._grant(reviewer, "source_reviewer", p.profile, p.source)
        if self._states[p.ref] not in ("proposed", "deferred", "rejected"):
            raise Refusal("not_proposed")
        if tiers is not None and selected is not None:
            raise Refusal("stale_or_invalid_conflict")
        # Adjudicate an exact historical conflict even when its plan is stale;
        # this resolves evidence, never authorizes adoption of that old plan.
        chosen = dict(self._materiality[selected].tiers if tiers is None else tiers)
        if tiers is not None and (chosen.keys() != dict(plan.affected).keys()
                                  or any(t not in (MECHANICAL, TARGETED, FULL) for t in chosen.values())):
            raise Refusal("invalid_tier_downgrade_or_coverage")
        if any(chosen.get(a, 0) < t for r in self._materiality_heads.get(plan_id, ())
               for a, t in self._materiality[r].tiers):
            raise Refusal("invalid_tier_downgrade_or_coverage")
        if tiers is not None:
            judgment = Materiality(plan_id, reviewer, tuple(sorted(chosen.items())))
            selected = digest(judgment)
        current = self._materiality_heads.get(plan_id, ())
        self._adjudicable(current, selected if tiers is None else current[0] if current else None,
                          expected, reviewer, reason, p.ref)
        if tiers is not None:
            self._materiality[selected] = judgment
            self._authorized(selected, p, (reviewer, "source_reviewer"))
        return self._adjudicate(self._materiality_heads, plan_id, selected, current,
                                reviewer, reason, p.ref)

    def adopt(self, plan_id, materiality_id, steward, expected, inquiry=None):
        self._check_head(expected)
        plan = self._plans.get(plan_id)
        m = self._materiality.get(materiality_id)
        if plan is None or m is None or m.plan != plan_id:
            raise Refusal("missing_bound_materiality")
        p = self._proposal(plan.proposal)
        self._grant(steward, "steward", p.profile, p.source)
        self._effective(self._scope_heads, p.ref, plan.scope, "scope")
        self._effective(self._materiality_heads, plan_id, materiality_id, "materiality")
        if self._independent(steward, "adoption", p.ref):
            raise Refusal("independent_materiality_required")
        # The judgments counted here must not be an author's own, unless an
        # independent adjudicator selected that exact record.
        counted = [judgment.reviewer for record_id, judgment in
                   ((plan.scope, self._scopes[plan.scope]), (materiality_id, m))
                   if record_id not in self._adjudicated]
        if any(self._independent(who, "source_confirmation", p.ref) for who in counted):
            raise Refusal("independent_source_confirmation_required")
        self._require_current_plan(plan, plan_id)
        # Replanning must not allow an unresolved prior materiality conflict
        # on the same proposal to disappear. Historical conflicts can be
        # independently adjudicated without making their old plans adoptable.
        if any(len(heads) > 1 for previous_id, heads in self._materiality_heads.items()
               if self._plans[previous_id].proposal == p.ref):
            raise Refusal("conflicting_prior_materiality")
        lineage = self._lineage_of(p.ref)
        open_members = {r for r in lineage if self._states[r] in ("proposed", "deferred", "rejected")}
        affected = {a for a, _ in plan.affected}
        if any(len(heads) > 1 and self._plans[previous_id].proposal in open_members
               and any(a in affected for r in heads for a, _ in self._materiality[r].tiers)
               for previous_id, heads in self._materiality_heads.items()):
            raise Refusal("conflicting_prior_materiality")
        changed = {o for o, _, _ in plan.delta}
        for member in open_members:
            heads = self._scope_heads.get(member, ())
            if len(heads) > 1 and any(
                    len({_classification(self._scopes[h], o) for h in heads}) > 1 for o in changed):
                raise Refusal("conflicting_prior_scope")
        q = self._questions.get(inquiry) if inquiry else None
        if p.supersedes and (q is None or q.target != p.supersedes or q.state != "accepted"):
            raise Refusal("accepted_reconsideration_required")
        if not p.supersedes and inquiry:
            raise Refusal("inquiry_mismatch")
        before = self.head
        self.head = self._save_snapshot(replace(plan.successor, disposition=(
            "adopt", plan_id, materiality_id, steward, inquiry or "")))
        self._states[p.ref] = "adopted"
        # Frozen so that a release can re-check this act as it stood.
        self._adoptions[self.head] = {
            "cut": len(self._participation),
            "adjudications": {r: list(self._adjudicated[r])
                              for r in (plan.scope, materiality_id) if r in self._adjudicated}}
        self._participate(p.ref, steward, "adopted")
        if p.supersedes:
            self._states[p.supersedes] = "superseded"
            self._questions[inquiry] = Question(q.id, q.target, q.actor, q.reason, "superseded")
        self._transitions[self.head] = (before, plan_id, materiality_id)
        self.events.append(("adopt", p.ref, steward, before, self.head, plan_id, materiality_id))
        return self.head

    def _withdrawn_with_block(self, ref):
        return self._states.get(ref) == "withdrawn" and any(
            self._findings[f].target == ref for f in self._snapshots[self.head].blockers)

    def request(self, question_id, ref, reason, actor):
        p = self._proposal(ref)
        self._grant(actor, "contributor", p.profile, p.source, human=False)
        if ((ref not in dict(self._snapshots[self.head].active) and not self._withdrawn_with_block(ref))
                or not reason.strip() or question_id in self._observation_ids):
            raise Refusal("invalid_reconsideration")
        current = next((q for q in self._questions.values()
                        if q.target == ref and q.state in ("open", "accepted")), None)
        subject = current.id if current else question_id
        observation = (ref, digest(p), actor, reason)
        if observation in self._observations.get(subject, ()):
            raise Refusal("duplicate_reconsideration")
        if not current:
            self._questions[question_id] = Question(question_id, ref, actor, reason)
        self._observation_ids.add(question_id)
        self._observations[subject] = (*self._observations.get(subject, ()), observation)
        self.events.append(("observation", subject, question_id, digest(observation)))
        return subject

    def observations(self, question_id):
        if question_id not in self._questions:
            raise Refusal("unknown_inquiry")
        return self._observations[question_id]

    def consider(self, question_id, actor, decision, reason, source_reviewer=None):
        q = self._questions.get(question_id)
        if not q:
            raise Refusal("unknown_inquiry")
        p = self._proposal(q.target)
        self._grant(actor, "steward", p.profile, p.source)
        if not reason.strip() or not ((q.state == "open" and decision in ("accepted", "declined"))
                              or (q.state == "accepted" and decision == "retained")):
            raise Refusal("invalid_inquiry_transition")
        if q.target not in dict(self._snapshots[self.head].active):
            if decision == "retained" or not self._withdrawn_with_block(q.target):
                raise Refusal("inactive_target")
        if decision == "retained":
            # A predecessor's finding still fences the successor's occurrences.
            snap = self._snapshots[self.head]
            governed = set(self._scopes[dict(snap.active)[q.target]].included)
            family = self._lineage_of(q.target)
            if any(self._findings[f].target == q.target
                   or (self._findings[f].target in family
                       and governed.intersection(self._findings[f].occurrences))
                   for f in snap.blockers):
                raise Refusal("unresolved_blocking_finding")
            self._grant(source_reviewer, "source_reviewer", p.profile, p.source)
            if self._independent(source_reviewer, "retention_review", q.target,
                                 (("disposing_steward", actor),)):
                raise Refusal("independent_retention_review_required")
            if self._independent(actor, "retention_disposition", q.target):
                raise Refusal("independent_retention_disposition_required")
        self._questions[question_id] = Question(q.id, q.target, q.actor, q.reason, decision)
        if decision == "retained":
            self._participate(q.target, actor, "retained")
            self._participate(q.target, source_reviewer, "retention_reviewed")
        self.events.append((decision, question_id, actor, reason, source_reviewer))

    def report_block(self, ref, occurrences, reviewer, reason, expected):
        self._check_head(expected)
        p = self._proposal(ref)
        self._grant(reviewer, "source_reviewer", p.profile, p.source)
        snap = self._snapshots[self.head]
        scope_id = dict(snap.active).get(ref)
        ids = tuple(sorted(occurrences))
        if (not scope_id or not ids or len(set(ids)) != len(ids)
                or not set(ids) <= set(self._scopes[scope_id].included) or not reason.strip()):
            raise Refusal("invalid_blocking_scope")
        finding = Finding(ref, digest(p), p.profile, p.source, ids, reviewer, reason)
        finding_id = digest(finding)
        if finding_id in snap.blockers:
            raise Refusal("duplicate_blocking_finding")
        self._findings[finding_id] = finding
        cut = len(self._participation)
        self._participate(ref, reviewer, "reported")
        self._advance_block_state(cut, finding, [(reviewer, "source_reviewer")],
                                  replace(snap, blockers=tuple(sorted((*snap.blockers, finding_id)))),
                                  "block", finding_id, reviewer)
        return finding_id

    def _advance_block_state(self, cut, finding, actors, snap, action, finding_id, actor, reviewer="", reason=""):
        before = self.head
        # State transitions with no policy-plan change still have an ancestry link.
        # A return to an earlier effective set must not erase intervening history.
        self.head = self._save_snapshot(replace(snap, predecessor=before, disposition=(action, finding_id, actor, reviewer, reason)))
        self._transitions[self.head] = (before, None, None)
        self._block_cuts[self.head] = cut
        self._authorized(self.head, finding, *actors)
        self.events.append((action, finding_id, actor, before, self.head))

    def resolve_block(self, finding_id, steward, reviewer, reason, expected, disposition="retained"):
        self._check_head(expected)
        snap = self._snapshots[self.head]
        if finding_id not in snap.blockers or not reason.strip():
            raise Refusal("inactive_blocking_finding")
        f = self._findings[finding_id]
        self._grant(steward, "steward", f.profile, f.source)
        self._grant(reviewer, "source_reviewer", f.profile, f.source)
        if self._independent(reviewer, "block_review", f.target,
                             (("reporter", f.reviewer), ("disposing_steward", steward))):
            raise Refusal("independent_block_review_required")
        if self._independent(steward, "block_disposition", f.target):
            raise Refusal("independent_block_disposition_required")
        if disposition == "withdrawn":
            # Tombstone remains blocking. Withdrawal removes the whole policy,
            # so require a full-scope finding in this bounded fixture.
            active = dict(snap.active)
            sid = active.get(f.target)
            if not sid or set(f.occurrences) != set(self._scopes[sid].included):
                raise Refusal("withdrawal_requires_full_scope")
            del active[f.target]
            self._states[f.target] = "withdrawn"
            successor = replace(snap, active=tuple(sorted(active.items())))
        elif disposition in ("retained", "resolved_by_successor"):
            active = dict(snap.active)
            if disposition == "retained" and f.target not in active:
                raise Refusal("inactive_target")
            if disposition == "resolved_by_successor":
                # Any later revision in the chain is a successor, not only the next.
                payloads = self._payloads()
                matches = [r for r in active if f.target in _ancestors(payloads, r)]
                if not matches:
                    raise Refusal("missing_successor")
                if not any(set(f.occurrences) <= set(self._scopes[active[r]].included) for r in matches):
                    raise Refusal("successor_does_not_cover_block")
            successor = replace(snap, blockers=tuple(x for x in snap.blockers if x != finding_id))
        else:
            raise Refusal("invalid_block_disposition")
        cut = len(self._participation)
        self._participate(f.target, steward, "block_disposed")
        self._participate(f.target, reviewer, "block_reviewed")
        self._advance_block_state(cut, f, [(steward, "steward"), (reviewer, "source_reviewer")],
                                  successor, disposition, finding_id, steward, reviewer, reason)
        self.events.append(("block_disposition", finding_id, disposition, steward, reviewer, reason))

    def _minimum(self, artifact, prior):
        # Walk from the exact prior approval, ignoring unrelated decisions.
        # More than one unreviewed relevant transition is conservatively FULL.
        if not prior or prior.artifact != artifact.id or prior.disposition != "approved":
            return FULL, ()
        if prior.binding != self._binding(self._snapshots[prior.snapshot], artifact):
            return FULL, ()
        h = self.head
        relevant = []
        while h != prior.snapshot:
            if h not in self._transitions:
                return FULL, ()
            before, plan_id, judgment_id = self._transitions[h]
            if plan_id is not None:
                tiers = dict(self._materiality[judgment_id].tiers)
                if artifact.id in tiers:
                    relevant.append((h, plan_id, judgment_id, tiers[artifact.id]))
            else:
                # Block/withdrawal transitions affecting this slot require FULL.
                before_s, after_s = self._snapshots[before], self._snapshots[h]
                changed = set(before_s.blockers) ^ set(after_s.blockers)
                if any((self._findings[f].profile, self._findings[f].source) ==
                       (artifact.profile, artifact.source) and
                       set(self._findings[f].occurrences) & set(artifact.occurrences) for f in changed):
                    relevant.append((h, None, None, FULL))
                elif any(self._resolve(before_s, artifact.profile, artifact.source, o, ignore_blockers=True) !=
                         self._resolve(after_s, artifact.profile, artifact.source, o, ignore_blockers=True)
                         for o in artifact.occurrences):
                    relevant.append((h, None, None, FULL))
            h = before
        refs = tuple((h, plan, judgment) for h, plan, judgment, _ in reversed(relevant))
        return (relevant[0][3] if len(relevant) == 1 else FULL), refs

    def qualify(self, artifact_id, content, reviewer, expected, tier=FULL, prior=None,
                disposition="approved", reason=""):
        self._check_head(expected)
        a = self._artifact(artifact_id)
        self._grant(reviewer, "rendering_reviewer", a.profile, a.source)
        if (not content.strip() or tier not in (MECHANICAL, TARGETED, FULL)
                or disposition not in ("approved", "rejected", "request_changes", "deferred")
                or (disposition != "approved" and not reason.strip())):
            raise Refusal("invalid_review_tier_or_content")
        current = self._binding(self._snapshots[self.head], a)
        selected = self._review_heads.get(a.id)
        old = self._reviews.get(selected)
        # Every replacement names the exact current selection: no last-write-wins.
        if prior != selected:
            raise Refusal("stale_or_missing_selected_review")
        minimum, transitions = self._minimum(a, old)
        # Anyone qualified may reject, defer or request changes; only approval
        # has to be independent, and an earlier rejection does not change who is.
        if disposition == "approved" and _rendering_reasons(
                self._payloads(), self._participation, self._governed(self.head, a), reviewer):
            raise Refusal("independent_rendering_review_required")
        if tier < FULL:
            if not old or old.disposition != "approved" or not transitions:
                raise Refusal("missing_valid_predecessor_review")
            if tier < minimum:
                raise Refusal("review_tier_downgrade")
            if tier == MECHANICAL and (content != old.content or minimum != MECHANICAL):
                raise Refusal("changed_content_cannot_carry_forward")
        review = Review(a.id, content, current, reviewer, tier, selected, self.head,
                        disposition, reason, transitions)
        ref = digest(review)
        self._reviews[ref] = review
        self._review_cuts[ref] = len(self._participation)
        self._review_heads[a.id] = ref
        self._authorized(ref, a, (reviewer, "rendering_reviewer"))
        self.events.append(("qualify", a.id, ref, reviewer, tier, disposition))
        return ref

    def _governed(self, head, artifact):
        """Every decision that has governed the artifact's occurrences up to `head`."""
        refs, occurrences = set(), set(artifact.occurrences)
        while head is not None:
            snap = self._snapshots[head]
            for ref, scope_id in snap.active:
                p = self._proposals[ref]
                if ((p.profile, p.source) == (artifact.profile, artifact.source)
                        and occurrences.intersection(self._scopes[scope_id].included)):
                    refs.add(ref)
            head = snap.predecessor
        return tuple(sorted(refs))

    def _independence_evidence(self, review_ids, partial=None):
        """Frozen proof input for the reviews counted now and the decisions they rest on.

        It carries the whole snapshot ancestry, so replay derives what governed
        instead of being told. A record with no saved position is judged against
        everything known.
        """
        everything = len(self._participation)
        reviews, cuts = {}, {}
        for ref in review_ids:
            while ref is not None and ref not in reviews:
                review = self._reviews.get(ref)
                if not review or review.disposition != "approved":
                    raise Refusal("invalid_release_review")
                reviews[ref] = asdict(review)
                cuts[ref] = self._review_cuts.get(ref, everything)
                ref = review.prior if review.tier < FULL else None
        ancestry, scopes, adoptions, head = {}, {}, {}, self.head
        position = {entry: at for at, entry in enumerate(self._participation)}
        blocks, ends = {"cuts": {}, "findings": {}}, []
        while head is not None:
            snap = self._snapshots[head]
            ancestry[head] = asdict(snap)
            scopes.update({sid: asdict(self._scopes[sid]) for _, sid in snap.active})
            if snap.disposition[:1] == ("adopt",):
                if len(snap.disposition) < 3:
                    raise Refusal("invalid_release_history")
                _, plan_id, materiality_id, *_ = snap.disposition
                record = self._adoptions.get(head, {"cut": everything, "adjudications": {}})
                adoptions[head] = {**record, "plan": asdict(self._plans[plan_id]),
                                   "materiality": asdict(self._materiality[materiality_id])}
            elif snap.disposition:
                finding = snap.disposition[1]
                record, cut = self._findings[finding], self._block_cuts.get(head, everything)
                blocks["cuts"][head] = cut
                if finding not in self._snapshots[self.head].blockers:  # those are in the bundle itself
                    blocks["findings"][finding] = asdict(record)
                ends.append(_block_end(position, cut, _block_entries(snap.disposition, record.target)))
            head = snap.predecessor
        log = self._participation[:max([*cuts.values(), *(a["cut"] + 1 for a in adoptions.values()), *ends])]
        payloads = self._payloads()
        acts = [*scopes, *reviews, *(ancestry[h]["disposition"][2] for h in adoptions),
                *(h for h, snap in ancestry.items() if snap["disposition"] and h not in adoptions),
                *([partial] if partial else [])]
        grants = {}

        def named(grant):  # an act nobody was authorized to make names no grant, and is refused
            if grant is None:
                return ""
            grants[digest(grant)] = asdict(grant)
            return digest(grant)

        authority = {"log": [named(self._entry_grants.get(entry)) for entry in log],
                     "acts": {ref: [named(g) for g in self._act_grants.get(ref, ())] for ref in acts},
                     "grants": grants}
        return {"log": log, "cuts": cuts, "reviews": reviews, "ancestry": ancestry,
                "scopes": scopes, "adoptions": adoptions, "blocks": blocks, "authority": authority,
                "proposals": {r: payloads[r] for r, _, kind, _ in log if kind == "authored"}}

    def _profile_record(self, name, snapshot):
        """The exact profile revision a release commits to.

        A synthetic stand-in for RFD 0003 composition: this fixture holds only a
        profile's sources, authority grants and effective decisions.
        """
        grants = sorted({(g.actor, g.role, g.human, tuple(sorted(g.sources)))
                         for g in self.grants if name in g.profiles})
        return {"profile": name,
                "sources": sorted({s for *_, sources in grants for s in sources}),
                "grants": [{"actor": a, "role": r, "human": h, "sources": list(s)}
                           for a, r, h, s in grants],
                "decisions": _profile_decisions(name, dict(snapshot.active), self._payloads())}

    def _selection(self, profile, source, declared):
        selected = tuple(sorted(declared))
        expected = {a.id for a in self.artifacts.values() if (a.profile, a.source) == (profile, source)}
        if not selected or len(selected) != len(set(selected)) or not set(selected) <= expected:
            raise Refusal("invalid_release_scope")
        occurrences = [o for a in selected for o in self._artifact(a).occurrences]
        if len(occurrences) != len(set(occurrences)):
            raise Refusal("ambiguous_source_coverage")
        omitted = tuple(sorted(expected - set(selected)))
        omitted_occurrences = tuple(sorted(set(self.universes[source]) - set(occurrences)))
        return selected, omitted, omitted_occurrences

    def authorize_partial(self, expected, profile, source, declared, steward, reason):
        self._check_head(expected)
        self._grant(steward, "steward", profile, source)
        selected, omitted, omitted_occurrences = self._selection(profile, source, declared)
        if not reason.strip() or not (omitted or omitted_occurrences):
            raise Refusal("invalid_partial_scope")
        scope = PartialScope(expected, profile, source, selected, omitted, omitted_occurrences,
                             steward, reason, self.index)
        ref = digest(scope)
        self._partial_scopes[ref] = scope
        self._authorized(ref, scope, (steward, "steward"))
        self.events.append(("authorize_partial", ref, steward))
        return ref

    def compile_candidate(self, expected, profile, source, declared, review_refs, custodian,
                          partial_reason=None, partial_scope=None):
        self._check_head(expected)
        self._grant(custodian, "release", profile, source)
        selected, omitted, omitted_occurrences = self._selection(profile, source, declared)
        if omitted or omitted_occurrences:
            if not partial_scope:
                if omitted:
                    raise Refusal("implicit_omission")
                raise Refusal("incomplete_declared_source_coverage")
            part = self._partial_scopes.get(partial_scope)
            if (not part or (part.snapshot, part.profile, part.source, part.declared,
                              part.omitted, part.omitted_occurrences, part.index) !=
                             (expected, profile, source, selected, omitted, omitted_occurrences, self.index)
                    or part.steward == custodian or (partial_reason is not None and partial_reason != part.reason)):
                raise Refusal("invalid_or_stale_partial_scope")
            partial_reason = part.reason
        elif partial_scope or partial_reason:
            raise Refusal("invalid_partial_scope")
        approvals = {}
        for ref in review_refs:
            review = self._reviews.get(ref)
            if not review or review.artifact in approvals:
                raise Refusal("invalid_release_review")
            approvals[review.artifact] = ref
        if set(approvals) != set(selected):
            raise Refusal("missing_or_extra_review")
        for artifact, ref in approvals.items():
            review = self._reviews[ref]
            if review.binding != self._binding(self._snapshots[self.head], self._artifact(artifact)):
                raise Refusal("stale_rendering_binding")
            if self._review_heads.get(artifact) != ref or review.disposition != "approved":
                raise Refusal("non_effective_rendering_review")
        # Checked again here: release never relies on qualify having checked.
        counted = [approvals[x] for x in selected]
        evidence = self._independence_evidence(counted, partial_scope)
        artifacts = {x: asdict(self._artifact(x)) for x in selected}
        snapshot = self._snapshots[self.head]
        findings = {fid: asdict(self._findings[fid]) for fid in snapshot.blockers}
        self._recheck(evidence, artifacts, omitted, counted, findings,
                      self._partial_scopes[partial_scope] if partial_scope else None)
        # Frozen bundle is captured at authorization; replay never consults live heads.
        profiles = {name: self._profile_record(name, snapshot) for name in sorted(self.profiles)}
        manifest = Manifest(self.head, profile, source, selected, tuple(approvals[x] for x in selected),
                            partial_reason, tuple(digest(self._artifact(x)) for x in selected),
                            custodian, partial_scope, digest(evidence),
                            profiles=tuple((name, digest(record)) for name, record in profiles.items()))
        ref = digest(manifest)
        bundle = {"manifest": asdict(manifest), "source_universes": self.universes,
                  "profiles": profiles, "snapshot": asdict(snapshot),
                  "proposals": {r: asdict(self._proposal(r)) for r, _ in snapshot.active},
                  "scopes": {sid: asdict(self._scopes[sid]) for _, sid in snapshot.active},
                  "findings": findings,
                  "artifacts": {a: asdict(self._artifact(a)) for a in selected},
                  "reviews": {rid: asdict(self._reviews[rid]) for rid in manifest.reviews},
                  "partial": asdict(self._partial_scopes[partial_scope]) if partial_scope else None,
                  "independence": evidence}
        frozen = encoded(bundle)
        replay_frozen(frozen, ref)  # Validate before recording authorization.
        self._manifests[ref] = manifest
        self._frozen[ref] = frozen
        self.events.append(("release_fixture", ref, custodian))
        return ref

    def _recheck(self, evidence, artifacts, omitted, counted, findings, partial):
        """The rules replay will apply, over the evidence as it is about to be frozen."""
        evidence, artifacts, universes, findings, partial = json.loads(
            encoded([evidence, artifacts, self.universes, findings, asdict(partial) if partial else None]))
        try:
            transitions = _check_independence(
                evidence, self.head, artifacts, omitted, counted, universes, findings,
                "independent_rendering_review_required", "independent_governing_judgment_required")
            valid = (_valid_review_chain(evidence["reviews"], counted)
                     and _valid_review_tiers(evidence, self.head, artifacts, counted, transitions))
        except (KeyError, IndexError) as exc:
            raise Refusal("invalid_historical_independence") from exc
        if not valid:
            raise Refusal("invalid_release_review")
        _check_authority(evidence, artifacts, partial, transitions.lifted, "judgment_authority_not_recorded")

    def export_release(self, manifest_id):
        if manifest_id not in self._frozen:
            raise Refusal("unknown_or_invalid_manifest")
        return self._frozen[manifest_id]

    def replay(self, manifest_id):
        return replay_frozen(self.export_release(manifest_id), manifest_id)


# --- release closure, profiles and formats (RFD 0002 §8.1) ---------------------
# Format 1 has no participation evidence; 2a and 2 commit it but not the profile
# list; 3 commits both. Earlier formats are reconstructed, never upgraded. Every
# format is parsed strictly before anything is interpreted: a bundle is its own
# canonical encoding, records have exact fields and values have exact types.

MAX_BUNDLE_BYTES = 8 * 1024 * 1024
_MAX_DEPTH = 32
_MAX_INTEGER = 2 ** 53

_FORMAT_1 = frozenset({"snapshot", "profile", "source", "declared", "reviews", "partial_reason",
                       "artifacts", "custodian", "partial_scope"})
_FORMAT_2 = _FORMAT_1 | {"independence"}
_FORMAT_3 = _FORMAT_2 | {"format", "profiles"}
_INDEPENDENCE_ASSURANCE = {"1": "not_recorded", "2a": "rendering_reviews_only", "2": "rechecked",
                           "3": "rechecked_with_recorded_block_acts"}


# A shape is str, int, bool or object (anything); ("opt", shape), ("list", shape),
# ("map", shape), ("tuple", shape, ...); or a dict naming every field exactly.
def _fields(names, shape=str):
    return {name: shape for name in names.split()}


_STRINGS = ("list", str)
_OPTIONAL = ("opt", str)
_PROPOSAL = {**_fields("ref profile source rule value rationale author"), "material": bool,
             **_fields("supersedes relation relation_target", _OPTIONAL)}
_SCOPE = {**_fields("proposal profile source reviewer proposal_digest source_digest"),
          **_fields("included excluded unresolved", _STRINGS), "replaces": _OPTIONAL}
_SNAPSHOT = {"active": ("list", ("tuple", str, str)), "source_digest": str, "blockers": _STRINGS,
             "predecessor": _OPTIONAL, "disposition": _STRINGS}
_FINDING = {**_fields("target proposal_digest profile source reviewer reason"), "occurrences": _STRINGS}
_ARTIFACT = {**_fields("id profile source"), "occurrences": _STRINGS}
_REVIEW = {**_fields("artifact content binding reviewer snapshot disposition reason"), "tier": int,
           "prior": _OPTIONAL, "transitions": ("list", ("tuple", str, _OPTIONAL, _OPTIONAL))}
_PARTIAL = {**_fields("snapshot profile source steward reason index"),
            **_fields("declared omitted omitted_occurrences", _STRINGS)}
_PLAN = {**_fields("base index proposal scope proposal_digest scope_authority"), "successor": _SNAPSHOT,
         "inherited_materiality": _STRINGS, "prior_reviews": ("list", ("tuple", str, _OPTIONAL)),
         "delta": ("list", ("tuple", str, _STRINGS, _STRINGS)), "affected": ("list", ("tuple", str, int)),
         "distinctness": _STRINGS}
_MATERIALITY = {**_fields("plan reviewer"), "tiers": ("list", ("tuple", str, int)), "replaces": _OPTIONAL}
_PROFILE = {"profile": str, "sources": _STRINGS, "decisions": ("list", ("tuple", str, str, str, str)),
            "grants": ("list", {"actor": str, "role": str, "human": bool, "sources": _STRINGS})}
_MANIFEST_1 = {**_fields("snapshot profile source custodian"),
               **_fields("declared reviews artifacts", _STRINGS),
               **_fields("partial_reason partial_scope", _OPTIONAL)}
_MANIFEST_2 = {**_MANIFEST_1, "independence": str}
_MANIFEST_3 = {**_MANIFEST_2, "format": int, "profiles": ("list", ("tuple", str, str))}
_LOG = ("list", ("tuple", str, str, str, str))
_EVIDENCE_2A = {"log": _LOG, "cuts": ("map", int), "reviews": ("map", _REVIEW),
                "governed": ("map", _STRINGS), "proposals": ("map", _PROPOSAL)}
_GRANT = {**_fields("actor role"), **_fields("profiles sources", _STRINGS), "human": bool}
_EVIDENCE = {"log": _LOG, "cuts": ("map", int), "reviews": ("map", _REVIEW),
             "ancestry": ("map", _SNAPSHOT), "scopes": ("map", _SCOPE), "proposals": ("map", _PROPOSAL),
             "adoptions": ("map", {"cut": int, "adjudications": ("map", ("tuple", str, int)),
                                   "plan": _PLAN, "materiality": _MATERIALITY})}
_EVIDENCE_3 = {**_EVIDENCE, "blocks": {"cuts": ("map", int), "findings": ("map", _FINDING)},
               "authority": {"log": _STRINGS, "acts": ("map", _STRINGS), "grants": ("map", _GRANT)}}


def _bundle_shape(release_format):
    shape = {"manifest": {"1": _MANIFEST_1, "2a": _MANIFEST_2, "2": _MANIFEST_2, "3": _MANIFEST_3}[release_format],
             "source_universes": ("map", _STRINGS),
             "profiles": ("map", _PROFILE) if release_format == "3" else _STRINGS,
             "snapshot": _SNAPSHOT, "proposals": ("map", _PROPOSAL), "scopes": ("map", _SCOPE),
             "findings": ("map", _FINDING), "artifacts": ("map", _ARTIFACT), "reviews": ("map", _REVIEW),
             "partial": ("opt", _PARTIAL)}
    if release_format != "1":
        shape["independence"] = {"2a": _EVIDENCE_2A, "2": _EVIDENCE, "3": _EVIDENCE_3}[release_format]
    return shape


def _check(condition, code):
    if not condition:
        raise Refusal(code)


def _exact(names, wanted):
    """Extra names are unreferenced; absent ones are missing."""
    _check(not set(names) - set(wanted), "unreferenced_frozen_dependency")
    _check(not set(wanted) - set(names), "invalid_or_missing_frozen_dependency")


def _shape(value, shape):
    mistyped = "invalid_historical_schema"
    if shape is object:
        return
    if shape is int:
        _check(type(value) is int and 0 <= value <= _MAX_INTEGER, mistyped)
    elif shape in (str, bool):
        _check(type(value) is shape, mistyped)
    elif isinstance(shape, dict):
        _check(type(value) is dict, mistyped)
        _exact(value, shape)
        for name in sorted(shape):
            _shape(value[name], shape[name])
    elif shape[0] == "opt":
        if value is not None:
            _shape(value, shape[1])
    elif shape[0] == "map":
        _check(type(value) is dict, mistyped)
        for name in sorted(value):
            _shape(value[name], shape[1])
    elif shape[0] == "list":
        _check(type(value) is list, mistyped)
        for item in value:
            _shape(item, shape[1])
    else:
        _check(type(value) is list and len(value) == len(shape) - 1, mistyped)
        for item, kind in zip(value, shape[1:]):
            _shape(item, kind)


def _too_deep(text):
    depth, quoted, escaped = 0, False, False
    for c in text:
        if quoted:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c in "[{":
            depth += 1
            if depth > _MAX_DEPTH:
                return True
        elif c in "]}":
            depth -= 1
    return False


def _parse(payload):
    """Read a bundle only if it is exactly its canonical encoding.

    A repeated key, extra spacing or another spelling of the same value would let
    two byte strings, one of them hiding a record, share a manifest ID.
    """
    _check(len(payload) <= MAX_BUNDLE_BYTES, "release_bundle_too_large")

    unsupported = []  # reported only once the whole text has proved to be JSON

    def integer(text):
        if len(text) <= 17 and abs(int(text)) <= _MAX_INTEGER:
            return int(text)
        unsupported.append(text)

    def not_json(_):
        raise Refusal("invalid_or_missing_frozen_dependency")

    text = bytes(payload).decode("utf-8")
    _check(not _too_deep(text), "invalid_or_missing_frozen_dependency")
    value = json.loads(text, parse_int=integer, parse_float=unsupported.append, parse_constant=not_json)
    _check(not unsupported, "unsupported_fixture_encoding")
    try:
        canonical = encoded(value)
    except UnicodeEncodeError:  # an unpaired surrogate has no encoding
        canonical = None
    _check(canonical == bytes(payload), "non_canonical_release_encoding")
    return value


def _release_format(b):
    m = b["manifest"]
    fields = frozenset(m)
    if fields == _FORMAT_3 and type(m["format"]) is int and m["format"] == 3:
        return "3"
    if fields == _FORMAT_2:
        evidence = b.get("independence")
        return "2a" if type(evidence) is dict and "governed" in evidence else "2"
    if fields == _FORMAT_1:
        return "1"
    raise Refusal("unknown_release_format")


def _strictly_sorted(values):
    return all(a < b for a, b in zip(values, values[1:]))


def _profile_decisions(name, active, proposals):
    return sorted([proposals[ref]["source"], proposals[ref]["rule"], ref, sid]
                  for ref, sid in active.items() if proposals[ref]["profile"] == name)


def _check_profiles(b, active):
    """The bundle's profile records are exactly those the manifest commits to."""
    code = "invalid_historical_profile"
    pairs, records = b["manifest"]["profiles"], b["profiles"]
    names = [name for name, _ in pairs]
    _check(_strictly_sorted(names) and set(records) == set(names), code)
    proposals = b["proposals"]
    _check(all(proposals[ref]["profile"] in records for ref in active), code)
    for name, revision in pairs:
        record = records[name]
        grants = [(g["actor"], g["role"], g["human"], g["sources"]) for g in record["grants"]]
        _check(digest(record) == revision and record["profile"] == name
               and _strictly_sorted(grants) and all(_strictly_sorted(g[3]) for g in grants)
               and record["sources"] == sorted({s for g in grants for s in g[3]})
               and record["decisions"] == [list(d) for d in _profile_decisions(name, active, proposals)],
               code)


def _identities(m, binding, artifact_digest, content):
    """Four things a released rendering must not confuse (RFD 0002 §8.1).

    The profile's stable name; its complete revision, which any change to it moves;
    the digest of only what governs this artifact, which decides whether to review
    again; and the rendering itself, which carrying it forward leaves alone.
    """
    return {"profile": m["profile"], "profile_revision": dict(m["profiles"])[m["profile"]],
            "dependencies": binding, "rendering_revision": digest({"artifact": artifact_digest, "content": content})}


def _check_partial(b):
    """The recorded authorization is for this release and by someone else.

    Its omitted artifact IDs and dependency index cannot be recomputed: a bundle
    does not carry the artifact index.
    """
    m, part, code = b["manifest"], b["partial"], "invalid_historical_partial"
    if not m["partial_scope"]:  # absent, or recorded as the empty string compile was given
        _check(part is None and not m["partial_reason"], code)
        return
    _check(part is not None and digest(part) == m["partial_scope"]
           and all(part[k] == m[k] for k in ("snapshot", "profile", "source", "declared"))
           and part["reason"] == m["partial_reason"] and part["reason"].strip() != ""
           and part["steward"] != m["custodian"]
           and _strictly_sorted(part["omitted"]) and not set(part["omitted"]) & set(m["declared"])
           and _strictly_sorted(part["omitted_occurrences"])
           and bool(part["omitted"] or part["omitted_occurrences"]), code)


def _valid_review_chain(reviews, counted, predecessors_recorded=True):
    """A review below full rests on an approved review of the same artifact."""
    for ref in counted:
        while True:
            review = reviews[ref]
            if review["tier"] not in (MECHANICAL, TARGETED, FULL):
                return False
            if review["tier"] == FULL:
                break
            ref = review["prior"]
            if ref is None:
                return False
            if not predecessors_recorded:
                break
            old = reviews.get(ref)
            if (old is None or old["artifact"] != review["artifact"] or old["disposition"] != "approved"
                    or (review["tier"] == MECHANICAL and review["content"] != old["content"])):
                return False
    return True


def _check_closure(b, active, release_format):
    """Refuse any record the manifest does not reach, directly or transitively.

    `supplementary` is the one designated place for other material. Nothing
    reads it. Records reached only through a digest cannot gain fields unnoticed.
    """
    m = b["manifest"]
    for section, refs in (("proposals", active), ("scopes", active.values()),
                          ("findings", b["snapshot"]["blockers"]),
                          ("artifacts", m["declared"]), ("reviews", m["reviews"])):
        _exact(b[section], refs)
    if release_format != "1":
        _check_evidence_closure(b["independence"], m, b["findings"], release_format)


def _check_evidence_closure(e, m, in_force, release_format):
    reviews = set()
    for ref in m["reviews"]:
        while ref is not None and ref not in reviews:
            reviews.add(ref)
            review = e["reviews"][ref]
            ref = review["prior"] if review["tier"] < FULL else None
    _exact(e["reviews"], reviews)
    _exact(e["cuts"], reviews)
    needed = [e["cuts"][ref] for ref in reviews]
    if release_format == "2a":
        _exact(e["governed"], reviews)
    else:
        chain, head = {}, m["snapshot"]
        while head is not None:
            chain[head] = e["ancestry"][head]
            head = chain[head]["predecessor"]
        _exact(e["ancestry"], chain)
        _exact(e["scopes"], {sid for snap in chain.values() for _, sid in snap["active"]})
        adopted = {h: snap for h, snap in chain.items() if snap["disposition"][:1] == ["adopt"]}
        _exact(e["adoptions"], adopted)
        for h, snap in adopted.items():
            record = e["adoptions"][h]
            _check(set(record["adjudications"]) <= {record["plan"]["scope"], snap["disposition"][2]},
                   "unreferenced_frozen_dependency")
            needed.append(record["cut"] + 1)
        if release_format == "3":
            acts = {h: snap["disposition"] for h, snap in chain.items() if snap["disposition"] and h not in adopted}
            findings, position = e["blocks"]["findings"], {tuple(entry): at for at, entry in enumerate(e["log"])}
            _exact(e["blocks"]["cuts"], acts)
            _exact(findings, {did[1] for did in acts.values()} - set(chain[m["snapshot"]]["blockers"]))
            for h, did in acts.items():
                finding = findings.get(did[1]) or in_force[did[1]]
                needed.append(_block_end(position, e["blocks"]["cuts"][h], _block_entries(did, finding["target"])))
    _check(len(e["log"]) <= max(needed, default=0), "unreferenced_frozen_dependency")
    _exact(e["proposals"], {r for r, _, kind, _ in e["log"] if kind == "authored"})


def _check_rendering_independence(evidence, review_ids, artifacts, release, code):
    """Format 2a recorded what governed each review and nothing about adoptions.

    Its log must still show each recorded decision adopted before the review, and
    what governs in the release snapshot, where it was adopted before a review of
    the artifact, governed that review. A later review had seen all its
    predecessor had.
    """
    history = _History(evidence["log"], evidence["proposals"], code)
    counted = set(review_ids)
    for ref in review_ids:
        while ref is not None:
            review = evidence["reviews"][ref]
            _require(digest(review) == ref and review["disposition"] == "approved")
            cut = evidence["cuts"][ref]
            _require(history.whole(cut))
            governed, artifact = set(evidence["governed"][ref]), artifacts[review["artifact"]]
            _require(all(history.happened(decision, "adopted", cut)
                         and all(history.proposals[decision][k] == artifact[k] for k in ("profile", "source"))
                         for decision in governed))
            current = _governing(release, release["snapshot"], artifact)
            for decision, sid in sorted(current.items()):
                _require(decision in governed
                         or (ref not in counted and not history.happened(decision, "adopted", cut)))
                if decision in governed:
                    _require(history.before(decision, release["scopes"][sid]["reviewer"], "scoped", cut))
            if history.disqualified(review["reviewer"], "rendering_approval", sorted(governed), cut):
                raise Refusal(code)
            prior = review["prior"] if review["tier"] < FULL else None
            if prior is not None:
                _require(evidence["cuts"][prior] <= cut and set(evidence["governed"][prior]) <= governed)
            ref = prior


def _assurance(release_format, expected_manifest, b):
    """What a successful replay does and does not establish (RFD 0002 §8.1)."""
    committed = release_format == "3"
    assurance = {"content_integrity": {
                "status": "matches_expected_manifest_id", "expected_manifest": expected_manifest,
                "release_format": release_format,
                "uncommitted_sections": [] if committed else ["profiles"],
                "unverified_supplementary": sorted(b.get("supplementary", {}))},
            "authenticity": "not_established_no_signatures",
            "approval": {"basis": "recorded_fixture_checks_only",
                         "eligibility": ("recorded_grants_checked_not_authenticated" if committed
                                         else "not_reevaluated_by_replay"),
                         "independence": _INDEPENDENCE_ASSURANCE[release_format],
                         "profile_revisions": "committed" if committed else "not_committed",
                         "real_world_qualification": "not_established"}}
    if b.get("partial") is not None:
        # The bundle carries no artifact index to recompute these from.
        assurance["content_integrity"]["recorded_not_verified"] = ["partial.index", "partial.omitted"]
    return assurance


def replay_frozen(payload, expected_manifest):
    """Verify a frozen manifest and dependencies without a live ledger.

    This reconstructs fixture bytes and reports what was checked. It is content
    integrity against a manifest ID held elsewhere, not authentication, a fresh
    authorization or scholarly approval.
    """
    try:
        b = _parse(payload)
        m = b["manifest"]
        if digest(m) != expected_manifest or digest(b["snapshot"]) != m["snapshot"]:
            raise Refusal("invalid_historical_manifest")
        release_format = _release_format(b)
        if release_format != "1" and ("independence" not in b
                                      or digest(b["independence"]) != m["independence"]):
            raise Refusal("invalid_historical_independence")
        supplementary = {"supplementary": b.get("supplementary", {})}
        _shape({**b, **supplementary}, {**_bundle_shape(release_format), "supplementary": ("map", object)})
        snap, universes = b["snapshot"], b["source_universes"]
        if digest(universes) != snap["source_digest"] or not all(map(_strictly_sorted, universes.values())):
            raise Refusal("invalid_historical_source")
        findings = {}  # only those in force: any other is unreferenced and never consulted
        for fid in snap["blockers"]:
            findings[fid] = b["findings"][fid]
            if digest(findings[fid]) != fid:
                raise Refusal("invalid_historical_finding")
        if release_format != "1":
            try:
                if release_format == "2a":
                    _check_rendering_independence(b["independence"], m["reviews"], b["artifacts"], b,
                                                  "non_independent_historical_review")
                else:
                    # Only declared artifacts: an unreferenced one is never consulted.
                    declared = {a: b["artifacts"][a] for a in m["declared"]}
                    transitions = _check_independence(
                        b["independence"], m["snapshot"], declared,
                        b["partial"]["omitted"] if b["partial"] else (), m["reviews"], universes, findings,
                        "non_independent_historical_review", "non_independent_historical_decision")
            except Refusal:
                raise
            except (KeyError, ValueError, IndexError, StopIteration) as exc:
                raise Refusal("invalid_historical_independence") from exc
        profiles = b["profiles"]
        if (m["profile"] not in profiles or m["source"] not in universes
                or (release_format != "3" and not _strictly_sorted(profiles))
                or not m["declared"] or not _strictly_sorted(m["declared"])):
            raise Refusal("invalid_historical_scope")
        active = dict(snap["active"])
        if len(active) != len(snap["active"]):
            raise Refusal("invalid_historical_policy")
        for r, sid in active.items():
            p, s = b["proposals"][r], b["scopes"][sid]
            if (p["ref"] != r or digest(s) != sid or s["proposal_digest"] != digest(p)
                    or s["source_digest"] != snap["source_digest"] or s["proposal"] != r
                    or s["unresolved"]):
                raise Refusal("invalid_historical_policy")
        if release_format == "3":
            _check_profiles(b, active)
        _check_partial(b)
        if not len(m["declared"]) == len(m["artifacts"]) == len(m["reviews"]):
            raise Refusal("invalid_historical_artifact")
        source = set(universes[m["source"]])
        # What each occurrence is blocked and governed by, indexed once.
        blocked, governing = set(), {}
        for fid in snap["blockers"]:
            f = b["findings"][fid]
            if (f["profile"], f["source"]) == (m["profile"], m["source"]):
                blocked.update(f["occurrences"])
        for r, sid in active.items():
            p, s = b["proposals"][r], b["scopes"][sid]
            if (p["profile"], p["source"]) == (m["profile"], m["source"]):
                ref = (r, digest(p), sid)
                for o in set(s["included"]):
                    governing.setdefault(o, []).append((p["rule"], ref))
        rows, covered = [], set()
        for a, aid, rid in zip(m["declared"], m["artifacts"], m["reviews"]):
            artifact, review = b["artifacts"][a], b["reviews"][rid]
            if (digest(artifact) != aid or artifact["id"] != a or digest(review) != rid
                    or review["artifact"] != a or review["disposition"] != "approved"
                    or (artifact["profile"], artifact["source"]) != (m["profile"], m["source"])):
                raise Refusal("invalid_historical_artifact")
            occurrences = []
            for o in sorted(artifact["occurrences"]):
                if o in covered or o not in source:
                    raise Refusal("invalid_historical_coverage")
                covered.add(o)
                if o in blocked:
                    raise Refusal("invalid_historical_blocker")
                refs = {}
                for rule, ref in governing.get(o, ()):
                    if rule in refs:
                        raise Refusal("invalid_historical_conflict")
                    refs[rule] = ref
                occurrences.append([o, [refs[rule] for rule in sorted(refs)]])
            binding = digest({"artifact": aid, "source_digest": snap["source_digest"], "occurrences": occurrences})
            if review["binding"] != binding:
                raise Refusal("invalid_historical_binding")
            rows.append({"artifact": a, "fixture_content": review["content"], "review": rid})
            if release_format == "3":
                rows[-1].update(_identities(m, binding, aid, review["content"]))
        recorded = release_format != "1"
        chain = b["independence"]["reviews"] if recorded else b["reviews"]
        if not _valid_review_chain(chain, m["reviews"], recorded) or (
                release_format in ("2", "3")
                and not _valid_review_tiers(b["independence"], m["snapshot"], b["artifacts"], m["reviews"],
                                            transitions)):
            raise Refusal("invalid_historical_review")
        omitted = source - covered
        if (not m["partial_scope"] and omitted) or (
                m["partial_scope"] and omitted != set(b["partial"]["omitted_occurrences"])):
            raise Refusal("invalid_historical_coverage")
        _check_closure(b, active, release_format)
        if release_format == "3":
            code = "historical_authority_not_recorded"
            _check_authority(b["independence"], b["artifacts"], b["partial"], transitions.lifted, code)
            # The custodian acts on the released snapshot, whose appointments the profile record holds.
            _check(any((g["actor"], g["role"], g["human"]) == (m["custodian"], "release", True)
                       and m["source"] in g["sources"] for g in profiles[m["profile"]]["grants"]), code)
        return encoded({"kind": "synthetic_rehearsal_only", "manifest": m, "artifacts": rows,
                        "assurance": _assurance(release_format, expected_manifest, b)})
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        if isinstance(exc, Refusal):
            raise
        raise Refusal("invalid_or_missing_frozen_dependency") from exc


def fixture_grants(source):
    profiles = ("P", "Q")
    return (
        Grant("agent", "contributor", profiles, (source,), human=False),
        Grant("agent", "steward", profiles, (source,), human=False),  # cannot adopt, even with this fixture grant
        Grant("steward", "steward", profiles, (source,)),
        Grant("source-reviewer", "source_reviewer", profiles, (source,)),
        Grant("source-reviewer-2", "source_reviewer", profiles, (source,)),
        Grant("source-reviewer-3", "source_reviewer", profiles, (source,)),
        Grant("rendering-reviewer", "rendering_reviewer", profiles, (source,)),
        Grant("release-custodian", "release", profiles, (source,)),
        Grant("q-steward", "steward", ("Q",), (source,)),
    )


def genesis_fixture():
    source = "synthetic-genesis-snapshot"
    occurrences = ("g1", "unrelated")
    artifacts = [Artifact(f"{p}:{o}", p, source, (o,)) for p in ("P", "Q") for o in occurrences]
    return Ledger({source: occurrences}, fixture_grants(source), artifacts), source, occurrences


def divine_name_fixture():
    source = "synthetic-name-snapshot"
    ids = tuple(f"synthetic-{i:04d}" for i in range(1000))
    artifacts = [Artifact(f"{p}:passage-{i:03d}", p, source, ids[4*i:4*i+4])
                 for p in ("P", "Q") for i in range(250)]
    return Ledger({source: ids}, fixture_grants(source), artifacts), source, ids
