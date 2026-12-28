# Checklist tránh desk reject: USENIX Security ’27 (Cycle 2)

Đối chiếu theo [CFP chính thức](https://www.usenix.org/conference/usenixsecurity27/call-for-papers). CFP có thể được sửa, nên hãy đọc lại trước khi nộp.

**Ký hiệu:** **[CFP]** là quy định hoặc khuyến nghị trong CFP. **[Mẹo]** là bước tự kiểm tra tôi đề xuất thêm.

## 0. Mốc thời gian (giờ AoE)

AoE là UTC−12. 23:59 AoE tương đương 18:59 giờ Việt Nam ngày hôm sau.

- [ ] **19/01/2027:** đăng ký bắt buộc (tiêu đề, tác giả, abstract không để trống, topic)
- [ ] **26/01/2027:** nộp bài
- [ ] **29/01/2027:** hạn artifact (chỉ upload và cập nhật URL, không được sửa PDF)

## 1. Template và khổ giấy

- [ ] [CFP] Dùng LaTeX với [template USENIX Security 2027](https://www.usenix.org/sites/default/files/usenixsecurity2027_latex_templates.zip). Không chấp nhận Word.
- [x] [CFP] Nộp file PDF, khổ **US Letter** (không phải A4)
- [x] [CFP] Hai cột, Times Roman 10pt, giãn dòng 12pt
- [x] [CFP] Vùng chữ 7" × 9"
- [x] [CFP] Bài vẫn đọc hiểu được khi in đen trắng (hình, biểu đồ, bảng)

## 2. Giới hạn trang

- [x] [CFP] Phần thân bài **tối đa 13 trang**, không tính References và appendix
- [x] [CFP] References và appendix tùy chọn không giới hạn khi nộp
- [x] [CFP] Bài đọc hiểu được mà không cần appendix tùy chọn (reviewer không bắt buộc đọc)

## 3. Không “ăn gian” định dạng

CFP cấm thu hẹp khoảng trắng hoặc đổi định dạng mặc định. Chỉ được cắt nội dung.

- [x] [CFP] Không có `\vspace` âm
- [x] [CFP] Không dùng `savetrees`, `titlesec`
- [x] [CFP] Không xóa khối tác giả để lấy thêm chỗ
- [x] [CFP] Không đổi font
- [x] [Mẹo] Không chỉnh lề, khoảng cách cột, giãn dòng (`geometry`, `\linespread`, `\setlength`, `\enlargethispage`)

## 4. Ẩn danh (double-blind)

- [x] [CFP] Trang đầu không có tên tác giả, đơn vị
- [x] [CFP] Nội dung không làm lộ danh tính
- [x] [CFP] Trích dẫn bài cũ của mình ở ngôi thứ ba
- [ ] [CFP] Link artifact và trang đích không lộ danh tính, không theo dõi người truy cập
- [ ] [CFP] Repo không lộ username, tên tổ chức, lịch sử commit
- [x] [Mẹo] Bỏ Acknowledgments, mã grant
- [x] [Mẹo] Kiểm tra metadata PDF, đường dẫn và logo trong hình, ảnh chụp màn hình

## 5. Phụ lục

- [x] [CFP] **Bắt buộc:** có appendix **“Open Science”**, mô tả artifact và cách truy cập, hoặc giải thích vì sao không cung cấp được
- [x] [CFP] Ghi rõ artifact nào sẽ không công khai
- [x] [CFP] Nên có appendix **“Ethical Considerations”** (không bắt buộc, nhưng rất được khuyến khích)
- [x] [CFP] Nếu có lỗ hổng: nêu tình trạng hoặc kế hoạch disclosure (ai, cách nào, khi nào)

## 6. Artifact

- [ ] [CFP] Dùng link ẩn danh, điền vào ô riêng trên HotCRP (nên ghi cả trong Open Science)
- [ ] [CFP] Nếu dùng [anonymous.4open.science](https://anonymous.4open.science), nhập conference ID `SEC27`
- [ ] [CFP] Link còn truy cập được đến hạn shepherd approval (18/05/2027)
- [ ] [CFP] Không cập nhật artifact sau 29/01/2027
- [ ] [Mẹo] Mở thử link bằng cửa sổ ẩn danh

## 7. References và sử dụng AI

- [ ] [CFP] Xác minh từng reference có thật, đúng tác giả. Trích dẫn bịa có thể bị desk reject.
- [ ] [CFP] Nên chạy [hallucinator](https://github.com/gianlucasb/hallucinator), công cụ mà hội nghị cũng dùng
- [ ] [CFP] Đã rà soát mọi nội dung do AI tạo (chữ, code, dữ liệu, reference)
- [ ] [CFP] **Bắt buộc:** điền **AI Usage Statement** trong form HotCRP, kể cả khi chỉ dùng AI để sửa, dịch, định dạng

## 8. Nội dung và chính sách

- [x] [CFP] Đúng phạm vi security/privacy. Bài về ML phải đọc [hướng dẫn riêng](https://www.usenix.org/conference/usenixsecurity27/submitting-ml-work-usenix-security).
- [ ] [CFP] Bài hoàn chỉnh, không có lỗi biên tập nghiêm trọng
- [x] [Mẹo] Không còn `TODO`, `??`, `[?]`, comment nội bộ hiện trên PDF
- [ ] [CFP] Bài SoK có tiêu đề bắt đầu bằng `SoK: `
- [ ] [CFP] Không nộp song song, không đạo văn
- [ ] [CFP] Nêu rõ phần trùng lặp với bài liên quan của mình. Bài đang chờ duyệt thì trích ẩn danh và email bản không ẩn danh cho chairs (sec27chairs@usenix.org).
- [ ] [CFP] Bài này **không** bị reject ở Cycle 1 của Security ’27

## 9. HotCRP

- [ ] [CFP] Đăng ký đúng hạn, sau đó không đổi lớn tiêu đề, tác giả, topic
- [ ] [CFP] **Tất cả** tác giả đã thêm ORCID và xác nhận điều khoản nộp bài
- [ ] [CFP] Đã khai báo conflict of interest với PC
- [ ] [CFP] Không tác giả nào có quá 7 bài trong cycle này

## 10. Lệnh kiểm tra nhanh [Mẹo]

Chạy trong thư mục LaTeX, thay `paper.pdf` bằng tên file của bạn. Cần `poppler-utils`.

```bash
# Khổ giấy (phải là 612 x 792 pts), số trang, metadata
pdfinfo paper.pdf

# Font: chữ thân bài phải là họ Times (NimbusRom, TeXGyreTermes...), cột "emb" là yes
pdffonts paper.pdf

# Dấu hiệu chỉnh định dạng (xem lại từng dòng được in ra)
grep -rnE --include='*.tex' '\\(vspace|vskip)\*?[[:space:]]*\{?[[:space:]]*-' .
grep -rnE --include='*.tex' 'savetrees|titlesec|\{geometry\}|\\linespread|\\baselinestretch|\\enlargethispage|\\(set|addto)length' .

# Lộ danh tính: thay bằng tên tác giả, trường, lab, grant
pdftotext paper.pdf - | grep -niE 'TenTacGia|TenTruong|TenLab|acknowledg|github\.com'

# Tham chiếu hỏng và ghi chú còn sót
pdftotext paper.pdf - | grep -nE '\?\?|\[\?|TODO|FIXME'
```

Lệnh không in ra gì **không** đảm bảo bài đạt. Ví dụ, khoảng cách âm viết qua macro hoặc nằm trong file `.sty` sẽ không bị phát hiện.

## Lượt đọc cuối

- [ ] Mở đúng file PDF đã upload trên HotCRP
- [x] Thân bài kết thúc trong trang 13
- [x] Có appendix Open Science
- [x] Không có tên tác giả ở bất kỳ đâu
- [ ] Đã điền AI Usage Statement
