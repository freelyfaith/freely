"""Engineering-only reference model for RFD 0002. No actual Scripture or authority."""
from __future__ import annotations

from dataclasses import asdict, dataclass, is_dataclass, replace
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
        self._adjudicators = {}
        self._adopted_authority = {}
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
        if self._states[ref] not in ("proposed", "deferred"):
            raise Refusal("not_proposed")
        parts = [tuple(sorted(x)) for x in (included, excluded, unresolved)]
        ids = [i for part in parts for i in part]
        if len(ids) != len(set(ids)) or set(ids) != set(self.universes[p.source]):
            raise Refusal("incomplete_or_overlapping_scope")
        scope = Scope(ref, p.profile, p.source, *parts, reviewer, digest(p), self.source_digest, replaces)
        before = self._scope_heads.get(ref, ())
        result = self._record_confirmation(self._scopes, self._scope_heads, ref, scope, replaces)
        if before != self._scope_heads[ref]:
            self._scope_authority[ref] = digest((self._scope_authority.get(ref), self._scope_heads[ref], result))
        return result

    def _record_confirmation(self, records, heads, subject, record, replaces):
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
        records[ref] = record
        heads[subject] = next_heads
        self.events.append(("confirm", subject, ref, replaces, next_heads))
        return ref

    def _adjudicate(self, records, heads, subject, selected, expected, reviewer, reason):
        current = heads.get(subject, ())
        if len(current) < 2 or tuple(sorted(expected)) != current or selected not in current:
            raise Refusal("stale_or_invalid_conflict")
        if not reason.strip() or reviewer in {records[r].reviewer for r in current}:
            raise Refusal("independent_adjudication_required")
        heads[subject] = (selected,)
        kind = "scope" if heads is self._scope_heads else "materiality"
        self._adjudicators[(kind, subject)] = reviewer
        self.events.append(("adjudicate", subject, current, selected, reviewer, reason))
        return selected

    def adjudicate_scope(self, ref, selected, expected, reviewer, reason):
        p = self._proposal(ref)
        self._grant(reviewer, "source_reviewer", p.profile, p.source)
        if self._states[ref] not in ("proposed", "deferred"):
            raise Refusal("not_proposed")
        result = self._adjudicate(self._scopes, self._scope_heads, ref, selected, expected, reviewer, reason)
        self._scope_authority[ref] = digest((self._scope_authority[ref], selected, reviewer, reason))
        return result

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
        for o in self.universes[p.source]:
            old_refs = self._resolve(base, p.profile, p.source, o, ignore_blockers=True)
            new_refs = self._resolve(after, p.profile, p.source, o, ignore_blockers=True)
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
        inherited = []
        context = (self.head, self.index, self._scope_authority[ref])
        for judgment_id, judgment in sorted(self._materiality.items()):
            previous = self._plans[judgment.plan]
            if previous.proposal != ref or (previous.base, previous.index, previous.scope_authority) == context:
                continue
            applicable = {a: t for a, t in judgment.tiers if a in affected}
            if applicable:
                inherited.append(judgment_id)
                for a, tier in applicable.items():
                    affected[a] = max(affected[a], tier)
        plan = Impact(self.head, self.index, ref, scope_id, after, digest(p), self._scope_authority[ref],
                      tuple(inherited), tuple((a, self._review_heads.get(a)) for a in sorted(affected)),
                      tuple(delta), tuple(sorted(affected.items())))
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
        return self._record_confirmation(self._materiality, self._materiality_heads,
                                         plan_id, judgment, replaces)

    def adjudicate_materiality(self, plan_id, selected, expected, reviewer, reason):
        if plan_id not in self._plans or selected not in self._materiality:
            raise Refusal("unknown_plan_or_judgment")
        p = self._proposal(self._plans[plan_id].proposal)
        self._grant(reviewer, "source_reviewer", p.profile, p.source)
        if self._states[p.ref] not in ("proposed", "deferred"):
            raise Refusal("not_proposed")
        # Adjudicate an exact historical conflict even when its plan is stale;
        # this resolves evidence, never authorizes adoption of that old plan.
        tiers = dict(self._materiality[selected].tiers)
        if any(tiers.get(a, 0) < t for r in self._materiality_heads.get(plan_id, ())
               for a, t in self._materiality[r].tiers):
            raise Refusal("invalid_tier_downgrade_or_coverage")
        return self._adjudicate(self._materiality, self._materiality_heads, plan_id,
                                selected, expected, reviewer, reason)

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
        source_authorities = {m.reviewer, self._scopes[plan.scope].reviewer,
                              self._adjudicators.get(("scope", p.ref)),
                              self._adjudicators.get(("materiality", plan_id))}
        if steward in source_authorities:
            raise Refusal("independent_materiality_required")
        self._require_current_plan(plan, plan_id)
        # Replanning must not allow an unresolved prior materiality conflict
        # on the same proposal to disappear. Historical conflicts can be
        # independently adjudicated without making their old plans adoptable.
        if any(len(heads) > 1 for previous_id, heads in self._materiality_heads.items()
               if self._plans[previous_id].proposal == p.ref):
            raise Refusal("conflicting_prior_materiality")
        q = self._questions.get(inquiry) if inquiry else None
        if p.supersedes and (q is None or q.target != p.supersedes or q.state != "accepted"):
            raise Refusal("accepted_reconsideration_required")
        if not p.supersedes and inquiry:
            raise Refusal("inquiry_mismatch")
        before = self.head
        self.head = self._save_snapshot(replace(plan.successor, disposition=(
            "adopt", plan_id, materiality_id, steward, inquiry or "")))
        self._states[p.ref] = "adopted"
        self._adopted_authority[p.ref] = tuple(sorted(x for x in source_authorities if x))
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
            if any(self._findings[f].target == q.target for f in self._snapshots[self.head].blockers):
                raise Refusal("unresolved_blocking_finding")
            self._grant(source_reviewer, "source_reviewer", p.profile, p.source)
            if source_reviewer == actor:
                raise Refusal("independent_retention_review_required")
        self._questions[question_id] = Question(q.id, q.target, q.actor, q.reason, decision)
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
        self._advance_block_state(replace(snap, blockers=tuple(sorted((*snap.blockers, finding_id)))),
                                  "block", finding_id, reviewer)
        return finding_id

    def _advance_block_state(self, snap, action, finding_id, actor, reviewer="", reason=""):
        before = self.head
        # State transitions with no policy-plan change still have an ancestry link.
        # A return to an earlier effective set must not erase intervening history.
        self.head = self._save_snapshot(replace(snap, predecessor=before, disposition=(action, finding_id, actor, reviewer, reason)))
        self._transitions[self.head] = (before, None, None)
        self.events.append((action, finding_id, actor, before, self.head))

    def resolve_block(self, finding_id, steward, reviewer, reason, expected, disposition="retained"):
        self._check_head(expected)
        snap = self._snapshots[self.head]
        if finding_id not in snap.blockers or not reason.strip():
            raise Refusal("inactive_blocking_finding")
        f = self._findings[finding_id]
        self._grant(steward, "steward", f.profile, f.source)
        self._grant(reviewer, "source_reviewer", f.profile, f.source)
        if reviewer in (steward, f.reviewer):
            raise Refusal("independent_block_review_required")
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
                matches = [r for r in active if self._proposal(r).supersedes == f.target]
                if not matches:
                    raise Refusal("missing_successor")
                if not set(f.occurrences) <= set(self._scopes[active[matches[0]]].included):
                    raise Refusal("successor_does_not_cover_block")
            successor = replace(snap, blockers=tuple(x for x in snap.blockers if x != finding_id))
        else:
            raise Refusal("invalid_block_disposition")
        self._advance_block_state(successor, disposition, finding_id, steward, reviewer, reason)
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
        if disposition == "approved":
            refs = {r for o in a.occurrences for r in self._resolve(
                self._snapshots[self.head], a.profile, a.source, o)}
            authorities = {who for ref in refs for who in self._adopted_authority[ref]}
            authorities.update(who for _, plan, _ in transitions if plan
                               for who in self._adopted_authority[self._plans[plan].proposal])
            if reviewer in authorities:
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
        self._review_heads[a.id] = ref
        self.events.append(("qualify", a.id, ref, reviewer, tier, disposition))
        return ref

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
        manifest = Manifest(self.head, profile, source, selected, tuple(approvals[x] for x in selected),
                            partial_reason, tuple(digest(self._artifact(x)) for x in selected),
                            custodian, partial_scope)
        ref = digest(manifest)
        # Frozen bundle is captured at authorization; replay never consults live heads.
        snapshot = self._snapshots[self.head]
        bundle = {"manifest": asdict(manifest), "source_universes": self.universes,
                  "profiles": sorted(self.profiles), "snapshot": asdict(snapshot),
                  "proposals": {r: asdict(self._proposal(r)) for r, _ in snapshot.active},
                  "scopes": {sid: asdict(self._scopes[sid]) for _, sid in snapshot.active},
                  "findings": {fid: asdict(self._findings[fid]) for fid in snapshot.blockers},
                  "artifacts": {a: asdict(self._artifact(a)) for a in selected},
                  "reviews": {rid: asdict(self._reviews[rid]) for rid in manifest.reviews},
                  "partial": asdict(self._partial_scopes[partial_scope]) if partial_scope else None}
        frozen = encoded(bundle)
        replay_frozen(frozen, ref)  # Validate before recording authorization.
        self._manifests[ref] = manifest
        self._frozen[ref] = frozen
        self.events.append(("release_fixture", ref, custodian))
        return ref

    def export_release(self, manifest_id):
        if manifest_id not in self._frozen:
            raise Refusal("unknown_or_invalid_manifest")
        return self._frozen[manifest_id]

    def replay(self, manifest_id):
        return replay_frozen(self.export_release(manifest_id), manifest_id)


def replay_frozen(payload, expected_manifest):
    """Verify a frozen manifest and dependencies without a live ledger.

    This reconstructs fixture bytes, not authentication or a fresh authorization.
    """
    try:
        b = json.loads(payload)
        m = b["manifest"]
        if digest(m) != expected_manifest or digest(b["snapshot"]) != m["snapshot"]:
            raise Refusal("invalid_historical_manifest")
        snap = b["snapshot"]
        if digest(b["source_universes"]) != snap["source_digest"]:
            raise Refusal("invalid_historical_source")
        if m["profile"] not in b["profiles"] or m["source"] not in b["source_universes"]:
            raise Refusal("invalid_historical_scope")
        active = dict(snap["active"])
        for r, sid in active.items():
            p, s = b["proposals"][r], b["scopes"][sid]
            if (p["ref"] != r or digest(s) != sid or s["proposal_digest"] != digest(p)
                    or s["source_digest"] != snap["source_digest"] or s["proposal"] != r
                    or s["unresolved"]):
                raise Refusal("invalid_historical_policy")
        for fid in snap["blockers"]:
            if digest(b["findings"][fid]) != fid:
                raise Refusal("invalid_historical_finding")
        if m["partial_scope"]:
            part = b["partial"]
            if digest(part) != m["partial_scope"] or part["declared"] != m["declared"] or part["snapshot"] != m["snapshot"]:
                raise Refusal("invalid_historical_partial")
        elif b["partial"] is not None:
            raise Refusal("invalid_historical_partial")
        rows, covered = [], set()
        for a, aid, rid in zip(m["declared"], m["artifacts"], m["reviews"], strict=True):
            artifact, review = b["artifacts"][a], b["reviews"][rid]
            if (digest(artifact) != aid or artifact["id"] != a or digest(review) != rid
                    or review["artifact"] != a or review["disposition"] != "approved"
                    or (artifact["profile"], artifact["source"]) != (m["profile"], m["source"])):
                raise Refusal("invalid_historical_artifact")
            occurrences = []
            for o in sorted(artifact["occurrences"]):
                if o in covered or o not in b["source_universes"][m["source"]]:
                    raise Refusal("invalid_historical_coverage")
                covered.add(o)
                refs = {}
                for fid in snap["blockers"]:
                    f = b["findings"][fid]
                    if (f["profile"], f["source"]) == (m["profile"], m["source"]) and o in f["occurrences"]:
                        raise Refusal("invalid_historical_blocker")
                for r, sid in active.items():
                    p, s = b["proposals"][r], b["scopes"][sid]
                    if (p["profile"], p["source"]) != (m["profile"], m["source"]) or o not in s["included"]:
                        continue
                    if p["rule"] in refs:
                        raise Refusal("invalid_historical_conflict")
                    refs[p["rule"]] = (r, digest(p), sid)
                occurrences.append([o, [refs[rule] for rule in sorted(refs)]])
            binding = digest({"artifact": aid, "source_digest": snap["source_digest"], "occurrences": occurrences})
            if review["binding"] != binding:
                raise Refusal("invalid_historical_binding")
            rows.append({"artifact": a, "fixture_content": review["content"], "review": rid})
        omitted = set(b["source_universes"][m["source"]]) - covered
        if (not m["partial_scope"] and omitted) or (m["partial_scope"] and omitted != set(b["partial"]["omitted_occurrences"])):
            raise Refusal("invalid_historical_coverage")
        return encoded({"kind": "synthetic_rehearsal_only", "manifest": m, "artifacts": rows})
    except (KeyError, TypeError, ValueError) as exc:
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
