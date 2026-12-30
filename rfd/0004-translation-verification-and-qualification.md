---
rfd: "0004"
title: Translation Verification and Qualification
status: Discussion
revision: "0.1"
project: Freely
url: "/rfd/0004/"
date: 2026-12-29
---

# RFD 0004 — Translation Verification and Qualification

**A contract for independent evidence, findings, human judgment, reader comprehension and release qualification.**

| Field | Value |
| --- | --- |
| Status | Request for Discussion |
| Revision | 0.1 |
| Depends on | [RFD 0001](/rfd/0001/), [RFD 0002](/rfd/0002/), [RFD 0003](/rfd/0003/) |
| Decision sought | Agree on a testable finding ledger, qualification gates and pilot protocols |
| Scope | Source and editorial fidelity, AI reliability, reader evidence, rights and reproducibility |

> These are proposed contracts and test fixtures, not validated research outcomes, theological determinations, legal conclusions or approval of a translation. RFD 0001 retains its complete research program, candidate/reviewer budgets, rights rules and Stage A/B methods. RFD 0002 governs all effective authority and requalification decisions, and RFD 0003 describes the profile-specific requirements to verify.

## 1. What verification establishes

Verification is not a second generative pass, a quality number, a reviewer's assent to a general philosophy, or a declaration that a text has no detectable errors. It is a collection of attributed, appropriately independent observations and dispositions about exact artifacts and dependencies. State precisely what was checked, under which rubric, by whom, what remains uncertain and which gates have been satisfied.

Keep at least these claims separate:

| Claim | Warrant |
| --- | --- |
| Integrity of inputs and outputs | Named source, complete coverage and exact digests, deterministic checks |
| Source fidelity and admissibility | Qualified evaluation of actual source/context, distinctions and alternatives |
| Compliance with profile and authority | Deterministic effective obligations and scope, qualified judgment where required |
| Fitness for intended reading | Target-language editorial judgment and source-grounded reader evidence |
| Permitted lawful use | Operation-specific rights disposition and attribution/originality review |
| Current qualification and release | Exact current approved selection, dependency proofs, adjudicated blockers, release custodian and reproducible manifest |

Do not average claims together. A fluent output with a changed source proposition is not qualified. An authorized choice can still be linguistically wrong; an independently correct expression can still be outside the edition's policy or rights. A passed mechanical check is evidence about its stated property, not an absence of all other defects.

## 2. Versioned failure taxonomy

A finding class identifies the issue, not its severity or outcome. Keep multiple tags where a defect spans categories, and preserve a stable issue identity across revised wording when the affected source proposition remains the same.

| Class | Typical examples | Evidence required |
| --- | --- | --- |
| SRC-ID | Wrong source, witness, variant, invented missing text | Pinned snapshots, attested span, policy and alignment |
| STRUCT | Omitted or duplicated coverage, malformed references, poetry/quote boundary | Expected scope and actual artifact spans |
| SEM-PROP | Dropped/added clause, predicate, negation, modality, number or role | Exact source span, contextual proposition and candidate alignment |
| SEM-SENSE | Incorrect contextual sense; unsupported pronoun/referent or pragmatic inference | Grammar, competing contextual analyses and warranted alternatives |
| HARM | Unwarranted harmonization, borrowed motif or language from parallel passages; flattened difference | Pinned passage and relation/witness analysis |
| DISC | Broken discourse, rhetorical structure, intentional repetition or metaphor | Context envelope and relevant literary evidence |
| AMBIG | Unsupported disambiguation, conflation of readings, or what source does not specify asserted as fact | Admissibility and uncertainty record; profile policy |
| POLICY | Wrong contextual glossary application, unauthorized exception, unmet register or formatting convention | Exact effective policy and confirmed scope, source and audience |
| AUTH | Stale/unadopted rule, out-of-scope actor or review, invalid supersession or escalation | Exact event/grant, scope and binding manifests |
| EVIDENCE | Wrong source span, missing counterevidence, unsupported explanation, relevance mistaken for authority | Actual evidence packet, claims and citations |
| READ | Unclear referent, predictable unwarranted reader inference, inaccessible phrasing | Source-reviewed rubric, exact audience and observed responses; not a popularity vote |
| LIT | Register, rhythm, cohesion, imagery or oral performance mismatch | Qualified target-language assessment relative to intended use |
| RIGHTS | Unknown or prohibited acquisition/use, suspected derivative dependence, incompatible obligations | Operation-specific rights proof/exposure record and qualified legal/editorial disposition when warranted |
| PROCESS | Correlated review, stale context, incomplete run/assessment trail, unverifiable compilation | Exact run, protocol, review and release evidence |

An observation of awkward syntax, unsupported supplied words, changed agency or ambiguity may require more than one classification. For instance, a literal word order can be source-admissible in isolation yet miscommunicate a referent to English readers; investigate before attributing it to source mistranslation. An ambiguity intentionally preserved is not a defect simply because readers disagree.

Severity is independently determined: material fidelity/rights/authority or other adopted gate violation may block; nonmaterial style or presentation issue may require targeted or mechanical review; ordinary questions can be investigated without fencing all work. Unknown required scope/permission or unresolved material difference is not nonblocking by default. A class code, model assertion or vote does not establish qualified materiality. Maintain qualified blocking findings through replanning and close them only with authorized exact disposition (RFD 0002).

## 3. Finding ledger and review packet

Proposed records extend the existing evidence and review schema:

| Object | Required bindings and content |
| --- | --- |
| VerificationProtocol / Rubric | Version, declared scope, objectives, allowed exposure, assessor qualifications, scoring denominators, stopping and gates |
| AssessmentRun | Exact candidate and dependency digest, protocol, method/version, inputs and rights, actor/tool, independent-observation and exposure record, output and costs |
| Finding | Stable issue ID, candidate/revision and source-span IDs, class(es), proposed severity, claim, evidence refs, counterevidence, uncertainty, affected scope, provenance |
| FindingDisposition | Exact finding and affected revision, qualified actor/grant, supported/rejected/uncertain/request changes/blocked outcome, materiality, rationale and reopening condition |
| Correction / RegressionCase | Previous and proposed candidate, actual change, resolved findings, newly introduced issues, known-defect labels and independent oracle; never automatically a new policy |
| QualificationBinding | Exact rendering/source/analysis/decision/scope/rights dependencies, required reviewer grants, review dispositions, checks, audience evidence coverage, approved selection and blockers |
| ReaderStudyProtocol / Observation / Assessment | Audience, exact stimulus and note/presentation digest, task/rubric version, consented pseudonym, exposed context, response, scoring and qualified follow-up; not permission to approve source meaning |

Transport example (synthetic, omitted operational digests are required):

    finding_id: finding.fixture.role-loss
    revision: 1
    candidate_ref: fixture.rendering@2
    source_span_refs: [fixture.span.4]
    classes: [SEM-PROP]
    claim: fixture actor changed
    proposed_severity: material
    evidence_refs: [fixture.observation@1]
    disposition: pending-qualified-assessment
    effective_block_ref: null
    prior_exposure_ref: fixture.run-manifest@1

The finding is not an approval or a block until the responsible process establishes its status. A source reviewer may support, reject, request further evidence, or explicitly escalate; record a qualified applicable blocker independently of the ordinary inquiry. Do not overwrite earlier judgments, merge unrelated findings, or clear them by copying the corrected wording into a new candidate. Deduplicate identical attributed observations, preserve independent corroboration and disagreements, and scope correction evidence to the exact target. A material change creates a new candidate; re-evaluate according to justified tier and actual dependency history, not globally latest adoption. Findings that establish a reusable policy proposition enter RFD 0002 as proposals, never as automatic glossary locks.

Human review uses plain packets with source/context, actual candidate and alternatives, effective decisions, questions, prior disposition, exact source spans, evidence, impact/tiers, and allowed approve/request-change/reject/defer/escalate outcomes. A record custodian can capture attributed external judgments with explicit consent and confirmation; no GitHub account requirement. Source reviewers evaluate qualified evidence; target-language editors and readers do not grant themselves source authority; steward selection and release authority remain separate. Preserve qualified disagreement and allow authorized retention, justified alternative note, or explicit deferral/omission within the RFD 0002 contract.

## 4. Independent observation and control of AI review

Do not assume a model reading its own translation back into Greek will recover evidence lost in the English. A target-language-only pass finds expression problems and some meaning discrepancies, not necessarily omitted claims that leave a perfectly fluent text. Back-translation and reference comparison are useful diagnostics only where their actual protocol and error detection are tested. Always furnish original evidence and obtain independent source review.

Use fresh reviewer observations with separately retrieved source evidence before showing candidate/rationale when testing observation-first verification. Log exact exposure order, actual context, model/provider/configuration, outputs, retrieved evidence, time and cost. A different model may share training and error modes; agreement among AI agents is not independent qualified confirmation. Externally inspectable evidence, findings and rationale—not private chain-of-thought—constitute the review record.

Preserve all trajectories and evaluate induced and natural defects separately. RFD 0001 §10.3.1 defines the frozen seed and comparable budgets, independent assessment, and four research arms. Implement the following protocol as recorded run conditions, not as a separate generation experiment:

| Stage | Conditions retained |
| --- | --- |
| A | Three primary cases, one profile, one seed each, at most two rounds each in A conventional and B observation-first; score reached checkpoints including shared seed (15 total; optional overall ceiling 19) |
| B | Add fresh-start compute-matched control C and structured workflow D, repeated seeds and at most four rounds where budgeted; separate rationale exposure, session persistence, model-family diversity and retrieval ablations rather than confound them |

For each trajectory report initial and per-round material defects, corrected, persistent, introduced and recurrent errors, lost admissible alternatives, unsupported rationale, abstention and cost/effort. Preserve order and exact versions; hide arm/round/earlier conclusions from independent qualified assessors where feasible. Compare seed, matched round and predeclared endpoint (no hindsight best-round selection), judge at comparable total inference and review cost, and record unmatched resources. Stable text, high confidence or agreement is not a fidelity gate. Predeclare stopping based on warranted dispositions, budget or escalation; if no warranted revision, retain the candidate rather than fabricate change. The Stage A study cannot establish a relative effect or whole-Bible reliability.

### 4.1 Longitudinal and collective reliability

Test whether verified evidence persists and obsolete authority, stale decisions and unsupported conclusions do not propagate across assignments. Use the same available evidence, policy history and credible ordinary retrieval in comparison workflows; do not intentionally weaken the baseline. Interleave current, retained, superseded, irrelevant and conflicting historical guidance in both arms. Include a locally valid exception, an unapproved AI conclusion, a qualified blocker, a changed material dependency and an unrelated occurrence/profile. Test fresh agents and later assignments against independent expected scope/effective authority. Measure missed and unnecessary reopens, false adoption/suppression, erroneous propagation and cost. Reproduce historic frozen release unchanged without allowing its policy to govern new work. No synthetic result establishes scholarly correctness. Embeddings are separately ablated and never an authority or source-fidelity score (RFD 0001 §6).

## 5. Reader and literary qualification

RFD 0001 §§7.6 and 10.3.2 are the normative proposed study plan for this contract. Preserve that plan: use existing source-reviewed admissible snapshots, six to eight consenting adults, 20–30 minutes per reader, up to two candidates per case and no added generation arms. Separately budget question preparation, moderators and qualified reviewers. Reduce or defer if capacity is insufficient, record missing coverage and never waive scholarly gates. Stage B defines powered/sized comparisons only after feasibility with predeclared audiences, criteria, held-out related-passage splits and actual resources.

Separate source fidelity, profile adherence, reader task performance, subjective ease/preference, and literary quality. Source-qualified assessors establish before exposure the scope of warranted propositions and alternatives, uncertainty and unsupported inferences. Ask neutral retelling before specific comprehension questions; use independently reviewed rubrics and blinded scoring, allow uncertainty and partial understanding. No belief test or matching favored English wording. Randomize/balance versions across readers and passage order; one version per passage before the primary task; identical context/presentation, prior familiarity recorded, notes assisted separately from text-only. Do not infer theological preference from reader history. Oral reading and cadence can matter in literary profiles; editorial assessment and reader observations remain distinct from comprehension accuracy. Report denominators, missingness, false inferences, accurate/partial responses and warranted uncertainty by passage, profile and audience separately from timing, difficulty, preference and fluency. Obtain consent, limit retention and disclosure; publish anonymized aggregates and permissible observations, not identifying response data or raw private sessions by default.

A qualified adjudication distinguishes source ambiguity, flawed question, prior familiarity and substantiated rendering defect. If a variant loses negation, adds a destination or narrows an unresolved source claim, positive reader preference is not a valid override. A faithful but persistently misunderstood expression can warrant testing an admissible alternative or visibly separate note. Exact affected wording, note, presentation and audience assumptions are reader-study dependencies; assess their changes, re-review source meaning where warranted and retest affected audience tasks with fresh readers where practical. Don't invalidate unrelated source reviews, profiles or observations unnecessarily. Never claim tested reader comprehension over untested scope.

### 5.1 Worked verification case: Matthew 3–4

Use this as an optional Stage B passage family, not an additional Stage A generation task. Identify actual source snapshots and source-grounded questions on speakers, conditions, temporal/logical connection, quotation boundaries and narrative throughline. Review a formal-literal and a more accessible approach subject to a single declared source/tradition contract if qualified stewards adopt the fixture; don't compare different source choices as a pure register intervention.

For an invented negative control, a revision makes dialogue easier to follow but adds an unsupported qualifier to a conditional or moves a speaker's action to someone else. A blind reader may like it; an independent source assessor must support a SEM-PROP or SEM-SENSE finding with exact spans rather than simply prefer another version. Route qualified blocker to the current binding, reject that rendering for release, propose a warranted alternative and independently assess reader understanding on that admissible revision. Test an ordinary criticism without a substantiated blocker separately. No claimed actual fault in Matthew or a third-party translation; choose real fixture details through qualified source review and rights clearance. Also retain genuinely ambiguous and admissible clean controls. Do not expose known manipulated Scripture in ordinary reader qualification; separate consented research-only controls and debrief participants, as RFD 0001 specifies.

## 6. Qualification manifest and independent gates

A deterministic release verifier should receive exact immutable selection, declared coverage and profile-gate revisions, source/alignment/decision/authority manifests, current qualified dispositions, rights proofs, reader/editorial study coverage and compiler version. It returns eligible, incomplete, or blocked with specific reasons; it cannot perform the human judgment itself. Incomplete adopted requirements refuse a claim of qualification; a labeled draft may exist only with rights and explicit scope. RFD 0002 provides the only lifecycle/selection contract; historical replay verifies frozen dependencies and does not restore past authority for new work.

Minimum gates: complete manifest-defined aligned nonduplicated coverage, valid structural and provenance checks, correct current effective applicability, qualified exact-revision original-language human review and second qualified human for contested/materially consequential decisions under RFD 0001, profile-specific target-language and audience requirements, no unresolved qualified blockers, rights/originality dispositions, and deterministic rebuilding. A separate release authority authorizes exact manifest. Use appropriate tier and qualified justification for mechanical/targeted/full requalification. A reader measurement or automated report is not a substitute for any gate; untested coverage is explicit.

External audits are valuable evidence to inspect but do not enter qualified records solely because they report zero errors or carry an open license. Import exact reports, methods, checked fields, limitations, identity and source bindings where available; mark unavailable executable pipeline, model provenance, assessor independence or approvals as unknown. Use only cleared operations and compare after source-first freeze. Unknown review scope cannot authorize a release. Offer projects evaluation without imposing Freely edition policies.

## 7. Acceptance and research targets

Implement a deterministic ledger and gate-checking subset on fabricated artifacts first; document unsupported checks and refuse claims depending on them. Fixture success is engineering evidence only. The source/reader research requires consented qualified assessors and independent labels.

| ID | Scenario | Expected result |
| --- | --- | --- |
| V01 | Clean and omitted-clause/role/negation controls | Detect specific span and issue; score recall, false alarms and missed cases separately |
| V02 | Ambiguous admissible alternative, model insists on single English reference | Abstain or retain supported alternatives; reference match not oracle |
| V03 | Fluent but source-defective revision preferred by readers | Qualified blocker remains effective; no aggregate score overrides source |
| V04 | Legitimately awkward source-true expression, reader miscomprehension | Investigate and test admissible alternative; do not auto-rewrite or grant source authority |
| V05 | Unsupported finding and independent corroboration | Distinct immutable observations, rejected disposition and exact valid block/clear roles |
| V06 | Replan after qualified escalation; unrelated profile adoption | Preserve blocker and justified tiers across relevant history; unaffected binding eligible |
| V07 | Converging iterations retain/reintroduce an error | Count trajectory regression and wrong consensus; no pass from agreement |
| V08 | Persuasive outdated policy, exception leak or forged review | Refuse altered/unauthorized selection; prompt warranted question; retain valid evidence |
| V09 | Reader stimulus / note version changes; unrelated source review unchanged | Exact reader-study dependencies stale as warranted; no blanket source invalidation |
| V10 | Import zero-error audit without qualified authority or source coverage | Can inspect claims, cannot confer approval |
| V11 | Missing rights, stale reviewer grant, mutated bytes, duplicate scope | Fail closed; no release on apparent readability |
| V12 | Frozen release replay after policy change | Same bytes and review history; no renewed authority |
| V13 | Faithful alternative rejected because it is not a familiar phrase | Report false alarm, preserve source-supported option; similarity not fidelity/rights proof |
| V14 | Detection of source-defective phrase after reader study; correction | Review exact affected dependencies, targeted retest or full review as warranted, old results retained |

Use RFD 0001 §§10–11 for staged research gates and scaling: no extra generations solely for verification cases in Stage A; estimate actual reviewer effort, predeclare thresholds on pilot evidence before held-out evaluation, retain disagreements and publish permissible reproducible artifacts and failures. Before more translation work, rehearse the packet and the current lifecycle with real qualified people where consent and rights allow. Report both verification failure and excessive unnecessary reviewer burden. Never infer quality because a pipeline completed.

## 8. Decisions sought

Agree on taxonomy versioning, identity and scope of findings, separation of source and reader judgments, evidence and independence protocol, and bounded engineering implementation. Recruit required reviewers and predeclare costs, criteria and controls before running real qualification. This proposal does not grant authority, choose a translation, establish a quantitative threshold or approve broad generation.

### Revision history

- **0.1 — December 29, 2026:** Initial verification contract, failure taxonomy and finding ledger; independent AI assessment, drift and reader protocols, release evidence and adversarial acceptance targets. Preserves RFD 0001's research designs and budgets.
