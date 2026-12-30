"""Pydantic schemas for track and observation endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class TrackResponse(BaseModel):
    """Track summary item with computed seek clip bounds."""

    track_id: str
    video_id: str
    run_id: str
    class_name: str
    tracker_local_id: int
    first_seen_ms: int
    last_seen_ms: int
    num_observations: int
    avg_confidence: float
    clip_start_ms: int
    clip_end_ms: int


class TrackListResponse(BaseModel):
    """Paginated track query result."""

    items: list[TrackResponse] = Field(default_factory=list)
    total: int
    limit: int
    offset: int


class ObservationResponse(BaseModel):
    """Single frame observation belonging to a track."""

    id: int
    track_id: str
    frame_index: int
    timestamp_ms: int
    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float


class VideoObservationResponse(BaseModel):
    """Observation enriched with track local ID and class for multi-object video overlay."""

    id: int
    track_id: str
    tracker_local_id: int
    class_name: str
    frame_index: int
    timestamp_ms: int
    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float
