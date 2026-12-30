# Freely contributor / agent context

The RFDs are proposals, not scholarly authority or a translation. Read the relevant
RFD in `rfd/`, `LICENSING.md`, `CONTRIBUTING.md` and the current issue/PR before
work. For the native implementation begin with `docs/implementation-v2.md` and
`docs/decisions/0001-go-core-python-reference.md`. Check the actual branch stack;
do not assume proposal acceptance because it is committed or merged.

## Hard boundaries

- Preserve all existing RFD decisions, hypotheses, source rights gates and
  Stage A budgets (15 primary snapshots, 19 optional ceiling). No broad generation,
  actual Scripture draft, source ingestion, provider transfer, embedding or
  public export without the applicable rights and reviewer/protocol prerequisites.
- Agents may propose, not adopt policy or approve Scripture. Exact effective
  scope, qualified authority, independent judgment, review binding and release
  gates are separate. Unknown required scope/rights or unsupported required
  lifecycle operations must fail closed. Never fabricate review or credentials.
- Search and embedding relevance are never evidence of fidelity or authority.
  Preserve source identity, competing analyses, actual exposure and historical
  records; don't treat superseded policy as active.
- Existing Python reference is retained. Go conformance tests compare actual
  Python observations plus independent controls, not just counts. Don't weaken
  the oracle or claim production authority from synthetic tests.
- Use only public-safe synthetic fixtures. Don't commit private research,
  private repo identifiers, personal reviewer data, API credentials or third-party
  corpus artifacts. No backfilling published release IDs.

## Engineering workflow

Keep scoped changes in stacked PRs linked to implementation issues. Update the
coverage table and decisions if behavior changes; no new architecture by accident.
When semantics are unclear, ask, preserve the current conservative gate, and
document the alternative. Keep RFD proposals and implemented guarantees distinct.

```sh
python3 -m unittest discover -s tests -v
go test ./...
go vet ./...
python3 -m prototype.go_conformance | go run ./cmd/freely fixture-check
```

Do not use fixture-run/fixture-check as production authorization. Run site
checks when site or RFD content changes. Start with #17 on top of #16 and proceed in issue order #18–#21. Follow the issue handoff in
`docs/implementation-v2.md`.
