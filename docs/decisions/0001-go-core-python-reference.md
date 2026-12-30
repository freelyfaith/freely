# Engineering decision 0001 — Go core, Python reference and research

- Status: accepted implementation direction by project owner, December 29, 2026.
- Scope: Freely engineering implementation; not an editorial or scholarly decision.
- Governing architecture: RFDs 0001–0005 (discussion proposals).
- Revisit if the typed core or conformance approach demonstrably fails to support
  required contracts, or actual implementation/review costs justify a change.

Use Go for the authoritative future native core and CLI, and Python for the
existing executable lifecycle reference, data analysis and research notebooks.
Do not delete or weaken the Python prototype. Compare observable semantics from
the Python reference using independent fixture observations and add independent
oracles. Exact content identity, scope and grant checks, stale and conflicting
authority, blocker persistence, tier preservation and independent replay remain
required. A partial Go port is not an authoritative production implementation.

Start with standard-library Go (module minimum 1.25.0, chosen for this initial
slice; CI reads the module). Keep storage portable; prefer SQLite or explicit local
relational records when the persistence requirement is qualified. No mandatory
vector/graph server or provider credentials to run engineering fixtures.
Keep derived artifacts interoperable between languages; don't specify the
production canonical JSON contract merely by the first serializer. The first
synthetic slice hashes the ASCII/integer JSON subset compatible with the Python
fixture; Unicode, numbers, ordered source spans, schema migrations and signed
attestations require an explicit cross-language contract before real corpus data.

First Go slice: read-only replay of current fixture assignment and one
prospective minimum-tier impact calculation. It consumes frozen synthetic
records from the reference and validates their content-addressed dependencies.
It never adopts, approves, mutates state, issues an adoption-ready plan or
releases Scripture. Source universe/profile mappings and synthetic effective
selection are supplied inputs, not authenticated actor or historical event proof.
Prior materiality history (including escalation), blocked previews and unsupported
relations fail closed; do not silently use a reduced preview as a complete
impact assessment. Different rule keys can be resolved in the simple fixture,
but cross-key/profile-composition compatibility is deferred, not assumed.

Alternatives considered: continuing all implementation in Python (fast
experimentation, less aligned with long-term typed CLI), or replacing Python
immediately (loses independently implemented behavioral reference). A parallel
successor retains the hard-won lifecycle tests without a big-bang rewrite.
