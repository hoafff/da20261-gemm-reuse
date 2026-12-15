# Kết quả SoC GEMM INT8 cho đối tác

Đồ án của **hoaf** (tài khoản GitHub `hoafff`). [Hồ sơ tác giả](https://github.com/hoafff)

## Kết luận nghiên cứu trên A1-Compact

Với SRAM 512 B một cổng, số lần nạp A tránh được phụ thuộc kích thước dải và số panel cột. Trên Optdigits M tối đa 32, reader nhanh bỏ 100.632 lượt đọc A và tiết kiệm 206.044 chu kỳ. Mức giảm là **4,90%** với firmware tham chiếu hoặc **5,02%** với rowwise. Các số liệu này đo hiệu ứng giữ A. So với chia đôi, cách xếp liền hai đoạn có thêm cơ hội giữ A ở 6.528 trong 131.072 hình dạng. Optdigits và hai trace VWW đã phân tích đều nằm ngoài miền đó. [Từ đầu bài đến đối chứng RTL](luan-diem-compact.md) · [SPEC](../SPEC.md) · [vPlan](verification-plan.md)

**Độ đúng khi có tranh chấp và lỗi.** Trên 352 hình dạng, mỗi hình dạng chạy thường và có giữ ghi cuối panel, MCU đọc lại đúng toàn bộ 143.000 word kết quả. Với 8 kịch bản lỗi, ngắt, reset và chạy lại, phần mềm phải bỏ toàn bộ C cũ. Số panel đã hoàn tất không đủ xác định word nào đã đổi. Độ phủ và các điều kiện chưa kiểm ghi trong [vPlan §3](verification-plan.md) và [sổ bằng chứng](../evidence/compact/rtl-study/README.md).

**Phần lợi riêng và điều kiện bàn giao.** Trên [UCI Fourier K=76](luan-diem-compact.md#uci-fourier), lô 6 giảm 6,38% polling và 6,15% IRQ so với chia đôi, lô 32 hòa. Decoder đã sửa có trong Compact. [Chứng minh tiến triển](../research/compact-bounds/README.md) loại vòng chờ tới complete hoặc first fatal kể cả tắt WD. Tính đúng mọi job, rà ISA, reset và coverage còn mở. [Truy vết](vplan/compact-traceability.csv)

## Đối chứng lịch sử với reader cũ

Trên 1.797 ảnh Optdigits với lô tối đa 32 ảnh, giữ A qua các panel cột giảm **706.399 chu kỳ (12,94%)** từ bitmap trong RAM đến nhãn trong RAM. Reload dùng 5.458.606 chu kỳ và Retain dùng 4.752.207. Hai profile dùng cùng ELF, ảnh RAM đầu vào của từng lô, lịch TK64, DMA E1 và SRAM toán hạng 512 B. Chỉ tham số `RETAIN_A` đổi. Base dùng TK32/E2 và lưu cả A lẫn B trong SRAM. [Đặc tả profile](../SPEC.md) · [Bản ghi M=32](../evidence/standalone/ocr/m32/summary.json)

## Chu kỳ từ bitmap trong RAM đến nhãn trong RAM

M là số ảnh tối đa mỗi lô. Mỗi ô là **tổng chu kỳ RTL trên cả 1.797 ảnh**. Mỗi lô khởi động riêng với bitmap chữ số đã phân đoạn, trọng số và firmware trong RAM. Testbench lấy hiệu hai lần ghi marker 1 và 6 tại `0x0F90`, bao trọn trích đặc trưng, FC1, activation, FC2 và ghi nhãn. Ba đường IP đều cấu hình hai job và chờ bằng polling. Boot, truyền từ host, chờ gom lô và xuất nhãn ra host nằm ngoài cửa sổ đo. Số liệu có đơn vị chu kỳ mô phỏng. Tần số vận hành trên phần cứng chưa được đo. [Firmware và marker](../software/apps/optdigits_mlp/mlp.c#L110) · [Testbench và bộ đếm](../front-end/dv/tb/tb_mlp.sv#L62) · [CSV theo giai đoạn và hash ELF](../evidence/standalone/ocr/cycles.csv) · [Đối chiếu sau khi chuyển cây thư mục](../evidence/relocation-check.json)

| M tối đa | CPU scalar | CPU Dot4 xếp sẵn | CPU Dot4 xếp lúc chạy | IP Base | IP Reload | IP Retain |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 67.813.334 | **12.142.274** | 38.108.924 | 15.673.379 | 13.905.131 | 13.186.331 |
| 2 | 67.578.058 | 9.791.310 | 22.781.860 | 9.927.077 | 9.031.685 | **8.313.783** |
| 3 | 67.499.458 | 10.403.976 | 19.059.526 | 8.204.448 | 7.608.443 | **6.899.227** |
| 32 | 67.357.454 | 9.518.542 | 10.342.192 | 5.680.744 | 5.458.606 | **4.752.207** |

Cả 24 cấu hình khớp oracle theo từng byte ở năm vùng dữ liệu và đạt 1.733/1.797 nhãn đúng (96,44%) so với nhãn UCI. Ở `cpu_dot4`, host đã đặt bản trọng số chuyển vị vào RAM trước marker. Ở `cpu_dot4_pack`, MCU tự chuyển vị trong hai lời gọi FC, tổng cộng 592 lần ghi word mỗi lô. [Cách dựng từng mode](../software/apps/optdigits_mlp/README.md) · [Oracle số nguyên](../front-end/dv/env/scoreboard.py) · [Kiểm số lần ghi khi chuyển vị](../front-end/dv/tb/tb_mlp.sv#L86)

### Ngưỡng lô trong các M đã thử

Trong tập **M ∈ {1, 2, 3, 32}**, CPU Dot4 xếp sẵn ít chu kỳ nhất ở M=1. Reload và Retain lần đầu dùng ít chu kỳ hơn CPU này ở **M=2**. Ở M=2, Base còn dùng nhiều hơn CPU này 135.767 chu kỳ. **M=3** là cỡ lô đầu tiên trong bảng mà Base dùng ít chu kỳ hơn CPU Dot4 xếp sẵn. Retain ít chu kỳ nhất ở M=2, 3 và 32. Tỉ số `T_CPU Dot4 xếp sẵn / T_Retain` theo thứ tự bốn M là 0,921×, 1,178×, 1,508× và 2,003×. Bảng đối chứng công bố bốn cỡ lô. Chi phí chuyển CPU/IP theo M còn chưa đo. [24 dòng chu kỳ](../evidence/standalone/ocr/cycles.csv)

**Ở M=32, lấy Base làm mốc.** CPU Dot4 xếp sẵn dùng 9.518.542 chu kỳ, Base dùng 5.680.744. Base tiết kiệm 3.837.798 chu kỳ (40,32%) so với CPU này, tương ứng tỉ số CPU/Base **1,676×**. Nếu trọng số được xếp lúc chạy, CPU Dot4/Base là 1,821×. Với CPU scalar, CPU/Base là 11,857×. [CSV của sáu đường](../evidence/standalone/ocr/cycles.csv)

**Vì sao CPU Dot4 xếp sẵn tăng chu kỳ ở M=3?** Hàm `packed_fc` nhân từng khối 2 hàng × 2 cột, dùng lại mỗi cặp word trọng số cho hai hàng. Nhánh đuôi xử lý một hàng × hai cột. Ở M=2 chỉ lô cuối một ảnh đi qua nhánh đuôi. Ở M=3, cả 599 lô đều đủ ba ảnh, nên ở *mỗi lớp của mỗi lô* có một cặp hàng và một hàng đuôi. Số đo theo pha phù hợp với cơ chế này. Từ M=2 sang M=3, FC1 tăng 553.620 chu kỳ, FC2 tăng 67.446, ba pha còn lại giảm 8.400. Tổng tăng 612.666 chu kỳ. Marker đo cả lớp nên chỉ xác định được chênh lệch ở mức lớp. [Vòng lặp và nhánh đuôi](../software/apps/optdigits_mlp/mlp.c#L48) · [Số đo từng pha](../evidence/standalone/ocr/cycles.csv)

### Chọn CPU hoặc accelerator ngay trên A1-Compact

Khi so hai mode trên cùng SoC A1-Compact, cùng ELF rowwise và cùng dữ liệu đã xếp sẵn, accelerator dùng ít chu kỳ hơn CPU Dot4 ở cả ba cỡ lô đã đo. Ở M=1, tổng trên 1.797 ảnh là 8.550.071 so với 12.036.251 chu kỳ, giảm 28,96%. Mức giảm ở M=2 và M=32 lần lượt là 39,61% và 58,61%. Cả hai mode đều khớp năm tensor. Phép đo từ bitmap đến nhãn trong RAM loại chi phí gom lô, I/O của host và chuẩn bị bản weight chuyển vị 2.368 B. [Ảnh RAM, bộ đếm, đối chứng âm và cách tái lập](../evidence/compact/dispatch/README.md)

Ở lô một ảnh, cách chọn theo từng lớp giảm thêm 3,07% tổng chu kỳ so với dùng accelerator cho cả hai lớp. FC1 vẫn dùng accelerator, FC2 dùng CPU Dot4 với 320 B W2 chuyển vị có sẵn. Khi host điền mode riêng cho lô một ảnh, M=2 tiết kiệm đúng 146 chu kỳ ở lô đuôi và M=32 có cùng số chu kỳ với toàn IP. [Phạm vi, chi phí ngoài cửa sổ và 12 lượt đo](../evidence/compact/layer-dispatch/README.md)

Khi MCU tự xếp 320 B W2T từ W2 gốc, firmware xử lý liên tiếp các ảnh đơn cần **11 ảnh cho cùng bộ trọng số trong một lần boot** để ít chu kỳ hơn toàn IP. Chuỗi 10 ảnh chậm 133 chu kỳ, chuỗi 11 ảnh nhanh 46. Nếu xếp lại trước mỗi ảnh, tổng trên tập UCI tăng 34,40%. Kết quả gồm cả chi phí MCU chuẩn bị weight. [Hai phía điểm hòa vốn và 260 lần boot](../evidence/compact/fc2-reuse/README.md)

### Hai lời gọi GEMM và giới hạn Amdahl ở M=32

Ở cả sáu đường, ba pha ngoài hai lời gọi FC dùng cùng `O = 1.175.922 + 1.380.552 + 295.109 = 2.851.583` chu kỳ (trích đặc trưng, activation, ghi nhãn). Với tổng `T` từ marker 1 đến 6, tỉ phần ngoài hai FC là `O/T`. Nếu giữ nguyên ba pha này và giả sử thời gian của **cả hai lời gọi FC** giảm về 0, cận tăng tốc Amdahl so với từng đường hiện tại là `T/O`. Hai khoảng FC ở các đường IP gồm cả driver, DMA và chờ polling. [Số đo cho từng thành phần](../evidence/standalone/ocr/cycles.csv) · [Vị trí marker quanh hai lời gọi](../software/apps/optdigits_mlp/mlp.c#L132)

| Đường ở M=32 | FC1 (chu kỳ) | FC2 (chu kỳ) | Tỉ phần ngoài hai FC | Cận tính từ số đo `T/O` |
| --- | ---: | ---: | ---: | ---: |
| CPU Dot4 xếp sẵn | 5.666.392 | 1.000.567 | 29,96% | 3,338× |
| IP Base | 2.316.863 | 512.298 | 50,20% | 1,992× |
| IP Reload | 2.131.177 | 475.846 | 52,24% | 1,914× |
| IP Retain | 1.525.755 | 374.869 | 60,01% | 1,667× |

Từ Reload sang Retain, FC1 giảm 605.422 chu kỳ và FC2 giảm 100.977. Hai lời gọi cộng lại giảm từ 2.607.023 xuống 1.900.624 chu kỳ (27,10%). Trên toàn cửa sổ, cùng mức tiết kiệm đó cho tỉ số Reload/Retain đo được là 1,149×. [Chu kỳ từng lớp ở M=32](../evidence/standalone/ocr/m32/summary.json)

**Số word DMA ở M=32.** Khi chuyển từ Reload sang Retain, FC1 đọc A từ 115.008 xuống 28.752 word (4 panel cột), FC2 từ 28.752 xuống 14.376 word (2 panel cột). Cả hai profile đều đọc B lần lượt 115.200 và 25.200 word, ghi C lần lượt 57.504 và 17.970 word. Bộ đếm lấy giao dịch được fabric chấp nhận trong từng lớp. [Counter theo profile](../evidence/standalone/ocr/m32/summary.json) · [Reader và điều kiện giữ A](../front-end/rtl/gemm/dma/reader/r4_reader.sv)

## Phạm vi kết luận nghiên cứu

- **OPEN-APP-01.** [UCI Fourier với K=76](../research/compact-digits/README.md) cho phép thử lợi ích xếp liền. Kết quả còn phụ thuộc lịch lô. [Hai trace Visual Wake Words](../evidence/compact/vww-network/README.md) cho thấy giới hạn của chính sách này.
- **OPEN-RES-01.** [Đối chứng Stream-0B](../evidence/compact/stream-reference/README.md) dùng RAM hành vi và lịch đã khóa. Chưa có đối chứng chi phí vật lý đồng nhất cho tất cả các phương án.
- **Công trình liên quan.** Buffets cho phép đọc lại phần tử còn trong buffer và hoàn trả credit khi giải phóng chỗ. OpenGeMM dùng prefetch đầu vào và đệm đầu ra để giảm thời gian chờ. Bằng chứng của đồ án là phép so chỉ đổi `RETAIN_A`, số giao dịch A/B/C và chu kỳ ứng dụng trên cùng một SoC. Việc xác lập tính mới của chính sách bộ nhớ cần một đối chứng cơ chế riêng. [Buffets §3](https://ysshao.github.io/assets/papers/Buffet_ASPLOS19_Final.pdf) · [OpenGeMM §3.3](https://arxiv.org/html/2411.09543v2#S3.SS3) · [SPEC r4.5 §A.5](../reference/r4.5/SPEC.md#a5-điều-gì-mới-có-thể-được-gọi-là-đóng-góp)

## Kiểm nhanh từ gốc repo

| Câu hỏi | Lệnh | Kết quả cần đọc |
| --- | --- | --- |
| Bản clone có đúng nguồn và khớp bộ kết quả lưu? | `make check audit` | 31 tệp tham chiếu, 23 blob MCU và 33 đơn vị RTL. Audit kiểm SHA-256 cả bảy tệp Sky130 từ APB_SPI, hình tham chiếu và gói evidence, rồi tính lại oracle cho sáu mode ở cả bốn cỡ lô. [Bằng chứng và cách đọc](../evidence/README.md) |
| Firmware thực sự đi qua MCU và DMA? | `make ocr-smoke` | Verilator chạy 32 ảnh đầu qua sáu mode. TB kiểm hai job/lô ở mỗi mode IP và số job bằng 0 ở mode CPU. [Runner](../front-end/dv/tests/ocr.py) |
| Yêu cầu DMA có được giữ qua stall? | `make formal` | Issuer E2 qua prove và 4/4 cover trong harness M=N=32, K=128. Có waveform cho RTL gốc và cho bản tiêm lỗi làm rơi `req`. [Waveform, witness và cách tái lập](../front-end/waveforms/README.md) |
| Hai RAM và bốn Dot4 có đúng cấu trúc? | `make syn` | Yosys kiểm ba profile ở RTLIL trước mapping, gồm độ rộng, chân, clock và byte enable. [Cây instance](../front-end/diagrams/README.md) · [Báo cáo cấu trúc](../evidence/standalone/syn) |
| Một block Dot4 map được vào thư viện Sky130 nào? | `make sky130-dot4` | `r4_dot4` tổ hợp dùng Liberty TT 1,8 V / 25 °C. Đối chiếu `mapped_cells`, `cell_types` và `testbench_marker` cho 260 vector ở mô phỏng zero-delay. [Kết quả mapping block](../evidence/sky130-dot4/summary.json) |

## Phạm vi vật lý

Ba profile baseline dùng hai wrapper RAM hành vi. Compact V4 dùng model chức năng của hai loại SRAM. Lần bàn giao V4 dừng ở RTL. Mục tiêu hiện hành trên `main1` là **100 MHz (10 ns)** cho layout và STA hậu route của toàn `r4_soc` A1-Compact ở SS 1,62 V / 125 °C. Chưa xác nhận đạt mục tiêu này. Các phép đo cũ giữ nguyên chu kỳ đã ghi. Còn thiếu Liberty ở đúng PVT cho một SRAM toán hạng 128×32 và master dùng cho tám bank 512×32 của RAM hệ thống. [Ràng buộc hiện hành](../back-end/constraints/README.md) · [Hợp đồng macro](../back-end/macros/README.md) · [Mục bàn giao sau route](../back-end/layout/signoff/README.md)

hoaf xác nhận nhóm có quyền đưa MCU từ `ngobinh1/AI_ACCELATOR` cùng bảy tệp Sky130 9T nguyên bản từ `binhkbb2004-hash/APB_SPI` (ba LEF, ba Liberty, một QRC) vào repo công khai này để bàn giao và báo cáo đồ án. Các thành phần bên thứ ba giữ điều khoản riêng. Với phần do mình sở hữu, hoaf giữ toàn quyền và chưa cấp giấy phép nguồn mở. [Phạm vi quyền của dự án](../LICENSE) · [Hồ sơ MCU](../vendor/mcu-8355/README.md) · [Nguồn và phạm vi của bảy tệp 9T](../back-end/tech/sky130/README.md)
