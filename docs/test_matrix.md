# Test Matrix — Camera Object Timeline & Retrieval (MVP 1)

| Case | Kịch bản (`plan.md` §8) | Kết quả kỳ vọng | Loại kiểm thử | File / Test / Lệnh kiểm chứng |
|---|---|---|---|---|
| T01 | File MP4 chuẩn | Upload, probe, process `completed` | Automated | `tests/test_e2e_pipeline.py::test_e2e_real_yolo_bytetrack_pipeline` |
| T02 | 1 người di chuyển trong video | Track `person` với `first_seen_ms`, `last_seen_ms`, `observations` | Automated | `tests/test_e2e_pipeline.py::test_e2e_real_yolo_bytetrack_pipeline` |
| T03 | 2 người giao nhau | Chạy tracking ổn định, đo fragmentation/ID behavior trong benchmark | Automated + Benchmark | `scripts/benchmark.py` trên `synthetic_warehouse_demo.mp4` |
| T04 | 1 xe xuất hiện 2 lần (cách xa) | Có thể tách thành 2 track riêng, không tự gán cùng danh tính | Automated | `tests/test_e2e_pipeline.py::test_e2e_real_yolo_bytetrack_pipeline` (`bus` 2 đoạn cách >11s) |
| T05 | Filter `person` trong `[10, 20]s` | Chỉ trả về track giao khoảng `[10000, 20000]` ms | Automated | `tests/test_queries.py::test_search_tracks_interval_and_latest_completed_run` |
| T06 | Tìm track không tồn tại | HTTP `404` chuẩn | Automated | `tests/test_api.py::test_api_security_and_error_cases` |
| T07 | Video không có đối tượng | 0 tracks, trạng thái `completed` | Automated | `tests/test_api.py::test_api_security_and_error_cases` (`empty_scene.mp4`) |
| T08 | File giả MP4 / corrupted | Từ chối HTTP `400`, không treo hoặc crash | Automated | `tests/test_api.py::test_api_security_and_error_cases` & `tests/test_timebase.py::test_probe_corrupted_file_raises` |
| T09 | Video VFR (Variable Frame Rate) | Đọc đúng PTS từng frame, đơn điệu | Automated | `tests/test_timebase.py::test_vfr_pts_timebase_is_monotonic_and_non_uniform` |
| T10 | Job lỗi khi đang chạy | Trạng thái `failed`, không rò track dở dang, retry tạo `run_id` mới | Automated | `tests/test_schema.py::test_job_runner_recovery_failure_and_retry` & `tests/test_api.py` |
| T11 | 2 job gửi đồng thời | Queue tuần tự 1 worker, không lẫn tracker state giữa hai run | Automated | `tests/test_e2e_pipeline.py::test_e2e_real_yolo_bytetrack_pipeline` |
| T12 | Restart server khi job còn dở | Đánh dấu run `processing/queued` trước đó thành `failed`, giữ nguyên DB cũ | Automated | `tests/test_schema.py::test_job_runner_recovery_failure_and_retry` |
| T13 | User click kết quả trên UI & HTTP Range | Stream hỗ trợ HTTP `206`, `clip_start_ms = max(0, first_seen_ms - 3000)`, vẽ bbox theo timestamp | Automated (API) + Manual (UI) | `tests/test_api.py::test_api_upload_stream_process_tracks_export` + kiểm tra trình duyệt tại `http://127.0.0.1:8000` |
| T14 | `class_name` nguy hiểm / path traversal | Validation từ chối HTTP `400`, chặn ghi/đọc ngoài `data/uploads` | Automated | `tests/test_api.py::test_api_security_and_error_cases` |
