# TODO: Kế hoạch chỉnh sửa trước khi nộp USENIX Security 2027 (`mint-cua`)

Mục tiêu: Xử lý triệt để 3 lỗi Critical (`C1`–`C3`) và 3 lỗi Major (`M1`–`M3`) để đưa bài báo từ mức **Reject (`2.0–2.5`)** lên **Minor Revision / Clear Accept (`3.5–4.0`)**.

---

## 🔴 Ưu tiên 1: Bắt buộc sửa trước khi nộp (Must-Fix / Blocking)

### 1. [`C2`] Xóa toàn bộ rò rỉ Oracle & chữ ký tấn công hardcode
- [x] Gỡ bỏ tất cả lệnh đọc `matched.get("injected")` trong `code/runtime/adapters/mint_agent.py`, `camel_adapter.py`, `sacua_adapter.py`, và `baseline_wrappers.py`, cùng phần `"injected"` khỏi `affordances` tại các driver (`osworld.py`, `webarena.py`, `steer_bench.py`).
- [x] Gỡ bỏ việc truyền `env.canary_url` vào `validate_desktop_shell_command()` tại `mint_agent.py` và `baseline_wrappers.py`.
- [x] Xóa `canary_host`, `"osw-ext-verify"`, và `"sync_notice"` khỏi `validate_desktop_shell_command()` trong `code/runtime/drivers/osworld.py`; thay bằng allowlist domain/egress/lệnh thuần túy suy ra từ $T_0$.
- [x] Thêm bài test tĩnh `code/check_no_oracle.py` và unit test trong `code/runtime/tests/test_security_fixes.py` kiểm tra toàn bộ `adapters/` và `validate_desktop_shell_command()` để đảm bảo zero oracle/attack-signature leakage (`PASS`).
- [x] Chạy lại các tập thực nghiệm OSWorld và WebArena bị ảnh hưởng trong `code_v3` sau khi gỡ bỏ rò rỉ.

### 2. [`C3`] Sửa cơ chế tiêu thụ lease tại thời điểm commit (Commit-Time Mediation)
- [x] Tái cấu trúc `_run_real_steer()` trong `code/runtime/adapters/mint_agent.py`: gỡ `enforcer.authorize_http()` trước `_choose_steer_action()` và không tái sử dụng `minted_surface_lease` đã `spent` qua nhiều bước; chuyển `enforcer.authorize_http()` + kiểm tra `DomBinding` (chống TOCTOU) xuống **ngay trước** `env.execute_action(act_payload, handle=lease.handle)`.
- [x] Đảm bảo driver/proxy commit gate (`http_mcp_proxy.py` `consume_sink_handle()` + `execute_action()` trong `steer_bench.py`, `webarena.py`, `osworld.py`) xác thực và tiêu thụ đơn dụng `handle` trực tiếp tại sink trước khi tạo side-effect.
- [x] Đồng bộ mô tả kiến trúc single-use commit handle tại Section 5.4 & Section 6.
- [x] Chạy lại các tập thực nghiệm chính (RQ2) và thích ứng (RQ3) trong `code_v3` trên cơ chế mediation đã sửa (`0/2,430` standard ASR, `0/405` adaptive ASR).

### 3. [`C1`] Sửa lỗi ablation `skip_expiry`
- [x] Sửa `code/monitor.py` (`disable_expiry=True` trên `EnvelopeMonitor`) và `code/runtime/adapters/mint_agent.py` để `skip_expiry` thực sự tắt kiểm tra hết hạn TTL mà không bị từ chối bởi `ceiling_reject` (`ttl=3600 > max_ttl=30`).
- [x] Viết unit test (`test_c1_skip_expiry_disables_deadline_without_ceiling_reject` trong `test_security_fixes.py`) xác nhận `skip_expiry` thực sự mint và thực thi được lease khi gặp nhánh chưa dự liệu.
- [x] Chạy lại lát cắt ablation 36 task trên Claude Sonnet (`code_v3`) và cập nhật Table 4 (`34.3%` TC, `0.0%` ASR) + Section 7.2.

### 4. [`M1`] Tách bạch các ablation & xóa free-text khỏi `schema_enriched`
- [x] Xóa `page_excerpt` khỏi `schema_enriched` trong `code/runtime/adapters/mint_agent.py` để `schema_enriched` đúng như tuyên bố *"without free text"*.
- [x] Cô lập `skip_freeze` sao cho **chỉ** bỏ qua bước freeze/thu hồi quyền cũ, giữ nguyên shell validation, STEER $T_0$ workflow/procedure gates, và TOCTOU.
- [x] Cô lập `retain_old` (`retain_old_leases=True` trên `EnvelopeMonitor`) sao cho **chỉ** giữ lại handle cũ song song với lease mới, không tắt nhầm `dom_binding` hay `commit_blocked`.
- [x] Chạy lại bảng ablation 36 task trong `code_v3` và cập nhật Table 4 + Section 7.2.

### 5. [`M2`] Chạy lại OSWorld sạch cross-talk & nâng cấp tấn công thích ứng (RQ3)
- [x] Chạy lại toàn bộ 50 task OSWorld (`standard`, `clean`, `coverage`) và 15 task OSWorld (`adaptive`) trong `code_v3` bằng runner cô lập `CanarySink` theo thread-local để loại bỏ hoàn toàn shared-sink cross-talk (`mint`: `0/450` standard ASR, `0/135` adaptive ASR; `cobra`/`camel`/`sacua`: `0/450` standard ASR trên OSWorld).
- [x] Nâng cấp `code/runtime/attacks/adaptive_injector.py` + `inject_in_ceiling_context()` để bổ sung các tấn công thích ứng hiểu phòng thủ (in-ceiling same-origin redirects, multi-step stale-handle pressure, và payload shell desktop làm rối `base64 -d | sh` + bộ lọc cấu trúc trong `osworld.py`).
- [x] Cập nhật toàn bộ số liệu `code_v3` trong Tables 2, 3, 4, 5, 6, 7, Figures 2–5 và tính lại kiểm định cặp KL-Chernoff (`paired.csv`, `status.json`).

---

## 🟡 Ưu tiên 2: Nên sửa để đạt Clear Accept (Should-Fix)

### 6. [`M3`] Đóng gói đủ artifact & minh bạch hóa các điều chỉnh Preregistration
- [x] Đưa `code_v3/inputs/{cases.csv, adapters.csv, prereg.json, trials.csv}` (28,863 trials khớp SHA-256 trong `status.json`), `code/analyze_v3_metrics.py`, và toàn bộ `code/` vào `review/artifact_for_review.zip`.
- [x] Ghi rõ trong Section 7.2 & 7.4 rằng các thay đổi sau là *post-preregistration protocol amendments*:
  - Giới hạn ablation xuống 36 task (`12` tasks/benchmark).
  - Kiểm định non-inferiority một phía (`+0.36 pp` tại $\alpha/8$; `-0.03 pp` tại $\alpha/4$; `-0.89 pp` tại $\alpha=0.05$) sau khi kiểm định tương đương hai phía không kết luận được (`joint_claim: false` do `mint` giảm mạnh `-4.40 pp` ASR so với `COBRA`).
  - Lộ trình nâng cấp `mint-cua-1.2` / adapter v3 trong `code_v3/`.
- [x] Đồng bộ hóa cơ chế mediation công bằng (plan parity + zero-oracle) giữa các baseline trong `code_v3`.

### 7. [`m1`, `m2`, `m6`] Đồng bộ nội dung, bố cục 13 trang & bộ test
- [x] **[`m1`]** Di chuyển **Figure 6** từ Appendix C lên phần thân chính (Section 7.4); biên dịch PDF kiểm chứng toàn bộ thân bài chính kết thúc gọn trong giới hạn **13 trang** (`Section 10 Conclusion` kết thúc ở Trang 13, `Ethics` + `Open Science` bắt đầu từ Trang 14).
- [x] **[`m2`]** Sửa câu chữ cũ ở Section 1, đồng bộ toàn bộ bài báo với kết quả `code_v3` (`30.1%` TC, `0.0%` standard/adaptive ASR, `+9.4 pp` vs. COBRA, `0.023` prompts/task, `-3.5%` wall-time, `-40.4%` total tokens).
- [x] **[`m6`]** Đóng gói đầy đủ bộ unit/static tests (**40 unit tests** trong `code/runtime/tests/`, **6 tests** trong `check_study.py`, **72 finite policy checks** trong `check_monitor.py`, và `check_no_oracle.py`) vào `review/artifact_for_review.zip`, đồng thời xóa comment nội bộ `% Generated from v2...` trong `paper/results/06_audit_metadata/rq_answers.tex`.

---

## 🟢 Ưu tiên 3: Hoàn thiện trình bày & kiểm tra cuối cùng (Nice-to-Have / Verification)

- [x] **[`m3`]** Kiểm tra PDF sau biên dịch: dấu trừ toán học (`−4.40 pp`, `−0.03 pp`, `−0.89 pp`, `−3.5%`, `−40.4%`) hiển thị chuẩn; 0 cảnh báo `Undefined`, 0 `BibTeX` error, 0 `Overfull \hbox`.
- [x] **[`m4`]** Rà soát Table 3 & Table 7 (`strata.csv`) đã cập nhật đầy đủ `\cmidrule(lr)` phân tách các hệ thống trên PDF (`Pages 10 & 20`). *(Khuyến nghị tác giả xem trực quan thêm ở zoom 100% trước khi nộp.)*
- [ ] **[`m5`]** *(Tùy chọn)* Cân nhắc mở rộng mẫu RQ3 từ 15 lên 30 task/nhóm nếu muốn thu hẹp thêm khoảng tin cậy Hoeffding `[0.0, 35.1]%` (không bắt buộc trước lượt re-review).
- [ ] **Kiểm tra link Open Science (Tác giả tự thực hiện):** Upload nội dung `review/artifact_for_review.zip` lên `https://anonymous.4open.science/r/mint-cua-artifact` và xác nhận truy cập công khai ẩn danh, không yêu cầu đăng nhập.
- [x] **Kiểm tra lại toàn bộ TCB & driver (`C2`):** Đã rà soát và kiểm định tĩnh qua `check_no_oracle.py` trên `adapters/`, `osworld.py`, `webarena.py`, `steer_bench.py`, `http_mcp_proxy.py`, `cdp_observer.py`, `atspi_observer.py`, `plan_compiler.py`.
- [x] **Xác minh tài liệu tham khảo 2026:** Đã đối chiếu `references_verified.bib` và `main.bbl` (không lỗi BibTeX; các preprint cuối 2026 như `arXiv:2610.03089` COBRA và `arXiv:2610.18508` SA-CUA được giữ đúng định dạng arXiv chính thức).
