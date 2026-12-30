"""Buffered observation persistence and track summary aggregation."""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass, field

from sqlmodel import Session

from backend.db.models import Observation, Track
from backend.pipeline.detector_tracker import NormalizedDetection


@dataclass
class _TrackAccumulator:
    track_id: str
    tracker_local_id: int
    first_seen_ms: int
    last_seen_ms: int
    num_observations: int = 0
    conf_sum: float = 0.0
    class_counts: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    class_conf_sums: dict[str, float] = field(default_factory=lambda: defaultdict(float))
    persisted: bool = False

    def add(self, det: NormalizedDetection) -> None:
        self.first_seen_ms = min(self.first_seen_ms, det.timestamp_ms)
        self.last_seen_ms = max(self.last_seen_ms, det.timestamp_ms)
        self.num_observations += 1
        self.conf_sum += det.confidence
        self.class_counts[det.class_name] += 1
        self.class_conf_sums[det.class_name] += det.confidence

    def dominant_class(self) -> str:
        # Majority vote; break ties by highest mean confidence, then lexicographically
        return max(
            self.class_counts.keys(),
            key=lambda cls: (
                self.class_counts[cls],
                self.class_conf_sums[cls] / max(1, self.class_counts[cls]),
                cls,
            ),
        )

    def avg_confidence(self) -> float:
        if self.num_observations <= 0:
            return 0.0
        return round(self.conf_sum / self.num_observations, 4)


class ObservationWriter:
    """Buffers frame detections and writes Track + Observation rows in batches."""

    def __init__(
        self,
        session: Session,
        run_id: str,
        video_id: str,
        batch_size: int = 500,
    ) -> None:
        self.session = session
        self.run_id = run_id
        self.video_id = video_id
        self.batch_size = max(1, batch_size)
        self._accumulators: dict[int, _TrackAccumulator] = {}
        self._pending_observations: list[Observation] = []
        self._seen_track_frames: set[tuple[str, int]] = set()

    def add_detection(self, det: NormalizedDetection) -> None:
        """Register a tracked detection into its track accumulator and observation buffer."""
        if det.tracker_local_id is None:
            return

        acc = self._accumulators.get(det.tracker_local_id)
        if acc is None:
            acc = _TrackAccumulator(
                track_id=str(uuid.uuid4()),
                tracker_local_id=det.tracker_local_id,
                first_seen_ms=det.timestamp_ms,
                last_seen_ms=det.timestamp_ms,
            )
            self._accumulators[det.tracker_local_id] = acc

        key = (acc.track_id, det.frame_index)
        if key in self._seen_track_frames:
            return
        self._seen_track_frames.add(key)

        acc.add(det)
        self._pending_observations.append(
            Observation(
                track_id=acc.track_id,
                frame_index=det.frame_index,
                timestamp_ms=det.timestamp_ms,
                x1=det.x1,
                y1=det.y1,
                x2=det.x2,
                y2=det.y2,
                confidence=det.confidence,
            )
        )

    def flush_if_needed(self) -> None:
        """Flush buffered observations if buffer reaches batch_size."""
        if len(self._pending_observations) >= self.batch_size:
            self.flush()

    def flush(self) -> None:
        """Persist any unpersisted tracks and buffered observations."""
        new_tracks: list[Track] = []
        for acc in self._accumulators.values():
            if not acc.persisted:
                new_tracks.append(
                    Track(
                        id=acc.track_id,
                        processing_run_id=self.run_id,
                        video_id=self.video_id,
                        tracker_local_id=acc.tracker_local_id,
                        class_name=acc.dominant_class(),
                        first_seen_ms=acc.first_seen_ms,
                        last_seen_ms=acc.last_seen_ms,
                        num_observations=acc.num_observations,
                        avg_confidence=acc.avg_confidence(),
                    )
                )
                acc.persisted = True

        if not new_tracks and not self._pending_observations:
            return

        if new_tracks:
            self.session.add_all(new_tracks)
            self.session.flush()
        if self._pending_observations:
            self.session.add_all(self._pending_observations)
            self._pending_observations.clear()
        self.session.commit()

    def finalize(self) -> int:
        """Flush remaining data and update final track summaries. Returns track count."""
        self.flush()
        for acc in self._accumulators.values():
            track_row = self.session.get(Track, acc.track_id)
            if track_row is not None:
                track_row.class_name = acc.dominant_class()
                track_row.first_seen_ms = acc.first_seen_ms
                track_row.last_seen_ms = acc.last_seen_ms
                track_row.num_observations = acc.num_observations
                track_row.avg_confidence = acc.avg_confidence()
                self.session.add(track_row)
        self.session.commit()
        return len(self._accumulators)
