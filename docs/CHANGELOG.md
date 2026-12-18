# Changelog

## 0.2.0 — Closed Beta — 2026-12-18

### Changed
- Windows 10/11 x64 is now the single supported Closed Beta distribution target.
- Version, Inno Setup installer name, build script guards, GitHub Actions tags, artifact name and handoff documentation now target 0.2.0.
- GitHub Actions produces a SHA-256 sidecar for Setup.exe and uploads it beside the installer.
- Release acceptance now explicitly tests a 0.1.0 → 0.2.0 in-place upgrade and user-data retention.

### Preserved
- 0.1.0 modularization boundaries and the established Excel → routed PDF → Excel business workflow.
- Stable Inno Setup AppId and `%LOCALAPPDATA%\XLSX-PDF Reconciler` data location.
- Windows-only self-contained Setup strategy (Python runtime, application dependencies, OCR bundle and public reference crosswalk).

### Not completed in this session
- Actual Windows Setup.exe build: requires a real Windows x64 runner. This session is Linux and has no connected repository runner.
- Clean Windows install, OCR, upgrade and uninstall QA.
- Tesseract 5.5.3 → 5.5.5+ Windows binary qualification and OCR regression.

---

## 0.1.0 — Closed Beta — 2026-12-18

### Added
- First versioned Closed Beta release identity (`VERSION=0.1.0`, `RELEASE_CHANNEL=CLOSED_BETA`).
- Application request/response DTO and `ReconciliationService` use case.
- Domain ports for routed reconciliation and planned Excel/PDF/OCR/geography/report/user-data adapters.
- Infrastructure composition root and compatibility adapter around the established routed pipeline.
- Extracted presentation theme, first-run onboarding, Excel preview helpers and route summary panel.
- Windows x64 release workflow for a self-contained PyInstaller bundle and single Inno Setup installer.
- Closed Beta production-readiness checklist, module map, build guide and AI handoff document.

### Changed
- `app.py` no longer imports the routed pipeline directly; it calls the application use case through the infrastructure composition root.
- PyInstaller now collects all new package namespaces.
- Windows installer output and release tags are explicitly Closed Beta 0.1.0.

### Preserved
- Address-based PDF routing and old/new administrative-area inference.
- OCR orientation detection, flipping and table reconstruction.
- Exact company-name match, address validation, conservative statuses and Excel report format.
- Stable installer AppId and LocalAppData user-data location.

### Not included yet
- Actual Windows `.exe` build artifact (requires a Windows runner).
- Full migration of all legacy `src/` modules into domain/infrastructure packages.
- In-app updater, code signing, signed manifest, crash recovery/resume and Windows QA.
