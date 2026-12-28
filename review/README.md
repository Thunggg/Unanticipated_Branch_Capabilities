# Hướng dẫn dùng thư mục `review/` để chấm phản biện trên AI Neon Web

Thư mục này đã gom sẵn đầy đủ file sạch (không chứa key/IP/file nháp thừa) cho 2 lượt chấm phản biện chuẩn **USENIX Security 2027**.

---

## Lượt 1: Prompt 1 — Math & Security-Invariant Audit (PDF-Only)
1. Mở một cuộc trò chuyện mới trên AI Neon Web (bật chế độ có Code Execution / Python nếu có).
2. **Đính kèm DUY NHẤT file:** `paper_main.pdf`
   *(Không đính kèm zip/code ở lượt này vì Prompt 1 khóa chế độ `PDF-Only Ground Truth`.)*
3. Copy toàn bộ nội dung file `prompt_1_USENIX2027_math_audit.md` và gửi.
4. Kết quả xuất ra là báo cáo `math_audit_mint-cua.md` chỉ ra mọi kẽ hở toán học, đếm mẫu, biên thống kê, hoặc counterexample bảo mật trên đúng PDF.

---

## Lượt 2: Prompt 2 — Full USENIX Security 2027 PC Review
1. Mở một cuộc trò chuyện **mới riêng biệt** trên AI Neon Web.
2. **Đính kèm 2 file:**
   - `paper_main.pdf` *(bản thảo PDF 20 trang v2 mới nhất)*
   - `artifact_for_review.zip` *(nguồn LaTeX, kết quả CSV/TeX v2 đã freeze, `monitor.py`, `shadow.py`, `study.py`, và driver/adapter cốt lõi — đã quét sạch key/IP)*
   *(Khuyến nghị đính kèm cả hai để AI đối chiếu trực tiếp PDF với code TCB & số liệu `strata.csv`/`table_metrics.csv`; nếu web giới hạn file, đính kèm riêng `paper_main.pdf` vẫn chạy bình thường.)*
3. Copy toàn bộ nội dung file **`prompt_2_ready_to_paste.md`** (đã điền sẵn mục `AUTHOR-PROVIDED CONTEXT` và từ khóa `proceed` để AI chạy thẳng không hỏi lại) và gửi.
4. Kết quả xuất ra là báo cáo `usenix2027_review_mint-cua.md` gồm đánh giá 3 PC Reviewer + PC Chair Meta-Review + xác suất Accept/Major Revision/Reject + Roadmap sửa bài chi tiết.

---

## Lượt 3 (sau khi sửa bài theo góp ý Lượt 1 & 2)
- Chạy lại `prompt_2_USENIX2027_full_review.md` ở **Mode B** kèm `paper_main.pdf` đã sửa + file `usenix2027_review_mint-cua.md` từ Lượt 2 để kiểm tra xem còn lỗi Critical/Major nào hay đã sẵn sàng nộp.
