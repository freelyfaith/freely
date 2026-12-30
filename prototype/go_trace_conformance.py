"""Export call-by-call traces of the Python reference Ledger for Go replay.

The reference is instrumented from outside (class attributes are wrapped at
runtime; the source file is not edited). Every ledger built by the existing
unittest scenarios and by the adversarial scripts below yields one trace:
constructor inputs, then each outermost public call with its arguments, its
result digest or refusal code, and a digest of the canonical state afterwards.
Nested internal calls are not recorded. Synthetic identifiers only; no actual
reviewer, approval or Scripture content. Python stays the oracle.
"""
from dataclasses import asdict, is_dataclass
import functools
import inspect
import io
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True

from prototype.decision_lifecycle import (  # noqa: E402
    Artifact, FULL, Grant, Ledger, MECHANICAL, Proposal, Refusal, TARGETED,
    digest, fixture_grants, genesis_fixture,
)

KIND = "synthetic-python-go-trace-v1"
SOURCE = "synthetic-genesis-snapshot"
IDS = ("g1", "unrelated")


def plain(value):
    if is_dataclass(value):
        return plain(asdict(value))
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (set, frozenset)):
        return [plain(v) for v in sorted(value)]
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if isinstance(value, bytes):
        return value.decode("ascii")
    return value


def materialized(value):
    """One-shot and view iterables are consumed once, so keep a list instead."""
    if isinstance(value, (str, bytes, dict, list, tuple, set, frozenset)) or is_dataclass(value):
        return value
    return list(value) if hasattr(value, "__iter__") else value


def state(ledger):
    """Canonical observable state. Mirrored exactly by Go's Ledger.StateDigest."""
    adjudicators = {"scope": {}, "materiality": {}}
    for (kind, subject), reviewer in ledger._adjudicators.items():
        adjudicators[kind][subject] = reviewer
    records = {name: sorted(getattr(ledger, "_" + name)) for name in (
        "proposals", "scopes", "plans", "materiality", "snapshots", "reviews",
        "findings", "partial_scopes", "manifests")}
    return plain({
        "head": ledger.head, "index": ledger.index,
        "artifacts": sorted(ledger.artifacts), "records": records,
        "states": ledger._states, "scope_heads": ledger._scope_heads,
        "scope_authority": ledger._scope_authority,
        "materiality_heads": ledger._materiality_heads,
        "review_heads": ledger._review_heads, "adjudicators": adjudicators,
        "adopted_authority": ledger._adopted_authority,
        "transitions": ledger._transitions, "questions": ledger._questions,
        "observations": ledger._observations,
        "observation_ids": ledger._observation_ids,
        "blockers": ledger._snapshots[ledger.head].blockers,
    })


class Recorder:
    def __init__(self):
        self.traces = []
        self.label = ""
        self.counts = {}
        self.ledgers = {}  # id -> (ledger, trace); holding the ledger prevents id reuse
        self.depth = 0
        self.originals = {}

    def new_trace(self):
        self.counts[self.label] = self.counts.get(self.label, 0) + 1
        trace = {"name": f"{self.label}#{self.counts[self.label]}", "steps": []}
        self.traces.append(trace)
        return trace

    def __enter__(self):
        names = [n for n, f in vars(Ledger).items() if not n.startswith("_") and inspect.isfunction(f)]
        for name in names + ["__init__"]:
            self.originals[name] = getattr(Ledger, name)
            setattr(Ledger, name, self.wrap_init() if name == "__init__" else self.wrap(name))
        return self

    def __exit__(self, *exc):
        for name, fn in self.originals.items():
            setattr(Ledger, name, fn)

    def wrap_init(self):
        original = self.originals["__init__"]

        @functools.wraps(original)
        def init(ledger, universes, grants, artifacts):
            if self.depth:
                return original(ledger, universes, grants, artifacts)
            universes = {s: list(ids) for s, ids in universes.items()}
            grants, artifacts = list(grants), list(artifacts)
            trace = self.new_trace()
            trace["constructor"] = plain({"universes": universes, "grants": grants, "artifacts": artifacts})
            self.depth += 1
            try:
                original(ledger, universes, grants, artifacts)
            except Refusal as e:
                trace["refusal"] = str(e)
                raise
            finally:
                self.depth -= 1
            trace["state"] = digest(state(ledger))
            self.ledgers[id(ledger)] = (ledger, trace)

        return init

    def wrap(self, name):
        original = self.originals[name]
        signature = inspect.signature(original)

        @functools.wraps(original)
        def method(ledger, *args, **kwargs):
            if self.depth:
                return original(ledger, *args, **kwargs)
            _, trace = self.ledgers[id(ledger)]
            bound = signature.bind(ledger, *args, **kwargs)
            bound.apply_defaults()
            for key in list(bound.arguments)[1:]:
                bound.arguments[key] = materialized(bound.arguments[key])
            call = {k: v for k, v in list(bound.arguments.items())[1:]}
            if isinstance(call.get("tiers"), (list, tuple)):
                call["tiers"] = dict(call["tiers"])
            step = {"op": name, "args": plain(call)}
            before = digest(state(ledger))
            self.depth += 1
            try:
                result = original(*bound.args, **bound.kwargs)
            except Refusal as e:
                step["refusal"] = str(e)
                step["state"] = digest(state(ledger))
                trace["steps"].append(step)
                if step["state"] != before:
                    raise AssertionError(f"reference mutated state on refusal: {trace['name']} {name} {e}")
                raise
            finally:
                self.depth -= 1
            step["result"] = digest(plain(result))
            step["state"] = digest(state(ledger))
            trace["steps"].append(step)
            return result

        return method


# --- adversarial scripts -----------------------------------------------------
# Each script asserts the reference's refusal code, so a wrong assumption about
# the oracle fails the export instead of silently producing a weaker trace.

def refuses(code, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except Refusal as e:
        if str(e) != code:
            raise AssertionError(f"expected {code}, reference said {e}") from e
        return
    raise AssertionError(f"expected {code}, reference accepted the call")


def world(extra=()):
    artifacts = [Artifact(f"{p}:{o}", p, SOURCE, (o,)) for p in ("P", "Q") for o in IDS]
    return Ledger({SOURCE: IDS}, (*fixture_grants(SOURCE), *extra), artifacts)


def grant(actor, role, human=True, profiles=("P", "Q")):
    return Grant(actor, role, profiles, (SOURCE,), human)


def proposal(ref, value="A", parent=None, rule="phrase", profile="P", material=False):
    return Proposal(ref, profile, SOURCE, rule, value, "synthetic " + ref, parent, material=material)


def scope(l, ref, included=("g1",), reviewer="source-reviewer", replaces=None, unresolved=()):
    excluded = [o for o in IDS if o not in included and o not in unresolved]
    return l.confirm_scope(ref, list(included), excluded, list(unresolved), reviewer, replaces)


def planned(l, p, included=("g1",)):
    l.propose(p)
    sid = scope(l, p.ref, included)
    plan = l.preview_impact(p.ref, sid, l.head)
    return sid, plan, digest(plan)


def adopt(l, p, included=("g1",), inquiry=None):
    _, _, plan = planned(l, p, included)
    m = l.confirm_materiality(plan, "source-reviewer")
    l.adopt(plan, m, "steward", l.head, inquiry)
    return plan, m


def inquiry(l, target, ident="q1"):
    l.request(ident, target, "synthetic reopening " + ident, "agent")
    l.consider(ident, "steward", "accepted", "synthetic acceptance")
    return ident


def based():
    l = world()
    adopt(l, proposal("D@1"))
    return l


def stale_head():
    l = world()
    old = l.head
    _, plan, plan_id = planned(l, proposal("D@1"))
    m = l.confirm_materiality(plan_id, "source-reviewer")
    l.adopt(plan_id, m, "steward", old)
    refuses("stale_governance", l.adopt, plan_id, m, "steward", old)
    refuses("stale_governance", l.preview_impact, "D@1", plan.scope, old)
    refuses("stale_governance", l.resolve_current, old, "P", SOURCE, "g1")
    refuses("stale_governance", l.assignment, old, "P", SOURCE, "g1")
    refuses("unknown_snapshot", l.resolve, "not-a-snapshot", "P", SOURCE, "g1")
    l.resolve(old, "P", SOURCE, "g1")
    l.assignment(l.head, "P", SOURCE, "g1")
    refuses("stale_impact_plan", l.adopt, plan_id, m, "steward", l.head)
    refuses("stale_impact_plan", l.confirm_materiality, plan_id, "source-reviewer-2")
    l.impact_report(plan_id)
    l.impact_report(plan_id, m)


def stale_artifact_index():
    l = world()
    _, plan, plan_id = planned(l, proposal("D@1"))
    m = l.confirm_materiality(plan_id, "source-reviewer")
    l.impact_report(plan_id, m)
    l.register_artifact(Artifact("P:more", "P", SOURCE, ("g1",)))
    refuses("stale_impact_plan", l.adopt, plan_id, m, "steward", l.head)
    refuses("stale_impact_plan", l.confirm_materiality, plan_id, "source-reviewer")
    l.impact_report(plan_id, m)
    fresh = digest(l.preview_impact("D@1", plan.scope, l.head))
    l.adopt(fresh, l.confirm_materiality(fresh, "source-reviewer"), "steward", l.head)


def superseded_confirmation():
    l = world()
    l.propose(proposal("D@1"))
    s1 = scope(l, "D@1")
    assert scope(l, "D@1") == s1  # identical resubmission of the current record
    s2 = scope(l, "D@1", IDS, replaces=s1)
    refuses("superseded_confirmation", scope, l, "D@1")
    plan = digest(l.preview_impact("D@1", s2, l.head))
    refuses("stale_scope", l.preview_impact, "D@1", s1, l.head)
    m1 = l.confirm_materiality(plan, "source-reviewer")
    m2 = l.confirm_materiality(plan, "source-reviewer", {"P:g1": FULL, "P:unrelated": FULL}, m1)
    refuses("superseded_confirmation", l.confirm_materiality, plan, "source-reviewer")
    refuses("stale_materiality", l.adopt, plan, m1, "steward", l.head)
    refuses("stale_materiality", l.impact_report, plan, m1)
    l.adopt(plan, m2, "steward", l.head)


def different_reviewer_replacement():
    l = world()
    l.propose(proposal("D@1"))
    s1 = scope(l, "D@1")
    for replaces in (s1, "", "unknown-record"):
        refuses("stale_or_unauthorized_replacement", scope, l, "D@1", IDS, "source-reviewer-2", replaces)
    plan = digest(l.preview_impact("D@1", s1, l.head))
    m1 = l.confirm_materiality(plan, "source-reviewer")
    for replaces in (m1, "", "unknown-record"):
        refuses("stale_or_unauthorized_replacement", l.confirm_materiality, plan,
                "source-reviewer-2", None, replaces)
    l.confirm_materiality(plan, "source-reviewer-2", {"P:g1": FULL})
    refuses("stale_or_unauthorized_replacement", l.confirm_materiality, plan,
            "source-reviewer", {"P:g1": FULL}, m1)
    scope(l, "D@1", IDS, "source-reviewer-2")
    refuses("stale_or_unauthorized_replacement", scope, l, "D@1", (), "source-reviewer", s1)


def scope_adjudication():
    l = world((grant("source-reviewer-4", "source_reviewer"),))
    l.propose(proposal("D@1"))
    a = scope(l, "D@1")
    refuses("stale_or_invalid_conflict", l.adjudicate_scope, "D@1", a, [a], "source-reviewer-3", "r")
    b = scope(l, "D@1", IDS, "source-reviewer-2")
    refuses("conflicting_scope", l.preview_impact, "D@1", a, l.head)
    for involved in ("source-reviewer", "source-reviewer-2"):
        refuses("independent_adjudication_required", l.adjudicate_scope, "D@1", a, [a, b], involved, "r")
    refuses("independent_adjudication_required", l.adjudicate_scope, "D@1", a, [a, b], "source-reviewer-3", " ")
    refuses("unauthorized:source_reviewer", l.adjudicate_scope, "D@1", a, [a, b], "steward", "r")
    c = scope(l, "D@1", (), "source-reviewer-3")
    refuses("stale_or_invalid_conflict", l.adjudicate_scope, "D@1", a, [a, b], "source-reviewer-4", "r")
    refuses("stale_or_invalid_conflict", l.adjudicate_scope, "D@1", a, [a, b, c, c], "source-reviewer-4", "r")
    refuses("stale_or_invalid_conflict", l.adjudicate_scope, "D@1", "other", [c, b, a], "source-reviewer-4", "r")
    l.adjudicate_scope("D@1", a, [c, b, a], "source-reviewer-4", "synthetic resolution")
    refuses("stale_or_invalid_conflict", l.adjudicate_scope, "D@1", a, [a, b, c], "source-reviewer-4", "r")
    refuses("superseded_confirmation", scope, l, "D@1", IDS, "source-reviewer-2")
    refuses("unknown_proposal", l.adjudicate_scope, "absent", a, [a, b], "source-reviewer-4", "r")
    l.preview_impact("D@1", a, l.head)


def materiality_adjudication():
    l = world()
    _, _, plan = planned(l, proposal("D@1"))
    low = l.confirm_materiality(plan, "source-reviewer")
    high = l.confirm_materiality(plan, "source-reviewer-2", {"P:g1": FULL})
    both = [low, high]
    refuses("conflicting_materiality", l.adopt, plan, low, "steward", l.head)
    refuses("conflicting_materiality", l.impact_report, plan, high)
    for involved in ("source-reviewer", "source-reviewer-2"):
        refuses("independent_adjudication_required", l.adjudicate_materiality, plan, high, both, involved, "r")
    refuses("independent_adjudication_required", l.adjudicate_materiality, plan, high, both, "source-reviewer-3", "")
    refuses("stale_or_invalid_conflict", l.adjudicate_materiality, plan, high, [high], "source-reviewer-3", "r")
    refuses("unknown_plan_or_judgment", l.adjudicate_materiality, "absent", high, both, "source-reviewer-3", "r")
    refuses("unknown_plan_or_judgment", l.adjudicate_materiality, plan, "absent", both, "source-reviewer-3", "r")
    l.adjudicate_materiality(plan, high, both, "source-reviewer-3", "conservative")
    l.adopt(plan, high, "steward", l.head)
    refuses("not_proposed", l.adjudicate_materiality, plan, high, both, "source-reviewer-3", "r")


def overlapping_steward():
    reviewers = ("source-reviewer", "source-reviewer-2", "source-reviewer-3", "source-reviewer-4")
    extra = (*(grant(r, "steward") for r in reviewers),
             grant("source-reviewer-4", "source_reviewer"),
             grant("source-reviewer-5", "source_reviewer"), grant("source-reviewer-5", "steward"))
    l = world(extra)
    l.propose(proposal("D@1"))
    a = scope(l, "D@1")  # reviewer 1 confirms the scope that will govern
    b = scope(l, "D@1", IDS, "source-reviewer-2")
    l.adjudicate_scope("D@1", a, [a, b], "source-reviewer-3", "synthetic")
    plan = digest(l.preview_impact("D@1", a, l.head))
    low = l.confirm_materiality(plan, "source-reviewer-4")
    high = l.confirm_materiality(plan, "source-reviewer-2", {"P:g1": FULL})
    l.adjudicate_materiality(plan, high, [low, high], "source-reviewer-5", "synthetic")
    for actor in ("source-reviewer", "source-reviewer-2", "source-reviewer-3", "source-reviewer-5"):
        refuses("independent_materiality_required", l.adopt, plan, high, actor, l.head)
    # Reference behaviour: the author of the judgment that lost adjudication is
    # not among the adopting plan's source authorities.
    l.adopt(plan, high, "source-reviewer-4", l.head)


def contested_after_plan():
    """Pins refusal order: scope and materiality effectivity precede independence."""
    l = world((grant("source-reviewer", "steward"),))
    _, plan, plan_id = planned(l, proposal("D@1"))
    m = l.confirm_materiality(plan_id, "source-reviewer")
    l.confirm_materiality(plan_id, "source-reviewer-2", {"P:g1": FULL})
    refuses("conflicting_materiality", l.adopt, plan_id, m, "source-reviewer", l.head)
    scope(l, "D@1", IDS, "source-reviewer-2")
    refuses("conflicting_scope", l.adopt, plan_id, m, "source-reviewer", l.head)
    scope(l, "D@1", (), replaces=None, reviewer="source-reviewer-3")
    refuses("conflicting_scope", l.confirm_materiality, plan_id, "source-reviewer")
    l.impact_report(plan_id)


def agent_human_only():
    l = world((grant("agent", "source_reviewer", human=False), grant("agent", "release", human=False),
               grant("agent", "rendering_reviewer", human=False)))
    l.propose(proposal("D@1"))
    refuses("unauthorized:steward", l.dispose, "D@1", "agent", "deferred", "r")
    refuses("unauthorized:source_reviewer", scope, l, "D@1", ("g1",), "agent")
    sid = scope(l, "D@1")
    plan = digest(l.preview_impact("D@1", sid, l.head))
    refuses("unauthorized:source_reviewer", l.confirm_materiality, plan, "agent")
    refuses("unauthorized:source_reviewer", l.adjudicate_scope, "D@1", sid, [sid], "agent", "r")
    m = l.confirm_materiality(plan, "source-reviewer")
    refuses("unauthorized:source_reviewer", l.adjudicate_materiality, plan, m, [m], "agent", "r")
    refuses("unauthorized:steward", l.adopt, plan, m, "agent", l.head)
    l.adopt(plan, m, "steward", l.head)
    q = l.request("q1", "D@1", "synthetic", "agent")
    refuses("unauthorized:steward", l.consider, q, "agent", "accepted", "r")
    l.consider(q, "steward", "accepted", "r")
    refuses("unauthorized:source_reviewer", l.consider, q, "steward", "retained", "r", "agent")
    refuses("unauthorized:source_reviewer", l.consider, q, "steward", "retained", "r")
    refuses("unauthorized:contributor", l.request, "q9", "D@1", "r", "nobody")
    refuses("unauthorized:contributor", l.propose, Proposal("x", "P", SOURCE, "r", "v", "s", author="nobody"))


def replan_after_escalation():
    l = based()
    q = inquiry(l, "D@1")
    _, plan, low_plan = planned(l, proposal("D@2", "B", "D@1"))
    low = l.confirm_materiality(low_plan, "source-reviewer")
    high = l.confirm_materiality(low_plan, "source-reviewer", {"P:g1": FULL}, low)
    # The computed minimum is targeted, but a reviewer cannot walk back their own escalation.
    refuses("invalid_tier_downgrade_or_coverage", l.confirm_materiality, low_plan, "source-reviewer",
            {"P:g1": TARGETED}, high)
    adopt(l, proposal("Q@1", profile="Q"))
    refuses("stale_materiality", l.adopt, low_plan, low, "steward", l.head, q)
    refuses("stale_impact_plan", l.adopt, low_plan, high, "steward", l.head, q)
    fresh = l.preview_impact("D@2", plan.scope, l.head)
    assert dict(fresh.affected) == {"P:g1": FULL} and fresh.inherited_materiality
    fid = digest(fresh)
    refuses("invalid_tier_downgrade_or_coverage", l.confirm_materiality, fid, "source-reviewer",
            {"P:g1": TARGETED})
    m = l.confirm_materiality(fid, "source-reviewer")
    l.impact_report(fid, m)
    l.adopt(fid, m, "steward", l.head, q)


def replan_with_unresolved_conflict():
    l = based()
    q = inquiry(l, "D@1")
    _, plan, old = planned(l, proposal("D@2", "B", "D@1"))
    low = l.confirm_materiality(old, "source-reviewer")
    high = l.confirm_materiality(old, "source-reviewer-2", {"P:g1": FULL})
    l.register_artifact(Artifact("P:extra", "P", SOURCE, ("g1",)))
    fresh = digest(l.preview_impact("D@2", plan.scope, l.head))
    m = l.confirm_materiality(fresh, "source-reviewer")
    refuses("conflicting_prior_materiality", l.adopt, fresh, m, "steward", l.head, q)
    refuses("invalid_tier_downgrade_or_coverage", l.adjudicate_materiality, old, low, [low, high],
            "source-reviewer-3", "r")
    refuses("stale_or_invalid_conflict", l.adjudicate_materiality, fresh, m, [m], "source-reviewer-3", "r")
    l.adjudicate_materiality(old, high, [high, low], "source-reviewer-3", "synthetic")
    l.adopt(fresh, m, "steward", l.head, q)


def renamed_proposal_after_escalation():
    l = world()
    _, _, plan = planned(l, proposal("D@1"))
    l.confirm_materiality(plan, "source-reviewer", {"P:g1": FULL})
    l.confirm_materiality(plan, "source-reviewer-2")
    # Reference behaviour: inheritance and prior conflicts are keyed by proposal
    # ref, so identical content under a new ref starts without either.
    _, again, renamed = planned(l, proposal("D@1-renamed"))
    assert not again.inherited_materiality
    l.adopt(renamed, l.confirm_materiality(renamed, "source-reviewer"), "steward", l.head)


def overwritten_adjudication():
    l = world()
    l.propose(proposal("D@1"))
    a = scope(l, "D@1")
    b = scope(l, "D@1", IDS, "source-reviewer-2")
    l.adjudicate_scope("D@1", a, [a, b], "source-reviewer-3", "synthetic")
    # Reference behaviour: the selected confirmation's author may replace it alone,
    # here with the partition the independent adjudicator did not select.
    wider = scope(l, "D@1", IDS, replaces=a)
    plan = digest(l.preview_impact("D@1", wider, l.head))
    l.adopt(plan, l.confirm_materiality(plan, "source-reviewer"), "steward", l.head)
    l.resolve_current(l.head, "P", SOURCE, "unrelated")


def inherited_escalation_author_adopts():
    l = world((grant("source-reviewer-2", "steward"),))
    _, plan, plan_id = planned(l, proposal("D@1"))
    l.confirm_materiality(plan_id, "source-reviewer-2")
    l.register_artifact(Artifact("P:more", "P", SOURCE, ("g1",)))
    fresh = l.preview_impact("D@1", plan.scope, l.head)
    assert fresh.inherited_materiality
    fid = digest(fresh)
    # Reference behaviour: an inherited judgment does not disqualify its author.
    l.adopt(fid, l.confirm_materiality(fid, "source-reviewer"), "source-reviewer-2", l.head)


def wrong_target_inquiry():
    l = based()
    adopt(l, proposal("style@1", rule="style"))
    _, _, plan = planned(l, proposal("D@2", "B", "D@1"))
    m = l.confirm_materiality(plan, "source-reviewer")
    wrong = inquiry(l, "style@1", "wrong")
    for bad in (None, "", "absent", wrong):
        refuses("accepted_reconsideration_required", l.adopt, plan, m, "steward", l.head, bad)
    l.request("right", "D@1", "synthetic", "agent")
    refuses("accepted_reconsideration_required", l.adopt, plan, m, "steward", l.head, "right")
    l.consider("right", "steward", "declined", "synthetic")
    refuses("accepted_reconsideration_required", l.adopt, plan, m, "steward", l.head, "right")
    refuses("invalid_inquiry_transition", l.consider, "right", "steward", "accepted", "r")
    q = inquiry(l, "D@1", "again")
    l.adopt(plan, m, "steward", l.head, q)
    refuses("invalid_inquiry_transition", l.consider, q, "steward", "retained", "r", "source-reviewer")
    _, _, fresh = planned(l, proposal("other@1", rule="other"))
    m2 = l.confirm_materiality(fresh, "source-reviewer")
    refuses("inquiry_mismatch", l.adopt, fresh, m2, "steward", l.head, wrong)
    l.adopt(fresh, m2, "steward", l.head, "")


def unrelated_profile_between_preview_and_adopt():
    l = world()
    old = l.head
    _, plan, plan_id = planned(l, proposal("D@1"))
    m = l.confirm_materiality(plan_id, "source-reviewer")
    adopt(l, proposal("Q@1", profile="Q"))
    refuses("stale_governance", l.adopt, plan_id, m, "steward", old)
    refuses("stale_impact_plan", l.adopt, plan_id, m, "steward", l.head)
    fresh = l.preview_impact("D@1", plan.scope, l.head)
    assert fresh.affected == plan.affected
    fid = digest(fresh)
    l.adopt(fid, l.confirm_materiality(fid, "source-reviewer"), "steward", l.head)
    for profile in ("P", "Q"):
        for o in IDS:
            l.assignment(l.head, profile, SOURCE, o)


def inquiries():
    l = based()
    refuses("invalid_reconsideration", l.request, "q0", "D@1", " \x1c\t", "agent")
    refuses("unknown_proposal", l.request, "q0", "absent", "r", "agent")
    q = l.request("q1", "D@1", "observation A", "agent")
    assert l.request("q2", "D@1", "observation B", "agent") == q
    refuses("duplicate_reconsideration", l.request, "q3", "D@1", "observation A", "agent")
    refuses("invalid_reconsideration", l.request, "q2", "D@1", "observation C", "agent")
    l.observations(q)
    refuses("unknown_inquiry", l.observations, "q2")
    refuses("unknown_inquiry", l.consider, "q2", "steward", "accepted", "r")
    refuses("invalid_inquiry_transition", l.consider, q, "steward", "retained", "r", "source-reviewer")
    refuses("invalid_inquiry_transition", l.consider, q, "steward", "accepted", "\n")
    l.consider(q, "steward", "accepted", "r")
    refuses("invalid_inquiry_transition", l.consider, q, "steward", "declined", "r")
    l.consider(q, "steward", "retained", "r", "source-reviewer")
    q4 = l.request("q4", "D@1", "observation A", "agent")
    assert q4 == "q4"
    l.propose(proposal("pending@1", "C"))
    refuses("invalid_reconsideration", l.request, "q5", "pending@1", "r", "agent")


def self_retention():
    l = world((grant("steward", "source_reviewer"),))
    adopt(l, proposal("D@1"))
    q = inquiry(l, "D@1")
    refuses("independent_retention_review_required", l.consider, q, "steward", "retained", "r", "steward")
    # An inquiry left behind by supersession of its target.
    l2 = based()
    q = inquiry(l2, "D@1")
    l2.request("note", "D@1", "second observation", "agent")
    adopt(l2, proposal("D@2", "B", "D@1"), inquiry=q)
    refuses("invalid_inquiry_transition", l2.consider, q, "steward", "retained", "r", "source-reviewer")
    l2.observations(q)


def input_refusals():
    refuses("invalid_source_universe", Ledger, {SOURCE: ()}, fixture_grants(SOURCE), [])
    refuses("invalid_source_universe", Ledger, {SOURCE: ("a", "a")}, fixture_grants(SOURCE), [])
    refuses("inconsistent_actor_identity", Ledger, {SOURCE: IDS},
            (grant("x", "steward"), grant("x", "contributor", human=False)), [])
    good = Artifact("P:g1", "P", SOURCE, ("g1",))
    refuses("artifact_identity_already_exists", Ledger, {SOURCE: IDS}, fixture_grants(SOURCE), [good, good])
    l = world()
    for code, artifact in (
            ("unknown_profile", Artifact("x", "Z", SOURCE, ("g1",))),
            ("unknown_profile", Artifact("x", "P", "other", ("g1",))),
            ("artifact_identity_already_exists", good),
            ("invalid_artifact_scope", Artifact("x", "P", SOURCE, ())),
            ("invalid_artifact_scope", Artifact("x", "P", SOURCE, ("g1", "g1"))),
            ("invalid_artifact_scope", Artifact("x", "P", SOURCE, ("bogus",)))):
        refuses(code, l.register_artifact, artifact)
    l.register_artifact(Artifact("P:both", "P", SOURCE, ("unrelated", "g1")))
    l.propose(proposal("D@1"))
    refuses("immutable_proposal", l.propose, proposal("D@1", "B"))
    refuses("unsupported_relation", l.propose,
            Proposal("r", "P", SOURCE, "phrase", "B", "x", relation="refines", relation_target="D@1"))
    refuses("unsupported_relation", l.propose,
            Proposal("r", "P", SOURCE, "phrase", "B", "x", relation_target=""))
    for p in (proposal(" "), proposal("x", "\x1f"), proposal("x", rule="\t")):
        refuses("invalid_proposal", l.propose, p)
    refuses("unauthorized:contributor", l.propose, Proposal("x", "P", "other", "phrase", "B", "x"))
    refuses("unknown_proposal", l.dispose, "absent", "steward", "rejected", "r")
    refuses("invalid_disposition", l.dispose, "D@1", "steward", "adopted", "r")
    refuses("invalid_disposition", l.dispose, "D@1", "steward", "rejected", " ")
    refuses("unknown_proposal", scope, l, "absent")
    for parts in ((["g1"], [], []), (["g1"], ["g1", "unrelated"], []), (["g1"], ["unrelated"], ["bogus"])):
        refuses("incomplete_or_overlapping_scope", l.confirm_scope, "D@1", *parts, "source-reviewer")
    l.dispose("D@1", "steward", "deferred", "r")
    sid = scope(l, "D@1", (), unresolved=("g1",))
    refuses("unresolved_scope", l.preview_impact, "D@1", sid, l.head)
    sid = scope(l, "D@1", replaces=sid)
    refuses("scope_proposal_mismatch", l.preview_impact, "D@1", "absent", l.head)
    refuses("unknown_proposal", l.preview_impact, "absent", sid, l.head)
    l.preview_impact("D@1", sid, l.head, record=False)
    plan = digest(l.preview_impact("D@1", sid, l.head, record=False))
    refuses("unknown_plan", l.confirm_materiality, plan, "source-reviewer")
    refuses("unknown_plan", l.impact_report, plan)
    l.preview_impact("D@1", sid, l.head)
    for tiers in ({}, {"P:g1": FULL}, {"P:g1": FULL, "P:both": FULL, "P:unrelated": FULL},
                  {"P:g1": 4, "P:both": FULL}, {"P:g1": FULL, "P:both": MECHANICAL}):
        refuses("invalid_tier_downgrade_or_coverage", l.confirm_materiality, plan, "source-reviewer", tiers)
    m = l.confirm_materiality(plan, "source-reviewer", [("P:g1", FULL), ("P:both", FULL)])
    refuses("missing_bound_materiality", l.adopt, plan, "absent", "steward", l.head)
    refuses("missing_bound_materiality", l.adopt, "absent", m, "steward", l.head)
    l.impact_report(plan, "")
    refuses("stale_materiality", l.impact_report, plan, "absent")
    l.dispose("D@1", "steward", "rejected", "r")
    refuses("invalid_disposition", l.dispose, "D@1", "steward", "deferred", "r")
    refuses("not_proposed", scope, l, "D@1")
    refuses("not_proposed", l.preview_impact, "D@1", sid, l.head)
    refuses("not_proposed", l.confirm_materiality, plan, "source-reviewer")
    refuses("not_proposed", l.adopt, plan, m, "steward", l.head)
    l.impact_report(plan, m)
    for args in ((l.head, "Z", SOURCE, "g1"), (l.head, "P", "other", "g1"), (l.head, "P", SOURCE, "no")):
        refuses("unknown_profile" if args[1] == "Z" else "unknown_occurrence", l.resolve, *args)
    l3 = Ledger({SOURCE: IDS, "second": ("x",)}, fixture_grants(SOURCE), [])
    refuses("unknown_profile_source", l3.resolve, l3.head, "P", "second", "x")


def supersession_and_conflicts():
    l = based()
    for code, p in (("unknown_proposal", proposal("a", "B", "absent")),
                    ("invalid_supersession", proposal("b", "B", "D@1", rule="other")),
                    ("invalid_supersession", proposal("c", "B", "D@1", profile="Q")),
                    ("invalid_supersession", proposal("d", "B", "a")),
                    ("conflicting_policy", proposal("e", "B"))):
        l.propose(p)
        sid = scope(l, p.ref)
        refuses(code, l.preview_impact, p.ref, sid, l.head)
    adopt(l, proposal("z-rule@1", rule="z"))
    adopt(l, proposal("a-rule@1", rule="a"))
    l.resolve_current(l.head, "P", SOURCE, "g1")
    l.assignment(l.head, "P", SOURCE, "g1")
    l.assignment(l.head, "P", SOURCE, "g1", "phrase")
    l.assignment(l.head, "P", SOURCE, "g1", "")
    l.assignment(l.head, "P", SOURCE, "g1", "absent-rule")
    bare = Ledger({SOURCE: IDS}, fixture_grants(SOURCE), [Artifact("P:g1", "P", SOURCE, ("g1",))])
    bare.propose(proposal("gap"))
    sid = scope(bare, "gap", IDS)
    refuses("incomplete_artifact_index", bare.preview_impact, "gap", sid, bare.head)


def mixed_tiers():
    l = based()
    l.register_artifact(Artifact("P:both", "P", SOURCE, IDS))
    q = inquiry(l, "D@1")
    _, plan, plan_id = planned(l, proposal("D@2", "B", "D@1"), IDS)
    assert dict(plan.affected) == {"P:both": FULL, "P:g1": TARGETED, "P:unrelated": FULL}
    m = l.confirm_materiality(plan_id, "source-reviewer")
    l.impact_report(plan_id, m)
    l.adopt(plan_id, m, "steward", l.head, q)
    l.impact_report(plan_id, m)


SCRIPTS = (
    stale_head, stale_artifact_index, superseded_confirmation, different_reviewer_replacement,
    scope_adjudication, materiality_adjudication, overlapping_steward, contested_after_plan,
    agent_human_only,
    replan_after_escalation, replan_with_unresolved_conflict, renamed_proposal_after_escalation,
    overwritten_adjudication, inherited_escalation_author_adopts,
    wrong_target_inquiry, unrelated_profile_between_preview_and_adopt, inquiries, self_retention,
    input_refusals, supersession_and_conflicts, mixed_tiers,
)


def run_reference_tests(recorder):
    tests = Path(__file__).resolve().parent.parent / "tests"

    class Labelled(unittest.TextTestResult):
        def startTest(self, test):
            recorder.label = test.id()
            super().startTest(test)

    log = io.StringIO()
    suite = unittest.TestLoader().discover(str(tests))
    result = unittest.TextTestRunner(stream=log, resultclass=Labelled).run(suite)
    if not result.wasSuccessful() or not result.testsRun:
        raise SystemExit("reference tests failed during export:\n" + log.getvalue())


def build_suite():
    with Recorder() as recorder:
        run_reference_tests(recorder)
        for script in SCRIPTS:
            recorder.label = "adversarial:" + script.__name__
            script()
            if not recorder.counts.get(recorder.label):
                raise AssertionError("script produced no trace: " + script.__name__)
    return {"kind": KIND, "traces": recorder.traces}


if __name__ == "__main__":
    print(json.dumps(build_suite(), sort_keys=True, separators=(",", ":")))
