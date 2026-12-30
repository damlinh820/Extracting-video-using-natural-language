# Implementation Status — Camera Object Timeline & Retrieval (MVP 1)

Checklist theo dõi tiến độ triển khai theo `plan.md` (Phase 0 -> Phase 5).

## Phase 0 — Bootstrap & data contract
- [x] Khởi tạo `docs/implementation_status.md` trước khi code
- [x] Khởi tạo cấu trúc repo, `pyproject.toml`, `.gitignore`, `.env.example`, `configs/default.yaml`
- [x] Cài đặt `.venv` (Python 3.12 via `uv`) với `torch==2.11.0+cu128`, `ultralytics==8.4.264`, `lap==0.5.14`
- [x] Tạo Pydantic schemas (`backend/schemas/`) và core settings/security/logging (`backend/core/`)
- [x] Tạo test fixtures (`scripts/generate_test_videos.py`: `empty_scene.mp4`, `corrupted.mp4`, `vfr_test.mp4`, `synthetic_warehouse_demo.mp4` + GT CSV)

## Phase 1 — Upload, probe, timebase
- [x] `backend/pipeline/probe.py`: `ffprobe` metadata, VFR detection & per-frame PTS extraction
- [x] `backend/pipeline/source.py`: `FileVideoSource` + `RTSPVideoSource` placeholder
- [x] `backend/db/models.py` & `backend/db/session.py`: SQLModel schema & SQLite WAL + FK
- [x] `backend/api/videos.py`: upload, SHA-256, duplicate notice (`duplicate_of_video_id`), HTTP `206` Range stream
- [x] `tests/test_timebase.py` passed

## Phase 2 — Detection & tracking
- [x] `backend/pipeline/detector_tracker.py`: Ultralytics YOLO + ByteTrack (`persist=True`, isolated state per run, bbox clamp/NaN check)
- [x] `backend/pipeline/renderer.py`: optional annotated diagnostic video renderer
- [x] `scripts/smoke_test.py` passed (`cuda:0` + `cpu` fallback)

## Phase 3 — Persistence & job lifecycle
- [x] `backend/pipeline/observation_writer.py`: batch insert observations + track summary aggregation
- [x] `backend/pipeline/job_runner.py`: single-worker queue, startup recovery, failed cleanup
- [x] `backend/api/jobs.py`: process, run status, retry (new `run_id`)
- [x] `tests/test_schema.py` passed

## Phase 4 — Search API & frontend
- [x] `backend/db/queries.py`: search tracks (default latest completed run), interval overlap
- [x] `backend/api/tracks.py` & `backend/api/exports.py`: search/details/observations/JSON & CSV export
- [x] `backend/main.py`: FastAPI lifespan, `/api/health`, static frontend `/` & `/static`
- [x] `frontend/{index.html,styles.css,app.js}`: 3-panel UI, HTML5 video + Canvas BBox overlay + timeline
- [x] `tests/test_queries.py`, `tests/test_api.py`, `tests/test_e2e_pipeline.py` (T01–T14) passed (`12 passed`)

## Phase 5 — Evaluation / QA / packaging
- [x] `scripts/benchmark.py` & `scripts/export_tracks.py`
- [x] `docs/evaluation.md` với số đo thật (`cuda:0` stride 1/2, `cpu` stride 1) & blocker thiếu footage kho thật
- [x] `docs/architecture.md`, `docs/api.md`, `docs/test_matrix.md`, `docs/known_limitations.md`, `README.md`
- [x] Final `ruff`, `pytest`, `smoke_test.py`, và HTTP live server probe passed

## Files Created
- Config & packaging: `.gitignore`, `.env.example`, `configs/default.yaml`, `pyproject.toml`, `README.md`
- Backend Core & Schemas: `backend/__init__.py`, `backend/main.py`, `backend/core/{__init__.py,settings.py,security.py,logging.py}`, `backend/schemas/{__init__.py,video.py,job.py,track.py}`
- Backend DB & API: `backend/db/{__init__.py,models.py,session.py,queries.py}`, `backend/api/{__init__.py,videos.py,jobs.py,tracks.py,exports.py}`
- Backend Pipeline: `backend/pipeline/{__init__.py,probe.py,source.py,detector_tracker.py,renderer.py,observation_writer.py,job_runner.py}`
- Frontend: `frontend/{index.html,styles.css,app.js}`
- Scripts & Tests: `scripts/{generate_test_videos.py,smoke_test.py,benchmark.py,export_tracks.py}`, `tests/{test_timebase.py,test_schema.py,test_queries.py,test_api.py,test_e2e_pipeline.py}`
- Documentation: `docs/{implementation_status.md,architecture.md,api.md,test_matrix.md,evaluation.md,known_limitations.md}`
