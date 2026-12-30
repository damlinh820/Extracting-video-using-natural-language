"""Prepare and audit the 2 locked-in datasets: UCA (on UCF-Crime) and TUMTraf VideoQA.

Cross-matches local UCF-Crime MP4 videos in data_dl/Anomaly-Videos-Part-1 against
UCA annotations (train/val/test), runs ffprobe on a balanced mini-benchmark subset
(prioritizing the test split to prevent data leakage), and audits the cloned
TraffiX-Qwen / TUMTraf VideoQA repository status.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VIDEO_ROOT = PROJECT_ROOT / "data_dl" / "Anomaly-Videos-Part-1" / "Anomaly-Videos-Part-1"
DEFAULT_UCA_JSON_DIR = PROJECT_ROOT / "data_dl" / "uca_annotations" / "UCF Annotation" / "json"
DEFAULT_TUMTRAF_REPO = PROJECT_ROOT / "data_dl" / "tumtraf_repo"
DEFAULT_MANIFEST_DIR = PROJECT_ROOT / "data_dl" / "manifests"


def probe_video_ffprobe(video_path: Path) -> dict[str, Any]:
    """Run ffprobe on a video file and extract duration, fps, resolution, and codec."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames",
        "-show_entries",
        "format=duration,size",
        "-of",
        "json",
        str(video_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return {"probe_ok": False, "error": proc.stderr.strip()}
    try:
        payload = json.loads(proc.stdout)
        stream = (payload.get("streams") or [{}])[0]
        fmt = payload.get("format") or {}
        fps_str = stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "0/1"
        num, den = (fps_str.split("/") + ["1"])[:2]
        fps = round(float(num) / float(den), 3) if float(den) > 0 else 0.0
        return {
            "probe_ok": True,
            "codec": stream.get("codec_name"),
            "width": int(stream.get("width") or 0),
            "height": int(stream.get("height") or 0),
            "fps": fps,
            "duration_s": round(float(fmt.get("duration") or 0.0), 3),
            "size_bytes": int(fmt.get("size") or video_path.stat().st_size),
        }
    except Exception as exc:
        return {"probe_ok": False, "error": str(exc)}


def load_uca_splits(uca_json_dir: Path) -> dict[str, dict[str, Any]]:
    """Load UCA train/val/test JSON files."""
    split_files = {
        "test": uca_json_dir / "UCFCrime_Test.json",
        "val": uca_json_dir / "UCFCrime_Val.json",
        "train": uca_json_dir / "UCFCrime_Train.json",
    }
    splits: dict[str, dict[str, Any]] = {}
    for split_name, path in split_files.items():
        if path.exists():
            splits[split_name] = json.loads(path.read_text(encoding="utf-8"))
        else:
            splits[split_name] = {}
    return splits


def build_manifests(
    video_root: Path,
    uca_json_dir: Path,
    tumtraf_repo: Path,
    manifest_dir: Path,
    per_class_limit: int = 6,
) -> dict[str, Any]:
    """Cross-match local videos with UCA splits, probe selected subset, and write manifests."""
    manifest_dir.mkdir(parents=True, exist_ok=True)
    local_videos = sorted(video_root.rglob("*.mp4"))
    local_by_stem = {p.stem: p for p in local_videos}

    local_counts_by_class = Counter(p.parent.name for p in local_videos)
    splits = load_uca_splits(uca_json_dir)

    matched_by_split: dict[str, list[dict[str, Any]]] = defaultdict(list)
    matched_by_class_split: dict[str, Counter[str]] = defaultdict(Counter)
    query_counts_by_split: Counter[str] = Counter()

    for split_name in ("test", "val", "train"):
        ann_map = splits.get(split_name, {})
        for vid_stem, ann in sorted(ann_map.items()):
            if vid_stem not in local_by_stem:
                continue
            vpath = local_by_stem[vid_stem]
            cls_name = vpath.parent.name
            sentences = ann.get("sentences") or []
            timestamps = ann.get("timestamps") or []
            n_queries = min(len(sentences), len(timestamps))
            matched_by_split[split_name].append(
                {
                    "video_id": vid_stem,
                    "class_name": cls_name,
                    "split": split_name,
                    "relative_path": vpath.relative_to(PROJECT_ROOT).as_posix(),
                    "uca_duration_s": float(ann.get("duration") or 0.0),
                    "num_queries": n_queries,
                    "timestamps": timestamps[:n_queries],
                    "sentences": sentences[:n_queries],
                }
            )
            matched_by_class_split[split_name][cls_name] += 1
            query_counts_by_split[split_name] += n_queries

    # Select balanced mini-benchmark (prioritizing test -> val -> train per class)
    selected_entries: list[dict[str, Any]] = []
    classes = sorted(local_counts_by_class.keys())
    for cls_name in classes:
        picked = 0
        for split_name in ("test", "val", "train"):
            candidates = [e for e in matched_by_split[split_name] if e["class_name"] == cls_name]
            # Sort deterministically by video_id, prefer videos with >= 2 queries
            candidates.sort(key=lambda x: (-min(x["num_queries"], 5), x["video_id"]))
            for item in candidates:
                if picked >= per_class_limit:
                    break
                probe = probe_video_ffprobe(PROJECT_ROOT / item["relative_path"])
                enriched = {**item, **probe}
                selected_entries.append(enriched)
                picked += 1
            if picked >= per_class_limit:
                break

    mini_json_path = manifest_dir / "uca_mini_benchmark.json"
    mini_json_path.write_text(
        json.dumps(selected_entries, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    mini_csv_path = manifest_dir / "uca_mini_benchmark.csv"
    with mini_csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "video_id",
                "class_name",
                "split",
                "relative_path",
                "codec",
                "width",
                "height",
                "fps",
                "duration_s",
                "uca_duration_s",
                "size_bytes",
                "num_queries",
                "probe_ok",
            ],
        )
        writer.writeheader()
        for entry in selected_entries:
            writer.writerow({k: entry.get(k) for k in writer.fieldnames})

    # Audit TUMTraf VideoQA repository status
    tumtraf_json_files = (
        sorted(p.relative_to(PROJECT_ROOT).as_posix() for p in tumtraf_repo.rglob("*.json"))
        if tumtraf_repo.exists()
        else []
    )
    tumtraf_video_files = (
        sorted(
            p.relative_to(PROJECT_ROOT).as_posix()
            for p in tumtraf_repo.rglob("*.mp4")
        )
        if tumtraf_repo.exists()
        else []
    )

    # Extract sample UCA record from first selected test video
    sample_uca = selected_entries[0] if selected_entries else None

    audit = {
        "dataset_1_uca_ucf_crime": {
            "local_video_root": video_root.relative_to(PROJECT_ROOT).as_posix(),
            "local_total_mp4": len(local_videos),
            "local_counts_by_class": dict(local_counts_by_class),
            "uca_annotation_totals": {k: len(v) for k, v in splits.items()},
            "matched_local_by_split": {k: len(v) for k, v in matched_by_split.items()},
            "matched_local_by_class_and_split": {
                k: dict(v) for k, v in matched_by_class_split.items()
            },
            "matched_queries_by_split": dict(query_counts_by_split),
            "mini_benchmark_count": len(selected_entries),
            "mini_benchmark_splits": dict(Counter(e["split"] for e in selected_entries)),
            "mini_benchmark_classes": dict(Counter(e["class_name"] for e in selected_entries)),
            "mini_benchmark_total_queries": sum(e["num_queries"] for e in selected_entries),
            "mini_benchmark_total_mb": round(
                sum(e.get("size_bytes", 0) for e in selected_entries) / (1024 * 1024), 2
            ),
            "mini_benchmark_all_probed_ok": all(e.get("probe_ok") for e in selected_entries),
            "sample_uca_record": sample_uca,
        },
        "dataset_2_tumtraf_videoqa": {
            "repo_cloned": tumtraf_repo.exists(),
            "repo_path": tumtraf_repo.relative_to(PROJECT_ROOT).as_posix(),
            "repo_url": "https://github.com/TraffiX-VideoQA/TraffiX-Qwen",
            "project_page": "https://traffix-videoqa.github.io/",
            "registration_portal": "https://a9-dataset.innovation-mobility.com/register",
            "public_json_files_in_repo": tumtraf_json_files,
            "public_video_files_in_repo": tumtraf_video_files,
            "raw_data_gated": len(tumtraf_video_files) == 0,
            "tuple_schema": "(object_id, norm_time_f, norm_center_x, norm_center_y)",
            "notes": (
                "Official TraffiX-Qwen baseline code and evaluation scripts (eval_tumtraf.py) "
                "are public and cloned; raw TUMTraf videos and TUMTraf_ViedeoQAs_*.json require "
                "academic registration at the TUMTraffic / A9 portal."
            ),
        },
    }

    audit_path = manifest_dir / "dataset_audit.json"
    audit_path.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare and audit UCA and TUMTraf datasets.")
    parser.add_argument("--per-class", type=int, default=6, help="Videos per class in mini-benchmark.")
    args = parser.parse_args()
    audit = build_manifests(
        video_root=DEFAULT_VIDEO_ROOT,
        uca_json_dir=DEFAULT_UCA_JSON_DIR,
        tumtraf_repo=DEFAULT_TUMTRAF_REPO,
        manifest_dir=DEFAULT_MANIFEST_DIR,
        per_class_limit=args.per_class,
    )
    print(json.dumps(audit["dataset_1_uca_ucf_crime"], indent=2, ensure_ascii=False)[:1800])
    print("\n--- TUMTraf Status ---")
    print(json.dumps(audit["dataset_2_tumtraf_videoqa"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
