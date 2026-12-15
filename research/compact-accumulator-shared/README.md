# Compact V4: dùng chung đường chọn đọc bộ tích lũy C

**Nghiên cứu, chưa chọn vào thiết kế.** Hai ứng viên đều lưu C signed23, cộng signed24 và mở rộng dấu về INT32 trước FIFO. Đối chứng **dual** đọc theo hai chỉ số cho cộng dồn và PACK; **shared** chọn một chỉ số cho cả bốn lane: `PACK → pack_ctx`, pha khác `→ p1_tag.ctx`. Việc chọn theo pha tránh thêm độ trễ pipeline trong RTL, nhưng không tự bảo đảm timing hoặc tương đương mọi trạng thái. Không đổi giao diện, FIFO, đường ghi hoặc lịch xử lý. Đây là dùng chung logic chọn dữ liệu trong bank C, **không** phải thêm cổng cho SRAM operand.

| Nguồn | SHA-256 của `r4_core.sv` |
|---|---|
| Core chuẩn [508ccd28][base] | `81379e0fa3f1045d7e8af2fb5ce3aa39a1cddca241f4c8f22191fee4540f9500` |
| R23-dual | `645daf32a320ac31d11d388a7049176d922a0315115e274dcbb9a5447a68769c` |
| R23-shared | `1074658ef56503b132f2f2fd08a37d360753b3331087deef86430d8fabbdf34b` |

Hai patch đi từ core chuẩn → dual → shared, chỉ dùng trong thí nghiệm. Dual tách hai dây cho mở rộng dấu tại PACK; không đồng nhất SHA với bản `c7c67b29…` của [thử nghiệm Narrow23][narrow]. Không dùng lại executable hoặc số đo của bản đó. Cận toán học cho tổng tiền tố sau khi clear đúng context và cộng đúng p≤128 tích INT8 là [−16.256p,+16.384p]; signed22 thiếu đúng một đơn vị ở +2.097.152, còn signed23 chứa cả hai cận. Cận này không chứng minh mọi trạng thái khởi tạo hoặc lỗi.

## Đối chứng chức năng: dual ↔ shared

Cùng A_ONLY=RETAIN_A=DMA_E1=1, TK64, hai model SRAM, cùng ảnh và firmware polling RV32I sinh từ mã dự án (không phải ELF SDK), cùng Verilator hai trạng thái với một seed 73. Host đưa ảnh 16 KiB và CRC vào qua chân RTL mô phỏng, không khởi tạo SRAM bằng hierarchy. Chỉ đổi file core trong filelist tạm.

| Ca | M×N×K | Cạnh launch→complete (mỗi nhánh) | Issue/commit (mỗi loại) | Word C | Cạnh hold native output |
|---|---:|---:|---:|---:|---:|
| Cực đại | 1×1×128 | 347 | 32 | 1 | 0 |
| Cực tiểu | 1×1×128 | 347 | 32 | 1 | 0 |
| Hai chunk, đuôi, dùng lại A | 7×16×73 | 2665 | 608 | 112 | 220 |
| Tiền tố đổi dấu, đuôi M/N | 3×5×128 | 1373 | 192 | 15 | 28 |
| Nhiều panel, đuôi K/N | 16×25×65 | 15460 | 1768 | 400 | 784 |
| **Mỗi nhánh** | **5 job** | **20192** | **2632** | **529** | **1032** |

Đối chiếu 10.528 delta K4 **và** 10.528 tổng tiền tố với oracle signed độc lập theo tọa độ, trên cùng 9.472 lane-slot sống + 1.056 lane-slot đệm. Hai cực là +2.097.152 và −2.080.768. Kiểm tag, thứ tự và khoảng cách issue→commit hai cạnh; 2.156 commit ở ISSUE, 476 ở RETIRE, không commit tại PACK trong mẫu đã chạy. Đối chiếu thứ tự native C/data/keep/last, địa chỉ/dữ liệu DMA chấp nhận ghi C và 5 gói EXIT/VALUE/seen qua chân. Không thu riêng mask DMA, dữ liệu trả về A/B hoặc readback từng word C. Giữ ổn định data/keep/last qua 1.032 cạnh hold tự nhiên, gồm 868 PACK và 164 cạnh khi FIFO còn gói ở các pha khác. Log sự kiện đã lọc trùng từng byte; không tuyên bố trùng mọi bit ở mọi cạnh.

Cửa sổ lấy mẫu cạnh lên gồm launch, không gồm complete. Hai monitor cùng cạnh lên có chỉ số event lớn hơn phase đúng một; checker kiểm offset, không coi đây là bảo đảm của mọi simulator. Ba ca cực đại→cực tiểu→đuôi chạy cùng DUT **có reset chân và nạp lại giữa các job**. Hai ca khác dùng tiến trình riêng. Không có giảm số chu kỳ ở năm cặp. Không thử reset giữa job, job nối tiếp không reset, phục hồi sau lỗi, nhiều seed, bốn trạng thái, mọi tham số hoặc tương đương toàn hệ thống.

## Màn lọc ánh xạ và setup độc lập: chuẩn → dual → shared

[`ppa-summary.json`](ppa-summary.json) là số liệu dẫn xuất cho **đúng ba SHA nêu trên**, từ so sánh riêng top `r4_core`, A_ONLY=RETAIN_A=1, một SRAM22 chỉ có khai báo chân. Không trộn với runtime toàn SoC và không tính kết quả Narrow23 `c7…` vào đây.

| Phép đo trong phạm vi core | Chuẩn | Dual | Shared |
|---|---:|---:|---:|
| XC7 logic LUT1–6 | 6848 | 6163 | 5379 |
| XC7 FF | 3220 | 2644 | 2644 |
| XC7 DSP48E1 / RAM32M | 21 / 13 | 21 / 13 | 21 / 13 |
| XC7 MUXF7 / MUXF8 | 6 / 2 | 45 / 21 | 53 / 25 |
| ASIC diện tích standard cell (µm², không có SRAM) | 387468.265 | 340437.123 | 325634.547 |
| ASIC worst setup slack (ns) | −49.0387 | −39.8551 | −26.4231 |
| ASIC feedback bank C→bank C (ns) | −16.3723 | −9.8689 | −10.0389 |
| ASIC Dot4 sums→bank C (ns) | −15.0167 | −8.6612 | −8.3132 |

XC7 là tổng hợp phẳng bằng Yosys+Slang, không chèn I/O pad hoặc clock buffer, không place/route hay thử trên FPGA; macro opaque chưa được thay bằng BRAM. Số logic LUT không gồm RAM32M hoặc MUXF; không cộng chúng thành một số utilization. ASIC là standard-cell SKY130 9T SS 1,62 V/125 °C và OpenSTA với clock lý tưởng 12 ns, rst_n=1, giả định I/O, chưa placement, CTS, dây hay ký sinh; cả 47 chân vào và 32 chân ra của macro SRAM không có cung timing. Endpoint tệ nhất thay đổi giữa các nhánh. Cả ba **đều không đạt** màn lọc setup. Shared cải thiện worst slack tổng thể nhưng feedback bank C **xấu hơn dual 0,1700 ns**. Không suy ra Fmax, hold closure, diện tích die, tiêu thụ điện hay điều kiện tape-out. Số liệu PPA là bản tóm tắt, không phân phối Liberty, macro declaration riêng, báo cáo thô, netlist hoặc bộ tái lập STA đầy đủ.

## Tái lập riêng mô phỏng

Cần Python ≥3.10, GNU patch, Verilator hỗ trợ `--binary --timing`, C++/make, `sha256sum` và checkout sạch đúng [mốc nguồn][base]. Đặt `REPO` là đường dẫn của checkout, dùng đường dẫn mốc, thư mục nghiên cứu và output không có khoảng trắng để Verilator đọc filelist. Từ thư mục này (Bash):

```sh
set -o pipefail
sha256sum -c SHA256SUMS
d=$(mktemp -d)
python3 -B run.py "$REPO" "$d/out"
python3 -B verify.py "$d/out" | diff -u evidence.jsonl -
python3 -B phase_check.py "$d/out" | diff -u phase-evidence.txt -
```

`run.py "$REPO" "$d/prep" --prepare-only` kiểm 35+38 SHA đầu vào, hai patch (không cho fuzz), hai file tích hợp sinh ra, testbench và năm ảnh mà không gọi mô phỏng. `tool.txt` ghi bản Verilator đã dùng. `verify.py` và `phase_check.py` cần các trace tạo từ lần chạy đầy đủ; không thể kiểm lại từng giao dịch chỉ từ số liệu công bố. Bản phân phối không chứa trace/log thô, firmware, binary, model hoặc RTL sản phẩm. Biến thể nghiên cứu được dựng trong thư mục mới, không sửa checkout và không đổi filelist sản phẩm.

[base]: https://github.com/hoafff/da20261-gemm-reuse/commit/508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb
[narrow]: https://github.com/hoafff/da20261-gemm-reuse/tree/5028635/research/compact-narrow23
