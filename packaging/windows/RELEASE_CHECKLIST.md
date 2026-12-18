# Windows x64 Closed Beta 0.2.0 acceptance checklist

## Before publishing

- [ ] Confirm `VERSION=0.2.0`, `RELEASE_CHANNEL=CLOSED_BETA`, tag `v0.2.0`, Windows 10/11 x64 target.
- [ ] Run `python -m pytest -q` on Windows x64.
- [ ] Run `python -m compileall -q app.py runtime_launcher.py src application domain infrastructure presentation tests`.
- [ ] Run `packaging/windows/build_windows.ps1` or the Windows-only GitHub Actions workflow.
- [ ] Check `dist/installer/XLSX-PDF-Reconciler-Closed-Beta-Setup-0.2.0.exe` exists and size is plausible.
- [ ] Verify its `.sha256` sidecar and independently recalculate the hash.
- [ ] Scan Setup with Windows Defender and test on a clean Windows 10/11 x64 VM.

## First-install test

- [ ] Install as a standard (non-administrator) user.
- [ ] Confirm Start Menu shortcut and optional Desktop shortcut.
- [ ] Launch app and confirm browser opens at `127.0.0.1:8504`; build label contains `CLOSED BETA · v0.2.0`.
- [ ] Confirm build version is shown in app.
- [ ] Confirm bundled Tesseract lists `vie`, `eng`, `osd`.
- [ ] Run one native-text PDF and one scan PDF through the Excel → PDF → Excel flow using approved test fixtures.
- [ ] Confirm customer documents are not copied to the application install directory or logs.
- [ ] Confirm crosswalk cache is created under `%LOCALAPPDATA%\XLSX-PDF Reconciler`.

## Upgrade test: 0.1.0 → 0.2.0

- [ ] Install 0.1.0 in a disposable Windows test profile.
- [ ] Create a marker file under `%LOCALAPPDATA%\XLSX-PDF Reconciler` before upgrade.
- [ ] Close app and install 0.2.0 over 0.1.0 using the same stable Inno Setup AppId.
- [ ] Confirm installed version changes to 0.2.0, with no duplicate app/Start Menu entry.
- [ ] Confirm user-data marker, crosswalk and logs are retained.
- [ ] Confirm the app can run reconciliation after upgrade.

## Uninstall and before wider distribution

- [ ] Test uninstall behavior and document what happens to LocalAppData; user data must not be silently erased.
- [ ] Review `THIRD_PARTY_NOTICES.txt` and generated `THIRD-PARTY-LICENSES.md`.
- [ ] Keep Tesseract 5.5.3 as a documented beta security gate; qualify a patched Windows x64 build and rerun OCR before broader release.
- [ ] Obtain/configure a trusted code-signing certificate if SmartScreen reputation is required.
- [ ] Publish SHA-256 alongside Setup.exe.
