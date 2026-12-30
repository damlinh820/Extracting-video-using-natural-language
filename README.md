# Camera Object Timeline & Retrieval (MVP 1)

Hệ thống MVP 1 cho phép đưa file video MP4 camera vào hệ thống cục bộ, phát hiện và theo dõi đối tượng bằng **Ultralytics YOLO + ByteTrack**, lưu metadata gắn timestamp **PTS** vào **SQLite**, truy vấn lại theo đối tượng/khoảng thời gian và phát lại đoạn video kèm bounding box overlay.

> **Ranh giới MVP 1:** Chưa có VLM/LLM, CLIP/embedding, vector DB, phát hiện sự kiện ngữ nghĩa hay nhận dạng danh tính cá nhân.

## Yêu cầu môi trường (Windows 11)
- Python **3.11 hoặc 3.12** (trình chạy `uv` hoặc Python 3.12 chuẩn).
- `ffmpeg` và `ffprobe` có trên `PATH` (dùng để kiểm tra MP4, đọc duration/FPS và trích xuất bảng PTS từng frame).
- GPU NVIDIA CUDA là tùy chọn (tự động dùng `cuda:0` nếu PyTorch CUDA sẵn sàng, hoặc fallback sang `cpu`).

## Cài đặt nhanh (Windows PowerShell)

```powershell
# 1. Tạo virtual environment Python 3.12
uv venv --python 3.12 .venv

# 2. Cài đặt dependencies + dev tools
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
# (Hoặc dùng uv: uv pip install --python .venv\Scripts\python.exe -e ".[dev]")

# 3. (Tùy chọn) Sinh video kiểm thử tổng hợp + bộ fixture
.\.venv\Scripts\python.exe scripts/generate_test_videos.py

# 4. Chạy smoke test (tải yolo11n.pt vào data/models/ nếu chưa có và kiểm tra GPU/CPU)
.\.venv\Scripts\python.exe scripts/smoke_test.py
```

## Khởi chạy ứng dụng & Demo Web UI

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Mở trình duyệt tại `http://127.0.0.1:8000`:
1. **Vùng 1 (Video & Xử lý):** Tải file `.mp4`, chọn video trong danh sách, nhấn **Process Video** và theo dõi trạng thái `queued -> processing -> completed`.
2. **Vùng 2 (Player & Overlay):** Xem video gốc qua HTTP Range stream, thanh timeline hiển thị các đoạn đối tượng xuất hiện và canvas vẽ bounding box + `#track_id` đồng bộ timestamp.
3. **Vùng 3 (Truy vấn & Export):** Lọc theo `class_name`, khoảng thời gian (`Từ/Đến giây`), `run_id`, click vào từng track để nhảy đến `max(0, first_seen_ms - 3000)`, hoặc xuất metadata **JSON/CSV**.

## Chạy Test & Benchmark

```powershell
# Toàn bộ test suite (Unit + API + E2E)
.\.venv\Scripts\python.exe -m pytest -q

# Kiểm tra lint
.\.venv\Scripts\python.exe -m ruff check backend tests scripts

# Benchmark pipeline với Ground Truth CSV
.\.venv\Scripts\python.exe scripts/benchmark.py --video data/uploads/synthetic_warehouse_demo.mp4 --gt-csv data/uploads/synthetic_warehouse_demo_gt.csv
```

## Tài liệu chi tiết
- [Bảng so sánh các bộ dữ liệu (Bước 1)](docs/dataset_comparison.md)
- [Dữ liệu bảng so sánh dạng CSV](docs/dataset_comparison.csv)
- [Báo cáo dữ liệu, phương pháp & lý do lựa chọn](docs/report_datasets_and_methods.md)
- [Trình bày trực quan HTML (offline)](report_datasets_methods.html)
- [Kiến trúc hệ thống](docs/architecture.md)
- [Đặc tả API](docs/api.md)
- [Ma trận kiểm thử (T01–T14)](docs/test_matrix.md)
- [Báo cáo đánh giá & Benchmark](docs/evaluation.md)
- [Giới hạn, Quyền riêng tư & Giấy phép](docs/known_limitations.md)
- [Trạng thái triển khai](docs/implementation_status.md)
