"""RFD 0002 §3.3 lineage, settlement and independence (T32-T36). Fixtures only.

Every expected code, tier and ID below is written from the RFD text, not copied
from a run. The first test of each class preserves an original attack that the
reference used to accept.
"""
from dataclasses import replace
import json
import unittest

from prototype.decision_lifecycle import (
    Artifact, FULL, Grant, Ledger, MECHANICAL, Proposal, Refusal, Review, TARGETED,
    digest, encoded, fixture_grants, replay_frozen,
)

S = "synthetic-genesis-snapshot"
IDS = ("g1", "unrelated")
R1, R2, R3 = "source-reviewer", "source-reviewer-2", "source-reviewer-3"
R4, R5, R6 = "source-reviewer-4", "source-reviewer-5", "source-reviewer-6"


def grant(actor, role, human=True):
    return Grant(actor, role, ("P", "Q"), (S,), human)


def world(*extra):
    artifacts = [Artifact(f"{p}:{o}", p, S, (o,)) for p in ("P", "Q") for o in IDS]
    reviewers = tuple(grant(r, "source_reviewer") for r in (R4, R5, R6))
    return Ledger({S: IDS}, (*fixture_grants(S), *reviewers, *extra), artifacts)


def proposal(ref, value="A", parent=None, rule="phrase", profile="P", author="agent"):
    return Proposal(ref, profile, S, rule, value, "synthetic " + ref, parent, author=author)


def scope(l, ref, included=("g1",), reviewer=R1, replaces=None, unresolved=()):
    excluded = [o for o in IDS if o not in included and o not in unresolved]
    return l.confirm_scope(ref, list(included), excluded, list(unresolved), reviewer, replaces)


def planned(l, p, included=("g1",), reviewer=R1):
    l.propose(p)
    sid = scope(l, p.ref, included, reviewer)
    return sid, digest(l.preview_impact(p.ref, sid, l.head))


def adopt(l, p, included=("g1",), inquiry=None, scoper=R1, assessor=R1, steward="steward"):
    _, plan = planned(l, p, included, scoper)
    l.adopt(plan, l.confirm_materiality(plan, assessor), steward, l.head, inquiry)
    return plan


def inquiry(l, target, ident="q1"):
    l.request(ident, target, "synthetic reopening " + ident, "agent")
    l.consider(ident, "steward", "accepted", "synthetic")
    return ident


def successor(l, ref, value, parent, included=("g1",), **kw):
    return adopt(l, proposal(ref, value, parent), included, inquiry(l, parent, "inquiry:" + ref), **kw)


def review(l, artifact, reviewer="rendering-reviewer", content="x", tier=FULL,
           disposition="approved", reason=""):
    return l.qualify(artifact, content, reviewer, l.head, tier, l._review_heads.get(artifact),
                     disposition, reason)


class Base(unittest.TestCase):
    def refused(self, l, code, fn, *args, **kwargs):
        before = encoded_state(l)
        with self.assertRaisesRegex(Refusal, "^" + code + "$"):
            fn(*args, **kwargs)
        self.assertEqual(encoded_state(l), before, "refusal mutated the ledger")


def encoded_state(l):
    return repr({k: v for k, v in vars(l).items()})


class SurvivalTests(Base):
    def escalated(self, l, ref="D@1", value="A"):
        _, plan = planned(l, proposal(ref, value))
        high = l.confirm_materiality(plan, R1, {"P:g1": FULL})
        return plan, high

    def test_T32_original_attack_renamed_proposal_keeps_conflict_and_escalation(self):
        l = world()
        plan, high = self.escalated(l)
        low = l.confirm_materiality(plan, R2)
        sid, renamed = planned(l, proposal("D@1-renamed"))
        self.assertEqual(dict(l._plans[renamed].affected), {"P:g1": FULL})
        self.assertEqual(set(l._plans[renamed].inherited_materiality), {high, low})
        self.refused(l, "invalid_tier_downgrade_or_coverage",
                     l.confirm_materiality, renamed, R3, {"P:g1": TARGETED})
        m = l.confirm_materiality(renamed, R3)
        self.refused(l, "conflicting_prior_materiality", l.adopt, renamed, m, "steward", l.head)
        l.adjudicate_materiality(plan, high, [low, high], R4, "synthetic")
        l.adopt(renamed, m, "steward", l.head)

    def test_T32_reject_then_repropose_clears_nothing_and_stays_adjudicable(self):
        l = world()
        plan, high = self.escalated(l)
        low = l.confirm_materiality(plan, R2)
        l.dispose("D@1", "steward", "rejected", "synthetic")
        _, again = planned(l, proposal("D@1-again"))
        m = l.confirm_materiality(again, R3)
        self.assertEqual(dict(l._materiality[m].tiers), {"P:g1": FULL})
        self.refused(l, "conflicting_prior_materiality", l.adopt, again, m, "steward", l.head)
        # Evidence stays reviewable on a rejected proposal; it is never adoptable.
        l.adjudicate_materiality(plan, high, [low, high], R4, "synthetic")
        self.refused(l, "not_proposed", l.preview_impact, "D@1", l._plans[plan].scope, l.head)
        l.adopt(again, m, "steward", l.head)

    def test_T32_changed_value_sibling_and_resubmitting_reviewer_still_inherit(self):
        l = world()
        plan, high = self.escalated(l)
        _, other = planned(l, proposal("D@1-changed", "B"), reviewer=R2)
        self.assertEqual(l._plans[other].inherited_materiality, (high,))
        self.assertEqual(dict(l._plans[other].affected), {"P:g1": FULL})

    def test_T32_escalation_survives_into_a_successor_revision(self):
        l = world()
        adopt(l, proposal("D@1", "A"))
        q = inquiry(l, "D@1")
        _, plan = planned(l, proposal("D@2", "B", "D@1"))
        l.confirm_materiality(plan, R2, {"P:g1": FULL})
        l.dispose("D@2", "steward", "rejected", "synthetic")
        _, again = planned(l, proposal("D@2b", "B", "D@1"))
        self.assertEqual(dict(l._plans[again].affected), {"P:g1": FULL})
        l.adopt(again, l.confirm_materiality(again, R1), "steward", l.head, q)

    def test_T32_dropping_the_material_flag_does_not_drop_the_escalation(self):
        l = world()
        adopt(l, proposal("D@0", "A"))
        q = inquiry(l, "D@0")
        l.propose(replace(proposal("D@1", "B", "D@0"), material=True))
        l.dispose("D@1", "steward", "rejected", "synthetic")
        sid, again = planned(l, proposal("D@1-again", "B", "D@0"))
        self.assertEqual(dict(l._plans[again].affected), {"P:g1": FULL})
        # Elsewhere the flag does not bind: the member never covered "unrelated".
        l.propose(replace(proposal("flagged", "C"), material=True))
        scope(l, "flagged", ("unrelated",), R2)
        narrow = l.preview_impact("D@1-again", sid, l.head)
        self.assertEqual(dict(narrow.affected), {"P:g1": FULL})

    def test_T32_control_material_flag_of_a_distinct_or_elsewhere_proposal(self):
        l = world()
        adopt(l, proposal("D@0", "A"))
        inquiry(l, "D@0")
        l.propose(replace(proposal("flagged", "C"), material=True))
        scope(l, "flagged", ("unrelated",), R2)
        sid, plan = planned(l, proposal("D@1", "B", "D@0"))
        self.assertEqual(dict(l._plans[plan].affected), {"P:g1": TARGETED})
        scope(l, "flagged", ("g1",), R4)  # now competing, and one reading overlaps
        replanned = l.preview_impact("D@1", sid, l.head)
        self.assertEqual(dict(replanned.affected), {"P:g1": FULL})
        l.determine_distinct("D@1", "flagged", R3, "materially different")
        released = l.preview_impact("D@1", sid, l.head)
        self.assertEqual(dict(released.affected), {"P:g1": TARGETED})

    def test_T32_a_distinctness_record_cannot_wipe_the_proposals_own_escalation(self):
        l = world()
        adopt(l, proposal("D@0", "A"))
        q = inquiry(l, "D@0")
        _, plan = planned(l, proposal("D@1", "B", "D@0"))
        l.confirm_materiality(plan, R1, {"P:g1": FULL})
        l.propose(proposal("noise", "C"))
        l.determine_distinct("D@1", "noise", R3, "synthetic")
        replanned = l.preview_impact("D@1", l._plans[plan].scope, l.head)
        self.assertEqual(dict(replanned.affected), {"P:g1": FULL})

    def test_T32_unresolved_and_competing_scope_survive_a_new_ref(self):
        l = world()
        l.propose(proposal("D@1"))
        scope(l, "D@1", (), R1, unresolved=("g1",))
        l.propose(proposal("D@1b"))
        sid = scope(l, "D@1b", ("g1",), R2)
        self.refused(l, "unresolved_lineage_scope", l.preview_impact, "D@1b", sid, l.head)
        l.dispose("D@1", "steward", "rejected", "synthetic")
        self.refused(l, "unresolved_lineage_scope", l.preview_impact, "D@1b", sid, l.head)
        # A competing classification on the rejected proposal is still open evidence.
        other = scope(l, "D@1", (), R3)
        current = l._scope_heads["D@1"]
        self.assertEqual(len(current), 2)
        self.refused(l, "unresolved_lineage_scope", l.preview_impact, "D@1b", sid, l.head)
        l.adjudicate_scope("D@1", other, current, R4, "synthetic")
        # The adjudication settled g1 as excluded, so D@1b may not include it.
        self.refused(l, "settled_scope_conflict", l.preview_impact, "D@1b", sid, l.head)

    def test_T32_competing_scope_on_a_sibling_blocks_adoption(self):
        l = world()
        l.propose(proposal("D@1"))
        scope(l, "D@1", ("g1",), R1)
        scope(l, "D@1", (), R2)
        _, plan = planned(l, proposal("D@1b"), reviewer=R3)
        m = l.confirm_materiality(plan, R3)
        self.refused(l, "conflicting_prior_scope", l.adopt, plan, m, "steward", l.head)

    def test_T32_blocking_findings_survive_reproposal_and_successors(self):
        l = world()
        adopt(l, proposal("D@1"))
        l.report_block("D@1", ["g1"], R2, "synthetic", l.head)
        successor(l, "D@2", "B", "D@1")
        self.refused(l, "blocking_finding", l.resolve_current, l.head, "P", S, "g1")
        successor(l, "D@3", "A", "D@2")
        self.refused(l, "blocking_finding", review, l, "P:g1")

    def test_T32_successor_is_not_retained_under_a_predecessor_finding(self):
        l = world()
        adopt(l, proposal("D@1"))
        finding = l.report_block("D@1", ["g1"], R2, "synthetic", l.head)
        successor(l, "D@2", "B", "D@1")
        q = inquiry(l, "D@2", "q2")
        self.refused(l, "unresolved_blocking_finding", l.consider, q, "steward", "retained", "r", R3)
        l.resolve_block(finding, "steward", R3, "synthetic", l.head, "resolved_by_successor")
        l.consider(q, "steward", "retained", "r", R3)

    def test_T32_a_later_successor_can_resolve_an_earlier_finding(self):
        l = world()
        adopt(l, proposal("D@1"))
        finding = l.report_block("D@1", ["g1"], R2, "synthetic", l.head)
        successor(l, "D@2", "B", "D@1")
        successor(l, "D@3", "C", "D@2")
        l.resolve_block(finding, "steward", R3, "synthetic", l.head, "resolved_by_successor")
        self.assertEqual(l.resolve_current(l.head, "P", S, "g1"), ("D@3",))

    def test_T32_control_distinct_proposal_proceeds_without_inheritance(self):
        l = world()
        plan, high = self.escalated(l)
        _, other = planned(l, proposal("D@other", "B"), reviewer=R2)
        record = l.determine_distinct("D@other", "D@1", R3, "materially different synthetic rule")
        self.refused(l, "stale_impact_plan", l.confirm_materiality, other, R2)
        fresh = l.preview_impact("D@other", l._plans[other].scope, l.head)
        self.assertEqual(fresh.inherited_materiality, ())
        self.assertEqual(fresh.distinctness, (record,))
        report = l.impact_report(digest(fresh))
        self.assertEqual(report["distinctness"], [{
            "id": record, "ref": "D@other", "prior": "D@1", "reviewer": R3,
            "reason": "materially different synthetic rule"}])
        l.adopt(digest(fresh), l.confirm_materiality(digest(fresh), R2), "steward", l.head)

    def test_T32_distinctness_is_not_available_for_evasion(self):
        l = world(grant("author-reviewer", "source_reviewer"), grant("author-reviewer", "contributor"))
        plan, high = self.escalated(l)
        l.propose(proposal("same", "A"))
        l.propose(proposal("next", "B", "D@1"))
        l.propose(proposal("other", "B", author="author-reviewer"))
        l.propose(proposal("style", "B", rule="style"))
        d = l.determine_distinct
        self.refused(l, "invalid_distinctness", d, "same", "D@1", R3, "r")
        self.refused(l, "invalid_distinctness", d, "next", "D@1", R3, "r")
        self.refused(l, "invalid_distinctness", d, "D@1", "next", R3, "r")
        self.refused(l, "invalid_distinctness", d, "D@1", "D@1", R3, "r")
        self.refused(l, "invalid_distinctness", d, "style", "D@1", R3, "r")
        self.refused(l, "invalid_distinctness", d, "other", "D@1", R3, " ")
        self.refused(l, "unauthorized:source_reviewer", d, "other", "D@1", "steward", "r")
        self.refused(l, "independent_distinctness_required", d, "other", "D@1", R1, "r")
        self.refused(l, "independent_distinctness_required", d, "D@1", "other", R1, "r")
        self.refused(l, "independent_distinctness_required", d, "other", "D@1", "author-reviewer", "r")
        d("other", "D@1", R3, "r")
        self.refused(l, "duplicate_distinctness", d, "D@1", "other", R4, "r")

    def test_T32_controls_unrelated_rule_occurrence_and_profile(self):
        l = world()
        self.escalated(l)
        for p, included in ((proposal("style", rule="style"), ("g1",)),
                            (proposal("Q@1", profile="Q"), ("g1",)),
                            (proposal("elsewhere", "B"), ("unrelated",))):
            _, plan = planned(l, p, included, R2)
            self.assertEqual(l._plans[plan].inherited_materiality, ())
            l.adopt(plan, l.confirm_materiality(plan, R2), "steward", l.head)

    def test_T32_control_unresolved_elsewhere_does_not_block(self):
        l = world()
        l.propose(proposal("D@1"))
        scope(l, "D@1", (), R1, unresolved=("unrelated",))
        adopt(l, proposal("D@1b"), scoper=R2, assessor=R2)

    def test_T32_control_honoured_escalation_is_not_re_inherited(self):
        l = world()
        _, plan = planned(l, proposal("D@1"))
        l.adopt(plan, l.confirm_materiality(plan, R1, {"P:g1": FULL}), "steward", l.head)
        q = inquiry(l, "D@1")
        _, next_plan = planned(l, proposal("D@2", "B", "D@1"))
        self.assertEqual(dict(l._plans[next_plan].affected), {"P:g1": TARGETED})


class DeadlockTests(Base):
    def stuck(self, then):
        l = world()
        adopt(l, proposal("D@0"), IDS)
        q = inquiry(l, "D@0")
        _, plan = planned(l, proposal("D@1", "B", "D@0"), IDS)
        a = l.confirm_materiality(plan, R3, {"P:g1": FULL, "P:unrelated": TARGETED})
        b = l.confirm_materiality(plan, R4, {"P:g1": TARGETED, "P:unrelated": FULL})
        then(l)
        return l, q, plan, [a, b]

    def test_T33_incomparable_judgments_are_resolvable_on_stale_and_rejected_plans(self):
        for then in (lambda l: adopt(l, proposal("Q@1", profile="Q")),
                     lambda l: l.dispose("D@1", "steward", "rejected", "synthetic")):
            l, q, plan, both = self.stuck(then)
            top = {"P:g1": FULL, "P:unrelated": FULL}
            adj = l.adjudicate_materiality
            for selected in both:
                self.refused(l, "invalid_tier_downgrade_or_coverage", adj, plan, selected, both, R5, "r")
            for low in ({"P:g1": FULL, "P:unrelated": TARGETED}, {"P:g1": FULL},
                        {**top, "P:extra": FULL}):
                self.refused(l, "invalid_tier_downgrade_or_coverage", adj, plan, None, both, R5, "r", low)
            self.refused(l, "stale_or_invalid_conflict", adj, plan, both[0], both, R5, "r", top)
            self.refused(l, "stale_or_invalid_conflict", adj, plan, None, both[:1], R5, "r", top)
            self.refused(l, "independent_adjudication_required", adj, plan, None, both, R3, "r", top)
            self.refused(l, "independent_adjudication_required", adj, plan, None, both, R5, " ", top)
            new = adj(plan, None, both, R5, "synthetic maximum", top)
            self.assertEqual(l._materiality_heads[plan], (new,))
            _, again = planned(l, proposal("D@1b", "B", "D@0"), IDS, R6)
            self.assertEqual(dict(l._plans[again].affected), top)
            l.adopt(again, l.confirm_materiality(again, R6), "steward", l.head, q)
            self.assertEqual(l.resolve_current(l.head, "P", S, "g1"), ("D@1b",))


class ReleaseDecisionTests(Base):
    """T36: the release re-checks the source side of every governing decision."""

    def release(self, l):
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        return l.compile_candidate(l.head, "P", S, list(refs), list(refs.values()), "release-custodian")

    def bypassed(self, l, fn, *args):
        l._independent = lambda *a, **k: ()
        try:
            return fn(*args)
        finally:
            del l._independent

    def test_T36_compiler_rechecks_the_adopting_steward(self):
        l = world(grant(R2, "steward"))
        _, plan = planned(l, proposal("D@1"))
        m = l.confirm_materiality(plan, R2)
        self.bypassed(l, l.adopt, plan, m, R2, l.head)
        with self.assertRaisesRegex(Refusal, "^independent_governing_judgment_required$"):
            self.release(l)

    def test_T36_compiler_rechecks_counted_source_judgments(self):
        for who in ("scope", "materiality"):
            l = world(grant("human", "contributor"), grant("human", "source_reviewer"))
            _, plan = planned(l, proposal("D@1", author="human"),
                              reviewer="human" if who == "scope" else R1)
            m = l.confirm_materiality(plan, "human" if who == "materiality" else R1)
            self.bypassed(l, l.adopt, plan, m, "steward", l.head)
            with self.assertRaisesRegex(Refusal, "^independent_governing_judgment_required$"):
                self.release(l)

    def test_T36_compiler_rechecks_the_adjudicator_who_made_a_judgment_count(self):
        l = world()
        l.propose(proposal("D@1"))
        a, b = scope(l, "D@1", ("g1",), R1), scope(l, "D@1", IDS, R2)
        self.bypassed(l, l.adjudicate_scope, "D@1", a, [a, b], R1, "self")
        plan = digest(l.preview_impact("D@1", a, l.head))
        l.adopt(plan, l.confirm_materiality(plan, R3), "steward", l.head)
        with self.assertRaisesRegex(Refusal, "^independent_governing_judgment_required$"):
            self.release(l)

    def test_T36_a_successor_release_still_checks_the_current_decision_only(self):
        l = world()
        adopt(l, proposal("D@1"))
        successor(l, "D@2", "B", "D@1", scoper=R2, assessor=R3)
        self.assertTrue(l.replay(self.release(l)))

    def test_T36_replay_anchors_evidence_even_when_the_manifest_is_recommitted(self):
        l = world()
        adopt(l, proposal("D@1"))
        m = self.release(l)
        frozen = l.export_release(m)

        def recommitted(mutate):
            bad = json.loads(frozen)
            mutate(bad, bad["independence"])
            bad["manifest"]["independence"] = digest(bad["independence"])
            return encoded(bad), digest(bad["manifest"])

        def drop(kind):
            def mutate(b, e):
                gone = e["log"].index(next(x for x in e["log"] if x[2] == kind))
                del e["log"][gone]
                e["cuts"] = {r: c - (c > gone) for r, c in e["cuts"].items()}
                for record in e["adoptions"].values():
                    record["cut"] -= record["cut"] > gone
            return mutate

        for mutate in (drop("adopted"), drop("authored"), drop("scoped"), drop("assessed"),
                       lambda b, e: e["ancestry"].pop(b["manifest"]["snapshot"]),
                       lambda b, e: e["scopes"].clear(),
                       lambda b, e: e["adoptions"].clear(),
                       lambda b, e: e["cuts"].update({r: 0 for r in e["cuts"]}),
                       lambda b, e: e["proposals"]["D@1"].update(rule="other"),
                       # a review placed before the adoption that governed it
                       lambda b, e: e["cuts"].update(
                           {r: e["adoptions"][b["manifest"]["snapshot"]]["cut"] for r in e["cuts"]}),
                       # an adoption placed before the position its evidence names
                       lambda b, e: e["adoptions"][b["manifest"]["snapshot"]].update(
                           cut=e["adoptions"][b["manifest"]["snapshot"]]["cut"] + 1)):
            payload, manifest = recommitted(mutate)
            with self.assertRaisesRegex(Refusal, "^invalid_historical_independence$"):
                replay_frozen(payload, manifest)

        for kind, who in (("scoped", "steward"), ("adjudicated", "agent")):
            def mutate(b, e):
                e["log"].insert(2, ["D@1", who, kind, ""])  # just after D@1 was scoped
                e["cuts"] = {r: c + 1 for r, c in e["cuts"].items()}
                for record in e["adoptions"].values():
                    record["cut"] += 1
            payload, manifest = recommitted(mutate)
            with self.assertRaisesRegex(Refusal, "^non_independent_historical_decision$"):
                replay_frozen(payload, manifest)
        with self.assertRaisesRegex(Refusal, "^invalid_historical_manifest$"):
            replay_frozen(recommitted(drop("adopted"))[0], m)
    def test_T36_replay_ties_a_selection_to_the_position_it_was_made_at(self):
        l = world()
        l.propose(proposal("D@1"))
        a, b = scope(l, "D@1", ("g1",), R1), scope(l, "D@1", IDS, R2)
        l.adjudicate_scope("D@1", a, [a, b], R3, "synthetic")
        plan = digest(l.preview_impact("D@1", a, l.head))
        l.adopt(plan, l.confirm_materiality(plan, R4), "steward", l.head)
        m = self.release(l)
        bad = json.loads(l.export_release(m))
        for record in bad["independence"]["adoptions"].values():
            record["adjudications"][a][1] = 1  # only the authorship precedes it
        bad["manifest"]["independence"] = digest(bad["independence"])
        with self.assertRaisesRegex(Refusal, "^invalid_historical_independence$"):
            replay_frozen(encoded(bad), digest(bad["manifest"]))

    def test_T36_replay_checks_every_ancestor_snapshot_against_its_digest(self):
        l = world()
        adopt(l, proposal("D@1"))
        m = self.release(l)
        bad = json.loads(l.export_release(m))
        genesis = next(h for h, s in bad["independence"]["ancestry"].items() if s["predecessor"] is None)
        bad["independence"]["ancestry"][genesis]["source_digest"] = "0" * 64
        bad["manifest"]["independence"] = digest(bad["independence"])
        with self.assertRaisesRegex(Refusal, "^invalid_historical_independence$"):
            replay_frozen(encoded(bad), digest(bad["manifest"]))


class RuleCoverageTests(Base):
    """One named test per rule that no other test would miss."""

    def settled(self, l, author="agent", scoper=R1):
        l.propose(proposal("D@1", author=author))
        a, b = scope(l, "D@1", ("g1",), scoper), scope(l, "D@1", IDS, R2)
        l.adjudicate_scope("D@1", a, [a, b], R3, "synthetic")
        return a, l.scope_settlements("D@1")[0]["id"]

    def test_reopening_discards_the_independent_selection(self):
        l = world()
        a, settlement = self.settled(l)
        self.assertIn(a, l._adjudicated)
        l.reopen_scope_settlement(settlement, "steward", R4, "synthetic")
        self.assertNotIn(a, l._adjudicated)

    def test_an_author_cannot_review_a_reopening(self):
        l = world(grant("human", "contributor"), grant("human", "source_reviewer"))
        _, settlement = self.settled(l, author="human")
        self.refused(l, "independent_reconsideration_required",
                     l.reopen_scope_settlement, settlement, "steward", "human", "r")

    def test_the_authorizing_steward_cannot_review_their_own_reopening(self):
        l = world(grant("both", "steward"), grant("both", "source_reviewer"))
        _, settlement = self.settled(l)
        self.refused(l, "independent_reconsideration_required",
                     l.reopen_scope_settlement, settlement, "both", "both", "r")

    def test_adjudication_cannot_select_against_a_settlement(self):
        l = world()
        l.propose(proposal("D@1b"))
        narrow, wide = scope(l, "D@1b", (), R4), scope(l, "D@1b", ("g1",), R5)
        l.propose(proposal("D@1"))
        a, b = scope(l, "D@1", ("g1",), R1), scope(l, "D@1", (), R2)
        l.adjudicate_scope("D@1", a, [a, b], R3, "synthetic")
        self.refused(l, "settled_scope_conflict",
                     l.adjudicate_scope, "D@1b", narrow, [narrow, wide], R6, "r")
        l.adjudicate_scope("D@1b", wide, [narrow, wide], R6, "r")

    def test_judging_a_restatement_bars_determining_distinctness(self):
        for copy, value in (("copy-of-prior", "A"), ("copy-of-ref", "B")):
            l = world()
            l.propose(proposal("D@1", "A"))
            l.propose(proposal("other", "B"))
            l.propose(proposal(copy, value))
            scope(l, copy, ("g1",), R4)
            self.refused(l, "independent_distinctness_required",
                         l.determine_distinct, "other", "D@1", R4, "r")
            l.determine_distinct("other", "D@1", R5, "r")

    def test_whitespace_does_not_make_a_value_materially_different(self):
        l = world()
        l.propose(proposal("D@1", "use A here"))
        for ref, value in (("padded", "  use A here "), ("spaced", "use   A\there")):
            l.propose(proposal(ref, value))
            self.refused(l, "invalid_distinctness", l.determine_distinct, ref, "D@1", R4, "r")
        l.propose(proposal("cased", "use a here"))
        l.determine_distinct("cased", "D@1", R4, "r")
        # A restatement differing only in spacing still carries its participants.
        l.propose(proposal("other", "B"))
        scope(l, "padded", ("g1",), R5)
        self.refused(l, "independent_distinctness_required",
                     l.determine_distinct, "other", "D@1", R5, "r")

    def test_rendering_independence_follows_history_after_the_policy_is_removed(self):
        l = world(grant(R2, "rendering_reviewer"), grant(R4, "rendering_reviewer"))
        adopt(l, proposal("D@1"), assessor=R2)
        successor(l, "D@2", "B", "D@1", included=())
        successor(l, "D@3", "C", "D@2", included=())
        self.assertEqual(l.resolve_current(l.head, "P", S, "g1"), ())
        self.refused(l, "independent_rendering_review_required", review, l, "P:g1", R2)
        review(l, "P:g1", R4)


class SettlementTests(Base):
    def settled(self, l, ref="D@1"):
        l.propose(proposal(ref))
        a = scope(l, ref, ("g1",), R1)
        b = scope(l, ref, IDS, R2)
        l.adjudicate_scope(ref, a, [a, b], R3, "synthetic")
        return a, b, l.scope_settlements(ref)[0]["id"]

    def test_T33_original_attack_one_reviewer_cannot_overwrite_an_adjudication(self):
        l = world()
        a, _, _ = self.settled(l)
        self.refused(l, "settled_scope_conflict", scope, l, "D@1", IDS, R1, a)
        self.refused(l, "settled_scope_conflict", scope, l, "D@1", IDS, R4)
        self.refused(l, "settled_scope_conflict", scope, l, "D@1", ("g1",), R4, None, ("unrelated",))

    def test_T33_new_ref_and_rejection_do_not_escape_the_settlement(self):
        l = world()
        self.settled(l)
        l.propose(proposal("D@1b", "B"))
        self.refused(l, "settled_scope_conflict", scope, l, "D@1b", IDS, R4)
        l.dispose("D@1", "steward", "rejected", "synthetic")
        self.refused(l, "settled_scope_conflict", scope, l, "D@1b", IDS, R4)

    def test_T33_scope_confirmed_before_the_settlement_cannot_be_planned(self):
        l = world()
        l.propose(proposal("D@1b"))
        early = scope(l, "D@1b", IDS, R4)
        self.settled(l)
        self.refused(l, "settled_scope_conflict", l.preview_impact, "D@1b", early, l.head)

    def test_T33_uncontested_occurrences_stay_revisable(self):
        l = world()
        l.propose(proposal("D@1"))
        a = scope(l, "D@1", ("g1",), R1)
        b = scope(l, "D@1", (), R2)
        l.adjudicate_scope("D@1", a, [a, b], R3, "synthetic")
        self.assertEqual(l.scope_settlements("D@1")[0]["contested"], [["g1", "included"]])
        scope(l, "D@1", IDS, R1, a)

    def test_T33_materially_different_rule_and_profile_are_not_locked(self):
        l = world()
        self.settled(l)
        for p in (proposal("style", rule="style"), proposal("Q@1", profile="Q")):
            l.propose(p)
            scope(l, p.ref, IDS, R4)
        l.propose(proposal("other", "B"))
        l.determine_distinct("other", "D@1", R4, "materially different")
        scope(l, "other", IDS, R5)

    def test_T33_authorized_reopening_restores_the_conflict(self):
        l = world()
        a, b, settlement = self.settled(l)
        plan = digest(l.preview_impact("D@1", a, l.head))
        m = l.confirm_materiality(plan, R1)
        r = l.reopen_scope_settlement
        self.refused(l, "unknown_settlement", r, "absent", "steward", R4, "r")
        self.refused(l, "unauthorized:steward", r, settlement, "agent", R4, "r")
        self.refused(l, "unauthorized:source_reviewer", r, settlement, "steward", "steward", "r")
        self.refused(l, "invalid_reopening", r, settlement, "steward", R4, " ")
        self.refused(l, "independent_reconsideration_required", r, settlement, "steward", R2, "r")
        r(settlement, "steward", R4, "new synthetic evidence")
        self.refused(l, "invalid_reopening", r, settlement, "steward", R4, "r")
        self.assertEqual(l._scope_heads["D@1"], tuple(sorted((a, b))))
        self.refused(l, "conflicting_scope", l.adopt, plan, m, "steward", l.head)
        for involved in (R1, R2, R3, R4):
            self.refused(l, "independent_adjudication_required",
                         l.adjudicate_scope, "D@1", b, [a, b], involved, "r")
        l.adjudicate_scope("D@1", b, [a, b], R5, "fresh")
        self.assertEqual([s["live"] for s in l.scope_settlements("D@1")].count(True), 1)
        fresh = digest(l.preview_impact("D@1", b, l.head))
        l.adopt(fresh, l.confirm_materiality(fresh, R1), "steward", l.head)
        self.assertEqual(l.resolve_current(l.head, "P", S, "unrelated"), ("D@1",))

    def test_T33_adoption_does_not_unlock_a_settlement_for_a_successor(self):
        l = world()
        a, _, _ = self.settled(l)
        plan = digest(l.preview_impact("D@1", a, l.head))
        l.adopt(plan, l.confirm_materiality(plan, R1), "steward", l.head)
        l.propose(proposal("D@2", "A", "D@1"))
        self.refused(l, "settled_scope_conflict", scope, l, "D@2", IDS, R4)

    def test_T33_materiality_has_no_reversal_path_after_adjudication(self):
        l = world()
        _, plan = planned(l, proposal("D@1"))
        low = l.confirm_materiality(plan, R1)
        high = l.confirm_materiality(plan, R2, {"P:g1": FULL})
        l.adjudicate_materiality(plan, high, [low, high], R3, "synthetic")
        self.refused(l, "invalid_tier_downgrade_or_coverage",
                     l.confirm_materiality, plan, R2, {"P:g1": TARGETED}, high)
        _, renamed = planned(l, proposal("D@1b"), reviewer=R4)
        self.refused(l, "invalid_tier_downgrade_or_coverage",
                     l.confirm_materiality, renamed, R4, {"P:g1": TARGETED})


class IndependenceTests(Base):
    def test_T34_original_attacks_overruled_and_inherited_authors_cannot_adopt(self):
        stewards = tuple(grant(r, "steward") for r in (R1, R2, R3, R4, R5))
        l = world(*stewards)
        l.propose(proposal("D@1"))
        a, b = scope(l, "D@1", ("g1",), R1), scope(l, "D@1", IDS, R2)
        l.adjudicate_scope("D@1", a, [a, b], R3, "synthetic")
        plan = digest(l.preview_impact("D@1", a, l.head))
        low = l.confirm_materiality(plan, R4)
        high = l.confirm_materiality(plan, R2, {"P:g1": FULL})
        l.adjudicate_materiality(plan, high, [low, high], R5, "synthetic")
        for who in (R1, R2, R3, R4, R5):  # R4 authored only the overruled judgment
            self.refused(l, "independent_materiality_required", l.adopt, plan, high, who, l.head)
        l.adopt(plan, high, "steward", l.head)

        l = world(grant(R2, "steward"), grant(R2, "rendering_reviewer"))
        _, plan = planned(l, proposal("D@1"))
        l.confirm_materiality(plan, R2)
        _, again = planned(l, proposal("D@1b"), reviewer=R3)  # inherited across refs
        m = l.confirm_materiality(again, R3)
        self.refused(l, "independent_materiality_required", l.adopt, again, m, R2, l.head)
        l.adopt(again, m, "steward", l.head)
        self.refused(l, "independent_rendering_review_required", review, l, "P:g1", R2)

    def test_T34_counted_source_judgments_are_not_the_authors(self):
        l = world(grant("human", "contributor"), grant("human", "source_reviewer"))
        _, plan = planned(l, proposal("D@1", author="human"), reviewer="human")
        m = l.confirm_materiality(plan, R2)
        self.refused(l, "independent_source_confirmation_required", l.adopt, plan, m, "steward", l.head)
        _, plan = planned(l, proposal("D@1b", author="human"), reviewer=R1)
        m = l.confirm_materiality(plan, "human")
        self.refused(l, "independent_source_confirmation_required", l.adopt, plan, m, "steward", l.head)
        # A copy authored by the agent does not make the human independent of it.
        _, plan = planned(l, proposal("D@1c"), reviewer="human")
        m = l.confirm_materiality(plan, R2)
        self.refused(l, "independent_source_confirmation_required", l.adopt, plan, m, "steward", l.head)

    def test_T34_adjudicated_selection_counts_even_if_the_author_proposed_it(self):
        l = world(grant("human", "contributor"), grant("human", "source_reviewer"))
        l.propose(proposal("D@1", author="human"))
        a, b = scope(l, "D@1", ("g1",), "human"), scope(l, "D@1", (), R2)
        l.adjudicate_scope("D@1", a, [a, b], R3, "synthetic")
        plan = digest(l.preview_impact("D@1", a, l.head))
        l.adopt(plan, l.confirm_materiality(plan, R1), "steward", l.head)

    def test_T34_replacing_an_adjudicated_judgment_loses_the_independent_selection(self):
        l = world(grant("human", "contributor"), grant("human", "source_reviewer"))
        _, plan = planned(l, proposal("D@1", author="human"))
        mine = l.confirm_materiality(plan, "human")
        other = l.confirm_materiality(plan, R2, {"P:g1": FULL})
        l.adjudicate_materiality(plan, other, [mine, other], R3, "synthetic")
        l.adopt(plan, other, "steward", l.head)  # R2's judgment, independently selected

        l = world(grant("human", "contributor"), grant("human", "source_reviewer"))
        l.propose(proposal("D@1", author="human"))
        a, b = scope(l, "D@1", ("g1",), "human"), scope(l, "D@1", (), R2)
        l.adjudicate_scope("D@1", a, [a, b], R3, "synthetic")
        widened = scope(l, "D@1", IDS, "human", a)  # "unrelated" was never contested
        plan = digest(l.preview_impact("D@1", widened, l.head))
        m = l.confirm_materiality(plan, R1)
        self.refused(l, "independent_source_confirmation_required", l.adopt, plan, m, "steward", l.head)

    def test_T34_an_author_cannot_confirm_a_reworded_copy(self):
        l = world(grant("human", "contributor"), grant("human", "source_reviewer"))
        l.propose(proposal("D@1", "A", author="human"))
        _, plan = planned(l, proposal("D@1-reworded", "A "), reviewer="human")
        m = l.confirm_materiality(plan, R2)
        self.refused(l, "independent_source_confirmation_required", l.adopt, plan, m, "steward", l.head)

    def test_T34_adjudicators_have_no_judgment_anywhere_in_lineage(self):
        l = world()
        adopt(l, proposal("D@1"), scoper=R1, assessor=R2)
        q = inquiry(l, "D@1")
        l.propose(proposal("D@2", "B", "D@1"))
        a, b = scope(l, "D@2", ("g1",), R3), scope(l, "D@2", IDS, R4)
        for who in (R1, R2):
            self.refused(l, "independent_adjudication_required",
                         l.adjudicate_scope, "D@2", a, [a, b], who, "r")
        l.adjudicate_scope("D@2", a, [a, b], R5, "r")

    def test_T35_rejection_does_not_reset_the_excluded_authority(self):
        l = world(grant(R2, "rendering_reviewer"))
        adopt(l, proposal("D@1"), scoper=R1, assessor=R2)
        successor(l, "D@2", "B", "D@1")
        successor(l, "D@3", "C", "D@2")
        self.refused(l, "independent_rendering_review_required", review, l, "P:g1", R2)
        review(l, "P:g1", R2, disposition="rejected", reason="contributing is legitimate")
        self.refused(l, "independent_rendering_review_required", review, l, "P:g1", R2)
        review(l, "P:g1", R2, disposition="request_changes", reason="r")
        self.refused(l, "independent_rendering_review_required", review, l, "P:g1", R2)

    def test_T35_adopting_steward_cannot_approve_and_retention_counts(self):
        l = world(grant("steward", "rendering_reviewer"), grant(R3, "rendering_reviewer"),
                  grant("steward-2", "steward"), grant("steward-2", "rendering_reviewer"))
        adopt(l, proposal("D@1"))
        self.refused(l, "independent_rendering_review_required", review, l, "P:g1", "steward")
        q = inquiry(l, "D@1")
        review(l, "P:g1", "steward-2")
        review(l, "P:g1", R3)
        l.consider(q, "steward-2", "retained", "r", R3)
        for who in ("steward-2", R3):
            self.refused(l, "independent_rendering_review_required", review, l, "P:g1", who)

    def test_T35_controls_eligible_for_unrelated_and_after_rejecting(self):
        l = world(*(grant(r, "rendering_reviewer") for r in (R1, R2, R4)))
        adopt(l, proposal("D@1"))
        adopt(l, proposal("Q@1", profile="Q"), scoper=R2, assessor=R2)
        review(l, "P:g1", R2)                 # only judged another profile
        review(l, "P:unrelated", R2)          # nothing has ever governed it
        review(l, "Q:g1", R1)
        review(l, "P:g1", R4, disposition="rejected", reason="r")
        review(l, "P:g1", R4, content="corrected")
        adopt(l, proposal("other", "B", rule="style"), ("unrelated",), scoper=R4, assessor=R4)
        review(l, "P:g1", R4)

    def test_T35_distinct_proposal_contributes_no_exclusion(self):
        l = world(grant(R4, "rendering_reviewer"))
        adopt(l, proposal("D@1"))
        l.propose(proposal("other", "B"))
        scope(l, "other", ("g1",), R4)
        self.refused(l, "independent_rendering_review_required", review, l, "P:g1", R4)
        l.determine_distinct("other", "D@1", R5, "materially different")
        review(l, "P:g1", R4)

    def test_T35_retention_and_block_roles(self):
        l = world(grant("human", "contributor"), grant("human", "source_reviewer"),
                  grant("steward-2", "steward"), grant("steward-2", "source_reviewer"),
                  grant(R2, "steward"))
        adopt(l, proposal("D@1", author="human"), steward="steward-2")
        q = inquiry(l, "D@1")
        for who in ("human", "steward-2"):
            self.refused(l, "independent_retention_review_required",
                         l.consider, q, "steward", "retained", "r", who)
        finding = l.report_block("D@1", ["g1"], R2, "r", l.head)
        rb = l.resolve_block
        self.refused(l, "independent_block_review_required", rb, finding, "steward", "human", "r", l.head)
        self.refused(l, "independent_block_disposition_required", rb, finding, R2, R3, "r", l.head)
        rb(finding, "steward", R1, "r", l.head)
        self.refused(l, "independent_retention_disposition_required",
                     l.consider, q, R2, "retained", "r", R3)
        l.consider(q, "steward", "retained", "r", R1)  # confirmed the original scope


class CompilerTests(Base):
    def release(self, l, refs):
        return l.compile_candidate(l.head, "P", S, list(refs), list(refs.values()), "release-custodian")

    def test_T36_compiler_rechecks_an_injected_non_independent_review(self):
        l = world(grant("steward", "rendering_reviewer"))
        adopt(l, proposal("D@1"))
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        good = self.release(l, refs)
        forged = replace(l._reviews[refs["P:g1"]], reviewer="steward", prior=refs["P:g1"])
        ref = digest(forged)
        l._reviews[ref], l._review_heads["P:g1"] = forged, ref
        self.refused(l, "independent_rendering_review_required", self.release, l, {**refs, "P:g1": ref})
        self.assertTrue(replay_frozen(l.export_release(good), good))

    def test_T36_compiler_checks_the_predecessor_a_lower_tier_relies_on(self):
        l = world(grant("steward", "rendering_reviewer"))
        adopt(l, proposal("D@1"))
        base = review(l, "P:g1")
        self.release(l, {"P:g1": base, "P:unrelated": review(l, "P:unrelated")})
        # A predecessor approval that never passed qualify.
        forged = replace(l._reviews[base], reviewer="steward", prior=base)
        ref = digest(forged)
        l._reviews[ref], l._review_heads["P:g1"] = forged, ref
        l._review_cuts[ref] = l._review_cuts[base]  # recorded where qualify would have
        successor(l, "D@2", "A", "D@1")
        carried = review(l, "P:g1", tier=MECHANICAL)
        self.refused(l, "independent_rendering_review_required", self.release, l,
                     {"P:g1": carried, "P:unrelated": review(l, "P:unrelated")})
        self.assertEqual(l._reviews[carried].prior, ref)

    def test_T36_replay_refuses_missing_altered_or_non_independent_evidence(self):
        l = world()
        adopt(l, proposal("D@1"))
        m = self.release(l, {a: review(l, a) for a in ("P:g1", "P:unrelated")})
        frozen = l.export_release(m)
        for mutate in (lambda b: b.pop("independence"),
                       lambda b: b["independence"]["log"].pop(),
                       lambda b: b["independence"]["ancestry"].clear(),
                       lambda b: b["independence"].update(extra=1)):
            bad = json.loads(frozen)
            mutate(bad)
            with self.assertRaisesRegex(Refusal, "^invalid_historical_independence$"):
                replay_frozen(encoded(bad), m)
        # A consistently re-committed bundle still cannot count a participant.
        bad = json.loads(frozen)
        rid = bad["manifest"]["reviews"][0]
        bad["independence"]["log"] += [["D@1", "steward", "retained", ""],
                                       ["D@1", "rendering-reviewer", "retention_reviewed", ""]]
        bad["independence"]["cuts"][rid] = len(bad["independence"]["log"])
        bad["manifest"]["independence"] = digest(bad["independence"])
        with self.assertRaisesRegex(Refusal, "^non_independent_historical_review$"):
            replay_frozen(encoded(bad), digest(bad["manifest"]))


if __name__ == "__main__":
    unittest.main()
