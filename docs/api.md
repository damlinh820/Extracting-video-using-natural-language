# API Contract — Camera Object Timeline & Retrieval (MVP 1)

OpenAPI tương tác được phục vụ tự động tại `GET /docs` khi chạy server.

## 1. Hệ thống & Video

### `GET /api/health`
Kiểm tra trạng thái `ffmpeg`, `ffprobe`, CUDA, model weights và job đang chạy.

### `POST /api/videos`
Upload file MP4 (`multipart/form-data`, trường `file`, tùy chọn query `recorded_at_utc`).
- Kiểm tra phần mở rộng `.mp4`, dung lượng tối đa (`max_upload_bytes`), tính `sha256`, probe bằng `ffprobe`.
- Nếu `sha256` đã tồn tại, hệ thống **không ghi đè âm thầm** mà tạo bản ghi mới và trả `duplicate_of_video_id`.

Ví dụ PowerShell:
```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/videos" -F "file=@data/uploads/synthetic_warehouse_demo.mp4;type=video/mp4"
```

### `GET /api/videos` & `GET /api/videos/{video_id}`
Liệt kê hoặc lấy chi tiết metadata video (`duration_ms`, `fps`, `width`, `height`, `is_vfr`, `sha256`, `latest_run_id`, `latest_run_status`).

### `GET /api/videos/{video_id}/stream`
Stream MP4 hỗ trợ `Range: bytes=...` (`206 Partial Content`, `Accept-Ranges: bytes`, `Content-Range`) để trình duyệt HTML5 seek mượt.

## 2. Processing Jobs

### `POST /api/videos/{video_id}/process`
Tạo job xử lý (HTTP `202 Accepted`). Body JSON tùy chọn:
```json
{
  "conf": 0.25,
  "frame_stride": 1,
  "device": "auto",
  "allowed_classes": ["person", "car", "truck", "bus"],
  "render_annotated": false
}
```

### `GET /api/runs/{run_id}`
Theo dõi trạng thái `queued | processing | completed | failed`, `progress_frames`, `total_frames_estimate`, và `error_message`.

### `POST /api/runs/{run_id}/retry`
Tạo một `run_id` hoàn toàn mới với cùng cấu hình, không ghi đè dữ liệu của run trước.

## 3. Truy vấn Tracks & Export

### `GET /api/tracks`
Query parameters: `video_id`, `run_id` (mặc định chọn run `completed` mới nhất của mỗi video), `class_name`, `from_ms`, `to_ms`, `limit` (mặc định 50, tối đa 500), `offset`.
Điều kiện giao khoảng thời gian: `last_seen_ms >= from_ms AND first_seen_ms <= to_ms`.

Ví dụ response:
```json
{
  "items": [
    {
      "track_id": "5b7c2d0e-...",
      "video_id": "vid_1234567890ab",
      "run_id": "run_1234567890ab",
      "class_name": "person",
      "tracker_local_id": 1,
      "first_seen_ms": 2000,
      "last_seen_ms": 8933,
      "num_observations": 105,
      "avg_confidence": 0.87,
      "clip_start_ms": 0,
      "clip_end_ms": 11933
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

### `GET /api/tracks/{track_id}` & `GET /api/tracks/{track_id}/observations`
Lấy chi tiết 1 track (HTTP `404` nếu không tồn tại) và danh sách bbox theo `timestamp_ms` (hỗ trợ lọc `from_ms`, `to_ms`).

### `GET /api/videos/{video_id}/observations`
Lấy toàn bộ observations của các track khớp bộ lọc (`run_id`, `class_name`, `from_ms`, `to_ms`) trong một video để UI vẽ đồng thời nhiều bounding box xuất hiện cùng lúc trong cùng khung hình.

### `GET /api/videos/{video_id}/export?format=json|csv&run_id=...`
Xuất metadata thuần thực tế (track summaries + observations) dưới dạng JSON hoặc CSV, không sinh kết luận ngữ nghĩa sự kiện.
