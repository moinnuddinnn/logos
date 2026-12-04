# Changelog

All notable changes to LOGOS will be documented in this file.

The project follows Semantic Versioning.

## [Unreleased]

## [0.3.1] - 2026-12-05

### Added

#### Mathematical research IDE

- Centralized mathematical project library.
- Graphical project import and export.
- Named mathematical document tabs.
- Opening saved mathematical snapshots in new documents.
- Unsaved mathematical problem indicators.
- Searchable mathematical command palette.
- Mode-aware mathematical symbol palette.
- Cursor-aware Monaco insertion and keyboard shortcuts.

#### System diagnostics

- LOGOS Doctor command-line utility.
- Independent mathematical kernel smoke tests.
- Temporary SQLite and Alembic diagnostics.
- External theorem prover diagnostics.
- Machine-readable diagnostic reports.
- Graphical environment diagnostics and report export.

#### Production deployment

- Loopback-only production Studio server.
- Installed logos-studio command.
- Bundled frontend in wheel and source distributions.
- Clean wheel installation verification.
- Production browser regression testing.
- SHA-256 distribution checksums.

### Improved

- Targeted Mathlib imports for selected elementary theorems.
- Proof subprocess output resource limits.
- HTTP request body resource limits.
- Worker failure recovery.
- Diagnostic and proof-job execution coordination.
- Repository installation documentation.
- Production distribution verification.

### Verification and limitations

- Independent mathematical verification remains authoritative.
- Imported historical proofs require independent reverification.
- Neural checkpoint presence does not establish model correctness.
- Runtime protections do not constitute operating-system sandboxing.
- Studio remains a local research application.



## [0.3.0] - 2026-11-30

### Added

#### Persistent mathematical workspace

- SQLAlchemy 2 database infrastructure.
- Alembic schema migrations.
- SQLite-backed mathematical research projects.
- Immutable mathematical problem snapshots.
- Persistent research notes.
- Mathematical snapshot search and restoration.
- Project isolation and transactional storage.

#### Mathematical proof history

- Persistent successful and unsuccessful proof attempts.
- Mathematical certificate archival.
- SHA-256 proof artifact fingerprints.
- Original proof-search configuration tracking.
- Monotonic execution duration measurements.
- Historical verification reports.
- Independent historical certificate reverification.
- Restoration of archived Fitch, Gentzen and graph proofs.

#### Database portability

- Optional PostgreSQL backend using Psycopg 3.
- Database-independent mathematical project archives.
- Transactional JSON project import and export.
- Untrusted imported proof quarantine.
- Independent verification of imported certificates.
- Consistent SQLite backups.
- Workspace administration command-line utility.
- Automated PostgreSQL integration testing.

#### Professional mathematical IDE

- Independent mathematical document tabs.
- Concurrent proof searches across documents.
- Independent theorem and proof state.
- Resizable explorer and inspector panels.
- Collapsible workspace panels.
- Persistent layout preferences.
- Keyboard-accessible panel resizing.
- Responsive multi-document interface.

### Improved

- Mathematical problem validation architecture.
- Proof provenance and historical reproducibility.
- Database and browser test isolation.
- Mathematical research organization.
- Continuous integration infrastructure.
- Storage and IDE documentation.
- Frontend regression coverage.

### Security and correctness

- Imported proof claims are never automatically trusted.
- Historical certificates require independent reverification.
- Proof attempts are matched to their exact mathematical snapshots.
- Imported Lean source is not automatically executed.
- Mathematical verification kernels remain authoritative.



## [0.2.1] - 2026-11-30

### Added

- Mode-aware mathematical autocomplete.
- Unicode mathematical symbol completion.
- Quantifier and arithmetic function snippets.
- Lexically scoped bound variable suggestions.
- Mathematical hover documentation.
- Automatic bracket completion.
- Fitch-style natural deduction visualization.
- Interactive assumption and subproof highlighting.
- Mathematical inference-rule explanations.
- Gentzen-style first-order and arithmetic inference trees.
- Quantifier and equality substitution metadata inspection.
- Interactive mathematical proof dependency graphs.
- React Flow integration with zoom, pan and minimap controls.
- Automatic topological graph layout.
- Transitive proof dependency highlighting.
- Fitch, proof-tree and graph exports.
- Thirty-one frontend mathematical unit tests.

### Improved

- Mathematical parser diagnostics.
- Unicode-aware diagnostic positioning.
- Targeted Mathlib theorem extraction.
- Browser integration testing.
- Continuous integration infrastructure.
- Mathematical visualization documentation.

### Fixed

- Excessive theorem extraction during Mathlib integration tests.
- Release version metadata consistency.



## [0.1.2] - 2026-11-29

### Added

- Grouped universal and existential quantifiers.
- Conventional mathematical input notation.
- Natural number literals.
- Precedence-aware infix addition and multiplication.
- Parenthesized arithmetic terms.
- AST-based Unicode and LaTeX rendering.
- Mathematical preview API.
- Formatted mathematical proof presentation.
- Arithmetic syntax highlighting.
- Expanded mathematical and browser regression tests.


### Added

- Apache License 2.0.
- Contributor Covenant Code of Conduct.
- Open-source contribution guidelines.
- Security and mathematical soundness reporting policy.
- Academic citation metadata.

## [0.1.1] - 2026-11-29

### Fixed

- Backend server startup conflicts.
- Dynamic Playwright port allocation.
- Frontend proxy configuration.
- API origin validation for dynamically allocated ports.
- Mathematical validation connectivity.
- Monaco accessibility locator ambiguity.
- Automated browser testing failures.

### Improved

- Studio startup reliability.
- Mathematical diagnostic presentation.
- Continuous integration stability.

## [0.1.0] - 2026-11-28

### Added

- Propositional logic parser and semantic evaluator.
- Natural deduction and independent proof verification.
- Automated symbolic theorem proving.
- Mathematical dataset generation.
- NumPy artificial neural networks.
- Neural inference-rule prediction.
- Neural-guided mathematical search.
- Monte Carlo tree search with UCT and PUCT.
- Actor-critic reinforcement learning.
- First-order predicate logic.
- Robinson unification and quantified inference.
- Peano arithmetic and mathematical induction.
- Alternative arithmetic theory profiles.
- Lean 4 proof certificate translation.
- Mathlib theorem retrieval and neural premise selection.
- Scientific benchmarking and inference caching.
- Interactive terminal theorem workspace.
- FastAPI backend.
- React and TypeScript graphical mathematical IDE.
- Monaco Editor and KaTeX integration.
- Automated API and browser regression testing.

[Unreleased]: https://github.com/moinnuddinnn/logos/compare/v0.3.1...main
[0.1.1]: https://github.com/moinnuddinnn/logos/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/moinnuddinnn/logos/releases/tag/v0.1.0

[0.1.2]: https://github.com/moinnuddinnn/logos/compare/v0.1.1...v0.1.2

[0.2.1]: https://github.com/moinnuddinnn/logos/compare/v0.2.0...v0.2.1

[0.3.0]: https://github.com/moinnuddinnn/logos/compare/v0.2.1...v0.3.0

[0.3.1]: https://github.com/moinnuddinnn/logos/compare/v0.3.0...v0.3.1
