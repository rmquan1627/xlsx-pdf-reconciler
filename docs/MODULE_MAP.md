# Module Map — Closed Beta 0.1.0

## Implemented in this phase

```text
app.py
  ├─ presentation.theme
  ├─ presentation.onboarding
  ├─ presentation.excel_helpers
  ├─ presentation.routing_panel
  ├─ application.dto.ReconciliationRequest
  └─ infrastructure.container.build_reconciliation_service
         └─ application.workflows.ReconciliationService
                └─ domain.ports.RoutedReconciliationPort
                       └─ infrastructure.reconciliation.LegacyRoutedReconciliationAdapter
                              └─ src.routed_pipeline.run_routed_reconciliation
```

### Current responsibilities

| Package/file | Responsibility | State |
|---|---|---|
| `app.py` | Streamlit composition/presentation entrypoint and session flow | Slimmed; still contains main page orchestration |
| `presentation/theme.py` | Visual tokens and clean theme CSS | Extracted |
| `presentation/onboarding.py` | First-run guide, skip/completion persistence | Extracted |
| `presentation/excel_helpers.py` | Column suggestion, result preview and output filename helpers | Extracted |
| `presentation/routing_panel.py` | Render route summary and route metrics | Extracted |
| `application/dto/reconciliation.py` | Validated request and response contracts | Extracted |
| `application/workflows/reconciliation.py` | Application use case and request validation | Extracted and wired |
| `domain/ports/reconciliation.py` | Port for the routed reconciliation engine | Wired |
| `domain/ports/adapters.py` | Contracts for Excel/PDF/OCR/address/report/user-data adapters | Defined; adapters not yet migrated |
| `infrastructure/container.py` | Composition root/factory | Extracted and wired |
| `infrastructure/reconciliation/legacy_pipeline_adapter.py` | Adapter around tested v1.3 pipeline | Extracted and wired |
| `src/` | Proven v1.3 domain and infrastructure implementation | Retained as compatibility core for this beta |

## Target structure after the next extraction increments

```text
xlsx_pdf_reconciler/
├── presentation/
│   ├── pages/
│   ├── components/
│   ├── onboarding.py
│   ├── theme.py
│   └── view_models.py
├── application/
│   ├── dto/
│   ├── workflows/
│   ├── services/
│   └── ports/                 # orchestration-facing ports if needed
├── domain/
│   ├── entities/
│   ├── value_objects/
│   ├── policies/
│   └── ports/
├── infrastructure/
│   ├── excel/
│   ├── pdf/
│   ├── ocr/
│   ├── geography/
│   ├── reporting/
│   ├── persistence/
│   └── composition.py
├── resources/
│   ├── geography/
│   └── ocr/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contract/
│   └── packaging/
├── packaging/windows/
└── docs/
```

## Dependency rules

1. `presentation` may call `application`; it must not call `src.routed_pipeline` or decide matching outcomes.
2. `application` may depend on domain ports and DTOs; it must not import Streamlit, pandas, PyMuPDF, Tesseract or openpyxl.
3. `domain` must remain pure Python; no filesystem, UI, network or third-party document-library imports.
4. `infrastructure` implements ports and owns external libraries/filesystem/runtime details.
5. `src/` is a compatibility core during Closed Beta 0.1.0. Do not delete or move it until equivalent adapter contract tests and golden-output comparisons exist.
6. `packaging/windows/XLSXPDFReconciler.spec` must collect all new packages and bundled resources.

## Migration order

1. Freeze Closed Beta 0.1.0 with regression report and representative XLSX/PDF fixtures.
2. Move shared data contracts from `src/models.py` into `domain/entities/`; keep `src.models` re-export shim.
3. Move pure text/address normalization and status policies to `domain/`; add parity tests before switching imports.
4. Move Excel/PDF/OCR/report readers and writers behind infrastructure adapters.
5. Split `src/routed_pipeline.py` into application orchestration calling domain ports.
6. Split `app.py` into presentation pages/components and session state.
7. Run golden workbook comparison, OCR smoke tests, Windows package build, install/upgrade/uninstall tests.

Each move is a separate small PR/commit. Never combine moving files with changing business rules.
