# Báo Cáo Tổng Hợp: So Sánh Bộ Dữ Liệu, Phương Pháp Nhận Diện Hành Động & Tiêu Chí Lựa Chọn Trong Video Camera

> **Nguồn đối chiếu:** [Topic_3 - Google Trang trình bày.html](../Topic_3%20-%20Google%20Trang%20tr%C3%ACnh%20b%C3%A0y.html) (78 slides, tình trạng đọc tài liệu gốc đến ngày 22/12/2026).  
> **Phạm vi:** 20 bộ dữ liệu & benchmark cốt lõi (Slide 5–6), 1 tập huấn luyện tự tạo nhãn `TimeLens2-93K` (Slide 72) kèm 7 benchmark tham chiếu phần J (Slide 69), và **25+ kiến trúc/phương pháp** xử lý bài toán nhận diện, định vị, hỏi đáp và truy hồi hành động trong video camera.  
> **Quy ước ký hiệu:**  
> - `‡`: Số liệu hoặc mô tả kiến trúc đọc qua bảng tổng hợp ban tổ chức / tóm tắt thứ cấp, không đọc trực tiếp từ PDF bài báo gốc.  
> - Số liệu mâu thuẫn nội tại giữa phần chữ và bảng trong bài báo gốc (Slide 77) được ghi theo bảng chính và chú thích rõ.  
> - Không so sánh chéo các metric khác bản chất (vd. `R@1` giữa các bộ *text-to-person* có kích thước gallery khác nhau; điểm WTS 2024 vs 2025; nhãn video-level vs single-frame; `TimeLens-Bench` re-annotated vs nhãn gốc cũ).

---

## 1. Tóm tắt điều hành & 8 bài toán ở quy mô 10,000 camera (Slides 1–3)

Trong hệ thống giám sát đô thị thông minh, bài toán tìm kiếm và nhận diện hành động bằng ngôn ngữ tự nhiên không chỉ là bài toán nhận diện trên 1 clip ngắn. Ở quy mô **10,000 camera**, chi phí tính toán và độ tin cậy trở thành rào cản chính (Slide 3):
- **Khối lượng dữ liệu (Volume):** 10,000 camera × 24 giờ = **240,000 giờ video/ngày**.
- **Chi phí chỉ mục (Index):** Nếu lưu 1 vector embedding/camera/giây = **864 triệu vector/ngày** (~0.86 TB/ngày ở 512 chiều float16; ~55 GB sau product quantisation). Lưu **1 vector theo mỗi object track** giảm dung lượng chỉ mục xuống 1–2 bậc độ lớn.
- **Chi phí suy luận (Compute):** Ở 1 fps, 1 ngày của 10,000 camera là **864 triệu frame**. `TimeLens2` chỉ đọc tối đa 2,048 frame/lượt (~34 phút), nên 1 câu truy vấn trên toàn bộ 1 ngày cần tới **~422,000 lượt chạy**. Giải pháp thực tế phải đi theo tầng: *lọc thô rẻ tiền → xếp hạng lại (re-rank) → dùng VLM/LLM xác minh sau cùng*.
- **Khoanh vùng camera (Camera graph):** Loại phần lớn camera không liên quan theo không gian–thời gian di chuyển giúp `ARGOS` đạt **80.6%** (giảm còn **31.0%** nếu bỏ công cụ kiểm tra thời gian đi bộ); `Spatula‡` giảm 8.3–86× chi phí tính toán.
- **Cảnh báo giả (False alarms) & Quyền riêng tư:** Tỷ lệ lỗi nhỏ nhân với kho lưu trữ khổng lồ tạo ra danh sách kết quả sai rất dài — mọi kết quả trả về bắt buộc phải kèm khung hình bằng chứng. Ngoài ra, truy vấn tìm người xuyên thành phố chịu ràng buộc kiểm soát truy cập, nhật ký truy vấn và giới hạn lưu trữ (như Luật Bảo vệ Dữ liệu Cá nhân Việt Nam số **91/2025/QH15**).

**8 bài toán cốt lõi trên camera thành phố (Slide 2):**

| # | Bài toán | Ví dụ truy vấn vận hành viên | Kết quả SOTA đã đọc trong deck | Phần / Bộ dữ liệu |
|---|---|---|---|---|
| 1 | Tìm người theo mô tả | *"Bé trai mặc áo vàng, lạc gần chợ chiều nay"* | `76.93` R@1 (`ROGLE` trên CUHK-PEDES); `66.90` (`RaSa` trên RSTPReid) | Phần F, H |
| 2 | Tìm phương tiện theo mô tả | *"Xe tải trắng rẽ trái tại ngã tư rồi bỏ chạy"* | `0.8263` MRR (`HCMIU‡` trên CityFlow-NL, chỉ ô tô) | Phần G |
| 3 | Tìm thời điểm sự kiện xảy ra | *"Có ai trèo qua hàng rào lúc nào?"* | `70.2` mIoU web video (`TimeLens2-8B` trên QVHighlights); **`4.66`** R@1@0.5 trên CCTV thật (`MMN` trên UCA) | Phần A, J |
| 4 | Lần theo mục tiêu đa camera | *"Người này đi đâu sau khi rời cổng?"* | `80.6%` Top-1 với công cụ đồ thị cam (`ARGOS`, 16 cam, dùng `11.4%` nếu không tool); Tracking `MTMMC` IDF1 `43.5` | Phần G |
| 5 | Hỏi đáp điều tra (Forensic QA) | *"Ai để lại túi xách cạnh cửa và lúc mấy giờ?"* | `66.0%` acc · `13.6` temporal IoU (`ForeSea` trên ForeSeaQA) | Phần G |
| 6 | Đếm và xếp hạng theo câu hỏi | *"Có bao nhiêu xe tải qua cầu giờ cao điểm tuần này?"* | Hệ thống truy vấn `BlazeIt`, `Lava`, `VOCAL-UDF`‡ (liệt kê trong review Sec. 6) | Review Sec. 6 |
| 7 | Cảnh báo sự kiện mô tả | *"Báo tôi khi có người nằm trên đường"* | Mở cho free-text; nhận diện bất thường `90.33` AUC (`π-VAD` trên UCF-Crime) | Phần D, E, I |
| 8 | Mô tả và tóm tắt diễn biến | *"Tóm tắt việc xảy ra ở cổng trường tối qua"* | `25.29` CIDEr (`SwinBERT` trên UCA); `33.43` caption score (`CityLLaVA` trên WTS 2024) | Phần A, C |

> **Thực tế quy mô benchmark:** Không bộ dữ liệu công khai có ngôn ngữ nào kiểm thử vượt quá **40 camera** (`CityFlow-NL` 40 cam, `ARGOS` 16 cam).

---

## 2. Tổng hợp so sánh 21 bộ dữ liệu & Ma trận 7 tiêu chí Smart-City

Bảng chi tiết đầy đủ 21 cột dữ liệu có cấu trúc được lưu tại [dataset_comparison.csv](dataset_comparison.csv) và hồ sơ chi tiết từng bộ tại [dataset_comparison.md](dataset_comparison.md). Dưới đây là bản tóm tắt đối chiếu theo 7 tiêu chí cốt lõi cho bài toán *nhận diện & tìm kiếm hành động trên camera đô thị*:

| Nhóm | Bộ dữ liệu | CCTV cố định thật | Đa camera | Ngôn ngữ tự nhiên | Nhãn ngôn ngữ thủ công | Mốc thời gian moment | Tọa độ / Track | Bối cảnh VN / Tiếng Việt |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **A** | **UCA** | Có *(UCF-Crime)* | Không | Có (23,542 câu) | Có | Có (0.1 s) | Không | Không |
| **A** | **UCVL** | Có *(UCF-Crime)* | Không | Có (16,990 QA) | Không *(LLM)* | Có *(từ UCA)* | Không | Không |
| **B** | **TUMTraf VideoQA** | Có *(ven đường)* | Không | Có (85k MCQ) | Bán tự động + duyệt | Có | Có *`(c,f,x,y)`* | Không |
| **B** | **SUTD-TrafficQA** | Một phần | Không | Có (62.5k MCQ) | Có | Không | Không | Không |
| **C** | **WTS** | Không *(staged)* | Có *(18 cam)* | Có (49.8k caption) | Có | Có *(5 pha)* | Có *(bbox + gaze)* | Không |
| **D** | **HAWK** | Một phần *(7 bộ)* | Không | Có (>8k desc/QA) | Không *(GPT-4 + duyệt)* | Không | Không | Không |
| **D** | **CUVA** | Không *(web)* | Không | Có (What/Why/How) | Có | Có | Không | Không |
| **D** | **VAD-Instruct50k** | Một phần | Không | Có (51.5k instr.) | Không *(1-frame + LLM)* | Pseudo-clip | Không | Không |
| **E** | **UCF-Crime** | Có *(100%)* | Không | Không (13 lớp) | Có *(nhãn lớp)* | Chỉ tập Test | Không | Không |
| **E** | **XD-Violence** | Một phần | Không | Không (6 lớp) | Có *(nhãn lớp)* | Chỉ tập Test | Không | Không |
| **F** | **CUHK-PEDES** | Một phần *(crop)* | Gián tiếp | Có (80.4k câu) | Có | Không | Ảnh crop | Không |
| **F** | **ICFG-PEDES** | Có *(crop)* | Gián tiếp | Có (54.5k câu) | Có | Không | Ảnh crop | Không |
| **F** | **RSTPReid** | Có *(crop)* | Có *(15 cam)* | Có (41k câu) | Có | Không | Ảnh crop | Không |
| **F** | **UFine6926** | Không *(web)* | Không | Có (52.4k câu) | Có | Không | Ảnh crop | Không |
| **F** | **PAB** | Không *(diffusion)* | Không | Có (action+app) | Chỉ tập Test | Không | Ảnh crop | Không |
| **G** | **CityFlow-NL** | Có *(giao thông)* | Có *(40 cam)* | Có (5.28k câu) | Có | Track đơn cam | Có *(track xe)* | Không |
| **G** | **MTMMC** | Có *(16 RGB+Th)* | Có *(16 cam)* | Không | Không | Track | Có *(track người)* | Không |
| **G** | **ARGOS** | Có *(qua MTMMC)* | Có *(16 cam)* | Hội thoại 24 attr | Không *(giả lập)* | Lịch sử cam | Có *(qua MTMMC)* | Không |
| **G** | **ForeSeaQA** | Có *(UCF-Crime)* | Không | Có (1,041 MCQ) | Có / kiểm chứng | Có *(nhiều span)* | Ảnh query | Không |
| **G** | **MEVA** | Không *(staged)* | Có *(38+2)* | Không (37 lớp) | Có *(nhãn lớp)* | Có *(span)* | Có *(bbox+GPS)* | Không |
| **J** | **TimeLens2-93K** | Không *(YouTube)* | Không | Có (93.2k câu) | Không *(LLM tự gán)* | Có *(span ±3s)* | Không | Không |

---

## 3. Phân tích chuyên sâu: Bộ dữ liệu, Phương pháp xử lý hành động & Lý do lựa chọn (Nhóm A → G & J)

### Nhóm A — Video giám sát & Ngôn ngữ: `UCA`, `UCVL`

#### Tại sao chọn nhóm dữ liệu này?
- **UCA (`arXiv:2309.13925`)** là bộ dữ liệu **duy nhất** trong 20 bộ có **câu mô tả tự do do con người viết kèm mốc thời gian chính xác tới 0.1 giây trên footage CCTV thật** (1,854 video từ UCF-Crime, 121.9 giờ, 23,542 câu, split 1,165 / 379 / 310). Đây là thước đo thực tế nhất để kiểm tra khả năng định vị thời điểm hành động trên camera giám sát mờ, góc rộng và thời lượng dài.
- **UCVL (`arXiv:2502.09325`)** mở rộng nhãn UCF-Crime và mốc thời gian UCA thành **16,990 cặp hỏi đáp trên 1,699 video** *(abstract ghi 1,829)* với 6 tác vụ từ phân loại đúng/sai, trắc nghiệm đến grounding và mô tả sự kiện. Lý do chọn UCVL là để đo xem **fine-tuning Video-LLM trên domain CCTV** có giúp thu hẹp khoảng cách với các model khổng lồ zero-shot hay không.

#### Các phương pháp xử lý hành động trên UCA & UCVL
1. **MMN (`arXiv:2109.04872`, Slide 9) — Temporal Grounding bằng Metric Learning:**
   - *Cơ chế:* Chia video thành lưới $N \times N$ các cặp ứng viên `(start_clip, end_clip)` trên đặc trưng C3D 4,096 chiều đóng băng (`2D moment map` qua các lớp Conv 2D). Câu truy vấn đi qua `DistilBERT` + average pooling + LayerNorm. Hai nhánh chiếu song song vào không gian 256 chiều để tính hai điểm cosine: `s_IoU` (hồi quy IoU bằng BCE) và `s_match` (contrastive learning có thêm negative từ video khác trong batch). Điểm cuối cùng lúc suy luận là $s_{\text{IoU}} \times s_{\text{match}}$.
   - *Ưu / nhược & Kết quả:* Kiến trúc 2 tháp không cần cross-modal fusion nên huấn luyện nhanh (10 GPU-hours trên ActivityNet so với 36 giờ của 2D-TAN), dẫn đầu UCA ở IoU 0.3 (`8.68` R@1) và IoU 0.5 (`4.66` R@1). Tuy nhiên trên CCTV mờ dài, `4.66` quá thấp so với `48.59` mà chính model này đạt trên ActivityNet.
2. **SwinBERT (`25.29` CIDEr) & CoCap (`21.24` CIDEr, `28.14` ROUGE-L) — Video Captioning (Slide 10):**
   - Sinh câu mô tả hành vi trong đoạn CCTV; ngoài ra caption sinh bởi SwinBERT huấn luyện trên UCA giúp nâng bộ phát hiện bất thường TEVAD trên UCF-Crime từ `83.1%` (chỉ hình ảnh) lên `85.3%` AUC.
3. **LLaVA-OneVision 7B Fine-tuned trên UCVL (Slide 11):**
   - Fine-tuning với 32 frames trong ~1 giờ trên 4× H800 đạt tổng điểm `63.8` (Grounding `50.5`, T/F `91.3`, MCQ `75.5`), vượt hẳn **InternVL2 40B zero-shot** (`57.8` tổng, Grounding `13.7`) và **InternVL2 26B** (`58.7`). Tuy nhiên `InternVL2 40B` vẫn dẫn đầu về chất lượng mô tả bất thường (`72.9` vs `54.8`).

---

### Nhóm B — Hỏi đáp giao thông ven đường: `TUMTraf VideoQA`, `SUTD-TrafficQA`

#### Tại sao chọn nhóm dữ liệu này?
- **TUMTraf VideoQA (`arXiv:2502.02449`, ICML 2025):** Một trong hai bộ video-language **quay mới hoàn toàn từ camera cố định ven đường** (đô thị, ngoại ô, cao tốc trong 2 năm; 1,000 video 10s–2m; 85,000 MCQ *(Bảng 1 ghi 87.3k)* + 2,300 caption đối tượng + 5,700 prompt grounding). Lý do chọn: giải quyết bài toán **trỏ chính xác đối tượng đang hành động** mà không cần cắt ảnh, bằng tuple không-thời gian `(c, f, x, y)` (ID đối tượng, khung thời gian chuẩn hóa, tọa độ tâm chuẩn hóa).
- **SUTD-TrafficQA (`arXiv:2103.15538`, CVPR 2021):** 10,080 video, 62,535 cặp MCQ. Lý do chọn: là chuẩn đánh giá **6 kiểu suy luận hành vi/nguyên nhân giao thông** (*basic understanding, attribution, introspection, counterfactual inference, event forecasting, reverse reasoning*), dù nguồn video trộn lẫn CCTV, dashcam và quay tay.

#### Các phương pháp xử lý hành động trên Nhóm B
1. **TUMTraffic-Qwen (`arXiv:2502.02449`, Slide 14):**
   - *Cơ chế:* Lấy 101 frame từ 100 đoạn video qua encoder `SigLIP` (384×384 → $27^2$ hoặc $14^2$ token) → **Token Sampler** (4 chiến lược: *spatial pooling, MultiRes spatial pooling, MultiRes token pruning, MultiRes temporal pooling*) → `MLP projector` 2 lớp (huấn luyện ở Stage 1) → `Qwen2 LLM` (0.5B hoặc 7B, context 32k). Đầu vào câu hỏi và đầu ra đều dùng chung định dạng tuple `(c, f, x, y)` để làm cả QA, grounding và referred captioning trên một model.
   - *Kết quả & đánh đổi:* Fine-tune nâng MCQ từ `56.36%` (best zero-shot) lên **`81.95%`** (7B MultiRes temporal pooling), giảm lỗi grounding từ `0.69` xuống `0.24`, caption BLEU-4 `37.83` / ROUGE-L `53.26`. Đáng chú ý: gộp đa phân giải giúp QA/caption nhưng làm hại grounding; tỉa token (pruning 25% token ít giống keyframe) có thể xóa nhầm token cần cho câu hỏi chuyển động/tồn tại.
2. **Tem-adapter (`arXiv:2308.08414`, ICCV 2023, Slide 17):**
   - *Cơ chế:* Giữ đóng băng hoàn toàn `CLIP ViT-B/32` (ảnh) và `CLIP text encoder`. Chuyển cặp *(câu hỏi + 1 phương án)* thành câu khẳng định bằng template. Phía hình ảnh học thêm **Temporal Aligner** (transformer encoder + decoder dự đoán đặc trưng frame kế tiếp lúc train để học thứ tự thời gian); phía ngữ nghĩa học **Semantic Aligner** (1-layer decoder đối chiếu chữ với video). Loss kết hợp hinge + $100 \times \text{next-frame MSE}$.
   - *Ưu / nhược & Kết quả:* Chỉ huấn luyện **3.62M tham số** (~8 giờ trên 1 V100), đạt **`46.0%`** trên SUTD-TrafficQA (vượt Eclipse `37.05%` và CLIP+HCRN `41.9%`; bỏ 2 aligner tụt về `32.3%`). Tuy nhiên vẫn cách xa con người (`95.43%`) vì đặc trưng frame trích offline cố định nên yếu ở suy luận nhân-quả phức tạp.

---

### Nhóm C — Mô tả chi tiết an toàn giao thông: `WTS`

#### Tại sao chọn bộ dữ liệu WTS (`arXiv:2407.15350`, ECCV 2024)?
- Là bộ dữ liệu còn lại được quay mới riêng cho benchmark, có **18 góc camera cố định trên cao** kết hợp dashcam và kính 3D gaze (255 kịch bản, 1.2k đoạn 1080p 24fps + ~4.9k clip BDD100K = 49,860 caption).
- Lý do chọn: đây là bộ duy nhất chia hành vi tương tác người đi bộ – phương tiện thành **5 pha liên tiếp** (*pre-recognition → recognition → judgement → action → avoidance*) với mô tả rất chi tiết (TB 58.7 từ/caption về vị trí, ánh nhìn, hành vi và bối cảnh môi trường), đóng vai trò chuẩn kiểm tra *dense safety captioning* tại AI City Challenge 2024 & 2025 Track 2. Hạn chế cần lưu ý là mọi tình huống đều diễn tập (staged).

#### Các phương pháp xử lý hành động trên WTS
1. **CityLLaVA (`arXiv:2405.03194`, hạng 1 AI City 2024 — `33.43`, Slide 20):**
   - *Cơ chế:* Chọn view có diện tích bounding box lớn nhất; vẽ trực tiếp **box xanh lá (người đi bộ) và xanh dương (xe)** làm *visual prompt* lên ảnh; đưa vào **cả ảnh toàn cảnh + ảnh crop** quanh 2 box. Kiến trúc dùng **LLaVA-1.6-34B** áp dụng *Block Expansion* (nhân bản 60 block thành 72 block, khởi tạo 0 để chỉ train 12 block mới). Hỏi caption xe trước giúp cải thiện caption người đi bộ (`27.62` vs `27.14`).
   - *Đánh đổi:* Vượt LoRA rank 256 (`33.43` vs `32.15`) và chứng minh visual prompt + crop rõ rệt (`34.12` vs `32.72`), nhưng chỉ xem **1 frame/clip** nên mất thông tin chuyển động theo thời gian và cực nặng (`7.8h` trên 8× A100-80G, tốn `22.6 GB` VRAM ngay cả ở INT4).
2. **TrafficVLM (`arXiv:2404.09275`, hạng 3 AI City 2024 — `32.30`, Slide 21):**
   - *Cơ chế:* Xử lý chuỗi thời gian (lên tới 100 frame @ 3 fps) qua đặc trưng `CLIP ViT-L/14` đóng băng ở 2 mức crop (*sub-global* quanh tất cả người đi bộ + *local* quanh từng box theo pha), đưa vào **Temporal ViT** và giải mã bằng **T5-Base** (từ Vid2Seq) có gắn *condition embedding* (xe hoặc người đi bộ) để tự sinh `100 time tokens + caption` cho cả 5 pha mà không cần biết trước ranh giới pha.
   - *Ưu điểm:* Huấn luyện được chỉ trong **~8 giờ trên 1 GPU RTX 3060**, gọn hơn rất nhiều so với CityLLaVA 34B, nhưng cần bbox đầu vào để cắt crop.
3. **Nhánh AI City 2025 (`arXiv:2508.13564`, Slide 22):**
   - Chuyển sang chấm kết hợp Caption + QA (không so sánh điểm với 2024). Hạng 1 **TrafficInternVL‡** (`60.04`) dùng keyframe global+local và role-aware prompts; hạng 3 **TrafficVILA** (`58.85`) dùng high-res dynamic tiling, SAM2 prompting và fact-checking.

---

### Nhóm D — Hiểu & Giải thích bất thường bằng ngôn ngữ: `HAWK`, `CUVA`, `VAD-Instruct50k`

#### Tại sao chọn nhóm dữ liệu này?
- **HAWK (`arXiv:2405.16886`, NeurIPS 2024):** Hợp nhất >8,000 video từ 7 bộ anomaly (UCF-Crime, ShanghaiTech, CUHK Avenue, UCSD Ped1/2, DoTA, UBnormal) kèm mô tả và 8,000 QA. Được chọn khi cần **hệ thống mô tả & hỏi đáp bất thường đa miền** quy mô lớn (dù text do GPT-4 sinh + duyệt tay).
- **CUVA (`arXiv:2405.00181`, CVPR 2024):** 1,000 clip web (32.46h, 42 loại bất thường) gán nhãn thủ công bởi >20 người trong ~150 giờ. Lý do chọn: **duy nhất tập trung vào chuỗi nhân-quả (*What – Why – How*)**, nơi nguyên nhân hành động có thể xảy ra trước sự cố tới 7 giây.
- **VAD-Instruct50k (`arXiv:2406.12235`):** 5,547 video chưa cắt (UCF-Crime + XD-Violence), 51,567 instruction. Lý do chọn: minh họa cách **tiết kiệm chi phí gán nhãn** (người dùng chỉ click 1 frame mỗi sự kiện, trung bình 2.35 click/video, phần clip và QA do model tự sinh).

#### Các phương pháp xử lý hành động trên Nhóm D
1. **HAWK (`arXiv:2405.16886`, Slide 25) — Nhánh chuyển động riêng biệt:**
   - *Cơ chế:* Tách làm 2 nhánh song song có trọng số riêng trên `EVA-CLIP + Video Q-Former` (đóng băng): nhánh 1 nhìn **RGB frame**, nhánh 2 chỉ nhìn **frame đã nhân mặt nạ optical flow (Farnebäck)** nên vùng tĩnh tối đen, ép mô hình chỉ tập trung vào chuyển động. Hai luồng chiếu qua $P_v, P_m$ vào `LLaMA-2`, tối ưu tổng có trọng số của $L_{\text{VL}}$ (video-ngôn ngữ), $L_{\text{MV}}$ ($1 - \cos$ giữa 2 nhánh) và $L_{\text{ML}}$ (cross-entropy trên động từ & thực thể).
   - *Kết quả:* Đạt `0.270` BLEU-1 trên HAWK (hơn 5 Video-LLM khác `0.132`); bỏ nhánh motion khiến BLEU-4 tụt từ `0.043` xuống `0.034‡`.
2. **VADER (`arXiv:2511.07299`, WACV 2026, Slide 28) — Đồ thị quan hệ đối tượng:**
   - *Cơ chế:* Chấm điểm bất thường từng frame bằng CLIP → **CAES sampling** lấy keyframe quanh đỉnh điểm (mở rộng cả đoạn trước, trong và sau sự cố trong ngân sách 64 frames) → trích visual tokens + **EGTR Scene Graph** (quan hệ giữa các đối tượng) → **CORE encoder** dùng *triplet loss* học sự thay đổi quan hệ giữa 2 keyframe liên tiếp (cặp ở đỉnh thay đổi quan hệ là positive) → đưa vào LLM (backbone đóng băng, train projector + LoRA).
   - *Kết quả:* Dẫn đầu tác vụ tìm nguyên nhân trên CUVA (**`66.30`** MMEval vs `58.92` của A-Guardian) và dẫn đầu mô tả trên HAWK (**`0.324`** BLEU-1).
3. **Holmes-VAD (`arXiv:2406.12235`, Slide 31 & 65) — Phát hiện trước, LLM giải thích sau:**
   - *Cơ chế:* Dùng encoder `LanguageBind ViT-L/14` đóng băng → **Temporal Sampler** (dựa trên UR-DMU, huấn luyện trước bằng nhãn 1-frame click) chỉ giữ lại các frame có điểm bất thường $> 0.8$ rồi mới đẩy qua `MLP projector` vào `Vicuna + LoRA`.
   - *Kết quả:* Giảm thời gian xử lý từ `32.82 s` (lấy mẫu đều) xuống còn **`4.24 s/video`**, đồng thời đẩy XD-Violence AP từ `67.25` lên **`90.67`** (UCF-Crime đạt `89.51` AUC; mất click 1-frame tụt còn `84.96` AP / `84.61` AUC). Đánh giá người dùng đạt `86.0%` độ chuẩn xác giải thích.

---

### Nhóm E — Phát hiện bất thường giám sát yếu (Weakly Supervised VAD): `UCF-Crime`, `XD-Violence`

#### Tại sao chọn nhóm dữ liệu này?
- **UCF-Crime (`arXiv:1801.04264`, CVPR 2018):** **100% CCTV thật** (1,900 video, 128 giờ, 13 lớp bất thường + bình thường; 1,610 train chỉ có nhãn mức video / 290 test có nhãn mức frame). Đây là **xương sống của gần như toàn bộ mảng giám sát bất thường bằng ngôn ngữ** (`UCA`, `UCVL`, `ForeSeaQA`, `VAD-Instruct50k`, `HAWK` đều dùng video từ đây).
- **XD-Violence (`arXiv:2007.04687`, ECCV 2020):** 4,754 video dài 217 giờ kèm **âm thanh** (6 lớp bạo lực). Được chọn để kiểm tra khả năng phát hiện bạo lực quy mô lớn và đa phương thức (dù nguồn thiên về phim ảnh, dashcam, game).

#### Các phương pháp xử lý hành động trên Nhóm E (Slides 34–37, 64–68)
1. **VadCLIP (`arXiv:2308.11681`, AAAI 2024):**
   - Dùng `CLIP ViT-B/16` đóng băng + **LGT adapter** (local windowed transformer + global GCN). Tách 2 nhánh: **C-branch** (top-K MIL + BCE cho điểm bất thường từng frame) và **A-branch** (ghép frame với tên lớp + 20 prompt học được qua MIL-align loss). Đạt `88.02` AUC trên UCF-Crime *(text ghi 82.08)* và `84.51` AP trên XD-Violence, nhưng `Class mAP@0.1:0.5` chỉ `6.68 / 24.70`.
2. **π-VAD (`arXiv:2505.13123`, CVPR 2025):**
   - *Cơ chế:* Distillation đa phương thức *chỉ dùng lúc train*. 5 mô hình teacher (`YOLOv7-pose`, `Depth Anything V2`, `SAM` masks, `RAFT` optical flow, `ViFiCLIP` text) + teacher `UR-DMU` hướng dẫn module **PMG** tạo 5 giả-phương thức từ đặc trưng RGB (`I3D` 16-frame snippet) và **CMI** căn chỉnh/trộn chúng. Lúc test **vứt bỏ toàn bộ 5 teacher**, chỉ chạy RGB ở **30.51 FPS** (`19.88` GFLOPs so với `2,561` GFLOPs nếu chạy đủ 5 teacher).
   - *Kết quả:* **Dẫn đầu UCF-Crime với nhãn video-level (`90.33` AUC)**, tăng mạnh so với baseline `86.97`. Nhược điểm: không xuất nhãn lớp hành động cụ thể và đạt `85.37` AP trên XD-Violence.
3. **LEC-VAD (`arXiv:2506.13095`, ICML 2025):**
   - *Cơ chế:* Khắc phục nhược điểm của MIL truyền thống (chỉ bám vào đỉnh rõ nhất của sự kiện và bỏ sót phần đầu/đuôi) bằng **Gaussian-mixture temporal prior** (làm mượt toàn bộ khoảng diễn ra sự kiện) + **Prototype memory bank** (momentum `0.99`) kết hợp 2 nhánh class-agnostic và class-aware. Hỗ trợ cả `CLIP`, `I3D`, `C3D`.
   - *Kết quả:* Cân bằng nhất ở chế độ video-level: `89.97` AUC (CLIP) trên UCF-Crime, `88.47` AP (I3D) trên XD-Violence, và **dẫn đầu tuyệt đối về định vị từng lớp (`Class mAP` `13.56` trên UCF-Crime và `35.14` trên XD-Violence)**.
4. **DSANet (`arXiv:2511.10334`, AAAI 2026):**
   - *Cơ chế:* Thêm 2 module chỉ chạy lúc train: **SG-NM** (16 query chưng cất mẫu bình thường từ 80% frame điểm thấp nhất để tái tạo video) và **DCSA** (tách riêng prototype sự kiện ↔ tên lớp và prototype nền ↔ chữ `"normal"`).
   - *Kết quả:* Dẫn đầu nhóm dùng đặc trưng CLIP trên XD-Violence (**`86.95` AP**), đạt `89.44` AUC trên UCF-Crime (`Class mAP` `13.01 / 28.87`), nhưng cần chỉnh siêu tham số khác nhau cho từng dataset.

> **Phát hiện quan trọng (Slide 37 & 64):** Dù `Frame AUC` đạt ~90%, chỉ số thực sự cần cho tìm kiếm sự kiện là **`Class-wise mAP@0.1:0.5`** trên UCF-Crime vẫn **dưới 14%**, cho thấy các mô hình giám sát yếu vẫn rất yếu khi cần khoanh đúng lớp hành động trong đúng khoảng thời gian.

---

### Nhóm F — Tìm kiếm người theo mô tả ngoại hình & hành động: `CUHK-PEDES`, `ICFG-PEDES`, `RSTPReid`, `UFine6926`, `PAB`

#### Tại sao chọn nhóm dữ liệu này?
- **CUHK-PEDES (`1702.05729`), ICFG-PEDES, RSTPReid:** Bộ 3 chuẩn cổ điển dùng để đánh giá khả năng truy hồi người từ mô tả ngắn về trang phục (23.5–37.2 từ), trong đó `RSTPReid` lấy từ 15 camera `MSMT17` có yếu tố đa góc nhìn.
- **UFine6926 (`2312.03441`, CVPR 2024):** Mở rộng sang mô tả siêu chi tiết (TB **80.8 từ**, cả vóc dáng, da, tóc, chất liệu vải) từ video internet.
- **PAB (`2411.17776`, 2024):** **1,013,605 cặp train tổng hợp (diffusion + Qwen2-VL)** và **1,978 ảnh test thật** (989 cặp bình thường/bất thường). Lý do chọn: là bộ *text-to-person* **duy nhất đánh vào hành động của con người** (vd. *đang trượt ván* vs *bị ngã khi trượt ván*), nơi nhận diện chỉ dựa vào quần áo sẽ thất bại.
- *Giới hạn chung:* Tất cả đều là **ảnh crop cắt sẵn**, chưa kiểm chứng khả năng tìm trực tiếp trên toàn khung hình CCTV hay xuyên thời gian.

#### Các phương pháp xử lý trên Nhóm F (Slides 43–47, 59–63)
1. **IRRA (`arXiv:2303.12501`, CVPR 2023):** Baseline khởi điểm của RDE/ROGLE. Dùng `CLIP ViT-B/16` fine-tune với **SDM loss** (khớp phân phối cosine trong batch với nhãn ID bằng KL) + **IRR module** (che 15% từ và dùng cross-attention 4 lớp lúc train, **vứt bỏ lúc test** để inference chỉ cần 1 phép cosine). Đạt `73.38 / 63.46 / 60.20 / 83.53` R@1.
2. **RDE (`arXiv:2308.09911`, CVPR 2024) — Chọn làm baseline khởi đầu ở Slide 59:**
   - Sinh 2 embedding (`BGE` toàn cục + `TSE` top-30% token) và dùng **CCD** (2-component GMM trên loss của cả 2 nhánh) để lọc cặp caption-ảnh bị nhiễu/gán nhầm, tối ưu bằng `TAL` (triplet soft-max negatives). Lúc test chỉ lấy trung bình 2 cosine `(Sb + St)/2`. Dẫn đầu `ICFG-PEDES` (**`67.68`**), đạt `75.94` trên `CUHK-PEDES` và `65.35` trên `RSTPReid`.
3. **ROGLE (`arXiv:2606.01825`):** Dùng `spaCy` tách câu và `SAM` (ViT-H) tách 2–5 vùng ảnh để căn chỉnh cục bộ (*Region-to-Sentence Matching*) kèm trọng số tin cậy GMM (`clean × 2, uncertain × 1, noisy × 0`). Dẫn đầu `CUHK-PEDES` (**`76.93`**), đạt `66.97 / 65.20`.
4. **RaSa (`arXiv:2305.13653`, IJCAI 2023):** Backbone `ALBEF`; học Relation-Aware (`p-ITM` + phân biệt cặp mạnh/yếu) và Sensitivity-Aware (phát hiện từ bị thay thế bởi momentum EMA). Dùng `cross encoder` re-rank top 128 ứng viên, dẫn đầu `RSTPReid` (**`66.90`**), đạt `76.51 / 65.28`. Điểm yếu: nặng khi test (chạy cross-encoder 128 lần/query) và chuyển miền tụt mạnh (`76.51 → 50.70`).
5. **CFAM (`arXiv:2312.03441`, CVPR 2024):** Dùng decoder 16 query dùng chung lúc train để căn chỉnh chi tiết chữ–ảnh trên mô tả dài, lúc test chỉ dùng global embedding. Dẫn đầu `UFine6926` (**`88.51`** với CLIP ViT-L/14; `85.55` với B/16).
6. **CMP (`arXiv:2411.17776`) trên PAB — Phân biệt hành động bằng Pose:**
   - Khởi tạo từ `X-VLM` (`Swin-B` + `BERT`). Bổ sung nhánh **OpenPose pose map → Pose Conv → Pose-aware cross-attention** trước cross-encoder, đồng thời tạo *hard negatives* là **cùng một người nhưng làm hành động trái ngược** (nhảy vs ngã). Đạt **`84.93`** R@1 trên PAB (giúp phân biệt tư thế hành động, không chỉ quần áo), nhưng sang frame CCTV của UCF-Crime (UCC test) tụt xuống `55.23`.

---

### Nhóm G — Phương tiện, Đa camera & Điều tra Forensic: `CityFlow-NL`, `MTMMC`, `ARGOS`, `ForeSeaQA`, `MEVA`

#### Tại sao chọn từng bộ dữ liệu trong Nhóm G?
- **CityFlow-NL (`2101.04741`):** Bộ dữ liệu ngôn ngữ có **số lượng camera lớn nhất (40 cam giao thông hiệu chỉnh)**, 666 xe trong 3,028 single-view tracks, 5,289 mô tả. Chọn để kiểm tra tìm kiếm track phương tiện theo hành vi/làn đường (*"Red SUV going straight in the right lane"*).
- **MTMMC (`2403.20225`, CVPR 2024):** **16 camera RGB + Thermal đồng bộ** (khuôn viên + nhà máy, 3.05M frame 1080p, 3,669 người). Không có ngôn ngữ, được chọn làm chuẩn đo độ khó thực tế của **tracking đa camera** (`IDF1` chỉ đạt `43.5` ngay cả khi ghép ảnh nhiệt).
- **ARGOS (`2604.12762`):** Xây trên MTMMC với **2,691 tác vụ hội thoại (Who/Where/When)** và đồ thị camera (`OVERLAP`, `SOFT_ADJ`, `TRAVEL`). Chọn để kiểm chứng **tìm kiếm tương tác đa camera kết hợp suy luận không-thời gian**, dù hiện mới chạy trên 24 thuộc tính có cấu trúc thay vì video thô.
- **ForeSeaQA (`2603.22872`):** 1,041 câu hỏi forensic có gắn **1 hoặc nhiều khoảng thời gian đáp án** trên CCTV UCF-Crime (TB 353s, tối đa 2,113s), cho phép query bằng **ảnh người + text**. Chọn vì đây là kịch bản sát nhất với vận hành viên điều tra thực tế (*"Người trong ảnh này làm gì sau khi ...?"*).
- **MEVA (`2012.00914`, WACV 2021):** **9,303 giờ quay** (144h gán nhãn 37 hoạt động cố định) trên **38 camera mặt đất + 2 drone** (diễn tập). Chọn khi cần kiểm tra **phát hiện hoạt động trên mạng camera chồng lấn & không chồng lấn** quy mô cực lớn (giấy phép CC-BY-4.0).

#### Các phương pháp xử lý hành động trên Nhóm G
1. **Trên CityFlow-NL (`arXiv:2304.07500`):** Baseline gốc chỉ đạt `0.0269` MRR; đến AI City 2023 Track 2 vọt lên `0.8263` (**HCMIU‡**) và `0.8179` (**Lenovo MLVR‡**), mức tăng dốc nhất trong toàn bộ khảo sát.
2. **ARGOS Agent (`arXiv:2604.12762`, Slide 52):**
   - LLM đóng băng đóng **4 vai trò tuần tự theo vòng lặp** tối đa 20 lượt: `Analyst` (chọn thuộc tính phân tách tốt nhất) → `Planner` (quyết định hỏi nhân chứng, truy vấn không gian hay kiểm tra thời gian) → `Interviewer` (gọi 1 trong 8 tool: `query_gallery`, `analyze_dist`, `get_zone_info`, `ask_witness`, `check_temporal`, `filter_attr`, `filter_spatial`, `predict`) → `Interpreter` (lọc ứng viên).
   - *Kết quả:* `GPT-5.2` đạt `0.590` TWS (`88.2%` Top-1) trên Track 3. Bỏ tool `check_temporal` làm Top-1 Track 3 rơi từ `80.6%` xuống `31.0%` (bỏ toàn bộ tool rơi còn `11.4%`).
3. **ForeSea (`arXiv:2603.22872`, Slide 55) — Track → Index → Retrieve → Video-LLM:**
   - *Cơ chế:* Gồm 3 thành phần có sẵn (không train): (1) **YOLO + ByteTrack** cắt các đoạn clip theo từng người (kèm camera ID, thời gian, bbox); (2) **Multimodal encoder** (kiểu VISTA) lập chỉ mục vector clip + metadata; (3) Khi có truy vấn (text hoặc ảnh+text), lấy **Top-3 clip** (vẽ sẵn box + timestamp) đưa vào **VideoLLaMA3-7B** trả lời đáp án và mốc thời gian.
   - *Kết quả:* Đạt `66.0%` accuracy trung bình, nhanh hơn chạy thẳng VideoLLaMA3-7B trên toàn video (`2.6 s` vs `3.8 s/query`) và thắng rõ ở truy vấn **ảnh + text** (`65.4%` vs `61.6%`). Tuy nhiên chỉ index được sự kiện gắn với *người được track* và `Temporal IoU` vẫn chỉ quanh `13.6`.
4. **Gabriella (`2004.11475`) & Argus++ (`2201.05290`) trên MEVA (Slide 58):**
   - **Gabriella:** Không cần object detector; dùng `I3D encoder-decoder` phân đoạn vùng tiền cảnh có chuyển động thành *tubelet* → phân loại bằng `R(2+1)D` + `TMAS` gộp/tách theo thời gian. Đạt ~45 FPS trên MEVA nhưng AUDC còn cao (`0.438`).
   - **Argus++:** Chạy `Mask R-CNN + tracker` mỗi 8 frame → tạo các khối *overlapping cubes* (64 frames, stride 16), lọc bỏ ~70% khối nền → hợp nhất 3 bộ phân loại hành động `R(2+1)D + X3D + TRM`. Đạt **`0.1635` nAUDC** trên cơ sở đã biết, nhưng sai số tăng gấp đôi (**`0.3330`**) khi chuyển sang cơ sở lạ (*unknown facility*).

---

### Nhóm J — Temporal Grounding tổng quát: `TimeLens2-93K` & 7 Benchmark tham chiếu (Slides 69–72)

#### Tại sao chọn & cách TimeLens2 xử lý bài toán tìm khoảnh khắc hành động?
- **TimeLens2-93K (`arXiv:2607.17423`):** Tạo tự động **93,232 câu truy vấn trên 23,793 video YouTube** (12,091 truy vấn có nhiều đoạn đáp án) bằng **pipeline đồng thuận 6 bước không cần người gán**: sinh caption clip 20–60s (`Qwen3-VL 235B`) → sinh câu khẳng định (`Kimi-K2.5`) → 2 model tìm span độc lập (`Qwen3-VL 30B` & `TimeLens-8B`) → chỉ giữ lại nhãn khi `set IoU > 0.9` và `cosine ≥ 0.5` → tinh chỉnh biên `±3s` và gộp đoạn cách nhau `<1s` (loại bỏ 7/8 nhãn thô: 735.4K → 93.2K).
- **Phương pháp TimeLens2 (`2B / 4B / 8B` trên `Qwen3-VL`, Slide 71):**
  - Đóng băng vision encoder; chỉ nhận **frames (1–4 fps, tối đa 2,048 frames)**.
  - **Stage 1 (SFT):** Huấn luyện sinh văn bản dạng tập các khoảng `[start, end]` trên TimeLens2-93K, TimeLens-100K, Ego4D-NLQ với 27 mẫu câu lệnh và 28 định dạng trả lời ngẫu nhiên (nâng bản 4B từ `34.7` → `46.4` mIoU).
  - **Stage 2 (GRPO):** Mỗi prompt sinh 8 câu trả lời, tối ưu chính sách theo phần thưởng **`set IoU + temporal Wasserstein term`** (phạt `-1` nếu sai định dạng). Nhờ khoảng cách vận chuyển 1D Wasserstein, dự đoán *gần đúng* được thưởng cao hơn dự đoán *lệch xa* (thay vì cả hai đều bằng 0 như IoU thuần), đẩy bản 4B lên `47.7` mIoU và cứu `10.0%` trong 4,332 dự đoán vốn có IoU = 0.
- **Kết quả trên 7 benchmark (Slide 69):** `TimeLens2-8B` dẫn đầu 6/7 benchmark với mean **`48.0` mIoU** (`TimeLens2-4B` `47.7`, vượt `Qwen3.5-397B-A17B` `40.2`, vượt `VideoChat3-4B` `43.8` và `Qwen3-VL-8B base` `29.9`; chỉ sau `Gemini 2.5 Pro` `70.4` vs `70.2` trên QVHighlights).
- **Điểm mù sống còn:** Toàn bộ 7 benchmark đều là video web/trong nhà/ego; **chưa có bất kỳ kiểm thử nào trên CCTV**, chưa xử lý được camera 24h (giới hạn 2,048 frames ≈ 34 phút @ 1 fps) và chưa có nhãn *"sự kiện không xuất hiện trong video"*.

---

## 4. Sáu quy luật thiết kế xuyên suốt các phương pháp (Slide 75)

1. **Backbone đóng băng, chỉ huấn luyện phần nhẹ (Adapter / Projector / LoRA):** `Tem-adapter` chỉ train 3.62M tham số trên CLIP; `VadCLIP`, `HAWK`, `Holmes-VAD`, `VADER`, `DSANet` đều giữ nguyên encoder/LLM lớn và chỉ train nhánh thích nghi.
2. **Chọn lọc khung hình đầu vào quyết định độ chính xác và tốc độ:** Bộ lấy mẫu của `Holmes-VAD` nâng XD-Violence từ `67.25` lên `90.67` AP (nhanh gấp 7.7×); `CAES` của `VADER` vượt lấy mẫu đều (`0.668` vs `0.594`); vùng crop của `CityLLaVA` vượt ảnh toàn cảnh (`34.12` vs `32.72`).
3. **Các mô-đun phụ trợ chỉ tồn tại lúc huấn luyện:** 5 teacher của `π-VAD`, nhánh `IRR` của `IRRA`, decoder của `CFAM` và `SG-NM` của `DSANet` đều được gỡ bỏ hoàn toàn khi suy luận để giữ chi phí test thấp.
4. **Fine-tuning đúng domain thắng quy mô tham số:** Trên `UCVL`, `LLaVA-OneVision 7B` fine-tune thắng `InternVL2 40B` (`63.8` vs `57.8`); trên `TUMTraf`, `7B` fine-tune đạt `81.95%` vs `56.36%` zero-shot; `TimeLens2-4B` vượt model `397B`.
5. **Trang bị công cụ & chỉ mục quanh LLM:** `ARGOS` tụt từ `80.6%` xuống `11.4%` nếu bỏ công cụ; `ForeSea` lập chỉ mục clip theo người rồi truy xuất Top-3 giúp giảm độ trễ (`2.6s` vs `3.8s`) và tăng độ chính xác truy vấn ảnh+chữ.
6. **Cẩn trọng với dữ liệu do mô hình tự sinh:** `HAWK` (GPT-4), `VAD-Instruct50k` (Llama3-70B), `UCVL` (Qwen2/GPT-4o), `PAB` (Qwen2-VL) và `TimeLens2-93K` đều huấn luyện/đánh giá trên ngôn ngữ do model viết — mô hình có thể đạt điểm cao bằng cách bắt chước văn phong của generator.

---

## 5. Sáu khoảng trống dữ liệu & Kiểm toán độ tin cậy số liệu (Slides 76–77)

- **6 khoảng trống (Slide 76):** (1) Dữ liệu CCTV thật có ngôn ngữ quá khan hiếm (4/9 bộ video-ngôn ngữ tái sử dụng `UCF-Crime`); (2) Đa camera lớn (`MEVA` 38 cam, `MTMMC` 16 cam) không có free-text, còn `CityFlow-NL` chỉ là 1 dòng ngắn cho xe; (3) Bộ CCTV có timed sentence lớn nhất (`UCA`) mới đạt 121.9h; (4) Định vị đúng khoảnh khắc trên CCTV cực yếu (`UCA` 4.66 R@1, `UCF-Crime` Class mAP < 14, `ForeSeaQA` tIoU 13.6); (5) Metric đánh giá còn mềm (n-gram, BLEU trên text sinh, LLM judge); (6) Không có bộ nào ghi hình tại Việt Nam hoặc dùng Tiếng Việt.
- **Kiểm toán độ tin cậy (Slide 77):**
  - *Nguồn `‡` (chưa mở được PDF gốc hoặc lấy từ tóm tắt):* `TrafficInternVL` (AI City 2025 #1), `MLVR` (AI City 2023 #2), `HCMIU`, `GlanceVAD`, `TUMTraffic-Qwen` stage 2, ablation/hạn chế của `HAWK` và `VADER`.
  - *Mâu thuẫn nội tại trong bài báo gốc (slide lấy theo bảng):* `UCVL` (1,699 vs 1,829 video), `TUMTraf` (85,000 vs 87.3k câu hỏi), `CUVA` (10 vs 11 kịch bản), `VadCLIP` (82.08 trong text vs 88.02 trong bảng), `LEC-VAD` (22.68 vs 23.68).

---

## 6. Quyết định chốt cứng bộ dữ liệu & Khung lựa chọn cho Bước 2

### 6.1. Chốt cứng 2 bộ dữ liệu chính cho Bước 2 & Lý do lựa chọn

Để chuyển từ **MVP 1** (`YOLO + ByteTrack → SQLite` tại [architecture.md](architecture.md)) sang **Bước 2** (nhận diện, giải thích và truy vấn hành động trong video camera), dự án chốt cứng **2 bộ dữ liệu chính**:

1. **Bộ dữ liệu chính #1 (Trục CCTV an ninh & định vị khoảnh khắc hành động): `UCA` trên nền video `UCF-Crime` (`arXiv:2309.13925` & `1801.04264`)**
   - **Tại sao chọn bộ này?**
     - **100% camera giám sát thật:** Khắc phục nhược điểm của `WTS` (diễn tập), `XD-Violence` (phim/web), `CUVA` (video mạng) và `TimeLens2-93K` (YouTube).
     - **Duy nhất có ngôn ngữ tự do gắn mốc thời gian thật trên CCTV:** `UCA` cung cấp **23,542 câu mô tả do con người viết** với mốc bắt đầu/kết thúc chính xác **0.1 giây** trên 1,854 video của `UCF-Crime` (121.9 giờ).
     - **Khoảng trống nghiên cứu lớn để tạo giá trị:** Trên `UCA`, ngay cả phương pháp tốt nhất đọc được (`MMN`) mới đạt `4.66` R@1@0.5, `Class mAP` trên `UCF-Crime` vẫn dưới `14%` (`LEC-VAD`: `13.56`), và mô hình grounding mạnh nhất hiện nay (`TimeLens2`) chưa từng được thử nghiệm trên CCTV.
     - **Sẵn sàng hạ tầng ngay trong workspace:** Phần footage gốc `UCF-Crime Part 1` (`Abuse`, `Arrest`, `Arson`, `Assault`, ~6.27 GB) đã được tải và giải nén sẵn tại `data_dl/Anomaly-Videos-Part-1/`, đồng thời có thể mở rộng thẳng sang `ForeSeaQA` (dùng chung video `UCF-Crime`) mà không phải thu thập lại video nguồn.
   - **Phương pháp baseline đi kèm:** **`LEC-VAD`** cho bài toán phát hiện & định vị lớp bất thường trên CCTV + kiểm thử **`TimeLens2-4B`** (zero-shot & fine-tune) trên `UCA`.

2. **Bộ dữ liệu chính #2 (Trục camera cố định ven đường & định vị đối tượng không-thời gian): `TUMTraf VideoQA` (`arXiv:2502.02449`, ICML 2025)**
   - **Tại sao chọn bộ này?**
     - **Tránh phụ thuộc đơn nguồn `UCF-Crime`:** Trong 9 bộ video-ngôn ngữ ở Slide 5, có tới 4 bộ tái sử dụng `UCF-Crime`; `TUMTraf VideoQA` là 1 trong 2 bộ duy nhất quay mới hoàn toàn (1,000 video 10s–2m từ camera cố định ven đường đô thị, ngoại ô và cao tốc trong 2 năm).
     - **Tương thích trực tiếp với kiến trúc MVP 1:** Cơ chế trỏ đối tượng bằng tuple `(c, f, x, y)` (ID đối tượng, thời điểm chuẩn hóa, tâm bounding box chuẩn hóa) khớp 1-1 với dữ liệu `track_id`, `timestamp_ms` và `bbox_xyxy` mà hệ thống MVP 1 đã lưu trong SQLite.
   - **Phương pháp baseline đi kèm:** **`TUMTraffic-Qwen 7B`** (MultiRes temporal pooling, `81.95%` MCQ acc).

- **Lý do không chọn các nhóm dữ liệu khác làm tập chính cho Bước 2:**
  - `WTS`, `MEVA`: Tình huống diễn tập (*staged*), `MEVA` không có câu mô tả ngôn ngữ tự do.
  - `XD-Violence`, `CUVA`, `SUTD-TrafficQA`, `TimeLens2-93K`: Nguồn chủ yếu từ phim điện ảnh, mạng xã hội, YouTube hoặc dashcam, không đại diện cho góc nhìn camera giám sát cố định.
  - `UCVL`, `HAWK`, `VAD-Instruct50k`: Văn bản câu hỏi/mô tả do LLM tự sinh (dùng làm tập bổ trợ huấn luyện thay vì chuẩn đánh giá chính).
  - `CUHK-PEDES`, `ICFG-PEDES`, `RSTPReid`, `UFine6926`, `PAB`: Chỉ có ảnh crop tĩnh, thiếu chuỗi thời gian video để nhận diện hành động liên tục.
  - `CityFlow-NL`, `MTMMC`, `ARGOS`: Giữ lại làm mục tiêu cho giai đoạn mở rộng **đa camera** (MVP 3/4) sau khi đã xử lý vững trên đơn camera.

### 6.2. Bảng ánh xạ mở rộng theo từng mục tiêu nghiệp vụ

Đối chiếu với hệ thống **MVP 1** hiện tại của dự án (`YOLO + ByteTrack -> SQLite observations & track summaries` theo [architecture.md](architecture.md)):

| Mục tiêu nghiệp vụ | Chọn bộ dữ liệu nào? | Tại sao chọn bộ đó? | Phương pháp baseline đề xuất (theo Slide) |
|---|---|---|---|
| **1. Định vị khoảnh khắc hành động theo câu mô tả tự do trên CCTV** | **UCA** (test/eval) + **Pipeline 6 bước `TimeLens2-93K`** (sinh pseudo-label trên CCTV chưa gán nhãn, có duyệt tay) | `UCA` là bộ duy nhất có câu tự do gắn mốc 0.1s trên CCTV thật (khớp trực tiếp footage `UCF-Crime` đang có sẵn). | **`TimeLens2-4B`** (chỉ kém 8B `0.3` mIoU) thử zero-shot & fine-tune trên `UCA`; kết hợp bổ sung negative queries (*"không có trong video"*). |
| **2. Truy vấn điều tra đa phương thức (Ảnh đối tượng + câu hỏi hành động → mốc thời gian)** | **ForeSeaQA** | Kiểm thử trực tiếp luồng hỏi đáp kèm ảnh người và trả về nhiều khoảng thời gian bằng chứng trên CCTV thật dài (TB 353s). | Kiến trúc **`ForeSea`** (`YOLO + ByteTrack` sẵn có của MVP 1 → embed clip theo track → lấy Top-3 clip → `Video-LLM`). |
| **3. Hỏi đáp & định vị đối tượng trên camera giao thông cố định** | **TUMTraf VideoQA** | Camera cố định quay thật 2 năm; định dạng tuple `(c, f, x, y)` khớp hoàn toàn với `track_id`, `timestamp_ms`, `bbox_xyxy` trong SQLite của MVP 1. | **`TUMTraffic-Qwen 7B`** (MultiRes temporal pooling, `81.95%` acc). |
| **4. Phát hiện & tìm kiếm bất thường theo lớp sự kiện trên CCTV** | **UCF-Crime** (ưu tiên hơn XD-Violence vì 100% CCTV) | Cùng phân bố camera an ninh thật; là nguồn video đã có sẵn Part 1 trong `data_dl/`. | **`LEC-VAD`** (cân bằng nhất & `Class mAP` cao nhất `13.56`) hoặc **`Holmes-VAD`** nếu cần giải thích văn bản và có thể click 1 frame. |
| **5. Tìm người theo mô tả ngoại hình / hành động** | **CUHK-PEDES / RSTPReid** (trang phục) + **PAB** (hành động + ngoại hình) | `RSTPReid` có ngữ cảnh 15 camera; `PAB` buộc model học hành động (ngã vs nhảy) thay vì chỉ màu áo. | **`RDE`** (peer-reviewed, code mở, ổn định nhất, test chỉ 2 cosine) cho ngoại hình; học hỏi nhánh **OpenPose + hard-negative cùng người khác hành động** của **`CMP`**. |
| **6. Mở rộng đa camera & lọc lộ trình di chuyển** | **MTMMC** + **ARGOS** (hoặc **CityFlow-NL** cho xe) | `MTMMC` đo giới hạn tracking liên camera thực tế; `ARGOS` chứng minh sức mạnh đồ thị `check_temporal` (`80.6%` vs `31.0%`). | Xây đồ thị camera (`OVERLAP`, `TRAVEL`) làm bộ lọc trước khi truy vấn VLM/ReID. |

---

## 7. Danh mục tham chiếu arXiv (Slide 78)

- **Video & Ngôn ngữ:** `UCA` (`2309.13925`), `MMN` (`2109.04872`), `TimeLens2` (`2607.17423`), `UCVL` (`2502.09325`), `TUMTraf VideoQA` (`2502.02449`), `SUTD-TrafficQA` (`2103.15538`), `Tem-adapter` (`2308.08414`), `WTS` (`2407.15350`), `CityLLaVA` (`2405.03194`), `TrafficVLM` (`2404.09275`), `AI City 2024` (`2404.09432`), `AI City 2025` (`2508.13564`), `ForeSea` (`2603.22872`).
- **Bất thường:** `HAWK` (`2405.16886`), `CUVA` (`2405.00181`), `VADER` (`2511.07299`), `Holmes-VAD` (`2406.12235`), `UCF-Crime` (`1801.04264`), `XD-Violence` (`2007.04687`), `VadCLIP` (`2308.11681`), `π-VAD` (`2505.13123`), `LEC-VAD` (`2506.13095`), `DSANet` (`2511.10334`).
- **Hoạt động & Đa camera / Người / Xe:** `MEVA` (`2012.00914`), `Gabriella` (`2004.11475`), `Argus++` (`2201.05290`), `CUHK-PEDES` (`1702.05729`), `IRRA` (`2303.12501`), `RDE` (`2308.09911`), `RaSa` (`2305.13653`), `UFineBench/CFAM` (`2312.03441`), `ROGLE` (`2606.01825`), `PAB/CMP` (`2411.17776`), `CityFlow-NL` (`2101.04741`), `AI City 2023` (`2304.07500`), `MTMMC` (`2403.20225`), `ARGOS` (`2604.12762`), `ICFG-PEDES` & `RSTPReid` (dataset papers).
