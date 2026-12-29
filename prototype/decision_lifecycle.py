"""Engineering-only reference model for RFD 0002. No actual Scripture or authority."""
from __future__ import annotations

from dataclasses import asdict, dataclass, is_dataclass
from hashlib import sha256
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


@dataclass(frozen=True)
class Scope:
    proposal: str
    profile: str
    source: str
    included: tuple[str, ...]
    excluded: tuple[str, ...]
    unresolved: tuple[str, ...]
    reviewer: str


@dataclass(frozen=True)
class Snapshot:
    active: tuple[tuple[str, str], ...]  # (proposal ref, scope digest)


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
    # occurrence, old refs, new refs; all are scoped by proposal profile/source
    delta: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...]
    # artifact id, minimum tier; deduplicated
    affected: tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class Materiality:
    plan: str
    reviewer: str
    tiers: tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class Review:
    artifact: str
    content: str
    binding: str
    reviewer: str
    tier: int
    prior: str | None = None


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


class Ledger:
    """In-memory fixture ledger; objects are frozen. No persistent transaction/auth layer."""

    def __init__(self, universes, grants, artifacts):
        self.universes = {s: tuple(sorted(ids)) for s, ids in universes.items()}
        self.grants = tuple(grants)
        self.artifacts = {}
        self._proposals = {}
        self._states = {}
        self._scopes = {}
        self._questions = {}
        self._reviews = {}
        self._plans = {}
        self._materiality = {}
        self._manifests = {}
        self._transitions = {}
        self.events = []  # fixture audit summary, not a production append-only event store
        self._snapshots = {}
        self.head = self._save_snapshot(Snapshot(()))
        for a in artifacts:
            self.register_artifact(a)

    def _save_snapshot(self, snap):
        ref = digest(snap)
        self._snapshots[ref] = snap
        return ref

    def _grant(self, actor, role, profile, source, human=True):
        if not any(g.actor == actor and g.role == role and profile in g.profiles
                   and source in g.sources and (g.human or not human) for g in self.grants):
            raise Refusal("unauthorized:" + role)

    def _proposal(self, ref):
        if ref not in self._proposals:
            raise Refusal("unknown_proposal")
        return self._proposals[ref]

    def _artifact(self, ref):
        if ref not in self.artifacts:
            raise Refusal("unknown_artifact")
        return self.artifacts[ref]

    def register_artifact(self, artifact):
        if artifact.id in self.artifacts:
            raise Refusal("artifact_identity_already_exists")
        if not artifact.occurrences or len(set(artifact.occurrences)) != len(artifact.occurrences):
            raise Refusal("invalid_artifact_scope")
        if not set(artifact.occurrences) <= set(self.universes.get(artifact.source, ())):
            raise Refusal("invalid_artifact_scope")
        self.artifacts[artifact.id] = artifact

    @property
    def index(self):
        return digest([asdict(a) for a in sorted(self.artifacts.values(), key=lambda a: a.id)])

    def propose(self, proposal):
        self._grant(proposal.author, "contributor", proposal.profile, proposal.source, human=False)
        if proposal.ref in self._proposals:
            raise Refusal("immutable_proposal")
        if proposal.source not in self.universes or not proposal.rule or not proposal.value:
            raise Refusal("invalid_proposal")
        self._proposals[proposal.ref] = proposal
        self._states[proposal.ref] = "proposed"
        self.events.append(("propose", proposal.ref, digest(proposal)))

    def dispose(self, ref, actor, state, reason):
        p = self._proposal(ref)
        self._grant(actor, "steward", p.profile, p.source)
        if self._states[ref] not in ("proposed", "deferred") or state not in ("rejected", "deferred") or not reason:
            raise Refusal("invalid_disposition")
        self._states[ref] = state
        self.events.append((state, ref, actor, reason))

    def confirm_scope(self, ref, included, excluded, unresolved, reviewer):
        p = self._proposal(ref)
        self._grant(reviewer, "source_reviewer", p.profile, p.source)
        if self._states[ref] not in ("proposed", "deferred"):
            raise Refusal("not_proposed")
        parts = [tuple(sorted(x)) for x in (included, excluded, unresolved)]
        ids = [i for part in parts for i in part]
        if len(ids) != len(set(ids)) or set(ids) != set(self.universes[p.source]):
            raise Refusal("incomplete_or_overlapping_scope")
        scope = Scope(ref, p.profile, p.source, *parts, reviewer)
        self._scopes[digest(scope)] = scope
        return digest(scope)

    def _resolve(self, snap, profile, source, occurrence, rule=None):
        if occurrence not in self.universes.get(source, ()):
            raise Refusal("unknown_occurrence")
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

    def _binding(self, snap, artifact):
        return digest({"artifact": artifact.id, "profile": artifact.profile,
                       "source": artifact.source, "occurrences": [
                           [o, self._resolve(snap, artifact.profile, artifact.source, o)]
                           for o in sorted(artifact.occurrences)
                       ]})

    def _check_head(self, expected):
        if expected != self.head:
            raise Refusal("stale_governance")

    def preview_impact(self, ref, scope_id, expected_head):
        self._check_head(expected_head)
        p = self._proposal(ref)
        if self._states[ref] not in ("proposed", "deferred"):
            raise Refusal("not_proposed")
        s = self._scopes.get(scope_id)
        if not s or s.proposal != ref:
            raise Refusal("scope_proposal_mismatch")
        if s.unresolved:
            raise Refusal("unresolved_scope")
        base = self._snapshots[self.head]
        active = dict(base.active)
        if p.supersedes:
            old = self._proposal(p.supersedes)
            if p.supersedes not in active or (old.profile, old.source, old.rule) != (p.profile, p.source, p.rule):
                raise Refusal("invalid_supersession")
            del active[p.supersedes]
        active[ref] = scope_id
        after = Snapshot(tuple(sorted(active.items())))
        delta, per_occurrence = [], {}
        for o in self.universes[p.source]:
            old_refs = self._resolve(base, p.profile, p.source, o)
            new_refs = self._resolve(after, p.profile, p.source, o)
            if old_refs == new_refs:
                continue
            delta.append((o, old_refs, new_refs))
            old_rules = {self._proposal(r).rule: self._proposal(r).value for r in old_refs}
            new_rules = {self._proposal(r).rule: self._proposal(r).value for r in new_refs}
            if p.material or old_rules.keys() != new_rules.keys():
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
        plan = Impact(self.head, self.index, ref, scope_id, after, tuple(delta), tuple(sorted(affected.items())))
        self._plans[digest(plan)] = plan
        return plan

    def confirm_materiality(self, plan_id, reviewer, tiers=None):
        if plan_id not in self._plans:
            raise Refusal("unknown_plan")
        plan = self._plans[plan_id]
        p = self._proposal(plan.proposal)
        self._grant(reviewer, "source_reviewer", p.profile, p.source)
        minimum = dict(plan.affected)
        confirmed = dict(minimum if tiers is None else tiers)
        if confirmed.keys() != minimum.keys() or any(confirmed[k] not in (MECHANICAL, TARGETED, FULL)
                                                   or confirmed[k] < minimum[k] for k in minimum):
            raise Refusal("invalid_tier_downgrade_or_coverage")
        judgment = Materiality(plan_id, reviewer, tuple(sorted(confirmed.items())))
        self._materiality[digest(judgment)] = judgment
        return digest(judgment)

    def adopt(self, plan_id, materiality_id, steward, expected, inquiry=None):
        self._check_head(expected)
        plan = self._plans.get(plan_id)
        m = self._materiality.get(materiality_id)
        if plan is None or m is None or m.plan != plan_id:
            raise Refusal("missing_bound_materiality")
        p = self._proposal(plan.proposal)
        self._grant(steward, "steward", p.profile, p.source)
        if steward == m.reviewer:
            raise Refusal("independent_materiality_required")
        if plan.base != self.head or plan.index != self.index:
            raise Refusal("stale_impact_plan")
        if digest(self.preview_impact(plan.proposal, plan.scope, expected)) != plan_id:
            raise Refusal("stale_impact_plan")
        q = self._questions.get(inquiry) if inquiry else None
        if p.supersedes and (q is None or q.target != p.supersedes or q.state != "accepted"):
            raise Refusal("accepted_reconsideration_required")
        if not p.supersedes and inquiry:
            raise Refusal("inquiry_mismatch")
        before = self.head
        self.head = self._save_snapshot(plan.successor)
        self._states[p.ref] = "adopted"
        if p.supersedes:
            self._states[p.supersedes] = "superseded"
            self._questions[inquiry] = Question(q.id, q.target, q.actor, q.reason, "superseded")
        self._transitions[self.head] = (before, plan_id, materiality_id)
        self.events.append(("adopt", p.ref, steward, before, self.head, plan_id, materiality_id))
        return self.head

    def request(self, question_id, ref, reason, actor):
        p = self._proposal(ref)
        self._grant(actor, "contributor", p.profile, p.source, human=False)
        if ref not in dict(self._snapshots[self.head].active) or not reason or question_id in self._questions:
            raise Refusal("invalid_reconsideration")
        if any(q.target == ref and q.state in ("open", "accepted") for q in self._questions.values()):
            raise Refusal("duplicate_reconsideration")
        self._questions[question_id] = Question(question_id, ref, actor, reason)
        self.events.append(("request", question_id, ref, actor))
        return question_id

    def consider(self, question_id, actor, decision, reason, source_reviewer=None):
        q = self._questions.get(question_id)
        if not q:
            raise Refusal("unknown_inquiry")
        p = self._proposal(q.target)
        self._grant(actor, "steward", p.profile, p.source)
        if not reason or not ((q.state == "open" and decision in ("accepted", "declined"))
                              or (q.state == "accepted" and decision == "retained")):
            raise Refusal("invalid_inquiry_transition")
        if q.target not in dict(self._snapshots[self.head].active):
            raise Refusal("inactive_target")
        if decision == "retained":
            self._grant(source_reviewer, "source_reviewer", p.profile, p.source)
            if source_reviewer == actor:
                raise Refusal("independent_retention_review_required")
        self._questions[question_id] = Question(q.id, q.target, q.actor, q.reason, decision)
        self.events.append((decision, question_id, actor, reason, source_reviewer))

    def _minimum(self, artifact):
        # A binding may be stale across multiple changes. This fixture model
        # only permits targeted/carry-forward against the immediate predecessor;
        # otherwise require full review, never blindly reuse the latest tier.
        if self.head not in self._transitions:
            return FULL, None
        previous, plan_id, judgment_id = self._transitions[self.head]
        min_tier = dict(self._materiality[judgment_id].tiers).get(artifact.id, FULL)
        return min_tier, previous

    def qualify(self, artifact_id, content, reviewer, expected, tier=FULL, prior=None):
        self._check_head(expected)
        a = self._artifact(artifact_id)
        self._grant(reviewer, "rendering_reviewer", a.profile, a.source)
        if not content or tier not in (MECHANICAL, TARGETED, FULL):
            raise Refusal("invalid_review_tier_or_content")
        current = self._binding(self._snapshots[self.head], a)
        minimum, previous = self._minimum(a)
        old = self._reviews.get(prior)
        if tier < FULL:
            if not previous or not old or old.artifact != a.id or old.binding != self._binding(self._snapshots[previous], a):
                raise Refusal("missing_valid_predecessor_review")
            if tier < minimum:
                raise Refusal("review_tier_downgrade")
            if tier == MECHANICAL and (content != old.content or minimum != MECHANICAL):
                raise Refusal("changed_content_cannot_carry_forward")
        review = Review(a.id, content, current, reviewer, tier, prior)
        ref = digest(review)
        self._reviews[ref] = review
        self.events.append(("qualify", a.id, ref, reviewer, tier))
        return ref

    def compile_candidate(self, expected, profile, source, declared, review_refs, custodian, partial_reason=None):
        self._check_head(expected)
        self._grant(custodian, "release", profile, source)
        expected_artifacts = {a.id for a in self.artifacts.values() if (a.profile, a.source) == (profile, source)}
        selected = tuple(sorted(declared))
        if not selected or len(selected) != len(set(selected)) or not set(selected) <= expected_artifacts:
            raise Refusal("invalid_release_scope")
        if set(selected) != expected_artifacts and not partial_reason:
            raise Refusal("implicit_omission")
        if not partial_reason:
            covered = {i for a in selected for i in self._artifact(a).occurrences}
            if covered != set(self.universes.get(source, ())):
                raise Refusal("incomplete_declared_source_coverage")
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
        manifest = Manifest(self.head, profile, source, selected, tuple(approvals[x] for x in selected), partial_reason)
        ref = digest(manifest)
        self._manifests[ref] = manifest
        self.events.append(("release_fixture", ref, custodian))
        return ref

    def replay(self, manifest_id):
        manifest = self._manifests.get(manifest_id)
        if not manifest or digest(manifest) != manifest_id:
            raise Refusal("unknown_or_invalid_manifest")
        snapshot = self._snapshots[manifest.snapshot]
        rows = []
        for a, review_ref in zip(manifest.declared, manifest.reviews, strict=True):
            review = self._reviews[review_ref]
            if digest(review) != review_ref or review.artifact != a or review.binding != self._binding(snapshot, self._artifact(a)):
                raise Refusal("invalid_historical_binding")
            rows.append({"artifact": a, "fixture_content": review.content, "review": review_ref})
        return encoded({"kind": "synthetic_rehearsal_only", "manifest": asdict(manifest), "artifacts": rows})


def fixture_grants(source):
    profiles = ("P", "Q")
    return (
        Grant("agent", "contributor", profiles, (source,), human=False),
        Grant("agent", "steward", profiles, (source,), human=False),  # cannot adopt, even with this fixture grant
        Grant("steward", "steward", profiles, (source,)),
        Grant("source-reviewer", "source_reviewer", profiles, (source,)),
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
