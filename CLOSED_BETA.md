# Closed Beta 0.2.0

- Product: XLSX-PDF Reconciler
- Version: `0.2.0`
- Channel: `CLOSED_BETA`
- Supported release platform: **Windows 10/11 x64 only**
- End-user installer: `XLSX-PDF-Reconciler-Closed-Beta-Setup-0.2.0.exe`
- Installer architecture: one Setup.exe containing the application runtime, Python dependencies, Tesseract and language models, public administrative crosswalk snapshot, and third-party notices.

This version continues the 0.1.0 modularization baseline and makes Windows x64 the sole Closed Beta delivery target. No macOS/Linux runtime or installer is built or supported in this release.

The source release and Windows build workflow are prepared. The final Setup.exe still must be produced by a real Windows x64 build runner. Do not rename or distribute the source ZIP as an installer.

See `docs/CLOSED_BETA_RELEASE.md`, `packaging/windows/RELEASE_CHECKLIST.md`, and the 0.2.0 handover document for build and validation steps.
