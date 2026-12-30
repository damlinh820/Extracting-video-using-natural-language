"""Benchmark and accuracy evaluation script for MVP 1."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import statistics
import sys
import tempfile
import time
import uuid
from collections import Counter
from pathlib import Path

import psutil
import torch
import ultralytics
from sqlmodel import Session, select

from backend.core.settings import get_settings
from backend.db.models import ProcessingRun, Track, Video
from backend.db.session import create_sqlite_engine, init_db
from backend.pipeline.detector_tracker import UltralyticsDetectorTracker, resolve_device
from backend.pipeline.job_runner import utc_now_iso
from backend.pipeline.observation_writer import ObservationWriter
from backend.pipeline.probe import probe_video
from backend.pipeline.source import FileVideoSource


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * (pct / 100.0)
    f = int(k)
    c = min(f + 1, len(s) - 1)
    if f == c:
        return round(s[f], 2)
    return round(s[f] * (c - k) + s[c] * (k - f), 2)


def evaluate_against_gt(tracks: list[Track], gt_csv: Path) -> dict:
    gt_rows: list[dict] = []
    with gt_csv.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            gt_rows.append(
                {
                    "video_id": row["video_id"],
                    "class_name": row["class"].strip(),
                    "object_instance": row["object_instance"].strip(),
                    "start_ms": int(row["start_ms"]),
                    "end_ms": int(row["end_ms"]),
                }
            )

    matched = 0
    fragmentations: list[int] = []
    ts_errors_ms: list[float] = []
    passage_details: list[dict] = []

    for gt in gt_rows:
        gt_len = max(1, gt["end_ms"] - gt["start_ms"])
        candidates = []
        for trk in tracks:
            if trk.class_name != gt["class_name"]:
                continue
            ov_start = max(trk.first_seen_ms, gt["start_ms"])
            ov_end = min(trk.last_seen_ms, gt["end_ms"])
            overlap = max(0, ov_end - ov_start)
            max_end = max(trk.last_seen_ms, gt["end_ms"])
            min_start = min(trk.first_seen_ms, gt["start_ms"])
            union = max(1, max_end - min_start)
            tiou = overlap / union
            coverage = overlap / gt_len
            if tiou >= 0.3 or coverage >= 0.3:
                candidates.append((trk, tiou, overlap))

        if candidates:
            matched += 1
            fragmentations.append(len(candidates))
            best_trk = max(candidates, key=lambda x: x[2])[0]
            err = abs(best_trk.first_seen_ms - gt["start_ms"])
            ts_errors_ms.append(float(err))
            passage_details.append(
                {
                    "object_instance": gt["object_instance"],
                    "class": gt["class_name"],
                    "gt_window_ms": [gt["start_ms"], gt["end_ms"]],
                    "matched_tracks": len(candidates),
                    "best_pred_window_ms": [best_trk.first_seen_ms, best_trk.last_seen_ms],
                    "first_seen_abs_err_ms": err,
                }
            )
        else:
            passage_details.append(
                {
                    "object_instance": gt["object_instance"],
                    "class": gt["class_name"],
                    "gt_window_ms": [gt["start_ms"], gt["end_ms"]],
                    "matched_tracks": 0,
                    "best_pred_window_ms": None,
                    "first_seen_abs_err_ms": None,
                }
            )

    total_gt = len(gt_rows)
    return {
        "gt_passages": total_gt,
        "matched_passages": matched,
        "passage_recall": round(matched / total_gt, 4) if total_gt else None,
        "mean_fragmentation": round(statistics.mean(fragmentations), 3) if fragmentations else None,
        "timestamp_error_p50_ms": _percentile(ts_errors_ms, 50.0),
        "timestamp_error_p95_ms": _percentile(ts_errors_ms, 95.0),
        "passages": passage_details,
    }


def run_benchmark(
    video_path: Path,
    gt_csv: Path | None = None,
    device: str = "auto",
    stride: int = 1,
    conf: float = 0.25,
) -> dict:
    settings = get_settings()
    probe = probe_video(video_path)
    video_sha = sha256_file(video_path)

    model_path = settings.resolved_model_path
    model_arg: str | Path = model_path if model_path.exists() else Path(settings.model_path).name
    resolved_dev = resolve_device(device)
    is_cuda = resolved_dev.startswith("cuda") and torch.cuda.is_available()
    if is_cuda:
        torch.cuda.reset_peak_memory_stats()

    proc = psutil.Process(os.getpid())
    rss_start = proc.memory_info().rss
    rss_peak = rss_start

    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "bench.db"
        engine = create_sqlite_engine(db_path)
        init_db(engine)
        try:
            vid_id = f"vid_{uuid.uuid4().hex[:8]}"
            run_id = f"run_{uuid.uuid4().hex[:8]}"
            detector = UltralyticsDetectorTracker(
                model_path=model_arg,
                tracker_config=settings.tracker_config,
                conf=conf,
                device=resolved_dev,
                allowed_classes=settings.allowed_classes,
            )
            detector.reset()

            source = FileVideoSource(video_path, duration_ms=probe.duration_ms, fps=probe.fps)
            t0 = time.perf_counter()
            frames_decoded = 0
            frames_inferred = 0
            obs_count = 0

            with Session(engine) as session:
                session.add(
                    Video(
                        id=vid_id,
                        original_filename=video_path.name,
                        stored_path=video_path.as_posix(),
                        sha256=video_sha,
                        duration_ms=probe.duration_ms,
                        fps=probe.fps,
                        width=probe.width,
                        height=probe.height,
                        is_vfr=probe.is_vfr,
                        created_at_utc=utc_now_iso(),
                    )
                )
                session.flush()
                session.add(
                    ProcessingRun(
                        id=run_id,
                        video_id=vid_id,
                        status="processing",
                        config_json=json.dumps(
                            {"stride": stride, "conf": conf, "device": resolved_dev}
                        ),
                        model_name=Path(settings.model_path).name,
                        model_version=detector.model_version,
                        started_at_utc=utc_now_iso(),
                    )
                )
                session.commit()

                writer = ObservationWriter(session, run_id=run_id, video_id=vid_id)
                for pkt in source:
                    frames_decoded += 1
                    if pkt.frame_index % stride == 0:
                        dets = detector.track_frame(pkt.frame, pkt.frame_index, pkt.timestamp_ms)
                        frames_inferred += 1
                        for d in dets:
                            if d.tracker_local_id is not None:
                                writer.add_detection(d)
                                obs_count += 1
                        writer.flush_if_needed()
                    rss_peak = max(rss_peak, proc.memory_info().rss)
                writer.finalize()

                tracks = list(
                    session.exec(select(Track).where(Track.processing_run_id == run_id)).all()
                )

            wall_sec = max(1e-6, time.perf_counter() - t0)
            with engine.connect() as conn:
                conn.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE);")
            wal_path = Path(f"{db_path}-wal")
            wal_bytes = wal_path.stat().st_size if wal_path.exists() else 0
            db_bytes = db_path.stat().st_size + wal_bytes
            gpu_peak_mb = (
                round(torch.cuda.max_memory_allocated() / (1024 * 1024), 2) if is_cuda else 0.0
            )
            video_sec = probe.duration_ms / 1000.0
            class_counts = Counter(t.class_name for t in tracks)

            report = {
                "environment": {
                    "os": platform.platform(),
                    "python": platform.python_version(),
                    "ultralytics": ultralytics.__version__,
                    "torch": torch.__version__,
                    "device_resolved": resolved_dev,
                    "gpu_name": torch.cuda.get_device_name(0) if is_cuda else None,
                },
                "control_variables": {
                    "video_path": video_path.as_posix(),
                    "video_sha256": video_sha,
                    "duration_ms": probe.duration_ms,
                    "fps": probe.fps,
                    "resolution": f"{probe.width}x{probe.height}",
                    "is_vfr": probe.is_vfr,
                    "model_path": str(model_arg),
                    "model_sha256": sha256_file(model_path) if model_path.exists() else None,
                    "tracker_config": settings.tracker_config,
                    "conf": conf,
                    "frame_stride": stride,
                },
                "performance": {
                    "wall_seconds": round(wall_sec, 3),
                    "frames_decoded": frames_decoded,
                    "frames_inferred": frames_inferred,
                    "inferred_fps": round(frames_inferred / wall_sec, 2),
                    "effective_video_fps": round(frames_decoded / wall_sec, 2),
                    "realtime_factor": round(video_sec / wall_sec, 2),
                    "ram_peak_mb": round(rss_peak / (1024 * 1024), 1),
                    "gpu_vram_peak_mb": gpu_peak_mb,
                    "db_size_bytes": db_bytes,
                    "db_bytes_per_video_min": round(db_bytes / max(1e-3, video_sec / 60.0), 1),
                },
                "tracking_summary": {
                    "total_tracks": len(tracks),
                    "total_observations": obs_count,
                    "tracks_by_class": dict(class_counts),
                },
            }
            if gt_csv is not None and gt_csv.exists():
                report["accuracy"] = evaluate_against_gt(tracks, gt_csv)
            return report
        finally:
            engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark MVP 1 YOLO + ByteTrack pipeline.")
    parser.add_argument("--video", required=True, help="Path to MP4 video")
    parser.add_argument("--gt-csv", default=None, help="Optional ground-truth passage CSV")
    parser.add_argument("--device", default="auto", help="auto | cpu | cuda:0")
    parser.add_argument("--stride", type=int, default=1, help="Inference frame stride")
    parser.add_argument("--conf", type=float, default=0.25, help="Confidence threshold")
    parser.add_argument("--json-out", default=None, help="Write JSON report to path")
    args = parser.parse_args()

    report = run_benchmark(
        video_path=Path(args.video),
        gt_csv=Path(args.gt_csv) if args.gt_csv else None,
        device=args.device,
        stride=args.stride,
        conf=args.conf,
    )
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    print(rendered)
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(rendered, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
