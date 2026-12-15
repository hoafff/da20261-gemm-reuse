# KIWI Primer 20K làm host cho chip độc lập: chân dự kiến và cửa sổ thời gian

**Quyết định:** dùng FPGA OneKiwi để phát clock, nạp một ảnh thử nghiệm cố định và nhận kết quả của `r4_standalone`. Không ánh xạ cả SoC lên FPGA. Đây là phương án cho bàn thử, **chưa phải** sơ đồ đấu đã duyệt, tệp CST, SDC sign-off hay kết quả chạy bo thật.

## 1. Phạm vi phần cứng

[Sơ đồ OneKiwi](https://linuxbsp.onekiwi.com.vn/FPGA/PRIMER_20K/Schematic/fpga-kiwi-primer-20k.pdf) ghi **v1.0, 28/09/2024**. [Hướng dẫn OneKiwi](https://linuxbsp.onekiwi.com.vn/FPGA/PRIMER_20K/KIWIPRIMER20K_USERGUIDE.pdf) §1.1 lại mô tả **bo V1.1**, tài liệu ngày 15/11/2025. Phải đọc mã bo và linh kiện thực, xác định đầu số 1 và mặt nhìn của J2, đối chiếu sơ đồ đúng phiên bản rồi kiểm tra riêng bo khi chưa nối chip. Chưa có bằng chứng hai phiên bản giống hệt nhau.

- Sơ đồ tờ 4–6: U1 `GW2A-LV18PG256C8/I7`, X1 27 MHz vào `H11` (bank 0, SYS_CLK); `A5` (bank 5, RST) tích cực thấp. A5 là đầu vào của host, **không** nối A5 trực tiếp với reset chip. Chọn cột **PG256**, không dùng PG256C; C8/I7 là cấp tốc độ và nhiệt độ.
- Tờ 4: VCCIO2 (N12), VCCIO3 (K8, N5), VCCIO4 (J7, M4) đều nối P3V3 trên v1.0. Không đổi được điện áp vật lý chỉ bằng đổi khai báo I/O. Các cặp P/N bên dưới dùng như GPIO đơn, không cấu hình LVDS.
- Đối chiếu tờ 5, 6, 12 với bảng 13, tr. 23–24 của hướng dẫn và [Gowin UG110-1.7.3E](https://cdn.gowinsemi.com.cn/UG110E.pdf), cột PG256 tr. 5–6, 8–11, 14. Số chân J2 là số **trên đầu nối**, không phải tên bi BGA hay số chân vỏ ASIC. Chưa chọn pad và vỏ ASIC.

| Cổng chip | Hướng | J2 | Bi FPGA | Bank | Chức năng trong UG110 |
|---|---|---:|---|---:|---|
| clk | FPGA → chip | 13 | R12 | 2 | IOR11A |
| sys_rst_n | FPGA → chip | 15 | T12 | 2 | IOR17B |
| load_valid | FPGA → chip | 10 | T14 | 2 | IOR20B |
| load_data | FPGA → chip | 11 | R13 | 2 | IOR20A |
| load_ready | chip → FPGA | 16 | R11 | 2 | IOR17A |
| boot_run | chip → FPGA | 18 | T11 | 2 | IOR24A |
| boot_error | chip → FPGA | 23 | T8 | 3 | IOR42B |
| boot_timeout | chip → FPGA | 26 | R7 | 3 | IOR49A |
| result_valid | chip → FPGA | 27 | R6 | 4 | IOB54A |
| result_data | chip → FPGA | 31 | T5 | 4 | IOB54B |
| irq_gemm | chip → đo tùy chọn | 29 dự phòng | T6 | 3 | IOR53B |
| GND | tham chiếu chung | 6, 9, 14, 20, 25, 30, 34, 39 | | | ưu tiên đường hồi sát tín hiệu, nhất là 14 cạnh clock |

**Chỉ 10 dây tín hiệu bắt buộc**: 4 đi, 6 về. Host không lấy mẫu IRQ. Mặc định để J2:29 không nối; nếu quan sát IRQ, dùng đầu đo phù hợp và kiểm tải riêng; không cho FPGA lái vào ngõ ra chip. Không nối các chân cấp nguồn J2:1,17 (3,3 V) hay 2,4 (5 V) sang chip. Bố trí nguồn lõi, nguồn pad, đất, lọc nguồn và hồi dòng theo thiết kế bo chip riêng.

Các điểm dễ nhầm khi đọc tài liệu:

- **Không dùng J2:22**. Tờ 5,12 gán B3_R35_P cho R9, nhưng bảng 13 ghi R10; R10 là MSPI_MOSI trên sơ đồ v1.0. **Không dùng J2:40 làm GND**: mô tả trong bảng 13 mâu thuẫn với T2/IOB48B trên tờ 6,12 và UG110.
- J2:18 ghi B3_R24_P ở bảng 13 nhưng B2_R24_P ở sơ đồ. Cả hai chỉ đến T11, bank 2 theo UG110. J2:11 thiếu số bank trong bảng; R13 thuộc bank 2. Tiền tố B3 ở J2:27,31 không quyết định bank: R6 và T5 thuộc bank 4. Nếu không xác nhận được đường mạch, không chốt CST.

## 2. Điều kiện điện trước khi nối hai phía

[Gowin DS102-2.7.8E](https://cdn.gowinsemi.com.cn/DS102E.pdf), bảng 3-10, 3-11 và hình 4-2: với LVCMOS33, VCCIO cấp cho ngõ ra 3,135–3,6 V; ngõ vào VIL tối đa 0,8 V, VIH tối thiểu 2,0 V theo điều kiện bảng. **Logic 1 từ ngõ ra 1,8 V không bảo đảm FPGA nhận được**. Ngược lại, **không đưa 3,3 V vào pad chỉ chịu 1,8 V**. Điện áp thư viện cell lõi/SRAM không quyết định loại pad.

1. Chốt thư viện pad, miền điện áp, cấp nguồn và thứ tự bật/tắt. Chỉ kết nối trực tiếp khi cả hai phía cùng thỏa VOH/VOL so với VIH/VIL có dự phòng nhiễu, giới hạn tuyệt đối kể cả quá độ, dòng, tải, sườn và tình trạng mất nguồn một phía.
2. Nếu không tương thích, dùng chuyển mức hai nguồn **có hướng cố định cho từng nhóm**: 4 đường đi (gồm clock) và 6 đường về, thêm kênh đo nếu cần. Kiểm độ trễ sớm/muộn, méo duty, sai lệch giữa kênh và trạng thái khi mất một nguồn. OE mặc định vô hiệu, reset chip do mạch ngoài giữ thấp khi FPGA chưa cấu hình. Không cấp ngược qua chân.
3. Thử riêng FPGA và tải giả trước: kiểm đúng bi, hướng, điện áp, 27 MHz, xung chia, giá trị lúc cấu hình/reset và loopback qua chuyển mức. Chỉ sau đó mới thử với chip đã có pad và nguồn hợp lệ. Chuyển OE trong trạng thái an toàn, tránh xung clock cụt; chờ clock ổn định trong reset rồi nhả. Kiểm tại đầu nhận bằng đầu dò phù hợp, không suy ra chất lượng tín hiệu chỉ từ tần số chia thấp.

## 3. Nhịp thử và giao thức

`u = 1/27 MHz ≈ 37,037 ns`. Bộ đếm pha của `kiwi_host` chạy theo oscillator; `phase[3]` chỉ là **ngõ ra** clock. Danh định `T = 16u ≈ 592,593 ns` (1,6875 MHz). Lấy mốc 0 là cạnh lên ref_clk làm pha chuyển 7→8, **trước** trễ chân và đường truyền.

| Mốc | Pha | Hành động |
|---:|---|---|
| −8u | 15→0 | FPGA đặt bit/valid trước cạnh lên kế tiếp của chip |
| 0 | 7→8 | Phát cạnh lên chip_clk; chip chốt đầu vào và cập nhật đầu ra sau trễ |
| +7u | 14→15 | FPGA chụp đồng thời 6 đường về vào FF khi có clock enable |
| +8u | 15→0 | Phát cạnh xuống, xử lý mẫu vừa chụp và đặt bit/valid/reset tiếp theo |
| +16u | 7→8 | Phát cạnh lên tiếp theo |

- Mẫu về ở **7u ≈ 259,26 ns**, không phải cạnh xuống ở 8u. Còn **1u** để quyết định và thay đổi tín hiệu. Đây là cách chụp sớm bit mà bộ kiểm giao thức quan sát ngay trước cạnh lên kế tiếp. Chỉ tương đương nếu tín hiệu đã ổn định đúng cửa sổ. Tránh hai FF CDC rời rạc cho mỗi bit của giao thức đồng bộ; phải kiểm thời gian cả hai chiều.
- Giữ reset bo thấp qua nhiều chu kỳ chia sau cấu hình để qua đồng bộ và ít nhất một lần xử lý pha 15. Khi khởi động, chip cần reset thấp ít nhất hai chu kỳ; `boot_sync` và `boot_rst_n` nhả qua hai FF. Đợi ready. Nạp 4.096 từ × 32 bit, bit thấp trước, 32 bit CRC phản chiếu, một cạnh valid thấp bắt buộc, rồi 4.096 × 34 cạnh đọc kiểm. Tổng 270.369 nhịp theo cách đếm cả hai đầu, xấp xỉ 160,22 ms ở tần số danh định, chưa tính reset, chờ, chạy chương trình và trả kết quả. Không phải thời gian đo trên bo.
- Đường P0 của model OpenRAM lấy lệnh, địa chỉ, mask và dữ liệu **cạnh lên**; hoạt động ghi hoặc cập nhật Q đọc theo **cạnh xuống**. Không hoãn ràng buộc đầu vào đến cạnh xuống: `load_valid` tham gia điều khiển ghi và `load_data` đi tới bit 31 từ ghi. Kiểm riêng Q sau cạnh xuống → FF chụp cạnh lên kế tiếp, kể cả độ rộng mức thấp. SRAM22 là model khác, theo cạnh lên. Các delay mô phỏng không thay thế cung Liberty.
- Sau RUN, lần EXIT đầu mở gói 65 bit liên tục: EXIT[0..31], VALUE[0..31], seen_value. Không có backpressure. IRQ không phải chỉ báo gói. Không dùng mốc timeout demo 100.000 cạnh cho chương trình SDK dài.

## 4. Ngân sách I/O cần điền từ số liệu thực

Quy chiếu tại chân ASIC **đã định nghĩa rõ ranh giới pad/vỏ**. Dưới đây là bất đẳng thức cần kiểm, không phải SDC nạp ngay. Chia các trễ theo một ranh giới duy nhất, không đếm trùng trễ chân, vỏ, clock hoặc uncertainty. Hậu tố min/max gồm cả hai sườn dữ liệu, góc PVT, tải và sai lệch đường truyền.

- `C`: từ cạnh ref_clk phát clock đến cạnh **lên** clock tại chân ASIC, gồm trễ FPGA, PCB, chuyển mức. `Cf`: tương tự cho cạnh xuống.
- `D`: từ mốc FPGA đặt dữ liệu đến chân vào chip. `S_A/H_A`: setup/hold yêu cầu tại chân chip, gồm các đường nội bộ và skew clock tương ứng.
- `Q`: từ cạnh lên tại chân ASIC tới ngõ ra chip, kể cả giải mã tổ hợp. `P`: từ ngõ ra đó về chân FPGA. `S_F/H_F`: yêu cầu tại chân FPGA đối với FF nhận ở pha 14→15, gồm routing, skew và setup/hold.
- `Us/Uh`: dự phòng tương đối còn lại cho setup/hold; dùng chu kỳ nhanh nhất và jitter theo đặc tính oscillator, không coi số danh định là biên đã bảo đảm.

| Hướng | Setup | Hold đối với lần đổi kế tiếp |
|---|---|---|
| FPGA → ASIC | Dmax − Cmin + S_A + Us ≤ 8u | 8u + Dmin − Cmax ≥ H_A + Uh |
| ASIC → FPGA | Cmax + Qmax + Pmax + S_F + Us ≤ 7u | 9u + Cmin + Qmin + Pmin ≥ H_F + Uh |

Dấu trễ clock khác nhau: khi đi, clock tới muộn làm tăng thời gian setup; khi về, phải tính **cả** hành trình clock đi và dữ liệu về. Kiểm cả độ rộng xung cao `8u + Cfmin − Cmax` và thấp `8u + Cmin − Cfmax` trừ dự phòng, tại pad và sau cây clock.

Cách lập SDC phía ASIC với mốc cạnh lên chip là 0, chu kỳ 16u, hai clock ảo cùng gốc:

- Mốc phát ảo TX ở +8u (lần trước ở −8u): input delay cho valid/data có `max = Dmax − Cmin`, `min = Dmin − Cmax`. Có thể âm. Phân tích trực tiếp tới FF và chân macro; không thay bằng chu kỳ nguyên.
- Mốc thu ảo RX ở +7u (lần trước ở −9u): output delay cho 6 đường trả có `max = Cmax + Pmax + S_F`, `min = Cmin + Pmin − H_F`. IRQ chỉ đo cần mô hình tải và điều kiện đo riêng, không tự coi đã đạt timing host.
- Giữ quan hệ pha clock ảo với clock chip. Báo cáo từng cặp cạnh setup/hold để xác nhận chọn đúng mốc, không dùng false path chung. Phía FPGA kiểm cả xung clock phát từ thanh ghi, đường nhận có CE và đường **một** chu kỳ từ FF nhận tới FSM/ngõ ra. Không nới toàn bộ logic sang 16 chu kỳ.
- Reset ngoài cần kiểm pulse width, recovery/removal và trạng thái bật nguồn; kiểm riêng cây `boot_rst_n` và `boot_run` sau CTS. Thêm tải chân ra, sườn chân vào, clock uncertainty, trễ pad, ký sinh và tất cả góc. Chưa có các thông số đó nên **không** suy ra slack, tần số tối đa hay đạt 12 ns.

## 5. Dấu vết đối chiếu

RTL tham chiếu: `front-end/standalone/rtl/r4_standalone.sv`, `r4_serial_boot.sv`, `vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v`, `vendor/sky130-sram/sram22/sram22_128x32m4w8.v`, và `kiwi_host.sv`. Mã SHA-256 các PDF gốc theo bốn liên kết ở trên để phân biệt lần nhà sản xuất thay tài liệu:

```text
45dc8d13d25ce2bee571afee2d82856633327a65ba420474bd50d2d6723c3eda  fpga-kiwi-primer-20k.pdf
f0310f04ccfa451fe8683c47a72c5717959003d075ec7933da891d4b37fc8aa0  KIWIPRIMER20K_USERGUIDE.pdf
95bd40b19bd27badb98e105680169572148af173aa340054f6eda15726f487a7  UG110E.pdf
33249041ce2b2200ebe770d5607a066cfc156db22b8628d7e34772513b25dc9d  DS102E.pdf
```
