# Compact V4 · Lịch A/B trên phần Optdigits chưa dùng ở smoke

So cùng lõi **D** với `SAMEGROUP_AB=0` và `=1`; giữ nguyên RTL của phần còn lại, firmware rowwise, menu IP cho cả hai FC, trọng số và **FC2 N=10**. Không ghép padding. Số đo thuộc mô phỏng RTL với hai model SRAM chức năng và ảnh RAM nạp lúc reset; không dùng thời gian silicon. [Nghiên cứu D](../compact-samegroup-ab-history/) · [smoke ứng dụng 32 ảnh](../compact-samegroup-optdigits/) · [đề cương khóa trước khi đo](preregister.md)

## Kết quả trên 1.765 ảnh chưa dùng

ID UCI **32–1796** theo chỉ số từ 0, **không** cộng 32 ảnh smoke. Hai lịch chạy cùng các ID, không phải hai mẫu độc lập. Có **1.821 cặp đối chứng, 3.642 lượt boot**. Mỗi nhánh kiểm năm tensor ở mọi lượt và toàn bộ nhãn do firmware xuất: 1.765 lượt dự đoán mỗi lịch, 3.530 lượt theo hai lịch nhưng 1.765 ảnh khác nhau. Đây là số nhãn đúng theo oracle, không phải đánh giá accuracy.

| Lịch | Chu kỳ marker 1→6, tắt → bật | Giảm theo tổng | Trung vị / ca giảm ít nhất |
|---|---:|---:|---:|
| M=1, 1.765 lô | 8.397.819 → 8.014.814 | 383.005 / 4,56077% | 217 / 217 chu kỳ |
| M tối đa 32, 56 lô | 3.826.818 → 3.650.651 | 176.167 / 4,60349% | 3.193 / 552 chu kỳ |
| Lô đuôi M=5, đã tính trong dòng trên | 12.455 → 11.903 | 552 / 4,43196% | 552 / 552 chu kỳ |

Mỗi lô M=1 giảm đúng 217 chu kỳ; mỗi lô đủ M=32 giảm đúng 3.193 chu kỳ. Không có cặp hòa hay chậm hơn. Không thay chu kỳ tiền xử lý, activation, ghi nhãn hay số P0 nhận theo A/B/C trong mọi cặp. Tổng chu kỳ marker theo lớp: M=1, FC1 **3.852.995→3.505.290**, FC2 **1.800.300→1.765.000**; M tối đa 32, FC1 **862.599→721.736**, FC2 **265.838→230.534**. [Bảng số](summary.json) giữ cả chu kỳ launch→complete, bảng P0, trung vị và cực trị theo cặp. `p0` chỉ đếm giao dịch được SRAM nhận, không gọi là toàn bộ retire.

Ranh giới đo giữ nguyên marker 1→6 như [mốc ứng dụng](../../evidence/compact/dispatch/README.md); không tính boot, host I/O, gom lô, chuẩn bị weight, hoặc chạy trên chip. Giữ cùng seed, cách nạp ảnh, SDK, mô hình và cấu hình GEMM như smoke; lần này dùng các ID 32–1796 chưa có trong smoke D. Không suy các hình dạng khác, công suất, timing/layout hoặc kết quả trên silicon. Thử bật/tắt **lịch chồng A/B**, không đo thêm tác dụng riêng của FF history so với C.

## Dữ liệu và cách kiểm lại

[`validated.jsonl.gz`](validated.jsonl.gz) gồm bản ghi từng cặp: ID, số ảnh, hash ảnh/gold, chu kỳ từng marker và theo lớp cho cả hai nhánh. Không chứa ảnh, gold, chương trình nhị phân, model hay log thô. [Provenance](provenance.json) ghi lịch, firmware hash, seed, và ba hash executable; bản tham chiếu và D tắt đã cùng SHA từ smoke và được kiểm lại trên đĩa trước/sau lần chạy này. **Chỉ chạy hai executable đã giữ**, không dựng lại bản tham chiếu hay biên dịch lại D; nguyên Verilator 5.055 devel rev v5.054-621-gdca5d296d (mod).

~~~sh
sha256sum -c SHA256SUMS
python3 -B verify.py
~~~

Replay thực thi cần thư mục lần chạy **smoke** đủ cây nguồn đã khóa, manifest, kết quả đối chứng, và chính hai executable gốc cùng executable tham chiếu để so hash. Cần thêm đúng archive repo `evidence/compact/dispatch/runs.tar.gz` (lấy firmware gốc từ đó, kiểm SHA riêng) và thư mục kết quả mới chưa tồn tại. Hai executable gốc và executable tham chiếu phải được giữ riêng từ lần chạy trước; **cả gói smoke lẫn gói này đều không công bố các tệp thực thi đó**. Bản build ở máy khác có thể không trùng hash executable; runner sẽ từ chối thay vì âm thầm dùng bản khác.

~~~sh
python3 -B run.py "$SMOKE" "$DISPATCH_ARCHIVE" "$FRESH_OUTPUT"
python3 -B verify.py "$FRESH_OUTPUT"
~~~

`--prepare-only` kiểm khóa phiên bản, đọc dữ liệu và dựng các ảnh/gold dự kiến mà không mô phỏng. Nếu không còn executable chính xác, có thể kiểm bảng số offline, không chứng nhận đã replay.

