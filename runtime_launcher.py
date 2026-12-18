from __future__ import annotations

import ctypes
import logging
import os
from pathlib import Path
import socket
import sys
import threading
import time
import webbrowser

APP_MUTEX = r"Local\XLSXPDFReconcilerAppMutex-v1"
HOST = "127.0.0.1"
PORT = 8504


def _show_message(title: str, message: str) -> None:
    if os.name == "nt":
        try:
            ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)
            return
        except Exception:
            pass
    print(f"{title}: {message}", file=sys.stderr)


def _hold_single_instance_mutex() -> object | None:
    if os.name != "nt":
        return None
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.GetLastError.restype = ctypes.c_ulong
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.ReleaseMutex.argtypes = [ctypes.c_void_p]
    handle = kernel32.CreateMutexW(None, True, APP_MUTEX)
    if not handle:
        raise OSError("Windows không tạo được khóa chạy một phiên bản.")
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        _show_message("XLSX-PDF Reconciler", "Ứng dụng đang chạy. Hãy dùng cửa sổ trình duyệt hiện có.")
        raise SystemExit(0)
    return handle


def _wait_and_open_browser(url: str, log: logging.Logger) -> None:
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((HOST, PORT), timeout=1):
                webbrowser.open(url, new=1, autoraise=True)
                log.info("Local UI is ready at %s", url)
                return
        except OSError:
            time.sleep(0.5)
    log.error("Timed out waiting for local Streamlit UI on port %s", PORT)
    _show_message(
        "XLSX-PDF Reconciler",
        "Ứng dụng chưa khởi động được giao diện. Hãy mở file log trong AppData\\Local\\XLSX-PDF Reconciler\\logs để xem nguyên nhân.",
    )


def main() -> int:
    from src.runtime_paths import get_bundle_root, get_user_data_dir, get_bundled_tesseract

    data_dir = get_user_data_dir()
    log_dir = data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger("xlsx_pdf_reconciler")
    log.setLevel(logging.INFO)
    handler = logging.FileHandler(log_dir / "app.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)

    _mutex_handle = _hold_single_instance_mutex()
    bundle_root = get_bundle_root()
    app_script = bundle_root / "app.py"
    if not app_script.is_file():
        raise FileNotFoundError(f"Không tìm thấy app.py trong bundle: {app_script}")

    tesseract = get_bundled_tesseract()
    if tesseract and tesseract.is_file():
        os.environ["TESSERACT_CMD"] = str(tesseract)
        # The bundled layout keeps the sibling `tessdata` folder next to the
        # executable, matching Tesseract's normal portable lookup behavior.
        log.info("Bundled OCR engine found: %s", tesseract.name)
    else:
        log.error("Bundled Tesseract not found beside application bundle")

    os.environ["STREAMLIT_SERVER_ADDRESS"] = HOST
    os.environ["STREAMLIT_SERVER_PORT"] = str(PORT)
    os.environ["STREAMLIT_SERVER_HEADLESS"] = "true"
    os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
    os.environ["STREAMLIT_SERVER_FILE_WATCHER_TYPE"] = "none"
    sys.path.insert(0, str(bundle_root))

    url = f"http://{HOST}:{PORT}"
    threading.Thread(target=_wait_and_open_browser, args=(url, log), daemon=True).start()

    try:
        from streamlit.web import cli as stcli
        sys.argv = [
            "streamlit", "run", str(app_script),
            "--server.address", HOST,
            "--server.port", str(PORT),
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false",
            "--server.fileWatcherType", "none",
        ]
        version_file = bundle_root / "VERSION"
        version = version_file.read_text(encoding="utf-8").strip() if version_file.is_file() else "unknown"
        log.info("Starting build %s", version)
        stcli.main()
        return 0
    except SystemExit as exc:
        return int(exc.code or 0)
    except Exception:
        log.exception("Application startup failed")
        _show_message(
            "Không thể khởi động XLSX-PDF Reconciler",
            f"Ứng dụng không khởi động được. Chi tiết đã lưu tại:\n{log_dir / 'app.log'}",
        )
        return 1
    finally:
        if _mutex_handle and os.name == "nt":
            ctypes.windll.kernel32.ReleaseMutex(_mutex_handle)
            ctypes.windll.kernel32.CloseHandle(_mutex_handle)


if __name__ == "__main__":
    raise SystemExit(main())
