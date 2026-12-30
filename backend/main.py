"""FastAPI application entrypoint, lifespan management, and static frontend serving."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.api.exports import router as exports_router
from backend.api.jobs import router as jobs_router
from backend.api.tracks import router as tracks_router
from backend.api.videos import router as videos_router
from backend.core.logging import setup_logging
from backend.core.settings import Settings, get_settings
from backend.db.session import create_sqlite_engine, get_session_dep, init_db
from backend.pipeline.job_runner import SingleWorkerJobRunner
from backend.pipeline.probe import check_ffmpeg_tools
from backend.schemas.video import HealthResponse


def create_app(
    settings: Settings | None = None,
    detector_factory: Any = None,
) -> FastAPI:
    """Create and configure the FastAPI application (supports test injection)."""
    cfg = settings or get_settings()
    setup_logging(cfg.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        cfg.ensure_directories()
        engine = create_sqlite_engine(cfg.resolved_db_path)
        init_db(engine)
        runner = SingleWorkerJobRunner(
            engine=engine,
            settings=cfg,
            detector_factory=detector_factory,
        )
        runner.start()
        app.state.settings = cfg
        app.state.engine = engine
        app.state.get_session = get_session_dep(engine)
        app.state.job_runner = runner
        try:
            yield
        finally:
            runner.stop(timeout_sec=5.0)
            engine.dispose()

    app = FastAPI(
        title="Camera Object Timeline & Retrieval (MVP 1)",
        version="0.1.0",
        description=(
            "Hệ thống xử lý video camera cục bộ: phát hiện và theo dõi đối tượng "
            "(YOLO + ByteTrack), lưu metadata gắn timestamp PTS và truy vấn phát lại."
        ),
        lifespan=lifespan,
    )

    app.include_router(videos_router)
    app.include_router(jobs_router)
    app.include_router(tracks_router)
    app.include_router(exports_router)

    @app.get("/api/health", response_model=HealthResponse, tags=["system"])
    def health_check(request: Request) -> HealthResponse:
        tools = check_ffmpeg_tools()
        cuda_ok = False
        try:
            import torch

            cuda_ok = bool(torch.cuda.is_available())
        except Exception:
            cuda_ok = False

        model_exists = cfg.resolved_model_path.exists()
        warnings: list[str] = []
        if not tools["ffmpeg"]:
            warnings.append("ffmpeg không tìm thấy trên PATH.")
        if not tools["ffprobe"]:
            warnings.append("ffprobe không tìm thấy trên PATH (bắt buộc để probe MP4).")
        if not model_exists:
            warnings.append(
                f"Chưa tìm thấy model local tại {cfg.model_path}; "
                "Ultralytics sẽ tự tải khi chạy lần đầu nếu có mạng."
            )

        runner: SingleWorkerJobRunner | None = getattr(request.app.state, "job_runner", None)
        status_str = "ok" if tools["ffprobe"] else "degraded"
        return HealthResponse(
            status=status_str,
            ffmpeg_available=tools["ffmpeg"],
            ffprobe_available=tools["ffprobe"],
            cuda_available=cuda_ok,
            model_exists=model_exists,
            active_run_id=runner.active_run_id if runner else None,
            warnings=warnings,
        )

    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
    if frontend_dir.exists():
        app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

        @app.get("/", include_in_schema=False)
        def serve_index() -> FileResponse:
            return FileResponse(str(frontend_dir / "index.html"))

    return app


app = create_app()
