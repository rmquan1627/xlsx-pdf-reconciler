# Closed Beta 0.2.0 — Windows x64 Build and Release Instructions

## Identity and platform boundary

- Product: XLSX-PDF Reconciler
- Version: 0.2.0
- Channel: CLOSED_BETA
- Supported end-user platform: **Windows 10/11 x64 only**
- Build runner: Windows x64 (`windows-latest` in GitHub Actions)
- Installer output: `dist/installer/XLSX-PDF-Reconciler-Closed-Beta-Setup-0.2.0.exe`
- SHA-256 sidecar: `dist/installer/XLSX-PDF-Reconciler-Closed-Beta-Setup-0.2.0.exe.sha256`

No macOS/Linux installer, executable, or runtime is included in this Closed Beta. Source development may occur elsewhere, but the distributed executable must be built on Windows x64.

## Build locally on a Windows x64 release machine

Prerequisites for the maintainer/build machine only:
- Windows 10/11 x64
- Python 3.12 x64
- Git
- Internet access for build dependencies, the pinned Tesseract installer, language models, and public reference crosswalk
- Inno Setup 6

End users do not need Python, pip or Tesseract installed separately.

Run in PowerShell from project root:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest -q
python -m compileall -q app.py runtime_launcher.py src application domain infrastructure presentation tests
choco install innosetup --yes --no-progress
./packaging/windows/build_windows.ps1
```

Expected outputs:

```text
dist/installer/XLSX-PDF-Reconciler-Closed-Beta-Setup-0.2.0.exe
dist/installer/XLSX-PDF-Reconciler-Closed-Beta-Setup-0.2.0.exe.sha256
```

## Build on GitHub Actions — Windows only

1. Create/use a private GitHub repository controlled by the release owner.
2. Push this source tree to the default branch.
3. Verify repository Actions permissions allow workflow runs and release creation.
4. Run **Actions → Closed Beta Windows x64 Installer → Run workflow**, or push tag `v0.2.0`.
5. Download artifact `XLSX-PDF-Reconciler-Closed-Beta-0.2.0-Windows-x64` from the workflow run. It contains Setup.exe and its SHA-256 sidecar.
6. For tag `v0.2.0`, workflow publishes a GitHub prerelease automatically.

Do not publish to a public repository unless the Closed Beta distribution list and access model are approved. GitHub prerelease status alone is not access control.

## Upgrade contract from 0.1.0

- Keep the existing `AppId` in `packaging/windows/installer.iss` unchanged. It identifies the same product line and allows 0.2.0 to upgrade 0.1.0 in place.
- Keep user data in `%LOCALAPPDATA%\XLSX-PDF Reconciler`.
- Never place customer workbooks, PDFs or output reports in the installation directory or release ZIP.
- Do not delete the user-data directory during ordinary update/uninstall unless an explicit data-removal action is requested.
- Before declaring upgrade success, verify the installed version changes to 0.2.0 and the existing crosswalk/cache/user marker survives.

## Windows 0.2.0 acceptance sequence

1. Run automated tests and compile checks on Windows x64.
2. Build the one-folder PyInstaller runtime and Inno Setup installer.
3. Verify Setup.exe exists, is plausibly sized, and matches the sidecar SHA-256.
4. Install as a standard Windows user on a clean Windows 10/11 x64 VM.
5. Launch from Start Menu and Desktop; verify local app URL `127.0.0.1:8504` and version label `CLOSED BETA · v0.2.0`.
6. Run one native-text PDF and one scanned PDF with bundled Tesseract `vie`, `eng`, `osd` using non-sensitive test fixtures.
7. Confirm customer XLSX/PDF stay local and are not copied to the install folder or logs.
8. Upgrade an existing 0.1.0 install to 0.2.0; verify same AppId, same install path, and LocalAppData retained.
9. Test uninstall and data-retention behavior; do not silently delete user data.
10. Record Windows version, CPU architecture, installer SHA-256, test outcome, and any OCR edge case in `docs/PROGRESS.md`.

## Known limitations and security gate

- Setup is unsigned until a trusted code-signing certificate is configured; Windows SmartScreen may warn.
- In-app auto-update is not implemented; beta users install a newer Setup manually.
- The build currently pins Tesseract 5.5.3.20260724 and checks SHA-256. Upstream Tesseract 5.5.5 (2026-11-26) lists fixes for nine security advisories and additional crafted-input failures. Do not treat this as production-ready OCR: before wider distribution, qualify a Windows x64 build of 5.5.5 or later, verify its provenance/hash, then rerun OCR regression tests. Until then, use only controlled Closed Beta documents.
- The final Windows Setup has not been produced by this Linux environment. A successful Windows CI run and clean-machine QA are release blockers, not assumed results.
