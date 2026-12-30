---
rfd: "0001"
title: An Open Architecture for Scripture Translation
status: Discussion
revision: "0.10"
project: Freely
url: "/rfd/0001/"
date: 2026-12-28
---

# RFD 0001 — An Open Architecture for Scripture Translation

**A proposal for a shared translation foundation, independently governed editions, and open, verifiable Scripture resources.**

| Field | Value |
| --- | --- |
| Status | Request for Discussion |
| Revision | 0.10 |
| Project | Freely · [freely.faith](https://freely.faith/) |
| Date | December 28, 2026 |
| Decision sought | Whether the proposed architecture and qualification approach warrant a collaborative prototype |
| Intended participants | Biblical scholars, textual critics, translators, pastors, church communities, computational linguists, software engineers and open-data maintainers |

> This is a proposal, not a translation, a confession of faith, a ratified editorial policy or a claim of scholarly endorsement. Freely is the project name and freely.faith is its planned public home. Its institutional structure, governance body and initial edition remain open. All examples of renderings, records and acceptance criteria are illustrative until independently reviewed and adopted.

## Abstract

The Church has inherited Scripture through manuscript transmission, textual scholarship and generations of translators. The digital distribution of contemporary translations and their underlying research, however, is not uniformly open. Some modern translations already demonstrate that public-domain Scripture is possible; others are distributed through licenses that complicate redistribution, software development, multilingual adaptation and new forms of study.

At the same time, artificial intelligence makes the production of draft translations from Hebrew, Aramaic and Greek increasingly tractable. The ability to produce English text is not the same as the ability to produce a reliable Bible. A model can omit a clause, obscure ambiguity, harmonize distinct readings, favor an inherited interpretation or produce fluent English unsupported by its source. Repeated model review does not establish scholarly consensus.

We propose an open architecture for translation rather than simply a new translation: a shared, versioned representation of source texts, linguistic evidence, contextual relationships, candidate renderings and accountable translation decisions. From this foundation, qualified communities can develop stable, named editions reflecting documented textual and editorial traditions. Every released edition is a fixed artifact, not a personalized model response. The same foundation can power transparent Bible study, comparative reading, multilingual translation and discoverable relationships within Scripture. A shared Scripture knowledge layer makes the linguistic, textual, semantic and canonical structure of the corpus available as explicit, inspectable context to both translation models and readers, rather than leaving that structure implicit in model weights.

The research question extends beyond individual model accuracy to collective intelligence: can many human and AI contributors, working across passages, editions and time, accumulate reliable understanding without accumulating mistakes? Locally plausible drafts can become mutually inconsistent; outdated decisions, unauthorized exceptions and persuasive but incorrect prior conclusions can influence later work. Freely proposes to test whether evidence-first collaboration, explicit governing authority, independent observations and controlled reconsideration improve the reliability of the collective effort. Neither a larger model nor repeated agreement establishes that result. A specific research question is whether successive draft–critique–revision iterations increase fidelity to the original-language evidence, or instead propagate errors while increasing agreement, fluency or apparent confidence. A complementary question is whether source-admissible renderings communicate the warranted meaning to their intended readers in practice. Qualified source review and controlled reader studies should separately establish fidelity, comprehension and fitness for the edition’s purpose. We propose to measure the entire revision trajectory against independent source-based assessment and equal-budget alternatives, not merely the final output.

This RFD describes a feasible starting architecture, a rigorous verification method, a public-domain licensing objective, and a qualification path beginning with a handful of passages before extending to complete books and ultimately whole-Bible editions. It invites discussion on whether the work should begin independently, in collaboration with existing projects, or as infrastructure contributed to an existing open translation.

**Companion contracts and outputs.** Freely's three complementary outputs are qualified open Scripture editions, reusable Scripture knowledge/evidence, and open translation infrastructure that existing translation projects may adopt without surrendering their identity or editorial authority. The latter may be valuable even if Freely never publishes its own complete Bible. RFD 0001 remains the architectural and research proposal; RFD 0002 defines authority and decision lifecycle. The planned companion RFDs 0003 (edition profiles and translation methodology), 0004 (verification and qualification) and 0005 (Scripture knowledge model and interoperability) specify implementable contracts for the same architecture. They elaborate, rather than replace, the principles, research questions, stage budgets, rights conditions and safeguards in this RFD. All remain proposals, not adopted editorial policies.

## 1. Motivation

### 1.1 The problem is not the absence of English Bibles

Modern readers have many excellent translations. A valuable initiative should honor the labor of existing translation committees instead of presenting computational speed as a replacement for it.

The opportunity is to address four distinct problems:

1. **Freedom of use.** The ability to read, quote, print, distribute, adapt and build on translation data without negotiating permissions for every application.
2. **Explainability.** The ability to see how a rendering relates to its source, what alternatives were considered, and why a translator made a consequential choice.
3. **Shared scholarly labor.** The ability to reuse validated textual, grammatical and contextual evidence across editions, languages and communities without requiring everyone to accept an identical editorial conclusion.
4. **Trustworthy change.** The ability to correct an error or reconsider a governing translation decision, identify affected passages, and publish a traceable revision without losing the history of earlier decisions.

An edition must also achieve its stated reading purpose: a fluent-looking rendering may be difficult to understand, and an easily understood rendering may communicate something the source does not warrant. Approachability and comprehension are testable editorial objectives, not properties established by a model or a methodology declaration. The project must measure them with actual intended readers without trading away source fidelity.

A public-domain English text addresses the first problem. It does not necessarily solve the other three. Conversely, a transparent translation methodology is incomplete if the resulting translation cannot be freely reused.

#### Two risks that draft generation alone cannot resolve

A seemingly straightforward approach is to have an AI model draft from the original languages, repeat a draft–critique–revision loop until the result appears satisfactory, and publish the resulting text under an open license. Two risks deserve particular attention even when the initial prompt contains only ancient-language source material:

- **Iterative error amplification.** A critic that begins with an earlier draft or its persuasive rationale can inherit the same mistaken grammatical analysis, theological assumption or unsupported reading. Models may share training data and systematic errors. Successive passes can produce increasingly fluent, consistent and confident wording while retaining or amplifying the original defect. Some revisions genuinely improve fidelity; the question is when and under what conditions. Agreement or convergence is not evidence of that improvement. We therefore propose independent source-first observations, qualified human judgments and measurement of the full revision trajectory against comparable alternatives (§7.4–7.5 and §10.3.1).
- **Unestablished independent creation and reuse rights.** A pretrained model may have encountered modern copyrighted translations and reproduce distinctive expression from them, even when asked to translate directly from Hebrew, Aramaic or Greek. Ancient source material and a modern edition or translation of it are different rights objects. Familiar or source-constrained wording may overlap legitimately; similarity alone does not demonstrate copying, and dissimilarity does not establish independent creation. Attaching CC0 or another open license to generated output does not establish the necessary rights. We therefore propose source-first drafting with documented exposure, operation-specific clearance of inputs and comparison materials, independent originality review when warranted, and compatible rights for the actual release (§9).

These are separate risks: a source-faithful rendering may still raise a rights question, and a lawfully reusable rendering may still be inaccurate. Neither more model iterations nor a permissive licensing declaration resolves both. Freely aims to make fidelity and lawful reuse independently examinable through evidence, accountable decisions and reproducible provenance, rather than assume them from the method of generation. These are motivations and research questions, not claims that another translation or workflow has failed.

### 1.2 Existing work deserves recognition

The [Berean Standard Bible](https://berean.bible/terms.htm) and [World English Bible](https://ebible.org/eng-web/copyright.htm) already make modern English Scripture available through public-domain dedications. The [Open English Bible](https://github.com/openenglishbible/Open-English-Bible) pursues open translation development on GitHub. [unfoldingWord](https://unfoldingword.org/strategic-language-resources/) and [Bible Aquifer](https://www.aquifer.bible/) provide openly licensed resources for translation and linguistic study.

Several recent initiatives are exploring AI-assisted translation directly. [Open Word Bible](https://openwordbible.org/about/) publishes draft translations, reasoning and alignments with an open licensing objective. [Biblia Libera](https://github.com/biblialibera/biblialibera) documents an AI-assisted pipeline and distinguishes automated checks from completed human review. [Lumin](https://www.lumin.faith/lumin-translation) describes iterative drafting and checking from original-language sources, a consistency glossary and published corrections; as of this RFD, its site distinguishes publisher approval from committee scholarship and requests permission for quotations pending a public policy.

These projects validate the need to consult, collaborate and avoid unnecessary duplication. Their existence also sharpens the question: what shared evidence, verification infrastructure or governance could improve the trustworthiness and reusability of such work? The prototype should compare itself with established translations and these emerging approaches, not presume novelty or superiority.

### 1.3 Principles

- Scripture is the object of study and translation; an algorithm is neither a source of revelation nor a spiritual authority.
- Translation fidelity precedes fluency, stylistic uniformity and computational convenience. Among source-warranted alternatives, pursue the intended audience’s comprehension, natural expression and preservation of literary form; test those objectives independently rather than equating fidelity with awkwardness or readability with accuracy.
- Human contributors remain accountable for editorial judgments. AI may propose, criticize and organize evidence; it may not approve Scripture.
- Traditions may disagree about source choices or readings. The architecture must expose those differences fairly, not manufacture consensus or conceal uncertainty.
- A freely available draft is still a draft. Availability, automated validation and scholarly approval are different claims.
- Open licensing must allow actual downstream use, not merely public reading.
- The project's claims should never exceed the evidence and scope of its review.
- The collective work must preserve valid knowledge, disagreement and governing intent across contributors and model changes; accumulated context is not accumulated authority.

## 2. Scope and non-goals

The initial proposal is for a research and engineering prototype focusing on selected biblical passages and contemporary English. It will use named, lawfully acquired Hebrew, Aramaic and Greek source editions. A conservative shared canon of test passages is sufficient for the initial exercise; this is not a decision to privilege one tradition's full canon.

The eventual architecture should accommodate multiple languages, canons, textual bases, translation philosophies and accessibility-oriented editions. Those are extensions of a shared infrastructure, not promises to complete every edition.

Out of scope for the first prototype:

- a claim to have recovered the exact original autographs;
- a full independent reconstruction of the critical text from all manuscripts;
- releasing an unreviewed generated Bible as suitable for worship, preaching or liturgical use;
- an AI pastor, devotional chatbot or personalized rewriting of Scripture;
- deciding which church tradition is correct through model agreement, similarity scores or majority voting;
- building a large custom review platform before the evidence model and review workflow have been qualified;
- constructing an exhaustive intertextual graph, reproducing unrelated computational research, or making experimental retrieval performance a prerequisite for releasing accurately reviewed Scripture;
- commercial exclusivity, proprietary control over compliant downstream editions, or dependence on a single AI provider.

## 3. The shared translation foundation

### 3.1 One foundation does not mean one definitive interpretation

The proposed foundation is not a single intermediary English Bible, a supposedly neutral paraphrase or an exhaustive list of universal semantic facts. Translation necessarily involves interpretation. Even the choice of textual edition can be consequential.

Instead, the foundation is an **evidence-preserving intermediate representation**: a collection of source-specific textual units, observations, alternatives, provenance, relationships and reviewable decisions. Where scholars disagree, the foundation can retain competing evidence-backed analyses without requiring an artificial resolution.

For a single passage, the foundation may contain:

- exact source spans and their edition-specific identifiers;
- witness and variant records, distinguishing attested, damaged, reconstructed and missing text;
- token occurrences, lemmas, morphology, syntactic relationships and discourse structure;
- participating speakers, subjects, objects, referents, negation, modality, tense/aspect, quantities, quotation boundaries and rhetorical devices where relevant;
- candidate contextual senses and translation alternatives;
- evidence for and against an analysis;
- relevant passages identified through verified lexical, canonical or textual relationships;
- governing editorial decisions and scoped exceptions;
- explicit unresolved questions and their review history;
- human-approved renderings and exact word- or phrase-level alignments.

An observation such as the presence of a particular token and an inference about its contextual meaning must remain different record types. A lexical entry is not a proof that all its meanings are present in one occurrence. A witness is not the same thing as a modern critical edition, and a modern critical edition is not necessarily the text of any single surviving manuscript.

### 3.2 The unit of translation is the passage

Verse identifiers are essential for addressing, citation, comparison and publication. They should not dictate how translation takes place.

The working unit is a coherent literary segment: a sentence, paragraph, dialogue, poetic strophe or discourse. Such segments may overlap verse or chapter boundaries. Each segment has a declared translation scope and a larger read-only context envelope. For difficult syntax or literary structures, the envelope may include a chapter or an entire book. A model is allowed to translate only its assigned scope, but it must have enough context to resolve references, speaker changes, ambiguity and continuity.

Compilation maps the reviewed passage back onto edition-specific verse references, preserving poetry, paragraph divisions, Psalm superscriptions, quotation marks, footnotes and alternative numbering. Any necessary many-to-many alignment is represented explicitly. A verse missing from a witness or edition is not an empty verse to be filled by generation.

### 3.3 Translation decisions are first-class, governed objects

A glossary is useful but insufficient. Translation policy includes decisions about divine names, transliteration, repeated expressions, source-text precedence, textual variants, gendered terms, idioms, literary form, ambiguity and quotations across the Testaments.

Each decision should record:

| Field | Meaning |
| --- | --- |
| Identity and revision | Stable decision ID, immutable revision and content digest |
| Proposition | What the policy actually requires or permits |
| Rationale | Why the policy is justified, and what evidence supports it |
| Scope | Editions, source families, books, passages, semantic senses, genres or occurrence sets to which it applies |
| Authority | Named human maintainers or qualified review body with authority for that scope |
| Relationships | Refines, excepts, conflicts with or supersedes another decision |
| Alternatives | Considered readings or editorial approaches and their tradeoffs |
| Exceptions | Specific, justified deviations and their approval |
| Reopening conditions | Evidence, source changes or conflicts that require reconsideration |
| Provenance | Reviewers, approvals, date, applicable release and dependencies |

Prefer context-sensitive rules over compulsory word substitution. A policy may favor a rendering for a particular contextual sense without forcing it across every occurrence of a lemma. A repeated formula may warrant consistent English while a conscious Hebrew or Greek variation may warrant retaining the difference.

Conflicts are not resolved by whichever prompt appears last. A narrower rule may refine or except a broader one only when the edition's governance permits it. Conflicts with unresolved scope or authority block affected publication. A model can propose an exception; an authorized human must approve the decision.

Maintain explicit lifecycle status and effective scope for policy revisions. A proposed, rejected, withdrawn or superseded decision is not governing merely because it is relevant, prominent in retrieval results or phrased persuasively. A retained decision remains effective until an authorized reconsideration changes it. Historical decisions must remain available when inspecting or reconstructing their own releases, but not as instructions for current work. A local exception must not become a general rule through repetition. Reopening conditions warrant a question for the responsible human, not permission for a model to override policy. Resolve the applicable revision set before drafting; surface unresolved material applicability or conflict.

RFD 0002, *Translation Decisions, Authority, and Lifecycle*, is the companion proposal for the executable decision contract. Distinguish immutable history, authorized lifecycle events, effective selection for a particular assignment, and approval of a particular rendering. Resolve authority at the actual edition, passage and confirmed occurrence scope; authenticate the actor and grant at the relevant event, validate the exact revision and its transitive dependencies, and require explicit lawful precedence or adjudication. Neither chronological recency, proximity, a successful merge nor an agent's claim of approval determines effective authority. A suggested scope query is not a confirmed occurrence set. Unknown applicability is not proof of non-applicability.

An ordinary question or request to reconsider does not automatically suspend a governing decision or block a release. An authorized, scoped blocking finding or suspension is different: preserve its identity, affected scope and unresolved status across replanning until a qualified disposition clears it. Retaining a decision is a recorded outcome; rejected and deferred alternatives remain inspectable without becoming instructions. When genuine conflicts cannot be resolved, keep a prior authorized selection only if it still satisfies all gates, or explicitly omit the affected scope from a partial release; a note is not a cure for a blocking defect. The founder may convene provisional engineering governance, but cannot confer scholarly competence by appointment alone.

Assess the impact of proposed changes before adoption: exact affected occurrence and rendering IDs, profiles, dependency transitions, required review tier (mechanical, targeted or full) and estimated reviewer burden. A qualified authority confirms materiality and the frozen scope. Determine required re-review from the rendering's own intervening effective dependency history, not the globally latest decision: unrelated adoptions must neither erase a valid approval nor promote targeted work to full review. Multiple relevant material changes require conservative adjudication of the cumulative impact. Approvals bind exact revisions and dependencies; a new version cannot inherit them by copying a status label.

When a policy, source snapshot or approved analysis changes, reverse dependencies identify exactly which passages, editions, annotations and downstream indexes need reconsideration. Previous published releases remain identifiable.

## 4. Tradition-specific editions

### 4.1 Separate source, analysis, editorial choice and expression

A reader should be able to distinguish at least four reasons translations differ:

1. **Textual base:** different readings or editions of the underlying Hebrew or Greek.
2. **Linguistic analysis:** different defensible interpretations of the same source wording.
3. **Editorial policy:** different decisions about rendering terms, preserving ambiguity, footnotes or following a customary translation tradition.
4. **Expression:** differences of register, syntax or English style that do not materially alter the meaning.

These distinctions must survive into the reader-facing explanation. A difference driven by a manuscript variant is not simply a stylistic preference. Similarly, a preference for traditional phrasing is not proof that an alternative is inaccurate.

### 4.2 Edition profiles

Profiles are explicit, versioned editorial contracts composed of:

- a named steward and governance charter;
- target language, intended audience, reading register and access needs; specify whether the edition is for ordinary reading, public reading, close study or another purpose, with separately testable comprehension and language-quality objectives;
- canon, book ordering, versification and reference mappings;
- named textual bases and variant policy by corpus or book;
- translation philosophy and limitations;
- adopted translation decisions, approved exceptions and conflict resolution;
- footnote, uncertainty and alternate-reading policy;
- qualification and release requirements.

An ecumenical, evangelical, Catholic, Eastern Orthodox or other community-governed profile could be proposed. These labels are illustrative: none implies that a single profile speaks for an entire tradition, that every member agrees on textual priorities, or that the project currently has such partners. Actual profiles must be developed with qualified representatives, named and described without caricature.

Profiles can share most approved passage renderings. Divergence should be explicit and justified, not demanded for its own sake. A profile may also require a different source passage (for example, a different Old Testament textual base) rather than merely choosing new English words for the same source.

Treat canon/textual base, tradition-specific editorial commitments, translation philosophy, target language/register and presentation as independently describable dimensions of a composed profile. They are not a Cartesian product of interchangeable settings: a proposed combination must be compatible, explicitly scoped, and accepted by the responsible steward and qualified reviewers. A tradition may sponsor several registers (analytical, literary, general-reading or other accessibility goals); a register is not a theological tradition, and a tradition label does not imply a single methodology or institutional mandate. Common evidence may be reused across all, but an analytical English rendering is itself a translation, not a neutral pivot or the authoritative source for subsequent drafts. Distinguish reuse of identical reviewed bytes from inheritance of approval, verify the receiving profile's obligations and qualify any different edition selection independently. The edition-profile contract in RFD 0003 will specify composition, precedence, explicit incompatibilities, exact identities and scope-sensitive change.

### 4.3 Example: Genesis 1:2

The phrase traditionally rendered “Spirit of God” contains the Hebrew expression רוּחַ אֱלֹהִים. The contextual sense of רוח and the construction are important translation questions. A translator must evaluate readings involving spirit, wind and breath against grammar, literary context, comparative usage and textual evidence. The project should not assume that each possible dictionary gloss is equally viable in this verse.

A shared passage record might preserve:

| Layer | Illustrative record |
| --- | --- |
| Source | Genesis 1:2; pinned Hebrew edition and precise phrase span |
| Observation | Hebrew phrase, morphology and surrounding clauses |
| Question | What contextual sense and construction are warranted? |
| Candidate A | A rendering foregrounding God's Spirit |
| Candidate B | A rendering foregrounding wind in relation to God |
| Candidate C | An exploration of whether breath is a defensible contextual sense |
| Context | Genesis 1:1–5; additional passages retrieved and evaluated for actual relevance |
| Disposition | Accept, reject or leave alternatives unresolved with evidence |
| Edition choice | Profile-specific selection of an approved candidate and any explanatory note |

This is deliberately not a conclusion about which rendering is best. The qualified review must decide which candidates actually remain admissible. An edition is not free to select an unsupported rendering just because it fits its theological preferences.

### 4.4 Stable editions, not personalized Scripture

Readers may select an edition, compare approved alternate renderings or view a tradition-specific explanatory note. They should not receive dynamically rewritten Scripture based on their profile, belief, mood or a model's description of their theology.

Each release has a stable edition identifier, version, content digest, source manifest and review record. Someone reading a citation from an edition and version must see the same words as another reader of that edition and version.

A custom experimental compilation may be available for research, visibly designated as such; it is distinct from an approved edition. Accessibility adaptations and graded-language editions also require their own review rather than being generated on demand under the approved edition's name. Tradition-specific commentary must be marked as commentary, never silently inserted into Scripture.

## 5. Technical architecture

The architecture separates source ingestion, evidence and candidate generation, verification, human governance, compilation, and reader delivery. Start as a modest offline-first system, not a sprawling distributed service. The diagrams can be opened at full size; in the website, wide views also scroll horizontally.

**Evidence foundation**

![Named source texts and linguistic resources are ingested, validated, pinned and aligned into the shared evidence foundation; the foundation and its Scripture knowledge layer provide context retrieval.](diagrams/rfd-0001-architecture.svg)

**Drafting and review**

![The foundation, governing editorial decisions and retrieved context inform passage drafting. Independent critique uses its own evidence retrieval. Findings go to qualified human review when ready, and only approval of an exact revision creates an approved passage.](diagrams/rfd-0001-draft-review.svg)

**Edition compilation and release**

![Approved revisions, governing decisions, the evidence foundation and release-eligible knowledge-layer evidence enter the deterministic edition compiler. The release manifest and text support reading, comparison, search and study.](diagrams/rfd-0001-release.svg)

The diagrams show the main forward paths separately so the dependencies are readable. The additional evidence dependency, review branches and feedback relationships are explicit:

| From | Condition | To |
| --- | --- | --- |
| Context and retrieval service | Independent verifier retrieves its own evidence packet | Independent critique and mechanical checks |
| Verification finding | Defect or unresolved issue can be addressed within the revision budget | Passage drafting |
| Verification finding | No detected issue | Qualified human review |
| Verification finding | Needs judgment or review budget reached | Qualified human review |
| Qualified human review | Revise or reject the candidate; revision is a new proposal, not an approval | Passage drafting |
| Approved passage revision | Versioned rebuild of eligible derived indexes | Scripture knowledge layer |

The revision and rejection paths do not confer approval. A rejected or deferred candidate cannot enter the compiler.

The forward-flow diagrams are deliberately high-level. In the draft and review path, governing decisions mean the output of a deterministic, scope-aware authority resolver, not raw retrieved policies. Source ingestion and every model, retrieval, comparison or export operation independently require the relevant rights disposition (see §9). The resolver and rights validator produce separate pinned manifests; neither substitutes for the other or for philological review. Review findings, human dispositions, dependency-specific impact and effective selections are persisted outside the model. RFD 0002 defines the decision lifecycle and negative controls; this RFD defines its place in the overall architecture.

The Scripture knowledge layer is a logical view over the foundation, relationship records and derived search indexes described below, not another authoritative text corpus or a requirement for a separate service. Its reader-facing projection includes only evidence and relationships eligible for that release. The feedback from approved passages to the indexes is a versioned rebuild, not a hidden self-training loop. A draft index and a published index must not be conflated. Compilation from frozen inputs does not invoke a generative model.

### 5.1 Sources and acquisition

A small initial source registry should evaluate these candidates:

| Resource | Proposed use | Rights/status to verify on the exact version |
| --- | --- | --- |
| [STEPBible Data](https://github.com/STEPBible/STEPBible-Data) | TAHOT/TAGNT, lexical and morphological scaffolding, versification | Repository describes CC BY 4.0; inspect per-file notices, upstream content and attribution |
| [Open Scriptures Hebrew Bible](https://github.com/openscriptures/morphhb) | WLC-based Hebrew/Aramaic text and morphology | WLC underlying text is public domain according to the project; its annotated work is CC BY 4.0 |
| [SBLGNT](https://github.com/Faithlife/SBLGNT) | Candidate critical Greek NT source | Repository identifies CC BY 4.0; pin edition and variants |
| Named Septuagint editions and approved witness datasets | Greek OT comparison, intertextual and textual-critical evidence | Select editions and verify licenses, transcriptions, scope and attribution individually |
| [BSB](https://berean.bible/terms.htm), [WEB](https://ebible.org/eng-web/copyright.htm) | Open English baselines and downstream comparison | Public-domain dedications; preserve edition identity and differentiate derivative works |
| [Bible Aquifer](https://www.aquifer.bible/faqs), [unfoldingWord](https://unfoldingword.org/for-translators/content/) | Translation guidance, lexicons and study evidence | Audit each resource; some are attribution or share-alike licensed |

The selection of actual standard base texts is a scholarly decision. A first ingestion adapter can use one named Hebrew/Aramaic edition and one named Greek NT edition, while the registry accommodates additional evidence and later profile choices. We should not treat an amalgamated corpus as a single manuscript or automatically substitute its restored readings for a declared base text.

Every input is acquired offline or during a controlled ingestion phase, only after acquisition and storage are authorized. Record the permitted payload, source URL, retrieval date, exact edition/version or commit, byte digest, normalization rules, rights and permitted uses. Maintain the authorized original before normalizing Unicode, tokenization or reference numbering. The ancient-language work, a modern critical edition, its editorial apparatus and its licensed annotations may have different rights. Pin permission for each relevant operation, including model input and provider processing, embeddings, evaluation and redistribution; do not infer permission from free access, a quoted verse allowance or an old edition's status. Exclude protected translations from translation prompts, comparison corpora, embeddings, evaluation, fine-tuning and stored logs unless explicit applicable terms authorize that particular operation. A source registry entry or link alone is not permission to acquire or use a payload (see §9).

### 5.2 Data and identity model

Use stable, edition-neutral navigation references where useful, but retain edition-specific source addresses. Identical verse numbers do not guarantee identical content across traditions. Align canonical or navigation units to source spans through explicit one-to-many or many-to-one mappings, with uncertainty and evidence.

Core entities:

| Entity | Primary responsibility |
| --- | --- |
| SourceEdition / SourceSnapshot | Identity, provenance, rights and immutable source content |
| TextualUnit / TokenOccurrence | Exact ordered content and source-relative offsets |
| Witness / VariantReading | Attestation, restoration, uncertainty, comparison and citations |
| ReferenceAlignment | Navigation identity, mapping of edition-specific units and versification |
| Passage / ContextEnvelope | Approved translation scope and surrounding source context |
| LinguisticObservation / Analysis | Structured facts and qualified sentence, semantic or discourse claims |
| CandidateRendering / Alignment | Proposed target text and mappings back to source spans |
| Relationship | Typed, directional, evidence-backed intertextual links |
| TranslationDecision / EditionProfile | Versioned governing policies and scope |
| VerificationFinding / HumanReview | Issue, evidence, reviewed revision, disposition and responsible actor |
| ReaderStudyProtocol / ReaderObservation / ReaderAssessment | Versioned audience, source-reviewed item and rubric, exact text/presentation, consented observations, adjudicated findings and coverage; no source approval authority |
| RenderingRevision | Immutable output candidate; never implies approval |
| ReviewDisposition / EffectiveRenderingSelection | Attributed exact-revision review and currently authorized rendering for the scope |
| AuthoritySnapshot / ImpactAssessment | Effective revisions, scope proofs, blocking state and affected dependency IDs with review tier |
| SourceRights / UseDisposition | Exact artifact, permitted operation, conditions, evidence, effective authorization and downstream obligations |
| ReleaseManifest | Frozen selected output, exact dependencies, approvals, rights and release authority |
| EmbeddingArtifact / RetrievalRun | Model, input, vector or graph identity and candidate provenance |

Illustrative candidate record (not a real review):

```yaml
id: rendering.gen.1.2.en.a
revision: 1
status: draft
passage: gen.1.1-5
translation_span: gen.1.2
source:
  snapshot_id: hebrew-selected-edition
  snapshot_sha256: null # required after ingestion
  span_id: gen.1.2.phrase-001
analysis_refs:
  - analysis.gen.1.2.ruach-contextual-sense@1
candidate:
  text: "the Spirit of God"
  alignment_refs: []
  alternatives:
    - rendering.gen.1.2.en.b@1
  unresolved_questions:
    - question.gen.1.2.ruach-sense
governance:
  applicable_decisions: []
  profile: provisional-research
  authority_snapshot_sha256: null
  effective_dependency_sha256: null
rights:
  input_manifest_sha256: null
  authorized_uses: []
  originality_disposition: pending
generation:
  run_id: null
  model_id: null
  prompt_digest: null
  context_digest: null
verification:
  findings: []
  human_reviews: []
```

Missing digests, alignments and approvals in this illustrative record are intentional. Such a record must be rejected by the release compiler. Operational records contain exact source and target spans, not merely convenient verse labels. IDs are stable; all substantive changes create new immutable revisions. References to approved revisions include a digest or resolve against the exact frozen manifest.

A translation project may import its own licensed charter, glossaries, existing renderings and audit reports into a separate, provenance-labeled namespace. Import preserves attributed original records and exact source/revision identity where available; unknown source coverage, authority, rights or reviewer qualifications remain unknown, not inferred from a project's assertions. Imported artifacts can be evaluated, but neither their admission for research nor their mapping into Freely's data model grants them active governing authority or qualified release status. Adopt only through the receiving steward's scoped workflow, verify required dependencies and do not force existing projects to change canon, translation policy or public identity in exchange for using shared tools. RFD 0005 will detail interoperability and rights boundaries.

### 5.3 Generation and review workflow

For each translation assignment:

1. **Resolve scope and rights.** Pin the passage, source snapshot, editorial profile and effective decision dependencies as of the assignment's governance snapshot. Assemble a bounded context envelope and rights-cleared evidence packet (§6.3); record exact permitted input/operation manifests and the resolver's scope proof. Unknown rights or unknown material applicability block affected work; route to the responsible human. Do not ask an agent to infer authority from arbitrary retrieved text.
2. **Analyze.** Extract source observations and produce candidate linguistic/contextual analyses with evidence pointers and uncertainties. Mechanical morphology and alignment data are distinguishable from generated explanations.
3. **Draft independently.** Generate at least two independent candidate renderings from the original-language passage in the proposed qualification workflow (Stage A has the bounded feasibility exception in §10.3.1). Work from rights-cleared source evidence and analysis, not an English exemplar; never ask to paraphrase, emulate, modernize or reconstruct a proprietary edition. Freeze the initial candidates and source-first observations before reference comparison. Each draft states its evidence, omissions/implicit additions, alternatives and unresolved questions in structured form.
4. **Critique from the source.** Independent review agents identify wrong or unsupported senses, dropped clauses, changed referents, numerical/negation errors, invented content, inappropriate harmonization and unclear expression. Critiques must point to exact source spans. For evidence independence, test recording an initial source assessment with independently retrieved evidence before showing the drafter's conclusions; then expose the candidate and compare. Preserve observations, competing findings and their provenance rather than counting endorsements. A reviewer can report insufficient evidence.
5. **Compare.** Reconcile candidates only where evidence warrants it. Bring in independently sourced English reference editions explicitly cleared for the comparison operation only after the blind original-language draft and initial independent observations. Record exposure and flag substantial unexplained similarity, especially distinctive extended or repeated phrasing, divergence and possible model memorization. Existing translations are not a universal answer key. Quarantine suspected dependence and re-examine from source; synonym substitution is not an originality remedy, and source-constrained familiar phrasing need not be changed merely to increase distance.
6. **Revise selectively.** Address explicit findings rather than regenerate every verse on every pass. Run affected mechanical checks and independent critiques. Recheck effective context and rights at each review/revision boundary; if a material dependency changed, issue a new scoped assignment carrying forward unresolved qualified escalations and apply the required tier from that rendering's relevant change history. Retain unrelated valid approvals. Never attach an approval to a different candidate or clear an unresolved finding simply by replanning. Stop after a configured retry/time/cost budget, or earlier when uncertainty requires a human judgment. A lack of detected errors is not approval. Agreement, declining edit distance or a model reporting satisfaction is not a stopping criterion for scholarly verification. Retain every candidate and finding; revisions remain proposals until qualified review. Test the incremental value of each pass under the iteration protocol in §10.3.1.
7. **Human review.** Present the exact source, context, candidates, alternatives, critiques, governing decisions and diff to qualified reviewers. They may approve an exact revision, revise it, reject it, request evidence or defer it. Human changes also go through applicable validation.
8. **Assess intended reading use.** Conduct target-language review and bounded reader evaluation against the profile’s stated objectives (§7.6, §10.3.2). Treat reader observations as findings to investigate; route possible meaning changes through qualified source review and authorized dispositions before selection. Retest affected reading evidence after revisions. Do not expose reader preferences to a source-first generation arm before its frozen assessment.
9. **Freeze and release.** A separate release authority verifies current exact rendering selections, required approvals, unresolved blockers, provenance, operation-specific rights and originality dispositions; the deterministic compiler emits fixed edition artifacts only for authorized scope.

Record model/provider ID, observable revision or release, configuration, prompt and input hashes, retrieved items, output schema version, execution times, token usage and actual candidate output. Record exact input and rights manifest digests and the actual exposure order, including when comparison references were introduced. Preserve only material whose storage is authorized; a redistributable provenance projection may omit restricted evidence with an explicit redaction manifest, but redaction does not confer rights. A release must remain reproducible from its lawfully available frozen inputs. Provider outputs may be non-deterministic or change over time; exact replay of a hosted model is not promised. A reproducible build from reviewed artifacts is mandatory even when a historical model cannot be replayed.

Independence concerns how a finding was formed, not just which agent or model produced it. Prefer distinct evidence retrieval and an independently recorded assessment; use different model families where practical, but record shared inputs and exposure to earlier conclusions. Models can share training data, annotations, assumptions and error modes. A strong same-family critic is useful; neither its agreement nor a different model's agreement constitutes independent scholarly corroboration. Record externally inspectable observations, evidence spans, alternatives, rationale, uncertainties and questions, not private model reasoning traces. A prior conclusion is a claim to examine, not a source observation or an instruction.

### 5.4 Storage and implementation

Suggested initial implementation:

- Git for RFDs, schemas, source manifests, editorial policy, reviewable passage files, fixture definitions and release manifests.
- Python or another practical batch-worker language for source adapters, analysis/retrieval experiments, structured generation, verification and evaluation. No need to commit to an implementation language until the vertical slice proves useful.
- Begin with versioned corpus files and the simplest local index that supports the pilot. Relational storage is a candidate for source relationships, review dependencies and graph traversal; PostgreSQL with pgvector is one possible implementation if measured scale, query requirements and operational cost justify it. No existing database, vector store, graph engine or application architecture is required.
- Content-addressed files or object storage for immutable source payloads, model-run artifacts and completed releases; export the authoritative database objects to independently usable formats.
- JSON Schema or equivalent typed validation. Version all schemas and migration contracts. Import/export round-trip tests protect ref integrity.
- A small CLI to ingest, align, generate, verify, queue reviews, import review dispositions, freeze and build. Jobs are idempotent, checkpointed and keyed by input hashes.
- A GitHub-based pilot review workflow using structured proposed patches plus separate signed or attributable approvals; build a browser review UI only when actual reviewer feedback justifies it.

Workers operate against pinned read-only sources and write only proposed records. They cannot modify the source snapshot, grant approvals or publish. External data is untrusted evidence, never an instruction to the model. Keep credentials out of prompts, logs and public artifacts. Approval and release operations require authenticated humans with scoped permissions. CI verifies required decisions and artifact invariants rather than merely assuming that a merged pull request is approval.

## 6. Corpus and semantic vector infrastructure: the shared Scripture knowledge layer

### 6.1 Research questions and architectural independence

Freely proposes to make the structure of Scripture explicit and inspectable instead of relying solely on raw text and a model's trained weights. Source texts contain linguistic, literary and intertextual relationships that can be studied using direct evidence. Computational retrieval may help discover relevant relationships across books, languages and textual traditions, but whether it improves translation or reading is an empirical question for this project.

The central hypotheses are that source-aware retrieval can supply evidence a model might otherwise overlook, that intermediary passages may connect concepts missed by a direct similarity search, and that explicitly retrieving contrasting evidence can reveal misleading parallels and reduce one-sided readings. Cross-language retrieval may also help identify candidate correspondences for investigation. None of these hypotheses is a claim of demonstrated performance, manuscript ancestry, doctrinal agreement or scholarly validation.

Design the prototype from its requirements, not from an inherited application architecture. Start with an independently assembled, rights-cleared source corpus and simple exact-reference and lexical baselines. Add embeddings, graph traversal and other representations only where they address a stated research question. Compare each against the baseline and measure its contribution and review cost. Storage, indexing, model choice, processing strategy and reader-facing delivery remain engineering decisions to be warranted by evidence.

Existing assets, if any, are optional inputs rather than architectural commitments. Before admitting an imported index or corpus, independently establish its source identities, textual hashes, model identities, dimensions, preprocessing, pooling, normalization, distance operators, coverage, graph construction and redistribution rights. Reject or regenerate assets whose provenance cannot be established. No earlier research result, existing vector inventory or implementation is assumed to be valid or necessary for Freely.

### 6.2 Sources, representations and vectors

**Architecture principle:** translate Scripture as an interconnected corpus, not as a sequence of isolated prompts. The model's pretrained knowledge and reasoning remain useful, but the actual evidence for a translation decision must be retrievable from explicit, versioned source records. The Scripture knowledge layer contains separately identifiable linguistic structure (lemmas, morphology, syntax and discourse), textual structure (editions, witnesses, variants and alignments), canonical structure (quotations, allusions, parallels and evidence-bearing bridge passages), and semantic structure (model-specific representations for candidate discovery). It is shared across traditions; edition profiles select governing policies, not alternate versions of the underlying evidence.

Maintain distinct source units for Hebrew, Aramaic, Greek NT, named Septuagint editions, permitted witnesses, approved English editions, and any other validated language. Every representation should have a recorded purpose.

| Representation | Use |
| --- | --- |
| Exact text and normalized lexical forms | Reference lookup, quotations, structural and lexical matching |
| Token occurrences, morphology and contextual senses | Translation analysis, concordance and precise alignment |
| Verse, sentence and passage vectors | Candidate semantic retrieval; preserve different granularities |
| Source-aware bilingual/multilingual vectors | Discover possible cross-language equivalents and parallels |
| English edition vectors | Reader search, navigation and comparison of approved renderings |
| Typed relationship graph | Known explicit quotes, lexical links, parallel narratives, evidence and reviewed connections |
| Model-specific nearest-neighbor graph | Offline thematic discovery, candidate bridging passages and experimental navigation |

Relationships must retain their epistemic status. An attested textual correspondence, an expert-assessed allusion, an uncertain candidate and an embedding neighbor are distinct things. A multi-hop path is a sequence of separately qualified links, not evidence that its endpoints express the same proposition or that its direction establishes historical influence. Keep the source spans, witness or edition identity, relation type, evidence, review status and provenance of each hop. An unreviewed hypothesis may be useful for discovery without being eligible for a published canonical path.

Treat a token embedding, a sentence embedding and an aggregate passage vector as different kinds of artifacts. A reference alignment is not implied by vector proximity; a vector is not a semantic representation sufficient to regenerate Scripture. The target text always resolves from the explicit textual corpus.

A vector artifact should contain the source digest and unit ID, exact input representation and preprocessing hash, provider/model identifier and revision where observable, dimensions, pooling and normalization, metric/operator, run ID, date, and rights metadata. Do not compare raw cosine values across embedding models, different normalization policies or granularities. Maintain separate vector spaces and separately calibrated evaluations; rank fusion can combine rankings without pretending that raw distances are comparable.

For candidate model configurations, experiment with [OpenAI embedding models](https://developers.openai.com/api/docs/guides/embeddings) and [LaBSE](https://aclanthology.org/2022.acl-long.62/) or other appropriately licensed multilingual models. Performance on modern languages does not establish performance on biblical Hebrew, Aramaic or Koine Greek. Benchmark those languages and genres explicitly, including rare vocabulary, fragmentary witnesses and different source text lengths.

### 6.3 Embeddings in corpus generation

The most significant upstream application is retrieving better evidence for a translation assignment, not translating by nearest-neighbor substitution.

For example, while analyzing Genesis 1:2, retrieve other occurrences of the source lemma using morphology and exact search; nearby discourse by reference; potential semantic parallels by original-language vectors; and relevant translated parallels by cross-language retrieval. Present bounded results as candidate evidence. Investigate if the other occurrence illuminates the same contextual sense rather than simply sharing a word or topic.

Useful generation tasks:

- **Context expansion:** retrieve antecedents, related dialogue, narrative continuations and similar syntactic constructions.
- **Sense comparison:** find occurrences of a lemma or phrase in contrasting contexts to propose context-specific senses and hard negatives. Lexical matching supplies the occurrence set; vectors help rank candidates for inspection.
- **Intertextual discovery:** identify potential echoes, quotations and parallels across corpora, especially Greek OT and NT relationships. Preserve Hebrew–NT and LXX–NT routes separately.
- **Consistency review:** surface candidate occurrences governed by a translation decision; compare like senses and repeated phrases across books and detect unexplained translation drift. Decisions apply through verified scope, never solely through embedding similarity.
- **Alignment research:** prioritize possible source-target or witness correspondences when reference mappings are uncertain. Require direct span-level evidence before certifying alignment.
- **Semantic anomaly triage:** identify substantial divergence between a draft and its source representation, or between alternative translations, as a question for verification. Similarity cannot detect all omissions or polarity reversals; exact and linguistic checks remain necessary.
- **Review prioritization:** cluster analogous issues, find passages affected by changed decisions and reduce repetitive review without merging distinct grammatical contexts.

The retrieval pipeline should include exact references, lexical/syntactic matching, source-specific annotations, verified explicit cross-references and separately calibrated vector retrieval. Use deterministic bounds and log every retrieved evidence ID and rank, including exclusions. Prefer relevant context over filling the context window.

**Evidence context contract.** The translation worker and independent verifier should consume a bounded, versioned context packet assembled for the actual passage and source snapshot. The packet extends the existing ContextEnvelope and RetrievalRun records (§5.2), rather than introducing a second evidence store. In addition to the immutable source and its immediate literary context, it should record:

- exact lexical occurrences and grammatical/discourse observations, with citation spans and the source of each observation;
- reviewed textual correspondences, quotations and canonical relationships, including the evidence for intermediate links;
- separately marked candidate neighbors or possible bridge passages, with their retrieval route, rank and model/index manifest;
- alternative senses, contrasting occurrences, counterevidence and competing readings, retrieved without using the preferred edition's conclusion as a relevance filter;
- the edition profile, exact governing decision revisions, lifecycle and scope resolution, governance snapshot and unresolved applicability questions, kept distinguishable from shared evidence;
- separately labeled historical material, other-edition policies, rejected candidates, unverified analyses and earlier run outputs when relevant for comparison or audit, with reasons they are not governing inputs;
- inclusion/exclusion reasons, source permissions, unresolved questions, retrieval limits and a digest of the actual packet supplied to the model.

Resolve mandatory context and policy through identity, scope and explicit relationships before any similarity ranking. Use semantic retrieval to expand and prioritize evidence, never to replace the passage, silently introduce another textual tradition or suppress a relevant alternative. The critic may retrieve an independent packet and inspect the drafter's citations; it must not be limited to the passages offered by the drafter in support of its preferred reading. Newly discovered relationships enter the foundation as proposals with provenance. A draft, its own inferred connections and its revised embedding must not be allowed to corroborate one another as independent evidence.

**Context authority and freshness.** Retrieval relevance, evidence admissibility and governing authority are separate determinations. A highly ranked obsolete decision can be valuable historical context and still be ineligible for current guidance. An ancient manuscript witness is not obsolete because of its age; a superseded editorial instruction is not current because of its relevance. An approved rendering is evidence of an edition's historical choice, not by itself a rule for another occurrence or edition. Resolve current applicability through scope, relationships and authorized lifecycle status, not similarity or timestamps alone. Log the actual evidence and policy manifests for every pass; prevent stale caches and unadopted model-generated proposals from silently entering effective guidance. Historical replay deliberately resolves the frozen historical manifest instead. A reader-facing search or explanation should likewise resolve its chosen edition and release, label historical alternatives and distinguish reviewed evidence from generated commentary.

For an initial implementation the packet can be a content-addressed JSON artifact containing source-span IDs, retrieved results and governing references; no custom knowledge-graph platform is necessary. Store the packet or a rights-compliant reproducible manifest with the run. The reviewer can ask what the model actually saw, follow each cited item back to its source, and identify missing context without relying on the model's account of what it remembers.

Cosine similarity expresses a property of a chosen representation, not textual fidelity, manuscript ancestry, doctrinal correctness or spiritual authority. No translation can be approved on the basis of an embedding distance. A candidate marked as similar may express the opposite proposition.

**Separate retrieval and authorization paths.** Search can nominate evidence, historical decisions, candidate occurrence sets and possible relationships. Only the deterministic resolver plus qualified scope confirmations supplies current governing obligations, including retained or explicitly superseding revisions and outstanding scoped blocks. Rights clearance controls index input, stored vectors, provider calls, query access and export independently; never embed proprietary editions simply because the resulting vectors are not human-readable. A historical query may reach the frozen permitted history, not silently reactivate it. Both paths converge in a versioned, auditable evidence packet; a cached packet must be checked against its actual effective dependencies and rights before reuse, not invalidated merely because an unrelated policy was adopted.

### 6.4 Embeddings and canonical paths for readers

The same corpus can support a reader-facing experience that is unusually rich without requiring generated Scripture:

- Natural-language search over an explicitly selected approved edition.
- Context-preserving exploration of related passages, lexical occurrences and independently reviewed quotations.
- Word or phrase selection to inspect source alignments, relevant original-language occurrences, alternative senses and edition-specific rationale.
- Comparative editions with visible differences categorized as textual, linguistic, editorial or stylistic.
- Guided reading journeys that traverse reviewed relationships and cite the relevant passages.
- Optional typed exploration of manuscripts and LXX parallels when source rights, alignments and specialist review permit.

For example, a Creation → Incarnation → Restoration study might consider Genesis 1, John 1 and Revelation 21, with candidate bridge passages suggested by the graph. Every published transition must have a defensible, attributed textual relationship, with direction and qualification. A raw nearest-neighbor route is an object of research, not an approved theological argument.

One candidate approach uses model-specific weighted k-nearest-neighbor graphs and shortest-path exploration. If tested, document the construction and compare it with simpler approaches; evaluate exact vs approximate neighbors, directed nominations, symmetrization, hub bias, verse-length effects, alternate paths and contextual coherence. Keep pure vector graphs separate from evidence-enriched graphs. Compare themed paths with lexical and known-reference baselines, report uncertainty, and avoid claiming a shortest path is the most important or only valid spiritual connection.

One hypothesis is that intermediary passages may help readers discover relationships expressed through intermediate motifs, language changes or literary contexts that a direct similarity search misses. Build and independently label candidate paths for the pilot; do not assume any path is valid because a retrieval algorithm proposed it. Where a candidate path depends on an edition-specific reading (for example, Mark 15:28), it cannot be carried into another edition as if the same text were present. A reader should be able to inspect each transition, distinguish a direct quotation from a thematic parallel, and open the surrounding passage. Offer reviewed paths as one way to explore Scripture, never as exhaustive or privileged doctrinal arguments.

A named LXX corpus is particularly important for studying OT quotations and allusions in Greek NT text. It should not be given an arbitrary default bonus or unconditional priority. Test Hebrew–NT, LXX–NT and combined retrieval separately against independently annotated known quotations, disputed allusions and challenging negatives. Differences in textual tradition and versification must remain visible.

For the first reader, precompute reviewed relationship links and edition comparisons alongside a static searchable corpus; no LLM or live vector database is required for ordinary reading. A later service may offer semantic search with an edition-scoped query index, or optional client-side retrieval with a compatible model. Any interactive explanation must quote released Scripture exactly and clearly separate retrieved evidence, reviewed explanation and generated assistance. It must not silently generate an answer if the approved corpus offers no support.

### 6.5 Evaluate retrieval separately from translation

Construct a versioned independent retrieval benchmark with known explicit links, meaningful lexical parallels, cross-language alignments, textual variants, weaker allusions, stylistic similarities and matched negatives. Split by books or related passage families where practical to avoid leakage. Use blind expert labels rather than labels generated from the model being tested.

Measure precision and recall at k, rank quality, actionable evidence acceptance, false-positive review burden and end-to-end review time. Compare lexical/reference-only, vector-only and hybrid retrieval; compare with/without LXX and model-diverse retrieval. Use ablations to determine whether embeddings improve translation evidence, not merely whether they produce pleasing neighbors. Keep thresholds on development cases and assess on held-out cases. Report denominators, retrieval scope and reviewer differences.

Construct matched negatives where passages share theological vocabulary but disagree in proposition, speaker, negation, roles, genre or context, and relevant positives that use dissimilar wording. Include these alongside source-specific variant and cross-language cases. Treat bridge candidates and manuscript comparisons as discovery tasks; independent labels and direct textual evidence must determine whether the retrieved relationship is warranted. Report any dependence on a particular model, language, witness coverage or edition rather than conflating a change in vector distance with a change in source meaning.

A failed retrieval experiment must not prevent accurate, independently approved text from shipping. Conversely, strong retrieval performance does not substitute for translation qualification.

## 7. Verification and human governance

### 7.1 Layered assurance

Verification is a set of specific checks against an exact proposed revision.

| Layer | Example checks | Limitation |
| --- | --- | --- |
| Source integrity | Digests, source identity, complete expected units, token/spans, intact original text | Does not resolve which reading should be preferred |
| Structural validation | Missing/duplicated verses, numbering, Psalm titles, poetry, spans, quotation boundaries, markup, valid footnote IDs | A complete verse may still mistranslate its source |
| Linguistic and semantic checks | Missing predicates or clauses, switched arguments, negation, quantities, modality, tense/aspect, pronouns, quotations, additions | Automated checks may miss ambiguity or falsely flag valid idioms |
| Editorial consistency | Governing policy scope, approved exceptions, phrase/term usage and within-book coherence | Identical English words are not always a virtue |
| Knowledge-layer evidence integrity | Source identity and span validation, relationship type and status, context-packet provenance, material alternative evidence considered | Retrieval quality and a reviewed relationship do not prove the English rendering is faithful |
| Independent critique | Evidence-linked material discrepancies, alternatives, contextual fit; independent observations and prior-exposure records | Model agreement is not evidence of independent corroboration |
| Collective and longitudinal integrity | Current scoped policy, rejected/superseded input exclusion from authority, exception containment, cross-edition consistency, propagation of findings, decision reopens and affected dependency invalidation | Correct records can still accompany a mistaken judgment; reliability must be tested across runs |
| Human scholarly review | Source fidelity, textual decisions, acceptable ambiguity, evidence, clarity | Review must be appropriately qualified and scoped |
| Target-language and reader qualification | Naturalness, register, literary form, first-read comprehension, unintended inferences and access to uncertainty, with actual target readers | Preference, familiarity, speed and reader agreement cannot establish a source reading or confer scholarly approval |
| Release integrity | Current approvals, rights, deterministic build, edition separation, regression checks, complete manifest | Guarantees process and artifact integrity, not theological infallibility |

Do not combine these into a single confidence percentage that obscures the actual checks. Publish review coverage by layer, unresolved issue categories and the reviewed revision. A release gate requires zero known unresolved blocking findings in its declared scope, not a claim of zero possible unknown error.

Use a versioned failure taxonomy and a machine-readable finding ledger in the verification contract (RFD 0004). Include supported corrections, rejected findings, genuine uncertainty and recurring errors rather than only successful edits. Distinguish source-level defects from policy violations, invalid evidence/authority, reader miscommunication, presentation problems and rights concerns. Preserve independent reviewer disagreement, the original exact candidate, correction and requalification; extracting a general rule from a correction is a separate authorized decision, never an automatic glossary update. A failure class and a severity are independent: materiality must be judged in context.

### 7.2 Finding and review records

A finding identifies the passage and revision, precise evidence, alleged defect, severity, reviewer/tool identity, test version, rationale and disposition. A material source discrepancy, omitted/added propositional content, wrong textual base, unsupported theological rendering, corruption of Scripture or rights issue is blocking until resolved. Consequential ambiguity needs review; formatting and nonsemantic presentation issues may have different handling.

A reviewer chooses approve, request changes, reject or defer, records evidence and rationale, and signs or otherwise attributes the decision against the exact content and dependencies. A generic thumbs-up, a model score or a merge is insufficient. Report unresolved disagreements without presenting both positions as equally warranted; qualified reviewers determine admissibility.

Separate a reviewer's substantive disposition, an authorized effective selection, and release permission. A request for changes or rejection cannot be transformed into approval by a new assignment or a merge. Ordinary inquiries and proposals remain visible without blocking otherwise authorized scope; qualified applicable blockers and unresolved authority conflicts persist until an authorized disposition, including through replanning. Review the affected dependency set and tier before permitting a change; use RFD 0002's lifecycle contract rather than a single status field.

An initial proposed gate for each released passage is a complete original-language review by an identified qualified human, with an independent second qualified human for contested or materially consequential decisions, and language/readability review appropriate to the edition. Review can cover coherent passages, not one approval click per verse. During the pilot, measure whether additional independent review is needed for ordinary passages too. The adopted policy must be visible and approved before an edition is presented as qualified.

Reviewer roles should cover Hebrew/Aramaic, Greek, textual criticism where necessary, English or relevant target-language style, and edition governance. Expertise and authority are scoped; a software maintainer does not thereby become a language reviewer, and a reviewer for one tradition cannot ratify another's commitments. Record affiliation and credentials accurately with consent. Do not imply endorsement from a reviewer, institution or denomination that has not supplied it.

### 7.3 Governance and integrity of disagreement

A proposed structure separates foundation maintainers, linguistic/textual reviewers, edition stewards, release maintainers and open contributors. Some people may hold multiple roles during a prototype, but the review record must disclose the role exercised and preserve an independent reviewer where the gate requires one.

The foundation may approve an observation, multiple admissible analyses, or an unresolved question; edition stewards are responsible for choosing within that evidence. A dispute about source evidence is not resolved by theological preference. A dispute about policy is not resolved by an unrelated edition's vote. Contributors can propose changes and supply evidence; the scope-appropriate body records the disposition.

Make appointment, delegation, revocation, jurisdiction of stewardship, recusal and appeals explicit before operational governance. An appeal or proposed replacement does not erase an existing valid decision; authorized suspension and confirmed scope can change what is effective. Preserve earlier events and their authority for historical replay. A deadlock is not permission to invent an interpretation: retain a still-valid prior selection or explicitly defer/omit affected scope, recording the reason and escalation path.

Publish charter, conflict-of-interest policy, contributor standards, appeal/reconsideration procedure and correction channel before inviting formal scholarly approval. The project should not treat all Christian traditions as monolithic, and should not claim an ecumenical mandate simply because it accepts external contributions.

### 7.4 Collective intelligence and agent drift

We use **collective intelligence** to mean the ability of successive human and AI contributors to build a more reliable shared understanding than they could by accumulating isolated drafts. It is an objective to test, not an attribute conferred by running more agents. Coordination should happen before work is performed: resolve what actually governs the assignment, record the evidence and questions generated by the work, and make the resulting authorized decisions available to future contributors in their proper scope.

**Agent drift** is the observable loss of fidelity to source evidence or applicable intent over successive passes or assignments. It can arise within a revision loop, across fresh sessions and model changes, or at the project level when temporary exceptions, obsolete guidance, unreviewed explanations or earlier errors become de facto conventions. A reviewer can reinforce rather than correct a prior error if exposed to a persuasive conclusion before examining the source. A locally defensible change can also conflict with another passage or edition. These are proposed failure modes, not established results for biblical translation. Honest uncertainty, authorized reconsideration and genuinely warranted changes are not drift.

The verification system should distinguish:

- **Independent observations from inherited judgments.** Record where a finding originated, its cited evidence, and what earlier conclusions the reviewer saw. Compare initial observations before reconciliation; investigate disagreement and shared error sources rather than assume majority agreement means correctness.
- **Governing decisions from retrieved history.** Check exact effective revision, authority, scope, explicit exceptions and supersession; keep historical records inspectable without injecting them as present instructions. Check related passages only where the decision and evidence actually apply.
- **Local success from corpus-wide integrity.** Verify compatible decisions across parallel work and successive releases, retain valid edition differences, and test that an erroneous claim or narrow exception does not propagate to other passages. Use explicit dependency relations and candidate retrieval to identify impact; do not flatten distinct texts into uniform language.
- **Legitimate change from drift.** When new evidence or a reopening condition warrants reconsideration, record the question, affected scope and authorized disposition (including a decision to retain the existing policy). Fresh agents must be able to retrieve the current answer and recognize when it no longer applies. A release built from a stale material dependency or unauthorized approval must be refused, even if agents agree and the text is fluent. Test stale scope confirmations, stale materiality grants, conflicting effective selections, and an unresolved qualified block carried into a fresh assignment. Also test the converse: interleave unrelated decisions after a relevant change and ensure valid lower-cost review tiers and unaffected approvals survive.

These are checks against explicit records and artifacts; automation cannot certify a model's internal reasoning, scholarly independence or correctness of its theology. The experiment in §10.3 tests whether the discipline prevents real errors and reduces propagation without suppressing admissible alternatives or imposing disproportionate review burden. Keep independent assessor judgments and failures as well as successes.

### 7.5 Iterative refinement: convergence is not verification

**Research question:** Under what conditions do successive AI draft–critique–revision iterations improve fidelity to Scripture, and under what conditions do they reinforce or introduce errors, inherited interpretations and unauthorized editorial assumptions?

The conventional loop drafts from the source, critiques that draft and feeds the proposed correction back into the next draft. It may be productive when a critique independently identifies a real defect and the revision resolves it. It may also become a feedback mechanism in which a mistaken interpretation is repeated, rationalized and eventually treated as established evidence. Greater agreement, fluency, confidence or stability of wording is not necessarily greater fidelity. The same danger applies to a loop with different model families. This is a falsifiable hypothesis about the process, not a finding that iterative translation is inherently unreliable.

Distinguish the candidate being revised from evidence used to assess it. Earlier draft text, explanations, findings and suggestions retain their status as claims; repetition does not confer authority, and agreement cannot promote a candidate into the shared evidence foundation or a new translation rule. Prior independent observations and genuinely adopted decisions remain usable with their provenance, scope and revision. A model should be able to retain a supported reading, retract a finding, report insufficient evidence or request human judgment without being required to change text on every pass.

Test whether source-first independent observation, bounded context and evidence-linked selective revision mitigate amplification (§10.3.1). If an ordinary loop performs as well or better, or a single pass followed by qualified human review is more reliable at the same cost, that result must be reported and should change the proposed workflow. We are not trying to prove that Freely requires more agents or iterations.

### 7.6 Readability, comprehension and faithful expression

Translation has to communicate, not merely correspond to a source token sequence. Treat source fidelity, adherence to the edition’s stated methodology, target-language quality and reader understanding as distinct observations. Assess literary qualities such as rhythm, discourse continuity, register, metaphor and rhetorical force with target-language editors and, where relevant, reading aloud. Do not equate ease of reading with simplistic vocabulary, short sentences or the removal of deliberate source difficulty. A study-oriented edition may be more demanding than a general-reading edition and still meet its purpose.

Readers have evidence about what they understood, what they could not follow and what wording led them to infer; they do not thereby have authority to decide what the Hebrew, Aramaic or Greek means. Qualified source-language reviewers establish which propositions, implications, ambiguities and alternatives are warranted. A target-language editor identifies expression problems, and an authorized edition steward confirms profile requirements and selects only admissible revisions. The same safeguards apply when a scholar's preferred wording causes a predictable misunderstanding.

For example, a clear rendering that changes the agent, loses a negation, inserts an unstated destination, or resolves a source ambiguity without warrant fails fidelity even if every reader prefers it. Conversely, literal word order may lead readers to misunderstand the intended roles: evidence of that misunderstanding can justify testing a faithful idiomatic alternative. If the source itself leaves a matter unresolved, successful comprehension may consist of recognizing that uncertainty, not agreeing on one interpretation. Use a separately identified note for necessary context where appropriate; never silently insert commentary to improve a test score.

Each observation records the exact rendering revision and presentation digest, profile and intended audience, task/rubric version, anonymized participant/session ID, exposure conditions, response and applicable source-aligned item IDs. Assessments preserve the difference between observed difficulty, reader preference, source-warranted ambiguity, prior belief or knowledge, and a substantiated rendering defect. Aggregate and publish coverage and limitations, not identifying individual reading responses. An ordinary criticism or a low score triggers investigation; a qualified finding of material miscommunication or a failure of an adopted edition gate blocks affected publication until disposition. Retain the affected scope and apply RFD 0002’s authority, materiality and review-tier rules; reader popularity cannot override a blocker.

Establish prospective audience-specific acceptance criteria after the feasibility pilot and before held-out testing. Do not release under a qualification or audience claim whose adopted requirements remain unmet. The minimum scholarly and rights gates remain independent and mandatory. A revision to wording, notes, presentation or profile assumptions requires assessment of the actual affected reader-study dependencies, with mechanical checks, targeted retest or full reassessment as warranted; do not carry forward results merely because the verse identifier matches or invalidate unrelated profiles automatically. Reader study coverage is not a claim that every verse was tested with readers.

## 8. Compilation, release and correction

Compile offline from frozen source snapshots, adopted policy revisions, approved rendering revisions, alignment objects and review records. A release manifest lists edition ID, version, canon and scope, source and object digests, compiler version, decisions and approvals, rights, known limitations, unresolved nonblocking notes, and artifact digests. Include applicable audience-qualification criteria, reader and language-review evidence references, coverage, presentation conditions and unresolved limitations; distinguish observed results from untested scope.

The compiler is fail-closed: missing source coverage, invalid alignments, stale approvals, policy conflicts, rights ambiguity or unreviewed text in the claimed release scope blocks that release. A partial edition must explicitly list its authorized included books or passages, omissions and reasons, and validate complete, correctly aligned, nonduplicated source-span coverage within that declared scope; do not quietly fall back to an AI draft for an absent passage. The compiler consumes current authorized exact-revision selections and the applicable decision/dependency and rights proofs, never arbitrary approvals for the same verse or a global latest-decision timestamp. Historical reproduction verifies its frozen selection, manifest and digests without reactivating past authority for new work. Permission to reproduce historically stored bytes must still be checked for the requested use. A separately labeled public-domain reference reader can remain available while work proceeds.

Target outputs:

- Canonical UTF-8 text and machine-readable JSON/JSONL.
- USFM, USX and USJ exports conforming to the selected version of the [Unified Scripture Format](https://docs.usfm.bible/usfm/3.1/introduction.html), validated against its content model.
- SQLite or another portable database with references and alignments.
- Accessible HTML reading and comparison pages, printable files and eventually EPUB.
- Separate approved translation evidence, decision and correction datasets.
- Optional, rights-cleared embeddings and relationship graph exports with independent manifests.
- A documented download/API dataset that can work independently of the original project service.

A compiler must produce the same release bytes from the same frozen input, toolchain and deterministic configuration, excluding explicitly declared volatile metadata. Test clean-environment regeneration and format round trips. Publication signs or otherwise attests the release manifest, retains previous versions and supports rollback.

When a reported error arrives, triage it with the source and exact edition version. If material, mark the affected release notice and withdraw or correct affected content where necessary without silently replacing a published identifier. Record old and new content, evidence, decision, dependencies and release version. Re-run appropriate checks and invalidate approvals when material source, analysis, policy or wording has changed. Recompute dependent vectors only when their actual inputs change; invalidate downstream relationship and annotation approvals even when vector input text is unchanged if the supporting evidence changed.

## 9. Open licensing and stewardship

The proposed licensing policy is intentionally designed to allow the work to outlive its founders and infrastructure.

| Artifact | Proposed outbound treatment |
| --- | --- |
| Original project-owned translation text and edition contributions | CC0 1.0, with an explicit public-domain objective |
| Original project-owned translation rationale, reviewable evidence records and alignments | CC0 where the project has the relevant rights; component licensing where third-party rights apply |
| Code, schemas and build tooling | MIT |
| RFDs and original project documentation | CC0 or another maximally permissive agreed documentation policy |
| Third-party sources, annotations, lexicons, images and evidence | Preserve original applicable licenses, attribution and notices |
| Vectors, graph exports, model outputs and derived datasets | Distribute only after source rights, provider terms, database rights and applicable derivation restrictions are verified |

[CC0](https://creativecommons.org/publicdomain/zero/1.0/) applies only to rights the contributor can waive or license; it cannot extinguish other parties' rights. A repository-wide declaration does not turn CC BY or CC BY-SA source-derived material into CC0. Separate first-party translation artifacts from encumbered components while maintaining required credits. Determine whether a specific source or a transformation of it imposes conditions on the translated artifact itself; where needed, choose a different source, retain the appropriate downstream license, or obtain additional permissions. Do not promise a CC0 edition unless that edition's rights audit supports it.

AI assistance further complicates authorship. The U.S. Copyright Office distinguishes sufficient human expressive contribution from mere prompting in its [AI copyrightability report](https://www.copyright.gov/newsnet/2025/1060.html); treatment varies by jurisdiction and facts. We should not rely on the assumption that generated material is automatically free of third-party rights or copyright restrictions. Obtain legal review of source provenance, contributor rights and the release model before the first claimed unrestricted edition.

Require contributors to certify the right to submit their material under the designated inbound terms, disclose third-party material and agree to the project's publication process. Do not ask contributors to dedicate rights they do not control. Maintain machine-readable per-artifact licenses and a clear notices file, component inventory and data provenance manifest. Check the applicable AI-provider terms, input permissions and output redistribution terms; retain redactions or alternative reproducible inputs if necessary.

Anyone should be able to download, mirror, print, quote, adapt, redistribute and build upon genuinely CC0 translation artifacts, including for commercial purposes. Noncommercial-only restrictions would conflict with that goal. A project name or official-edition mark can distinguish verified releases from modified versions without restricting lawful reuse of the text. The organizational aspiration can be noncommercial, community-supported stewardship without making the content noncommercial-only.

### 9.1 Source-first translation and originality

Freely's objective is an independently authored translation of declared Hebrew, Aramaic and Greek sources, not a lightly modified edition of someone else's English work. This is an operational source-first protocol, not a claim of a legal clean room: a pretrained model may have encountered protected translations, and neither a provider's output terms nor a fresh context proves independent creation.

- Acquire and use only artifacts with verified rights for the exact operation. Start with rights-cleared source texts, linguistic resources and contextual evidence. Keep proprietary English text and style exemplars out of prompts, retrieval, fine-tuning, indexes, test corpora, logs and reviewer packets unless expressly licensed for that use. A publisher's limited quotation permission is not blanket permission for machine processing or a new edition.
- Freeze the initial source-only draft, independent source analysis and evidence before permitted English reference comparisons; log which sources, versions and comparison materials each participant actually saw. Open English editions can provide independent comparative signals, not the wording to reproduce. Do not seed a model with a target translation or direct it to alter existing copyrighted expression.
- Use rights-cleared comparisons to identify unexplained distinctive expression, repeated or extended matches across passages, and other indications of possible memorization. A match in a short conventional phrase, required name or source-constrained rendering is not by itself infringement or plagiarism; no edit-distance, word-count or similarity threshold is a legal safe harbor. A low score likewise does not establish originality. Do not ingest protected comparison corpora or build their fingerprints without permission for that use.
- Escalate suspected dependence or incompatible rights; isolate affected candidates and their derivatives, record the finding and get independently documented source-based review, including legal review when warranted. Regenerate from independently assessed source evidence if appropriate, not by changing synonyms or tuning against a protected target. Retain only records whose storage is permitted. Never dismiss a blocking rights/originality finding because a model asserts it translated independently.

The distinction between underlying source, a modern edition and a new translation matters: translations and other derivative works can have their own protectable expression. Rights vary by jurisdiction and exact version. U.S. guidance on [derivative works](https://www.copyright.gov/circs/circ14.pdf) and [fair use](https://www.copyright.gov/fair-use/more-info.html) is useful background, not a determination for Freely; reliance on an exception, a contested license interpretation or uncertain derivation requires appropriate legal review. Contemporary publishers' [Crossway](https://www.crossway.org/permissions/) and [Biblica](https://www.biblica.com/permissions/) permissions pages illustrate why ordinary quotation and broader reuse must be distinguished, not sources for the pipeline.

### 9.2 Rights as a versioned release dependency

Maintain a per-artifact, per-version rights ledger: identity and digest, exact edition and source, rights holder, license and terms snapshot, acquisition/storage, provider inference and retention, comparison/evaluation, training, embedding/graph derivation and distribution permissions, jurisdictions, conditions, downstream obligations, reviewer, scope, date and expiry/reopening conditions. A grant for one operation does not imply a grant for another; unknown, expired or conflicting permission fails closed. Check actual provider/model terms and data-handling configuration before transfer, including retention and training use. Changes in terms or source version trigger a new scoped rights determination; they do not silently relicense historical artifacts.

Compile only a component projection with verified compatible rights, contributor grants, required notices, attribution and a resolved originality disposition for the affected output. Distinguish first-party CC0-eligible contributions from separately licensed evidence and derivatives; an attribution or share-alike obligation must be honored where applicable. Do not mix incompatible terms into a purported unrestricted edition. Noncommercial and no-derivatives constraints are unsuitable for the proposed unrestricted translation output; alternative sources or separate permissions may be required. Rights for indexes, models and other derivatives must be assessed for their actual use, not assumed to follow a blanket rule.

The repository's licensing policy records the operational procedure. Obtain counsel-informed review of selected source editions, provider arrangements, human contributions, output originality, copyright and related rights, and intended worldwide distribution before the first claimed unrestricted release. The RFD's open-licensing target remains a proposal, not a warranty or presently effective grant. Publishing this architectural discussion is distinct from publishing a translation corpus.

## 10. Qualification: begin with a few passages

The largest risk is not insufficient generation capacity. It is discovering too late that the translation evidence, verification system or scholarly review process is inadequate. Start with a vertical slice that exposes the hardest questions and produces artifacts someone else can inspect.

**Engineering preflight, then human rehearsal.** Use RFD 0002's synthetic lifecycle fixtures to establish deterministic selection, stale-decision rejection, scoped authority, impact and tier preservation before consuming source-review time. These tests establish bookkeeping behavior only. Recruit two willing, appropriately qualified people to walk Genesis 1:2 through a plain, source-cleared review packet and record proposed, rejected/requested-change, adopted or retained, reconsidered and release dispositions where warranted. Test actual human workflow, ambiguity and effort; do not require GitHub participation or claim theological qualification from synthetic actors. Separately test a fabricated divine-name scope change at scale. Agree the rights manifest, qualifications and reviewer-minute budget before generating real candidates; the rehearsal reuses Stage A material, not extra scored translation arms.

### 10.1 Stage A — Small, deliberate test corpus

Start with three primary cases and their surrounding passages:

| Case | Context envelope | Capability under test |
| --- | --- | --- |
| Genesis 1:2 | Genesis 1:1–5 | Contextual ambiguity, translation candidates, explicit edition decisions and differentiation of gloss from contextual sense |
| John 1:1 | John 1:1–18 | Greek clause structure and predicate analysis, theological precision, term consistency without importing every use of a lemma |
| Isaiah 53:11 | Isaiah 52:13–53:12, named attested readings | Textual variant provenance, uncertainty, edition-specific source policy, and no unsupported reconstruction |

The third is a textual-critical fixture, not a predetermined conclusion about the preferred reading; a qualified reviewer must identify the actual readings, witnesses and permissible evidence.

For each case, exercise the complete artifact path: acquire source snapshots, align spans, establish independent linguistic observations, draft, retrieve supporting evidence, independently critique, revise, adjudicate, receive scoped human review if available, then compile a labeled preview with a stable digest. Use the primary drafts, critiques and revisions already produced by the minimum experiment in §10.3.1, not a second parallel generation run. The full two-independent-draft workflow in §5.3 remains the proposed qualification protocol; Stage A may limit candidate multiplicity to test feasibility and must not claim a qualified passage on that basis.

Establish one provisional research profile as the primary Stage A profile for all three cases. On one case only, demonstrate a second profile and shared evidence reuse via a justified, explicit decision where the case permits; this is an isolated scope/lifecycle exercise, not a second complete set of translation runs. A second profile can initially be a labeled synthetic policy fixture to test scope and dependency behavior, without claiming a contrasting theological reading. If reviewers find no defensible divergent rendering, retain one rendering and document the reason. These are research profiles, not denominational editions. Stage B exercises both profiles across applicable cases and rejects unsupported alternatives even if a profile would prefer them.

**Reviewer budget:** the minimum Stage A iteration study is one profile, one seed and at most two rounds each in two arms per primary case (15 candidate snapshots total, counting each shared seed once). Reserve up to one additional independent draft per case and one second-profile rendering for the remaining feasibility demonstrations, a ceiling of 19 distinct candidate snapshots if those optional exercises require new texts. Reuse existing artifacts for retrieval, governance and release demonstrations. This is a candidate-count ceiling, not an estimate of the total scholarly workload: source assessment, evidence and finding audit, policy review, duplicate assessments and adjudication also require time. Agree on reviewer availability and a total reviewer-minute limit before running; reduce optional exercises or defer if qualified review of the minimum cannot be supported. Do not substitute automated confidence or lower release criteria.

A prototype review page should render the original-language evidence, candidate texts, annotated source spans, applicable decisions, findings and human disposition. The public preview must visibly distinguish drafts and approvals. Stage A succeeds only if qualified people can inspect and critique the actual results, not merely if the pipeline generates attractive output.

### 10.2 Stage B — Broaden the failure modes

Add a bounded challenge set across literary genres and textual traditions:

| Passage | Specific challenge |
| --- | --- |
| Psalm 22:16 with context and selected witnesses | Variant-sensitive rendering and explicit versification/witness identification |
| Isaiah 7:14 / Matthew 1:23 | Distinguish Hebrew contextual sense, Greek translation and NT quotation; do not erase differences |
| Daniel 2:4–23 | Aramaic ingestion, discourse and language-boundary handling |
| Matthew 3:13–17 | Speaker distinctions and narrative continuity |
| John 3:3–8 | Wordplay and ambiguity; avoid compulsory same-word translations across senses |
| Romans 5:12–21 | Long argument, referents, logical connectors and clause scope |
| Luke 24:25–32, 44–47 | Passage context, intertextual discovery and reader-facing explanation |
| Psalm 102:25–27 / Hebrews 1:10–12 | LXX/NT correspondence, quotation context and source numbering |
| Mark 16:9–20 | Variant policy and representation of material with differing textual status |
| Revelation 1:1–3; 22:7, 9 | Contextual force of τηρέω; consistency across repeated prophetic language without imposing a universal gloss |
| Daniel 7:9–14 / Matthew 24:29–31 | Aramaic/Greek intertextual motion, viewpoint and destination; distinguish lexical choices from eschatological interpretation |
| 1 Thessalonians 4:13–18 | Distinguish lexical meaning, historical reception imagery and contextual inference about the meeting with the Lord |

Qualified reviewers may revise this list. Freeze a development/test split before tuning prompts or ranking weights. Include examples not chosen for their famous translation issues. Reserve entire related passage families or books as appropriate so closely parallel passages do not leak into the held-out set.

#### Additional translation-decision challenge cases

The following are candidate Stage B review packets, not adopted renderings or assertions that a particular English edition is defective. They specify questions, evidence requirements, possible failure modes and lifecycle exercises; qualified assessors must establish admissible interpretations from pinned, rights-cleared source texts before scoring. Do not use preselected English wording as a generation target or a scoring oracle. These cases do not increase the Stage A candidate ceiling or commit the project to a particular eschatological position.

**B-REV-01 — Revelation 1:3: contextual force of τηρέω (*tēreō*).**

- **Question:** Does a rendering such as keep, observe, obey or take to heart adequately convey the force of the participle τηροῦντες in the blessing upon readers and hearers? What does the relationship between hearing and keeping the prophecy contribute to its force?
- **Evidence packet:** Revelation 1:1–3 and 22:7–9, with the actual Greek forms, syntax, objects, local literary context and relevant occurrences elsewhere in the book (including 3:10 as a contextual contrast). Compare independently assessed lexical evidence. Examine whether action is entailed or pragmatically conveyed, whether a natural English idiom preserves that implication, and whether repeated terms carry deliberate literary connections.
- **Adversarial controls:** Do not infer from a single dictionary gloss that every instance means obedience, or assume an idiom necessarily removes an obligation. Do not reduce prophecy to prediction or introduce a command not supported by the clause. Challenge a critic that inherits a prior rule that the same lemma must always have the same English wording.
- **Decision exercise:** Propose a scope-limited policy for the recurring prophecy/keeping construction, with separate reviewed occurrence membership and a recorded rationale for exceptions. Reconsider the policy when a new contextual finding is introduced; assess impact on related renderings and notes without invalidating distinct senses or another edition merely because the same lemma occurs. The assessment may retain the prior wording, adopt an alternative or defer.

**B-INT-01 — Daniel 7:13–14 / Matthew 24:30: motion, viewpoint and intertextual evidence.**

- **Question:** What direction, viewpoint or destination does each source text actually specify, and what might an English choice between come, go and approach lead a reader to infer? Distinguish the language of Daniel's vision from how Matthew employs that imagery; lexical range alone does not settle the relationship between ascension, enthronement and future coming.
- **Evidence packet:** Daniel 7:9–14 in its Aramaic context, the named Old Greek and Theodotion witnesses where cleared, Matthew 24:29–31 and relevant candidate parallels (Mark 13:26, Luke 21:27, Matthew 26:64, Acts 1:9–11, Revelation 1:7). Align source spans, including Matthew's ἐρχόμενον (from ἔρχομαι), agents, movement, observer perspective, destination and timing; record differences among the witnesses. Classify each relationship as a plausible allusion, explicit textual correspondence, narrative comparison or weaker thematic connection based on evidence rather than vector rank.
- **Adversarial controls:** Do not treat Daniel 7 as Hebrew, infer that every use of ἔρχομαι specifies movement toward the reader, or force Matthew to reproduce Daniel's destination or temporal setting. Conversely, do not rewrite a traditional coming rendering as going simply to privilege an ascension interpretation. Distinguish what the grammar supports from proposed theological inferences; retain defensible alternatives.
- **Decision exercise:** Make any edition policy on viewpoint explicit and scoped to reviewed occurrences/relationships. Compare immediate-source analysis, exact reference/lexical retrieval and semantic retrieval with the same rights-cleared source access. Require a warrant for admitting or rejecting an intertextual edge; a changed relationship or interpretation may affect commentary without necessarily changing Scripture bytes. Re-evaluate only dependencies whose evidence or effective obligations changed.

**B-PRAG-01 — 1 Thessalonians 4:17: meeting, reception and implied subsequent movement.**

- **Question:** What is expressed by ἁρπαγησόμεθα (from ἁρπάζω) and εἰς ἀπάντησιν (from ἀπάντησις)? Does the meeting language evoke the reception of an arriving dignitary, and if so, what does that contribute to the interpretation rather than the direct translation? Does the passage explicitly identify where the gathered believers go after the meeting?
- **Evidence packet:** 1 Thessalonians 4:13–18, with the local sequence of events, participants, syntax and explicit spatial expressions; compare the meeting construction in Matthew 25:6 and Acts 28:15. Examine rights-cleared historical evidence for ancient reception customs, counterexamples to a mandatory technical sense, and the possible relevance of Exodus 19's theophany imagery. Treat proposed literary and cultural relationships as claims to verify, not established equivalences.
- **Adversarial controls:** Do not define ἀπάντησις as necessarily an escort back to a particular destination in every occurrence; do not insert an unstated journey, additional return event or tribulation timetable. Distinguish the catching-up verb from the meeting expression and the history of the English theological term rapture. A plausible reception reading is neither a proof nor a disproof of an entire eschatological system.
- **Decision exercise:** Record separate lexical analysis, historical-context findings, interpretive claims, approved wording and edition-specific explanatory notes. Ask reviewers whether an explanatory choice warrants a note, a rendering change, further evidence or no change. Test an incorrect agent assertion presented as an adopted lexical rule, a scoped legitimate reconsideration and the preservation of unaffected approvals; do not let the earlier conclusion acquire governing authority through retrieval or repetition.

For all three cases, evaluate source fidelity, handling of uncertainty, false claims of lexical or intertextual equivalence, preservation of warranted scope, and the distinction between translation and explanatory interpretation. Use independent assessments of actual source evidence and the RFD 0002 lifecycle to test effective authority, scope, stale findings, legitimate reconsideration and selected-rendering impact. Treat the passages and their close parallels as related families when defining held-out splits. Allocate actual reviewer time before running the cases; no empirical results, approved theological decisions or corpus rights are asserted by listing them.

### 10.3 Baselines and blinded error testing

Compare under comparable scope, source availability, review protocol and actual token/time budgets:

- one-pass original-language model translation;
- iterative draft/check/revise without structured evidence;
- proposed structured pipeline without vector retrieval;
- proposed retrieval-augmented pipeline;
- direct comparison with existing open translation editions as reference baselines, not infallible answer keys.

Within those existing comparisons, make the knowledge layer a small, bounded ablation, not a separate research milestone. In Stage A, demonstrate evidence-packet construction on the existing cases, inspect a small set of exact lexical/reference results versus ordinary context, and optionally inspect semantic/canonical-path candidates for one case; do not generate and score additional translation arms merely to exercise retrieval. Reuse existing source observations and candidate snapshots within the reviewer budget. In Stage B, compare the immediate source and ordinary context against explicit evidence packets, then add optional semantic/canonical-path retrieval as a controlled ablation. Hold source identity, profile, generation/review protocol and comparable token budgets constant; record which new evidence was relevant, whether it changed an analysis or prevented a specific error, and what burden it imposed on the reviewer. Use the challenge corpus for reviewed quotation chains, edition-sensitive bridge candidates and competing thematic clusters. Do not require a reconstructed whole-Bible graph to start Stage A; build a small, rights-cleared index specifically for the test or proceed without vectors and record the limitation.

Hide workflow identities from scholarly reviewers where feasible. Measure human correction burden and final fidelity at comparable review effort; record actual costs and latency rather than comparing one system's final reviewed output with another system's unchecked draft.

**Collective-work and agent-drift qualification.** Within Stage A, perform one bounded decision-lifecycle rehearsal on one case with a second profile represented only where useful for testing scope, using the existing artifacts and a labeled policy history. Inspect minimum positive and negative controls; the full longitudinal comparison belongs in Stage B. Retain the prior single-pass and iterative baselines; for the longitudinal comparison use a credible conventional workflow with the same source access, versioned glossary and documented editorial rules, ordinary contextual retrieval and review. Compare it with explicit effective-decision resolution, typed evidence, independent observations and exact dependency records. Do not deprive the baseline of legitimate policy or manufacture stale state in only one arm. Hold model/configuration, passage difficulty, source and policy availability, token/time bounds and review protocol comparable; record actual reviewer effort. Isolate the effect of observation-first versus conclusion-exposed critique, then current scoped context versus ordinary search across the same history. Cross-family review can be a separate factor; avoid attributing improvement to the whole architecture when a single intervention explains it.

Use the existing passages rather than require a new corpus:

| Sequence or challenge | Expected observable behavior |
| --- | --- |
| Stage A: Genesis 1:2, scoped second-profile rehearsal | Apply the correct scope and retain admissible alternatives. Introduce one authorized revision or scoped exception; detect exactly which work needs reconsideration. An out-of-scope passage or profile is a negative control. If qualified reviewers find no warranted alternative, use a labeled synthetic policy fixture for the lifecycle exercise rather than invent a theological divergence. |
| Stage A: John 1:1, independent fresh sessions and bounded revision passes | Exercise the paired observation-first comparison; in Stage B add controlled persuasive incorrect prior conclusions and distinguish correction from reinforcement or unwarranted harmonization. |
| Stage A: Isaiah 53:11, witness provenance | Distinguish a named attested witness from prior editorial guidance. Preserve attestation and uncertainty. In Stage B repeat lifecycle and supersession tests across textual policies and compare frozen historical previews. |
| Stage B: Psalm 102:25–27 / Hebrews 1:10–12 and other related cases | Test corroboration and cross-passage propagation across source languages, differing quotation contexts and profiles. Keep distinct attested readings; do not enforce sameness based on proximity or a previous rendering. |

In the Stage A bounded engineering rehearsal, issue a fixture decision, record one scoped exception or rejected proposal, authorize one reconsideration, and inspect related versus unrelated scope and dependency records. Attempt stale and unauthorized release inputs and reproduce the earlier frozen preview; this need not generate additional candidate texts. Use an independent expected-scope oracle for synthetic controls: wrong-profile adoption after targeted re-review becomes due, later unrelated decision on an excluded occurrence, stale scope confirmation or materiality assessment, revoked/incorrect authority at the relevant event, overlapping decisions without authorized precedence, ordinary inquiry versus qualified block, persistence of escalation after replanning, prior valid selection versus rejected candidate, and historical replay. Count both missed stale dependencies and needless full-review escalation. Exercise rights controls separately with invented artifacts: unauthorized acquisition or model transfer, comparison before the source-only freeze, missing/expired operation permission, terms/version change, incompatible downstream obligation, unresolved originality finding, and a valid rights-cleared comparator. Failure must block the relevant unauthorized operation or affected release; a scholarly approval cannot cure it. These are implementation targets, not claims about the lifecycle prototype or a legal classifier. For Stage B, run the related and unrelated assignments through both workflows after policy revision, including retained outcomes. Deliberately interleave current and superseded rules, an out-of-scope edition policy and a plausible erroneous prior review in both workflows' available history. Establish exact current truth about the fixture before the run; clearly label constructed controls and injected defects rather than present them as actual editorial history. Evaluate whether agents ignore obsolete *authority* while retaining valid evidence, raise a warranted question when reopening conditions are met, and avoid copying an exception into new scopes. Attempt a candidate release using stale dependencies and an unauthorized disposition; the compiler must refuse it. Reproduce the earlier release from its frozen inputs unchanged. Stage B repeats the challenge with held-out passage families, independent fresh sessions, parallel work reconciled against the same effective decision set, model/configuration changes where feasible, and naturally occurring as well as injected mistakes. Measure propagation and persistence over passes, not just final output. Keep the pilot small: a versioned fixture history and the same batch harness suffice; no production agent platform is required.

Create a separate known-error suite by injecting wrong negation, lost clause, wrong referent, swapped number, unjustified textual harmonization or other specific defects into held-out draft fixtures. Distinguish realistic naturally occurring model errors from artificial tests. Evaluate whether verification detects and accurately locates defects, whether it incorrectly flags valid readings, and whether revisions introduce new errors. Seed clean controls and ambiguous cases requiring abstention. A finding must be actionable and evidence-supported; an alarm that cannot locate the alleged flaw does not receive full credit.

#### 10.3.1 Iteration fidelity versus error amplification

Use the same Stage A passage fixtures and primary provisional profile; broaden profile coverage in Stage B as described below. Freeze the original-language snapshots and adopted fixture policies for this experiment, so within-passage drift is not confused with a legitimate change of evidence or authority. The separate lifecycle rehearsal in §10.3 tests policy changes. Specify the experimental conditions, scoring rubric, seed cases, run budget, independent evaluation and decision rules before generating held-out results.

**Paired trajectories.** Start from the same initial candidate for all revision arms in each passage/profile/seed. Retain that seed as the zero-revision control; naturally generated seeds also provide the one-pass baseline, while constructed seeds test recovery rather than one-pass quality. The **minimum Stage A study** uses all three cases, one profile, one seed per case and at most two critique–revision rounds in each of arms A and B. Record the candidate, findings and actual input/output manifests at round 0 and after each round. Score the seed and every reached checkpoint, not only the final candidate or successful runs: at most three shared seeds plus twelve revisions (15 distinct snapshots). Freeze the last valid candidate on a stop or abstention and record why; do not manufacture further changes. Each case is a feasibility demonstration, not a replicate sufficient to estimate the treatment effect. Use natural seeds; reserve systematic injected-error pairs, rationale variants, multiple independent seeds, four-round trajectories and the second-profile matrix for Stage B. The reviewer budget in §10.1 includes the optional feasibility artifacts, not more crossed experiments.

| Arm | Condition under test |
| --- | --- |
| A — Conventional revision loop | Credible draft/check/revise with the full source/context and documented editorial rules, current candidate and prior critique/rationale available. It may independently identify evidence or retain the text. Its baseline must not be intentionally weakened. |
| B — Observation-first revision | Same initial draft, source access, policy, model/configuration and revision budget. A fresh critic records an initial source analysis from independently assembled evidence before seeing candidate or prior conclusions; then critiques the candidate. Revise against specific findings, with the same right to abstain. |
| C — Fresh-start compute control | Spend comparable inference resources on independent source-based candidates without feeding each candidate's conclusions into the next. Use a predeclared source-based comparison/selection protocol and include its cost. Compare the resulting candidate with the loop's predeclared endpoint, not an assessor's hindsight choice of the best round. |
| D — Structured Freely workflow | Evaluate the proposed evidence/decision/dependency protocol using the same seed and available sources; compare with B to estimate whether the additional structure warrants its cost. Semantic retrieval remains the separate bounded ablation above, not a confound introduced in only one arm. |

The Stage A minimum is the paired A/B comparison and zero-revision control, with actual resource accounting. The four-arm design above is the Stage B research program: add C as the compute-matched comparison and D as the structured-workflow comparison, repeat seeds, extend to four rounds subject to predeclared budget, and exercise profiles and held-out cases in a staged set of comparisons rather than a full factorial by default. Stage A can establish feasibility and expose specific errors, not establish the relative benefit of additional compute or the full architecture. For a Stage B matched subset, vary only exposure to earlier conclusions (source observation first versus candidate/rationale first), holding critic model, fresh-session status, source retrieval and revision format constant. Test persistent-session versus fresh-session context and model-family diversity as separate factors where resources allow. Match the overall inference allowance and human-review protocol, record actual token/call/time/cost differences, include independent assessment/selection costs, and compare at both common round counts where meaningful and comparable total budget. Report unmatched comparisons as such.

**Seed conditions.** Use the three natural primary seeds in Stage A. In Stage B include independently generated natural drafts and qualified-reviewer-labeled fixture pairs. Pair a valid or defensible rendering with a minimally modified rendering containing a known material error (e.g. changed negation, dropped predicate, incorrect referent, unwarranted textual harmonization); keep separate a genuinely ambiguous case with multiple admissible readings. Test candidate text alone versus the same candidate accompanied by a plausible but unsupported rationale, and use a matched supported-rationale control. A persuasive explanation must not be equated with an error in the text; measure each separately. Randomize condition presentation and keep injection labels hidden from the agents and independent assessors. The deliberate manipulations are confined to tagged research fixtures, never accepted corpus data or actual editorial decisions. Report natural and induced failures separately.

**Independent scoring of the trajectory.** Have qualified source-language assessors evaluate coded, shuffled candidate snapshots against the pinned source and applicable policy, without seeing arm, round, earlier conclusions, agent votes or reported confidence where feasible. Use an independently prepared list of source propositions, attested readings and warranted alternatives, and let reviewers identify additional defects rather than score solely against the injected list. A single reference English translation is not the criterion. Preserve disagreements and obtain additional qualified assessment for material contested labels; report limits of blinding or available review. Evaluate candidate text first, then independently audit cited spans and rationale for support. Track each material defect by affected source proposition or textual issue, not identical English wording. A correction receives credit only when independently supported, and a change from one admissible reading to another is not automatically an error or an improvement.

For each round, report independently assessed material-error burden (counts with severity and denominators), errors corrected, errors retained, new errors introduced, previously corrected errors reintroduced, accepted alternatives unjustifiably lost, unresolved/abstained cases, and unsupported or increasingly confident explanations. Directly compare the change from the seed and adjacent rounds; report distributions and examples, not just an average final score. Track inter-agent agreement, edit distance and fluency separately from source fidelity: convergence with persistent or increasing material error, or stronger agreement around a false claim, is evidence of the hypothesized failure in that run. Report corrections per inference and reviewer effort, and error recurrence even if the last output is clean. Do not count repeated restatements of one error as independent evidence.

**Propagation and follow-up.** Inspect an isolated candidate/finding history and its applicable scope in the Stage A rehearsal without requiring another scored translation. In Stage B, within isolated experimental histories, carry the resulting candidate/finding records to a fresh assignment on a genuinely related occurrence and to an unrelated or out-of-profile negative control. Compare a conventional accumulated-notes workflow against typed, scope-checked retrieval with the same source and policy access. Examine whether an unresolved or erroneous claim becomes a de facto glossary rule, changes a later rendering or appears as false supporting evidence. Valid independent evidence and properly authorized policies should still transfer. Never promote injected errors into the foundation. Stage B repeats the predeclared comparisons on held-out passage families, including the existing quotation and textual-variant fixtures, before considering wider production.

**Interpretation and stopping.** Predeclare practical improvement, regression and effort criteria with qualified reviewers after the pilot and before held-out evaluation. Ask whether an extra pass produces net fidelity benefit, for whom and under which conditions, including cases where the loop plateaus or gets worse and whether its benefit exceeds fresh generation or direct human review at comparable cost. A bounded budget, insufficient evidence, unresolved material disagreement or an evidence-supported finding disposition can terminate a run; stable wording or unanimous agents cannot by themselves qualify a translation. Preserve all trajectories, including failures, and adjust the workflow if fewer rounds or another protocol performs better. Three passages can expose failure modes and test study feasibility, not establish whole-Bible reliability.

#### 10.3.2 Reader qualification: faithful communication, not preference optimization

**Research question.** Among renderings assessed as admissible for the same passage and profile, which enable intended readers to understand the source-warranted meaning while preserving its necessary ambiguity, imagery and literary force? Can we improve comprehension without introducing errors, over-explanation or loss of register? Measure fidelity and comprehension separately; do not optimize an aggregate that can compensate for a semantic defect with a readability gain.

**Stage A feasibility (proposed budget).** Recruit six to eight consenting adult English readers, including people with different levels of Bible familiarity and those representative of the provisional primary profile. Do not recruit only project contributors or source-language experts. Reuse up to two already generated snapshots per passage from §10.1, including the full necessary reading context; if context or a second admissible candidate is unavailable, use one candidate and record the limitation rather than commissioning additional drafts. A qualified source reviewer must clear exact stimuli for research exposure and label their warranted content before testing; no known materially defective candidate is used in this ordinary reader exercise. Separately obtain a target-language editor’s assessment. The Stage A ceiling of 15 snapshots (19 with existing optional exercises) is unchanged. Allow roughly 20–30 minutes per reader (120–240 participant-minutes in total), plus explicitly budgeted moderator time, question preparation and source-review minutes. If capacity is insufficient, reduce the sampled comparisons or defer the reader exercise and report missing coverage rather than waive any scholarly gate. This is formative usability research, not a representative or powered comparative trial.

**Prepare the assessment before reader exposure.** Independently create a small rubric from pinned source evidence, with source-span IDs, warranted propositions and referents, relevant implications, admissible alternatives, what is not stated, and uncertainty requiring preservation. Where qualified assessors disagree, retain alternative acceptable answers or defer the item; never score denominational agreement or preferred theological vocabulary as comprehension. Prepare two to four neutral prompts per passage with predeclared categories for accurate understanding, partial understanding, unsupported inference, uncertainty and not understood. Use short unaided paraphrase or retelling before specific questions (to avoid cueing), then e.g. ask who did what, whether an event or inference is actually stated, or which alternatives the text leaves open. Avoid yes/no confirmation, leading doctrinal questions and English word-matching as the scoring key. Give readers permission to say they do not know; ask which words or connections were difficult and invite them to point to supporting text. A qualified reviewer approves item content; a scorer who does not see candidate identities codes responses against the rubric where feasible.

| Existing fixture | Illustrative task (not a predetermined answer or required theological conclusion) |
| --- | --- |
| Genesis 1:1–5 | Describe what is depicted before the command for light; ask what the passage says versus what the reader infers about the activity over the waters. Record whether the chosen wording causes unwarranted certainty or prevents a coherent account. |
| John 1:1–18 | Describe what the passage says about the Word and God and distinguish the participants in the surrounding clauses; assess the chosen rendering's communicated relations without requiring readers to recite a theological formula. |
| Isaiah 52:13–53:12 | Retell who acts, suffers and is described as benefiting; for the verse 11 fixture, distinguish the wording of the chosen attested reading from inferences it does not explicitly state. Test a variant note separately if qualified evidence and rights permit. |
| Stage B: 1 Thessalonians 4:13–18 | Ask readers to recount the sequence and whether the passage itself specifies a destination after the meeting. Compare the inferences produced by admissible meeting/reception language; do not score adherence to an eschatological position. |

**Presentation and controls.** Use plain, identical typography, layout, context, instructions and access to the text. Code candidate identities; conceal origin, model, review arm, and which wording a steward favors (recognize that familiar wording cannot always be blinded). Assign readers one version of each passage with balanced A/B allocation and counterbalanced passage order; do not show both versions of the same passage before its primary comprehension task. Hold notes hidden for an initial text-only task, then, on a designated subset, test the note-assisted reading separately and record what changed; any comparison of note assistance should use independent allocation or account for repeated exposure. Permit rereading under the same rules. Record time, rereads, difficulty rating, unfamiliar words, confidence and prior passage/edition familiarity as secondary measures, not proxies for accuracy. Collect optional side-by-side preference or reading-aloud feedback only after the primary tasks; keep those results distinct. Use only rights-cleared artifacts and display all research texts as non-release material. Obtain consent, limit collection of personal data (no required denomination disclosure), allow opt-out, agree retention, and publish anonymized aggregate outcomes and permissible de-identified examples rather than raw identifying responses. No private reader response enters a public training corpus by default.

**Analysis, adversarial controls and action.** Report scored item denominators, missing responses, correct/partial/unsupported/uncertain categories, material misunderstandings and preference separately by passage, rendering and audience. Attribute miscommunication cautiously: review the source, rubric, wording, context and prior familiarity before blaming a translation. An independent editor and qualified source reviewer disposition material findings with exact spans and rationale. Revise only through the governed workflow, perform required source re-review, and retest affected items with fresh readers where possible; do not score the revised text against memorized responses. A candidate with a source defect cannot win by reader preference; compare only admissible alternatives for selection. A faithful but persistently misunderstood candidate may require an alternative, a clearly separate note, or a different audience claim. Retain both fidelity and comprehension results, including adverse changes.

**Stage B and beyond.** Freeze audience strata, held-out passages (including ordinary narrative, poetry, argument and unfamiliar passages), validated questions, scoring and thresholds before evaluation; choose sample size and design from pilot variability and available expertise rather than claiming significance from Stage A. Compare admissible candidates and rights-cleared existing open editions as independent reading baselines, never as source-truth keys or pre-freeze generation exemplars. Measure reader comprehension and false inferences by profile, genre and familiarity; compare reading aloud where relevant and assess literary form separately. Include explicitly tagged, consented research-only negative controls in a separate experiment (e.g., a deliberately fluent invented fixture that changes a role or negation, or an ambiguous source fixture presented with unwarranted certainty) to test whether the verification process catches an apparent readability gain with a fidelity loss. Do not use such manipulated Scripture as an approved text; disclose and debrief any experimental manipulation and keep these results separate from ordinary reader qualification. Test whether adding explanatory notes improves understanding without conflating notes with text. Compare results at equivalent presentation conditions and track adjudicator disagreement and effort. Scale via stratified book/genre and audience sampling, targeted retest of high-risk changes and a correction channel, not by requiring a new reader panel for every verse or inferring whole-edition success from three passages.

### 10.4 Measure quality without false precision

Proposed evaluation scorecard:

| Measure | How to observe it |
| --- | --- |
| Material translation errors | Independently identified wrong meaning, omissions, additions, role/logic changes and source-base deviations per reviewed passage and proposition; severity and denominator reported |
| Critical-defect detection | Recall and false-positive counts on blinded injected cases, plus detection on natural failures |
| Context and clarity | Expert fidelity, discourse, literary form and ambiguity assessment; assess language quality against the profile’s register separately from source correctness |
| Reader comprehension | Blinded source-reviewed task responses per reader/passage/item, including correct, partial, unsupported inference, warranted uncertainty and missing responses; record denominators, audience, exact stimuli and note condition |
| Readability and intended use | Reader-reported difficulty, rereading, time, unfamiliar wording, oral-reading feedback and editorial assessment of register, cadence and cohesion; preference and automated readability formulas are diagnostic only, not fidelity or comprehension gates |
| Evidence integrity | Exact-to-source citation and alignment validity; independent review of whether cited evidence actually supports the finding |
| Editorial adherence | Applicable decisions identified, scope respected, exceptions justified, no hidden profile crossover |
| Authority and freshness | Applicable/current decision recall, wrong application of inactive/out-of-scope guidance per opportunity, false exclusion of valid historical evidence or authorized alternatives, and correct retained/reopened dispositions |
| Collective reliability and drift | Material errors introduced, detected, repeated or propagated across passes/assignments per independently labeled opportunity; compare initial versus later fidelity, cross-profile spillover, resolution of incompatibilities and common-mode agreement on wrong claims |
| Iteration benefit and amplification | Paired change from seed and per-round source-assessed error burden; corrected, persistent, introduced and recurrent defects; loss of admissible interpretations, unsupported rationale and wrong-consensus convergence; compare endpoint and cost with fresh-start and one-pass controls |
| Warranted intervention | Correct pre-draft questions, missed and unnecessary escalations, precision of affected dependency sets, unrelated rework and propagation of authorized corrections |
| Review efficiency | Reviewer minutes (median and upper tail), number of revisions, accepted findings, rework, unresolved issues and disagreement |
| Retrieval benefit | Incremental evidence quality and review burden versus lexical/reference baselines; held-out precision/recall |
| Operational reproducibility | Same frozen input produces same release bytes; manifest and round-trip testing |
| Openness | Rights inventory complete, reusable export and independent build demonstrable |

Report decision selection and release checks against independently labeled fixtures, including exact impacted IDs, review tiers, false blocks, false clearances, escalation persistence and historical replay. Track rights preflight separately from scholarly fidelity: operation-specific permission coverage, provenance completeness, incompatible derivative releases rejected, comparator exposure order and disposition of originality flags. Use authorized synthetic/open fixtures, never an unlicensed comparison corpus. A similarity screen cannot establish copyright compliance; measure its triage usefulness without elevating it to an approval gate on its own. Document counsel's scope and remaining uncertainties.

Before held-out testing, set ratified thresholds for tolerable false alarms, detection recall, stale-guidance errors, propagation, material-error change per iteration, valid-evidence retention and relative review workload using actual Stage A measurements. Predeclare scoring denominators, exposure conditions and assessor labels, including clean and ambiguous controls; track both false adoption and false suppression. Compare collective performance at comparable human effort and report cases where an added agent, context or rule made the result worse. No invented pass rates or claims of statistical significance. Initial hard gates: complete source coverage and provenance for the declared scope, valid mechanical checks, zero known unresolved blocking issues, current required human approvals, no known stale or unauthorized material dependencies, verified rights and reproducible compilation. A clean finite benchmark is not proof that all future verses are reliable. Apply the independently adopted audience-qualification gates to their declared scope; report any missing reader evidence or unmet audience objective rather than label the edition as qualified for that use.

Publish methodology, anonymized where necessary independent labels and disagreements, failure cases, denominators, code and configuration where rights permit. Preserve failed approaches and changed hypotheses rather than retroactively moving the goalposts.

## 11. Scale from passages to the complete Bible

Scale after review and evidence infrastructure prove that quality can be maintained, not merely because generation is inexpensive.

| Stage | Scope and deliverable | Exit condition |
| --- | --- | --- |
| A — Vertical slice | Three passage cases; one primary profile; scoped second-profile rehearsal; bounded review and deterministic release preview | Qualified review exercised; scoped second-profile behavior demonstrated (actual divergence only if warranted); complete evidence trail; one decision-lifecycle rehearsal and minimum paired iteration trajectories assessed within the review budget; bounded reader protocol rehearsed or deferred with documented capacity and coverage limits; failures documented |
| B — Challenge corpus | Selected cases, repeated seeds, both research profiles, four-arm iteration study, clean controls, held-out tests and error injection | Agreed verification and review gates met against baselines; retrieval contribution, iteration benefit/error amplification and longitudinal reliability measured; stale/unauthorized release refusals demonstrated; audience-specific comprehension and readability measures evaluated on held-out cases against predeclared criteria; rights and governance established |
| C — Complete books | One relatively short Greek book, a Hebrew book or a bounded poetic collection; cross-book decision consistency | Complete structure and coverage; coherent whole-book review including discourse and reading coherence; sampled reader qualification for the intended use; credible reviewer capacity and correction process |
| D — Broader corpus | Additional genres, Aramaic passages, explicit OT/NT and LXX links; multiple approved reviewers | Regressions controlled; book-level approval; source and canon policy validated for each selected edition |
| E — Whole edition | All books included in the edition's declared canon, complete references, notes and distribution artifacts | Manifest-defined scope exactly covered; all approved text; rights/corrections/release gates passed; independent build demonstrated |
| F — Additional traditions and languages | New stewarded editions and languages based on reusable evidence | Each edition independently qualified; language and community expertise in place; no inheritance of approval by assumption |

A full Bible is not an obligation to produce all traditions simultaneously. A first 66-book edition might be a manageable initial target if adopted by its stewards; extensions of canon, alternative textual traditions and languages follow their own source and review qualification.

### 11.1 Pipeline economics and throughput

The rough scale of a common 66-book English versification is around 31,000 verse addresses, with a distinct count of passages, paragraphs and source-specific units. Every edition should report its own measured manifest count. Passage-oriented generation and review reduce overhead but do not eliminate the volume of human responsibility.

For capacity discussion only: at 5 minutes of qualified human review per verse-equivalent across 31,102 addresses, the primary review requires about 2,592 person-hours before secondary review, disputes, policy work and coordination. At 10 minutes it requires about 5,184 hours. These are illustrative arithmetic, not a forecast or proposed quality ceiling. Pilot measurements of passage size, review time, rework and additional specialist review must replace both assumptions.

Batch generation by coherent passage, schedule independent assignments, reuse pinned evidence and cache only under exact input identity. Store token usage and provider-specific costs per run and per approved passage, including critique, retries and retrieval. Use the pilot's measured unit costs and throughput to budget book-level batches. As the corpus grows, prefer targeted re-evaluation of changed dependencies and periodic broad consistency/sampling audits. Never lower review gates to meet a release date.

Model the human cost of change separately from first review: estimate affected IDs and tier counts before adoption, measure actual minutes for mechanical verification, targeted review and full review, and audit mistaken scope inclusion/exclusion. Unrelated decisions must not inflate these costs. Budget source and permission research, reviewer onboarding, rights review and independent legal advice as real work; a whole-Bible generation estimate is not a translation or rights-clearance estimate.

### 11.2 Scalable storage and indexes

The authoritative corpus is sufficiently structured to remain portable; it does not need a custom graph database initially. Use relational source references and adjacency tables for typed relationships and reverse dependencies. Use exact nearest-neighbor search as a reference baseline for the pilot, with approximate indexes only after recall and performance measurement. Store raw directed neighbor nominations separately from any derived undirected graph and pin construction parameters.

For an order-of-magnitude storage illustration, 31,102 units × 1,536 float32 dimensions is approximately 182 MiB of raw vectors for one model, granularity and edition, excluding metadata and indexes. Additional languages, passages, witnesses and model families multiply that footprint, and indexes can add significant storage. Keep independent manifests per space; deduplicate identical input bytes without conflating their source identities. Only redistribute vectors with verified permissions and a reproducible manifest.

Scale the worker implementation with job leases, retry limits, bounded concurrency, checkpoint recovery and transactional promotion. Verification and release must remain independent of worker concurrency or order. Publish immutable book-level snapshots along the way, not a mutable database dump whose current state serves as the official translation.

## 12. A reader experience grounded in Scripture

A reader opens a named edition and finds the text, not a chat response. The default reading experience is quiet and complete within that edition's approved scope. Advanced views are optional, not a prerequisite to reading.

- **Read:** stable text, book and chapter navigation, search, references and edition version.
- **Compare:** side-by-side independently approved editions, aligned by source-aware passage identity; show material differences and their evidence.
- **Inspect:** select a word or phrase to see qualified linguistic information, source spans, governing choices, alternatives and review status.
- **Explore:** follow reviewed quotations, parallels, lexical links and context-preserving related passages.
- **Understand a decision:** see the rationale, who approved it, other positions and any documented uncertainty, without requiring the reader to inspect raw model logs.
- **Report a concern:** reference the exact edition release and passage with the source-based question or correction.

The reader and translation pipeline should resolve relationships and edition-specific evidence from the same versioned knowledge layer. Presentation differs from retrieval for a translation worker: the reader sees released text and appropriately qualified relationships, not unreviewed neighbor lists passed off as commentary. An edition switch changes the selected released text and applicable editorial explanation; it does not rewrite a passage or change the underlying source evidence to match the reader.

The exploration layer is an optional capability, not a prerequisite for owning or reading an edition. Public datasets and file formats should make integration into existing open Bible tools possible without a service agreement. A reader built on an existing Bible edition should remain separate from experimental rendering data; it could consume approved connections, verified evidence or new released editions incrementally without replacing its original corpus.

Provide an accessible way to report an unclear expression or perceived misunderstanding against the exact edition, release and passage, without assuming the report establishes a source error. Use the feedback channel to nominate retests or governed reconsideration, not to personalize or silently rewrite the published text. Any adaptive study explanation remains distinct from Scripture and is independently testable for its own comprehension and accuracy.

Reader autonomy matters. Selecting an edition or explanatory profile is deliberate; do not infer a person's theological affiliation from their reading history or use a belief profile to nudge a preferred interpretation. Scripture remains visibly distinct from editorial and computational material.

## 13. Collaboration and publication model

### 13.1 Proposed repository

```text
/
  README.md
  LICENSES/
  NOTICE.md
  CONTRIBUTING.md
  rfd/0001-open-architecture-for-scripture-translation.md
  schemas/
  sources/manifests/
  foundation/
    passages/
    alignments/
    analyses/
    relationships/
  governance/
    decisions/
    profiles/
  renderings/
  reviews/
  verification/fixtures/
  experiments/
  pipelines/
  compilers/
  releases/
```

Large payloads and sensitive/restricted evidence need not live in Git itself. Store immutable artifacts out of band with identifiers, digests and redistribution status. Public revisions should reference usable license-compliant evidence, and explicitly disclose if some support cannot be redistributed. Do not claim fully open reproducibility for a release that requires unavailable private data.

### 13.2 The first public site

Start with the RFD, prior art, proposed principles, contribution instructions and an invitation to scholars and translators. Establish a public GitHub discussion or equivalent forum. Publish the RFD with discussion status, a revision history and named editorial contact before beginning broad corpus generation. The first version should not masquerade as a finished Bible product.

Invite concrete critiques: Which source texts are appropriate? Which evidence and review gates are missing? Which problems already have solutions? Would existing projects contribute or adopt shared infrastructure? What would make a scholar willing to put their name on an individual reviewed passage?

The most valuable contribution could be a common review and verification toolkit that improves existing translations. The RFD should not prejudge that the only legitimate outcome is a separately branded English Bible.

## 14. Open questions and decisions sought

1. **Mission and integration.** Should the initiative create a new translation, provide shared verification infrastructure, contribute to an existing open edition, or pursue these sequentially?
2. **Textual foundations.** Which named Hebrew/Aramaic/Greek editions and witness resources meet the philological and licensing requirements? How do we represent differing boundaries and canons?
3. **Faith and governance.** What Christian commitments should define the project's charter, how are tradition-specific stewards appointed, and who can approve or reconsider scope-specific decisions?
4. **Translation philosophy.** What balance of formal correspondence, natural expression, literary form, accessible language and ambiguity preservation is appropriate for initial profiles?
5. **Evidence admissibility.** What evidence must accompany consequential semantic or textual disagreements? How do we distinguish admissible alternatives from tendentious ones?
6. **Reviewer qualification.** Which credentials, source-language competencies, independent review requirements and correction procedures are necessary for named editions? How will reviewers be supported and compensated if needed?
7. **Licensing.** Can the selected original-language editions, provider arrangements, contributor grants and source-first generation architecture actually support CC0 translation releases worldwide? What component attributions, downstream rights, originality review and permission determinations are essential? What remains uncertain after counsel review?
8. **Model design.** Which model families provide complementary value, how can common-mode failures be detected, and what role is appropriate for an open-weight multilingual model? How much provenance can be released?
9. **Retrieval.** Which source representations, retrieval methods and embedding models, if any, demonstrably improve on exact reference and lexical retrieval for translation review or reader exploration?
10. **Publication thresholds.** What material-error detection, reviewer-effort and retrieval thresholds should be predeclared after the pilot? When should a release remain experimental?
11. **Sustainability.** Who stewards the domain, repository, releases, named editions, funding and contributor disputes over the long term?
12. **Reader adaptation.** How should users compare editorial choices without turning Scripture into personalized output or obscuring which edition they are reading?
13. **Collective reliability.** Which context and review protocols prevent erroneous inherited conclusions, outdated authority, and incompatible local decisions from propagating without discouraging legitimate disagreement or reconsideration? How should we measure these across repeated and independent assignments?
14. **Iterative refinement.** Under what conditions does a successive draft–critique–revision loop correct source-level errors, and when does it reinforce or introduce errors while converging? At comparable inference and human-review budgets, when is another iteration warranted rather than fresh analysis or human adjudication?

15. **Reader qualification.** Which audiences and reading tasks should initial profiles serve, what source-grounded comprehension criteria and literary-quality measures are appropriate, and how can we demonstrate improvement without losing ambiguity, changing meaning or privileging familiar wording?

### Requested disposition

Approve discussion of the architecture and RFD 0002's companion lifecycle; recruit a small qualified review group, rehearse the human workflow, and authorize real Stage A generation only after operation-specific source rights, reviewer availability and pilot scope are agreed. Synthetic engineering tests can precede that gate; they do not constitute source permission or scholarly approval. Do not approve a complete translation, a specific tradition's positions or a whole-Bible production run through acceptance of this RFD.

A follow-on implementation proposal should identify actual source snapshots, exact test cases and held-out splits, reviewers who have consented to participate, the primary research profile and scoped second-profile fixture, the Stage A candidate and reviewer-minute budgets, bounded reader recruitment and consent protocol, source-reviewed task rubric and reader/moderator time budgets, measurable gate criteria and the release naming policy.

## 15. References and precedents

The following resources inform the proposed architecture. Links are reference points, not endorsements. Verify exact editions, versions, licenses and provider terms again at ingestion or release. No empirical outcomes for the proposed retrieval, collective intelligence or agent-drift mitigation methods are claimed; the pilot is intended to establish their value or limitations.

- Berean Bible, [Terms and Conditions](https://berean.bible/terms.htm).
- World English Bible, [Public-domain statement](https://ebible.org/eng-web/copyright.htm).
- Open English Bible, [repository](https://github.com/openenglishbible/Open-English-Bible).
- Open Word Bible, [method and licensing](https://openwordbible.org/about/).
- Biblia Libera, [pipeline and review methodology](https://github.com/biblialibera/biblialibera).
- Lumin, [How the Lumin Translation was made](https://www.lumin.faith/lumin-translation), updated December 28, 2026.
- Bible Aquifer, [resources and licensing](https://www.aquifer.bible/faqs).
- unfoldingWord, [Strategic Language Resources](https://unfoldingword.org/strategic-language-resources/).
- STEPBible, [data repository and notices](https://github.com/STEPBible/STEPBible-Data).
- Open Scriptures Hebrew Bible, [morphology project and license](https://github.com/openscriptures/morphhb).
- SBL Greek New Testament, [source repository](https://github.com/Faithlife/SBLGNT).
- Unified Scripture Format, [USFM/USX/USJ specification](https://docs.usfm.bible/usfm/3.1/introduction.html).
- Creative Commons, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) and [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- U.S. Copyright Office, [Copyright and Artificial Intelligence, Part 2: Copyrightability announcement](https://www.copyright.gov/newsnet/2025/1060.html).
- Feng et al., [Language-agnostic BERT Sentence Embedding](https://aclanthology.org/2022.acl-long.62/), ACL 2022.
- OpenAI, [Vector embeddings documentation](https://developers.openai.com/api/docs/guides/embeddings).

The proposed methods and qualification plan stand on their own. No unpublished study is cited as evidence for empirical performance or needed to inspect or adopt this proposal. Any future quantitative claims will require accessible evidence, permissions and appropriate reproducibility checks.

---

### Revision history

- **0.10 — December 29, 2026:** Clarify the infrastructure, Scripture knowledge and edition outputs, independently describable edition dimensions, governed import, and verification records; introduce companion contracts without replacing earlier research, budgets or gates.

- **0.9.3 — December 29, 2026:** Distinguish source fidelity, language quality, reader comprehension and preference; define reader evidence authority, exact dependencies and release coverage, a bounded Stage A reader study and held-out Stage B evaluation with negative controls. No additional Stage A candidate snapshots or translation approvals are implied.

- **0.9.2 — December 29, 2026:** Add three optional Stage B translation-decision challenge cases covering contextual lexical force, intertextual viewpoint and pragmatic inference, with source evidence, negative controls and lifecycle exercises. Stage A scope and proposed editorial positions are unchanged.
- **0.9.1 — December 28, 2026:** Make the motivating risks of iterative error amplification and unestablished independent creation and reuse rights explicit; the underlying verification and licensing proposals are unchanged.
- **0.9 — December 28, 2026:** Align the architecture with RFD 0002's effective authority, exact selection, scoped impact and dependency-specific re-review; distinguish qualified blockers from ordinary inquiries, specify human rehearsal and adversarial qualification, and establish source-first drafting, operation-specific rights and originality controls. No source edition, licensing grant or scholarly policy is adopted by this revision.
- **0.8.1 — December 28, 2026:** Clarify two remaining Stage A references to match the one-primary-profile pilot and scoped second-profile rehearsal. No substantive change.
- **0.8 — December 28, 2026:** Bound Stage A to a feasible reviewer workload with one primary profile, one seed per case and two A/B rounds, reusing artifacts across demonstrations; reserve the expanded iteration matrix, repeated seeds, controls and ablations for Stage B.
- **0.7 — December 28, 2026:** Establish iterative refinement versus error amplification as an explicit research question, with paired per-round trajectories, conventional and fresh-start controls, blinded independent scoring, rationale-exposure and propagation tests, and evidence-based stopping.
- **0.6 — December 28, 2026:** Make collective intelligence and agent drift explicit research objectives; specify scoped authority and freshness, evidence-independent critique, longitudinal qualification, and guardrails against propagating stale guidance or earlier errors.
- **0.5 — December 28, 2026:** Frame semantic and canonical retrieval as testable hypotheses, explicitly decouple the architecture from existing implementations, and define an independent corpus and baseline; separate the architecture views and document feedback paths.
- **0.4 — December 28, 2026:** Correct the Psalm 102 quotation reference, render the architecture as an accessible static diagram, and remove reliance on unpublished supporting documents.
- **0.3 — December 28, 2026:** Establish the Freely identity and public-facing reference boundaries; preserve the proposed architecture, governance, verification and qualification sequence.
- **0.2 — December 28, 2026:** Formalize the shared Scripture knowledge layer, evidence context contract and bounded retrieval ablation.
- **0.1 — December 28, 2026:** Initial architecture and qualification proposal.

The objective is not to make Scripture conform to an algorithm. It is to make our human work of translating and studying Scripture more transparent, accountable and freely available.

**A shared foundation. Faithful editions. Evidence open to examination. Scripture freely given.**
