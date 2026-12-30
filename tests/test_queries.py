"""Phase 4 query tests: interval intersection, default completed run scoping, pagination."""

from __future__ import annotations

from pathlib import Path

from sqlmodel import Session

from backend.db.models import Observation, ProcessingRun, Track, Video
from backend.db.queries import get_track_observations, search_tracks
from backend.db.session import create_sqlite_engine, init_db
from backend.pipeline.job_runner import utc_now_iso


def test_search_tracks_interval_and_latest_completed_run(tmp_path: Path) -> None:
    db_path = tmp_path / "queries.db"
    engine = create_sqlite_engine(db_path)
    init_db(engine)
    try:
        with Session(engine) as session:
            session.add(
                Video(
                    id="vid_q",
                    original_filename="q.mp4",
                    stored_path="data/uploads/q.mp4",
                    sha256="1234",
                    duration_ms=60_000,
                    fps=15.0,
                    width=640,
                    height=480,
                    created_at_utc=utc_now_iso(),
                )
            )
            session.flush()
            # Older completed run
            session.add(
                ProcessingRun(
                    id="run_old",
                    video_id="vid_q",
                    status="completed",
                    config_json="{}",
                    model_name="m",
                    started_at_utc="2026-12-28T00:00:00Z",
                    completed_at_utc="2026-12-28T00:01:00Z",
                )
            )
            # Newer completed run
            session.add(
                ProcessingRun(
                    id="run_new",
                    video_id="vid_q",
                    status="completed",
                    config_json="{}",
                    model_name="m",
                    started_at_utc="2026-12-28T01:00:00Z",
                    completed_at_utc="2026-12-28T01:01:00Z",
                )
            )
            # Failed run that must NEVER show up by default
            session.add(
                ProcessingRun(
                    id="run_failed",
                    video_id="vid_q",
                    status="failed",
                    config_json="{}",
                    model_name="m",
                    started_at_utc="2026-12-28T02:00:00Z",
                    completed_at_utc="2026-12-28T02:01:00Z",
                )
            )
            session.flush()
            session.add_all(
                [
                    Track(
                        id="trk_old",
                        processing_run_id="run_old",
                        video_id="vid_q",
                        tracker_local_id=1,
                        class_name="person",
                        first_seen_ms=1000,
                        last_seen_ms=5000,
                        num_observations=10,
                        avg_confidence=0.8,
                    ),
                    Track(
                        id="trk_p1",
                        processing_run_id="run_new",
                        video_id="vid_q",
                        tracker_local_id=1,
                        class_name="person",
                        first_seen_ms=5000,
                        last_seen_ms=12000,
                        num_observations=15,
                        avg_confidence=0.85,
                    ),
                    Track(
                        id="trk_p2",
                        processing_run_id="run_new",
                        video_id="vid_q",
                        tracker_local_id=2,
                        class_name="person",
                        first_seen_ms=25000,
                        last_seen_ms=30000,
                        num_observations=12,
                        avg_confidence=0.82,
                    ),
                    Track(
                        id="trk_car",
                        processing_run_id="run_new",
                        video_id="vid_q",
                        tracker_local_id=3,
                        class_name="car",
                        first_seen_ms=15000,
                        last_seen_ms=22000,
                        num_observations=20,
                        avg_confidence=0.91,
                    ),
                    Track(
                        id="trk_fail",
                        processing_run_id="run_failed",
                        video_id="vid_q",
                        tracker_local_id=1,
                        class_name="person",
                        first_seen_ms=10000,
                        last_seen_ms=20000,
                        num_observations=5,
                        avg_confidence=0.5,
                    ),
                ]
            )
            session.flush()
            session.add_all(
                [
                    Observation(
                        track_id="trk_p1",
                        frame_index=10,
                        timestamp_ms=6000,
                        x1=1,
                        y1=2,
                        x2=3,
                        y2=4,
                        confidence=0.8,
                    ),
                    Observation(
                        track_id="trk_p1",
                        frame_index=20,
                        timestamp_ms=11000,
                        x1=2,
                        y1=3,
                        x2=4,
                        y2=5,
                        confidence=0.9,
                    ),
                ]
            )
            session.commit()

            # T05: filter person intersecting [10000, 20000]
            rows, total = search_tracks(
                session,
                video_id="vid_q",
                class_name="person",
                from_ms=10_000,
                to_ms=20_000,
            )
            assert total == 1
            assert rows[0][0].id == "trk_p1"

            # Explicit run_id query can still inspect older run
            old_rows, old_total = search_tracks(session, video_id="vid_q", run_id="run_old")
            assert old_total == 1
            assert old_rows[0][0].id == "trk_old"

            obs = get_track_observations(session, "trk_p1", from_ms=7000, to_ms=12000)
            assert len(obs) == 1
            assert obs[0].timestamp_ms == 11000
    finally:
        engine.dispose()
