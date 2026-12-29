# Founding publication gates

This repository begins private. The website build previews the proposal; building is not publication authorization.

- [ ] Founder reviews and approves public wording in README, RFD and Hugo site.
- [ ] Review RFD's external references, accessibility, dates and material claims; verify the exact source-rights claims or qualify them.
- [ ] Agree documentation and code licenses, contributor terms and required component notices for the actual founding documentation/site; confirm RFD 0001, RFD 0002 and the licensing policy distinguish proposed gates from implemented synthetic tests.
- [ ] Audit the proposed public tree, complete Git history, pull request diffs/comments and associated artifacts for private content, identifiers or credentials. Keep the internal working repository private; initialize a fresh, independent public repository from the audited tree (not a fork, old history, or a force-pushed branch). If the desired public repository name is occupied by the private working repository, rename the private repository first without changing its visibility; create a new repository at the intended public name and verify the site source links against it. An optional literal denylist kept outside the repository may be supplied to the build check; never commit private identifiers to the public scanner.
- [ ] Adopt a contribution and moderation path and a named editorial contact.
- [ ] Verify Hugo build, mobile/desktop presentation, rendered RFD and local links, including additional RFDs and preview/publication indexing behavior. Verify agent-readable discovery and Markdown/JSON representations, source checksums, canonical links, structured data, robots.txt and sitemap.
- [ ] Explicitly authorize changing repository visibility and publishing to freely.faith.
- [ ] Configure hosting and DNS separately, then set `params.preview = false` in the authorized publication revision (CI verifies the configured mode and tests both modes). Preview robots.txt and noindex are crawler directives, not access control; protect preview HTML, Markdown, JSON and text endpoints with host-level access controls.

The site must not imply that reviewed Bible translations exist at this stage. The first public act is an invitation to critique the RFD; translation generation remains a separate, rights- and reviewer-gated effort.

## Separate translation qualification and licensing gates

- [ ] Authorize exact source editions and intended operations, including actual provider processing/retention, before ingestion, model transfer, comparison or indexing.
- [ ] Rehearse the human decision workflow with qualified reviewers, confirm contributor terms and record exact rights and provenance manifests; use synthetic controls before real generation.
- [ ] Before any translation release, verify effective selections, exact scope, approvals, outstanding blockers, originality review, compatible component rights and notices; obtain qualified legal review before describing an edition as unrestricted.

These later gates do not require a source corpus or translation to publish the founding proposal. They do prohibit treating publication of the RFD, the site or the synthetic prototype as authorization to release a Bible.
