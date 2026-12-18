# Module Extraction Preparation — v1.3.0

## Scope of this document

This is a preparation plan only. The current UI/UX phase must not move business logic or change reconciliation behavior. Module extraction and production hardening are reserved for the next prompt/phase.

## Current baseline

- Entry point: `app.py` (Streamlit UI, orchestration, preview and download).
- Business logic: `src/` (readers, OCR, extraction, normalization, routing, matching, classification, reporting, runtime paths).
- Tests: `tests/` (141 tests at v1.2.0 baseline).
- Packaging: `packaging/windows/` and `.github/workflows/windows-release.yml`.
- User documentation and rules: `docs/`.

## Proposed target structure (proposal; do not implement in this phase)

```text
xlsx_pdf_reconciler/
├── app/                         # Streamlit presentation only
│   ├── pages/                   # Guided workflow screens
│   ├── components/              # Uploaders, status panels, previews
│   ├── state/                   # Session state and workflow state
│   └── styles/                  # Theme tokens and CSS
├── application/                 # Use cases / orchestration
│   ├── workflows/               # Reconciliation workflow
│   ├── services/                # Application-level coordination
│   └── dto/                     # Input/output contracts
├── domain/                      # Pure business rules
│   ├── entities/
│   ├── value_objects/
│   ├── policies/                # Routing and classification policies
│   └── ports/                   # Reader/OCR/repository interfaces
├── infrastructure/              # External implementations
│   ├── excel/
│   ├── pdf/
│   ├── ocr/
│   ├── geography/
│   ├── persistence/
│   └── reporting/
├── resources/                   # Bundled OCR models and reference data
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contract/
│   └── ui/
├── packaging/windows/
├── docs/
└── pyproject.toml
```

## Proposed module responsibilities

| Module | Responsibility | Must not do |
|---|---|---|
| `app` | Render screens, collect user choices, show progress/results | Implement matching or address rules |
| `application` | Coordinate import → route → read/OCR → match → export | Depend on Streamlit widgets |
| `domain` | Normalize values, resolve addresses, match records, classify results | Read files or call network/UI |
| `infrastructure` | Implement Excel/PDF/OCR/data/report adapters | Decide business outcomes |
| `resources` | Versioned static crosswalk/clue data and OCR assets | Store customer documents |
| `tests` | Verify domain rules, adapters, workflows and UI journeys | Depend on live customer files |

## Extraction order for next phase

1. Freeze current v1.3.0 behavior with golden fixtures and a test report.
2. Extract UI helper/style/onboarding components from `app.py` without touching domain logic.
3. Extract orchestration into `application/workflows/reconciliation.py` with explicit request/result DTOs.
4. Define ports for Excel reader, PDF reader, OCR engine, geography resolver and report writer.
5. Move pure normalization, address routing, matching and classification into `domain/`.
6. Move current implementations into `infrastructure/` behind the ports.
7. Keep compatibility import shims until all tests and packaging references are migrated.
8. Add integration/contract tests and compare output workbook against v1.3.0 golden fixtures.
9. Only then harden production packaging, logging, crash recovery, update strategy and signing.

## Required architecture decisions (next phase)

- Confirm whether Streamlit remains embedded in the Windows desktop shell or is replaced with a native/webview frontend.
- Decide whether job execution is synchronous, background-threaded or process-isolated; long OCR jobs should not freeze UI.
- Define cancellation, resumability and temporary-file cleanup behavior.
- Define versioned local data migrations and backup/restore behavior.
- Define update channel (stable/beta), release manifest, signature verification and rollback.
- Define structured privacy-safe diagnostics; never log raw customer names, addresses or document text.
- Define resource versioning for administrative crosswalk and industrial-zone clues.

## Acceptance criteria for module extraction

- All existing business-rule tests pass unchanged or are replaced by equivalent tests with documented reasons.
- Golden integration fixtures produce equivalent statuses and traceability fields.
- UI modules contain no address/matching/OCR decision rules.
- Domain modules import no Streamlit, pandas, PyMuPDF or Tesseract runtime directly.
- OCR and file adapters can be replaced through interfaces and tested with fakes.
- Windows packaging includes all new package paths and OCR resources.
- README, architecture, dependency map, data flow and release docs are updated.

## Non-goals of v1.3.0

- No business logic rewrite.
- No Decision 42 or internet enterprise lookup.
- No manual PDF mapping workflow.
- No change to MATCH/REVIEW/OCR_LOW_CONF classification policy.
- No production installer claim until Windows CI produces and verifies the installer artifact.
