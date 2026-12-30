"""Pydantic schemas for video endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class VideoResponse(BaseModel):
    """Metadata returned for a registered video."""

    id: str
    original_filename: str
    stored_path: str
    sha256: str
    duration_ms: int
    fps: float
    width: int
    height: int
    is_vfr: bool = False
    recorded_at_utc: str | None = None
    created_at_utc: str
    latest_run_id: str | None = None
    latest_run_status: str | None = None
    duplicate_of_video_id: str | None = None


class VideoListResponse(BaseModel):
    """Paginated or full list of registered videos."""

    items: list[VideoResponse] = Field(default_factory=list)
    total: int


class HealthResponse(BaseModel):
    """Readiness check response."""

    status: str
    ffmpeg_available: bool
    ffprobe_available: bool
    cuda_available: bool
    model_exists: bool
    active_run_id: str | None = None
    warnings: list[str] = Field(default_factory=list)
