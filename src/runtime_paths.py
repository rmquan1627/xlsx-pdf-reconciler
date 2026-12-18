from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

APP_DATA_ENV = "XLSX_PDF_RECONCILER_DATA_DIR"
APP_DATA_FOLDER = "XLSX-PDF Reconciler"


def get_bundle_root() -> Path:
    """Return the directory holding the frozen bundle or source project."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent)).resolve()
    return Path(__file__).resolve().parents[1]


def get_user_data_dir(*, create: bool = True) -> Path:
    """Writable per-user data location, kept outside the install directory for upgrades."""
    override = os.environ.get(APP_DATA_ENV, "").strip()
    if override:
        path = Path(override).expanduser()
    elif os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        if not base:
            base = str(Path.home() / "AppData" / "Local")
        path = Path(base) / APP_DATA_FOLDER
    else:
        base = os.environ.get("XDG_DATA_HOME")
        path = (Path(base) if base else Path.home() / ".local" / "share") / "xlsx-pdf-reconciler"
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def get_bundled_tesseract() -> Path | None:
    """Find the Tesseract executable bundled beside the application."""
    bundle_root = get_bundle_root()
    candidates = [
        bundle_root / "tesseract" / "tesseract.exe",
        bundle_root / "tesseract" / "tesseract",
        bundle_root / "vendor" / "tesseract" / "tesseract.exe",
        bundle_root / "vendor" / "tesseract" / "tesseract",
        Path(sys.executable).resolve().parent / "tesseract" / "tesseract.exe",
        Path(sys.executable).resolve().parent / "tesseract" / "tesseract",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def sync_bundled_file(source: str | Path, destination: str | Path) -> bool:
    """Copy a bundled reference file into writable user data when it changes.

    Returns True when a copy was performed. This lets app upgrades refresh the
    bundled administrative crosswalk while keeping it outside the install dir.
    """
    source_path = Path(source)
    destination_path = Path(destination)
    if not source_path.is_file():
        return False
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if destination_path.is_file() and source_path.stat().st_size == destination_path.stat().st_size:
            import hashlib
            def digest(path: Path) -> str:
                hasher = hashlib.sha256()
                with path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        hasher.update(chunk)
                return hasher.hexdigest()
            if digest(source_path) == digest(destination_path):
                return False
    except OSError:
        pass
    temporary = destination_path.with_suffix(destination_path.suffix + ".tmp")
    shutil.copy2(source_path, temporary)
    os.replace(temporary, destination_path)
    return True
