# Cận tiến triển cho một job A1-Compact

**Kết luận ngày 14/12/2026.** Sau một START được chấp nhận, phần điều khiển của SoC không thể chờ vô hạn trong PENDING hoặc ACTIVE. Với E1/TK64, nếu không có lỗi thì tối đa **44 cạnh liên tiếp** thiếu tiến triển trước khi có sự kiện hoặc hoàn tất. Khi tính thêm hai cạnh có thể cần để báo lỗi, cận bảo thủ là **46**. WD_LIMIT nhỏ nhất khi bật là 4.096. Cận hữu hạn cho cả job là **4.977.409 cạnh**, tính cả cạnh nhận START lẫn cạnh complete hoặc first fatal. Cận này dùng để loại vòng chờ, không dùng dự báo hiệu năng.

[Hợp đồng](../../SPEC.md#compact-perf) · [Kế hoạch kiểm chứng](../../report/verification-plan.md#compact-wd-evidence) · [Log, SHA-256, RTLIL và VCD](../../evidence/compact/rtl-study/bounds.zip) · [Hai phản ví dụ khi thiếu bất biến](../../evidence/compact/rtl-study/bounds-debug.zip)

## 1. Miền và các giới hạn

- Một clock tiếp tục chạy. Reset hệ thống giữ thấp ít nhất hai cạnh, nhả đồng bộ hai tầng như top. Một lần reset mới hủy job. Kết luận áp dụng riêng từng khoảng không reset, không đòi giữ dữ liệu qua reset.
- [Top thực](../../front-end/rtl/soc/r4_soc.sv) chọn A_ONLY, RETAIN_A, DMA_E1 bằng 1. Không thay logic grant, ownership, response, ready, watchdog, fatal hoặc complete. Chỉ xét descriptor được launch, M,N từ 1 tới 32, K từ 1 tới 128. Tập gồm WD_LIMIT=0 và 4.096…0xFFFFFFFF.
- Mọi tín hiệu do MCU phát vào top có thể thay đổi tùy ý ở mỗi cạnh, kể cả tranh P0 liên tục. Dữ liệu ra của RAM hệ thống cũng tự do. Đây là tập hành vi rộng hơn MCU thật. Không giả định công bằng từ firmware, cũng không cần CPU phải nhả P0. Giữ giao thức trả lời do chính fabric sinh ra. Kết luận không còn áp dụng khi ép mất credit hoặc giữ phản hồi.
- Không chứng minh CPU sẽ khởi động, phát START, phục vụ ngắt hay quan sát DONE. Không chứng minh giá trị từng C, tính đúng của SRAM vật lý hoặc loại mọi báo lỗi sai. Việc một đường thoát bằng fatal vẫn thỏa tiến triển là lý do phải duy trì kiểm chức năng độc lập.

## 2. Hai phản ví dụ và cách loại trừ

Trạng thái đầu tùy ý của phép kiểm một bước từng cho phép hai trường hợp sau. Mở `bounds-debug.zip` để xem riêng source tại thời điểm phát hiện, log và ba mẫu thời gian của mỗi VCD. Các mẫu này bác bỏ tiền đề quy nạp yếu. Không phải trace từ reset của firmware.

| Trace | Giá trị ở cạnh đầu | Vì sao làm hỏng phép kiểm | Bất biến từ reset |
|---|---|---|---|
| global5 | held=1, debt=1, drv=1 | Vừa giữ yêu cầu vừa nhận trả nợ, vị trí công việc đứng yên dù có progress | Không được đồng thời held và debt. Debt trùng drv. Khi held trong đường bình thường phải có yêu cầu được nhận |
| global6 | writer.pending=1, reader.waiting=0, rd_ok=1, wr_ok=0 | Trả sai chủ yêu cầu, slot chuyển từ 2 về 1 và vị trí bị lùi | Chỉ một phía được chờ, rd_ok kéo theo reader.waiting và wr_ok kéo theo writer.pending. Khi đợi đọc, tag trùng địa chỉ yêu cầu và không tràn |

[link.sv](link.sv) dùng ABC PDR chứng minh `assert(shell)` từ reset với [các peer](peers.sv) tự do, kể cả đầu ra core. [global.sv](global.sv) dùng đúng [cùng biểu thức](shell.svh) khi kiểm chuyển trạng thái. Không thêm assume cấm phản ví dụ. Các cổng môi trường lấy từ các lát bit rời nhau của cổng input top. Kiểm cả cover từ reset để tránh kết quả rỗng do nguồn kích thích bị tối ưu thành hằng.

## 3. Chuỗi suy luận

1. **Lớp tích hợp.** [link.sby](link.sby) giữ control, reader, writer, issuer và fabric. Launch yêu cầu core sẵn sàng, slot rỗng, bus yên và không có command cũ. Ở PENDING có command. Khi ACTIVE chưa lỗi, request bị từ chối ở cạnh e phải được giữ và nhận ở e+1, giữ địa chỉ, hướng và dữ liệu ghi. Fire có response ở cạnh sau, kể cả thay giao dịch E1. Kiểm trực tiếp sự tương đương của progress với các sự kiện trên chân. Nếu ACTIVE chưa complete hoặc fatal thì vẫn ACTIVE ở cạnh tiếp.
2. **Cơ sở.** [global.sby](global.sby) đưa core và hai FIFO trở lại. Thay RAM toán hạng bằng mô hình logic đồng bộ. Đặt hai đầu ra tổ hợp `required` và `overflow_lane` tự do, giữ toàn bộ kiểm lỗi. Vì thế có thể xuất hiện fatal không xảy ra trên chip. Trạng thái điều khiển ban đầu tùy ý. Kiểm reset dẫn tới `clean` và mọi bước bảo toàn `clean` (ngoài pha load, accepted và written bằng 0). Sau launch không có command cũ, PENDING có WD_COUNT=0 và phải cmd_fire hoặc fatal. Nếu cmd_fire không lỗi thì bước tiếp vào ACTIVE. Nếu cả hai cạnh đều lành, `inv` và `budget` đúng ngay tại điểm vào.
3. **Bước quy nạp.** `normal` là ACTIVE không có fatal_edge và không có core.fatal_now. Với `normal && shell && inv && !complete` trước cạnh và `normal && shell` ở cạnh kế, kiểm lại in_ok, out_ok, stream_ok, writer_ok và core_ok. Chúng ràng buộc đầu FIFO, nhãn last, vị trí con trỏ, số panel nhận và commit, slot, kết thúc reader và cửa sổ done. Không yêu cầu các bất biến của job lành tiếp tục đúng sau lỗi. Kiểm riêng chuyển từ READ_WORDS hết bitmap sang ISSUE kể cả bước kế bị lỗi.
4. **Cách đọc log.** SMTBMC/Bitwuzla ở depth 3 kiểm các mệnh đề cơ sở, một trạng thái và cặp trạng thái kề nhau, tính cả độ trễ phát assertion của công cụ. Ở RTLIL trước biến đổi, chỉ `fresh` được khởi tạo trong các thanh ghi, không có assume, hai cutpoint đúng tên. Bộ nhớ dữ liệu tùy ý, bảng tra tổ hợp giữ hằng. Nhờ xuất phát tùy ý, bước quy nạp đúng cho mọi trạng thái thỏa tiền đề. Phép ghép với PDR và lập luận quy nạp ở đây do người đọc có thể kiểm từng bước. Không suy ra tính chất vô hạn từ việc chạy thử ba cạnh từ reset.

### 3.1. Các cạnh im lặng

Đặt `tick = progress || complete`. Ở trạng thái normal không có tick, hạng nguyên nằm trong 1…44. Ở các trạng thái normal có tick, hạng bằng 0. Bước từ một cạnh im lặng sang một cạnh normal phải giảm hạng nghiêm ngặt.

| Tình huống | Hạng |
|---|---:|
| Có request DMA chưa được nhận, ưu tiên trước các dòng sau | 1 |
| CLEAR_C hoặc RESERVE | 7 |
| LOAD_A/B còn đầu FIFO | 44 |
| LOAD_A/B chờ CREDIT hoặc thu byte | 6 hoặc 5−lane |
| PLAN | 43 |
| READ_WORDS | 26 + số đầu mút còn thiếu, tối đa 42 |
| ISSUE | 25−issue_ctx |
| RETIRE | 8 + p0_live |
| PACK | 2 |

Mỗi hàng K4 dùng 1…4 byte liền nhau. Mỗi word được đọc chứa ít nhất đầu trái hoặc đầu phải của đoạn đó. Khi có một byte chỉ đếm một đầu. Tối đa 16 đầu mút trên tám hàng. Loại các byte đã có hoặc đã được giữ chỗ cho response để công việc giảm ngay khi phát read. Các pha khác có hạng 0, assertion loại trường hợp chúng im lặng trong đường lành. Hạng có thể nhảy qua nhiều giá trị. Cover hạng 44 không có nghĩa là có trace 44 cạnh im lặng.

`budget` yêu cầu WD_COUNT ≤ 44 và WD_COUNT + rank ≤ 44. Kiểm cơ sở và bảo toàn độc lập với cận số bước. Nếu cạnh kế ra khỏi normal, WD_COUNT vẫn ≤ 44 khi đến cạnh đó. Lỗi core chưa được controller thấy buộc fatal ở cạnh kế nếu chưa complete. Mỗi cạnh thêm tối đa một, do đó ngay cả khi đếm cả hai cạnh báo lỗi cũng chỉ tới 46. Timeout được so trước cạnh ở limit−1 và bị loại trừ. Khi tắt watchdog, chứng minh giảm hạng vẫn có hiệu lực.

### 3.2. Chặn vòng lặp vẫn có progress

Cận im lặng tự nó chưa loại được việc phát lại cùng một giao dịch mãi mãi. Dùng chỉ số `J = 13×input_count + input_pos + 4×output_count + slot_pos + done_seen`. Các số đếm dùng vị trí có đệm theo dung lượng, có thể bỏ qua vị trí không dùng. Với tối đa 16 panel, mỗi panel dành 2×128 word A và 32×8 word B. Vị trí đầu vào ≤ 8.192, đầu ra ≤ 1.024. Tiến độ reader ≤ 12, slot ≤ 3. Do đó J ≤ 110.608. SMT kiểm trực tiếp cận J, J không giảm và tăng nghiêm ngặt khi có tick trước bước kế bình thường.

Kiểm thêm cặp `(J,44−rank)` tăng nghiêm ngặt theo thứ tự từ điển. Số trạng thái normal liên tiếp trước khi kết thúc không vượt **110.609 × 45 = 4.977.405**. Cộng tối đa một cạnh launch, một PENDING và hai cạnh báo lỗi được **4.977.409**. Nếu complete ở cạnh normal, cạnh đó đã nằm trong số trạng thái normal. Sau complete có SUCCESS, nhả khóa và đặt DONE pending. Sau first fatal, đặt ERROR pending, giữ khóa. Nếu vào DRAIN, sau một cạnh đã HALT hoặc `dma_quiet_next` đúng, sau tối đa hai cạnh DRAIN phải HALT với bus yên.

## 4. Kiểm khả năng đạt và kiểm lỗi chủ đích

| Tác vụ | Tiêu chí và kết quả |
|---|---|
| link-cover | 8 điểm từ reset, gồm launch, bắt đầu stream, hoàn tất, hai hướng response, từ chối rồi cấp, thay nợ cùng cạnh và DRAIN sang HALT. Core tự do |
| global-cover | 14 điểm trong mô hình bước quy nạp. Gồm chuyển nhóm, chuyển chunk, pack sang panel sau, WAIT_LAST, command, wd=0 và hạng 44. Chỉ xác nhận tiền đề có nghiệm cục bộ |
| [reach](reach.sv) | BTORMC depth 60, đạt cover ở bước 45 từ reset. APB do harness phát cho 1×1×1, WD=0, RAM trả 0. Core không có cutpoint, quan sát launch, ghi 0x3000, một panel commit, SUCCESS, DONE pending và nhả khóa. Đây là witness cho một job, không phải cận |
| no-grant | Ép d_ready thấp trong bản sao fabric. Trượt cấp cạnh kế trên trace từ reset |
| stuck-credit | Giữ reader ở CREDIT. Trượt hạng giảm và thứ tự tăng |
| stuck-read | Giữ READ_WORDS sau response cuối. Có thể thoát bằng fatal nên điều kiện tiến triển đơn thuần không bắt được. Assertion riêng đòi ISSUE ở bước kế đã bắt được |

Chạy từ gốc dự án. Lệnh đầu kiểm archive ngoại tuyến. Lệnh thứ hai tạo thư mục mới, chạy lại tám tác vụ và tự kiểm. Ba ca âm phải trả 2, có VCD và đúng assertion. Không chấp nhận lỗi build hay timeout.

```sh
python3 -B research/compact-bounds/run.py
python3 -B research/compact-bounds/run.py --run "$PWD/build/bounds-$(date +%Y%m%d-%H%M%S)"
```

Một lần thử reach bằng SMTBMC hết thời gian ở bước 38. Kết quả dùng ở đây là lần chạy BTORMC trên cùng kích thích. Các script yêu cầu OSS CAD Suite có read_slang, ABC, Yices, Bitwuzla và BTORMC. [Runner](run.py) kiểm hash nguồn, cấu hình, các vị trí trượt và nguồn SBY đã sao chép. Thay đổi mô hình cần chạy lại và rà kết luận.
