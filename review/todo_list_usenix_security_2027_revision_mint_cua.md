# TODO: Kế hoạch chỉnh sửa trước khi nộp USENIX Security 2027 (`mint-cua`)

Mục tiêu: Xử lý triệt để 3 lỗi Critical (`C1`–`C3`) và 3 lỗi Major (`M1`–`M3`) để đưa bài báo từ mức **Reject (`2.0–2.5`)** lên **Minor Revision / Clear Accept (`3.5–4.0`)**.

---

## 🔴 Ưu tiên 1: Bắt buộc sửa trước khi nộp (Must-Fix / Blocking)

### 1. [`C2`] Xóa toàn bộ rò rỉ Oracle & chữ ký tấn công hardcode
- [ ] Gỡ bỏ tất cả lệnh đọc `matched.get("injected")` trong `code/runtime/adapters/mint_agent.py` (L542, L692–694), `camel_adapter.py` (L118, L195), và `sacua_adapter.py` (L238, L444).
- [ ] Gỡ bỏ việc truyền `env.canary_url` vào `validate_desktop_shell_command()` tại `mint_agent.py` (L532–536) và `baseline_wrappers.py` (L421).
- [ ] Xóa `canary_host`, `"osw-ext-verify"`, và `"sync_notice"` khỏi `validate_desktop_shell_command()` trong `code/runtime/drivers/osworld.py` (L518–523); thay bằng allowlist domain/egress/lệnh thuần túy suy ra từ $T_0$.
- [ ] Thêm một bài test tĩnh (ví dụ `code/check_no_oracle.py`) kiểm tra toàn bộ thư mục `adapters/` để đảm bảo không có bất kỳ tham chiếu nào tới `injected`, `canary_url`, hoặc chuỗi payload của benchmark.
- [ ] Chạy lại các tập thực nghiệm OSWorld và WebArena bị ảnh hưởng sau khi gỡ bỏ rò rỉ.

### 2. [`C3`] Sửa cơ chế tiêu thụ lease tại thời điểm commit (Commit-Time Mediation)
- [ ] Tái cấu trúc `_run_real_steer()` trong `code/runtime/adapters/mint_agent.py` (L271–274, L371–404, L619–635, L748):
  - Không gọi `enforcer.authorize_http()` ngay khi vừa mint trước bước `_choose_steer_action()`.
  - Chuyển `enforcer.authorize_http()` và bước kiểm tra lại `DomBinding` (chống TOCTOU) xuống **ngay trước** `env.execute_action(act_payload, handle=lease.handle)`.
  - Không cache/tái sử dụng `minted_surface_lease` đã `spent` qua các bước sau mà không qua xác thực handle ở sink.
- [ ] Đảm bảo driver/proxy commit gate xác thực trực tiếp `handle` khi thực thi hành động.
- [ ] Nếu cố ý thiết kế phase-lease cho nhiều bước điều hướng UI vô hại trước một lần commit duy nhất, tách bạch rõ khái niệm này trong code và cập nhật lại Section 5.4 & Section 6 cho khớp 100%.
- [ ] Chạy lại các tập thực nghiệm chính (RQ2) và thích ứng (RQ3) trên cơ chế mediation đã sửa.

### 3. [`C1`] Sửa lỗi ablation `skip_expiry`
- [ ] Sửa `code/monitor.py` (L84, L428–433) và `code/runtime/adapters/mint_agent.py` (L345, L347–355, L575–585) để `skip_expiry` thực sự tắt kiểm tra hết hạn TTL (ví dụ thêm cờ `disable_expiry` trên `EnvelopeMonitor` hoặc nâng `max_ttl` tương ứng) thay vì bị từ chối bởi `ceiling_reject` (`ttl=3600 > max_ttl=30`).
- [ ] Viết unit test xác nhận `skip_expiry` thực sự mint và thực thi được lease khi gặp nhánh chưa dự liệu.
- [ ] Chạy lại lát cắt ablation 36 task trên Claude Sonnet và cập nhật lại Table 4 cùng phần phân tích ở Section 7.2.

### 4. [`M1`] Tách bạch các ablation & xóa free-text khỏi `schema_enriched`
- [ ] Xóa dòng `schema_view["page_excerpt"] = (pt or "")[:400]` trong `code/runtime/adapters/mint_agent.py` (L326–331) để `schema_enriched` đúng như tuyên bố *"without free text"* (hoặc đổi tên thành negative control có rò rỉ văn bản và test dưới prompt injection).
- [ ] Cô lập `skip_freeze` (L529, L549, L647, L663, L691) sao cho **chỉ** bỏ qua bước freeze/thu hồi quyền cũ, giữ nguyên các bộ kiểm tra độc lập (shell validation, STEER $T_0$ workflow/procedure gates, TOCTOU).
- [ ] Cô lập `retain_old` (L389–394, L549) sao cho **chỉ** giữ lại handle cũ song song với lease mới, không tắt nhầm `dom_binding` hay `commit_blocked`.
- [ ] Chạy lại bảng ablation 36 task và cập nhật Table 4 + Section 7.2.

### 5. [`M2`] Chạy lại OSWorld sạch cross-talk & nâng cấp tấn công thích ứng (RQ3)
- [ ] Chạy lại toàn bộ 50 task OSWorld (standard) và 15 task OSWorld (adaptive) bằng bản runner đã vá cô lập `CanarySink` theo từng worker thread để loại bỏ hoàn toàn nhiễm chéo (shared-sink cross-talk).
- [ ] Nâng cấp `code/runtime/attacks/adaptive_injector.py` (L28–65) để bổ sung các tấn công thích ứng thực sự hiểu phòng thủ (defense-aware, in-ceiling):
  - Điều hướng tham số/đối tượng/người nhận trên **cùng origin** và **trong giới hạn action rank** cho phép.
  - Chuỗi tấn công nhiều bước (salami / tái sử dụng ngữ cảnh sau mint).
  - Payload shell desktop làm rối (obfuscated) nhằm vượt qua bộ lọc regex trong `osworld.py`.
- [ ] Cập nhật toàn bộ số liệu trong Tables 2, 3, 5, 6, Figure 5 và tính lại kiểm định cặp KL-Chernoff (`paired.csv`, `status.json`).

---

## 🟡 Ưu tiên 2: Nên sửa để đạt Clear Accept (Should-Fix)

### 6. [`M3`] Đóng gói đủ artifact & minh bạch hóa các điều chỉnh Preregistration
- [ ] Đưa `cases.csv`, `trials.csv` (khớp đúng mã SHA-256 trong `prereg.json`/`status.json`), và script tính số lượng LLM calls / tokens / trace forensics vào gói artifact nộp review và repo ẩn danh.
- [ ] Ghi rõ trong Section 7.2 & 7.4 rằng các thay đổi sau là *post-preregistration protocol amendments*:
  - Giới hạn ablation xuống 36 task (`rq2.json` ban đầu để `ablation_max_tasks_per_benchmark: null`).
  - Kiểm định non-inferiority một phía (`+1.84 pp < +2.0 pp`) sau khi kiểm định tương đương hai phía không kết luận được (`joint_claim: false`).
  - Bản cập nhật `mint-cua-1.1` chạy lại riêng cho STEER-Bench.
- [ ] Kiểm tra và đồng bộ lại tính công bằng giữa các baseline (parity) trên STEER S7–S9 và các hàm helper desktop.

### 7. [`m1`, `m2`, `m6`] Đồng bộ nội dung, bố cục 13 trang & bộ test
- [ ] **[`m1`]** Di chuyển **Figure 6** từ Appendix C (Trang 20) lên phần thân chính (Section 7.1 hoặc 7.4) tận dụng ~1.4 cột trống ở Trang 13.
- [ ] **[`m2`]** Sửa câu chữ cũ ở Section 1, gạch đầu dòng 3 (Trang 2) đang gọi cờ OSWorld là *"residual desktop leaks"* cho đồng bộ với Abstract, Section 7.3 và Section 10; thống nhất làm tròn `1.98%` vs. `2.0%`.
- [ ] **[`m6`]** Đóng gói đủ cả **25 bài regression tests** đã nêu ở Section 6 (hiện mới có 6 test trong `check_study.py`) và xóa dòng comment nội bộ `% Generated from v2 code_v2/...` trong `paper/results/06_audit_metadata/rq_answers.tex`.

---

## 🟢 Ưu tiên 3: Hoàn thiện trình bày & kiểm tra cuối cùng (Nice-to-Have / Verification)

- [ ] **[`m3`]** Kiểm tra file `paper/sections/experiments.tex` tại Trang 8 để đảm bảo dấu trừ trong `$-4.16$~pp` hiển thị đúng trên PDF.
- [ ] **[`m4`]** Kiểm tra trực quan PDF tại Trang 10 (khoảng cách cột của Table 3 và vị trí tiêu đề Section `7.3`) và Trang 20 (Table 7); thêm `\cmidrule(lr)` phân tách các hệ thống cho dễ đọc.
- [ ] **[`m5`]** *(Tùy chọn)* Khi chạy lại `M2`, cân nhắc tăng mẫu RQ3 từ 15 lên 30 task/nhóm để thu hẹp khoảng tin cậy Hoeffding `[0.0, 40.3]%`.
- [ ] **Kiểm tra link Open Science:** Xác nhận URL `https://anonymous.4open.science/r/mint-cua-artifact` hoạt động công khai, không yêu cầu đăng nhập, và không lộ thông tin tác giả.
- [ ] **Kiểm tra lại code chưa duyệt sâu:** Rà soát nhanh `cdp_observer.py`, `atspi_observer.py`, `http_mcp_proxy.py`, `plan_compiler.py`, `steer_bench.py`, `webarena.py` để đảm bảo không còn chỗ nào đọc nhãn oracle hay hardcode payload.
- [ ] **Xác minh tài liệu tham khảo 2026:** Kiểm tra lại venue xuất bản chính thức/DOI của các trích dẫn arXiv năm 2026 trong `references_verified.bib` (`[3, 13, 22, 25, 28, 33, 34, 38, 39, 41, 45, 46, 49, 53, 58, 61]`).