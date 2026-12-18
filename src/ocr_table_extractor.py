from __future__ import annotations

from dataclasses import dataclass
from statistics import mean, median
from typing import Iterable

import numpy as np
from PIL import Image

from .models import OCRWord, PDFTable


@dataclass(frozen=True)
class OCRTableGrid:
    x_lines: tuple[float, ...]
    y_lines: tuple[float, ...]

    @property
    def column_count(self) -> int:
        return max(0, len(self.x_lines) - 1)

    @property
    def row_count(self) -> int:
        return max(0, len(self.y_lines) - 1)

    @property
    def signature(self) -> tuple[float, ...]:
        width = self.x_lines[-1] - self.x_lines[0]
        if width <= 0:
            return ()
        return tuple(round((x - self.x_lines[0]) / width, 3) for x in self.x_lines)


class OCRTableExtractor:
    """Conservative grid-based OCR table reconstruction.

    It detects printed horizontal/vertical rules and assigns OCR word boxes to
    cells. It does not invent cell boundaries where a grid cannot be detected.
    Returned cell boxes are in pixels of the rotated OCR image, not PDF points.
    """

    def __init__(
        self,
        *,
        min_rows: int = 3,
        min_columns: int = 3,
        horizontal_projection_ratio: float = 0.20,
        vertical_projection_ratio: float = 0.10,
    ) -> None:
        self.min_rows = min_rows
        self.min_columns = min_columns
        self.horizontal_projection_ratio = horizontal_projection_ratio
        self.vertical_projection_ratio = vertical_projection_ratio

    @staticmethod
    def _cluster_positions(indices: np.ndarray, *, max_gap: int = 4) -> list[float]:
        if indices.size == 0:
            return []
        groups: list[list[int]] = [[int(indices[0])]]
        for raw_index in indices[1:]:
            index = int(raw_index)
            if index - groups[-1][-1] <= max_gap:
                groups[-1].append(index)
            else:
                groups.append([index])
        return [float(sum(group) / len(group)) for group in groups]

    @staticmethod
    def _largest_horizontal_band(lines: list[float]) -> list[float]:
        if len(lines) < 3:
            return []
        gaps = [b - a for a, b in zip(lines, lines[1:]) if b > a]
        typical_gap = median(gaps) if gaps else 0
        split_gap = max(100.0, typical_gap * 2.0)
        bands: list[list[float]] = [[lines[0]]]
        for line in lines[1:]:
            if line - bands[-1][-1] > split_gap:
                bands.append([line])
            else:
                bands[-1].append(line)
        valid = [band for band in bands if len(band) >= 3]
        if not valid:
            return []
        # Prefer the largest table grid, then the one with the greatest vertical span.
        return max(valid, key=lambda band: (len(band), band[-1] - band[0]))

    def detect_grid(self, image: Image.Image) -> OCRTableGrid | None:
        try:
            import cv2
        except ImportError:
            return None

        gray = np.asarray(image.convert("L"))
        height, width = gray.shape[:2]
        if min(height, width) < 250:
            return None

        # At higher render DPI, a single printed rule can be detected as two
        # nearby horizontal/vertical bands (for example because of scan noise
        # or a double rule). A fixed 4-pixel cluster gap made the same PDF page
        # pass at 120 DPI but fail at 150/180 DPI. Scale the tolerance with the
        # raster while keeping it far below a normal table row/column spacing.
        position_gap = max(4, int(round(min(height, width) * 0.006)))

        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        horizontal_kernel = cv2.getStructuringElement(
            cv2.MORPH_RECT, (max(20, width // 50), 1)
        )
        vertical_kernel = cv2.getStructuringElement(
            cv2.MORPH_RECT, (1, max(20, height // 40))
        )
        horizontal = cv2.morphologyEx(binary, cv2.MORPH_OPEN, horizontal_kernel)
        vertical = cv2.morphologyEx(binary, cv2.MORPH_OPEN, vertical_kernel)

        horizontal_projection = (horizontal > 0).sum(axis=1)
        horizontal_candidates = np.where(
            horizontal_projection >= width * self.horizontal_projection_ratio
        )[0]
        y_lines = self._largest_horizontal_band(
            self._cluster_positions(horizontal_candidates, max_gap=position_gap)
        )
        if len(y_lines) < self.min_rows + 1:
            return None

        y0, y1 = int(round(y_lines[0])), int(round(y_lines[-1]))
        vertical_region = vertical[max(0, y0) : min(height, y1 + 1), :]
        if vertical_region.size == 0:
            return None
        vertical_projection = (vertical_region > 0).sum(axis=0)
        vertical_candidates = np.where(
            vertical_projection >= (y1 - y0) * self.vertical_projection_ratio
        )[0]
        x_lines = self._cluster_positions(vertical_candidates, max_gap=position_gap)
        if len(x_lines) < self.min_columns + 1:
            return None

        # Keep boundaries that genuinely span the selected row band.
        x_lines = [
            x for x in x_lines
            if vertical_projection[min(width - 1, max(0, int(round(x))))]
            >= (y1 - y0) * self.vertical_projection_ratio
        ]
        if len(x_lines) < self.min_columns + 1:
            return None

        if any(b - a < 8 for a, b in zip(x_lines, x_lines[1:])):
            return None
        if any(b - a < 8 for a, b in zip(y_lines, y_lines[1:])):
            return None
        if len(x_lines) > 20 or len(y_lines) > 150:
            return None

        return OCRTableGrid(tuple(x_lines), tuple(y_lines))

    @staticmethod
    def _cell_text(words: Iterable[OCRWord]) -> tuple[str, float | None, tuple[float, float, float, float] | None]:
        word_list = list(words)
        if not word_list:
            return "", None, None

        boxed = [word for word in word_list if word.bbox is not None]
        unboxed = [word for word in word_list if word.bbox is None]
        if boxed:
            heights = [max(1.0, word.bbox[3] - word.bbox[1]) for word in boxed]
            line_tolerance = max(3.0, median(heights) * 0.55)
            lines: list[list[OCRWord]] = []
            line_centers: list[float] = []

            # Tesseract may give words on one visual text line slightly different
            # y-centres. Sorting all words strictly by y can scramble the reading
            # order (e.g. a lower baseline word is emitted before the word to its
            # left). Cluster words into visual lines first, then order each line
            # left-to-right.
            for word in sorted(boxed, key=lambda item: ((item.bbox[1] + item.bbox[3]) / 2, item.bbox[0])):
                center_y = (word.bbox[1] + word.bbox[3]) / 2
                best_line = None
                best_distance = None
                for index, center in enumerate(line_centers):
                    distance = abs(center_y - center)
                    if distance <= line_tolerance and (best_distance is None or distance < best_distance):
                        best_line = index
                        best_distance = distance
                if best_line is None:
                    lines.append([word])
                    line_centers.append(center_y)
                else:
                    lines[best_line].append(word)
                    line_centers[best_line] = sum(
                        (item.bbox[1] + item.bbox[3]) / 2 for item in lines[best_line]
                    ) / len(lines[best_line])

            ordered = [
                word
                for line in sorted(zip(line_centers, lines), key=lambda item: item[0])
                for word in sorted(line[1], key=lambda item: item.bbox[0])
            ]
            # OCR providers without boxes are rare; preserve their given order at
            # the end rather than silently dropping recognized text.
            ordered.extend(unboxed)
        else:
            ordered = word_list

        text = " ".join(word.text.strip() for word in ordered if word.text.strip())
        confidences = [word.confidence for word in word_list if word.confidence is not None]
        boxes = [word.bbox for word in word_list if word.bbox is not None]
        bbox = None
        if boxes:
            bbox = (
                min(box[0] for box in boxes),
                min(box[1] for box in boxes),
                max(box[2] for box in boxes),
                max(box[3] for box in boxes),
            )
        return text, mean(confidences) if confidences else None, bbox

    def extract(
        self,
        image: Image.Image,
        words: list[OCRWord],
        *,
        file_name: str,
        page_number: int,
        engine: str,
        rotation_degrees: int,
        flip_horizontal: bool = False,
    ) -> list[PDFTable]:
        grid = self.detect_grid(image)
        if grid is None:
            return []

        row_values: list[list[str | None]] = []
        row_confidences: list[list[float | None]] = []
        row_bboxes: list[list[tuple[float, float, float, float] | None]] = []
        assigned: list[list[list[OCRWord]]] = [
            [[] for _ in range(grid.column_count)] for _ in range(grid.row_count)
        ]

        for word in words:
            if not word.bbox:
                continue
            x0, y0, x1, y1 = word.bbox
            center_x = (x0 + x1) / 2
            center_y = (y0 + y1) / 2
            row_index = next(
                (i for i, (top, bottom) in enumerate(zip(grid.y_lines, grid.y_lines[1:]))
                 if top < center_y < bottom),
                None,
            )
            column_index = next(
                (i for i, (left, right) in enumerate(zip(grid.x_lines, grid.x_lines[1:]))
                 if left < center_x < right),
                None,
            )
            if row_index is not None and column_index is not None:
                assigned[row_index][column_index].append(word)

        for cell_row in assigned:
            values: list[str | None] = []
            confidences: list[float | None] = []
            bboxes: list[tuple[float, float, float, float] | None] = []
            for cell_words in cell_row:
                text, confidence, bbox = self._cell_text(cell_words)
                values.append(text or None)
                confidences.append(confidence)
                bboxes.append(bbox)
            row_values.append(values)
            row_confidences.append(confidences)
            row_bboxes.append(bboxes)

        nonempty_rows = sum(any(cell for cell in row) for row in row_values)
        if nonempty_rows < self.min_rows:
            return []

        return [
            PDFTable(
                file_name=file_name,
                page_number=page_number,
                table_index=0,
                rows=row_values,
                extraction_method="ocr_grid",
                engine=engine,
                cell_confidences=row_confidences,
                cell_bboxes=row_bboxes,
                grid_signature=grid.signature,
                rotation_degrees=rotation_degrees,
                flip_horizontal=flip_horizontal,
            )
        ]
