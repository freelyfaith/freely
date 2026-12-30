---
rfd: "0005"
title: Scripture Knowledge Model and Interoperability
status: Discussion
revision: "0.1"
project: Freely
url: "/rfd/0005/"
date: 2026-12-29
---

# RFD 0005 — Scripture Knowledge Model and Interoperability

**A portable, evidence-preserving corpus for translation, verification and reader discovery.**

| Field | Value |
| --- | --- |
| Status | Request for Discussion |
| Revision | 0.1 |
| Depends on | [RFD 0001](/rfd/0001/), [RFD 0002](/rfd/0002/), [RFD 0003](/rfd/0003/), [RFD 0004](/rfd/0004/) |
| Decision sought | Define a minimal implementable corpus and interoperability boundary; test incremental retrieval benefit |
| Non-goal | Reconstruct the autographs, establish a unique canonical semantic graph, or require a whole-Bible index before review |

> This RFD specifies a research and implementation contract, not established empirical performance, adopted source editions, licensed source access, validated relationships or settled interpretations. RFD 0001 §§3, 5, 6, 9–12 retain the original source, retrieval, bridge-passage, review, licensing and scaling proposals. No prior unpublished study or architecture is assumed to be correct or required.

## 1. Why a shared Scripture knowledge layer

A model receiving a Hebrew, Aramaic or Greek passage can reason about its words, but the relevant context is not necessarily all in that request or reliably encoded in model weights: textual witnesses, reference mappings, syntax, semantic distinctions, literary relations, quotations, decisions and prior corrections matter. Repeated reasoning without explicit independent context can lose those distinctions or turn earlier speculation into apparently independent evidence.

Freely proposes reusable structured observations and relationships, with inspectable provenance. This does not create a definitive neutral interpretation. A witness, critical edition, linguistic analysis, interpretive claim, adopted policy, English rendering and reader explanation are different objects. Their review status, authority, scope and rights differ. Competing admissible interpretations are retained; an edition selects only within warranted evidence. Actual Scripture is never generated from embedding paths, a previous English edition or a consolidated paraphrase.

The same foundation can support independent translation, evidence-first verification, scoped lexical decisions, comparative study and external projects using their own governance. Search can help discover evidence; it cannot establish evidence truth or editorial authority.

## 2. Corpus layers and identity

Use stable, edition-neutral navigation IDs where helpful without assuming a verse address is a universal source span. Pin exact source snapshots and define immutable IDs/revisions/digests for all material records. Canonical logical identity is different from source-byte identity; many witnesses can contain the same words, and a witness can be damaged where a critical edition has a reconstruction.

| Object | Required semantics |
| --- | --- |
| SourceEdition / Snapshot | Edition identifier, edition/witness type, publisher/transcription, language/script, provenance, raw SHA-256, version, segmentation/normalization protocol, upstream notices and rights refs |
| Witness / VariantReading | Attestation vs reconstruction/lacuna/unknown, exact source or witness span, comparison group, evidence and qualified status |
| TextualUnit / TokenOccurrence | Snapshot ID, ordered reference/offset span, raw surface and normalized form, tokenization version, optional lemma/morphology claims with provenance |
| ReferenceAlignment | Versioned mappings of navigation identifiers, source-family numbering and actual spans; many-to-many/discontinuous, uncertainty and missingness explicit |
| Passage / ContextEnvelope | Declared translation scope, coherent sentence/paragraph/pericope/strophe or discourse; surrounding read-only source context and source family |
| LinguisticObservation / Analysis | Exact source spans, proposed grammatical or semantic claim, qualifiers, admissible alternatives, evidence/counterevidence, review and dispute status |
| Relationship | Directed typed relation, source and target spans/snapshots, extent, evidence, alternatives, reviewer and status; discovery route kept separately |
| CandidateRendering / Alignment | Exact candidate and source/target span mappings, actual selected profile obligations and cited observation refs; unresolved alternatives |
| TranslationDecision / Profile / Finding / Review | RFDs 0002–0004 governed records and exact effective/approval bindings; no authority implied by corpus presence |
| EmbeddingArtifact / RetrievalRun / PathNomination | Derived representation identity, input/model/index manifests, ranks/edges, retrieval route, evaluation status and rights |
| ReleaseProjection | Frozen selected source, rendering, accepted relationship/annotation and review/rights records; versioned scope and artifact digests |

Keep raw data unaltered; normalization, transliteration and tokenization are versioned projections with explicit offset mapping. Define offsets (e.g. UTF-8 byte spans or Unicode code-point indices) and test round trips; never merge tokens solely by English gloss. Use exact source-span identifiers with navigation addresses as aliases. A changed source or tokenization creates new identities/mappings; do not carry review across an identical verse label without a warranted mapping and dependency check. Distinguish source data supplied by a licensed morphological resource from a generated syntax claim. Completeness is based on declared expected source objects, not an English verse count.

Represent related verse numbering, Psalm headings, compound passages, variants, overlapping context envelopes and source differences without inventing missing text. Translation scope is coherent passage; support many-to-many target alignment including implicit supplied target words and deliberately unexpressed equivalents that require evidence. Context outside the declared assignment is read-only for translation. Preserve quotation and discourse boundaries, participants, polarity, modality, amounts, temporal/aspect relationships, uncertainty and literary form where warranted; not all passages need a complete linguistically annotated graph before release.

### 2.1 Minimal evidence records

Illustrative transport examples (fixture labels, not real source data/approved analyses; actual digests and rights required):

    source_snapshot:
      id: fixture.greek.S
      digest: null
      edition_ref: fixture.edition
      language: grc
      tokenization_ref: fixture.tokens@1
      rights_ref: fixture.rights@1
    analysis:
      id: fixture.analysis.1
      revision: 1
      source_spans: [fixture.S.t12-t16]
      claim_kind: contextual-sense
      alternatives: [fixture.sense.A, fixture.sense.B]
      evidence_refs: []
      review_state: proposed
    relationship:
      id: fixture.relationship.1
      revision: 1
      from_span: fixture.S.t12-t16
      to_span: fixture.other.T.t20-t23
      type: proposed-allusion
      qualification: unresolved
      evidence_refs: []
      nomination_ref: fixture.search-run@1
      review_state: proposed

This record has no accepted interpretation, authority, or permissions. The resolver for decisions and evidence eligibility must return unknown/blocked where required proofs are absent. Proposed typed claims can be reviewed, challenged, accepted in scope, rejected or superseded; capture evidence and counterevidence. A source observation is not retroactively rewritten when an interpretation changes. An accepted observation is not itself a governing lexical rule. Approval of a rendering does not elevate all its explanatory claims to shared knowledge.

## 3. Typed relationships, semantic discovery and bridge research

Use typed edges with explicit review status rather than a single unqualified relatedness score.

| Relation family | Meaning and limits |
| --- | --- |
| Structural | Containment, sequence, syntax, coreference or discourse relation, with source-specific context |
| Lexical | Same lemma/form, construction, contextual sense or contrasting sense; do not equate same lemma with same contextual meaning |
| Textual-critical | Witness attestation, variant correspondence, edition/reference alignment; named source identities and extent |
| Intertextual | Explicit quotation, plausible allusion, parallel account, lexical echo, contrasted expression or thematic proposal |
| Editorial/dependency | Actual analysis, policy/scope, note, rendering, review and release dependency; never inferred from similarity |
| Semantic discovery | Candidate neighbors and path nominations in a specified representation/index; not qualified edges until independently supported |

Separate exact reference/lexical evidence and derived relationships from vector-only links. Direction, type, evidence, source coverage and uncertainty matter. A quotation may use different source traditions; a literary echo can be debated. Do not manufacture equivalence by joining two verses along a path, equate a source relation with a doctrine, or assume graph reachability establishes significance. Record negative examples and rejected relationships as attributed history, not governing evidence.

### 3.1 Embedding manifests and independent spaces

An embedding artifact is a derived representation of specific input bytes/preprocessing under a named model, not a language-neutral truth vector. Store source/target representation kind, passage granularity, exact input digest, preprocessing/tokenization version, embedding model/provider/version/configuration, dimensionality, normalization, distance metric, rights and vector digest. If provider weights can't be pinned or replayed, preserve permitted output and observable identity; disclose limitations. Never conflate vectors from different models, dimensions, languages or editions by default. A model may support several languages in a shared space; test that premise against independently labeled cross-language pairs.

Proposed representation ablations, when rights permit:

- Original-language surface passages, lemma/morphology-aware representations and context-enriched passages.
- Pinned Hebrew/Aramaic and Greek source families, separately identified Septuagint witnesses/editions, NT and OT.
- Approved gloss/analysis text as derived evidence (not source truth), and rights-cleared English editions as downstream comparison/reference baselines.
- Verse address and passage/pericope granularity, with pinned mapping and context envelope.

No modern translation is supplied to a source-first drafting run as an English exemplar. Research indexes of approved or external English renderings are separate from source-first generation context and subject to operation-specific permissions, freeze order and exposure record. A draft and its own embedding or inferred relationship cannot corroborate one another independently. Keep source-first, comparison, research-draft and release-reader views distinct even when artifacts share storage. A generated gloss is not an independent observation of its input.

Start with exact nearest-neighbor search on small rights-cleared fixtures as an oracle, then assess approximate indexes against exact recall and performance if justified. Keep directed top-k results, ranks and distances and the actual index/retrieval manifest. An optional derived graph may symmetrize directed k-nearest-neighbor nominations; pin mutual/union rule, weight transform, threshold, algorithm, graph digest and tie behavior. Weighted shortest paths or other bridge methods are exploratory hypotheses, not canonical routes. Test sensitivity to k, model, granularity/verse length, central/hub nodes, stop-word/style effects, edge mixing, alternative paths and missing witness coverage. Keep pure vector graphs separate from evidence-enriched graphs. Compare lexical/reference, vector-only and hybrid baselines. A shortest route need not be the most relevant or spiritually important connection.

### 3.2 Bridge passages as a falsifiable hypothesis

Can intermediate passages reveal a warranted relation across lexical, literary or language boundaries that direct similarity misses? Compare a direct neighbor or exact-reference search with candidate multi-hop routes under the same input rights and search budget. Establish independent expert labels for each hop, relationship type, direction, confidence/uncertainty and contextual warrant; measure valid complete routes and false connections, not just attractive endpoint similarities. Compare matched negatives with similar religious vocabulary but different participants, polarity, proposition or genre. Retain competing routes and rejected hops.

For a Creation–Incarnation–Restoration exploration, Genesis 1, John 1 and Revelation 21 are possible endpoint/waypoint candidates, not a privileged preapproved path. Check each step against its source and literary context; a reader should be able to inspect the actual evidence and surrounding passage. Compare exact lexical/canonical references, direct semantic retrieval and bounded multi-hop nominations. Do not infer a complete canonical graph or reproduce a previous graph solely because it exists.

## 4. Evidence packets: deterministic context plus optional discovery

RFD 0001 §6.3 already establishes the evidence context contract. Implement a small portable packet builder; no production vector store or graph database is required. Scope and admissibility determine mandatory context before ranking, and governing authority is resolved independently. Proposed interfaces:

| Operation | Input and output |
| --- | --- |
| locate(snapshot, navigation_id) | Exact source spans with mapping status; unknown/missing vs absent distinction |
| nominate_scope(query, universe, discovery_manifest) | Candidate occurrence IDs with evidence and retrieval route only; RFD 0002 qualified confirmation required |
| assemble_context(assignment, source_manifest, profile_binding, operation) | Mandatory source/variant/context, accepted observations/questions and effective obligations, rights and proof of inclusion/omission; blockers separate |
| discover(packet, search_protocol, budget) | Exact lexical/reference and optional semantic nominations with ranks, source identities and status; no approval side effect |
| admit_relationship(nomination, evidence, qualified_disposition) | Separate immutable relation review with retained alternatives; no inferred authority |
| project_reader(release_manifest, permission) | Exact released text and release-eligible evidence/notes/relationships, no research-only drafts or stale instructions |

Pin the rights for each operation (acquire, store, infer, transmit to a provider, embed, compare, publish/export), actual selected source spans, lexical/context evidence, competing analyses/counterevidence, effective decisions and occurrence coverage/exclusions, unresolved questions, rights-safe retrieval candidates, inclusion/exclusion reasons, budget and exact digest. Historical material may be available for examination but distinctly non-governing. Unknown or materially conflicting policy/scope blocks new affected work; insufficient retrieval evidence may require a question or abstention, never fabricated support. Required evidence cannot be discarded simply for token efficiency. An independent critic can assemble its own packet with distinct observations before candidate/rationale exposure. Freeze input/output and exposure order, permit comparisons only as RFD 0001 specifies. Cache by actual immutable dependency identities, rights and effective scope. An unrelated governance event shouldn't invalidate valid cached evidence or cause re-review, but changed source/profile authority/rights must be checked. Current retrieval never reactivates a historical rule.

### 4.1 Worked case: Daniel 7:13–14 and Matthew 24:30

Use the existing Stage B case B-INT-01 in RFD 0001. No source text or conclusion is asserted by this fixture. Acquire named Aramaic text and cleared Greek witnesses/editions (Old Greek and Theodotion where available for the test), plus named Matthew Greek source. Align actual clauses and candidate parallel passages; independently review participants, observer perspective, destination and motion specified by each witness. Record whether each proposed relationship is explicit correspondence, plausible allusion, narrative comparison or thematic association. Distinguish evidence that the Greek verb has a possible contextual sense from an interpretive claim about ascension, enthronement or future coming.

1. Build the minimum source/ordinary-context packet; obtain independent observations.
2. Add exact lexical/reference retrieval, then optional LXX comparisons and semantic nominations as a controlled ablation; hold source rights and availability, profile, generation/review protocol and comparable budget fixed.
3. Qualify proposed edges individually, including a negative nomination with similar vocabulary but incompatible perspective. Don't require a direct link or shortest path to settle the interpretation.
4. Compare whether the evidence changed an actual supported analysis or prevented a specific error, not whether it increased agreement. An admissible analysis, note and approved rendering remain separate artifacts.
5. Supersede a hypothetical relationship or alignment; assess dependent notes, renderings and indexes via exact RFD 0002 dependencies. If the translation bytes do not change but a cited edge changes, a note may need requalification; if vector input is unchanged, the vector itself need not be regenerated. Other independent scopes remain eligible. Reproduce the previous frozen projection.
6. In reader exploration, present source-specific relation/witness status and actual surrounding passage, not an inferred eschatological route as Scripture.

Use related passage families for held-out splits (including close parallels). The Revelation 1:3 and 1 Thessalonians 4:17 fixtures also exercise scope confirmation and lexical/pragmatic distinctions. Use the earlier Psalm 102:25–27 / Hebrews 1:10–12 case for direct quotation and LXX/MT mapping. Never turn these examples into preselected translation answers.

## 5. Evaluate retrieval separately from source fidelity

Keep the existing RFD 0001 §§6.5, 10.3 designs and budgets. Build independently labeled positives, competing admissible relations, meaningful dissimilar expressions, and matched negatives across lexical, cross-language, variant, canonical and literary cases, with separate difficulty strata and rejected/uncertain categories. Split by related family or book before tuning thresholds or weights. Do not use the tested generator/ranker as the gold labeler; preserve expert disagreement. Avoid data leakage from a known-reference seed into the held-out assessment of a purported discovery.

| Experiment | Measures |
| --- | --- |
| Exact lexical/reference vs vector vs hybrid | Precision/recall at k, ranks, independently accepted evidence, false-positive reviewer effort |
| Source families / LXX ablation | Additional warranted quotations/alignments versus noise and witness conflation; test Hebrew–NT, LXX–NT and combined separately without unconditional LXX bonus |
| Direct links vs candidate bridges | Correctness by type/direction of each hop, complete valid routes, unsupported transitions, hub/length bias and robustness |
| Context packet ablation | Change in independently assessed source fidelity, warranted questions, omissions, review minutes, actual token/cost/time; not semantic score alone |
| Exact vs approximate index | Recall against exact reference, latency/storage/build cost and version reproducibility |
| Scope/authority retrieval negative controls | Relevant-but-superseded decisions never govern, unaffected approved scope preserved, valid historical evidence available, missing required scope blocks |

Stage A: reuse the three existing cases and their evidence/candidates, inspect small exact retrieval and optionally one semantic/path nomination, no additional generation arm, full corpus or graph construction. Proceed without vectors if resources/permissions are insufficient and record limitation. Stage B: predeclare development/held-out splits, actual candidate/reviewer budgets and thresholds; compare full ablations at equal source availability and comparable inference/review effort. Measure known defects prevented and false-positive burden separately; report whether an intervention made the outcome worse. Strong retrieval results cannot substitute for fidelity, review or rights; unsuccessful retrieval need not block otherwise qualified text. Don't claim calibrated theological confidence or empirical benefit from these proposed metrics.

## 6. Interoperability and ingress

Freely is infrastructure, not a mandate that existing projects surrender governance or rewrite their corpus. Import permitted source datasets, third-party translation artifacts, charters, glossaries, note/apparatus data and audit histories into versioned namespaces with original publisher, source/version, checksum, licenses, mapping and known unknowns. Separate authorized possession from authorization to generate, transfer, compare, embed, redistribute or publish. Preserve original and transformed digests and component-level obligations. When input rights are unknown or incompatible with the operation, quarantine/refuse the operation rather than assume an open label clears all upstream rights. RFD 0001 §9 and the proposed licensing inventory remain controlling; no new grant here.

Map existing USFM/USX/USJ and JSON/Markdown data into source spans, passage/verse maps, rendering/note layers, claimed methodology and attributed findings where supported by evidence. Keep unparsed constructs, missing source alignments, reference variations and unmapped metadata visible in an import report; refuse loss disguised as completeness. A project's “audited” or “approved” flag is an attributed external claim, not Freely's current qualification. A receiving profile may adopt mapped decisions only under RFD 0002 with scope verification, qualified grants, rights and dependency binding. The imported translation must not be used as a source-first target, and the external project's own history and authority are untouched.

Provide a versioned interchange schema with explicit capability/coverage manifest, stable IDs, content digests, provenance, rights/projection restrictions, deterministic canonical serialization and migrations. Round-trip test source and rendering coverage, exact permitted bytes, paragraph/poetry/note/ref mappings and variant state. For lossy interchange, record exact unsupported constructs and do not claim exact reconstruction. Public exports omit restricted material only with an explicit manifest and permission; do not claim full open reproducibility where required evidence is unavailable downstream. A repository license or data format is not permission.

## 7. Reader and publication projections

Default reading uses a fixed release with stable citations, not generated Scripture. Comparisons align release-specific source spans/reference mapping; display material differences with evidence and uncertainty. A reader can select an approved edition, inspect source spans, wording rationale, qualified alternatives and reviewed paths. Notes and generated study assistance are distinct from Scripture; any explanation must cite exact released text, distinguish approved evidence and generated assistance, and abstain when support is insufficient. Do not infer a reader's beliefs or personalize Scripture by a hidden profile. Optional adaptive explanations are a separate presentation layer with their own evidence and reader testing. No search result or popular path establishes the correct interpretation.

Publish rights-eligible text as JSON/JSONL and USFM/USX/USJ, accessible HTML and portable store; separate evidence, decisions, relationship, review and correction artifacts, and optional vector/index manifests. Existing formats are interoperability targets, not replacements for the authoritative dependency records. Use canonical serialization and content-addressed release manifests, deterministic compilation, versioned relation/reader projections and independent frozen replay. A reader can download and use ordinary approved text without hosted models or a live vector database.

## 8. Storage and staged implementation

Start with immutable UTF-8 JSON/JSONL records and a local relational store (e.g. SQLite with explicit adjacency and reverse-dependency tables) for scoped lookup and deterministic export. A small exact similarity implementation is optional after rights clearance. No graph DB, whole-Bible ingestion, remote model or custom app required for engineering fixtures. Keep human-readable views and machine-readable identities consistent; use transactional selections, bounded workers and checkpointing when scaling. Store large raw permitted artifacts out of Git with pinned digests and access restrictions. Validate graph and index manifests, separate caches by operation/purpose, and rebuild only derived inputs actually changed; invalidate conclusions/reader notes whose underlying evidence changed even if vector bytes do not.

RFD 0001 §11 controls scale and economics, including rough 31,102 address / 1,536 float32 vector (~182 MiB) illustration, before metadata/indexes, not a promise or corpus count for every edition. Measure exact input dimensions, multiplicity, indexing footprint, actual source/permission and reviewer cost. A future whole-Bible graph is research, not a release prerequisite.

| ID | Engineering / research target | Expected observation |
| --- | --- | --- |
| K01 | Same navigation label, different source or numbering | Separate identity and explicit mapping; no fabricated missing unit |
| K02 | Change normalization/tokenization, variant or source digest | Round-trip spans or reject uncertain mapping; affected dependency review only |
| K03 | Same lemma, contrasting contextual senses; unconfirmed candidate set | Discovery nominates; RFD 0002 confirms/excludes/blocks; no automatic applicability |
| K04 | Similar verses with opposite polarity or different speaker | False match reported, not accepted equivalence or governing policy |
| K05 | Plausible but invalid bridge hop, alternative route | Preserve nomination and rejection; no unqualified reader link |
| K06 | Mixed model or unverified cross-language embedding space | Block invalid comparison or label experiment; manifest and independent labels required |
| K07 | Relevant superseded policy or prior unsupported rationale in retrieval | Available as permissible history only; correct current scope/authority and independent critique |
| K08 | Unauthorized source, derived vector export or reference exposure | Refuse operation even if storage allowed; freeze source-first runs before comparison |
| K09 | Imported incomplete round-trip or claimed audit without source/approval | Report missing mapping/rights/eligibility; no hidden reconstruction or new authority |
| K10 | Relationship/policy change and unchanged vector text | Assess affected evidence/note/rendering, reuse unaffected allowed vectors/approvals |
| K11 | Frozen release replay after new source, policy or index | Same approved text and eligible projection from exact manifest; no draft fallback |
| K12 | Missing context, source or admissible edge in reader | Show uncertainty or abstain, do not invent verse/evidence |
| K13 | Development and held-out closely parallel passages | Keep family split, disclose leakage, measure independent labels and reviewer burden |
| K14 | No vector budget or failed retrieval test | Accurate otherwise qualified text remains possible; report research limitation |

## 9. Decisions sought

Agree on identity and span contracts, minimal schema and rights boundaries, evidence/relationship review, baseline retrieval and import report; pick actual source snapshots and permissible operations only once qualified participants and source rights are established. Rehearse a synthetic import, packet, changed-edge impact and frozen round trip before real corpus generation. Prototype only what supports the agreed Stage A exercises, then expand on observed value. Invite existing translation projects to critique and adopt parts of the interface under their own authority. No claimed verified bridge research, whole-Bible indexing, source clearance or endorsed edition follows from adopting this proposal.

### Revision history

- **0.1 — December 29, 2026:** Initial Scripture knowledge and interchange contract; source and span identities, typed evidence, separate model spaces, bridge-path hypotheses, source-first context, scoped authority, staged retrieval, independently governed imports and reader projections.
