"""RFD 0002 §8 and §8.1 (T45-T47): late block lifts, recorded authority, profile identity.

Fixtures only. The altered bundles that belong here are kept with the others in
test_release_records.py, so that Go reads the same ones.
"""
from dataclasses import replace
import json
import unittest
from unittest import mock

from prototype.decision_lifecycle import FULL, Grant, MECHANICAL, Refusal, digest, replay_frozen
from test_lineage_and_independence import (
    R1, R2, R3, R4, R5, R6, S, adopt, grant, proposal, review, scope, successor, world,
)
from test_release_closure import compile_release, historical, released
from test_release_records import RENDERS, STEWARD2, partial

GOVERNING = "independent_governing_judgment_required"
UNRECORDED = "judgment_authority_not_recorded"


def unchecked(l, *lift):
    """Lift a block as if the live gate had not looked at who took part."""
    with mock.patch.object(l, "_independent", lambda *a, **k: ()):
        l.resolve_block(*lift)


class LateLiftTests(unittest.TestCase):
    """T45: a block lifted after every counted position is judged by all the ledger knows."""

    def beside(self, value, part="scoped", distinct=False):
        """stew2 took part in D@9, beside D@1 on one rule. Everything counted is recorded; a finding on D@1 stands."""
        l = world(*RENDERS, *STEWARD2)
        adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
        adopt(l, proposal("D@9", value), ("unrelated",), scoper="stew2" if part == "scoped" else R1, assessor=R3)
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        if part == "reported":
            l.resolve_block(l.report_block("D@9", ["unrelated"], "stew2", "synthetic", l.head), "steward", R4,
                            "synthetic", l.head)
        if distinct:
            l.determine_distinct("D@1", "D@9", R6, "synthetic")
        return l, refs, l.report_block("D@1", ["g1"], R5, "synthetic", l.head)

    def refused_late(self, l, refs, *lift):
        with self.assertRaisesRegex(Refusal, "^independent_block_(disposition|review)_required$"):
            l.resolve_block(*lift)
        unchecked(l, *lift)
        with self.assertRaisesRegex(Refusal, "^" + GOVERNING + "$"):
            compile_release(l, refs=refs)
        self.assertFalse(l._manifests)

    def test_T45_a_sibling_restating_the_value_bars_the_steward(self):
        for value in ("A", "  A "):
            for part in ("scoped", "reported"):
                with self.subTest(value=value, part=part):
                    l, refs, finding = self.beside(value, part)
                    self.refused_late(l, refs, finding, "stew2", R4, "synthetic", l.head)

    def test_T45_a_sibling_nobody_distinguished_bars_the_steward(self):
        for part in ("scoped", "reported"):
            with self.subTest(part):
                l, refs, finding = self.beside("Z", part)
                self.refused_late(l, refs, finding, "stew2", R4, "synthetic", l.head)

    def test_T45_control_a_recorded_distinction_lets_the_steward_lift(self):
        for part in ("scoped", "reported"):
            with self.subTest(part):
                l, refs, finding = self.beside("Z", part, distinct=True)
                l.resolve_block(finding, "stew2", R4, "synthetic", l.head)
                m = compile_release(l, refs=refs)
                replay_frozen(l.export_release(m), m)

    def test_T45_a_distinction_made_after_the_lift_does_not_excuse_it(self):
        l, refs, finding = self.beside("Z")
        unchecked(l, finding, "stew2", R4, "synthetic", l.head)
        l.determine_distinct("D@1", "D@9", R6, "synthetic")
        with self.assertRaisesRegex(Refusal, "^" + GOVERNING + "$"):
            compile_release(l, refs=refs)

    def test_T45_the_finding_says_which_decision_it_concerned(self):
        """The bundle would let it concern E@1, in which stew2 took no part."""
        l = world(*RENDERS, *STEWARD2)
        adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
        adopt(l, proposal("E@1", rule="other"), scoper=R1, assessor=R3)
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        l.resolve_block(l.report_block("D@1", ["g1"], "stew2", "synthetic", l.head), "steward", R4, "synthetic", l.head)
        finding = l.report_block("D@1", ["g1"], R5, "synthetic", l.head)
        self.refused_late(l, refs, finding, "stew2", R4, "synthetic", l.head)

    def test_T45_the_block_reviewer_is_judged_the_same_way(self):
        l = world(*RENDERS, grant("auth1", "contributor"), grant("auth1", "source_reviewer"))
        adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        l.propose(proposal("D@9", "Z", author="auth1"))
        finding = l.report_block("D@1", ["g1"], R5, "synthetic", l.head)
        self.refused_late(l, refs, finding, "steward", "auth1", "synthetic", l.head)

    def test_T45_control_taking_part_after_the_lift_changes_nothing(self):
        l = world(*RENDERS, *STEWARD2)
        adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        l.resolve_block(l.report_block("D@1", ["g1"], R5, "synthetic", l.head), "stew2", R4, "synthetic", l.head)
        l.propose(proposal("D@9", "Z"))
        scope(l, "D@9", reviewer="stew2")
        m = compile_release(l, refs=refs)
        replay_frozen(l.export_release(m), m)

    def test_T45_limit_a_log_put_in_another_order_is_the_genuine_release_of_that_order(self):
        """stew2 scoped a sibling and then lifted. Swapped, that is exactly what a ledger exports for
        lifting first, so replay cannot refuse one and accept the other (decision 0003, issue #25)."""
        def history(scoped_first):
            l = world(*RENDERS, *STEWARD2)
            adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
            refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
            l.propose(proposal("D@9", "Z"))
            finding = l.report_block("D@1", ["g1"], R5, "synthetic", l.head)
            if scoped_first:
                scope(l, "D@9", reviewer="stew2")
            unchecked(l, finding, "stew2", R4, "synthetic", l.head)
            if not scoped_first:
                scope(l, "D@9", reviewer="stew2")
            l.resolve_block(l.report_block("D@1", ["g1"], R2, "synthetic", l.head), "steward", R4, "synthetic", l.head)
            return l, refs
        l, refs = history(scoped_first=True)
        with self.assertRaisesRegex(Refusal, "^" + GOVERNING + "$"):
            compile_release(l, refs=refs)
        at = l._participation.index(("D@9", "stew2", "scoped", ""))
        l._participation[at:at + 3] = [*l._participation[at + 1:at + 3], l._participation[at]]
        lift = next(h for h, s in l._snapshots.items() if s.disposition[2:3] == ("stew2",))
        l._block_cuts[lift] = at
        swapped = l.export_release(compile_release(l, refs=refs))
        genuine, refs = history(scoped_first=False)
        self.assertEqual(swapped, genuine.export_release(compile_release(genuine, refs=refs)))

    def test_T45_control_a_lineage_completed_after_the_lift_does_not_join_it(self):
        """When stew2 lifted, D@8 was distinct from D@1. D@7, written later, makes it a revision of D@1."""
        l = world(*RENDERS, *STEWARD2)
        adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        l.propose(proposal("D@8", "Z", "D@7"))
        scope(l, "D@8", reviewer="stew2")
        l.determine_distinct("D@1", "D@8", R6, "synthetic")
        l.resolve_block(l.report_block("D@1", ["g1"], R5, "synthetic", l.head), "stew2", R4, "synthetic", l.head)
        l.propose(proposal("D@7", "Y", "D@1"))
        m = compile_release(l, refs=refs)
        replay_frozen(l.export_release(m), m)


class AuthorityTests(unittest.TestCase):
    """T46: each judgment carries the grant it was made under, as it was then."""

    def test_T46_a_release_keeps_the_grants_its_judgments_were_made_under(self):
        l = world()
        adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
        l.resolve_block(l.report_block("D@1", ["g1"], R2, "synthetic", l.head), "steward", R4, "synthetic", l.head)
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        l.grants = tuple(g for g in l.grants if g.role == "release")  # every other appointment has ended
        m = compile_release(l, refs=refs)
        frozen = l.export_release(m)
        replay_frozen(frozen, m)
        e = json.loads(frozen)["independence"]
        grants = e["authority"]["grants"]
        self.assertEqual(
            {(g["actor"], g["role"]) for g in grants.values()},
            {("agent", "contributor"), (R1, "source_reviewer"), (R2, "source_reviewer"), (R3, "source_reviewer"),
             (R4, "source_reviewer"), ("steward", "steward"), ("rendering-reviewer", "rendering_reviewer")})
        for g in grants.values():
            self.assertEqual((g["profiles"], g["sources"]), (["P", "Q"], [S]))
        self.assertEqual([grants[g]["actor"] for g in e["authority"]["log"]], [x[1] for x in e["log"]])
        now = json.loads(frozen)["profiles"]["P"]["grants"]
        self.assertEqual([g["role"] for g in now], ["release"])

    def test_T46_a_narrower_grant_held_later_does_not_replace_the_one_used(self):
        l = world()
        adopt(l, proposal("D@1"), scoper=R1, assessor=R3)
        l.grants = tuple(replace(g, profiles=("P",)) if g.actor == R1 else g for g in l.grants)
        adopt(l, proposal("E@1", rule="other"), scoper=R1, assessor=R3)
        m = compile_release(l)
        frozen = l.export_release(m)
        replay_frozen(frozen, m)
        authority = json.loads(frozen)["independence"]
        used = [authority["authority"]["grants"][g]["profiles"]
                for x, g in zip(authority["log"], authority["authority"]["log"]) if x[1:3] == [R1, "scoped"]]
        self.assertEqual(used, [["P", "Q"], ["P"]])

    def test_T46_repeating_a_judgment_keeps_the_grant_it_was_first_made_under(self):
        l = world()
        l.propose(proposal("D@1"))
        sid = scope(l, "D@1")
        first = l._act_grants[sid]
        l.grants = tuple(replace(g, profiles=("P",)) if g.actor == R1 else g for g in l.grants)
        self.assertEqual(scope(l, "D@1"), sid)
        self.assertEqual(l._act_grants[sid], first)
        self.assertEqual(first[0].profiles, ("P", "Q"))

    def test_T46_a_grant_given_afterwards_does_not_cover_an_earlier_judgment(self):
        for part in ("scope", "materiality", "review", "steward"):
            with self.subTest(part):
                l = world()
                with mock.patch.object(l, "_grant", lambda *a, **k: None):
                    adopt(l, proposal("D@1"), scoper="late" if part == "scope" else R1,
                          assessor="late" if part == "materiality" else R3,
                          steward="late" if part == "steward" else "steward")
                    first = l.qualify("P:g1", "x", "late" if part == "review" else "rendering-reviewer", l.head)
                l.grants += tuple(grant("late", role) for role in ("source_reviewer", "rendering_reviewer", "steward"))
                with self.assertRaisesRegex(Refusal, "^" + UNRECORDED + "$"):
                    compile_release(l, refs={"P:g1": first, "P:unrelated": review(l, "P:unrelated")})
                self.assertFalse(l._manifests)

    def test_T46_a_partial_authorization_keeps_its_stewards_grant(self):
        l = world()
        adopt(l, proposal("D@1"))
        b = json.loads(partial(l))
        authority = b["independence"]["authority"]
        used, = authority["acts"][b["manifest"]["partial_scope"]]
        self.assertEqual((authority["grants"][used]["actor"], authority["grants"][used]["role"]), ("steward", "steward"))

    def test_T46_replay_says_what_each_format_shows_about_authority(self):
        _, m, frozen = released()
        self.assertEqual(json.loads(replay_frozen(frozen, m))["assurance"]["approval"]["eligibility"],
                         "recorded_grants_checked_not_authenticated")
        for fmt in ("1", "2a", "2"):
            for r in historical(fmt):
                out = json.loads(replay_frozen(r["bundle"].encode(), r["manifest_id"]))
                self.assertEqual(out["assurance"]["approval"]["eligibility"], "not_reevaluated_by_replay")
                self.assertEqual(set(out["artifacts"][0]), {"artifact", "fixture_content", "review"})


class ProfileIdentityTests(unittest.TestCase):
    """T47: a profile's name, its revision, what a rendering depends on, and the rendering are four things."""

    def rows(self, l, refs):
        m = compile_release(l, refs=refs)
        return {r["artifact"]: r for r in json.loads(replay_frozen(l.export_release(m), m))["artifacts"]}

    def differing(self, before, after):
        self.assertEqual(set(before), {"artifact", "fixture_content", "review", "profile", "profile_revision",
                                       "dependencies", "rendering_revision"})
        return {k for k in before if before[k] != after[k]}

    def test_T47_a_profile_change_asks_again_only_about_what_depends_on_it(self):
        l = world()
        adopt(l, proposal("D@1"))
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        first = self.rows(l, refs)
        adopt(l, proposal("E@1", rule="other"), ("unrelated",))
        with self.assertRaisesRegex(Refusal, "^stale_rendering_binding$"):
            compile_release(l, refs=refs)
        refs["P:unrelated"] = review(l, "P:unrelated")
        second = self.rows(l, refs)
        self.assertEqual(self.differing(first["P:g1"], second["P:g1"]), {"profile_revision"})
        self.assertEqual(self.differing(first["P:unrelated"], second["P:unrelated"]),
                         {"profile_revision", "dependencies", "review"})

    def test_T47_an_appointment_changes_the_revision_and_no_dependency(self):
        l = world()
        adopt(l, proposal("D@1"))
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        first = self.rows(l, refs)
        l.grants += (Grant("new", "contributor", ("P",), (S,), True),)
        second = self.rows(l, refs)
        for a in refs:
            self.assertEqual(self.differing(first[a], second[a]), {"profile_revision"})

    def test_T47_carrying_a_rendering_forward_does_not_revise_it(self):
        l = world()
        adopt(l, proposal("D@1"))
        refs = {a: review(l, a, content="x") for a in ("P:g1", "P:unrelated")}
        first = self.rows(l, refs)
        successor(l, "D@2", "A", "D@1")
        refs["P:g1"] = review(l, "P:g1", content="x", tier=MECHANICAL)
        second = self.rows(l, refs)
        self.assertEqual(self.differing(first["P:g1"], second["P:g1"]), {"profile_revision", "dependencies", "review"})
        refs["P:g1"] = review(l, "P:g1", content="y", tier=FULL)
        third = self.rows(l, refs)
        self.assertEqual(self.differing(second["P:g1"], third["P:g1"]),
                         {"fixture_content", "rendering_revision", "review"})

    def test_T47_the_same_content_in_two_profiles_is_two_renderings(self):
        l = world()
        rows = {}
        for profile in ("P", "Q"):
            refs = {a: review(l, a, content="x") for a in (f"{profile}:g1", f"{profile}:unrelated")}
            m = compile_release(l, profile, refs)
            rows[profile] = json.loads(replay_frozen(l.export_release(m), m))["artifacts"][0]
        self.assertEqual([rows[p]["profile"] for p in "PQ"], ["P", "Q"])
        self.assertNotEqual(rows["P"]["rendering_revision"], rows["Q"]["rendering_revision"])


if __name__ == "__main__":
    unittest.main()
