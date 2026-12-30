"""SQLModel table definitions matching plan.md section 4."""

from __future__ import annotations

from sqlalchemy import Index, UniqueConstraint
from sqlmodel import Field, SQLModel


class Video(SQLModel, table=True):
    """Registered source video metadata."""

    __tablename__ = "videos"

    id: str = Field(primary_key=True)
    original_filename: str = Field(nullable=False)
    stored_path: str = Field(nullable=False)
    sha256: str = Field(nullable=False, index=True)
    duration_ms: int = Field(nullable=False)
    fps: float = Field(nullable=False)
    width: int = Field(nullable=False)
    height: int = Field(nullable=False)
    is_vfr: bool = Field(default=False, nullable=False)
    recorded_at_utc: str | None = Field(default=None, nullable=True)
    created_at_utc: str = Field(nullable=False)


class ProcessingRun(SQLModel, table=True):
    """Single detection/tracking execution against a video."""

    __tablename__ = "processing_runs"
    __table_args__ = (Index("idx_runs_video", "video_id", "status"),)

    id: str = Field(primary_key=True)
    video_id: str = Field(foreign_key="videos.id", nullable=False)
    status: str = Field(nullable=False, default="queued")
    config_json: str = Field(nullable=False)
    model_name: str = Field(nullable=False)
    model_version: str | None = Field(default=None, nullable=True)
    started_at_utc: str | None = Field(default=None, nullable=True)
    completed_at_utc: str | None = Field(default=None, nullable=True)
    progress_frames: int = Field(default=0, nullable=False)
    total_frames_estimate: int | None = Field(default=None, nullable=True)
    error_message: str | None = Field(default=None, nullable=True)
    annotated_output_path: str | None = Field(default=None, nullable=True)


class Track(SQLModel, table=True):
    """Aggregated track summary scoped to a single processing run."""

    __tablename__ = "tracks"
    __table_args__ = (
        UniqueConstraint("processing_run_id", "tracker_local_id", name="uq_run_tracker_id"),
        Index(
            "idx_tracks_filter",
            "video_id",
            "class_name",
            "first_seen_ms",
            "last_seen_ms",
        ),
    )

    id: str = Field(primary_key=True)
    processing_run_id: str = Field(foreign_key="processing_runs.id", nullable=False)
    video_id: str = Field(foreign_key="videos.id", nullable=False)
    tracker_local_id: int = Field(nullable=False)
    class_name: str = Field(nullable=False)
    first_seen_ms: int = Field(nullable=False)
    last_seen_ms: int = Field(nullable=False)
    num_observations: int = Field(nullable=False)
    avg_confidence: float = Field(nullable=False)


class Observation(SQLModel, table=True):
    """Single-frame bounding box observation belonging to a Track."""

    __tablename__ = "observations"
    __table_args__ = (
        UniqueConstraint("track_id", "frame_index", name="uq_track_frame"),
        Index("idx_obs_track_time", "track_id", "timestamp_ms"),
    )

    id: int | None = Field(default=None, primary_key=True)
    track_id: str = Field(foreign_key="tracks.id", nullable=False)
    frame_index: int = Field(nullable=False)
    timestamp_ms: int = Field(nullable=False)
    x1: float = Field(nullable=False)
    y1: float = Field(nullable=False)
    x2: float = Field(nullable=False)
    y2: float = Field(nullable=False)
    confidence: float = Field(nullable=False)
