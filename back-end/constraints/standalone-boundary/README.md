# Dự thảo ràng buộc ở biên số r4_standalone

**Chưa có dữ liệu điện và trễ thật để xuất SDC sử dụng cho phần cứng.** Phụ lục này định nghĩa dữ liệu bắt buộc và kiểm phần mềm có nối đúng cạnh, chân và loại phép kiểm hay không. Các số trong `synthetic.py` là **giá trị giả dành riêng cho kiểm thử**, không phải ngân sách đề xuất. Không có SDC nạp sẵn, kết quả WNS/Fmax, pad, tệp FPGA hay thay đổi RTL.

Mốc nguồn: `hoafff/da20261-gemm-reuse@3178b13f1c92a1d0b856093b76d43f3f977b764b`. Đã đối chiếu 8 blob, 38 đầu vào theo `BASE.sha256` và 11 tệp ánh xạ/thư viện theo hồ sơ trước triển khai. Mã băm trong `sources.json`. Đọc `front-end/fpga/kiwi-primer-20k/IO.md`, `kiwi_host.sv` và hồ sơ prephysical trước khi xem xét giá trị. Mạch đo là netlist standalone `7c223b56…`, không phải top `r4_soc` có SDC cũ. Không ghép SDC cũ vào bản này.

## Hai kịch bản khác nhau

- `target12`: mục tiêu ASIC 12 ns. Phải cung cấp riêng nguồn clock, duty và hai pha của bên phát/thu thực. Không giả định host KIWI hoạt động tại 12 ns. Pha trong phép kiểm phần mềm 12 ns chỉ để phát hiện lỗi chọn cạnh.
- `kiwi16`: thử chức năng bằng KIWI phát clock. Tần số danh định là 27 MHz / 16 = 1,6875 MHz; T ≈ 592,593 ns. Gọi u=T/16. FPGA thay thông tin ở +8u (lần trước −8u), chip chốt ở cạnh lên. Sáu đường trả về được FPGA chụp ở +7u, còn 1u để ra quyết định. Theo cạnh lên, trước khi trừ trễ và bất định, cửa sổ setup/hold tương ứng là 8u/8u và 7u/9u. Không dùng T thay cho cửa sổ này.
- Cả hai giả định nguồn pha chung ổn định. TX và RX là clock ảo chỉ dùng cạnh lên, **không phải** hai miền tách biệt hay hai clock vật lý mới. Cạnh xuống của clock ảo không được dùng. `period_fast_ns` làm chu kỳ phân tích, không lớn hơn mốc danh định; `period_slow_ns` dùng xét reset và không nhỏ hơn mốc đó. Đây là một lượt kiểm cấu trúc, không bao phủ mọi cực trị tương quan, thay đổi duty hoặc jitter. Không có ngoại lệ false path, multicycle, tắt cung hay tách nhóm clock.

## 11 cổng và phần việc còn thiếu

| Cổng | Hướng | Xử lý | Chưa thay thế được |
|---|---|---|---|
| clk | vào | Cạnh lên 0, mức cao danh định theo nguồn; slew min/max; bất định riêng | Clock thật, duty, jitter, skew, min-pulse sau CTS |
| sys_rst_n | vào | Assert thấp bất đồng bộ; chỉ gán delay cho nhả **cạnh lên**, khi host thực sự nhả theo TX | POR, mất nguồn, xung ngắn, metastability, CDC/RDC, nhả tự do |
| load_valid | vào | TX → ASIC min/max, slew; 145 D và CSB0/WEB0 × 8 | Setup/hold vật lý ở PVT đúng |
| load_data | vào | TX → ASIC min/max, slew; 50 D và DIN0[31] × 8 | Như trên, kể cả bit cuối từ |
| load_ready | ra | ASIC → RX min/max và tải; tín hiệu tổ hợp | Thời gian ổn định và tải thật |
| boot_run | ra | ASIC → RX min/max và tải; giữ tất cả nhánh nhả reset nội bộ | Tách tải pad và kiểm skew miền RUN |
| boot_error | ra | ASIC → RX min/max và tải | Bắt cờ và routing FPGA |
| boot_timeout | ra | ASIC → RX min/max và tải | Bắt cờ và routing FPGA |
| result_valid | ra | ASIC → RX min/max và tải | Độ lệch với dữ liệu gói 65 bit |
| result_data | ra | ASIC → RX min/max và tải | Chuỗi liên tiếp không backpressure |
| irq_gemm | ra | Chỉ quan sát; bắt buộc tải min/max dù không nối host. Không áp thời hạn nhận RX | Nếu lấy mẫu chủ động cần hợp đồng khác |

Nếu không có cam kết về pha nhả reset tại nguồn hoặc IRQ cần một bộ thu có timing, **không dùng bản này**. Hai FF nhả reset không biến nguồn bất đồng bộ thành nguồn thỏa recovery/removal. Cách tính cho nhả TX chỉ là kịch bản có điều kiện, không áp cho lúc bật nguồn tự do. Phải xác nhận đồng bộ reset giữ nguyên sau tổng hợp và đặt gần nhau.

## Điền dữ liệu từ ngoài

Tạo bộ khung riêng từng mode. `draft.py` chỉ nhận JSON theo cấu trúc này, từ chối khóa trùng, thiếu, thừa, số không hữu hạn và giá trị sai miền. Bản có trường trống, kể cả trường tài liệu, không tạo SDC. Nhãn cố định là phạm vi hỗ trợ, không phải xác nhận của lab. Giữ nguyên chỉ khi thực sự đúng. Không có giá trị mặc định bằng 0 cho trễ, tải hay dự phòng.

```sh
python3 -B draft.py template target12 > target12.json
python3 -B draft.py template kiwi16 > kiwi16.json
# Sau khi có nguồn đủ tin cậy, điền vào một bản sao, soát từng trường rồi xem bản nháp:
python3 -B draft.py render supplied.json
```

- `refs`: định danh người chịu trách nhiệm, phiên bản board/host, oscillator và dung sai, dây/PCB/chuyển mức, pad/vỏ/điện áp, PVT/derate, reset và thứ tự nguồn, tải/đầu dò IRQ, quy ước biên duy nhất, phân bổ bất định và yêu cầu độ rộng xung. Ghi tài liệu, phiên bản, trang hoặc mã phép đo. Trình kiểm không thể chứng nhận nguồn, chữ ký, tính đúng của nội dung hay an toàn điện.
- **Một biên duy nhất: cổng số lõi**. Netlist chưa có pad. Quy đổi các dữ liệu tại chân vỏ trong IO.md đến cổng số; mỗi đoạn trễ phải được tính đúng một lần. Không dùng lại các số đã quy đổi khi pad có mặt trong netlist. Cần thư viện pad và điện áp tương thích, không suy từ điện áp lõi. Dùng ns cho thời gian và pF cho tải hiệu dụng nhìn từ lõi, không gán trực tiếp điện dung dây ngoài lên chân lõi nếu có tầng đệm pad.
- `clock`: chu kỳ nhanh/chậm, phần chu kỳ mức cao, pha lên TX và RX tính bằng tỷ lệ T. KIWI yêu cầu đúng 1/2, 1/2, 7/16. C và Cf là khoảng trễ từ cạnh phát clock ở FPGA đến cổng clock lõi khi lên/xuống, gồm đường bo/chuyển mức/vỏ/pad. Kiểm bao xung tối thiểu: cao = T_fast × duty + Cf_min − C_max − pulse_guard; thấp = T_fast × (1−duty) + C_min − Cf_max − pulse_guard. So với `high_required_ns` và `low_required_ns`. Reset thấp tại biên trong lúc clock đã ổn định phải được bảo đảm ít nhất max(2 × T_slow, reset_low_required); vẫn phải kiểm đủ cạnh thật, chuyển nguồn và min-pulse tại từng sink.
- `clk` và `inputs`: slew sớm/muộn bao hai sườn. D là khoảng trễ từ mốc phát trên host tới cổng lõi của từng tín hiệu, kể cả tCO, đường truyền, chuyển mức và pad. Input min = Dmin − Cmax; max = Dmax − Cmin. Cho phép kết quả âm. Riêng reset chỉ xét nhả đã tham chiếu pha.
- `outputs`: tải riêng cho mỗi cổng. Với sáu cổng đồng bộ, P là khoảng trễ từ cổng lõi ra pad/vỏ/đường truyền đến chân host; S_F và H_F là setup/hold tại biên FPGA, kể cả hiệu ứng routing/skew tương ứng. Output min = Cmin + Pmin − H_F; max = Cmax + Pmax + S_F. S_F/H_F phải khai báo rõ, có thể mang dấu; các trễ vật lý, tải, slew và dự phòng yêu cầu dương. Các khoảng min/max cần bao cả sườn lên và xuống. Không đổi dấu hold lần nữa.
- `uncertainty_ns`: setup và hold riêng cho ASIC → ASIC, TX → ASIC, ASIC → RX, gồm dự phòng còn lại sau chuẩn hóa biên. Đặc biệt phải xử lý phần sai lệch duty liên quan các đường nửa chu kỳ; kiểm xung riêng không tự ràng buộc các đường đó. Không đếm jitter hai lần. Các điều kiện chưa biểu diễn được cần thêm kịch bản, không điền số giả để chạy.

## Kiểm phần mềm đã chạy

OpenSTA 2.6.0, nguồn clock lý tưởng, không CTS/SPEF. Liberty ghép thử: cell 9T SS 1,62 V/125 °C; SRAM22 SS 1,60 V/100 °C; OpenRAM TT 1,80 V/25 °C. Đây không phải góc signoff. Cả hai mode giả lập đều khớp 11 cổng, 7.551 chân clock, sáu đầu ra có đủ min/max và cùng danh tính điểm cuối trên cả hai chiều min/max. Ba tập chân async 2 + 145 + 3.065 phủ đúng 3.212 RN/SN, không trùng. Kiểm tên loại recovery/removal trên đường mẫu từ mỗi nguồn; không diễn giải là đạt slack. Các đếm này nói về đường được phân tích, không phải số lỗi hay bao phủ mọi đường.

Kiểm 30 bảng cạnh mỗi mode, gồm ghép nguồn/đích, dấu của uncertainty, delay I/O và một số cung OpenRAM bank 0. Tiêu đề chung OpenSTA có thể ghi “falling edge-triggered” cho macro; dòng clock thực tế tại clk0 và cung setup_rising/hold_rising cho biết lệnh/dữ liệu được kiểm ở **cạnh lên**. Q được phát ở **cạnh xuống**, tới FF cạnh lên. Không đổi pha chốt đầu vào để khớp tiêu đề. Danh tính endpoint CSB0, WEB0, DIN0[31] được kiểm đủ tám bank. Không thay cho phân tích P1, mọi cung SRAM22 hoặc thiết kế FPGA phía bên kia.

Ba cảnh báo điểm cuối vẫn để lộ: `irq_gemm` không có deadline và hai đầu buộc mức cao `_104690_/D`, `u_soc.core.u_operand.ram/rstb` cần xét tie-cell, nguồn và triển khai. Không dùng ngoại lệ để che. Mỗi mode kiểm 89 trường hợp thiếu một khóa lá và 294/295 trường hợp số, giới hạn hoặc pha sai. Xem `evidence.txt`; **không suy ra tần số đạt được**.

### Kiểm bổ sung ở bản 2

Bộ kiểm loại nhãn bắt đầu bằng `SYNTHETIC` sau khi bỏ khoảng trắng hai đầu và chuẩn hóa hoa/thường. Trước khi xuất SDC, kiểm trực tiếp các chuỗi số đã định dạng của cả ba clock, kể cả phép làm tròn bảo thủ ở dạng nhị phân 32 bit theo ns và s. Yêu cầu cạnh lên ASIC bằng 0, cạnh lên TX/RX lớn hơn 0 và với mỗi clock: cạnh lên < cạnh xuống < chu kỳ. Thí dụ pha TX = 0,9999999999999999 của chu kỳ 12 ns sẽ tạo hai cạnh cùng in thành 12 ns nên bị từ chối.

Kiểm qua dòng lệnh: 11 trường nguồn cho mỗi mode và 6 trường hợp TX/RX suy biến của target12 đều trả lỗi đúng nguyên nhân, không xuất ký tự SDC nào. Hai cặp pha thử 0,999/0,001 và ngược lại vẫn qua kiểm tra thứ tự; không suy ra khả thi về điện. Hai tệp SDC thử và 60 bảng cạnh OpenSTA không thay đổi so với bản đầu. Không có điều chỉnh timing vật lý.

## Lặp lại trong thư mục phụ lục

`REPO` là bản nguồn đúng commit trên, `MAP` là thư mục ánh xạ `map/r4_standalone`, `SRAM_VIEWS` chứa hai thư mục macro với đường dẫn tương đối trong `sources.json`. Nếu dùng export chỉ có front-end và vendor, `OLD_SDC` trỏ tới đúng tệp SDC cũ để đối chiếu hash, không nạp vào OpenSTA.

```sh
export REPO MAP SRAM_VIEWS
sha256sum -c SHA256SUMS
python3 -B check.py
```

Lệnh kiểm tự tạo dữ liệu **giả** trong thư mục tạm, chỉ đọc netlist và Liberty, không sửa thiết kế hay xuất SDC dùng thật. Không gọi riêng `probe.tcl` với tệp bên ngoài. Có thể thấy cảnh báo khởi động tclreadline khi thiếu tiện ích nhập tương tác, không phải kết quả timing. Chỉ đối chiếu trên bộ công cụ và dữ liệu đã ghi; nếu tên, nguồn, mode hoặc công cụ thay đổi, phải xét lại.
