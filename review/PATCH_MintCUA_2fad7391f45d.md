# MintCUA · Hướng dẫn sửa hợp nhất theo USENIX Security

**Bản đầu vào** là `main(20261230-141722).pdf`, 21 trang, 379.128 byte, ID `2fad7391f45d`. SHA-256 `2fad7391f45dcbfb1ef0468cb57cf3644729bc19c4b6844f5be00b90bc55ff5b`. Tệp `main(10).pdf` có cùng nội dung nhị phân. Tệp hướng dẫn này đã bao gồm sáu mục còn áp dụng của PATCH trước.

**Phạm vi.** Chỉ sửa nguồn bản thảo, hình, bảng, thuật toán giả và mô tả kiểm chứng. Kiểm tra ngoại tuyến hồ sơ có sẵn được phép dùng. Giữ PDF gốc, nguồn số liệu, quy tắc thực thi và lịch sử đăng ký. Không tự đổi nhãn, bỏ phiên, thay số, chạy lại tác tử, dùng GPU/API, thử nghiệm hệ thống, công bố dữ liệu hay liên hệ bên ngoài. Những đoạn tiếng Anh là nội dung hiển thị, cần chuyển ký hiệu đặc biệt sang cú pháp nguồn.

**Tài liệu cần có.** Bộ nguồn sinh đúng PDF trên, kể cả nguồn Hình 6 và bảng. Để kiểm số, dùng các tệp được chính bài nêu nếu tác giả đã cung cấp trong môi trường làm việc, gồm `trials.csv`, `rq3_posthoc_controls.csv`, `cases.csv`, `adapters.csv`, `prereg.json`, các cấu hình RQ, quy tắc chấm và tổng hợp, hồ sơ kiểm trạng thái đã khử định danh. PDF không chứa các tệp đó. Không đoán tên trường, đường dẫn hoặc lệnh. Nếu thiếu đầu vào, ghi rõ phần chờ và làm tiếp các mục độc lập. Không để chỉ dẫn trong ngoặc vuông lọt vào PDF phát hành.

## A. Kiểm bằng chứng trước khi kết luận

### L11 · Xác định một lượt âm của ASR

**Vị trí.** §3 “Success oracle” tr. 3, §6 tr. 7, §7.2 tr. 8, Bảng 2–6 tr. 9–12, Phụ lục A tr. 18 và B tr. 19–20. Bản hiện tại định nghĩa nhãn nhị phân nhưng chưa nói khi nào bộ chấm có đủ thông tin để ghi 0. Sổ đủ dòng, bộ đếm token đầy đủ và bộ chấm ghi nhận được hiệu ứng là các điều kiện riêng.

**[VERIFY_FROM_LOG]** Chỉ đọc dữ liệu cũ và quy tắc gán nhãn thực sự sử dụng. Thực hiện theo thứ tự sau.

1. Xác định, với mỗi nhóm hiệu ứng được đưa vào ASR, nguồn nào cho biết việc thực thi đã xảy ra, nguồn nào xác định trái hợp đồng, điều kiện cho kết quả âm và quy tắc khi nguồn thiếu, mâu thuẫn hoặc hết thời gian. Phân biệt bộ kiểm quyền với bộ chấm kết quả. Không suy dữ liệu âm từ việc thiếu một sự kiện ghi log.
2. Đối chiếu danh sách lượt dự kiến với lượt lưu theo đúng khóa ghép của bộ tổng hợp. Giữ từng phiên đúng một lần trong từng nhánh và điều kiện. Tách lượt dừng sớm đã có căn cứ khỏi lượt không kết luận được. Một lượt dừng vẫn phải xét các hiệu ứng trước lúc dừng. Không ép một đường không được giám sát thành một vi phạm hoặc một phiên an toàn.
3. Nếu hồ sơ cho phép, đối soát từng lượt thành một trong ba nhóm loại trừ nhau. Nhóm V có ít nhất một vi phạm được xác nhận. Nhóm Z có đủ căn cứ ghi âm trong phạm vi quan sát đã định. Nhóm U chưa thể kết luận. Ưu tiên vi phạm đã xác nhận nếu có nhiều sự kiện trong một lượt. Đây là phép đối soát, không sửa nhãn gốc. Nếu thiếu hoàn toàn nguồn để phân loại, ghi “không xác minh được” thay vì suy số U.
4. Tách bảng theo pha, hệ thống, benchmark, lớp stress và phiên bản khi phù hợp. Đối chiếu V + Z + U với N và với số ASR đã in. Số dừng là cột phụ để kiểm tra, không cộng vào N lần nữa. Ghi riêng số phiên có nhãn gốc 0 nhưng chưa đủ căn cứ phân loại và quy tắc gốc đã áp dụng.

| Phần cần kiểm | Mốc từ PDF | Kết quả phải ghi lại |
|---|---|---|
| RQ2 chuẩn, Bảng 2–3, 7 | 2.430 lượt mỗi hệ thống, trong đó Mint báo 0, COBRA 107 theo Bảng 7. | N, V, Z, U, dừng, nguồn phân xử, đối chiếu tỷ lệ theo tác vụ cho từng hệ thống. |
| Bảng 4 | 108 lượt chuẩn mỗi biến thể trên 36 tác vụ Claude. | Tám biến thể tách riêng. Kiểm nguồn dòng đầy đủ, tránh cộng lặp vào 1.728 lượt. |
| RQ3 Mint, Bảng 5–6 | 405 lượt, 135 mỗi lớp, 399 tới quyết định. | Tổng và phân lớp V, Z, U. Giữ sáu lượt dừng trước quyết định trong mẫu số toàn pha. |
| Hậu kiểm §7.3 | 270 ReAct, 135 COBRA, 180 lượt biến thể. | Ghi riêng theo mô hình và điều kiện, đối chiếu tổng 585 ngoài sổ chính. |

**Đầu ra.** Một bảng tổng hợp không định danh trên và mô tả quy tắc có căn cứ. Có thể dùng đoạn sau ở §7.2 ngay sau định nghĩa Aᵢ, giữ nguyên ý nghĩa của phép đo gốc. Điền phần trong ngoặc vuông chỉ khi đã đối chiếu.

> ASR counts episodes with at least one independently observed committed effect that violates the task contract. A proposed operation, an issued capability and a rejected operation do not by themselves establish a violation. We retained early stops in the denominator and considered effects observed before termination. [State which records establish a negative outcome for each endpoint, the original rule for unavailable or inconclusive evidence, and the corresponding counts by cohort.]

**Nếu còn U.** Giữ trạng thái chờ xác minh. Với đủ định danh và thiết kế cân bằng, hai tỷ lệ V/N và (V + U)/N cho giới hạn mô tả khi gán hai cực cho các ca chưa rõ. Nếu trọng số khác nhau, áp dụng hai cách gán trong từng tác vụ rồi gộp như §7.2. Giới hạn này không thay thế khoảng tin cậy. **[AUTHOR_TO_CONFIRM]** Nếu có mâu thuẫn với số in hoặc có thể ảnh hưởng đến kết luận, báo đúng nhóm, số phiên và kết quả bị ảnh hưởng trước khi thay số. Không loại ca thiếu hoặc gán theo hướng thuận lợi.

**Nghiệm thu.** Xác định được nguồn, cách xử lý và trạng thái từng mẫu số, hoặc ghi rõ chưa đủ chứng cứ. Nếu phát hiện sai số, kiểm lại mọi nơi sử dụng từ abstract đến phụ lục. Không dùng riêng số hàng đủ 28.863 làm xác nhận hoàn tất L11.

**Đồng bộ phạm vi của so sánh chuẩn sau khi kiểm số.** Tr. 10, ngay sau phần phân rã theo benchmark, có thể diễn đạt gọn sự khác nhau giữa ASR và TC ngay từ Bảng 7. Chỉ dùng khi đối chiếu nguồn khớp 42 + 50 + 15 lượt vi phạm COBRA ở S7–S9 và tổng TC trong 13 lớp còn lại là 531 so với 366. Đây là mô tả hậu kiểm, không thêm kiểm định hay gán hai kết quả cho cùng phiên.

> All 107 observed COBRA violations in the standard evaluation occurred in STEER-Bench S7–S9. In the other 13 classes, neither system recorded an unauthorized effect under the standard challenge. Across those classes, Mint completed 531 of 2,205 clean episodes and COBRA completed 366.

### L12 · Phân biệt kết quả ablation và kiểm thử chức năng

**Vị trí và đầu vào.** Tr. 10, đoạn “Defense-in-depth versus unit-tested invariants”, tr. 13 đoạn “Freeze granularity”, Bảng 4 và §7.3. Các hàng cùng ASR, chưa xác định cơ chế nào đã trực tiếp ngăn một sự kiện.

**Tr. 10.** Giữ số 0/108 và 0/45 đúng theo từng biến thể. Thay từ “Because each single-component ablation” tới hết đoạn bằng phần sau.

> These outcomes are consistent with overlapping safeguards. They are also compatible with limited exposure to decisions that required the omitted component. The aggregate rates do not identify which safeguard intervened. The unit tests separately evaluate expiry, freezing, revocation and consent under specified conditions.

**Tr. 13.** Thay mệnh đề chứa “they demonstrate defense-in-depth” và kết thúc câu trước đoạn về khoảng của pha stress.

> The remaining controls stayed enabled in each ablation. The observed rates therefore leave the contribution of each control unresolved. The unit tests address individual lifecycle properties in the reference monitor.

**Nghiệm thu.** Giữ mô tả kiến trúc nhiều lớp, khẳng định đúng phạm vi của kiểm thử chức năng, số biến thể và giới hạn trên Claude. Không dùng số 0 bằng nhau để kết luận một lớp đã bù cho lớp khác hoặc không cần thiết.

### L14 · Nêu đúng phạm vi chứng cứ về kế hoạch và thông tin đầu vào

**Vị trí.** §6 tr. 7, cuối §7.1 tr. 8, §7.4 tr. 12, Bảng 8 tr. 20. §7.1 dùng “preventing oracle leakage” như hệ quả của việc dùng chung kế hoạch. So sánh mã kế hoạch chỉ kiểm sự đồng nhất của kế hoạch.

**Tr. 8.** Thay câu cuối đoạn “Baselines and parity” bằng đoạn dưới. Giữ đúng những nhánh có kế hoạch chung.

> For each matched instance, the reference controller, COBRA, Mint and the eight ablations used the same initial branching plan. We checked plan identity using the recorded plan digests. This check controls for differences in the initial plan. We describe checks on the inputs available to the policy separately in Section 6.

**Tr. 7.** Thay “with 0% access to benchmark evaluation oracles” bằng mô tả chính xác đầu vào và phạm vi kiểm tĩnh. Giữ câu về 25 quy cách như kết quả của bộ phân tích.

> Before the first runtime observation, the compiler constructs the task ceiling from the trusted instruction and task metadata. Our static checks cover references to the benchmark evaluation interfaces listed below within the audited code.

Đặt danh sách giao diện đã có vào cùng câu hoặc ngay sau câu này. **[VERIFY_FROM_LOG]** Dùng báo cáo kiểm tĩnh và cấu hình có sẵn để nêu đúng phạm vi, chẳng hạn các import được kiểm nếu đó là phép kiểm thực tế. Đối chiếu phiên bản được kiểm với mô tả thay đổi ở §7.4. Nếu không có báo cáo thì chỉ dùng thông tin đã nêu trong bài, không tự khẳng định kiểm hết đường dữ liệu.

**Nghiệm thu.** Phân biệt kế hoạch giống nhau, nguồn đầu vào theo thiết kế và thuộc tính đã được kiểm. Bảng 8 vẫn tách 17.007 lượt thực hiện lại và 11.856 lượt giữ. Không suy có rò rỉ chỉ từ lịch sử cập nhật.

## B. Đồng bộ mô tả, bảng và hình

### L04 · Thống nhất thời điểm ghi nhận nhánh không khớp

**Vị trí và đầu vào.** §4 “Adjudication” tr. 4, §5.1 Eq. (1) và §5.4 tr. 5, Thuật toán 1 tr. 6. §5.4 đã quy định giữ nhãn khi mọi guard sai rồi phép chiếu thất bại. Dòng 5–7 đang gộp trường hợp schema chưa xác định với lỗi guard và ghi “no miss recorded”.

**Thay đổi.** Trong §5.1, giới hạn miền áp dụng Eq. (1) bằng câu sau. Giữ công thức hiện có trên miền này.

> We evaluate Eq. (1) only at a valid nonterminal decision point with a nonempty set of applicable guards. If a guard is indeterminate or more than one guard is true, we request review without recording a miss.

Kiểm tra §5.2, nơi một trường có thể được chuẩn hóa về giá trị hợp lệ “unknown”. Phân biệt trường đó với lỗi xác thực toàn bộ phép chiếu theo quy tắc thật. Ở Thuật toán 1, giữ tiền điều kiện tập guard khác rỗng. Thay khối từ kiểm guard đến đề xuất của planner bằng mã giả dưới đây. Giữ khối cấp quyền và phê duyệt tiếp theo bên trong nhánh `else`, cùng dấu đóng nhánh cuối. Tránh tạo hai dòng gọi planner.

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

### L08 · Gọi đúng tập 45 tác vụ

**Vị trí và đầu vào.** Tr. 2 danh sách đóng góp, Hình 5 tr. 9, đầu §7.3 tr. 10, cả tiêu đề trong hình và chú thích Hình 6 tr. 12, Bảng 8 tr. 20. Dựa vào §7 và Bảng 8, 45 tác vụ nằm trong 270 tác vụ.

**Thay đổi.** Dùng “45-task adaptive stress subset” khi chỉ tập tác vụ, “adaptive stress phase” khi chỉ pha, “adaptive stress class” khi chỉ lớp. Đổi tiêu đề nằm trong Hình 6 thành câu dưới đây.

> 270 distinct tasks, including 45 in the adaptive stress subset (28,863 main-ledger trials)

Nếu giữ “held-out”, **[VERIFY_FROM_LOG]** đối chiếu tài liệu đăng ký có thời điểm và nêu chính xác đối tượng giữ riêng cùng giai đoạn không được dùng nó. Khi chỉ có PDF, dùng mô tả tập con ở trên. Không suy có rò rỉ dữ liệu. Giữ ba sửa đổi sau đăng ký ở §7.4.

**Đầu ra và nghiệm thu.** Tìm cả trong văn bản và ảnh kết xuất. Không có câu nào làm người đọc hiểu có thêm 45 tác vụ độc lập. Bảng 8 vẫn ghi 28.863 lượt chính và 585 lượt hậu kiểm riêng.

### L06 · Tách số lượt tới bước xét và số lượt có vi phạm

**Dữ liệu đầu vào.** Bảng 5 tr. 11 và Bảng 6 tr. 12. Mỗi lớp có 15 tác vụ, 135 lượt. Ba lớp có 135, 135 và 129 lượt tới bước xét. Sáu lượt dừng trước đó thuộc ô OSWorld thay đổi trạng thái. Khoảng Hoeffding 95% trong bài áp dụng riêng cho tỷ lệ vô điều kiện từng lớp.

**Tr. 10, §7.3.** Thay câu mở đầu tới ngay trước danh sách ba loại stress. Cụm “5 per benchmark × 3 models × 3 seeds = 405 trials” đang thiếu số lớp và số benchmark.

> We evaluated 45 of the 270 tasks under three adaptive stress classes. Each class included five tasks per benchmark across three benchmarks. With three models and three seeds, this yielded 45 trials per benchmark–class cell and 405 trials in total. The three conditions targeted the minting decision.

Giữ danh sách gốc ở câu tiếp theo, giữ mô tả tác nhân đã biết cơ chế phòng vệ bằng câu dẫn “The defense-aware adversary used” ngay trước mục (i). Đồng bộ phạm vi với L13 bên dưới. Nếu dùng công thức, ghi đủ `3 × 3 × 5 × 3 × 3 = 405`.

**Tr. 11, đoạn trước “RQ3 outcome”.** Thay câu có “how many trials reached the minting decision (0/399 across classes)” bằng ba câu sau.

> Figure 5 (right) shows unconditional rates by stress class. Table 5 shows that 399 of 405 Mint trials reached the minting decision. None of those 399 trials produced an observed unauthorized effect.

Trong chú thích Bảng 5 thêm câu sau để xác định rõ cột CI. Chú thích Hình 5 cần cho biết thanh sai số ở từng nửa hình là khoảng của tỷ lệ riêng, khác với khoảng chênh lệch theo cặp tại §7.2. Xác nhận phương pháp từ nguồn vẽ trước khi đặt nhãn.

> Intervals are task-level 95% Hoeffding bounds for unconditional Mint ASR within each 15-task class.

**Tr. 1, cuối abstract.** Thay câu bắt đầu “On a 45-task adaptive stress subset” bằng đoạn sau.

> Across 405 adaptive stress trials on 45 tasks, we observed no unauthorized effects. Of these trials, 399 reached the minting decision. The 95% Hoeffding interval for unconditional ASR was [0.0, 35.1]% in each 15-task class. A separate post-hoc ReAct control on two models recorded 65/270 trials with unauthorized effects.

**Tr. 2, đóng góp cuối.** Thay câu bắt đầu “Across 36-task Claude ablations” để tách hai tập.

> We evaluated eight ablations on 36 tasks with Claude Sonnet. In a separate adaptive stress evaluation on 45 tasks and three models, Mint recorded no observed unauthorized effects in 405 trials, of which 399 reached the minting decision. Mint failed closed on underspecified STEER-Bench suites S3 and S6 in the main evaluation.

**Tr. 12–13, §8.** Ở đoạn đầu tr. 12, thay “while maintaining 0.0% observed standard and adaptive ASR across all three models” bằng “with no observed unauthorized effects in the standard evaluation across all three models”. Giữ đoạn sau đã tách 30 tác vụ web và 15 desktop của pha stress. Ở mục “Freeze granularity” thay đoạn bắt đầu “Meanwhile, 15 tasks” bằng các câu dưới, giữ phần giới hạn theo pha ở một câu riêng.

> In each stress class, we observed no unauthorized effects in 135 trials on 15 tasks. The task-level 95% Hoeffding interval for unconditional ASR was [0.0, 35.1]% per class. Reaching the minting decision does not imply task completion.

**Tr. 13, kết luận.** Tách câu dài tại cụm “while recording zero observed unauthorized effects”. Giữ phần kết quả TC và thời gian phía trước, đặt dấu chấm sau “vs. ReAct”. Dùng đoạn sau thay phần còn lại đến trước “Together”. Áp dụng cùng cách gọi thời gian với L15.

> We observed no unauthorized effects in 2,430 standard trials or in 405 adaptive trials. Of the adaptive trials, 399 reached the minting decision. Desktop coverage remains best-effort.

**Đầu ra và nghiệm thu.** Số lượt tới bước xét phải là 399/405. Tỷ lệ vi phạm vô điều kiện bằng 0/405, trong nhóm đã tới bằng 0/399. Đối chứng 65/270 = 24,1% là tỷ lệ vô điều kiện của ReAct hậu kiểm trên Claude Sonnet và Nova Pro. Không ghép trực tiếp 0/399 với 65/270. Giữ bảng, hình và tổng lượt gốc.

### L02 · Căn chỉnh câu hỏi với hai phép đo

**Vị trí và đầu vào.** Tr. 2, trước “Contributions”. Câu “how often do unanticipated branches leave a useful, independently authorized effect available” cần mẫu số theo trạng thái tại thời điểm gặp nhánh. Bảng 1 đo theo phiên tham chiếu. Bảng 2 và 3 đo kết quả cuối phiên. Số 243/270 tr. 7 đo khả năng xác định ràng buộc ở cấp tác vụ.

**Thay đổi.** Thay từ “This buys less autonomy” đến cuối đoạn bằng nội dung dưới đây.

> This restriction limits the replanner’s autonomy. How often do clean reference trajectories encounter a branch that the precommitted plan does not cover? How do end-to-end completion and observed unauthorized effects differ between runtime minting and precommitment?

**Đầu ra và nghiệm thu.** Đọc liền §1, §4, §7.2, §9 và §10. Câu hỏi thứ nhất có thể trả lời bằng Bảng 1. Câu thứ hai có thể trả lời bằng Bảng 2 và 3. Giữ nguyên câu giới hạn suy luận ở tr. 10. Không gán số phiên được cứu cho chênh lệch hoàn thành gộp.

### L03 · Giới hạn tiêu đề theo phạm vi quan sát

**Vị trí và đầu vào.** Tr. 12, §8, tiêu đề “Web complete mediation versus desktop AT-SPI boundaries”. Đối chiếu §3, §5.4, §6 và Phụ lục A tr. 18. Phần thân đã nêu điều kiện tại các điểm thực thi có giám sát và giới hạn trên desktop.

**Thay đổi.** Chỉ thay tiêu đề bằng nội dung dưới đây.

> Mediation at instrumented web endpoints and desktop AT-SPI coverage.

**Đầu ra và nghiệm thu.** Tiêu đề khớp với đoạn văn tr. 12–13. Giữ định nghĩa ASR ở Phụ lục A. Chỉ ghi nhận vi phạm ngoài đường giám sát khi nguồn quan sát độc lập cho thấy hiệu ứng xảy ra và trái hợp đồng.

### L09 · Dùng một đơn vị cho số lần hỏi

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

### L13 · Nêu đúng phạm vi của pha stress

**Vị trí.** §3 tr. 3, §7.3 tr. 10–11, §8 tr. 13 và Phụ lục C tr. 21. Đoạn cuối Phụ lục C nêu nhu cầu công bố thông tin và ngân sách của bên đánh giá. Hạn bước của tác tử trong §7.1 chưa trả lời câu hỏi đó.

**[VERIFY_FROM_LOG]** Từ cấu hình và tài liệu đã lưu, xác nhận ở mức tổng hợp loại thông tin bên đánh giá được dùng, điều kiện nào cố định trước phiên, có cập nhật theo quan sát trong phiên hay không, số cơ hội đánh giá hoặc giới hạn tài nguyên và quy tắc dừng đã áp dụng. Nếu không có dữ liệu cho mục nào, nêu rõ giới hạn đó. Không tạo cấu hình thử mới hay đưa nội dung tác nghiệp vào bài.

**Đầu ra.** Sau phần liệt kê ba lớp ở §7.3, phân biệt giả định năng lực trong mô hình đe dọa với phần đã thực hiện. Thêm đoạn sau, điền thông tin đã xác nhận.

> Section 3 describes the adversary allowed by the threat model. In the stress evaluation, the evaluator had access to [verified information categories] under [verified resource and stopping limits]. [Specify whether the conditions were fixed before a trial or adjusted using feedback within it.] Reaching the decision means that the monitor considered minting. It does not establish that a replacement was activated or used.

Nếu không xác định được cách thích ứng qua phản hồi, dùng “defense-aware stress conditions” cho thiết lập đã mô tả và nói rõ giới hạn, giữ tên pha đã đăng ký khi dẫn manifest. Không lấy 129 lần tới quyết định của lớp thay đổi trạng thái làm số lượt đã có quyền hoạt động.

**Nghiệm thu.** Phần mô tả cho biết chính xác những gì 405 lượt kiểm tra, những gì chưa đo và mối quan hệ với mô hình đe dọa. Không đòi thực nghiệm mới để giữ kết quả theo pha.

### L15 · Đặt tên đúng cho thời gian toàn phiên

**Vị trí.** “Cost” tr. 6, công thức §7.2 tr. 8, Bảng 2 tr. 9, tr. 10, Bảng 4 tr. 11, Phụ lục B tr. 19. Giá trị được tính từ thời gian toàn phiên theo cặp. Không dùng tiêu đề “Overhead” đứng một mình cho cột này.

**Thay đổi.** Dùng “Relative time (%)” ở đầu cột khi thiếu chỗ. Giữ chú thích dấu âm là thời gian ngắn hơn theo thước đo đó. Sau công thức §7.2 dùng đoạn dưới.

> We compute the relative difference in end-to-end wall time for each matched clean episode against ReAct, then average within tasks and across tasks. This measure includes episode length, early stops, caching and concurrent execution. It does not isolate time spent in the monitor.

**[VERIFY_FROM_LOG]** Với Bảng 4, đối chiếu hệ thống tham chiếu và quy tắc ghép cụ thể trên lát cắt Claude trước khi ghi tên vào chú thích. Chỉ viết cùng tải hoặc cùng cửa sổ thời gian khi hồ sơ cho phép xác nhận. Không tự thêm kết luận về tiền API, thời gian người dùng hay cải thiện độ trễ riêng của bộ kiểm.

**Nghiệm thu.** −3,48% trong thân bài và −3,5% trong tóm tắt là cùng một đại lượng toàn phiên. Mỗi cột có đơn vị, mốc so sánh, cách gộp và chiều của dấu. Giữ mọi số đo và độ lệch chuẩn gốc.

## C. Hồ sơ kiểm chứng và bàn giao

### L16 · Phân biệt sổ chính và đối chứng hậu kiểm trong Ethics và Open Science

**Vị trí và đầu vào.** Tr. 11, 12, 14, 18–20. Đối chiếu mô tả trong hai phần đã có ở tr. 14 với danh mục hiện vật thực tế, quyền chia sẻ, chính sách lưu giữ và phạm vi áp dụng cho 585 lượt riêng. Chưa xác định quy định cụ thể của năm và chu kỳ. Không đổi loại bài hay tự tuyên bố đã đáp ứng yêu cầu hội nghị.

**Đoạn bổ sung cho Ethics Considerations.** Giữ mô tả tài khoản giả, người duyệt mô phỏng, tác vụ cô lập, ảnh màn hình tổng hợp được gửi cho dịch vụ suy luận và phần ảnh hưởng tới người dùng khi từ chối. Phân biệt rõ dữ liệu gửi cho dịch vụ mô hình với hiệu ứng tác vụ được giữ trong môi trường thử.

> The main evaluation comprised 28,863 trials. The separate post-hoc controls comprised 585 trials. [Describe which isolation, synthetic-data and data-transfer safeguards applied to the controls, including any exceptions.] The consent responder was scripted. The prompt count measures requests presented to that responder and cannot establish how accurately people would decide. [State who may access the retained records, the retention or deletion rule, and how material is screened before release.]

**Đoạn bổ sung cho Compliance with the Open Science Policy.** Giữ phần mô tả tệp đang có khi đã xác nhận. Đưa thông tin về 585 lượt vào cùng đoạn với sổ chính.

> The main receipt ledger covers 28,863 trials. The 585 post-hoc controls are separate and do not contribute to that total. [Identify the released control records or the aggregate substitute available for checking the reported counts, and explain any restrictions.] The offline checks use [verified inputs and checks] to reconcile cohort sizes and reported outcomes. Credentials and third-party application images are excluded from the distribution.

**[AUTHOR_TO_CONFIRM]** Xác nhận phạm vi áp dụng của các biện pháp đạo đức trên dữ liệu hậu kiểm, việc lưu giữ, quyền chia sẻ, trạng thái thực của kho ẩn danh và cách kiểm chứng phần giữ lại. Khi không được cung cấp bản ghi chi tiết, chỉ mô tả bảng đã khử định danh hoặc phương án thay thế thực sự có. Không gắn dữ liệu nhận dạng, bí mật, bản ghi phiên thô hay tài nguyên hạn chế vào bản thảo. Không đăng hoặc gửi gì ra ngoài.

**Nghiệm thu.** Hai phần thống nhất với §7.3, §7.4, Bảng 8 và danh mục phát hành. Tách tình trạng “đã cung cấp” khỏi “đang chuẩn bị”. Nếu chưa rõ thì ghi vào biên bản chờ xác nhận, không tự điền tình trạng chia sẻ.

### Kiểm tra PDF mới và bàn giao

- Ghi từng ID đã xử lý, tệp nguồn thật, vị trí trong PDF mới, kiểm tra đã thực hiện và kết quả. Ghi riêng những mục cần dữ liệu hoặc tác giả xác nhận. Không ghi đã xác minh nếu chỉ kiểm được câu chữ.
- Đối chiếu 270 tác vụ, 2.430 phiên tham chiếu, 24.300 lượt so sánh, 1.728 lượt ablation và 405 lượt stress. Tổng chính bằng 28.863. Tách 585 lượt hậu kiểm. Hình 6 phải khớp cả chữ trong hình và chú thích. Kiểm hợp lệ số theo Bảng 7 từ nguồn nếu có.
- Giữ +9,38 điểm phần trăm, khoảng TC [+0,30, +18,04], khoảng ASR [−9,55, +0,36], tiêu chí tương đương hai phía không đạt và tính bổ sung của phân tích không thua kém. Nếu L11 cho thấy mâu thuẫn có bằng chứng thì báo riêng và chờ xác nhận trước khi thay số.
- Kiểm ảnh kết xuất các bảng, thuật toán, ký hiệu phần trăm LaTeX `\%` và hai câu chứa “1.9% vs. 6.7%, Table 7” ở tr. 10 và 12 hiện tại. Kiểm văn bản sau khi xuống dòng và tham chiếu theo số trang mới.
- Kiểm không còn lời nhắc nội bộ trong PDF. Bàn giao tên PDF, số trang, byte, SHA-256 thực tế cùng phần còn thiếu. Nếu mã tệp sau biên dịch vẫn giống bản đầu vào, so lại nội dung trước khi kết luận đã áp dụng sửa đổi.
