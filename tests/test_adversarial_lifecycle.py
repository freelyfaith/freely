"""RFD 0002 v0.2 adversarial tests. All payloads, reviewers and occurrences are fixtures."""
from copy import deepcopy
from itertools import combinations, product
import json
import subprocess
import sys
import unittest

from prototype.decision_lifecycle import (
    Artifact, Grant, Ledger, FULL, MECHANICAL, TARGETED, Proposal, Refusal,
    digest, encoded, divine_name_fixture, genesis_fixture, fixture_grants, replay_frozen,
)
from test_decision_lifecycle import adopt, prepare, open_inquiry


def proposal(source, ref="D@1", value="A", parent=None, rule="phrase", profile="P"):
    return Proposal(ref, profile, source, rule, value, f"synthetic {value}", parent)


def base():
    ledger, source, ids = genesis_fixture()
    adopt(ledger, proposal(source), ("g1",))
    return ledger, source, ids


def qualify_all(l, profile="P"):
    return {a.id: l.qualify(a.id, "fixture:" + a.id, "rendering-reviewer", l.head)
            for a in l.artifacts.values() if a.profile == profile}


def compile_all(l, source, reviews, profile="P"):
    return l.compile_candidate(l.head, profile, source, list(reviews), reviews.values(), "release-custodian")


class AdversarialTests(unittest.TestCase):
    def assert_refusal_unchanged(self, ledger, reason, fn):
        # Check even the fixture's local record store and event log, not just head.
        before = deepcopy(vars(ledger))
        with self.assertRaisesRegex(Refusal, reason):
            fn()
        self.assertEqual(vars(ledger), before)

    def test_T11_demo_exposes_exact_impact_and_exclusion_ids(self):
        result = subprocess.run([sys.executable, "-m", "prototype.demo"], capture_output=True, check=True)
        report = json.loads(result.stdout)
        detail = report["impact_report"]
        expected_occurrences = {f"synthetic-{i:04d}" for i in range(990)}
        expected_artifacts = {f"P:passage-{i:03d}" for i in range(248)}
        self.assertEqual(set(detail["affected_occurrences"]), expected_occurrences)
        self.assertEqual(set(detail["excluded_occurrences"]), {f"synthetic-{i:04d}" for i in range(990, 1000)})
        self.assertEqual({a["id"] for a in detail["affected_artifacts"]}, expected_artifacts)
        self.assertEqual({a["minimum_tier"] for a in detail["affected_artifacts"]}, {TARGETED})
        self.assertEqual({o for a in detail["affected_artifacts"] for o in a["affected_occurrences"]},
                         expected_occurrences)
        self.assertEqual(detail["unresolved_occurrences"], [])
        self.assertEqual(detail["status"], "prospective")
        self.assertEqual(report["affected_renderings"], len(detail["affected_artifacts"]))

    def test_T13_exact_payload_identity(self):
        def run(value):
            l, s, _ = genesis_fixture()
            p = proposal(s, value=value)
            plan, m = prepare(l, p, ("g1",))
            l.adopt(digest(plan), m, "steward", l.head)
            reviews = qualify_all(l)  # identical fixture text across ledgers
            release = compile_all(l, s, reviews)
            return digest(p), plan.scope, digest(plan), l.head, reviews["P:g1"], release, l.replay(release)
        a, b = run("A"), run("B")
        self.assertTrue(all(x != y for x, y in zip(a, b)))
        self.assertEqual(a, run("A"))  # deterministic identical inputs

    def test_T14_scope_replacement_and_conflict_invalidate_old_plan(self):
        l, s, _ = genesis_fixture()
        plan, m = prepare(l, proposal(s), ("g1",))
        unknown = l.confirm_scope("D@1", [], ["unrelated"], ["g1"], "source-reviewer", replaces=plan.scope)
        self.assert_refusal_unchanged(l, "stale_scope", lambda: l.adopt(digest(plan), m, "steward", l.head))
        self.assert_refusal_unchanged(l, "unresolved_scope", lambda: l.preview_impact("D@1", unknown, l.head))
        competing = l.confirm_scope("D@1", ["g1"], ["unrelated"], [], "source-reviewer-2")
        self.assert_refusal_unchanged(l, "conflicting_scope", lambda: l.preview_impact("D@1", competing, l.head))
        self.assert_refusal_unchanged(l, "stale_or_invalid_conflict",
            lambda: l.adjudicate_scope("D@1", competing, [competing], "source-reviewer-3", "fixture"))
        self.assert_refusal_unchanged(l, "independent_adjudication_required",
            lambda: l.adjudicate_scope("D@1", competing, [unknown, competing], "source-reviewer-2", "fixture"))
        l.adjudicate_scope("D@1", competing, [unknown, competing], "source-reviewer-3", "qualified resolution")
        fresh = l.preview_impact("D@1", competing, l.head)
        self.assertNotEqual(digest(plan), digest(fresh))
        fm = l.confirm_materiality(digest(fresh), "source-reviewer")
        l.adopt(digest(fresh), fm, "steward", l.head)
        self.assertEqual(l.resolve_current(l.head, "P", s, "g1"), ("D@1",))

    def test_T14_adjudication_of_original_scope_still_requires_fresh_plan(self):
        l, s, _ = genesis_fixture()
        plan, m = prepare(l, proposal(s), ("g1",))
        other = l.confirm_scope("D@1", [], ["unrelated"], ["g1"], "source-reviewer-2")
        l.adjudicate_scope("D@1", plan.scope, [other, plan.scope], "source-reviewer-3", "resolved fixture disagreement")
        self.assert_refusal_unchanged(l, "stale_impact_plan", lambda: l.adopt(digest(plan), m, "steward", l.head))
        refreshed = l.preview_impact("D@1", plan.scope, l.head)
        self.assertNotEqual(digest(refreshed), digest(plan))

    def test_T15_escalation_cannot_be_bypassed(self):
        l, s, _ = base()
        old = l.qualify("P:g1", "fixture A", "rendering-reviewer", l.head)
        q = open_inquiry(l, "D@1")
        plan, low = prepare(l, proposal(s, "D@2", "B", "D@1"), ("g1",))
        high = l.confirm_materiality(digest(plan), "source-reviewer", {"P:g1": FULL}, replaces=low)
        self.assert_refusal_unchanged(l, "stale_materiality", lambda: l.adopt(digest(plan), low, "steward", l.head, q))
        self.assert_refusal_unchanged(l, "downgrade",
            lambda: l.confirm_materiality(digest(plan), "source-reviewer", {"P:g1": TARGETED}, replaces=high))
        l.adopt(digest(plan), high, "steward", l.head, q)
        self.assert_refusal_unchanged(l, "downgrade",
            lambda: l.qualify("P:g1", "fixture B", "rendering-reviewer", l.head, TARGETED, old))
        self.assert_refusal_unchanged(l, "stale_impact_plan",
            lambda: l.confirm_materiality(digest(plan), "source-reviewer-2", {"P:g1": FULL}))
        l.qualify("P:g1", "fixture B", "rendering-reviewer", l.head, FULL, old)

    def test_T15_competing_materiality_fail_closed(self):
        l, s, _ = base()
        q = open_inquiry(l, "D@1")
        plan, low = prepare(l, proposal(s, "D@2", "B", "D@1"), ("g1",))
        high = l.confirm_materiality(digest(plan), "source-reviewer-2", {"P:g1": FULL})
        for m in (low, high):
            self.assert_refusal_unchanged(l, "conflicting_materiality",
                lambda: l.adopt(digest(plan), m, "steward", l.head, q))
        self.assert_refusal_unchanged(l, "downgrade",
            lambda: l.adjudicate_materiality(digest(plan), low, (low, high), "source-reviewer-3", "no"))
        l.adjudicate_materiality(digest(plan), high, (low, high), "source-reviewer-3", "conservative")
        l.adopt(digest(plan), high, "steward", l.head, q)

    def test_T15_replanning_preserves_escalation_and_requires_old_conflict_disposition(self):
        l, s, _ = base()
        q = open_inquiry(l, "D@1")
        plan, low = prepare(l, proposal(s, "D@2", "B", "D@1"), ("g1",))
        high = l.confirm_materiality(digest(plan), "source-reviewer-2", {"P:g1": FULL})
        l.qualify("P:g1", "fixture approved in meantime", "rendering-reviewer", l.head)
        fresh = l.preview_impact("D@2", plan.scope, l.head)
        self.assertEqual(dict(fresh.affected), {"P:g1": FULL})
        self.assertIn(high, fresh.inherited_materiality)
        fm = l.confirm_materiality(digest(fresh), "source-reviewer")
        self.assert_refusal_unchanged(l, "conflicting_prior_materiality",
            lambda: l.adopt(digest(fresh), fm, "steward", l.head, q))
        l.adjudicate_materiality(digest(plan), high, (low, high), "source-reviewer-3", "resolve old conflict")
        self.assert_refusal_unchanged(l, "stale_impact_plan",
            lambda: l.adopt(digest(plan), high, "steward", l.head, q))
        l.adopt(digest(fresh), fm, "steward", l.head, q)

    def test_T16_artifact_review_revision_changes_plan(self):
        l, s, _ = base()
        old = l.qualify("P:g1", "old", "rendering-reviewer", l.head)
        q = open_inquiry(l, "D@1")
        plan, m = prepare(l, proposal(s, "D@2", "B", "D@1"), ("g1",))
        old_index = l.index
        revised = l.qualify("P:g1", "corrected", "rendering-reviewer", l.head, prior=old)
        self.assertNotEqual(l.index, old_index)
        self.assert_refusal_unchanged(l, "stale_impact_plan",
            lambda: l.adopt(digest(plan), m, "steward", l.head, q))
        fresh = l.preview_impact("D@2", plan.scope, l.head)
        report = l.impact_report(digest(fresh))
        self.assertEqual(report["affected_artifacts"], [{
            "id": "P:g1", "minimum_tier": TARGETED, "confirmed_tier": None,
            "prior_selected_review": revised, "affected_occurrences": ["g1"],
        }])
        self.assertEqual(report["excluded_occurrences"], ["unrelated"])
        m2 = l.confirm_materiality(digest(fresh), "source-reviewer")
        l.adopt(digest(fresh), m2, "steward", l.head, q)

    def test_T17_negative_dispositions_and_current_exact_revision(self):
        for disposition in ("request_changes", "rejected", "deferred"):
            with self.subTest(disposition=disposition):
                l, s, _ = base()
                approved = qualify_all(l)
                release = compile_all(l, s, approved)
                archived = l.replay(release)
                a = "P:g1"
                old = approved[a]
                self.assert_refusal_unchanged(l, "stale_or_missing_selected_review",
                    lambda: l.qualify(a, "new text", "rendering-reviewer", l.head))
                bad = l.qualify(a, "new text", "rendering-reviewer", l.head, prior=old,
                                disposition=disposition, reason="fixture finding")
                self.assert_refusal_unchanged(l, "non_effective_rendering_review",
                    lambda: compile_all(l, s, approved))
                approved[a] = bad
                self.assert_refusal_unchanged(l, "non_effective_rendering_review",
                    lambda: compile_all(l, s, approved))
                self.assert_refusal_unchanged(l, "stale_or_missing_selected_review",
                    lambda: l.qualify(a, "corrected", "rendering-reviewer", l.head, prior=old))
                approved[a] = l.qualify(a, "corrected", "rendering-reviewer", l.head, prior=bad)
                self.assertNotEqual(compile_all(l, s, approved), release)
                self.assertEqual(l.replay(release), archived)

    def test_T18_ordinary_inquiry_vs_scoped_block_and_retention(self):
        l, s, _ = base()
        p, q = qualify_all(l), qualify_all(l, "Q")
        h = l.head
        ancient = compile_all(l, s, p)
        inquiry = open_inquiry(l, "D@1")
        self.assertEqual(compile_all(l, s, p), ancient)
        self.assert_refusal_unchanged(l, "unauthorized",
            lambda: l.report_block("D@1", ["g1"], "agent", "fixture", h))
        f = l.report_block("D@1", ["g1"], "source-reviewer", "material fixture concern", h)
        self.assertEqual(l.resolve(h, "P", s, "g1"), ("D@1",))  # explicit history
        self.assert_refusal_unchanged(l, "stale_governance",
            lambda: l.resolve_current(h, "P", s, "g1"))
        self.assert_refusal_unchanged(l, "blocking_finding",
            lambda: l.resolve_current(l.head, "P", s, "g1"))
        self.assertEqual(l.resolve_current(l.head, "P", s, "unrelated"), ())
        self.assertEqual(l.resolve_current(l.head, "Q", s, "g1"), ())
        self.assert_refusal_unchanged(l, "blocking_finding", lambda: compile_all(l, s, p))
        compile_all(l, s, q, "Q")
        part = l.authorize_partial(l.head, "P", s, ["P:unrelated"], "steward", "exclude blocked fixture occurrence")
        l.compile_candidate(l.head, "P", s, ["P:unrelated"], [p["P:unrelated"]], "release-custodian", partial_scope=part)
        self.assert_refusal_unchanged(l, "unresolved_blocking_finding",
            lambda: l.consider(inquiry, "steward", "retained", "fixture", "source-reviewer-2"))
        self.assert_refusal_unchanged(l, "independent_block_review_required",
            lambda: l.resolve_block(f, "steward", "source-reviewer", "fixture", l.head))
        l.resolve_block(f, "steward", "source-reviewer-2", "qualified finding resolved; existing text warranted", l.head)
        self.assertNotEqual(l.head, h)
        l.consider(inquiry, "steward", "retained", "fixture", "source-reviewer-2")
        compile_all(l, s, p)
        self.assertTrue(l.replay(ancient))

    def test_T18_withdrawal_tombstone_requires_successor_and_resolution(self):
        l, s, _ = base()
        p = qualify_all(l)
        f = l.report_block("D@1", ["g1"], "source-reviewer", "fixture", l.head)
        l.resolve_block(f, "steward", "source-reviewer-2", "withdraw", l.head, "withdrawn")
        self.assert_refusal_unchanged(l, "blocking_finding", lambda: compile_all(l, s, p))
        self.assert_refusal_unchanged(l, "inactive_target",
            lambda: l.resolve_block(f, "steward", "source-reviewer-2", "wrong", l.head))
        q = open_inquiry(l, "D@1")
        plan = adopt(l, proposal(s, "D@2", "B", "D@1"), ("g1",), q)
        self.assertEqual(dict(plan.affected), {"P:g1": FULL})
        self.assert_refusal_unchanged(l, "blocking_finding", lambda: compile_all(l, s, p))
        l.resolve_block(f, "steward", "source-reviewer-2", "successor addresses finding", l.head, "resolved_by_successor")
        self.assertEqual(l.resolve_current(l.head, "P", s, "g1"), ("D@2",))
        p["P:g1"] = l.qualify("P:g1", "replacement", "rendering-reviewer", l.head, prior=p["P:g1"])
        compile_all(l, s, p)

    def test_T19_same_dimension_conflict_does_not_select_newest_or_narrowest(self):
        l, s, _ = base()
        l.propose(proposal(s, "D@2", "B"))
        scope = l.confirm_scope("D@2", ["g1"], ["unrelated"], [], "source-reviewer")
        self.assert_refusal_unchanged(l, "conflicting_policy", lambda: l.preview_impact("D@2", scope, l.head))
        self.assertEqual(l.resolve_current(l.head, "P", s, "g1"), ("D@1",))
        # Deferred successor never silently replaces the active decision.
        l.dispose("D@2", "steward", "deferred", "unresolved material concern")
        self.assertEqual(l.resolve_current(l.head, "P", s, "g1"), ("D@1",))

    def test_T19_unsupported_exception_refuses_without_silent_precedence(self):
        l, s, _ = base()
        exception = Proposal("exception@1", "P", s, "phrase", "B", "fixture",
                             relation="excepts", relation_target="D@1")
        self.assert_refusal_unchanged(l, "unsupported_relation", lambda: l.propose(exception))
        self.assertEqual(l.resolve_current(l.head, "P", s, "g1"), ("D@1",))

    def test_T20_duplicate_coverage_not_a_complete_release(self):
        l, s, _ = base()
        l.register_artifact(Artifact("P:duplicate", "P", s, ("g1",)))
        p = qualify_all(l)
        self.assert_refusal_unchanged(l, "ambiguous_source_coverage", lambda: compile_all(l, s, p))

    def test_T21_distinct_attributed_observations_preserved(self):
        l, s, _ = base()
        q = l.request("q1", "D@1", "fixture observation A", "agent")
        self.assertEqual(l.request("q2", "D@1", "independent fixture observation B", "agent"), q)
        self.assertEqual([o[-1] for o in l.observations(q)],
                         ["fixture observation A", "independent fixture observation B"])
        self.assert_refusal_unchanged(l, "duplicate_reconsideration",
            lambda: l.request("q3", "D@1", "fixture observation A", "agent"))
        self.assert_refusal_unchanged(l, "invalid_reconsideration",
            lambda: l.request("q2", "D@1", "different evidence, reused id", "agent"))

    def test_T22_unknown_profile_not_non_applicability(self):
        l, s, _ = base()
        self.assertEqual(l.resolve_current(l.head, "Q", s, "g1"), ())
        self.assert_refusal_unchanged(l, "unknown_profile",
            lambda: l.resolve_current(l.head, "typo-P", s, "g1"))
        self.assert_refusal_unchanged(l, "unknown_occurrence",
            lambda: l.resolve_current(l.head, "P", "wrong-source", "g1"))

    def test_T22_assignment_only_current_content_and_scope_proof(self):
        l, s, _ = base()
        old = l.head
        q = open_inquiry(l, "D@1")
        plan = adopt(l, proposal(s, "D@2", "B", "D@1"), ("g1",), q)
        l.propose(proposal(s, "misleading@1", "C"))
        l.dispose("misleading@1", "steward", "rejected", "fixture unsupported")
        l.propose(proposal(s, "pending@1", "D"))
        l.dispose("pending@1", "steward", "deferred", "fixture pending")
        p = l.assignment(l.head, "P", s, "g1")
        self.assertEqual(p["decisions"], [{"ref": "D@2", "proposal_digest": plan.proposal_digest,
                                           "scope_digest": plan.scope, "rule": "phrase", "value": "B"}])
        self.assertEqual(l.assignment(l.head, "Q", s, "g1")["status"], "no_applicable_policy")
        self.assert_refusal_unchanged(l, "stale_governance", lambda: l.assignment(old, "P", s, "g1"))

    def test_T24_fresh_process_replay_and_tampered_dependencies(self):
        l, s, _ = base()
        m = compile_all(l, s, qualify_all(l))
        b, expected = l.export_release(m), l.replay(m)
        q = open_inquiry(l, "D@1")
        adopt(l, proposal(s, "D@2", "B", "D@1"), ("g1",), q)
        external = subprocess.run([sys.executable, "-c",
            "import sys; from prototype.decision_lifecycle import replay_frozen; "
            "sys.stdout.buffer.write(replay_frozen(sys.stdin.buffer.read(), sys.argv[1]))", m],
            input=b, capture_output=True, check=True)
        self.assertEqual(expected, external.stdout)
        for record, field in (("proposals", "value"), ("scopes", "included"),
                              ("artifacts", "occurrences"), ("reviews", "content")):
            with self.subTest(record=record):
                bad = json.loads(b)
                item = next(iter(bad[record]))
                bad[record][item][field] = "tampered"
                with self.assertRaisesRegex(Refusal, "invalid_historical"):
                    replay_frozen(encoded(bad), m)
        bad = json.loads(b)
        bad["reviews"].pop(next(iter(bad["reviews"])))
        with self.assertRaisesRegex(Refusal, "missing_frozen_dependency"):
            replay_frozen(encoded(bad), m)
        with self.assertRaisesRegex(Refusal, "invalid_historical_manifest"):
            replay_frozen(b, "0" * 64)
        self.assertEqual(l.replay(m), expected)

    def test_T25_partial_release_requires_fresh_authorized_exact_omissions(self):
        l, s, _ = base()
        p = qualify_all(l)
        selected = ["P:g1"]
        r = [p["P:g1"]]
        self.assert_refusal_unchanged(l, "implicit_omission",
            lambda: l.compile_candidate(l.head, "P", s, selected, r, "release-custodian", " "))
        self.assert_refusal_unchanged(l, "invalid_partial_scope",
            lambda: l.authorize_partial(l.head, "P", s, selected, "steward", " "))
        self.assert_refusal_unchanged(l, "unauthorized",
            lambda: l.authorize_partial(l.head, "P", s, selected, "agent", "fixture"))
        scope = l.authorize_partial(l.head, "P", s, selected, "steward", "explicitly omit unrelated")
        self.assert_refusal_unchanged(l, "invalid_or_stale_partial_scope",
            lambda: l.compile_candidate(l.head, "P", s, ["P:unrelated"], [p["P:unrelated"]],
                                        "release-custodian", partial_scope=scope))
        m = l.compile_candidate(l.head, "P", s, selected, r, "release-custodian", partial_scope=scope)
        self.assertEqual(json.loads(l.export_release(m))["partial"]["omitted_occurrences"], ["unrelated"])
        # Any selected revision change makes the authorized assembly stale.
        new = l.qualify("P:g1", "revised", "rendering-reviewer", l.head, prior=r[0])
        self.assert_refusal_unchanged(l, "invalid_or_stale_partial_scope",
            lambda: l.compile_candidate(l.head, "P", s, selected, [new], "release-custodian", partial_scope=scope))

    def test_T25_overlapping_grants_do_not_bypass_independence(self):
        _, s, ids = genesis_fixture()
        grants = (*fixture_grants(s), Grant("source-reviewer", "steward", ("P",), (s,)),
                  Grant("source-reviewer", "rendering_reviewer", ("P",), (s,)))
        l = Ledger({s: ids}, grants, [Artifact("P:"+o, "P", s, (o,)) for o in ids])
        plan, m = prepare(l, proposal(s), ("g1",))
        self.assert_refusal_unchanged(l, "independent_materiality_required",
            lambda: l.adopt(digest(plan), m, "source-reviewer", l.head))
        l.adopt(digest(plan), m, "steward", l.head)
        self.assert_refusal_unchanged(l, "independent_rendering_review_required",
            lambda: l.qualify("P:g1", "fixture", "source-reviewer", l.head))

    def test_T25_inconsistent_human_identity_cannot_self_authorize(self):
        _, s, ids = genesis_fixture()
        with self.assertRaisesRegex(Refusal, "inconsistent_actor_identity"):
            Ledger({s: ids}, (*fixture_grants(s), Grant("agent", "steward", ("P",), (s,), True)), [])


class DependencyHistoryTests(unittest.TestCase):
    def test_T23_divine_name_unrelated_adoptions_preserve_all_248_tiers(self):
        for tier, intervening in product(
                (TARGETED, MECHANICAL), ("none", "other-profile", "excluded-P", "both")):
            with self.subTest(tier=tier, intervening=intervening):
                l, s, ids = divine_name_fixture()
                adopt(l, proposal(s, "D@1", "NAME-A", rule="name"), ids[:990])
                adopt(l, proposal(s, "Q@1", "Q-NAME", rule="name", profile="Q"), ids)
                reviews = qualify_all(l)
                q_reviews = qualify_all(l, "Q")
                previous = compile_all(l, s, reviews)
                q = open_inquiry(l, "D@1")
                successor = "NAME-B" if tier == TARGETED else "NAME-A"
                plan = adopt(l, proposal(s, "D@2", successor, "D@1", "name"), ids[:990], q)
                changed_at = l.head
                self.assertEqual((len(plan.affected), set(dict(plan.affected).values())), (248, {tier}))
                if intervening in ("other-profile", "both"):
                    adopt(l, proposal(s, "Q:style", "style", rule="style", profile="Q"), ids[:4])
                if intervening in ("excluded-P", "both"):
                    adopt(l, proposal(s, "P:style", "style", rule="style"), ids[-1:])
                for a, minimum in plan.affected:
                    prior = reviews[a]
                    data = "NAME-B:" + a if tier == TARGETED else "fixture:" + a
                    ref = l.qualify(a, data, "rendering-reviewer", l.head, tier, prior)
                    self.assertEqual(l._reviews[ref].transitions[0][0], changed_at)
                    self.assertEqual(len(l._reviews[ref].transitions), 1)
                    reviews[a] = ref
                if intervening in ("excluded-P", "both"):
                    a = "P:passage-249"
                    reviews[a] = l.qualify(a, "fixture style", "rendering-reviewer", l.head, prior=reviews[a])
                if intervening in ("other-profile", "both"):
                    a = "Q:passage-000"
                    q_reviews[a] = l.qualify(a, "fixture style", "rendering-reviewer", l.head, prior=q_reviews[a])
                compile_all(l, s, reviews)
                compile_all(l, s, q_reviews, "Q")
                self.assertTrue(l.replay(previous))

    def test_T23_multiple_relevant_transitions_require_full(self):
        l, s, _ = base()
        old = l.qualify("P:g1", "A", "rendering-reviewer", l.head)
        q = open_inquiry(l, "D@1")
        adopt(l, proposal(s, "D@2", "B", "D@1"), ("g1",), q)
        q2 = open_inquiry(l, "D@2", "q2")
        adopt(l, proposal(s, "D@3", "A", "D@2"), ("g1",), q2)
        with self.assertRaisesRegex(Refusal, "downgrade"):
            l.qualify("P:g1", "A", "rendering-reviewer", l.head, TARGETED, old)
        full = l.qualify("P:g1", "A", "rendering-reviewer", l.head, FULL, old)
        self.assertEqual(len(l._reviews[full].transitions), 2)

    def test_T26_exhaustive_small_scope_and_policy_value_oracle(self):
        subsets = [set(c) for k in range(3) for c in combinations(("g1", "unrelated"), k)]
        for old, new, changed in product(subsets, subsets, (False, True)):
            with self.subTest(old=old, new=new, changed=changed):
                l, s, ids = genesis_fixture()
                adopt(l, proposal(s), old)
                h = l.head
                q = open_inquiry(l, "D@1")
                p = adopt(l, proposal(s, "D@2", "B" if changed else "A", "D@1"), new, q)
                oracle = {o: FULL if o in old ^ new else TARGETED if changed else MECHANICAL for o in old | new}
                self.assertEqual({o for o, _, _ in p.delta}, old | new)
                self.assertEqual(dict(p.affected), {"P:"+o: tier for o, tier in oracle.items()})
                for o in ids:
                    self.assertEqual(l.resolve(h, "P", s, o), ("D@1",) if o in old else ())
                    self.assertEqual(l.resolve_current(l.head, "P", s, o), ("D@2",) if o in new else ())
                    self.assertEqual(l.resolve_current(l.head, "Q", s, o), ())

    def test_T26_mixed_scope_shift_oracle(self):
        l, s, ids = divine_name_fixture()
        old, new = set(ids[:990]), set(ids[4:])
        adopt(l, proposal(s, "D@1", "NAME-A", rule="name"), old)
        adopt(l, proposal(s, "Q@1", "Q-NAME", rule="name", profile="Q"), ids)
        head = l.head
        q = open_inquiry(l, "D@1")
        plan = adopt(l, proposal(s, "D@2", "NAME-A", "D@1", "name"), new, q)
        expected = {a.id: FULL if set(a.occurrences) & (old ^ new) else MECHANICAL
                    for a in l.artifacts.values() if a.profile == "P"}
        self.assertEqual({o for o, _, _ in plan.delta}, set(ids))
        self.assertEqual(dict(plan.affected), expected)
        self.assertEqual([sum(x == t for x in expected.values()) for t in (FULL, MECHANICAL)], [4, 246])
        for o in ids:
            self.assertEqual(l.resolve(head, "P", s, o), ("D@1",) if o in old else ())
            self.assertEqual(l.resolve_current(l.head, "P", s, o), ("D@2",) if o in new else ())
            self.assertEqual(l.resolve_current(l.head, "Q", s, o), ("Q@1",))


if __name__ == "__main__":
    unittest.main()
