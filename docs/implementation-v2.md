# Go v2 vertical slice — implementation handoff

Status: engineering work in progress. **No actual Bible translation, source
clearance, scholarly approval or AI research result is established.** The
Go implementation is a parallel successor to the existing Python reference.
See [engineering decision 0001](decisions/0001-go-core-python-reference.md),
[RFD 0001](../rfd/0001-open-architecture-for-scripture-translation.md),
[RFD 0002](../rfd/0002-translation-decisions-authority-and-lifecycle.md),
[RFD 0003](../rfd/0003-edition-profiles-and-translation-methodology.md),
[RFD 0004](../rfd/0004-translation-verification-and-qualification.md) and
[RFD 0005](../rfd/0005-scripture-knowledge-model-and-interoperability.md).
Keep their full research and qualification proposals intact.

## Purpose and boundaries

Make one vertical slice inspectable to scholars and collaborators: original
source / evidence -> resolved profile and scoped decisions -> independent
analysis -> candidate -> independent findings -> human packet -> frozen research
draft. In this engineering phase use invented IDs and A/B labels, not Scripture
or actual reviewers. This pipeline does not authorize a named edition. Retain
failure artifacts and questions; no approval through a model, a successful merge,
back-translation agreement or an embedded score.

Eventually export reproducible worked examples as Markdown/JSON and Hugo
HTML, linked from (not replacing or bloating) the founding two-pager. Reuse the
Genesis 1:2, John 1:1 and Isaiah 53:11 fixtures, Stage B Revelation 1:3,
Daniel 7/Matthew 24 and 1 Thessalonians 4:17 challenges, and the synthetic
divine-name stress fixture. Matthew 3 (17 verses) is a **candidate** chapter for
a separate governed chapter exercise; no real draft is authorized here. Stage A
remains three cases, one profile, 15 primary (19 including optional) snapshots;
do not consume that budget on synthetic fixtures, add generation arms or
claim real source/language/readership measurements. Real work depends on #3
(source rights), #4 (review authority/profile/protocol), #5 (Stage A workflow)
and #6 (prior knowledge inventory). No imported English exemplar in source-first
generation; comparisons require rights and occur only after source-first freeze.

## First commit and conformance

`internal/decisions` contains a pure current-snapshot assignment evaluator and
one prospective minimum-tier projection; `cmd/freely` exposes fixture-run and
fixture-check JSON transport (stdin). The inputs are synthetic fixtures exported
from the actual Python reference, including exact source universe, active
snapshot, proposal/scope digests, current scope heads, materiality-history
presence and blockers. It intentionally has no production identity/persistence,
event mutation, provider or release functionality. No API is yet promised
outside this fixture schema.

```sh
python3 -m unittest discover -s tests -v
go test ./...
go vet ./...
python3 -m prototype.go_conformance > /tmp/freely-fixtures.json
go run ./cmd/freely fixture-check < /tmp/freely-fixtures.json
```

The exporter dynamically evaluates 47 cases with the existing Python reference,
including exact occurrence deltas, old/new refs, artifact IDs and minimum tiers,
not just total counts. Four cases explicitly assert fail-closed behavior for
unsupported materiality history, lineage history, settled scope and blocked
preview. Core Go tests have separate
small expected outputs and tamper checks. No fixture approval establishes real
authority. The synthetic snapshot digest and reference-format proposal/scope hashes
match for this restricted encoding; don't claim general canonical JSON or
verification of the event chain. The fixture slice exercises one transition only.
In particular its preview is labeled minimum impact, **not an adoption-ready plan**
and has no approval path.

## Lifecycle ledger, release and replay (#17)

`internal/decisions.Ledger` ports the reference's grants, artifact index,
immutable records, proposal disposition, scope and materiality confirmation and
adjudication, impact planning with inherited materiality, reconsideration,
adoption, exact resolution, blocking findings and their disposition (retained,
withdrawn tombstone, resolved by successor), rendering review bound to the exact
governing decisions, the dependency-history minimum review tier, decision
lineage, scope settlements, distinctness, reconsideration and contextual
independence ([engineering decision 0002](decisions/0002-decision-lineage-and-independence.md),
RFD 0002 §3.3), and partial authorization, release compilation, frozen export
and ledger-free replay (§8). Exported bundles are byte-identical to the
reference's. It is in-memory, unauthenticated and not safe for concurrent use. A
compiled manifest is a synthetic rehearsal record, not a release of anything.
Fixture success is engineering evidence only.

```sh
python3 -m prototype.go_trace_conformance > /tmp/freely-traces.json
go build -o /tmp/freely ./cmd/freely
/tmp/freely trace-check --bundles /tmp/freely-bundles.json < /tmp/freely-traces.json
python3 -m prototype.go_release_conformance --freely /tmp/freely --bundles /tmp/freely-bundles.json
/tmp/freely replay --manifest <manifest id> < bundle.json
```

`replay` takes the bundle on stdin. The expected manifest ID must come from
somewhere other than the bundle.

The trace exporter wraps the Python `Ledger` from outside, runs the existing
unit tests plus adversarial scripts, and records every outermost call: arguments,
result digest or refusal code, and a canonical state digest afterwards. Go must
match every step; no operation is deferred, and a step that is not compared fails
the check. 185 traces pass with none skipped.

Six reference test ledgers cannot be exported and are excluded by pinned name,
so that the set cannot grow unnoticed: four replace a gate on the ledger to prove
the release re-checks it, and two write a review record directly into the ledger.
Neither state can be produced by recorded calls. Go tests reproduce those attacks
by altering its own records, with independently written expectations; they are
not cross-language comparisons. Comparison is against a corrected reference: a
known defect is fixed there and tested with independent expectations, never
pinned as parity.

`go_release_conformance` requires the Go and reference exports to be the same
set of bytes, replays each in a fresh process in the other language, then alters
bundles (structured and seeded random alterations, some re-committed under a new
manifest ID) and requires the same refusal code or output from both replayers.
Go has two refusals of its own, which no bundle either side produces can reach:

- `unreferenced_frozen_dependency`: a record that nothing in the manifest points
  to, or a missing or misshapen map that nothing reads. It runs after every
  reference check.
- `unsupported_fixture_encoding`: floats, unpaired surrogate escapes, a
  byte-order mark or UTF-16/32. It runs first.

Bundle input is otherwise read as the reference reads it. Matching on the altered
bundles tried does not show that the two agree on every possible input.

One deliberate ledger difference: input that the restricted encoding cannot
represent (non-ASCII text) is refused as `unsupported_fixture_encoding`, without
mutation, where the Python model accepts it. It is checked after every reference
gate.

| Acceptance ID | State of Go lifecycle coverage |
| --- | --- |
| T01–T03, T05–T07, T12, T14, T21, T22, T26 | Covered for the operations listed above, by replayed reference traces and Go expectations |
| T04 | Partial: overlap conflicts and independent rule keys are covered. Authorized exceptions and refinements are not implemented; every relation is refused as unsupported |
| T08, T15, T16, T19 | Covered: tiers, carry-forward of unchanged bytes only, escalation, selected-review change after preview, blocked disputes and dependency-specific history |
| T09, T10, T13, T17, T18, T25 | Covered for the synthetic ledger and release: implicit omission, stale approval and binding, missing and extra reviews, exact partial authorization, historical replay, distinct identities and blocked release |
| T11 | Covered for the 1,000-occurrence synthetic cascade, including compilation. No corpus claim |
| T20 | Covered: duplicate occurrence coverage is refused. Explicit reviewed alignment is not implemented |
| T23 | Covered for the 248 targeted and mechanical cases and multiple relevant changes, through release |
| T24 | Covered for both directions of export and replay, alteration and missing dependencies. It is integrity against a manifest ID held elsewhere, not proof the history happened |
| T32–T35 | Covered for ledger operations in Python and Go, with independent expectations. Reader and profile-composition consequences are not exercised |
| T36 | Covered in Python and Go: compile re-checks, frozen evidence and replay. The injected and replaced-gate cases are tested separately in each language |
| T27–T31 | Deferred (#18 onward) |

"Covered" means these synthetic fixtures. It is not authenticated authority,
rights clearance or a qualified release.

## Discrepancies needing an owner decision

The seven lineage, settlement and independence defects previously listed here
were ruled defects and are corrected in the reference and in Go. What remains is
a limit or an open question, not accepted behaviour to preserve; see
[engineering decision 0002](decisions/0002-decision-lineage-and-independence.md).

1. **Excluded occurrences.** May whoever judged an occurrence outside a
   decision's scope approve its rendering? No decision has governed it.
2. **Later participation and unreleased approvals.** A review is judged as of
   when it was made. Should later participation invalidate it before release?
3. **Inherited escalations have no release path,** including an author's
   `material=True` on a rejected proposal.
4. **Own-adoption challenges.** The adopting steward may decline a challenge to
   their own adoption.
5. **Role-only acts.** Declining an inquiry, a partial outcome and inquiry
   custody (and release custody) check roles only.
6. **Reopened settlements on adopted decisions** let a successor reclassify with
   no further adjudication.
7. **Rule-key choice.** Lineage does not cross rule keys, profiles or sources. A
   proposer choosing a new rule key for the same subject starts a new lineage.
8. **Reworded values** are distinct text; separating one still needs an
   independent human determination, which is permanent and can lift a settlement
   lock.

Found while porting replay. The reference is unchanged here; Go refuses with the
codes above where it can.

9. **Unreferenced records.** Reference `replay_frozen` accepts a bundle carrying
   extra proposals, scopes, findings, artifacts, reviews or top-level keys that
   nothing refers to, and one whose unused `findings` map is missing. §8 says to
   reject altered payloads. Should the reference refuse them too?
10. **`profiles` is not committed.** No digest covers the bundle's profile list.
    Both replayers accept one with profiles added or removed, while the released
    profile stays in it.
11. **Replay is not re-qualification.** Replay checks internal consistency and
    the frozen independence evidence. It does not check reviewer grants, the
    custodian, the partial authorization's steward or that declared artifacts
    were the whole index. A forger who can also replace the trusted manifest ID
    can fabricate history.

The fixture Preview refuses lineage history rather than implementing it.

| Fixture slice coverage | Outside the fixture slice |
| --- | --- |
| Exact current assignment, nonapplicability vs unknown, stale head, scope/digest checks, rule-key conflicts, selected scoped blockers | Full authenticated role/grant/event authority, external review recognition, historical selection/replay |
| One prospective transition, old/new confirmed scope union, per-artifact maximum minimum tier including mixed full/mechanical, no profile spillover | Current plan/index identity, independent materiality selections, contested/stale confirmation transitions, inherited escalations across replanning, adoption |
| Fail-closed unsupported materiality history and blocked preview | Requalification across intervening relevant/unrelated changes, correction/negative selection, qualified partial release and frozen replay (ledger only) |
| Deterministic fixture CLI, Python/Go conformance | Corpus ingestion, composition, retrieval, model calls, reader tests, production compiler, rights and actual translation |

## Work packages after this PR

Implement one bounded PR per issue, preserving existing Python tests. Start with [#17](https://github.com/freelyfaith/freely/issues/17) on [PR #16](https://github.com/freelyfaith/freely/pull/16); merge or retarget the stack in order. Use RFD
acceptance IDs as the contract, not a permission to claim they all pass.

1. **[#17 — Complete lifecycle conformance (RFD 0002)](https://github.com/freelyfaith/freely/issues/17):** Port immutable records and
   effective transitions, independent scope/materiality selection and conflict
   adjudication, authenticated fixture actor eligibility, impact exact index and
   inherited materiality, questions/blockers, dependency-specific requalification,
   selected review and partial assembly, frozen export/replay. Close the
   demonstrated gaps incrementally; T01–T26 and an independent small-scope oracle,
   explicit rejection atomicity. Preserve historical bytes and no unrelated
   re-review escalation. Reject unsupported rule relations rather than guessing.
2. **[#18 — Profile composition (RFD 0003)](https://github.com/freelyfaith/freely/issues/18):** Synthetic source/profile dimensions,
   adopted component bindings, exact scope/conflict resolution and lexical
   contextual membership; no unsupported cross-key compatibility or automatic
   imported authority. P01–P10/T27–T31, receiving-profile proof; no production
   edition. Use scope/state contracts from #1, not a competing resolver.
3. **[#19 — Knowledge store and evidence packets (RFD 0005)](https://github.com/freelyfaith/freely/issues/19):** Start with memory/portable
   JSON or SQLite, source/span identity/round trips, typed observations,
   source-specific reference mapping and reverse dependencies; use fabricated
   source snapshots. Deterministic context first; optional search proposes
   candidates only. K01–K14 staged; rights and evidence admission remain separate.
   No existing vector architecture is mandated, no previous results asserted.
4. **[#20 — Verification and research adapter (RFD 0004)](https://github.com/freelyfaith/freely/issues/20):** Exact finding ledger,
   independent observations and exposure, source-first freeze, qualified
   disposition and escalation, candidate/reader qualification dependencies.
   Fixture model adapter only, not live credentials; V01–V14 staged. Adopted
   policies, embeddings, votes and reader preference cannot clear source defects.
5. **[#21 — Research packet and appendix](https://github.com/freelyfaith/freely/issues/21):** Deterministic synthetic report compiler,
   snapshot identity, negative outcomes and scope/research labels; link separately
   from two-pager. Build fixture cases listed above without biblical renderings.
   Add portable HTML/JSON/Markdown export, no qualified release/real draft fallback.
   Test exact stable output and loadable site plus future reader review protocol.
6. **Real source/reviewer gate (existing #3–#6):** Once actual operation-specific
   rights, qualified reviewers who consent, time and agreed pilot objectives
   are established, decide on the primary Stage A exercise and optional chapter
   budget. This needs a separate authorization, not completion of steps 1–5.

When planning a PR, record the exact RFD/issue/acceptance tests exercised, known
limitations, applicable rights and decision dependencies, and PR stack base. If
the RFD and current fixture differ, record the discrepancy and ask for a
decision; do not silently change the oracle. Keep fixtures, real drafts and
qualified releases explicitly distinct.

## Proposed module boundaries

`internal/decisions` holds one authority/effectivity contract. Future
`internal/profiles`, `internal/corpus`, `internal/knowledge`,
`internal/evidence`, `internal/retrieval`, `internal/verification`,
`internal/review`, `internal/rights`, `internal/generation` and
`internal/compiler` packages consume exact typed records rather than creating
parallel authorities. Keep implementation-driven objectives and tests; add no
empty packages or infrastructure simply to satisfy this list. Python remains
useful for independent reference experiments, embedding/graph and statistical
research; common interchange must be explicit and independently validated.
