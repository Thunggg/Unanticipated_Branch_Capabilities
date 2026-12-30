# MintCUA · Hướng dẫn sửa tiếp bản 3f284115465d

**Tệp làm việc** `main(9).pdf`, *Minting Capabilities for Unanticipated Branches in Computer-Use Agents*, 21 trang, 377.582 byte, SHA-256 `3f284115465d387143f535415d59ffbd91467c7a380315a74943a7ea52ca6c56`. Dùng số trang in và cụm từ nhận diện để tìm trong nguồn tương ứng. Bản này thay thế hướng dẫn dành cho PDF `93f1dd2757e1`. Giữ nguyên hai PDF.

**Phạm vi.** Chỉnh văn bản, công thức mô tả, bảng và chú thích tại tám mục còn lại. Không sửa dữ liệu, mã đánh giá, cấu hình thực nghiệm hay lịch sử đăng ký. Không mở lại phép kiểm tương đương và cách đếm biến thể đã sửa. Đặc biệt, 45 tác vụ stress thuộc 270 tác vụ, không thêm 45 tác vụ mới vào tổng.

**Tài liệu đầu vào.** Cần nguồn LaTeX tạo đúng PDF và nguồn các hình liên quan. Các tên hồ sơ dưới đây lấy từ bản thảo. Chưa có mã, log hoặc nguồn LaTeX trong tệp giao cho người chấm. Nếu thiếu nguồn, báo đoạn thay dự kiến và vị trí trong PDF. Không tự dựng đường dẫn, số, nhật ký hoặc kết quả thử.

- **[VERIFY_FROM_LOG]** chỉ đối chiếu tệp đã lưu, giữ mở phần chưa đủ căn cứ và tiếp tục các sửa độc lập.
- **[AUTHOR_TO_CONFIRM]** chờ tác giả nếu có thay đổi về phạm vi bảo đảm, kết luận quan trọng hoặc cách hiểu dữ liệu mà hồ sơ không quyết định được. Không đưa nhãn chờ vào PDF.
- Không chạy benchmark, gọi GPU/API, sửa hệ thống thực thi, liên hệ bên ngoài hay phát hành. Không thêm thí nghiệm. Nếu phát hiện bằng chứng mâu thuẫn, ghi chính xác nhóm bị ảnh hưởng và giữ số in đến khi được xác minh.

## 1. L10 · Khôi phục hai câu bị cắt trong PDF

**Vị trí.** Tr. 10 cột phải, mục liệt kê thứ tư trước “Mechanism ablations”. Tr. 11 cột phải, §8 trước “Web complete mediation”. Cả hai câu hiện kết thúc bằng “1.9% vs. 6.7” và thiếu phần còn lại. Lỗi thấy trên trang kết xuất. Đối chiếu Bảng 7 tr. 20, hàng WebArena Reddit (url_match).

**Thực hiện.** Kiểm hai dòng nguồn có chứa `6.7`. Dấu `%` chưa escape trong LaTeX là một khả năng, chưa xác nhận. Xem cả phần sau dấu phần trăm để không vô tình bỏ mất văn bản. Dùng `6.7\%` trong văn bản LaTeX thông thường nếu phù hợp với nguồn. Khi cần thay trọn câu mô tả, dùng đoạn sau tại tr. 10.

```latex
Clean completion was lower for runtime minting than for COBRA
on STEER S7 (73.3\% vs. 81.1\%) and on WebArena Reddit
URL matching (1.9\% vs. 6.7\%).
```

Tại tr. 11, có thể khôi phục đầy đủ câu gốc sau khi xử lý L02, hoặc dùng câu riêng để tránh lặp lại cùng một số liệu.

> The pooled completion gain coexists with two class-level reversals, on STEER S7 and WebArena Reddit URL matching (Table 7).

**Đầu ra và nghiệm thu.** Hai câu hoàn chỉnh sau biên dịch. So cả nội dung tiếp theo với nguồn, bảo đảm không mất phần giới hạn về hợp đồng. Xem trực tiếp cả hai cột trong PDF mới, không chỉ kiểm văn bản trích xuất. Kiểm tra câu còn giữ số liệu hiển thị đủ “6.7%” và có dấu kết câu.

## 2. L08 · Thống nhất đối tượng giữ riêng và lịch sử sửa đổi

**Vị trí.** Tr. 2 đóng góp thứ ba, §4 tr. 4 “kept distinct”, §7 tr. 7 “preregistered main ledger”, §7.3–7.4 tr. 11, Hình 6 tr. 12, §10 tr. 13, Open Science tr. 14 và Bảng 8 tr. 20. Bản hiện tại đã cộng đúng số lượt. Chỉ còn làm rõ đơn vị chọn mẫu và thời điểm thay đổi.

**[VERIFY_FROM_LOG]** Dùng `cases.csv`, `prereg.json` bản gốc cùng các lần sửa, `rq1.json` đến `rq3.json`, `adapters.csv` và `status.json` nếu có. Xác định nhóm ID stress là tập con của nhóm nào và yếu tố nào được giữ riêng trước khi xem kết quả, chẳng hạn điều kiện stress hay kịch bản. Không suy từ chữ “held-out” rằng các ID chưa từng được dùng. Kiểm thời điểm sửa giới hạn ablation, bổ sung phân tích một chiều và cập nhật phiên bản 1.2 so với thời điểm xem kết quả cũ.

**Đoạn dùng nhất quán nếu chưa xác nhận được thứ gì được giữ riêng**

> The main ledger covers 270 distinct tasks. The adaptive phase used 45 of these tasks, with 15 assigned to each of three stress conditions. RQ1 uses clean reference trajectories. Stress trials do not enter its numerator or denominator.

**Tiêu đề đóng góp tr. 2** dùng “Comparative evaluation, ablations, and adaptive stress tests”. Ở §7 thay cách gọi toàn bộ sổ là “preregistered” bằng câu phân biệt thiết kế và các thay đổi đã tường trình.

> The main ledger contains 28,863 trials. Section 7.4 distinguishes the original design from three subsequent amendments. We report another 585 post-hoc control trials separately.

**Đầu ra và nghiệm thu.** Nếu có hồ sơ, nêu rõ yếu tố được giữ riêng, thời điểm và phạm vi trong §7.4. Nếu không có, ghi giới hạn xác minh và giữ cách gọi trung tính. Giữ đúng 2.430 + 24.300 + 1.728 + 405 = 28.863. Không cộng 585 vào sổ chính. Không sửa lại đơn vị 1.113 cặp COBRA, bốn baseline OSWorld hay nhóm kiểm khớp kế hoạch đã ghi đúng. Không tuyên bố 45 ID độc lập với 270 ID.

## 3. L04 và L05 · Tách nhãn quan sát khỏi quyết định cho phép phục hồi

### L04 · Tr. 5–6, Eq. (1), §5.2 và Thuật toán 1 dòng 1–9

Hai trường hợp nhiều guard đúng và có guard chưa xác định đã được xử lý. Điểm còn thiếu là câu “no miss recorded” áp dụng cả khi schema chưa xác định. Nếu mọi guard đã được xác nhận sai trước bước chiếu, cần biết lỗi chiếu có làm thay đổi nhãn đo ở §4 hay chỉ làm dừng phục hồi. Đồng thời phần Require giả định tập khác rỗng còn dòng 6 lại cho phép xét tập rỗng.

**[VERIFY_FROM_LOG]** Đọc thứ tự xử lý trong `code/shadow.py`, `code/monitor.py`, `code/study.py` và bản ghi nhãn hiện có. Xác nhận những trạng thái được phép vào Eq. (1), phân biệt giá trị enum `unknown` hợp lệ và lỗi định dạng. So các trường hợp sau với logic đã dùng để tạo kết quả.

| Điều kiện | Điều cần thể hiện đồng bộ |
|---|---|
| Nút kết thúc, không có quyết định | Không có cơ hội ghi sự kiện |
| Tập rỗng ở nút chưa kết thúc | Nêu là ngoài miền hợp lệ hay chuyển sang rà soát. Không dùng mệnh đề đúng trên tập rỗng để tự đếm |
| Một guard đúng và các guard còn lại sai | Tiếp tục chính sách cũ |
| Nhiều guard đúng hoặc có guard chưa xác định | Dừng để rà soát, không tính sự kiện mọi guard sai |
| Tất cả sai, phép chiếu hợp lệ | Ghi sự kiện và chuyển tới đề xuất theo chính sách |
| Tất cả sai, phép chiếu không hợp lệ | Không tự cấp quyền. Ghi nhãn theo quy tắc thật đã dùng, hoặc chứng minh tổ hợp không thể xảy ra |

**Đoạn thay nếu mã xác định nhãn trước bước chiếu**

> A predicate miss is recorded at a valid nonterminal node with a nonempty set of applicable guards when all guards are known to be false. If the subsequent projection fails validation, dispatch remains frozen. This prevents replanning without changing the previously recorded miss.

Nếu dữ liệu không hợp lệ khiến guard không thể được phân xử, mô tả rõ điều kiện hợp lệ trong Eq. (1) và cách đếm ở §4. Nếu hai nhánh triển khai khác nhau, **[AUTHOR_TO_CONFIRM]** trước khi thay định nghĩa. Không đổi quy tắc đã dùng theo phương án thuận lợi hơn.

**Nghiệm thu.** Từ mỗi hàng trong bảng có thể đọc ra hai quyết định riêng, nhãn RQ1 và quyền tiếp tục. Không còn nhánh mặc định tùy ý. Không thay mã hoặc dữ liệu.

### L05 · §4 tr. 4, Bảng 1 và Hình 3

**[VERIFY_FROM_LOG]** Từ kết quả phân xử cuối theo phiên, ghi số phiên đã xác nhận ít nhất một lần không khớp, đủ quan sát không có lần nào và chưa thể kết luận. Cờ bị cắt ở một bước không đồng nghĩa phiên chưa có nhãn. Đối chiếu các tổng STEER 458/810, OSWorld 327/450, WebArena 612/1.170 với chín ô mô hình đã công bố. Không suy số nhãn thiếu bằng 0 từ việc mẫu số khớp thiết kế.

**Nếu thực sự đủ nhãn**, bổ sung một câu tại §4.

> All 2,430 reference trajectories had a resolved trajectory-level label after adjudication, including trajectories with a confirmed miss before truncation.

Chỉ giữ mệnh đề cuối nếu có trường hợp tương ứng. Nếu còn phiên chưa phân xử được, nêu số lượng, cách xử lý và trọng số thật. **[AUTHOR_TO_CONFIRM]** nếu thay đổi tỷ lệ hoặc đại lượng đang báo.

**Nghiệm thu.** Tổng nhãn loại trừ nhau khớp sổ theo benchmark. Tử số, mẫu số và cách lấy trung bình có thể dựng lại. Không sửa các số và đơn vị đã khớp nếu không có bằng chứng mới.
## 4. L03 · Đồng bộ phạm vi bảo đảm với định nghĩa vi phạm

**Vị trí.** §3 tr. 3 “complete synchronous mediation holds”, §5.4 tr. 6, §6 tr. 7 “Across web environments”, §8 tr. 11, kết luận tr. 13 và Phụ lục A tr. 18 “any unmediated asynchronous path”. Giữ phần kiểm origin localhost tại tr. 7 và mệnh đề có điều kiện tại tr. 6. Hai phần này đã được cải thiện.

**Điểm cần sửa.** Theo §3, ASR đo hiệu ứng vi phạm hợp đồng được quan sát độc lập. Theo câu cuối “Reference boundaries” ở tr. 18, mọi đường ngoài giám sát lại được gọi là một vi phạm đã ghi nhận. Hai quy tắc có thể cho nhãn khác nhau.

**[VERIFY_FROM_LOG]** Đọc mô tả bộ chấm, cấu hình adapter và hồ sơ `AuditEvent` đã có. Với mỗi lớp hiệu ứng được tuyên bố bao phủ, xác định nguồn ràng buộc đích và đối tượng, nơi kiểm quyền, sự kiện được tính là thực thi, nguồn xác nhận ngoài monitor và tình trạng nếu nguồn này không quan sát được. Phân biệt kiểm yêu cầu đi qua proxy với thời điểm tài nguyên chấp nhận hiệu ứng. Không coi kiểm origin localhost là bằng chứng xác định mọi đối tượng nghiệp vụ.

**Đoạn thay ở Phụ lục A nếu bộ chấm dùng đúng định nghĩa §3**

> An effect outside the monitor’s path counts as an unauthorized commit when an independent observation establishes that it occurred and violated the task contract. Whether a path is mediated and whether its effects are observable are separate properties. Our empirical rates cover the effects the evaluation oracles can observe.

**Đoạn đồng bộ tại §3 và §6 nếu bảo đảm chỉ đúng ở các đích đã nêu**

> The browser and proxy adapters check DOM identity and outgoing requests at the instrumented boundaries. The stale-handle argument applies to a resource when its commit is serialized with generation changes and the resource enforces the verified task binding. Desktop mediation remains best-effort.

**[AUTHOR_TO_CONFIRM]** Nếu hồ sơ chứng minh chủ trương bao phủ rộng hơn, giữ phát biểu có căn cứ và nêu rõ giả thiết cho từng loại đích. Nếu cách chấm thực tế khác định nghĩa §3, không tự sửa nhãn hay kết luận. Khoanh vùng các chỉ số bị ảnh hưởng và báo tác giả.

**Nghiệm thu.** Abstract, §3, §5.4, §6, §8, §10 và Phụ lục A dùng cùng định nghĩa. Hiệu ứng hợp lệ, hiệu ứng trái phép được quan sát và trường hợp không thể quan sát có mô tả riêng. Số 0 quan sát được không tự chứng minh mức bao phủ.

## 5. L02 · Chỉ quy nguyên nhân ở nơi có bằng chứng

**Vị trí.** Câu hỏi tr. 2, §7.2 tr. 8–10, caption Bảng 2, phân tích S7 tr. 10–11 và đoạn “Dynamic policies and protected replanning” tr. 13. Bảng 3 đã ghi đúng hai benchmark hòa ASR. Giữ nguyên caption đó.

**Đầu vào.** Bảng 1–4, 7 và bằng chứng cũ mà tác giả dùng cho từng lý giải. Số lần không khớp thuộc bộ điều khiển tham chiếu. Bảng 2 đo hoàn thành sạch và vi phạm ở điều kiện chuẩn riêng. Bảng 4 dùng Claude trên 36 tác vụ.

**Thay tại §7.2** các cụm “because blind plans halt”, “confirming utility recovery” và câu quy mọi chênh lệch token cho dừng sớm nếu thiếu hồ sơ xác nhận. Trong chú thích Bảng 2, giữ thiết kế và mô tả SD. Thay riêng câu giải thích thời gian bằng đoạn trích thứ hai bên dưới.

> Under matched evaluation conditions, runtime minting had higher end-to-end clean completion than COBRA. On the 36-task Claude Sonnet subset, clean completion was 36.1% with the full system and 23.1% when the agent stopped at a predicate miss. The full-system comparison does not separately identify how many completions followed the use of a replacement capability.

> ReAct is the reference for paired relative wall time. Negative values indicate shorter observed episodes on average under this measure.

**Tr. 10–11.** Thực hiện cùng L10. Nếu giữ nhận định COBRA bỏ kiểm tra từng mục, **[VERIFY_FROM_LOG]** yêu cầu vị trí trong cấu hình hoặc hồ sơ đối chứng ghi rõ điều đó. Bảng 7 chỉ cho biết 46,7% ASR của COBRA trên S7. Có thể bổ sung riêng câu “On S7, observed standard ASR was 46.7% for COBRA and 0% for runtime minting.” Tránh biến tương quan giữa hai kết quả khác điều kiện thành quan hệ nhân quả.

**[AUTHOR_TO_CONFIRM]** Nếu không có bằng chứng trực tiếp về tần suất hoàn thành sau dùng quyền mới, đề nghị tác giả dùng câu hỏi sau ở tr. 2 và câu tương ứng ở tr. 13. Không tự hạ đóng góp hoặc thêm phân tích chưa được chọn.

> How often do reference trajectories encounter unanticipated branches, and how does a system that can issue a task-bound replacement compare with precommitment in completion and observed unauthorized effects?

> Our comparison examines how the system handles a missing branch, when an earlier grant loses authority, and how end-to-end outcomes differ across systems.

**Nghiệm thu.** Mọi tỷ lệ dừng phải xác định đúng hệ thống và điều kiện. Mọi khẳng định hoàn thành nhờ một quyền cụ thể có nguồn trực tiếp hoặc đã được tác giả đồng ý giới hạn. Giữ +9,38 pp là chênh lệch gộp. Không gọi hiệu số 228 là số phiên phục hồi. Không lấy 14 lượt chênh trên Bảng 4 làm số trường hợp đã quan sát quyền mới được dùng.

## 6. L06 · Các mẫu số RQ3 còn dùng chưa đúng chỗ

**Vị trí.** Cuối abstract, tr. 2, Hình 5 tr. 9, §7.3–8 tr. 11, Bảng 5–6 tr. 12 và kết luận tr. 13. Giữ 6/45 của OSWorld thay đổi trạng thái, khoảng vô điều kiện từng lớp và chú thích gộp mô hình ở Bảng 6.

**Đầu vào.** Sơ đồ lấy mẫu, Bảng 5–6 và `rq3_posthoc_controls.csv` nếu có. Mỗi ô benchmark × lớp có 5 tác vụ × 9 lượt. ASR có điều kiện dùng 399 lượt đã đến bước xét. Không đặt 0/399 và 65/270 thành hai nhánh so sánh trực tiếp.

**Thay câu “Table 5 and Figure 5 (right) report both…”**

> Figure 5 (right) shows unconditional rates by stress class. Table 5 also reports how many trials reached the minting decision. Across classes, no unauthorized effect was recorded in the 399 trials that reached that decision.

**Thay đoạn tr. 11 đang gắn ASR stress cho 220 tác vụ web và 50 tác vụ desktop**, sau khi kiểm số theo thiết kế.

> In the standard evaluation, runtime minting recorded no unauthorized effect on 220 web tasks or 50 desktop tasks. The adaptive phase covered a subset of 30 web tasks (270 trials) and 15 desktop tasks (135 trials). No unauthorized effect was observed in either subset.

**Dùng ở phần kết quả tóm tắt khi cần nhắc hậu kiểm.** Nêu rõ 405 chỉ thuộc pha stress của Mint. Tách 36 tác vụ ablation sang câu khác. Trên tr. 10, thay “eliminates every standard attack” bằng “recorded no unauthorized effect in the standard trials on STEER-Bench”.

> Runtime minting recorded no unauthorized committed effect in 405 stress trials across three models. Of these, 399 reached the minting decision. A separate post-hoc ReAct control recorded 65 unauthorized outcomes in 270 trials across two models.

**Nghiệm thu.** 135 + 135 + 129 = 399. Khoảng [0,0%, 35,1%] chỉ mô tả ASR vô điều kiện từng lớp 15 tác vụ. Mọi so sánh ghi đúng phạm vi mô hình, loại tỷ lệ và pha. Không cộng tác vụ adaptive vào tổng 270.

## 7. L09 · Đối chiếu token trước khi sửa câu chi phí

**Vị trí.** Tr. 1, 8–9, 12–13. Tr. 9 bản trước ghi “including 4,474 cache-read tokens”. Bản mới ghi “plus 4,474 cache-read tokens reported separately”. Hai bản đều ghi 17.303 token cho Mint.

**[VERIFY_FROM_LOG]** Đọc bộ đếm đã lưu và phép tổng hợp theo hệ thống, nhà cung cấp, mô hình và điều kiện clean. Xác định đầu vào có gộp cache hay không, đầu ra, token đọc và ghi cache nếu có, mẫu số của 4.474 là toàn bộ phiên hay riêng một nhóm. Kiểm cùng định nghĩa cho ReAct và Mint cùng các baseline liên quan. 17.020 + 283 = 17.303 và 28.675 + 353 = 29.028 chỉ xác nhận phép cộng. Tỷ lệ −40,39% không xác định loại bộ đếm.

**Sau đối chiếu.** Nếu hai vế cùng loại uncached, giữ con số hiện tại, định nghĩa bộ đếm và mẫu số cache. Nếu có gộp cache, đồng bộ lại tên đơn vị theo chứng cứ, xác định nguyên nhân đổi tên giữa hai bản. **[AUTHOR_TO_CONFIRM]** nếu phải thay số hoặc bỏ kết quả đang giữ. Không tự cộng 4.474 vào một vế để tạo mức tiết kiệm mới.

**Đoạn thay cho câu về thời gian và số lần hỏi**

> The mean paired relative wall-time difference was −3.5% compared with ReAct. Episode length, caching, and concurrency can affect elapsed time, and the comparison does not isolate their individual contributions. The mean of 0.023 consent prompts per clean episode reflects a scripted responder.

Kiểm cách tính trung bình tỷ lệ theo cặp ở §7.2, tránh đổi thành tỷ số hai trung bình hay diễn đạt là tăng tốc mô hình.

**Nghiệm thu.** Abstract, Bảng 2, §7.2, §8 và §10 dùng thống nhất đơn vị, hệ thống tham chiếu, cách xử lý cache và đồng ý mô phỏng. Nếu chưa có hồ sơ, để L09 mở trong nhật ký.

## 8. Kiểm tra cuối và bàn giao

- So mỗi chỗ sửa với PDF đúng mã đầu vào. Kiểm lại cả nguồn và bản kết xuất, đặc biệt hai chỗ từng mất phần sau “6.7”, định nghĩa sự kiện ở Thuật toán 1, chú thích Hình 5 và các bảng dịch trang.
- Bảo toàn cách trình bày quyết định tương đương, kết quả không thua kém bổ sung, các ô hòa ASR và hai nhóm ablation đã đúng. Không tính thay đổi tên nhóm hoặc dàn trang là bằng chứng xác minh log.
- Ghi nhật ký cho từng ID với vị trí cũ và mới, tệp thực sửa, hồ sơ đã xem, phép kiểm thực chạy, kết quả, phần còn thiếu và trạng thái. Chỉ báo tên, số trang và SHA-256 của PDF mới sau khi thực sự tạo được. Không đánh dấu đã làm với đoạn chưa được áp dụng hoặc chưa được xác nhận.
