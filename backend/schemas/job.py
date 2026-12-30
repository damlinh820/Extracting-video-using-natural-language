"""Pydantic schemas for processing job endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ProcessRequest(BaseModel):
    """Optional overrides when starting a video processing job."""

    conf: float | None = Field(default=None, ge=0.01, le=1.0)
    frame_stride: int | None = Field(default=None, ge=1, le=30)
    device: str | None = Field(default=None, pattern=r"^(auto|cpu|cuda(:\d+)?)$")
    allowed_classes: list[str] | None = None
    render_annotated: bool = False


class RunResponse(BaseModel):
    """Processing run status and telemetry."""

    id: str
    video_id: str
    status: str
    config: dict[str, Any] = Field(default_factory=dict)
    model_name: str
    model_version: str | None = None
    started_at_utc: str | None = None
    completed_at_utc: str | None = None
    progress_frames: int = 0
    total_frames_estimate: int | None = None
    error_message: str | None = None
    annotated_output_path: str | None = None
