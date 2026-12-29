"""Synthetic RFD 0002 rehearsal. No actual translation is produced or qualified."""
import unittest

from prototype.decision_lifecycle import (
    Artifact, FULL, MECHANICAL, TARGETED, Proposal, Refusal, digest,
    divine_name_fixture, genesis_fixture,
)


def prepare(ledger, p, included, unresolved=()):
    ledger.propose(p)
    excluded = set(ledger.universes[p.source]) - set(included) - set(unresolved)
    scope = ledger.confirm_scope(p.ref, included, excluded, unresolved, "source-reviewer")
    plan = ledger.preview_impact(p.ref, scope, ledger.head)
    materiality = ledger.confirm_materiality(digest(plan), "source-reviewer")
    return plan, materiality


def adopt(ledger, p, included, inquiry=None):
    plan, m = prepare(ledger, p, included)
    ledger.adopt(digest(plan), m, "steward", ledger.head, inquiry)
    return plan


def open_inquiry(ledger, old, ident="q1"):
    ledger.request(ident, old, "synthetic reopening condition", "agent")
    ledger.consider(ident, "steward", "accepted", "fixture inquiry accepted")
    return ident


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.l, self.s, self.ids = genesis_fixture()

    def p(self, ref, value="A", profile="P", supersedes=None, material=False, rule="phrase"):
        return Proposal(ref, profile, self.s, rule, value, "hypothetical non-scholarly fixture", supersedes, material)

    def base(self):
        adopt(self.l, self.p("D@1"), ("g1",))
        return self.l.head

    def test_T01_proposal_and_rejected_deferred_never_govern(self):
        initial = self.l.head
        plan, m = prepare(self.l, self.p("D@1"), ("g1",))
        self.assertEqual(self.l.resolve(initial, "P", self.s, "g1"), ())
        # Even an agent fixture with a steward grant cannot adopt as a human.
        with self.assertRaisesRegex(Refusal, "unauthorized"):
            self.l.adopt(digest(plan), m, "agent", initial)
        self.l.dispose("D@1", "steward", "deferred", "fixture defer")
        self.assertEqual(self.l.head, initial)
        self.l.dispose("D@1", "steward", "rejected", "fixture reject")
        with self.assertRaisesRegex(Refusal, "not_proposed"):
            self.l.adopt(digest(plan), m, "steward", initial)
        self.assertEqual(self.l.resolve(initial, "P", self.s, "g1"), ())

    def test_T02_scope_confirmation_and_profile_source_isolation(self):
        self.l.propose(self.p("D@1"))
        with self.assertRaisesRegex(Refusal, "incomplete_or_overlapping"):
            self.l.confirm_scope("D@1", ["g1"], [], [], "source-reviewer")
        with self.assertRaisesRegex(Refusal, "unauthorized"):
            self.l.confirm_scope("D@1", ["g1"], ["unrelated"], [], "agent")
        scope = self.l.confirm_scope("D@1", ["g1"], [], ["unrelated"], "source-reviewer")
        with self.assertRaisesRegex(Refusal, "unresolved_scope"):
            self.l.preview_impact("D@1", scope, self.l.head)
        scope = self.l.confirm_scope("D@1", ["g1"], ["unrelated"], [], "source-reviewer", replaces=scope)
        plan = self.l.preview_impact("D@1", scope, self.l.head)
        m = self.l.confirm_materiality(digest(plan), "source-reviewer")
        with self.assertRaisesRegex(Refusal, "unauthorized"):
            self.l.adopt(digest(plan), m, "q-steward", self.l.head)
        self.l.adopt(digest(plan), m, "steward", self.l.head)
        self.assertEqual(self.l.resolve(self.l.head, "P", self.s, "g1"), ("D@1",))
        self.assertEqual(self.l.resolve(self.l.head, "P", self.s, "unrelated"), ())
        self.assertEqual(self.l.resolve(self.l.head, "Q", self.s, "g1"), ())
        with self.assertRaisesRegex(Refusal, "unknown_occurrence"):
            self.l.resolve(self.l.head, "P", "wrong-source", "g1")

    def test_T03_head_and_artifact_index_change_invalidate_plan(self):
        old = self.l.head
        plan, m = prepare(self.l, self.p("D@1"), ("g1",))
        adopt(self.l, self.p("Q@1", profile="Q"), ("g1",))
        new = self.l.head
        with self.assertRaisesRegex(Refusal, "stale_governance"):
            self.l.adopt(digest(plan), m, "steward", old)
        with self.assertRaisesRegex(Refusal, "stale_impact_plan"):
            self.l.adopt(digest(plan), m, "steward", new)
        plan2 = self.l.preview_impact("D@1", plan.scope, new)
        m2 = self.l.confirm_materiality(digest(plan2), "source-reviewer")
        self.l.register_artifact(Artifact("P:additional", "P", self.s, ("g1",)))
        with self.assertRaisesRegex(Refusal, "stale_impact_plan"):
            self.l.adopt(digest(plan2), m2, "steward", new)
        self.assertEqual(self.l.head, new)

    def test_T04_overlap_blocks_and_independent_rule_keys_coexist(self):
        self.base()
        head = self.l.head
        self.l.propose(self.p("overlap@1", "B"))
        scope = self.l.confirm_scope("overlap@1", ["g1"], ["unrelated"], [], "source-reviewer")
        with self.assertRaisesRegex(Refusal, "conflicting_policy"):
            self.l.preview_impact("overlap@1", scope, head)
        self.assertEqual(self.l.head, head)
        adopt(self.l, self.p("typography@1", "style", rule="typography"), ("g1",))
        self.assertEqual(set(self.l.resolve(self.l.head, "P", self.s, "g1")), {"D@1", "typography@1"})

    def test_T05_reconsideration_retention_leaves_active_snapshot(self):
        head = self.base()
        q = open_inquiry(self.l, "D@1")
        self.assertEqual(self.l.head, head)
        with self.assertRaisesRegex(Refusal, "unauthorized"):
            self.l.consider(q, "agent", "retained", "not human")
        with self.assertRaisesRegex(Refusal, "unauthorized"):
            self.l.consider(q, "steward", "retained", "no qualified reviewer")
        self.l.consider(q, "steward", "retained", "qualified fixture retention", "source-reviewer")
        self.assertEqual(self.l.head, head)
        self.assertEqual(self.l.resolve(head, "P", self.s, "g1"), ("D@1",))

    def test_T06_successor_with_accepted_inquiry_and_no_profile_spillover(self):
        head = self.base()
        plan, m = prepare(self.l, self.p("D@2", "B", supersedes="D@1"), ("g1",))
        with self.assertRaisesRegex(Refusal, "accepted_reconsideration_required"):
            self.l.adopt(digest(plan), m, "steward", head)
        q = open_inquiry(self.l, "D@1")
        self.l.adopt(digest(plan), m, "steward", head, q)
        self.assertEqual(self.l.resolve(self.l.head, "P", self.s, "g1"), ("D@2",))
        self.assertEqual(self.l.resolve(head, "P", self.s, "g1"), ("D@1",))
        self.assertEqual(self.l.resolve(self.l.head, "Q", self.s, "g1"), ())
        self.assertEqual(self.l.resolve(self.l.head, "P", self.s, "unrelated"), ())

    def test_T07_old_new_scope_union_and_duplicate_paths(self):
        self.base()
        # An artifact containing both occurrences is reached by two delta paths.
        self.l.register_artifact(Artifact("P:combined", "P", self.s, self.ids))
        plan, _ = prepare(self.l, self.p("D@2", "B", supersedes="D@1"), ("unrelated",))
        self.assertEqual({d[0] for d in plan.delta}, {"g1", "unrelated"})
        self.assertEqual(dict(plan.affected), {"P:combined": FULL, "P:g1": FULL, "P:unrelated": FULL})

    def test_T08_equivalent_carry_forward_and_changed_content_refusal(self):
        head = self.base()
        old = self.l.qualify("P:g1", "fixture-A", "rendering-reviewer", head)
        q = open_inquiry(self.l, "D@1")
        plan = adopt(self.l, self.p("D@2", "A", supersedes="D@1"), ("g1",), q)
        self.assertEqual(dict(plan.affected)["P:g1"], MECHANICAL)
        with self.assertRaisesRegex(Refusal, "changed_content"):
            self.l.qualify("P:g1", "different", "rendering-reviewer", self.l.head, MECHANICAL, old)
        carried = self.l.qualify("P:g1", "fixture-A", "rendering-reviewer", self.l.head, MECHANICAL, old)
        self.assertNotEqual(carried, old)
        q2 = open_inquiry(self.l, "D@2", "q2")
        plan2, m = prepare(self.l, self.p("D@3", "B", supersedes="D@2"), ("g1",))
        self.assertEqual(dict(plan2.affected)["P:g1"], TARGETED)
        with self.assertRaisesRegex(Refusal, "downgrade"):
            self.l.confirm_materiality(digest(plan2), "source-reviewer", {"P:g1": MECHANICAL})
        self.l.adopt(digest(plan2), m, "steward", self.l.head, q2)
        with self.assertRaisesRegex(Refusal, "downgrade"):
            self.l.qualify("P:g1", "fixture-A", "rendering-reviewer", self.l.head, MECHANICAL, carried)
        current = self.l.qualify("P:g1", "fixture-B", "rendering-reviewer", self.l.head, TARGETED, carried)
        self.assertNotEqual(current, carried)

    def test_T08_material_flag_can_only_escalate(self):
        self.base()
        plan, _ = prepare(self.l, self.p("D@2", "A", supersedes="D@1", material=True), ("g1",))
        self.assertEqual(dict(plan.affected)["P:g1"], FULL)

    def test_T09_missing_approval_implicit_omission_wrong_actor(self):
        h = self.base()
        with self.assertRaisesRegex(Refusal, "unauthorized"):
            self.l.qualify("P:g1", "fixture", "agent", h)
        first = self.l.qualify("P:g1", "fixture-A", "rendering-reviewer", h)
        with self.assertRaisesRegex(Refusal, "implicit_omission"):
            self.l.compile_candidate(h, "P", self.s, ["P:g1"], [first], "release-custodian")
        with self.assertRaisesRegex(Refusal, "missing_or_extra"):
            self.l.compile_candidate(h, "P", self.s, ["P:g1", "P:unrelated"], [first], "release-custodian")
        with self.assertRaisesRegex(Refusal, "unauthorized"):
            self.l.compile_candidate(h, "P", self.s, ["P:g1"], [first], "agent", "partial fixture")
        partial = self.l.authorize_partial(h, "P", self.s, ["P:g1"], "steward", "explicitly partial fixture")
        self.assertTrue(self.l.compile_candidate(h, "P", self.s, ["P:g1"], [first], "release-custodian", partial_scope=partial))

    def test_T09_incomplete_source_coverage_and_unindexed_impact_block(self):
        from prototype.decision_lifecycle import Ledger, fixture_grants
        l = Ledger({self.s: self.ids}, fixture_grants(self.s),
                   [Artifact("P:g1", "P", self.s, ("g1",))])
        h = l.head
        r = l.qualify("P:g1", "fixture", "rendering-reviewer", h)
        with self.assertRaisesRegex(Refusal, "incomplete_declared_source_coverage"):
            l.compile_candidate(h, "P", self.s, ["P:g1"], [r], "release-custodian")
        l.propose(self.p("missing-edge"))
        scope = l.confirm_scope("missing-edge", ["unrelated"], ["g1"], [], "source-reviewer")
        with self.assertRaisesRegex(Refusal, "incomplete_artifact_index"):
            l.preview_impact("missing-edge", scope, h)

    def test_T10_genesis_archived_release_and_stale_approval_gate(self):
        h1 = self.base()
        old = self.l.qualify("P:g1", "fixture-A", "rendering-reviewer", h1)
        unchanged = self.l.qualify("P:unrelated", "fixture-unrelated", "rendering-reviewer", h1)
        declared = ["P:g1", "P:unrelated"]
        manifest = self.l.compile_candidate(h1, "P", self.s, declared, [old, unchanged], "release-custodian")
        frozen = self.l.replay(manifest)
        self.assertIn(b"synthetic_rehearsal_only", frozen)
        q = open_inquiry(self.l, "D@1")
        adopt(self.l, self.p("D@2", "B", supersedes="D@1", material=True), ("g1",), q)
        h2 = self.l.head
        with self.assertRaisesRegex(Refusal, "stale_governance"):
            self.l.compile_candidate(h1, "P", self.s, declared, [old, unchanged], "release-custodian")
        with self.assertRaisesRegex(Refusal, "stale_rendering_binding"):
            self.l.compile_candidate(h2, "P", self.s, declared, [old, unchanged], "release-custodian")
        replacement = self.l.qualify("P:g1", "fixture-B", "rendering-reviewer", h2, prior=old)
        current = self.l.compile_candidate(h2, "P", self.s, declared, [replacement, unchanged], "release-custodian")
        self.assertNotEqual(current, manifest)
        self.assertEqual(self.l.replay(manifest), frozen)
        self.assertNotEqual(self.l.replay(current), frozen)

    def test_T12_duplicate_and_declined_questions_do_not_change_policy(self):
        current = self.base()
        q = self.l.request("q1", "D@1", "hypothetical question", "agent")
        with self.assertRaisesRegex(Refusal, "duplicate"):
            self.l.request("q2", "D@1", "hypothetical question", "agent")
        self.l.consider(q, "steward", "declined", "fixture insufficient")
        self.assertEqual(self.l.head, current)
        self.assertEqual(self.l.resolve(current, "P", self.s, "g1"), ("D@1",))


class DivineNameTests(unittest.TestCase):
    def test_T11_synthetic_cascade_counts_and_end_to_end_release(self):
        l, source, ids = divine_name_fixture()
        adopt(l, Proposal("P:name@1", "P", source, "name", "NAME-A", "synthetic scope"), ids[:990])
        adopt(l, Proposal("Q:name@1", "Q", source, "name", "Q-NAME", "synthetic other profile"), ids)
        h1 = l.head
        p_ids = [a for a in l.artifacts if a.startswith("P:")]
        q_ids = [a for a in l.artifacts if a.startswith("Q:")]
        p_reviews = {a: l.qualify(a, "fixture-NAME-A:" + a, "rendering-reviewer", h1) for a in p_ids}
        q_reviews = {a: l.qualify(a, "fixture-Q:" + a, "rendering-reviewer", h1) for a in q_ids}
        m1 = l.compile_candidate(h1, "P", source, p_ids, p_reviews.values(), "release-custodian")
        previous = l.replay(m1)
        q = open_inquiry(l, "P:name@1")
        plan, materiality = prepare(l, Proposal("P:name@2", "P", source, "name", "NAME-B", "hypothetical bounded change", "P:name@1"), ids[:990])
        affected = dict(plan.affected)
        self.assertEqual(len(plan.delta), 990)
        self.assertEqual(len(ids) - len(plan.delta), 10)
        self.assertEqual(len(affected), 248)
        self.assertEqual(set(p_ids) - set(affected), {"P:passage-248", "P:passage-249"})
        self.assertEqual(len(set(q_ids) - set(affected)), 250)
        self.assertEqual(set(affected.values()), {TARGETED})
        self.assertEqual(l.resolve(h1, "P", source, ids[989]), ("P:name@1",))
        self.assertEqual(l.resolve(h1, "P", source, ids[990]), ())
        l.adopt(digest(plan), materiality, "steward", h1, q)
        h2 = l.head
        self.assertEqual(l.resolve(h2, "Q", source, ids[0]), ("Q:name@1",))
        with self.assertRaisesRegex(Refusal, "stale_rendering_binding"):
            l.compile_candidate(h2, "P", source, p_ids, p_reviews.values(), "release-custodian")
        with self.assertRaisesRegex(Refusal, "review_tier_downgrade"):
            l.qualify(p_ids[0], "fixture-unchanged", "rendering-reviewer", h2, MECHANICAL, p_reviews[p_ids[0]])
        for a in affected:
            p_reviews[a] = l.qualify(a, "fixture-NAME-B:" + a, "rendering-reviewer", h2, TARGETED, p_reviews[a])
        missing = dict(p_reviews)
        missing.pop(p_ids[0])
        with self.assertRaisesRegex(Refusal, "missing_or_extra"):
            l.compile_candidate(h2, "P", source, p_ids, missing.values(), "release-custodian")
        m2 = l.compile_candidate(h2, "P", source, p_ids, p_reviews.values(), "release-custodian")
        l.compile_candidate(h2, "Q", source, q_ids, q_reviews.values(), "release-custodian")
        self.assertNotEqual(m1, m2)
        self.assertEqual(l.replay(m1), previous)

    def test_T11_variants_are_separate_counterfactuals(self):
        l, source, ids = divine_name_fixture()
        adopt(l, Proposal("name@1", "P", source, "name", "NAME-A", "synthetic"), ids[:990])
        head = l.head
        for suffix, value, material, expected in [
            ("equivalent", "NAME-A", False, MECHANICAL),
            ("bounded", "NAME-B", False, TARGETED),
            ("material", "NAME-B", True, FULL),
        ]:
            plan, _ = prepare(l, Proposal("variant-"+suffix, "P", source, "name", value, suffix, "name@1", material), ids[:990])
            self.assertEqual((len(plan.delta), len(plan.affected), set(dict(plan.affected).values())), (990, 248, {expected}))
            self.assertEqual(l.head, head)
        plan, _ = prepare(l, Proposal("expand", "P", source, "name", "NAME-A", "synthetic expanded", "name@1"), ids[:991])
        # The newly included 991st occurrence did not have an active dependency edge.
        self.assertIn(ids[990], {d[0] for d in plan.delta})
        self.assertEqual(dict(plan.affected)["P:passage-247"], FULL)
        # A newly included occurrence in a previously wholly excluded artifact.
        plan, _ = prepare(l, Proposal("expand-more", "P", source, "name", "NAME-A", "expanded", "name@1"), ids[:993])
        self.assertIn("P:passage-248", dict(plan.affected))


if __name__ == "__main__":
    unittest.main()
