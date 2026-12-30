"""FFprobe-based video validation, metadata extraction, and per-frame PTS timebase."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path


class VideoProbeError(ValueError):
    """Raised when a video file cannot be probed or fails integrity checks."""


@dataclass(slots=True)
class VideoProbeResult:
    """Validated metadata extracted from a media container."""

    width: int
    height: int
    fps: float
    duration_ms: int
    codec_name: str
    is_vfr: bool
    nb_frames_estimate: int | None


def check_ffmpeg_tools() -> dict[str, bool]:
    """Check whether ffmpeg and ffprobe executables are available on PATH."""
    return {
        "ffmpeg": shutil.which("ffmpeg") is not None,
        "ffprobe": shutil.which("ffprobe") is not None,
    }


def _parse_rate(rate_str: str | None) -> float | None:
    if not rate_str or rate_str in {"0/0", "N/A"}:
        return None
    try:
        val = float(Fraction(rate_str))
        return val if val > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


def probe_video(path: Path) -> VideoProbeResult:
    """Run ffprobe to extract and validate container/stream metadata."""
    if not path.exists() or not path.is_file():
        raise VideoProbeError(f"Video file does not exist: {path}")
    if shutil.which("ffprobe") is None:
        raise VideoProbeError("ffprobe không tìm thấy trên PATH.")

    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_streams",
        "-show_format",
        "-of",
        "json",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        err = proc.stderr.strip() or "ffprobe failed"
        raise VideoProbeError(f"File video không hợp lệ hoặc bị hỏng: {err}")

    try:
        payload = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise VideoProbeError("ffprobe trả về JSON không hợp lệ.") from exc

    streams = payload.get("streams") or []
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    if not video_streams:
        raise VideoProbeError("File không chứa video stream hợp lệ.")

    stream = video_streams[0]
    width = int(stream.get("width") or 0)
    height = int(stream.get("height") or 0)
    if width <= 0 or height <= 0:
        raise VideoProbeError("Kích thước video không hợp lệ (width/height <= 0).")

    r_fps = _parse_rate(stream.get("r_frame_rate"))
    avg_fps = _parse_rate(stream.get("avg_frame_rate"))
    fps = avg_fps or r_fps
    if fps is None or fps <= 0:
        raise VideoProbeError("Không xác định được FPS hợp lệ của video.")

    is_vfr = False
    if r_fps and avg_fps and max(r_fps, avg_fps) > 0:
        rel_diff = abs(r_fps - avg_fps) / max(r_fps, avg_fps)
        is_vfr = rel_diff > 0.02

    fmt = payload.get("format") or {}
    raw_duration = stream.get("duration") or fmt.get("duration")
    try:
        duration_sec = float(raw_duration) if raw_duration is not None else 0.0
    except (TypeError, ValueError):
        duration_sec = 0.0

    if duration_sec <= 0:
        raise VideoProbeError("Thời lượng video bằng 0 hoặc không đọc được.")

    duration_ms = max(1, int(round(duration_sec * 1000.0)))

    nb_frames_raw = stream.get("nb_frames")
    nb_frames_estimate: int | None = None
    if nb_frames_raw is not None:
        try:
            nb_frames_estimate = int(nb_frames_raw)
        except (TypeError, ValueError):
            nb_frames_estimate = None
    if nb_frames_estimate is None or nb_frames_estimate <= 0:
        nb_frames_estimate = max(1, int(round(duration_sec * fps)))

    codec_name = str(stream.get("codec_name") or "unknown")

    return VideoProbeResult(
        width=width,
        height=height,
        fps=round(fps, 4),
        duration_ms=duration_ms,
        codec_name=codec_name,
        is_vfr=is_vfr,
        nb_frames_estimate=nb_frames_estimate,
    )


def extract_frame_pts_ms(path: Path, timeout_sec: int = 120) -> list[int]:
    """Extract per-frame presentation timestamps (ms) via ffprobe for accurate VFR/CFR timing."""
    if shutil.which("ffprobe") is None:
        return []

    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "frame=best_effort_timestamp_time,pts_time",
        "-of",
        "csv=p=0",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec)
    if proc.returncode != 0:
        return []

    timestamps_ms: list[int] = []
    last_ms = 0
    for line in proc.stdout.splitlines():
        raw = line.strip()
        if not raw:
            continue
        parts = [p.strip() for p in raw.split(",") if p.strip() and p.strip() != "N/A"]
        if not parts:
            continue
        # ffprobe outputs pts_time,best_effort_timestamp_time; prefer best_effort when present
        chosen = parts[-1]
        try:
            sec = float(chosen)
        except ValueError:
            continue
        ms = max(0, int(round(sec * 1000.0)))
        if timestamps_ms and ms < last_ms:
            ms = last_ms
        last_ms = ms
        timestamps_ms.append(ms)
    return timestamps_ms
