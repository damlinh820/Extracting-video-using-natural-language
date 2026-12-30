# Báo cáo Đánh giá & Benchmark — MVP 1

Báo cáo này ghi lại kết quả đo **thực tế** từ `scripts/benchmark.py` và `scripts/smoke_test.py` trên phần cứng kiểm thử; không tự đặt hoặc suy diễn số đo chưa chạy.

## 1. Biến kiểm soát (Control Variables)

| Hạng mục | Giá trị đo được |
|---|---|
| OS | `Windows-11-10.0.26300-SP0` |
| Python | `3.12.14` |
| GPU | `NVIDIA GeForce RTX 3060` (12288 MiB) |
| Packages chính | `ultralytics==8.4.264`, `torch==2.11.0+cu128`, `lap==0.5.14`, `opencv-python==4.14.0.94` |
| Model weights | `data/models/yolo11n.pt` |
| Model SHA-256 | `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1` |
| Tracker config | `bytetrack.yaml` (`conf=0.25`) |
| Video benchmark | `data/uploads/synthetic_warehouse_demo.mp4` (`640x480`, `15.0 fps`, `30000 ms`, CFR) |
| Video SHA-256 | `84d8c19c9239e948497877a0b5fa50f212d3b5d64dc24c3f19e4811dc8a04c86` |
| Ground Truth CSV | `data/uploads/synthetic_warehouse_demo_gt.csv` (5 object passages: 3 `person`, 2 `bus`) |

## 2. Kết quả Benchmark Hiệu năng & Độ chính xác (Synthetic Demo)

| Cấu hình | Wall (s) | Inferred FPS | Video FPS hiệu dụng | Realtime Factor | RAM Peak (MB) | VRAM Peak (MB) | DB Size (bytes) | Tracks / Obs | Passage Recall | Mean Fragmentation | Timestamp Err P50 / P95 (ms) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `cuda:0`, `stride=1` (baseline) | 9.946 | 45.24 | 45.24 | 3.02x | 1218.5 | 59.77 | 200,704 (~392 KB/phút) | 11 (8 person, 3 bus) / 736 | 1.00 (5/5) | 1.80 | 67.0 / 333.4 |
| `cuda:0`, `stride=2` | 5.545 | 40.58 | 81.15 | 5.41x | 1198.3 | 59.77 | — (pre-checkpoint) | 10 (7 person, 3 bus) / 333 | 1.00 (5/5) | 1.60 | 200.0 / 466.4 |
| `cpu`, `stride=1` (fallback) | 33.327 | 13.50 | 13.50 | 0.90x | 675.2 | 0.00 | — (pre-checkpoint) | 11 (8 person, 3 bus) / 736 | 1.00 (5/5) | 1.80 | 67.0 / 333.4 |

### Chi tiết từng passage (`cuda:0`, `stride=1`)
- `person_solo_1` (`[2000, 9000]` ms): matched 3 tracks, best window `[2067, 9000]` ms (`|err| = 67 ms` ~ 1 frame @ 15fps).
- `bus_pass_1` (`[4000, 8500]` ms): matched 1 track, best window `[4400, 8467]` ms (`|err| = 400 ms` — do bus di chuyển từ ngoài mép phải vào khung hình lúc 4000 ms).
- `person_cross_left` (`[11000, 18000]` ms): matched 2 tracks, best window `[11067, 18000]` ms (`|err| = 67 ms`).
- `person_cross_right` (`[11000, 18000]` ms): matched 2 tracks, best window `[11067, 18000]` ms (`|err| = 67 ms`).
- `bus_pass_2` (`[20000, 26000]` ms): matched 1 track, best window `[20067, 25333]` ms (`|err| = 67 ms`).

**Nhận xét đối chiếu `stride=1` vs `stride=2`:**
- `stride=2` tăng tốc 1.79x (realtime 5.41x so với 3.02x) và giữ recall 5/5 trên video chậm 15fps, **nhưng** làm sai số timestamp đầu vào tăng từ P50 `67 ms` lên `200 ms` (P95 `466.4 ms`) và giảm một nửa mật độ observation (333 vs 736) cho overlay mượt trên player. Baseline mặc định giữ `frame_stride = 1` đúng theo `plan.md`.
- Trên CPU fallback (`13.50 fps` với `yolo11n.pt`), pipeline vẫn chạy không lỗi với tốc độ gần thời gian thực (`0.90x`).

## 3. Kiểm thử chức năng & Smoke Test
- `scripts/smoke_test.py`: PASSED cả `cuda:0` (120 frames, 256 detections, `['bus', 'person', 'truck']`) và `cpu` (45 frames, 14 detections).
- `pytest -q`: **12 passed** (`tests/test_timebase.py`, `tests/test_schema.py`, `tests/test_queries.py`, `tests/test_api.py`, `tests/test_e2e_pipeline.py`), bao phủ toàn bộ nhóm case T01–T14 tự động (MP4 probe, VFR PTS, file lỗi, empty scene, concurrent jobs, crash recovery, retry, Range stream, export JSON/CSV, SQL/path traversal validation).

## 4. Điểm chưa đạt & Blocker cần ghi rõ
- **Thiếu tập dữ liệu CCTV kho thật (Blocker ngoài phạm vi mã nguồn):** Workspace hiện chưa có bộ ≥ 3 video camera kho thật với ≥ 30 lượt đối tượng gán nhãn. Chỉ số Recall `1.0` ở trên đo trên video tổng hợp `synthetic_warehouse_demo.mp4` (5 passages), **không** thể dùng để khẳng định `recall >= 0.85` trên footage CCTV thật (vốn có ánh sáng phức tạp, đối tượng nhỏ ở xa, góc camera cao, che khuất dài).
- **Track fragmentation (`1.80` trên `stride=1`):** Khi 2 người đi giao nhau (`person_cross_left` / `person_cross_right`) hoặc mới ló vào mép khung hình, ByteTrack tách làm 2–3 track con.
- **UI Browser Seek Latency (Manual):** `GET /api/videos/{id}/stream` đã được test tự động trả HTTP `206 Partial Content` với `Accept-Ranges: bytes`; độ trễ seek trực quan trên trình duyệt thực tế cần kiểm tra thủ công khi mở `http://127.0.0.1:8000` trên video thật của người dùng.
