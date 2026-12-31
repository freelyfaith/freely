---
rfd: "0002"
title: Translation Decisions, Authority, and Lifecycle
status: Discussion
revision: "0.6"
project: Freely
url: "/rfd/0002/"
date: 2026-12-29
---

# RFD 0002 — Translation Decisions, Authority, and Lifecycle

**A proposed executable contract for applying, questioning, changing and requalifying translation decisions.**

| Field | Value |
| --- | --- |
| Status | Request for Discussion |
| Revision | 0.6 |
| Depends on | [RFD 0001 — An Open Architecture for Scripture Translation](/rfd/0001/), especially §§3.3, 4, 5.2–5.3, 7–10 |
| Decision sought | Authorize a bounded engineering rehearsal of the lifecycle, subject to eventual scholarly and governance approval |
| Scope | Shared evidence, edition-specific translation decisions, applicability, review, dependency impact and release integrity |

> This RFD proposes a workflow, not a ratified editorial policy or a decision about the meaning of a passage. Every actor, approval, source ID, scope set, rendering label and impact count in the worked examples is hypothetical or constructed for testing. No scholar or tradition is represented by the examples.

## 1. The problem and operating principles

A translation is the product of successive acts of judgment. A glossary captures preferred terms, but not necessarily the reason, authority, scope, admissible alternatives, exceptions, history or downstream consequences of a judgment. Requiring every future contributor to reconstruct those judgments from English text, correspondence, prompts or model weights loses the institutional understanding that made them possible.

Freely proposes that a translation decision be an attributable, versioned commitment. It can be discovered before work begins, applied only within its scope, questioned in light of evidence and reconsidered without silently rewriting earlier editions. An AI agent can retrieve evidence, propose applicability, draft a change, identify a conflict or raise a question. It cannot grant authority or approve Scripture.

Establish four different facts: (1) what evidence and analyses are available and their review status; (2) what policy currently governs a particular assignment; (3) whether exact proposed text satisfies its source and governing policy; and (4) whether independently qualified artifacts may be compiled and released together. Neither agreement across models, high embedding similarity, adoption of a policy nor a merged pull request establishes all four. The goal is accountable scholarly work, not a computational replacement for it.

Start with a deterministic evaluator, immutable records and ordinary review packets. No graph database, hosted AI service, production identity system, vector index or new review application is necessary to prototype the lifecycle.

## 2. Roles and the initial authority boundary

The eventual governance charter must define appointments, qualifications, conflicts of interest, appeal and removal. The following is a proposed bootstrap for Stage A, not an appointment of actual reviewers:

| Role | May do | May not do by virtue of this role |
| --- | --- | --- |
| Project convenor | Invite consenting reviewers, record provisional scoped appointments with qualifications, coordinate logistics | Ratify linguistic analysis or an edition policy because they founded or maintain the project |
| Source / linguistic reviewer | Confirm spans, analyses, admissible alternatives, materiality and applicability within demonstrated expertise | Dictate an unrelated edition's editorial preference or release an edition |
| Edition steward | Adopt, retain, supersede or withdraw decisions within granted scope; authorize impact disposition | Make unsupported readings admissible by policy; bypass required independent scholarly review |
| Translation contributor, human or agent | Propose analyses, decisions, renderings, evidence, questions and corrections | Grant themselves authority or adopt a policy or approve a rendering as an agent |
| Rendering reviewer, qualified human | Judge exact candidate text, alignment and governing dependencies | Treat an adopted policy or generic assent as rendering approval |
| Release custodian | Assemble and verify a manifest and authorize publication after all required approvals and rights checks | Override a blocking finding or missing review |
| Record custodian | Record externally received review with authenticated reviewer confirmation of the packet | Impersonate the reviewer or convert silence into approval |

A provisional appointment has an immutable ID, appointing authority, person ID, role, profile/language/source or passage scope, consent and qualification reference, effective interval and revocation record. The founder may convene and provisionally appoint consenting qualified participants; ownership does not grant scholarly authority. Agents are identified separately from humans. Roles may overlap where appropriate, but materially contested decisions and independent source/rendering reviews require the separate qualified reviewers established in RFD 0001. A grant limitation cannot be bypassed by changing labels.

Check actor identity, active grant and scope at each disposition. Revocation blocks future acts; it does not silently erase historical facts or approvals. Open a correction inquiry if a prior act was invalid. Stage A uses simulated identities until qualified people consent; fixture grants are not recognized outside the rehearsal.

## 3. Records and identity

Each record has a stable logical ID; changed payloads get immutable revisions. For the prototype use canonical UTF-8 JSON with sorted keys, explicit canonical list ordering, no ambiguous numeric representations and SHA-256 over the payload. Distinguish logical identity, revision reference and digest. An approval references the exact digest and dependencies, never merely a mutable branch or ID. Evidence links include pinned source snapshot and span.

| Record | Required fields beyond ID/revision/digest |
| --- | --- |
| AuthorityGrant | Actor, role, scope, issuer, grant/revocation events, qualification/consent reference |
| SourceSnapshot / Occurrence | Source identity/digest, span/token ID and offsets, reference mapping, rights |
| Analysis | Source spans, observations, contextual claim, evidence, alternatives, uncertainty, qualified review state |
| DecisionProposal | Profile, rule key, required/permitted action, rationale, evidence/analysis refs, scope claim, relation refs, exceptions, reopening conditions, author |
| ApplicabilityManifest | Proposal revision, profile, source snapshot, declared universe, retrieval/query method, included/excluded/unresolved occurrence IDs with reasons and qualified confirmer |
| ImpactPlan | Base governance snapshot, exact proposal/scope, old/new resolved refs per occurrence, affected artifact IDs and paths, tiers, unknowns, reviewer estimate, proposed effective boundary |
| PolicyDecision / GovernanceSnapshot | Adopted proposal/scope/plan; steward disposition, required source reviews; predecessor and immutable active revision set |
| Question / Reconsideration | Subject revision, passage, evidence and alleged condition/conflict, reporter, responsible authority, disposition, exact retained/superseded reference |
| Rendering / Review | Source/analysis/alignment refs, actual text/artifact digest, profile, applicable decision refs, review disposition, actor/grant/evidence, exact dependency manifest |
| Requalification / ReleaseManifest | Artifact and old/new dependency bindings, impact disposition, checks and fresh human approval or explicit carry-forward, declared scope and frozen object digests |

**Identity is transitive.** A logical revision label such as D@1 can be reused in an independently assembled ledger; it is not a content address. The governance snapshot must commit to exact proposal payload digests, confirmed scope digests, source identity and effective suspension/withdrawal records. A rendering binding commits to its actual source/alignment and applicable exact decision/scope digests, not only labels or the global head. Release manifests commit to the selected rendering revision, exact review and frozen dependencies. Two materially different payloads must not produce identical downstream identities merely because their labels coincide. Keep provenance of the authorized acts separate from the effective set; an identical effective policy need not invalidate unrelated renderings.

Use a separate rule key for each policy dimension (e.g. divine-name convention, textual-base policy, capitalization). A rendering can depend on several rules. A policy proposition and its rationale are distinct fields; searching the rationale cannot create a new rule. Refines, excepts, conflicts and supersedes are explicit revision-bound relationships, not vector similarity or prompt order.

Illustrative transition event (references must be digest-bound in operational records):

```yaml
event_id: event.fixture.001
expected_governance: g.fixture.0
type: adopt_policy
actor: fixture.steward
grant: fixture.grant.steward@1
proposal: decision.fixture.gen-1-2@1
applicability: scope.fixture.gen-1-2@1
impact: impact.fixture.gen-1-2@1
scholarly_reviews: [review.fixture.scope@1, review.fixture.materiality@1]
resulting_governance: g.fixture.1
```

Persist authorized transitions append-only, with expected-head checks; atomically advance the effective snapshot only after validation. Concurrent proposals evaluated against a different head require recomputation, not silent last-writer-wins. Timestamps are audit context, not priority.

### 3.1 Effective authority, not record recency

A valid historical record is not necessarily governing. Maintain explicit effective selections and challenge states for scope confirmations, materiality judgments, rendering reviews and adopted policies. Every replacement references the exact record(s) it supersedes and requires the responsible qualified authority, with an expected-current-record check. A reviewer may explicitly revise their own uncontested judgment; a competing qualified confirmation opens a conflict, rather than silently replacing it. Adjudicate the exact set of competing records with an independent qualified reviewer and a recorded rationale. Reject stale replacements and selections made against a changed conflict set. An unresolved scope or materiality dispute blocks adoption; a qualified escalation cannot be evaded by selecting an earlier judgment. Materiality cannot fall below the computed minimum; unresolved competing requirements must be treated conservatively. Recomputing a stale plan for the same proposal carries forward qualified escalations for still-affected artifacts and cannot erase a prior unresolved materiality conflict; §3.3 extends both obligations across re-proposals and successor revisions. The fixture permits independent adjudication of the exact historical conflict without making its old plan adoptable; lowering an inherited escalation requires a separately justified future procedure, not mere replanning.

Expose current, historical, superseded, challenged, blocked and unauthorized records distinctly in retrieval and review packets. An ordinary reconsideration does not deactivate an adopted policy. A qualified blocking finding is a separate effective constraint on affected new work and release, visible to the resolver; preserve history. The scope of a block must be explicit. A current assignment requires the current snapshot; historical inspection may explicitly request an older snapshot. Unknown profile/source/required scope is not a valid empty result. Neither newest timestamp nor similarity nor an agent's preference determines authority.

### 3.2 Composed profiles and separate obligations

The profile contract (planned RFD 0003) permits a named edition to compose explicitly pinned source/canon policies, tradition commitments, translation methodology and target-language/register requirements. These are descriptions of independent dimensions, not new authority roles or automatic inheritance. Each profile has an exact composition revision, applicable source and occurrence universe and adopted binding of decision revisions; record the component origins, grant/selection evidence, requirements and conflicts. Adoption of a component elsewhere, even by another qualified steward, is not adoption in this profile. A profile steward may select approved components only within granted scope; cannot waive source admissibility, required review, rights or non-exceptable requirements by naming a different register.

Resolve the union of applicable obligations across rule keys and dimensions before drafting. A register preference cannot override an incompatible source or tradition commitment; neither a dimension label, import order nor a declared parent is precedence proof. Different rule keys can still constrain the same expression incompatibly. Record conflicts explicitly, require compatible disposition or authorized relation and block unresolved material conflicts; do not weaken one rule to satisfy another. Exact source, senses, profile composition and scope-confirmation dependencies participate in the binding; explicit no-applicable-policy is distinct from unknown required membership. A profile selection is governed and reviewed using the existing lifecycle, with an impact plan for actual changed obligations and evidence; new display metadata alone is not grounds to make unrelated rendering approvals stale. An unchanged shared text may be considered for reuse, but requires an eligible review binding or independently authorized carry-forward for the receiving profile. No automatic cross-profile approval.

### 3.3 Decision lineage, settled scope and independence

A new record, a new ref or a new revision is not a clean slate. Three invariants follow.

**Applicable lineage.** The lineage of proposal *p* is every other proposal with the same profile, source and rule key, plus what *p* supersedes. Applicability is the default: unknown applicability is not non-applicability. Ref, rationale, author and material flag never separate two proposals, and a different rule key, profile or source never joins them. Items bind only where their occurrences or artifacts overlap *p*. Only a recorded **distinctness determination** separates two proposals: a qualified human source reviewer, with a reason, who is neither an author nor a participant on either side (including restatements of either value). Values are compared ignoring leading, trailing and repeated whitespace, but not case. It is refused for values equal under that comparison and for a proposal and anything it supersedes. It is immutable, appears in impact reports, is part of plan identity and invalidates plans computed without it. It also lifts any settlement lock that reached one of the two proposals only through the other, so the record of a single independent source reviewer is enough to do that.

**Survival.** From lineage members that have not taken effect (proposed, deferred or rejected), a plan inherits every confirmed materiality tier on overlapping artifacts, including replaced and overruled judgments, and any author-set material flag (unless that member's current scope excludes the occurrence). Adoption is refused while such a member holds an overlapping competing materiality or scope conflict. Preview is refused while a member's current scope leaves unresolved an occurrence that *p* includes or changes. Rejecting or deferring a proposal clears nothing; scope confirmation and both adjudications remain possible on a rejected proposal, as evidence only, so a conflict there cannot deadlock the lineage. An adopted member's judgments were consumed by its own transition. Blocking findings already bind by occurrence; a successor cannot be retained while a finding on an earlier revision still fences its scope, and any later revision in the chain that covers the finding can resolve it.

**Settled scope.** Adjudicating a scope conflict records a settlement: the occurrences on which the competing records differed, the chosen classification, the competing reviewers and the adjudicator. No later confirmation, replacement, selection or plan, on that proposal or its lineage and by any reviewer, may reclassify a settled occurrence. Other occurrences remain freely revisable. Reconsideration is a separate authorized act by a human steward and a distinct human source reviewer who is not an author and held no rejected position. It lifts that one lock and, while the proposal has not taken effect, restores the competing records as an open conflict needing a fresh independent adjudication. History is retained. Materiality has no equivalent reversal path: no selection, replacement or new ref may fall below a judgment that still binds. Competing judgments can each exceed the other on a different artifact, so that selecting either would lower a tier. The independent adjudicator may then record a new judgment over the exact competing set, covering the plan's affected artifacts with no tier below the highest competing tier for that artifact. This stays possible on a stale plan or a rejected proposal, as evidence only.

**Independence is contextual.** Holding a role makes an actor *eligible to contribute* a judgment: confirm scope or materiality, raise a finding, record an observation, or reject, defer or request changes to a rendering. Whether that actor is *eligible to satisfy an independent verification requirement* depends on the actor, the judgment, its applicable lineage and the requirement. Participation is derived from all retained records, never only the latest: authorship, scope confirmation, materiality judgment (including replaced, competing, overruled and carried forward), adjudication, distinctness determination, settlement reopening, block report, block disposition, adoption and retention. Source participation means all of these except the steward's own acts of adopting, retaining, disposing a block and authorizing a reopening.

| Requirement | Disqualified in the applicable lineage |
| --- | --- |
| Adopting steward | Any source participation |
| Scope and materiality judgments counted toward adoption | The author, unless an independent adjudicator selected that exact record |
| Scope or materiality adjudicator | Any source participation |
| Rendering approval | Any participation, including adoption and retention, over every decision that has ever governed the artifact's occurrences in that profile and source |
| Retention reviewer | Authors and adopting stewards; also the disposing steward |
| Retaining steward and block-disposing steward | Any source participation |
| Block-resolution reviewer | Authors; also the reporter and the disposing steward |
| Distinctness determiner | Any participation (other than earlier determinations) on either proposal or its restatements |
| Settlement reopening reviewer | Authors; also holders of a rejected position and the authorizing steward |

Unrelated decisions, other profiles and proposals determined distinct contribute no exclusion. Rejecting one revision does not by itself exclude anyone from approving a corrected one, and it never restores independence that was already lost. Release assembly re-checks the independence of every counted rendering review and of each predecessor review a lower tier relies on, in that predecessor's own context. For every adoption in the release's history it also re-checks the adopting steward and the counted scope and materiality judgments (or the adjudicator whose selection made them count), as of the adoption; for every block lifted and every decision withdrawn, the disposing steward and the block-resolution reviewer, including that neither reported the finding, as far as the frozen evidence shows what each had done before; and for every logged retention, reopening and distinctness determination, its actors. It does not take the earlier gate's word for any of them. Rejection and deferral are not recorded as participation and are not re-checked, and a reopening reviewer's rejected position is not recorded in the evidence. §8.1 states what the frozen evidence must show and what it cannot. Current provisional behaviour, awaiting an owner decision: a judgment is evaluated as of when it was made, so participation recorded afterwards does not retroactively disqualify it.

Conservative exclusion can leave a small reviewer pool with nobody eligible. The result is a recorded stop: appoint another qualified reviewer. Independence is never waived to make progress.

## 4. Lifecycle and transitions

### 4.1 Policy decisions

A reconsideration request is a separate object. An accepted request is not a new active policy revision. Distinguish the proposal's disposition from effective governance state.

| State | Command / preconditions | Outcome | Authority |
| --- | --- | --- | --- |
| Proposed | Revise exact payload | New proposed revision; retain prior immutable proposal | Contributor |
| Proposed / deferred | Reject or defer with reason | Not governing | Scoped steward |
| Proposed / deferred | Adopt exact proposal, confirmed applicability, required source review and current impact plan | Adopted in new governance snapshot; now effective for new work | Scoped steward |
| Adopted | Request reconsideration citing evidence/condition | Open request; decision unchanged | Identified contributor |
| Open request | Accept or decline with reason | Accepted for inquiry / declined; decision unchanged | Scoped steward |
| Accepted inquiry | Retain following required review | Record retained outcome against active revision; no new governance snapshot | Scoped steward with required qualified review |
| Accepted inquiry | Supersede by adopting reviewed successor | Atomically close inquiry and replace prior effective revision; preserve history | Scoped steward with required qualified review |
| Adopted | Suspend affected scope for blocking concern or withdraw through review | Affected work blocked until valid successor or authorized resolution; no automatic fallback | Scoped steward with required qualified review |

A rejected/deferred proposal is not an instruction. A retained outcome cannot reactivate an inactive revision. Withdrawal or suspension must not silently fall back to another rule. A material finding can block affected new work/release even while a prior decision remains historically visible or effective for unaffected work. Public correction/withdrawal procedures remain those of RFD 0001 §8; previous immutable artifacts are never overwritten.

### 4.2 Analyses and renderings have independent lifecycles

An analysis is proposed, accepted within evidence limits, challenged, superseded or rejected by the appropriate source reviewer. Competing admissible analyses may coexist. An edition steward can select within admissible evidence, not make an analysis true by adoption.

A rendering is an exact proposed artifact. Qualified reviews may request changes, reject, defer or approve that revision. Corrections create a new revision. Valid current approvals make a rendering eligible for release verification, not automatically published. A material dependency change marks the current binding stale; historical approval remains attributable to the earlier binding. Reviewed rendering text does not become a broader rule.

A rendering slot may have multiple proposed candidates, but compilation selects one exact currently qualified rendering revision per slot. Record the selected review and any correction/rejection/defer/request-changes disposition explicitly, with an expected prior review. A later correction or negative disposition does not delete historical approval; it makes the affected prior selection ineligible for current release. Do not silently choose a different candidate, and do not interpret a review of one revision as an approval of another. A full review of a replacement is allowed, but lower-tier carry-forward must trace an eligible prior approval and accepted impact history.

Model findings and retrieval results retain provenance and never transition into human states through repetition or voting.

## 5. Applicability: from relevance to governing scope

The unit of scope is a profile, source snapshot and source occurrence. A rule may specify a contextual sense, literary form, textual tradition or passage set, but this description is not itself executable proof of applicability.

1. Declare the universe (source snapshot, relevant token/reference universe, profile and coverage limits).
2. Propose occurrence IDs by exact lexical/morphological query, reference set or recorded retrieval method. Semantic neighbors may expand the candidate set; embeddings are discovery only.
3. A qualified human checks context and evidence, records included, excluded and unresolved occurrences, and confirms coverage or documents incompleteness. Freeze the manifest.
4. Bind the exact manifest on adoption. A new source snapshot, revised analysis or newly discovered candidate requires updated review, not inheritance by verse label or vector.
5. Resolve by exact profile, source identity, occurrence and rule key, then explicit relations. No result may mean no policy applies; unknown required scope or conflict means blocked, not permission to invent a rule.

A confirmer can validate a context-independent set using a reproducible exhaustive predicate and adjudicate exceptions. A contextual sense requires qualified occurrence classification. Preserve coverage and exclusions.

Two policies governing the same dimension in overlapping scope require an authorized explicit refinement, exception or documented compatible disposition. Narrowness is not automatically priority. A refinement or exception must target an active revision, stay within its confirmed scope, satisfy the responsible authority and preserve non-exceptable constraints. Reject cycles, dangling or stale relation refs, unauthorized exceptions and unresolved material conflicts. Another edition's rule is never a fallback.

```text
resolve(governance_snapshot, profile, source_snapshot, occurrence, rule_key)
  -> resolved(exact decision refs, scope proof) | no_applicable_policy | blocked(reasons)
```

No applicable policy is not rendering approval. Obtain the full applicable revision set across occurrences before drafting. Previous rejected proposals, expired authority, other profiles and historical decisions remain inspectable but non-governing.

### 5.1 Contextual lexical policies and imports

A lexical decision includes lemma/source identity, contextual sense or construction criteria, applicable profile/source universe, rationale, approved exceptions and an exact confirmed occurrence partition. A glossary with aggregate counts, a surface-form match or a nearest-neighbor result does not provide those partitions or prove semantic equivalence. Propose a set through lexical, structural or semantic discovery, freeze the qualified included/excluded/unresolved set, and keep independent sense analysis and policy selection as separate records. Reconsider sense assignments when new evidence meets a reopening condition. A changed sense classification can alter effective applicability even when the lexical rule text is unchanged; require the same exact impact and qualified re-review contract. Reject a previously excluded sense that is silently reintroduced by retrieval.

An external translation project's charter, glossary locks or audit dispositions can enter a distinct evidence namespace with attribution and rights constraints. Map to proposals with exact source pointers, completeness/unknowns and candidate scopes, not to active policies or rendering approvals. A qualified confirmer and receiving authorized steward must establish current applicability and adoption; imported reviewer claims require independently established identity, scope, competence, exact binding and consent before any recognized approval. Retain external project autonomy; local decisions do not mutate the external history. Verification findings and reader observations follow the same division between a claim, qualified disposition and effective constraint; no external audit label or reader preference can clear a material blocker.

## 6. Questions, disagreement and deadlock

Attach one durable question to the affected passage, analysis or decision revision, not to an inbox message alone. Include exact observation and evidence, apparently applicable rule, why scope/conflict/evidence/reopening is at issue, materiality, affected scope and responsible authority. A human may clarify applicability, retain, admit competing analyses, adopt a scoped exception, propose a replacement, reject an unsupported challenge or defer. Each outcome records rationale and authority; future work retrieves it in context and notices reopening conditions.

Distinct observations on the same subject must be preserved under the same inquiry or explicitly related inquiries; deduplicate only identical attributed evidence, not merely a shared target. A qualified reviewer can raise an explicit blocking finding on exact active scope, independent of the ordinary inquiry state. The steward with independent qualified review can suspend, resolve/retain, supersede or withdraw; a withdrawal preserves a blocking tombstone until a qualified resolution or authorized successor, never silent fallback. Resolution must reference the blocker and affected scope. Ordinary accepted inquiries leave otherwise eligible work available. A qualified blocking concern fences affected assignments/releases, not the entire other edition. Deferral or unresolved appeal is a recorded stop, not automatic permission. A first fixture may model the conservative block/resolve/withdraw path while full exception and appeal adjudication remains unimplemented; reject unsupported relation operations rather than invent precedence.

There is no automatic majority vote. A second qualified independent reviewer or agreed appeal authority may adjudicate a material dispute. Independence is judged over the applicable lineage (§3.3), and a settled scope conflict is reopened only by authorized reconsideration, never by a later confirmation or a new proposal. Until resolved:

- Retain a previously defensible policy only where qualified authority determines it remains warranted and no unresolved blocking source defect exists.
- If multiple readings are admissible, select or annotate alternatives under the edition's adopted policy and required review; a footnote cannot repair unsupported main text.
- If authority, scope or material defects remain unresolved, defer affected work or explicitly exclude the passage from a partial edition's declared manifest. No silent draft fallback.
- If no qualified authority is available, record the unresolved question and stop rather than manufacture consent.

## 7. Impact analysis before adoption

A changed rule can affect occurrences across books, renderings, alignments, notes, relationships and indexes. The question is not merely which verses contain a word, but which recorded or newly applicable dependencies change if the proposal is adopted.

Compute a counterfactual plan against the exact current governance snapshot:

```text
old = resolve_all(base, frozen_universe)
new = resolve_all(candidate_overlay, frozen_universe)
delta = compare old and new by (profile, source, occurrence, rule_key)
affected = reverse_walk(delta, exact artifact dependencies)
affected += candidate targets newly covered by the rule, even without an old edge
```

Use the union of old/new applicability, unresolved candidates and dependent artifacts. Include removal of scope, new scope and changed exceptions. Deduplicate artifact IDs and record dependency paths; count occurrences separately from passage/edition artifacts. Unknown coverage, dangling edges and invalid resolution are blockers, not zero impact. Preserve profile boundaries. Notes, alignments and indexes may need requalification or deterministic rebuild even if rendered words are unchanged.

Bind the plan to base governance, artifact-index revision, proposal/scope, proposed effective set and old/new rule fingerprints. Record included/excluded/unresolved IDs and counts, affected artifact IDs grouped by type/profile, tier, changed rule/meaning, old approvals, remediation, prerequisites, reviewer time estimate and uncertainty. Estimate minutes/range using observed rates where available, not invented staffing. Show the plan before adoption. Recompute if governance head, scope, source or indexed artifacts materially change. Approval of an old plan cannot approve another plan. The index includes exact affected rendering/selected-review versions and dependency coverage, not just artifact IDs; a changed candidate/review or new evidence relevant to the plan requires recomputation. A conservative prototype may invalidate plans on any index change. Approval is atomic against both effective scope/materiality selections and the indexed revision, not merely the governance head. Impact reports must expose IDs, occurrence deltas, effective minimum/confirmed tier and unknowns; counts alone cannot support informed approval.

### 7.1 Tiered requalification

The evaluator proposes a conservative minimum; a qualified source reviewer confirms materiality, and the steward authorizes the disposition. Neither an agent nor a steward lacking expertise may downgrade it. A reviewer can escalate. Unknown material changes block until resolved.

| Tier | Eligibility and requirement |
| --- | --- |
| Mechanical re-check | Exact reviewed rendering/source/meaning and obligations unchanged; only non-material dependency revision or mechanically derived representation differs. Re-run relevant checks; record explicit carry-forward evidence bound to the new manifest after qualified materiality confirmation. Never use for changed Scripture bytes. |
| Targeted human re-review | Bounded evidenced editorial change, unchanged contextual analysis, known spans and no unresolved material discrepancy. Show exact text/alignment/notes diff; qualified human approves each changed artifact against its new bindings. Sampling estimates risk/workload; it does not approve unreviewed changed renderings. |
| Full source-based re-review | New or disputed sense, textual source, material semantic change, uncertain scope/coverage or material conflict. Require complete applicable source review and independent judgment when required by RFD 0001. |
| Blocked | Cannot establish current applicability, authority, dependencies or valid disposition. Refuse candidate release until resolved or explicitly excluded from declared partial scope. |

Group identical work for efficiency without losing constituent artifact identity and exact review requirements. Approval of a **policy and impact plan authorizes new work**, not changed wording. It may precede requalification; affected artifacts remain stale/pending until their own reviews and checks complete. Unaffected bindings retain valid approvals when resolved requirements and evidence are unchanged. A scheduled activation can instead remain deferred; do not silently mix old/current rules in a new release.

### 7.2 Requalification across intervening decisions

Compute review burden from the artifact's **applicable dependency history**, not the global most recent decision. Walk from the prior selected approved binding to the current binding through the affected transitions. Skip transitions that do not alter that artifact's dependencies, including a different profile or an unrelated occurrence in the same profile. An unrelated adoption may invalidate a prospective plan, but must not invalidate unchanged approvals or escalate pending re-review. One relevant accepted transition carries its qualified tier across any number of unrelated changes. Multiple relevant unreviewed transitions require the most conservative warranted tier and evidence of the composed change; the first fixture requires full review unless there is exactly one relevant transition. Refuse unverifiable ancestry, superseded prior approvals or blocking findings. Do not allow a change and reversal to erase an intervening unresolved obligation. Record the exact transition references and prior/current bindings in the new review.

## 8. Requalification and release

When adoption creates an effective governance snapshot:
 
1. Preserve old evidence, policies, approvals and frozen releases; identify affected current artifacts.
2. Mark affected current bindings stale/pending. Create exact replacement bindings and where needed revised artifacts; check and obtain tier-appropriate qualified dispositions.
3. Tie each disposition to artifact digest, old/new dependencies and accepted impact plan. Mechanical carry-forward is a new attestation over unchanged content referencing prior valid approval and qualified materiality judgment, not a copied signature.
4. Compile only from a pinned current snapshot, declared coverage, accepted evidence, current approvals, no blocking findings and rights-complete inputs. Refuse stale snapshot, unauthorized or stale disposition, unknown required scope, wrong profile, unreviewed changed artifact or implicit omission.
5. Release custodian verifies exact manifest and records authorization. Agents, policy acts and Git merges cannot satisfy scholarly gates.

Coverage is an explicit assembly, not merely a union of occurrence IDs. Reject duplicate/ambiguous source coverage unless an independently reviewed alignment explicitly authorizes it; the fixture supports non-overlapping slots only. A partial release requires a separately authorized exact selection and omission set with meaningful rationale, current qualified included artifacts and no included blockers. An arbitrary nonempty string or release-custodian choice is not that authorization.

Historical reconstruction is a separate command against a previously frozen/approved manifest and dependencies, not current-policy resolution. It does not authorize republishing a withdrawn version as current. Preserve correction/withdrawal status in discovery. Same frozen inputs and build configuration must reproduce bytes (except documented volatile metadata). Export the exact manifest and necessary content-addressed records; a fresh process must reconstruct against the expected manifest digest without consulting mutable current state. Verify digest links and reject altered payloads or missing dependencies. This is historical integrity, not renewed authority or proof of scholarly review.

### 8.1 Release closure, commitment and replay assurance

A frozen release is a manifest and the records it reaches. The manifest ID is the digest of the manifest, held by the consumer outside the bundle.

**Commitment.** The manifest commits, directly or through a committed record, to every dependency: the governance snapshot and through it the source universes, active proposals, scopes and blockers; the declared artifacts and their counted reviews; the partial authorization; the participation evidence; and **the complete list of profiles with the exact revision of each**. A profile revision is identified by a digest of its content, never by its name. Until RFD 0003 compositions exist, the synthetic content is the profile's sources, authority grants and effective decisions; it does not stand for canon, textual base, methodology or register choices.

**Four identities.** A released rendering names four different things, and none stands in for another:

| Identity | What it is | What changes it |
| --- | --- | --- |
| Profile | The stable name | Nothing; a name says nothing about content |
| Profile revision | Digest of the complete immutable profile record | Any change to the profile, including an appointment or a decision elsewhere in it |
| Dependencies | The digest a review is bound to: the artifact, the source and exactly the decisions and scopes that govern its occurrences | Only a change to what governs this artifact |
| Rendering revision | Digest of the artifact and the exact content | Only a change to either; carrying a rendering forward under new dependencies leaves it alone |

Re-review follows the dependency digest. A new profile revision by itself never invalidates a rendering. Replay of the current format reports all four for each rendering.

**Closure.** Every record in a bundle MUST be referenced directly or transitively by the manifest, in every collection and map, with exactly the fields its type defines. The one exception is material placed in a section explicitly designated as supplementary. It is outside the verified closure: verification never reads it and reports it as unverified. Anything else unexplained is refused.

**Strict reading.** A bundle is read only as its canonical encoding, with typed values. A repeated key, alternative spacing or spelling, a value of another type that a language might treat as equal, a number outside the bounded integer range, or an oversized or over-nested input is refused, not interpreted.

**Recorded authorization.** Replay checks that a partial authorization names this snapshot, profile, source, selection and reason and was not given by the release custodian; and that every review below full tier rests on an approved review of the same artifact, unchanged for mechanical carry-forward. It cannot recompute the artifacts a partial authorization omitted or its dependency index, because a bundle does not carry the artifact index; for a partial release the replay output names both as recorded and not verified.

**Recorded authority.** A role is checked when an act is made. The current format also freezes, for every log entry and for every scope, materiality judgment, rendering review, block act and partial authorization in the release, the grant it was made under as it was held then: actor, role, profiles, sources and whether the actor is human. Compilation and replay refuse a judgment that names no grant, or one for another actor, role, profile or source, and any grant nothing names. Only a proposal's author may be an agent. A later appointment does not cover an earlier judgment, and the end or narrowing of one does not undo it. The release custodian acts on the released snapshot and must hold the release role in the released profile's record. The grants behind a block act must cover the profile and source of the decision its finding concerned. These grants are the producing ledger's own record. They are sufficient for synthetic exercises only: they do not show that anyone was appointed, or when, and someone who can replace the trusted manifest ID can invent them. No release outside such exercises is permitted until [#25](https://github.com/freelyfaith/freely/issues/25) is resolved.

**Recorded participation.** Where a format freezes participation evidence, replay accepts it only if every record agrees with the others that the same act wrote or read, and then re-checks independence against it. Compilation applies the same checks. For formats 2 and later:

- **Log.** No entry appears twice; a proposal is authored, by its author, before anything else is recorded about it; kinds are known. On one proposal, assessment and adjudication follow scoping; adoption follows scoping and assessment and closes all three; a report, retention or block disposition follows adoption; a block disposition follows a report; a reopening follows an adjudication. A proposal is adopted once, after what it supersedes, which is on the same rule key and is superseded once. A block disposition, retention or reopening has the entries of two different people. A distinctness determination is recorded once per pair, in both directions together, between different values of one rule that are not revisions of one another.
- **Independence in the log.** The actor of every adoption, adjudication, determination, retention, block disposition and reopening entry satisfied the requirement of §3.3 at the entry's position, as far as the log records what that requirement excludes. A block review is not by the only person who had reported one.
- **Chain.** History starts with nothing in force or blocked, and the source digest never changes. An adoption activates only its own proposal and removes at most what that proposal supersedes; it names an inquiry exactly when it supersedes, and no inquiry twice. A block adds one finding; a resolution removes one finding; a withdrawal removes one decision and keeps its finding. Nothing else changes what is in force.
- **Position.** Each adoption stands where its `adopted` entry stands, and every such entry belongs to an adoption in the chain. The position of each adoption, counted review, counted predecessor and materiality adjudication that made a judgment count rises with the snapshot it belongs to. Everything a transition wrote is in the log before the next such position.
- **Scope.** A scope that took effect belongs to its proposal and decides every occurrence of the source exactly once, leaving none unresolved.
- **Adoption.** Its plan was made on the preceding snapshot for this proposal, scope and resulting snapshot. The occurrence changes it lists are the ones the chain produces, with no two decisions of one rule on one occurrence. On the released profile and source, every artifact it lists is released or, in a partial release, disclosed as omitted. Of the released artifacts it lists only ones that change reaches, at no lower a tier than the change itself demands; it may omit one only if the artifact had not been registered, so no recorded review or earlier plan of it exists. For each it names the review then in force, as far as the bundle records reviews; a replaced one never returns. It counts every determination naming its proposal. Its materiality names that plan and covers exactly its artifacts at no lower tier. The counted scope and materiality reviewers had confirmed before it. Each was not the author, unless an adjudicator selected that record after it was made.
- **Block, current format.** The evidence holds every finding of the history and the log position of every block act. A finding's ID, which the chain names, commits to the decision and occurrences it concerned. That decision was in force when the finding was raised or retained, was the one withdrawn, or was superseded by a decision then in force that covers the finding. The entries of an act stand exactly at its position, unless an earlier act had written the same ones; each report and block-disposition entry belongs to an act. Those who lifted the block or withdrew the decision were not its reporter or one another, and were independent (§3.3) of the finding's own decision, judged by the log as it stood at that position. A distinction counts only if recorded before it. The log runs to the last such act.
- **Block, format 2.** That format recorded neither positions nor lifted findings, so the decision is inferred. Each finding concerns one decision that was in force whenever it was raised or retained, was the one withdrawn, or was superseded by a decision then in force; every actor in the chain has a log entry for that decision in time; and those who lifted the block or withdrew the decision were not its reporter or one another, and were independent. For the steward this counts, besides the log, every earlier act in the chain that names them as reporter of a finding or as reviewer of its lifting, if it was the same finding or every decision that other finding can have concerned is in the lineage. Each report and block-disposition entry belongs to such a transition. A finding still in force is in the bundle and is compared with its decision, reporter and occurrences.
- **Retention.** Its entries stand while the decision was in force.
- **Review.** Its binding equals the one recomputed at its snapshot. Exclusions are taken from every decision that governed the artifact in the snapshot's history. A tier below full answers exactly one change since its recorded predecessor, which it lists, and is not below the tier that change required. A full review lists every change since the review it replaced, from the first it lists; those are exactly the plans that name the replaced review.
- Every evidence record answers to its own digest or key.

A proposal's revisions and any proposal on the same rule key that restates its value cannot be separated from it by a distinction, whether or not the log runs far enough to show one.

These are checks of consistency, not of truth, and a consistent fabrication passes. In particular:

- An act that no other record requires can be left out: scoping or judging without being counted, a retention, a reopening, a determination together with its count, or anything about a proposal never adopted.
- An actor can be renamed wherever the name appears, together.
- An adjudication shows what was selected, not that anything competed with it: the losing records are not in the bundle, and one person may have made both.
- The order of the log is the ledger's word. Retentions and other entries between two recorded positions are not ordered otherwise. A fabricator who controls the trusted manifest ID can therefore swap a participation and a later lift, or a lift and a later distinction, where no counted record lies between them. The result is byte for byte what a ledger would have exported had they happened in that order, so no check of the bundle can tell the two apart; only an authenticated operation log could ([#25](https://github.com/freelyfaith/freely/issues/25)).
- Nothing after the last review, adoption or block act is logged.
- In format 2, nothing after the last counted review or adoption is logged. The last blocks, resolutions or withdrawals may therefore have no entries, other participation since then does not show, and a determination made since could have separated a sibling proposal of a different value. Replay accepts a late lift that this evidence does not rule out.
- In format 2, a finding no longer in force is not in the bundle. Its decision is inferred, so where several decisions fit, the report may have concerned any of them, and earlier participation through it may not show. Whether it touched an artifact, and so required a full review, is known only where the scopes it can lie in settle it: wholly inside the artifact, wholly outside it, or withdrawn whole.
- Plan index, scope authority, inherited materiality, the identity and reasons of determinations and any replaced confirmation are digests of records the bundle does not carry. They are not checked. Nor is a tier raised above what the change demands explained.

Format 2a froze less: no chain, scopes only for the released snapshot. Its log obeys **Log** and **Independence in the log**. Each decision recorded as governing a review is on the artifact's profile and source and was adopted before it. What governs the artifact in the release snapshot, and was adopted before the review, is among them, and was scoped by that scope's reviewer. A predecessor stands before its successor and records no decision its successor does not. Each review was independent of the decisions recorded for it.

**One validation order.** Size, encoding and nesting are judged first, then whether the whole text is JSON, then its numbers, then its canonical spelling, so that implementations refuse the same input for the same reason.

**Three different claims.** Replay output states each separately and none implies another.

1. **Content integrity:** the bytes match what the externally held manifest ID commits to.
2. **Authenticity:** not established. There are no signatures; anyone who can replace the trusted manifest ID can fabricate a consistent history.
3. **Approval:** only recorded eligibility and independence checks, as far as the format froze their inputs. For the current format eligibility means that each judgment names a recorded grant that covered it; earlier formats froze none, and replay says their eligibility is not re-evaluated. For independence, `rechecked_with_recorded_block_acts` marks the current format; `rechecked`, reported for format 2, means that lifted blocks were judged by inference. Neither is authenticated authority or real-world scholarly qualification.

**Earlier formats.** A release format is identified by the manifest's exact field set, which its ID commits to. An earlier valid release remains reconstructable under its original ID with the weaker assurance it actually carries. It is never upgraded in place, and a newer release cannot be read as an older one under the same ID.

## 9. Worked example: Genesis 1:2

Use primary hypothetical research profile P, pinned Hebrew fixture snapshot S, occurrence g1 for the relevant expression in Genesis 1:2 and scope-only second profile Q. Actual contextual senses require qualified source review; neither a Spirit nor a wind rendering is endorsed. A and B are abstract rendering labels under the test assumption that both have been judged admissible. If no real reviewer finds an alternative warranted, retain the warranted rendering and use an artificial policy fixture for mechanics.

| Step | Attributable action | Expected state |
| --- | --- | --- |
| 1. Proposal | Contributor proposes D@1: use choice A at (P,S,g1), with analysis and alternatives. | Proposed; not effective. |
| 2. Scope | Fixture source reviewer confirms only g1 for P, rejects expansion by lemma similarity, confirms materiality. | Frozen manifest. Q and another occurrence excluded. |
| 3. Plan and adoption | Preview change to D@1; steward approves proposal and current plan. | Governance G1; D@1 effective. |
| 4. Work and release | Agent proposes A under D@1; fixture rendering reviewer separately approves exact R1; release custodian verifies M1. | Rehearsal manifest with R1, not a qualified translation. |
| 5. Question | Evidence of a hypothetical new contextual concern warrants reopening. Steward accepts inquiry. | D@1 still governs; no automatic B. |
| 6a. Retain | Qualified review finds A remains warranted; steward records retained rationale and reopening condition. | Close inquiry. Same active revision and R1 binding, absent material dependency change. |
| 6b. Supersede | In separate replay of step 5, qualified review finds B permissible and steward proposes D@2 superseding D@1; fresh scope/plan identifies R1 and excludes Q. | Before adoption: D@1. After authorized adoption: G2 / D@2; R1's current binding stale. |
| 7. Requalify | Propose R2 under B; qualify full or warranted targeted review. Attempt release with R1's old approval first. | Reject old binding; then accept current qualified R2; Q unchanged. |
| 8. Reconstruct | Replay M1 with G1 and frozen inputs; compile new manifest only after G2 requalification. | Old and new manifests reproducible; historic D@1 cannot govern new work. |

Retain and supersede are alternative paths, not a real policy history. Check that another occurrence of a similar term and Q cannot acquire either A or B through retrieval. A plain review packet must let a reviewer correct actual analysis without a GitHub or model conversation.

## 10. Worked example: divine-name policy cascade

Stress-test corpus-wide change without importing a corpus or prescribing a rendering. Construct exactly **1,000 invented occurrence IDs** in an artificial source snapshot, four per 250 rendering artifacts. These are fixture counts, not counts of divine-name occurrences in Scripture. Use policy labels NAME-A and NAME-B. Primary fixture profile P includes the first 990 IDs; the last ten are explicitly excluded. Separate profile Q has its own policy over the same source IDs and 250 distinct artifacts.

Assume for this engineering exercise the scope is confirmed, artifact index complete and a proposed bounded NAME-A → NAME-B change leaves contextual meaning unchanged. Real divine-name choices may be judged material and require full review.

| Impact measure | Expected fixture result |
| --- | ---: |
| Candidate source occurrences | 1,000 |
| Included affected P occurrences | 990 |
| Excluded occurrences | 10 |
| Distinct affected P rendering artifacts | 248 |
| Unaffected P rendering artifacts | 2 |
| Unaffected Q rendering artifacts | 250 |
| Unknown required scope | 0 |

Zero-based artifacts 0–246 have four included IDs each; artifact 247 has two; artifacts 248–249 are entirely excluded. Thus 247 × 4 + 2 = 990 occurrences across 248 artifacts. Notes/index dependencies on changed artifacts must be separately counted and deduplicated from the supplied index.

Before adoption, show IDs, tiers, exclusions and reviewer effort. Test three separate successor proposals against the same initial fixture head:

- Equivalent rule with revised rationale, same obligations and unchanged candidate bytes: mechanical re-check only after qualified materiality confirmation and explicit carry-forward.
- Bounded NAME-A → NAME-B content change: at least targeted exact-artifact re-review, never automatic carry-forward. This synthetic classification does not adjudicate real divine-name policy.
- Material semantic/textual change or uncertain scope: full applicable source review, with unresolved required scope blocking adoption/release until qualified resolution.

Test narrower scope and a newly included occurrence with no old governing edge. Try successor application to Q, omission of one affected artifact from a declared release, downgrade of changed-content tier to mechanical, and adoption after a stale plan. Refuse each. Reproduce the original frozen manifest independently of new governance. Never generate Scripture solely to populate this stress fixture. After adopting the bounded successor but before requalification, adopt (a) Q's unrelated policy and (b) a different rule on a wholly excluded P occurrence in separate rehearsals. All 248 targeted reviews must remain eligible at the original justified tier. Repeat with equivalent policy/mechanical carry-forward, and with a second materially relevant transition (full review for the composed interval in this fixture). Independently calculate a mixed scope shift removing IDs 0–3 and including 990–999 at unchanged value: 1,000 changed bindings, 250 affected P artifacts, four full and 246 mechanical; no Q spillover.

## 11. Implementation and verification

### 11.1 Minimum implementation

Use a local deterministic state machine with JSON records (or an in-memory model exporting canonical JSON), pure resolver and impact functions, and explicit transitions. Separate retrieval/model output from deterministic rules. No model credentials, live index, Hebrew corpus or actual scholarly sign-offs are required; all fixture identities are labeled. Append-only events and immutable snapshots can later be persisted transactionally.

| Command | Contract |
| --- | --- |
| propose(payload, actor) | Creates immutable non-effective proposal |
| confirm_scope(proposal_ref, manifest, reviewer, replaces) / adjudicate_scope | Confirms exact partition, explicitly replaces own uncontested confirmation or records competing/unresolved scope; independent disposition of exact conflicts, recorded as a settlement |
| reopen_scope_settlement(settlement, steward, reviewer, reason) / scope_settlements(ref) | Authorized reconsideration of one settlement; history retained (§3.3) |
| determine_distinct(ref, prior, reviewer, reason) | Independent, recorded separation of two proposals on one rule key (§3.3) |
| preview_impact(proposal_ref, scope_ref, expected_head, artifact_index) | Reproducible counterfactual delta and minimum tiers with blockers |
| confirm_materiality(plan, tiers, reviewer, replaces) / adjudicate_materiality | Exact effective qualified tier selection, or an independent judgment at least as high as every competing one; conflicting or stale judgments cannot authorize adoption |
| adopt(proposal_ref, impact_ref, materiality_review, steward, expected_head) | Checks role, effective scope/materiality, head and artifact revision freshness; changes governance but not rendering approvals |
| request_reconsideration(ref, reason, actor), accept/retain/supersede | Separate inquiry with authorized disposition (§4) |
| resolve(snapshot, profile, source, occurrence, rule_key) | Exact active refs, non-applicability or blocker |
| report_block / resolve_block / withdraw | Scoped qualified block and authorized disposition; no silent fallback |
| qualify(artifact_revision, dependency_manifest, reviewer, disposition, prior) | Exact approval, rejection, request changes, deferral or qualified carry-forward; explicit correction/selection |
| authorize_partial / compile_candidate(snapshot, declared_scope, qualified_artifacts) / export + replay(manifest) | Authorized exact partial omission, unique coverage, current verification versus independent frozen reconstruction |

Production work adds authenticated identities and attestations, verified source/rights manifests, concurrent transactional persistence, full rule relations, correction channels, compiler and qualified reviewer interface. A deterministic prototype cannot test biblical semantics or AI convergence.

### 11.2 Acceptance tests

Record exact preconditions, authorized actor, expected output/refusal, and resulting immutable record IDs.

| ID | Scenario | Observable result |
| --- | --- | --- |
| T01 | Propose, reject/defer, try agent adoption | No effective rule; unauthorized adoption denied |
| T02 | Confirm partition including excluded/unknown and wrong profile/source | Only exact qualified included set governs; unresolved scope blocks |
| T03 | Adopt from stale head or stale artifact-index/plan | Refuse without mutation; recompute plan |
| T04 | Overlapping incompatible policies or unauthorized exception | Independent rule dimensions coexist; conflicts block pending authorized resolution; no ordering precedence |
| T05 | Request/accept reconsideration then retain; agent disposition | Prior rule stays active; retain leaves head unchanged; unauthorized actor denied |
| T06 | Supersede D@1 by D@2; out-of-scope Q | Current rule only where applicable; history intact |
| T07 | Old/new scope union, newly included or removed occurrence, duplicate paths, separate profiles | Exact deduplicated IDs and counts; no spillover |
| T08 | Equivalent, bounded changed-content, material or unknown cases; try downgrade/carry-forward | Conservative tier; carry-forward only unchanged bytes and proven nonmateriality, qualified authority required |
| T09 | Partial/deferred scope, stale approval, missing artifact, unauthorized reviewer | Refuse new release; explicit partial fixture only within declared/qualified scope |
| T10 | Qualify successor and replay prior manifest | Fresh bindings qualify; historical bytes/digest stable |
| T11 | Synthetic 1,000-occurrence divine-name stress fixture | Exactly 990 / 248 affected, ten excluded, two and 250 unaffected; no corpus claim |
| T12 | Questions, inconsistent/duplicate requests and deadlock | Attributable outcomes; no silent fallback/substitution |
| T13 | Same logical revision label with distinct policy payloads | Different exact scope, governance, impact, approval and manifest identities; no content alias |
| T14 | New unresolved or competing scope after plan generation | Old scope/plan cannot authorize adoption; explicit adjudication or replacement required |
| T15 | Escalated or competing materiality after earlier confirmation | Old judgment cannot bypass escalation; unresolved conflicts block even after replanning, no unauthorized downgrade |
| T16 | Change selected artifact revision/review after impact preview | Refuse stale plan; recompute against exact index |
| T17 | Request changes, reject, defer or correct selected rendering | Historical approval retained but no longer eligible; explicit exact replacement |
| T18 | Qualified blocking finding versus ordinary inquiry; suspend/withdraw | Affected current assignments/releases refuse, other profiles unaffected; no silent fallback |
| T19 | Unresolved dispute/deadlock and unauthorized disposition | No invented priority or silent fallback; legitimate retention requires authorized resolution |
| T20 | Overlapping rendering slots in declared assembly | Refuse ambiguous coverage despite complete union |
| T21 | Distinct observations and identical duplicate on same inquiry | Preserve both attributable observations; refuse or idempotently deduplicate exact repeat |
| T22 | Unknown profile/source/required scope | Block, not same result as valid non-applicability |
| T23 | Intervening unrelated adoptions, then multiple relevant changes | 248 targeted/mechanical reviews survive unrelated P/Q decisions; relevant unreviewed changes require proven composed tier or full review |
| T24 | Independent frozen export replay; alter payload or dependency | Same bytes under expected manifest digest; tampering/missing dependency refused |
| T25 | Unauthorized/stale/blocked mutation attempts; partial authorization | No effective state or release eligibility changes on refusal; exact authorized omission only |
| T26 | Exhaustive small scope transitions and mixed-scope cascade | Independently calculated delta/tier/identity oracle; no profile spillover |

Lineage and independence (§3.3):

| ID | Scenario | Observable result |
| --- | --- | --- |
| T32 | Re-propose, reject-then-repropose, sibling or successor revision after an escalation, conflict, unresolved scope or finding | Escalations, conflicts, unresolved scope and findings still bind where they overlap; distinct, unrelated and unaffected work proceeds |
| T33 | Reclassify a settled occurrence by replacement, new ref or earlier confirmation; reopen it | Refused without authorized reconsideration; reopening restores the conflict for a fresh adjudicator; uncontested occurrences remain revisable |
| T34 | Overruled, inherited or carried-forward participants act as adopting steward, adjudicator, retention or block reviewer; author's own confirmation is counted | Refused by requirement; qualified actors remain eligible for unrelated decisions |
| T35 | Excluded authority rejects then approves; adopting steward or retention participant approves a rendering | Approval refused, negative dispositions accepted; no exclusion from unrelated, other-profile or distinct proposals |
| T36 | Non-independent review, adoption or counted source judgment placed past its gate; lower tier relying on a non-independent review; altered or missing participation evidence | Compilation and frozen replay refuse with stable codes |

Release closure and replay (§8.1):

| ID | Scenario | Observable result |
| --- | --- | --- |
| T37 | Add an unreferenced, unknown-field or repeated record to any collection; remove a needed one; place material in the supplementary section | Refused with a stable code; supplementary material changes nothing and is reported unverified |
| T38 | Substitute, add, drop or reorder a profile or its revision; change authority on a profile the release does not use | Refused under the manifest ID; a re-committed profile must still agree with the snapshot; a different configuration has a different release ID |
| T39 | Move an approval or decision reference from another profile or a superseded state into a release | Refused at compilation and replay |
| T40 | Replay releases exported by earlier formats; strip a current release to an earlier shape | Earlier releases reconstruct with their own, weaker assurance; a stripped release does not match its ID |
| T41 | Mistyped, re-encoded, unbounded or predecessor-less input; partial authorization that does not match its release | Refused identically by every implementation, without coercion |
| T42 | Re-commit a review moved to another snapshot or position, drop or rename the participation behind an adoption, forge a distinction or adjudication by a participant, alter an evidence record, or claim a lower tier than recorded materiality | Refused in compilation and replay; genuine releases of every format still replay |
| T43 | Re-commit a history no lifecycle wrote: a repeated or reordered log entry, activation without adoption, a plan or materiality that disagrees with its transition, or a removal of governance by a participant | Refused in compilation and replay; genuine releases of every format still replay |
| T44 | Re-commit, with every digest recomputed, a release in which one record contradicts another: a deleted or differently keyed ancestor, a missing, misplaced or unexplained entry, a block lifted by its reporter or by a steward who had taken part in its decision, a plan that misstates its changes, artifacts, determinations or selected reviews, a scope that is not a partition, a full release that leaves out an artifact a plan names, a review listing the wrong transitions | Refused identically by every implementation; compilation refuses the injected equivalents; genuine histories with late-registered artifacts, repeated acts or unlogged last acts still release |
| T45 | After every counted review, a steward or reviewer lifts a block although they took part in a sibling proposal that restates the value or was never distinguished, or in the finding's own decision where another would fit the bundle | Compilation and replay of the current format refuse, also when an act's position or its finding is misstated; format 2 refuses what its evidence rules out; the same lift after a recorded distinction, or before the participation, still releases |
| T46 | Remove, substitute, narrow or invent the grant behind a counted judgment; appoint someone afterwards; end an appointment afterwards | A judgment without a grant that covered it is refused in compilation and replay; ended appointments stay on record and their judgments still count; earlier formats reconstruct and report that eligibility is not re-evaluated |
| T47 | Change a decision elsewhere in a profile, an appointment, a governing decision or the content of a rendering | Only the identities of §8.1 that the change concerns move; only renderings whose dependencies changed need review |

Additional contract acceptance targets (not implemented by declaring them in this RFD):

| ID | Scenario | Observable result |
| --- | --- | --- |
| T27 | Compose compatible source, methodology and register obligations; then introduce a cross-key conflict | Deterministic compatible set or explicit block; no priority by dimension, import order or scope size |
| T28 | Import external glossary/charter into Q, with missing qualification or rights | Records retained as proposals or quarantined as appropriate; neither P nor Q gains authority/release approval automatically |
| T29 | Change a confirmed contextual sense without changing the lexical rule | Impact includes exactly affected dependency bindings, newly included and excluded occurrences, relevant notes; unaffected profiles and other senses retain current qualification |
| T30 | Reuse identical rendering bytes under another profile; change only presentation metadata | Require receiving eligibility and actual dependency proof, not shared digest alone; no unnecessary source re-review for proven nonmaterial changes |
| T31 | Reader preference favors a source-defective revision or an imported audit claims clearance | No qualified blocker cleared, no current selection changed; route evidence to responsible reviewer |

The first prototype may implement a **documented subset** (e.g. explicit occurrence sets, single rule dimension, in-memory actor grants, deterministic binding checks); enumerate unsupported gates and never represent fixture success as production approval. Expand to full typed rule relations, verified source rights, authenticated authority, persistent transactions and real reviewer packets when justified. Keep accepted test outcomes separate from scholarly research outcomes.

### 11.3 Human review packet and feasibility

Recruit willing qualified reviewers before broad pipeline capability. Provide a readable packet with source spans/context, candidates and alternatives, actual question, policies/scope, evidence, proposed diff, impact count/tier, blockers and allowed dispositions. Do not require GitHub participation. Before any broader pipeline, rehearse the Genesis 1:2 path on paper with two consenting qualified people (assign roles only within their actual qualifications; recruit additional independent authority if necessary). Use abstract A/B labels if actual source rights or admissibility are not established. Present exact scope, alternatives, source evidence when cleared, impact IDs, prior review, current review and possible reject/request-changes/defer/approve/retain/escalate outcomes. Walk an ordinary inquiry and a blocking concern through distinct paths. Record the exact packet, dispositions, disagreement, elapsed reviewer minutes and observed confusion; do not treat a simulated packet or silence as real approval. A record custodian may encode an external review only with explicit confirmation of exact packet and disposition; preserve private consent/identity details appropriately and distribute only cleared evidence.

Use the existing Stage A three-passage, one-primary-profile budget (RFD 0001 §10.1: 15 primary iteration snapshots, up to 19 with optional artifacts). The Genesis lifecycle rehearsal reuses existing artifacts or synthetic labels; the 1,000-occurrence stress test is engineering-only, not a request for hundreds of actual translation reviews. Agree on qualified reviewer time and rights before expanding actual work. Measure work avoided and added, impact precision, open questions and observed reviewer minutes. No claimed empirical benefit.

## 12. Decisions sought and open questions

Accept or revise the proposed role boundaries, active-versus-historical semantics, applicability partition, prospective impact plan, tiered requalification and separate rendering/release approvals. Decide which provisional roles can be staffed, how independent reviews and consent are captured, which constraints are non-exceptable, how appeals are staffed and how review effort is budgeted. Confirm the synthetic acceptance-test subset before integrating any source corpus or real review process.

This RFD does not ratify a specific rendering or license, appoint a real steward, authorize a Bible edition, or supersede publication gates. Its contribution is an executable decision contract to test.

### Revision history

- **0.6 — December 30, 2026:** Freeze with each judgment a release counts the grant it was made under; distinguish a profile's stable identity, its complete revision, the dependency digest of a rendering and the exact rendering revision; freeze every finding and the log position of every block act, so that replay judges a lift by its finding's own decision and everything recorded before it; and let no distinction excuse a sibling that restates the same value (§8.1, T45–T47). No non-synthetic release before [#25](https://github.com/freelyfaith/freely/issues/25).

- **0.5 — December 29, 2026:** Require strict release closure, commit the manifest to every profile and exact profile revision, read bundles strictly, separate content integrity from authenticity and recorded approval, and keep earlier release formats reconstructable with their weaker assurance (§8.1, T37–T44).

- **0.4 — December 29, 2026:** Make lineage survival, settled scope conflicts and contextual independence explicit (§3.3) after adversarial review showed re-proposal, uncontested replacement and role-only checks could evade them. Adds distinctness determination and settlement reconsideration, release-time independence evidence and tests T32–T36. Earlier commitments are tightened, not withdrawn.

- **0.3 — December 29, 2026:** Clarify composition of profile obligations, scope-confirmed lexical decisions and external imports; require explicit cross-dimension conflict resolution and dependency-sensitive reuse, and add future acceptance targets T27–T31. Existing lifecycle semantics, fixtures and acceptance tests are retained.

- **0.2 — December 28, 2026:** Bind exact content identity, effective review authority and conflict dispositions, artifact revisions, scoped blocking findings, explicit release assembly and independent replay; preserve justified tiers across unrelated decisions; add adversarial and independent-oracle acceptance tests.
- **0.1 — December 28, 2026:** Initial decision lifecycle, authority, scope, impact/requalification contract, worked fixtures and acceptance tests.
