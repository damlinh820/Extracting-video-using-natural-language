"""Database query helpers for videos, runs, tracks, and observations."""

from __future__ import annotations

from sqlalchemy import func
from sqlmodel import Session, select

from backend.db.models import Observation, ProcessingRun, Track, Video


def get_latest_run_for_video(session: Session, video_id: str) -> ProcessingRun | None:
    """Return the most recently created ProcessingRun (any status) for a video."""
    stmt = (
        select(ProcessingRun)
        .where(ProcessingRun.video_id == video_id)
        .order_by(
            ProcessingRun.started_at_utc.desc(),  # type: ignore[union-attr]
            ProcessingRun.id.desc(),  # type: ignore[attr-defined]
        )
        .limit(1)
    )
    return session.exec(stmt).first()


def get_latest_completed_run(session: Session, video_id: str) -> ProcessingRun | None:
    """Return the newest completed ProcessingRun for a video."""
    stmt = (
        select(ProcessingRun)
        .where(
            ProcessingRun.video_id == video_id,
            ProcessingRun.status == "completed",
        )
        .order_by(
            ProcessingRun.completed_at_utc.desc(),  # type: ignore[union-attr]
            ProcessingRun.id.desc(),  # type: ignore[attr-defined]
        )
        .limit(1)
    )
    return session.exec(stmt).first()


def _resolve_default_completed_run_ids(session: Session, video_id: str | None) -> list[str]:
    if video_id:
        run = get_latest_completed_run(session, video_id)
        return [run.id] if run else []

    videos = list(session.exec(select(Video.id)).all())
    run_ids: list[str] = []
    for vid in videos:
        run = get_latest_completed_run(session, vid)
        if run is not None:
            run_ids.append(run.id)
    return run_ids


def search_tracks(
    session: Session,
    video_id: str | None = None,
    run_id: str | None = None,
    class_name: str | None = None,
    from_ms: int | None = None,
    to_ms: int | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[tuple[Track, int]], int]:
    """Query tracks matching filters, returning (track, video_duration_ms) pairs and total."""
    conditions = []

    if run_id is not None:
        conditions.append(Track.processing_run_id == run_id)
        if video_id is not None:
            conditions.append(Track.video_id == video_id)
    else:
        run_ids = _resolve_default_completed_run_ids(session, video_id)
        if not run_ids:
            return [], 0
        conditions.append(Track.processing_run_id.in_(run_ids))  # type: ignore[attr-defined]

    if class_name is not None:
        conditions.append(Track.class_name == class_name)

    if from_ms is not None:
        conditions.append(Track.last_seen_ms >= from_ms)
    if to_ms is not None:
        conditions.append(Track.first_seen_ms <= to_ms)

    count_stmt = select(func.count()).select_from(Track).where(*conditions)
    total = int(session.exec(count_stmt).one())

    stmt = (
        select(Track, Video.duration_ms)
        .join(Video, Track.video_id == Video.id)
        .where(*conditions)
        .order_by(Track.first_seen_ms.asc(), Track.id.asc())  # type: ignore[attr-defined]
        .offset(offset)
        .limit(limit)
    )
    rows = list(session.exec(stmt).all())
    return [(track, int(duration_ms)) for track, duration_ms in rows], total


def get_track_with_duration(session: Session, track_id: str) -> tuple[Track, int] | None:
    """Fetch a single track together with its video's duration_ms."""
    stmt = (
        select(Track, Video.duration_ms)
        .join(Video, Track.video_id == Video.id)
        .where(Track.id == track_id)
    )
    row = session.exec(stmt).first()
    if row is None:
        return None
    track, duration_ms = row
    return track, int(duration_ms)


def get_track_observations(
    session: Session,
    track_id: str,
    from_ms: int | None = None,
    to_ms: int | None = None,
) -> list[Observation]:
    """Fetch ordered observations for a track within optional timestamp bounds."""
    conditions = [Observation.track_id == track_id]
    if from_ms is not None:
        conditions.append(Observation.timestamp_ms >= from_ms)
    if to_ms is not None:
        conditions.append(Observation.timestamp_ms <= to_ms)

    stmt = (
        select(Observation)
        .where(*conditions)
        .order_by(Observation.timestamp_ms.asc(), Observation.frame_index.asc())  # type: ignore[attr-defined]
    )
    return list(session.exec(stmt).all())


def get_video_observations(
    session: Session,
    video_id: str,
    run_id: str | None = None,
    class_name: str | None = None,
    from_ms: int | None = None,
    to_ms: int | None = None,
) -> list[tuple[Observation, int, str]]:
    """Fetch observations for all matching tracks of a video run for simultaneous overlay."""
    target_run_id = run_id
    if target_run_id is None:
        run = get_latest_completed_run(session, video_id)
        if run is None:
            return []
        target_run_id = run.id

    conditions = [
        Track.video_id == video_id,
        Track.processing_run_id == target_run_id,
    ]
    if class_name is not None:
        conditions.append(Track.class_name == class_name)
    if from_ms is not None:
        conditions.append(Track.last_seen_ms >= from_ms)
    if to_ms is not None:
        conditions.append(Track.first_seen_ms <= to_ms)

    stmt = (
        select(Observation, Track.tracker_local_id, Track.class_name)
        .join(Track, Observation.track_id == Track.id)
        .where(*conditions)
        .order_by(
            Observation.track_id.asc(),  # type: ignore[attr-defined]
            Observation.timestamp_ms.asc(),  # type: ignore[attr-defined]
            Observation.frame_index.asc(),  # type: ignore[attr-defined]
        )
    )
    rows = list(session.exec(stmt).all())
    return [(obs, int(local_id), str(cls_name)) for obs, local_id, cls_name in rows]
