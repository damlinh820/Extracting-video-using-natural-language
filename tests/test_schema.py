"""Phase 2 & 3 tests: bbox normalization, DB constraints, ObservationWriter, and JobRunner."""

from __future__ import annotations

import json
import math
import time
import uuid
from pathlib import Path

import numpy as np
from sqlmodel import Session, select

from backend.core.settings import Settings
from backend.db.models import Observation, ProcessingRun, Track, Video
from backend.db.session import create_sqlite_engine, init_db
from backend.pipeline.detector_tracker import (
    DetectorTracker,
    NormalizedDetection,
    normalize_bbox,
)
from backend.pipeline.job_runner import SingleWorkerJobRunner, utc_now_iso
from backend.pipeline.observation_writer import ObservationWriter
from backend.pipeline.probe import probe_video

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class _FakeSequenceDetector(DetectorTracker):
    """Deterministic fake detector yielding a moving track across frames."""

    model_version = "fake-1.0"

    def __init__(self, fail_on_frame: int | None = None) -> None:
        self.fail_on_frame = fail_on_frame
        self.reset_called = False

    def reset(self) -> None:
        self.reset_called = True

    def track_frame(
        self, frame: np.ndarray, frame_index: int, timestamp_ms: int
    ) -> list[NormalizedDetection]:
        if self.fail_on_frame is not None and frame_index >= self.fail_on_frame:
            raise RuntimeError("Simulated detector crash")
        # Return 1 tracked object whose class votes mostly 'person'
        cls_name = "person" if frame_index % 5 != 0 else "car"
        return [
            NormalizedDetection(
                frame_index=frame_index,
                timestamp_ms=timestamp_ms,
                tracker_local_id=7,
                class_name=cls_name,
                confidence=0.9 if cls_name == "person" else 0.4,
                x1=10.0 + frame_index,
                y1=20.0,
                x2=60.0 + frame_index,
                y2=120.0,
            )
        ]


def test_normalize_bbox_clamps_and_rejects_invalid() -> None:
    assert normalize_bbox(-10, -5, 700, 500, 640, 480) == (0.0, 0.0, 640.0, 480.0)
    assert normalize_bbox(100, 100, 100, 200, 640, 480) is None
    assert normalize_bbox(math.nan, 10, 50, 50, 640, 480) is None
    assert normalize_bbox(10, 10, math.inf, 50, 640, 480) is None


def test_observation_writer_aggregates_and_persists(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    engine = create_sqlite_engine(db_path)
    init_db(engine)
    try:
        with Session(engine) as session:
            vid = Video(
                id="vid_1",
                original_filename="clip.mp4",
                stored_path="data/uploads/vid_1.mp4",
                sha256="abc",
                duration_ms=5000,
                fps=15.0,
                width=640,
                height=480,
                created_at_utc=utc_now_iso(),
            )
            run = ProcessingRun(
                id="run_1",
                video_id="vid_1",
                status="processing",
                config_json="{}",
                model_name="yolo11n.pt",
            )
            session.add(vid)
            session.flush()
            session.add(run)
            session.commit()

            writer = ObservationWriter(session, run_id="run_1", video_id="vid_1", batch_size=2)
            for idx, (ts, cls_name, conf) in enumerate(
                [(100, "person", 0.8), (200, "person", 0.9), (300, "car", 0.4)]
            ):
                writer.add_detection(
                    NormalizedDetection(
                        frame_index=idx,
                        timestamp_ms=ts,
                        tracker_local_id=3,
                        class_name=cls_name,
                        confidence=conf,
                        x1=10.0,
                        y1=20.0,
                        x2=50.0,
                        y2=80.0,
                    )
                )
                writer.flush_if_needed()

            count = writer.finalize()
            assert count == 1

            tracks = list(session.exec(select(Track)).all())
            assert len(tracks) == 1
            t = tracks[0]
            assert t.class_name == "person"
            assert t.first_seen_ms == 100
            assert t.last_seen_ms == 300
            assert t.num_observations == 3
            assert abs(t.avg_confidence - 0.7) < 1e-3

            obs = list(session.exec(select(Observation)).all())
            assert len(obs) == 3
    finally:
        engine.dispose()


def test_job_runner_recovery_failure_and_retry(tmp_path: Path) -> None:
    db_path = tmp_path / "runner.db"
    engine = create_sqlite_engine(db_path)
    init_db(engine)
    settings = Settings(project_root=Path(__file__).resolve().parents[1], db_path=db_path)

    src_video = FIXTURES / "empty_scene.mp4"
    probe = probe_video(src_video)
    rel_video = src_video.relative_to(settings.project_root).as_posix()

    try:
        with Session(engine) as session:
            session.add(
                Video(
                    id="vid_rec",
                    original_filename="empty_scene.mp4",
                    stored_path=rel_video,
                    sha256="deadbeef",
                    duration_ms=probe.duration_ms,
                    fps=probe.fps,
                    width=probe.width,
                    height=probe.height,
                    created_at_utc=utc_now_iso(),
                )
            )
            session.flush()
            # Interrupted run left over from crash (before runner.start)
            session.add(
                ProcessingRun(
                    id="run_stale",
                    video_id="vid_rec",
                    status="processing",
                    config_json="{}",
                    model_name="fake",
                )
            )
            session.commit()

        runner = SingleWorkerJobRunner(
            engine=engine,
            settings=settings,
            detector_factory=lambda _s, cfg: _FakeSequenceDetector(
                fail_on_frame=cfg.get("fail_on_frame")
            ),
        )
        runner.start()
        try:
            valid_run_id = f"run_{uuid.uuid4().hex[:8]}"
            with Session(engine) as session:
                # Run designed to fail mid-way (batch_size flush + crash)
                session.add(
                    ProcessingRun(
                        id="run_fail",
                        video_id="vid_rec",
                        status="queued",
                        config_json=json.dumps({"fail_on_frame": 3}),
                        model_name="fake",
                    )
                )
                session.add(
                    ProcessingRun(
                        id=valid_run_id,
                        video_id="vid_rec",
                        status="queued",
                        config_json="{}",
                        model_name="fake",
                    )
                )
                session.commit()

            runner.enqueue("run_fail")
            runner.enqueue(valid_run_id)

            deadline = time.time() + 15.0
            while time.time() < deadline:
                with Session(engine) as s:
                    r_fail = s.get(ProcessingRun, "run_fail")
                    r_ok = s.get(ProcessingRun, valid_run_id)
                    if r_fail and r_ok and r_fail.status == "failed" and r_ok.status == "completed":
                        break
                time.sleep(0.1)

            with Session(engine) as s:
                stale = s.get(ProcessingRun, "run_stale")
                assert stale is not None and stale.status == "failed"
                assert "restart" in (stale.error_message or "").lower()

                r_fail = s.get(ProcessingRun, "run_fail")
                assert r_fail is not None and r_fail.status == "failed"
                # Partial tracks from failed run must be cleaned up
                fail_tracks = list(
                    s.exec(select(Track).where(Track.processing_run_id == "run_fail")).all()
                )
                assert fail_tracks == []

                r_ok = s.get(ProcessingRun, valid_run_id)
                assert r_ok is not None and r_ok.status == "completed"
                ok_tracks = list(
                    s.exec(select(Track).where(Track.processing_run_id == valid_run_id)).all()
                )
                assert len(ok_tracks) == 1
                assert ok_tracks[0].num_observations == r_ok.progress_frames
        finally:
            runner.stop()
    finally:
        engine.dispose()
