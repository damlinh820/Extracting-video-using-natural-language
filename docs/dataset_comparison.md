# Bảng So Sánh Đầy Đủ Các Bộ Dữ Liệu — Smart-City Camera Search (Bước 1)

> Nguồn đối chiếu: [Topic_3 - Google Trang trình bày.html](../Topic_3%20-%20Google%20Trang%20tr%C3%ACnh%20b%C3%A0y.html) (78 slides, ngày đọc tài liệu gốc trong deck: 22/12/2026).  
> Phạm vi: **Toàn bộ 20 bộ dữ liệu cốt lõi** được tổng hợp tại Slide 5–6, **1 bộ dữ liệu huấn luyện tổng hợp nhãn tự động (`TimeLens2-93K`)** tại Slide 72, cùng **7 benchmark Temporal Grounding tham chiếu** tại Slide 69.

---

## 1. Mục tiêu, phạm vi & quy ước ký hiệu

Tài liệu này hoàn thành **Bước 1** trong quy trình khảo sát dữ liệu cho bài toán *tìm kiếm video camera thành phố thông minh bằng ngôn ngữ tự nhiên*: lập bảng đối chiếu toàn diện toàn bộ các bộ dữ liệu được đề cập trong slide gợi ý, giữ nguyên số liệu gốc, ranh giới so sánh và độ tin cậy của từng con số.

**Quy ước ký hiệu & nguyên tắc đọc số liệu:**
- **`‡`**: Số liệu/phương pháp **không đọc trực tiếp từ PDF bài báo gốc**, mà lấy từ bảng tổng hợp ban tổ chức hoặc bài báo thứ cấp (ví dụ: `TrafficInternVL` từ AI City 2025 summary, `HCMIU` từ AI City 2023 summary, `GlanceVAD`, `TUMTraffic-Qwen` stage 2, phần ablation/hạn chế của `HAWK` và `VADER`).
- **Không so sánh chéo khác metric / khác tập chia:** Rank-1 (`R@1`) giữa các bộ *text-to-person* không so sánh trực tiếp với nhau do kích thước gallery và độ dài mô tả khác nhau; điểm `WTS` AI City 2024 (chỉ caption) không so sánh với 2025 (caption + QA); kết quả `TimeLens-Bench` (re-annotated) không so sánh với nhãn gốc cũ của Charades-STA/QVHighlights; các phương pháp dùng thêm nhãn frame/point (`Holmes-VAD`, `GlanceVAD`) không đặt ngang hàng với các phương pháp chỉ dùng nhãn video-level (`VadCLIP`, `LEC-VAD`, `π-VAD`, `DSANet`).
- **Mâu thuẫn nội tại trong bài báo gốc (Slide 77):** Khi phần chữ và bảng trong cùng một bài báo tự mâu thuẫn, bảng này ghi theo số liệu bảng chính được slide xác nhận và chú thích rõ phần sai lệch (`UCVL`: 1,699 vs 1,829 video; `TUMTraf`: 85,000 vs 87.3k câu hỏi; `CUVA`: 10 vs 11 kịch bản; `VadCLIP`: 82.08 trong text vs 88.02 trong bảng; `LEC-VAD`: 22.68 vs 23.68).

---

## 2. Bảng so sánh tổng hợp (Master Tables)

### Bảng 1A — 9 bộ dữ liệu Video & Ngôn ngữ (Slide 5)

| # | Bộ dữ liệu (Venue/Year, arXiv) | Nhóm | Nguồn & Góc nhìn camera | Đa camera | Quy mô | Chú thích ngôn ngữ & Cách gán nhãn | Mốc thời gian / Định vị | Split (Train / Val / Test) | Tác vụ & Metric chính | SOTA tốt nhất đã đọc & Tham chiếu | Hạn chế chính |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **UCA** (CVPR 2024, `2309.13925`) | A | CCTV thật từ **UCF-Crime** (bỏ 46 clip chất lượng thấp) | Không (đơn view/clip) | 1,854 video, 121.9 h (110.7 h có nhãn) | **23,542 câu** free-text (TB 20.15 từ); 10 người gán + 3 người duyệt (~2 tháng) | Start/end mỗi sự kiện chính xác **0.1 s** | 1,165 / 379 / 310 video | Grounding (`R@1@IoU`), Captioning (`CIDEr`), Dense captioning (`SODA_c`) | **MMN**: `4.66` R@1@0.5 (cùng model đạt `48.59` trên ActivityNet); **SwinBERT**: `25.29` CIDEr (CoCap `21.24`) | Video mờ, phân giải thấp, dài; mọi model grounding < 10% R@1 |
| 2 | **UCVL** (`2502.09325`) | A | CCTV thật từ **UCF-Crime** + nhãn/mốc thời gian **UCA** | Không | 1,699 video *(abstract ghi 1,829)* | **16,990 cặp QA** do **Qwen2-72B & GPT-4o** viết; GPT-4o chấm mở | Kế thừa mốc thời gian từ UCA cho tác vụ grounding | Theo split của UCA | 6 tác vụ QA (T/F, phân loại, grounding, MCQ, event/anomaly desc), tổng điểm | **LLaVA-OneVision 7B (FT)**: `63.8` tổng (`50.5` grounding; InternVL2 26B zero-shot `58.7`, 40B `57.8`) | Tái sử dụng UCF-Crime/UCA; văn bản & chấm điểm phụ thuộc LLM |
| 3 | **TUMTraf VideoQA** (ICML 2025, `2502.02449`) | B | **Camera cố định ven đường** (đô thị, ngoại ô, cao tốc trong 2 năm) | Không (từng góc cam cố định) | 1,000 video (10 s – 2 min) | **85,000 câu MCQ** *(Bảng 1 ghi 87.3k)* + 2,300 caption đối tượng + 5,700 grounding prompt; detector/tracker + template GPT-4o-mini + người kiểm tra | Tuple không-thời gian `(c, f, x, y)` (ID, thời gian chuẩn hóa, tâm chuẩn hóa) | 7 : 3 train / val (không trùng video) | Multiple-choice accuracy, spatio-temporal grounding, referred captioning | **TUMTraffic-Qwen 7B**: `81.95%` MCQ acc (best zero-shot: `56.36%`); caption BLEU-4 `37.83`, ROUGE-L `53.26` | Câu hỏi thời tiết & tai nạn có trong dữ liệu nhưng bị loại khỏi điểm benchmark |
| 4 | **SUTD-TrafficQA** (CVPR 2021, `2103.15538`) | B | Hỗn hợp CCTV, dashcam, cầm tay (YouTube, LiveLeak, Twitter, Bilibili >9k + ~1k tự quay) | Không | 10,080 video | **62,535 cặp MCQ** (TB 8.6 từ/câu) do người gán cho 6 dạng suy luận | Video-level (không có mốc thời gian moment trong bảng chính) | 56,460 train / 6,075 test (theo split Tem-adapter) | Accuracy 6 tác vụ suy luận (basic, attribution, introspection, counterfactual, forecasting, reverse) | **Tem-adapter**: `46.0%` acc (con người: `95.43%`) | Không tách tỷ lệ camera cố định vs dashcam/cầm tay |
| 5 | **WTS** (ECCV 2024, `2407.15350`) | C | **Dàn dựng (staged)** tại trường lái: 18 cam trên cao cố định + dashcam + kính ego có 3D gaze (1080p, 24fps) + ~4.9k clip BDD100K | Có (tổng 18 view trên cao + góc xe cho 255 kịch bản) | 1.2k đoạn video (255 kịch bản); mở rộng +4.9k BDD100K = 49,860 caption | **2 caption/pha** (1 cho người đi bộ + 1 cho xe), TB **58.7 từ** (vị trí, chú ý, hành vi, bối cảnh) | 5 pha (pre-recognition → avoidance) + bounding box theo từng view | AI City 2024/2025 Track 2 dùng 810 video / 155 kịch bản | Safety captioning (2024) & Caption + QA (2025) | **2024**: **CityLLaVA** `33.43` (TrafficVLM `32.30`); **2025**: **TrafficInternVL ‡** `60.04` (hạng 2 `59.12`) | Mọi sự cố đều **diễn tập (staged)**; chấm điểm caption bằng n-gram dễ bắt chước văn phong |
| 6 | **HAWK** (NeurIPS 2024, `2405.16886`) | D | 7 bộ anomaly (UCF-Crime, ShanghaiTech, CUHK Avenue, UCSD Ped1/2, DoTA, UBnormal) | Không | > 8,000 video bất thường | Mô tả tổng hợp từ caption clip (InternVideo, Tag2Text, GRiT) qua **GPT-4** + duyệt tay; **8,000 QA** từ 100 mẫu câu hỏi được chọn + GPT-4 trả lời | Video/clip-level (không benchmark moment grounding) | 90% train / 10% test | Anomaly description (`BLEU-1..4`), QA (GPT chấm reasonability, detail, consistency) | **VADER**: `0.324` description BLEU-1 (**HAWK** `0.270`) | Ground truth do LLM sinh (đôi khi mở đầu bằng *"Based on the description you've provided..."*) |
| 7 | **CUVA** (CVPR 2024, `2405.00181`) | D | Video web (Bilibili, YouTube) — 11 kịch bản *(intro ghi 10)*, 42 loại bất thường | Không | 1,000 clip, 32.46 h (TB 117 s/clip) | **>20 người gán** (~150 giờ, 2 vòng): mô tả sự kiện + nguyên nhân (*why*) + hệ quả (*effect*) + câu then chốt xếp hạng | Mốc thời gian `[start, end]` của moment + đường cong độ quan trọng theo thời gian | Benchmark nhân-quả thống nhất (chi tiết trên CUVA) | What / Why / How causation (`MMEval` dùng Video-ChatGPT làm giám khảo) | **VADER**: `66.30` cause MMEval (**A-Guardian** `58.92`) | Video web (không phải CCTV thuần); chấm điểm dựa trên LLM judge |
| 8 | **VAD-Instruct50k** (`2406.12235`) | D | **UCF-Crime** (810 abn + 800 norm) + **XD-Violence** (1,905 abn + 2,032 norm) | Không | 5,547 video train chưa cắt | **51,567 instruction** (TB 44.83 từ): người click **1 frame/sự kiện** (TB 2.35/video) → detector khoanh clip → Video-LLM mô tả → Llama3-70B viết QA | Pseudo-clip quanh frame được click tay (`{14.1s}` → `{10.0s~20.2s}`) | Tập train bổ sung cho Holmes-VAD (test trên UCF-Crime / XD-Violence) | Explainable VAD (frame-level AUC/AP + đánh giá chất lượng giải thích) | Kết hợp cùng **Holmes-VAD**: `89.51` UCF AUC, `90.67` XD AP; `86.0%` judgement acc | Ranh giới clip và văn bản do model sinh từ 1 frame click tay; chưa có free-text retrieval test riêng |
| 9 | **ForeSeaQA** (`2603.22872`) | G | CCTV thật từ **UCF-Crime** (TB 353 s, dài nhất 2,113 s) | Không | Tập test trích từ UCF-Crime (TB 353 s/video) | **1,041 câu MCQ có gắn mốc thời gian bằng chứng**; 2 dạng query (text hoặc ảnh người + text), 6 subtask | Một hoặc **nhiều khoảng thời gian** đáp án `[t1, t2], ...` (đơn vị giây) | Tập đánh giá forensic search | Answer accuracy + **Temporal IoU** của các đoạn trả về | **ForeSea**: `66.0` acc · `13.6` temporal IoU (**VideoLLaMA3-7B**: `64.6 · 13.2`) | Tái sử dụng UCF-Crime; truy vấn hỏi trên từng video đơn lẻ; temporal IoU còn rất thấp (`13.6`) |

---

### Bảng 1B — 11 bộ dữ liệu Truy hồi, Đa camera, Hoạt động & Bất thường (Slide 6)

| # | Bộ dữ liệu (Venue/Year, arXiv) | Nhóm | Nguồn & Góc nhìn camera | Đa camera | Quy mô | Chú thích ngôn ngữ & Cách gán nhãn | Mốc thời gian / Định vị | Split (Train / Val / Test) | Tác vụ & Metric chính | SOTA tốt nhất đã đọc & Tham chiếu | Hạn chế chính |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | **CUHK-PEDES** (CVPR 2017, `1702.05729`) | F | 5 bộ ReID ảnh người (crop sẵn) | Gián tiếp (từ các bộ ReID) | 40,206 ảnh, 13,003 người | **80,412 mô tả** (2/ảnh, TB **23.5 từ**), người viết | Chỉ ảnh crop sẵn (không khung hình đầy đủ, không thời gian) | Theo người: 11,003 / 1,000 / 1,000 | Text-to-person retrieval (`Rank-1 / R@1`) | **ROGLE**: `76.93` R@1 (**IRRA** `73.38`) | Chỉ đánh giá trên crop sẵn; mô tả ngắn, tập trung trang phục |
| 11 | **ICFG-PEDES** (2021) | F | Ảnh crop từ **MSMT17** | Gián tiếp (MSMT17) | 54,522 ảnh, 4,102 người | **1 mô tả/ảnh**, TB **37.2 từ** | Chỉ ảnh crop sẵn | Theo người: 3,102 train / 1,000 test | Text-to-person retrieval (`R@1`) | **RDE**: `67.68` R@1 (**IRRA** `63.46`) | Chung nguồn MSMT17 với RSTPReid; không bối cảnh video/thời gian |
| 12 | **RSTPReid** (2021) | F | **MSMT17**, 15 camera | Có (15 cam trong MSMT17) | 20,505 ảnh, 4,101 người | **2 mô tả/ảnh**, tối thiểu 23 từ | Chỉ ảnh crop sẵn | Theo người: 3,701 / 200 / 200 | Text-to-person retrieval (`R@1`) | **RaSa**: `66.90` R@1 (**RDE** `65.35`) | Chung nguồn MSMT17; gallery test nhỏ (200 người); không tìm trên video |
| 13 | **UFine6926** (CVPR 2024, `2312.03441`) | F | Track người từ video internet | Không | 26,206 ảnh, 6,926 người | **52,412 mô tả** (2/ảnh, TB **80.8 từ** chi tiết vóc dáng, tóc, chất liệu) | Chỉ ảnh crop sẵn | Theo người: 4,926 train / 2,000 test | Fine-grained text-to-person (`R@1`) | **CFAM (CLIP ViT-L/14)**: `88.51` R@1 (**IRRA** `83.53`) | Nguồn internet; mô tả quá dài/tỉ mỉ so với câu truy vấn thực tế của vận hành viên |
| 14 | **PAB** (`2411.17776`) | F | Train: ảnh **diffusion tổng hợp**; Test: ảnh thật | Không | **1,013,605 cặp train** (75 ảnh/caption, lọc lại) + **1,978 ảnh test** | Caption hành động + ngoại hình do **Qwen2-VL** sinh; test được **chỉnh tay bởi chuyên gia** | Chỉ ảnh crop sẵn (có nhãn cặp bình thường/bất thường) | 989 cặp normal/anomaly ở tập test | Person anomaly retrieval (`R@1`) | **CMP**: `84.93` R@1 (X-VLM `83.47`; OOD `55.23`) | Tập train 100% ảnh tổng hợp; không có chuỗi video theo thời gian |
| 15 | **CityFlow-NL** (`2101.04741`) | G | **40 camera giao thông hiệu chỉnh** (từ CityFlow) | Có (40 cam, truy hồi từng track đơn góc nhìn) | 666 xe mục tiêu, **3,028 single-view tracks** | **5,289 mô tả duy nhất** từ crowd worker (≥3 câu/track) | Track đơn góc nhìn trong mạng 40 cam | 2,498 train / 530 test tracks *(AI City 2023: 2,155 / 184)* | Text-to-vehicle track retrieval (`MRR`) | **HCMIU ‡ (AI City 2023)**: `0.8263` MRR (dataset baseline `0.0269`) | Câu mô tả rất ngắn và thiếu nhất quán giữa các worker (vd: *wagon* vs *SUV*) |
| 16 | **MTMMC** (CVPR 2024, `2403.20225`) | G | **16 camera RGB + nhiệt (thermal)** đồng bộ (khuôn viên + nhà máy) | Có (16 cam RGB+Thermal) | 25 kịch bản (~5.5 phút), 3,669 người, **3,052,800 frame** (1080p) | **Không có ngôn ngữ** (`none`) | Track đa camera + tọa độ không-thời gian | 25 kịch bản (ARGOS dùng 14 kịch bản) | Multi-camera tracking (`IDF1`, `MOTA`) | **Baseline + thermal fusion**: `43.5` IDF1 · `81.7` MOTA (RGB only: `41.6 · 80.9`) | Không có văn bản; IDF1 `43.5` cho thấy mất danh tính liên camera rất phổ biến |
| 17 | **ARGOS** (`2604.12762`) | G | Xây trên **MTMMC (16 camera)** + đồ thị camera (110 cạnh nhà máy, 149 khuôn viên) | Có (16 cam qua đồ thị `OVERLAP`, `SOFT_ADJ`, `TRAVEL`) | **2,691 tác vụ** trên 14 kịch bản (Who 989, Where 550, When 1,152); 1,273 người | **Hội thoại nhân chứng mô phỏng** dựa trên **24 thuộc tính có cấu trúc** (không đọc video trực tiếp) | Camera ID + thời gian xuất hiện theo lịch sử thuộc tính | 14 kịch bản tương tác (giới hạn 20 lượt/tác vụ) | Interactive dialogue search (`Turn-Weighted Success - TWS`, Track 3) | **ARGOS agent (GPT-5.2)**: `0.590` TWS Track 3 (Oracle `1.000`) | Agent suy luận trên **bảng thuộc tính có sẵn**, không xử lý pixel video; nhân chứng mô phỏng |
| 18 | **MEVA** (WACV 2021, `2012.00914`) | G | Cơ sở huấn luyện (~100 diễn viên kịch bản): **38 camera mặt đất (28 FOV) + 2 drone** | Có (40 góc quay trong/ngoài trời, chồng lấn & không chồng lấn) | **9,303 h thu thập** (328 h phát hành, **144 h gán nhãn**) | **Không có free-text** — danh sách cố định **37 nhãn hoạt động** + GPS logger; CC-BY-4.0 | Mốc thời gian + bounding box của 37 hoạt động | 22 h công khai / 122 h ẩn để chấm NIST ActEV | Activity detection (`nAUDC`, càng thấp càng tốt) | **Argus++**: `0.1635` nAUDC (cơ sở chưa biết/unknown facility: `0.3330`) | Diễn tập theo kịch bản; không có ngôn ngữ tự nhiên; tụt mạnh khi sang cơ sở mới |
| 19 | **UCF-Crime** (CVPR 2018, `1801.04264`) | E | **100% CCTV thật** (YouTube, LiveLeak; đã lọc bỏ clip không phải CCTV) | Không | 1,900 video chưa cắt, **128 h** (950 bất thường, 950 bình thường) | **Không có câu mô tả** — chỉ nhãn lớp sự kiện (13 lớp bất thường + normal) | Train: **chỉ video-level**; Test: **frame-level** | 1,610 train (810/800) / 290 test (140/150) | Weakly-supervised VAD (`Frame AUC`, `Class mAP@0.1:0.5`) | **π-VAD**: `90.33` AUC (**VadCLIP** `88.02`); Class mAP cao nhất chỉ `13.56` (**LEC-VAD**) | Không có ngôn ngữ tự nhiên; định vị theo từng lớp (`Class mAP < 14`) rất yếu |
| 20 | **XD-Violence** (ECCV 2020, `2007.04687`) | E | Hỗn hợp **91 phim điện ảnh + YouTube** (CCTV, cầm tay, dashcam, thể thao, game) + **âm thanh** | Không | 4,754 video chưa cắt, **217 h** (2,405 bạo lực, 2,349 không bạo lực) | **Không có câu mô tả** — 1–3 nhãn lớp/video (6 lớp bạo lực) | Train: **video-level**; Test: **frame-level** | 3,954 train / 800 test (500 bạo lực) | Weakly-supervised VAD (`Frame AP`, `Class mAP@0.1:0.5`) | Video-level: **LEC-VAD (I3D)** `88.47` AP; Thêm nhãn 1 frame: **Holmes-VAD** `90.67` AP; Class mAP `35.14` | Phần lớn là phim/web video, xa đặc thù mạng lưới camera cố định |

---

### Bảng 1C — Phần J: Dữ liệu tự tạo nhãn `TimeLens2-93K` & 7 benchmark Temporal Grounding tổng quát (Slide 69 & 72)

| # | Bộ dữ liệu / Benchmark (`arXiv 2607.17423`) | Vai trò | Nguồn video & Quy mô | Cách tạo nhãn / Re-annotation | Kết quả SOTA đã đọc (Metric: `mIoU %`) | Khoảng trống với bài toán CCTV |
|---|---|---|---|---|---|---|
| 21 | **TimeLens2-93K** | Tập **huấn luyện** temporal grounding | 34,867 video YouTube (15 domain, từ <1 phút đến >1 giờ) → lọc còn **23,793 video, 93,232 query** (12,091 query nhiều đoạn) | Pipeline tự động 6 bước không cần người gán: cắt clip caption (`Qwen3-VL 235B`) → sinh query (`Kimi-K2.5`) → 2 model tìm span độc lập (`Qwen3-VL 30B` & `TimeLens-8B`) → giữ khi `set IoU > 0.9` và `cosine ≥ 0.5` → tinh chỉnh biên `±3s` | Huấn luyện `Qwen3-VL-4B` qua các bước: `42.0 → 43.4 → 44.1 → 45.8` mIoU; chỉ 5% dữ liệu (1.2K video) đã đạt `42.8` (base `34.7`) | Bỏ **7/8 nhãn thô** (735.4K → 93.2K); **chưa kiểm chứng bởi con người**; chỉ có câu khẳng định trên YouTube; chưa có negative query (câu hỏi không xuất hiện trong video) |
| Ref-1 | **Charades-STA** *(TimeLens-Bench)* | Benchmark ngắn | Clip ngắn hoạt động trong nhà (đã gán nhãn lại) | Nhãn re-annotated của nhóm TimeLens-Bench (không so với nhãn gốc cũ) | **TimeLens2-8B**: `58.6` · **TimeLens2-4B**: `57.7` (Base Qwen3-VL-8B: `47.2`) | Không phải camera giám sát |
| Ref-2 | **ActivityNet** *(TimeLens-Bench)* | Benchmark sự kiện | Video sự kiện web (đã gán nhãn lại) | Nhãn re-annotated của nhóm TimeLens-Bench | **TimeLens2-4B**: `59.0` · **TimeLens2-8B**: `58.6` (Base: `48.0`) | Lưu ý: `MMN` đạt `48.59` trên ActivityNet gốc nhưng chỉ `4.66` trên `UCA` |
| Ref-3 | **QVHighlights** *(TimeLens-Bench)* | Benchmark highlight | Video YouTube highlight (đã gán nhãn lại) | Nhãn re-annotated của nhóm TimeLens-Bench | **Gemini 2.5 Pro**: `70.4` · **TimeLens2-8B**: `70.2` (Base: `59.4`) | Video biên tập/vlog, không phải CCTV |
| Ref-4 | **VUE-TR** | Benchmark video dài | Video dài (tập con vision-query) | Đánh giá tìm kiếm thời gian trên video dài | **TimeLens2-8B**: `53.5` · **TimeLens2-4B**: `53.2` (Base: `25.5`) | Không phải CCTV; khung hình tối đa 2,048 frames (~34 phút @ 1 fps) |
| Ref-5 | **VUE-TR-V2** | Benchmark video dài | Video dài (tập con vision-query, bản V2) | Đánh giá tìm kiếm thời gian trên video dài | **TimeLens2-4B**: `48.1` · **TimeLens2-8B**: `47.7` (Base: `14.0`) | Không phải CCTV |
| Ref-6 | **MomentSeeker** | Benchmark hỏi đáp | Video tổng hợp (tập con text-only query) | Truy vấn dạng câu hỏi (nhiều đoạn đáp án) | **TimeLens2-8B**: `28.5` · **TimeLens2-4B**: `27.9` (Base: `9.8`) | Chỉ có 1 clip gần camera giám sát trong hình minh họa, không phải tập test CCTV |
| Ref-7 | **Ego4D-NLQ** *(v2 val)* | Benchmark góc nhìn thứ nhất | Video đeo người (first-person), tập v2 validation | Truy vấn ngôn ngữ tự nhiên góc nhìn thứ nhất | **TimeLens2-8B**: `19.0` · **TimeLens2-4B**: `18.6` (Base: `5.3`) | Góc nhìn ego, khác hoàn toàn camera tĩnh trên cao |

---

## 3. Ma trận đối chiếu 7 tiêu chí Smart-City Camera Search (21 bộ dữ liệu)

Ký hiệu: **Có** (đáp ứng trực tiếp), **Một phần** (hỗn hợp nguồn, diễn tập, hoặc sinh bán tự động), **Không** (không đáp ứng).

| Bộ dữ liệu | 1. CCTV cố định thật | 2. Đa camera (Multi-cam) | 3. Ngôn ngữ tự nhiên (Free-text) | 4. Nhãn ngôn ngữ thủ công | 5. Mốc thời gian mức moment | 6. Tọa độ / Track đối tượng | 7. Bối cảnh / Tiếng Việt |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **UCA** | Có *(UCF-Crime)* | Không | Có | Có | Có *(0.1 s)* | Không | Không |
| **UCVL** | Có *(UCF-Crime)* | Không | Có *(QA)* | Không *(LLM viết)* | Có *(từ UCA)* | Không | Không |
| **TUMTraf VideoQA** | Có *(ven đường)* | Không | Có *(MCQ/caption)* | Một phần *(template + LLM + check)* | Có *(grounding)* | Có *`(c,f,x,y)`* | Không |
| **SUTD-TrafficQA** | Một phần *(trộn nguồn)* | Không | Có *(MCQ)* | Có | Không | Không | Không |
| **WTS** | Không *(staged + BDD100K)* | Có *(18 cam trên cao)* | Có *(caption dài)* | Có | Có *(5 pha)* | Có *(bbox + 3D gaze)* | Không |
| **HAWK** | Một phần *(trộn 7 bộ)* | Không | Có *(mô tả + QA)* | Không *(GPT-4 + duyệt)* | Không | Không | Không |
| **CUVA** | Không *(web video)* | Không | Có | Có | Có *(moment + curve)* | Không | Không |
| **VAD-Instruct50k** | Một phần *(UCF+XD)* | Không | Có *(instruction)* | Không *(1 frame click + LLM)* | Một phần *(pseudo-clip)* | Không | Không |
| **ForeSeaQA** | Có *(UCF-Crime)* | Không | Có *(MCQ)* | Có / kiểm chứng | Có *(nhiều span)* | Một phần *(ảnh query)* | Không |
| **CUHK-PEDES** | Một phần *(ảnh ReID)* | Gián tiếp | Có | Có | Không *(ảnh)* | Chỉ ảnh crop | Không |
| **ICFG-PEDES** | Có *(MSMT17)* | Gián tiếp | Có | Có | Không *(ảnh)* | Chỉ ảnh crop | Không |
| **RSTPReid** | Có *(MSMT17)* | Có *(15 cam)* | Có | Có | Không *(ảnh)* | Chỉ ảnh crop | Không |
| **UFine6926** | Không *(video web)* | Không | Có *(80.8 từ)* | Có | Không *(ảnh)* | Chỉ ảnh crop | Không |
| **PAB** | Không *(train diffusion)* | Không | Có | Một phần *(test sửa tay)* | Không *(ảnh)* | Chỉ ảnh crop | Không |
| **CityFlow-NL** | Có *(giao thông)* | Có *(40 cam)* | Có *(câu ngắn)* | Có | Không *(theo track)* | Có *(track xe)* | Không |
| **MTMMC** | Có *(16 RGB+Thermal)* | Có *(16 cam)* | Không | Không | Có *(theo track)* | Có *(track người)* | Không |
| **ARGOS** | Có *(từ MTMMC)* | Có *(16 cam)* | Có *(hội thoại)* | Không *(giả lập trên 24 attr)* | Một phần *(lịch sử cam)* | Có *(qua MTMMC)* | Không |
| **MEVA** | Không *(diễn tập)* | Có *(38 cam + 2 drone)* | Không *(37 lớp)* | Có *(nhãn lớp)* | Có *(span hoạt động)* | Có *(bbox + GPS)* | Không |
| **UCF-Crime** | Có *(100% CCTV)* | Không | Không *(13 lớp)* | Có *(nhãn lớp)* | Chỉ ở tập Test | Không | Không |
| **XD-Violence** | Một phần *(phim+web)* | Không | Không *(6 lớp)* | Có *(nhãn lớp)* | Chỉ ở tập Test | Không | Không |
| **TimeLens2-93K** | Không *(YouTube)* | Không | Có | Không *(LLM tự gán)* | Có *(span chính xác)* | Không | Không |

> **Kết luận giao điểm khoảng trống (Slide 76):** Không có **bất kỳ bộ dữ liệu nào** trong 20+1 bộ trên kết hợp đủ: *footage camera cố định thật + đa camera + chú thích free-text tự nhiên + đánh giá định vị ở mức moment* (chưa kể bối cảnh giao thông/an ninh Việt Nam và ngôn ngữ Tiếng Việt đều vắng mặt 100%).

---

## 4. Hồ sơ chi tiết từng bộ dữ liệu (21 bộ theo nhóm A → G & J)

### Nhóm A — Video giám sát & Ngôn ngữ (Surveillance Video & Language)

#### 1. UCA (UCF-Crime Annotation)
- **Nguồn & Năm:** Yuan et al., CVPR 2024, `arXiv:2309.13925`.
- **Camera & Quy mô:** 1,854 video CCTV thật từ UCF-Crime (loại 46 video chất lượng kém); tổng thời lượng 121.9 giờ (110.7 giờ được chú thích). Split: 1,165 train / 379 val / 310 test.
- **Ngôn ngữ & Gán nhãn:** 23,542 câu mô tả tự nhiên (trung bình 20.15 từ), đánh dấu thời điểm bắt đầu/kết thúc đến 0.1 giây; thực hiện bởi 10 người gán và 3 người duyệt trong ~2 tháng; lưu định dạng plain text và JSON.
- **Ví dụ trong slide (Fig. 1):** `00:01.0 → 00:06.1`: *"A black car drove past the corner, and a gray car followed closely behind it."* · `01:34.4 → 01:45.6`: *"The man in red took out his gun and shot at the striped man. At the same time, the four people sitting on the bench in the front stood up and hid in the corner of the room."*
- **Tác vụ & Kết quả benchmark:**
  - *Temporal Grounding (`R@1`):* **MMN** dẫn đầu (`8.68` @ IoU 0.3, `4.66` @ IoU 0.5, `2.12` @ IoU 0.7); MomentDiff (`8.15 / 4.46 / 1.71`); 2D-TAN (`7.76 / 4.16 / 2.22`).
  - *Captioning:* **SwinBERT** `25.29` CIDEr (`6.33` BLEU-4, `27.16` ROUGE-L); **CoCap** `21.24` CIDEr (`28.14` ROUGE-L).
  - *Dense captioning:* PDVC (I3D) đạt CIDEr `8.78`, `SODA_c` `2.21`.
  - *Hỗ trợ Anomaly Detection:* Caption từ SwinBERT nâng TEVAD trên UCF-Crime từ `84.9%` lên `85.3%` AUC (chỉ hình ảnh `83.1%`).
- **Điểm mạnh / Hạn chế:** Bộ duy nhất có câu free-text gắn mốc thời gian trên CCTV thật. Tuy nhiên video mờ, phân giải thấp, thời lượng dài và kích thước nhỏ nên mọi mô hình grounding đều dưới 10% R@1 (`MMN` tụt từ `48.59` trên ActivityNet xuống `4.66` trên UCA).

#### 2. UCVL
- **Nguồn & Năm:** Chen et al., `arXiv:2502.09325`.
- **Camera & Quy mô:** Xây dựng trực tiếp trên nhãn UCF-Crime và mốc thời gian UCA (cùng split với UCA). Bảng IV / thân bài ghi 1,699 video, 16,990 cặp QA *(abstract ghi 1,829 video — mâu thuẫn nội tại được ghi chú ở Slide 77)*.
- **Ngôn ngữ & Tác vụ:** 6 tác vụ QA (true/false detection, classification, temporal grounding, multiple choice, event description, anomaly description). Câu hỏi/đáp án do **Qwen2-72B và GPT-4o** viết; **GPT-4o** chấm điểm câu trả lời mở.
- **Kết quả (32 frames, Bảng IV):** Fine-tune `LLaVA-OneVision 7B` (~1 giờ trên 4× H800) đạt tổng `63.8` (T/F `91.3`, MCQ `75.5`, Grounding `50.5`), vượt `InternVL2 40B` zero-shot (`57.8`, Grounding `13.7`) và `InternVL2 26B` (`58.7`). Tuy nhiên `InternVL2 40B` vẫn dẫn đầu ở tác vụ *anomaly description* (`72.9` vs `54.8`), dù phần text bài báo tuyên bố bản fine-tuned thắng mọi tác vụ.
- **Điểm mạnh / Hạn chế:** Cho thấy fine-tuning nhẹ giúp tăng vọt temporal grounding trong domain CCTV (`8.3 → 50.5`), nhưng dữ liệu hoàn toàn phụ thuộc vào UCF-Crime/UCA và ngôn ngữ do LLM sinh/chấm.

---

### Nhóm B — Hỏi đáp giao thông ven đường (Roadside Traffic QA)

#### 3. TUMTraf VideoQA
- **Nguồn & Năm:** Zhou et al., ICML 2025, `arXiv:2502.02449`.
- **Camera & Quy mô:** Camera cố định ven đường (đô thị, ngoại ô, cao tốc ghi hình suốt 2 năm); 1,000 video dài 10 giây – 2 phút. Split 7:3 train/val không trùng video.
- **Ngôn ngữ & Cơ chế định vị:** 85,000 câu hỏi trắc nghiệm *(Bảng 1 ghi 87.3k)*, 2,300 caption đối tượng, 5,700 prompt grounding. Sử dụng tuple `(c, f, x, y)` (ID đối tượng `c`, thời điểm chuẩn hóa `f`, tọa độ tâm `(x, y)` chuẩn hóa) để trỏ thẳng tới đối tượng mà không cần cắt ảnh. Sinh bằng detector/tracker + mở rộng template với GPT-4o-mini + con người kiểm tra.
- **Ví dụ trong slide (Fig. 1):** `[(c5, 0.0, 0.75, 0.34)] is a pedestrian`; Grounding `[(c4, 0.66, 0.21, 0.36)] → [(c4, 0.0, 0.13, 0.25), (c4, 1.0, 0.34, 0.45)]`.
- **Kết quả:** **TUMTraffic-Qwen 7B** đạt `81.95%` MCQ accuracy (best zero-shot: `56.36%`), captioning BLEU-4 `37.83`, ROUGE-L `53.26` (Bảng 5).
- **Điểm mạnh / Hạn chế:** Là một trong hai bộ video-language tự quay mới thực sự cho benchmark (cùng WTS), góc nhìn camera cố định rất sát bài toán giao thông đô thị; tuy nhiên câu hỏi thời tiết và tai nạn bị loại khỏi điểm tổng hợp benchmark.

#### 4. SUTD-TrafficQA
- **Nguồn & Năm:** Xu et al., CVPR 2021, `arXiv:2103.15538`; split theo Tem-adapter (`arXiv:2308.08414`).
- **Camera & Quy mô:** 10,080 video giao thông (>9,000 từ YouTube/LiveLeak/Twitter/Bilibili + ~1,000 clip tình nguyện viên quay), trộn lẫn camera giám sát, dashcam và quay tay (không công bố tỷ lệ). Split: 56,460 train / 6,075 test.
- **Ngôn ngữ & Tác vụ:** 62,535 cặp MCQ (TB 8.6 từ) chia 6 dạng suy luận: *basic understanding, attribution, introspection, counterfactual inference, event forecasting, reverse reasoning* (dạng 1/2 hoặc 1/4 lựa chọn).
- **Kết quả:** **Tem-adapter** đạt `46.0%` tổng thể (con người: `95.43%`; từng nhánh: basic `46.0`, forecasting `36.5`, reverse `44.6`, counterfactual `55.0`, introspection `34.5`, attribution `47.7`).
- **Điểm mạnh / Hạn chế:** Hệ thống phân loại câu hỏi suy luận nhân-quả giao thông rất hay, nhưng không thuần camera cố định và không có định vị thời gian.

---

### Nhóm C — Mô tả an toàn giao thông (Traffic-Safety Captioning)

#### 5. WTS (Woven Traffic Safety)
- **Nguồn & Năm:** Kong et al., ECCV 2024, `arXiv:2407.15350`; AI City summaries `arXiv:2404.09432` (2024) và `arXiv:2508.13564` (2025).
- **Camera & Quy mô:** Dàn dựng tại trường lái với diễn viên đóng thế (255 kịch bản, 1.2k đoạn video, 1080p 24fps): gồm **18 góc camera trên cao cố định**, dashcam trên xe và kính ego có 3D gaze. Kèm thêm ~4.9k video người đi bộ từ BDD100K (tổng 49,860 caption). Thử thách AI City 2024/2025 Track 2 dùng 810 video từ 155 kịch bản.
- **Ngôn ngữ & Cấu trúc:** Chia 5 pha (*pre-recognition, recognition, judgement, action, avoidance*); mỗi pha có 2 caption rất dài (TB 58.7 từ): 1 cho người đi bộ, 1 cho phương tiện, mô tả chi tiết *location, attention, behaviour, context*.
- **Kết quả:**
  - *AI City 2024 Track 2 (chỉ caption):* 1. **CityLLaVA** `33.4308` · 2. AIO_ISC `32.8877` · 3. **TrafficVLM** `32.3006` · 4. VAI `32.2778` · 5. Santa Claude `29.7838`.
  - *AI City 2025 Track 2 (caption + QA):* 1. **TrafficInternVL ‡** `60.0393` · 2. SCU_Anastasiu `59.1184` · 3. TrafficVILA `58.8483`.
  - *Baseline bài báo gốc:* Instance-VideoLLM `0.121` BLEU-4 / `0.389` CIDEr.
- **Điểm mạnh / Hạn chế:** Có đa góc nhìn trên cao + 3D gaze + phân pha chi tiết; nhưng toàn bộ tình huống đều là diễn tập (staged) và metric n-gram trên văn bản dài dễ tối ưu bằng cách bắt chước mẫu câu.

---

### Nhóm D — Hiểu bất thường bằng ngôn ngữ (Anomaly Understanding with Language)

#### 6. HAWK
- **Nguồn & Năm:** Tang et al., NeurIPS 2024, `arXiv:2405.16886`.
- **Camera & Quy mô:** Hợp nhất >8,000 video bất thường từ 7 bộ dữ liệu (*UCF-Crime, ShanghaiTech, CUHK Avenue, UCSD Ped1, UCSD Ped2, DoTA, UBnormal*); chia 90% train / 10% test.
- **Ngôn ngữ & Gán nhãn:** Pipeline bán tự động: InternVideo/Tag2Text/GRiT sinh caption từng clip → GPT-4 tổng hợp thành mô tả video → kiểm tra lại bằng tay; 8,000 cặp QA tạo từ 100 câu hỏi được tác giả lọc chọn và gán ngẫu nhiên cho video rồi GPT-4 trả lời.
- **Kết quả:** Trên tác vụ mô tả bất thường, **VADER** đạt `0.324` BLEU-1, vượt chính **HAWK** (`0.270`).
- **Điểm mạnh / Hạn chế:** Quy mô lớn (>8,000 video), nhưng ground truth mang dấu ấn văn phong LLM (*"Based on the description you've provided..."*) và đánh giá bằng BLEU trên câu trả lời do mô hình sinh.

#### 7. CUVA (Causation Understanding of Video Anomaly)
- **Nguồn & Năm:** Du et al., CVPR 2024, `arXiv:2405.00181`.
- **Camera & Quy mô:** 1,000 clip từ Bilibili và YouTube (32.46 giờ, TB 117 s/clip), phủ 11 kịch bản *(intro ghi 10)* và 42 loại bất thường.
- **Ngôn ngữ & Gán nhãn:** Hơn 20 người gán trong ~150 giờ qua 2 vòng, ghi đủ 3 lớp thông tin: **What** (loại, mốc thời gian moment, mô tả), **Why** (nguyên nhân & hệ quả tự do), **How** (đường cong độ quan trọng theo thời gian từ các câu then chốt xếp hạng và CLIP similarity).
- **Kết quả:** **VADER** đạt `66.30` cause `MMEval` (judge bằng Video-ChatGPT) so với **A-Guardian** `58.92`.
- **Điểm mạnh / Hạn chế:** Đánh đúng bài toán suy luận nguyên nhân trước bất thường (nhiều khi xảy ra trước 7 giây); nhưng nguồn là video web và chấm điểm bằng LLM judge.

#### 8. VAD-Instruct50k
- **Nguồn & Năm:** Zhang et al. (Holmes-VAD), `arXiv:2406.12235`.
- **Camera & Quy mô:** 5,547 video train chưa cắt từ **UCF-Crime** (810 bất thường + 800 bình thường) và **XD-Violence** (1,905 bất thường + 2,032 bình thường).
- **Ngôn ngữ & Gán nhãn:** Con người chỉ gán **1 frame đại diện cho mỗi sự kiện bất thường** (TB 2.35 điểm/video) → một detector được huấn luyện trước khoanh vùng clip bao quanh điểm click → Video-LLM mô tả clip → `Llama3-Instruct-70B` chuyển thành **51,567 cặp instruction** (TB 44.83 từ).
- **Kết quả (Holmes-VAD dùng dữ liệu này):** `89.51` AUC trên UCF-Crime (`90.80` với I3D), `90.67` AP trên XD-Violence; độ chính xác phán đoán theo đánh giá người dùng đạt `86.0%` (so với `65.1%` không tune).
- **Điểm mạnh / Hạn chế:** Giảm mạnh chi phí gán nhãn thủ công nhờ click 1 frame, nhưng ranh giới đoạn video và toàn bộ văn bản đều do mô hình sinh ra.

---

### Nhóm E — Phát hiện bất thường giám sát yếu (Weakly Supervised VAD)

#### 9. UCF-Crime
- **Nguồn & Năm:** Sultani et al., CVPR 2018, `arXiv:1801.04264`.
- **Camera & Quy mô:** 1,900 video CCTV thật (tổng 128 giờ), lấy từ YouTube/LiveLeak và đã lọc bỏ video không phải CCTV; cân bằng 950 bất thường / 950 bình thường thuộc 13 lớp (*abuse, arrest, arson, assault, accident, burglary, explosion, fighting, robbery, shooting, stealing, shoplifting, vandalism*). Split: 1,610 train (nhãn video-level) / 290 test (nhãn frame-level).
- **Kết quả trên bảng tổng hợp (Slide 37 & 74):**
  - *Video-level labels:* **π-VAD** `90.33` AUC · **LEC-VAD (CLIP)** `89.97` AUC / `13.56` Class mAP · **DSANet** `89.44` AUC / `13.01` Class mAP · **VadCLIP** `88.02` AUC *(text ghi 82.08)* / `6.68` Class mAP · UR-DMU `86.97` AUC.
  - *Bổ sung nhãn frame/điểm:* **Holmes-VAD** `89.51` AUC · **GlanceVAD ‡** `91.96` AUC.
- **Điểm mạnh / Hạn chế:** Bộ CCTV nền tảng lớn nhất (là nguồn video gốc cho `UCA`, `UCVL`, `VAD-Instruct50k`, `ForeSeaQA`, một phần `HAWK`). Điểm yếu chí tử cho tìm kiếm là định vị theo từng lớp (`Class-wise mAP@0.1:0.5`) vẫn **dưới 14%**, dù Frame AUC đạt ~90%.

#### 10. XD-Violence
- **Nguồn & Năm:** Wu et al., ECCV 2020, `arXiv:2007.04687`.
- **Camera & Quy mô:** 4,754 video có âm thanh (217 giờ) từ 91 phim và YouTube (CCTV, cầm tay, dashcam, thể thao, game); 2,405 bạo lực / 2,349 bình thường trên 6 lớp (*abuse, car accident, explosion, fighting, riot, shooting*). Split: 3,954 train (1–3 nhãn video-level) / 800 test (500 bạo lực, nhãn frame-level).
- **Kết quả (Slide 37 & 74):**
  - *Video-level labels:* **LEC-VAD (I3D)** `88.47` AP (bản CLIP `86.56` AP, `35.14` Class mAP) · **DSANet** `86.95` AP / `28.87` Class mAP · **π-VAD** `85.37` AP · **VadCLIP** `84.51` AP / `24.70` Class mAP.
  - *Bổ sung nhãn frame/điểm:* **Holmes-VAD** `90.67` AP · **GlanceVAD ‡** `89.85` AP.
- **Điểm mạnh / Hạn chế:** Quy mô giờ video lớn và có kênh âm thanh, nhưng pha trộn phim ảnh/game/video mạng nên khác biệt lớn với mạng camera đô thị cố định.

---

### Nhóm F — Tìm người theo mô tả văn bản (Text-to-Person Retrieval)

> **Lưu ý chung (Slide 38 & 47):** Cả 5 bộ dưới đây đều tìm kiếm trên **ảnh crop người đã cắt sẵn**, không đánh giá trên khung hình đầy đủ, không xuyên suốt theo thời gian hay liên camera trong video. Không so sánh chéo R@1 giữa các cột.

| Bộ dữ liệu | Nguồn | Ảnh / Người | Mô tả & Độ dài TB | Split (theo người) | Phong cách mô tả | R@1 tốt nhất đã đọc |
|---|---|---|---|---|---|---|
| **11. CUHK-PEDES** (CVPR 2017, `1702.05729`) | 5 bộ ReID ảnh | 40,206 / 13,003 | 80,412 (2/ảnh, **23.5 từ**) | 11,003 / 1,000 / 1,000 | Quần áo & đồ mang theo (2–3 câu) | **ROGLE** `76.93` (RaSa `76.51`, RDE `75.94`, CFAM L/14 `75.60`, IRRA `73.38`) |
| **12. ICFG-PEDES** (2021) | MSMT17 | 54,522 / 4,102 | 1/ảnh (**37.2 từ**) | 3,102 / 0 / 1,000 | Chi tiết trang phục theo từng phần | **RDE** `67.68` (ROGLE `66.97`, CFAM L/14 `65.38`, RaSa `65.28`, IRRA `63.46`) |
| **13. RSTPReid** (2021) | MSMT17 (15 cam) | 20,505 / 4,101 | 2/ảnh (≥ 23 từ) | 3,701 / 200 / 200 | Trang phục đa góc cam | **RaSa** `66.90` (RDE `65.35`, ROGLE `65.20`, CFAM L/14 `62.45`, IRRA `60.20`) |
| **14. UFine6926** (CVPR 2024, `2312.03441`) | Track video internet | 26,206 / 6,926 | 52,412 (2/ảnh, **80.8 từ**) | 4,926 / 0 / 2,000 | Đoạn văn tỉ mỉ vóc dáng, da, tóc, chất vải | **CFAM (CLIP L/14)** `88.51` (CFAM B/16 `85.55`, IRRA `83.53`) |
| **15. PAB** (`2411.17776`) | Train: Diffusion; Test: Thật | 1,013,605 train + 1,978 test | Qwen2-VL sinh; test chuyên gia sửa tay | 989 cặp normal/anomaly test | **Hành động trước**, trang phục sau | **CMP** `84.93` (X-VLM `83.47`; OOD `55.23`) |

---

### Nhóm G — Phương tiện, đa camera & tìm kiếm điều tra (Vehicles, Multi-Camera & Forensic Search)

#### 16. CityFlow-NL
- **Nguồn & Năm:** Feng et al., `arXiv:2101.04741`; AI City 2023 summary `arXiv:2304.07500`.
- **Camera & Quy mô:** Xây trên CityFlow (40 camera giao thông đã hiệu chỉnh); gồm 666 phương tiện trong 3,028 single-view tracks; 5,289 mô tả duy nhất (≥3 mô tả/track từ crowd workers). Split gốc: 2,498 train / 530 test tracks (AI City 2023: 2,155 / 184).
- **Ví dụ trong slide (Fig. 7a):** Cùng 1 xe nhưng 3 worker viết khác nhau: *"A red wagon goes straight"*, *"Red SUV going straight in the right lane."*, *"A red SUV head straight down the road."*
- **Kết quả (`MRR`):** Baseline bài báo gốc `0.0269`; AI City 2023 Track 2: **HCMIU ‡** `0.8263` · Lenovo (MLVR) `0.8179` · HCMUS `0.4795`.
- **Điểm mạnh / Hạn chế:** Quy mô mạng camera lớn nhất có nhãn ngôn ngữ (40 cam), nhưng mỗi truy vấn chỉ tìm 1 track phương tiện đơn góc nhìn với câu mô tả rất ngắn và thiếu nhất quán.

#### 17. MTMMC
- **Nguồn & Năm:** Woo et al., CVPR 2024, `arXiv:2403.20225`.
- **Camera & Quy mô:** 16 camera đồng bộ (RGB + Thermal) đặt tại khuôn viên trường học và nhà máy; 25 kịch bản (~5.5 phút), 3,669 người, 3,052,800 khung hình Full HD `1920×1080`. **Không có nhãn ngôn ngữ.**
- **Kết quả (Multi-camera tracking):** Baseline RGB đạt `41.6` IDF1 / `80.9` MOTA; khi kết hợp camera nhiệt đạt `43.5` IDF1 / `81.7` MOTA.
- **Điểm mạnh / Hạn chế:** Dữ liệu đa camera RGB+Thermal rất thực tế nhưng không có text; `IDF1 43.5` cho thấy bài toán giữ danh tính người qua nhiều camera vẫn thất bại quá nửa trường hợp.

#### 18. ARGOS
- **Nguồn & Năm:** Kim et al., `arXiv:2604.12762`.
- **Camera & Quy mô:** Xây trên 14 kịch bản của MTMMC (16 camera), gồm 2,691 tác vụ (*Who* 989, *Where* 550, *When* 1,152) trên 1,273 người (mỗi người gắn 24 thuộc tính) và đồ thị camera (`OVERLAP`, `SOFT_ADJ`, `TRAVEL`: 110 cạnh nhà máy, 149 cạnh khuôn viên).
- **Ngôn ngữ & Tác vụ:** Agent 4 vai trò (Analyst, Planner, Interviewer, Interpreter) + 8 tool hội thoại tối đa 20 lượt với nhân chứng giả lập (có thể trả lời không nhớ); chấm bằng Turn-Weighted Success (`TWS`).
- **Kết quả:** **ARGOS agent (GPT-5.2)** đạt `0.590` TWS trên Track 3 (Oracle `1.000`). Tool `check_temporal` giúp loại bỏ ứng viên không thể đi bộ kịp giữa 2 camera theo đồ thị thời gian.
- **Điểm mạnh / Hạn chế:** Minh họa xuất sắc giá trị của đồ thị không-thời gian liên camera, nhưng agent chỉ truy vấn trên **bảng ghi thuộc tính có sẵn**, không đọc trực tiếp video.

#### 19. ForeSeaQA
- **Nguồn & Năm:** ForeSea, `arXiv:2603.22872`.
- **Camera & Quy mô:** Dùng video CCTV của UCF-Crime (TB 353 s, tối đa 2,113 s); 1,041 câu hỏi MCQ kèm một hoặc nhiều khoảng thời gian đáp án `[t_start, t_end]` qua 6 subtask (*search, activity, event, temporal, counting, anomaly*); hỗ trợ truy vấn *text-only* hoặc *ảnh người + text*.
- **Kết quả:** **ForeSea** (track → index → retrieve 3 clip → video-LLM) đạt `66.0` accuracy · `13.6` temporal IoU (so với `VideoLLaMA3-7B` `64.6 · 13.2`).
- **Điểm mạnh / Hạn chế:** Rất sát luồng nghiệp vụ điều tra thực tế (đưa ảnh đối tượng + hỏi hành động kèm khoảng thời gian bằng chứng), nhưng mọi câu hỏi chỉ chạy trên từng video riêng lẻ và temporal IoU mới đạt `13.6`.

#### 20. MEVA
- **Nguồn & Năm:** Corona et al., WACV 2021, `arXiv:2012.00914`.
- **Camera & Quy mô:** Cơ sở huấn luyện (~100 diễn viên theo kịch bản), **38 camera mặt đất (28 FOV) + 2 drone** trong/ngoài trời; 9,303 giờ thu thập, 328 giờ phát hành, **144 giờ gán nhãn** (22 h công khai, 122 h ẩn chấm NIST ActEV) cho **37 hoạt động cố định** + GPS logger, giấy phép CC-BY-4.0.
- **Kết quả (`nAUDC`, càng thấp càng tốt):** **Argus++** đạt `0.1635` (tụt xuống `0.3330` trên cơ sở lạ / unknown facility).
- **Điểm mạnh / Hạn chế:** Bộ đa camera quy mô giờ lớn nhất trong khảo sát (gấp ~2 bậc so với các bộ khác) và có góc nhìn giao nhau lẫn rời rạc; nhưng không có ngôn ngữ tự nhiên (chỉ 37 lớp cố định) và dữ liệu là diễn tập.

---

### Nhóm J — Dữ liệu tự tạo nhãn cho Temporal Grounding

#### 21. TimeLens2-93K (+ 7 benchmark tham chiếu)
- **Nguồn & Năm:** Zhu et al., `arXiv:2607.17423` (preprint).
- **Quy mô & Pipeline 6 bước (Slide 72):** Từ 34,867 video YouTube (15 domain, 10k `<1m`, 10k `1–10m`, 10k `10–30m`, 3,096 `30–60m`, 1,771 `>1h`) → cắt clip 20–60s và tạo caption bằng `Qwen3-VL 235B` → `Kimi-K2.5` viết câu khẳng định & chọn clip → `Qwen3-VL 30B` và `TimeLens-8B` tự định vị span độc lập → giữ lại khi `set IoU > 0.9` và `cosine ≥ 0.5` (`Qwen3-VL-Embedding`) → tinh chỉnh biên `±3s` bằng `Qwen3-VL 235B` và gộp các đoạn cách nhau `<1s` → còn **93,232 query trên 23,793 video** (12,091 query nhiều đoạn).
- **Hiệu quả & Hạn chế:** Nâng `Qwen3-VL-4B` từ `34.7` lên `47.7` mIoU (bản `TimeLens2-8B` đạt `48.0` trung bình 7 benchmark, dẫn đầu 6/7 tập, chỉ sau `Gemini 2.5 Pro` `70.4` vs `70.2` trên QVHighlights). Tuy nhiên bỏ tới 7/8 nhãn thô (735.4K → 93.2K), không có kiểm tra bởi con người, chỉ là YouTube với câu khẳng định, và giới hạn 2,048 frame/lượt (~34 phút @ 1 fps) không vừa 24 giờ camera thực tế (Slide 3 & 71–72).

---

## 5. Tổng hợp khoảng trống, độ tin cậy số liệu, hiện trạng workspace & khuyến nghị

### 5.1. Sự trùng lặp nguồn dữ liệu & 6 khoảng trống cốt lõi (Slide 5, 6, 76)
1. **Phụ thuộc một nguồn CCTV:** 4/9 bộ video-ngôn ngữ (`UCA`, `UCVL`, `VAD-Instruct50k`, `ForeSeaQA`) và `HAWK` đều tái sử dụng footage của `UCF-Crime`. Chỉ `TUMTraf VideoQA` và `WTS` quay mới hoàn toàn cho benchmark.
2. **Đa camera và ngôn ngữ tự nhiên không gặp nhau:** `MEVA` (38 cam) và `MTMMC` (16 cam) không có ngôn ngữ; `CityFlow-NL` (40 cam) chỉ có mô tả ngắn 1 dòng cho xe; `ARGOS` suy luận trên bảng thuộc tính thay vì video.
3. **Quy mô thời lượng còn nhỏ:** Bộ lớn nhất có câu free-text gắn giờ là `UCA` (121.9 giờ), trong khi `MEVA` có 9,303 giờ nhưng không có ngôn ngữ.
4. **Định vị đúng khoảnh khắc (Moment Grounding) rất yếu trên CCTV:** `UCA` R@1@0.5 đạt `4.66`; `UCF-Crime` Class-wise mAP dưới `14`; `ForeSeaQA` temporal IoU `13.6`; `TimeLens2` chưa từng kiểm thử trên CCTV.
5. **Thước đo (Metric) còn mềm:** `WTS` dùng n-gram overlap trên văn bản dài 58 từ; `UCVL` và `CUVA` chấm bằng LLM judge; `HAWK` tính BLEU trên câu tham chiếu do GPT-4 sinh.
6. **Thiếu bối cảnh & ngôn ngữ Việt Nam:** 0/20+1 bộ được ghi hình tại Việt Nam và 100% văn bản là tiếng Anh.

### 5.2. Kiểm toán độ tin cậy số liệu (Slide 77)
- **Đọc trực tiếp từ PDF:** `UCA`, `WTS`, `TUMTraf VideoQA`, `CUHK-PEDES`, `UFineBench (CFAM)`, `PAB (CMP)`, `HAWK`, `CUVA`, `Holmes-VAD`, `ForeSea`, `ARGOS`, `IRRA`, `RDE`, `RaSa`, `ROGLE`, `π-VAD`, `LEC-VAD`, `DSANet`, `TimeLens2`.
- **Đọc qua trang web:** `MMN`, `UCVL`, `SUTD-TrafficQA`, `Tem-adapter`, `CityLLaVA`, `TrafficVLM`, `AI City summaries`, `VADER`, `VadCLIP`, `CityFlow-NL`, `MTMMC`, `MEVA`, `Gabriella`, `Argus++`, `UCF-Crime`, `XD-Violence`, `ICFG-PEDES`, `RSTPReid`.
- **Không mở được PDF gốc (chỉ qua summary ban tổ chức):** `TrafficInternVL` (AI City 2025 #1) và `MLVR` (AI City 2023 #2).
- **Mâu thuẫn nội tại đã ghi nhận:** `UCVL` (1,699 vs 1,829 video), `TUMTraf` (85,000 vs 87.3k câu hỏi), `CUVA` (10 vs 11 kịch bản), `VadCLIP` (82.08 text vs 88.02 bảng), `LEC-VAD` (22.68 vs 23.68).

### 5.3. Hiện trạng dữ liệu trong workspace `g:\AI20K\Video_to_text`
- **Đã tải sẵn (`data_dl/`):** `Anomaly-Videos-Part-1.zip` (~6.27 GB) và thư mục giải nén `data_dl/Anomaly-Videos-Part-1/Anomaly-Videos-Part-1/` gồm 4 lớp đầu của **UCF-Crime**: `Abuse`, `Arrest`, `Arson`, `Assault` (đây chính là nguồn video gốc cho `UCA`, `UCVL`, `ForeSeaQA`, `VAD-Instruct50k`).
- **Dữ liệu kiểm thử MVP 1 (`data/uploads/`):** Video tổng hợp `synthetic_warehouse_demo.mp4` kèm ground truth `synthetic_warehouse_demo_gt.csv` (5 object passages) và 2 video MP4 thử nghiệm (`vid_0f66a36fe039.mp4`, `vid_e64416f77f5c.mp4`). Chưa có chú thích UCA/ForeSeaQA/TUMTraf trong workspace.

### 5.4. Khuyến nghị lựa chọn dữ liệu cho các bước tiếp theo (MVP 2+)

| Hướng mục tiêu | Bộ dữ liệu ưu tiên | Lý do & Cách tận dụng với MVP 1 hiện có |
|---|---|---|
| **Tìm khoảnh khắc theo câu mô tả trên CCTV thật** | **UCA** (test chính) + **TimeLens2-93K pipeline** (tạo pseudo-label thử nghiệm) | Tận dụng ngay footage `UCF-Crime` đang có trong `data_dl/`; khắc phục điểm mù chưa có CCTV test của `TimeLens2` (Slide 72 gợi ý chạy pipeline 6 bước lên CCTV rồi duyệt tay mẫu). |
| **Truy vấn điều tra kèm ảnh đối tượng & khoảng thời gian** | **ForeSeaQA** | Phù hợp trực tiếp với kiến trúc track-then-index đang xây ở MVP 1 (`ForeSea` cũng dùng pipeline `track → index → retrieve → VLM`). |
| **Camera giao thông cố định & trỏ trực tiếp đối tượng** | **TUMTraf VideoQA** | Format tuple `(c, f, x, y)` tương thích tự nhiên với `track_id`, `timestamp_ms`, `bbox_xyxy` mà SQLite của MVP 1 đã lưu. |
| **Tìm kiếm người / xe theo mô tả thuộc tính** | **CityFlow-NL** (xe đa cam) + **CUHK-PEDES / RSTPReid / PAB** (crop người) | Dùng cho bài toán ReID / mô tả ngoại hình+hành động ở tầng embedding crop track. |
| **Liên kết đa camera & suy luận đồ thị thời gian di chuyển** | **MTMMC** + **ARGOS** (hoặc **MEVA**) | Khảo sát bài toán cross-camera tracking (`IDF1`) và bộ lọc `check_temporal` khi mở rộng từ 1 camera lên nhiều camera. |

---

## 6. Danh mục tham chiếu arXiv (Slide 78)

- **Video & Ngôn ngữ:** `UCA` (`2309.13925`), `MMN` (`2109.04872`), `TimeLens2` (`2607.17423`), `UCVL` (`2502.09325`), `TUMTraf VideoQA` (`2502.02449`), `SUTD-TrafficQA` (`2103.15538`), `Tem-adapter` (`2308.08414`), `WTS` (`2407.15350`), `CityLLaVA` (`2405.03194`), `TrafficVLM` (`2404.09275`), `AI City 2024` (`2404.09432`), `AI City 2025` (`2508.13564`), `ForeSea` (`2603.22872`).
- **Bất thường:** `HAWK` (`2405.16886`), `CUVA` (`2405.00181`), `VADER` (`2511.07299`), `Holmes-VAD` (`2406.12235`), `UCF-Crime` (`1801.04264`), `XD-Violence` (`2007.04687`), `VadCLIP` (`2308.11681`), `π-VAD` (`2505.13123`), `LEC-VAD` (`2506.13095`), `DSANet` (`2511.10334`).
- **Phát hiện hoạt động:** `MEVA` (`2012.00914`), `Gabriella` (`2004.11475`).
- **Người, phương tiện & đa camera:** `CUHK-PEDES` (`1702.05729`), `IRRA` (`2303.12501`), `RDE` (`2308.09911`), `RaSa` (`2305.13653`), `UFineBench/CFAM` (`2312.03441`), `ROGLE` (`2606.01825`), `PAB/CMP` (`2411.17776`), `CityFlow-NL` (`2101.04741`), `AI City 2023` (`2304.07500`), `MTMMC` (`2403.20225`), `ARGOS` (`2604.12762`), `Argus++` (`2201.05290`), `ICFG-PEDES` & `RSTPReid` (dataset papers).
