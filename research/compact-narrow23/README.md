# Compact V4: thử thu hẹp bộ tích lũy C xuống 23 bit

**Thử nghiệm RTL, chưa chọn vào thiết kế.** Mốc nguồn [main1 508ccd28][1]; giao diện kết quả 32 bit, FIFO 37 bit, DMA và SDK không đổi. Không đo STA, Fmax, diện tích hay điện năng. Phụ lục này chỉ mô tả bản thử core SHA-256 `c7c67b29bd86b1eee36dd7a1cfab64b2751659f1623687175e2d2f99bd9f7101`, không nhập kết quả từ biến thể khác.

## Giới hạn số học

Một tích signed INT8 nằm trong [−16.256,+16.384]. Với context đúng đã clear và đã cộng đúng p≤128 phần tử K [theo SPEC][2], mọi tổng tiền tố nằm trong [−16.256p,+16.384p]. Hai cực đại về độ lớn ở p=128 là −2.080.768 và +2.097.152. Trường hợp dương là 128 lần (−128)×(−128), vượt số dương lớn nhất của signed22 (+2.097.151) đúng một đơn vị. Signed23 chứa hai cận. Lập luận không áp dụng cho trạng thái tùy ý, truy cập sai owner, cộng lặp hoặc tổng phần mềm qua nhiều descriptor.

Bản thử lưu 23 bit, cộng có dấu trên 24 bit, kiểm tràn bằng so sánh bit 23 với bit 22; PACK mở rộng dấu thêm chín bit trước FIFO. Bản chuẩn [core Compact][3] SHA-256 `81379e0fa3f1045d7e8af2fb5ce3aa39a1cddca241f4c8f22191fee4540f9500`. Chênh lệch khai báo lưu trữ là 16×4×(32−23)=576 bit, không phải số FF hay diện tích đã giảm. `narrow23.patch` chỉ lưu khác biệt cho bản thử; không thuộc filelist sản phẩm.

## Đối chứng mô phỏng

Cùng cấu hình A_ONLY=RETAIN_A=DMA_E1=1, TK64, hai model SRAM, công cụ [tool.txt](tool.txt), Verilator hai trạng thái một seed 73, cùng ảnh/firmware/host trong từng cặp. Ảnh tin cậy 16 KiB với CRC được nạp qua chân; chỉ nạp mảng host từ file. Firmware polling RV32I từ bộ sinh ảnh, không phải ELF SDK. Bản dựng kiểm 35+38 SHA và hai file tích hợp sinh ra; nhánh thử thay đúng file core trong filelist tạm.

| Ca | M×N×K | Cạnh launch→complete (mỗi nhánh) | Issue và commit (mỗi loại) | Word C | Cạnh hold native output |
|---|---:|---:|---:|---:|---:|
| Cực đại | 1×1×128 | 347 | 32 | 1 | 0 |
| Cực tiểu | 1×1×128 | 347 | 32 | 1 | 0 |
| Đuôi và dùng lại A | 7×16×73 | 2665 | 608 | 112 | 220 |
| Tiền tố đổi dấu, đuôi M/N | 3×5×128 | 1373 | 192 | 15 | 28 |
| Nhiều panel, đuôi K/N | 16×25×65 | 15460 | 1768 | 400 | 784 |
| **Mỗi nhánh** | **5 job** | **20192** | **2632** | **529** | **1032** |

Chấm độc lập theo tọa độ panel, chunk, K4 và context: 10.528 delta group **và** 10.528 tổng tiền tố trên cùng 10.528 lane-slot mỗi nhánh (9472 lane-slot hợp lệ, 1056 đệm), đúng thứ tự và cách issue→commit hai cạnh. So thứ tự native C/keep/last, địa chỉ/dữ liệu **được ghi nhận tại cạnh DMA chấp nhận ghi C**, và 5 gói EXIT/VALUE/seen qua chân. Không thu riêng mask ghi DMA, dữ liệu trả về A/B hoặc readback từng word C. Sự kiện chọn lọc của hai nhánh trùng từng byte; khi so mẫu phase chỉ bắt buộc dữ liệu có hiệu lực, không tuyên bố trùng mọi bit ở mọi cạnh. Số cạnh hold tự nhiên là 1032 trên mỗi nhánh (không phải 1032 ca lỗi); kiểm ổn định payload/keep/last trong các đoạn quan sát.

Cửa sổ lấy mẫu cạnh lên gồm launch, không gồm complete. Hai monitor cùng cạnh lên chia sẻ bộ đếm; độ lệch event so với phase quan sát được là +1 trong các trace này và được kiểm nhất quán, không coi đó là bảo đảm thứ tự của mọi simulator. Ba ca cực đại→cực tiểu→đuôi chạy trên cùng một DUT **có reset chân và nạp lại mỗi lần**. Hai ca còn lại dùng tiến trình riêng. Không thử reset giữa job, phục hồi lỗi, giữ trạng thái qua nhiều job không reset, mọi seed, mô hình bốn trạng thái, tương đương toàn thiết kế, timing hay chip. Không có cải thiện số chu kỳ ở năm cặp này.

## Tái lập

Cần Python ≥3.10, Verilator hỗ trợ `--binary --timing`, C++/make, `sha256sum` và checkout sạch đúng [mốc nguồn][1]. Model và bộ sinh ảnh đã có trong checkout ghi nhận. Từ thư mục này, đặt `REPO` là đường dẫn checkout:

```sh
sha256sum -c SHA256SUMS
d=$(mktemp -d)
python3 -B run.py "$REPO" "$d/out"
printf '%s  %s\n' c7c67b29bd86b1eee36dd7a1cfab64b2751659f1623687175e2d2f99bd9f7101 "$d/out/r4_core_narrow23.sv" | sha256sum -c -
python3 -B verify.py "$d/out" | diff -u evidence.jsonl -
```

`run.py --fixtures-only` chỉ lắp ảnh thử và kiểm các hash nguồn; không tạo trace. Tập chạy dùng `demo0.mem` sinh từ `demo0.bin` đã cập nhật; không lấy `.hex` ban đầu của ca đổi toán hạng làm ảnh chạy. Bản phân phối giữ patch, harness và số liệu dẫn xuất với hash. Không phân phối raw trace, log thô, executable, firmware hay model; `verify.py` cần dữ liệu thu từ lệnh chạy đầy đủ. Kết quả khác phiên bản công cụ cần kiểm lại, không được tự cập nhật hit/chu kỳ.

[1]: https://github.com/hoafff/da20261-gemm-reuse/commit/508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb
[2]: https://github.com/hoafff/da20261-gemm-reuse/blob/508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb/SPEC.md#compact-strip
[3]: https://github.com/hoafff/da20261-gemm-reuse/blob/508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb/front-end/rtl/compact/r4_core.sv
