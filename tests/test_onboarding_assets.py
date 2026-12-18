from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_onboarding_is_local_and_has_skip_action():
    app_source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "from presentation.onboarding import show_first_run_guide" in app_source
    onboarding_source = (ROOT / "presentation" / "onboarding.py").read_text(encoding="utf-8")
    assert "Bỏ qua hướng dẫn" in onboarding_source
    assert "onboarding_completed_v1" in onboarding_source
    assert "fonts.googleapis.com" not in app_source


def test_module_extraction_and_blank_structure_docs_exist():
    docs = ROOT / "docs"
    assert (docs / "MODULE_EXTRACTION_PREPARATION.md").is_file()
    assert (docs / "UI_UX_GUIDE.md").is_file()
    assert (docs / "STRUCTURE_DOCUMENT_TEMPLATE.md").is_file()
    assert (docs / "XLSX_PDF_Reconciler_Folder_Structure_Blank.docx").is_file()
