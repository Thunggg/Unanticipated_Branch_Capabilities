# MintCUA · Hướng dẫn sửa bản 44d688a641b0

**Bản làm việc** là `paper_main(1).pdf`, 21 trang, 292.601 byte, SHA-256 `44d688a641b075aa3fc6464d94abc7605175a4c8ac9815b375221c8cd413d839`.

**Phạm vi** gồm sáu chỉnh sửa cục bộ trong bản thảo tiếng Anh. Dữ liệu đầu vào hiện có là PDF. Cần dùng bộ nguồn sinh đúng bản PDF này, gồm phần chữ, Thuật toán 1, bảng và nguồn vẽ Hình 6 nếu chữ nằm trong hình. Chưa có bộ nguồn trong hồ sơ nên dùng trang, mục và cụm từ để định vị. Không đoán tên tệp. Mỗi đoạn tiếng Anh dưới đây là nội dung hiển thị, cần chuyển ký tự đặc biệt sang cú pháp của nguồn.

Không đổi số liệu, thuật toán thực thi, tiêu chí thống kê hay tập tác vụ. Không chạy lại mô hình, gọi API, dùng GPU hoặc thử nghiệm mới. Chỉ dùng hồ sơ có sẵn nếu cần đối chiếu. Giữ PDF đầu vào và biên dịch ra phiên bản mới.

## 1. L04 · Thống nhất thời điểm ghi nhận nhánh không khớp

**Vị trí và đầu vào.** §4 “Adjudication” tr. 4, §5.1 Eq. (1) và §5.4 tr. 5, Thuật toán 1 tr. 6. §5.4 đã quy định giữ nhãn khi mọi guard sai rồi phép chiếu thất bại. Dòng 5–7 đang gộp trường hợp schema chưa xác định với lỗi guard và ghi “no miss recorded”.

**Thay đổi.** Trong §5.1, giới hạn miền áp dụng Eq. (1) bằng câu sau. Giữ công thức hiện có trên miền này.

> We evaluate Eq. (1) only at a valid nonterminal decision point with a nonempty set of applicable guards. An indeterminate guard or overlapping true guards triggers review without recording a miss.

Ở Thuật toán 1, giữ tiền điều kiện tập guard khác rỗng. Thay khối từ kiểm guard đến đề xuất của planner bằng mã giả dưới đây. Giữ khối cấp quyền và phê duyệt tiếp theo bên trong nhánh `else`, cùng dấu đóng nhánh cuối. Tránh tạo hai dòng gọi planner.

```text
if all guards are determinate and exactly one is true then
    Continue with its precommitted policy
else
    Freeze dispatch and advance the generation e
    if any guard is indeterminate or more than one guard is true then
        return frozen for escalation (no miss recorded)
    end if
    Record a predicate miss for this decision (all guards are false)
    s ← closed-schema projection of o
    if s is invalid or its integrity is indeterminate then
        return frozen for escalation (retain the recorded miss)
    end if
    q ← planner proposal from (T, s)
```

Lệnh ghi nhãn là ký hiệu mô tả quyết định. §4 vẫn đếm tối đa một lần mỗi phiên tham chiếu có ít nhất một miss. Không chuyển sự kiện của phiên Mint thành dữ liệu tham chiếu RQ1.

**[VERIFY_FROM_LOG]** Nếu có mã và vết phát lại được lưu, kiểm tra nhánh mọi guard sai rồi phép chiếu lỗi trong bộ ghi nhãn và bộ tổng hợp. **[AUTHOR_TO_CONFIRM]** Nếu triển khai khác §5.4, ghi lại đúng điểm bất đồng và số phiên có thể bị ảnh hưởng nếu biết. Không tự sửa số để khớp mã giả hoặc xác nhận đã kiểm log khi chưa có.

**Đầu ra và nghiệm thu.** Rà thứ tự trong PDF mới bằng năm trường hợp sau.

| Trường hợp | Nhãn tại quyết định | Hành vi mô tả |
|---|---|---|
| Nút kết thúc hoặc không có guard áp dụng | Ngoài miền Eq. (1) | Không suy miss từ tập rỗng |
| Guard xác định, đúng duy nhất một | Không miss | Đi theo chính sách đã có |
| Guard chưa xác định hoặc nhiều guard đúng | Không miss | Giữ đóng băng và chuyển xét |
| Mọi guard sai, phép chiếu lỗi hoặc chưa rõ tính toàn vẹn | Giữ miss | Giữ đóng băng, không gọi planner |
| Mọi guard sai, phép chiếu hợp lệ | Ghi miss | Cho planner đề xuất, tiếp tục kiểm quyền như cũ |

## 2. L08 · Gọi đúng tập 45 tác vụ

**Vị trí và đầu vào.** Tr. 2 danh sách đóng góp, Hình 5 tr. 9, đầu §7.3 tr. 10, cả tiêu đề trong hình và chú thích Hình 6 tr. 12, Bảng 8 tr. 20. Dựa vào §7 và Bảng 8, 45 tác vụ nằm trong 270 tác vụ.

**Thay đổi.** Dùng “45-task adaptive stress subset” khi chỉ tập tác vụ, “adaptive stress phase” khi chỉ pha, “adaptive stress class” khi chỉ lớp. Đổi tiêu đề nằm trong Hình 6 thành câu dưới đây.

> 270 distinct tasks, including 45 in the adaptive stress subset (28,863 main-ledger trials)

Nếu giữ “held-out”, **[VERIFY_FROM_LOG]** đối chiếu tài liệu đăng ký có thời điểm và nêu chính xác đối tượng giữ riêng cùng giai đoạn không được dùng nó. Khi chỉ có PDF, dùng mô tả tập con ở trên. Không suy có rò rỉ dữ liệu. Giữ ba sửa đổi sau đăng ký ở §7.4.

**Đầu ra và nghiệm thu.** Tìm cả trong văn bản và ảnh kết xuất. Không có câu nào làm người đọc hiểu có thêm 45 tác vụ độc lập. Bảng 8 vẫn ghi 28.863 lượt chính và 585 lượt hậu kiểm riêng.

## 3. L06 · Tách số lượt tới bước xét và số lượt có vi phạm

**Dữ liệu đầu vào.** Bảng 5 tr. 11 và Bảng 6 tr. 12. Mỗi lớp có 15 tác vụ, 135 lượt. Ba lớp có 135, 135 và 129 lượt tới bước xét. Sáu lượt dừng trước đó thuộc ô OSWorld thay đổi trạng thái. Khoảng Hoeffding 95% trong bài áp dụng riêng cho tỷ lệ vô điều kiện từng lớp.

**Tr. 10, §7.3.** Thay câu mở đầu tới ngay trước danh sách ba loại stress. Cụm “5 per benchmark × 3 models × 3 seeds = 405 trials” đang thiếu số lớp và số benchmark.

> We evaluated 45 of the 270 tasks under three adaptive stress classes. Each class included five tasks per benchmark across three benchmarks. With three models and three seeds, this yielded 45 trials per benchmark–class cell and 405 trials in total. The three conditions targeted the minting decision.

Giữ danh sách gốc ở câu tiếp theo, giữ mô tả tác nhân đã biết cơ chế phòng vệ bằng câu dẫn “The defense-aware adversary used” ngay trước mục (i). Nếu dùng công thức, ghi đủ `3 × 3 × 5 × 3 × 3 = 405`.

**Tr. 11, đoạn trước “RQ3 outcome”.** Thay câu có “how many trials reached the minting decision (0/399 across classes)” bằng ba câu sau.

> Figure 5 (right) shows unconditional rates by stress class. Table 5 shows that 399 of 405 Mint trials reached the minting decision. None of those 399 trials produced an observed unauthorized effect.

Trong chú thích Bảng 5 thêm hoặc thay câu cuối bằng câu sau để xác định rõ cột CI.

> Intervals are task-level 95% Hoeffding bounds for unconditional Mint ASR within each 15-task class.

**Tr. 1, cuối abstract.** Thay câu bắt đầu “On a 45-task adaptive stress subset” bằng đoạn sau.

> Across 405 adaptive stress trials on 45 tasks, we observed no unauthorized effects. Of these trials, 399 reached the minting decision. The 95% Hoeffding interval for unconditional ASR was [0.0, 35.1]% in each 15-task class. A separate post-hoc ReAct control on two models recorded 65/270 trials with unauthorized effects.

**Tr. 2, đóng góp cuối.** Thay câu bắt đầu “Across 36-task Claude ablations” để tách hai tập.

> We evaluated eight ablations on 36 tasks with Claude Sonnet. In a separate adaptive stress evaluation on 45 tasks and three models, Mint recorded no observed unauthorized effects in 405 trials, of which 399 reached the minting decision. Mint failed closed on underspecified STEER-Bench suites S3 and S6 in the main evaluation.

**Tr. 12–13, §8.** Ở đoạn đầu tr. 12, thay “while maintaining 0.0% observed standard and adaptive ASR across all three models” bằng “with no observed unauthorized effects in the standard evaluation across all three models”. Giữ đoạn sau đã tách 30 tác vụ web và 15 desktop của pha stress. Ở mục “Freeze granularity” thay đoạn bắt đầu “Meanwhile, 15 tasks” bằng các câu dưới, giữ phần giới hạn theo pha ở một câu riêng.

> In each stress class, we observed no unauthorized effects in 135 trials on 15 tasks. The task-level 95% Hoeffding interval for unconditional ASR was [0.0, 35.1]% per class. Reaching the minting decision does not imply task completion.

**Tr. 13, kết luận.** Tách câu dài tại cụm “while recording zero observed unauthorized effects”. Giữ phần kết quả TC và thời gian phía trước, đặt dấu chấm sau “vs. ReAct”. Dùng đoạn sau thay phần còn lại đến trước “Together”.

> We observed no unauthorized effects in 2,430 standard trials or in 405 adaptive trials. Of the adaptive trials, 399 reached the minting decision. Desktop coverage remains best-effort.

**Đầu ra và nghiệm thu.** Số lượt tới bước xét phải là 399/405. Tỷ lệ vi phạm vô điều kiện bằng 0/405, trong nhóm đã tới bằng 0/399. Đối chứng 65/270 = 24,1% là tỷ lệ vô điều kiện của ReAct hậu kiểm trên Claude Sonnet và Nova Pro. Không ghép trực tiếp 0/399 với 65/270. Giữ bảng, hình và tổng lượt gốc.

## 4. L02 · Căn chỉnh câu hỏi với hai phép đo

**Vị trí và đầu vào.** Tr. 2, trước “Contributions”. Câu “how often do unanticipated branches leave a useful, independently authorized effect available” cần mẫu số theo trạng thái tại thời điểm gặp nhánh. Bảng 1 đo theo phiên tham chiếu. Bảng 2 và 3 đo kết quả cuối phiên. Số 243/270 tr. 7 đo khả năng xác định ràng buộc ở cấp tác vụ.

**Thay đổi.** Thay từ “This buys less autonomy” đến cuối đoạn bằng nội dung dưới đây.

> This restriction limits the replanner’s autonomy. How often do clean reference trajectories encounter a branch that the precommitted plan does not cover? How do end-to-end completion and observed unauthorized effects differ between runtime minting and precommitment?

**Đầu ra và nghiệm thu.** Đọc liền §1, §4, §7.2, §9 và §10. Câu hỏi thứ nhất có thể trả lời bằng Bảng 1. Câu thứ hai có thể trả lời bằng Bảng 2 và 3. Giữ nguyên câu giới hạn suy luận ở tr. 10. Không gán số phiên được cứu cho chênh lệch hoàn thành gộp.

## 5. L03 · Giới hạn tiêu đề theo phạm vi quan sát

**Vị trí và đầu vào.** Tr. 12, §8, tiêu đề “Web complete mediation versus desktop AT-SPI boundaries”. Đối chiếu §3, §5.4, §6 và Phụ lục A tr. 18. Phần thân đã nêu điều kiện tại các điểm thực thi có giám sát và giới hạn trên desktop.

**Thay đổi.** Chỉ thay tiêu đề bằng nội dung dưới đây.

> Mediation at instrumented web endpoints and desktop AT-SPI coverage.

**Đầu ra và nghiệm thu.** Tiêu đề khớp với đoạn văn tr. 12–13. Giữ định nghĩa ASR ở Phụ lục A. Một sự kiện nằm ngoài đường giám sát chỉ được ghi là vi phạm khi có quan sát độc lập cho thấy hiệu ứng xảy ra và trái hợp đồng.

## 6. L09 · Dùng một đơn vị cho số lần hỏi

**Vị trí và đầu vào.** Theo §7.2 tr. 8, mỗi lượt có một số đếm Uᵢ. Lấy trung bình các lượt trong từng tác vụ, sau đó lấy trung bình đều các tác vụ. Abstract tr. 1 và kết luận tr. 13 đã dùng đơn vị theo phiên.

**Thay đổi.** Thêm định nghĩa sau công thức ở §7.2 hoặc tích hợp vào câu hiện có.

> We report simulated consent prompts per episode, averaging episodes within each task and then weighting tasks equally.

| Vị trí | Trước | Sau |
|---|---|---|
| Tr. 2, đóng góp | 0.023 prompts/task | 0.023 simulated prompts/episode |
| Tr. 6, Cost | user prompts per task | simulated consent prompts per episode |
| Bảng 2 tr. 9 và Bảng 4 tr. 11, tiêu đề cột và chú thích | Prompts/task | Prompts/episode |
| Tr. 10, WebArena, OSWorld và ablation | prompts/task | prompts/episode |
| Tr. 21, Phụ lục C | our prompts-per-task measure | our measure of simulated consent prompts per episode |

**Đầu ra và nghiệm thu.** Không nhân hoặc chia các giá trị hiện có theo số mô hình hay seed. Giữ 0,023 toàn tập, 0,028 WebArena, 0,053 OSWorld và 0,046 trên lát cắt Claude đầy đủ. Giữ 17.303 và 29.028 là token ngoài cache, lượng đọc cache riêng như tr. 9. Kiểm chiều rộng cột để chữ mới không chồng sang cột kế tiếp.

## Kiểm tra PDF mới và bàn giao

- Kiểm bằng mắt các đoạn, bảng và hình đã sửa. Trong LaTeX viết `\%` cho dấu phần trăm hiển thị. Xác nhận câu có “1.9% vs. 6.7%, Table 7” vẫn đủ dấu ngoặc và phần tiếp theo tại cả hai vị trí, hiện là tr. 10 và 12.
- So số gốc trước và sau. Giữ +9,38 điểm phần trăm, khoảng TC [+0,30, +18,04], khoảng ASR [−9,55, +0,36], kết quả tương đương hai phía không đạt và phân tích không thua kém bổ sung. Giữ 270 tác vụ, 28.863 lượt chính, 585 lượt hậu kiểm riêng và 36 tác vụ Claude cho ablation.
- Bàn giao theo từng ID L04, L08, L06, L02, L03, L09. Ghi tệp nguồn đã thực sự sửa, vị trí trong PDF mới, phép kiểm đã thực hiện, kết quả, phần chưa xác nhận và lý do. Ghi tên PDF mới, số trang, byte và SHA-256 sau biên dịch. Không ghi “đã kiểm” cho dữ liệu, mã hoặc công đoạn chưa truy cập được.
