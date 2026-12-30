# Engineering decision 0002 — Decision lineage, settlement and contextual independence

- Status: accepted by project owner as defect corrections, December 29, 2026.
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
- **Release** re-checks counted and relied-on reviews from the participation log
  as it stood at each review, freezes that evidence under the manifest, and replay
  re-checks it without a ledger.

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

- Value equality is an exact string match. A reworded value is "different" for
  distinctness, which therefore relies on the independent determiner's judgment.
- Different rule keys, profiles and sources are not linked, even if a proposer
  chose a new rule key for the same subject.
- Distinctness records are permanent. A determination made before the other
  proposal gathers findings separates it from those later findings too.
- Reopening a settlement on an adopted decision lets a successor reclassify
  without a further adjudication; the steward and reviewer authorization is the
  control.
- An actor who decided an occurrence is *excluded* is not disqualified from
  approving a rendering of it, because no decision has governed it.
- Participation is keyed by actor ID. No authentication or identity resolution.
- Judgments are evaluated as of when they were made. Owner question: should later
  participation ever invalidate an unreleased approval?
- Strict exclusion can exhaust a small pool. It fails closed with no override.
- **Known deadlock.** Two materiality judgments on one plan that each exceed the
  other on a different artifact cannot be adjudicated (neither selection may
  lower a tier), and a third judgment needs a current plan, which a rejected or
  stale plan never is. The conflict then blocks overlapping adoption across the
  lineage; only a materially different, determined-distinct proposal escapes.
  Before this change a new ref escaped it. Candidate fix for the owner: let an
  adjudicator record the per-artifact maximum of the competing judgments.
  Kept as is (fail closed) until decided.
- The read-only fixture Preview does not implement inheritance; it refuses with
  `unsupported_lineage_history`.
- The release compiler and frozen replay are corrected in Python only. The Go port
  is #17 part 3 and must carry these checks and tests.
