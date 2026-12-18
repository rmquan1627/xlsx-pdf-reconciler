from pathlib import Path

from src import runtime_paths


def test_user_data_dir_uses_explicit_override(monkeypatch, tmp_path):
    target = tmp_path / "custom-user-data"
    monkeypatch.setenv(runtime_paths.APP_DATA_ENV, str(target))
    result = runtime_paths.get_user_data_dir()
    assert result == target
    assert target.is_dir()


def test_bundle_root_uses_pyinstaller_meipass(monkeypatch, tmp_path):
    bundle = tmp_path / "_internal"
    bundle.mkdir()
    monkeypatch.setattr(runtime_paths.sys, "frozen", True, raising=False)
    monkeypatch.setattr(runtime_paths.sys, "_MEIPASS", str(bundle), raising=False)
    assert runtime_paths.get_bundle_root() == bundle


def test_bundled_tesseract_is_found_in_bundle(monkeypatch, tmp_path):
    bundle = tmp_path / "_internal"
    tesseract_dir = bundle / "tesseract"
    tesseract_dir.mkdir(parents=True)
    executable = tesseract_dir / "tesseract.exe"
    executable.write_text("binary-placeholder", encoding="utf-8")
    monkeypatch.setattr(runtime_paths, "get_bundle_root", lambda: bundle)
    assert runtime_paths.get_bundled_tesseract() == executable


def test_sync_bundled_file_copies_and_updates_user_cache(tmp_path):
    source = tmp_path / "bundle" / "xa-cu-moi.csv"
    destination = tmp_path / "profile" / "xa-cu-moi.csv"
    source.parent.mkdir(parents=True)
    source.write_text("version-1", encoding="utf-8")
    assert runtime_paths.sync_bundled_file(source, destination) is True
    assert destination.read_text(encoding="utf-8") == "version-1"
    assert runtime_paths.sync_bundled_file(source, destination) is False
    source.write_text("version-2-updated", encoding="utf-8")
    assert runtime_paths.sync_bundled_file(source, destination) is True
    assert destination.read_text(encoding="utf-8") == "version-2-updated"


def test_bundled_tesseract_supports_source_vendor_layout(monkeypatch, tmp_path):
    vendor = tmp_path / "vendor" / "tesseract"
    vendor.mkdir(parents=True)
    executable = vendor / "tesseract.exe"
    executable.write_text("binary-placeholder", encoding="utf-8")
    monkeypatch.setattr(runtime_paths, "get_bundle_root", lambda: tmp_path)
    assert runtime_paths.get_bundled_tesseract() == executable
