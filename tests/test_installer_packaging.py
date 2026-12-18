from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_inno_setup_has_stable_app_id_and_per_user_install():
    script = (ROOT / "packaging" / "windows" / "installer.iss").read_text(encoding="utf-8")
    assert re.search(r"(?m)^AppId=\{\{[0-9A-F-]{36}\}", script)
    assert "DefaultDirName={localappdata}\\Programs\\XLSX-PDF Reconciler" in script
    assert "PrivilegesRequired=lowest" in script
    assert "XLSXPDFReconciler.exe" in script


def test_inno_mutex_matches_runtime_launcher():
    installer = (ROOT / "packaging" / "windows" / "installer.iss").read_text(encoding="utf-8")
    launcher = (ROOT / "runtime_launcher.py").read_text(encoding="utf-8")
    mutex = re.search(r"(?m)^AppMutex=(.+)$", installer).group(1)
    assert f'APP_MUTEX = r"{mutex}"' in launcher


def test_windows_workflow_builds_and_uploads_single_setup_exe():
    workflow = (ROOT / ".github" / "workflows" / "windows-release.yml").read_text(encoding="utf-8")
    assert "runs-on: windows-latest" in workflow
    assert "build_windows.ps1" in workflow
    assert "XLSX-PDF-Reconciler-Closed-Beta-Setup-0.2.0.exe" in workflow


def test_packaging_spec_includes_app_version_and_tesseract_models():
    spec = (ROOT / "packaging" / "windows" / "XLSXPDFReconciler.spec").read_text(encoding="utf-8")
    assert 'ROOT / "VERSION"' in spec
    for model in ("vie", "eng", "osd"):
        assert f'"{model}"' in spec
    assert '"tesseract"' in spec


def test_closed_beta_020_is_windows_x64_only_and_version_aligned():
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    installer = (ROOT / "packaging" / "windows" / "installer.iss").read_text(encoding="utf-8")
    workflow = (ROOT / ".github" / "workflows" / "windows-release.yml").read_text(encoding="utf-8")
    build = (ROOT / "packaging" / "windows" / "build_windows.ps1").read_text(encoding="utf-8")

    assert version == "0.2.0"
    assert '#define AppVersion "0.2.0"' in installer
    assert '"v0.2.0"' in workflow
    assert "runs-on: windows-latest" in workflow
    assert "XLSX-PDF-Reconciler-Closed-Beta-0.2.0-Windows-x64" in workflow
    assert "Windows x64" in build
    assert '$osArchitecture -ne "X64"' in build
    assert '$buildParts[2] -notin @("AMD64", "x86_64")' in build


def test_windows_release_workflow_uploads_sha256_sidecar():
    workflow = (ROOT / ".github" / "workflows" / "windows-release.yml").read_text(encoding="utf-8")
    assert "Get-FileHash -Algorithm SHA256" in workflow
    assert "Setup-0.2.0.exe.sha256" in workflow
