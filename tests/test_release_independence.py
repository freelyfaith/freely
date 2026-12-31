"""RFD 0002 §8.1 (T42): one named test per finding of the second release review.

Fixtures only. A forger recommits every digest, and an injected record bypasses
the live gate, so that only the release check under test can refuse.
"""
import json
import unittest
from dataclasses import replace

from prototype.decision_lifecycle import (
    FULL, MECHANICAL, Refusal, TARGETED, _History, _check_transition, digest, encoded, replay_frozen,
)
from prototype.go_release_conformance import rechain
from test_lineage_and_independence import (
    IDS, R1, R2, R3, R4, inquiry, S, adopt, grant, planned, proposal, review, scope, successor, world,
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


class Forger(Base):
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
        l._review_cuts[new] = l._review_cuts[ref]  # recorded where qualify would have
        return new

class ReleaseIndependenceTests(Forger):
    # --- C1: a review is tied to what governed when it was made ----------------

    def test_T42_C1_an_approval_moved_to_an_ungoverned_snapshot_is_refused(self):
        l = world()
        root = l.head
        adopt(l, proposal("D@1"))
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        frozen = l.export_release(compile_release(l, refs=refs))
        self.forged(REVIEW, frozen, rereview(reviewer=R1))
        # No history puts the approval before D@1 and after it.
        self.forged(EVIDENCE, frozen, rereview(reviewer=R1, snapshot=root))
        # An eligible reviewer's approval cannot move either: its binding does not.
        self.forged(EVIDENCE, frozen, rereview(snapshot=root))
        refs["P:g1"] = self.inject(l, refs["P:g1"], reviewer=R1, snapshot=root)
        self.refused_compile(l, EVIDENCE, refs)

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
        self.forged(EVIDENCE, frozen, rereview(reviewer=R2, snapshot=root))
        # Moving its position too contradicts D@1's plan: nothing was selected.
        self.forged(EVIDENCE, frozen, rereview(reviewer=R2, snapshot=root, cut=0))
        refs["P:g1"] = self.inject(l, refs["P:g1"], reviewer=R2, snapshot=root)
        self.refused_compile(l, EVIDENCE, refs)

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
        self.forged(REVIEW, frozen, rereview(prior_of=True, reviewer=R2))
        self.forged(EVIDENCE, frozen, rereview(prior_of=True, reviewer=R2, snapshot=root))
        forged_old = self.inject(l, old, reviewer=R2, snapshot=root)
        refs["P:g1"] = self.inject(l, carried, prior=forged_old)
        self.refused_compile(l, EVIDENCE, refs)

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


def adoption_of(b, ref):
    """(snapshot, record) of one adoption in a bundle's evidence."""
    found = [(h, a) for h, a in b["independence"]["adoptions"].items() if a["plan"]["proposal"] == ref]
    (head, record), = found
    return b["independence"]["ancestry"][head], record


def with_reviewer(reviewer, artifact="P:g1"):
    """Name another reviewer on one counted review, to be re-addressed by rechain."""
    def mutate(b):
        rid = b["manifest"]["reviews"][b["manifest"]["declared"].index(artifact)]
        for table in (b["reviews"], b["independence"]["reviews"]):
            table[rid]["reviewer"] = reviewer
    return mutate


def chain_of(*mutations):
    def mutate(b):
        for change in mutations:
            change(b)
    return mutate


class ReleaseHistoryTests(Forger):
    """RFD 0002 §8.1 (T43): frozen evidence must be a history a ledger could have written."""

    # --- each invariant on its own ---------------------------------------------

    def test_T43_each_log_rule(self):
        proposals = {ref: {"ref": ref, "profile": "P", "source": S, "rule": "phrase", "value": value,
                           "author": "agent", "supersedes": None}
                     for ref, value in (("A", "a"), ("B", "b"))}
        log = [["A", "agent", "authored", ""], ["B", "agent", "authored", ""],
               ["A", R1, "scoped", ""], ["A", R1, "assessed", ""], ["A", "steward", "adopted", ""]]
        pair = [["A", R2, "distinguished", "B"], ["B", R2, "distinguished", "A"]]
        _History(log + pair, proposals, DECISION)
        for name, extra in (("repeated", [log[2]]), ("adopted twice", [["A", R2, "adopted", ""]]),
                            ("one direction", pair[:1])):
            with self.subTest(name), self.assertRaisesRegex(Refusal, "^" + EVIDENCE + "$"):
                _History(log + extra, proposals, DECISION)

    def test_T43_each_transition_rule(self):
        proposals = {"A": {"supersedes": None}}
        before = {"active": [["X", "x"]], "source_digest": "s", "blockers": ["f"],
                  "predecessor": None, "disposition": []}
        base = digest(before)

        def step(kind, subject, active, blockers):
            return {"active": active, "source_digest": "s", "blockers": blockers,
                    "predecessor": base, "disposition": [kind, subject, "", "", ""]}

        def record(snap):
            return {"plan": {"proposal": "A", "base": base, "scope": "a",
                             "proposal_digest": digest(proposals["A"]),
                             "successor": {**snap, "disposition": []}}}

        def check(snap):
            _check_transition(before, snap, record(snap), proposals)

        both = [["A", "a"], ["X", "x"]]
        check(step("adopt", "", both, ["f"]))
        check(step("block", "g", [["X", "x"]], ["f", "g"]))
        check(step("retained", "f", [["X", "x"]], []))
        check(step("withdrawn", "f", [], ["f"]))
        for snap in (step("adopt", "", [["A", "a"]], ["f"]),           # also removes another
                     step("adopt", "", [*both, ["Y", "y"]], ["f"]),    # also adds another
                     step("adopt", "", both, []),                      # also lifts a block
                     step("block", "g", [], ["f", "g"]),
                     step("block", "g", [["X", "x"]], ["g"]),
                     step("retained", "f", [], []),
                     step("retained", "g", [["X", "x"]], ["f"]),
                     step("withdrawn", "f", [["X", "x"]], ["f"]),
                     step("adopt", "", [["A", "a"], ["A", "a"], ["X", "x"]], ["f"]),
                     step("block", "g", both, ["f", "g"]),
                     dict(step("block", "g", [["X", "x"]], ["f", "g"]), disposition=["block", "g", "", "x", ""]),
                     dict(step("block", "g", [["X", "x"]], ["f", "g"]), disposition=["block", "g", "", "", "x"]),
                     step("block", "f", [["X", "x"]], ["f", "f"]),
                     step("retained", "f", both, []),
                     step("retained", "f", [["X", "x"]], ["f"]),
                     step("withdrawn", "f", [["A", "a"]], ["f"]),
                     step("withdrawn", "g", [], ["f"]),
                     step("unknown", "f", [], ["f"]),
                     dict(step("block", "g", [["X", "x"]], ["f", "g"]), source_digest="other"),
                     dict(step("block", "g", [["X", "x"]], ["f", "g"]), disposition=["block", "g", "", "", "", ""]),
                     step("withdrawn", "f", [], [])):
            with self.subTest(snap=snap), self.assertRaisesRegex(Refusal, "^" + EVIDENCE + "$"):
                check(snap)

    def successor_release(self):
        l = world()
        adopt(l, proposal("D@1"))
        old = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        l.propose(proposal("E@1", rule="other"))  # recorded, never adopted
        successor(l, "D@2", "B", "D@1")
        new = review(l, "P:g1", tier=TARGETED)
        return l, old, new, l.export_release(compile_release(l, refs=dict(old, **{"P:g1": new})))

    def test_T43_history_starts_empty_and_accounts_for_every_adoption(self):
        _, old, _, frozen = self.successor_release()

        def root_disposed(b):
            root, = [s for s in b["independence"]["ancestry"].values() if s["predecessor"] is None]
            root["disposition"] = ["retained", "x", "y", "z", "w"]

        self.readdressed_records(EVIDENCE, frozen, root_disposed)
        self.forged(EVIDENCE, frozen, lambda b: b["independence"]["log"].append(
            ["E@1", "steward", "adopted", ""]))

        def approved_later(b):  # after the next adoption, claiming the snapshot before it
            e = b["independence"]
            e["cuts"][old["P:unrelated"]] = len(e["log"])

        self.forged(EVIDENCE, frozen, approved_later)

    def test_T43_a_withdrawal_has_two_people(self):
        _, frozen = self.withdrawn()

        def one_person(b):
            snap, = [s for s in b["independence"]["ancestry"].values()
                     if s["disposition"][:1] == ["withdrawn"]]
            was, snap["disposition"][3] = snap["disposition"][3], "steward"
            for x in b["independence"]["log"]:
                if x[:3] == ["D@1", was, "block_reviewed"]:
                    x[1] = "steward"

        self.readdressed_records(EVIDENCE, frozen, one_person)

    def test_T43_format_2a_decisions_were_adopted(self):
        frozen = historical("2a")[0]["bundle"].encode()

        def unadopted(b):
            e = b["independence"]
            e["log"] = [x for x in e["log"] if x[2] != "adopted"]
            e["cuts"] = dict.fromkeys(e["cuts"], len(e["log"]))

        self.forged(EVIDENCE, frozen, unadopted)

    def test_T43_an_adoption_is_logged_exactly_once(self):
        l = world(grant(R2, "rendering_reviewer"))
        adopt(l, proposal("D@1"), scoper=R2, assessor=R3)
        frozen = l.export_release(compile_release(l))

        def doubled(b):
            e = b["independence"]
            adopted = ["D@1", "steward", "adopted", ""]
            e["log"] = [e["log"][0], adopted, *e["log"][1:3], adopted]
            rid = b["manifest"]["reviews"][0]
            e["cuts"] = {k: 2 if k == rid else 5 for k in e["cuts"]}
            next(iter(e["adoptions"].values()))["cut"] = 4

        self.readdressed_records(EVIDENCE, frozen, chain_of(with_reviewer(R2), doubled))
        l._participation.append(("D@1", "steward", "adopted", ""))  # before the next reviews
        self.refused_compile(l, EVIDENCE, {a: review(l, a) for a in ("P:g1", "P:unrelated")})

    def test_T43_the_log_follows_the_order_of_the_chain(self):
        l = world()
        adopt(l, proposal("D@1"))
        successor(l, "D@2", "B", "D@1")
        frozen = l.export_release(compile_release(l))

        def reordered(b):
            e = b["independence"]
            e["log"] = ([x for x in e["log"] if x[0] == "D@2"] + [x for x in e["log"] if x[0] == "D@1"])
            adoption_of(b, "D@2")[1]["cut"], adoption_of(b, "D@1")[1]["cut"] = 3, 7

        self.readdressed_records(EVIDENCE, frozen, reordered)

    def test_T43_only_an_adoption_activates_a_decision(self):
        l = world()
        adopt(l, proposal("D@1"))
        successor(l, "D@2", "B", "D@1")
        frozen = l.export_release(compile_release(l))

        def relabelled(b):
            e = b["independence"]
            snap, _ = adoption_of(b, "D@1")
            del e["adoptions"][digest(snap)]
            snap["disposition"] = ["retained", "x", "steward", "y", "z"]
            e["log"] = [x for x in e["log"] if x[0] != "D@1" or x[2] == "authored"]
            e["cuts"] = dict.fromkeys(e["cuts"], 5)
            adoption_of_d2 = next(iter(e["adoptions"].values()))
            adoption_of_d2["cut"] = 4

        self.readdressed_records(EVIDENCE, frozen, relabelled)

    def test_T43_a_plan_names_the_transition_it_produced(self):
        l = world()
        adopt(l, proposal("D@1"))
        frozen = l.export_release(compile_release(l))
        for field, value in (("base", "x"), ("proposal_digest", "x"), ("scope", "x"),
                             ("successor", {"active": [], "source_digest": "x", "blockers": [],
                                            "predecessor": None, "disposition": []})):
            with self.subTest(field=field):
                self.readdressed_records(
                    EVIDENCE, frozen, lambda b: adoption_of(b, "D@1")[1]["plan"].update({field: value}))

    def test_T43_materiality_covers_what_the_plan_affects(self):
        l = world()
        adopt(l, proposal("D@1"))
        old = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        successor(l, "D@2", "B", "D@1")
        frozen = l.export_release(compile_release(
            l, refs=dict(old, **{"P:g1": review(l, "P:g1", tier=TARGETED)})))

        def lowered(b):
            judgment = adoption_of(b, "D@2")[1]["materiality"]
            judgment["tiers"] = [[a, MECHANICAL] for a, _ in judgment["tiers"]]

        self.readdressed_records(EVIDENCE, frozen, lowered)

    def test_T43_a_removal_of_governance_is_rechecked(self):
        l = world(grant("auth1", "contributor"), grant("auth1", "source_reviewer"))
        adopt(l, proposal("D@1"))
        adopt(l, proposal("D@2", "B", "D@1", author="auth1"), ("unrelated",), inquiry(l, "D@1"))
        refs = [review(l, "P:g1")]
        part = l.authorize_partial(l.head, "P", S, ["P:g1"], "steward", "synthetic selection")
        frozen = l.export_release(l.compile_candidate(
            l.head, "P", S, ["P:g1"], refs, "release-custodian", partial_scope=part))

        def by_author(b):
            adoption_of(b, "D@2")[1]["materiality"]["reviewer"] = "auth1"
            for x in b["independence"]["log"]:
                if x[0] == "D@2" and x[2] == "assessed":
                    x[1] = "auth1"

        self.readdressed_records(DECISION, frozen, by_author)

    def withdrawn(self):
        """D@1, by auth1, is withdrawn under a block and succeeded by D@2."""
        l = world(grant("auth1", "contributor"), grant("auth1", "steward"), grant("auth1", "source_reviewer"))
        adopt(l, proposal("D@1", author="auth1"))
        finding = l.report_block("D@1", ["g1"], R2, "synthetic", l.head)
        l.resolve_block(finding, "steward", R3, "synthetic", l.head, "withdrawn")
        successor(l, "D@2", "B", "D@1")
        l.resolve_block(finding, "steward", R3, "synthetic", l.head, "resolved_by_successor")
        return l, l.export_release(compile_release(l))

    def test_T43_a_withdrawal_is_rechecked(self):
        _, frozen = self.withdrawn()
        for slot, kind in ((2, "block_disposed"), (3, "block_reviewed")):
            def by_author(b, slot=slot, kind=kind):
                snap, = [s for s in b["independence"]["ancestry"].values()
                         if s["disposition"][:1] == ["withdrawn"]]
                was, snap["disposition"][slot] = snap["disposition"][slot], "auth1"
                for x in b["independence"]["log"]:
                    if x[:3] == ["D@1", was, kind]:
                        x[1] = "auth1"

            with self.subTest(kind=kind):
                self.readdressed_records(DECISION, frozen, by_author)
                self.readdressed_records(EVIDENCE, frozen, lambda b: b["independence"].update(
                    log=[x for x in b["independence"]["log"] if x[2] != kind]))

    def test_T43_a_scope_record_names_the_decision_it_scopes(self):
        l = world()
        adopt(l, proposal("D@1"))
        successor(l, "D@2", "B", "D@1")
        frozen = l.export_release(compile_release(l))
        superseded = adoption_of(json.loads(frozen), "D@1")[1]["plan"]["scope"]
        self.readdressed_records(
            EVIDENCE, frozen, lambda b: b["independence"]["scopes"][superseded].update(proposal="D@2"))

    def test_T43_no_distinction_between_a_decision_and_its_revision(self):
        l = world()
        adopt(l, proposal("D@1"))
        successor(l, "D@2", "B", "D@1")
        frozen = l.export_release(compile_release(l))

        def distinguished(b):
            b["independence"]["log"] += [["D@2", R4, "distinguished", "D@1"],
                                         ["D@1", R4, "distinguished", "D@2"]]

        self.forged(EVIDENCE, frozen, distinguished)

    def test_T43_a_lower_tier_stands_on_exactly_one_change(self):
        l = world()
        adopt(l, proposal("D@1"))
        old = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        successor(l, "D@2", "B", "D@1")
        successor(l, "D@3", "C", "D@2")
        frozen = l.export_release(compile_release(l, refs=dict(old, **{"P:g1": review(l, "P:g1")})))
        bad = json.loads(frozen)
        prior, rid = old["P:g1"], bad["manifest"]["reviews"][0]
        for table in (bad["reviews"], bad["independence"]["reviews"]):
            table[rid].update(tier=TARGETED, prior=prior, transitions=[])
        bad["independence"]["reviews"][prior] = json.loads(encoded(l._reviews[prior]))
        bad["independence"]["cuts"][prior] = l._review_cuts[prior]
        bad, _ = rechain(bad, json.loads(frozen))
        self.refused("invalid_historical_review", *readdressed(bad))

    def test_T43_format_2a_is_the_same_history(self):
        frozen = historical("2a")[0]["bundle"].encode()
        author = json.loads(frozen)["independence"]["log"][-1]
        self.forged(EVIDENCE, frozen, lambda b: b["independence"]["log"].append(author))

        def cut_short(b):
            b["independence"]["cuts"] = dict.fromkeys(b["independence"]["cuts"], 1)

        def scoper_renamed(b):
            for x in b["independence"]["log"]:
                if x[1] == "source-reviewer":
                    x[1] = "nobody"

        def unscoped(b):
            e = b["independence"]
            e["log"] = [x for x in e["log"] if x[2] in ("authored", "adopted")]
            e["cuts"] = dict.fromkeys(e["cuts"], len(e["log"]))

        for name, change in (("cut", cut_short), ("renamed", scoper_renamed), ("dropped", unscoped)):
            with self.subTest(name):
                self.forged(EVIDENCE, frozen, change)


if __name__ == "__main__":
    unittest.main()
