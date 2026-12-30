# Engineering decision 0002 — Decision lineage, settlement and contextual independence

- Status: the project owner ruled, on December 29, 2026, that the defects below
  are to be corrected and set the independence requirements. The design choices
  in this record are controller and implementer decisions that the owner has not
  yet accepted.
- Scope: Python reference and Go implementation; RFD 0002 §3.3 states the contract.
- Revisit if fixtures or real review show that legitimate work cannot proceed, or
  that two proposals treated as unrelated here need to share obligations.

## Problem

The reference accepted three attacks that the Go port faithfully reproduced:
a renamed proposal started without the earlier escalation or conflict; the author
of an adjudicated scope could overwrite the adjudication alone; and a steward who
wrote an overruled or inherited judgment could adopt. Related defects: a rejected
rendering review reset the history walk so an excluded authority could approve,
an adopting steward could approve renderings under their own adoption, a successor
could be retained while its predecessor's finding still blocked, and a finding
became unresolvable after two successors. All are defects, not behaviour to keep.

## Decision

- **Lineage** is derived, not declared: same profile, source and rule key, plus
  superseded revisions. Only an independent, recorded distinctness determination
  separates two proposals.
- **Settlement** is a record written by scope adjudication and checked at every
  later confirmation, selection and plan. Reopening is a separate authorized act.
- **Participation** is an append-only list of (proposal, actor, kind). One
  `independence` function (Python) / `disqualified` method (Go) reads one table of
  requirement to disqualifying kinds. No other code compares actors to decide
  independence.
- **Rendering independence** follows snapshot ancestry to every decision that ever
  governed the artifact, not a walk from the latest review.
- **Release** re-checks counted and relied-on reviews, and the adopting steward
  and counted source judgments of every governing decision, from the
  participation log as it stood at each act. It freezes that evidence and the
  snapshot history under the manifest; replay derives what governed from that
  history and re-checks it without a ledger.
- **Incomparable materiality judgments** are resolved by a new judgment from the
  independent adjudicator, never below the highest competing tier per artifact,
  also on stale plans and rejected proposals. Without this, such a conflict
  blocked overlapping adoption for good.

## Conformance

Python/Go comparison is against a **corrected** reference. A known defect is fixed
in the reference and covered by an independently written expectation in each
language; it is never pinned as parity. Matching traces show the two agree, not
that either is right.

## Alternatives considered

- **Inherit nothing across refs.** Simple, but a new ref erases any obligation.
- **Inherit with no release path.** Safe, but materially different proposals on a
  rule key would carry each other's findings forever.
- **Author-declared relatedness.** Puts the separation in the hands of the party
  who benefits.
- **Similarity of text or value.** Similarity is not evidence of applicability.
- **Exclude everyone who ever held a role.** Deadlocks unrelated work.
- **Retroactive disqualification of reviews.** Lets a later act invalidate
  releases; left for the owner.

## Limits

- Values are compared ignoring whitespace only. A reworded or re-cased value is
  "different" for distinctness, which therefore relies on the independent
  determiner's judgment.
- Different rule keys, profiles and sources are not linked, even if a proposer
  chose a new rule key for the same subject.
- Distinctness records are permanent. A determination made before the other
  proposal gathers findings separates it from those later findings too, and it
  lifts a settlement lock that reached one proposal only through the other. One
  independent source reviewer is enough for that.
- "Altered" evidence is detectable only against a manifest ID held outside the
  bundle. Replay checks that a bundle is consistent, not that its history happened.
- Participation is keyed by actor ID. No authentication or identity resolution.
- Strict exclusion can exhaust a small pool. It fails closed with no override.
- The release re-check covers only decisions governing a released occurrence. An
  adoption that removed a policy, so that no decision governs the occurrence, is
  not re-checked.
- The read-only fixture Preview does not implement inheritance; it refuses with
  `unsupported_lineage_history`.
- Both implementations compile and replay with these checks. Some tests place
  records past a gate; those are written separately in each language and are not
  compared call by call.
- Replay does not commit to the bundle's profile list, and the reference ignores
  records nothing refers to. See the discrepancies in
  [the handoff](../implementation-v2.md#discrepancies-needing-an-owner-decision).

## Open questions for the owner

None of these is pinned by a test as intended behaviour.

- May a reviewer who judged an occurrence *excluded* from a decision approve a
  rendering of it? No decision has governed it, so nothing currently bars them.
- Should participation recorded after a review ever invalidate an unreleased
  approval? Judgments are currently evaluated as of when they were made.
- Inherited escalations have no release path, including an author's
  `material=True` on a proposal that was rejected.
- An adopting steward may decline a challenge to their own adoption.
- Declining an inquiry, a partial outcome and inquiry custody are checked by role
  only.
- Reopening a settlement on an adopted decision lets a successor reclassify
  without a further adjudication; the steward and reviewer authorization is the
  only control.
