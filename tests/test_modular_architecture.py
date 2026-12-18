from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_application_workflow_does_not_import_streamlit():
    source = (ROOT / "application" / "workflows" / "reconciliation.py").read_text(encoding="utf-8")
    assert "import streamlit" not in source
    assert "from streamlit" not in source


def test_infrastructure_adapter_is_the_only_new_application_bridge_to_legacy_pipeline():
    source = (ROOT / "infrastructure" / "reconciliation" / "legacy_pipeline_adapter.py").read_text(encoding="utf-8")
    assert "run_routed_reconciliation" in source
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "run_routed_reconciliation" not in app
    assert "build_reconciliation_service" in app


def test_presentation_helpers_are_extracted_from_entrypoint():
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "def _inject_clean_theme" not in app
    assert "def _show_first_run_guide" not in app
    assert "from presentation.theme" in app
    assert "from presentation.onboarding" in app


def test_release_is_closed_beta_020_and_includes_new_packages_in_spec():
    assert (ROOT / "VERSION").read_text(encoding="utf-8").strip() == "0.2.0"
    assert (ROOT / "RELEASE_CHANNEL").read_text(encoding="utf-8").strip() == "CLOSED_BETA"
    spec = (ROOT / "packaging/windows/XLSXPDFReconciler.spec").read_text(encoding="utf-8")
    assert 'for package in ("src", "application", "domain", "infrastructure", "presentation")' in spec
    assert "hiddenimports.extend(collect_submodules(package))" in spec


def test_windows_release_workflow_is_tagged_for_closed_beta():
    workflow = (ROOT / ".github/workflows/windows-release.yml").read_text(encoding="utf-8")
    assert '"v0.2.0"' in workflow
    assert "prerelease: true" in workflow
    assert "XLSX-PDF-Reconciler-Closed-Beta-Setup-0.2.0.exe" in workflow
