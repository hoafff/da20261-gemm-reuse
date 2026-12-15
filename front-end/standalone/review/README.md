# DA20261 Compact V4: phản biện khởi động qua chân chip

## Quyết định và phạm vi

Phương án thử là **top số độc lập, nạp từ host đồng bộ**. Không cần harness có sẵn. Sau mỗi lần mất điện hoặc reset cần nguồn ảnh tin cậy bên ngoài và một clock liên tục. Không có flash hay ROM ứng dụng để tự khởi động khi không nối host. Giao diện nối tiếp đồng bộ không phải UART. CRC kiểm lỗi truyền/lưu, không chứng minh nguồn gốc ảnh, không thay xác thực mật mã. Một ca chạy đúng chỉ là kiểm chứng chức năng, chưa phải kiểm thử sản xuất.

Mốc đối chiếu: `4316a02`, không phải các biến thể tối ưu timing. Rà 56/56 tệp base trong danh mục đầu vào vòng B, bao gồm 33 tệp nguồn filelist Compact, hai macro, các include và tài liệu dựng liên quan. SPEC.md:41 yêu cầu nhận dạng đúng tham số, define, model, công cụ, hash và đầu vào; không chỉ dựa tên filelist. Dùng A_ONLY=RETAIN_A=DMA_E1=1 và cả hai model vật lý ở mức chức năng.

- [SPEC.md:197](../../../SPEC.md#L197) (CMP-BOOT-01) đòi một clock chức năng, reset thấp ít nhất hai chu kỳ, khẳng định bất đồng bộ, nhả qua hai FF, không xóa SRAM khi reset và không hoàn tác giao dịch ghi đã nhận. Cần có đường nạp giữ CPU, kiểm ảnh, cấp dữ liệu, đọc lại, báo lỗi, xử lý quá hạn.
- [VPLAN:170–171](../../../report/verification-plan.md#L170) yêu cầu VT-BOOT với SRAM không xác định, hai firmware cho kết quả khác nhau, ảnh lỗi, reset khi nạp, timeout, đọc qua pin, giữ CPU và fetch đầu hợp lệ. VT-TEST là mục riêng. Không tự thay trạng thái các hàng cũ.
- [SPEC.md:60](../../../SPEC.md#L60) và software/sdk/bsp/ram.ld: ảnh firmware [0,0x1000), đầu mailbox 0x0F80, EXIT 0x0FF8, VALUE 0x0FFC, vùng toán hạng từ 0x1000. Không dùng giá trị EXIT=0 làm đáp số. Khớp quy ước mailbox không có nghĩa đã kiểm đủ SDK.
- Top cũ front-end/rtl/soc/r4_soc.sv:3–21 chỉ có clk/sys_rst_n/irq_gemm. front-end/dv/tb/compact_boot.svh:6–22 nạp SRAM qua cây phân cấp nên không dùng làm bằng chứng cấp nguồn. MCU đặt PC=0 (rtl/mcu/defines/riscv_core_defines.vh:25; rtl/mcu/core/stage_if.v:102–109). rtl/mcu/core/register_file.v:28–34 có initial cho mô phỏng; firmware không được giả định giá trị ban đầu của GPR ngoài x0.
- rtl/soc/fabric/r4_fabric.sv:55–74, rtl/sky130/r4_system_sram.sv:12–38, vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v:49–56,80–113: P0 dùng chung 1RW; P1 đọc lệnh; 8 bank, 512 từ mỗi bank. Model chốt lệnh ở cạnh lên, ghi mảng ở cạnh xuống và trả kết quả đọc sau cạnh xuống cộng delay. DELAY/T_HOLD trong model là giả định mô phỏng, không dùng xác nhận tần số.

## Cách chọn giao diện

| Lựa chọn | Điểm mạnh | Chi phí, giới hạn |
|---|---|---|
| Nạp tuần tự toàn SRAM qua P0, CPU giữ reset | Giữ PC=0, không thay bản đồ chương trình, không cần IP ROM, chỉ có 1 hướng nạp cố định. Có thể phủ đủ 8 bank và đọc lại bằng CRC trước chạy. | Host phải đồng bộ với clock, khởi động mỗi lần bằng cả ảnh kể cả vùng đệm, mux P0 có thể ảnh hưởng timing. Không tự chạy nếu thiếu host. |
| Boot ROM + UART | Host chỉ cần đường nối tiếp bất đồng bộ; ROM bất biến có thể điều khiển loader qua phần mềm. | Phải quyết định vector reset, ánh xạ ROM/SRAM và bàn giao, xây dựng ROM, chia baud, đồng bộ RX và kiểm đường CDC. UART vẫn cần nguồn firmware nếu ROM chỉ có loader. |
| ROM/flash ứng dụng | Tự chạy sau cấp nguồn nếu ảnh nằm trong bộ nhớ không mất dữ liệu. | Khác mục tiêu host-loader. Phải có công nghệ ROM/NVM hoặc bộ nhớ ngoài, quy trình lập trình ảnh và bổ sung kiểm thử. |

## Cửa nghiệm thu cho ứng viên số

| ID | Kích thích hoặc điều kiện | Bằng chứng bắt buộc |
|---|---|---|
| SB-01 | Bật nguồn, giữ reset ≥2 chu kỳ với clock ổn định. Chỉ điều khiển chân top; không nạp ngầm. | SRAM không xác định; không có giao dịch mới, IRQ, dữ liệu ra cũ. Nhả reset đồng bộ. Kiểm ranh giới giữa mô phỏng 2 trạng thái ngẫu nhiên và 4 trạng thái có X. |
| SB-02 | Truyền 4.096 từ 32 bit và CRC32, bit thấp trước, phân cách đúng. | 131.104 nhịp nhận hợp lệ liên tiếp. P0 ghi đúng từng chỉ số 0..4095, đủ byte, chuyển bank đúng 511/512 và 3583/3584. Cấm phát lệnh và giao dịch CPU/DMA trong lúc nạp hoặc kiểm ảnh. |
| SB-03 | Trước khi trao P0 cho SoC | Kiểm toàn bộ ảnh trả về ở P0, bao gồm từ cuối, tránh đọc sớm hơn cạnh ghi vật lý hoặc bỏ sót phản hồi cuối. CRC đọc lại phải khớp. P1 chỉ bắt đầu khi kiểm thành công; fetch đầu tại 0, dữ liệu khớp ảnh. Không cấp thêm quyền nạp khi RUN. |
| SB-04 | Hai ảnh firmware riêng. Thử thay toán hạng và đổi dấu kết quả. | Dựng đáp án INT8 có dấu → INT32 độc lập, từ byte thực trong ảnh. Đếm launch/complete, CPU đọc C và công bố kết quả; để host giải mã EXIT, VALUE và hiệu lực từ các chân, không dùng trạng thái nội bộ để phán PASS. Chỉ ghi nhận ảnh có mã khác nhau là hai firmware. |
| SB-05 | Ảnh hoặc CRC sai; thiếu/thừa bit; bỏ delimiter hoặc rơi valid. | Không RUN, không kết quả hợp lệ. Lỗi ngoài chân giữ đến reset. Không coi CRC nhận từ host là bằng chứng SRAM hoạt động đúng trên mọi mẫu. |
| SB-06 | Reset giữa ảnh, trong pha kiểm lại, khi RUN hoặc trả kết quả. | Hủy khung và trạng thái kết quả cũ, không đòi undo ghi đã chốt; chỉ chạy lại sau ảnh mới hợp lệ từ chỉ số 0. Thử ít nhất reset giữa nạp và nạp lại thành công. Tách kiểm đứt khung khỏi kiểm mất nguồn thật. |
| SB-07 | Không gửi ảnh hoặc gửi ở biên timeout | Với clock còn chạy, chỉ báo hết hạn khi đủ số nhịp chờ đã quy định; nêu rõ cạnh có valid được ưu tiên ra sao. Host có timeout riêng cho chạy và đợi kết quả; giám sát bằng clock chip không phát hiện thiếu clock. |
| SB-08 | Giao thức kết quả | Lấy VALUE từ ghi CPU đủ byte thành công gần nhất, không từ write của loader/DMA. Ghi EXIT đầu tiên đóng băng khung duy nhất. Lấy đúng 65 mẫu ở cạnh công bố (32 bit EXIT, 32 bit VALUE, một cờ đã có VALUE). Cờ chưa có VALUE khác VALUE=0. Reset hủy phần còn lại. |
| SB-09 | Kiểm ngược cơ chế đánh giá | Oracle độc lập phải loại sai dấu, sai thứ tự bit, thiếu bit, sai EXIT, thiếu cờ VALUE, ảnh giữ kết quả cũ. Kích thích giao tiếp chỉ qua chân, có thể quan sát nội bộ thụ động cho bằng chứng bổ sung. Không coi động tác theo dõi là giao diện chip. |

## Điều kiện chuyển sang mức chip

1. Trong phòng lab cần nguồn ảnh, clock và reset ngoài được lựa chọn. Chốt pinout, thời điểm đổi/nhận tín hiệu, startup, mức áp và tốc độ thực. Giao diện một clock không cho phép nối trực tiếp với UART hay GPIO không đồng bộ. Nếu có bộ chuyển nhịp phải đặc tả lại và kiểm CDC/RDC.
2. Sơ đồ chân chức năng là cổng số, không phải chân package. Chốt IP pad và góc công nghệ, pad clock/reset, điện áp lõi và I/O, level shifter nếu cần, ESD, cách ly nguồn, POR/nguồn reset ngoài, chân nguồn/đất, package, hoạt động khi cấp/tắt nguồn. Đo ràng buộc input/output min/max, tải, clock uncertainty, recovery/removal và độ rộng xung. SDC cũ chỉ có clock 12 ns không đủ.
3. Bổ sung manifest top mới, chứng minh tám OpenRAM và một SRAM22 đúng model/chân, pad ring và PDN, rồi đo mới diện tích/timing cả đường loader → P0 và đường CPU/DMA → P0. Cổng trao quyền/reset mới cần timing riêng. Không tái sử dụng WNS, TNS hay GDS của top cũ. Chưa xác nhận Liberty hai macro đúng đồng góc SS 1,62 V/125 °C, range slew/load, GDS/CDL, PEX hay sign-off.
4. [CMP-TEST-01](../../../SPEC.md#L217) cần kế hoạch test clock/reset, scan/ATPG và MBIST hoặc giải pháp tương đương cho cả SRAM hệ thống và SRAM22. Đọc ảnh một lần bằng CRC không thay kiểm tra lỗi nhớ, đo coverage sản xuất hay kiểm logic dưới ATE.
5. Chỉ chốt tape-out với detailed route và fill, RC trích xuất cùng bộ luật phù hợp, STA đa mode/corner, nguồn/IR/EM, DRC, LVS, antenna, density, kiểm pad và điều kiện của bên chế tạo trên đúng bản cuối.

Phạm vi của tài liệu này là ma trận nghiệm thu được rút từ nguồn và thiết kế dự kiến. Kết quả của từng phép đo phải đọc riêng theo log và phiên bản ứng viên; không coi bảng trên là danh sách PASS.

# Cold boot: kết luận kiểm định độc lập

**Đủ bằng chứng cho hai demo host nạp qua pin ở mức RTL.** Đây là top số có nguồn ảnh bên ngoài. Chưa chứng minh boot tự trị, clock 12 ns trên silicon, nhận dạng nguồn ảnh, kiểm thử sản xuất hoặc sẵn sàng tape-out. Không chuyển nhãn tiến độ của các tài liệu gốc.

## Đối chiếu nguồn và ba tầng kiểm tra

1. Khớp 38/38 đầu vào trong BASE.sha256; đối chiếu các nguồn của Compact với danh mục base vòng B. Xem ma trận phía trên. Không thêm đường ghi qua cây phân cấp. File stage.py tạo biến thể tích hợp riêng; đường RUN chọn lại fabric gốc. Boot chỉ ghi P0 theo thứ tự cố định, không nhận địa chỉ từ host. Đường công bố là bản chụp giao dịch CPU đủ byte được chấp nhận vào SRAM tại VALUE/EXIT, không phải cổng đọc tùy ý và cũng không đọc lại nội dung hai ô mailbox sau store.
2. Dùng check_images.py đọc lại **các byte thực** của ảnh gửi, không nhập mã từ trình tạo ảnh. Đối chiếu CRC-32 dạng dịch trái đa thức 0x04C11DB7, đảo bit thích hợp và kiểm vector 123456789 → 0xCBF43926. Giải mã tĩnh tập lệnh RV32I con của hai demo với mẫu trạng thái busy rồi done: địa chỉ thanh ghi, thứ tự cấu hình, polling, đọc C, XOR và mailbox. Kiểm không đọc GPR chưa khởi tạo trên vết đó; đây không phải mô phỏng bộ lệnh tổng quát. Đáp án dùng INT8 có dấu từ hai vùng toán hạng, tích vô hướng theo hàng A × cột B, tổng INT32. Đọc 65 bit theo thứ tự thời gian trên chân: EXIT 32 bit, VALUE 32 bit, cờ có VALUE, mỗi trường bit thấp trước. Sau đó tách riêng phần kiểm chứng bên trong: fetch lệnh đầu, từng cặp địa chỉ và dữ liệu C, số job, IRQ và số đọc DMA.
3. Dùng Icarus 14.0 (devel, s20260301-1560-gfee03c0c0-dirty) chạy probe.py riêng trên wrapper, bộ nạp, fabric sinh từ nguồn và cả tám model OpenRAM. Thay MCU/GEMM bằng nguồn giao dịch mailbox xác định **trong phép kiểm biên này**, không thay trong các phép đo SoC. Không ghi trực tiếp hoặc force mảng SRAM. Để Icarus đọc được model, chỉ dời dòng khai báo mảng lên trước nơi được tham chiếu. Các số đo SoC bốn trạng thái của nhóm triển khai dùng thêm biểu diễn state 4 bit thay cho enum cùng độ rộng và bỏ initial đặt GPR về 0 trong bản sao tạm. Verilator chạy nguồn chức năng gốc và macro không qua các bước chuyển đó.

## Quan sát

| Ảnh | Ma trận hoặc đầu ra | Gói trả về | Từ RUN đến kết quả |
|---|---|---|---:|
| demo0, M=2 N=3 K=5 | C = [[−5559, 9546, −11957], [8316, −5994, −80]] | EXIT=0, VALUE=0x00002912, có VALUE | 146 cạnh |
| demo1, M=1 N=1 K=73 | C = [[−32196]] | EXIT=0, VALUE=0xFFFF823C, có VALUE | 273 cạnh |
| Compact SDK lưu từ trước | 16 job trên 8 hình dạng; 8 IRQ; 35.966 đọc DMA; 6.080 từ C đúng khi đối chiếu thụ động | EXIT=0, VALUE=0x00000000, **không có** lần ghi VALUE | 18.524.350 cạnh |

Mỗi ảnh demo có mã lệnh thực sự khác nhau. Cả hai vết bốn trạng thái khớp kết quả và chu kỳ với mô phỏng hai trạng thái. Mỗi lần nạp hoàn chỉnh ghi 4.096 từ và đọc lại 4.096 từ trước fetch đầu ở 0. Phần bắt buộc của giao thức gồm 131.104 nhịp nhận bit + 1 nhịp kết thúc + 139.264 nhịp đọc lại/kiểm tra = **270.369 cạnh**, chưa gồm reset, chờ host, chạy firmware và 65 mẫu trả về. Đây là số nhịp giao thức, không phải tần số tối đa.

- Các ca SoC: bit sai trong ảnh, bit sai trong CRC, khung thiếu, thiếu phân cách, idle timeout đều không chạy chương trình. Reset khi nạp, khi đang kiểm lại, và tiếp tục đổi chân dữ liệu trong RUN cho kết quả đúng sau nạp hợp lệ. Năm ca từ chối và ba ca phục hồi/cách ly không phải năm hay ba firmware mới.
- Phép thử biên: nhận đúng tại nhịp chờ cuối cùng; nếu vẫn không có ảnh thì timeout ở nhịp 1.048.576. Kiểm đúng thứ tự và dữ liệu tất cả các từ. Ở ba ca đọc lại, lần lượt làm nhiễu tín hiệu trả về ở bit cao nhất từ cuối, X tại từ đầu, Z tại từ 2047. Cả ba đều bị từ chối. Các nhiễu này đặt trong **vỏ thử** giữa P0 và bộ nạp, không phải sự cố quan sát trên chip. Kiểm thêm ghi VALUE nhiều lần, ghi không đủ byte, thiếu VALUE, mã EXIT khác 0, EXIT lặp lại và reset trong lúc phát gói. Không kiểm clock dừng hoặc mọi thời điểm reset bất đồng bộ trên silicon.
- Đối chứng âm của trình kiểm: đảo riêng từng bit trong 65 bit, thiếu/thừa bit, đảo thứ tự toàn gói hoặc riêng VALUE, 69/69 ca bị bắt trên mỗi demo. Hoán vị hai địa chỉ C của demo0 không thay XOR. Chỉ kiểm từng địa chỉ bằng log quan sát thụ động mới phân biệt được ca đó. Do vậy không mô tả VALUE là bằng chứng đầy đủ cho mọi phần tử C hoặc là chữ ký chống giả mạo.
- Không có kiểm định tính hợp lệ nội dung tùy ý. Host phải tin cậy, đồng bộ clock, kiểm CRC phía gửi và có giới hạn chờ kết quả độc lập. EXIT là tín hiệu phần mềm; một firmware có CRC đúng nhưng không bao giờ ghi EXIT cần được host xử lý bằng timeout và reset.


# Kiểm tra độc lập: bộ nạp nối tới các chân bộ nhớ sau ánh xạ

**Phạm vi:** đúng netlist `r4_standalone.v` có SHA-256 bắt đầu bằng `7c223b56a450f1af`, cùng Liberty cell 9T trong mục `lec_audit.log` trong `../evidence/review.txt`. Không dùng số liệu layout của top cũ. Đây là hai phép kiểm khác nhau.

## 1. Từ RTL riêng của bộ nạp đến netlist cả hệ thống

Không dùng BLIF của đợt CEC để lập bài toán này. Đọc riêng `r4_serial_boot.sv` bằng slang, hạ tiến trình và toán tử nhưng **không** mã hóa lại FSM. Ở phía kia, đọc lại Verilog đã ghi ra, giữ từng cell theo cổng vật lý. Lấy trực tiếp hàm logic của 27 loại cell tổ hợp và thuộc tính của 3 loại FF từ Liberty. Với FF hai đầu ra, QN là phủ định của Q, không phải một trạng thái độc lập. Có 846 QN có tải logic thực.

- Đối chiếu cấu trúc hai FF đồng bộ nhả reset, CK, RN/SN và giá trị reset. Thanh ghi nhả SoC là `boot_run`. Khi reset, RTL về IDLE và netlist đặt đúng bit IDLE. Tại điểm cắt của bộ nạp có 140 bit RTL và 145 bit sau ánh xạ: phần khác mã là 4 bit pha nhị phân so với 9 bit one-hot. Thứ tự mã RTL theo vị trí bit nóng 0…8 là 0, 8, 4, 2, 6, 1, 5, 3, 7, kiểm lại từ log tổng hợp.
- Với bất kỳ pha one-hot hợp lệ, ghép các bit ngoài pha theo tên/chỉ số; ràng buộc cùng dữ liệu đọc về từ P0. Kiểm toàn bộ 145 đầu D sau đổi mã và điều kiện pha kế tiếp vẫn hợp lệ. Kiểm 48 bit tín hiệu có tên: ready, RUN, error, timeout, địa chỉ và dữ liệu ghi. Trong số này có bit cùng tên nối trực tiếp Q, không tính như 48 chức năng độc lập. Mỗi đầu vào không xác định của mux phía RTL được cấp một biến Boolean tự do riêng. Đó là 859 biến, không phải mô phỏng bốn trạng thái.
- Khi `boot_run=0`, so trực tiếp trên **tám bank**: mỗi bank 48 bit gồm csb0, web0, bốn bit mask, chín bit địa chỉ, 32 bit dữ liệu và csb1. Đối chiếu thêm D của read0 và ba bit bank0. Với mọi giá trị Q trả về của tám macro, so 32 bit mux đọc P0 và 32 bit D của held0 theo quy ước chọn bank và giữ mẫu. Không giả định SRAM đã được nạp trước, không chứng minh nội bộ SRAM.
- Khi `boot_run=1`, so hai bản tổ hợp có chung các trạng thái còn lại và cùng đáp ứng SRAM, nhưng thay đổi độc lập hai đầu host và 144 bit Q khác của bộ nạp. Rà 519 đầu vào macro, 7.389 đầu D ngoài bộ nạp, hai chân kết quả và IRQ. 344 đầu vào macro và 4 đầu D có đường phụ thuộc cấu trúc cần SAT; các đầu còn lại không có đường từ nguồn đã thay đổi. Kết luận là tính cách ly **trong chu kỳ hiện tại**, không phải kiểm mọi tình huống reset hay trục trặc trạng thái.
- Mệnh đề “có ít nhất một sai khác” vô nghiệm. Có nghiệm đối chứng cho cả 16 phép làm sai tiêu chí so sánh: đảo bit kế tiếp của RUN, CRC và pha; đổi lựa chọn từng bank trong lúc ghi; đổi cực ghi, bit địa chỉ, bit dữ liệu, cho P1 hoạt động và đổi bit đường đọc. Thêm chín nghiệm cho biết không pha hợp lệ nào bị loại khỏi bài toán. Đây không phải độ phủ lỗi silicon; chín mã pha có thể gán được trong bài toán một bước không chứng minh từng pha đều đạt tới được bằng một chuỗi kích thích.

## 2. Toàn bộ điểm cắt của hai mạng pre-ABC và mapped

So riêng `early.json` trước dffunmap với Verilog ánh xạ đọc lại: ghép hai chiều 7.534/7.534 Q theo mọi tên/chỉ số công khai chung. Không chấp nhận Q mơ hồ, lặp hoặc không có đối ứng. Đối chiếu lớp FF, clock và nguồn điều khiển bất đồng bộ: 2 tại sys_rst_n, 145 tại boot_rst_n, 3.065 tại boot_run. Còn 4.322 FF không có reset bất đồng bộ, trong đó 2.560 có reset đồng bộ có điều kiện cho phép ở mô tả trước ánh xạ; logic đó phải được so ở D.

`audit_blif.py` đọc lại hai mạng BLIF và bảng cặp do luồng CEC tạo. Đối chiếu mọi dòng ghép Q, hướng, thứ tự bit, tín hiệu và bảng chân trị của từng cổng với hai JSON ngay trước khi cắt. Đầu vào ghép chung: 4 chân ngoài, 7.534 Q, 544 bit trả về của chín SRAM. 203 nhánh X của mux bên tham chiếu là đầu vào Boolean riêng, không ép 0. Đầu ra: 7 chân ngoài, 7.534 D, 7.534 CK, 3.212 RN/SN và 519 bit vào chín SRAM, tổng 18.806. Các chân lặp clock hoặc cùng net vẫn là các vị trí cổng, không phải 18.806 chức năng độc lập.

**Kết quả CEC sau khi kiểm cả log bộ giải:** thử ban đầu trên toàn mạng vượt giới hạn 240 giây, không tính là đạt. Sau đó chia danh sách đầu ra thành 21 nhóm. `audit_parts.py` xác nhận cả 42 tệp BLIF của các nhóm giữ nguyên từng byte phần khai báo đầu vào và logic của hai mạng gốc, chỉ thay danh sách đầu ra. 21/21 nhóm có mã thoát 0 và kết luận tương đương của ABC, không trùng, không sót bất kỳ đầu ra nào trong 18.806 đầu ra. Đây là đối chiếu độc lập hồ sơ bằng chứng CEC của đợt chia nhóm, không tuyên bố chạy một bộ giải tương đương toàn chip khác.

Kiểm 6/6 đối chứng âm: từng bản thay đổi đúng một ký tự để đảo một đầu so sánh (RUN, dữ liệu kết quả, chọn P0 bank 0, CK/D/reset của FF đầu tiên trong bảng ghép). Đọc lại 8.285 bit kích thích của mỗi phản ví dụ ABC, tự tính lại hai đồ thị BLIF chưa sửa và đối chiếu toàn bộ 18.806 kết quả trước khi đảo. Mỗi trường hợp chỉ khác đúng chân chủ ý theo log. Không suy rộng thành độ phủ lỗi RTL.

**Giới hạn:** toàn bộ đợt CEC bắt đầu ở mạng công nghệ độc lập đã tổng hợp trước ABC, không bắt đầu ở mã RTL thô. Tiền đề là cùng trạng thái Q tại điểm cắt và đáp ứng SRAM giống nhau. Có 1.024 bit thanh ghi GPR mang thuộc tính khởi tạo 0 ở phía tham chiếu mà netlist không còn mang; không thể suy ra chúng có giá trị 0 khi cấp nguồn. Thử nghiệm bốn trạng thái bỏ initial GPR trong bản sao tạm chỉ là bằng chứng riêng cho hai demo.


Các lệnh chạy riêng: [mô phỏng và kiểm ảnh](../README.md), [đối chiếu SAT và CEC](../lec/README.md).
