# Project Progress — 2026-12-17

## Business scope confirmed

The user explicitly confirmed Option A and then requested automatic old/new administrative-address resolution:

**Excel workbook → confirm Sheet/name/address columns → automatically normalize old/new addresses → automatically route each row to the correct local PDF → read native text/OCR → search company name only in the routed PDF(s) → compare PDF address → export a new Excel workbook.**

No Decision 42 lookup, no online enterprise-list lookup, no JSON upload, no Human Review screen in the operator flow, and no manual PDF mapping entry. User XLSX/PDF bytes stay local.

## Implemented in this phase — automatic old/new address normalization

- [x] Added `src/admin_address.py` with static mapping from 63 former province/city units to 34 current province/city units.
- [x] Updated current unit labels to Thành phố Quảng Ninh (effective 01/09/2026), Thành phố Đồng Nai (effective 30/04/2026), and Thành phố Bắc Ninh (effective 20/09/2026), matching current NSO list and 2026 resolutions.
- [x] Added downloader/cache for public commune/ward old → new crosswalk; first successful run downloads once to `data/admin_crosswalk/xa-cu-moi.csv`, then subsequent runs use local cache.
- [x] The crosswalk loader validates expected headers, minimum row count, maximum size, and writes cache atomically.
- [x] User XLSX/PDF files are never passed to the crosswalk source. The only network operation is download of the public reference CSV.
- [x] Added accent/punctuation/spacing normalization and support for compact forms such as `BinhDuong`.
- [x] Added old commune → current commune conversion only when there is one destination and `pham_vi` explicitly says `toàn bộ`, within province/district context. Partial/remainder rows are kept for review even when only one destination row is present.
- [x] Added matching for `ten_danh_muc_cu`, an alternate old-catalogue name field in the public CSV.
- [x] Split old communes that map to multiple new units remain ambiguous; resolver does not guess.
- [x] Address comparison now refuses to confirm a province-only address as the same establishment; a unique street/house-level address or unique commune mapping is required.
- [x] Different street-level addresses in the same province can be classified as mismatch; differences in unresolved ward/district names remain review.
- [x] PDF filename recognition maps both old and new province names to the same current region.
- [x] For an address that explicitly names an old province, a PDF named with that old province is preferred; if absent, the consolidated current-region PDF is used.
- [x] Rows with the same current region but different selected PDF sets are placed in different route groups. This prevents an old-province row from being searched in a current-province PDF just because another row in the same merged region routes there.
- [x] Updated Matcher duplicate-name disambiguation to use `compare_addresses()`; only an address comparison returning `True` can select a unique duplicate candidate.
- [x] Updated app build marker, UI text, launcher and start instructions. Operator entry point remains `app.py` / `RUN_APP.bat`; no Human Review screen in release package.
- [x] Updated README, route rules, architecture, admin data attribution and this progress report.


## Latest administrative update checked on 2026-12-17

- Quảng Ninh is represented as **Thành phố Quảng Ninh** from 01/09/2026 (Resolution 36/2026/QH16).
- Đồng Nai is represented as **Thành phố Đồng Nai** from 30/04/2026 (Resolution 30/2026/QH16).
- Bắc Ninh is represented as **Thành phố Bắc Ninh** from 20/09/2026 (Resolution 39/2026/QH16).
- Legacy province names remain aliases to the current city labels, so addresses/PDFs named `Tỉnh Quảng Ninh`, `Tỉnh Đồng Nai`, `Tỉnh Bắc Ninh`, etc. continue to route.
- The official NSO directory currently lists these three as cities; the public crosswalk dataset documents the same 2026 changes and is dated 20/09/2026.

## Current test results

- Pytest: **141 passed**.
- `python -m compileall -q app.py src tests`: PASS (must rerun after final packaging).
- Test coverage includes the 34-region catalogue, 2026 city status changes, legacy province aliases, old commune one-to-one normalization with full-scope guard, alternate old-catalogue spelling, ambiguous split commune, province-only non-confirmation, address mismatch, old-PDF preference, fallback to current PDF, route-group isolation, routed pipeline and XLSX output.

## Data source and limitations

- Static province crosswalk is in `src/admin_address.py`.
- Commune/ward crosswalk URL:
  `https://raw.githubusercontent.com/HuyChuong/vietnam-administrative-units/main/data/xa-cu-moi.csv`
- Repository describes 10,618 crosswalk rows and CC BY 4.0; its data build is dated 02/11/2026 and incorporates source/legal documents through 20/09/2026. Official NSO administrative directory / new-old compare page remains the authoritative reference if discrepancies are found.
- First-run download was **not verified in this sandbox**: outbound DNS is unavailable here (`Temporary failure in name resolution`). The caching/validation logic is covered by unit tests with a generated CSV fixture. The target Windows computer needs Internet access once to fetch the public CSV; after cache creation it can run offline for address normalization.
- If the crosswalk cannot be downloaded, the app uses the static 34-province map and shows a warning. Commune-level old/new conversion may then be incomplete.
- A former commune may map to multiple new communes (one part / remainder). Without enough address detail to select one destination, the result remains REVIEW; it is not safe to invent a new ward.
- Auto routing depends on address locality plus PDF filename locality. PDFs named generically (e.g. `scan001.pdf`) are not auto-identifiable by name; PDF title/content recognition is a later enhancement.
- The user documents are local only; only the public crosswalk CSV is downloaded.

## Existing OCR / PDF integration state

- PDF text is read directly first; scan pages use OCR with per-page OSD, bounded rotation fallback and optional flip.
- Tesseract on the target Windows machine must be installed and configured with `vie`, `eng`, `osd`; this is separate from the administrative crosswalk.
- OCR table extraction, especially scan layouts, remains heuristic; high confidence is not a guarantee that company names are correct.
- Native extraction smoke tests were previously run for selected real PDFs; this phase did not rerun all 9 PDFs end-to-end.
- Streamlit has not been launched interactively on the target Windows PC in this sandbox.
- PaddleOCR install/inference remains unverified.

## Next steps

1. Run the packaged v5 build on the target Windows PC and verify that the public crosswalk downloads once and reports approximately 10,618 rows.
2. Validate representative old/current address pairs from the actual customer workbook, including old province names such as Bình Dương/Long An/Bình Định and current names such as TP.HCM/Tây Ninh/Gia Lai.
3. Run routed OCR in batches for all uploaded PDFs and inspect rows that are REVIEW/NO_PDF_ROUTE/OCR_LOW_CONF.
4. Build a small manually confirmed address test set for ambiguous old communes that were split into multiple current units; do not relax the REVIEW guard without this set.
5. Verify the final Streamlit flow on Windows and collect any concrete runtime errors.

## Release checklist

- [x] Only `app.py` / `RUN_APP.bat` is the operator application.
- [x] No JSON benchmark upload or manual route mapping is required.
- [x] Old/new province aliases and crosswalk-based commune conversion are automatic when public reference cache is available.
- [x] Per-row PDF selection prevents cross-routing between old/current PDF variants.
- [x] Input workbook and PDF files are read-only.
- [x] Tests: **141 passed**.
- [ ] First-run public crosswalk download verified on target Windows.
- [ ] Full 9-PDF user set run in batches after the crosswalk cache is available.
- [ ] Streamlit interaction verified on target Windows.


## Performance hotfix v6 — 2026-12-17

- [x] Reproduced the apparent freeze shown by the user: after the crosswalk success banner, `build_address_route_groups()` called `resolve_address()` for every Excel row. The old `_find_commune_candidates()` and `_find_current_communes()` linearly scanned all 10,586 old/new commune aliases on every call. A synthetic 10,586-row crosswalk + real 212-row workbook exceeded 120 seconds before optimization.
- [x] Added precomputed compact-name indexes for old/current commune aliases and address n-gram matching. Resolution rules (province, district context, one-to-one/full-scope guard, ambiguity) remain unchanged.
- [x] Added a routing spinner so the user sees progress rather than a blank page after crosswalk loading.
- [x] Added missing `Counter` import in `app.py`, required when rendering results after reconciliation.
- [x] Updated build marker to `2026.12.17-FAST-ADDRESS-ROUTING-v6` and synchronized `RUN_APP.bat` / `START_HERE.txt`.
- [x] Added regression test with a 10,001-row crosswalk to ensure indexed commune resolution remains correct.
- [x] Synthetic performance check with the provided 212-row workbook and 10,586 crosswalk rows: index build 0.456s, route grouping 0.559s (Linux development environment; Windows performance may differ).
- [ ] Re-run the same test on the user's Windows machine and confirm the routing table appears after upload.

## Windows installer packaging phase — 2026-12-18

- [x] Re-read current operator README and original 444-line specification before packaging work.
- [x] Verified the v6 source snapshot baseline: **123 tests passed**; Python compile passed.
- [x] Added `src/runtime_paths.py` for frozen bundle paths and writable per-user data under LocalAppData.
- [x] Moved the administrative crosswalk cache away from the install/source directory so Program Files permissions and upgrades do not break it.
- [x] Added a frozen-runtime Tesseract resolver that discovers the bundled `tesseract/tesseract.exe`.
- [x] Added `runtime_launcher.py` for a single-instance, hidden-console local Streamlit startup on localhost.
- [x] Added PyInstaller one-folder spec, Windows build PowerShell script, Inno Setup script, end-user setup instructions, version file, and GitHub Actions release workflow.
- [x] Defined stable Inno Setup AppId and per-user install path; new Setup releases upgrade the existing installation while retaining LocalAppData.
- [x] Tesseract is prepared from the upstream Windows release with SHA-256 verification; `vie`, `eng`, `osd` traineddata are bundled in the installer build.
- [ ] Actual Windows `.exe` installer is **not built in this Linux environment** (PyInstaller is not a cross-compiler). Run `.github/workflows/windows-release.yml` on a Windows GitHub runner (or `packaging/windows/build_windows.ps1` on a Windows release machine) to create the end-user Setup.exe.
- [ ] Installer signing certificate/reputation is not configured; unsigned Setup may trigger Windows SmartScreen warning.
- [ ] No public update repository/manifest has been configured. Current supported update flow is download and run the new Setup file; in-app auto-update is future work.
- [ ] Windows GUI, antivirus/SmartScreen, Tesseract bundled inference and upgrade-preserve-data smoke tests remain to be run on Windows.

### End-user distribution contract

The final user-facing release artifact is a single `XLSX-PDF-Reconciler-Setup-<version>.exe`, not this source ZIP. The Setup contains the Python runtime, app packages, Tesseract executable and language packs. End users do not install Python or pip. `AppId` must remain unchanged across normal updates. User data resides under `%LOCALAPPDATA%\\XLSX-PDF Reconciler` and is not removed by app upgrades.

## Windows installer packaging phase — 2026-12-18

- [x] Re-read operator README and original specification before packaging work.
- [x] Verified v6 baseline before changes: **123 tests passed**; compile passed.
- [x] Added `src/runtime_paths.py` for frozen bundle paths and writable per-user data under LocalAppData.
- [x] Moved administrative crosswalk cache away from the install directory; the current bundled crosswalk is synchronized into user data and refreshed when a new installer ships a changed copy.
- [x] Added frozen-runtime Tesseract resolver for bundled `tesseract/tesseract.exe`.
- [x] Added `runtime_launcher.py` for single-instance, hidden-console Streamlit startup bound to localhost.
- [x] Added PyInstaller one-folder spec and Inno Setup single-file installer definition.
- [x] Added Windows PowerShell build script: verifies the Tesseract installer SHA-256, adds `vie`/`eng`/`osd` model files, downloads and validates the administrative crosswalk, builds the frozen app, and compiles Setup.exe.
- [x] Added GitHub Actions workflow to build on `windows-latest`, upload the installer artifact, and attach it to tagged releases.
- [x] Added stable Inno Setup AppId and user-level install path; a new Setup upgrades the old program in place and retains LocalAppData.
- [x] Added end-user install/update instructions and third-party notices.
- [x] Added runtime path/cache tests; current tests: **132 passed**.
- [ ] Actual Windows `.exe` installer is **not built in this Linux environment** (PyInstaller is not a cross-compiler). Run `.github/workflows/windows-release.yml` on a Windows GitHub runner (or `packaging/windows/build_windows.ps1` on a Windows release machine) to create the end-user Setup.exe.
- [ ] Installer signing certificate/reputation is not configured; unsigned Setup may trigger Windows SmartScreen warning.
- [ ] No public repository/release URL is configured. Current update model is: download the new Setup version and run it; in-app auto-update is not enabled.
- [ ] Windows GUI, AV/SmartScreen, bundled Tesseract inference and upgrade-preserves-data smoke tests remain to be executed on Windows.

### Packaging artifacts

- `runtime_launcher.py` — frozen application startup (no Python console required).
- `src/runtime_paths.py` — bundle path and LocalAppData handling, including crosswalk synchronization.
- `packaging/windows/XLSXPDFReconciler.spec` — PyInstaller one-folder bundle.
- `packaging/windows/build_windows.ps1` — Windows release build and native dependency preparation.
- `packaging/windows/installer.iss` — single Setup.exe with stable AppId.
- `.github/workflows/windows-release.yml` — Windows runner build and release workflow.
- `packaging/windows/END_USER_INSTALL.txt` — instructions for non-technical users.

### End-user distribution contract

The final user-facing artifact is one `XLSX-PDF-Reconciler-Setup-<version>.exe`, not the source ZIP. The Setup contains Python runtime, Streamlit and other Python dependencies, Tesseract OCR with `vie`/`eng`/`osd`, and the administrative crosswalk snapshot. End users do not install Python or pip. The Inno Setup AppId must remain unchanged across ordinary updates. User data remains under `%LOCALAPPDATA%\\XLSX-PDF Reconciler` and is not removed during normal app upgrades.


## Address inference fallback v1.1.0 — 2026-12-18

- [x] Added `src/location_clues.py` with a conservative, offline alias list for distinctive industrial parks/economic zones and known facility locations.
- [x] Fallback is invoked only when the address does not contain a province/city token recognized by the resolver. An explicit province/city always wins and cannot be overwritten by a facility clue.
- [x] Added legacy-district inference using the old district/region context in the administrative crosswalk; exact district aliases and versions without `Huyện/Quận/Thị xã` prefixes are indexed for fast lookup. If the district name appears in more than one province, it remains ambiguous.
- [x] Added industrial-area clues for Bàu Bàng, Sóng Thần 3, Protrade, Thới Hòa, Nam Tân Uyên, Phú Mỹ II mở rộng, Đông Xuyên, Mỹ Xuân B1-Tiến Hùng, Phú Mỹ 3, Bàu Xéo, Sông Mây, Long Thành, Trà Nóc I/II, Dung Quất, Tam Hiệp, Tân Đức, Hải Sơn, Hòa Bình (with context), Hiệp Phước (with context), Đông Nam (with context), Hội An and Chu Lai.
- [x] For clues that point to an old province, the inferred old-province alias is retained so a legacy-named PDF (e.g. `BinhDuong.pdf`) can be preferred over another PDF in the same consolidated current region.
- [x] Recomputed commune matching after a district/facility clue establishes the region, so same-named communes from unrelated provinces do not leak into the selected region.
- [x] Conflicting facility clues, ambiguous generic industrial-zone names, and district aliases shared across multiple provinces remain unresolved; no company-name-based region guess is performed.
- [x] Tested on the actual 212-row customer workbook without loading the commune crosswalk: **23 rows with missing province/city suffix were resolved** by the curated facility/location clues. This is routing coverage only, not proof of company matching or address verification.
- [x] Added `docs/ADDRESS_INFERENCE_FALLBACK.md` with rule precedence, examples, provenance links and limits.
- [x] Updated README, architecture, routing rules, version marker and Windows release docs to v1.1.0.
- [x] Pytest: **141 passed**; `compileall`: PASS.

### Known limitation

The industrial-area alias list is a maintained seed set grounded in the supplied workbook and public location references, not a complete national registry of every factory or industrial park. If a new/unknown site has no matching commune/district clue or curated facility alias, the row remains `CHƯA XÁC ĐỊNH PDF`; do not use the company name or fuzzy guesses to force a route. The Windows installer must be rebuilt on a Windows runner to distribute v1.1.0.

## Address inference fallback v1.2.0 — 2026-12-18

- [x] Confirmed business rule: the normal resolver must use province/city already present in the address; facility/location inference is invoked only when no province/city token is recognized in that address.
- [x] Added fallback inference from district-level aliases and curated industrial/economic-zone names in `src/location_clues.py`.
- [x] Facility clues can infer current province/city and retain the former province alias so routing can prefer a legacy-named PDF when both legacy and consolidated PDFs are uploaded.
- [x] Generic/ambiguous industrial-area names require context; contradictory clues remain `AMBIGUOUS_REGION`; company name is never used to infer location.
- [x] Tested on the actual 212-row customer workbook: 23 addresses missing a province/city suffix were inferred by the offline facility/district fallback with commune crosswalk disabled. This is route inference only, not company match/address validation.
- [x] Tested route grouping with the 9 supplied PDF filenames: 212 source rows, 116 rows grouped to a supplied PDF, and 96 rows remain unresolved or have no corresponding PDF among the uploaded files. Da Nang has no corresponding Da Nang/Quang Nam PDF in the supplied set, so inferred Da Nang rows cannot be matched until such a PDF is provided.
- [x] Added regression tests for explicit suffix priority, district inference, park aliases, context-required aliases, conflicting clues, old-PDF preference and current-PDF fallback.
- [x] Updated README, routing/architecture docs, Windows packaging version and release instructions to **1.2.0**.
- [x] Pytest: **141 passed**; `compileall`: PASS.

### Limits and handoff

- `src/location_clues.py` is a curated offline seed list, not a national registry of every factory/industrial park. Add a clue only after verifying its location from a reliable source and adding tests for both valid context and namesake/ambiguous context.
- The 23 inferred rows are based on the supplied XLSX and clues in their address text; verify the mapped PDF exists before concluding a route is executable.
- No company-name or fuzzy-name logic is used to infer a province. Fuzzy company matching remains a review-only suggestion after routing.
- The Windows installer `XLSX-PDF-Reconciler-Setup-1.2.0.exe` must be built on a Windows runner; this Linux environment only produces the release-source ZIP.


## UI/UX phase — 2026-12-18 (v1.3.0)

- [x] Inspected README, full specification, architecture, progress notes, source tree and test suite before editing.
- [x] Baseline test run from v1.2.0: `python -m pytest -q` → 141 passed.
- [x] Added clean neutral/green visual theme and improved typography, spacing, uploaders, tables, metrics and buttons.
- [x] Added six-step first-run guide with Back, Continue, Skip and completion action.
- [x] Guide completion/skip is persisted locally under the app user-data directory; no customer document content is stored in the marker.
- [x] Added UI/UX QA guide, module extraction preparation plan and blank folder structure template.
- [x] Bumped source version to 1.3.0.
- [ ] Interactive Windows visual QA and actual packaged installer test remain pending; this environment is Linux.
- [ ] Module extraction intentionally not started; reserved for the next phase.

### Explicit scope boundary

This phase changes presentation and onboarding only. Existing Excel import, PDF upload, address resolver, route grouping, OCR engine selection, matcher, result classifier and Excel writer remain in their existing files. Next phase should extract modules incrementally using `docs/MODULE_EXTRACTION_PREPARATION.md`, not rewrite the application wholesale.


## Closed Beta 0.1.0 — modularization and release preparation (2026-12-18)

### Completed
- [x] Read README, original specification, v1.3 module extraction plan, architecture, release script and installer definition before changes.
- [x] Baseline from v1.3.0 UI/UX source: `python -m pytest -q` → 143 passed.
- [x] Extracted Streamlit theme, first-run onboarding, Excel preview helpers and route summary view into `presentation/`.
- [x] Added `ReconciliationRequest`/`ReconciliationResponse` DTOs and `ReconciliationService` application use case.
- [x] Added `domain.ports.RoutedReconciliationPort` and planned adapter Protocols for Excel/PDF/OCR/geography/report/user-data.
- [x] Added `LegacyRoutedReconciliationAdapter` and infrastructure composition root; `app.py` no longer imports/calls `src.routed_pipeline` directly.
- [x] Kept `src/` as a compatibility core to avoid risky business-rule migration in the first beta extraction.
- [x] Updated PyInstaller spec to collect `src`, `application`, `domain`, `infrastructure`, and `presentation`.
- [x] Set `VERSION=0.1.0`, `RELEASE_CHANNEL=CLOSED_BETA`, Inno Setup output name and workflow tag/release configuration to Closed Beta 0.1.0.
- [x] Added application workflow validation tests and architecture/package tests.
- [x] Added `docs/MODULE_MAP.md`, `docs/PRODUCTION_READINESS.md`, `docs/CLOSED_BETA_RELEASE.md` and a detailed DOCX handoff.
- [x] Final local pytest: 156 passed; compileall: PASS; ZIP integrity: PASS.

### Not completed / blockers
- [ ] Windows `XLSX-PDF-Reconciler-Closed-Beta-Setup-0.1.0.exe` has not been built here. Current session environment is Linux; PyInstaller does not cross-compile Windows. Run the Windows GitHub Actions workflow or the PowerShell build script on Windows.
- [ ] No connected GitHub repository/release target was available to run the workflow from this session.
- [ ] Windows 10/11 clean-machine install, OCR inference, upgrade, Defender/SmartScreen and uninstall checks remain pending.
- [ ] Code signing and in-app auto-update are not configured. Closed Beta updates are manual Setup upgrades.
- [ ] `src/` still contains the mature core pipeline and many concrete implementations; future phases must move these behind the new ports with parity tests, not rewrite the business logic.

### Handoff notes
- Authoritative version: `VERSION` (0.1.0). Channel: `RELEASE_CHANNEL` (CLOSED_BETA).
- Authoritative architecture and migration map: `docs/MODULE_MAP.md`.
- Build/run instructions: `docs/CLOSED_BETA_RELEASE.md`.
- Production gates: `docs/PRODUCTION_READINESS.md`.
- The 0.1.0 handoff has been superseded by `docs/XLSX-PDF-Reconciler-Closed-Beta-0.2.0-Handover.docx`.

## Final Closed Beta 0.1.0 handoff — 2026-12-18

### Modularization status
- [x] Presentation extraction: theme, onboarding, Excel helpers, route summary panel.
- [x] Application boundary: validated `ReconciliationRequest` / `ReconciliationResponse` and `ReconciliationService`.
- [x] Domain boundary: `RoutedReconciliationPort` plus adapter Protocol contracts for future Excel/PDF/OCR/address/report/user-data extraction.
- [x] Infrastructure composition root and `LegacyRoutedReconciliationAdapter` around the previously tested `src.routed_pipeline`.
- [x] `app.py` now calls the application service rather than importing the legacy pipeline directly.
- [ ] Full extraction of concrete Excel/PDF/OCR/geography/report implementations from `src/` is intentionally deferred. Continue incrementally with compatibility shims and parity/golden-output tests.

### Final verification in this handoff
- [x] Source version: `0.1.0`; release channel: `CLOSED_BETA`.
- [x] Baseline before modularization: **143 passed**.
- [x] Final regression suite: **156 passed** (rerun after code/docs changes).
- [x] `compileall`: PASS for app, runtime launcher, `src`, `application`, `domain`, `infrastructure`, `presentation`, and tests.
- [x] Handover DOCX created in Vietnamese and rendered to six page images; every page visually inspected, no clipping/overlap observed.
- [x] At the 0.1.0 handoff, the Windows release workflow and Inno Setup config pointed to the 0.1.0 installer; these were advanced to 0.2.0 in the section below.
- [ ] Actual Windows Setup EXE was not generated in the 0.1.0 Linux handoff. PyInstaller is not a Windows cross-compiler; the current v0.2.0 workflow remains Windows-only.
- [ ] Clean Windows 10/11 install, OCR scan smoke test, upgrade from 0.1.0 to the successor release, uninstall/data-retention, Defender/SmartScreen and signing checks remained pending at that 0.1.0 handoff.

### Immediate release blocker / next operator action
1. Put this source tree in the maintainer-controlled private GitHub repository (or use a Windows x64 release machine).
2. Run Actions workflow for the then-current 0.1.0 version manually, or push tag `v0.1.0` after verifying repository settings.
3. Retrieve the matching 0.1.0 Windows artifact and confirm the installer SHA-256.
4. Install on a clean Windows 10/11 VM with no Python/Tesseract preinstalled; verify app launch, `vie`/`eng`/`osd`, OCR orientation, XLSX output, and user data persistence.
5. Only after passing clean-machine checks, distribute Setup to the Closed Beta tester list.

### Next AI handoff
- Read `README.md`, `docs/MODULE_MAP.md`, `docs/PRODUCTION_READINESS.md`, `docs/CLOSED_BETA_RELEASE.md`, and `docs/XLSX-PDF-Reconciler-Closed-Beta-0.2.0-Handover.docx` first.
- Keep the business flow and status semantics unchanged.
- Continue extracting one responsibility at a time from `src/` behind the existing ports. Keep `src/` compatibility exports until parity tests pass.
- Do not mark the release as an installed/verified Windows EXE until a real Windows runner has produced the artifact and the clean-machine checklist has passed.

### Additional release security note
- [x] Verified upstream release notes: Tesseract 5.5.5 (2026-11-26) is newer than the currently pinned Windows bundle (5.5.3.20260724) and documents fixes for nine security advisories plus crashes/timeouts on crafted images/model files.
- [ ] Before distributing beyond a limited Closed Beta, qualify a patched Windows x64 binary (5.5.5 or later), pin/checksum it in the build script, then rerun OCR tests. Current v0.1.0 bundle script intentionally remains checksum-pinned to the known 5.5.3 Windows installer; do not silently change binaries.


## Closed Beta 0.2.0 — Windows x64-only packaging pass (2026-12-18)

### Scope decision
- [x] User confirmed this project runs primarily on Windows and this Closed Beta should target Windows only.
- [x] Supported distribution target is explicitly Windows 10/11 x64. No macOS/Linux packages or test matrix are in scope for 0.2.0.
- [x] Version advanced to `0.2.0`; channel remains `CLOSED_BETA`.

### Packaging changes
- [x] Updated Inno Setup default version/output name to `XLSX-PDF-Reconciler-Closed-Beta-Setup-0.2.0.exe`.
- [x] Updated Windows-only workflow triggers to `v0.2.0` / `v0.2.*`, artifact naming and prerelease metadata.
- [x] Workflow writes and uploads a SHA-256 sidecar with Setup.exe.
- [x] Build script fails fast outside Windows x64 and rejects non-x64 Python.
- [x] Added an explicit 0.1.0 → 0.2.0 upgrade acceptance sequence using the unchanged Inno Setup AppId.
- [x] Updated README, release guide, end-user instructions, changelog, production-readiness plan and this progress log.

### Verification and limitations
- [x] Local regression tests after 0.2.0 packaging changes: **158 passed**.
- [x] `compileall` across app/runtime/src/application/domain/infrastructure/presentation/tests: PASS.
- [x] GitHub workflow YAML parsed and Windows runner/tag/artifact/sidecar settings statically checked: PASS.
- [ ] Windows workflow not triggered: no connected GitHub repository/release target was available in this session.
- [ ] Actual Setup.exe not generated. This session runs on Linux; PyInstaller builds platform-specific executables and the Windows build must run on Windows.
- [ ] Clean Windows 10/11 install, local launch, OCR, upgrade and uninstall/data-retention QA are pending.
- [ ] Current build pins Tesseract 5.5.3.20260724. Upstream documents Tesseract 5.5.5 on 2026-11-26 with security fixes; a verified Windows x64 5.5.5+ bundle and OCR regression remain a gate before wider beta distribution.

### Immediate next action
1. Push this source tree to the maintainer-controlled private GitHub repository and connect GitHub integration (or use a Windows 10/11 x64 build PC).
2. Run workflow **Closed Beta Windows x64 Installer** manually or push tag `v0.2.0`.
3. Download Setup.exe and its `.sha256` sidecar; independently verify the hash.
4. Run the Windows acceptance checklist, including upgrade from 0.1.0, before sending the installer to testers.

Authoritative handoff: `docs/XLSX-PDF-Reconciler-Closed-Beta-0.2.0-Handover.docx`.
