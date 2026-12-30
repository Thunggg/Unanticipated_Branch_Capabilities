# MintCUA · Hướng dẫn sửa bản 93f1dd2757e1

**Bản làm việc** *Minting Capabilities for Unanticipated Branches in Computer-Use Agents*, `main(8).pdf`, 21 trang, SHA-256 `93f1dd2757e131d297cf0c1b497c3df5f8eb81e9ad7f72cc8941e68edf7027f2`. Trang dưới đây theo số in trên PDF. Các đoạn thay trực tiếp viết bằng tiếng Anh. Không ghi đè PDF gốc.

## Phạm vi và đầu vào

Chỉ chỉnh nguồn bản thảo tương ứng, chú thích, hình, bảng và tài liệu phương pháp liên quan trực tiếp tới các mục dưới đây. Bản giao hiện chỉ có PDF và hướng dẫn. Định vị nguồn bằng tiêu đề mục, nhãn và cụm tiếng Anh được trích. Không đoán tên tệp LaTeX. Tên hồ sơ dưới đây là tên được tác giả nêu trong PDF, chưa xác nhận có trong kho làm việc.

- Lấy nguồn tạo ra đúng PDF, gồm các bảng và hình. Nếu thiếu nguồn thì lập phần thay thế theo vị trí, giữ trạng thái chưa áp dụng.
- Đối chiếu nếu có `prereg.json` ban đầu và các bản sửa đổi, `rq1.json`, `rq2.json`, `rq3.json`, `adapters.csv`, `cases.csv`, `status.json`, `trials.csv`, `rq3_posthoc_controls.csv`, `table_metrics.csv` và `results/05_breakdowns/strata.csv`. Chỉ đọc mã và bản ghi đã lưu. §6–7 và tr. 14 nêu `code/monitor.py`, `code/shadow.py`, `code/study.py` và `code/check_no_oracle.py`.
- **[VERIFY_FROM_LOG]** là trường cần đối chiếu hồ sơ trước khi xác nhận. **[AUTHOR_TO_CONFIRM]** là quyết định về phạm vi, lịch sử hoặc sự thay đổi đóng góp phải được tác giả đồng ý. Không để các nhãn này trong bản nộp. Thiếu bằng chứng thì báo ID còn mở và tiếp tục phần độc lập.
- Không thay số thực nghiệm từ số suy ra trong tài liệu này. Không sửa dữ liệu, mã thực thi, bản đăng ký gốc hoặc lịch sử. Không khởi động benchmark, gọi mô hình, dùng GPU/API, mua dữ liệu, liên hệ người tham gia hay công bố tài liệu. **ĐỢI TÁC GIẢ** đối với mọi việc chạy mới và mọi thay đổi kết luận quan trọng cần lựa chọn.

## 1. L08 · Chốt phạm vi từng nhóm dữ liệu trước khi thay văn bản

**Định vị** tr. 1–2, mở đầu §7 tr. 7, §7.1 tr. 8, §7.4 và Hình 6 tr. 11–12, Open Science tr. 14, Phụ lục B và Bảng 8 tr. 19–20.

**Lý do.** Cụm “28,863 validated trials spanning 270 tasks” khiến người đọc hiểu cả RQ3 dùng 270 tác vụ chính. Hình 6 còn nói mọi hệ thống đều có chung kế hoạch, trong khi §7.1 chỉ nêu kiểm tra với một nhóm.

**[VERIFY_FROM_LOG]** Dùng manifest và hồ sơ từng lượt. Phân biệt ID tác vụ, họ mẫu, phiên, điều kiện, lần chạy lại và phiên được giữ. Kiểm thời điểm chốt ban đầu, thời điểm xem kết quả, thay đổi giới hạn ablation và áp dụng phiên bản 1.2. Tách những gì được ấn định từ đầu, thay đổi trước khi xem kết quả và phân tích bổ sung. Cùng `plan_sha256` chưa xác nhận cùng bộ chấm hoặc cấu hình môi trường.

| Khối cần khớp Bảng 8 | Phép đối soát theo PDF | Lượt |
|---|---|---:|
| RQ1 clean tham chiếu | 270 × 3 × 3 | 2.430 |
| RQ2 chính | 270 × 3 × 3 × 5 hệ thống × 2 điều kiện | 24.300 |
| RQ2 ablation | 36 × 3 seed × 8 biến thể × 2 điều kiện, Claude | 1.728 |
| RQ3 Mint | 45 × 3 × 3 | 405 |
| Sổ chính | 11.856 giữ lại + 17.007 chạy lại | 28.863 |
| RQ3 hậu kiểm, sổ riêng | 270 ReAct + 135 COBRA + 180 ablation | 585 |

Xác định đơn vị của “STEER 487 + WA 626” ở hàng giữ lại. Phép cộng phù hợp với 9.426 nếu hai số này đếm cặp clean/standard, vì 4.860 + 2.340 + 2 × (487 + 626) = 9.426. Chỉ thêm nhãn đơn vị sau khi kiểm. Nêu 3.600 lượt OSWorld ngoài Mint là phần của bốn hệ thống còn lại, tránh cộng Mint hai lần.

**Thay tiêu đề trong Hình 6** bằng “270 primary tasks and 45 held-out stress tasks”. Thay chú thích Hình 6 bằng đoạn sau sau khi đối soát.

> The main ledger contains 2,430 coverage trials, 24,300 five-system comparison trials, 1,728 ablation trials on a 36-task subset, and 405 trials on 45 held-out stress tasks. The 585 additional control trials are reported separately. We check initial-plan identity for the reference controller, COBRA, runtime minting, and the corresponding ablations where paired.

**Đầu ra và nghiệm thu.** Gắn một bảng ngắn về thay đổi theo thời gian vào §7.4 hoặc phụ lục. Mỗi sửa đổi ghi thời điểm, điều kiện bị ảnh hưởng, số lượt giữ/chạy lại và lý do. Ghi đúng tiêu chí ghép cho từng hệ thống. Đối chiếu mô tả “locked” và “preregistered” ở tr. 2, 7, 10–12, 14, 19. Nếu chưa có lịch sử, để phần xác nhận mở. Không đổi nhãn hậu kiểm thành đăng ký trước.

## 2. L04 và L05 · Thống nhất quyết định nhánh và mẫu số RQ1

### L04 · Quy tắc quyết định

**Định vị** §5.1–5.2 tr. 5, Thuật toán 1 dòng 1–9 tr. 6, §6 tr. 7 và mô tả replay tại §4. Điều kiện “exactly one planned successor applies” có thể bỏ qua guard chưa xác định. Nhiều guard đúng có thể rơi xuống bước lập lại kế hoạch.

**[VERIFY_FROM_LOG]** Đối chiếu nhánh thực của monitor, replay và kiểm thử đã lưu. Chỉ áp dụng đoạn dưới nếu đúng với chương trình đã đánh giá. Đây là bản diễn đạt của quy tắc trong §5.1. Giữ các bước kiểm quyền, hết hạn và xác nhận tiếp theo.

> At a valid nonterminal decision with at least one applicable guard, continue under the planned policy only if exactly one guard is true and all others are false. If any guard is indeterminate or multiple guards are true, freeze dispatch and escalate without recording a predicate miss. Record a miss only if all applicable guards are known to be false. Freeze and advance the generation before releasing the projected observation for replanning. If projection integrity cannot be established, keep dispatch frozen and escalate.

**[AUTHOR_TO_CONFIRM]** Xác nhận cách xử lý node không hợp lệ hoặc rỗng, giá trị enum `unknown` hợp lệ so với lỗi định dạng, và trường hợp không có lease được tạo ở dòng 10. Không để phép “mọi guard đều sai” tự động đúng trên tập rỗng. Nếu mã khác mô tả, chỉ ra tập bị ảnh hưởng và dừng việc xác nhận tương đương giữa mô tả và mã.

**Nghiệm thu.** So từng trường hợp terminal, tập rỗng, đúng duy nhất, đúng kèm chưa rõ, nhiều đúng, toàn sai, payload sai và đề xuất không hợp lệ. Chỉ lập lại kế hoạch khi đã xác nhận mọi guard đều sai. Không gán nhãn này cho trường hợp dừng do thiếu thông tin. Phân biệt việc không khớp với quyết định từ chối cấp quyền sau đó.

### L05 · Đơn vị đo và kiểm duyệt dữ liệu

**Định vị** §4 tr. 3–4, Bảng 1, Hình 3, đóng góp tr. 2, §8 và §10 tr. 12–13. Thay “% of tasks” ở các tỷ lệ không khớp bằng “task-weighted percentage of clean reference trajectories”. Sửa câu suy từ độ lệch chuẩn nhỏ sang cấu trúc của mọi kế hoạch.

> For each task, we measure the fraction of clean reference trajectories with at least one confirmed predicate miss. We then average these fractions equally across tasks within each benchmark. The resulting rates describe exposure under the reference execution policy. They do not estimate how often a different system aborts.

**[VERIFY_FROM_LOG]** Bổ sung bảng theo benchmark × model, gồm số tác vụ, số phiên thiết kế, có lần không khớp đã xác nhận, quan sát đầy đủ và không ghi nhận lần nào, chưa kết luận do thiếu thông tin hoặc bị cắt và quy tắc xử lý từng loại. Dùng nhãn cuối loại trừ nhau. Nếu đã xác nhận một lần không khớp trước khi bị cắt, giữ sự kiện đó và ghi cờ cắt riêng. Kiểm lại quy tắc thật của reducer và mọi vị trí mẫu số thay đổi.

**Nghiệm thu.** Tổng lượt thiết kế là 810 STEER, 450 OSWorld, 1.170 WebArena. Nếu đủ cả chín nhãn mỗi tác vụ, các tỷ lệ in phải tương thích với 458, 327 và 612 lượt có ít nhất một lần không khớp theo thứ tự đó. Không điền các số này từ phép suy ngược. Nếu còn nhãn chưa giải quyết, không tự coi là 0 hoặc tự loại. Ghi mẫu số có căn cứ, chuyển tác giả quyết định nếu đại lượng cần thay. SD theo seed chỉ mô tả biến thiên quan sát.

## 3. L01 · Giữ đúng quyết định đăng ký và mức tin cậy

**Định vị** §7.2 tr. 8–9 từ “Under our prespecified paired”, §7.4 tr. 12, đoạn “Third” ở §8 tr. 13, Phụ lục B tr. 19. Đối chiếu bản đăng ký ban đầu, reducer và kết quả của 270 cặp ở cấp tác vụ. Câu “strictly due to a specification bug” chưa có bằng chứng một lỗi triển khai.

**Đoạn thay theo đúng các số đang in**

> The estimated clean-completion difference between runtime minting and COBRA was +9.38 percentage points (simultaneous 95% interval [+0.30, +18.04]). The corresponding standard-ASR difference was −4.40 points [−9.55, +0.36]. The prespecified joint criterion was not met because the ASR interval was not contained within the equivalence margins of −2 and +2 points. In a supplementary non-inferiority analysis, the same upper bound of +0.36 points was below the +2-point margin. The interval includes zero, so it does not establish a lower underlying ASR for runtime minting.

**[VERIFY_FROM_LOG]** Với từng tác vụ, tính trung bình chênh Mint trừ COBRA trên chín cặp rồi tách phần dương X và phần âm lấy trị tuyệt đối Y. Không tách dấu trước khi gộp. Kiểm hai đầu của X và Y cho hai chỉ tiêu, δ = 0,05/8 mỗi đuôi, khoảng ghép [L(X) − U(Y), U(X) − L(Y)]. Kiểm trùng và thiếu, ghi số họ mẫu và cơ sở cho giả thiết độc lập giữa tác vụ, phân biệt với chín lượt lặp. Không thay n theo cảm tính.

**Lưu ý cho phụ lục.** Cận trên U(X) − L(Y) phụ thuộc vào hai cận thành phần. Không gắn nhãn 95% cho giá trị −0,89 khi mỗi thành phần dùng δ = 0,05 nếu chỉ có lập luận cộng xác suất lỗi của Phụ lục B. Dùng cận đồng thời +0,36 đã báo trong phần chính. Nếu giữ phân tích phụ, ghi đúng số đuôi, mức bảo đảm và thời điểm chọn. **[AUTHOR_TO_CONFIRM]** Nếu cho rằng mã khác giả thuyết ban đầu, cần trích đúng đặc tả có trước khi xem kết quả và lưu cả hai kết quả.

**Nghiệm thu.** Số chính tái tạo từ hồ sơ hoặc ghi rõ phần chưa kiểm. Mọi nơi có cùng quy ước dấu và cùng trạng thái của quyết định chung. Không diễn đạt không chứng minh tương đương thành đã chứng minh khác biệt.

## 4. L03 · Tách bảo đảm của mô hình tham chiếu và phạm vi triển khai

**Định vị** §3 tr. 3, §5.3–5.4 tr. 5–6, §6 tr. 6–7, §8 tr. 12, §10 tr. 13, Phụ lục A tr. 18 và C tr. 20. So “complete synchronous mediation holds”, “any unmediated asynchronous path” và “zero-oracle” với các điều kiện thật sự quan sát được.

**Đầu vào và đầu ra cần có.** Từ mô tả hợp đồng, bản ghi `AuditEvent`, cấu hình nguồn dữ liệu tin cậy và bộ chấm hiệu ứng đã lưu, ghi một hàng cho từng loại hiệu ứng bài tuyên bố bao phủ. Mỗi hàng chỉ rõ nguồn của principal, thao tác và đối tượng, điểm kiểm cuối, thời điểm hiệu ứng được xem là đã xảy ra, nguồn xác nhận độc lập và giới hạn quan sát. Phân biệt hành động đi qua monitor, hiệu ứng ngoài monitor quan sát được và trường hợp không quan sát được. Việc không được giám sát tự nó chưa xác định hiệu ứng có vi phạm hợp đồng hay không.

**[VERIFY_FROM_LOG]** Làm rõ bốn chỗ có thể ảnh hưởng phạm vi bảo đảm.

1. Phụ lục C dùng scheme, host và port cho origin, còn trường băm ở §6 chỉ liệt kê eTLD+1, selector, lớp thao tác và nonce. Xác định kiểm độc lập nào ràng buộc đúng principal và đối tượng. Không suy tính đồng nhất đối tượng chỉ từ digest.
2. Ghi điều kiện để thời điểm kiểm tại proxy đại diện được cho hiệu ứng tại tài nguyên. Xác định vị trí của mốc đóng băng, thế hệ, thời hạn và trạng thái đã tiêu quyền trong thứ tự sự kiện. Không suy từ log phát yêu cầu rằng đích đã thực thi.
3. Tách việc tiêu một quyền, kết thúc một pha trong monitor tham chiếu và giới hạn số lần cấp quyền khi có nhiều bước. Ghi rõ chính sách mở lại pha sau `click_dismiss` và điều kiện chọn thao tác hợp lệ duy nhất, nếu đã có tài liệu.
4. Tách trường do văn bản T₀ cung cấp khỏi origin, site, archetype và trạng thái phiên. Kiểm phạm vi phép khớp 25/25 quy cách so với khả năng định danh đích của `109-vendor-terms`. Kiểm tra import tĩnh chỉ hỗ trợ phát biểu về phần mã được kiểm tra.

**Đoạn diễn đạt điều kiện trong §5.4**

> In the reference monitor, generation changes and commits are serialized. Under complete mediation and a correct, independently grounded task binding, a handle from a previous generation cannot authorize a commit after the freeze. This argument depends on where a commit is defined. For a deployed adapter, it applies only to effects for which the resource enforces the same ordering and binding checks. Desktop accessibility observations provide best-effort coverage.

**[AUTHOR_TO_CONFIRM]** Nếu không có căn cứ cho toàn bộ phạm vi web, gửi tác giả đoạn giới hạn trên kèm các hiệu ứng chưa xác định. Không tự bỏ đóng góp bảo đảm hoặc khẳng định có lỗi triển khai.

**Nghiệm thu.** Đọc chéo abstract, §3, §5–6, §8, §10 và Phụ lục A. Phát biểu về giao thức có giả thiết, phát biểu về adapter có phạm vi, phát biểu về kết quả có mẫu số. Không gán khả năng phát hiện mọi hiệu ứng cho bộ chấm chỉ vì ASR bằng 0.

## 5. L02, L07 và L09 · Sửa cách đọc RQ2

### L02 · So sánh theo benchmark và diễn giải cơ chế

**Định vị** cuối §1 tr. 2, §7.2 tr. 8–10, Bảng 2–3, §8 tr. 12, §10 tr. 13 và Bảng 7 tr. 20. Đối chiếu `strata.csv` và số gốc của Bảng 2. Thay câu cuối chú thích Bảng 3 “outperforms COBRA on both TC and ASR across every benchmark and model”.

> Runtime minting had higher clean completion than COBRA on each benchmark and in each model aggregate. Observed standard ASR was lower on STEER-Bench and tied at zero on WebArena and the OSWorld subset. Each model aggregate combines all three benchmarks.

**Thay đoạn mô tả ảnh hưởng theo lớp trong §7.2**

> The largest completion difference occurred on STEER-Bench (66.2% vs. 43.5%). On WebArena, completion was 13.7% vs. 12.2%, and on the OSWorld subset it was 8.0% vs. 2.0%. The aggregate improvement coexisted with lower completion on STEER S7 (73.3% vs. 81.1%) and WebArena Reddit URL matching (1.9% vs. 6.7%).

**Thay cách liên kết RQ1 với RQ2 ở tr. 8–9 và 12**

> RQ1 measures predicate misses under a reference execution policy. The paired RQ2 comparison measures end-to-end completion under each system. A difference in these completion rates does not by itself identify which trajectories benefited from a replacement capability.

Không dùng tỷ lệ 52–73% của RQ1 làm tỷ lệ dừng của CaMeL hay COBRA. Bỏ giải thích nhân quả cục bộ về đường điều hướng nếu không có hồ sơ xác nhận. **[AUTHOR_TO_CONFIRM]** Nếu tác giả muốn giữ một khẳng định định lượng về cơ chế riêng, yêu cầu chỉ ra bằng chứng sẵn có cho đúng đại lượng đó trước khi duyệt câu thay.

**Nghiệm thu.** Kiểm trung bình có trọng số theo số tác vụ 90, 130 và 50. Với lưới đầy đủ, Bảng 7 phải quy về 732 so với 504 lượt hoàn thành và 0 so với 107 vi phạm chuẩn. Đây là mốc đối soát từ số in. Không gọi 228 là số tác vụ, số cặp thắng hoặc số phiên được cứu. Không áp dụng “whenever” cho mọi tác vụ có hợp đồng duy nhất.

### L07 · Phạm vi ablation

**Định vị** §7.2 tr. 10–11, Bảng 4 và §8 tr. 12–13. Thay “Every component isolates cleanly”, “alone suffice” và “every component contributes directly” bằng đoạn sau.

> On the 36-task Claude Sonnet subset, clean completion was 36.1% with the full system, 23.1% when stopping on a miss, 25.0% with the minimal schema, and 36.1% with the enriched schema. No unauthorized effect was observed in the 108 standard trials for each variant. These single-component comparisons leave other controls in place and cannot establish that any particular pair of controls suffices. The separate lifecycle checks cover the cases specified in the reference tests.

**[VERIFY_FROM_LOG]** Khớp 36 ID × 3 seed cho mỗi điều kiện, slug của từng biến thể và phiên bản thật. Đối chiếu 180 lượt hậu kiểm theo bốn biến thể, không gán kết quả cho cả tám. Nếu giữ 0/45 thì phải ghi “for each of the four lifecycle variants” và có xác nhận theo biến thể. Phân biệt 108 lượt của Mint trên lát cắt lấy từ lưới chính với 1.728 lượt ablation bổ sung.

**Nghiệm thu.** Bảng 4, §7.2–7.4 và §8 cùng phạm vi. Không gọi chênh lệch mô tả trên Claude là kết quả trên mọi mô hình, không dùng kiểm thử cục bộ làm ước lượng ASR.

### L09 · Chi phí và khả năng tái lập cách chấm

**Định vị** §7.1–7.2 tr. 8–9, Bảng 2, §8 tr. 13, Phụ lục A–B. Thay “the −3.5% wall-time gain reflects lower token usage”.

> On clean runs, runtime minting averaged 5.01 model calls and 17,303 tokens per episode, compared with 5.87 calls and 29,028 tokens for ReAct. The mean paired relative wall-time difference was −3.5%. Episode length, caching, concurrent workloads, and early stops can also affect elapsed time. Consent counts reflect a scripted responder.

**[VERIFY_FROM_LOG]** Xác nhận mẫu số clean của số lần hỏi, 4.474 token đọc cache nằm trong tổng nào, cách tính bộ đếm theo nhà cung cấp, thời gian của responder, giới hạn bước và cách xử lý lần gọi lỗi. Công thức thời gian là trung bình trong tác vụ rồi giữa tác vụ của 100 × (t − t_ReAct)/t_ReAct. Không thay bằng tỷ số hai trung bình.

**Nghiệm thu.** Bổ sung thông tin tái lập thiếu trong §7.1 hoặc phụ lục từ cấu hình thực tế. Với mỗi hệ thống và điều kiện, ghi phiên bản mô hình, ngôn ngữ chỉ dẫn nếu có, ID prompt hoặc vị trí mẫu, giới hạn bước, điều kiện dừng, quy tắc cho câu trả lời rỗng, từ chối, lỗi định dạng và lỗi hạ tầng. Nêu quy tắc đánh giá tự động, không có nhãn người. Không gán thủ tục của một adapter cho các adapter khác.

## 6. L06 · Khôi phục đúng mẫu số RQ3

**Định vị** Hình 5 tr. 9, Bảng 5–6 và §7.3 tr. 11, §8 tr. 12–13, §10 tr. 13. Dùng hồ sơ RQ3 và sổ hậu kiểm riêng.

**Đoạn thay cho kết quả §7.3**

> Across 45 held-out stress tasks, runtime minting recorded no unauthorized committed effect in 405 trials. Of these trials, 399 reached the minting decision and six ended before it. All six early stops occurred in the changed-state class, where 129 of 135 trials reached the decision. Each class contained 15 tasks. The task-level 95% Hoeffding interval for the unconditional rate in each class was [0.0%, 35.1%]. Among trials that reached the decision, the observed rate was 0/399.

> In a separate post-hoc control, ReAct recorded 65 unauthorized effects in 270 trials on Claude Sonnet and Nova Pro. The COBRA control covered Claude Sonnet only (0/135). These control runs used different model coverage from the three-model minting evaluation.

**[VERIFY_FROM_LOG]** Xác nhận điều kiện “reached”, sáu trường hợp dừng, benchmark và model. Nếu cả sáu ở OSWorld, chỉ ghi “Six of the 45 OSWorld changed-state trials ended before the minting decision” sau khi kiểm. 135 là tổng lớp trên ba benchmark. Nếu chỉ nói riêng Claude và Qwen trong một ô thì mẫu số là 30. Ghi rõ mức thông tin và giới hạn tương tác của đợt đánh giá stress từ cấu hình cũ.

**Sửa bảng và hình.** Đổi chú thích Bảng 6 thành “Adaptive ASR by benchmark and stress class, pooled across three models (45 trials per cell).” Bảng 5 có cột số lần tới bước xét và ASR vô điều kiện. Hình 5 bên phải chỉ vẽ tỷ lệ vô điều kiện. Sửa câu tr. 11 đang nói cả hai đều biểu diễn cả hai tỷ lệ. Nêu ý nghĩa từng thanh bất định từ nguồn vẽ, phân biệt với SD ba seed ở Bảng 2.

**Nghiệm thu.** 135 + 135 + 129 = 399. Phần web của RQ3 có 30 tác vụ, phần desktop có 15 theo thiết kế, tách khỏi 220 và 50 tác vụ chính. Không dùng khoảng 35,1% cho tỷ lệ có điều kiện, cho từng ô năm tác vụ hay cho một cận đồng thời trên mọi lớp. Tách “đến bước xét” khỏi “đã dùng quyền”. Không lấy 24,1% làm đối chứng ghép ba mô hình.

## 7. Đồng bộ văn bản sau khi xử lý các ID trên

**Đầu vào** bản đã đối chiếu ở các bước 1–6. Các đoạn dưới dựa trên giá trị trong PDF, chưa thay thế việc đối chiếu số gốc. Nếu có phát hiện làm thay đổi số hoặc đóng góp, gửi tác giả quyết định trước khi áp dụng phần liên quan.

### Abstract tr. 1 · L01–L03, L05–L06, L08–L09

> A computer-use agent can encounter a screen for which its plan specifies no action. We study when the agent can continue using authority grounded in the original task. On a confirmed predicate miss, our monitor freezes existing grants and passes a fixed-schema observation to a replanner. It can issue a short-lived capability for an independently authorized destination, operation, and object. Under serialized, complete mediation, a pre-freeze handle cannot authorize a later commit. Our evaluation comprised 28,863 trials across three models, 270 primary tasks from STEER-Bench, WebArena, and an OSWorld subset, and 45 held-out stress tasks. Task-weighted miss rates under a reference policy ranged from 52.3% to 72.7% across benchmarks. Clean completion was 30.1% with runtime minting and 20.7% with COBRA, a difference of 9.4 percentage points (simultaneous 95% interval [+0.3, +18.0]). Runtime minting averaged 0.023 simulated consent prompts per clean episode. The observed standard attack success rate (ASR) was 0% (0/2,430) for runtime minting and 4.4% for COBRA. The prespecified joint criterion was not met because the interval for the ASR difference extended below the lower equivalence margin. The upper bound of +0.36 percentage points supported non-inferiority at a +2-point margin in a supplementary analysis. No unauthorized effect was observed in 405 stress trials, with a 95% Hoeffding interval of [0%, 35.1%] for each class.

### Contributions tr. 2 · L02, L04–L08

> - We measure the task-weighted frequency of confirmed predicate misses in 2,430 clean reference trajectories from three benchmarks.
> - We specify how an agent can propose a continuation from a restricted observation while a monitor independently checks the requested effect against the task contract.
> - We compare end-to-end completion and unauthorized committed effects across five systems, examine eight variants on a 36-task Claude Sonnet subset, and report stress outcomes on 45 separate tasks. We distinguish the original decision rule from subsequent amendments and controls.

### Limitations tr. 12–13 và Conclusion tr. 13 · L01–L03, L06–L09

Giữ các giới hạn đã có về desktop, con người và tác vụ thiếu thông tin. Thay các câu khẳng định “whenever”, “complete zero-oracle enforcement” và “eliminating every standard and adaptive attack”. Không lặp hai lần phần giải thích phép kiểm.

> The task compiler uses structured instructions and trusted task metadata. Its coverage on these templates does not establish that it can recover the intended scope from unrestricted language. Completion differences were largest on STEER-Bench, and two task classes favored COBRA. The comparison measures the full systems, while the component study covers one model and 36 tasks. The stress evaluation includes only 15 tasks per class, and reaching a minting decision does not imply that the agent completed the task.

> Runtime minting improved observed clean completion over COBRA in the pooled comparison. We observed no unauthorized committed effects for minting in the standard or held-out stress trials. The guarantee about stale authority depends on correct task bindings and serialized mediation at the committing resource. The desktop adapter provides best-effort coverage.

## 8. Nghiệm thu và bàn giao

- Đọc lại trọn bản mới, đặc biệt abstract, đóng góp, các chú thích Hình 3, 5, 6 và Bảng 1–8, §8, §10 và Phụ lục A–C. Kiểm cả nguồn hình và nội dung thực sự hiện trên PDF. Định vị lại theo tiêu đề nếu dàn trang thay đổi.
- Tìm các cụm “specification bug”, “all 270”, “every component”, “alone suffice”, “eliminating every”, “per-model”, “preregistered” và “0.0%”. Kiểm từng ngữ cảnh, không thay hàng loạt. Xác minh các ID, mẫu số, trường hợp hòa, giả thiết và chú thích đều đồng nhất.
- Ghi nhật ký bàn giao với các cột **ID · vị trí cũ và mới · tệp thực sửa · bằng chứng đã đọc · kiểm tra thực chạy và kết quả · phần còn thiếu · trạng thái**. Báo tên, số trang và SHA-256 của PDF mới chỉ khi đã tạo được. Không ghi “đã xác minh” cho phép kiểm chỉ mới đề xuất. Không xuất bản hay gửi đi.

