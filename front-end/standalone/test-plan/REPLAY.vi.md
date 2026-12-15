# Tái lập phép kiểm A → B → A

Phạm vi: một lượt Verilator hai trạng thái, seed 73, khởi tạo ngẫu nhiên theo tùy chọn `+verilator+rand+reset+2`. Không phải ba lần khởi tạo độc lập, không chứng minh hành vi mọi trạng thái X, không chạy trên bo, không đo thời gian silicon. DUT là `r4_standalone` đúng mốc 7805211, có cả hai model SRAM. Không thay RTL ASIC hay FPGA, không ghi mảng của DUT, không dùng monitor bên trong. Cổng nạp và mailbox chỉ hoạt động theo giao thức công bố.

## Chạy

Cần Python 3.10+, Verilator và toolchain C++/make. Dùng nguồn tại commit `78052111dd0b23635c515db0ab738fb2ef0bf2a8` cùng các phụ thuộc được ghim. Tạo thư mục đầu ra mới bên ngoài checkout; chạy từ thư mục phụ lục.

```sh
sha256sum -c SHA256SUMS
d=$(mktemp -d)
python3 -B run.py "$REPO" "$d/out"
python3 -B verify.py "$d/out" > "$d/check.txt"
diff -u evidence.txt "$d/check.txt"
```

`run.py` kiểm blob danh mục, 35 tệp standalone, 38 đầu vào nền, hai file sinh ra và SHA ảnh ban đầu. Giữ nguyên đầu tệp `sim/tb_pins.sv` gồm DUT, clock và các tác vụ cold, send_bits, receive. Chỉ thay khối kịch bản của testbench trong thư mục tạm bằng `aba.svh`, đặt mode=0. Mảng tx chỉ thuộc host mô phỏng. Cờ BOOT_BLACK_BOX và việc loại phần include quan sát bảo đảm chỉ giao tiếp qua chân. Không dùng ảnh chứa sẵn của KIWI. Có giới hạn biên dịch 300 s, một tiến trình mô phỏng 120 s và 100.000 cạnh chờ bit đầu sau RUN.

## Vì sao mẫu không đè dữ liệu sống?

Bắt đầu từ [demo 1][15], sinh bằng [image.py][12]. Giữ nguyên 26 lệnh RV32I, 104 byte đầu. Chương trình thử trực tiếp, không gọi hàm, không sử dụng stack, không dùng ISR; không dùng các khoảng trống này với chương trình khác. Không chạm vùng 0x0B00–0x0FFF, kể cả [stack và mailbox][13], bằng mẫu nền. A và B chiếm 73 byte mỗi bên, xét đến cả căn từ: [0x1000,0x104C), [0x2000,0x204C). C: [0x3000,0x3004). Chỉ có byte A[0] của ảnh B thay đổi có chủ đích, từ 0x2A thành 0xD6. Tên ảnh A/B không đồng nghĩa với hai ma trận A/B.

- Mỗi bank 2.048 byte. Chọn độ lệch byte [0x100,0x700), riêng bank 1 [0x100,0x300), cận cuối loại trừ. Tổng 7×384 + 128 = 2.816 từ ban đầu toàn 0. Tất cả kiểm theo vị trí cụ thể, không chỉ theo số lượng.
- Với j là chỉ số từ toàn cục, ảnh A chứa 16 bit cao bằng j, 16 bit thấp bằng bù của j; ảnh B đảo đủ 32 bit mỗi từ nền. Toàn bộ byte khác phải trùng ảnh gốc trừ A[0] đã nêu. Không suy từ 90.112 khác biệt ở ảnh host sang số chuyển mức thực của SRAM.
- Mỗi lượt, tính từ cạnh chốt bit đầu: 131.104 bit có CRC + 1 delimiter + 139.264 cạnh kiểm lại = 270.369 cạnh tới RUN. 273 cạnh sau có bit đầu, tức 270.642. Thu 65 bit ở các cạnh lên; kiểm thêm 80 mẫu cạnh xuống không valid kể từ ngay sau cạnh nhận bit cuối. Bộ đếm cạnh lên kết thúc ở 270.786, không đếm thêm một cạnh sau mẫu cuối. Đặt lại giữa các lượt chứ không xóa SRAM thủ công. `reset_low=4` là số cạnh lên lấy mẫu reset ở mức thấp, không phải bốn chu kỳ trọn vẹn. Trong testbench chu kỳ 12 ns, reset hạ ở độ lệch 2 ns và giữ thấp 46 ns tới cạnh xuống thứ tư. Đây là kích thích mô phỏng, không phải đặc tả độ rộng xung reset tối thiểu. Hai FF chỉ đồng bộ nhả reset bộ nạp; SoC nhả reset bằng `boot_run` sau kiểm CRC khi đọc lại.

`verify.py` đọc **dòng bit lấy mẫu tại chân** thay vì dùng toán hạng từ bộ tạo ảnh. Tái tạo 4.096 từ mỗi lượt theo LSB trước, tính CRC bằng thanh ghi dịch trái đa thức 0x04C11DB7, so trailer và hash, kiểm miền byte, tính tổng 73 tích signed8 bằng số nguyên Python và giải mã EXIT, VALUE, seen_value ở cả ba gói. Đây là bộ kiểm khác cách tính với bộ tạo frame, không phải xác nhận độc lập của phòng thử nghiệm. Chỉ log hoàn thành và kiểm oracle cùng đạt mới tính PASS. Tệp evidence.txt ghi các mẫu trả về, số đếm và hash. Log thô, ảnh nhị phân và mô hình nhà cung cấp không đóng gói; chạy lại để tạo `ingress.bits`, `run.log` và dữ liệu kiểm. Không tự thay kết quả khi khác phiên bản công cụ.

[12]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/standalone/image.py#L85-L99
[13]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/SPEC.md#L60
[15]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/standalone/evidence/measurements.json#L4-L10
