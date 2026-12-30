"""Smoke test verifying Ultralytics YOLO + ByteTrack on real/synthetic MP4 and pinning info."""

from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path

import ultralytics

from backend.core.settings import get_settings
from backend.pipeline.detector_tracker import UltralyticsDetectorTracker, resolve_device
from backend.pipeline.probe import probe_video
from backend.pipeline.source import FileVideoSource


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_model_cached(model_path: Path) -> Path:
    model_path.parent.mkdir(parents=True, exist_ok=True)
    if model_path.exists():
        return model_path
    from ultralytics import YOLO

    # Load by filename so Ultralytics downloads into cwd or cache, then move to data/models/
    model_name = model_path.name
    YOLO(model_name)
    cwd_copy = Path.cwd() / model_name
    if cwd_copy.exists():
        shutil.move(str(cwd_copy), str(model_path))
    return model_path if model_path.exists() else Path(model_name)


def run_smoke(video_path: Path, device: str = "auto", max_frames: int = 120) -> dict:
    settings = get_settings()
    model_file = ensure_model_cached(settings.resolved_model_path)
    probe = probe_video(video_path)
    source = FileVideoSource(video_path, duration_ms=probe.duration_ms, fps=probe.fps)

    tracker = UltralyticsDetectorTracker(
        model_path=model_file,
        tracker_config=settings.tracker_config,
        conf=settings.conf_threshold,
        device=device,
        allowed_classes=settings.allowed_classes,
    )
    tracker.reset()

    frames = 0
    detections_total = 0
    track_ids: set[int] = set()
    classes_seen: set[str] = set()
    for pkt in source:
        dets = tracker.track_frame(pkt.frame, pkt.frame_index, pkt.timestamp_ms)
        detections_total += len(dets)
        for d in dets:
            classes_seen.add(d.class_name)
            if d.tracker_local_id is not None:
                track_ids.add(d.tracker_local_id)
        frames += 1
        if frames >= max_frames:
            break

    model_sha = sha256_file(model_file) if model_file.exists() else "cached_by_ultralytics"
    return {
        "ultralytics_version": ultralytics.__version__,
        "device_resolved": resolve_device(device),
        "model_path": str(model_file),
        "model_sha256": model_sha,
        "frames_processed": frames,
        "detections_total": detections_total,
        "unique_track_ids": sorted(track_ids),
        "classes_seen": sorted(classes_seen),
    }


def main() -> int:
    sample = Path("data/uploads/synthetic_warehouse_demo.mp4")
    if not sample.exists():
        sample = Path("tests/fixtures/synthetic_warehouse_demo.mp4")
    if not sample.exists():
        print("Missing synthetic_warehouse_demo.mp4. Run scripts/generate_test_videos.py first.")
        return 1

    print("Running smoke test on device=auto...")
    res_auto = run_smoke(sample, device="auto", max_frames=120)
    print(res_auto)

    print("Running CPU fallback smoke test on device=cpu...")
    res_cpu = run_smoke(sample, device="cpu", max_frames=45)
    print(res_cpu)

    if res_auto["detections_total"] == 0 or not res_auto["unique_track_ids"]:
        print("WARNING: Smoke test produced 0 tracked detections!")
        return 2
    print("SMOKE TEST PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
