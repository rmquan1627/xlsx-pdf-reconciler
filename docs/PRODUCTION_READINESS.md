# Production Readiness Plan — Closed Beta 0.2.0 (Windows x64 only)

## Current release state — 0.2.0

- [x] Version set to `0.2.0`; channel remains `CLOSED_BETA`.
- [x] Windows 10/11 x64 is the only supported Closed Beta delivery platform.
- [x] Inno Setup output, PowerShell build guards, GitHub Actions tags, artifact naming and release notes synchronized to 0.2.0.
- [x] Workflow produces a SHA-256 sidecar beside Setup.exe.
- [x] Upgrade checklist specifies 0.1.0 → 0.2.0 while retaining stable AppId and LocalAppData.
- [x] Local regression suite after 0.2.0 packaging changes: **158 passed**.
- [x] Python `compileall` and static workflow YAML checks: PASS.
- [ ] Windows x64 runner has not yet produced Setup.exe in this session.
- [ ] Clean Windows 10/11 first install and app launch not yet verified.
- [ ] Native PDF + scan PDF OCR on Windows with bundled Tesseract not yet verified.
- [ ] In-place upgrade 0.1.0 → 0.2.0 and uninstall/data-retention tests not yet verified.
- [ ] Tesseract 5.5.5+ Windows x64 build is not yet qualified; current build pins 5.5.3.20260724.

## Release gate for Closed Beta 0.2.0

Do not hand out Setup.exe until a Windows x64 workflow/build succeeds, the checksum is verified, a clean Windows 10/11 install launches, the Excel → PDF → Excel flow passes one native and one scanned PDF fixture, and an in-place 0.1.0 → 0.2.0 upgrade preserves LocalAppData.

This release targets Windows only. No macOS or Linux app will be generated for this Closed Beta. The current Linux source-editing environment cannot produce the Windows build: PyInstaller's output is platform-specific and the official documentation requires building on the target OS. See https://pyinstaller.org/en/latest/requirements.html and https://pyinstaller.org/en/stable/usage.html.

---

## Release gates

### Quality
- [x] Baseline tests captured before refactoring: 143 passed; after modularization: 156 passed.
- [x] Application workflow DTO and service have unit tests.
- [x] Compatibility adapter isolates the existing routed pipeline.
- [x] Presentation helpers extracted from `app.py`.
- [x] Packaging spec scans all new packages.
- [ ] Golden XLSX output comparison against v1.3.0 on Windows.
- [ ] Windows GUI test on clean Windows 10/11 x64.
- [ ] Install/upgrade/uninstall smoke test.
- [ ] Native PDF and scan PDF end-to-end test on Windows with bundled Tesseract.

### Security and privacy
- [x] Customer XLSX/PDF are local-only in reconciliation code.
- [x] User data/log/cache is outside install directory.
- [ ] Privacy-safe structured logging review.
- [ ] Add safe maximum PDF page count and total uncompressed input limits.
- [ ] Verify all downloaded build inputs with pinned SHA-256 values.
- [ ] Code signing certificate and timestamped signature.
- [ ] SBOM and signed release provenance.

### Reliability
- [ ] Long OCR job runs outside Streamlit UI thread or in a worker process.
- [ ] Cancellation and progress reporting.
- [ ] Per-document timeout and partial failure recovery.
- [ ] Resume/retry failed PDF pages without restarting successful documents.
- [ ] Atomic output write and cleanup of temporary artifacts.
- [ ] Crash report export that never contains raw customer names/addresses/document text.

### Update and data migration
- [x] Stable Inno Setup AppId retained.
- [x] User data placed in LocalAppData outside install directory.
- [x] Manual in-place installer upgrade model documented.
- [ ] Beta update feed / signed manifest.
- [ ] Versioned user-data schema and migration runner.
- [ ] Rollback strategy and backup before schema migrations.

## Closed Beta release process

1. Set `VERSION` to the release version and `RELEASE_CHANNEL` to `CLOSED_BETA`.
2. Run all tests and `compileall` on Python 3.12 x64 Windows.
3. Run `packaging/windows/build_windows.ps1` on Windows.
4. Inspect the generated one-folder bundle and Setup executable.
5. Install on a clean Windows 10/11 x64 user profile.
6. Test one native PDF and one scan PDF using bundled Tesseract `vie`, `eng`, `osd`.
7. Run the same installer again as an upgrade; confirm LocalAppData survives.
8. Compute SHA-256 and store with release artifact.
9. Publish as a prerelease/Closed Beta, not as stable production.

## Important release limitation

PyInstaller is not a cross-compiler. Windows binaries must be built on Windows. The current development container is Linux and has no Wine, Windows runner session or connected repository deployment context. Therefore the source and Windows workflow can be validated here, but the actual Windows `.exe` files cannot be honestly marked as built from this session. See official PyInstaller documentation: https://pyinstaller.org/en/latest/.


## Historical Closed Beta 0.1.0 baseline (superseded by 0.2.0)

- Final local test suite: **156 passed**.
- Python compile check: PASS.
- Architecture is partially modularized using Presentation → Application → Domain Port → Infrastructure Adapter.
- `src/` remains the compatibility core; full adapter extraction is still pending.
- Windows installer source/configuration and Windows GitHub Actions workflow are prepared.
- Actual Windows Setup.exe was **not built in this Linux session**. The next step is a real `windows-latest` or Windows x64 build, followed by clean-machine installation and OCR tests.
- Do not distribute to Closed Beta testers until the Setup artifact is produced and install/OCR/upgrade checks pass.

## Historical OCR engine security note recorded at 0.1.0 (still relevant to 0.2.0)

- The current Windows build script pins the available verified x64 Windows installer `Tesseract 5.5.3.20260724` and checks its SHA-256 before bundling.
- Upstream Tesseract release notes list core version 5.5.5 (2026-11-26) as newer and state that it fixes nine security advisories plus crashes/endless loops/timeouts on crafted images or model files. The current Windows installer source used by this build pipeline is still 5.5.3, so this is a known security/version gap.
- The 0.1.0 baseline was a limited Closed Beta with trusted/local documents only; the same Tesseract version gate remains applicable to 0.2.0. Before wider distribution, validate a maintained Windows x64 build of Tesseract 5.5.5 (or a later patched version), pin its URL/hash, rerun OCR benchmark/regression, and update the bundle/license notices. Do not silently replace a binary without checksum verification.
