"""API contract tests covering upload, Range stream, validation, 404, export, and security."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from backend.core.settings import Settings
from backend.main import create_app
from backend.pipeline.detector_tracker import DetectorTracker, NormalizedDetection

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class _MockDetector(DetectorTracker):
    model_version = "mock-1.0"

    def __init__(self, empty: bool = False, multi: bool = False) -> None:
        self.empty = empty
        self.multi = multi

    def reset(self) -> None:
        pass

    def track_frame(self, frame, frame_index: int, timestamp_ms: int) -> list[NormalizedDetection]:
        if self.empty:
            return []
        dets = [
            NormalizedDetection(
                frame_index=frame_index,
                timestamp_ms=timestamp_ms,
                tracker_local_id=1,
                class_name="person",
                confidence=0.88,
                x1=50.0,
                y1=60.0,
                x2=140.0,
                y2=260.0,
            )
        ]
        if self.multi:
            dets.extend(
                [
                    NormalizedDetection(
                        frame_index=frame_index,
                        timestamp_ms=timestamp_ms,
                        tracker_local_id=2,
                        class_name="car",
                        confidence=0.92,
                        x1=200.0,
                        y1=120.0,
                        x2=360.0,
                        y2=280.0,
                    ),
                    NormalizedDetection(
                        frame_index=frame_index,
                        timestamp_ms=timestamp_ms,
                        tracker_local_id=3,
                        class_name="motorcycle",
                        confidence=0.79,
                        x1=380.0,
                        y1=150.0,
                        x2=460.0,
                        y2=260.0,
                    ),
                ]
            )
        return dets


def _make_test_app(
    tmp_path: Path, empty_detections: bool = False, multi_detections: bool = False
):
    settings = Settings(
        project_root=tmp_path,
        data_dir=Path("data"),
        db_path=Path("data/db/test_api.db"),
        max_upload_bytes=10 * 1024 * 1024,
    )
    return create_app(
        settings=settings,
        detector_factory=lambda _s, _cfg: _MockDetector(
            empty=empty_detections, multi=multi_detections
        ),
    )


def test_api_upload_stream_process_tracks_export(tmp_path: Path) -> None:
    app = _make_test_app(tmp_path)
    sample = FIXTURES / "empty_scene.mp4"

    with TestClient(app) as client:
        # Health check
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["ffprobe_available"] is True

        # Static index served
        idx = client.get("/")
        assert idx.status_code == 200
        assert "Camera Object Timeline" in idx.text

        # Upload MP4
        with sample.open("rb") as fh:
            up = client.post(
                "/api/videos",
                files={"file": ("warehouse_clip.mp4", fh, "video/mp4")},
            )
        assert up.status_code == 201, up.text
        vid = up.json()
        video_id = vid["id"]
        assert vid["width"] == 640
        assert vid["height"] == 480

        # Duplicate upload with same sha256 does not overwrite silently
        with sample.open("rb") as fh:
            up2 = client.post(
                "/api/videos",
                files={"file": ("warehouse_clip_copy.mp4", fh, "video/mp4")},
            )
        assert up2.status_code == 201
        assert up2.json()["id"] != video_id
        assert up2.json()["duplicate_of_video_id"] == video_id

        # HTTP Range stream (T13 / Phase 1)
        r = client.get(f"/api/videos/{video_id}/stream", headers={"Range": "bytes=0-1023"})
        assert r.status_code == 206
        assert r.headers["accept-ranges"] == "bytes"
        assert r.headers["content-range"].startswith("bytes 0-1023/")
        assert len(r.content) == 1024

        # Trigger processing
        proc = client.post(f"/api/videos/{video_id}/process", json={})
        assert proc.status_code == 202
        run_id = proc.json()["id"]

        # Poll until completed
        deadline = time.time() + 10.0
        status_val = "queued"
        while time.time() < deadline:
            r_run = client.get(f"/api/runs/{run_id}")
            assert r_run.status_code == 200
            status_val = r_run.json()["status"]
            if status_val in {"completed", "failed"}:
                break
            time.sleep(0.1)
        assert status_val == "completed"

        # Query tracks
        t_res = client.get(f"/api/tracks?video_id={video_id}&class_name=person")
        assert t_res.status_code == 200
        t_data = t_res.json()
        assert t_data["total"] == 1
        track = t_data["items"][0]
        assert track["clip_start_ms"] == max(0, track["first_seen_ms"] - 3000)

        # Observations
        obs_res = client.get(f"/api/tracks/{track['track_id']}/observations")
        assert obs_res.status_code == 200
        assert len(obs_res.json()) == track["num_observations"]

        # Export JSON & CSV
        exp_json = client.get(f"/api/videos/{video_id}/export?format=json")
        assert exp_json.status_code == 200
        assert len(exp_json.json()["tracks"]) == 1

        exp_csv = client.get(f"/api/videos/{video_id}/export?format=csv")
        assert exp_csv.status_code == 200
        assert "tracker_local_id" in exp_csv.text

        # Retry creates a new run_id without overwriting prior run
        retry = client.post(f"/api/runs/{run_id}/retry")
        assert retry.status_code == 202
        assert retry.json()["id"] != run_id


def test_api_security_and_error_cases(tmp_path: Path) -> None:
    app = _make_test_app(tmp_path, empty_detections=True)
    corrupted = FIXTURES / "corrupted.mp4"

    with TestClient(app) as client:
        # T06: missing track -> 404
        assert client.get("/api/tracks/nonexistent-uuid").status_code == 404

        # T08: corrupted MP4 -> 400
        with corrupted.open("rb") as fh:
            bad = client.post(
                "/api/videos",
                files={"file": ("corrupted.mp4", fh, "video/mp4")},
            )
        assert bad.status_code == 400

        # Unsupported extension -> 400
        bad_ext = client.post(
            "/api/videos",
            files={"file": ("../../etc/passwd.txt", b"hello", "text/plain")},
        )
        assert bad_ext.status_code == 400

        # T14: unsafe class_name -> 400
        bad_cls = client.get("/api/tracks?class_name=person';DROP TABLE tracks;--")
        assert bad_cls.status_code == 400

        # T07: empty detections video -> 0 tracks, completed
        empty_clip = FIXTURES / "empty_scene.mp4"
        with empty_clip.open("rb") as fh:
            up = client.post(
                "/api/videos",
                files={"file": ("empty_scene.mp4", fh, "video/mp4")},
            )
        assert up.status_code == 201
        vid_id = up.json()["id"]
        proc = client.post(f"/api/videos/{vid_id}/process", json={})
        run_id = proc.json()["id"]

        deadline = time.time() + 10.0
        while time.time() < deadline:
            r_run = client.get(f"/api/runs/{run_id}").json()
            if r_run["status"] in {"completed", "failed"}:
                break
            time.sleep(0.1)
        assert r_run["status"] == "completed"
        assert client.get(f"/api/tracks?video_id={vid_id}").json()["total"] == 0


def test_api_video_observations_multi_object_same_frame(tmp_path: Path) -> None:
    app = _make_test_app(tmp_path, multi_detections=True)
    sample = FIXTURES / "empty_scene.mp4"

    with TestClient(app) as client:
        with sample.open("rb") as fh:
            up = client.post(
                "/api/videos",
                files={"file": ("multi_obj.mp4", fh, "video/mp4")},
            )
        assert up.status_code == 201
        vid_id = up.json()["id"]

        proc = client.post(f"/api/videos/{vid_id}/process", json={})
        assert proc.status_code == 202
        run_id = proc.json()["id"]

        deadline = time.time() + 10.0
        while time.time() < deadline:
            r_run = client.get(f"/api/runs/{run_id}").json()
            if r_run["status"] in {"completed", "failed"}:
                break
            time.sleep(0.1)
        assert r_run["status"] == "completed"

        all_obs = client.get(f"/api/videos/{vid_id}/observations")
        assert all_obs.status_code == 200
        rows = all_obs.json()
        # Frame 0 must contain all 3 concurrent objects (person, car, motorcycle)
        frame0_classes = {row["class_name"] for row in rows if row["frame_index"] == 0}
        assert frame0_classes == {"person", "car", "motorcycle"}

        car_obs = client.get(f"/api/videos/{vid_id}/observations?class_name=car")
        assert car_obs.status_code == 200
        car_rows = car_obs.json()
        assert len(car_rows) > 0
        assert all(row["class_name"] == "car" and row["tracker_local_id"] == 2 for row in car_rows)
