# Kiến trúc hệ thống — Camera Object Timeline & Retrieval (MVP 1)

## 1. Phạm vi và nguyên tắc thiết kế
MVP 1 tập trung vào luồng **nhập MP4 -> phát hiện & theo dõi đối tượng -> lưu metadata gắn timestamp -> truy vấn & phát lại kèm bounding box**.

- **Ranh giới MVP 1:** không tích hợp VLM, LLM, CLIP/embedding, vector DB, phát hiện sự kiện ngữ nghĩa mở rộng, nhận dạng danh tính cá nhân, hay RTSP real-time.
- **Tách biệt nguồn và suy luận:** `VideoSource` trừu tượng hóa luồng frame (`FileVideoSource` đã triển khai; `RTSPVideoSource` là placeholder cho MVP 4).
- **Đồng hồ chuẩn PTS:** ưu tiên presentation timestamp (PTS) từ `ffprobe` thay vì giả định `frame_index / fps`, bảo đảm nhất quán trên cả video VFR và CFR. `recorded_at_utc` là nullable và không bao giờ tự bịa giờ camera.
- **Phân tách trạng thái tracker theo run:** mỗi `processing_run_id` khởi tạo instance `DetectorTracker` riêng và `tracker_local_id` chỉ có ý nghĩa trong phạm vi run đó (`UNIQUE(processing_run_id, tracker_local_id)`).

## 2. Dòng dữ liệu (Data Pipeline)

```text
MP4 Upload
  └─> Security & Format Check (.mp4, max_upload_bytes, SHA-256, UUID path)
        └─> FFprobe Validation & PTS Table Extraction (width, height, fps, duration_ms, is_vfr)
              └─> SQLite `videos`
                    └─> Single-Worker Job Queue (`processing_runs`: queued -> processing)
                          └─> FileVideoSource (frame, frame_index, pts_ms)
                                └─> Ultralytics YOLO + ByteTrack (persist=True, isolated per run)
                                      └─> Normalize & Clamp BBox -> ObservationWriter (batch SQLite)
                                            └─> Track Summary Aggregation (`tracks` + `observations`)
                                                  └─> FastAPI Query & HTTP Range Stream -> Web UI Player + Canvas BBox
```

## 3. Thành phần chính
- `backend/core/`: cấu hình từ `configs/default.yaml` + `.env` (`Settings`), kiểm soát bảo mật upload/path traversal/query (`security.py`), logging.
- `backend/pipeline/probe.py`: kiểm tra tính hợp lệ MP4 bằng `ffprobe`, phát hiện VFR, trích xuất bảng PTS từng frame.
- `backend/pipeline/source.py`: `FileVideoSource` đọc frame tuần tự bằng OpenCV và ghép PTS đơn điệu, chặn vượt `duration_ms`.
- `backend/pipeline/detector_tracker.py`: `UltralyticsDetectorTracker` dùng `model.track(..., persist=True, tracker="bytetrack.yaml")`, chuẩn hóa bbox `[x1, y1, x2, y2]`, loại bỏ NaN/bbox suy biến, hỗ trợ `device=auto` (CUDA nếu sẵn sàng, fallback CPU).
- `backend/pipeline/observation_writer.py`: gom buffer `Observation` và tổng hợp `Track` (dominant class theo đa số phiếu, min/max timestamp, số quan sát, confidence trung bình).
- `backend/pipeline/job_runner.py`: worker tuần tự (`SingleWorkerJobRunner`), khôi phục run kẹt ở trạng thái `queued`/`processing` sau restart thành `failed`, dọn track dở dang nếu job lỗi.
- `backend/db/`: SQLModel ORM (`Video`, `ProcessingRun`, `Track`, `Observation`) với SQLite WAL + foreign keys và các index phục vụ lọc `(video_id, class_name, first_seen_ms, last_seen_ms)`.
- `frontend/`: HTML/CSS/Vanilla JS 3 vùng (Upload & Job Status, HTML5 Video + Canvas BBox + Timeline, Filter & Tracks Table + Export).
