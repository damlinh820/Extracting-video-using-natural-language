"""Application settings combining configs/default.yaml and environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "configs" / "default.yaml"


def _load_yaml_defaults(config_path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    if not config_path.exists():
        return {}
    with config_path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        return {}
    return data


class Settings(BaseSettings):
    """Runtime settings for the MVP 1 backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_host: str = "127.0.0.1"
    app_port: int = 8000
    log_level: str = "INFO"

    project_root: Path = PROJECT_ROOT
    data_dir: Path = Path("data")
    db_path: Path = Path("data/db/app.db")
    max_upload_bytes: int = 524_288_000

    model_path: str = "data/models/yolo11n.pt"
    tracker_config: str = "bytetrack.yaml"
    device: str = "auto"
    conf_threshold: float = 0.25
    frame_stride: int = 1
    clip_padding_ms: int = 3000
    batch_insert_size: int = 500
    progress_update_interval_frames: int = 15
    allowed_classes: list[str] = Field(
        default_factory=lambda: ["person", "bicycle", "car", "motorcycle", "bus", "truck"]
    )

    def resolve_path(self, path_like: str | Path) -> Path:
        p = Path(path_like)
        return p if p.is_absolute() else (self.project_root / p).resolve()

    @property
    def resolved_data_dir(self) -> Path:
        return self.resolve_path(self.data_dir)

    @property
    def uploads_dir(self) -> Path:
        return self.resolved_data_dir / "uploads"

    @property
    def outputs_dir(self) -> Path:
        return self.resolved_data_dir / "outputs"

    @property
    def models_dir(self) -> Path:
        return self.resolved_data_dir / "models"

    @property
    def resolved_db_path(self) -> Path:
        return self.resolve_path(self.db_path)

    @property
    def resolved_model_path(self) -> Path:
        return self.resolve_path(self.model_path)

    def ensure_directories(self) -> None:
        for directory in (
            self.resolved_data_dir,
            self.uploads_dir,
            self.outputs_dir,
            self.models_dir,
            self.resolved_db_path.parent,
        ):
            directory.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings initialized from YAML defaults and environment."""
    yaml_cfg = _load_yaml_defaults()
    kwargs: dict[str, Any] = {}
    mapping = {
        "model_path": "model_path",
        "tracker_config": "tracker_config",
        "conf": "conf_threshold",
        "device": "device",
        "frame_stride": "frame_stride",
        "allowed_classes": "allowed_classes",
        "clip_padding_ms": "clip_padding_ms",
        "max_upload_bytes": "max_upload_bytes",
        "batch_insert_size": "batch_insert_size",
        "progress_update_interval_frames": "progress_update_interval_frames",
    }
    for yaml_key, field_name in mapping.items():
        if yaml_key in yaml_cfg and yaml_cfg[yaml_key] is not None:
            kwargs[field_name] = yaml_cfg[yaml_key]
    return Settings(**kwargs)
