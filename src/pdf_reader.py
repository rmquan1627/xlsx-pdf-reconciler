from __future__ import annotations

from io import BytesIO
from math import log1p
from pathlib import Path
from typing import Any

import fitz
from PIL import Image, ImageOps

from .models import PDFDocumentData, PDFPage, PDFTable
from .ocr_service import OCRService
from .ocr_table_extractor import OCRTableExtractor


class PDFReadError(RuntimeError):
    pass


class PDFReader:
    def __init__(
        self,
        *,
        min_native_text_chars: int = 60,
        render_dpi: int = 180,
        max_pages: int = 300,
        orientation_retry_threshold: float = 0.60,
        orientation_retry_min_improvement: float = 0.08,
        orientation_probe_dpi: int = 96,
        ocr_table_extractor: OCRTableExtractor | None = None,
    ) -> None:
        self.min_native_text_chars = min_native_text_chars
        self.render_dpi = render_dpi
        self.max_pages = max_pages
        self.orientation_retry_threshold = orientation_retry_threshold
        self.orientation_retry_min_improvement = orientation_retry_min_improvement
        self.orientation_probe_dpi = max(72, int(orientation_probe_dpi))
        self.ocr_table_extractor = ocr_table_extractor or OCRTableExtractor()

    @staticmethod
    def _orientation_score(result: Any) -> float:
        """Rank OCR orientations by readable content, not confidence alone.

        Confidence is not an accuracy probability. Combining it with recognized
        character volume helps avoid selecting an upside-down/sparse OCR result
        that happens to have a high score on only a few words.
        """
        text = str(getattr(result, "text", "") or "")
        words = getattr(result, "words", []) or []
        recognized_chars = sum(char.isalnum() for char in text)
        if not recognized_chars:
            recognized_chars = sum(
                sum(char.isalnum() for char in str(getattr(word, "text", "")))
                for word in words
            )
        confidence = getattr(result, "mean_confidence", None)
        confidence_factor = 0.35 + 0.65 * max(0.0, min(1.0, float(confidence or 0.0)))
        return log1p(recognized_chars) * confidence_factor

    @classmethod
    def _recognize_best_orientation(
        cls, image: Image.Image, ocr_service: OCRService, base_rotation: int
    ) -> tuple[Any, int, bool, dict[str, float], list[str]]:
        rotations = list(dict.fromkeys((base_rotation % 360, 0, 90, 180, 270)))
        # Four rotations plus horizontal mirroring cover the eight common
        # orientation states (vertical mirroring is mirror + 180 degrees).
        candidates = [(rotation, flip) for flip in (False, True) for rotation in rotations]
        original_rotation = getattr(ocr_service, "rotation_degrees", base_rotation)
        original_flip = getattr(ocr_service, "flip_horizontal", False)
        results: list[tuple[float, Any, int, bool]] = []
        scores: dict[str, float] = {}
        warnings: list[str] = []
        failures: list[str] = []
        try:
            for rotation, flip in candidates:
                try:
                    setattr(ocr_service, "rotation_degrees", rotation)
                    setattr(ocr_service, "flip_horizontal", flip)
                    result = ocr_service.recognize(image)
                    score = cls._orientation_score(result)
                    key = f"{rotation}:{'mirror' if flip else 'normal'}"
                    scores[key] = score
                    results.append((score, result, rotation, flip))
                except Exception as exc:
                    transform = f"{rotation}°{' + lật ngang' if flip else ''}"
                    detail = " ".join(str(exc).split())
                    failures.append(detail or type(exc).__name__)
                    warnings.append(
                        f"hướng {transform} không đọc được ({type(exc).__name__}: "
                        f"{detail[:180] or 'không có chi tiết'})."
                    )
        finally:
            if original_rotation is not None:
                setattr(ocr_service, "rotation_degrees", original_rotation)
            setattr(ocr_service, "flip_horizontal", original_flip)
        if not results:
            unique_failures = list(dict.fromkeys(failures))
            cause = unique_failures[0] if unique_failures else "không có kết quả OCR"
            if len(unique_failures) > 1:
                cause += f" (còn {len(unique_failures) - 1} lỗi kỹ thuật khác)"
            raise PDFReadError(
                f"OCR thất bại ở cả {len(candidates)} hướng xoay/lật. Nguyên nhân đầu tiên: {cause}"
            )
        best_score, best_result, best_rotation, best_flip = max(results, key=lambda item: item[0])
        return best_result, best_rotation, best_flip, scores, warnings

    @classmethod
    def _recognize_with_osd(
        cls,
        image: Image.Image,
        ocr_service: OCRService,
        *,
        base_rotation: int,
        page_override: int | None,
        mirror_retry_score: float = 4.6,
        probe_timeout_seconds: int = 8,
    ) -> tuple[Any, int, bool, list[str]]:
        """Use one cheap OSD pass, then only a small OCR fallback set if needed.

        For low-confidence OSD, try at most four non-mirrored rotations. A
        mirrored probe is attempted only if normal recognition remains sparse.
        This avoids up to eight expensive OCR subprocesses for every scan page.
        """
        original_rotation = getattr(ocr_service, "rotation_degrees", base_rotation)
        original_flip = getattr(ocr_service, "flip_horizontal", False)
        original_timeout = getattr(ocr_service, "timeout_seconds", None)
        if original_timeout is not None:
            setattr(ocr_service, "timeout_seconds", min(int(original_timeout), probe_timeout_seconds))
        warnings: list[str] = []
        failures: list[str] = []
        detection: tuple[int, float] | None = None
        detector = getattr(ocr_service, "detect_orientation", None)
        try:
            if callable(detector):
                try:
                    detection = detector(image)
                except Exception as exc:
                    detail = " ".join(str(exc).split())
                    warnings.append(
                        f"Tesseract OSD không xác định được hướng ({type(exc).__name__}: "
                        f"{detail[:160] or 'không có chi tiết'}); chuyển sang thử hướng dự phòng."
                    )

            osd_rotation: int | None = None
            osd_confidence: float | None = None
            if detection is not None:
                osd_rotation = int(detection[0]) % 360
                osd_confidence = float(detection[1])

            # A sample/user page override is authoritative when OSD is weak.
            # Otherwise compare only the OSD hypothesis, filename default, and
            # upright page (0°). Avoid exhaustive 4/8-way probing on every page.
            if page_override is not None and (osd_confidence is None or osd_confidence < 5.0):
                candidates = [page_override]
            elif osd_rotation is not None and osd_confidence is not None and osd_confidence >= 5.0:
                candidates = [osd_rotation]
            elif osd_rotation is not None:
                candidates = [
                    value for value in dict.fromkeys((osd_rotation, base_rotation, 0))
                    if value is not None
                ][:3]
            else:
                candidates = [
                    value for value in dict.fromkeys((base_rotation, (base_rotation + 180) % 360, 0))
                ][:3]

            probe_results: list[tuple[float, Any, int, bool]] = []
            for rotation in candidates:
                try:
                    setattr(ocr_service, "rotation_degrees", rotation)
                    setattr(ocr_service, "flip_horizontal", False)
                    result = ocr_service.recognize(image)
                    probe_results.append((cls._orientation_score(result), result, rotation, False))
                except Exception as exc:
                    detail = " ".join(str(exc).split())
                    failures.append(f"{type(exc).__name__}: {detail[:180]}")

            if not probe_results:
                cause = failures[0] if failures else "không có kết quả OCR"
                raise PDFReadError(
                    f"Không OCR được ở {len(candidates)} hướng dự phòng. Nguyên nhân: {cause}"
                )

            best_score, best_result, best_rotation, best_flip = max(
                probe_results, key=lambda item: item[0]
            )

            # Try a mirrored image only when the normal orientation is sparse.
            best_confidence = getattr(best_result, "mean_confidence", None)
            if best_score < mirror_retry_score or (
                best_confidence is not None and float(best_confidence) < 0.72
            ):
                try:
                    setattr(ocr_service, "rotation_degrees", best_rotation)
                    setattr(ocr_service, "flip_horizontal", True)
                    mirrored_result = ocr_service.recognize(image)
                    mirrored_score = cls._orientation_score(mirrored_result)
                    if mirrored_score > best_score + 0.05:
                        best_score, best_result = mirrored_score, mirrored_result
                        best_flip = True
                    else:
                        setattr(ocr_service, "flip_horizontal", False)
                except Exception as exc:
                    detail = " ".join(str(exc).split())
                    warnings.append(
                        f"Thử lật ngang bổ sung thất bại ({type(exc).__name__}: {detail[:140]})."
                    )
                    setattr(ocr_service, "flip_horizontal", False)

            if osd_rotation is not None:
                warnings.append(
                    f"OSD: hướng đề xuất {osd_rotation}° (confidence {osd_confidence or 0:.2f}); "
                    f"đã chọn {best_rotation}°{' + lật ngang' if best_flip else ''}."
                )
            elif failures:
                warnings.append(
                    f"Một số hướng OCR dự phòng lỗi; đã chọn {best_rotation}°"
                    f"{' + lật ngang' if best_flip else ''}."
                )

            setattr(ocr_service, "rotation_degrees", best_rotation)
            setattr(ocr_service, "flip_horizontal", best_flip)
            return best_result, best_rotation, best_flip, warnings
        finally:
            if original_rotation is not None:
                setattr(ocr_service, "rotation_degrees", original_rotation)
            setattr(ocr_service, "flip_horizontal", original_flip)
            if original_timeout is not None:
                setattr(ocr_service, "timeout_seconds", original_timeout)

    def read_pdf(
        self,
        source: str | Path | bytes | bytearray,
        *,
        file_name: str,
        ocr_service: OCRService | None = None,
        include_tables: bool = True,
        ocr_rotation_overrides: dict[int, int] | None = None,
        ocr_page_numbers: set[int] | None = None,
        auto_detect_orientation: bool = False,
    ) -> PDFDocumentData:
        if isinstance(source, (str, Path)):
            pdf_bytes = Path(source).read_bytes()
        else:
            pdf_bytes = bytes(source)
        if not pdf_bytes:
            raise PDFReadError("PDF rỗng.")

        try:
            document = fitz.open(stream=pdf_bytes, filetype="pdf")
        except Exception as exc:
            raise PDFReadError("Không thể mở PDF hoặc file bị hỏng.") from exc

        if len(document) > self.max_pages:
            page_count = len(document)
            document.close()
            raise PDFReadError(f"PDF có {page_count} trang, vượt giới hạn {self.max_pages}.")

        pages: list[PDFPage] = []
        tables: list[PDFTable] = []
        warnings: list[str] = []
        rotation_overrides = ocr_rotation_overrides or {}
        invalid_overrides = {
            page_number: rotation
            for page_number, rotation in rotation_overrides.items()
            if page_number < 1 or page_number > len(document) or rotation not in {0, 90, 180, 270}
        }
        if invalid_overrides:
            document.close()
            raise ValueError(
                "Cấu hình xoay trang không hợp lệ (trang/góc): "
                + ", ".join(f"{page}:{angle}" for page, angle in sorted(invalid_overrides.items()))
            )
        invalid_ocr_pages = {
            page_number for page_number in (ocr_page_numbers or set())
            if page_number < 1 or page_number > len(document)
        }
        if invalid_ocr_pages:
            document.close()
            raise ValueError(
                "Danh sách trang OCR không hợp lệ: "
                + ", ".join(str(page) for page in sorted(invalid_ocr_pages))
            )
        for page_index, page in enumerate(document):
            page_number = page_index + 1
            native_text = (page.get_text("text") or "").strip()
            if len(native_text) >= self.min_native_text_chars:
                pages.append(
                    PDFPage(
                        file_name=file_name,
                        page_number=page_number,
                        text=native_text,
                        extraction_method="native_text",
                        native_text_chars=len(native_text),
                    )
                )
                continue

            if ocr_page_numbers is not None and page_number not in ocr_page_numbers:
                pages.append(
                    PDFPage(
                        file_name=file_name,
                        page_number=page_number,
                        text=native_text,
                        extraction_method="no_text",
                        native_text_chars=len(native_text),
                        error="Trang scan được bỏ qua có chủ đích trong lượt OCR giới hạn trang.",
                    )
                )
                continue

            if ocr_service is None:
                pages.append(
                    PDFPage(
                        file_name=file_name,
                        page_number=page_number,
                        text=native_text,
                        extraction_method="no_text",
                        native_text_chars=len(native_text),
                        error="Trang scan/ít text nhưng chưa cấu hình OCR engine.",
                    )
                )
                continue

            configured_rotation = getattr(ocr_service, "rotation_degrees", None)
            configured_flip = getattr(ocr_service, "flip_horizontal", False)
            try:
                scale = self.render_dpi / 72.0
                pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                image = Image.open(BytesIO(pixmap.tobytes("png"))).convert("RGB")
                base_rotation = rotation_overrides.get(page_number, configured_rotation)
                if configured_rotation is not None and base_rotation is not None:
                    setattr(ocr_service, "rotation_degrees", base_rotation)
                orientation_retried = False
                if auto_detect_orientation and base_rotation is not None:
                    probe_dpi = min(self.render_dpi, self.orientation_probe_dpi)
                    if probe_dpi < self.render_dpi:
                        probe_scale = probe_dpi / 72.0
                        probe_pixmap = page.get_pixmap(
                            matrix=fitz.Matrix(probe_scale, probe_scale), alpha=False
                        )
                        probe_image = Image.open(BytesIO(probe_pixmap.tobytes("png"))).convert("RGB")
                    else:
                        probe_image = image

                    page_override = rotation_overrides.get(page_number)
                    if callable(getattr(ocr_service, "detect_orientation", None)):
                        _, selected_rotation, selected_flip, orientation_warnings = (
                            self._recognize_with_osd(
                                probe_image,
                                ocr_service,
                                base_rotation=int(base_rotation),
                                page_override=page_override,
                            )
                        )
                    else:
                        _, selected_rotation, selected_flip, _, orientation_warnings = (
                            self._recognize_best_orientation(probe_image, ocr_service, int(base_rotation))
                        )
                    warnings.extend(
                        f"Trang {page_number}: {message}" for message in orientation_warnings
                    )
                    orientation_retried = (
                        selected_rotation != int(base_rotation) or selected_flip != configured_flip
                    )
                    setattr(ocr_service, "rotation_degrees", selected_rotation)
                    setattr(ocr_service, "flip_horizontal", selected_flip)
                    try:
                        result = ocr_service.recognize(image)
                    except Exception as final_exc:
                        raise PDFReadError(
                            f"Đã chọn được hướng {selected_rotation}°"
                            f"{' + lật ngang' if selected_flip else ''} bằng ảnh thử {probe_dpi} DPI, "
                            f"nhưng OCR ở {self.render_dpi} DPI thất bại: "
                            f"{type(final_exc).__name__}: {str(final_exc)[:220]}"
                        ) from final_exc
                    if orientation_retried:
                        flip_text = " và lật ngang" if selected_flip else ""
                        warnings.append(
                            f"Trang {page_number}: tự chọn góc xoay {selected_rotation}°{flip_text} "
                            f"(probe {probe_dpi} DPI, OCR chính {self.render_dpi} DPI)."
                        )
                else:
                    result = ocr_service.recognize(image)
                    # Backward-compatible fast path: retry only the opposite 180°
                    # orientation when the first OCR confidence is weak.
                    if (
                        base_rotation is not None
                        and result.mean_confidence is not None
                        and result.mean_confidence < self.orientation_retry_threshold
                    ):
                        alternate_rotation = (int(base_rotation) + 180) % 360
                        try:
                            setattr(ocr_service, "rotation_degrees", alternate_rotation)
                            alternate_result = ocr_service.recognize(image)
                        except Exception as retry_exc:
                            warnings.append(
                                f"Trang {page_number}: thử lại OCR ở hướng {alternate_rotation}° "
                                f"thất bại ({type(retry_exc).__name__}); giữ kết quả hướng "
                                f"{base_rotation}°."
                            )
                            alternate_result = None
                        finally:
                            setattr(ocr_service, "rotation_degrees", base_rotation)
                        if alternate_result is not None and (
                            alternate_result.mean_confidence is not None
                            and alternate_result.mean_confidence
                            >= result.mean_confidence + self.orientation_retry_min_improvement
                        ):
                            result = alternate_result
                            orientation_retried = True
                            warnings.append(
                                f"Trang {page_number}: OCR chọn hướng xoay {result.rotation_applied}° "
                                "sau khi thử lại hướng đối diện 180° do confidence ban đầu thấp."
                            )

                pages.append(
                    PDFPage(
                        file_name=file_name,
                        page_number=page_number,
                        text=result.text,
                        extraction_method="ocr",
                        native_text_chars=len(native_text),
                        ocr_engine=result.engine,
                        ocr_confidence=result.mean_confidence,
                        ocr_words=result.words,
                        ocr_rotation_degrees=result.rotation_applied,
                        ocr_orientation_retried=orientation_retried,
                        ocr_flip_horizontal=result.flip_horizontal,
                    )
                )

                if include_tables:
                    rotated_image = ImageOps.exif_transpose(image).convert("RGB")
                    if result.flip_horizontal:
                        rotated_image = ImageOps.mirror(rotated_image)
                    if result.rotation_applied:
                        rotated_image = rotated_image.rotate(result.rotation_applied, expand=True)
                    try:
                        tables.extend(
                            self.ocr_table_extractor.extract(
                                rotated_image,
                                result.words,
                                file_name=file_name,
                                page_number=page_number,
                                engine=result.engine,
                                rotation_degrees=result.rotation_applied,
                                flip_horizontal=result.flip_horizontal,
                            )
                        )
                    except Exception as table_exc:
                        warnings.append(
                            f"Trang {page_number}: OCR có text nhưng dựng bảng thất bại "
                            f"({type(table_exc).__name__}); giữ bằng chứng cấp trang."
                        )
                if configured_rotation is not None:
                    setattr(ocr_service, "rotation_degrees", configured_rotation)
                setattr(ocr_service, "flip_horizontal", configured_flip)
            except Exception as exc:
                if configured_rotation is not None:
                    setattr(ocr_service, "rotation_degrees", configured_rotation)
                setattr(ocr_service, "flip_horizontal", configured_flip)
                detail = " ".join(str(exc).split())
                warning = f"Trang {page_number}: OCR thất bại ({type(exc).__name__}): {detail[:320]}"
                warnings.append(warning)
                pages.append(
                    PDFPage(
                        file_name=file_name,
                        page_number=page_number,
                        text=native_text,
                        extraction_method="ocr_error",
                        native_text_chars=len(native_text),
                        error=warning,
                    )
                )

        if include_tables:
            try:
                import pdfplumber

                with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
                    for page_index, pdf_page in enumerate(pdf.pages):
                        if page_index >= len(pages) or pages[page_index].extraction_method != "native_text":
                            continue
                        try:
                            extracted = pdf_page.extract_tables() or []
                            for table_index, table in enumerate(extracted):
                                cleaned = [
                                    [None if cell is None else str(cell).strip() for cell in row]
                                    for row in table
                                ]
                                if cleaned and any(any(cell for cell in row) for row in cleaned):
                                    tables.append(
                                        PDFTable(
                                            file_name=file_name,
                                            page_number=page_index + 1,
                                            table_index=table_index,
                                            rows=cleaned,
                                        )
                                    )
                        except Exception as exc:
                            warnings.append(
                                f"Trang {page_index + 1}: không trích xuất được bảng ({type(exc).__name__})."
                            )
            except ImportError:
                warnings.append("Chưa cài pdfplumber; bỏ qua trích xuất bảng.")
            except Exception as exc:
                warnings.append(f"Không thể chạy pdfplumber ({type(exc).__name__}).")

        page_count = len(document)
        document.close()
        return PDFDocumentData(
            file_name=file_name,
            page_count=page_count,
            pages=pages,
            tables=tables,
            warnings=warnings,
        )
