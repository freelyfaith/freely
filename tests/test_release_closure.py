"""RFD 0002 §8.1 release closure, profile commitment and historical formats (T37-T40).

Fixtures only. The files under fixtures/releases/ were exported by the code at
the commit each one names, not by the code under test.
"""
import json
from pathlib import Path
import unittest

from prototype.decision_lifecycle import (
    Grant, Refusal, digest, encoded, replay_frozen,
)
from test_lineage_and_independence import (
    IDS, R1, R2, R3, S, adopt, proposal, review, scope, successor, world,
)

FIXTURES = Path(__file__).parent / "fixtures" / "releases"
UNREFERENCED = "unreferenced_frozen_dependency"


def compile_release(l, profile="P", refs=None):
    refs = refs or {a: review(l, a) for a in (f"{profile}:g1", f"{profile}:unrelated")}
    return l.compile_candidate(l.head, profile, S, list(refs), list(refs.values()), "release-custodian")


def released(*extra):
    l = world(*extra)
    adopt(l, proposal("D@1"))
    adopt(l, proposal("Q@1", profile="Q"))
    m = compile_release(l)
    return l, m, l.export_release(m)


def historical(fmt):
    return json.loads((FIXTURES / f"format-{fmt}.json").read_text())["releases"]


def readdressed(bundle):
    """Recommit every digest the manifest holds directly, as a forger would."""
    m = bundle["manifest"]
    if "independence" in m:
        m["independence"] = digest(bundle["independence"])
    if "format" in m:
        m["profiles"] = [[n, digest(r)] for n, r in sorted(bundle["profiles"].items())]
    return encoded(bundle), digest(m)


class Base(unittest.TestCase):
    def refused(self, code, payload, manifest):
        with self.assertRaisesRegex(Refusal, "^" + code + "$"):
            replay_frozen(payload, manifest)

    def altered(self, code, frozen, manifest, mutate):
        """`mutate` under the original manifest ID."""
        bad = json.loads(frozen)
        mutate(bad)
        self.refused(code, encoded(bad), manifest)

    def recommitted(self, code, frozen, mutate):
        """`mutate` with a consistently recommitted manifest."""
        bad = json.loads(frozen)
        mutate(bad)
        self.refused(code, *readdressed(bad))


FINDING = {"target": "x", "proposal_digest": "x", "profile": "P", "source": S, "occurrences": [],
           "reviewer": "x", "reason": "x"}


def spare(b, section):
    """A well-formed record nothing refers to."""
    return next(iter(b[section].values())) if b[section] else FINDING


class ClosureTests(Base):
    """T37: every included record is referenced from the manifest, or is declared supplementary."""

    def test_T37_extra_records_are_refused_in_every_collection(self):
        _, m, frozen = released()
        for section in ("proposals", "scopes", "findings", "artifacts", "reviews"):
            with self.subTest(section=section):
                self.altered(UNREFERENCED, frozen, m,
                             lambda b: b[section].update(unused=spare(b, section)))
        with self.subTest("unknown section"):
            self.altered(UNREFERENCED, frozen, m, lambda b: b.update(notes={}))
        with self.subTest("record of another profile"):
            _, other, q = released()
            extra = json.loads(q)["artifacts"]["P:g1"]
            self.altered(UNREFERENCED, frozen, m, lambda b: b["artifacts"].update({"Q:g1": extra}))
        with self.subTest("duplicate key"):
            doubled = frozen.replace(b'"partial":null', b'"partial":{"a":1},"partial":null')
            self.assertNotEqual(doubled, frozen)
            self.refused("non_canonical_release_encoding", doubled, m)

    def test_T37_extra_independence_records_are_refused_even_when_recommitted(self):
        _, _, frozen = released()

        def entry(e):
            e["log"] += [["Q@1", "steward", "retained", ""], ["Q@1", "nobody", "retention_reviewed", ""]]

        def own_key(e, key):
            """A second record that answers to its own digest or key."""
            record = dict(next(iter(e[key].values())))
            if key == "proposals":
                record["ref"] = name = "unused"
            else:
                record["reviewer"] = "nobody"
                name = digest(record)
            e[key][name] = record

        for name, mutate in (
                ("log", entry),
                ("cuts", lambda e: e["cuts"].update(unused=0)),
                *((key, lambda e, key=key: e[key].update(unused=next(iter(e[key].values()))))
                  for key in ("reviews", "ancestry", "adoptions")),
                *((key, lambda e, key=key: own_key(e, key)) for key in ("scopes", "proposals")),
                ("adoption record", lambda e: next(iter(e["adoptions"].values())).update(note="x")),
                ("adjudications", lambda e: next(iter(e["adoptions"].values()))["adjudications"].update(
                    unused=["x", 0])),
                ("section", lambda e: e.update(extra={}))):
            with self.subTest(name):
                self.recommitted(UNREFERENCED, frozen, lambda b: mutate(b["independence"]))

    def test_T37_nested_unknown_keys_are_refused(self):
        _, m, frozen = released()
        for section in ("proposals", "scopes", "artifacts", "reviews", "profiles"):
            with self.subTest(section):
                self.altered(UNREFERENCED, frozen, m,
                             lambda b: next(iter(b[section].values())).update(unknown=1))
        # A section the manifest holds a digest of fails that commitment first.
        self.altered("invalid_historical_manifest", frozen, m, lambda b: b["snapshot"].update(unknown=1))
        self.altered("invalid_historical_independence", frozen, m,
                     lambda b: b["independence"]["cuts"].update(unknown=1))

    def test_T37_missing_records_are_refused(self):
        _, m, frozen = released()
        for section in ("proposals", "scopes", "artifacts", "reviews", "profiles"):
            with self.subTest(section):
                bad = json.loads(frozen)
                bad[section].pop(next(iter(bad[section])))
                with self.assertRaisesRegex(Refusal, "^(invalid|missing)"):
                    replay_frozen(encoded(bad), m)
        for section in ("findings", "partial", "source_universes", "independence", "snapshot"):
            with self.subTest(section):
                bad = json.loads(frozen)
                del bad[section]
                with self.assertRaisesRegex(Refusal, "^(invalid|missing)"):
                    replay_frozen(encoded(bad), m)

    def test_T37_declared_supplementary_material_is_outside_the_verified_closure(self):
        _, m, frozen = released()
        plain = json.loads(replay_frozen(frozen, m))
        bad = json.loads(frozen)
        bad["supplementary"] = {"reviews": {"forged": {}}, "a-note": "synthetic"}
        out = json.loads(replay_frozen(encoded(bad), m))
        self.assertEqual(out["artifacts"], plain["artifacts"])
        self.assertEqual(out["assurance"]["content_integrity"]["unverified_supplementary"],
                         ["a-note", "reviews"])
        self.assertEqual(plain["assurance"]["content_integrity"]["unverified_supplementary"], [])
        # It cannot stand in for a record the closure needs.
        bad["supplementary"] = {"reviews": bad["reviews"]}
        bad["reviews"] = {}
        with self.assertRaisesRegex(Refusal, "^(invalid|missing)"):
            replay_frozen(encoded(bad), m)
        self.altered("invalid_historical_schema", frozen, m, lambda b: b.update(supplementary=["x"]))


class ProfileCommitmentTests(Base):
    """T38: the manifest ID commits to the complete profile list and exact profile revisions."""

    def test_T38_the_manifest_lists_every_profile_with_its_revision(self):
        _, m, frozen = released()
        b = json.loads(frozen)
        self.assertEqual(digest(b["manifest"]), m)
        self.assertEqual(b["manifest"]["format"], 3)
        self.assertEqual(b["manifest"]["profiles"],
                         [[n, digest(b["profiles"][n])] for n in ("P", "Q")])
        self.assertEqual([d[2] for d in b["profiles"]["P"]["decisions"]], ["D@1"])
        self.assertEqual([d[2] for d in b["profiles"]["Q"]["decisions"]], ["Q@1"])

    def test_T38_authority_or_decisions_of_any_profile_change_the_release_identity(self):
        _, base, _ = released()
        self.assertEqual(released()[1], base)  # deterministic
        # A grant on the other profile only, which no released record mentions.
        self.assertNotEqual(released(Grant("extra", "steward", ("Q",), (S,)))[1], base)
        # A profile that exists but has released nothing.
        self.assertNotEqual(released(Grant("extra", "steward", ("Z",), (S,)))[1], base)

    def test_T38_profile_substitution_is_refused(self):
        _, m, frozen = released()
        code = "invalid_historical_profile"
        grant = {"actor": "intruder", "role": "steward", "human": True, "sources": [S]}
        self.altered(code, frozen, m, lambda b: b["profiles"]["P"]["grants"].append(grant))
        # Still sorted and consistent: only the revision digest can notice.
        self.altered(code, frozen, m, lambda b: b["profiles"]["P"]["grants"][0].update(
            human=not b["profiles"]["P"]["grants"][0]["human"]))
        self.altered(code, frozen, m, lambda b: b["profiles"]["Q"]["decisions"].clear())
        self.altered(code, frozen, m, lambda b: b["profiles"].update(Z=b["profiles"]["Q"]))
        self.altered(code, frozen, m, lambda b: b["profiles"].update(
            P=b["profiles"]["Q"], Q=b["profiles"]["P"]))
        self.altered("invalid_historical_scope", frozen, m, lambda b: b["profiles"].pop("P"))
        self.altered(code, frozen, m, lambda b: b["profiles"].pop("Q"))
        self.altered("invalid_historical_manifest", frozen, m,
                     lambda b: b["manifest"]["profiles"].pop())

    def test_T38_a_recommitted_profile_must_still_agree_with_the_snapshot(self):
        _, _, frozen = released()
        code = "invalid_historical_profile"
        self.recommitted(code, frozen, lambda b: b["profiles"]["P"]["decisions"].clear())
        self.recommitted(code, frozen, lambda b: b["profiles"]["P"]["decisions"][0].__setitem__(2, "D@0"))
        self.recommitted(code, frozen, lambda b: b["profiles"].pop("Q"))  # Q@1 is still active
        self.recommitted(code, frozen, lambda b: b["profiles"]["Q"].update(profile="P"))


class SubstitutionTests(Base):
    """T39: an approval or decision from elsewhere or earlier cannot be moved into a release."""

    def test_T39_cross_profile_approval_substitution(self):
        l, m, frozen = released()
        q = compile_release(l, "Q")
        other = json.loads(l.export_release(q))
        refs = {"Q:g1": l._review_heads["Q:g1"], "P:unrelated": l._review_heads["P:unrelated"]}
        with self.assertRaisesRegex(Refusal, "^missing_or_extra_review$"):
            l.compile_candidate(l.head, "P", S, ["P:g1", "P:unrelated"], list(refs.values()),
                                "release-custodian")
        # The whole of Q's approved selection, presented as a release of P.
        bad = dict(other, manifest=dict(other["manifest"], profile="P"))
        self.refused("invalid_historical_artifact", encoded(bad), digest(bad["manifest"]))
        self.refused("invalid_historical_manifest", encoded(bad), q)
        # Q's records swapped into P's release under P's manifest ID.
        self.altered("invalid_historical_independence", frozen, m,
                     lambda b: b.update(independence=other["independence"]))
        self.altered("invalid_historical_independence", frozen, m,
                     lambda b: b.update(artifacts=other["artifacts"]))

    def test_T39_stale_decision_references(self):
        l = world()
        adopt(l, proposal("D@1"))
        old = {a: review(l, a) for a in ("P:g1", "P:unrelated")}
        first = compile_release(l, refs=old)
        before = json.loads(l.export_release(first))
        successor(l, "D@2", "B", "D@1")
        with self.assertRaisesRegex(Refusal, "^stale_rendering_binding$"):
            compile_release(l, refs=old)
        current = {"P:g1": review(l, "P:g1", content="y"), "P:unrelated": review(l, "P:unrelated", content="y")}
        frozen = l.export_release(compile_release(l, refs=current))
        # The superseded decision cannot be named as the profile's revision.
        self.recommitted("invalid_historical_profile", frozen, lambda b: b["profiles"].update(
            P=before["profiles"]["P"]))
        # Nor can the stale approval be moved into the successor release.
        bad = json.loads(frozen)
        rid = before["manifest"]["reviews"][0]
        replaced = bad["manifest"]["reviews"][0]
        bad["manifest"]["reviews"][0] = rid
        bad["reviews"] = {rid if k == replaced else k: (before["reviews"][rid] if k == replaced else v)
                          for k, v in bad["reviews"].items()}
        for key in ("reviews", "cuts"):
            table = bad["independence"][key]
            del table[replaced]
            table[rid] = before["independence"][key][rid]
        self.refused("invalid_historical_binding", *readdressed(bad))


class HistoricalFormatTests(Base):
    """T40: earlier releases reconstruct unchanged and report only the assurance they carry."""

    EXPECTED = {
        "1": ("not_recorded", "not_committed", ["profiles"]),
        "2a": ("rendering_reviews_only", "not_committed", ["profiles"]),
        "2": ("rechecked", "not_committed", ["profiles"]),
        "3": ("rechecked_with_recorded_block_acts", "committed", []),
    }

    def check(self, fmt, out, manifest_id):
        independence, profiles, uncommitted = self.EXPECTED[fmt]
        integrity = {"status": "matches_expected_manifest_id", "expected_manifest": manifest_id,
                     "release_format": fmt, "uncommitted_sections": uncommitted,
                     "unverified_supplementary": []}
        if out["manifest"]["partial_scope"]:
            integrity["recorded_not_verified"] = ["partial.index", "partial.omitted"]
        self.assertEqual(out["assurance"], {
            "content_integrity": integrity,
            "authenticity": "not_established_no_signatures",
            "approval": {"basis": "recorded_fixture_checks_only",
                         "eligibility": ("recorded_grants_checked_not_authenticated" if fmt == "3"
                                         else "not_reevaluated_by_replay"), "independence": independence,
                         "profile_revisions": profiles, "real_world_qualification": "not_established"}})

    def test_T40_earlier_formats_reconstruct(self):
        for fmt in ("1", "2a", "2"):
            for release in historical(fmt):
                with self.subTest(fmt=fmt, release=release["name"]):
                    out = json.loads(replay_frozen(release["bundle"].encode(), release["manifest_id"]))
                    old = json.loads(release["replay"])
                    self.assertEqual({k: out[k] for k in old}, old)
                    self.check(fmt, out, release["manifest_id"])

    def test_T40_current_releases_report_format_3(self):
        _, m, frozen = released()
        self.check("3", json.loads(replay_frozen(frozen, m)), m)

    def test_T40_earlier_formats_are_closed_too(self):
        for fmt in ("1", "2a", "2"):
            release = historical(fmt)[0]
            frozen, m = release["bundle"].encode(), release["manifest_id"]
            with self.subTest(fmt):
                for section in ("proposals", "scopes", "findings", "artifacts", "reviews"):
                    self.altered(UNREFERENCED, frozen, m,
                                 lambda b: b[section].update(unused=spare(b, section)))
                self.altered(UNREFERENCED, frozen, m, lambda b: b.update(notes={}))
                if fmt != "1":
                    self.recommitted(UNREFERENCED, frozen,
                                     lambda b: b["independence"]["cuts"].update(unused=0))
        release = historical("1")[0]
        self.altered(UNREFERENCED, release["bundle"].encode(), release["manifest_id"],
                     lambda b: b.update(independence={}))

    def test_T40_a_current_release_cannot_be_read_as_an_earlier_one(self):
        _, m, frozen = released()
        for drop in (("format", "profiles"), ("format", "profiles", "independence")):
            bad = json.loads(frozen)
            for key in drop:
                del bad["manifest"][key]
            bad["profiles"] = sorted(bad["profiles"])
            if "independence" in drop:
                del bad["independence"]
            self.refused("invalid_historical_manifest", encoded(bad), m)
            # The stripped manifest is a different release with a different ID.
            self.assertNotEqual(digest(bad["manifest"]), m)

    def test_T40_unknown_manifest_shapes_are_refused(self):
        _, _, frozen = released()
        for mutate in (lambda m: m.update(format=4), lambda m: m.update(format="3"),
                       lambda m: m.update(note="x"), lambda m: m.pop("format"),
                       lambda m: m.pop("custodian")):
            bad = json.loads(frozen)
            mutate(bad["manifest"])
            self.refused("unknown_release_format", encoded(bad), digest(bad["manifest"]))

    def test_T40_the_older_independence_check_still_refuses_a_participant(self):
        release = historical("2a")[0]
        bad = json.loads(release["bundle"])
        rid = bad["manifest"]["reviews"][0]
        bad["independence"]["log"] += [["D@1", "steward", "retained", ""],
                                       ["D@1", bad["reviews"][rid]["reviewer"], "retention_reviewed", ""]]
        bad["independence"]["cuts"][rid] = len(bad["independence"]["log"])
        self.refused("non_independent_historical_review", *readdressed(bad))


if __name__ == "__main__":
    unittest.main()
