"""Processing job creation, status inspection, and retry endpoints."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlmodel import Session

from backend.core.security import SecurityValidationError, validate_class_name
from backend.core.settings import Settings
from backend.db.models import ProcessingRun, Video
from backend.pipeline.job_runner import SingleWorkerJobRunner
from backend.schemas.job import ProcessRequest, RunResponse

router = APIRouter(tags=["jobs"])


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_job_runner_dep(request: Request) -> SingleWorkerJobRunner:
    return request.app.state.job_runner


def get_db_session(request: Request):
    yield from request.app.state.get_session()


def _run_to_response(run: ProcessingRun, total_frames_estimate: int | None = None) -> RunResponse:
    cfg = json.loads(run.config_json or "{}")
    return RunResponse(
        id=run.id,
        video_id=run.video_id,
        status=run.status,
        config=cfg,
        model_name=run.model_name,
        model_version=run.model_version,
        started_at_utc=run.started_at_utc,
        completed_at_utc=run.completed_at_utc,
        progress_frames=run.progress_frames,
        total_frames_estimate=(
            run.total_frames_estimate
            if run.total_frames_estimate is not None
            else total_frames_estimate
        ),
        error_message=run.error_message,
        annotated_output_path=run.annotated_output_path,
    )


def _create_and_enqueue_run(
    session: Session,
    runner: SingleWorkerJobRunner,
    video: Video,
    cfg: dict,
    model_name: str,
) -> ProcessingRun:
    total_frames_est = max(1, int(round((video.duration_ms / 1000.0) * video.fps)))
    run = ProcessingRun(
        id=f"run_{uuid.uuid4().hex[:12]}",
        video_id=video.id,
        status="queued",
        config_json=json.dumps(cfg),
        model_name=model_name,
        progress_frames=0,
        total_frames_estimate=total_frames_est,
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    runner.enqueue(run.id)
    return run


@router.post(
    "/api/videos/{video_id}/process",
    response_model=RunResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_processing_job(
    video_id: str,
    body: ProcessRequest | None = None,
    settings: Settings = Depends(get_settings_dep),
    runner: SingleWorkerJobRunner = Depends(get_job_runner_dep),
    session: Session = Depends(get_db_session),
) -> RunResponse:
    """Create and enqueue a processing run for a video."""
    video = session.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy video.")

    req = body or ProcessRequest()
    allowed_classes = settings.allowed_classes
    if req.allowed_classes is not None:
        try:
            allowed_classes = [validate_class_name(c) for c in req.allowed_classes]
        except SecurityValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    cfg = {
        "tracker_config": settings.tracker_config,
        "conf": req.conf if req.conf is not None else settings.conf_threshold,
        "frame_stride": req.frame_stride if req.frame_stride is not None else settings.frame_stride,
        "device": req.device if req.device is not None else settings.device,
        "allowed_classes": allowed_classes,
        "render_annotated": req.render_annotated,
    }
    model_name = Path(settings.model_path).name
    run = _create_and_enqueue_run(session, runner, video, cfg, model_name)
    return _run_to_response(run)


@router.get("/api/runs/{run_id}", response_model=RunResponse)
def get_run_status(run_id: str, session: Session = Depends(get_db_session)) -> RunResponse:
    """Return status, progress, and errors for a processing run."""
    run = session.get(ProcessingRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy processing run.")
    video = session.get(Video, run.video_id)
    est = max(1, int(round((video.duration_ms / 1000.0) * video.fps))) if video else None
    return _run_to_response(run, total_frames_estimate=est)


@router.post(
    "/api/runs/{run_id}/retry",
    response_model=RunResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_processing_run(
    run_id: str,
    runner: SingleWorkerJobRunner = Depends(get_job_runner_dep),
    session: Session = Depends(get_db_session),
) -> RunResponse:
    """Create a brand-new run_id reusing the prior run's configuration without overwriting it."""
    prior_run = session.get(ProcessingRun, run_id)
    if prior_run is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy processing run để retry.")

    video = session.get(Video, prior_run.video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy video liên kết.")

    cfg = json.loads(prior_run.config_json or "{}")
    new_run = _create_and_enqueue_run(session, runner, video, cfg, prior_run.model_name)
    return _run_to_response(new_run)
