# PLAN.md — Camera Object Timeline & Retrieval (MVP 1)

> Phiên bản: 1.0 · 28/12/2026 · Ngôn ngữ sản phẩm: Tiếng Việt  
> Mục tiêu: đưa file video camera vào hệ thống, phát hiện và theo dõi đối tượng, lưu metadata gắn timestamp, truy vấn lại đối tượng và phát đoạn video tương ứng.  
> **Ranh giới MVP 1:** *không* VLM, LLM, CLIP/embedding, vector DB, open-ended event detection, nhận dạng danh tính hay đa camera real-time. Các tầng này chỉ được chuẩn bị interface để bổ sung ở MVP sau.

## 0. Tóm tắt quyết định kiến trúc

Pipeline: `MP4 upload -> Probe/validate -> Decode frame -> YOLO detect + ByteTrack -> Normalize tracks -> SQLite metadata -> FastAPI query -> Web video player + timeline + bbox overlay`.

- **Domain thử nghiệm:** 1 camera tĩnh giám sát khu vực kho/bãi với người và phương tiện; mô hình vẫn có thể xử lý các class khác mà model hỗ trợ.
- **Nguồn dữ liệu:** 1–3 MP4 quay sẵn, không bắt buộc RTSP. Thiết kế source adapter để gắn RTSP sau.
- **Frame inference:** baseline xử lý *mọi frame được giải mã* (inference stride = 1), đo tốc độ/recall trước khi cân nhắc stride > 1. Không khẳng định sampling thưa không bỏ sót.
- **Detector/tracker:** Ultralytics YOLO pretrained + `bytetrack.yaml`, theo `model.track(frame, persist=True, tracker=...)` cho vòng đọc frame liên tục. Phiên bản và model file phải pin sau smoke test; kiểm tra điều khoản giấy phép trước dùng thương mại.
- **CSDL:** SQLite + SQLModel, lưu các lần quan sát và track summary riêng; dùng index theo video/class/timestamp. **Không** lưu 1 record sự kiện cho mỗi frame; một track có nhiều observations và một summary.
- **Backend:** Python 3.11/3.12, FastAPI, OpenCV hoặc PyAV/FFmpeg, SQLModel, Pydantic, pytest.
- **Frontend:** HTML/CSS/TypeScript hoặc Vanilla JS đơn giản; video HTML5 với bảng tìm kiếm, timeline và bbox overlay. Không cần framework frontend nặng.
- **Đồng hồ:** `timestamp_ms` theo thời gian tương đối từ đầu video. Video có `recorded_at_utc` *nullable* để sau này tính thời gian tuyệt đối. Nếu không có, tuyệt đối không bịa giờ camera.
- **IDs:** `track_id` chỉ có ý nghĩa trong `processing_run_id` / video, không phải danh tính thật và không đảm bảo bền qua che khuất.

## 1. Kịch bản người dùng và tiêu chí thành công

**Là người dùng**, tôi muốn tải một video kho, nhấn Process, rồi lọc `person`, `car` hoặc `truck`, chọn khoảng thời gian, thấy từng track cùng thời điểm đầu/cuối xuất hiện, click kết quả để phát video đúng đoạn và hiện bounding box + track ID.

### Acceptance criteria (bắt buộc)

- [ ] Upload và process ít nhất 1 MP4 (ví dụ 60–180 giây) thành công; UI cho thấy `queued/processing/completed/failed` và lỗi rõ ràng.
- [ ] Lưu file nguồn cùng `sha256`, FPS, width, height, duration_ms và đường dẫn tương đối nội bộ.
- [ ] Detection lưu `frame_index`, `timestamp_ms`, `class_name`, `confidence`, `bbox_xyxy`; tracking lưu `track_id` có namespace.
- [ ] Track summary có `first_seen_ms`, `last_seen_ms`, `class_name`, `num_observations`, `processing_run_id` và `video_id`.
- [ ] Truy vấn lọc theo video, class và khoảng thời gian trả về danh sách track hợp lệ theo điều kiện giao khoảng thời gian.
- [ ] Click track: player nhảy đến `max(0, first_seen_ms - 3000)` và phát được video nguồn; overlay bbox đồng bộ với timestamp (sai số <= 1 frame tại FPS gốc ở dữ liệu kiểm thử không VFR).
- [ ] Export metadata dạng JSON/CSV, không tự sinh câu kết luận như “trộm hàng” hay “để quên đồ”.
- [ ] Xử lý một file lỗi, video không có đối tượng, và video nhiều đối tượng mà không crash.
- [ ] Có benchmark report ít nhất: processing FPS, số tracks theo class, track fragmentation, lỗi timestamp, tài nguyên CPU/GPU, dung lượng metadata; test Recall của đối tượng trên tập gán nhãn nhỏ.
- [ ] Chạy được lệnh setup + demo trên Windows 11; CPU fallback (chậm hơn) không lỗi.

**Mục tiêu chất lượng đề xuất, không phải kết quả đã đo:** trên bộ gán nhãn nội bộ ≥ 3 video, ≥ 30 object passages, track presence recall ≥ 0.85 cho các class nằm trong model; timestamp seek median error ≤ 1 frame (CFR). Nếu dữ liệu không đáp ứng, ghi rõ lỗi, không thay đổi ngưỡng sau khi xem kết quả. Tracking identity: ghi ID switches/fragmentations, không đặt lời hứa không đổi ID tuyệt đối.

## 2. Cấu trúc repository

```text
camera-object-retrieval/
├── README.md
├── plan.md
├── .env.example
├── .gitignore
├── pyproject.toml                 # dependencies/formatters/tests, pin ranges / lockfile
├── configs/
│   ├── default.yaml               # model path, class whitelist, conf, tracker, device
│   └── bytetrack_custom.yaml       # chỉ khi cần; copy từ version đang pin
├── backend/
│   ├── __init__.py
│   ├── main.py                     # FastAPI + static frontend
│   ├── api/
│   │   ├── videos.py               # upload/list/details/stream
│   │   ├── jobs.py                 # create/status/retry
│   │   ├── tracks.py               # search/list/observations
│   │   └── exports.py
│   ├── core/
│   │   ├── settings.py
│   │   ├── security.py              # path traversal, upload size, allowed formats
│   │   └── logging.py
│   ├── db/
│   │   ├── models.py
│   │   ├── session.py
│   │   ├── queries.py
│   │   └── migrations/             # Alembic nếu schema thay đổi
│   ├── pipeline/
│   │   ├── source.py                # FileVideoSource; RTSP adapter placeholder
│   │   ├── probe.py                 # ffprobe + timestamp contract
│   │   ├── detector_tracker.py      # YOLO + ByteTrack, state per job
│   │   ├── observation_writer.py    # batch inserts; update summaries
│   │   ├── job_runner.py            # single worker MVP, durable job status
│   │   └── renderer.py              # optional annotated export, not required for playback
│   └── schemas/
│       ├── video.py
│       ├── track.py
│       └── job.py
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── tests/
│   ├── fixtures/                  # tiny licensed or self-shot clip only
│   ├── test_timebase.py
│   ├── test_schema.py
│   ├── test_queries.py
│   ├── test_api.py
│   └── test_e2e_pipeline.py
├── scripts/
│   ├── smoke_test.py
│   ├── benchmark.py
│   └── export_tracks.py
├── data/                            # gitignored
│   ├── uploads/
│   ├── db/
│   ├── outputs/
│   └── models/
└── docs/
    ├── architecture.md
    ├── api.md
    ├── test_matrix.md
    ├── evaluation.md
    └── known_limitations.md
```

## 3. Dòng dữ liệu và lý do của từng công đoạn

| # | Công đoạn | Input -> output | Tại sao phải có | Kiểm chứng |
|---|---|---|---|---|
| 1 | Upload / file registry | MP4 -> `video_id`, path, checksum | Có bằng chứng video gốc, tránh nhập nhằng file | Hash/metadata đúng; từ chối file độc hại |
| 2 | Probe / timestamp | file -> FPS, resolution, PTS/duration | Thời gian đúng là điều kiện để tìm clip | Timestamp đơn điệu, không vượt duration |
| 3 | Decode | video -> `(frame, frame_index, pts_ms)` | Tách nguồn khỏi suy luận; hỗ trợ RTSP sau | Frame count/PTS đối chiếu ffprobe |
| 4 | Detection | frame -> bbox/class/conf | Định vị đối tượng có cấu trúc với chi phí thấp hơn VLM | Manual bbox/class sanity check |
| 5 | ByteTrack | detections -> track_id | Liên kết các quan sát của cùng đối tượng theo thời gian | ID switches và fragmentation report |
| 6 | Normalize + aggregate | observations -> track summaries | Query nhanh, giảm trùng bản ghi ở UI | First/last time bao phủ observations |
| 7 | Store metadata | summaries + observations -> SQLite | Truy vấn object/time đơn giản, không cần vector DB sớm | Index + database integrity tests |
| 8 | Query API | filter -> track matches | Nền tảng cho hybrid retrieval MVP 2/3 | API contract tests |
| 9 | Video player + overlay | track -> source clip & bbox | Cho phép người kiểm chứng trực quan | Seek đúng, bbox căn chuẩn |
| 10 | Evaluation | video + labels -> metrics | Phát hiện lỗi bỏ sót trước khi thêm VLM | Report tái lập cùng config/hash |

**Chú ý:** MVP 1 chưa thực sự biết `xe vào` hay `hàng xuất`; chỉ biết *xe/người xuất hiện và quỹ đạo*. Muốn suy luận xe vào/ra cần ROI + line-crossing và event rules trong bản mở rộng. Không được gọi track là event semantically verified.

## 4. Thiết kế dữ liệu (đơn vị thời gian: millisecond)

```sql
CREATE TABLE videos (
  id TEXT PRIMARY KEY,
  original_filename TEXT NOT NULL,
  stored_path TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  duration_ms INTEGER NOT NULL,
  fps REAL NOT NULL,
  width INTEGER NOT NULL,
  height INTEGER NOT NULL,
  recorded_at_utc TEXT NULL,
  created_at_utc TEXT NOT NULL
);
CREATE TABLE processing_runs (
  id TEXT PRIMARY KEY,
  video_id TEXT NOT NULL REFERENCES videos(id),
  status TEXT NOT NULL,          -- queued | processing | completed | failed
  config_json TEXT NOT NULL, model_name TEXT NOT NULL,
  model_version TEXT NULL,
  started_at_utc TEXT NULL, completed_at_utc TEXT NULL,
  progress_frames INTEGER NOT NULL DEFAULT 0,
  error_message TEXT NULL
);
CREATE TABLE tracks (
  id TEXT PRIMARY KEY,           -- uuid, not raw track_id alone
  processing_run_id TEXT NOT NULL REFERENCES processing_runs(id),
  video_id TEXT NOT NULL REFERENCES videos(id),
  tracker_local_id INTEGER NOT NULL,
  class_name TEXT NOT NULL,
  first_seen_ms INTEGER NOT NULL,
  last_seen_ms INTEGER NOT NULL,
  num_observations INTEGER NOT NULL,
  avg_confidence REAL NOT NULL,
  UNIQUE(processing_run_id, tracker_local_id)
);
CREATE TABLE observations (
  id INTEGER PRIMARY KEY,
  track_id TEXT NOT NULL REFERENCES tracks(id),
  frame_index INTEGER NOT NULL,
  timestamp_ms INTEGER NOT NULL,
  x1 REAL NOT NULL, y1 REAL NOT NULL, x2 REAL NOT NULL, y2 REAL NOT NULL,
  confidence REAL NOT NULL,
  UNIQUE(track_id, frame_index)
);
CREATE INDEX idx_tracks_filter ON tracks(video_id, class_name, first_seen_ms, last_seen_ms);
CREATE INDEX idx_obs_track_time ON observations(track_id, timestamp_ms);
CREATE INDEX idx_runs_video ON processing_runs(video_id, status);
```

**Quy ước dữ liệu:** bbox là tọa độ pixel gốc, x1 < x2, y1 < y2, clamp vào kích thước video; UI scale theo `videoWidth/videoHeight`. `first_seen_ms <= last_seen_ms`. API mặc định chọn **run hoàn tất mới nhất** để tránh track của các lần chạy khác nhau trộn vào nhau. Khuyến nghị `run_id` là một filter rõ ràng.

**Trường hợp timestamp:** Ưu tiên PTS trên stream video; FPS và `frame_index / fps` chỉ dùng khi video được xác minh CFR. VFR phải có mapping PTS chính xác; nếu renderer/browser seek có sai số thì công khai sai số, không hứa seek frame-perfect trên mọi codec.

## 5. API contract tối thiểu

| Method | Route | Ý nghĩa |
|---|---|---|
| POST | `/api/videos` | multipart upload; validate extension + MIME/probe; trả `video_id` |
| GET | `/api/videos` | danh sách, duration/FPS/status |
| GET | `/api/videos/{video_id}` | metadata chi tiết |
| GET | `/api/videos/{video_id}/stream` | HTTP Range support để HTML5 seek |
| POST | `/api/videos/{video_id}/process` | tạo job một lần, trả `run_id` |
| GET | `/api/runs/{run_id}` | tiến độ, trạng thái, lỗi |
| GET | `/api/tracks?video_id=...&run_id=...&class_name=...&from_ms=...&to_ms=...&limit=...&offset=...` | giao nhau: `last_seen_ms >= from_ms AND first_seen_ms <= to_ms` |
| GET | `/api/tracks/{track_id}` | track summary |
| GET | `/api/tracks/{track_id}/observations?from_ms=&to_ms=` | bbox theo timestamp |
| GET | `/api/videos/{video_id}/export?format=json|csv` | track/observation metadata |
| GET | `/api/health` | readiness cơ bản |

Sample response:

```json
{
  "items": [{
    "track_id": "uuid-of-track", "video_id": "vid_001", "run_id": "run_001",
    "class_name": "person", "tracker_local_id": 17,
    "first_seen_ms": 12100, "last_seen_ms": 33400,
    "num_observations": 340, "avg_confidence": 0.88,
    "clip_start_ms": 9100, "clip_end_ms": 36400
  }],
  "total": 1, "limit": 50, "offset": 0
}
```

`clip_start_ms/clip_end_ms` tính khi trả response, clamp [0, duration_ms], padding mặc định ±3s. Không tự tạo bản clip cho mỗi track ở MVP1; dùng seeking trên video gốc.

## 6. Pipeline xử lý đề xuất (pseudocode)

```python
video = registry.get(video_id)
run = create_processing_run(video_id, status="queued", config_snapshot=cfg)
source = FileVideoSource(video.stored_path)  # yields frame, frame_index, pts_ms
tracker = new_tracker_state_for_this_run()

for frame, frame_index, timestamp_ms in source:
    result = detector.track(frame, persist=True, tracker="bytetrack.yaml", device=device)[0]
    detections = normalize(result, frame_index, timestamp_ms)
    for d in detections:
        if d.tracker_id is not None:
            writer.add_observation(run.id, d)   # buffered writes
    writer.flush_if_needed()
    update_job_progress_periodically()
writer.finalize_track_summaries()
mark_run_completed()
```

- **Lưu ý state:** Không dùng cùng detector/tracker state cho nhiều job đồng thời. MVP worker=1, lập `model`/tracker riêng mỗi run hoặc reset đúng cách. Với file/stream mới, state phải được tái khởi tạo.
- **Transactional:** Khi thất bại, run phải `failed`, không được hiển thị các track dở dang trong search default. Retry tạo `run_id` mới, không ghi đè dữ liệu run trước.
- **Frame stride:** Khi benchmark stride > 1 phải truyền FPS hiệu dụng đúng cho tracker và đánh giá mất sự kiện ngắn. Không tự ý bỏ frame trong iteration đầu.
- **Backpressure:** queue 1 worker, giới hạn số file/bytes/codec phù hợp; không nạp video toàn bộ vào RAM.

## 7. Lộ trình triển khai cho Codex (mỗi phase có Definition of Done)

### Phase 0 — Bootstrap & data contract
- [ ] Khởi tạo cấu trúc repo, `pyproject.toml`, formatter/linter, `.env.example`, thư mục data gitignore.
- [ ] Pin Python/tool versions đã smoke-test; hướng dẫn Windows PowerShell (`py -3.11 -m venv .venv`; `\.venv\Scripts\python.exe -m pip install -e .`).
- [ ] Tạo 2 video test (1 video 30–60 giây có nhiều người/xe, 1 video tĩnh/không có đối tượng); đảm bảo quyền sử dụng và không lộ dữ liệu cá nhân.
- [ ] Thiết kế schema/API Pydantic trước khi viết logic.
- **DoD:** cài đặt sạch, `pytest` khởi tạo chạy, README hướng dẫn chạy.

### Phase 1 — Upload, probe, timebase
- [ ] FastAPI upload MP4, file size cap qua config, path ngẫu nhiên UUID, checksum, reject path traversal/unsupported format.
- [ ] Dùng ffprobe/PyAV để đọc duration, stream, resolution, FPS, PTS; chuẩn hóa timestamp.
- [ ] Lưu `videos` và tạo endpoint stream hỗ trợ Range.
- [ ] Test file lỗi/giả MP4/zero duration/video VFR.
- **DoD:** video tải được, metadata chính xác, HTML5 player seek được.

### Phase 2 — Detection & tracking
- [ ] Model adapter `DetectorTracker` cho Ultralytics; config model/weights/device/conf/allowed_classes.
- [ ] Dùng ByteTrack có `persist=True` qua các frame cùng video; reset giữa hai run.
- [ ] Chuẩn hóa bbox, labels, confidence, PTS; bỏ invalid bbox/NaN.
- [ ] Tạo annotated diagnostic export (chỉ bật bằng cờ debug) để kiểm tra visually.
- [ ] Test bộ clip nhiều đối tượng đi ngang và bị che một phần.
- **DoD:** một đối tượng được gắn track ID theo nhiều frame; không trộn ID giữa runs.

### Phase 3 — Persistence & job lifecycle
- [ ] SQLModel tables + indexes + initial migration; batch insert observations.
- [ ] Aggregator tạo track summary (class voting hoặc dominant class, times min/max, mean confidence, count).
- [ ] Job queue đơn giản 1 worker cho local MVP; process ở worker/thread/process riêng, không block HTTP event loop.
- [ ] Progress + failed state + retry tạo run mới; khôi phục trạng thái `processing` bị gián đoạn sau restart.
- [ ] Thử ingest lại video cùng sha256, không ghi đè silently.
- **DoD:** restart backend vẫn xem được metadata và truy vấn.

### Phase 4 — Search API & frontend
- [ ] Filters `video`, `run`, `class`, `from_ms`, `to_ms`; phân trang, sort theo first_seen.
- [ ] UI 3 vùng: danh sách video/upload/process; bộ lọc và bảng tracks; player/timeline/bbox overlay.
- [ ] Player sync bbox: find observation nearest currentTime (chỉ trong ngưỡng khoảng cách cho phép, không hiển thị bbox cũ khi không có quan sát).
- [ ] Track click seek ±3s; thanh timeline với các đoạn hiện diện; export CSV/JSON.
- **DoD:** user hoàn thành demo end-to-end trên trình duyệt, không cần CLI.

### Phase 5 — Evaluation / QA / packaging
- [ ] Script benchmark lập `docs/evaluation.md` với config, model checksum, hardware, video checksum, FPS và quality metrics.
- [ ] Tạo annotation CSV: `(video_id, class, object_instance, start_ms, end_ms)` + annotation bounding boxes trên subset nếu có nguồn lực.
- [ ] Tính track presence Recall@K/Recall theo passage, timestamp absolute deviation, precision sample manual, fragmentation/ID switches nếu annotation hỗ trợ.
- [ ] Test CPU fallback, GPU NVIDIA optional, video không có objects, cảnh đông, file hỏng, PTS/VFR, seek Range, upload lớn, video lặp.
- [ ] README có quickstart, demo, API examples, limitations và screenshots.
- **DoD:** `pytest` và smoke test đạt; `docs/evaluation.md` không bỏ trống, ghi rõ điểm chưa đạt.

## 8. Test matrix cụ thể

| Case | Input | Expected |
|---|---|---|
| T01 | file MP4 chuẩn 60s | upload, probe, process completed |
| T02 | 1 người di chuyển trong video | track person với first/last/observations |
| T03 | 2 người giao nhau | thống kê số lần ID switch; hệ thống không crash |
| T04 | 1 xe xuất hiện 2 lần (cách xa) | có thể có 2 track; không tự nhận là cùng xe |
| T05 | filter `person` 10–20s | chỉ track giao khoảng [10,20]s |
| T06 | tìm track không tồn tại | HTTP 404 chuẩn |
| T07 | video không có detection | 0 tracks; completed |
| T08 | file giả MP4/corrupted | lỗi 4xx/failed; không chạy vô hạn |
| T09 | timestamp VFR | seek/observation dùng PTS, báo sai số nếu có |
| T10 | job lỗi khi chạy | trạng thái failed; retry không lẫn track |
| T11 | 2 job upload đồng thời | queue tuần tự, không lẫn tracker state |
| T12 | restart server | DB lưu được; interrupted job được đánh dấu |
| T13 | user click result | video seek đúng start, bbox chính xác tại observation |
| T14 | `class_name` nguy hiểm / path traversal | validation an toàn, không truy cập file ngoài uploads |

## 9. Metrics & cách đo (không tự đặt số kết quả)

- **Object passage recall:** tỷ lệ các lượt xuất hiện đối tượng có ít nhất 1 track matching đúng class và giao thời gian ≥ ngưỡng do evaluator định nghĩa *trước khi chạy*.
- **Track fragmentation:** số track dự đoán gán cho một object passage ground truth; càng thấp càng tốt.
- **ID switches:** số lần một object ground-truth đổi tracker ID, chỉ đo khi annotation đủ chi tiết.
- **Timestamp error:** |predicted first_seen_ms − ground truth first_visible_ms|; báo P50/P95.
- **Processing throughput:** video seconds processed / wall seconds, frame processing FPS, GPU peak VRAM, RAM peak, DB size per video minute.
- **UI retrieval latency:** p50/p95 query API theo số tracks; seek latency browser đo riêng.
- **Control variables:** lưu video sha256, model weights sha256, package lock, hardware, config, OS, FPS, selected class và confidence.

## 10. Rủi ro / lựa chọn trade-off

1. **Bỏ sót đối tượng nhỏ/che khuất:** pretrained YOLO không đảm bảo đủ class hoặc khoảng cách; phải kiểm thử real footage và ghi chú limitations.
2. **Track ID thay đổi:** ByteTrack dùng motion/IoU, không nhận dạng danh tính; không dùng ID cho nhận dạng người lâu dài hoặc qua camera.
3. **PTS/VFR:** `frame_index / fps` sai với file VFR; ưu tiên timestamp của decoder.
4. **SQLite ghi nhiều:** MVP 1 worker + batch transaction; khi đa camera thật mới cân nhắc PostgreSQL/queue.
5. **Bảo mật và quyền riêng tư:** video camera có dữ liệu cá nhân; local-first, không lưu facial recognition, hạn chế upload không xác thực, cấu hình retention và xóa file/record.
6. **Giấy phép Ultralytics:** kiểm tra AGPL-3.0/enterprise license cho kế hoạch thương mại, không mặc định dùng tự do mọi trường hợp.
7. **Quá phạm vi:** không thêm VLM, CLIP, vector search, semantic event classification vào MVP 1; chỉ chuẩn bị adapter/contracts.
8. **Tính đúng của luồng HTTP video:** triển khai Range request và kiểm tra codec được trình duyệt hỗ trợ, nếu codec không tương thích cần transcode ngoài scope hoặc tài liệu hướng dẫn.

## 11. Cách chạy dự kiến (khi code hoàn thành)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
# Mở http://127.0.0.1:8000
# Test
.\.venv\Scripts\python.exe -m pytest -q
# Benchmark
.\.venv\Scripts\python.exe scripts/benchmark.py --video data/uploads/sample.mp4
```

Lệnh là **contract mục tiêu** để Codex hiện thực, chưa có mã ứng dụng trong artifact này. `ffmpeg/ffprobe` cần có trên PATH hoặc được đóng gói, backend phải có cảnh báo khi thiếu.

## 12. Definition of Done cuối cùng

- [ ] Demo upload -> process -> filter class/time -> click track -> playback bbox chạy end-to-end.
- [ ] API có schema OpenAPI và ví dụ request/response; metadata export được.
- [ ] Có ít nhất 14 test cases tương ứng bảng test matrix; case automated/manual phân biệt rõ.
- [ ] Docs có các giới hạn kỹ thuật, quyền riêng tư và license.
- [ ] Benchmark report có số đo thật, so sánh 2 cấu hình inference (full frame vs stride2 chỉ nếu được đánh giá đầy đủ).
- [ ] Chưa phát biểu rằng MVP 1 “hiểu sự kiện”, “tìm bằng ngôn ngữ tự nhiên”, hoặc “không bỏ sót sự kiện”.

## 13. Hướng mở rộng (không thực hiện trong MVP1)

- **MVP 2:** Object crop/keyframe embeddings + text encoder, vector index, query theo mô tả thuộc tính; giữ track metadata làm filter.
- **MVP 3:** Temporal candidate generator + retrieval recall evaluation + VLM on-demand cho candidate clips, trả timestamp và bằng chứng.
- **MVP 4:** ROI/domain rules (xe vào/ra, line crossing), real-time RTSP, adaptive sampling, worker queue, multi-camera, retention and observability.

## 14. Tài liệu tham khảo đã đối chiếu (28/12/2026)

- Ultralytics tracking / ByteTrack: https://docs.ultralytics.com/modes/track
- Ultralytics ByteTrack API: https://docs.ultralytics.com/reference/trackers/byte_tracker
- FastAPI SQL databases/SQLite: https://fastapi.tiangolo.com/tutorial/sql-databases/
- SQLModel: https://sqlmodel.tiangolo.com/

## 15. Prompt giao việc cho Codex

> Hãy đọc `plan.md` làm nguồn yêu cầu duy nhất. Triển khai MVP 1 theo thứ tự Phase 0 -> 5, không bổ sung VLM/LLM/embedding. Trước khi code, tạo checklist trong `docs/implementation_status.md`. Mỗi phase hoàn thành phải chạy test tương ứng, cập nhật trạng thái và nêu file đã thay đổi. Ưu tiên pipeline thực chạy trên MP4 Windows 11. Giữ timestamp PTS và track scope theo run. Khi chọn package/model version phải smoke-test, pin versions, ghi license caveat. Không giả số benchmark. Cuối cùng chạy e2e và ghi báo cáo trong `docs/evaluation.md`; nếu thiếu dữ liệu test, ghi blocker trung thực thay vì tự báo hoàn thành.
