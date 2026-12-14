# DA20261 · Đặc tả hệ thống và RTL A1-Compact

**Bản rà soát 4 · 14/12/2026 · DUT `r4_soc` · Nền nghiên cứu cục bộ `7600d0367defcf5814fd5086ee0b69fdc11df94f` · Chưa đóng băng RTL**

[Luận điểm và đối chứng](report/luan-diem-compact.md) · [vPlan](report/verification-plan.md) · [Truy vết yêu cầu](report/vplan/compact-traceability.csv) · [Sổ bằng chứng](evidence/compact/rtl-study/README.md) · [Nguồn r4.5](UPSTREAM.lock)

<a id="compact-scope"></a>
## 1. Bài toán và phạm vi

MCU thực hiện suy luận INT8 trên 16 KiB RAM chung. Mỗi lần nạp lại dải A cho panel cột tiếp theo chiếm băng thông cổng dữ liệu P0 mà MCU, reader và writer cùng dùng. Mục tiêu là tính đúng GEMM, tránh nạp A lặp lại khi vừa SRAM 512 B một cổng và xác định khi nào giảm lưu lượng chuyển thành giảm chu kỳ. Các yếu tố chi phối gồm kích thước dải thực, số panel cột, bộ đọc và lịch phần mềm. A1-Compact là bản tích hợp để nghiên cứu các điều kiện này.

**Tình huống sử dụng.** Đồ án nhận từng ô chữ số nhị phân 32×32 đã tách sẵn. MCU đếm pixel theo ô 4×4, tạo 64 đặc trưng, gọi GEMM cho hai lớp dense 64→32→10 và tự thực hiện bias, ReLU, lượng tử hóa lại và chọn nhãn. Ranh giới chấp nhận của IC-OCR-01 là năm vùng dữ liệu khớp mô hình độc lập. Chất lượng phân loại so với nhãn thật được báo riêng. [Bố trí RAM, dữ liệu UCI và các mode](software/apps/optdigits_mlp/README.md)

**Lý do chọn đối chứng.** Hai lớp trên cho phép đo giữ A ở bốn và hai panel cột nhưng đều có K≤64. Muốn phân biệt cách xếp liền và cách chia đôi phải thêm ca K>64 ở hai phía ngưỡng dung lượng. Do đó đánh giá ứng dụng và thử nghiệm biên là hai phần bắt buộc của lập luận trong tài liệu này.

**Ca phân biệt trên dữ liệu thật.** Dùng đủ 76 hệ số Fourier của UCI Multiple Features để phân loại theo tâm gần nhất trong 10 lớp. Mỗi lô tạo một GEMM (M,10,76). Dải cuối 5 hoặc 6 hàng vừa 512 B khi xếp liền, 7 hoặc 8 hàng tràn, còn 1–4 hàng vừa cả hai cách. Đây là workload bổ sung do nhóm xây dựng để kiểm giả thuyết ở K>64. IC-OCR-01 vẫn đánh giá ứng dụng Optdigits riêng. [Giao thức và dữ liệu](research/compact-digits/README.md)

**Phạm vi bàn giao hiện tại** gồm cấu hình dựng, lập trình MCU, giao thức các khối, RTL, mô phỏng, formal có giới hạn và phương pháp đo. Đầu vào là firmware cùng dữ liệu hợp lệ trong RAM. Đầu ra là C trong RAM hoặc trạng thái lỗi có thể chẩn đoán. Với ứng dụng, MCU xử lý tiếp và ghi nhãn. Quy trình nạp sau cấp nguồn và kiểm thử sản xuất vẫn là trách nhiệm tích hợp đang mở ở §9.

**Thứ tự áp dụng.** Trong phạm vi Compact, các điều khoản thay đổi dưới đây có hiệu lực trước phần tương ứng của [System SPEC 2.0-r4.5](reference/r4.5/SPEC.md). Các quy tắc không đổi của r4.5 tiếp tục ràng buộc theo từng ID. Bảng CSV ghi rõ phần kế thừa, phần thay đổi, đối chứng lịch sử và nghĩa vụ ngoài đợt này. Mọi mô tả TK32, E2, chia SRAM A/B hoặc chỉ số chunk trong hình minh họa Base phải đọc theo profile gốc. Kết quả đo, testbench và chú thích nguồn không tự sửa yêu cầu. Nếu phát hiện lệch, giữ log, ghi chênh lệch và mở lại ID tương ứng.

Đơn vị là byte 8 bit, word 32 bit, little-endian, địa chỉ theo byte trừ khi ghi chỉ số word. Kích thước luôn theo thứ tự (M,N,K). Tín hiệu lấy mẫu ngay trước cạnh lên. Giao dịch valid/ready chỉ xảy ra khi cả hai bằng 1 tại cùng cạnh sau nhả reset. `launch` là START hợp lệ được nhận. `complete` chỉ do controller hệ thống sinh.

<a id="compact-build"></a>
## 2. Cấu hình được phép dùng làm bằng chứng

**CMP-CFG-01.** Bản đích phải có [filelist Compact](front-end/rtl/compact.f), [top](front-end/rtl/soc/r4_soc.sv), ba tham số bằng 1 và các module trong dòng đầu. Đường dẫn trong filelist tính từ `front-end/`. Khi mô phỏng tích hợp, định nghĩa `R4_MACRO_SIM` và biên dịch hai model [SRAM22](vendor/sky130-sram/sram22/sram22_128x32m4w8.v) và [OpenRAM](vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v).

| Profile | Filelist | A_ONLY / RETAIN_A / DMA_E1 | Core, reader và lịch | Vai trò |
|---|---|---|---|---|
| **A1-Compact** | `rtl/compact.f` | **1 / 1 / 1** | `rtl/compact`, TK64, B stream, giữ khi `rm×K≤512`, adapter `rtl/sky130` | Đích tích hợp |
| Compact nạp lại | `rtl/compact.f` | 1 / 0 / 1 | Cùng phần cứng, đọc lại A cho mỗi panel cột | Đối chứng giữ A |
| Base | `rtl/soc.f` | 0 / 0 / 0 | TK32, E2, lưu cả A và B, RAM hành vi | Mốc DEC-23 của r4.5 |
| Reload / Retain | `rtl/soc.f` | 1 / 0 / 1 hoặc 1 / 1 / 1 | Reader cũ, TK64, giữ khi K≤64 nếu bật | Bảng sáu đường lịch sử |
| Chia đôi đối chứng | Bản dựng riêng từ `rtl/compact.f` | 1 / 1 / 1 | Nếu K>64, nền đoạn hai là 64 word và chỉ giữ khi rm≤4 | Cô lập chính sách xếp A |

**Nhận dạng decoder.** Cấu hình C chọn duy nhất [decoder Compact](front-end/rtl/compact/instruction_decoder.v), SHA-256 `49a482398e493ef885627f567a290c7c64a213e7e98d5e965235d56384136a32`. Cấu hình D đổi đúng nguồn đó sang [decoder gốc](front-end/rtl/mcu/core/instruction_decoder.v) của `soc.f`. D tái hiện lỗi lịch sử. Giữ riêng nguồn đo Q1–Q3 và hai trace VWW trước sửa. VT-UCI và hồi quy Compact lần bốn dùng C. Cấm biên dịch cả hai định nghĩa cùng lúc.

Với IC-REUSE-02, nền thứ hai bằng 16×rm chỉ áp dụng khi dải vừa và được giữ. Khi tràn, cả hai đoạn lần lượt dùng nền 0 như §4.

Mỗi kết quả phải ghi revision và thay đổi chưa commit, filelist, tham số, define, hash mã RTL và model, TB, oracle, công cụ, firmware và đầu vào liên quan. Với biến thể phải ghi cách tạo và khác biệt. `ABI_VERSION=0x80030001` dùng chung với nhiều bản TK64. Sáu word nhận diện xác nhận giao diện phần mềm, không phân biệt các chính sách giữ A. Tham số mặc định của top cũng không chọn Compact. Không dùng riêng ABI hay riêng filelist để nhận dạng phép đo.

<a id="compact-data"></a>
## 3. Dữ liệu, số học và không gian địa chỉ

**CMP-DATA-01.** Với `1≤M,N≤32` và `1≤K≤128`, mỗi C[i,j] phải bằng tổng theo t từ 0 đến K−1 của `signed8(A[i,t]) × signed8(B[t,j])`. Không cộng C cũ, không bão hòa, bias hay requantize trong GEMM. Các phép đó thuộc phần mềm. Bốn Dot4 tính microtile 2×2 trên nhóm tối đa bốn t. Lane thừa được điền 0. INT8×INT8 có miền [−16.256,16.384]. Dot4 cần signed 18 bit vì đạt +65.536. Toàn K nằm trong [−2.080.768,2.097.152], tích lũy signed 32 bit chính xác. Mỗi vị trí hợp lệ chỉ nhận một lần đóng góp từ mỗi nhóm K4. Đầu ra không có phần tử đệm.

| Đối tượng | Địa chỉ phần tử | Kích thước bảo vệ | Quyền trong job |
|---|---|---|---|
| A | `A_BASE+i×K+t` | `round4(M×K)` | DMA đọc |
| B | `B_BASE+t×N+j` | `round4(K×N)` | DMA đọc |
| C | `C_BASE+4×(i×N+j)` | `4×M×N` | DMA ghi đủ word |

Ba base phải căn **8 B**. `round4(x)=4×ceil(x/4)` áp dụng một lần cho toàn object. Hàng liên tiếp không chèn padding. Với M=N=K=3 và A=0x1000, hàng thứ hai bắt đầu ở 0x1003, vùng khóa A là [0x1000,0x100C). Byte dư trong word RAM không tham gia phép nhân. Kiểm tra toàn bộ bit của trường cấu hình trước khi thu hẹp, cộng với 33 bit, cận cuối loại trừ ≤0x4000. Các khoảng phải đôi một rời nhau. Hai vùng chạm cận hợp lệ. C=0x3004 bị lỗi căn.

Ở (32,32,128), cả A, B và C đều dài 4.096 B. Còn đúng 4.096 B cho mã, stack, ISR và mọi dữ liệu khác. Một C tham chiếu đầy đủ sẽ chiếm hết phần còn lại. Đối chiếu trên host hoặc kiểm theo từng phần và ghi rõ chi phí khi dùng MCU.

**CMP-MEM-01.** P0 chia sẻ CPU data và DMA, 1RW có bốn byte enable. P1 chỉ fetch. RAM logic 4096×32 ánh xạ tám bank 512×32, bank theo byte address[13:11], hàng theo [10:2]. SRAM toán hạng 128×32 1RW độc lập, chỉ core điều khiển. Khi có khóa, CPU không được load/store hoặc fetch trong các khoảng đã chốt, kể cả byte đệm. Lỗi quyền không gây truy cập mảng. Khi P0 ghi trùng word fetch hợp lệ, hoãn P1 và lấy lại dữ liệu mới nếu lệnh còn cần. Read/read cùng word được phép. Loại response fetch mất hiệu lực khi redirect hoặc đổi quyền. Mỗi yêu cầu đọc mảng ở cạnh e trả đúng word, đúng owner tại cạnh e+1 cho bên sẵn sàng nhận. Giữ ổn định dữ liệu chờ. [Fabric](front-end/rtl/soc/fabric/r4_fabric.sv) · [Adapter](front-end/rtl/sky130/r4_system_sram.sv)

[Linker](software/sdk/bsp/ram.ld) dành [0,0x1000) cho mã, BSS, stack và mailbox. PC reset 0, `__bss_end≤0x0B00`, stack user 0x0D00, stack IRQ và đầu mailbox 0x0F80, exit/value 0x0FF8/0x0FFC. [Driver](software/sdk/bsp/job.c) yêu cầu `base≥__operand_floor=0x1000`. Phần cứng cho phép địa chỉ thấp nếu thỏa các kiểm tra trên. Firmware tin cậy quản lý mọi vùng đang sống kể cả khi IRQ. Đường ghi APB trực tiếp phải tự bảo đảm không đè mã, stack, ISR, dữ liệu chẩn đoán hoặc mailbox còn dùng. Kiểm khóa theo descriptor không cung cấp cách ly với firmware không tin cậy.

<a id="compact-strip"></a>
## 4. Lịch panel và vòng đời toán hạng

**CMP-STRIP-01.** Đánh số từ 0. Duyệt `m0=0,8,…`, trong mỗi dải duyệt `n0=0,8,…`, trong mỗi panel duyệt `k0=0,64,…`. Đặt `rm=min(8,M−m0)`, `rn=min(8,N−n0)`, `rk=min(64,K−k0)`. Panel `p=(m0/8)×ceil(N/8)+n0/8`, chunk `c=k0/64`. Tổng panel 1…16, mỗi panel có 1 hoặc 2 chunk. Mỗi nhóm K4 có `kg=min(4,rk−kb)`, kb tăng 4 từ 0 trong từng chunk.

| Điều kiện | Panel cột đầu của dải | Các panel cột sau cùng dải | Nền A theo word |
|---|---|---|---|
| K≤64 | A0, B0 | B0 | 0 |
| K>64 và rm×K≤512 | A0, B0, A1, B1 | B0, B1 | 0 và `16×rm` |
| rm×K>512 | A0, B0, A1, B1 | A0, B0, A1, B1 | 0 cho từng đoạn, ghi đè sau khi hết người dùng |

A0/A1 là các frame A, B0/B1 là các frame B. Với N≤8 chỉ có cột đầu. Dải mới, lệnh mới hoặc reset làm mất hiệu lực quyền dùng lại. Sau lỗi không được dùng phần SRAM cũ như dữ liệu hợp lệ của job sau. Không giữ một phần dải tràn. Một frame A lưu liên tiếp `rm×rk` byte, byte q ở word `base+floor(q/4)`, lane `q mod 4`. Phải giữ carry để kiểm 0…127 trước khi thu hẹp địa chỉ. Đoạn đầu đủ 64 cột K dùng 16×rm word. Đoạn hai vừa khi tổng số word ≤128. Ví dụ rm=7, K=73 dùng [0,112) và [112,128). K=74 phải nạp lại. [Hàm địa chỉ](front-end/rtl/compact/r4_a_pack.svh) · [Reader](front-end/rtl/compact/r4_reader.sv) · [Core](front-end/rtl/compact/r4_core.sv)

**CMP-STREAM-01.** Reader gom A theo hàng i rồi t và B theo t rồi j từ tọa độ toàn ma trận. Mỗi frame B có `rk×rn` byte, core tiêu thụ từng nhóm `kg×rn` byte vào slab B trực tiếp. Khi còn nhóm kế thì nhóm hiện tại luôn là bội của 4 byte. B không chiếm word của SRAM A. Không ghi đè slab trước commit cuối của nhóm. Core chỉ đọc hoặc ghi một word SRAM toán hạng mỗi cạnh, theo phase và owner hợp lệ.

- Command có M/N/K mỗi trường 16 bit. Chỉ nhận khi `cmd_valid && cmd_ready`. Command native sai kích thước báo mã 1. Giao diện APB phải chặn cấu hình sai trước command.
- Mỗi beat có data 32, keep 4, last 1. Byte thấp đi trước, keep đủ là 0xF, đuôi 1/2/3 byte là 1/3/7, byte không giữ bằng 0. Frame mới bắt đầu ở beat mới. `in_last` chỉ ở beat cuối B của chunk và panel cuối. Không điền frame A giả khi dùng lại. Giữ payload và valid qua stall, không vượt credit kể cả khi prefetch.
- Mỗi panel có `ceil(rm/2)×ceil(rn/2)` context sống mỗi nhóm, ID `4×floor(i_local/2)+floor(j_local/2)`. Chốt thẻ panel, chunk, nhóm và context qua pipeline. Mỗi issue hợp lệ cập nhật đúng một lần, đúng dấu vào C của panel đang sở hữu. Chỉ clear C đầu panel, giữ tổng qua cả hai chunk. Nhả context khi C cuối panel đã vào FIFO. Trách nhiệm ghi RAM còn ở writer.
- Xuất `rm×rn` word C theo hàng trong panel, `out_keep=0xF`. `out_last` đúng một lần ở phần tử cuối job. `native_done` một chu kỳ ngay sau handshake output cuối hợp lệ. Giữ quy tắc lỗi ở §7.
- Ngân sách logic tối thiểu theo khai báo gồm SRAM 512 B, accum 16×4×32 bit = 256 B, slab A+B 64 B, hai FIFO 2×37 và 8×37 bit, thanh ghi operand pipeline 2×64 bit và bốn tổng 18 bit. Ngoài ra có thẻ, valid, scoreboard, cache/pack, slot writer, record DMA, bộ đếm và mux. Không dùng 512 B làm tổng storage hoặc diện tích.

<a id="compact-dma"></a>
## 5. DMA, bộ nhớ và kết thúc lệnh

**CMP-E1-01.** [Issuer](front-end/rtl/gemm/dma/issuer/r4_issuer.sv) có tối đa một giao dịch DMA đã nhận chưa trả. Khi chọn record mới, ghi C ưu tiên đọc A/B. Kiểm tag, địa chỉ căn word, không overflow và cả word nằm trong đúng object trước offer. `take_r/take_w` dành chỗ ngay khi offer xuất hiện. `req && ready` mới là giao dịch được nhận. Khi bị giữ, không thay địa chỉ, loại, dữ liệu hay tag bằng yêu cầu mới. Response chỉ trả cho khoản nợ có trước cạnh. Sai owner hoặc response mơ hồ phải báo lỗi nội bộ.

Với E1, ở cạnh nhận response đúng owner và thành công, DMA có thể đưa yêu cầu kế nếu có ứng viên hợp lệ. Việc nhận còn phụ thuộc credit, turn CPU/DMA và ready. Response lỗi không cho thay nợ ở cạnh đó. CPU giữ quy tắc không thay cùng cạnh. Nếu hai yêu cầu hợp lệ liên tục cùng đủ điều kiện, fabric cấp luân phiên theo turn. Mỗi cạnh nhiều nhất một access thực trên P0. Không mặc định DMA đạt một word mỗi chu kỳ.

Trong top này, `c_rsp_ready=d_rsp_ready=rst_n`. Sau reset và trong chế độ hoạt động bình thường, nếu DMA đưa yêu cầu, không có lỗi trả về và bị từ chối ở cạnh e vì tranh P0, fabric phải sẵn sàng ở e+1. Issuer giữ yêu cầu qua cạnh chờ. CPU có bảo đảm tương ứng khi chưa có response CPU. Quy tắc áp dụng tại đầu vào fabric, không tính từ khi reader hoặc writer mới muốn phát giao dịch. Không áp dụng khi cố ý cắt credit hoặc giữ response ngoài hợp đồng.

**CMP-DONE-01.** Beat B cuối chunk cuối của panel được nhận cấp quota `rm×rn` word C. [Writer](front-end/rtl/gemm/dma/writer/r4_writer.sv) dùng một slot, chốt tọa độ, dữ liệu và cờ kết thúc tới response. Không vượt quota, không nhận từ panel kế trước commit panel hiện tại. Mọi job thành công phải ghi đúng M×N địa chỉ C phân biệt, đúng một lần mỗi địa chỉ, không sửa guard. `panel_ack` yêu cầu ACK ghi OK khớp record của word cuối panel, đúng số thứ tự và không fatal. `PANELS.COMPLETED` chỉ tăng khi đó.

Chỉ `complete` được chuyển sang SUCCESS. Điều kiện gồm ACTIVE, không fatal, đã ghi nhận đúng native done, core hết busy và sẵn sàng, reader kết thúc, không command/input/output còn phải chuyển, đã commit đủ panel và hết offer/nợ DMA sau cạnh. ACK cuối hợp lệ có thể đóng slot cuối và đủ panel ngay trên cạnh này. Không dùng riêng native done, beat C cuối, hoặc MEM_QUIET làm điều kiện tái sử dụng C.

<a id="compact-csr"></a>
## 6. APB và giao diện lập trình

**CMP-CSR-01.** Cửa sổ 4 KiB từ `0x40001000`, offset 12 bit, dữ liệu 32 bit, PSTRB 4, PREADY, PSLVERR. [Bridge](front-end/rtl/mcu/bus/apb_bridge.v) tạo SETUP rồi ACCESS. [Slave](front-end/rtl/gemm/control/r4_control.sv) sẵn sàng ngoài reset, không chèn wait. Chỉ ACCESS kết thúc mới có hiệu ứng, đọc lấy giá trị trước cạnh. Sai thiết bị APB trả lỗi. Offset phải căn 4 và thuộc đúng bảng. Đọc WO, ghi RO, đọc có PSTRB khác 0, ghi 1 vào bit reserved đã strobe hoặc đọc HI chưa có mẫu đều lỗi. Dữ liệu đọc lỗi bằng 0. Kiểm quyền trước no-op. CFG merge byte được strobe, ghi khi lock bị lỗi kể cả strobe bằng 0. COMMAND chỉ xét bit đã strobe. START=0 hợp lệ là no-op. [Bảng máy đọc được](report/vplan/compact-csr.csv)

| Offset hex | Thanh ghi | Quyền | Reset hex | Ý nghĩa |
|---|---|---|---|---|
| 0x000 | DEVICE_ID | RO | 0x44413236 | DA26 |
| 0x004 | ABI_VERSION | RO | 0x80030001 | ABI nghiên cứu |
| 0x008 | CAPS | RO | 0x0000707F | Bit 15 tắt |
| 0x00C | GEOMETRY | RO | 0x40080802 | 2×2, 8×8, TK64 |
| 0x010 | LIMITS | RO | 0x00802020 | M/N/K tối đa |
| 0x014 | MEM_INFO | RO | 0x10048001 | 1×128 word, RAM chung 16 KiB |
| 0x018 | COMMAND | WO | 0x00000000 | Bit 0 START |
| 0x01C | STATUS | RO | 0x00000028 | Trạng thái và phase |
| 0x020 | DIM_M | RW | 0x00000000 | Số hàng |
| 0x024 | DIM_N | RW | 0x00000000 | Số cột |
| 0x028 | DIM_K | RW | 0x00000000 | Chiều tích lũy |
| 0x02C | A_BASE | RW | 0x00001000 | Địa chỉ A |
| 0x030 | B_BASE | RW | 0x00002000 | Địa chỉ B |
| 0x034 | C_BASE | RW | 0x00003000 | Địa chỉ C |
| 0x038 | WD_LIMIT | RW | 0x00002000 | Giới hạn thiếu tiến triển |
| 0x03C | PANELS | RO | 0xFFFF0000 | Tiến độ commit |
| 0x040 | IRQ_PENDING | RW1C | 0x00000000 | Sự kiện, ghi 1 để xóa |
| 0x044 | IRQ_ENABLE | RW | 0x00000000 | Mặt nạ ngắt |
| 0x048 | ERR_CODE | RO | 0x00000000 | Mã lỗi đầu |
| 0x04C | ERR_ADDR | RO | 0x00000000 | Địa chỉ khi hợp lệ |
| 0x050 | ERR_INFO | RO | 0x00000000 | Nguồn và tag |
| 0x054 | PERF_SEL | RW | 0x00000000 | Chỉ số counter |
| 0x058 | PERF_LO | RO | 0x00000000 | Đọc và chốt 64 bit |
| 0x05C | PERF_HI | RO | 0x00000000 | Nửa cao mẫu hợp lệ |
| 0x060 | WD_COUNT | RO | 0x00000000 | Chuỗi thiếu tiến triển |

Ở CAPS, bit 0…6 chỉ DMA, base lập trình được, dense, IRQ, watchdog, PERF64 và guard. Bit 12…14 chỉ RAM chung, một SRAM IP 1RW và native 32 bit. Bit 15 CHUNK_AB bằng 0. GEOMETRY theo byte thấp tới cao là 2,8,8,64. ABI nghiên cứu có bit 31 bằng 1. STATUS[6:0] lần lượt từ bit thấp là BUSY, JOB_DONE, ERROR, READY, FATAL, MEM_QUIET, PERF_SAT. STATE[11:8], DMA_PHASE[15:12]. Các bit khác đọc 0. STATUS lúc nhả reset với peer sẵn sàng là 0x28. PANELS chứa COMPLETED[4:0], TOTAL[12:8], LAST[23:16], CURRENT[31:24]. Chỉ số không tồn tại là 0xFF. Phase 0 ngoài ACTIVE. Trong ACTIVE ưu tiên 5 sau commit, 6 đã đủ panel, 4 writer sau reader, 7 writer chồng reader, 3 đã hết reader, 2 đọc B, 1 đọc A.

**Nhận lệnh.** READY yêu cầu reset đã nhả, IDLE/SUCCESS/REJECT, pending bằng 0, DMA quiet, không slot C hoặc beat input treo, core nhận được command và CPU không còn giao dịch data cũ. START khi không sẵn sàng trả PSLVERR, không xếp hàng hoặc ghi lỗi job mới. READY không xác nhận staging đúng. START đủ điều kiện kiểm lần lượt các nhóm sau.

| Mã | Lỗi cấu hình theo thứ tự ưu tiên | ERR_ADDR |
|---|---|---|
| 0x01 | M, N, K ngoài miền, xét toàn 32 bit | 0 |
| 0x02 | Base không căn 8 | Base sai đầu tiên A, B, C |
| 0x03 | Cuối vùng vượt 0x4000, kể cả carry | Base sai đầu tiên A, B, C |
| 0x04 | Giao A–B, A–C, B–C | B cho cặp đầu, C cho hai cặp sau |
| 0x05 | `0<WD_LIMIT<4096` | 0 |

Nếu sai, trả PSLVERR và phát sự kiện REJECT, không khóa, không DMA, không command, xóa JOB_DONE. Chỉ lần reject đầu kể từ reset hoặc launch ghi bộ chẩn đoán. W1C xóa pending, cho phép thử lại khi đủ điều kiện. Reject sau vẫn phát sự kiện nhưng giữ bộ lỗi đầu. Launch chốt descriptor, cận độc quyền, tổng panel, watchdog, xóa chẩn đoán cũ, khởi tạo counter và khóa.

<a id="compact-fault"></a>
## 7. Trạng thái, IRQ, lỗi và phục hồi

| STATE | Lock | Chuyển trạng thái |
|---|---|---|
| 0 IDLE | 0 | Reset về đây. START đủ điều kiện → 1 hoặc 4 |
| 1 PENDING | 1 | Giữ command. Handshake không lỗi → 2 |
| 2 ACTIVE | 1 | Hoàn thành theo §5 → 3 |
| 3 SUCCESS | 0 | JOB_DONE giữ tới reject, launch hoặc reset. Có thể sửa CFG trước ACK |
| 4 REJECT | 0 | Sửa CFG, ACK rồi thử START mới |
| 5 DRAIN | 1 | Trả giao dịch DMA cũ rồi → 6 |
| 6 HALT | 1 | Chỉ reset chung mới nhả khóa |

**CMP-FAULT-01.** Trong PENDING/ACTIVE, fatal thắng chuyển thường và completion. Nếu DMA đã yên sau cạnh lỗi thì đi thẳng HALT, còn nợ thì DRAIN. Ưu tiên đầu tiên là lỗi response bộ nhớ đúng owner (0x10 read / 0x11 write), sau đó native (0x12), metadata hoặc done sai (0x13), orphan/AGU/tag (0x14), timeout (0x15). Chẩn đoán lấy mẫu trước cạnh. ERR_INFO chứa nguồn [3:0] theo mã 1 cấu hình, 2 RAM, 3 native, 4 checker, 5 watchdog. Mã native [7:4], địa chỉ hợp lệ [8], ghi [9], đã nhận [10], [11] bằng 0, phase [15:12], panel [23:16], chunk [31:24]. Dùng 0xFF cho tag không áp dụng. Khi ADDR_VALID=0 không suy địa chỉ từ ERR_ADDR.

- Ngừng tạo việc mới sau fatal. Offer RAM đã hiện phải được giữ tới nhận rồi trả nợ hoặc reset, kể cả write được nhận muộn. Command hoặc input đã hiện tiếp tục giữ đến handshake hoặc reset. Chỉ native fatal của core mã 2/3 hủy luồng dữ liệu đang thực thi. Handshake muộn không khởi động lại job. Sau lỗi không nhận thêm output. MEM_QUIET chỉ nói về DMA.
- Bit 0/1 của IRQ_PENDING là DONE/ERROR. `pending_next=(pending & ~W1C) OR {fatal hoặc reject,complete}`. Sự kiện thắng ACK cùng cạnh. IRQ là mức khi có bit pending được enable và đã nhả reset. Đọc STATUS không clear. ACK không đổi trạng thái lỗi, số panel hay khóa.
- **Bỏ toàn bộ C khi fatal.** Cùng PANELS có thể đã thay đổi 64 hoặc 65 word C. Không rollback, không tiếp tục từ panel đếm được. Phần mềm lưu chẩn đoán ngoài vùng khóa trước ACK. Đọc C bị khóa gây load access fault. Reset chung, xác thực hoặc nạp lại dữ liệu, phát job mới. [Phản ví dụ qua MCU](evidence/compact/preflight/writer-drain/panels/README.md)
- Trong polling hoặc ISR, chỉ một bên tiêu thụ sự kiện. Kiểm pending, status, số panel và lỗi trước dùng C. Khi có trap ghi START phải phân biệt lỗi MMIO với reject mới bằng trạng thái và pending. Giữ đúng ngữ cảnh ISR và khôi phục quyền ngắt.

**Điều kiện phục hồi qua IRQ.** Nếu W1C trùng cạnh phát sinh ERROR, vẫn phải quan sát được ERROR cho tới một ACK hợp lệ sau sự kiện. Khi xử lý lỗi, chụp IRQ_PENDING, STATUS, PANELS và bộ ERR_CODE/ADDR/INFO trước khi ACK. Đọc lại pending để phát hiện sự kiện còn chờ. Khi reset ấm cắt DRAIN, không phát lại write cũ ở job mới. Cấm cộng commit hoặc báo DONE cho job đã fatal dù một write cũ được nhận muộn. Áp dụng cùng chính sách loại bỏ toàn bộ C cho cả DRAIN và HALT. [Đối chiếu với ISR và đường ghi khi bị chặn](report/verification-plan.md)

<a id="compact-perf"></a>
## 8. Tiến triển, bộ đếm và phép đo

**CMP-WD-01.** WD_LIMIT mặc định 8192, 0 tắt, còn lại ≥4096. Trong PENDING/ACTIVE, tiến triển gồm handshake command, input, output, nhận request DMA, nhận response DMA hoặc native done hợp lệ. CPU traffic và đọc SRAM nội bộ không làm mới watchdog. Reset count khi tắt, có tiến triển hoặc hoàn tất. Nếu thiếu tiến triển, tăng bão hòa 32 bit. Kiểm timeout tại giá trị trước cạnh `limit−1` khi bật và không tiến triển. Lỗi ưu tiên cao hơn vẫn thắng. Sau fatal giữ giá trị vừa cập nhật. Với peer không trả nợ, không hứa DRAIN tự thoát.

Trong lịch không stall, khi A và nhóm B đã nạp, số word SRAM cần đọc cho K4 là R≤14. Hai hàng chỉ số 0 và 4 nếu có luôn bắt đầu căn word, các hàng còn lại chạm tối đa hai word. I≤16 là số context. Mốc từ PLAN tới commit cuối theo lịch liên tục là R+I+3≤33 cạnh chênh, giữ deadline 48 của V2-BANK-004 với cùng tiền đề. Mỗi panel có tối đa 32 nhóm. Cận 1.637 của Base dùng TK32 và E2. Với TK64 và E1, áp dụng điều khoản riêng dưới đây thay cho phép tính Bsafe của V2-WD-002. Vẫn giữ các ngưỡng 4.096 và 8.192 để tương thích ABI.

**Cận tiến triển của job được nhận.** Xét một lần nhả reset đúng §9, clock chạy liên tục và không reset lại trước khi kết thúc. Giữ nguyên fabric E1, ready và latency của §5, không ép tín hiệu nội bộ. Cho phép CPU tranh P0 tùy ý. Từ cạnh sau `launch`, PENDING phải nhận command hoặc báo fatal ngay. Trong ACTIVE, chuỗi cạnh liên tiếp không có `progress` trước `complete`, `core.fatal_now` hoặc `fatal_edge` dài tối đa **44**. Nếu lỗi nội bộ xuất hiện trước, controller báo fatal muộn nhất ở cạnh kế trừ khi đã hoàn tất. Kể cả hai cạnh xử lý lỗi, cận bảo thủ là **46**, nhỏ hơn 4.096. Không phát TIMEOUT trên đường này. Trường hợp cố ý chặn credit hoặc thay môi trường RAM nằm ngoài cận.

**Kết thúc hữu hạn.** Từ `launch` đến `complete` hoặc `fatal_edge` đầu tiên, kể cả hai cạnh, tối đa **4.977.409 cạnh** với mọi WD hợp lệ, kể cả 0. Đây là cận trên theo số trạng thái của hàm thứ tự, rất rộng so với số đo. Sau cạnh complete phải thấy SUCCESS và nhả khóa. Sau fatal, giữ khóa và vào HALT trực tiếp hoặc qua tối đa hai cạnh DRAIN trong cấu hình này. Không suy ra mọi job luôn thành công, C đúng số học, firmware sẽ phát START hoặc ISR sẽ chạy. [Lập luận, mô hình và giới hạn](research/compact-bounds/README.md) · [Ca kiểm](report/verification-plan.md#compact-wd-evidence)

Mốc 48 của monitor VT-PRESS là ngưỡng bắt sai lệch chọn trước. Chứng minh trên cho cận thấp hơn bằng cách khác. Deadline 48 của V2-BANK-004 chỉ dành cho một nhóm nội bộ. Không dùng ba đại lượng này thay cho WD_LIMIT.

Tám counter unsigned 64 bit bão hòa, chạm trần đặt PERF_SAT. Launch đặt số 0 (JOB_CYCLES) thành 1, bảy số khác bằng 0. Bao gồm cạnh complete hoặc first fatal, loại phần drain sau đó. Reject không xóa mẫu job trước. PERF_SEL[2:0] chọn 0 chu kỳ job, 1/2 byte request DMA đọc/ghi đã nhận (4 mỗi word), 3/4 byte native vào/ra theo popcount keep lúc handshake, 5 cạnh chờ request hoặc nợ chưa trả, 6/7 cạnh stall input/output. Các chỉ số chờ có thể trùng. Đọc LO chốt đủ 64 bit, HI đọc từ mẫu này. Ghi byte thấp SEL, launch hoặc reset làm mất hiệu lực mẫu. Không báo hiệu năng từ mẫu bão hòa.

Khi đối chiếu watchdog, cần đếm số cạnh liên tiếp thiếu tiến triển trong PENDING/ACTIVE. JOB_CYCLES và số cạnh MEM_WAIT cộng dồn không xác định được độ dài chuỗi này. Phân biệt response báo lỗi đúng cạnh ngưỡng với không có response. Trường hợp đầu làm mới phép đếm và báo lỗi RAM theo §7. Trường hợp sau đạt ngưỡng thì báo timeout nếu không có lỗi ưu tiên cao hơn.

**CMP-MEAS-01.** Luôn tách ba biên đo.

| Đại lượng | Định nghĩa | Điều kiện so |
|---|---|---|
| Job | `edge(complete)−edge(launch)` | Job thành công, không bão hòa. JOB_CYCLES tính cả hai cạnh nên lớn hơn 1 đơn vị |
| Ứng dụng Optdigits | Tổng `edge(store marker 6)−edge(store marker 1)` tại 0x0F90 trên 1.797 ảnh | Gồm trích feature, hai FC, activation, cấu hình, polling và ghi nhãn. Báo M tối đa và lô đuôi, mode, ELF, layout và chi phí xếp trọng số |
| Giao dịch | Đếm P0 DMA thực được nhận, phân loại A/B/C theo địa chỉ và hướng | Tách byte hữu ích, word SRAM, beat và word bus. Thống kê riêng giao dịch sau lỗi |

**Quy tắc đo VT-UCI.** Giữ cùng ảnh RAM, ELF, số mẫu và thứ tự trong từng cặp. Đổi duy nhất chính sách xếp A. `job` là chênh lệch cạnh complete và launch, ít hơn JOB_CYCLES một đơn vị. `app` là chênh lệch marker 2 và 1, gồm driver, chờ, tính điểm và ghi nhãn. `boot` đếm từ cạnh hoạt động đầu sau reset tới exit. Cộng từng cửa sổ trên 500 mẫu. Không tính huấn luyện, chuẩn hóa, nạp ảnh, hàng đợi hay truyền host. So cùng lô trước rồi lấy lịch tốt nhất trên từng chính sách, báo cả trường hợp hòa.

OPEN-APP-01 cần cả bộ đo ứng dụng và ca phân biệt K>64. Tách CPU/IP, giữ A bật/tắt và Compact/chia đôi. Đo lợi ích bằng `(T_mốc−T_thử)/T_mốc` ở cùng biên. Nêu chi phí pack trong và ngoài cửa sổ, lịch host, trường hợp thua hoặc hòa. Optdigits FC1 (M,32,64) và FC2 (M,10,32) không kích hoạt phần tăng thêm so với chia đôi. OPEN-RES-01 giữ Stream-0B làm đối chứng riêng khi hỏi chi phí bỏ SRAM. Không dùng số đo reader cũ cho Compact, không dùng chu kỳ mô phỏng suy năng lượng, tần số hay throughput silicon. [Số đo và giới hạn](report/luan-diem-compact.md)

<a id="compact-integration"></a>
## 9. Reset, ISA và trách nhiệm tích hợp

**CMP-BOOT-01.** Một clock chức năng. Giữ `sys_rst_n` thấp ít nhất hai chu kỳ, assert bất đồng bộ, nhả qua hai FF chung. Khi reset không có handshake mới, hủy valid, ownership, nợ, IRQ và trạng thái job. Không xóa mảng SRAM, không hoàn tác write đã nhận. Không được coi giá trị còn lại sau reset ấm là ảnh firmware được bảo đảm tại cấp nguồn. [Top](front-end/rtl/soc/r4_soc.sv) chỉ có `clk, sys_rst_n, irq_gemm`. [Testbench](front-end/dv/tb/compact_boot.svh) nạp tám bank lúc reset và quan sát store nội bộ. Trước tuyên bố chạy độc lập, bên tích hợp phải cung cấp đường nạp, giữ CPU, xác thực ảnh, giao dữ liệu, readback, báo lỗi và xử lý timeout qua giao diện công bố. Đường này chưa được triển khai trên top hiện tại.

**CMP-ISA-01.** Build SDK với `rv32ic_zicsr` và `ilp32`. MCU có MUL/MULH/MULHSU/MULHU, DIV/DIVU/REM/REMU illegal. Chú thích RV32M đầy đủ trong core_top không dùng làm cam kết. `smdot.i8` là lệnh riêng, mask 0xFE00707F, mẫu 0x08004033. Mã này trùng `pack` của Zbkb và trường hợp `zext.h` trên RV32 khi rs2=x0. Không bật các mở rộng xung đột trong firmware và thư viện. Nếu cần hỗ trợ, phải tách encoding, định phiên bản, dựng lại binary và kiểm tương thích trước phát hành. [Decoder Compact](front-end/rtl/compact/instruction_decoder.v) · [RISC-V Bit Manipulation](https://docs.riscv.org/reference/isa/v20260120/unpriv/b-st-ext.html)

**Hợp đồng truy cập của MCU.** Phân biệt trường `funct3` của lệnh với hai bit kích thước ở đầu ra decoder. Chỉ năm LOAD và ba STORE sau được phép tạo giao dịch dữ liệu. Với các lệnh hợp lệ, xử lý căn địa chỉ, lane, quyền và lỗi theo [V2-IF-005](reference/r4.5/SPEC.md#req-v2-if-005). Cột cuối ghi phạm vi đã kiểm.

| Opcode | funct3 | Yêu cầu của profile | RTL trong `compact.f` |
|---|---|---|---|
| LOAD 0x03 | 000, 001, 010, 100, 101 | LB, LH, LW, LBU, LHU. Đọc word căn 4, chọn lane và mở rộng dấu đúng lệnh | Khớp các mẫu VT-MCU |
| STORE 0x23 | 000, 001, 010 | SB, SH, SW. Dịch dữ liệu và strobe theo offset gốc | Khớp các mẫu VT-MCU |
| LOAD 0x03 | 110 | Chặn ở decoder. Không đọc P0, APB hoặc ghi thanh ghi đích | Trap 2, VT-FDEC và VT-DECODE |
| STORE 0x23 | 100, 101, 110 | Chặn ở decoder. Không ghi RAM hay phát truy cập APB | Trap 2, VT-FDEC và VT-DECODE |
| Cả hai | 011, 111 | Giữ đường `size=11` của adapter. Không đến SRAM hoặc APB. Báo access fault 5 cho load, 7 cho store | Khớp các mẫu VT-DECODE |

Quy tắc chọn cho A1-Compact khi chặn tại decoder là `mcause=2`, `mepc` bằng PC của lệnh, `mtval` bằng word lệnh. Khi adapter báo lỗi dữ liệu, `mtval` là địa chỉ hiệu dụng chưa căn. Sai căn không được tách thành hai truy cập. Với MMIO, đọc byte/halfword hợp lệ tạo một lần đọc cả word có `PSTRB=0`, kể cả tác dụng chốt PERF_LO. Khi fetch, chỉ trap nếu lệnh đang cần word bị từ chối. Lệnh 32 bit ở 0x3FFE cần word 0x4000, lệnh 16 bit tại cùng PC có thể hoàn tất dù đã tìm nạp trước word lỗi. Lỗi fetch cần thiết dùng `mcause=2` theo quy ước tích hợp r4.5.

Đây là chính sách cụ thể của dự án để tránh truy cập ngoài ý định. [RV32I](https://docs.riscv.org/reference/isa/v20260120/unpriv/rv32.html) để ngỏ hành vi giải mã lệnh dành riêng. [Bảng mã RISC-V](https://docs.riscv.org/reference/isa/v20260120/unpriv/rv-32-64g.html) phân biệt tập lệnh theo XLEN. Không suy từ kết quả này rằng mọi lõi RISC-V đều phải báo cùng loại trap.

**Trạng thái CMP-ISA-01 · PARTIAL.** Ở D, `0x0020C023` tại PC 0x12C đổi 0x3000 từ 0x807FF381 thành 0x807FF35A. Tại 0x268 lệnh đó đổi DIM_M. C báo trap 2 và giữ giá trị cũ ở cả hai đích. [Patch tái tạo](front-end/rtl/variants/load-store-funct3.patch) phải tạo đúng từng byte decoder đã tích hợp. Kết quả chỉ loại trừ alias nêu trên trong phạm vi kiểm. Còn phải rà IRQ đồng thời trap, redirect, tập lệnh của thư viện và xung đột Dot4. [Hồi quy hai decoder](report/verification-plan.md#compact-mcu-evidence)

**CMP-TEST-01.** Trước khi chốt giao diện chip, bên tích hợp phải quyết định cách điều khiển clock/reset ở chế độ test, truy cập SRAM, kiểm logic và quan sát lỗi, phân công scan/ATPG và MBIST hoặc cơ chế thay thế. Chưa có xác nhận các quyết định đó. Các kiểm tra mô phỏng không thay kiểm thử sau chế tạo.

<a id="compact-accept"></a>
## Tiêu chí chấp nhận cho bản tách module

Giữ các tiêu chí đã đặt. IC-MACRO-01 ở filelist mặc định kiểm hai wrapper logic. Ở Compact, cần kiểm thêm một instance SRAM toán hạng và tám instance SRAM hệ thống dưới hai wrapper. IC-REUSE-01 bảo toàn đối chứng sáu đường gốc, tách phép so reader hiện hành theo CMP-MEAS-01. IC-REUSE-02 là chính sách của đích. Tiêu chí vật lý bên dưới giữ nguyên, ngoài đợt rà soát này.

| ID | Điều phải quan sát |
| --- | --- |
| IC-MACRO-01 | Filelist mặc định elaborate đúng hai instance SRAM ở biên đã khai báo. Yosys bảo toàn bốn Dot4, dung lượng và cấu trúc cổng. Mask, Q hold và điều kiện collision đúng khi mô phỏng. |
| IC-OCR-01 | Từ bitmap chuẩn hoá từng chữ số, MCU tạo 64 feature, tạo activation, ghi nhãn. Cả 5 vùng kết quả khớp bit với oracle độc lập ở mọi lô, kể cả đuôi. |
| IC-REUSE-01 | Cùng ELF/dữ liệu ở Reload và Retain, số word A đọc ở FC1 giảm theo hệ số 4 và FC2 theo hệ số 2. Số đọc B/ghi C giữ nguyên. So đủ sáu đường, gồm cả các lô CPU nhanh hơn. |
| IC-REUSE-02 | A1-Compact giữ toàn dải A qua panel cột kế nếu `rm × K ≤ 512`, với `rm` là số hàng thực của panel. Với `64 < K ≤ 128`, đoạn đầu chiếm `16 × rm` word, đoạn hai bắt đầu tại word đó. Mọi word truy cập thuộc 0…127. Khi dải tràn, nạp lại A cho panel kế. |
| IC-PHY-01 | Nghiệm thu layout và STA hậu route của toàn `r4_soc` A1-Compact tại SS, 1,62 V, 125 °C, 12 ns theo tiêu chí dưới đây. |

[Địa chỉ buffer và phép đo OCR](software/apps/optdigits_mlp/README.md) · [Mã kiểm tra chu kỳ](tools/compare_ocr.py)

## Nghiệm thu vật lý toàn SoC

Top nghiệm thu gồm MCU, fabric, DMA, bộ điều khiển, GEMM A1-Compact, một SRAM 128×32 1RW và tám bank 512×32 1RW+1R. Ở mỗi cổng, yêu cầu đọc được nhận tại cạnh lên. Adapter phải đưa đúng word đến thanh ghi tiêu thụ tại cạnh lên kế tiếp khi nhận response, giữ dữ liệu khi response bị giữ chờ và bảo toàn quy tắc fetch khi P0 ghi trùng địa chỉ. Bank OpenRAM phát Q sau cạnh xuống. Với clock duty 50%, đường qua mux bank đến thanh ghi nhận có ngân sách danh định 6 ns trước khi tính trễ, skew, uncertainty và setup. [Hợp đồng cổng và master](back-end/macros/README.md)

**Corner nghiệm thu bắt buộc là slow–slow (SS), 1,62 V, 125 °C của SKY130 9T, ở chu kỳ 12 ns.** Dùng Liberty ở đúng PVT này cho cả standard cell và hai master SRAM, cùng SDC của mode chức năng, clock sau CTS và ký sinh trích từ chính layout sau route. Ghi RC corner của từng phép kiểm. Báo cáo setup và hold đều phải có worst slack ≥ 0 ns, TNS = 0 ns và bao phủ các đường chức năng qua SRAM. Mọi ngoại lệ timing phải nêu đường áp dụng và lý do. Bàn giao DEF/GDS sau route, netlist, SPEF và báo cáo trên cùng revision. V4 chỉ kiểm chứng tới RTL. IC-PHY-01 còn hoãn, bao gồm việc xác nhận hai Liberty SRAM đúng PVT, ký sinh trích từ layout và SDC hậu CTS. [Bằng chứng tích hợp](evidence/compact/README.md) · [vPlan](report/verification-plan.md) · [Chạy STA](back-end/sta/README.md) · [Phiếu bàn giao](back-end/layout/signoff/README.md)
