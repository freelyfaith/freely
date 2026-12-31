"""RFD 0002 §8.1 strict reading (T41): one named test per independent-review finding.

Fixtures only. Each forger recommits every digest, including plans and
materiality judgments, so only the rule under test can refuse.
"""
import json
import time
import unittest

from prototype.decision_lifecycle import (
    Artifact, FULL, Ledger, MAX_BUNDLE_BYTES, MECHANICAL, Refusal, TARGETED,
    digest, encoded, fixture_grants, replay_frozen,
)
from test_lineage_and_independence import IDS, R1, S, adopt, proposal, review, successor, world
from test_release_closure import Base, compile_release, historical, readdressed, released

SCHEMA = "invalid_historical_schema"
CANONICAL = "non_canonical_release_encoding"


def adopted_evidence(b):
    return next(iter(b["independence"]["adoptions"].values()))


class StrictReadingTests(Base):
    def test_T41_I1_numbers_and_booleans_are_not_actors(self):
        _, _, frozen = released()
        for actor, entry in ((1, True), (1, 1), (0, False), (1, "\x001")):
            with self.subTest(actor=actor, entry=entry):
                def mutate(b):
                    rid = b["manifest"]["reviews"][0]
                    b["reviews"][rid]["reviewer"] = b["independence"]["reviews"][rid]["reviewer"] = actor
                    b["independence"]["log"].append(["D@1", entry, "scoped", ""])
                self.recommitted(SCHEMA, frozen, mutate)
        for name, value in (("tier", True), ("tier", "3")):
            with self.subTest(name=name, value=value):
                self.recommitted(SCHEMA, frozen,
                                 lambda b: next(iter(b["reviews"].values())).update({name: value}))
        for value in (True, -1, None, "1"):
            with self.subTest(cut=value):
                self.recommitted(SCHEMA, frozen, lambda b: b["independence"]["cuts"].update(
                    {r: value for r in b["independence"]["cuts"]}))
        for field in ("profile", "source", "rule"):
            with self.subTest(field):
                self.recommitted(SCHEMA, frozen,
                                 lambda b: next(iter(b["proposals"].values())).update({field: 1}))

    def test_T41_I2_a_disposition_is_a_list_of_strings(self):
        l = world()
        m = compile_release(l)
        frozen = l.export_release(m)
        for value in ({}, {"a": 1}, {"adopt": 1}, "", "adopt", None, 0, [None], [["adopt"]]):
            with self.subTest(value=value):
                def mutate(b):
                    b["snapshot"]["disposition"] = value
                    old = b["manifest"]["snapshot"]
                    b["manifest"]["snapshot"] = new = digest(b["snapshot"])
                    ancestry = b["independence"]["ancestry"]
                    del ancestry[old]
                    ancestry[new] = b["snapshot"]
                self.recommitted(SCHEMA, frozen, mutate)

    def test_T41_I3_only_the_canonical_bytes_are_read(self):
        _, m, frozen = released()
        content = frozen.index(b'"content":"')
        for name, payload in (
                ("duplicate section", b'{"reviews":{"x":"LIE"},' + frozen[1:]),
                ("duplicate nested", frozen[:content] + b'"content":"LIE",' + frozen[content:]),
                ("duplicate manifest", b'{"manifest":{"custodian":"nobody"},' + frozen[1:]),
                ("escaped duplicate", b'{"\\u006danifest":{},' + frozen[1:]),
                ("escaped spelling", frozen.replace(b'"manifest"', b'"\\u006danifest"', 1)),
                ("spacing", frozen.replace(b'":', b'": ', 1)),
                ("trailing newline", frozen + b"\n"),
                ("lone surrogate", frozen.replace(b'"partial":null', b'"partial":"\\ud800"')),
                ("negative zero", frozen.replace(b'"partial":null', b'"partial":-0'))):
            with self.subTest(name):
                self.assertNotEqual(payload, frozen)
                self.refused(CANONICAL, payload, m)

    def test_T41_I3_genuine_historical_exports_are_canonical(self):
        for fmt in ("1", "2a", "2"):
            for release in historical(fmt):
                raw = release["bundle"].encode()
                self.assertEqual(encoded(json.loads(raw)), raw)

    def test_T41_I4_a_partial_authorization_must_match_its_release(self):
        l = world()
        approvals = [review(l, "P:g1")]
        scope = l.authorize_partial(l.head, "P", S, ["P:g1"], "steward", "synthetic selection")
        m = l.compile_candidate(l.head, "P", S, ["P:g1"], approvals, "release-custodian",
                                partial_scope=scope)
        frozen = l.export_release(m)
        replay_frozen(frozen, m)
        custodian = json.loads(frozen)["manifest"]["custodian"]
        for key, value in (("steward", custodian), ("profile", "Q"), ("source", "other"), ("reason", ""),
                           ("reason", "another"), ("omitted", []), ("omitted", ["P:g1"])):
            with self.subTest(key=key, value=value):
                def mutate(b):
                    b["partial"][key] = value
                    if key == "omitted" and not value:
                        b["partial"]["omitted_occurrences"] = []
                    b["manifest"]["partial_scope"] = digest(b["partial"])
                self.recommitted("invalid_historical_partial", frozen, mutate)

        def blank(b):
            b["partial"]["reason"] = b["manifest"]["partial_reason"] = " \t"
            b["manifest"]["partial_scope"] = digest(b["partial"])
        self.recommitted("invalid_historical_partial", frozen, blank)

    def lower_tier(self, frozen, **changes):
        def mutate(b):
            old = b["manifest"]["reviews"][0]
            record = dict(b["reviews"][old], **changes)
            new = digest(record)
            b["manifest"]["reviews"][0] = new
            for table in (b["reviews"], b["independence"]["reviews"]):
                del table[old]
                table[new] = record
            cuts = b["independence"]["cuts"]
            cuts[new] = cuts.pop(old)
        return mutate

    def test_T41_I5_a_lower_tier_needs_an_approved_predecessor_of_the_same_artifact(self):
        _, _, frozen = released()
        other = json.loads(frozen)["manifest"]["reviews"][1]
        for name, changes in (("none", {"tier": TARGETED}), ("mechanical none", {"tier": MECHANICAL}),
                              ("another artifact", {"tier": TARGETED, "prior": other})):
            with self.subTest(name):
                bad = json.loads(frozen)
                self.lower_tier(frozen, **changes)(bad)
                with self.assertRaisesRegex(Refusal, "^invalid_historical_(review|independence)$"):
                    replay_frozen(*readdressed(bad))
        for tier in (0, 4, 99):
            with self.subTest(tier=tier):
                self.recommitted("invalid_historical_review", frozen, self.lower_tier(frozen, tier=tier))

    def test_T41_I5_compile_refuses_the_same_injected_reviews(self):
        for tier, prior in ((TARGETED, None), (MECHANICAL, "other"), (0, None), (99, None)):
            with self.subTest(tier=tier, prior=prior):
                l = world()
                refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
                forged = dict(vars(l._reviews[refs["P:g1"]]), tier=tier,
                              prior=refs["P:unrelated"] if prior else None)
                record = type(l._reviews[refs["P:g1"]])(**forged)
                ref = digest(record)
                l._reviews[ref], l._review_heads["P:g1"] = record, ref
                refs["P:g1"] = ref
                self.refused_compile(l, "invalid_release_review", refs)

    def refused_compile(self, l, code, refs):
        before = len(l._manifests)
        with self.assertRaisesRegex(Refusal, "^" + code + "$"):
            compile_release(l, refs=refs)
        self.assertEqual(len(l._manifests), before)

    def test_T41_I6_records_and_evidence_maps_have_exact_keys(self):
        l = world()
        adopt(l, proposal("D@1"))
        successor(l, "D@2", "B", "D@1")
        m = compile_release(l)
        frozen = l.export_release(m)
        for table in ("adoptions", "scopes", "reviews", "cuts", "ancestry", "proposals"):
            with self.subTest(table):
                bad = json.loads(frozen)
                bad["independence"][table].clear()
                with self.assertRaisesRegex(Refusal, "^(invalid_historical|invalid_or_missing)"):
                    replay_frozen(*readdressed(bad))
        for name, mutate in (
                ("review", lambda b: next(iter(b["reviews"].values())).update(extra=1)),
                ("plan", lambda b: adopted_evidence(b)["plan"].update(extra=1)),
                ("materiality", lambda b: adopted_evidence(b)["materiality"].update(extra=1)),
                ("evidence review", lambda b: next(iter(b["independence"]["reviews"].values())).update(extra=1))):
            with self.subTest(name):
                self.recommitted("unreferenced_frozen_dependency", frozen, mutate)
        bad = json.loads(frozen)
        bad["manifest"]["extra"] = 1
        self.refused("unknown_release_format", encoded(bad), digest(bad["manifest"]))

    def test_T41_I7_the_profile_list_has_a_type_and_an_order(self):
        release = historical("2")[0]
        frozen, m = release["bundle"].encode(), release["manifest_id"]
        for value, code in (("xPx", SCHEMA), ({"P": {"note": "approved"}}, SCHEMA), (["P", 1], SCHEMA),
                            (["P", "P"], "invalid_historical_scope"), (["Q", "P"], "invalid_historical_scope")):
            with self.subTest(value=value):
                self.altered(code, frozen, m, lambda b: b.update(profiles=value))
        _, _, current = released()
        for name, mutate in (
                ("duplicate grant", lambda p: p["grants"].append(p["grants"][-1])),
                ("reordered grants", lambda p: p["grants"].reverse()),
                ("unsupported source", lambda p: p["sources"].append("zz"))):
            with self.subTest(name):
                self.recommitted("invalid_historical_profile", current,
                                 lambda b: mutate(b["profiles"]["P"]))

        def pairs(b):
            b["manifest"]["profiles"].append(b["manifest"]["profiles"][0])
        bad = json.loads(current)
        pairs(bad)
        self.refused("invalid_historical_profile", encoded(bad), digest(bad["manifest"]))

    def test_T41_M1_numbers_are_bounded_integers_and_depth_and_size_are_bounded(self):
        _, m, frozen = released()

        def profiles(raw):
            return frozen.replace(b'"partial":null', b'"partial":' + raw)

        for raw, code in ((b"9" * 5000, "unsupported_fixture_encoding"),
                          (b"9007199254740993", "unsupported_fixture_encoding"),
                          (b"1.5", "unsupported_fixture_encoding"), (b"1e400", "unsupported_fixture_encoding"),
                          (b"NaN", "invalid_or_missing_frozen_dependency"),
                          (b"-Infinity", "invalid_or_missing_frozen_dependency"),
                          (b"[" * 40 + b"]" * 40, "invalid_or_missing_frozen_dependency"),
                          (b"[" * 200000 + b"]" * 200000, "invalid_or_missing_frozen_dependency")):
            with self.subTest(raw=raw[:20]):
                self.refused(code, profiles(raw), m)
        self.refused("release_bundle_too_large", b" " * (MAX_BUNDLE_BYTES + 1), m)

    def test_T41_M3_a_short_adoption_disposition_is_refused_not_crashed(self):
        l = world()
        adopt(l, proposal("D@1"))
        refs = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        snap = l._snapshots[l.head]
        l._snapshots[l.head] = type(snap)(snap.active, snap.source_digest, snap.blockers,
                                          snap.predecessor, ("adopt",))
        # The compiler's evidence step, not a public call: no call can write this state.
        with self.assertRaisesRegex(Refusal, "^invalid_release_history$"):
            l._independence_evidence(list(refs.values()))

    def test_T41_M4_a_large_release_replays_quickly(self):
        ids = tuple(f"u{i:06d}" for i in range(64000))
        l = Ledger({S: ids}, fixture_grants(S), [Artifact("P:g1", "P", S, ids)])
        m = l.compile_candidate(l.head, "P", S, ["P:g1"],
                                [l.qualify("P:g1", "c", "rendering-reviewer", l.head)], "release-custodian")
        started = time.monotonic()
        replay_frozen(l.export_release(m), m)
        self.assertLess(time.monotonic() - started, 5)


if __name__ == "__main__":
    unittest.main()
