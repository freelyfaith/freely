# Engineering decision 0003 — Release closure, profile commitment and formats

- Status: the project owner ruled, on December 29, 2026, that unreferenced
  records and an uncommitted profile list are defects, and required strict
  closure, a manifest committing to exact profile revisions, separate integrity,
  authenticity and approval claims, and preserved historical releases. On
  December 30, 2026 the owner required evidence of reviewer authority as held at
  each counted judgment, four distinct profile and rendering identities, and that
  this format be finished for synthetic testing only. The design choices below
  are implementer decisions that the owner has not yet accepted.
- Scope: Python reference and Go implementation; RFD 0002 §8.1 states the contract.
- Revisit when RFD 0003 profile compositions, signatures or a frozen artifact
  index are implemented.

## Problem

Both replayers accepted a bundle whose profile list had been altered, and the
reference accepted records nothing referred to. An independent review then found
that reading untrusted JSON with a dynamic language's coercions let the two
implementations disagree (a number and a boolean as the same actor; a mapping as
a disposition), that repeated keys hid records under an unchanged manifest ID,
and that lower-tier reviews and partial authorizations were barely checked.

## Decision

- **Format 3** adds `format` and `profiles` (every profile name with a revision
  digest) to the manifest, and the bundle's `profiles` section holds the records.
- **A profile revision** is a digest of the profile's name, sources, authority
  grants and effective decisions in the released snapshot. Nothing earlier in the
  prototype identified a revision; profiles were names derived from grants. This
  is a stand-in, not an RFD 0003 composition. A grant change on any profile,
  including one with no release, changes the release identity.
- **Closure** is exact key sets for every record and every map, in the bundle and
  in the participation evidence. `supplementary` is the only designated section
  outside it.
- **Strict reading** happens before interpretation: canonical bytes, fixed field
  sets and exact types, integers up to 2^53, at most 32 levels and 8 MiB. There
  is no refusal that only one implementation has.
- **Formats** are told apart by the manifest's field set:

  | Format | Exported by | Manifest adds | Replay reports independence | Profile revisions |
  | --- | --- | --- | --- | --- |
  | 1 | `965617d` (`main`, PR #16) | — | `not_recorded` | `not_committed` |
  | 2a | `5526b67` (intermediate commit) | `independence` | `rendering_reviews_only` | `not_committed` |
  | 2 | `cf4aa63` onwards | `independence` | `rechecked` | `not_committed` |
  | 3 | current | `format`, `profiles` | `rechecked_with_recorded_block_acts` | `committed` |

  `tests/fixtures/releases/` holds releases exported by the named code. Only
  format 3 is compiled.

## A second review: what the evidence itself proves

A further review found that the independence re-check believed a review about
which snapshot it was made at, looked only at decisions still in force, and
trusted evidence records it never compared with their own digests. RFD 0002 §8.1
now states the checks. Implementation choices:

- A review's exclusions are taken from its snapshot's history. Its position is
  confined between the adoptions before and after that snapshot.
- The lower-tier check counts recorded changes only, so it is a lower bound on
  what qualification required.
- Validation order is size, UTF-8 and depth, JSON syntax, numbers (including any
  a repeated key discards), then canonical spelling.
- Partial releases report `recorded_not_verified` for `partial.index` and
  `partial.omitted`. It is an addition to replay output, also for earlier formats.

## A third review: one history validator

Separate checks for separate forgeries left gaps between them: a repeated
`adopted` entry, a log ordered differently from the chain, a decision in force
with no adoption, and plan and materiality fields nobody compared. Compilation
and replay now run one validator that states the invariants of a genuine history
(RFD 0002 §8.1). Choices:

- Adoptions that changed what governs a released occurrence are re-checked,
  including removals, and so are withdrawals. (Now all are; see below.)
- A withdrawal's independence is checked at the first log entry for that actor,
  decision and kind. The log records an entry once, so this can only be earlier,
  and therefore never stricter, than the live check.
- Format 2a has no adoptions to order, so it gets the log rules and the checks
  its governed sets support.
- The log is indexed once, so re-checking adjudications no longer reads it again
  for each entry.

## A fourth review: agreement between records

The invariants above still named what earlier forgeries had broken. New ones
passed: a deleted ancestor, a missing or misplaced log entry, a block lifted
by its reporter, a plan that misstated its artifacts or the review it replaced.
The validator is now organized by record: for each one, every other record the
same act wrote or read, all compared (RFD 0002 §8.1). Choices:

- **Every adoption and lift is re-checked**, not only those that touched a
  released occurrence. The lifecycle could not have written the others either.
- **A lifting steward is also checked against the chain.** The log keeps the first
  of identical entries and may end before the last act, so it could not show that
  a steward had reported the finding, or taken part in another on the same
  decision. The chain can. Where a finding fits several decisions, it bars a
  steward only if all of them are in the lineage; anything more would refuse
  genuine releases.
- **A full release leaves out no artifact a plan names** on its profile and source.
  Dropping a partial authorization would otherwise hide the omission.
- **A released artifact may be missing from an earlier plan** if it was registered
  later. The review had proposed refusing every such omission; that would refuse
  genuine releases. An omission is refused once a review or an earlier plan shows
  the artifact was registered.
- **A lifted finding's decision is inferred**, because the bundle carries only
  findings still in force. Any decision that fits is enough. (Format 2 only; see
  below.)
- **Entries absent after the last counted position are allowed.** Exports are cut
  there, and earlier releases must still replay.
- Earlier releases must still replay. All those made by each earlier commit's own
  tests, and by random workflows run on each earlier version, do.
- `tests/fixtures/releases/forged-histories.json` holds the altered bundles. The
  Python tests build them and check the file; the Go tests read it.

## Late lifts, authority and identities

- **Equal values are inseparable.** Where the log ends before a lift, a distinction
  made since might not show, so the validator had let a steward's part in any
  sibling pass. A distinction between equal values is always refused, so for those
  siblings it no longer does.
- **Block acts are recorded, not inferred.** The evidence section `blocks` holds the
  log position of every block act and every finding no longer in force; the log now
  runs to the last such act. Replay judges a lift exactly as the live gate did. The
  cost is a second set of block rules, since format 2 still needs the inference.
- **A block act's entries stand at its position.** Identical entries are logged once,
  so an act that repeats one must follow the act that wrote it. Otherwise a lift
  could claim to have been made after a distinction recorded later.
- **A finding is identified by its digest**, which the chain already named, so its
  target needs no separate commitment.
- **Grants are frozen per judgment**, not looked up in the profile record, which
  holds the appointments at release. The evidence section `authority` lists the
  grants, one for each log entry and one for each person behind a counted record.
  The ledger has no operation that changes an appointment, so tests replace its
  grant table directly.
- **The custodian** is compared with the released profile's record, because custody
  is exercised on that snapshot.
- **The four identities** are reported by replay from what the manifest already
  commits to. The dependency digest is the binding each review carries; the
  rendering revision is the digest of the artifact digest and content.
- **Format 3 gained the `authority` and `blocks` sections.** Bundles that unmerged
  commits of this change exported as format 3 without them are refused. None was released, and no
  fixture holds one. Formats 1, 2a and 2 replay as before, byte for byte.

## Alternatives considered

- **Refuse earlier formats.** The previous code did this to format 1; valid
  history would be unreconstructable.
- **Upgrade old bundles.** It would assert commitments nobody made.
- **Commit to profile names only.** A name does not identify a revision.
- **Freeze the artifact index** to verify partial omissions. It puts unreleased
  artifacts in every bundle; deferred.
- **Ignore unknown records.** An ignored record can be read by someone as approved.

## Limits

- No signatures or authenticated identity. Integrity is relative to a manifest ID
  held elsewhere.
- The recorded grants are the ledger's word. They are not authenticated, and
  nothing in a bundle shows when one was given. Formats 1, 2a and 2 record none.
  Fixture grants suffice for synthetic exercises only. No non-synthetic release is
  permitted before [#25](https://github.com/freelyfaith/freely/issues/25),
  which requires deterministic operation-log replay, a versioned release format and
  independently trustworthy authority and authenticity evidence.
- A partial authorization's omitted artifact IDs and dependency index are
  committed but cannot be recomputed; replay says so.
- A consistent fabricated history is undetectable without authentication.
  Someone who rewrites the bundle and its trusted manifest ID can move a review
  to an earlier snapshot and position that would also have been genuine, rename a
  participant everywhere, or leave out an act no other record requires.
  Signatures or an authenticated log are needed to exclude that.
- The rules are written by hand from the lifecycle's gates. Nothing proves the
  list complete, and a new gate or record needs its rule added here as well.
- In format 3, two acts with no counted record between them can be swapped in the
  log by someone who controls the trusted manifest ID, such as a steward's part in a
  sibling and a later lift. The bundle is then the one a ledger would have exported
  for that order, so replay cannot refuse it without refusing genuine releases.
- In format 2, a block raised and lifted between a review and its predecessor leaves
  no finding in the bundle. Replay sees that it required a full review only where the
  scopes it can lie in settle whether it touched the artifact.
- Retention, reopening and determination entries, and participation in proposals
  never adopted, have no other record in the bundle. Their order and independence
  are checked, but leaving one out is not detectable (a determination must leave
  its plan's count too). A reopening reviewer's rejected position is not recorded.
- In format 2 a lifted finding is not in the bundle, so which decision it concerned is known
  only where one decision fits. A steward's earlier part in it can go unseen, as
  can any part logged after the last counted position.
- A plan's index, scope authority, inherited materiality and determination IDs
  are digests of records the bundle does not carry, and are not checked.
- Format 2a compared distinguished values without ignoring spacing. A 2a history
  that distinguished two values differing only in spacing would be refused; no
  such release is known.
- Formats 1 and 2a record no materiality, so their review tiers are not compared
  with it. A format 2a governed set is recorded, not derived, except for
  what still governs in the release snapshot.
- Format 1 and 2a releases keep what they lack: format 1 records no participation
  evidence, so a lower-tier review's predecessor is named but not checked; 2a
  records nothing about adoptions. Earlier formats do not commit to their profile
  list.
- Earlier formats are now read as strictly as format 3. Genuine exports are
  canonical; a re-serialized copy is refused.
- Size and depth bounds are fixture engineering limits, not a production design.
  Work over long snapshot histories is not linear.
