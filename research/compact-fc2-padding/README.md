# FC2: thêm hai cột 0 có giảm chu kỳ trên Compact không?

**Có, trong phép đo riêng một lệnh GEMM.** Cùng RTL và giao thức, B theo hàng có 12 cột thay vì 10 giúp reader lấy các word căn hàng dù phải tính và ghi thêm hai đầu ra mỗi hàng. Ở M=8 và 32, tổng giao dịch DMA qua P0 **không giảm**, nhưng thời gian vẫn giảm. Đây là đối chứng không thêm phần cứng cho các đề xuất cải tiến bộ đệm. Không phải kết quả chạy trọn ứng dụng hay đo trên silicon.

## Phép đo

Đầu vào nguồn [508ccd2](https://github.com/hoafff/da20261-gemm-reuse/tree/508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb), [monitor](../compact-phase-baseline/phase.svh) của mốc `bf4a182`. Giữ nguyên `r4_standalone`, `A_ONLY=RETAIN_A=DMA_E1=1`, TK64, 4 Dot4, SRAM toán hạng 512 B 1RW, RAM hệ thống 16 KiB, cả hai model SRAM, firmware polling sinh bằng [image.py](../../front-end/standalone/image.py) và testbench qua chân. Không thêm cổng hay đổi ABI. Cùng trình sinh **không có nghĩa** cùng binary: N ghi vào thanh ghi khác và số lệnh đọc C sau khi hoàn thành khác.

Mỗi ô là **N=10 → N=12**. M là số hàng thực, K=32. Đếm cạnh `complete − launch`, gồm launch và không gồm complete. Cột P0 là lượt DMA đọc A/B và ghi C, không gồm MCU, không phải số byte hữu ích. Cột B native đếm beat vào core, khác P0. [Bảng có hash và từng pha](summary.csv).

| M | Chu kỳ job | Mức giảm | LOAD_B | P0: A / B / C | B native | Mã thử (byte) |
|---:|---:|---:|---:|---|---:|---:|
| 1 | 555 → 371 | 33,15% | 398 → 200 | 8/112/10 → 8/96/12 | 80 → 96 | 176 → 192 |
| 8 | 1.100 → 982 | 10,73% | 398 → 200 | 64/112/80 → 64/96/96 | 80 → 96 | 736 → 864 |
| 32 | 4.340 → 3.868 | 10,88% | 1.592 → 800 | 256/448/320 → 256/384/384 | 320 → 384 | 2.656 → 3.168 |

**Vì sao?** [Reader](../../front-end/rtl/compact/r4_reader.sv) có đường lấy trọn word khi địa chỉ và lane đều căn 4 và hàng còn ít nhất 4 byte. Với bước hàng 10 byte, 16 hàng bắt đầu ở độ lệch 0 và 16 hàng ở độ lệch 2. Trong panel 8 cột đầu, số word giao với mỗi hàng lần lượt là 2 và 3: tổng 80. Panel cuối 2 cột cần thêm 32 word. Với bước 12 byte, cả 32 hàng đều căn word: hai panel cần 64+32. Đây là phân tích địa chỉ cho B căn tại 0x2000, không phải định luật cho mọi K, N hay cách đặt dữ liệu.

- Ở M=1, LOAD_B của hai panel lần lượt 307+91 → 131+69. Giảm 198 cạnh, bù lại ISSUE thêm 8, PACK thêm 2, WAIT_LAST thêm 4, còn giảm 184. LOAD_B tính cả chờ, không đồng nhất với số lượt đọc. EXIT của chương trình thử ở chỉ số 644 → 464, chỉ giảm 180, không phải 184.
- M=8: 16 lượt đọc B tránh được bù đúng 16 lượt ghi C tăng thêm. P0 vẫn 256 lượt; M=32 vẫn 1.024. Không dùng lưu lượng hoặc số chu kỳ thay cho năng lượng. Không coi phép nhân với cột đệm là công việc hữu ích.
- Nếu có phân bố thật với số job từng M là `w_M`, mức giảm là `1 − Σ(w_M × T12_M) / Σ(w_M × T10_M)`. Không lấy trung bình ba tỷ lệ hoặc gán trọng số theo số seed. Chưa có phân bố triển khai hay số đo chi phí gom lô trong phép thử này.

## Đầu vào và tiêu chí bác bỏ

B lấy từ `w2` 32×10 INT8 của [mô hình](../../software/apps/optdigits_mlp/model.json), SHA-256 của riêng W2 theo hàng là `eef8d70d4930027050f9e57f61ec23fbac68c178abb114f9303abf09724a6c59`. Nhánh đệm nối hai byte 0 **vào cuối từng hàng**. Hai cách tạo A:

1. `signed`: M=1, phần tử j từ 0 đến 31 là `((29j+127) mod 256)−128`. Đây là vector có cả số âm, **không phải** H sau ReLU. Seed 17 và 73 thay đổi khởi tạo mô phỏng, không đổi A. Mười kết quả có dấu là −54017, −16974, 10465, 5339, 31416, −5943, −33417, 6896, −31307, 15470. Nhánh đệm còn hai số 0.
2. `uci`: dùng các tiền tố 1, 8 và 32 ảnh đầu của [Optdigits](../../software/apps/optdigits_mlp/data/README.md), tập kiểm tra độc lập theo người viết. Seed 73. **Trên host**, đếm pixel trong từng ô 4×4 trên bitmap 32×32 của `optdigits-orig.windep.Z`, đối chiếu cả 64 phần tử với `optdigits.tes`. Tính `H = clamp((features × W1 + b1 + 32) // 64, 0, 127)` bằng số nguyên, nạp H làm A của FC2. Các tiền tố chồng lấn; chỉ có 32 ảnh phân biệt, không phải 41 thử nghiệm độc lập.

Mỗi ca khởi động riêng bằng ảnh 16 KiB và CRC. A tại 0x1000, B tại 0x2000, C tại 0x3000 khởi tạo byte 0xCC. Kiểm thứ tự và địa chỉ đọc P0, write C theo thứ tự panel và từng giá trị INT32 có dấu bằng tích vô hướng từ byte ảnh, đủ cả hai cột đệm 0. Bác bỏ ca nếu mất hoặc lặp giao dịch, sai số beat, commit không đúng hai cạnh sau issue, hoặc gói 65 bit sai. Gói trả XOR **không đủ** phát hiện thiếu hai cột 0. Hash `useful_c_sha256` dùng đúng 10 cột đầu mỗi hàng theo thứ tự hàng, INT32 little-endian. Trên cùng M, hai phiên bản phải trùng hash. Một lượt dựng mới khớp từng ảnh truyền, bản ghi pha và gói chân của cả 10 lượt ban đầu.

**Chi phí và giới hạn:** thêm 64 B cho W2, 8×M B cho C và 16×M B cho mã thử đọc kết quả được trải lệnh. Riêng M=1: +64 B, +8 B, +16 B. Footprint theo vùng khác kích thước ảnh truyền cố định. Trong [ứng dụng thật](../../software/apps/optdigits_mlp/README.md), W2 ở 0x3000, bias1 bắt đầu 0x3140. Mở rộng W2 tại chỗ sẽ đè **64 B đầu của bias1**. Phải bố trí lại bộ nhớ, đổi bước hàng C và chỉ xét 10 cột thật khi cộng bias/chọn lớp. Không suy từ đây ra cải thiện độ chính xác, lợi thế so với CPU Dot4 hoặc giảm thời gian tới nhãn. Cần đo độc lập cả chi phí chuẩn bị weight, driver, phần mềm và phương án [FC2 trên CPU](../../evidence/compact/layer-dispatch/README.md).

## Tái lập

Từ gốc repo, Python ≥3.10 và `gzip`. Lệnh mặc định tính lại đầu vào và chấm [vết nén](traces.txt.gz), **không** chạy RTL. Mỗi khối mở bằng `@@ tên-ca`, tiếp theo là RESULT_AT, PIN_BITS và BOOT_PASS rồi toàn bộ vết số do monitor ghi. Trường `phase_sha256` tính từ START đến hết dòng EXIT, gồm LF cuối. Không cần mạng hoặc tải mô hình mới.

```bash
d=research/compact-fc2-padding
(cd "$d" && sha256sum -c SHA256SUMS)
python3 -B "$d/study.py" .
```

Để **dựng lại và chạy thật trong mô phỏng**, cần các [công cụ của mốc pha](../compact-phase-baseline/README.md), cùng bộ nguồn đã ghim và một thư mục kết quả mới, ngoài cây mã. Runner gọi bộ dựng mốc pha, kể cả sáu ca nền riêng, rồi dùng cùng một executable cho 10 lượt thử FC2. Sáu ca nền không cộng vào kết quả FC2. So vết sau giải nén vì phiên bản bộ nén có thể khác nhau.

```bash
out=$(mktemp -d)/study
python3 -B "$d/study.py" . --run "$out"
diff -u "$d/tool.txt" "$out/tool.txt"
diff -u "$d/summary.csv" "$out/summary.csv"
cmp <(gzip -dc "$d/traces.txt.gz") <(gzip -dc "$out/traces.txt.gz")
```
