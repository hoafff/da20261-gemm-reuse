# Nạp ảnh và nhận kết quả qua chân của top độc lập

**Kết luận:** hai chương trình khác nhau chạy từ SRAM được nạp qua chân, không ghi mảng bằng testbench. Có thể quan sát kết quả GEMM ngoài top. Đây là phương án **cần host tin cậy** và một clock dùng chung, chưa phải chip tự khởi động từ nguồn điện, chưa có pad, nguồn, DFT hay sign-off vật lý. Bằng chứng bổ sung cho CMP-BOOT-01 / VT-BOOT, không đổi mẫu số hay nhãn nghiệm thu của SPEC và VPLAN gốc. CMP-TEST-01 / VT-TEST vẫn mở.

## Phạm vi bàn giao

Nguồn nền: `4316a025848d70fdcb611bb26d9cb698d6d0c41a`. Bản `90038d917d5d5bc0418957c7f6895f7f8ffab967` kế tiếp chỉ đổi hai README và hai tài liệu thí nghiệm timing. Không đổi đầu vào thiết kế. Thư mục này là biến thể **chạy theo lệnh riêng**, không đổi Makefile, filelist, target mặc định hoặc kết quả của `r4_soc`.

| Mốc | Kết luận và bằng chứng |
|---|---|
| Nạp qua chân và trả kết quả | Hai ảnh, hai mô phỏng; [đối chiếu độc lập](review/README.md) và [vết theo thời gian](evidence/pins.txt). |
| LEC trước layout | **Một phần**. [Phép kiểm ánh xạ](lec/README.md) đủ 18.806 đầu đối chiếu trên biểu diễn đã tổng hợp. Có SAT riêng từ RTL bộ nạp tới netlist. **Chưa** chứng minh toàn bộ bước hạ RTL ban đầu; thử nghiệm riêng gặp giới hạn thời gian, không tính vào kết quả đạt. |
| Sau layout, kiểm thử sản xuất | **Còn mở.** Chưa có LEC sau layout, GLS/SDF, STA đủ góc, DRC/LVS hoặc chốt DFT và pad cho top này. |

Quyền sử dụng theo [LICENSE](../../LICENSE). Hai [model SRAM](../../vendor/sky130-sram/README.md) và [thư viện 9T](../../back-end/tech/sky130/README.md) được tham chiếu tại chỗ; không phân phối thêm bản sao tại đây.

## Kiến trúc và quyết định thiết kế

```text
host ─► r4_serial_boot ─── P0 (boot) ─┐
                                      ├─► 8 × OpenRAM 512×32 ─► P0 readback CRC
CPU + DMA ─► fabric ────── P0 (RUN) ──┘          │
CPU ◄────────────────── P1 (chỉ RUN) ────────────┘
CPU ─► APB ─► GEMM ─► DMA ─► C ─► CPU ─► VALUE, EXIT ─► chân kết quả
```

Chọn bộ nạp tuần tự thay vì thêm ROM/CPU phụ hay giao diện điều khiển bộ nhớ tùy ý. Đổi lại phải truyền đủ 16 KiB cả khi chương trình ngắn và host phải giữ nhịp suốt khung. Tái dùng cổng P0 trong lúc toàn SoC bị giữ reset, không xóa SRAM bằng reset. Kiểm CRC hai lần để tách lỗi truyền khỏi lỗi ghi/đọc lại trước khi nhả CPU.

Trong bản nguồn, `stage.py` kiểm SHA-256 của 38 đầu vào trong `BASE.sha256` rồi tạo **hai file trong thư mục kết quả**: `r4_boot_soc.sv` và `r4_boot_fabric.sv`. So với biến thể Compact của `r4_soc`: chuyển đồng bộ reset ra ngoài, chọn chủ P0 theo RUN, khóa P1 khi nạp, đưa store CPU đã được nhận ra bộ chụp kết quả. Không sửa tại chỗ mã MCU, thuật toán GEMM, map APB, cổng DMA, hai model SRAM hay top cũ. Cấu hình cố định A_ONLY=RETAIN_A=DMA_E1=1. Muốn tích hợp phải **dùng r4_standalone làm top** và tổng hợp cả hai file sinh ra cùng RTL, không chỉ đổi tên filelist.

## Giao thức v1: 4 đầu vào, 7 đầu ra số

| Hướng | Chân | Quy ước |
|---|---|---|
| Vào | clk, sys_rst_n | Clock liên tục; reset mức thấp ít nhất hai chu kỳ, assert bất đồng bộ, nhả qua hai FF chung. |
| Vào | load_valid, load_data | Host đồng bộ với clk. Đặt trước và giữ qua cạnh lên. Một bit mỗi cạnh khi ready và valid. |
| Ra | load_ready | Cho phép bắt đầu hoặc tiếp tục khung; sau trailer trở về 0, không gửi lại nếu chưa reset. |
| Ra | boot_run | FF nhả reset SoC sau kiểm tra toàn ảnh. Không có lệnh truy cập SRAM từ host trong RUN. |
| Ra | boot_error, boot_timeout | Lỗi chốt tới lần reset sau; timeout chờ **bit đầu** đặt cả hai cờ. |
| Ra | result_valid, result_data | Gói một lần sau EXIT, lấy mẫu tại cạnh lên khi valid. Host luôn sẵn sàng nhận. |
| Ra | irq_gemm | IRQ từ GEMM, không thay cho kết quả hoặc trạng thái hoàn tất firmware. |

1. Giữ `load_valid=0` khi reset, chờ `load_ready=1`. Trong 1.048.576 cạnh sẵn sàng đầu tiên phải có bit thứ nhất. Ưu tiên nhận bit ở cạnh cuối.
2. Giữ `load_valid=1` liên tục **131.104 cạnh**. Gửi trước 4.096 từ 32 bit theo địa chỉ byte 0x0000, 0x0004, …, 0x3FFC; mỗi từ little-endian, bit 0 trước. Gửi thêm 32 bit CRC-32 của đúng 16.384 byte (như zlib.crc32, phản chiếu 0xEDB88320, khởi đầu và XOR cuối 0xFFFFFFFF, bit 0 trước). Không có trường địa chỉ hay lệnh bên ngoài.
3. Cạnh tiếp theo **bắt buộc hạ valid**, kể cả khi ready đã hạ. Frame đứt, quá dài hay sai CRC đều lỗi. P0 nhận tại cạnh lên, model OpenRAM ghi ở cạnh xuống. Khung lỗi có thể đã ảnh hưởng SRAM nhưng không được chạy. Reset giữa chừng cũng phải nạp từ đầu.
4. Duyệt lại P0 từ thấp lên cao: yêu cầu đọc, chụp Q, 32 chu kỳ cập nhật CRC mỗi từ, tổng 139.264 cạnh. CRC ảnh nhận và CRC dữ liệu đọc lại đều phải bằng trailer. Chỉ khi đó mới đặt RUN. Tổng **270.369 cạnh** từ bit đầu đến hết kiểm tra, không tính reset, chờ host, chạy mã và truyền kết quả. CPU fetch đầu ở 0. Không suy ra tần số chạy được từ số cạnh này.
5. Khi RUN, chỉ store CPU đủ bốn byte được chấp nhận vào SRAM mới cập nhật mailbox: giữ VALUE gần nhất tại **0x0FFC**; lần EXIT đầu ở **0x0FF8** chụp gói. Host nhận **65 bit liên tiếp**, lần lượt EXIT[0..31], VALUE[0..31], cờ đã có VALUE. Không ghi VALUE thì trường này là 0 và cờ bằng 0. Store lặp lại không phát gói nữa. Đây là chụp store, không phải đọc lại hai ô SRAM.
6. Nếu timeout, lỗi, hoặc thiếu kết quả, host phải hạ reset rồi nạp mới. Giới hạn chờ firmware đặt **bên host**: 100.000 cạnh cho demo, 30 triệu cho fixture SDK trong mô phỏng. Không có bảo đảm mọi firmware kết thúc. CRC không xác minh người gửi, không bảo đảm nội dung firmware hợp lệ, không thay MBIST. Không dùng giao thức này với host không tin cậy hoặc không đồng bộ.

## Kết quả và khả năng phản chứng

Mã RV32I từ `image.py` cấu hình APB 0x40001000, bắt đầu và thăm dò DONE, đọc INT32 tại C, XOR từng từ, ghi VALUE rồi EXIT=0. A và B là INT8 có dấu, lưu theo hàng tại 0x1000 và 0x2000; C ở 0x3000. Không nhúng trước đáp án. Bộ kiểm phía host tính từng tích vô hướng từ chính các byte được truyền.

| Ảnh | Kết quả đối chiếu | Qua chân | Cạnh hoạt động tới lúc có kết quả |
|---|---|---|---:|
| M=2, N=3, K=5 | C = [[−5559, 9546, −11957], [8316, −5994, −80]] | EXIT=0, VALUE=0x00002912 | 146 |
| M=1, N=1, K=73 | C = [[−32196]] | EXIT=0, VALUE=0xFFFF823C | 273 |
| Compact SDK đã lưu, không biên dịch mới | 16 job, 8 IRQ, 35.966 lần đọc DMA, 6.080 từ C khớp | EXIT=0, **không ghi VALUE** | 18.524.350 |

- **Chỉ qua chân:** 10 tình huống Verilator gồm hai ảnh đúng, sai bit ảnh, sai bit cuối CRC, khung thiếu, thiếu delimiter, timeout, reset khi nạp, reset khi kiểm lại và đổi dữ liệu host khi RUN. Năm khung lỗi/timeout bị từ chối. Mỗi trường hợp thành công có một gói 65 bit. XOR **không bắt được hoán vị** từ C.
- **Quan sát thụ động:** lặp lại 10 tình huống và chạy fixture SDK, thêm kiểm chủ P0, đủ 4.096 lần ghi và 4.096 lần đọc, lệnh đầu, số job/IRQ/đọc DMA và **từng địa chỉ, giá trị C**. Không ghi mảng DUT từ testbench; `$readmemh` chỉ nạp bộ đệm **host**. Số C của fixture SDK không thể suy ra từ EXIT.
- **Bốn trạng thái:** hai ảnh đúng trên SoC bằng Icarus, gồm SRAM chưa biết và GPR không có initial nạp 0. Bản sao tạm dời khai báo mem trước chỗ dùng và đổi biến enum thành logic 4 bit cùng độ rộng cho Icarus. Đây không phải bằng chứng tương đương mọi trạng thái X giữa hai simulator.
- **Độc lập:** xem `review/README.md`. Có kiểm biên thay nguồn giao dịch CPU trong môi trường riêng, không dùng thay SoC thật cho số liệu trên. Gây sai trên đường Q đọc lại, kiểm timeout, reset, thứ tự gói, EXIT khác 0 và giới hạn XOR.

### So sánh trước layout

Cùng một lệnh Yosys/ABC và thư viện cell 9T SS 1,62 V / 125 °C. Mỗi bên dùng một SRAM22 và tám OpenRAM dạng hộp đen. Kiểm không có SCC và nạp lại netlist sau ghi.

| Top | Cell chuẩn | FF | Tổng diện tích cell chuẩn (µm²) |
|---|---:|---:|---:|
| r4_soc Compact | 55.284 | 7.316 | 798.913,610 |
| r4_standalone | 56.466 | 7.534 | 814.995,033 |
| Chênh lệch | +1.182 | +218 | +16.081,423 (≈2,01%) |

Đây là chênh lệch giữa hai phép tổng hợp, không phải diện tích riêng của bộ nạp hoặc mức tăng diện tích die. Không bao gồm macro, pad, routing, cây clock hay cell vật lý. `abc -D 12000` không chứng minh đạt 12 ns. Chưa có ràng buộc thời gian I/O, kiểm recovery/removal của boot_run, STA đủ góc, DFT, điện nguồn, P&R hoặc DRC/LVS cho top mới. Không chuyển kết quả layout của top cũ sang đây.

## Tái lập từ thư mục gốc repo

Cần Python 3.10 trở lên, bash, coreutils, Verilator/C++/make, iverilog/vvp, Yosys có read_slang và ABC. Dùng thư mục kết quả **mới**, đường dẫn không có khoảng trắng. Xem `evidence/measurements.json` để đối chiếu phiên bản và hash công nghệ. Nếu thư viện không nằm theo mặc định, truyền `--tech DIR` với lib và lef tương ứng. Không kèm lại PDK hay model trong thư mục này.

```bash
d=front-end/standalone
o=$(mktemp -d)
sha256sum -c "$d/BASE.sha256"
bash "$d/run.sh" "$o/final" evidence/compact/rtl-study/front-end-logs.zip
BLACK_BOX=1 bash "$d/run.sh" "$o/external"
bash "$d/sim/four.sh" "$o/four"
python3 -B "$d/verify.py" "$o/four"
python3 -B "$d/review/check_images.py" "$o/final" "$o/four"
python3 -B "$d/review/probe.py" "$PWD" "$o/final/gen"
python3 -B "$d/mapping.py" "$o/map"
```

Bỏ đối số ZIP nếu chỉ chạy hai ảnh demo; khi đó không chạy phần kiểm cần compact.log. Để đóng gói một ảnh **nhị phân phẳng** đúng 16 KiB, dùng `python3 -B "$d/image.py" "$o/tx" --firmware file.bin`. Tệp .frame là các byte ảnh và CRC theo thứ tự truyền; trong từng byte phát từ bit thấp. Không truyền trực tiếp ELF.

Kiểm lại log lưu, **không chạy lại RTL**:

```bash
cd front-end/standalone
sha256sum -c SHA256SUMS
python3 -B replay.py
```

Trình replay tạo lại hai ảnh trong thư mục tạm, kiểm hash với bộ đệm truyền đã dùng, rồi đối chiếu log. Không chép thư viện, netlist hay firmware đã biên dịch vào hồ sơ này.

Dữ liệu ngoại tuyến: [measurements.json](evidence/measurements.json) chứa hash ảnh, diện tích cell và hai lần kiểm CEC. [review.txt](evidence/review.txt) là đầu ra của các phép kiểm độc lập và đối chứng âm. Trong [pins.txt](evidence/pins.txt), mỗi dòng `@@` ghi nhánh thử, tên log và SHA-256 gốc. Dòng `CW job địa_chỉ_đầu dữ_liệu…` gom tối đa tám từ C có địa chỉ tăng 4 byte, theo **đúng thứ tự ghi**, không sắp xếp lại. Replay khôi phục đủ 23 log và kiểm hash trước khi chấm kết quả. Replay ngoại tuyến chỉ so metadata CEC; cần chạy lại [luồng LEC](lec/README.md) để tái hiện chứng minh.
