# Freely

**Scripture, freely given.**

Freely proposes an open, verifiable foundation for the work of translating Scripture: a shared corpus of source evidence and accountable translation decisions, independently governed editions, and reusable artifacts.

Freely proposes three complementary outputs: qualified open Scripture, reusable Scripture knowledge, and open translation infrastructure that other projects can adopt under their own governance.

Our goal is not simply to generate a new Bible. It is to make the work of translation inspectable, correctable and reusable, without asking readers or downstream developers to trust an opaque pipeline.

## Start here

- [Founding brief (two-page introduction)](site/content/brief.md)
- [RFD 0001 — An Open Architecture for Scripture Translation](rfd/0001-open-architecture-for-scripture-translation.md) (revision 0.10, Request for Discussion)
- [RFD 0002 — Translation Decisions, Authority, and Lifecycle](rfd/0002-translation-decisions-authority-and-lifecycle.md) (revision 0.3, Request for Discussion)
- [RFD 0003 — Edition Profiles and Translation Methodology](rfd/0003-edition-profiles-and-translation-methodology.md) (revision 0.1, Request for Discussion)
- [RFD 0004 — Translation Verification and Qualification](rfd/0004-translation-verification-and-qualification.md) (revision 0.1, Request for Discussion)
- [RFD 0005 — Scripture Knowledge Model and Interoperability](rfd/0005-scripture-knowledge-model-and-interoperability.md) (revision 0.1, Request for Discussion)
- [Go v2 implementation handoff](docs/implementation-v2.md) — synthetic lifecycle, release and replay conformance; no Scripture generation
- [Engineering decision: Go core, Python reference](docs/decisions/0001-go-core-python-reference.md)
- [Synthetic decision-lifecycle rehearsal](prototype/README.md) — engineering fixtures only; not a translation
- [Contribution and review guidelines](CONTRIBUTING.md)
- [Proposed licensing and rights inventory](LICENSING.md)
- [Publication readiness checklist](PUBLICATION.md)

The founding proposal is open for substantive critique once the repository is published. No translation has been qualified, no edition is available, and no scholarly or denominational endorsement is claimed. Initial qualification will examine Genesis 1:2, John 1:1 and Isaiah 53:11 with their surrounding passages and declared source evidence.

## Local site

The site at `./site` is a minimal [Hugo](https://gohugo.io/) project. The RFDs in `./rfd` are the proposal source of truth, mounted as Hugo content. The short founding brief lives in `site/content/brief.md` and is print-styled for a two-page introduction. No theme, JavaScript dependencies, accounts or backend are required.

Use Hugo **0.173.2** (the version pinned for CI):

```sh
hugo server --source site
hugo --source site --gc --minify
```

Build output is in `site/public/`. Run `python3 site/scripts/check_build.py` after building, and `python3 site/scripts/check_modes.py` to exercise both indexing modes with an additional temporary RFD and an ordinary page. CI builds and checks the site; it does not deploy. The three architecture views use Mermaid source files (`.mmd`) in `rfd/diagrams/` with committed SVG exports (no browser JavaScript required). The RFD also enumerates the review branches and feedback paths that are not drawn in the forward-flow diagrams. When a diagram or its configuration changes, run `bash site/scripts/render_diagrams.sh` with Node.js/npm and a compatible browser available, then commit the source and updated SVG together. The script pins Mermaid CLI and records the source/configuration digest in each export. Run `python3 site/scripts/check_render_script.py` to test the authoring flow without Node.js or a browser (set `FREELY_BASH=/bin/bash` to test macOS system Bash). Normal Hugo builds require neither Node.js nor Mermaid. The planned public home is [freely.faith](https://freely.faith/). The preview is marked noindex until publication is approved.

## Agent-readable representations

The site generates `/llms.txt` as a concise Markdown discovery index, `/llms-full.txt` as the combined proposal text, and `/index.json` as a versioned proposal catalog. Each RFD has a canonical HTML page plus `index.md` and `index.json` representations, including proposal status, revision, source URL and a SHA-256 digest of the generated Markdown. These are generated from the same mounted RFD Markdown; no second corpus is maintained. Ordinary pages also receive Markdown and JSON representations, classified as pages without RFD-specific status or revision fields; only RFDs populate the proposal catalog and proposal context exports. HTML advertises the alternate formats. Published pages also emit canonical links and non-executable Schema.org JSON-LD.

The preview build generates these representations for local review, but identifies itself as a preview, retains HTML noindex/nofollow and blocks crawling in robots.txt; its sitemap has no URLs. The public build permits crawling and advertises an HTML sitemap. Neither the discovery files nor robots.txt grant content rights, constitute approval of a translation, or provide an API. Host previews behind access control; crawler directives are not security.

## Licensing status

Freely seeks CC0 for eligible original translation and evidence artifacts and MIT for code. [The proposed licensing scheme](LICENSING.md) is not yet a grant of any rights. The source-first protocol requires operation-specific source and provider rights before use, documented comparison exposure and originality review; contributor and compatible component rights must be established before release. Synthetic lifecycle tests do not implement or prove rights clearance. Do not assume any imported resource or model draft is freely redistributable.

No internal charter, third-party source corpus or private research artifacts are included in this repository.
