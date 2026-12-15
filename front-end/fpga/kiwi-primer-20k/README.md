# KIWI Primer 20K: bộ nạp và đối chiếu kết quả cho chip độc lập

**Đã mô phỏng giao tiếp số, chưa chạy trên bo.** FPGA OneKiwi `GW2A-LV18PG256` đóng vai **host**. CPU, GEMM, DMA, hai loại SRAM và bộ nạp nằm phía `r4_standalone`, không nằm trong số tài nguyên FPGA bên dưới. Mốc đối chiếu: `6dd7b77f8c30c631b1c6a1ba57cd2edb6bcf6bf3`. Đây là bằng chứng bổ sung cho CMP-BOOT-01 / VT-BOOT, không thay đổi SPEC, VPLAN, RTL ASIC hay luồng mặc định; không thay thế DFT, MBIST, CMP-TEST-01 hay sign-off.

**Chưa được đấu trực tiếp bo với chip.** [Đối chiếu chân và ngân sách thời gian](IO.md) cho thấy sơ đồ OneKiwi v1.0 và hướng dẫn bo V1.1 chưa đồng nhất; cần xác nhận đúng phiên bản thật. Không đưa 3,3 V vào pad chỉ chịu 1,8 V; mức 1,8 V không bảo đảm được nhận là logic 1 ở LVCMOS33. Chưa chốt pad, chuyển mức, cấp nguồn, CST, SDC hay bitstream.

## Mô hình phép thử

```text
KIWI / kiwi_host                       r4_standalone / mô phỏng ASIC
ROM ảnh + CRC cố định ── bit nối tiếp ─► kiểm CRC → P0 → đọc kiểm → RUN
27 MHz ÷ 16 ── chip_clk, sys_rst_n ─► CPU → APB → GEMM + DMA → C
so sánh, chốt status ◄── gói 65 bit ─── CPU đọc C → ghi VALUE rồi EXIT
```

Xem [giao thức phía chip](../../standalone/README.md). Mỗi bản tổng hợp chỉ chứa **một** ảnh 16 KiB, không có ngõ ghi ROM, cổng lệnh hay chọn ảnh lúc chạy. CRC đóng đinh theo ảnh chứ không tính lại theo một ROM có thể bị hỏng. CRC **không** xác thực người gửi. Chỉ dùng với host, ảnh và liên kết tin cậy.

- `ref_clk` 27 MHz chạy cả khi reset. Bộ đếm tạo `chip_clk` danh định 1,6875 MHz ở ngõ ra, không tạo miền clock thứ hai trong FPGA. Sau cấu hình, bắt buộc có reset bo `reset_n` mức thấp qua hai FF đồng bộ và ít nhất một cạnh xuống clock chia; giữ nhiều chu kỳ chia. Không có mạch chống dội trong RTL. `sys_rst_n` là ngõ ra riêng đến chip. Mọi thay đổi reset, valid và data đi tới chip đều ở pha 15→0. Sáu chân về được chụp ở 14→15, tức 7 chu kỳ tham chiếu sau khi phát cạnh lên. Không dùng IRQ làm báo hoàn tất.
- Controller đợi ready tối đa 4.096 chu kỳ chia sau khi nhả reset. Từ bit đầu: **131.104** bit (LSB trước kể cả CRC), một cạnh valid thấp, **139.264** cạnh đọc kiểm. RUN phải đến đúng mốc **270.369**. Đợi bit đầu kết quả tối đa **100.000** chu kỳ nữa. Nhận 65 bit liên tục rồi kiểm valid thấp ở nhịp kế. Không nhận thêm gói cho tới khi reset. Không áp dụng giới hạn này cho chương trình dài.
- `status[2:0]` là mã nhị phân logic, chưa ánh xạ LED. 0 chờ/đang chạy; 1 khớp; 2 quá hạn; 3 lỗi boot; 4 sai trình tự; 5 sai nội dung; 6 thiếu bit; 7 thừa bit. Khi lỗi, host giữ chip ở reset. Khởi động lại bằng reset bo sẽ nạp lại từ đầu.

## Bằng chứng và giới hạn

[Biên bản rút gọn](evidence.txt): mỗi dòng HOST lấy từ đúng một lần chạy, kèm phiên bản và số liệu tổng hợp. Cột `run`, `first` đếm số cạnh từ đầu khung tới khi chip phát RUN và bit đầu gói; `rx` và `packet` ghi lại **tín hiệu ở chân chip trong mô phỏng trước khi gây lỗi đường về**, không phải từ thanh ghi nội bộ. Nhãn PASS toàn bộ chiến dịch nghĩa là cả trường hợp lỗi cũng bị từ chối theo đúng tiêu chí.

| Ảnh | M × N × K | CRC32 | C tính độc lập theo hàng | VALUE | RUN → bit đầu |
|---|---|---|---|---|---:|
| 0 | 2 × 3 × 5 | c6f4e5ca | −5559, 9546, −11957; 8316, −5994, −80 | 0x00002912 | 146 |
| 1 (mặc định) | 1 × 1 × 73 | 672594f4 | −32196 | 0xffff823c | 273 |

`check.py` ghim SHA-256 của hai ảnh. Đọc A từ 0x1000 và B từ 0x2000 theo byte có dấu, tính tổng tích bằng số nguyên Python, XOR các phần tử C thành VALUE. Đối chiếu toàn bộ EXIT=0, VALUE, seen_value=1. Ảnh 1 cho biết trực tiếp kết quả tích vô hướng, ảnh 0 **chỉ** xác nhận XOR; các sai số bù nhau vẫn có thể lọt. Không suy ra đúng mọi ma trận hoặc lợi thế thông lượng.

- Verilator và Icarus: cả hai ảnh phải khớp đúng từng bit nạp, cạnh RUN, gói ra và trạng thái. Trước reset đầu, giữ 10 chu kỳ không cho host tự nạp. Liên kết thử có trễ minh họa 7 ns cho clock, 13 ns cho điều khiển/dữ liệu đi, 19 ns cho dữ liệu về. Đây không phải trễ đo, quét PVT, SDF hay kết quả STA.
- Verilator, ảnh 1: case 1 giữ ready thấp, 2 đảo bit cuối CRC, 3/4/5 đảo EXIT[0]/VALUE[31]/seen_value, 6 mất valid tại bit 51, 7 kéo dài valid, 8 chặn gói, 9 yêu cầu reset sau 12.345 bit rồi nạp lại, 10 giả lập cờ boot_timeout, 11 hạ ready giữa khung, 12 báo RUN sớm, 13 che RUN. Trừ ca 9 phải phục hồi thành công, 12 ca còn lại phải trả đúng mã lỗi. Ca 10 thử phản ứng của host, không đo bộ đếm timeout bên ASIC.
- Đối chiếu GW2A bằng Yosys `synth_gowin -family gw2a`: ảnh 0/1 lần lượt **342/396** primitive LUT1…4, **105/105** FF, **22/22** ALU, **8/8** SP; các MUX2 được đếm riêng trong biên bản. Không cộng chúng thành số LUT vật lý. Cả hai lần `check -assert` không lỗi. Mỗi lần có **32 cảnh báo** trong `brams_map.v` do chọn ngoài miền dữ liệu ghi. Kiểm tra JSON xác nhận chân ghi WRE nối GND, nối đúng địa chỉ và đường ra, dựng lại đủ 16.384 byte từ INIT_RAM của 8 SP trùng ảnh. Đây là kiểm tra tĩnh, không phải LEC hay bảo đảm công cụ nạp đúng nội dung trên bo.

## Tái lập

Từ gốc repo, dùng Bash, GNU coreutils, Python 3, Verilator, g++, make, Icarus và Yosys có GW2A. Chọn thư mục kết quả **chưa tồn tại**, không có khoảng trắng, ngoài cây mã:

```bash
host=front-end/fpga/kiwi-primer-20k
(cd "$host" && sha256sum -c SHA256SUMS)
out=$(mktemp -d)/kiwi
bash "$host/run.sh" "$out"
python3 -B "$host/check.py" "$out"
diff -u "$host/evidence.txt" "$out/summary.txt"
python3 -B "$host/review/check_io.py" "$out"
iverilog -g2012 -s edge_review -o "$out/edge.iv" \
  "$host/kiwi_host.sv" "$host/review/edge_review.sv"
(cd "$out" && vvp edge.iv)
```

Lệnh đầu kiểm gói này. Runner kiểm SHA bộ standalone, 38 đầu vào nền, sinh hai ảnh và tích hợp tạm qua các script có sẵn, lint host riêng với `-Wall`, dựng testbench với hai model SRAM. Icarus dùng [bộ thích nghi](../../standalone/sim/ico.py) trên bản tạm: chuyển khai báo mảng OpenRAM, thay khai báo enum trạng thái bằng vector cùng độ rộng, bỏ khởi tạo nội dung RF. Một số cảnh báo độ nhạy `always_*` của Icarus mở rộng danh sách tín hiệu. Đây là đối chứng bốn trạng thái trên biến thể đã nêu, không phải mô phỏng gate-level.

Hai phép kiểm bổ sung trong `review/` độc lập với testbench chính:
- Quan sát cả hai netlist: 6 IBUF đi thẳng tới 6 DFFE lấy mẫu cùng pha 14; 3 DFFRE ra OBUF; clock ra từ FF pha[3]; reset bo qua 2 FF. SHA của JSON do script in ra có thể phụ thuộc đường dẫn nguồn tại nơi chạy.
- Đối tác mô phỏng tối giản thay cho chip: giữ 512 chu kỳ ban đầu không cho tự nạp, reset thành công ở 16/16 độ lệch pha. Tại chu kỳ đợi ready thứ 4.096, tín hiệu đến sau 6,875 chu kỳ tham chiếu được nhận; đến sau 7,125 chu kỳ bị từ chối. Đây là phép thử biên logic với trễ nhân tạo, không đo biên setup/hold thật.

Đọc log thô và JSON trong thư mục kết quả; repo chỉ giữ kết quả gọn. Khác phiên bản công cụ có thể thay đổi số cell và cách đóng gói RAM: kiểm tra thủ công trước khi cập nhật phép đối chiếu, không bỏ qua lỗi. Bước tiếp theo là xác nhận bo, pad và ràng buộc thời gian theo [IO.md](IO.md), sau đó mới đánh giá P&R và thử loopback điện độc lập.
