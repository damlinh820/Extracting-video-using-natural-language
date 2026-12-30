"""Phase 1 tests: ffprobe validation, PTS timebase extraction, VFR handling, corrupted MP4."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.pipeline.probe import VideoProbeError, extract_frame_pts_ms, probe_video
from backend.pipeline.source import FileVideoSource, RTSPVideoSource

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_probe_valid_mp4() -> None:
    path = FIXTURES / "empty_scene.mp4"
    res = probe_video(path)
    assert res.width == 640
    assert res.height == 480
    assert abs(res.fps - 15.0) < 0.2
    assert 4800 <= res.duration_ms <= 5200
    assert not res.is_vfr


def test_probe_corrupted_file_raises() -> None:
    path = FIXTURES / "corrupted.mp4"
    with pytest.raises(VideoProbeError):
        probe_video(path)


def test_probe_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(VideoProbeError):
        probe_video(tmp_path / "does_not_exist.mp4")


def test_vfr_pts_timebase_is_monotonic_and_non_uniform() -> None:
    path = FIXTURES / "vfr_test.mp4"
    res = probe_video(path)
    pts_list = extract_frame_pts_ms(path)
    assert len(pts_list) >= 18
    assert pts_list == sorted(pts_list)
    assert pts_list[-1] <= res.duration_ms + 300

    # Verify consecutive frame intervals are not constant (VFR property)
    deltas = [pts_list[i + 1] - pts_list[i] for i in range(len(pts_list) - 1)]
    assert max(deltas) - min(deltas) >= 100

    source = FileVideoSource(path, duration_ms=res.duration_ms, fps=res.fps, pts_table_ms=pts_list)
    packets = list(source)
    assert len(packets) == len(pts_list)
    assert [p.timestamp_ms for p in packets] == [min(ts, res.duration_ms) for ts in pts_list]


def test_rtsp_source_placeholder_raises_not_implemented() -> None:
    src = RTSPVideoSource("rtsp://127.0.0.1:8554/cam1")
    with pytest.raises(NotImplementedError):
        iter(src)
