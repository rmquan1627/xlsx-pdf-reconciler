from __future__ import annotations

from abc import ABC, abstractmethod
import os
import re
import shutil
import sys
from pathlib import Path
from statistics import mean
from typing import Any

from PIL import Image, ImageOps

from .models import OCRResult, OCRWord


class OCRUnavailableError(RuntimeError):
    pass


class OCRService(ABC):
    @abstractmethod
    def recognize(self, image: Image.Image) -> OCRResult:
        raise NotImplementedError


def _candidate_tesseract_paths() -> list[Path]:
    """Return bundled and common Windows install locations."""
    candidates: list[Path] = []
    # In the installed application, OCR ships inside the app bundle. The app
    # launcher also sets TESSERACT_CMD explicitly; these candidates are a safe
    # fallback for diagnostics and direct service use.
    try:
        from .runtime_paths import get_bundled_tesseract
        bundled = get_bundled_tesseract()
        if bundled is not None:
            candidates.append(bundled)
    except Exception:
        pass
    for variable, suffix in (
        ("ProgramFiles", "Tesseract-OCR/tesseract.exe"),
        ("ProgramFiles(x86)", "Tesseract-OCR/tesseract.exe"),
        ("LOCALAPPDATA", "Programs/Tesseract-OCR/tesseract.exe"),
    ):
        root = os.environ.get(variable)
        if root:
            candidates.append(Path(root) / suffix)
    candidates.extend(
        [
            Path(r"C:/Program Files/Tesseract-OCR/tesseract.exe"),
            Path(r"C:/Program Files (x86)/Tesseract-OCR/tesseract.exe"),
        ]
    )
    return candidates


def _resolve_tesseract_command() -> str | None:
    """Resolve Tesseract from TESSERACT_CMD, PATH, or common Windows locations."""
    configured = os.environ.get("TESSERACT_CMD", "").strip()
    if configured:
        resolved = shutil.which(configured)
        if resolved:
            return resolved
        if Path(configured).is_file():
            return str(Path(configured))
        # Preserve the configured value so validation can report the bad path.
        return configured

    from_path = shutil.which("tesseract")
    if from_path:
        return from_path

    for candidate in _candidate_tesseract_paths():
        if candidate.is_file():
            return str(candidate)
    return None


def _safe_error_detail(exc: BaseException, limit: int = 260) -> str:
    """Keep technical diagnostics useful without returning OCR/document contents."""
    detail = " ".join(str(exc).replace("\x00", " ").split())
    if not detail:
        detail = type(exc).__name__
    return detail[:limit]


class TesseractOCRService(OCRService):
    def __init__(
        self,
        *,
        language: str = "vie+eng",
        page_segmentation_mode: int = 6,
        rotation_degrees: int = 0,
        flip_horizontal: bool = False,
        timeout_seconds: int = 45,
        validate_installation: bool = True,
    ) -> None:
        self.language = language
        self.page_segmentation_mode = page_segmentation_mode
        self.rotation_degrees = rotation_degrees % 360
        self.flip_horizontal = bool(flip_horizontal)
        self.timeout_seconds = timeout_seconds
        try:
            import pytesseract
        except ImportError as exc:
            raise OCRUnavailableError(
                "Thiếu pytesseract trong Python environment. Chạy: pip install pytesseract"
            ) from exc

        configured_binary = _resolve_tesseract_command()
        if configured_binary:
            pytesseract.pytesseract.tesseract_cmd = configured_binary

        self.tesseract_version: str | None = None
        self.available_languages: set[str] = set()
        if validate_installation:
            self._validate_installation(pytesseract)

    def _validate_installation(self, pytesseract: Any) -> None:
        from pytesseract.pytesseract import TesseractNotFoundError, TesseractError

        command = str(getattr(pytesseract.pytesseract, "tesseract_cmd", "tesseract"))
        try:
            version = str(pytesseract.get_tesseract_version())
        except TesseractNotFoundError as exc:
            raise OCRUnavailableError(
                "Không tìm thấy Tesseract OCR. Cài Tesseract OCR cho Windows, thêm "
                "thư mục chứa tesseract.exe vào PATH hoặc đặt biến TESSERACT_CMD "
                "trỏ tới tesseract.exe. Đường dẫn đang dùng: " + command
            ) from exc
        except Exception as exc:
            raise OCRUnavailableError(
                "Không chạy được Tesseract OCR tại '" + command + "'. "
                "Kiểm tra quyền chạy và cài đặt Tesseract. Chi tiết: " + _safe_error_detail(exc)
            ) from exc

        try:
            languages = set(pytesseract.get_languages(config=""))
        except TesseractError as exc:
            detail = _safe_error_detail(exc)
            raise OCRUnavailableError(
                "Tesseract chạy được nhưng không đọc được thư mục tessdata. "
                "Kiểm tra TESSDATA_PREFIX và cài language pack vie.traineddata + "
                "eng.traineddata. Chi tiết: " + detail
            ) from exc
        except Exception as exc:
            raise OCRUnavailableError(
                "Không kiểm tra được ngôn ngữ Tesseract. Chi tiết: " + _safe_error_detail(exc)
            ) from exc

        required = {part.strip() for part in self.language.split("+") if part.strip()}
        missing = sorted(required - languages)
        if missing:
            raise OCRUnavailableError(
                "Tesseract đã cài nhưng thiếu language pack: " + ", ".join(missing) + ". "
                "Cài các file .traineddata tương ứng (đặc biệt vie.traineddata cho tiếng Việt), "
                "đặt đúng thư mục tessdata và kiểm tra TESSDATA_PREFIX. "
                "Chạy 'tesseract --list-langs' để xác nhận."
            )

        self.tesseract_version = version
        self.available_languages = languages

    def detect_orientation(self, image: Image.Image) -> tuple[int, float]:
        """Detect page rotation using Tesseract OSD without running full OCR.

        Tesseract's `Rotate` value is the clockwise correction angle. Pillow's
        Image.rotate uses counter-clockwise degrees, so the returned angle is
        converted to the convention used by this project.
        """
        import pytesseract

        working = ImageOps.exif_transpose(image).convert("RGB")
        raw = pytesseract.image_to_osd(
            working,
            config="--psm 0",
            timeout=min(max(5, self.timeout_seconds), 15),
        )
        rotate_match = re.search(r"^Rotate:\s*(\d+)\s*$", raw, flags=re.MULTILINE)
        confidence_match = re.search(
            r"^Orientation confidence:\s*([0-9]+(?:\.[0-9]+)?)\s*$",
            raw,
            flags=re.MULTILINE,
        )
        if not rotate_match or not confidence_match:
            raise OCRUnavailableError(
                "Tesseract OSD không trả về Rotate/Orientation confidence hợp lệ."
            )
        clockwise_correction = int(rotate_match.group(1)) % 360
        pillow_rotation = (360 - clockwise_correction) % 360
        confidence = float(confidence_match.group(1))
        return pillow_rotation, confidence

    def recognize(self, image: Image.Image) -> OCRResult:
        import os
        os.environ.setdefault("OMP_THREAD_LIMIT", "1")
        import pytesseract
        from pytesseract import Output
        from pytesseract.pytesseract import TesseractNotFoundError, TesseractError

        working = ImageOps.exif_transpose(image).convert("RGB")
        if self.flip_horizontal:
            working = ImageOps.mirror(working)
        if self.rotation_degrees:
            working = working.rotate(self.rotation_degrees, expand=True)

        try:
            data = pytesseract.image_to_data(
                working,
                lang=self.language,
                config=f"--psm {self.page_segmentation_mode}",
                output_type=Output.DICT,
                timeout=self.timeout_seconds,
            )
        except TesseractNotFoundError as exc:
            raise OCRUnavailableError(
                "Không tìm thấy tesseract.exe khi chạy OCR. Kiểm tra PATH/TESSERACT_CMD."
            ) from exc
        except RuntimeError as exc:
            if "timeout" in str(exc).lower():
                raise OCRUnavailableError(
                    f"Tesseract OCR vượt thời gian chờ {self.timeout_seconds} giây. "
                    "Giảm DPI, tắt tự thử 8 hướng hoặc kiểm tra hiệu năng máy."
                ) from exc
            raise OCRUnavailableError(
                "Tesseract gặp lỗi khi xử lý ảnh. Chi tiết: " + _safe_error_detail(exc)
            ) from exc
        except TesseractError as exc:
            raise OCRUnavailableError(
                "Tesseract không xử lý được ảnh/ngôn ngữ đã chọn. Kiểm tra vie.traineddata, "
                "eng.traineddata và TESSDATA_PREFIX. Chi tiết: " + _safe_error_detail(exc)
            ) from exc
        except Exception as exc:
            raise OCRUnavailableError(
                f"Tesseract lỗi {type(exc).__name__}: {_safe_error_detail(exc)}"
            ) from exc

        words: list[OCRWord] = []
        line_groups: dict[tuple[int, int, int], list[str]] = {}
        confidences: list[float] = []
        count = len(data.get("text", []))
        for index in range(count):
            text = str(data["text"][index]).strip()
            if not text:
                continue
            try:
                raw_conf = float(data["conf"][index])
            except (TypeError, ValueError, KeyError):
                raw_conf = -1
            confidence = raw_conf / 100.0 if raw_conf >= 0 else None
            bbox = (
                float(data["left"][index]),
                float(data["top"][index]),
                float(data["left"][index] + data["width"][index]),
                float(data["top"][index] + data["height"][index]),
            )
            words.append(OCRWord(text=text, confidence=confidence, bbox=bbox))
            if confidence is not None:
                confidences.append(confidence)
            key = (
                int(data["block_num"][index]),
                int(data["par_num"][index]),
                int(data["line_num"][index]),
            )
            line_groups.setdefault(key, []).append(text)

        text_lines = [" ".join(parts) for _, parts in sorted(line_groups.items())]
        return OCRResult(
            text="\n".join(text_lines),
            words=words,
            engine="tesseract",
            mean_confidence=mean(confidences) if confidences else None,
            rotation_applied=self.rotation_degrees,
            flip_horizontal=self.flip_horizontal,
        )


class PaddleOCRService(OCRService):
    """Lazy adapter for PaddleOCR 3.x with a best-effort compatibility path for 2.x."""

    def __init__(self, *, language: str = "vi", rotation_degrees: int = 0, flip_horizontal: bool = False) -> None:
        self.rotation_degrees = rotation_degrees % 360
        self.flip_horizontal = bool(flip_horizontal)
        try:
            import numpy as np
            from paddleocr import PaddleOCR
        except ImportError as exc:
            raise OCRUnavailableError(
                "PaddleOCR chưa được cài. Xem requirements-ocr-paddle.txt và README.md."
            ) from exc
        self._np = np
        try:
            self._engine = PaddleOCR(lang=language)
        except Exception as exc:
            raise OCRUnavailableError("Không khởi tạo được PaddleOCR; kiểm tra PaddlePaddle và model.") from exc

    def recognize(self, image: Image.Image) -> OCRResult:
        working = ImageOps.exif_transpose(image).convert("RGB")
        if self.flip_horizontal:
            working = ImageOps.mirror(working)
        if self.rotation_degrees:
            working = working.rotate(self.rotation_degrees, expand=True)
        array = self._np.asarray(working)
        texts: list[str] = []
        words: list[OCRWord] = []
        confidences: list[float] = []
        try:
            if hasattr(self._engine, "predict"):
                results = self._engine.predict(input=array)
                for item in results or []:
                    payload: Any = item
                    if not isinstance(payload, dict):
                        payload = getattr(item, "json", payload)
                        if callable(payload):
                            payload = payload()
                    if isinstance(payload, dict) and "res" in payload:
                        payload = payload["res"]
                    if not isinstance(payload, dict):
                        continue
                    rec_texts = payload.get("rec_texts", []) or []
                    rec_scores = payload.get("rec_scores", []) or []
                    boxes = payload.get("rec_polys", payload.get("dt_polys", [])) or []
                    for idx, text in enumerate(rec_texts):
                        if not str(text).strip():
                            continue
                        score = float(rec_scores[idx]) if idx < len(rec_scores) else None
                        if score is not None:
                            confidences.append(score)
                        bbox = None
                        if idx < len(boxes):
                            points = boxes[idx]
                            try:
                                xs = [float(point[0]) for point in points]
                                ys = [float(point[1]) for point in points]
                                bbox = (min(xs), min(ys), max(xs), max(ys))
                            except Exception:
                                bbox = None
                        words.append(OCRWord(str(text), score, bbox))
                        texts.append(str(text))
            else:
                # PaddleOCR 2.x result shape: [[box, (text, score)], ...]
                results = self._engine.ocr(array, cls=True) or []
                for page_result in results:
                    for item in page_result or []:
                        box, rec = item
                        text, score = rec
                        score = float(score)
                        points = box
                        xs = [float(point[0]) for point in points]
                        ys = [float(point[1]) for point in points]
                        bbox = (min(xs), min(ys), max(xs), max(ys))
                        words.append(OCRWord(str(text), score, bbox))
                        texts.append(str(text))
                        confidences.append(score)
        except Exception as exc:
            raise OCRUnavailableError("PaddleOCR gặp lỗi trong lúc nhận diện trang.") from exc

        return OCRResult(
            text="\n".join(texts),
            words=words,
            engine="paddleocr",
            mean_confidence=mean(confidences) if confidences else None,
            rotation_applied=self.rotation_degrees,
            flip_horizontal=self.flip_horizontal,
        )


def create_ocr_service(engine: str = "tesseract", **options: Any) -> OCRService:
    normalized = engine.strip().lower()
    if normalized == "tesseract":
        return TesseractOCRService(**options)
    if normalized == "paddleocr":
        return PaddleOCRService(**options)
    raise ValueError(f"Unsupported OCR engine: {engine}")
