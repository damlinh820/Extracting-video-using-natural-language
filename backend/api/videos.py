"""Video upload, listing, metadata, and HTTP Range streaming endpoints."""

from __future__ import annotations

import hashlib
import re
import uuid
from collections.abc import Iterator
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from backend.core.security import (
    SecurityValidationError,
    safe_resolve_under,
    validate_class_name,
    validate_mp4_upload_meta,
)
from backend.core.settings import Settings
from backend.db.models import Video
from backend.db.queries import get_latest_run_for_video, get_video_observations
from backend.pipeline.job_runner import utc_now_iso
from backend.pipeline.probe import VideoProbeError, probe_video
from backend.schemas.track import VideoObservationResponse
from backend.schemas.video import VideoListResponse, VideoResponse

router = APIRouter(prefix="/api/videos", tags=["videos"])

_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")
_CHUNK_SIZE = 1024 * 1024  # 1 MiB


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_db_session(request: Request):
    yield from request.app.state.get_session()


def _video_to_response(
    session: Session,
    video: Video,
    duplicate_of_video_id: str | None = None,
) -> VideoResponse:
    latest_run = get_latest_run_for_video(session, video.id)
    return VideoResponse(
        id=video.id,
        original_filename=video.original_filename,
        stored_path=video.stored_path,
        sha256=video.sha256,
        duration_ms=video.duration_ms,
        fps=video.fps,
        width=video.width,
        height=video.height,
        is_vfr=video.is_vfr,
        recorded_at_utc=video.recorded_at_utc,
        created_at_utc=video.created_at_utc,
        latest_run_id=latest_run.id if latest_run else None,
        latest_run_status=latest_run.status if latest_run else None,
        duplicate_of_video_id=duplicate_of_video_id,
    )


@router.post("", response_model=VideoResponse, status_code=status.HTTP_201_CREATED)
async def upload_video(
    file: UploadFile = File(...),
    recorded_at_utc: str | None = None,
    settings: Settings = Depends(get_settings_dep),
    session: Session = Depends(get_db_session),
) -> VideoResponse:
    """Upload an MP4 file, validate format/size, probe metadata, and store checksum."""
    try:
        safe_name = validate_mp4_upload_meta(file.filename, file.content_type)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    settings.ensure_directories()
    video_id = f"vid_{uuid.uuid4().hex[:12]}"
    stored_filename = f"{video_id}.mp4"
    rel_path = Path("data") / "uploads" / stored_filename
    dest_path = safe_resolve_under(settings.project_root, rel_path)

    hasher = hashlib.sha256()
    total_bytes = 0
    try:
        with dest_path.open("wb") as out_fh:
            while True:
                chunk = await file.read(_CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > settings.max_upload_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=(
                            f"Kích thước file vượt giới hạn ({settings.max_upload_bytes} bytes)."
                        ),
                    )
                hasher.update(chunk)
                out_fh.write(chunk)

        if total_bytes == 0:
            raise HTTPException(status_code=400, detail="File upload rỗng (0 bytes).")

        probe = probe_video(dest_path)
    except HTTPException:
        dest_path.unlink(missing_ok=True)
        raise
    except VideoProbeError as exc:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Lỗi đọc video: {exc}") from exc
    finally:
        await file.close()

    sha256_hex = hasher.hexdigest()
    existing_dup = session.exec(
        select(Video).where(Video.sha256 == sha256_hex).limit(1)
    ).first()

    video = Video(
        id=video_id,
        original_filename=safe_name,
        stored_path=rel_path.as_posix(),
        sha256=sha256_hex,
        duration_ms=probe.duration_ms,
        fps=probe.fps,
        width=probe.width,
        height=probe.height,
        is_vfr=probe.is_vfr,
        recorded_at_utc=recorded_at_utc,
        created_at_utc=utc_now_iso(),
    )
    session.add(video)
    session.commit()
    session.refresh(video)

    return _video_to_response(
        session,
        video,
        duplicate_of_video_id=existing_dup.id if existing_dup else None,
    )


@router.get("", response_model=VideoListResponse)
def list_videos(session: Session = Depends(get_db_session)) -> VideoListResponse:
    """List all uploaded videos ordered newest-first."""
    videos = list(
        session.exec(
            select(Video).order_by(Video.created_at_utc.desc(), Video.id.desc())  # type: ignore[attr-defined]
        ).all()
    )
    items = [_video_to_response(session, v) for v in videos]
    return VideoListResponse(items=items, total=len(items))


@router.get("/{video_id}", response_model=VideoResponse)
def get_video(video_id: str, session: Session = Depends(get_db_session)) -> VideoResponse:
    """Get detailed metadata for a single video."""
    video = session.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy video.")
    return _video_to_response(session, video)


def _iter_file_range(
    path: Path, start: int, end: int, chunk_size: int = 262_144
) -> Iterator[bytes]:
    with path.open("rb") as fh:
        fh.seek(start)
        remaining = end - start + 1
        while remaining > 0:
            data = fh.read(min(chunk_size, remaining))
            if not data:
                break
            remaining -= len(data)
            yield data


@router.get("/{video_id}/observations", response_model=list[VideoObservationResponse])
def list_video_observations(
    video_id: str,
    run_id: str | None = None,
    class_name: str | None = None,
    from_ms: int | None = Query(default=None, ge=0),
    to_ms: int | None = Query(default=None, ge=0),
    session: Session = Depends(get_db_session),
) -> list[VideoObservationResponse]:
    """Fetch observations across all matching tracks in a video for multi-object overlay."""
    video = session.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy video.")

    clean_class: str | None = None
    if class_name is not None and class_name.strip() != "":
        try:
            clean_class = validate_class_name(class_name)
        except SecurityValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if from_ms is not None and to_ms is not None and from_ms > to_ms:
        raise HTTPException(status_code=400, detail="from_ms không được lớn hơn to_ms.")

    rows = get_video_observations(
        session=session,
        video_id=video_id,
        run_id=run_id,
        class_name=clean_class,
        from_ms=from_ms,
        to_ms=to_ms,
    )
    return [
        VideoObservationResponse(
            id=obs.id or 0,
            track_id=obs.track_id,
            tracker_local_id=local_id,
            class_name=cls_name,
            frame_index=obs.frame_index,
            timestamp_ms=obs.timestamp_ms,
            x1=obs.x1,
            y1=obs.y1,
            x2=obs.x2,
            y2=obs.y2,
            confidence=obs.confidence,
        )
        for obs, local_id, cls_name in rows
    ]


@router.get("/{video_id}/stream")
def stream_video(
    video_id: str,
    request: Request,
    settings: Settings = Depends(get_settings_dep),
    session: Session = Depends(get_db_session),
) -> StreamingResponse:
    """Stream MP4 with HTTP Range (206 Partial Content) support for HTML5 video seeking."""
    video = session.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy video.")

    try:
        file_path = safe_resolve_under(settings.project_root, video.stored_path)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File nguồn không tồn tại trên đĩa.")

    file_size = file_path.stat().st_size
    range_header = request.headers.get("range")

    if not range_header:
        headers = {
            "Accept-Ranges": "bytes",
            "Content-Length": str(file_size),
        }
        return StreamingResponse(
            _iter_file_range(file_path, 0, file_size - 1),
            status_code=200,
            media_type="video/mp4",
            headers=headers,
        )

    match = _RANGE_RE.fullmatch(range_header.strip())
    if not match:
        raise HTTPException(
            status_code=416,
            detail="Range header không hợp lệ.",
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    start_str, end_str = match.groups()
    if start_str == "" and end_str == "":
        raise HTTPException(
            status_code=416,
            detail="Range header rỗng.",
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    if start_str == "":
        # Suffix byte range: bytes=-N
        suffix_len = int(end_str)
        if suffix_len <= 0:
            raise HTTPException(
                status_code=416,
                detail="Range không hợp lệ.",
                headers={"Content-Range": f"bytes */{file_size}"},
            )
        start = max(0, file_size - suffix_len)
        end = file_size - 1
    else:
        start = int(start_str)
        end = int(end_str) if end_str else file_size - 1

    if start >= file_size or end < start:
        raise HTTPException(
            status_code=416,
            detail="Range vượt kích thước file.",
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    end = min(end, file_size - 1)
    content_length = end - start + 1
    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(content_length),
    }
    return StreamingResponse(
        _iter_file_range(file_path, start, end),
        status_code=206,
        media_type="video/mp4",
        headers=headers,
    )
