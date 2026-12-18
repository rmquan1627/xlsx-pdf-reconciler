# PyInstaller one-folder build. The resulting folder is installed by Inno Setup.
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

_spec_path = Path(SPECPATH).resolve()
_spec_dir = _spec_path if _spec_path.is_dir() else _spec_path.parent
ROOT = _spec_dir.parents[1]
TESSERACT_ROOT = ROOT / "vendor" / "tesseract"

datas = [(str(ROOT / "app.py"), "."), (str(ROOT / "VERSION"), "."), (str(ROOT / "RELEASE_CHANNEL"), ".")]
# Bundled old/new administrative unit crosswalk makes first install usable
# without asking the end user to download reference data separately.
bundled_crosswalk = ROOT / "data" / "admin_crosswalk" / "xa-cu-moi.csv"
if bundled_crosswalk.is_file():
    datas.append((str(bundled_crosswalk), "data/admin_crosswalk"))
binaries = []
hiddenimports = []
for package in ("src", "application", "domain", "infrastructure", "presentation"):
    hiddenimports.extend(collect_submodules(package))

# Streamlit and its dynamically imported runtime dependencies need explicit collection.
for package in [
    "streamlit", "pandas", "numpy", "openpyxl", "fitz", "pdfplumber",
    "rapidfuzz", "pytesseract", "PIL", "cv2", "altair", "pyarrow",
    "tornado", "watchdog", "blinker", "cachetools", "protobuf",
]:
    try:
        package_datas, package_binaries, package_hidden = collect_all(package)
        datas += package_datas
        binaries += package_binaries
        hiddenimports += package_hidden
    except Exception:
        # Optional/transitive package collection varies slightly by wheel.
        pass

if not TESSERACT_ROOT.is_dir():
    raise SystemExit(
        "Thiếu vendor/tesseract. Hãy chạy packaging/windows/build_windows.ps1 "
        "để tải và chuẩn bị Tesseract trước khi build."
    )
if not (TESSERACT_ROOT / "tesseract.exe").is_file():
    raise SystemExit("vendor/tesseract/tesseract.exe không tồn tại.")
for language in ("vie", "eng", "osd"):
    if not (TESSERACT_ROOT / "tessdata" / f"{language}.traineddata").is_file():
        raise SystemExit(f"Thiếu tessdata/{language}.traineddata.")

for item in TESSERACT_ROOT.rglob("*"):
    if item.is_file():
        rel = item.relative_to(TESSERACT_ROOT)
        datas.append((str(item), str(Path("tesseract") / rel.parent)))

# Remove duplicates while preserving order.
def unique(items):
    seen = set()
    result = []
    for item in items:
        key = tuple(str(part) for part in item)
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result

datas = unique(datas)
binaries = unique(binaries)
hiddenimports = sorted(set(hiddenimports))

excludes = ["pytest", "IPython", "notebook", "jupyter"]
a = Analysis(
    [str(ROOT / "runtime_launcher.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="XLSXPDFReconciler",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(ROOT / "packaging" / "windows" / "reconciler.ico"),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="XLSXPDFReconciler",
)
