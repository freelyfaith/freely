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
    digest, divine_name_fixture, fixture_grants, genesis_fixture,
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
    records = {name: sorted(getattr(ledger, "_" + name)) for name in (
        "proposals", "scopes", "plans", "materiality", "snapshots", "reviews",
        "findings", "partial_scopes", "manifests", "distinctness", "settlements", "reopenings")}
    return plain({
        "head": ledger.head, "index": ledger.index,
        "artifacts": sorted(ledger.artifacts), "records": records,
        "states": ledger._states, "scope_heads": ledger._scope_heads,
        "scope_authority": ledger._scope_authority,
        "materiality_heads": ledger._materiality_heads,
        "review_heads": ledger._review_heads, "adjudicated": ledger._adjudicated, "adoptions": ledger._adoptions,
        "participation": ledger._participation, "block_cuts": ledger._block_cuts, "grants": ledger.grants, "review_cuts": ledger._review_cuts,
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
            # A test that replaces a gate on one ledger is no longer exercising
            # the reference, so that ledger's life is not conformance evidence.
            if any(hasattr(Ledger, attribute) for attribute in vars(ledger)):
                trace["bypassed"] = True
            bound = signature.bind(ledger, *args, **kwargs)
            bound.apply_defaults()
            for key in list(bound.arguments)[1:]:
                bound.arguments[key] = materialized(bound.arguments[key])
            call = {k: v for k, v in list(bound.arguments.items())[1:]}
            if isinstance(call.get("tiers"), (list, tuple)):
                call["tiers"] = dict(call["tiers"])
            step = {"op": name, "args": plain(call)}
            before = digest(state(ledger))
            # Likewise a test that writes records directly, past every gate: the
            # state is no longer one the recorded calls produced.
            if before != (trace["steps"][-1]["state"] if trace["steps"] else trace["state"]):
                trace["injected"] = True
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
    refuses("not_proposed", scope, l, "D@1")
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
    # source-reviewer-4 authored only the judgment that lost adjudication.
    for actor in reviewers + ("source-reviewer-5",):
        refuses("independent_materiality_required", l.adopt, plan, high, actor, l.head)
    l.adopt(plan, high, "steward", l.head)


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


def incomparable_judgments():
    l = world((grant("source-reviewer-4", "source_reviewer"), grant("source-reviewer-5", "source_reviewer")))
    ids = ("g1", "unrelated")
    adopt(l, proposal("D@0"), ids)
    q = inquiry(l, "D@0")
    _, _, plan = planned(l, proposal("D@1", "B", "D@0"), ids)
    a = l.confirm_materiality(plan, "source-reviewer-3", {"P:g1": FULL, "P:unrelated": TARGETED})
    b = l.confirm_materiality(plan, "source-reviewer-4", {"P:g1": TARGETED, "P:unrelated": FULL})
    adopt(l, proposal("Q@1", profile="Q"))
    top = {"P:g1": FULL, "P:unrelated": FULL}
    adj = l.adjudicate_materiality
    refuses("invalid_tier_downgrade_or_coverage", adj, plan, a, [a, b], "source-reviewer-5", "r")
    refuses("invalid_tier_downgrade_or_coverage", adj, plan, None, [a, b], "source-reviewer-5", "r",
            {"P:g1": FULL})
    refuses("invalid_tier_downgrade_or_coverage", adj, plan, None, [a, b], "source-reviewer-5", "r",
            {**top, "P:g1": 4})
    refuses("unknown_plan_or_judgment", adj, plan, None, [a, b], "source-reviewer-5", "r")
    refuses("stale_or_invalid_conflict", adj, plan, a, [a, b], "source-reviewer-5", "r", top)
    refuses("stale_or_invalid_conflict", adj, plan, None, [a], "source-reviewer-5", "r", top)
    refuses("independent_adjudication_required", adj, plan, None, [a, b], "source-reviewer-3", "r", top)
    new = adj(plan, None, [a, b], "source-reviewer-5", "synthetic maximum", top)
    refuses("stale_or_invalid_conflict", adj, plan, None, [new], "source-reviewer-5", "r", top)
    _, _, again = planned(l, proposal("D@1b", "B", "D@0"), ids)
    l.adopt(again, l.confirm_materiality(again, "source-reviewer"), "steward", l.head, q)


def renamed_proposal_after_escalation():
    l = world((grant("source-reviewer-4", "source_reviewer"),))
    _, _, plan = planned(l, proposal("D@1"))
    high = l.confirm_materiality(plan, "source-reviewer", {"P:g1": FULL})
    low = l.confirm_materiality(plan, "source-reviewer-2")
    _, again, renamed = planned(l, proposal("D@1-renamed"))
    assert dict(again.affected) == {"P:g1": FULL} and set(again.inherited_materiality) == {high, low}
    m = l.confirm_materiality(renamed, "source-reviewer-3")
    refuses("conflicting_prior_materiality", l.adopt, renamed, m, "steward", l.head)
    l.dispose("D@1", "steward", "rejected", "synthetic")
    refuses("conflicting_prior_materiality", l.adopt, renamed, m, "steward", l.head)
    l.adjudicate_materiality(plan, high, [low, high], "source-reviewer-4", "synthetic")
    l.adopt(renamed, m, "steward", l.head)


def overwritten_adjudication():
    l = world((grant("source-reviewer-4", "source_reviewer"), grant("source-reviewer-5", "source_reviewer")))
    l.propose(proposal("D@1"))
    a = scope(l, "D@1")
    b = scope(l, "D@1", IDS, "source-reviewer-2")
    l.adjudicate_scope("D@1", a, [a, b], "source-reviewer-3", "synthetic")
    settlement = l.scope_settlements("D@1")[0]["id"]
    refuses("settled_scope_conflict", scope, l, "D@1", IDS, "source-reviewer", a)
    refuses("settled_scope_conflict", scope, l, "D@1", ("g1",), "source-reviewer-4", unresolved=("unrelated",))
    refuses("superseded_confirmation", scope, l, "D@1", IDS, "source-reviewer-2")
    refuses("unknown_proposal", l.scope_settlements, "absent")
    plan = digest(l.preview_impact("D@1", a, l.head))
    m = l.confirm_materiality(plan, "source-reviewer")
    r = l.reopen_scope_settlement
    refuses("unknown_settlement", r, "absent", "agent", "agent", "")
    refuses("unauthorized:steward", r, settlement, "agent", "agent", "")
    refuses("unauthorized:source_reviewer", r, settlement, "steward", "agent", "")
    refuses("invalid_reopening", r, settlement, "steward", "source-reviewer-4", " ")
    refuses("independent_reconsideration_required", r, settlement, "steward", "source-reviewer-2", "r")
    r(settlement, "steward", "source-reviewer-4", "synthetic evidence")
    refuses("invalid_reopening", r, settlement, "steward", "source-reviewer-4", "r")
    refuses("conflicting_scope", l.adopt, plan, m, "steward", l.head)
    refuses("independent_adjudication_required", l.adjudicate_scope, "D@1", b, [a, b],
            "source-reviewer-3", "r")
    l.adjudicate_scope("D@1", b, [a, b], "source-reviewer-5", "fresh")
    l.scope_settlements("D@1")
    fresh = digest(l.preview_impact("D@1", b, l.head))
    l.impact_report(fresh)
    l.adopt(fresh, l.confirm_materiality(fresh, "source-reviewer"), "steward", l.head)
    l.resolve_current(l.head, "P", SOURCE, "unrelated")


def inherited_escalation_author_adopts():
    l = world((grant("source-reviewer-2", "steward"), grant("source-reviewer-2", "rendering_reviewer")))
    _, plan, plan_id = planned(l, proposal("D@1"))
    l.confirm_materiality(plan_id, "source-reviewer-2")
    l.register_artifact(Artifact("P:more", "P", SOURCE, ("g1",)))
    fresh = l.preview_impact("D@1", plan.scope, l.head)
    assert fresh.inherited_materiality
    fid = digest(fresh)
    m = l.confirm_materiality(fid, "source-reviewer")
    refuses("independent_materiality_required", l.adopt, fid, m, "source-reviewer-2", l.head)
    l.adopt(fid, m, "steward", l.head)
    refuses("independent_rendering_review_required", review, l, "P:g1", reviewer="source-reviewer-2")


def distinctness_releases_only_what_it_names():
    l = world((grant("source-reviewer-4", "source_reviewer"), grant("human", "contributor"),
               grant("human", "source_reviewer")))
    _, plan, low = planned(l, proposal("D@1"))
    l.confirm_materiality(low, "source-reviewer", {"P:g1": FULL})
    _, again, other = planned(l, proposal("other", "B"))
    l.propose(Proposal("mine", "P", SOURCE, "phrase", "C", "x", author="human"))
    d = l.determine_distinct
    refuses("unknown_proposal", d, "absent", "D@1", "nobody", "")
    refuses("unknown_proposal", d, "other", "absent", "nobody", "")
    refuses("unauthorized:source_reviewer", d, "other", "D@1", "steward", "")
    refuses("invalid_distinctness", d, "other", "D@1", "source-reviewer-3", " ")
    refuses("independent_distinctness_required", d, "other", "D@1", "source-reviewer", "r")
    refuses("independent_distinctness_required", d, "mine", "D@1", "human", "r")
    d("other", "D@1", "source-reviewer-3", "synthetic")
    refuses("duplicate_distinctness", d, "D@1", "other", "source-reviewer-4", "r")
    refuses("stale_impact_plan", l.confirm_materiality, other, "source-reviewer-2")
    fresh = l.preview_impact("other", again.scope, l.head)
    assert not fresh.inherited_materiality and dict(fresh.affected) == {"P:g1": FULL}
    l.impact_report(digest(fresh))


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


# --- blockers, withdrawal, rendering review and dependency-specific tiers ------

def renderers(*actors):
    return tuple(grant(a, "rendering_reviewer") for a in actors)


def review(l, artifact, content="x", tier=FULL, reviewer="rendering-reviewer", disposition="approved", reason=""):
    """Submit a review naming the current selection as predecessor."""
    return l.qualify(artifact, content, reviewer, l.head, tier, l._review_heads.get(artifact),
                     disposition, reason)


def successor(l, ref, value, parent, included=("g1",)):
    return adopt(l, proposal(ref, value, parent), included, inquiry(l, parent, "inquiry:" + ref))


def block(l, ref="D@1", occurrences=("g1",)):
    return l.report_block(ref, list(occurrences), "source-reviewer", "synthetic concern", l.head)


def resolve(l, finding, disposition="retained"):
    l.resolve_block(finding, "steward", "source-reviewer-2", "synthetic disposition", l.head, disposition)


def block_gates():
    l = based()
    old = l.head
    q = inquiry(l, "D@1")
    report = l.report_block
    refuses("stale_governance", report, "absent", [], "nobody", "", "old")
    refuses("unknown_proposal", report, "absent", [], "nobody", "", old)
    refuses("unauthorized:source_reviewer", report, "D@1", [], "agent", "", old)
    for ids in ([], ["g1", "g1"], ["unrelated"], ["bogus"], ["g1", "bogus"]):
        refuses("invalid_blocking_scope", report, "D@1", ids, "source-reviewer", "r", old)
    refuses("invalid_blocking_scope", report, "D@1", ["g1"], "source-reviewer", " \x1c", old)
    l.propose(proposal("pending@1", "B"))
    refuses("invalid_blocking_scope", report, "pending@1", ["g1"], "source-reviewer", "r", old)
    finding = block(l)
    refuses("duplicate_blocking_finding", block, l)
    refuses("stale_governance", report, "D@1", ["g1"], "source-reviewer", "r", old)
    for fn in (l.resolve_current, l.assignment):
        refuses("blocking_finding", fn, l.head, "P", SOURCE, "g1")
        fn(l.head, "P", SOURCE, "unrelated")
        fn(l.head, "Q", SOURCE, "g1")
    l.resolve(old, "P", SOURCE, "g1")
    refuses("blocking_finding", review, l, "P:g1")
    refuses("blocking_finding", review, l, "P:g1", disposition="rejected", reason="r")
    review(l, "P:unrelated")
    review(l, "Q:g1")
    refuses("unresolved_blocking_finding", l.consider, q, "steward", "retained", "r", "source-reviewer-2")
    second = l.report_block("D@1", ["g1"], "source-reviewer-2", "second concern", l.head)
    resolve_with = l.resolve_block
    resolve_with(finding, "steward", "source-reviewer-2", "r", l.head)
    refuses("blocking_finding", l.resolve_current, l.head, "P", SOURCE, "g1")
    refuses("unresolved_blocking_finding", l.consider, q, "steward", "retained", "r", "source-reviewer-2")
    resolve_with(second, "steward", "source-reviewer", "r", l.head)
    l.consider(q, "steward", "retained", "r", "source-reviewer-2")
    block(l)  # the same finding may be raised again once it is no longer active


def block_dispositions():
    l = world((grant("source-reviewer-2", "steward"),))
    adopt(l, proposal("D@1"), IDS)
    old = l.head
    f = block(l)
    r = l.resolve_block
    refuses("stale_governance", r, "absent", "agent", "agent", "", old, "bogus")
    refuses("inactive_blocking_finding", r, "absent", "agent", "agent", "r", l.head, "bogus")
    refuses("inactive_blocking_finding", r, f, "steward", "source-reviewer-2", " ", l.head, "retained")
    refuses("unauthorized:steward", r, f, "agent", "agent", "r", l.head, "bogus")
    refuses("unauthorized:source_reviewer", r, f, "steward", "agent", "r", l.head, "bogus")
    for steward, reviewer in (("steward", "source-reviewer"), ("source-reviewer-2", "source-reviewer-2")):
        refuses("independent_block_review_required", r, f, steward, reviewer, "r", l.head, "bogus")
    refuses("invalid_block_disposition", r, f, "steward", "source-reviewer-2", "r", l.head, "bogus")
    refuses("withdrawal_requires_full_scope", r, f, "steward", "source-reviewer-2", "r", l.head, "withdrawn")
    refuses("missing_successor", r, f, "steward", "source-reviewer-2", "r", l.head, "resolved_by_successor")
    resolve(l, f)
    refuses("inactive_blocking_finding", resolve, l, f)


def withdrawal_and_successor():
    l = based()
    review(l, "P:g1")
    f = block(l)
    resolve(l, f, "withdrawn")
    refuses("blocking_finding", l.resolve_current, l.head, "P", SOURCE, "g1")
    refuses("inactive_target", resolve, l, f)
    refuses("withdrawal_requires_full_scope", resolve, l, f, "withdrawn")
    refuses("missing_successor", resolve, l, f, "resolved_by_successor")
    q = l.request("q1", "D@1", "withdrawn and still blocked", "agent")
    refuses("invalid_inquiry_transition", l.consider, q, "steward", "retained", "r", "source-reviewer-2")
    l.consider(q, "steward", "accepted", "r")
    refuses("inactive_target", l.consider, q, "steward", "retained", "r", "source-reviewer-2")
    narrow = proposal("D@2-narrow", "B", "D@1")
    l.propose(narrow)
    sid = scope(l, narrow.ref, ())
    l.preview_impact(narrow.ref, sid, l.head)
    plan = adopt(l, proposal("D@2", "B", "D@1"), ("g1",), q)
    refuses("blocking_finding", l.resolve_current, l.head, "P", SOURCE, "g1")
    refuses("blocking_finding", review, l, "P:g1")
    l.impact_report(*plan)
    resolve(l, f, "resolved_by_successor")
    l.assignment(l.head, "P", SOURCE, "g1")
    refuses("review_tier_downgrade", review, l, "P:g1", "x", TARGETED)
    review(l, "P:g1", "replacement")


def blocker_survives_replanning_and_adoption():
    l = based()
    q = inquiry(l, "D@1")
    _, plan, low = planned(l, proposal("D@2", "B", "D@1"))
    m = l.confirm_materiality(low, "source-reviewer")
    f = block(l)
    refuses("stale_impact_plan", l.adopt, low, m, "steward", l.head, q)
    adopt(l, proposal("Q@1", profile="Q"))
    adopt(l, proposal("style@1", rule="style"), ("unrelated",))
    fresh = digest(l.preview_impact("D@2", plan.scope, l.head))
    refuses("blocking_finding", l.resolve_current, l.head, "P", SOURCE, "g1")
    l.adopt(fresh, l.confirm_materiality(fresh, "source-reviewer"), "steward", l.head, q)
    refuses("blocking_finding", l.resolve_current, l.head, "P", SOURCE, "g1")
    refuses("inactive_target", resolve, l, f)
    resolve(l, f, "resolved_by_successor")
    l.assignment(l.head, "P", SOURCE, "g1")


def retention_of_blocked_target():
    l = based()
    q = inquiry(l, "D@1")
    f = block(l)
    refuses("unresolved_blocking_finding", l.consider, q, "steward", "retained", "r", "source-reviewer-2")
    refuses("unresolved_blocking_finding", l.consider, q, "steward", "retained", "r", "agent")
    l.request("q2", "D@1", "more evidence on the blocked target", "agent")
    resolve(l, f)
    l.consider(q, "steward", "retained", "r", "source-reviewer-2")


def qualify_gates():
    l = based()
    old = l.head
    q = l.qualify
    adopt(l, proposal("Q@1", profile="Q"))
    refuses("stale_governance", q, "absent", "", "nobody", old, 0, None, "bogus")
    refuses("unknown_artifact", q, "absent", "", "nobody", l.head, 0, None, "bogus")
    refuses("unauthorized:rendering_reviewer", q, "P:g1", "", "steward", l.head, 0, None, "bogus")
    for content, tier, disposition, reason in (
            (" ", FULL, "approved", ""), ("x", 0, "approved", ""), ("x", 4, "approved", ""),
            ("x", FULL, "bogus", "r"), ("x", FULL, "rejected", " "), ("x", FULL, "deferred", ""),
            ("x", FULL, "request_changes", "")):
        refuses("invalid_review_tier_or_content", q, "P:g1", content, "rendering-reviewer", l.head,
                tier, None, disposition, reason)
    for prior in ("", "unknown"):
        refuses("stale_or_missing_selected_review", q, "P:g1", "x", "rendering-reviewer", l.head, FULL, prior)
    refuses("missing_valid_predecessor_review", review, l, "P:g1", "x", TARGETED)
    first = review(l, "P:g1")
    refuses("stale_or_missing_selected_review", q, "P:g1", "x", "rendering-reviewer", l.head)
    refuses("missing_valid_predecessor_review", review, l, "P:g1", "x", MECHANICAL)
    for disposition in ("rejected", "request_changes", "deferred"):
        bad = review(l, "P:g1", disposition=disposition, reason="r")
        refuses("stale_or_missing_selected_review", q, "P:g1", "x", "rendering-reviewer", l.head, FULL, first)
        refuses("missing_valid_predecessor_review", review, l, "P:g1", "x", TARGETED)
    q("P:g1", "new", "rendering-reviewer", l.head, FULL, bad, "approved", "approved may carry a reason")
    successor(l, "D@2", "B", "D@1")
    refuses("missing_valid_predecessor_review", review, l, "P:unrelated", "x", TARGETED)
    l.impact_report(digest(l.preview_impact(*pending(l), l.head)))


def pending(l):
    """A pending proposal and confirmed scope, so a plan reports selected reviews."""
    l.propose(proposal("D@9", "Z", "D@2"))
    return "D@9", scope(l, "D@9")


def rendering_independence():
    l = world((*renderers("source-reviewer", "source-reviewer-2", "source-reviewer-3", "source-reviewer-4"),
               grant("source-reviewer-4", "source_reviewer")))
    adopt(l, proposal("D@1"))  # reviewer 1 confirms scope and materiality
    refuses("independent_rendering_review_required", review, l, "P:g1", reviewer="source-reviewer")
    review(l, "P:g1", reviewer="source-reviewer-2")
    review(l, "P:unrelated")
    q = inquiry(l, "D@1")
    l.propose(proposal("D@2", "A", "D@1"))
    sid = scope(l, "D@2", (), reviewer="source-reviewer-3")
    plan = digest(l.preview_impact("D@2", sid, l.head))
    l.adopt(plan, l.confirm_materiality(plan, "source-reviewer-4"), "steward", l.head, q)
    # Nothing now governs P:g1, but the interval's authorities stay excluded.
    for who in ("source-reviewer-3", "source-reviewer-4"):
        for tier in (MECHANICAL, TARGETED, FULL):
            refuses("independent_rendering_review_required", review, l, "P:g1", tier=tier, reviewer=who)
    review(l, "P:g1", reviewer="source-reviewer-2")


def change_then_revert():
    l = based()
    review(l, "P:g1", "A")
    successor(l, "D@2", "B", "D@1")
    successor(l, "D@3", "A", "D@2")
    for tier in (MECHANICAL, TARGETED):
        refuses("review_tier_downgrade", review, l, "P:g1", "A", tier)
    review(l, "P:g1", "A")


def relevant_and_unrelated_history():
    l = based()
    review(l, "P:g1", "A")
    successor(l, "D@2", "A", "D@1")
    refuses("changed_content_cannot_carry_forward", review, l, "P:g1", "B", MECHANICAL)
    adopt(l, proposal("Q@1", profile="Q"))
    adopt(l, proposal("style@1", rule="style"), ("unrelated",))
    f = block(l, "style@1", ("unrelated",))
    review(l, "P:g1", "A", MECHANICAL)  # a finding on another occurrence is not relevant
    resolve(l, f)
    successor(l, "D@3", "B", "D@2")
    refuses("review_tier_downgrade", review, l, "P:g1", "B", MECHANICAL)
    review(l, "P:g1", "B", TARGETED)
    resolve(l, block(l, "D@3"))
    for tier in (MECHANICAL, TARGETED):
        refuses("review_tier_downgrade", review, l, "P:g1", "B", tier)
    review(l, "P:g1", "B")


def divine_adopt(l, ref, value, included, parent=None, rule="name", profile="P", ident=None):
    ids = l.universes["synthetic-name-snapshot"]
    included = set(included)
    l.propose(Proposal(ref, profile, "synthetic-name-snapshot", rule, value, "synthetic " + ref, parent))
    sid = l.confirm_scope(ref, [i for i in ids if i in included], [i for i in ids if i not in included], [],
                          "source-reviewer")
    plan = l.preview_impact(ref, sid, l.head)
    m = l.confirm_materiality(digest(plan), "source-reviewer")
    l.adopt(digest(plan), m, "steward", l.head, inquiry(l, parent, "inquiry:" + ref) if parent else None)
    return plan


def unrelated_adoptions_keep_reviews():
    for value, tier in (("NAME-B", TARGETED), ("NAME-A", MECHANICAL)):
        l, _, ids = divine_name_fixture()
        divine_adopt(l, "D@1", "NAME-A", ids[:990])
        divine_adopt(l, "Q@1", "Q-NAME", ids, profile="Q")
        for i in range(250):
            review(l, f"P:passage-{i:03d}")
        plan = divine_adopt(l, "D@2", value, ids[:990], "D@1")
        assert [a for a, t in plan.affected if t == tier] == [f"P:passage-{i:03d}" for i in range(248)]
        divine_adopt(l, "Q:style", "style", ids[:4], rule="style", profile="Q")
        divine_adopt(l, "P:style", "style", ids[-1:], rule="style")
        content = "y" if tier == TARGETED else "x"
        for i in range(1, 248):
            review(l, f"P:passage-{i:03d}", content, tier)
        divine_adopt(l, "D@3", value, ids[:990], "D@2")
        refuses("review_tier_downgrade", review, l, "P:passage-000", content, tier if tier < FULL else TARGETED)
        review(l, "P:passage-000", content)


def mixed_scope_reviews():
    l, _, ids = divine_name_fixture()
    divine_adopt(l, "D@1", "NAME-A", ids[:990])
    divine_adopt(l, "Q@1", "Q-NAME", ids, profile="Q")
    changed = (0, 1, 246, 247, 248, 249)
    for i in changed:
        review(l, f"P:passage-{i:03d}")
    plan = divine_adopt(l, "D@2", "NAME-A", ids[4:], "D@1")
    assert [a for a, t in plan.affected if t == FULL] == [f"P:passage-{i:03d}" for i in (0, 247, 248, 249)]
    assert sum(t == MECHANICAL for _, t in plan.affected) == 246 and len(plan.delta) == 1000
    for i in changed:
        artifact = f"P:passage-{i:03d}"
        if i in (1, 246):
            review(l, artifact, tier=MECHANICAL)
        else:
            refuses("review_tier_downgrade", review, l, artifact, tier=TARGETED)
            review(l, artifact)


def narrow_successor_cannot_clear_a_wider_finding():
    l = world()
    adopt(l, proposal("D@1"), IDS)
    whole = block(l, occurrences=IDS)
    part = block(l, occurrences=("unrelated",))
    resolve(l, whole, "withdrawn")
    adopt(l, proposal("D@2", "B", "D@1"), ("g1",), inquiry(l, "D@1", "a"))
    refuses("successor_does_not_cover_block", resolve, l, part, "resolved_by_successor")
    # Adoption marked D@1 superseded, so no second successor can be adopted.
    l.propose(proposal("D@2-b", "B", "D@1"))
    sid = scope(l, "D@2-b", ("unrelated",))
    refuses("invalid_supersession", l.preview_impact, "D@2-b", sid, l.head)


def later_successor_resolves_block():
    l = based()
    f = block(l)
    successor(l, "D@2", "B", "D@1")
    q = inquiry(l, "D@2", "blocked-successor")
    refuses("unresolved_blocking_finding", l.consider, q, "steward", "retained", "r", "source-reviewer-2")
    adopt(l, proposal("D@3", "C", "D@2"), inquiry=q)
    refuses("inactive_target", resolve, l, f)
    refuses("withdrawal_requires_full_scope", resolve, l, f, "withdrawn")
    resolve(l, f, "resolved_by_successor")
    l.assignment(l.head, "P", SOURCE, "g1")


# --- partial authorization, release, export and replay ------------------------

def release(l, refs, declared=None, custodian="release-custodian", reason=None, part=None, profile="P", head=None):
    declared = list(refs) if declared is None else declared
    return l.compile_candidate(l.head if head is None else head, profile, SOURCE, declared, list(refs.values()),
                               custodian, reason, part)


def approvals(l, profile="P"):
    return {f"{profile}:{o}": review(l, f"{profile}:{o}", "content " + o) for o in IDS}


def release_gates():
    l = based()
    refs = approvals(l)
    both, one = list(refs), {"P:g1": refs["P:g1"]}
    refuses("stale_governance", release, l, refs, head="old")
    refuses("unauthorized:release", release, l, refs, custodian="steward")
    for declared in ([], ["P:g1", "P:g1"], ["Q:g1"], ["absent"]):
        refuses("invalid_release_scope", release, l, refs, declared=declared)
    refuses("implicit_omission", release, l, one, reason="r")
    refuses("implicit_omission", release, l, one, part="")
    refuses("invalid_or_stale_partial_scope", release, l, one, part="absent")
    refuses("invalid_partial_scope", release, l, refs, reason="r")
    refuses("invalid_partial_scope", release, l, refs, part="absent")
    refuses("invalid_release_review", release, l, {"P:g1": "absent"}, declared=both)
    refuses("invalid_release_review", release, l, {"a": refs["P:g1"], "b": refs["P:g1"]}, declared=both)
    refuses("missing_or_extra_review", release, l, one, declared=both)
    refuses("unauthorized:release", release, l, refs, profile="Z")
    manifest = release(l, refs)
    assert release(l, refs) == manifest
    release(l, refs, reason="", part="")  # empty strings are recorded, not omitted
    l.export_release(manifest)
    l.replay(manifest)
    refuses("unknown_or_invalid_manifest", l.export_release, "absent")
    refuses("unknown_or_invalid_manifest", l.replay, "absent")
    review(l, "P:g1", disposition="rejected", reason="r")
    refuses("non_effective_rendering_review", release, l, refs)
    successor(l, "D@2", "B", "D@1")
    refuses("stale_rendering_binding", release, l, refs)
    l.replay(manifest)


def release_partial():
    l = based()
    refs = approvals(l)
    one = {"P:g1": refs["P:g1"]}
    a = l.authorize_partial
    refuses("stale_governance", a, "old", "P", SOURCE, ["P:g1"], "nobody", "")
    refuses("unauthorized:steward", a, l.head, "P", SOURCE, [], "agent", "")
    refuses("invalid_release_scope", a, l.head, "P", SOURCE, [], "steward", "")
    refuses("invalid_partial_scope", a, l.head, "P", SOURCE, ["P:g1"], "steward", " \x1c")
    refuses("invalid_partial_scope", a, l.head, "P", SOURCE, ["P:g1", "P:unrelated"], "steward", "r")
    part = a(l.head, "P", SOURCE, ["P:g1"], "steward", "omit one")
    refuses("invalid_or_stale_partial_scope", release, l, one, reason="other", part=part)
    refuses("invalid_or_stale_partial_scope", release, l, {"P:unrelated": refs["P:unrelated"]}, part=part)
    manifest = release(l, one, reason="omit one", part=part)
    l.export_release(manifest)
    l.replay(manifest)
    review(l, "P:g1", "revised")
    refuses("invalid_or_stale_partial_scope", release, l, one, part=part)
    l.register_artifact(Artifact("P:dup", "P", SOURCE, ("g1",)))
    refuses("ambiguous_source_coverage", a, l.head, "P", SOURCE, ["P:g1", "P:dup"], "steward", "r")
    bare = Ledger({SOURCE: IDS}, fixture_grants(SOURCE), [Artifact("P:g1", "P", SOURCE, ("g1",))])
    only = {"P:g1": review(bare, "P:g1")}
    refuses("incomplete_declared_source_coverage", release, bare, only)
    release(bare, only, part=bare.authorize_partial(bare.head, "P", SOURCE, ["P:g1"], "steward", "no slot"))


def release_history():
    """Carried-forward, blocked, adjudicated and retained history inside one release."""
    l = world((grant("source-reviewer-4", "source_reviewer"),))
    l.propose(proposal("D@1"))
    a, b = scope(l, "D@1"), scope(l, "D@1", IDS, "source-reviewer-2")
    l.adjudicate_scope("D@1", a, [a, b], "source-reviewer-3", "synthetic")
    _, _, plan = planned(l, proposal("D@1-other"))
    plan = digest(l.preview_impact("D@1", a, l.head))
    low = l.confirm_materiality(plan, "source-reviewer")
    high = l.confirm_materiality(plan, "source-reviewer-2", {"P:g1": FULL})
    l.adjudicate_materiality(plan, high, [low, high], "source-reviewer-4", "synthetic")
    l.adopt(plan, high, "steward", l.head)
    refs = approvals(l)
    first = release(l, refs)
    successor(l, "D@2", "A", "D@1")
    refs["P:g1"] = review(l, "P:g1", "content g1", MECHANICAL)
    second = release(l, refs)
    f = block(l, "D@2")
    refuses("blocking_finding", release, l, refs)
    part = l.authorize_partial(l.head, "P", SOURCE, ["P:unrelated"], "steward", "omit blocked")
    release(l, {"P:unrelated": refs["P:unrelated"]}, part=part)
    release(l, approvals(l, "Q"), profile="Q")
    resolve(l, f)
    q = inquiry(l, "D@2", "keep")
    l.consider(q, "steward", "retained", "r", "source-reviewer")
    refs["P:g1"] = review(l, "P:g1", "content g1")
    third = release(l, refs)
    for manifest in (first, second, third):
        l.export_release(manifest)
        l.replay(manifest)


SCRIPTS = (
    release_gates, release_partial, release_history,
    block_gates, block_dispositions, withdrawal_and_successor, blocker_survives_replanning_and_adoption,
    retention_of_blocked_target, qualify_gates, rendering_independence, change_then_revert,
    relevant_and_unrelated_history, unrelated_adoptions_keep_reviews, mixed_scope_reviews,
    narrow_successor_cannot_clear_a_wider_finding, later_successor_resolves_block,
    distinctness_releases_only_what_it_names,
    stale_head, stale_artifact_index, superseded_confirmation, different_reviewer_replacement,
    scope_adjudication, materiality_adjudication, overlapping_steward, contested_after_plan,
    agent_human_only,
    replan_after_escalation, replan_with_unresolved_conflict, incomparable_judgments,
    renamed_proposal_after_escalation,
    overwritten_adjudication, inherited_escalation_author_adopts,
    wrong_target_inquiry, unrelated_profile_between_preview_and_adopt, inquiries, self_retention,
    input_refusals, supersession_and_conflicts, mixed_tiers,
)


# Tests that replace a gate on one ledger to prove the release re-checks it. Any
# other excluded trace fails the export, so conformance cannot shrink unnoticed.
_RECHECK = "test_lineage_and_independence.ReleaseDecisionTests.test_T36_compiler_rechecks_"
GATE_REPLACED = {
    _RECHECK + "counted_source_judgments#1",
    _RECHECK + "counted_source_judgments#2",
    _RECHECK + "the_adjudicator_who_made_a_judgment_count#1",
    _RECHECK + "the_adopting_steward#1",
    *("test_release_records.ReleaseRecordTests.test_T44_A11_compile_refuses_a_block_lifted_by_a_participant"
      f"#{n}" for n in range(1, 4)),
    *("test_release_records.ReleaseRecordTests."
      f"test_T44_A11_compile_refuses_a_steward_lifting_what_it_took_part_in#{n}" for n in (2, 4, 6, 8)),
    *(f"test_release_authority.LateLiftTests.test_T45_{name}" for name in (
        *(f"a_sibling_restating_the_value_bars_the_steward#{n}" for n in range(1, 5)),
        *(f"a_sibling_nobody_distinguished_bars_the_steward#{n}" for n in (1, 2)),
        "a_distinction_made_after_the_lift_does_not_excuse_it#1",
        *(f"limit_a_log_put_in_another_order_is_the_genuine_release_of_that_order#{n}" for n in (1, 2)),
        "the_finding_says_which_decision_it_concerned#1", "the_block_reviewer_is_judged_the_same_way#1")),
    *("test_release_authority.AuthorityTests."
      f"test_T46_a_grant_given_afterwards_does_not_cover_an_earlier_judgment#{n}" for n in range(1, 5)),
}
# Tests that write a review record into the ledger to prove the release re-checks
# it. No call produced that state, so another implementation cannot reproduce it.
# Go covers these attacks with its own injected records. The ledger has no operation
# that changes an appointment, so tests of what a release remembers replace the table.
_INJECTED = "test_lineage_and_independence.CompilerTests.test_T36_compiler_"
STATE_INJECTED = {
    _INJECTED + "checks_the_predecessor_a_lower_tier_relies_on#1",
    _INJECTED + "rechecks_an_injected_non_independent_review#1",
    *(f"test_release_strictness.StrictReadingTests.test_T41_I5_compile_refuses_the_same_injected_reviews#{n}"
      for n in range(1, 5)),
    *(f"test_release_independence.ReleaseIndependenceTests.test_T42_{name}#1" for name in (
        "C1_a_predecessor_review_is_tied_the_same_way",
        "C1_an_approval_moved_to_an_ungoverned_snapshot_is_refused",
        "C1_an_equal_binding_does_not_hide_a_superseded_decision",
        "I3_an_exclusion_is_not_lifted_by_a_non_independent_distinction",
        "M1_a_review_tier_cannot_undercut_an_adopted_materiality",
        "M4_a_mechanical_review_keeps_the_content")),
    "test_release_independence.ReleaseHistoryTests.test_T43_an_adoption_is_logged_exactly_once#1",
    "test_release_authority.LateLiftTests."
    "test_T45_limit_a_log_put_in_another_order_is_the_genuine_release_of_that_order#1",
    "test_release_authority.AuthorityTests.test_T46_a_release_keeps_the_grants_its_judgments_were_made_under#1",
    "test_release_authority.AuthorityTests.test_T46_a_narrower_grant_held_later_does_not_replace_the_one_used#1",
    "test_release_authority.AuthorityTests."
    "test_T46_repeating_a_judgment_keeps_the_grant_it_was_first_made_under#1",
    *(f"test_release_authority.AuthorityTests.test_T46_a_grant_given_afterwards_does_not_cover_an_earlier_judgment#{n}"
      for n in range(1, 5)),
    "test_release_authority.ProfileIdentityTests.test_T47_an_appointment_changes_the_revision_and_no_dependency#1",
}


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


def record(scripts=SCRIPTS):
    """Run every scenario; return the recorder and its exportable traces."""
    with Recorder() as recorder:
        run_reference_tests(recorder)
        for script in scripts:
            recorder.label = "adversarial:" + script.__name__
            script()
            if not recorder.counts.get(recorder.label):
                raise AssertionError("script produced no trace: " + script.__name__)
    for mark, pinned in (("bypassed", GATE_REPLACED), ("injected", STATE_INJECTED)):
        excluded = {t["name"] for t in recorder.traces if mark in t}
        if excluded != pinned:
            raise SystemExit(f"unexpected {mark} traces: {sorted(excluded ^ pinned)}")
    return recorder, [t for t in recorder.traces if "bypassed" not in t and "injected" not in t]


def build_suite():
    return {"kind": KIND, "traces": record()[1]}


if __name__ == "__main__":
    print(json.dumps(build_suite(), sort_keys=True, separators=(",", ":")))
