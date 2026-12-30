"""Optional diagnostic video renderer drawing bounding boxes and track IDs."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from backend.pipeline.detector_tracker import NormalizedDetection


class AnnotatedVideoRenderer:
    """Writes an annotated MP4 file when debug rendering is explicitly enabled."""

    def __init__(self, output_path: Path, fps: float, width: int, height: int) -> None:
        self.output_path = output_path
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self._writer = cv2.VideoWriter(
            str(self.output_path),
            fourcc,
            fps if fps > 0 else 15.0,
            (width, height),
        )
        if not self._writer.isOpened():
            raise RuntimeError(f"Cannot open VideoWriter at {self.output_path}")

    def write_frame(
        self,
        frame: np.ndarray,
        detections: list[NormalizedDetection],
        timestamp_ms: int,
    ) -> None:
        canvas = frame.copy()
        for det in detections:
            p1 = (int(round(det.x1)), int(round(det.y1)))
            p2 = (int(round(det.x2)), int(round(det.y2)))
            color = (34, 197, 94) if det.tracker_local_id is not None else (59, 130, 246)
            cv2.rectangle(canvas, p1, p2, color, 2)
            label = (
                f"#{det.tracker_local_id} {det.class_name} {det.confidence:.2f}"
                if det.tracker_local_id is not None
                else f"{det.class_name} {det.confidence:.2f}"
            )
            cv2.putText(
                canvas,
                label,
                (p1[0], max(18, p1[1] - 6)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                2,
                cv2.LINE_AA,
            )
        cv2.putText(
            canvas,
            f"{timestamp_ms} ms",
            (10, 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )
        self._writer.write(canvas)

    def close(self) -> None:
        self._writer.release()
