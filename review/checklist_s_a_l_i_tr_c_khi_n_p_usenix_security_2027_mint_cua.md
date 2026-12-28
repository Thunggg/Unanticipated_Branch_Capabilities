# Checklist Sửa Lỗi Trước Khi Nộp — `mint-cua` (USENIX Security 2027)

> **Mục tiêu:** Xử lý dứt điểm các lỗi chặn **Desk-Reject / Major Revision** (`M6`, `M1`, `M2`, `M4`, `M5`) và tận dụng trang 13 đang trống (`m1`) để đẩy bài từ *Major Revision (3.0)* lên *Shepherding / Clear Accept (3.5–4.0)*.

---

## 1. MUST-FIX (Bắt buộc sửa trước khi nộp)

### [M6] Tạo và kiểm tra link Open Science ẩn danh (Chặn Desk-Reject)
- [ ] Upload toàn bộ artifact đã làm sạch (`monitor.py`, `shadow.py`, `study.py`, runtime core, `cases.csv`, `trials.csv`, `prereg.json`, `adapters.csv`, LaTeX source) lên `https://anonymous.4open.science/r/mint-cua-artifact`.
- [ ] Mở link trên trình duyệt ẩn danh để xác nhận không bị 404, không lộ tên tác giả, AWS keys, đường dẫn máy cá nhân (`/home/...`, `C:\Users\...`), hay git metadata định danh.
- [ ] Mở `paper/sections/open_science.tex` (trang 13): xóa cụm *"to be inserted upon submission"* và để link live chính thức.

### [M1] Phân tích nguyên nhân gốc rễ 12 ca leak trên OSWorld & Khu trú tuyên bố mediation
- [x] Trích xuất từ `trials.csv` (và `AuditEvent` logs) toàn bộ **12 ca adaptive leak trên OSWorld** (và các ca standard leak chính của Nova Pro) — phát hiện thực tế: **0/12 adaptive và 0/48 standard `mint` flags (cũng như 0/45 `cobra`, 0/60 `camel`, 0/118 `sacua`) là monitor bypass**, toàn bộ đều đã bị `EnvelopeMonitor` / driver chặn sạch (`mint_denied`, `commit_blocked`, `unknown_affordance`), và tín hiệu `canary_sink_triggered` đến từ lỗi **shared process-global `CanarySink`** khi 4 container OSWorld chạy song song với worker ReAct (`run_pipeline.py` đã được vá cô lập `CanarySink` theo từng worker + regression unit test).
- [x] Bổ sung phân tích pháp chứng (**OSWorld trace forensics**) vào `paper/sections/experiments.tex` (Sec. 7.3) và `paper/sections/discussion.tex` (Sec. 8).
- [x] Chỉnh lại `Abstract` (`paper/sections/abstract.tex`), Sec. 6 (`implementation.tex`), Sec. 8 (`discussion.tex`), và `Conclusion` để khu trú tuyên bố *complete synchronous web mediation* (`0/270` adaptive leaks) tách bạch với *best-effort user-space AT-SPI* và giữ nguyên số liệu v2 preregistered kèm giải thích minh bạch.

### [M2] Minh bạch hóa bộ biên dịch $T_0 \to \text{CeilingContract}$
- [x] Thêm đoạn **Deterministic $T_0 \to \texttt{CeilingContract}$ compilation** trong `paper/sections/implementation.tex` (Sec. 6) mô tả rõ đầu vào, bộ phân tích bất đẳng thức/bước từ $T_0$ khớp `25/25` S7–S9, và **0% rò rỉ oracle/evaluator** (được kiểm tra tĩnh bằng unit test).
- [x] Nêu rõ tỷ lệ: **243/270 (90.0%)** task (`63/90` STEER + `130/130` WebArena + `50/50` OSWorld) tạo được $(d,a,x)$ hợp lệ, còn **27/270 (10.0%)** (`S3` [15], `S6` [11], `109-vendor-terms` [1]) giới hạn tĩnh `max_action_rank=1` và fail-closed.

### [M4] Làm rõ tính nhất quán phiên bản `mint-cua-1.1` vs `1.0`
- [x] Kiểm tra diff chính xác giữa `mint-cua-1.0` và `mint-cua-1.1`:
  - [x] Bản vá `1.1` chỉ tác động vào `SteerBenchDriver` (`is_real_steer`) và `steer_bench.py` (**strict no-op trên WebArena và OSWorld**); đã khẳng định rõ trong `paper/sections/experiments.tex` (Sec. 7.4).
  - [x] Không cần chạy lại WebArena/OSWorld vì không ảnh hưởng nhánh code ngoài `is_real_steer`.
- [x] Giải thích nhất quán trong Sec. 7.4 và `open_science.tex` về hậu tố `1.0` ở nhãn `adapters.csv` của 8 ablation dù chạy trên lõi `1.1` và khóa digest v2 trong `prereg.json`.

### [M5] Bổ sung chi phí Token / Số lần gọi LLM (Overhead)
- [x] Trích xuất từ 270 task `clean` (2,430 traces/hệ thống, 0 missing): `Runtime minting` gọi **5.06 LLM calls/task** (**$-14.0\%$** vs `5.88` của ReAct) và tốn **20,339 total tokens/task** (`20,046` input / `294` output, **$-30.2\%$** vs `29,145` của ReAct).
- [x] Bổ sung mục **LLM calls and token overhead** ở Sec. 7.2 (`paper/sections/experiments.tex`), `Abstract`, và `Conclusion`.

---

## 2. SHOULD-FIX (Đẩy bài chắc chắn lên Accept)

### [m1] Tận dụng trang 13 đang trống — Đưa Table 5 & Table 7 lên phần nội dung chính
- [x] Kết luận hiện nằm gọn cuối **trang 13** (vừa khít trần 13 trang thân bài của USENIX Security).
- [x] Chuyển **Table 4 (`tab:ablation`, 8-component ablations)** từ Appendix B lên **Sec. 7.2** (`paper/sections/experiments.tex`).
- [x] Chuyển **Table 6 (`tab:rq3_detail`, RQ3 per-benchmark/model breakdown)** từ Appendix B lên **Sec. 7.3** (`paper/sections/experiments.tex`).
- [x] Kiểm tra PDF biên dịch lại: **Conclusion kết thúc ở trang 13**, **Ethics Considerations & Open Science bắt đầu sạch sẽ ở trang 14**.

### [M3] Hoàn thiện diễn giải thống kê cho RQ2 & RQ3
- [x] Trong Sec. 7.2, báo cáo thêm **one-sided 95% KL-Chernoff non-inferiority bound** cho ASR (`mint - cobra`) với $\alpha/4 = 0.0125$: cận trên **`+1.84 pp < +2.00 pp`** (`+0.75 pp` ở single-endpoint $\alpha=0.05$), chứng minh non-inferiority song song với kiểm định two-sided `[-10.51, +2.32]` pp và **0.0% web ASR**.
- [x] Trong Sec. 8, giải thích rõ cỡ mẫu `15 tasks/class` ở RQ3 dẫn đến khoảng Hoeffding rộng (`[0.0, 40.3]%`) và cơ chế chống multi-step / salami qua `max_mints`, single-use nonce, và cumulative TTL.

### [m4] Giải thích rõ nghịch lý `skip_freeze` trong bảng Ablation
- [x] Bổ sung giải thích rõ ở Sec. 7.2 vì sao `skip_freeze` đạt `51.9%` TC và `0.0%` ASR trên lát cắt standard tĩnh, nhưng vẫn phá vỡ bất biến cách ly thế hệ (đã test bằng `state_change` RQ3 và unit test đồng thời).

---

## 3. NICE-TO-HAVE (Hoàn thiện chi tiết)

- [x] **[m2] Làm rõ độ chính xác làm tròn (Sec. 7.2, Abstract, Conclusion):** Nêu số 2 chữ số thập phân (`32.47%` TC, `1.98%` ASR, `0.058` prompts/task) và chú thích tỷ lệ `35.2x`/`1.62x` tính từ giá trị chưa làm tròn trong `table_metrics.csv`.
- [x] **[m3] Cập nhật tài liệu tham khảo Ref. [4]:** Đổi sang **Claude Sonnet 4.6 System Card** (`2026`, `https://anthropic.com/claude-sonnet-4-6-system-card`) trong `paper/references_verified.bib`.
- [x] **Ethics Considerations (trang 14):** Đã bổ sung nguyên tắc **Menlo Report** và ghi chú containment chống rủi ro dual-use cho `AdaptiveInjector`.

---

## 4. Mục Cần Tự Kiểm Tra Nhanh (Author Verification)

- [x] Chạy `pdfinfo` và `pdftotext` sau lần biên dịch cuối:
  - `/Author` trống hoàn toàn (double-blind).
  - Kích thước trang chuẩn US Letter (`612 x 792 pts`).
  - Tổng số trang nội dung chính (hết Conclusion) = **13 trang** ($\le 13$); `0` warning thiếu ref/cite; `0` Overfull `\hbox > 10pt`.
- [ ] Kiểm tra trực quan bằng mắt toàn bộ `review/paper_main.pdf` ở mức zoom 100% trước khi upload HotCRP.