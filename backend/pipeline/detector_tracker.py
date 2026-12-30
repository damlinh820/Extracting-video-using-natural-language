"""Ultralytics YOLO + ByteTrack detector/tracker adapter with strict state isolation."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np


@dataclass(slots=True)
class NormalizedDetection:
    """Validated bounding box detection with optional ByteTrack local ID."""

    frame_index: int
    timestamp_ms: int
    tracker_local_id: int | None
    class_name: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float


def normalize_bbox(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    width: int,
    height: int,
) -> tuple[float, float, float, float] | None:
    """Clamp bbox coordinates to frame bounds and discard invalid/NaN/degenerate boxes."""
    vals = (x1, y1, x2, y2)
    if any(not math.isfinite(v) for v in vals):
        return None
    if width <= 0 or height <= 0:
        return None
    cx1 = max(0.0, min(float(width), float(x1)))
    cy1 = max(0.0, min(float(height), float(y1)))
    cx2 = max(0.0, min(float(width), float(x2)))
    cy2 = max(0.0, min(float(height), float(y2)))
    if cx2 <= cx1 or cy2 <= cy1:
        return None
    return (cx1, cy1, cx2, cy2)


def resolve_device(requested: str) -> str:
    """Resolve 'auto' to 'cuda:0' when PyTorch CUDA is available, else 'cpu'."""
    req = (requested or "auto").strip().lower()
    if req != "auto":
        return req
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda:0"
    except Exception:
        pass
    return "cpu"


class DetectorTracker(ABC):
    """Abstract detector + tracker interface instantiated per processing run."""

    model_version: str | None = None

    @abstractmethod
    def track_frame(
        self, frame: np.ndarray, frame_index: int, timestamp_ms: int
    ) -> list[NormalizedDetection]:
        """Run detection and tracking on a single frame."""

    @abstractmethod
    def reset(self) -> None:
        """Reset any internal tracker state."""


class UltralyticsDetectorTracker(DetectorTracker):
    """Ultralytics YOLO + ByteTrack wrapper keeping isolated model/tracker state per run."""

    def __init__(
        self,
        model_path: str | Path,
        tracker_config: str = "bytetrack.yaml",
        conf: float = 0.25,
        device: str = "auto",
        allowed_classes: list[str] | None = None,
    ) -> None:
        import ultralytics
        from ultralytics import YOLO

        self.model_path = Path(model_path)
        self.tracker_config = tracker_config
        self.conf = conf
        self.device = resolve_device(device)
        self.allowed_classes = set(allowed_classes) if allowed_classes else None
        self.model_version = getattr(ultralytics, "__version__", None)
        self._model = YOLO(str(self.model_path))

    def reset(self) -> None:
        """Re-initialize predictor/tracker state cleanly."""
        if hasattr(self._model, "predictor") and self._model.predictor is not None:
            self._model.predictor.trackers = []

    def track_frame(
        self, frame: np.ndarray, frame_index: int, timestamp_ms: int
    ) -> list[NormalizedDetection]:
        if frame is None or frame.size == 0:
            return []
        height, width = frame.shape[:2]
        results = self._model.track(
            frame,
            persist=True,
            tracker=self.tracker_config,
            conf=self.conf,
            device=self.device,
            verbose=False,
        )
        if not results:
            return []

        result: Any = results[0]
        boxes = getattr(result, "boxes", None)
        if boxes is None or len(boxes) == 0:
            return []

        names: dict[int, str] = getattr(result, "names", None) or getattr(
            self._model, "names", {}
        )
        xyxy_arr = boxes.xyxy.cpu().numpy()
        cls_arr = boxes.cls.cpu().numpy()
        conf_arr = boxes.conf.cpu().numpy()
        id_arr = boxes.id.cpu().numpy() if boxes.id is not None else None

        detections: list[NormalizedDetection] = []
        for idx in range(len(xyxy_arr)):
            conf_val = float(conf_arr[idx])
            if not math.isfinite(conf_val):
                continue
            cls_idx = int(cls_arr[idx])
            class_name = str(names.get(cls_idx, str(cls_idx)))
            if self.allowed_classes is not None and class_name not in self.allowed_classes:
                continue

            norm_box = normalize_bbox(
                float(xyxy_arr[idx][0]),
                float(xyxy_arr[idx][1]),
                float(xyxy_arr[idx][2]),
                float(xyxy_arr[idx][3]),
                width=width,
                height=height,
            )
            if norm_box is None:
                continue

            tracker_local_id: int | None = None
            if id_arr is not None:
                raw_id = float(id_arr[idx])
                if math.isfinite(raw_id):
                    tracker_local_id = int(raw_id)

            detections.append(
                NormalizedDetection(
                    frame_index=frame_index,
                    timestamp_ms=timestamp_ms,
                    tracker_local_id=tracker_local_id,
                    class_name=class_name,
                    confidence=round(conf_val, 4),
                    x1=round(norm_box[0], 2),
                    y1=round(norm_box[1], 2),
                    x2=round(norm_box[2], 2),
                    y2=round(norm_box[3], 2),
                )
            )
        return detections
