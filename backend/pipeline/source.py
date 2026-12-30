"""Video source abstractions separating frame decoding from inference."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from backend.pipeline.probe import extract_frame_pts_ms


@dataclass(slots=True)
class FramePacket:
    """Single decoded video frame with monotonic presentation timestamp in ms."""

    frame: np.ndarray
    frame_index: int
    timestamp_ms: int


class VideoSource(ABC):
    """Abstract video frame source (supports file now, RTSP placeholder for MVP 4)."""

    @abstractmethod
    def __iter__(self) -> Iterator[FramePacket]:
        """Yield decoded frames sequentially."""


class RTSPVideoSource(VideoSource):
    """Placeholder source adapter reserved for real-time RTSP streams in MVP 4."""

    def __init__(self, rtsp_url: str) -> None:
        self.rtsp_url = rtsp_url

    def __iter__(self) -> Iterator[FramePacket]:
        raise NotImplementedError(
            "RTSPVideoSource is reserved for MVP 4 and is not enabled in MVP 1."
        )


class FileVideoSource(VideoSource):
    """Sequential MP4 file reader combining OpenCV decoding with ffprobe PTS timebase."""

    def __init__(
        self,
        path: Path,
        duration_ms: int,
        fps: float,
        pts_table_ms: list[int] | None = None,
    ) -> None:
        self.path = path
        self.duration_ms = max(1, duration_ms)
        self.fps = fps if fps > 0 else 30.0
        self._pts_table_ms = (
            pts_table_ms if pts_table_ms is not None else extract_frame_pts_ms(path)
        )

    def __iter__(self) -> Iterator[FramePacket]:
        cap = cv2.VideoCapture(str(self.path))
        if not cap.isOpened():
            raise RuntimeError(f"Không mở được file video bằng OpenCV: {self.path}")

        frame_index = 0
        last_ts = 0
        try:
            while True:
                ok, frame = cap.read()
                if not ok or frame is None:
                    break

                if frame_index < len(self._pts_table_ms):
                    ts_ms = self._pts_table_ms[frame_index]
                else:
                    pos_msec = cap.get(cv2.CAP_PROP_POS_MSEC)
                    if pos_msec and pos_msec > 0:
                        ts_ms = int(round(pos_msec))
                    else:
                        ts_ms = int(round((frame_index / self.fps) * 1000.0))

                ts_ms = max(last_ts, min(ts_ms, self.duration_ms))
                last_ts = ts_ms

                yield FramePacket(frame=frame, frame_index=frame_index, timestamp_ms=ts_ms)
                frame_index += 1
        finally:
            cap.release()
