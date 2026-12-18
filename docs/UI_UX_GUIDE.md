# UI/UX Refresh — v1.3.0

## Design direction

- Clean, quiet, professional interface; warm off-white canvas, dark ink, muted green accent.
- One primary action per stage; avoid presenting advanced OCR controls before users need them.
- Plain-language labels and concise helper text; explain why company name and address columns are required.
- Preserve the confirmed workflow: Excel → PDF files → automatic address routing → OCR/reconciliation → result workbook.
- Never introduce Decision 42 lookup, internet company lookup, JSON benchmark upload or manual PDF mapping.

## First-run onboarding

- Six-step guide: prepare files, confirm Excel, upload PDFs, understand automatic routing, run OCR/reconciliation, download results.
- First-run state stored locally under the application user-data directory (`onboarding_completed_v1`).
- User can navigate Back/Continue, complete the guide, or Skip.
- Completion/skip is persisted locally; the guide does not reappear on each launch.
- Guide text must state ambiguity policy and local processing/privacy behavior accurately.

## UX follow-ups (not implemented in this phase)

- Convert long page into a clear stepper with locked/unlocked stages.
- Add per-PDF processing progress and page-level OCR status.
- Provide a preflight checklist for missing PDFs, ambiguous routes and unavailable OCR engine.
- Move advanced OCR settings into an “Advanced” area with safe defaults.
- Add a concise result summary and filtered review table.
- Add accessible keyboard focus, contrast and screen-size checks.

## QA checklist

- First launch shows guide; Skip opens app; completed guide does not show again.
- User data folder is writable; marker failures do not prevent application startup.
- Existing Excel/PDF flow remains unchanged after guide dismissal.
- No uploaded customer data is written to onboarding marker or logs.
