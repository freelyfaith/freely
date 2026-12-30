"""RFD 0002 §8.1 (T42): one named test per finding of the second release review.

Fixtures only. A forger recommits every digest, and an injected record bypasses
the live gate, so that only the release check under test can refuse.
"""
import json
import unittest
from dataclasses import replace

from prototype.decision_lifecycle import (
    FULL, MECHANICAL, Refusal, TARGETED, digest, encoded, replay_frozen,
)
from prototype.go_release_conformance import rechain
from test_lineage_and_independence import (
    IDS, R1, R2, R3, S, adopt, grant, planned, proposal, review, scope, successor, world,
)
from test_release_closure import Base, compile_release, historical, readdressed, released

EVIDENCE = "invalid_historical_independence"
REVIEW = "non_independent_historical_review"
DECISION = "non_independent_historical_decision"


def rereview(artifact="P:g1", cut=None, prior_of=None, **changes):
    """Rewrite one counted review, or the predecessor it relies on, everywhere."""
    def mutate(b):
        m, e = b["manifest"], b["independence"]
        index = m["declared"].index(artifact)
        old = m["reviews"][index]
        if prior_of:
            counted, old = old, e["reviews"][old]["prior"]
        record = dict(e["reviews"][old], **changes)
        new = digest(record)
        e["reviews"][new] = record
        e["cuts"][new] = e["cuts"].pop(old) if cut is None else cut
        if old != new:
            del e["reviews"][old]
        if prior_of:
            relying = dict(e["reviews"][counted], prior=new)
            head = digest(relying)
            e["reviews"][head], e["cuts"][head] = relying, e["cuts"].pop(counted)
            del e["reviews"][counted]
            m["reviews"][index] = head
            del b["reviews"][counted]
            b["reviews"][head] = relying
        else:
            m["reviews"][index] = new
            del b["reviews"][old]
            b["reviews"][new] = record
    return mutate


def drop_entries(*entries):
    """Remove participation and keep every recorded position pointing at the same act."""
    def mutate(b):
        e = b["independence"]
        keep = [i for i, x in enumerate(e["log"]) if x[:3] not in [list(y) for y in entries]]
        assert len(keep) < len(e["log"]), entries

        def moved(position):
            return sum(i < position for i in keep)

        e["log"] = [e["log"][i] for i in keep]
        e["cuts"] = {k: moved(v) for k, v in e["cuts"].items()}
        for record in e["adoptions"].values():
            record["cut"] = moved(record["cut"])
            record["adjudications"] = {k: [who, moved(c)] for k, (who, c) in record["adjudications"].items()}
    return mutate


def renamed_actor(ref, actor, kind):
    def mutate(b):
        found = [x for x in b["independence"]["log"] if x[:3] == [ref, actor, kind]]
        assert found, (ref, actor, kind)
        for entry in found:
            entry[1] = "nobody"
    return mutate


class ReleaseIndependenceTests(Base):
    def forged(self, code, frozen, *mutations):
        bad = json.loads(frozen)
        for mutate in mutations:
            mutate(bad)
        self.refused(code, *readdressed(bad))

    def readdressed_records(self, code, frozen, mutate):
        """As `forged`, also re-addressing every record the mutation changed."""
        bad = json.loads(frozen)
        mutate(bad)
        bad, _ = rechain(bad, json.loads(frozen))
        self.refused(code, *readdressed(bad))

    def refused_compile(self, l, code, refs):
        before = len(l._manifests)
        with self.assertRaisesRegex(Refusal, "^" + code + "$"):
            compile_release(l, refs=refs)
        self.assertEqual(len(l._manifests), before)

    def inject(self, l, ref, artifact="P:g1", **changes):
        record = replace(l._reviews[ref], **changes)
        new = digest(record)
        l._reviews[new], l._review_heads[artifact] = record, new
        return new

    # --- C1: a review is tied to what governed when it was made ----------------

    def test_T42_C1_an_approval_moved_to_an_ungoverned_snapshot_is_refused(self):
        l = world()
        root = l.head
        adopt(l, proposal("D@1"))
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        frozen = l.export_release(compile_release(l, refs=refs))
        self.forged(REVIEW, frozen, rereview(reviewer=R1))
        self.forged(REVIEW, frozen, rereview(reviewer=R1, snapshot=root))
        # An eligible reviewer's approval cannot move either: its binding does not.
        self.forged(EVIDENCE, frozen, rereview(snapshot=root))
        refs["P:g1"] = self.inject(l, refs["P:g1"], reviewer=R1, snapshot=root)
        self.refused_compile(l, "independent_rendering_review_required", refs)

    def equal_binding(self):
        """R2 scoped what once governed g1; nothing governs it at the root or now."""
        l = world(grant(R2, "rendering_reviewer"))
        root = l.head
        adopt(l, proposal("D@1"), scoper=R2)
        successor(l, "D@2", "B", "D@1", included=("unrelated",), scoper=R3, assessor=R3)
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        return l, root, refs

    def test_T42_C1_an_equal_binding_does_not_hide_a_superseded_decision(self):
        l, root, refs = self.equal_binding()
        self.assertEqual(l._binding(l._snapshots[root], l.artifacts["P:g1"]),
                         l._reviews[refs["P:g1"]].binding)
        frozen = l.export_release(compile_release(l, refs=refs))
        self.forged(REVIEW, frozen, rereview(reviewer=R2, snapshot=root))
        refs["P:g1"] = self.inject(l, refs["P:g1"], reviewer=R2, snapshot=root)
        self.refused_compile(l, "independent_rendering_review_required", refs)

    def test_T42_C1_a_review_position_must_follow_what_its_snapshot_adopted(self):
        l, _, refs = self.equal_binding()
        frozen = l.export_release(compile_release(l, refs=refs))
        first = json.loads(frozen)["independence"]["log"].index(["D@1", R2, "scoped", ""])
        self.forged(EVIDENCE, frozen, rereview(reviewer=R2, cut=first))

    def test_T42_C1_a_predecessor_review_is_tied_the_same_way(self):
        l = world(grant(R2, "rendering_reviewer"))
        root = l.head
        adopt(l, proposal("D@1"), scoper=R2)
        old = review(l, "P:g1")
        other = review(l, "P:unrelated")
        successor(l, "D@2", "A", "D@1", scoper=R3, assessor=R3)
        carried = review(l, "P:g1", tier=MECHANICAL)
        refs = {"P:g1": carried, "P:unrelated": other}
        frozen = l.export_release(compile_release(l, refs=refs))
        self.forged(REVIEW, frozen, rereview(prior_of=True, reviewer=R2, snapshot=root))
        forged_old = self.inject(l, old, reviewer=R2, snapshot=root)
        refs["P:g1"] = self.inject(l, carried, prior=forged_old)
        self.refused_compile(l, "independent_rendering_review_required", refs)

    # --- I1: superseded decisions' participation is proven by the bundle -------

    def superseded(self):
        l = world(grant("auth1", "contributor"), grant("stew2", "steward"))
        adopt(l, proposal("D@1", author="auth1"), scoper=R2, assessor=R3, steward="stew2")
        successor(l, "D@2", "B", "D@1")
        return l, l.export_release(compile_release(l))

    def test_T42_I1_every_adoption_needs_its_participation_in_the_log(self):
        _, frozen = self.superseded()
        for actor, kind in (("auth1", "authored"), (R2, "scoped"), (R3, "assessed"), ("stew2", "adopted")):
            with self.subTest(dropped=kind):
                self.forged(EVIDENCE, frozen, drop_entries(("D@1", actor, kind)))
            with self.subTest(renamed=kind):
                self.forged(EVIDENCE, frozen, renamed_actor("D@1", actor, kind))

    def test_T42_I1_every_logged_adjudication_is_independent_where_it_stands(self):
        l = world()
        l.propose(proposal("D@1"))
        a, b = scope(l, "D@1", ("g1",), R1), scope(l, "D@1", IDS, R2)
        l.adjudicate_scope("D@1", a, [a, b], R3, "synthetic")
        plan = digest(l.preview_impact("D@1", a, l.head))
        l.adopt(plan, l.confirm_materiality(plan, "source-reviewer-4"), "steward", l.head)
        frozen = l.export_release(compile_release(l))

        def competing(b):
            for entry in b["independence"]["log"]:
                if entry[1:3] == [R3, "adjudicated"]:
                    entry[1] = R2
            for record in b["independence"]["adoptions"].values():
                record["adjudications"] = {}
        self.forged(DECISION, frozen, competing)

    # --- I2: evidence records answer to their own digest or key ----------------

    def test_T42_I2_evidence_records_answer_to_their_digest_and_key(self):
        l = world()
        adopt(l, proposal("D@1"))
        adopt(l, proposal("Q@1", profile="Q"))
        adopt(l, proposal("Q@2", "B", "Q@1", profile="Q"), inquiry=self.accepted(l, "Q@1"))
        l.propose(proposal("Z", rule="zz"))
        adopt(l, proposal("Q@z", profile="Q", rule="yy"))
        frozen = l.export_release(compile_release(l))
        scopes = json.loads(frozen)["independence"]["scopes"]
        old = next(sid for sid, s in scopes.items() if s["proposal"] == "Q@1")
        for name, mutate in (
                ("scope content", lambda e: e["scopes"][old].update(excluded=["forged"])),
                ("proposal key", lambda e: e["proposals"]["Z"].update(ref="other")),
                ("superseded proposal content", lambda e: e["proposals"]["Q@1"].update(value="forged")),
                ("unknown kind", lambda e: e["log"].append(["D@1", "nobody", "bogus", ""])),
                ("unknown proposal", lambda e: e["log"].append(["ghost", "nobody", "scoped", ""])),
                ("unknown other", lambda e: e["log"].append(["D@1", "nobody", "distinguished", "ghost"])),
                ("unexpected other", lambda e: e["log"].append(["D@1", "nobody", "scoped", "Z"])),
                ("second author", lambda e: e["log"].append(["D@1", "nobody", "authored", ""]))):
            with self.subTest(name):
                self.forged(EVIDENCE, frozen, lambda b: mutate(b["independence"]))

    def accepted(self, l, target):
        l.request("reopen", target, "synthetic", "agent")
        l.consider("reopen", "steward", "accepted", "synthetic")
        return "reopen"

    def test_T42_I2_a_snapshot_history_that_loops_is_refused_not_followed(self):
        _, _, frozen = released()

        def looped(b):
            head = b["manifest"]["snapshot"]
            b["independence"]["ancestry"][head]["predecessor"] = head
        self.forged(EVIDENCE, frozen, looped)

    # --- I3: a distinctness determination is re-checked where it stands --------

    def test_T42_I3_an_exclusion_is_not_lifted_by_a_non_independent_distinction(self):
        l = world(grant(R3, "rendering_reviewer"))
        l.propose(proposal("D@0", "Z"))
        scope(l, "D@0", reviewer=R3)
        adopt(l, proposal("D@1"))
        with self.assertRaisesRegex(Refusal, "^independent_distinctness_required$"):
            l.determine_distinct("D@1", "D@0", "source-reviewer", "synthetic")
        # The scope reviewer's determination, written past the live gate.
        l._participate("D@1", R1, "distinguished", "D@0")
        l._participate("D@0", R1, "distinguished", "D@1")
        refs = {"P:g1": l.qualify("P:g1", "x", R3, l.head), "P:unrelated": review(l, "P:unrelated")}
        self.refused_compile(l, "independent_governing_judgment_required", refs)

    def test_T42_I3_replay_rechecks_each_distinction(self):
        l = world()
        l.propose(proposal("D@0", "Z"))
        adopt(l, proposal("D@1"))
        l.determine_distinct("D@1", "D@0", R2, "synthetic")
        frozen = l.export_release(compile_release(l))

        def by_author(b):
            for entry in b["independence"]["log"]:
                if entry[2] == "distinguished":
                    entry[1] = "agent"
        self.forged(DECISION, frozen, by_author)

        def same_value(b):
            b["independence"]["proposals"]["D@0"]["value"] = "A"
        self.forged(EVIDENCE, frozen, same_value)

    # --- I4: format 2a's governed map ------------------------------------------

    def test_T42_I4_format_2a_must_list_every_decision_governing_the_artifact(self):
        frozen = historical("2a")[0]["bundle"].encode()

        def by_scoper(b):
            for table in (b["reviews"], b["independence"]["reviews"]):
                for record in table.values():
                    record["reviewer"] = "source-reviewer"

        def emptied(b):
            b["independence"]["governed"] = {k: [] for k in b["independence"]["governed"]}
        self.readdressed_records(REVIEW, frozen, by_scoper)
        self.readdressed_records(EVIDENCE, frozen, lambda b: (by_scoper(b), emptied(b)))

    # --- I5: one validation order ----------------------------------------------

    def test_T42_I5_syntax_is_refused_before_numbers_and_numbers_before_encoding(self):
        _, m, _ = released()
        invalid = "invalid_or_missing_frozen_dependency"
        for raw, code in ((b'{"a":1.5,', invalid), (b"[1.5,NaN]", invalid), (b"[1.5] x", invalid),
                          (b"[-0,1.5]", "unsupported_fixture_encoding"),
                          (b"[-0]", "non_canonical_release_encoding"),
                          (b'{"a":1.5,"a":1}', "unsupported_fixture_encoding")):
            with self.subTest(raw=raw):
                self.refused(code, raw, m)

    # --- M1: the tier a review claims against the tiers the bundle records -----

    def test_T42_M1_a_review_tier_cannot_undercut_an_adopted_materiality(self):
        l = world()
        adopt(l, proposal("D@1"))
        old = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        l.request("reopen", "D@1", "synthetic", "agent")
        l.consider("reopen", "steward", "accepted", "synthetic")
        _, plan = planned(l, proposal("D@2", "B", "D@1"))
        l.adopt(plan, l.confirm_materiality(plan, R1, {"P:g1": FULL}), "steward", l.head, "reopen")
        refs = dict(old, **{"P:g1": review(l, "P:g1", content="y")})
        frozen = l.export_release(compile_release(l, refs=refs))
        p = old["P:g1"]

        def lowered(b):
            b["independence"]["reviews"][p] = json.loads(encoded(l._reviews[p]))
            b["independence"]["cuts"][p] = l._review_cuts[p]
            rereview(tier=TARGETED, prior=p, transitions=[])(b)
        self.forged("invalid_historical_review", frozen, lowered)
        refs["P:g1"] = self.inject(l, refs["P:g1"], tier=TARGETED, prior=p)
        self.refused_compile(l, "invalid_release_review", refs)

    def test_T42_M1_control_each_genuine_lower_tier_still_releases(self):
        for value, tier in (("A", MECHANICAL), ("B", TARGETED), ("B", FULL)):
            with self.subTest(tier=tier):
                l = world()
                adopt(l, proposal("D@1"))
                refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
                successor(l, "D@2", value, "D@1")
                adopt(l, proposal("Q@1", profile="Q"))
                refs["P:g1"] = review(l, "P:g1", tier=tier)
                m = compile_release(l, refs=refs)
                replay_frozen(l.export_release(m), m)

    # --- M3: what a partial release leaves unverified ---------------------------

    def test_T42_M3_a_partial_release_says_its_omissions_are_only_recorded(self):
        l = world()
        approvals = [review(l, "P:g1")]
        part = l.authorize_partial(l.head, "P", S, ["P:g1"], "steward", "synthetic selection")
        m = l.compile_candidate(l.head, "P", S, ["P:g1"], approvals, "release-custodian", partial_scope=part)
        out = json.loads(replay_frozen(l.export_release(m), m))
        self.assertEqual(out["assurance"]["content_integrity"]["recorded_not_verified"],
                         ["partial.index", "partial.omitted"])
        _, full, frozen = released()
        out = json.loads(replay_frozen(frozen, full))
        self.assertNotIn("recorded_not_verified", out["assurance"]["content_integrity"])

    # --- M4: checks that nothing else covers ------------------------------------

    def test_T42_M4_source_universes_are_sorted(self):
        frozen = historical("1")[0]["bundle"].encode()

        def reversed_universe(b):
            universe = next(iter(b["source_universes"].values()))
            universe.reverse()
            b["snapshot"]["source_digest"] = digest(b["source_universes"])
            b["manifest"]["snapshot"] = digest(b["snapshot"])
        self.forged("invalid_historical_source", frozen, reversed_universe)

    def test_T42_M4_an_active_scope_leaves_nothing_unresolved(self):
        frozen = next(r for r in historical("1") if json.loads(r["bundle"])["scopes"])["bundle"].encode()
        self.readdressed_records("invalid_historical_policy", frozen,
                                 lambda b: next(iter(b["scopes"].values()))["unresolved"].append("zz"))

    def test_T42_M4_format_2a_governed_holds_nothing_extra(self):
        frozen = historical("2a")[0]["bundle"].encode()
        self.forged("unreferenced_frozen_dependency", frozen,
                    lambda b: b["independence"]["governed"].update(unused=[]))

    def test_T42_M4_a_mechanical_review_keeps_the_content(self):
        l = world()
        adopt(l, proposal("D@1"))
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        successor(l, "D@2", "A", "D@1")
        refs["P:g1"] = review(l, "P:g1", tier=MECHANICAL)
        frozen = l.export_release(compile_release(l, refs=refs))
        self.forged("invalid_historical_review", frozen, rereview(content="changed"))
        refs["P:g1"] = self.inject(l, refs["P:g1"], content="changed")
        self.refused_compile(l, "invalid_release_review", refs)

    def test_T42_M4_grant_sources_are_sorted(self):
        _, _, frozen = released()

        def doubled(b):
            sources = b["profiles"]["P"]["grants"][0]["sources"]
            sources.append(sources[-1])
        self.forged("invalid_historical_profile", frozen, doubled)

    def test_T42_M4_omitted_artifacts_are_sorted(self):
        l = world()
        approvals = [review(l, "P:g1")]
        part = l.authorize_partial(l.head, "P", S, ["P:g1"], "steward", "synthetic selection")
        m = l.compile_candidate(l.head, "P", S, ["P:g1"], approvals, "release-custodian", partial_scope=part)

        def doubled(b):
            b["partial"]["omitted"] *= 2
            b["manifest"]["partial_scope"] = digest(b["partial"])
        self.forged("invalid_historical_partial", l.export_release(m), doubled)

    def test_T42_M4_an_adoption_answers_to_the_scope_that_governs(self):
        l = world()
        adopt(l, proposal("D@1"))
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        adopt(l, proposal("Q@1", profile="Q"))
        frozen = l.export_release(compile_release(l, refs=refs))

        def swapped(b):
            e, head = b["independence"], b["manifest"]["snapshot"]
            sid = dict(b["snapshot"]["active"])["D@1"]
            other = dict(e["scopes"][sid], reviewer="nobody")
            new = digest(other)
            for table in (e["scopes"], b["scopes"]):
                table[new] = other
            del b["scopes"][sid]
            b["snapshot"]["active"] = [[r, new if r == "D@1" else s] for r, s in b["snapshot"]["active"]]
            b["manifest"]["snapshot"] = digest(b["snapshot"])
            del e["ancestry"][head]
            e["ancestry"][b["manifest"]["snapshot"]] = b["snapshot"]
            record = e["adoptions"].pop(head)
            e["adoptions"][b["manifest"]["snapshot"]] = record
        self.forged(EVIDENCE, frozen, swapped)

    def test_T42_M4_a_superseded_adoption_names_a_scope_its_snapshot_made_effective(self):
        _, frozen = self.superseded()

        def redirected(b):
            e = b["independence"]
            record = next(r for r in e["adoptions"].values() if r["plan"]["proposal"] == "D@1")
            other = dict(e["scopes"][record["plan"]["scope"]], excluded=["forged"])
            e["scopes"][digest(other)] = other
            record["plan"]["scope"] = digest(other)
        self.readdressed_records(EVIDENCE, frozen, redirected)

    def test_T42_M4_an_adoptions_materiality_belongs_to_its_plan(self):
        l = world()
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        # Adopted after the reviews, so no review names the snapshot that is re-addressed.
        adopt(l, proposal("Q@1", profile="Q"))
        frozen = l.export_release(compile_release(l, refs=refs))
        self.readdressed_records(EVIDENCE, frozen, lambda b: next(
            iter(b["independence"]["adoptions"].values()))["materiality"].update(plan="other"))


if __name__ == "__main__":
    unittest.main()
