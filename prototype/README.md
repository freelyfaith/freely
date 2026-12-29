# Synthetic decision-lifecycle rehearsal

**Engineering only.** This reference implementation tests a subset of [RFD 0002](../rfd/0002-translation-decisions-authority-and-lifecycle.md) using invented source snapshots, occurrence IDs, rendering labels and simulated review roles. It is not a translation, editorial ruling, corpus, production authorization system or evidence of AI reliability. It uses no models, real translators, source text, external data or third-party dependencies.

From the repository root, Python 3.10+:

```sh
python3 -m unittest discover -s tests -v
python3 -m prototype.demo
```

The demo prints a prospective impact report only. The 1,000 synthetic source IDs are arranged in 250 artifacts for each profile, with 990 included and ten excluded for the primary profile; 248 distinct primary artifacts are affected. The 2 other primary and 250 other-profile artifacts are unaffected. These are constructed counts, not biblical occurrence counts. Reviewer-minute estimates remain unknown.

Tests exercise the simulated Genesis 1:2 decision from initial scope and adoption through independent review, reconsideration, retention or supersession, requalification, stale approval refusal and deterministic historical replay. The divine-name fixture asserts the count distinction and candidate release behavior for equivalent, bounded changed-content and material successors. It also exercises new scope without a prior policy dependency, scope removal, and unaffected other-profile artifacts.

## Coverage and boundaries

| RFD 0002 test | What this slice exercises | Not yet implemented |
| --- | --- | --- |
| T01–T03 | Scoped simulated roles (including agent-as-steward refusal), proposal disposition, partition/unknown scope, expected governance and index digests | Authenticated humans, temporal grants/revocation, durable signed records, qualified evidence/source/rights |
| T04 | Independent rule keys; overlapping same-dimension rules refuse rather than silently take precedence | Explicit refinements and exceptions, typed relation traversal and compatibility adjudication |
| T05–T06, T12 | Separate request, accepted/declined/retained/superseded outcomes, active rule stays effective on request/retain, duplicate rejection, qualified fixture authority | Suspend/withdraw, appeals, human adjudication of real disagreements, persisted question/reopening triggers and blocking-finding workflow |
| T07–T08 | Counterfactual old/new scope, occurrence-to-artifact reverse mapping, deduplicated IDs, conservative minimum tiers, plan-bound materiality, tier downgrade refusal and unchanged-content carry-forward | Real contextual sense confirmation, analysis/notes/alignments/index dependencies, full impact graph, reviewer time estimation, authenticated packet attestations |
| T09–T10 | Qualified fixture review bound to artifact identity and exact resolved rules; refusal of stale/omitted/wrong-profile artifacts; explicit partial scope; immutable historical replay | Actual release authorization, source/rights/analysis review, content and alignment validation, signed manifests and correction/release infrastructure |
| T11 | Synthetic 1,000 source IDs, exact counts, narrowed/new scope, no profile crossover, fresh review of each affected artifact, prior rehearsal bytes stable | Actual divine-name corpus alignment, any substantive policy, full corpus scale or linguistic findings |

The implementation uses frozen dataclasses and deterministic JSON/digests; active governance and candidate bindings are separate. Grants, source IDs, artifacts and reviewer identities are fixtures, not independently authenticated authority. Artifacts describe occurrence coverage; a review contains its fixture content and binding. No semantic check can be inferred from a successful fixture review. Unknown scope and same-rule overlap block; explicit relations and real review criteria remain future work. Non-material carry-forward is conservatively restricted to the immediate verified predecessor; longer change histories require full fixture review. The model is single-process/in-memory with expected-head checks, not a transactional or tamper-resistant event store.

The actual three-passage Stage A scholarly exercise remains the separately bounded plan in RFD 0001. No additional scholarly candidate review is implied by these engineering tests.
