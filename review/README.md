# Hướng dẫn dùng thư mục `review/` để chấm phản biện trên AI Neon Web

Thư mục này đã gom sẵn đầy đủ file sạch (không chứa key/IP/file nháp thừa) cập nhật cho bản **`v3` (`code_v3`)** chuẩn bị nộp **USENIX Security 2027**.

---

## Lượt 1: Prompt 1 — Math & Security-Invariant Audit (PDF-Only)
1. Mở một cuộc trò chuyện mới trên AI Neon Web (bật chế độ Code Execution / Python nếu có).
2. **Đính kèm DUY NHẤT file:** `paper_main.pdf` *(21 trang: thân bài 13 trang + Ethics/Open Science ở trang 14 + References + Appendices)*
3. Copy toàn bộ nội dung file `prompt_1_USENIX2027_math_audit.md` và gửi.

---

## Lượt 2 / Lượt 3 (Delta Re-Review Mode B hoặc Full Audit Mode A)
1. Mở cuộc trò chuyện trên AI Neon Web.
2. **Đính kèm 2 file:**
   - `paper_main.pdf` *(bản PDF v3 mới nhất)*
   - `artifact_for_review.zip` *(gồm toàn bộ mã nguồn `code/` + 40 unit tests + audit scripts, `code_v3/inputs/{cases.csv,adapters.csv,prereg.json,trials.csv}` với đủ 28,863 receipts, `code_v3/results/`, `infra/`, và `paper/` — đã quét sạch key/IP)*
   *(Nếu chạy Mode B Delta Re-Review, đính kèm thêm file `usenix2027_review_mint-cua.md` từ lượt chấm v2 trước đó và đổi `Mode` thành `B` trong `prompt_2_ready_to_paste.md`.)*
3. Copy toàn bộ nội dung file **`prompt_2_ready_to_paste.md`** (đã điền sẵn `AUTHOR-PROVIDED CONTEXT` phản ánh đúng số liệu `code_v3`) và gửi.
