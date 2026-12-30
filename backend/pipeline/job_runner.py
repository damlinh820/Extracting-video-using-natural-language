"""Single-worker durable job runner with startup recovery and isolated run state."""

from __future__ import annotations

import json
import logging
import queue
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.engine import Engine
from sqlmodel import Session, delete, select

from backend.core.security import safe_resolve_under
from backend.core.settings import Settings
from backend.db.models import Observation, ProcessingRun, Track, Video
from backend.pipeline.detector_tracker import (
    DetectorTracker,
    UltralyticsDetectorTracker,
)
from backend.pipeline.observation_writer import ObservationWriter
from backend.pipeline.renderer import AnnotatedVideoRenderer
from backend.pipeline.source import FileVideoSource

logger = logging.getLogger(__name__)


def utc_now_iso() -> str:
    """Return ISO-8601 UTC timestamp string."""
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def default_detector_factory(settings: Settings, config: dict[str, Any]) -> DetectorTracker:
    """Create a fresh UltralyticsDetectorTracker instance for a single run."""
    model_path = settings.resolved_model_path
    model_arg: str | Path = model_path if model_path.exists() else Path(settings.model_path).name
    return UltralyticsDetectorTracker(
        model_path=model_arg,
        tracker_config=str(config.get("tracker_config", settings.tracker_config)),
        conf=float(config.get("conf", settings.conf_threshold)),
        device=str(config.get("device", settings.device)),
        allowed_classes=config.get("allowed_classes", settings.allowed_classes),
    )


class SingleWorkerJobRunner:
    """Sequential single-worker background queue for MVP 1 video processing."""

    def __init__(
        self,
        engine: Engine,
        settings: Settings,
        detector_factory: Callable[[Settings, dict[str, Any]], DetectorTracker] | None = None,
    ) -> None:
        self.engine = engine
        self.settings = settings
        self.detector_factory = detector_factory or default_detector_factory
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._active_run_id: str | None = None
        self._lock = threading.Lock()

    @property
    def active_run_id(self) -> str | None:
        with self._lock:
            return self._active_run_id

    def recover_interrupted_runs(self) -> int:
        """Mark any queued/processing runs left over from a prior server crash as failed."""
        with Session(self.engine) as session:
            stmt = select(ProcessingRun).where(
                ProcessingRun.status.in_(["queued", "processing"])  # type: ignore[attr-defined]
            )
            stale_runs = list(session.exec(stmt).all())
            for run in stale_runs:
                run.status = "failed"
                run.completed_at_utc = utc_now_iso()
                run.error_message = "Interrupted by server restart"
                session.add(run)
                self._cleanup_partial_run_tracks(session, run.id)
            if stale_runs:
                session.commit()
            return len(stale_runs)

    def start(self) -> None:
        """Recover interrupted jobs and start the background worker thread."""
        if self._thread is not None and self._thread.is_alive():
            return
        recovered = self.recover_interrupted_runs()
        if recovered:
            logger.warning("Recovered %d interrupted processing runs on startup.", recovered)
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._worker_loop,
            name="mvp1-job-worker",
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout_sec: float = 10.0) -> None:
        """Signal the worker thread to stop and wait briefly for shutdown."""
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._queue.put(None)
            self._thread.join(timeout=timeout_sec)

    def enqueue(self, run_id: str) -> None:
        """Enqueue a ProcessingRun ID for sequential execution."""
        self._queue.put(run_id)

    def _worker_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                run_id = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if run_id is None:
                self._queue.task_done()
                break
            try:
                with self._lock:
                    self._active_run_id = run_id
                self._execute_run(run_id)
            except Exception:
                logger.exception("Unhandled error executing run %s", run_id)
            finally:
                with self._lock:
                    self._active_run_id = None
                self._queue.task_done()

    @staticmethod
    def _cleanup_partial_run_tracks(session: Session, run_id: str) -> None:
        track_ids = list(
            session.exec(select(Track.id).where(Track.processing_run_id == run_id)).all()
        )
        if track_ids:
            session.exec(delete(Observation).where(Observation.track_id.in_(track_ids)))  # type: ignore[attr-defined]
            session.exec(delete(Track).where(Track.processing_run_id == run_id))

    def _execute_run(self, run_id: str) -> None:
        renderer: AnnotatedVideoRenderer | None = None
        try:
            with Session(self.engine) as session:
                run = session.get(ProcessingRun, run_id)
                if run is None:
                    logger.warning("Run %s not found; skipping.", run_id)
                    return
                if run.status != "queued":
                    logger.info("Run %s status is %s; skipping.", run_id, run.status)
                    return

                video = session.get(Video, run.video_id)
                if video is None:
                    run.status = "failed"
                    run.completed_at_utc = utc_now_iso()
                    run.error_message = "Associated video record not found."
                    session.add(run)
                    session.commit()
                    return

                run.status = "processing"
                run.started_at_utc = utc_now_iso()
                run.progress_frames = 0
                session.add(run)
                session.commit()

                cfg = json.loads(run.config_json or "{}")
                video_path = safe_resolve_under(self.settings.project_root, video.stored_path)
                frame_stride = max(1, int(cfg.get("frame_stride", 1)))
                render_annotated = bool(cfg.get("render_annotated", False))

                detector = self.detector_factory(self.settings, cfg)
                detector.reset()

                if render_annotated:
                    out_rel = Path("data") / "outputs" / f"{run.id}_annotated.mp4"
                    out_abs = safe_resolve_under(self.settings.project_root, out_rel)
                    renderer = AnnotatedVideoRenderer(
                        output_path=out_abs,
                        fps=video.fps,
                        width=video.width,
                        height=video.height,
                    )
                    annotated_rel_str: str | None = out_rel.as_posix()
                else:
                    annotated_rel_str = None

                writer = ObservationWriter(
                    session=session,
                    run_id=run.id,
                    video_id=video.id,
                    batch_size=self.settings.batch_insert_size,
                )
                source = FileVideoSource(
                    path=video_path,
                    duration_ms=video.duration_ms,
                    fps=video.fps,
                )

                progress_interval = max(1, self.settings.progress_update_interval_frames)
                frames_seen = 0
                for pkt in source:
                    frames_seen += 1
                    if pkt.frame_index % frame_stride == 0:
                        detections = detector.track_frame(
                            pkt.frame, pkt.frame_index, pkt.timestamp_ms
                        )
                        for det in detections:
                            writer.add_detection(det)
                        if renderer is not None:
                            renderer.write_frame(pkt.frame, detections, pkt.timestamp_ms)
                    elif renderer is not None:
                        renderer.write_frame(pkt.frame, [], pkt.timestamp_ms)

                    writer.flush_if_needed()
                    if frames_seen % progress_interval == 0:
                        run.progress_frames = frames_seen
                        session.add(run)
                        session.commit()

                track_count = writer.finalize()
                run.progress_frames = frames_seen
                run.status = "completed"
                run.completed_at_utc = utc_now_iso()
                run.model_version = getattr(detector, "model_version", None)
                run.annotated_output_path = annotated_rel_str
                session.add(run)
                session.commit()
                logger.info(
                    "Run %s completed: %d frames, %d tracks.",
                    run.id,
                    frames_seen,
                    track_count,
                )
        except Exception as exc:
            logger.exception("Run %s failed: %s", run_id, exc)
            with Session(self.engine) as err_session:
                run = err_session.get(ProcessingRun, run_id)
                if run is not None:
                    self._cleanup_partial_run_tracks(err_session, run.id)
                    run.status = "failed"
                    run.completed_at_utc = utc_now_iso()
                    run.error_message = str(exc)[:1000]
                    err_session.add(run)
                    err_session.commit()
        finally:
            if renderer is not None:
                renderer.close()
