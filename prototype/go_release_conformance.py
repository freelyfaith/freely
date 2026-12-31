"""Cross-language export and frozen replay, both directions (RFD 0002 §8, T24).

`--bundles` holds the releases the Go ledger exported while replaying the
reference traces (`freely trace-check --bundles`). They must be byte-identical
to the reference's exports of the same scenarios, and each side must replay the
other's in a fresh process. Exported bundles are then altered, and both
replayers must give the same refusal code or the same bytes: neither has a
refusal of its own. Releases of earlier formats, exported by the code that
defined them, are altered the same way. Synthetic fixtures only.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
import json
from pathlib import Path
import random
import subprocess
import sys

sys.dont_write_bytecode = True

from prototype.decision_lifecycle import (  # noqa: E402
    MAX_BUNDLE_BYTES, Refusal, digest, encoded, replay_frozen,
)
from prototype.go_trace_conformance import record  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPLAY = ("import sys; from prototype.decision_lifecycle import replay_frozen; "
          "sys.stdout.buffer.write(replay_frozen(sys.stdin.buffer.read(), sys.argv[1]))")
HISTORICAL = sorted((ROOT / "tests" / "fixtures" / "releases").glob("format-*.json"))
RECORDS = ("manifest", "source_universes", "profiles", "snapshot", "proposals", "scopes",
           "findings", "artifacts", "reviews", "partial", "independence")


def python_releases():
    recorder, traces = record()
    kept = {t["name"] for t in traces}
    return {(manifest, payload) for ledger, trace in recorder.ledgers.values()
            if trace["name"] in kept for manifest, payload in ledger._frozen.items()}


def historical_releases():
    return [(r["manifest_id"], r["bundle"].encode()) for path in HISTORICAL
            for r in json.loads(path.read_text())["releases"]]


def python_outcome(payload, manifest):
    try:
        return "ok", replay_frozen(payload, manifest)
    except Refusal as e:
        return "refused", str(e)
    except Exception as e:  # an uncaught reference failure is reported, not hidden
        return "crash", type(e).__name__


def go_outcome(binary, payload, manifest):
    done = subprocess.run([binary, "replay", "--manifest", manifest], input=payload, capture_output=True)
    if done.returncode == 0:
        return "ok", done.stdout
    message = done.stderr.decode(errors="replace").strip()
    if done.returncode != 1 or done.stdout or not message or "\n" in message:
        return "crash", message[:400]
    return "refused", message


def recommit(bundle):
    """Make the manifest commit to altered evidence, as a forger would."""
    bundle["manifest"]["independence"] = digest(bundle["independence"])
    return digest(bundle["manifest"])


def rechain(bundle, before):
    """Re-address altered records and every reference to them, up to the manifest.

    This reaches the checks behind the digest comparisons.
    """
    after, renames = bundle, {}
    for _ in range(64):  # one link of a history per round
        renames = dict(addressed(before, after, renames))
        if not renames:
            break
        before, after = after, renamed(after, renames)
    return after, digest(after.get("manifest"))


def addressed(before, after, moved):
    """(old digest, new digest) for content-addressed values that changed.

    `after` was keyed by the renames of the previous round, `moved`.
    """
    def records(b):
        e = b.get("independence") or {}
        for place in (b, e):
            for name in ("proposals", "scopes", "findings", "artifacts", "reviews", "ancestry", "profiles"):
                table = place.get(name)
                if isinstance(table, dict):  # the profile list of earlier formats is not
                    for key, value in table.items():
                        yield (id(place) == id(e), name, key), value
        for part, name in (("authority", "grants"), ("blocks", "findings")):
            for key, value in ((e.get(part) or {}).get(name) or {}).items():
                yield (True, part, key), value
        for head, record in (e.get("adoptions") or {}).items():
            for name in ("plan", "materiality"):
                yield (True, name, head), record.get(name)
        for name in ("snapshot", "partial", "independence"):
            yield (False, name, ""), b.get(name)

    try:
        now = dict(records(after))
        for (side, name, key), value in records(before):
            place = (side, name, moved.get(key, key))
            if place in now and now[place] != value:
                yield digest(value), digest(now[place])
    except (AttributeError, TypeError):
        return


def renamed(value, renames):
    if isinstance(value, dict):
        return {renames.get(k, k): renamed(v, renames) for k, v in value.items()}
    if isinstance(value, list):
        return [renamed(v, renames) for v in value]
    return renames.get(value, value) if isinstance(value, str) else value


def paths(value, depth=0, prefix=()):
    """Every node; wide maps and lists are sampled by their first two entries."""
    yield prefix
    if depth > 5:
        return
    if isinstance(value, dict):
        items = list(value.items())
        if depth and len(items) > 12:
            items = items[:2]
    elif isinstance(value, list):
        items = list(enumerate(value))[:2]
    else:
        return
    for key, child in items:
        yield from paths(child, depth + 1, (*prefix, key))


def node(bundle, path):
    for key in path:
        bundle = bundle[key]
    return bundle


JUNK = (None, True, False, 0, 1, 3, 99, -1, "", "x", "approved", "rejected", "D@1", "g1", "steward",
        "source-reviewer", "scoped", "authored", "adopt", "\x001", [], {}, ["g1"], ["x", "x"], [["a", "b", "c"]],
        {"x": 1}, [None], [["adopt"]], 10 ** 30, 2 ** 53)


def twin(value):
    """The same value in a type a loose reading would treat as equal or alike."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return bool(value) if value in (0, 1) else str(value)
    if isinstance(value, str):
        return [value] if value else False
    if isinstance(value, list):
        return {str(i): v for i, v in enumerate(value)}
    return 0 if value is None else list(value)


def mutate(bundle, path, operation, value, rng):
    """Apply one alteration in place; return False where it does not apply."""
    target = node(bundle, path)
    parent = node(bundle, path[:-1]) if path else None
    if operation == "delete" and path:
        del parent[path[-1]]
    elif operation == "set" and path:
        parent[path[-1]] = value
    elif operation == "confuse" and path:
        parent[path[-1]] = twin(target)
    elif operation == "add" and isinstance(target, dict):
        target["extra"] = value if not target or rng.random() < .5 else target[rng.choice(sorted(target))]
    elif operation == "add" and isinstance(target, list):
        target.append(value if not target or rng.random() < .5 else rng.choice(target))
    elif operation == "drop" and isinstance(target, list) and target:
        target.pop(rng.randrange(len(target)))
    elif operation == "reverse" and isinstance(target, list) and len(target) > 1:
        target.reverse()
    elif operation == "insert" and isinstance(target, list):
        target.insert(rng.randrange(len(target) + 1), value)
    else:
        return False
    return True


def structured(releases, rng, stride):
    """One alteration of each kind for every record type of a few varied bundles."""
    def richness(item):
        b = json.loads(item[1])
        adoptions = b.get("independence", {}).get("adoptions", {})
        return sum(bool(b.get(k)) for k in RECORDS) + bool(adoptions) + any(
            a["adjudications"] for a in adoptions.values())

    ranked = sorted(releases, key=lambda item: (-richness(item), len(item[1]), item[0]))
    chosen = ranked[:2] + [next(i for i in ranked if json.loads(i[1])[k]) for k in ("partial", "findings")]
    # The last release of each earlier format has a predecessor and a successor decision.
    chosen += [(r["manifest_id"], r["bundle"].encode())
               for path in HISTORICAL for r in json.loads(path.read_text())["releases"][-1:]]
    turn = 0
    for manifest, payload in chosen:
        for path in paths(json.loads(payload)):
            for operation, value in (("delete", None), ("set", None), ("set", "x"), ("set", 3), ("add", "x"),
                                     ("confuse", None)):
                for mode in ("plain", "recommitted", "rechained"):
                    turn += 1
                    if turn % stride:
                        continue
                    yield alter(manifest, payload, [(path, operation, value)], mode, rng)


def fuzzed(releases, rng, count):
    ordered = sorted(releases, key=lambda item: (len(item[1]), item[0]))
    small = ordered[:max(1, len(ordered) * 3 // 4)]
    for _ in range(count):
        manifest, payload = rng.choice(small)
        bundle = json.loads(payload)
        nodes = list(paths(bundle))
        edits = [(rng.choice(nodes), rng.choice(("delete", "set", "set", "add", "drop", "reverse", "insert",
                                                   "confuse")),
                  rng.choice(JUNK)) for _ in range(rng.choice((1, 1, 1, 2, 3)))]
        # Half of the alterations copy a value that occurs elsewhere in the bundle.
        edits = [(p, o, node(bundle, rng.choice(nodes)) if rng.random() < .5 else v) for p, o, v in edits]
        yield alter(manifest, payload, edits, rng.choice(("plain", "recommitted", "rechained", "rechained")), rng)


def alter(manifest, payload, edits, mode, rng):
    original = manifest
    bundle = json.loads(payload)
    for path, operation, value in edits:
        try:
            mutate(bundle, path, operation, json.loads(json.dumps(value)), rng)
        except (KeyError, IndexError, TypeError):
            pass  # an earlier edit removed this node
    try:
        if mode == "recommitted":
            manifest = recommit(bundle)
        elif mode == "rechained":
            bundle, manifest = rechain(bundle, json.loads(payload))
    except (KeyError, TypeError):
        pass
    label = f"{mode} {[(p, o) for p, o, _ in edits]}"
    return label, encoded(bundle), manifest, original, payload


def raw_cases(releases):
    """Byte-level alterations: everything but the canonical encoding is refused."""
    manifest, payload = min(releases, key=lambda item: (len(item[1]), item[0]))
    for label, bad in (("empty", b""), ("truncated", payload[:-1]), ("trailing", payload + b"{}"),
                       ("array", b"[]"), ("text", b'"x"'), ("null", b"null"), ("latin1", b'{"manifest":"\xff"}'),
                       ("wrong id", payload)):
        yield label, bad, "0" * 64 if label == "wrong id" else manifest, manifest, payload
    yield "respaced", json.dumps(json.loads(payload), indent=1).encode(), manifest, manifest, payload
    yield "duplicate key", b'{"profiles":[],' + payload[1:], manifest, manifest, payload
    for label, bad in (("float", payload[:-1] + b',"z":1.5}'), ("surrogate", payload[:-1] + b',"z":"\\ud800"}'),
                       ("bom", b"\xef\xbb\xbf" + payload), ("utf16", payload.decode().encode("utf-16")),
                       ("escaped duplicate", b'{"\\u006danifest":{},' + payload[1:]),
                       ("newline", payload + b"\n"), ("nan", payload[:-1] + b',"z":NaN}'),
                       ("big", payload[:-1] + b',"z":' + b"9" * 5000 + b"}"),
                       ("negative zero", payload[:-1] + b',"z":-0}'),
                       ("deep", payload[:-1] + b',"z":' + b"[" * 100000 + b"]" * 100000 + b"}"),
                       ("oversize", b" " * (MAX_BUNDLE_BYTES + 1))):
        yield label, bad, manifest, manifest, payload
    # One validation order: the whole text is JSON, then its numbers, then its spelling.
    for label, bad in (("float then truncated", b'{"a":1.5,'), ("float then nan", b"[1.5,NaN]"),
                       ("negative zero then float", b"[-0,1.5]"), ("float then trailing", b"[1.5] x"),
                       ("big then truncated", b"[" + b"9" * 30), ("float then bad string", b'{"a":1.5,"b":"\\x"}'),
                       ("discarded float", b'{"a":1.5,"a":1}')):
        yield label, bad, manifest, manifest, payload
    bundle = json.loads(payload)
    bundle["reviews"][bundle["manifest"]["reviews"][0]]["content"] = "é\u2028\x01\""
    bad, expected = rechain(bundle, json.loads(payload))
    yield "non-ascii rechained", encoded(bad), expected, manifest, payload


def differences(before, after):
    """Names of the top-level records whose content differs."""
    try:
        a, b = json.loads(before), json.loads(after)
        return ",".join(sorted(k for k in set(a) | set(b)
                               if (k in a) != (k in b) or encoded(a.get(k)) != encoded(b.get(k))))
    except (ValueError, AttributeError, TypeError):
        return "unreadable"


def compare(binary, cases):
    with ThreadPoolExecutor() as pool:
        def one(case):
            label, payload, manifest = case[:3]
            return case, python_outcome(payload, manifest), go_outcome(binary, payload, manifest)
        cases = iter(cases)
        while batch := list(islice(cases, 500)):  # bounds memory held by results
            yield from pool.map(one, batch)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freely", required=True, help="built freely command")
    parser.add_argument("--bundles", required=True, help="releases exported by Go trace-check")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--fuzz", type=int, default=3000)
    parser.add_argument("--stride", type=int, default=1, help="run every Nth structured alteration")
    args = parser.parse_args()
    binary = str(Path(args.freely).resolve())

    go = {(r["manifest"], r["bundle"].encode()) for r in json.loads(Path(args.bundles).read_text())}
    python = python_releases()
    if not python or go != python:
        raise SystemExit(f"exports differ: {len(python - go)} only in Python, {len(go - python)} only in Go")
    earlier = historical_releases()
    for manifest, payload in sorted(go) + earlier:
        expected = replay_frozen(payload, manifest)
        for command in ([sys.executable, "-B", "-c", REPLAY, manifest], [binary, "replay", "--manifest", manifest]):
            done = subprocess.run(command, input=payload, capture_output=True, cwd=ROOT)
            if done.returncode or done.stdout != expected:
                raise SystemExit(f"fresh-process replay differs for {manifest}: {done.stderr.decode()[:400]}")

    rng = random.Random(args.seed)
    counts, failures, accepted = {}, [], {}

    def cases():
        yield from raw_cases(python)
        yield from structured(python, rng, args.stride)
        yield from fuzzed(python, rng, args.fuzz)
        yield from fuzzed(set(earlier), rng, args.fuzz // 4)

    total = 0
    for (label, payload, manifest, original, before), want, got in compare(binary, cases()):
        total += 1
        # Content the reference accepts altered under the original manifest ID.
        if want[0] == "ok" and manifest == original:
            changed = differences(before, payload)
            # Earlier formats never committed to their profile list, and replay says so.
            if changed == "profiles" and b'"uncommitted_sections":["profiles"]' in want[1]:
                changed = "profiles (uncommitted in this format)"
            if changed:
                accepted.setdefault(changed, set()).add(got[0] if got[0] == "ok" else got[1])
        if want == got:
            kind = "same: " + (want[1] if want[0] == "refused" else want[0])
        else:
            kind = "MISMATCH"
            failures.append((label, manifest, str(want)[:200], str(got)[:200], payload.decode(errors="replace")))
        counts[kind] = counts.get(kind, 0) + 1
    # Under an accepted manifest ID only material reported as unverified may differ.
    for changed, results in accepted.items():
        if changed not in ("supplementary", "profiles (uncommitted in this format)"):
            failures.append(("altered content accepted by both", changed, "ok", "ok", ""))
    print(json.dumps({"kind": "synthetic_conformance_only", "releases": len(go), "seed": args.seed,
                      "earlier_format_releases": len(earlier),
                      "reference_accepts_altered": {k: sorted(v) for k, v in sorted(accepted.items())},
                      "altered_bundles": total, "outcomes": dict(sorted(counts.items())),
                      "mismatches": len(failures)}, indent=1))
    if failures:
        for label, manifest, want, got, payload in failures[:8]:
            print(f"--- {label}\nmanifest {manifest}\nreference {want}\ngo {got}", file=sys.stderr)
        raise SystemExit("replay conformance failed")


if __name__ == "__main__":
    main()
