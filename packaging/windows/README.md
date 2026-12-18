# Windows self-contained installer

## Version 0.2.0 — Windows x64 only

The Closed Beta 0.2.0 delivery target is Windows 10/11 x64 only. Do not create or advertise macOS/Linux builds for this milestone.

## End-user experience

The release artifact is one file: `XLSX-PDF-Reconciler-Closed-Beta-Setup-<version>.exe`.
The user opens Setup, clicks Next/Install, and launches the app from Start Menu or Desktop. The user does not install Python, pip, Streamlit, or Tesseract separately.

The installer contains the PyInstaller one-folder runtime (Python interpreter and required Python packages), Tesseract executable and the `vie`, `eng`, and `osd` models, plus a dated administrative crosswalk snapshot. Customer XLSX/PDF files are never part of the installer and are processed locally.

The app stores crosswalk cache and logs under `%LOCALAPPDATA%\XLSX-PDF Reconciler`, not in the install directory. When a newer installer includes a changed bundled crosswalk, the app synchronizes it into the writable user-data directory. This folder is not removed by normal app upgrades.

## Build (release maintainer only)

The installer must be built on Windows 10/11 x64. PyInstaller does not cross-compile a Windows executable from Linux/macOS.

On a Windows build machine with Python 3.12 x64 and Inno Setup 6:

```powershell
./packaging/windows/build_windows.ps1
```

The build script downloads the official Tesseract 5.5.3.20260724 x64 release, verifies its SHA-256, installs/copies it into the bundle, downloads `vie`, `eng`, and `osd` language models, downloads and validates the administrative crosswalk, builds the app with PyInstaller, then compiles the single-file installer with Inno Setup.

To use an already-installed Tesseract distribution:

```powershell
./packaging/windows/build_windows.ps1 -SkipTesseractDownload -TesseractRoot 'C:\Program Files\Tesseract-OCR'
```

The release maintainer's build machine needs internet for Python wheels, Tesseract and public reference data. End users do not need Python or pip. The crosswalk snapshot is included in Setup so the initial installation can resolve old/new administrative areas without a first-run download.

## Release and updates

1. Bump `VERSION` (for example `0.2.0` → `0.2.1`) and keep `RELEASE_CHANNEL` consistent.
2. Commit and push source to a GitHub repository with this workflow.
3. Create and push a tag matching `VERSION`, e.g. `v0.2.0`.
4. GitHub Actions builds `XLSX-PDF-Reconciler-Closed-Beta-Setup-0.2.0.exe` and attaches it to a GitHub prerelease while this channel remains CLOSED_BETA.
5. The user downloads the new Setup and runs it. The stable Inno Setup `AppId` upgrades the existing installation; user data is retained.

This release supports **installer-based updates** (download and run the new Setup). It does not yet silently update itself inside the app. An in-app update checker needs a configured release repository/manifest URL and a signing/update policy. No public repository URL has been supplied yet, so no fictional update server is configured.

## Trust and platform notes

- Tesseract is downloaded from the upstream Tesseract release. The build checks the SHA-256 pinned in `build_windows.ps1` before installing it.
- The installed Setup is currently unsigned because no code-signing certificate has been provided. Windows SmartScreen may show a first-download warning. For broad public distribution, sign Setup.exe with an organization-owned code-signing certificate.
- The Inno Setup `AppId` is stable and must not change during ordinary feature updates.
- Do not place real customer XLSX/PDF files in the source repository or build bundle.
- Review `THIRD_PARTY_NOTICES.txt` and the generated `THIRD-PARTY-LICENSES.md` before commercial redistribution.
