---
rfd: "0003"
title: Edition Profiles and Translation Methodology
status: Discussion
revision: "0.1"
project: Freely
url: "/rfd/0003/"
date: 2026-12-29
---

# RFD 0003 — Edition Profiles and Translation Methodology

**An explicit contract for composing, governing, qualifying and maintaining a named Scripture edition.**

| Field | Value |
| --- | --- |
| Status | Request for Discussion |
| Revision | 0.1 |
| Depends on | [RFD 0001](/rfd/0001/) and [RFD 0002](/rfd/0002/) |
| Decision sought | Approve discussion of a profile-composition contract and bounded synthetic qualification |
| Non-goal | Define a correct theology, ratify a textual base or translation, or confer authority on actual communities |

> All profiles, rules, records, actors and alternatives below are illustrative. This RFD does not represent a tradition, establish scholarly approval or grant rights. It elaborates RFDs 0001 and 0002; their source-first, scope, review, rights and release requirements remain in force.

## 1. Motivation

A Bible translation is governed by many decisions, some global, others particular to a phrase or literary context. Naming an edition “literal,” “accessible,” or “Catholic,” for example, does not resolve what to do with word order, a textual variant, an idiom, an overtone, or a supplied pronoun. A single unversioned system prompt leaves such decisions implicit and makes inconsistency hard to identify.

We want explicit methodology without pretending a specification mechanically determines the correct translation. It identifies the intended use, source requirements, permissible choices, responsible authorities and expectations against which a candidate can be reviewed. Several admissible expressions may satisfy the same requirements. Neither an analytical English version nor a consensus of renderings is the language-neutral foundation. Every edition is downstream of source evidence.

Freely should enable existing projects to retain their own editorial methods and identities. A profile is a contract that a particular community can adopt, not a claim to speak for everyone in a named tradition.

## 2. Three layers of edition identity

| Layer | Content and authority |
| --- | --- |
| Shared knowledge | Pinned source texts/witnesses, alignments, reviewed observations, admissible alternatives and uncertain analyses; qualified source authorities establish their evidence status |
| Governed profile | Specific choices about canon, textual base, contextual editorial requirements, methodology, language and register; scoped edition stewards adopt decisions under RFD 0002 |
| Released edition | Immutable selected rendering and note revisions, exact profile revision, approval bindings, source and rights manifests, coverage and compiler identity; release custodian verifies eligibility |

A single shared knowledge corpus can contain differing source editions or conflicting admissible analyses. A profile binds the source snapshots it uses; it does not collapse them into one alleged original. A released edition has stable bytes. Readers choose a released edition or an explicitly separated study/explanation layer; they do not cause adaptive rewriting of Scripture.

## 3. Profile dimensions

| Dimension | Required declaration | Illustrative decisions |
| --- | --- | --- |
| Canon and reference model | Named book set, order, mapping, superscriptions, noncontiguous/variant coverage | Include books in a particular declared collection; map alternate numbering without inventing text |
| Textual basis | Named source editions by scope, witness policy, variant and lacuna handling | Main text vs note, explicit alternate readings |
| Editorial tradition | Steward, scope, explicit commitments and alternatives | Divine-name conventions, terminology, tradition-sensitive readings within admissible evidence |
| Translation methodology | Correspondence, idiom, ambiguity, implied content and discourse requirements | Preserve intentional imagery and lexical repetition where justified; disclose supplies; distinguish source ambiguity from English difficulty |
| Language and register | Target language, audience, reading use, formality and accessibility requirements | Contemporary ordinary reading, elevated oral reading, analytical study |
| Literary and presentation policy | Poetry, paragraphing, quotations, note conventions, capitalization, layout | Distinguish verse address from working passage; mark supplied or disputed content where adopted |
| Qualification/release policy | Scholarly, target-language, reader, rights, review-independence and coverage requirements | Require independent review for consequential decisions, report audience-sample coverage |

No dimension is a license to reduce fidelity. Analytical, literary and general-reading registers can coexist under the same source and tradition commitments; conversely, a register can serve more than one independently governed tradition. Profiles are not a mandatory Cartesian product. Every composite is explicitly proposed, checked for compatibility and adopted under the scoped lifecycle. Name the actual community and steward rather than a whole denomination unless that mandate exists.

A more accessible register does not automatically require choosing a narrower interpretation. Supply context separately when an idiomatic expression cannot retain source ambiguity; a note cannot cure a source-defective main text.

## 4. Methodology as testable policy

Each methodology must explain what is expected, permitted, prohibited, and when to escalate. Avoid “always use word X” without qualified context. A policy has the identity, rationale, source evidence, authority grants, scope, relation, exceptions and reopening conditions required by RFD 0002. Separate the following:

- **Constraint:** e.g. no unsupported omission or implied assertion; a requirement that must be met.
- **Preference within admissible choices:** e.g. prefer natural target-language syntax where it preserves source force; document why it is preferred and when exceptions are permitted.
- **Documented convention:** e.g. how to mark supplied words or textual uncertainty; deterministic when feasible, never a substitute for the source review.
- **Required question:** e.g. where a meaningful source ambiguity cannot be represented in the desired register, obtain an authorized decision rather than letting a model choose silently.

Define actual priority and compatibility through adopted explicit decision relationships and applicable review, not these category names. Source admissibility, rights, independent approval requirements and non-exceptable governing constraints remain hard gates. No editorial convention can nullify them.

A methodology review packet should answer the practical questions: Which sense is intended in context? When can target-language idiom replace a literal construction? Which implied words may be made explicit and how? What if the English cannot preserve the source's ambiguity? How do literary patterns and repeated terms survive? Which notes are necessary? How do we handle quotations from differently transmitted sources? What source-supported alternatives exist and why is one selected?

### 4.1 Contextual lexical decisions

A glossary entry is a useful read projection, not the policy itself. A lexical policy includes source lemma or construction ID, contextual sense IDs/criteria, affected profile and source universe, frozen confirmed occurrence membership, permitted/preferred expressions, evidence, rationale, exceptions and actual decision revision. Contextual membership must be reviewed; even a precise morphology query can return different senses. Discovery through lexical and semantic retrieval proposes candidates, including negatives; make inclusion/exclusion and unresolved cases explicit.

For example, in the existing Revelation 1:3 / 22:7 challenge fixture the correspondence between hearing and keeping the prophecy requires review of the local construction and repetition. The policy may permit different English expressions for related senses rather than lock a Greek lemma across every context. An admissible alternative in a particular passage does not become a general rule. If a repeated expression carries deliberate literary force, record how consistency is warranted without requiring unsupported uniformity. Changing a confirmed sense can change applicability without changing a policy's bytes; RFD 0002 impact analysis must include it.

### 4.2 Uncertainty and expression

Distinguish attested textual alternatives, linguistic ambiguity, competing interpretive inferences and target-language expression difficulty. A profile may choose among independently admissible analyses according to adopted rules. If the interpretation is unresolved but a faithful ambiguous expression is available, retaining ambiguity with appropriate qualification can be a valid outcome. If the ambiguity changes a material source proposition and cannot be resolved or represented, defer or explicitly exclude affected scope; no fabricated certainty. Reader comprehension may include recognition of what the text does not settle.

Make separate decisions about the rendering and the note. Notes can explain textual alternatives or interpretive possibilities; notes and commentary have their own identity, evidence, approval and presentation. A proposition asserted only in an explanatory note is not silently part of Scripture.

## 5. Composition and deterministic resolution

An illustrative transport record (not adopted and not a complete production schema):

    profile_id: fixture.P
    revision: 1
    status: proposed
    steward_grant_ref: fixture.grant.P@1
    source_manifest_ref: fixture.sources@1
    canon_manifest_ref: fixture.canon@1
    dimensions:
      tradition: fixture.tradition@1
      methodology: fixture.method@1
      register: fixture.register.general@1
      presentation: fixture.notes@1
      qualification: fixture.gates@1
    adopted_component_bindings: []
    explicit_relation_refs: []
    audience_criteria_ref: fixture.audience@1
    rights_manifest_ref: fixture.rights@1

Every operational reference resolves immutable payload digests, scope and authority proof; empty fixture bindings cannot authorize release. The source and canon manifest are relevant dependencies, not arbitrary strings. Modules are reusable policy proposal sets with provenance—not globally effective templates. A receiving profile must explicitly adopt a pinned module and each relevant obligation under its own authority, with independently reviewed occurrence partitions and conflict disposition as appropriate. Unadopted upstream edits neither change receiving requirements nor silently suppress the import's history. Distinct profile IDs designate independent stewardship even if they share component bytes.

Proposed deterministic interfaces, extensions to—not replacements for—the RFD 0002 resolver:

| Operation | Returns or refuses |
| --- | --- |
| propose_profile(component_refs, source_manifest, declared_coverage, steward_scope) | Immutable proposed composition; unknown rights/scope visible |
| validate_composition(profile_revision, effective_governance, impact_index) | Per-dimension obligations, explicit conflict set, missing requirements and impact preview; no effective change |
| adopt_profile(profile_revision, exact_plan, qualified_confirmations, steward, expected_snapshot) | Authorized composition binding or fail without mutation |
| resolve_assignment(profile_binding, source_snapshot, occurrence_set, operation) | Exact context policy manifest, required questions, authorized applicable decisions, blockers and separate permitted operation proofs |
| assess_profile_change(old_binding, proposed_binding, dependency_index) | Exact changed dependencies, artifact IDs, exposure/coverage and minimum tiers; current binding unaffected until authorized adoption |

Collect applicable policies by scope, not by text similarity. Treat different rule keys as independently meaningful but check declared interactions and qualified findings of cross-key incompatibility. A policy can refine or except a broader policy only through an authorized revision-specific relation and within confirmed scope. Reject cycles, dangling/stale relation refs, unknown required membership, unauthorized applicability and unresolved material conflicts. Compatible constraints can coexist; no inferred priority from inclusion order, dimension name, specificity, popularity or model confidence. If evidence is insufficient for compatibility, raise a scoped question. Release and active blockers are still verified using RFD 0002.

Include source, analysis, effective policy/scope, actual text and pertinent profile constraints in each rendering binding. The full profile digest identifies the edition composition but the affected dependency digest determines re-review burden. A changed note layout need not invalidate unrelated source judgments; independently assess note/readability/presentation impact. A global profile head change does not justify blanket review or automatic carry-forward. A text reused across profiles must have its receiving governing requirements verified and eligible review binding; identical text bytes alone do not prove equivalence. Preserve historic manifests even if a steward or module is replaced.

## 6. Worked example: three registers, one provisional editorial contract

Use one selected source passage such as Genesis 1:1–5 or John 1:1–18. Assume qualified review has established a set of allowed analyses under a named source policy, and use hypothetical profile labels only. Do not assert a particular theological interpretation or require three divergent English texts. Generate candidates only within the existing pilot budget.

| Proposed register | Intended use | Methodological concern |
| --- | --- | --- |
| Analytical | Close study | Structural transparency and marked supplies; don't portray a wooden gloss as the only faithful expression |
| Literary | Sustained reading, including aloud | Preserve rhetorical/poetic form, cadence, idiom; no smoothing away source meaning |
| General-reading | Comprehension without expert background | Natural expression and clear referents; do not insert unsupported explanations or prejudge ambiguity |

Suppose all three share an adopted textual base, admissibility decision and particular scope-confirmed vocabulary obligation. An analytical mode may retain a construction with a marked supplied word, a literary mode might render it idiomatically, and a general-reading mode might use an admissible clearer phrase. If only one expression is warranted, all three may legitimately use it. Test only source-supported candidates; an apparently easier variant that changes the actor or resolves an unresolved textual issue fails source qualification. A note can be tested separately, never as a fix for an erroneous assertion.

In a synthetic lifecycle exercise, introduce a scope-confirmed vocabulary rule D1 and a register policy R1 in profile P, with Q governed separately. Adopt a compatible R2 in P after prospective impact. Assert that the source analysis remains intact, Q's selected artifacts stay eligible, and only P's actually affected rendering or note/reader evidence is marked stale at the warranted tier. Introduce a conflicting R3 requiring an unsupported simplification. The resolver or qualified blocker must prevent release; the register label cannot override D1 or source admissibility. Resolve by an admissible alternative or defer. Replay the original release unchanged.

This does not add a third Stage A profile. Exercise composition mechanically using synthetic fixtures or reuse the already budgeted isolated second-profile demonstration. Full multi-profile/registern comparison is Stage B or later.

## 7. Qualification and reader fit

Source review establishes admissibility; editorial review examines compliance with that profile; language editors assess expression and literary form; intended readers supply evidence of comprehension and difficulty. The steward can select only among eligible exact revisions, after the required review. RFD 0001 §§7.6 and 10.3.2 define the blinded reader protocol; RFD 0004 will specify finding and qualification records. Prefer profile-specific objectives over one numerical “readability” threshold across genres and languages. Readability formulas are diagnostic, not gates for source accuracy. Preserve deliberate difficulty, report gaps and measure false inferences separately from reader preference.

Record publication scope, intended reading use, qualifications and actual review/reader coverage in the manifest. A study edition is not by default qualified for worship or general reading. A reader's chosen explanatory profile or interface accessibility adjustment must not change released text. A new textual adaptation is a separately named and reviewed revision or edition, not a personalization.

## 8. Existing project onboarding

Start with a rights-cleared import of a project charter, glossary, editions and audit reports as attributed artifacts. Preserve publisher/version/source identity and their public statements as claims, not Freely endorsements. Map requirements to proposed profile dimensions, identify absent source identity or authority and ask maintainers to confirm scope. Missing rights or qualifications remain unresolved; compare only after the applicable source-first freeze and permission checks. Do not use an import as a target to paraphrase or imitate, or assume its declared license covers underlying components.

A participating project can adopt only the decision and verification tooling, keep its own naming and independently governed edition, export its records, and decline Freely's preferred methodology. The software should produce an explicit manifest of what was imported, recognized, not mapped, blocked or still unknown. Shared translation/evidence reuse requires exact scope and permissions; imported approvals must be independently validated for the required operation and receiving binding.

## 9. Implementation and acceptance targets

Implement a portable manifest/parser and deterministic validator over existing lifecycle fixtures before a profile management UI. A declared-but-unimplemented feature fails closed when required for an assignment/release; don't imply the current prototype implements composition.

| ID | Test | Expected observation |
| --- | --- | --- |
| P01 | Same modules in different order, same exact authorized relations | Equivalent resolved obligation set, deterministic canonical identity where semantics/ordering identical |
| P02 | Compatible source, register and tradition policies; add incompatible cross-key rule | Compatible set resolves; conflict blocks, no last-writer or dimension priority |
| P03 | Register improvement with lost negation or imposed interpretation | Source/qualified blocker persists despite positive reader preference |
| P04 | Lexical query returns same lemma in unrelated senses | Confirmed partition only governs; unknowns block required scope; out-of-scope remains unchanged |
| P05 | Imported module used in two profiles; upstream update | No automatic adoption or spillover; separate scoped proposal/impact |
| P06 | Same text bytes, different source/scope/authority | No shared approval assumption; receiving eligibility required |
| P07 | Change register, policy applicability, or presentation separately | Exact affected IDs and minimum tiers; unrelated valid approvals survive |
| P08 | Stale impact, changed component payload with same logical label, unauthorized exception | Refuse without mutation; verify transitive digests and effective authority |
| P09 | Required note missing or study profile represented as general-reading | Refuse that qualification/release claim, or explicitly restrict scope and label |
| P10 | Retain/reconsider/withdraw and reconstruct prior composite | No silent fallback, historic bytes reproducible under frozen manifest |

Reuse RFD 0002 T01–T31 and its scope oracle rather than creating a divergent lifecycle. Measure actual review burden and profile-conflict resolution on consented human packets. The first synthetic tests cannot establish real linguistic accuracy, reader benefit or institutional endorsement.

## 10. Decisions sought

Agree whether the dimensions and constraint contract are adequate, who can confirm compatibility and adoption, how profile/module identity and source coverage are represented, which audience goals are appropriate, and which subset belongs in the first deterministic implementation. Record any disagreement and never make a formal-literal, dynamic, or tradition-specific choice effective through adoption of this architectural RFD.

### Revision history

- **0.1 — December 29, 2026:** Initial edition profile and methodology contract; explicit dimension composition, scoped lexical policy, receiving-profile qualification, worked registers, import boundaries and synthetic acceptance targets.
