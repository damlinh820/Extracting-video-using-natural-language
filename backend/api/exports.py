"""Factual track & observation metadata export endpoints (JSON / CSV)."""

from __future__ import annotations

import csv
import io
import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlmodel import Session

from backend.core.settings import Settings
from backend.db.models import ProcessingRun, Video
from backend.db.queries import get_latest_completed_run, get_track_observations, search_tracks

router = APIRouter(prefix="/api/videos", tags=["exports"])


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_db_session(request: Request):
    yield from request.app.state.get_session()


def build_export_payload(
    session: Session,
    video: Video,
    run: ProcessingRun,
    padding_ms: int,
) -> dict:
    """Assemble factual export dictionary without semantic event claims."""
    rows, _ = search_tracks(
        session=session,
        video_id=video.id,
        run_id=run.id,
        limit=10_000,
        offset=0,
    )
    tracks_data = []
    for track, duration_ms in rows:
        obs_list = get_track_observations(session, track.id)
        tracks_data.append(
            {
                "track_id": track.id,
                "tracker_local_id": track.tracker_local_id,
                "class_name": track.class_name,
                "first_seen_ms": track.first_seen_ms,
                "last_seen_ms": track.last_seen_ms,
                "num_observations": track.num_observations,
                "avg_confidence": track.avg_confidence,
                "clip_start_ms": max(0, track.first_seen_ms - padding_ms),
                "clip_end_ms": min(duration_ms, track.last_seen_ms + padding_ms),
                "observations": [
                    {
                        "frame_index": o.frame_index,
                        "timestamp_ms": o.timestamp_ms,
                        "bbox_xyxy": [o.x1, o.y1, o.x2, o.y2],
                        "confidence": o.confidence,
                    }
                    for o in obs_list
                ],
            }
        )
    return {
        "video": {
            "id": video.id,
            "original_filename": video.original_filename,
            "sha256": video.sha256,
            "duration_ms": video.duration_ms,
            "fps": video.fps,
            "width": video.width,
            "height": video.height,
            "is_vfr": video.is_vfr,
            "recorded_at_utc": video.recorded_at_utc,
        },
        "processing_run": {
            "id": run.id,
            "status": run.status,
            "model_name": run.model_name,
            "model_version": run.model_version,
            "started_at_utc": run.started_at_utc,
            "completed_at_utc": run.completed_at_utc,
        },
        "tracks": tracks_data,
    }


@router.get("/{video_id}/export")
def export_video_metadata(
    video_id: str,
    format: str = Query(default="json", pattern=r"^(json|csv)$"),
    run_id: str | None = None,
    settings: Settings = Depends(get_settings_dep),
    session: Session = Depends(get_db_session),
) -> Response:
    """Export track summaries and observations as JSON or CSV."""
    video = session.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy video.")

    if run_id is not None:
        run = session.get(ProcessingRun, run_id)
        if run is None or run.video_id != video.id:
            raise HTTPException(status_code=404, detail="Không tìm thấy processing run.")
    else:
        run = get_latest_completed_run(session, video.id)
        if run is None:
            raise HTTPException(
                status_code=404, detail="Chưa có run hoàn tất để export cho video này."
            )

    payload = build_export_payload(session, video, run, settings.clip_padding_ms)

    if format == "json":
        content = json.dumps(payload, ensure_ascii=False, indent=2)
        return Response(
            content=content,
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="{video.id}_{run.id}_tracks.json"'
            },
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "video_id",
            "run_id",
            "track_id",
            "tracker_local_id",
            "class_name",
            "first_seen_ms",
            "last_seen_ms",
            "num_observations",
            "avg_confidence",
            "frame_index",
            "timestamp_ms",
            "x1",
            "y1",
            "x2",
            "y2",
            "obs_confidence",
        ]
    )
    for t in payload["tracks"]:
        if not t["observations"]:
            writer.writerow(
                [
                    video.id,
                    run.id,
                    t["track_id"],
                    t["tracker_local_id"],
                    t["class_name"],
                    t["first_seen_ms"],
                    t["last_seen_ms"],
                    t["num_observations"],
                    t["avg_confidence"],
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                ]
            )
        else:
            for o in t["observations"]:
                writer.writerow(
                    [
                        video.id,
                        run.id,
                        t["track_id"],
                        t["tracker_local_id"],
                        t["class_name"],
                        t["first_seen_ms"],
                        t["last_seen_ms"],
                        t["num_observations"],
                        t["avg_confidence"],
                        o["frame_index"],
                        o["timestamp_ms"],
                        o["bbox_xyxy"][0],
                        o["bbox_xyxy"][1],
                        o["bbox_xyxy"][2],
                        o["bbox_xyxy"][3],
                        o["confidence"],
                    ]
                )

    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{video.id}_{run.id}_tracks.csv"'
        },
    )
