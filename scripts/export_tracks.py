"""CLI utility to export tracks and observations from SQLite DB to JSON or CSV."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from sqlmodel import Session

from backend.api.exports import build_export_payload
from backend.core.settings import get_settings
from backend.db.models import ProcessingRun, Video
from backend.db.queries import get_latest_completed_run
from backend.db.session import create_sqlite_engine


def main() -> int:
    parser = argparse.ArgumentParser(description="Export video track metadata from SQLite DB.")
    parser.add_argument("--video-id", required=True, help="Video ID in database")
    parser.add_argument(
        "--run-id", default=None, help="Optional run ID (defaults to latest completed)"
    )
    parser.add_argument("--format", choices=["json", "csv"], default="json")
    parser.add_argument("--out", required=True, help="Output file path")
    args = parser.parse_args()

    settings = get_settings()
    engine = create_sqlite_engine(settings.resolved_db_path)
    try:
        with Session(engine) as session:
            video = session.get(Video, args.video_id)
            if video is None:
                print(f"Video not found: {args.video_id}", file=sys.stderr)
                return 1
            if args.run_id:
                run = session.get(ProcessingRun, args.run_id)
            else:
                run = get_latest_completed_run(session, video.id)
            if run is None:
                print("No completed run found for video.", file=sys.stderr)
                return 1

            payload = build_export_payload(session, video, run, settings.clip_padding_ms)
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            if args.format == "json":
                out_path.write_text(
                    json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            else:
                with out_path.open("w", newline="", encoding="utf-8") as fh:
                    writer = csv.writer(fh)
                    writer.writerow(
                        [
                            "video_id",
                            "run_id",
                            "track_id",
                            "tracker_local_id",
                            "class_name",
                            "first_seen_ms",
                            "last_seen_ms",
                            "num_observations",
                            "avg_confidence",
                            "frame_index",
                            "timestamp_ms",
                            "x1",
                            "y1",
                            "x2",
                            "y2",
                            "obs_confidence",
                        ]
                    )
                    for t in payload["tracks"]:
                        for o in t["observations"]:
                            writer.writerow(
                                [
                                    video.id,
                                    run.id,
                                    t["track_id"],
                                    t["tracker_local_id"],
                                    t["class_name"],
                                    t["first_seen_ms"],
                                    t["last_seen_ms"],
                                    t["num_observations"],
                                    t["avg_confidence"],
                                    o["frame_index"],
                                    o["timestamp_ms"],
                                    o["bbox_xyxy"][0],
                                    o["bbox_xyxy"][1],
                                    o["bbox_xyxy"][2],
                                    o["bbox_xyxy"][3],
                                    o["confidence"],
                                ]
                            )
            print(f"Exported {len(payload['tracks'])} tracks to {out_path}")
            return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
