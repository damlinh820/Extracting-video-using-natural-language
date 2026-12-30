# Known Limitations, Privacy & Licensing (MVP 1)

## 1. Giới hạn kỹ thuật (Technical Limitations)
- **Không hiểu ngữ nghĩa sự kiện:** MVP 1 chỉ ghi nhận sự xuất hiện của các class pretrained (ví dụ `person`, `car`, `truck`, `bus`) cùng bounding box và khoảng thời gian. Hệ thống **không** suy luận hành vi (như "nhập hàng", "trộm cắp", "để quên đồ") và **không** hỗ trợ truy vấn ngôn ngữ tự nhiên.
- **Độ bền Track ID:** ByteTrack liên kết đối tượng dựa trên chuyển động (Kalman filter) và IoU bounding box. Khi đối tượng bị che khuất lâu, giao nhau sát nhau, hoặc rời khung hình rồi quay lại, `tracker_local_id` có thể thay đổi (ID switch hoặc track mới). `tracker_local_id` chỉ có ý nghĩa trong phạm vi một `processing_run_id`.
- **Chất lượng phát hiện phụ thuộc dữ liệu thật:** Model pretrained COCO (`yolo11n.pt`) có thể bỏ sót đối tượng quá nhỏ, góc camera trên cao, ánh sáng yếu hoặc class đặc thù ngoài bộ COCO (xe nâng pallet, kiện hàng riêng lẻ).
- **Seek trên trình duyệt & VFR:** Endpoint `/api/videos/{id}/stream` hỗ trợ chuẩn HTTP Range (`206`), nhưng độ chính xác khi seek HTML5 `<video>` còn phụ thuộc khoảng cách keyframe (GOP) và codec của file MP4 (khuyến nghị H.264 `yuv420p`). Trên video VFR, quan sát được gắn PTS chính xác từ `ffprobe`, nhưng trình phát HTML5 có thể chênh lệch nhẹ theo decoder trình duyệt.
- **Năng lực xử lý đồng thời:** MVP 1 dùng 1 background worker và SQLite WAL — phù hợp local single-node, chưa tối ưu cho nhiều camera RTSP đồng thời (dành cho MVP 4).

## 2. Quyền riêng tư và bảo mật (Privacy & Security)
- Video camera giám sát có thể chứa hình ảnh cá nhân nhạy cảm. MVP 1 chạy **local-first**, không gửi frame ra dịch vụ đám mây bên ngoài và **không** thực hiện nhận dạng khuôn mặt hay danh tính cá nhân.
- Cần giới hạn kích thước upload (`MAX_UPLOAD_BYTES`), chỉ bật dịch vụ trên `127.0.0.1` hoặc mạng nội bộ có lớp xác thực bổ sung trước khi triển khai thực tế, và thiết lập chính sách xóa định kỳ (retention) cho `data/uploads/` và DB.

## 3. Lưu ý giấy phép (License Caveat)
- Package `ultralytics` và trọng số YOLO11 sử dụng giấy phép **AGPL-3.0** (hoặc Ultralytics Enterprise License cho mục đích thương mại đóng nguồn). Trước khi phân phối thương mại hoặc chạy dịch vụ mạng dựa trên mã nguồn đóng, phải rà soát kỹ điều khoản AGPL-3.0 hoặc xin cấp phép thương mại phù hợp.
- Các thư viện còn lại (`FastAPI`, `SQLModel`, `Pydantic`, `OpenCV`, `psutil`) sử dụng các giấy phép nguồn mở phổ biến (MIT / BSD / Apache-2.0).
