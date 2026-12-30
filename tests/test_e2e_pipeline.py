"""End-to-end pipeline test with real Ultralytics YOLO + ByteTrack on synthetic demo clip."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from backend.core.settings import Settings
from backend.main import create_app

FIXTURES = Path(__file__).resolve().parent / "fixtures"
REPO_ROOT = Path(__file__).resolve().parents[1]


def test_e2e_real_yolo_bytetrack_pipeline(tmp_path: Path) -> None:
    demo = FIXTURES / "synthetic_warehouse_demo.mp4"
    model_path = REPO_ROOT / "data" / "models" / "yolo11n.pt"
    assert demo.exists(), "Run scripts/generate_test_videos.py first."

    settings = Settings(
        project_root=tmp_path,
        data_dir=Path("data"),
        db_path=Path("data/db/e2e.db"),
        model_path=str(model_path if model_path.exists() else "yolo11n.pt"),
        conf_threshold=0.25,
        device="auto",
        frame_stride=1,
    )
    app = create_app(settings=settings)

    with TestClient(app) as client:
        with demo.open("rb") as fh:
            up = client.post(
                "/api/videos",
                files={"file": ("synthetic_warehouse_demo.mp4", fh, "video/mp4")},
            )
        assert up.status_code == 201, up.text
        vid = up.json()
        video_id = vid["id"]
        assert vid["duration_ms"] >= 29_000

        # T11: enqueue 2 concurrent jobs for same video, verify sequential execution & isolated runs
        p1 = client.post(
            f"/api/videos/{video_id}/process",
            json={"frame_stride": 2, "render_annotated": False},
        )
        p2 = client.post(
            f"/api/videos/{video_id}/process",
            json={"frame_stride": 1, "render_annotated": False},
        )
        assert p1.status_code == 202
        assert p2.status_code == 202
        run1_id = p1.json()["id"]
        run2_id = p2.json()["id"]
        assert run1_id != run2_id

        deadline = time.time() + 120.0
        while time.time() < deadline:
            r1 = client.get(f"/api/runs/{run1_id}").json()
            r2 = client.get(f"/api/runs/{run2_id}").json()
            if r1["status"] in {"completed", "failed"} and r2["status"] in {"completed", "failed"}:
                break
            time.sleep(0.25)

        assert r1["status"] == "completed", r1
        assert r2["status"] == "completed", r2

        # Default search returns tracks from latest completed run (run2)
        all_tracks = client.get(f"/api/tracks?video_id={video_id}&limit=100").json()
        assert all_tracks["total"] >= 2
        assert all(t["run_id"] == run2_id for t in all_tracks["items"])

        # Person filter around 2s-9s finds person track
        p_tracks = client.get(
            f"/api/tracks?video_id={video_id}&class_name=person&from_ms=2000&to_ms=9000"
        ).json()
        assert p_tracks["total"] >= 1
        first_person = p_tracks["items"][0]
        assert first_person["clip_start_ms"] == max(0, first_person["first_seen_ms"] - 3000)

        # Bus filter finds bus appearances
        b_tracks = client.get(f"/api/tracks?video_id={video_id}&class_name=bus").json()
        assert b_tracks["total"] >= 1
