"""RFD 0002 §8.1 (T44): every record of a release agrees with the others its act touched.

Each case takes a genuine release, makes one record contradict another, and then
re-addresses everything, as someone able to replace the trusted manifest ID could.
Both implementations must refuse it for the same reason. The finished bundles are
kept in fixtures/releases/forged-histories.json, which the Go tests read; run this
file with `--write` to regenerate it. Fixtures only.
"""
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

from prototype.decision_lifecycle import (
    Artifact, FULL, Ledger, MECHANICAL, Refusal, TARGETED, _History, _Transitions, _binding_at, _check_named_reviews,
    _check_rendering_independence, _check_scope, _profile_decisions, digest, encoded, replay_frozen,
)
from prototype.go_release_conformance import renamed
from test_lineage_and_independence import (
    R1, R2, R3, R4, R5, R6, S, adopt, grant, proposal, review, scope, successor, world,
)
from test_release_closure import compile_release, historical, readdressed

EVIDENCE = "invalid_historical_independence"
REVIEW = "non_independent_historical_review"
DECISION = "non_independent_historical_decision"
CHAIN = "invalid_historical_review"
UNHELD = "historical_authority_not_recorded"
UNREFERENCED = "unreferenced_frozen_dependency"
VECTORS = Path(__file__).parent / "fixtures" / "releases" / "forged-histories.json"


# --- re-addressing a whole history ---------------------------------------------

def snapshots(b):
    """Snapshot IDs, genesis first."""
    found, head = [], b["manifest"]["snapshot"]
    while head is not None:
        found.insert(0, head)
        head = b["independence"]["ancestry"][head]["predecessor"]
    return found


def rebuilt(b):
    """Recompute every digest and binding in history order. Tables are keyed by old IDs."""
    e, m, new = b["independence"], b["manifest"], {}
    proposals = {ref: digest(p) for ref, p in e["proposals"].items()}
    for sid, s in e["scopes"].items():
        s["proposal_digest"] = proposals[s["proposal"]]
        new[sid] = digest(s)
    scopes = {new[sid]: s for sid, s in e["scopes"].items()}
    current = "format" in m
    if current:
        new.update({fid: digest(f) for fid, f in e["blocks"]["findings"].items()})
    ancestry, adoptions, reviews, cuts, left = {}, {}, {}, {}, dict(e["reviews"])
    for old in snapshots(b):
        snap = renamed(e["ancestry"][old], new)
        if old in e["adoptions"]:
            record, was = renamed(e["adoptions"][old], new), e["ancestry"][old]["disposition"]
            plan, judgment = record["plan"], record["materiality"]
            plan.update(proposal_digest=proposals[plan["proposal"]], successor=dict(snap, disposition=[]))
            judgment["plan"] = new[was[1]] = digest(plan)
            new[was[2]] = digest(judgment)
            record["adjudications"] = {new.get(k, k): v for k, v in record["adjudications"].items()}
            snap["disposition"][1:3] = new[was[1]], new[was[2]]
        new[old] = digest(snap)
        ancestry[new[old]] = snap
        if old in e["adoptions"]:
            adoptions[new[old]] = record
        while ready := [r for r, x in left.items() if x["snapshot"] == old and x["prior"] not in left]:
            record = renamed(left.pop(ready[0]), new)
            if record["binding"] != "forged":
                record["binding"] = _binding_at(dict(e, scopes=scopes), snap, b["artifacts"][record["artifact"]])
            new[ready[0]] = digest(record)
            reviews[new[ready[0]]], cuts[new[ready[0]]] = record, e["cuts"][ready[0]]
    assert not left
    e.update(ancestry=ancestry, adoptions=adoptions, scopes=scopes, reviews=reviews, cuts=cuts)
    m.update(reviews=[new[r] for r in m["reviews"]], snapshot=new[m["snapshot"]])
    snap = b["snapshot"] = ancestry[m["snapshot"]]
    b["reviews"] = {r: reviews[r] for r in m["reviews"]}
    b["scopes"] = {sid: scopes[sid] for _, sid in snap["active"]}
    b["proposals"] = {ref: e["proposals"][ref] for ref, _ in snap["active"]}
    if b["partial"]:
        b["partial"] = renamed(b["partial"], new)
        m["partial_scope"] = digest(b["partial"])
    if not current:
        return b
    e["blocks"] = renamed(e["blocks"], new)
    for name, record in b["profiles"].items():
        record["decisions"] = [list(x) for x in _profile_decisions(name, dict(snap["active"]), b["proposals"])]
    return authorized(b)


def as_format_2(frozen):
    """The same release as format 2 froze it: no grants, no block positions, no lifted findings,
    and no log beyond the last review or adoption counted."""
    b = json.loads(frozen)
    e, m = b["independence"], b["manifest"]
    del e["authority"], e["blocks"], m["format"], m["profiles"]
    b["profiles"] = sorted(b["profiles"])
    del e["log"][max([*e["cuts"].values(), *(a["cut"] + 1 for a in e["adoptions"].values())]):]
    e["proposals"] = {x[0]: e["proposals"][x[0]] for x in e["log"] if x[2] == "authored"}
    return readdressed(b)[0]


STEWARD_KINDS = ("adopted", "retained", "block_disposed", "reopen_authorized")


def authorized(b):
    """Give every judgment a grant that covers it, as a forger would: a held one if it fits, else an invented one."""
    e, m = b["independence"], b["manifest"]
    old, grants = list(e["authority"]["grants"].values()), {}

    def grant_for(actor, role, on):
        fits = [g for g in old if (g["actor"], g["role"]) == (actor, role)
                and on["profile"] in g["profiles"] and on["source"] in g["sources"]]
        g = fits[0] if fits else {"actor": actor, "role": role, "profiles": [on["profile"]], "sources": [on["source"]],
                                  "human": actor != "agent"}
        grants[digest(g)] = g
        return digest(g)

    log = [grant_for(actor, "contributor" if kind == "authored" else
                     "steward" if kind in STEWARD_KINDS else "source_reviewer", e["proposals"][ref])
           for ref, actor, kind, _ in e["log"]]
    acts = {sid: [grant_for(s["reviewer"], "source_reviewer", s)] for sid, s in e["scopes"].items()}
    for a in e["adoptions"].values():
        acts[digest(a["materiality"])] = [grant_for(a["materiality"]["reviewer"], "source_reviewer",
                                                    e["proposals"][a["plan"]["proposal"]])]
    for rid, r in e["reviews"].items():
        acts[rid] = [grant_for(r["reviewer"], "rendering_reviewer", m)]
    for h, s in e["ancestry"].items():
        if s["disposition"] and s["disposition"][0] != "adopt":
            kind, _, first, second, _ = s["disposition"]
            acts[h] = [grant_for(first, "source_reviewer" if kind == "block" else "steward", m)]
            if kind != "block":
                acts[h].append(grant_for(second, "source_reviewer", m))
    if b["partial"]:
        acts[m["partial_scope"]] = [grant_for(b["partial"]["steward"], "steward", m)]
    e["authority"] = {"log": log, "acts": acts, "grants": grants}
    return b


# --- edits a forger combines ------------------------------------------------------

def adoption(b, ref):
    """(snapshot ID, record) of the adoption of `ref`."""
    return next((h, a) for h, a in b["independence"]["adoptions"].items() if a["plan"]["proposal"] == ref)


def by_reviewer(b, reviewer=R2, artifact="P:g1", **changes):
    rid = b["manifest"]["reviews"][b["manifest"]["declared"].index(artifact)]
    b["independence"]["reviews"][rid].update(reviewer=reviewer, **changes)
    return rid


def without(b, *gone):
    """Drop log entries (given by their first three fields), moving every position with them."""
    e = b["independence"]
    keep = [i for i, x in enumerate(e["log"]) if x[:3] not in [list(g) for g in gone]]
    assert len(keep) == len(e["log"]) - len(gone)

    def moved(at):
        return sum(i < at for i in keep)

    e["log"] = [e["log"][i] for i in keep]
    e["cuts"] = {k: moved(v) for k, v in e["cuts"].items()}
    if "blocks" in e:
        e["blocks"]["cuts"] = {k: moved(v) for k, v in e["blocks"]["cuts"].items()}
    for a in e["adoptions"].values():
        a["cut"] = moved(a["cut"])
        a["adjudications"] = {k: [who, moved(at)] for k, (who, at) in a["adjudications"].items()}


def inserted(b, at, *entries):
    e, n = b["independence"], len(entries)
    e["log"][at:at] = [list(x) for x in entries]
    for table in (e["cuts"], *([e["blocks"]["cuts"]] if "blocks" in e else [])):
        table.update({k: v + n * (v >= at) for k, v in table.items()})
    for a in e["adoptions"].values():
        a["cut"] += n * (a["cut"] >= at)
        a["adjudications"] = {k: [who, p + n * (p >= at)] for k, (who, p) in a["adjudications"].items()}


def reordered(b, log):
    """Replace the log by a permutation; adoptions follow their entries."""
    e = b["independence"]
    assert sorted(log) == sorted(e["log"])
    old, e["log"] = e["log"], log
    for h, at in e.get("blocks", {"cuts": {}})["cuts"].items():
        kind, _, first, *_ = e["ancestry"][h]["disposition"]
        if at < len(old) and old[at][1:3] == [first, "reported" if kind == "block" else "block_disposed"]:
            e["blocks"]["cuts"][h] = log.index(old[at])
    for h, a in e["adoptions"].items():
        a["cut"] = log.index([a["plan"]["proposal"], e["ancestry"][h]["disposition"][3], "adopted", ""])


def relogged(b):
    """Write the log entries of every block act and name each reporter as its ledger would have, after changing who acted."""
    e = b["independence"]
    if "blocks" not in e:
        return
    order, found = snapshots(b), {**b["findings"], **e["blocks"]["findings"]}
    kept = [i for i, x in enumerate(e["log"]) if x[2] not in ("reported", "block_disposed", "block_reviewed")]
    wrote, seen, base = {}, [], [e["log"][i] for i in kept]
    for h in order:
        if h in e["blocks"]["cuts"]:
            kind, finding, first, second, _ = e["ancestry"][h]["disposition"]
            on = found[finding]["target"]
            if kind == "block":
                found[finding]["reviewer"] = first
            entries = ([[on, first, "reported", ""]] if kind == "block" else
                       [[on, first, "block_disposed", ""], [on, second, "block_reviewed", ""]])
            wrote[h] = [x for x in entries if x not in seen]
            seen += wrote[h]

    def moved(at, depth):
        return sum(i < at for i in kept) + sum(len(wrote.get(h, ())) for h in order[:depth])
    places = {h: moved(at, order.index(h)) for h, at in e["blocks"]["cuts"].items()}
    e["cuts"] = {rid: moved(at, order.index(e["reviews"][rid]["snapshot"]) + 1) for rid, at in e["cuts"].items()}
    for h, a in e["adoptions"].items():
        a["cut"] = moved(a["cut"], order.index(h))
    settled = [(a, k, e["log"][at]) for a in e["adoptions"].values() for k, (_, at) in a["adjudications"].items()]
    for h in order:  # earlier acts first, so each place is already right
        if h in places:
            base[places[h]:places[h]] = wrote[h]
    e["log"], e["blocks"]["cuts"] = base, places
    for a, k, entry in settled:
        a["adjudications"][k][1] = base.index(entry)


def refound(b, **changes):
    """Change the one finding in force and follow its new ID everywhere."""
    (old, finding), = b["findings"].items()
    new = digest(dict(finding, **changes))
    done = renamed(b, {old: new})
    done["findings"] = {new: dict(finding, **changes)}
    b.update(done)


def unlisted(b, ref, dropped=()):
    """Adoption `ref` without some of the artifacts its plan lists."""
    a = adoption(b, ref)[1]
    for record, key in ((a["plan"], "affected"), (a["plan"], "prior_reviews"), (a["materiality"], "tiers")):
        record[key] = [x for x in record[key] if x[0] not in dropped]


def lifted(b, kind):
    return next(s for s in b["independence"]["ancestry"].values() if s["disposition"][:1] == [kind])


def rename(b, ref, was, kind, now):
    entry, = [x for x in b["independence"]["log"] if x[:3] == [ref, was, kind]]
    entry[1] = now


# --- genuine histories ------------------------------------------------------------

RENDERS = (grant(R2, "rendering_reviewer"), grant(R4, "rendering_reviewer"))


def exported(l, refs=None):
    return l.export_release(compile_release(l, refs=refs))


def partial(l, artifact="P:g1"):
    rid = review(l, artifact)
    part = l.authorize_partial(l.head, "P", S, [artifact], "steward", "synthetic")
    return l.export_release(l.compile_candidate(
        l.head, "P", S, [artifact], [rid], "release-custodian", partial_scope=part))


def superseded(included=("g1",), first=("g1",), before=False):
    """D@1, scoped by R2, is superseded by D@2."""
    l = world(*RENDERS)
    root = l.head
    if before:
        review(l, "P:g1")
    adopt(l, proposal("D@1"), first, scoper=R2, assessor=R3)
    successor(l, "D@2", "B", "D@1", included, scoper=R3, assessor=R3)
    return root, exported(l)


def blocked(disposition="retained", reporter=R2, reviewer=R4):
    l = world(*RENDERS)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    l.resolve_block(l.report_block("D@1", ["g1"], reporter, "synthetic", l.head), "steward", reviewer,
                    "synthetic", l.head, disposition)
    return exported(l)


def in_force():
    """A finding on `unrelated` still blocks it; only P:g1 is released."""
    l = world(*RENDERS)
    adopt(l, proposal("D@1"), ("g1", "unrelated"), scoper=R1, assessor=R3)
    l.report_block("D@1", ["unrelated"], R2, "synthetic", l.head)
    return partial(l)


def adjudicated():
    """The author's own scope counts because R4 selected it over R2's."""
    l = world(*RENDERS, grant("auth1", "contributor"), grant("auth1", "source_reviewer"))
    l.propose(proposal("D@1", author="auth1"))
    a, b = scope(l, "D@1", reviewer="auth1"), scope(l, "D@1", ("g1", "unrelated"), R2)
    l.adjudicate_scope("D@1", a, [a, b], R4, "synthetic")
    plan = digest(l.preview_impact("D@1", a, l.head))
    l.adopt(plan, l.confirm_materiality(plan, R3), "steward", l.head)
    return exported(l)


def judged_twice():
    """R4 selects one of two materiality judgments on D@2, made after D@1 took effect."""
    l = world(*RENDERS)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R1)
    l.propose(proposal("E@1", rule="other"))
    sid = scope(l, "E@1", reviewer=R1)
    plan = digest(l.preview_impact("E@1", sid, l.head))
    pair = [l.confirm_materiality(plan, R3), l.confirm_materiality(plan, R5)]
    l.adopt(plan, l.adjudicate_materiality(plan, pair[0], pair, R4, "synthetic"), "steward", l.head)
    return exported(l)


def judged_over():
    """R4 settles two materiality judgments on D@1 with a third."""
    l = world(*RENDERS)
    l.propose(proposal("D@1"))
    sid = scope(l, "D@1", reviewer=R1)
    plan = digest(l.preview_impact("D@1", sid, l.head))
    pair = [l.confirm_materiality(plan, R3), l.confirm_materiality(plan, R5)]
    l.adopt(plan, l.adjudicate_materiality(plan, None, pair, R4, "synthetic", {"P:g1": FULL}), "steward", l.head)
    return exported(l)


def withdrawn():
    """D@1 is withdrawn (stew2, R2), then succeeded by D@2, which resolves the finding."""
    l = world(*RENDERS, grant("stew2", "steward"))
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    finding = l.report_block("D@1", ["g1"], R5, "synthetic", l.head)
    l.resolve_block(finding, "stew2", R2, "synthetic", l.head, "withdrawn")
    successor(l, "D@2", "B", "D@1")
    l.resolve_block(finding, "steward", R4, "synthetic", l.head, "resolved_by_successor")
    return exported(l)


def still_withdrawn():
    """D@1 is withdrawn from `unrelated`, which stays blocked; E@1 is adopted on g1 and released."""
    l = world(*RENDERS)
    adopt(l, proposal("D@1"), ("unrelated",), scoper=R1, assessor=R3)
    finding = l.report_block("D@1", ["unrelated"], R5, "synthetic", l.head)
    l.resolve_block(finding, "steward", R4, "synthetic", l.head, "withdrawn")
    adopt(l, proposal("E@1", rule="other"), scoper=R1, assessor=R3)
    return partial(l)


def carried(value="B", tier=TARGETED):
    """P:g1's review answers the one change since its recorded predecessor."""
    l = world(*RENDERS)
    adopt(l, proposal("D@1"))
    refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
    successor(l, "D@2", value, "D@1", scoper=R3, assessor=R3)
    refs["P:g1"] = review(l, "P:g1", tier=tier)
    return exported(l, refs)


def replaced():
    """A full review of P:g1 replaces an earlier one and lists the change since."""
    l = world(*RENDERS)
    adopt(l, proposal("D@1"))
    first = review(l, "P:g1")
    successor(l, "D@2", "B", "D@1")
    return first, exported(l)


def reviewed_after_a_block():
    """A full review of P:g1 replaces an earlier one and lists a block raised and lifted since."""
    l = world(*RENDERS)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    review(l, "P:g1")
    l.resolve_block(l.report_block("D@1", ["g1"], R2, "synthetic", l.head), "steward", R4, "synthetic", l.head)
    return exported(l)


def two_rules():
    l = world(*RENDERS)
    adopt(l, proposal("D@0", "Z", rule="r0"), scoper=R1, assessor=R3)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    successor(l, "D@2", "B", "D@1", ("unrelated",), scoper=R3, assessor=R3)
    return exported(l)


def separated(times=1):
    """D@0, scoped by R2, was distinguished from D@1 before D@1 was adopted."""
    l = world(*RENDERS)
    l.propose(proposal("D@0", "Z"))
    scope(l, "D@0", reviewer=R2)
    l.propose(proposal("D@1"))
    l.determine_distinct("D@1", "D@0", R5, "synthetic")
    if times > 1:
        l.propose(proposal("D@9", "Y"))
        l.determine_distinct("D@9", "D@1", R5, "synthetic")
    sid = scope(l, "D@1", reviewer=R1)
    plan = digest(l.preview_impact("D@1", sid, l.head))
    l.adopt(plan, l.confirm_materiality(plan, R3), "steward", l.head)
    return exported(l)


def undivided():
    l = world(*RENDERS)
    l.propose(proposal("D@0", "Z"))
    scope(l, "D@0", reviewer=R2)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    return exported(l)


def kept():
    """D@1 is retained after reconsideration (steward, R2), then superseded."""
    l = world(*RENDERS)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    l.request("q", "D@1", "synthetic", "agent")
    l.consider("q", "steward", "accepted", "synthetic")
    l.consider("q", "steward", "retained", "synthetic", R2)
    successor(l, "D@2", "B", "D@1", scoper=R3, assessor=R3)
    return exported(l)


def twice_superseded():
    l = world(*RENDERS)
    adopt(l, proposal("D@1"))
    successor(l, "D@2", "B", "D@1")
    successor(l, "D@3", "C", "D@2")
    return exported(l)


def elsewhere():
    """Another profile's decision, released by nobody here."""
    l = world(*RENDERS)
    adopt(l, proposal("Q@1", profile="Q"))
    return exported(l)


def apart():
    l = world(*RENDERS)
    adopt(l, proposal("D@0", "Z", rule="r0"), ("unrelated",), scoper=R1, assessor=R3)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    return exported(l)


def reviewed_again():
    """A full review of P:g1 replaces another; nothing changed in between."""
    l = world(*RENDERS)
    adopt(l, proposal("D@1"))
    successor(l, "D@2", "B", "D@1")
    first = review(l, "P:g1")
    record, cut = json.loads(encoded(l._reviews[first])), l._review_cuts[first]
    return first, record, cut, exported(l)


STEWARD2 = (grant("stew2", "steward"), grant("stew2", "source_reviewer"))
# What stew2 does wrong, after the counted reviews or before them. Each act is
# (finding, reporter) or (finding, steward, reviewer); `free` is who really did it.
STEWARD_LIFTS = {
    "S1_its_own_finding": (False, lambda free: (("F1", free), ("F1", "stew2", R4))),
    "S2_its_own_finding_having_lifted_another": (
        True, lambda free: (("F1", R5), ("F1", "stew2", R4), ("F2", free), ("F2", "stew2", R4))),
    "S4_another_finding_on_a_decision_it_reported": (
        False, lambda free: (("F1", free), ("F2", R5), ("F1", "steward", R4), ("F2", "stew2", R4))),
    "S5_another_finding_having_reviewed_the_lift_of_one": (
        False, lambda free: (("F1", R5), ("F2", R5), ("F1", "steward", free), ("F2", "stew2", R4))),
}


def steward_lifts(name, free):
    """A ledger in which `free` does what would bar stew2, and what it would count."""
    before, acts = STEWARD_LIFTS[name][0], STEWARD_LIFTS[name][1](free)
    l, ids, refs = world(*RENDERS, *STEWARD2), {}, None
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    if not before:
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
    for finding, *who in acts:
        if len(who) == 1:
            ids[finding] = l.report_block("D@1", ["g1"], who[0], "synthetic " + finding, l.head)
        else:
            l.resolve_block(ids[finding], *who, "synthetic", l.head)
    return l, refs


def lifts_elsewhere():
    """stew2 reports on E@1, under another rule, and lifts a finding on D@1."""
    l = world(*RENDERS, *STEWARD2)
    adopt(l, proposal("E@1", rule="other"), ("unrelated",), scoper=R1, assessor=R3)
    l.resolve_block(l.report_block("E@1", ["unrelated"], "stew2", "synthetic", l.head), "steward", R4, "synthetic", l.head)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    l.resolve_block(l.report_block("D@1", ["g1"], R5, "synthetic", l.head), "stew2", R4, "synthetic", l.head)
    return exported(l)


def lifts_beside(undivided=False, counted_after=True, unclear=False, free="stew2"):
    """`free` reports on D@9, which steward lifts; then stew2 lifts a finding on D@1.

    Both decisions are in force throughout, so the first finding fits either. They
    share a rule, and are distinguished unless `undivided`; or with `unclear`, D@9
    is under another rule. stew2 had lifted one before, so the log shows no more.
    """
    l, refs = world(*RENDERS, *STEWARD2), None
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    l.resolve_block(l.report_block("D@1", ["g1"], R5, "synthetic first", l.head), "stew2", R4, "synthetic", l.head)
    adopt(l, proposal("D@9", "Z", rule="other" if unclear else "phrase"), ("unrelated",), scoper=R1, assessor=R3)
    if not (undivided or unclear):
        l.determine_distinct("D@1", "D@9", R6, "synthetic")
    if not counted_after:
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
    l.resolve_block(l.report_block("D@9", ["unrelated"], free, "synthetic", l.head), "steward", R4, "synthetic", l.head)
    l.resolve_block(l.report_block("D@1", ["g1"], R5, "synthetic", l.head), "stew2", R4, "synthetic", l.head)
    return exported(l, refs)


def lifts_late_beside(value, scoper=R2, distinct=False):
    """After everything counted, stew2 lifts a finding on D@1. `scoper` had scoped D@9 on the same rule."""
    l = world(*RENDERS, *STEWARD2)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    adopt(l, proposal("D@9", value), ("unrelated",), scoper=scoper, assessor=R3)
    refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
    if distinct:
        l.determine_distinct("D@1", "D@9", R6, "synthetic")
    l.resolve_block(l.report_block("D@1", ["g1"], R5, "synthetic", l.head), "stew2", R4, "synthetic", l.head)
    return exported(l, refs)


def partial_after_a_block():
    l = world(*RENDERS)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    l.resolve_block(l.report_block("D@1", ["g1"], R5, "synthetic", l.head), "steward", R4, "synthetic", l.head)
    return partial(l)


def world_authored_by(actor):
    l = world(*RENDERS, grant(actor, "contributor"))
    adopt(l, proposal("D@1", author=actor))
    return l


def on_two_profiles():
    """After everything counted, a finding on D@1 is lifted while Q@1 is in force on Q."""
    l = world(*RENDERS)
    adopt(l, proposal("Q@1", profile="Q"), scoper=R1, assessor=R3)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
    l.resolve_block(l.report_block("D@1", ["g1"], R5, "synthetic", l.head), "steward", R4, "synthetic", l.head)
    return exported(l, refs)


def lifts_under_two_rules():
    """R2's finding fits D@1 and E@1, on different rules. stew2 lifts it after the counted reviews."""
    l = world(*RENDERS, *STEWARD2)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    adopt(l, proposal("E@1", rule="other"), scoper=R1, assessor=R3)
    refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
    l.resolve_block(l.report_block("D@1", ["g1"], R2, "synthetic", l.head), "stew2", R4, "synthetic", l.head)
    return exported(l, refs)


def reports_after_lifting():
    l = world(*RENDERS, *STEWARD2)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    l.resolve_block(l.report_block("D@1", ["g1"], R5, "synthetic", l.head), "stew2", R4, "synthetic", l.head)
    l.resolve_block(l.report_block("D@1", ["g1"], "stew2", "synthetic", l.head), "steward", R4, "synthetic", l.head)
    return exported(l)


def lifts_for_the_ancestor():
    """R2 reports on D@2; stew2 then resolves a finding on D@1, which D@2 superseded. P:g1 was reviewed before."""
    l = world(*RENDERS, *STEWARD2)
    adopt(l, proposal("D@1"), ("unrelated",), scoper=R1, assessor=R3)
    old = l.report_block("D@1", ["unrelated"], R5, "synthetic", l.head)
    successor(l, "D@2", "B", "D@1", ("unrelated",), scoper=R1, assessor=R3)
    counted = review(l, "P:g1")
    l.resolve_block(l.report_block("D@2", ["unrelated"], R2, "synthetic", l.head), "steward", R4, "synthetic", l.head)
    l.resolve_block(old, "stew2", R4, "synthetic", l.head, "resolved_by_successor")
    part = l.authorize_partial(l.head, "P", S, ["P:g1"], "steward", "synthetic")
    return l.export_release(l.compile_candidate(
        l.head, "P", S, ["P:g1"], [counted], "release-custodian", partial_scope=part))


def undeclared():
    """A partial release discloses that P:g1b, which D@1 also reaches, is left out."""
    l = world(*RENDERS)
    l.register_artifact(Artifact("P:g1b", "P", S, ("g1",)))
    adopt(l, proposal("D@1"))
    refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
    part = l.authorize_partial(l.head, "P", S, list(refs), "steward", "synthetic")
    return l.export_release(l.compile_candidate(
        l.head, "P", S, list(refs), list(refs.values()), "release-custodian", partial_scope=part))


def blocked_since_reviewed():
    """P:g1 is reviewed, D@2 is adopted, a finding on its one occurrence is raised and lifted."""
    l = world(*RENDERS)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    first = review(l, "P:g1")
    record, cut = json.loads(encoded(l._reviews[first])), l._review_cuts[first]
    successor(l, "D@2", "B", "D@1", scoper=R1, assessor=R3)
    l.resolve_block(l.report_block("D@2", ["g1"], R2, "synthetic", l.head), "steward", R4, "synthetic", l.head)
    return first, record, cut, exported(l)


def overlapping():
    l = world(*RENDERS)
    adopt(l, proposal("D@0", "Z", rule="r0"), scoper=R1, assessor=R3)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    return exported(l)


def raised_again():
    """One finding is raised, lifted, raised again in the same words and lifted again."""
    l = world(*RENDERS)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    for _ in range(2):
        l.resolve_block(l.report_block("D@1", ["g1"], R2, "synthetic", l.head), "steward", R5, "synthetic", l.head)
    return exported(l)


def two_findings():
    """R2 and R4 each report; R4 lifts R2's finding and R5 lifts R4's."""
    l = world(*RENDERS)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    first = l.report_block("D@1", ["g1"], R2, "synthetic", l.head)
    second = l.report_block("D@1", ["g1"], R4, "synthetic", l.head)
    l.resolve_block(first, "steward", R4, "synthetic", l.head)
    l.resolve_block(second, "steward", R5, "synthetic", l.head)
    return exported(l)


def lifted_twice(recorded):
    """stew2 disposes a block on D@1 twice; in between R3 reports on it and scopes D@9, on the same rule.

    Unless something is `recorded` after it, the second is a withdrawal: a lifted
    finding could then have concerned E@1 instead.
    """
    l = world(*RENDERS, grant("stew2", "steward"), grant("stew2", "source_reviewer"))
    adopt(l, proposal("D@1"), ("unrelated",), scoper=R1, assessor=R1)
    for again in range(2):
        if again:
            l.propose(proposal("D@9", "Z"))
            scope(l, "D@9", reviewer=R3)
            l.resolve_block(l.report_block("D@1", ["unrelated"], R3, "synthetic", l.head), "steward", R4,
                            "synthetic", l.head)
            adopt(l, proposal("E@1", rule="other"), scoper=R1, assessor=R1)
            counted = review(l, "P:g1")
        l.resolve_block(l.report_block("D@1", ["unrelated"], R2, f"synthetic {again}", l.head), "stew2", R4,
                        "synthetic", l.head, "retained" if recorded or not again else "withdrawn")
    if recorded:
        return exported(l)
    part = l.authorize_partial(l.head, "P", S, ["P:g1"], "steward", "synthetic")
    return l.export_release(l.compile_candidate(
        l.head, "P", S, ["P:g1"], [counted], "release-custodian", partial_scope=part))


def around_a_block(again=False):
    """P:unrelated is reviewed before a block on g1 is raised and lifted, P:g1 after.

    `again`: the same people had done so before, so the log gains only D@9.
    """
    l = world(*RENDERS)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)

    def block():
        l.resolve_block(l.report_block("D@1", ["g1"], R2, "synthetic", l.head), "steward", R4, "synthetic", l.head)
    if again:
        block()
    refs = {"P:unrelated": review(l, "P:unrelated")}
    if again:
        l.propose(proposal("D@9", "Z"))
    block()
    return exported(l, {"P:g1": review(l, "P:g1"), **refs})


def whole_scope_widened(b):
    """D@1 also covered g1, so a finding on `unrelated` alone could not withdraw it."""
    e = b["independence"]
    scope_id = adoption(b, "D@1")[1]["plan"]["scope"]
    e["scopes"][scope_id].update(included=["g1", "unrelated"], excluded=[])
    a = adoption(b, "D@1")[1]
    a["plan"].update(delta=[["g1", [], ["D@1"]], ["unrelated", [], ["D@1"]]],
                     affected=[["P:g1", FULL], ["P:unrelated", FULL]],
                     prior_reviews=[["P:g1", None], ["P:unrelated", None]])
    a["materiality"]["tiers"] = [["P:g1", FULL], ["P:unrelated", FULL]]


# --- the cases ----------------------------------------------------------------------

def authority_cases(case):
    """Each judgment names a grant that covered it (T46). Edits come after re-addressing, which would repair them."""
    def authority(b):
        return b["independence"]["authority"]

    def regrant(b, slot, **changes):
        """The judgment at `slot`, (table, key, index), was made under an altered copy of its grant."""
        table, key, index = slot(b)
        named = authority(b)[table] if key is None else authority(b)[table][key]
        g = dict(authority(b)["grants"][named[index]], **changes)
        authority(b)["grants"][digest(g)] = g
        named[index] = digest(g)
        used = {*authority(b)["log"], *(x for xs in authority(b)["acts"].values() for x in xs)}
        authority(b)["grants"] = {k: v for k, v in authority(b)["grants"].items() if k in used}

    def entry(kind):
        return lambda b: ("log", None, next(i for i, x in enumerate(b["independence"]["log"]) if x[2] == kind))

    def act(find, index=0):
        return lambda b: ("acts", find(b), index)

    def transition(kind):
        return lambda b: next(h for h, s in b["independence"]["ancestry"].items() if s["disposition"][:1] == [kind])

    frozen = partial_after_a_block()
    case("control_authority", None, frozen)
    slots = {
        "an_author": entry("authored"), "an_adopting_steward": entry("adopted"), "a_logged_scoper": entry("scoped"),
        "a_counted_scope": act(lambda b: next(iter(b["independence"]["scopes"]))),
        "a_counted_materiality": act(lambda b: digest(adoption(b, "D@1")[1]["materiality"])),
        "a_reporter": act(transition("block")), "a_lifting_steward": act(transition("retained")),
        "a_block_reviewer": act(transition("retained"), 1),
        "a_rendering_reviewer": act(lambda b: b["manifest"]["reviews"][0]),
        "a_partial_release_steward": act(lambda b: b["manifest"]["partial_scope"])}
    for name, slot in slots.items():
        for what, changes in (("another_role", {"role": "release"}), ("another_actor", {"actor": "nobody"}),
                              ("another_profile", {"profiles": ["Q"]}), ("another_source", {"sources": ["other"]})):
            if what == "another_role" or name == "a_counted_scope":
                case(f"grant_of_{name}_is_for_{what}", UNHELD, frozen,
                     late=lambda b, slot=slot, changes=changes: regrant(b, slot, **changes))

    def unnamed(slot):
        def edit(b):
            table, key, index = slot(b)
            (authority(b)[table] if key is None else authority(b)[table][key])[index] = ""
        return edit
    case("a_logged_judgment_names_no_grant", UNHELD, frozen, late=unnamed(slots["a_logged_scoper"]))
    case("a_counted_judgment_names_no_grant", UNHELD, frozen, late=unnamed(slots["a_rendering_reviewer"]))
    case("a_counted_judgment_is_left_out", UNHELD, frozen,
         late=lambda b: authority(b)["acts"].pop(b["manifest"]["reviews"][0]))
    case("a_counted_judgment_names_two_grants", UNHELD, frozen,
         late=lambda b: authority(b)["acts"][b["manifest"]["reviews"][0]].append(
             authority(b)["acts"][b["manifest"]["reviews"][0]][0]))
    case("a_lift_names_one_grant", UNHELD, frozen, late=lambda b: authority(b)["acts"][transition("retained")(b)].pop())
    case("a_log_entry_has_no_grant", UNHELD, frozen, late=lambda b: authority(b)["log"].pop())
    case("the_grants_of_a_release_are_missing", "invalid_or_missing_frozen_dependency", frozen,
         late=lambda b: b["independence"].pop("authority"))
    case("a_grant_is_for_an_act_not_in_the_release", UNREFERENCED, frozen,
         late=lambda b: authority(b)["acts"].update(unknown=[]))

    def unused(b):
        g = dict(next(iter(authority(b)["grants"].values())), role="release")
        authority(b)["grants"][digest(g)] = g
    case("a_grant_nobody_used", UNREFERENCED, frozen, late=unused)

    def altered(**changes):
        def edit(b):
            next(g for g in authority(b)["grants"].values() if g["role"] == "steward").update(changes)
        return edit
    case("a_grant_is_not_the_one_its_digest_names", UNHELD, frozen, late=altered(profiles=["P"]))
    case("a_grant_lists_its_profiles_out_of_order", UNHELD, frozen,
         late=lambda b: regrant(b, slots["an_adopting_steward"], profiles=["Q", "P"]))
    case("a_grant_lists_its_sources_out_of_order", UNHELD, frozen,
         late=lambda b: regrant(b, slots["an_adopting_steward"], sources=[S, S]))

    def machine(actor):
        def edit(b):
            for g in authority(b)["grants"].values():
                g["human"] = g["human"] and g["actor"] != actor
            new = {k: digest(g) for k, g in authority(b)["grants"].items()}
            b["independence"]["authority"] = renamed(authority(b), new)
        return edit
    case("a_judgment_by_a_machine", UNHELD, frozen, late=machine("steward"))
    case("control_a_proposal_by_a_person", None, exported(world_authored_by("auth1")))

    def custodian(**changes):
        def edit(b):
            record = b["profiles"]["P"]
            g, = [g for g in record["grants"] if g["role"] == "release"]
            record["grants"].remove(g)
            record["grants"].append(dict(g, **changes))
            record["grants"].sort(key=lambda g: (g["actor"], g["role"], g["human"], g["sources"]))
            record["sources"] = sorted({s for g in record["grants"] for s in g["sources"]})
        return edit
    for name, changes in (("role", {"role": "steward"}), ("source", {"sources": ["other"]}), ("machine", {"human": False}),
                          ("person", {"actor": "nobody"})):
        case("the_custodian_held_no_release_grant_for_this_" + name, UNHELD, frozen, late=custodian(**changes))

    # A finding no longer in force could have concerned a decision on either profile, but not one on each.
    frozen = on_two_profiles()
    case("control_a_lift_on_either_profile", None, frozen)
    lift = transition("retained")
    case("an_actor_is_both_human_and_machine", UNHELD, frozen,
         late=lambda b: regrant(b, slots["an_author"], human=True))

    def one_each(b):
        regrant(b, act(lift), profiles=["P"])
        regrant(b, act(lift, 1), profiles=["Q"])
    case("a_lift_by_people_appointed_to_different_profiles", UNHELD, frozen, late=one_each)
    for profile, code in (("P", None), ("Q", UNHELD)):  # the finding was on P
        case(("control_" if code is None else "") + "a_lift_by_people_appointed_to_" + profile, code, frozen,
             late=lambda b, profile=profile: [regrant(b, slot, profiles=[profile]) for slot in (act(lift), act(lift, 1))])


def narrowed():
    """A finding on `unrelated` is resolved by D@2, which no longer covers g1 as D@1 did."""
    l = world(*RENDERS)
    adopt(l, proposal("D@1"), ("g1", "unrelated"), scoper=R1, assessor=R3)
    finding = l.report_block("D@1", ["unrelated"], R5, "synthetic", l.head)
    successor(l, "D@2", "B", "D@1", ("unrelated",), scoper=R1, assessor=R3)
    l.resolve_block(finding, "steward", R4, "synthetic", l.head, "resolved_by_successor")
    return exported(l)


def one_of_two_withdrawn():
    """D@1 and E@1 are both on `unrelated`; a finding on D@1 withdraws it."""
    l = world(*RENDERS)
    adopt(l, proposal("E@1", rule="other"), ("unrelated",), scoper=R1, assessor=R3)
    adopt(l, proposal("D@1"), ("unrelated",), scoper=R1, assessor=R3)
    l.resolve_block(l.report_block("D@1", ["unrelated"], R5, "synthetic", l.head), "steward", R4, "synthetic", l.head,
                    "withdrawn")
    return partial(l)


def lifted_again_by(*people):
    """Blocks on D@1 are lifted by each (steward, reviewer) in turn; before the last, someone writes D@9."""
    l = world(*RENDERS, *STEWARD2)
    adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
    for n, (steward, reviewer) in enumerate(people):
        if n == len(people) - 1:
            l.propose(proposal("D@9", "Z"))
        l.resolve_block(l.report_block("D@1", ["g1"], R2, f"synthetic {n}", l.head), steward, reviewer,
                        "synthetic", l.head)
    return exported(l)


def block_cases(case):
    """Format 3 records where each block act stands and the finding it was about (T45)."""
    def act(b, kind, last=False):
        found = [h for h in snapshots(b) if b["independence"]["ancestry"][h]["disposition"][:1] == [kind]]
        return found[-1 if last else 0]

    def at(kind, change, last=False):
        def edit(b):
            cuts, h = b["independence"]["blocks"]["cuts"], act(b, kind, last)
            cuts[h] = change(cuts[h], b)
        return edit

    def recorded(b):
        (fid, finding), = b["independence"]["blocks"]["findings"].items()
        return fid, finding

    frozen = lifts_late_beside("Z", "stew2", distinct=True)
    case("control_a_late_lift_beside_a_proposal_found_distinct", None, frozen)

    def found_distinct_since(b):
        log = b["independence"]["log"]
        pair = [x for x in log if x[2] == "distinguished"]
        first = log.index(pair[0])
        for x in pair:
            log.remove(x)
        log += pair
        cuts = b["independence"]["blocks"]["cuts"]
        cuts.update({h: n - 2 for h, n in cuts.items() if n > first})
    case("a_late_lift_beside_a_proposal_found_distinct_since", DECISION, frozen, found_distinct_since)
    def said_to_follow_it(b):
        """It claims to have been made after the distinction, though its entries stand before."""
        found_distinct_since(b)
        cuts = b["independence"]["blocks"]["cuts"]
        cuts[act(b, "retained")] = len(b["independence"]["log"])
    case("a_late_lift_is_said_to_follow_the_distinction", DECISION, frozen, said_to_follow_it)
    case("a_late_lift_beside_a_proposal_never_found_distinct", DECISION, frozen,
         lambda b: without(b, ("D@1", R6, "distinguished"), ("D@9", R6, "distinguished")))

    frozen = lifts_late_beside("Z")
    for kind in ("block", "retained"):
        for name, change in (("early", lambda n, b: n - 1), ("late", lambda n, b: n + 1), ("first", lambda n, b: 0),
                             ("beyond_the_log", lambda n, b: len(b["independence"]["log"]) + 1)):
            case(f"a_{kind}_stands_{name}", EVIDENCE, frozen, at(kind, change))
    case("a_repeated_lift_stands_before_the_block_it_lifts", EVIDENCE, raised_again(),
         at("retained", lambda n, b: b["independence"]["blocks"]["cuts"][act(b, "block")], last=True))
    case("a_repeated_lift_stands_after_what_followed", EVIDENCE, around_a_block(again=True),
         at("retained", lambda n, b: n + 1, last=True))
    case("a_lift_is_logged_the_wrong_way_round", EVIDENCE, frozen, lambda b: b["independence"]["log"].insert(
        -1, b["independence"]["log"].pop()))
    case("a_block_act_was_never_logged", EVIDENCE, frozen, lambda b: b["independence"]["log"].pop())
    case("a_block_entry_no_act_wrote", EVIDENCE, frozen, lambda b: inserted(
        b, b["independence"]["blocks"]["cuts"][act(b, "block")], ("D@9", R4, "reported", "")))
    case("a_log_runs_past_the_last_block_act", UNREFERENCED, frozen, lambda b: (
        b["independence"]["log"].append(["D@7", "agent", "authored", ""]),
        b["independence"]["proposals"].update({"D@7": dict(b["independence"]["proposals"]["D@1"], ref="D@7")})))

    two = lifts_under_two_rules()

    def about(ref):
        def edit(b):
            recorded(b)[1].update(target=ref, proposal_digest=digest(b["independence"]["proposals"][ref]))
        return edit
    case("control_a_finding_is_about_what_it_was_about", None, two, about("D@1"))
    case("a_finding_is_said_to_concern_another_decision", EVIDENCE, two, about("E@1"))
    for field, value in (("occurrences", ["g1", "unrelated"]), ("occurrences", []), ("proposal_digest", "x"),
                         ("profile", "Q"), ("reviewer", "nobody")):
        case(f"a_lifted_finding_misstates_its_{field}_{len(value)}", EVIDENCE, two,
             lambda b, field=field, value=value: recorded(b)[1].update({field: value}))
    case("a_lifted_finding_is_not_the_one_its_digest_names", EVIDENCE, two,
         late=lambda b: recorded(b)[1].update(reason="x"))
    case("a_lifted_finding_is_missing", EVIDENCE, two, late=lambda b: b["independence"]["blocks"]["findings"].clear())
    case("a_block_position_is_missing", EVIDENCE, two,
         late=lambda b: b["independence"]["blocks"]["cuts"].pop(act(b, "retained")))
    case("a_release_records_no_block_acts", "invalid_or_missing_frozen_dependency", two,
         late=lambda b: b["independence"].pop("blocks"))
    case("a_block_position_nothing_made", UNREFERENCED, two,
         late=lambda b: b["independence"]["blocks"]["cuts"].update(unknown=0))

    def unraised(b):
        finding = dict(recorded(b)[1], reason="never raised")
        b["independence"]["blocks"]["findings"][digest(finding)] = finding
    case("a_finding_nobody_raised", UNREFERENCED, two, late=unraised)
    case("a_finding_in_force_is_recorded_twice", UNREFERENCED, in_force(),
         late=lambda b: b["independence"]["blocks"]["findings"].update(b["findings"]))

    frozen = narrowed()
    case("control_a_narrower_successor_resolves_what_it_covers", None, frozen)
    case("a_successor_resolves_what_it_does_not_cover", EVIDENCE, frozen,
         lambda b: recorded(b)[1].update(occurrences=["g1", "unrelated"]))

    def other_withdrawn(b):
        """The finding is on D@1, but E@1 is what stops being in force."""
        order, ancestry = snapshots(b), b["independence"]["ancestry"]
        ancestry[order[-1]]["active"] = [x for x in ancestry[order[-2]]["active"] if x[0] == "D@1"]
    case("a_withdrawal_removes_another_decision", EVIDENCE, one_of_two_withdrawn(), other_withdrawn)

    frozen = lifted_again_by(("steward", R4), ("stew2", R5), ("stew2", R4))
    case("control_three_lifts", None, frozen)

    def alone(b):
        """Each half of the last lift has a second person in the log, from another lift."""
        b["independence"]["ancestry"][act(b, "retained", last=True)]["disposition"][3] = "stew2"
        relogged(b)
    case("a_block_is_lifted_by_one_person", DECISION, frozen, alone)

    def written_by_the_reviewer(b):
        rename(b, "D@9", "agent", "authored", R4)
        b["independence"]["proposals"]["D@9"]["author"] = R4
    case("a_reviewer_of_an_earlier_lift_has_since_written_a_sibling", DECISION, frozen, written_by_the_reviewer)
    case("a_review_stands_between_the_entries_of_a_lift", EVIDENCE, blocked(), lambda b: b["independence"][
        "cuts"].update(dict.fromkeys(b["independence"]["cuts"], len(b["independence"]["log"]) - 1)))
    case("a_successor_resolves_a_finding_on_itself", EVIDENCE, blocked(), lambda b: b["independence"]["ancestry"][
        act(b, "retained")]["disposition"].__setitem__(0, "resolved_by_successor"))


def cases():
    """(name, expected refusal or None, genuine bundle, edit)"""
    out = []

    def case(name, code, frozen, *edits, late=None):
        """`late` is applied after re-addressing: only the direct commitments follow it."""
        out.append((name, code, frozen, edits, late))

    def both(name, code, frozen, *edits, earlier=...):
        """The case, and the same in format 2, which has to infer what format 3 records."""
        case(name, code, frozen, *edits)
        was = code if earlier is ... else earlier
        case(("format_2_" if was == code else "limit_format_2_") + name, was, as_format_2(frozen), *edits)

    authority_cases(case)
    block_cases(case)
    # Supersession: the parent is on record, on the same rule, and had taken effect.
    _, frozen = superseded()
    case("control_superseded_participant", REVIEW, frozen, by_reviewer)

    def deleted(b):
        e = b["independence"]
        (h1, _), (h2, a2) = adoption(b, "D@1"), adoption(b, "D@2")
        root = e["ancestry"][h1]["predecessor"]
        without(b, *[x[:3] for x in e["log"] if x[0] == "D@1"])
        del e["adoptions"][h1], e["ancestry"][h1], e["proposals"]["D@1"]
        e["ancestry"][h2]["predecessor"] = a2["plan"]["base"] = root
        used = {sid for s in e["ancestry"].values() for _, sid in s["active"]}
        e["scopes"] = {k: v for k, v in e["scopes"].items() if k in used}
        a2["plan"]["delta"] = [["g1", [], ["D@2"]]]
        a2["plan"]["affected"] = a2["materiality"]["tiers"] = [["P:g1", FULL]]
    case("A1_a_superseded_ancestor_is_deleted", EVIDENCE, frozen, by_reviewer, deleted)
    case("A9_a_superseding_adoption_names_no_inquiry", EVIDENCE, frozen,
         lambda b: b["independence"]["ancestry"][adoption(b, "D@2")[0]]["disposition"].__setitem__(4, ""))
    case("A9_an_adoption_that_supersedes_nothing_names_an_inquiry", EVIDENCE, frozen,
         lambda b: b["independence"]["ancestry"][adoption(b, "D@1")[0]]["disposition"].__setitem__(4, "q"))
    _, frozen = superseded(("g1", "unrelated"), ("unrelated",))
    case("A17_a_successor_is_on_another_rule_key", EVIDENCE, frozen, by_reviewer,
         lambda b: (b["independence"]["proposals"]["D@1"].update(rule="other"),
                    adoption(b, "D@2")[1]["plan"].update(
                        delta=[["g1", [], ["D@2"]], ["unrelated", ["D@1"], ["D@1", "D@2"]]])))

    # Blocks: each act in the chain has its entries, each entry its act.
    frozen = blocked()
    case("control_reporter", REVIEW, frozen, by_reviewer)
    case("A2_a_report_is_missing_from_the_log", EVIDENCE, frozen, by_reviewer,
         lambda b: without(b, ("D@1", R2, "reported")))
    case("A2b_a_block_review_is_missing_from_the_log", EVIDENCE, frozen,
         lambda b: (by_reviewer(b, R4), without(b, ("D@1", R4, "block_reviewed"))))
    case("A2_a_report_is_logged_for_someone_else", EVIDENCE, frozen, by_reviewer,
         lambda b: rename(b, "D@1", R2, "reported", "nobody"))
    case("A2_a_block_is_logged_without_a_transition", EVIDENCE, frozen,
         lambda b: b["independence"]["log"].append(["D@1", R5, "reported", ""]),
         lambda b: b["independence"]["cuts"].update(dict.fromkeys(b["independence"]["cuts"], 8)))
    case("a_block_transition_names_no_second_person", EVIDENCE, frozen,
         lambda b: lifted(b, "block")["disposition"].__setitem__(3, R5))
    frozen = in_force()
    case("control_reporter_of_a_block_in_force", REVIEW, frozen, by_reviewer)
    case("A2c_the_finding_in_force_names_a_reporter_the_log_does_not", EVIDENCE, frozen, by_reviewer,
         lambda b: without(b, ("D@1", R2, "reported")))

    def other_reporter(b):
        rename(b, "D@1", R2, "reported", "nobody")
        lifted(b, "block")["disposition"][2] = "nobody"
    case("A2c_the_finding_in_force_names_a_reporter_the_chain_does_not", EVIDENCE, frozen, by_reviewer,
         other_reporter)

    # A block is lifted by two people independent of it.
    def lift(steward, reviewer):
        def edit(b):
            d = lifted(b, "retained")["disposition"]
            for slot, now, kind in ((2, steward, "block_disposed"), (3, reviewer, "block_reviewed")):
                if now:
                    rename(b, "D@1", d[slot], kind, now)
                    d[slot] = now
        return edit
    frozen = blocked(reporter=R5)
    for name, code, steward, reviewer in (("its_reporter", DECISION, None, R5), ("one_person", EVIDENCE, None, "steward"),
                                          ("a_source_participant", DECISION, R1, None),
                                          ("the_author", DECISION, None, "agent")):
        case("A11_a_block_is_lifted_by_" + name, code, frozen, lift(steward, reviewer))

    # Order inside the log.
    l_frozen = adjudicated()
    case("control_author_confirmed_own_scope", DECISION, l_frozen,
         lambda b: without(b, ("D@1", R4, "adjudicated")),
         lambda b: adoption(b, "D@1")[1].update(adjudications={}))

    def scoped_last(b):
        by_reviewer(b)
        e = b["independence"]
        entry = ["D@1", R2, "scoped", ""]
        for chosen in adoption(b, "D@1")[1]["adjudications"].values():
            chosen[1] -= 1
        reordered(b, [x for x in e["log"] if x != entry] + [entry])
        e["cuts"] = {k: len(e["log"]) - (k in b["manifest"]["reviews"][:1]) for k in e["cuts"]}
    case("A3_a_participation_is_logged_after_adoption_closed_it", EVIDENCE, l_frozen, scoped_last)

    def selected_first(b):
        log = b["independence"]["log"]
        entry = log.pop(next(i for i, x in enumerate(log) if x[1:3] == ["auth1", "scoped"]))
        at = next(i for i, x in enumerate(log) if x[2] == "adjudicated")
        log.insert(at + 1, entry)
        for chosen in adoption(b, "D@1")[1]["adjudications"].values():
            chosen[1] = at
    case("A4_an_adjudication_precedes_the_record_it_selected", EVIDENCE, l_frozen, selected_first)
    frozen = judged_twice()
    case("control_materiality_adjudicated", None, frozen)

    def judged_early(b):
        e = b["independence"]
        mine = [x for x in e["log"] if x[0] == "E@1" and x[2] != "adopted"]
        rest = [x for x in e["log"] if x not in mine]
        reordered(b, mine + rest)
        for chosen in adoption(b, "E@1")[1]["adjudications"].values():
            chosen[1] = mine.index(["E@1", R4, "adjudicated", ""])
    case("A4_a_materiality_adjudication_precedes_its_own_plan", EVIDENCE, frozen, judged_early)
    frozen = judged_over()
    case("control_materiality_settled_by_a_third_judgment", None, frozen)

    def settled_first(b):
        log = b["independence"]["log"]
        at = min(i for i, x in enumerate(log) if x[2] == "assessed")
        entry = log.pop(next(i for i, x in enumerate(log) if x[2] == "adjudicated"))
        log.insert(at, entry)
        for chosen in adoption(b, "D@1")[1]["adjudications"].values():
            chosen[1] = at
    case("A4_a_third_judgment_settles_nothing_yet_recorded", EVIDENCE, frozen, settled_first)
    case("a_plan_looks_up_a_review_for_nothing", EVIDENCE, frozen,
         lambda b: adoption(b, "D@1")[1]["plan"]["prior_reviews"].append(["P:z", None]))
    case("a_plan_demands_no_tier", EVIDENCE, elsewhere(),
         lambda b: adoption(b, "Q@1")[1]["plan"]["affected"][0].__setitem__(1, 0))
    case("a_judgment_exceeds_every_tier", EVIDENCE, frozen,
         lambda b: adoption(b, "D@1")[1]["materiality"]["tiers"][0].__setitem__(1, FULL + 1))
    case("a_review_of_an_adoption_stands_before_it", EVIDENCE, frozen,
         lambda b: b["independence"].update(cuts=dict.fromkeys(
             b["independence"]["cuts"], adoption(b, "D@1")[1]["cut"])))

    frozen = withdrawn()
    case("control_withdrawal_reviewer", REVIEW, frozen, by_reviewer)

    def withdrawal_last(b):
        by_reviewer(b)
        e = b["independence"]
        late = [x for x in e["log"] if x[1] in ("stew2", R2) and x[2].startswith("block_")]
        reordered(b, [x for x in e["log"] if x not in late] + late)
        n, first = len(e["log"]), b["manifest"]["reviews"][0]
        e["cuts"] = {k: n - 2 if k == first else n for k in e["cuts"]}
    case("A8_a_withdrawal_is_logged_after_a_later_adoption", EVIDENCE, frozen, withdrawal_last)
    frozen = kept()
    case("control_retention_reviewer", REVIEW, frozen, by_reviewer)

    def retained_late(b):
        by_reviewer(b)
        e = b["independence"]
        late = [x for x in e["log"] if x[2] in ("retained", "retention_reviewed")]
        reordered(b, [x for x in e["log"] if x not in late] + late)
        n, first = len(e["log"]), b["manifest"]["reviews"][0]
        e["cuts"] = {k: n - 2 if k == first else n for k in e["cuts"]}
    case("A8_a_retention_is_logged_after_the_decision_ended", EVIDENCE, frozen, retained_late)
    case("a_retention_has_its_second_person", EVIDENCE, frozen, by_reviewer,
         lambda b: without(b, ("D@1", R2, "retention_reviewed")))
    case("a_retention_reviewer_is_independent", DECISION, frozen,
         lambda b: rename(b, "D@1", R2, "retention_reviewed", "agent"))

    frozen = still_withdrawn()

    def retained_when_withdrawn(b):
        b["independence"]["log"] += [["D@1", "steward", "retained", ""], ["D@1", "nobody", "retention_reviewed", ""]]
        b["independence"]["cuts"] = dict.fromkeys(b["independence"]["cuts"], len(b["independence"]["log"]))
    case("a_retention_is_logged_when_the_decision_was_withdrawn", EVIDENCE, frozen, retained_when_withdrawn)

    # Plans: what they changed, what that reaches and which review they found.
    root, frozen = superseded(("unrelated",), before=True)
    case("control_plans_name_the_selected_review", REVIEW, frozen, by_reviewer)

    def moved_back(prior):
        def edit(b):
            named = adoption(b, "D@1")[1]["plan"]["prior_reviews"][0][1]
            rid = by_reviewer(b, snapshot=root, prior=named if prior else None, transitions=[])
            b["independence"]["cuts"][rid] = 0
        return edit
    case("A5_a_plan_names_a_review_already_replaced", EVIDENCE, frozen, moved_back(True))
    case("A5_a_plan_names_a_review_that_nothing_followed", EVIDENCE, frozen, moved_back(False))
    root, frozen = superseded(("unrelated",))

    def omitted(b):
        rid = by_reviewer(b, snapshot=root)
        b["independence"]["cuts"][rid] = 0
        for a in b["independence"]["adoptions"].values():
            for record, key in ((a["plan"], "affected"), (a["plan"], "prior_reviews"), (a["materiality"], "tiers")):
                record[key] = [x for x in record[key] if x[0] != "P:g1"]
        # Something else covered it, for all the bundle can say.
        first = adoption(b, "D@1")[1]
        first["plan"]["affected"] = first["materiality"]["tiers"] = [["P:other", FULL]]
        first["plan"]["prior_reviews"] = [["P:other", None]]
    case("A6_a_plan_omits_a_reviewed_artifact_it_changed", EVIDENCE, frozen, omitted)

    def rescoped(included, excluded):
        def edit(b):
            by_reviewer(b)
            for s in b["independence"]["scopes"].values():
                if s["proposal"] == "D@1":
                    s.update(included=included, excluded=excluded)
        return edit
    case("A6b_a_plan_misstates_what_it_changed", EVIDENCE, frozen, rescoped(["unrelated"], ["g1"]))
    case("a_scope_does_not_decide_every_occurrence", EVIDENCE, frozen,
         rescoped([], ["unrelated"]),
         lambda b: adoption(b, "D@1")[1]["plan"].update(delta=[], affected=[], prior_reviews=[]),
         lambda b: adoption(b, "D@1")[1]["materiality"].update(tiers=[]),
         lambda b: adoption(b, "D@2")[1]["plan"].update(
             delta=[["unrelated", [], ["D@2"]]], affected=[["P:unrelated", FULL]], prior_reviews=[["P:unrelated", None]]),
         lambda b: adoption(b, "D@2")[1]["materiality"].update(tiers=[["P:unrelated", FULL]]))

    def understated(b):
        a = adoption(b, "D@1")[1]
        a["plan"]["affected"] = a["materiality"]["tiers"] = [["P:g1", TARGETED]]
    case("A6_a_plan_understates_the_tier_its_change_demands", EVIDENCE, frozen, understated)
    case("A12_two_decisions_of_one_rule_overlap_in_an_ancestor", EVIDENCE, two_rules(),
         lambda b: b["independence"]["proposals"]["D@0"].update(rule="phrase"),
         lambda b: adoption(b, "D@1")[1]["plan"].update(delta=[["g1", ["D@0"], ["D@1"]]]),
         lambda b: adoption(b, "D@2")[1]["plan"].update(
             delta=[["g1", ["D@1"], ["D@0"]], ["unrelated", [], ["D@2"]]]))
    frozen = undivided()
    case("control_lineage_participant", REVIEW, frozen, by_reviewer)

    def slipped_in(b):
        by_reviewer(b)
        inserted(b, adoption(b, "D@1")[1]["cut"],
                 ("D@1", R5, "distinguished", "D@0"), ("D@0", R5, "distinguished", "D@1"))
    case("A7_a_plan_does_not_count_a_logged_distinction", EVIDENCE, frozen, slipped_in)
    frozen = separated()
    case("control_distinguished_participant", None, frozen, by_reviewer)

    def halfway(b):
        rid = b["manifest"]["reviews"][1]
        at = next(i for i, x in enumerate(b["independence"]["log"]) if x[2] == "distinguished")
        head = snapshots(b)[0]
        b["independence"]["reviews"][rid].update(snapshot=head)
        b["independence"]["cuts"][rid] = at + 1
    case("a_review_stands_inside_a_distinction", EVIDENCE, frozen, halfway)

    # Reviews: the transitions they list.
    case("control_targeted", None, carried())
    case("control_mechanical", None, carried("A", MECHANICAL))
    case("A13_a_targeted_review_lists_no_transition", CHAIN, carried(),
         lambda b: by_reviewer(b, "rendering-reviewer", transitions=[]))
    first, frozen = replaced()
    case("control_replaced", None, frozen)
    case("A13_a_full_review_lists_a_transition_that_did_not_reach_it", EVIDENCE, frozen,
         lambda b: by_reviewer(b, "rendering-reviewer", artifact="P:unrelated",
                               transitions=[[snapshots(b)[-1], None, None]]))
    case("A13_a_full_review_lists_a_change_older_than_what_it_replaced", EVIDENCE, frozen,
         lambda b: by_reviewer(b, "rendering-reviewer", transitions=[
             [h, *b["independence"]["ancestry"][h]["disposition"][1:3]] for h in snapshots(b)[1:]]))
    case("A5_a_full_review_replaces_a_review_no_plan_names", EVIDENCE, frozen,
         lambda b: by_reviewer(b, "rendering-reviewer", prior="0" * 64))

    case("a_review_is_not_the_one_its_digest_names", EVIDENCE, carried(), late=lambda b: next(
        x for x in b["independence"]["reviews"].values() if x["tier"] == FULL and x["artifact"] == "P:g1").update(
            reason="x"))
    case("a_predecessor_review_was_not_an_approval", EVIDENCE, carried(), lambda b: next(
        x for x in b["independence"]["reviews"].values() if x["tier"] == FULL and x["artifact"] == "P:g1").update(
            disposition="rejected"))
    case("a_predecessor_review_is_bound_to_something_else", EVIDENCE, carried(), lambda b: next(
        x for x in b["independence"]["reviews"].values() if x["tier"] == FULL and x["artifact"] == "P:g1").update(
            binding="forged"))
    case("an_artifact_counts_one_review", EVIDENCE, carried(), late=lambda b: b["manifest"]["reviews"].__setitem__(
        1, b["manifest"]["reviews"][0]))
    case("A13_a_full_review_misnames_the_plan_of_a_transition", EVIDENCE, frozen,
         lambda b: by_reviewer(b, "rendering-reviewer", transitions=[
             [snapshots(b)[-1], "x", b["independence"]["ancestry"][snapshots(b)[-1]]["disposition"][2]]]))
    case("A13_a_full_review_repeats_a_transition", EVIDENCE, frozen,
         lambda b: by_reviewer(b, "rendering-reviewer", transitions=[
             [snapshots(b)[-1], *b["independence"]["ancestry"][snapshots(b)[-1]]["disposition"][1:3]]] * 2))
    frozen = reviewed_after_a_block()
    case("control_reviewed_after_a_block", None, frozen)
    case("A13_a_full_review_repeats_a_block", EVIDENCE, frozen,
         lambda b: next(x for x in b["independence"]["reviews"].values() if x["transitions"]).update(
             transitions=[[h, None, None] for h in snapshots(b)[-2:] for _ in range(2)]))
    case("A13_a_targeted_review_lists_a_change_its_predecessor_had_seen", CHAIN, carried(),
         lambda b: by_reviewer(b, "rendering-reviewer", transitions=[
             [snapshots(b)[1], *b["independence"]["ancestry"][snapshots(b)[1]]["disposition"][1:3]]]))
    _, frozen = superseded()
    case("A13_a_first_review_lists_transitions", EVIDENCE, frozen,
         lambda b: by_reviewer(b, "rendering-reviewer", transitions=[
             [h, *b["independence"]["ancestry"][h]["disposition"][1:3]] for h in snapshots(b)[1:]]))

    first, record, cut, frozen = reviewed_again()
    case("control_reviewed_again", None, frozen)

    def unprompted(b):
        """Below full although nothing changed since the predecessor."""
        h = snapshots(b)[-1]
        b["independence"]["reviews"][first], b["independence"]["cuts"][first] = record, cut
        by_reviewer(b, "rendering-reviewer", tier=TARGETED, transitions=[
            [h, *b["independence"]["ancestry"][h]["disposition"][1:3]]])
    case("A13_a_targeted_review_answers_a_change_already_reviewed", CHAIN, frozen, unprompted)

    # Findings, and what each block act could have concerned.
    frozen = in_force()
    for field, value in (("proposal_digest", "x"), ("profile", "Q"), ("source", "xy"), ("occurrences", ["unrelated", "unrelated"]),
                         ("occurrences", []), ("occurrences", ["elsewhere"]), ("reviewer", "nobody")):
        both(f"a_finding_misstates_its_{field}_{len(value)}", EVIDENCE, frozen,
             lambda b, field=field, value=value: refound(b, **{field: value}))
    frozen = still_withdrawn()
    both("control_still_withdrawn", None, frozen)
    both("a_withdrawal_needs_a_finding_on_the_whole_scope", EVIDENCE, frozen, whole_scope_widened)
    frozen = raised_again()
    both("control_raised_again", None, frozen)

    def second_reporter(b):
        again = [s for s in b["independence"]["ancestry"].values() if s["disposition"][:1] == ["block"]]
        again = max(again, key=lambda s: snapshots(b).index(digest(s)))
        again["disposition"][2] = R4
        inserted(b, len(b["independence"]["log"]), ("D@1", R4, "reported", ""))
    both("a_finding_raised_again_has_another_reporter", EVIDENCE, frozen, second_reporter)
    frozen = two_findings()
    both("control_two_findings", None, frozen)

    def own_finding(b):
        """R4 reported one of the two findings; let R4 lift that one."""
        lifts = [s for s in b["independence"]["ancestry"].values() if s["disposition"][:1] == ["retained"]]
        by = {s["disposition"][3]: s["disposition"] for s in lifts}
        by[R4][3], by[R5][3] = R5, R4
        relogged(b)
    both("A11_a_block_is_lifted_by_its_reporter_who_also_lifted_another", DECISION, frozen, own_finding)

    def reported_by_stew2(b):
        rename(b, "D@1", R3, "reported", "stew2")
        for s in b["independence"]["ancestry"].values():
            if s["disposition"][:1] == ["block"] and s["disposition"][2] == R3:
                s["disposition"][2] = "stew2"
        relogged(b)
    for name, frozen in (("later_recorded", lifted_twice(True)), ("nothing_recorded_after", lifted_twice(False))):
        both("control_steward_took_no_part_" + name, None, frozen)
        both("A11_a_steward_who_took_part_since_lifts_again_" + name, DECISION, frozen, reported_by_stew2)
        both("A11_a_steward_who_judged_a_sibling_since_lifts_again_" + name, DECISION, frozen,
             lambda b: rename(b, "D@9", R3, "scoped", "stew2"),
             # Format 2 cannot show whether D@9 had been distinguished from D@1 by then.
             earlier=DECISION if name == "later_recorded" else None)

    def by_stew2(b):
        """stew2 did what R2 did about findings."""
        for s in b["independence"]["ancestry"].values():
            s["disposition"][2:4] = ["stew2" if s["disposition"][0] != "adopt" and x == R2 else x
                                     for x in s["disposition"][2:4]]
        for x in b["independence"]["log"]:
            if x[1] == R2 and x[2] in ("reported", "block_reviewed"):
                x[1] = "stew2"
        relogged(b)

    for name in STEWARD_LIFTS:
        frozen = exported(*steward_lifts(name, R2))
        both("control_" + name, None, frozen)
        both("A11_a_steward_lifts_" + name, DECISION, frozen, by_stew2)
    for name, value in (("the_same_value", "A"), ("the_same_value_respaced", "  A "), ("another_value", "Z")):
        frozen = lifts_late_beside(value)
        both("control_late_lift_beside_" + name, None, frozen)
        both("A11_a_steward_lifts_late_beside_a_sibling_it_scoped_of_" + name, DECISION, frozen, lambda b: (rename(b, "D@9", R2, "scoped", "stew2"),
                                      b["independence"]["scopes"][adoption(b, "D@9")[1]["plan"]["scope"]].update(
                                          reviewer="stew2")),
             earlier=None if value == "Z" else DECISION)
    both("control_a_steward_who_reported_under_another_rule", None, lifts_elsewhere())
    both("control_a_steward_who_may_have_reported_under_another_rule", None, lifts_beside(unclear=True))
    both("control_a_steward_who_reported_on_a_distinct_proposal", None, lifts_beside())
    both("A11_a_steward_lifts_its_own_finding_whichever_decision_it_concerned", DECISION,
         lifts_under_two_rules(), by_stew2)
    both("control_a_steward_who_reports_after_lifting", None, reports_after_lifting())
    both("A11_a_steward_lifts_beside_a_sibling_it_reported", DECISION, lifts_beside(undivided=True, free=R2), by_stew2)
    both("A11_a_sibling_reported_after_everything_counted", DECISION,
         lifts_beside(undivided=True, counted_after=False, free=R2), by_stew2, earlier=None)
    both("A11_a_steward_lifts_for_the_ancestor_of_what_it_reported", DECISION, lifts_for_the_ancestor(), by_stew2)

    frozen = undeclared()
    case("control_an_artifact_left_out_is_disclosed", None, frozen)

    def undisclosed(b):
        b["partial"] = b["manifest"]["partial_scope"] = b["manifest"]["partial_reason"] = None
    case("a_full_release_leaves_out_an_artifact_a_plan_names", EVIDENCE, frozen, undisclosed)

    prior, prior_record, prior_cut, frozen = blocked_since_reviewed()
    both("control_blocked_since_reviewed", None, frozen)

    def only_the_change(b, **changes):
        h = adoption(b, "D@2")[0]
        by_reviewer(b, "rendering-reviewer", transitions=[
            [h, *b["independence"]["ancestry"][h]["disposition"][1:3]]], **changes)
    both("A13_a_full_review_passes_over_a_lifted_block_on_its_only_occurrence", EVIDENCE, frozen, only_the_change)

    def targeted_past_it(b):
        b["independence"]["reviews"][prior], b["independence"]["cuts"][prior] = prior_record, prior_cut
        only_the_change(b, tier=TARGETED)
    both("A13_a_targeted_review_passes_over_a_lifted_block_on_its_only_occurrence", CHAIN, frozen, targeted_past_it)

    # The chain, transition by transition.
    def mid(change):
        """Alter the snapshot before the last."""
        return lambda b: change(b["independence"]["ancestry"][snapshots(b)[-2]])
    frozen = two_rules()
    case("control_two_rules", None, frozen)
    case("a_snapshot_is_of_another_source", EVIDENCE, frozen, mid(lambda s: s.update(source_digest="x")))
    case("a_snapshot_lists_a_decision_twice", EVIDENCE, frozen, mid(lambda s: s["active"].append(s["active"][-1])))

    def other_scope(plan_only):
        def edit(b):
            other = adoption(b, "D@0")[1]["plan"]["scope"]
            h, a = adoption(b, "D@1")
            mine = a["plan"]["scope"]
            a["plan"]["scope"] = other
            if not plan_only:
                for s in b["independence"]["ancestry"].values():
                    s["active"] = [[r, other if sid == mine else sid] for r, sid in s["active"]]
                del b["independence"]["scopes"][mine]
        return edit
    case("a_plan_names_another_decisions_scope", EVIDENCE, frozen, other_scope(True))
    case("a_decision_takes_effect_under_another_decisions_scope", EVIDENCE, frozen, other_scope(False))

    def never_adopted(b):
        """D@0 is simply in force from the start."""
        e = b["independence"]
        (h, _), (after, a) = adoption(b, "D@0"), adoption(b, "D@1")
        root = snapshots(b)[0]
        e["ancestry"][h] = dict(e["ancestry"][h], predecessor=None, disposition=[])
        del e["ancestry"][root], e["adoptions"][h]
        without(b, *[x[:3] for x in e["log"] if x[0] == "D@0" and x[2] == "adopted"])
    case("a_decision_is_in_force_from_the_start", EVIDENCE, apart(), never_adopted)

    def always_blocked(b):
        e, chain = b["independence"], snapshots(b)
        for h in chain[:2]:
            e["ancestry"][h]["blockers"] = list(b["findings"])
        without(b, ("D@1", R2, "reported"))
        del e["ancestry"][chain[2]]
        b["manifest"]["snapshot"] = b["partial"]["snapshot"] = chain[1]
        for x in e["reviews"].values():
            x.update(snapshot=chain[1])
    case("a_block_in_force_was_never_raised", EVIDENCE, in_force(), always_blocked)

    def blocked_from_the_start(b):
        e = b["independence"]
        chain = snapshots(b)
        finding = e["ancestry"][chain[2]]["disposition"][1]
        e["ancestry"][chain[0]]["blockers"] = [finding]
        e["ancestry"][chain[1]]["blockers"] = [finding]
        e["ancestry"][chain[3]]["predecessor"] = chain[1]
        del e["ancestry"][chain[2]]
        d = e["ancestry"][chain[3]]["disposition"]
        d[0] = "retained"
    case("a_block_stands_from_the_start", EVIDENCE, blocked(), blocked_from_the_start)

    def adopted_off_the_chain(b):
        b["independence"]["log"] += [["E@1", R1, "scoped", ""], ["E@1", R1, "assessed", ""],
                                     ["E@1", "steward", "adopted", ""]]
        b["independence"]["cuts"] = dict.fromkeys(b["independence"]["cuts"], len(b["independence"]["log"]))
    frozen = undivided()
    case("an_adoption_is_logged_without_a_transition", EVIDENCE, frozen,
         lambda b: inserted(b, 1, ("E@1", "agent", "authored", "")),
         lambda b: b["independence"]["proposals"].update(
             {"E@1": dict(b["independence"]["proposals"]["D@1"], ref="E@1", rule="other")}),
         adopted_off_the_chain)

    def still_active(b):
        """D@1 stays in force beside what superseded it."""
        h1, h2 = adoption(b, "D@1")[0], adoption(b, "D@2")[0]
        ancestry = b["independence"]["ancestry"]
        ancestry[h2]["active"] = sorted(ancestry[h1]["active"] + ancestry[h2]["active"])
    case("a_superseded_decision_stays_in_force", EVIDENCE, superseded(("g1",), ("unrelated",))[1], still_active)
    frozen = twice_superseded()
    case("control_twice_superseded", None, frozen)
    case("two_adoptions_answer_one_inquiry", EVIDENCE, frozen,
         lambda b: b["independence"]["ancestry"][adoption(b, "D@3")[0]]["disposition"].__setitem__(
             4, b["independence"]["ancestry"][adoption(b, "D@2")[0]]["disposition"][4]))
    _, frozen = superseded(("g1", "unrelated"))
    for key, change in (("plan", lambda a: a["plan"].update(index="x")),
                        ("materiality", lambda a: a["materiality"].update(replaces="x"))):
        case(f"a_{key}_is_not_the_one_its_digest_names", EVIDENCE, frozen,
             late=lambda b, change=change: change(adoption(b, "D@1")[1]))
    case("a_scope_is_not_the_one_its_digest_names", EVIDENCE, frozen, late=lambda b: b["independence"]["scopes"][
        adoption(b, "D@1")[1]["plan"]["scope"]].update(replaces="x"))
    case("a_plan_lists_its_artifacts_out_of_order", EVIDENCE, frozen, lambda b: [
        x.reverse() for a in (adoption(b, "D@2")[1],)
        for x in (a["plan"]["affected"], a["plan"]["prior_reviews"], a["materiality"]["tiers"])])
    case("a_judgment_omits_an_affected_artifact", EVIDENCE, frozen,
         lambda b: adoption(b, "D@2")[1]["materiality"]["tiers"].pop())
    case("a_judgment_is_of_another_artifact", EVIDENCE, frozen,
         lambda b: adoption(b, "D@2")[1]["materiality"]["tiers"][1].__setitem__(0, "P:z"))
    case("a_plan_looks_up_the_review_of_another_artifact", EVIDENCE, frozen,
         lambda b: adoption(b, "D@2")[1]["plan"]["prior_reviews"][1].__setitem__(0, "P:z"))
    case("a_plan_misstates_who_governed_before", EVIDENCE, frozen,
         lambda b: adoption(b, "D@2")[1]["plan"]["delta"][0].__setitem__(1, []))
    case("A6_a_plan_lists_a_released_artifact_it_did_not_change", EVIDENCE, superseded()[1],
         lambda b: (adoption(b, "D@2")[1]["plan"]["affected"].append(["P:unrelated", FULL]),
                    adoption(b, "D@2")[1]["plan"]["prior_reviews"].append(["P:unrelated", None]),
                    adoption(b, "D@2")[1]["materiality"]["tiers"].append(["P:unrelated", FULL])))
    case("a_change_reaches_no_artifact", EVIDENCE, elsewhere(), lambda b: unlisted(b, "Q@1", ("Q:g1",)))
    case("A12_two_decisions_of_one_rule_take_effect", EVIDENCE, overlapping(),
         lambda b: b["independence"]["proposals"]["D@0"].update(rule="phrase"),
         lambda b: adoption(b, "D@1")[1]["plan"].update(delta=[["g1", ["D@0"], ["D@1"]]]))
    frozen = separated(2)
    case("control_two_distinctions", None, frozen)
    case("A7_a_plan_counts_one_distinction_twice", EVIDENCE, frozen, lambda b: adoption(b, "D@1")[1]["plan"].update(
        distinctness=adoption(b, "D@1")[1]["plan"]["distinctness"][:1] * 2))

    def swapped(b):
        """The review made before the block claims the later position."""
        cuts = b["independence"]["cuts"]
        low, high = sorted(cuts, key=cuts.get)
        cuts[low], cuts[high] = cuts[high], cuts[low]
    case("positions_fall_between_two_reviews", EVIDENCE, around_a_block(), swapped)
    case("positions_fall_across_a_block_that_wrote_no_entry", EVIDENCE, around_a_block(again=True), swapped)
    case("A4_an_adjudication_is_recorded_at_another_position", EVIDENCE, l_frozen, lambda b: [
        x.__setitem__(1, x[1] + 1) for x in adoption(b, "D@1")[1]["adjudications"].values()])

    # Format 2a has a log and governed sets, and no chain.
    bundle = next(r for r in historical("2a") if r["name"] == "successor_release")["bundle"].encode()

    def participant(b):
        """Someone else scoped D@1, and approves."""
        rid = b["manifest"]["reviews"][0]
        rename(b, "D@1", "source-reviewer", "scoped", "zed")
        b["independence"]["reviews"][rid]["reviewer"] = "zed"
        return rid

    def ancestor_dropped(b):
        participant(b)
        e = b["independence"]
        e["log"] = [x for x in e["log"] if x[0] != "D@1"]
        e["cuts"] = dict.fromkeys(e["cuts"], len(e["log"]))
        e["governed"] = {k: [x for x in v if x != "D@1"] for k, v in e["governed"].items()}
        del e["proposals"]["D@1"]

    def assessed_late(b):
        rid = participant(b)
        e = b["independence"]
        entry = e["log"].pop(next(i for i, x in enumerate(e["log"]) if x[:3] == ["D@1", "zed", "scoped"]))
        e["log"].insert(1, ["D@1", "nobody", "scoped", ""])
        e["log"].append(entry)
        n = len(e["log"])
        e["cuts"] = {k: n - 1 if k == rid else n for k in e["cuts"]}
    case("control_2a_participant", REVIEW, bundle, participant)
    case("A1_2a_a_superseded_ancestor_is_deleted", EVIDENCE, bundle, ancestor_dropped)
    case("A3_2a_a_participation_is_logged_after_adoption", EVIDENCE, bundle, assessed_late)
    case("a_2a_review_stands_beyond_the_log", EVIDENCE, bundle, lambda b: b["independence"]["cuts"].update(
        dict.fromkeys(b["independence"]["cuts"], 99)))

    def governed_by(**changes):
        """A decision on something else is recorded as governing the reviews."""
        def edit(b):
            e = b["independence"]
            e["proposals"]["Q@1"] = dict(e["proposals"]["D@1"], ref="Q@1", rule="other", **changes)
            entries = [["Q@1", "agent", "authored", ""], ["Q@1", "nobody", "scoped", ""],
                       ["Q@1", "nobody", "assessed", ""], ["Q@1", "steward", "adopted", ""]]
            e["log"][:0] = entries
            e["cuts"] = {k: v + len(entries) for k, v in e["cuts"].items()}
            e["governed"] = {k: [*v, "Q@1"] for k, v in e["governed"].items()}
        return edit
    case("control_a_2a_review_governed_by_more", None, bundle, governed_by())
    case("a_2a_review_is_governed_from_another_profile", EVIDENCE, bundle, governed_by(profile="Q"))
    case("a_2a_review_is_governed_from_another_source", EVIDENCE, bundle, governed_by(source="other"))

    def counted_before(b):
        """P:g1's review came before D@2, which governs it in the release."""
        e = b["independence"]
        rid = b["manifest"]["reviews"][b["manifest"]["declared"].index("P:g1")]
        e["cuts"][rid] = next(i for i, x in enumerate(e["log"]) if x[0] == "D@2")
        e["governed"][rid] = ["D@1"]
    case("a_2a_counted_review_precedes_what_governs_it", EVIDENCE, bundle, counted_before)
    lower = next(r for r in historical("2a") if r["name"] == "lower_tier_release")["bundle"].encode()

    def predecessor(b, table):
        e = b["independence"]
        relying = next(x for x in e["reviews"].values() if x["tier"] < FULL)
        return e[table][relying["prior"]]
    case("a_2a_predecessor_is_not_the_one_its_digest_names", EVIDENCE, lower,
         late=lambda b: predecessor(b, "reviews").update(reason="x"))
    case("a_2a_predecessor_was_not_an_approval", EVIDENCE, lower,
         lambda b: predecessor(b, "reviews").update(disposition="rejected"))

    def predecessor_last(b):
        e = b["independence"]
        rid = next(x for x in e["reviews"].values() if x["tier"] < FULL)["prior"]
        e["log"] += [["D@2", "steward", "retained", ""], ["D@2", "nobody", "retention_reviewed", ""]]
        e["cuts"][rid] = len(e["log"])
    def overlooked(b):
        """The predecessor came after D@2 and does not say that D@2 governed it."""
        e = b["independence"]
        rid = next(x for x in e["reviews"].values() if x["tier"] < FULL)["prior"]
        e["cuts"][rid] = max(e["cuts"].values())
    case("a_2a_predecessor_overlooks_what_governed_it", EVIDENCE, lower, overlooked)
    case("a_2a_predecessor_stands_after_its_successor", EVIDENCE, lower, predecessor_last)
    case("a_2a_predecessor_had_seen_more", EVIDENCE, lower, lambda b: [
        e["governed"].update({k: ["D@2"]}) for e in (b["independence"],)
        for k, x in e["reviews"].items() if x["tier"] < FULL])
    return out


def rekeyed_2a(b):
    """Format 2a: re-address reviews only. They rest on nothing else the bundle can move."""
    e, m, new = b["independence"], b["manifest"], {}
    for k, v in sorted(e["reviews"].items(), key=lambda kv: -kv[1]["tier"]):  # predecessors first
        v["prior"] = new.get(v["prior"], v["prior"])
        new[k] = digest(v)
    for table in ("reviews", "cuts", "governed"):
        e[table] = {new[k]: v for k, v in e[table].items()}
    m["reviews"] = [new[r] for r in m["reviews"]]
    b["reviews"] = {r: e["reviews"][r] for r in m["reviews"]}
    return b


def forged(frozen, edits, late=None):
    b = json.loads(frozen)
    for edit in edits:
        edit(b)
    b = rekeyed_2a(b) if "governed" in b["independence"] else rebuilt(b)
    if late:
        late(b)
    return readdressed(b)


# --- the log and the named reviews on their own -------------------------------------

LOG = (("A", "agent", "authored", ""), ("B", "agent", "authored", ""), ("A", R1, "scoped", ""),
       ("A", R1, "assessed", ""), ("A", "steward", "adopted", ""), ("C", "agent", "authored", ""),
       ("C", R1, "scoped", ""), ("C", R1, "assessed", ""), ("C", "steward", "adopted", ""))
SPLIT = (("A", R2, "distinguished", "B"), ("B", R2, "distinguished", "A"))
REPORT = ("A", R2, "reported", "")
LIFT = (("A", "steward", "block_disposed", ""), ("A", R3, "block_reviewed", ""))


def log_cases():
    """(name, refusal or None, log). C supersedes A; E, on another rule, supersedes A; F supersedes B."""
    start, end = LOG[:5], LOG[5:]

    def taking_effect(ref, author="agent"):
        return ((ref, author, "authored", ""), (ref, R1, "scoped", ""), (ref, R1, "assessed", ""),
                (ref, "steward", "adopted", ""))
    return [
        ("control", None, LOG),
        ("control_every_act", None, (*start, *SPLIT, REPORT, *LIFT, ("A", "steward", "retained", ""),
                                     ("A", R3, "retention_reviewed", ""), *end)),
        ("repeated", EVIDENCE, (*LOG, LOG[1])),
        ("unknown_kind", EVIDENCE, (*LOG, ("B", R1, "bogus", ""))),
        ("before_its_author", EVIDENCE, (LOG[0], ("B", R1, "scoped", ""), LOG[1])),
        ("names_a_second_proposal", EVIDENCE, (*LOG, ("B", R1, "scoped", "A"))),
        ("distinguished_from_the_unauthored", EVIDENCE, (LOG[0], *SPLIT, LOG[1])),
        ("nameless", EVIDENCE, (*LOG, ("", "agent", "authored", ""))),
        ("another_author", EVIDENCE, (*LOG, ("F", R1, "authored", ""))),
        ("adopted_by_two", EVIDENCE, (*LOG, ("C", R4, "adopted", ""))),
        ("supersedes_on_another_rule", EVIDENCE, (*start, *taking_effect("E"))),
        ("supersedes_what_never_took_effect", EVIDENCE, (*start, *taking_effect("F"))),
        ("superseded_twice", EVIDENCE, (*LOG, *taking_effect("G"))),
        ("scoped_after_adoption", EVIDENCE, (*LOG, ("C", R2, "scoped", ""))),
        ("adopted_unscoped", EVIDENCE, (LOG[0], LOG[4])),
        ("assessed_before_scoped", EVIDENCE, (LOG[0], LOG[3], LOG[2])),
        ("reported_after_superseded", EVIDENCE, (*LOG, REPORT)),
        ("lifted_unreported", EVIDENCE, (*start, *LIFT)),
        ("lifted_without_review", EVIDENCE, (*start, REPORT, LIFT[0], *end)),
        ("reviewed_without_lifting", EVIDENCE, (*start, REPORT, LIFT[1], *end)),
        ("lifted_by_one_person", EVIDENCE, (*start, REPORT, LIFT[0], ("A", "steward", "block_reviewed", ""))),
        ("lifted_by_the_only_reporter", DECISION, (*start, REPORT, LIFT[0], ("A", R2, "block_reviewed", ""))),
        ("retained_by_a_participant", DECISION, (*start, ("A", R1, "retained", ""), ("A", R3, "retention_reviewed", ""))),
        ("reopened_unadjudicated", EVIDENCE, (*LOG[:4], ("A", "steward", "reopen_authorized", ""),
                                              ("A", R3, "reopen_reviewed", ""))),
        ("reopened_by_the_author", DECISION, (*LOG[:4], ("A", R3, "adjudicated", ""), ("A", "steward", "reopen_authorized", ""),
                                              ("A", "agent", "reopen_reviewed", ""))),
        ("distinguished_one_way", EVIDENCE, (*LOG, SPLIT[0])),
        ("distinguished_with_a_gap", EVIDENCE, (*LOG[:4], SPLIT[0], LOG[4], SPLIT[1])),
        ("distinguished_twice", EVIDENCE, (*LOG, *SPLIT, *((a, R3, k, o) for a, _, k, o in SPLIT))),
        ("distinguished_across_rules", EVIDENCE, (*LOG, ("E", "agent", "authored", ""), ("E", R2, "distinguished", "B"),
                                                  ("B", R2, "distinguished", "E"))),
        ("distinguished_from_its_parent", EVIDENCE, (*LOG, ("C", R2, "distinguished", "A"), ("A", R2, "distinguished", "C"))),
        ("parent_distinguished_first", EVIDENCE, (*LOG, ("A", R2, "distinguished", "C"), ("C", R2, "distinguished", "A"))),
        ("distinguished_by_a_participant", DECISION, (*LOG, ("A", R1, "distinguished", "B"), ("B", R1, "distinguished", "A"))),
    ]


def log_proposals(log):
    parents = {"C": ("A", "phrase"), "G": ("A", "phrase"), "E": ("A", "other"), "F": ("B", "phrase")}
    out = {}
    for ref in sorted({x[0] for x in log}):
        parent, rule = parents.get(ref, (None, "phrase"))
        out[ref] = json.loads(encoded(proposal(ref, "value " + ref, parent, rule)))
    return out


# (name, whether genuine, plans as (depth, listed, named), recorded reviews as (depth, id), what the oldest replaced)
NAMED = (
    ("none", True, [[1, True, None], [2, True, None]], [[2, "r"]], None),
    ("recorded", True, [[1, True, None], [3, True, "r"], [5, True, "s"]], [[2, "r"], [4, "s"]], None),
    ("unrecorded", True, [[1, True, None], [2, True, "p"], [3, True, "q"]], [[3, "r"]], "q"),
    ("unrecorded_unnamed", True, [[1, True, None], [2, True, "p"]], [[3, "r"]], "q"),
    ("registered_later", True, [[1, False, None], [2, True, None]], [[2, "r"]], None),
    ("unlisted_once_registered", False, [[1, True, None], [2, False, None]], [[2, "r"]], None),
    ("unlisted_though_reviewed", False, [[3, False, None]], [[2, "r"]], None),
    ("not_the_latest", False, [[5, True, "r"]], [[2, "r"], [4, "s"]], None),
    ("not_named", False, [[3, True, None]], [[2, "r"]], None),
    ("named_then_none", False, [[1, True, "p"], [2, True, None]], [[3, "r"]], "p"),
    ("named_then_none_again", False, [[1, True, "p"], [2, True, None]], [[3, "r"]], "q"),
    ("named_before_the_first", False, [[1, True, "p"]], [[3, "r"]], None),
    ("returned", False, [[1, True, "p"], [2, True, "q"], [3, True, "p"]], [[4, "r"]], "p"),
    ("replaced_an_older_one", False, [[1, True, "p"], [2, True, "q"]], [[4, "r"]], "p"),
)

# (name, what is known, included occurrences of each scope a finding can lie in, whether it covered it whole)
# of an artifact holding a and b; a scope whose first occurrence is Q or x is on another profile or source.
REACHED = (
    ("inside", True, [["a"]], False), ("exactly", True, [["a", "b"]], False), ("outside", False, [["c"]], False),
    ("partly", None, [["a", "c"]], False), ("partly_but_whole", True, [["a", "c"]], True),
    ("another_profile", False, [["Q", "a"]], True), ("another_source", False, [["x", "a"]], True),
    ("inside_either", True, [["a"], ["b"]], False), ("inside_or_outside", None, [["a"], ["c"]], False),
    ("outside_or_inside", None, [["c"], ["a"]], False), ("outside_either", False, [["c"], ["d"]], False),
    ("inside_or_partly", None, [["a"], ["b", "c"]], False),
)

SCOPE = {"proposal": "A", "profile": "P", "source": S, "included": ["g1"], "excluded": ["g2", "g3"], "unresolved": [],
         "reviewer": R1, "source_digest": "s", "replaces": None}
SCOPES = (("control", True, {}), ("profile", False, {"profile": "Q"}), ("source", False, {"source": "x"}),
          ("source_digest", False, {"source_digest": "x"}), ("proposal_digest", False, {"proposal_digest": "x"}),
          ("unresolved", False, {"excluded": ["g2"], "unresolved": ["g3"]}),
          ("still_unresolved", False, {"unresolved": ["g3"]}),
          ("included_unsorted", False, {"included": ["g3", "g1"], "excluded": ["g2"]}),
          ("excluded_unsorted", False, {"excluded": ["g3", "g2"]}),
          ("overlapping", False, {"included": ["g1", "g2"]}), ("missing", False, {"excluded": ["g2"]}))


def vectors():
    p = json.loads(encoded(proposal("A")))
    return json.loads(encoded({
        "kind": "synthetic_forgeries_only",
        "cases": [{"name": name, "refusal": code, "manifest_id": manifest, "bundle": payload.decode()}
                  for name, code, frozen, edits, late in cases()
                  for payload, manifest in (forged(frozen, edits, late),)],
        "logs": [{"name": name, "refusal": code, "log": log, "proposals": log_proposals(log)}
                 for name, code, log in log_cases()],
        "named_reviews": [{"name": name, "genuine": genuine, "prior": prior,
                           "plans": [{"depth": d, "listed": listed, "named": named} for d, listed, named in plans],
                           "made": [{"depth": d, "ref": ref} for d, ref in made]}
                          for name, genuine, plans, made, prior in NAMED],
        "reached": [{"name": name, "touched": touched, "whole": whole,
                     "artifact": {"id": "P:ab", "profile": "P", "source": S, "occurrences": ["a", "b"]},
                     "scopes": [{**SCOPE, "included": included, "profile": "Q" if included[0] == "Q" else "P",
                                 "source": "x" if included[0] == "x" else S} for included in scopes]}
                    for name, touched, scopes, whole in REACHED],
        "scopes": [{"name": name, "genuine": genuine, "proposal": p, "universe": ["g1", "g2", "g3"],
                    "scope": {**SCOPE, "proposal_digest": digest(p), **changes}}
                   for name, genuine, changes in SCOPES]}))


class ReleaseRecordTests(unittest.TestCase):
    def test_T44_records_that_contradict_each_other_are_refused(self):
        for name, code, frozen, edits, late in cases():
            with self.subTest(name):
                payload, manifest = forged(frozen, edits, late)
                if code is None:
                    replay_frozen(payload, manifest)
                    continue
                with self.assertRaisesRegex(Refusal, "^" + code + "$"):
                    replay_frozen(payload, manifest)

    def test_T44_re_addressing_alone_changes_nothing(self):
        for frozen in {frozen for _, _, frozen, _, _ in cases()}:
            self.assertEqual(forged(frozen, ())[0], frozen)

    def test_T44_writing_the_block_entries_again_changes_nothing(self):
        for name, code, frozen, _, _ in cases():
            b = json.loads(frozen)
            if "format" in b["manifest"]:
                with self.subTest(name):
                    relogged(b)
                    self.assertEqual(encoded(b), frozen)

    def test_T44_the_vectors_go_reads_are_these_cases(self):
        self.assertEqual(json.loads(VECTORS.read_text()), vectors())

    def checked(self, name, code, check, *args):
        with self.subTest(name):
            if code is None:
                return check(*args)
            with self.assertRaisesRegex(Refusal, "^" + code + "$"):
                check(*args)

    def test_T44_each_log_rule(self):
        for name, code, log in log_cases():
            self.checked(name, code, _History, log, log_proposals(log), DECISION)

    def test_T44_each_rule_about_the_review_a_plan_names(self):
        for name, genuine, plans, made, prior in NAMED:
            self.checked(name, None if genuine else EVIDENCE, _check_named_reviews, plans, made, prior)

    def test_T44_whether_a_lifted_finding_reached_an_artifact(self):
        for x in vectors()["reached"]:
            with self.subTest(x["name"]):
                known = _Transitions({"adoptions": {}}, {}, {"f": (x["scopes"], x["whole"])})
                self.assertIs(known._reached("f", x["artifact"]), x["touched"])

    def test_T44_each_scope_rule(self):
        for x in vectors()["scopes"]:
            self.checked(x["name"], None if x["genuine"] else EVIDENCE, _check_scope, x["scope"], x["proposal"],
                         x["universe"], "s")

    def test_T44_a_2a_predecessor_stands_before_its_successor(self):
        """Checked on its own: elsewhere the decision that came in between refuses it first."""
        frozen = next(r for r in historical("2a") if r["name"] == "lower_tier_release")["bundle"]
        for later in (False, True):
            b = json.loads(frozen)
            e = b["independence"]
            prior = next(x for x in e["reviews"].values() if x["tier"] < FULL)["prior"]
            if later:
                e["log"] += [["D@2", "steward", "retained", ""], ["D@2", "nobody", "retention_reviewed", ""]]
                e["cuts"][prior] = len(e["log"])
            nothing = {"snapshot": {"active": []}, "scopes": {}, "proposals": {}}
            self.checked(later, EVIDENCE if later else None, _check_rendering_independence, e,
                         b["manifest"]["reviews"], b["artifacts"], nothing, REVIEW)

    # --- the compiler, past a gate that did not look ---------------------------------

    def test_T44_A11_compile_refuses_a_block_lifted_by_a_participant(self):
        for reviewer, steward in ((R5, "steward"), ("auth1", "steward"), (R4, R1)):
            with self.subTest(reviewer=reviewer, steward=steward):
                l = world(grant(R1, "steward"), grant("auth1", "contributor"), grant("auth1", "source_reviewer"))
                adopt(l, proposal("D@1", author="auth1"))
                finding = l.report_block("D@1", ["g1"], R5, "synthetic", l.head)
                with mock.patch.object(l, "_independent", lambda *a, **k: ()):
                    l.resolve_block(finding, steward, reviewer, "synthetic", l.head)
                refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
                with self.assertRaisesRegex(Refusal, "^independent_governing_judgment_required$"):
                    compile_release(l, refs=refs)
                self.assertFalse(l._manifests)

    def test_T44_A11_compile_refuses_a_steward_lifting_what_it_took_part_in(self):
        for name in STEWARD_LIFTS:
            with self.subTest(name):
                with self.assertRaisesRegex(Refusal, "^independent_block_(disposition|review)_required$"):
                    steward_lifts(name, "stew2")
                gate = Ledger.resolve_block

                def unchecked(l, *args):
                    with mock.patch.object(l, "_independent", lambda *a, **k: ()):
                        return gate(l, *args)
                with mock.patch.object(Ledger, "resolve_block", unchecked):
                    l, refs = steward_lifts(name, "stew2")
                with self.assertRaisesRegex(Refusal, "^independent_governing_judgment_required$"):
                    compile_release(l, refs=refs)

    # --- genuine histories that look irregular ----------------------------------------

    def test_T44_control_an_artifact_registered_after_an_adoption_still_releases(self):
        l = world()
        adopt(l, proposal("D@1"), ("g1", "unrelated"))
        l.register_artifact(Artifact("P:both", "P", S, ("g1", "unrelated")))
        rid = review(l, "P:both")
        part = l.authorize_partial(l.head, "P", S, ["P:both"], "steward", "synthetic")
        m = l.compile_candidate(l.head, "P", S, ["P:both"], [rid], "release-custodian", partial_scope=part)
        replay_frozen(l.export_release(m), m)

    def test_T44_control_acts_after_everything_counted(self):
        """The log runs to the last block act, and no further."""
        l = world()
        adopt(l, proposal("D@1"))
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        adopt(l, proposal("D@2", rule="other"), ("unrelated",))
        l.report_block("D@2", ["unrelated"], R2, "synthetic", l.head)
        l.propose(proposal("E@1", rule="unused"))
        part = l.authorize_partial(l.head, "P", S, ["P:g1"], "steward", "synthetic")
        m = l.compile_candidate(l.head, "P", S, ["P:g1"], [refs["P:g1"]], "release-custodian", partial_scope=part)
        frozen = l.export_release(m)
        self.assertEqual(json.loads(frozen)["independence"]["log"][-1], ["D@2", R2, "reported", ""])
        replay_frozen(frozen, m)

    def test_T44_control_the_same_people_may_repeat_an_act(self):
        """The log keeps the first of identical entries; later acts still find it."""
        l = world()
        adopt(l, proposal("D@1"))
        for reason in ("one", "two"):
            l.resolve_block(l.report_block("D@1", ["g1"], R2, reason, l.head), "steward", R4, reason, l.head)
            adopt(l, proposal("E@" + reason, rule=reason))
        m = compile_release(l)
        replay_frozen(l.export_release(m), m)


if __name__ == "__main__":
    if sys.argv[1:] == ["--write"]:
        VECTORS.write_text(json.dumps(vectors(), indent=1, sort_keys=True) + "\n")
    else:
        unittest.main()
