"""Track query and observation retrieval endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlmodel import Session

from backend.core.security import SecurityValidationError, validate_class_name
from backend.core.settings import Settings
from backend.db.models import Track
from backend.db.queries import get_track_observations, get_track_with_duration, search_tracks
from backend.schemas.track import ObservationResponse, TrackListResponse, TrackResponse

router = APIRouter(prefix="/api/tracks", tags=["tracks"])


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_db_session(request: Request):
    yield from request.app.state.get_session()


def build_track_response(track: Track, duration_ms: int, padding_ms: int) -> TrackResponse:
    """Convert a Track DB row to TrackResponse with clamped clip seek boundaries."""
    clip_start = max(0, track.first_seen_ms - padding_ms)
    clip_end = min(max(0, duration_ms), track.last_seen_ms + padding_ms)
    return TrackResponse(
        track_id=track.id,
        video_id=track.video_id,
        run_id=track.processing_run_id,
        class_name=track.class_name,
        tracker_local_id=track.tracker_local_id,
        first_seen_ms=track.first_seen_ms,
        last_seen_ms=track.last_seen_ms,
        num_observations=track.num_observations,
        avg_confidence=track.avg_confidence,
        clip_start_ms=clip_start,
        clip_end_ms=clip_end,
    )


@router.get("", response_model=TrackListResponse)
def list_tracks(
    video_id: str | None = None,
    run_id: str | None = None,
    class_name: str | None = None,
    from_ms: int | None = Query(default=None, ge=0),
    to_ms: int | None = Query(default=None, ge=0),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    settings: Settings = Depends(get_settings_dep),
    session: Session = Depends(get_db_session),
) -> TrackListResponse:
    """Filter tracks by video, run, class_name, and time interval intersection."""
    clean_class: str | None = None
    if class_name is not None and class_name.strip() != "":
        try:
            clean_class = validate_class_name(class_name)
        except SecurityValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if from_ms is not None and to_ms is not None and from_ms > to_ms:
        raise HTTPException(status_code=400, detail="from_ms không được lớn hơn to_ms.")

    rows, total = search_tracks(
        session=session,
        video_id=video_id,
        run_id=run_id,
        class_name=clean_class,
        from_ms=from_ms,
        to_ms=to_ms,
        limit=limit,
        offset=offset,
    )
    items = [
        build_track_response(track, duration_ms, settings.clip_padding_ms)
        for track, duration_ms in rows
    ]
    return TrackListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{track_id}", response_model=TrackResponse)
def get_track_detail(
    track_id: str,
    settings: Settings = Depends(get_settings_dep),
    session: Session = Depends(get_db_session),
) -> TrackResponse:
    """Fetch a single track summary by UUID."""
    found = get_track_with_duration(session, track_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy track.")
    track, duration_ms = found
    return build_track_response(track, duration_ms, settings.clip_padding_ms)


@router.get("/{track_id}/observations", response_model=list[ObservationResponse])
def list_track_observations(
    track_id: str,
    from_ms: int | None = Query(default=None, ge=0),
    to_ms: int | None = Query(default=None, ge=0),
    session: Session = Depends(get_db_session),
) -> list[ObservationResponse]:
    """Fetch timestamped bounding box observations for a single track."""
    found = get_track_with_duration(session, track_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy track.")
    observations = get_track_observations(session, track_id, from_ms=from_ms, to_ms=to_ms)
    return [
        ObservationResponse(
            id=obs.id or 0,
            track_id=obs.track_id,
            frame_index=obs.frame_index,
            timestamp_ms=obs.timestamp_ms,
            x1=obs.x1,
            y1=obs.y1,
            x2=obs.x2,
            y2=obs.y2,
            confidence=obs.confidence,
        )
        for obs in observations
    ]
