# Freely

**Scripture, freely given.**

Freely proposes an open, verifiable foundation for the work of translating Scripture: a shared corpus of source evidence and accountable translation decisions, independently governed editions, and reusable artifacts.

Our goal is not simply to generate a new Bible. It is to make the work of translation inspectable, correctable and reusable, without asking readers or downstream developers to trust an opaque pipeline.

## Start here

- [RFD 0001 — An Open Architecture for Scripture Translation](rfd/0001-open-architecture-for-scripture-translation.md) (revision 0.5, Request for Discussion)
- [Contribution and review guidelines](CONTRIBUTING.md)
- [Proposed licensing and rights inventory](LICENSING.md)
- [Publication readiness checklist](PUBLICATION.md)

The founding proposal is open for substantive critique once the repository is published. No translation has been qualified, no edition is available, and no scholarly or denominational endorsement is claimed. Initial qualification will examine Genesis 1:2, John 1:1 and Isaiah 53:11 with their surrounding passages and declared source evidence.

## Local site

The site at `./site` is a minimal [Hugo](https://gohugo.io/) project. The RFD in `./rfd` is its single source of truth, mounted as Hugo content. No theme, JavaScript dependencies, accounts or backend are required.

Use Hugo **0.173.2** (the version pinned for CI):

```sh
hugo server --source site
hugo --source site --gc --minify
```

Build output is in `site/public/`. Run `python3 site/scripts/check_build.py` after building, and `python3 site/scripts/check_modes.py` to exercise both indexing modes and additional RFD content. CI builds and checks the site; it does not deploy. The three architecture views use Mermaid source files (`.mmd`) in `rfd/diagrams/` with committed SVG exports (no browser JavaScript required). The RFD also enumerates the review branches and feedback paths that are not drawn in the forward-flow diagrams. When a diagram or its configuration changes, run `bash site/scripts/render_diagrams.sh` with Node.js/npm and a compatible browser available, then commit the source and updated SVG together. The script pins Mermaid CLI and records the source/configuration digest in each export. Run `python3 site/scripts/check_render_script.py` to test the authoring flow without Node.js or a browser (set `FREELY_BASH=/bin/bash` to test macOS system Bash). Normal Hugo builds require neither Node.js nor Mermaid. The planned public home is [freely.faith](https://freely.faith/). The preview is marked noindex until publication is approved.

## Licensing status

Freely seeks CC0 for eligible original translation and evidence artifacts and MIT for code. [The proposed licensing scheme](LICENSING.md) is not yet a grant of any rights. Source, contributor and component rights must be established before publication; do not assume any imported resource or draft is freely redistributable.

No internal charter, third-party source corpus or private research artifacts are included in this repository.
