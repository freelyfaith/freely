# Open licensing — proposed policy

Status: **Discussion; not an operative license grant.** This policy operationalizes [RFD 0001 §9](rfd/0001-open-architecture-for-scripture-translation.md#9-open-licensing-and-stewardship). No source corpus, vectors or reviewed translations have been imported into this initial repository.

Freely intends to allow reading, quoting, printing, mirroring, adaptation, distribution and downstream software use without dependence on its service.

| Artifact | Intended treatment |
| --- | --- |
| Eligible first-party translation text | CC0 1.0 |
| Eligible first-party evidence, rationale and alignments | CC0 1.0 where rights allow |
| Project-owned code, schemas and tooling | MIT |
| Original public RFDs and documentation | CC0 or another agreed permissive documentation license |
| Third-party text, annotations, dictionaries and assets | Exact applicable terms, notices and attribution |
| Derived embeddings and graphs, model outputs and other datasets | Individually verified source, provider and downstream rights |

[CC0](https://creativecommons.org/publicdomain/zero/1.0/) does not extinguish other parties' rights. Preserve applicable attribution and share-alike conditions; do not describe a component or derivative as CC0 merely because some inputs are public domain. Noncommercial and no-derivatives terms are incompatible with the intended unrestricted translation output; find alternative sources or obtain additional permission where needed. Assess each actual derivation and component; do not assume all source terms automatically attach to every output or that none do.

## Source-first independence and originality

Freely proposes new translation from declared Hebrew, Aramaic and Greek source editions. Ancient works, modern critical editions, editorial apparatus, English translations and scholarly annotations are different rights objects. An available website, API, purchase or ordinary quotation allowance does not establish the right to transmit its content to a model, train on it, embed it, compare against it at scale or redistribute a derivative.

1. Select and pin original-language editions and other evidence with rights for the exact intended operation. Do not acquire, store or import protected English editions into the drafting pipeline, prompts, retrieval, reviewer packets, evaluation/benchmark corpora, fine-tuning, embeddings, fingerprints or logs unless applicable terms expressly permit that use. Never ask a model to emulate, reconstruct, modernize or paraphrase a proprietary translation as the basis of Freely's text.
2. Record initial candidates and independent source observations before exposing them to permitted English reference comparisons. Keep the underlying sources, candidate text, input digests, evidence pointers and actual exposure order inspectable. Rights-cleared English editions such as the [BSB](https://berean.bible/terms.htm) and [WEB](https://ebible.org/eng-web/copyright.htm) are candidates for comparative evidence, subject to verification of the exact edition and terms; not target wording.
3. Check for unexplained distinctive expression, extended matches and recurring phrasing across passages or books using only authorized comparison material. Ordinary conventional wording may follow from the shared source. Similarity is a signal for review, not proof of copying, and no word count, edit distance or similarity percentage is a safe harbor. Do not artificially rewrite common source-constrained phrases simply to increase distance.
4. Isolate affected artifacts if dependence, memorization or an incompatible right is suspected. Record the issue and obtain independent source-based review and qualified legal advice where warranted. Resolve the blocking issue before reuse or release; do not substitute synonyms or regenerate against a protected target. Retain only lawfully storable records. A pretrained model may have seen protected material: a source-first workflow is not a legal clean-room guarantee, and provider output rights do not establish originality.

## Rights ledger and operation gates

Maintain versioned rights records for each component and its specific permitted uses. An illustrative record shape, not a grant or adopted schema:

```yaml
artifact_id: example-source
edition: pending
source_digest: null
source_url: null
rights_holder: unknown
terms_snapshot_digest: null
licenses: []
use_dispositions:
  acquisition_storage: pending
  model_inference_and_provider_retention: pending
  comparison_and_evaluation: pending
  fine_tuning_and_training: pending
  embedding_and_graph_derivation: pending
  derived_artifact_distribution: pending
  source_redistribution: pending
  unrestricted_translation_release: pending
conditions: []
jurisdiction_and_territory: pending
required_notices: []
reviewed_by: null
reviewed_at: null
expires_or_reopen_on: []
```

Record the actual permission evidence, scoped actor, term/version, date, conditions, restrictions and downstream obligations for each applicable disposition. A pending, expired, ambiguous, conflicting or denied record cannot authorize that operation. Verify actual provider terms, configured handling, retention and training use before transfer. A license permitting storage does not necessarily permit sending a payload to a model provider; permission to compute embeddings does not necessarily authorize exporting them. Do not assume private research is exempt. Re-evaluate changed source editions, terms, provider configurations or intended uses and affected release dependencies, rather than treating the newest terms as retroactive to every record. Historical replay must respect the rights of its requested use as well.

Maintain separate internal and public provenance projections when permitted. Record omissions and the reason for restricted evidence; redaction is not a rights grant, and do not store restricted payloads simply to improve auditability. Require lawful, reproducible release inputs and a component inventory with operative notices. Contributors must disclose relevant prior materials and have agreed inbound rights for their exact contributions; a merge, scholarly approval or model assertion cannot grant rights. An unresolved scoped rights or originality blocker survives replanning until an authorized resolution.

## Qualification and release gates

- Before actual acquisition, model transfer, external comparison, indexing, training or evaluation: verify the exact artifact and operation in the rights ledger. Default to no use if not established.
- Before a translation corpus release: validate complete component provenance, authorized exact renderings, permission for the actual output and its dependencies, contributor grants, resolved originality findings, compatible downstream terms and attribution. Exclude or replace incompatible components. The translation compiler is intended to fail closed; this rights gate is a proposed implementation requirement, not a capability demonstrated by the synthetic decision-lifecycle prototype.
- Before any claimed unrestricted edition: obtain qualified legal review of source selection, relevant jurisdictions and related rights, source derivation, contributor terms, provider processing and output originality. Resolve uncertain reliance on exceptions or terms. Human expressive contribution and possible third-party infringement are separate questions.
- Before publishing the founding documentation/site: approve documentation and code licenses, contributor terms and notices for the actual materials being published, audit referenced rights claims, and meet [PUBLICATION.md](PUBLICATION.md). This is distinct from permission to ingest sources or release a translation; there is no corpus to audit at present.

Verify operation gates with invented or explicitly rights-cleared fixtures: missing/expired permissions, wrong edition, unapproved provider transfer, premature comparison exposure, incompatible redistribution, unresolved originality concerns, and a valid approved comparator. Record actual false blocks and clearances separately from translation fidelity. Do not build a proprietary comparison corpus for testing without rights.

## Reference points

- U.S. Copyright Office: [Derivative works](https://www.copyright.gov/circs/circ14.pdf), [fair use](https://www.copyright.gov/fair-use/more-info.html), [AI copyrightability report announcement](https://www.copyright.gov/newsnet/2025/1060.html). These provide U.S. background, not a legal determination for a particular edition or jurisdiction.
- Illustrative publisher permission policies: [Crossway](https://www.crossway.org/permissions/) and [Biblica](https://www.biblica.com/permissions/). Check exact current applicable terms, not general assumptions about Bible quotations; links do not authorize importing their texts.
- See [NOTICE.md](NOTICE.md) for the existing material inventory and RFD 0001 §5.1 for candidate source resources. Candidate listing does not approve acquisition or use.

Until appropriate terms are adopted, this file is a decision proposal, not an invitation to distribute repository content under CC0 or MIT or a warranty of copyright clearance.
