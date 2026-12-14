# A1-Compact V4 · Kiểm chứng UVM theo chỉ tiêu đo lường

**Metric-Driven Verification (MDV)** liên kết từng yêu cầu của thiết kế với phép đo, điều kiện đạt và giới hạn của bằng chứng. Sáu nhóm thử nghiệm bao gồm bộ điều khiển APB/RAL, lõi GEMM và bộ phát yêu cầu E1, tích hợp DMA–SoC, phục hồi sau lỗi, ngắt và ma trận VT-WRITE. Các phép thử tích hợp chạy firmware trên mô hình MCU ở mức RTL.

[Kết quả thực nghiệm](RESULTS.md) · [Đối chiếu yêu cầu](coverage.csv) · [Phân tích và giới hạn](REVIEW.md)

Đây là phần bổ sung cho [đặc tả](../../../SPEC.md) và [kế hoạch kiểm chứng](../../../report/verification-plan.md). Phạm vi gồm 18 chỉ tiêu liên quan đến 37 trong [95 yêu cầu](../../../report/vplan/compact-traceability.csv). Ánh xạ này không thay đổi trạng thái nghiệm thu của các yêu cầu.

**Bổ sung M05.** [Đổi A giữa hai lệnh thành công không reset](bank_epoch/README.md) ở K = 73 và 74. Phép thử dùng lại bộ mô phỏng SoC đã xác minh nhưng có firmware và số đếm riêng. [Phản biện trước](REVIEW.md) và [đánh giá Compact V4](../../../report/reviews/compact-v4-evidence-assessment.md) ghi nhận khoảng trống này trước khi có phép thử bổ sung. V2-BANK-008 vẫn là PARTIAL.

## Môi trường và cách chạy

Với Python 3.12 trở lên, chạy các kiểm tra ngoại tuyến sau từ thư mục gốc. Không cần thư viện UVM, toolchain mô phỏng hay bộ sinh CSR. Đây là kiểm tra dữ liệu, không phải mô phỏng.

```sh
D=front-end/uvm/mdv
python3 -B "$D/test_trace.py"
python3 -B "$D/test_oracle.py"
python3 -B "$D/test_gates.py"
```

Trong 18 chỉ tiêu, M01–M15 có chiến dịch liên kết tới 33 mã yêu cầu. M16–M18 là ba dòng tham chiếu ngoài chiến dịch UVM. Số mã có liên kết không phải số yêu cầu đã đạt.

Để mô phỏng, cần môi trường EDA của dự án (`tools/eda`, Verilator hỗ trợ UVM và thu thập độ phủ, GCC) và bộ công cụ RISC-V của SDK. Riêng controller dùng tám tệp trong `front-end/uvm/ctrl/` cùng `front-end/uvm/gen_csr.py`. Các tệp này do dự án xây dựng cho A1-Compact, không phải mã của thư viện Accellera.

[Accellera UVM 2020.3.2](https://www.accellera.org/downloads/standards/uvm) là phụ thuộc riêng (Apache-2.0, xem LICENSE.txt và NOTICE.txt trong gói gốc). Không đưa tệp nén vào Git. [Công cụ chuẩn bị](fetch_uvm.py) chỉ tải khi gọi `--download`. Có thể dùng bản đã tải bằng `--from-file`. Công cụ đối chiếu kích thước và SHA-256 trước khi cài vào `front-end/uvm/third_party/uvm2020.3.2.gz`, không ghi đè tệp có sẵn. Chạy không tham số để kiểm tra tệp cục bộ.

```sh
D=front-end/uvm/mdv
python3 -B "$D/fetch_uvm.py" --download
# Hoặc: python3 -B "$D/fetch_uvm.py" --from-file /path/to/uvm2020.3.2.gz
sha256sum --check --quiet "$D/VERIFIED.sha256"
```

[Bảng đối chiếu hiện hành](VERIFIED.sha256) không thay đổi [hồ sơ thực nghiệm lịch sử](RESULTS.md). Khi phát lại, dùng cùng đường dẫn Python, kho nguồn và thư mục chạy. Bộ kiểm tra đối chiếu argv và thư mục làm việc của từng bước version, firmware, build và mô phỏng, bao gồm profile, hai model khi tích hợp và số luồng biên dịch. Với đối chứng âm, bộ kiểm tra đối chiếu tên kích lỗi, ID, tệp và dòng báo lỗi của Verilator, cùng các trường nhận dạng giao dịch theo từng ca. Khi sửa mã hoặc thay đổi công cụ, cần duyệt lại vị trí trong `evidence.py`. Hai ca tại từ C thứ 65 đòi hỏi `job=1 write=64`; nhật ký ACK cũ không có trường này và phải được kiểm bằng bộ kiểm tra lịch sử.

Thực hiện tuần tự từ thư mục gốc. Chọn một đường dẫn kết quả mới, không ghi đè dữ liệu cũ. Mỗi lần biên dịch cần khoảng 1 GB đĩa trống; mỗi bộ kết quả giữ lại khoảng 250–400 MB nếu lưu cả tệp đối tượng. Với máy ít RAM, đặt `--jobs 1` và `--parallel 1`.

```sh
D=front-end/uvm/mdv
R=build/uvm-repro
python3 -B "$D/test_trace.py"
python3 -B "$D/test_oracle.py"
python3 -B "$D/run.py" ctrl  --out "$R/ctrl"  --seed 17 --extra-seed 73 --extra-seed 20261 --jobs 1
python3 -B "$D/run.py" units --out "$R/units" --seed 17 --extra-seed 73 --extra-seed 20261 --jobs 2
python3 -B "$D/run.py" soc   --out "$R/soc"   --seed 17 --extra-seed 73 --extra-seed 20261 --jobs 1
python3 -B "$D/test_manifest.py" "$R/units"
python3 -B "$D/test_evidence.py" "$R/ctrl/ctrl.dat" "$R/ctrl/drop_done.log"
nice -n 12 python3 -B "$D/recovery/run_recovery.py" --out "$R/warm" --seed 17 --jobs 1
nice -n 15 python3 -B "$D/irq/run_irq.py" --out "$R/irq" --seed 17 --jobs 2
nice -n 12 python3 -B "$D/full/run_full.py" --out "$R/full" --seed 17 --jobs 1 --parallel 2
python3 -B "$D/verify.py" "$R/ctrl" "$R/units" "$R/soc" "$R/warm" "$R/irq" "$R/full"
PYTHONDONTWRITEBYTECODE=1 make compact-docs
```

Có thể chạy một seed để phân tích một trường hợp riêng. Bộ kiểm tra [verify.py](verify.py) chỉ chấp nhận đủ ba seed 17, 73 và 20261 cho các nhóm ctrl, units và soc. Đối chứng âm chỉ chạy ở seed chính; tệp độ phủ của chúng không được cộng vào kết quả dương. Lệnh `make compact-docs` kiểm tra tính nhất quán của tài liệu và đối chiếu hồ sơ gốc, không thay thế mô phỏng.

## Đối tượng, thời điểm lấy mẫu và điều kiện đạt

Ký hiệu B chỉ phép thử ở mức khối, C chỉ phép thử tích hợp. Một phép truyền trên giao diện luồng được ghi nhận khi VALID và READY cùng bằng 1 tại cạnh lấy mẫu.

| Cấu hình | Kích thích và quan sát | Tiêu chí |
| --- | --- | --- |
| B · Điều khiển | Tác nhân APB và mô hình thiết bị phản hồi chủ động. Lấy mẫu ở pha ACCESS trước cập nhật; mô hình RAL sinh từ 25 thanh ghi CSR | 7 trạng thái × 25 địa chỉ × 2 chiều truy cập × 16 mẫu cho phép ghi = 5.600 tổ hợp. Sự kiện × cho phép ngắt × W1C × mẫu ghi = 512 tổ hợp, mỗi tổ hợp đúng một lần trên mỗi seed. Đối chiếu giá trị thanh ghi, cờ lỗi, trạng thái chờ xử lý và IRQ; kiểm tra bộ định thời tại 0, 4.096 và 8.192. |
| B · Lõi GEMM | [units.sv](units.sv) điều phối kích thích, điều khiển giao diện và so sánh kết quả. Tạm dừng ở hai đầu, reset khi đang nhận, đang phát lệnh hoặc đang giữ kết quả | [Mô hình K4](units_model.py) dự báo chủ giao dịch, ngữ cảnh và bốn tổng con có dấu 18 bit. Đối chiếu từng lệnh phát ra và hoàn tất, kết quả C 32 bit và tín hiệu DONE **đúng cạnh kế tiếp**. Phân biệt lệnh bị hủy do reset với tác vụ hoàn tất. |
| B · Phát yêu cầu E1 | 32 tổ hợp: yêu cầu cũ đọc/ghi × yêu cầu mới đọc/ghi × trễ 0…3 × thành công/lỗi. Kiểm tra thêm kênh B, khối sinh địa chỉ, phản hồi không khớp hoặc không xác định được chủ và reset giữa giao dịch | Chủ giao dịch cũ nhận phản hồi. Yêu cầu mới chỉ được giữ chỗ khi đủ điều kiện. Dữ liệu phải ổn định khi chờ. Phản hồi không xác định được chủ không xóa giao dịch B còn chờ. |
| C · Tích hợp | [jobs.c](jobs.c) chạy trên MCU, [bộ giám sát UVM](mdv_pkg.sv) thụ động. Chuỗi điều khiển chỉ tạm ngừng cấp quyền DMA trong lịch cưỡng bức chờ | [Lõi GEMM](core.svh): khung dữ liệu, KEEP/LAST, hạn mức suy ra từ **lần truyền B cuối do mô hình tham chiếu dự báo**, từng kết quả. [DMA](dma.svh): giao dịch đang chờ trước cạnh, địa chỉ, dữ liệu, P0 và ACK. [SoC](soc.svh): IRQ/ISR, W1C, đọc lại C, hai vùng bảo vệ và trạng thái thoát. |
| C · Phục hồi | [Phép thử khởi động lại](recovery/) dùng một tệp ELF, nạp RAM đúng một lần. Kiểm tra đồng bộ nhả reset qua hai phần tử nhớ và cập nhật từng byte được phép ghi | Tác vụ đầu 8×9×4, tác vụ sau 7×9×73. Địa chỉ A/B/C đổi từ 1000/2000/3000 sang 1800/2800/3800 (hệ thập lục phân). So sánh 4.096 từ RAM khi reset, các địa chỉ đọc và ghi, hai vùng bảo vệ cùng 63 kết quả C ghi và đọc lại sau reset. |
| C · W1C/DONE | [Phép thử ngắt](irq/) dùng lệnh STORE của MCU. Điều chỉnh cấp quyền DMA để lần ghi C cuối trùng một trong ba pha IDLE, SETUP hoặc ACCESS của APB | W1C ở −1/0/+1 cạnh so với DONE, áp dụng cho cả hai mức cho phép ngắt. Đối chiếu trạng thái chờ xử lý, chân IRQ, bộ đồng bộ hai tầng, ISR và số lần xử lý sự kiện. CPU tạm che ngắt để điều khiển thời điểm ghi. |
| C · VT-WRITE | [Ma trận đầy đủ](full/) dùng một tệp ELF và một chương trình mô phỏng cho tám nhóm. Từ tại địa chỉ 0x3ff0 chọn M cho từng nhóm | M=9…16, N={8,9,16,32}, K={63,64,65,73,74,85,86,102,103,127,128}. Với mỗi hình dạng, chạy cả thăm dò và ngắt theo lịch tự nhiên, sau đó lặp lại với ba cạnh chờ ở lần ghi cuối **từng panel**. |

Ở mức C, các cấu hình dùng `rtl/compact.f`, `A_ONLY=RETAIN_A=DMA_E1=1`, `R4_MACRO_SIM` và hai mô hình SRAM. Môi trường kiểm chứng không điều khiển APB song song với MCU. Trong lịch tự nhiên, nhiều yêu cầu vẫn có thể tranh chấp cổng P0. Lịch cưỡng bức chờ không được dùng để suy ra hiệu năng hoặc cận thời gian hoàn tất trong điều kiện bình thường.

[oracle.py](oracle.py) tính địa chỉ theo chỉ số ma trận lưu liên tục, gom các từ liên tiếp trong từng khung và dự báo luồng dữ liệu cùng kết quả C theo tọa độ toàn ma trận. Mô hình không sử dụng logic RTL hay mô hình tham chiếu cũ. [test_oracle.py](test_oracle.py) kiểm tra các giá trị có dấu đã biết, các mặt nạ KEEP 1/3/7/F, thứ tự byte, biên dương +65.536 của K4 và số từ truyền. [verify.py](verify.py) tính lại số từ bằng hợp các khoảng địa chỉ căn 4 byte trong từng khung: với (15,32,73) và (15,32,74), số đọc (A,B) lần lượt là (770,1.168) và (1.168,1.184).

## Kiểm tra thứ tự sự kiện ở mức SoC

[Hàm kiểm tra](mdv_bus.sv) nhận mẫu **trước cạnh lên** và lịch sử do [scoreboard](mdv_pkg.sv) lưu. Trước đây, nhánh nhận `launch` bỏ qua kiểm tra luồng trên chính cạnh đó. Khi chạy thăm dò, một xung `IRQ_PENDING` sớm rồi tự mất cũng có thể lọt qua vì chân ngắt bị che. Đây là điểm mù của bộ kiểm tra, không phải lỗi đã quan sát trên RTL.

| Mốc ở đường chạy thành công | Điều kiện quan sát theo [SPEC §§5–7](../../../SPEC.md#compact-dma) |
| --- | --- |
| `launch` → PENDING | Chưa có giao dịch DMA, beat đầu vào, beat đầu ra hoặc ACK. Chỉ nhận lệnh native một lần trong PENDING. |
| ACTIVE → `complete` | Chỉ mở luồng sau khi nhận lệnh native. `IRQ_PENDING` vẫn bằng 0 ở mẫu tại cạnh `complete`, kể cả khi ACK cuối trùng cạnh. |
| Cạnh kế sau `complete` | Phải thấy SUCCESS. [Bộ kiểm tra CPU](soc.svh) kiểm tra cờ DONE, mức IRQ, W1C và dữ liệu đọc lại. |

Chạy [phép thử độc lập](tests/phase_tb.sv) từ gốc kho với Icarus Verilog. Chọn thư mục kết quả mới:

```sh
D=front-end/uvm/mdv
R=build/mdv-phase
mkdir -p build && mkdir "$R" || exit 1
tools/eda iverilog -g2012 -s phase_tb -o "$R/phase.vvp" "$D/mdv_bus.sv" "$D/tests/phase_tb.sv"
tools/eda vvp "$R/phase.vvp"
```

Icarus 14.0: `PHASE_CHECK_PASS accepted=8 rejected=14`. Đây là 22 mẫu đầu vào của hàm, không phải 22 tác vụ UVM hay 14 lỗi phần cứng. Mẫu chờ nhân tạo tách kiểm tra **thứ tự** khỏi kiểm tra **thời hạn**. Với E1 không cưỡng bức, §8 vẫn yêu cầu nhận lệnh hoặc báo lỗi ngay ở cạnh PENDING đầu tiên. Nhánh lỗi trong mô phỏng SoC có điều kiện đối chiếu riêng.

**Hồi quy tích hợp của thay đổi này.** Nền `60e312e` và hai tệp quan sát đã sửa (`mdv_bus.sv`, `mdv_pkg.sv`). Với cấu hình và lệnh `run.py soc` ở trên, ba seed 17, 73 và 20261 đều đạt: tổng cộng 216 tác vụ (18 kích thước × 4 lượt × 3 seed), 108 ngắt, 191.256 lượt đọc DMA, 29.472 từ C ghi và đọc lại, 636 ACK panel. Năm đối chứng âm cấp SoC cho đúng chẩn đoán dự kiến. Ba ca phản hồi DMA lỗi cũng cho đúng trạng thái dừng. `verify.py` xác nhận 68 đầu vào khớp mã băm. SHA-256 của `result.json` cục bộ: `e949f5239612e5d8e7de70589a81edaa5063e354770bb89626f61ae9fb430d26`. Mã băm này định danh lượt chạy, không phải giá trị mà lần chạy mới phải tái tạo.

Ma trận 1.408 tác vụ trong [báo cáo trước](RESULTS.md) chưa chạy lại với bộ kiểm tra mới. Không cộng 216 tác vụ này vào kết quả cũ, không đổi trạng thái nghiệm thu của vPlan.

## Cách đọc bằng chứng

- Mỗi thư mục có `result.json`: trạng thái, commit gốc, mã băm nguồn, lệnh, seed, thời gian, mã thoát, mã băm của nhật ký, chương trình, dữ liệu thử và số lần kích hoạt từng chỉ tiêu. VT-WRITE tách thành tám nhóm `m9/`…`m16/`; hồ sơ chính lưu SHA-256 của từng hồ sơ con. Kết quả cũ không bị ghi đè. Bộ kiểm tra từ chối kết quả nếu phát hiện đầu vào thay đổi trong quá trình chạy.
- **Phiên bản nguồn:** mã commit trong hồ sơ phải là SHA đầy đủ, chữ thường, trùng với HEAD hoặc thuộc lịch sử tổ tiên đã xác minh. Mọi đầu vào phải khớp đường dẫn và SHA-256. Không thay thế đối tượng Git hoặc tự tải đối tượng còn thiếu. Môi trường thử nghiệm dùng Git 2.56.0; cần phiên bản hỗ trợ `--no-lazy-fetch`. [Hồ sơ lịch sử](RESULTS.md) sử dụng đúng bộ kiểm tra cùng phiên bản với mã nguồn tại thời điểm lưu, không áp dụng tên mới cho dữ liệu cũ.
- [evidence.py](evidence.py) kiểm tên và số lần kích hoạt trong `SystemC::Coverage-3`; không coi một tệp có dữ liệu bất kỳ là bằng chứng. [test_evidence.py](test_evidence.py) chủ động tạo dữ liệu không hợp lệ trong bộ nhớ để kiểm tra khả năng phát hiện sai lệch. [verify.py](verify.py) không thực thi câu lệnh trong nhật ký. Do phải đối chiếu đường dẫn tuyệt đối, seed và tập dữ liệu đầu vào, phép kiểm cần được thực hiện trên máy và tại đường dẫn đã tạo nhật ký. Số bước, mã băm, thông báo kết quả, lưu lượng và độ phủ phải khớp với hồ sơ của phiên bản đang kiểm.
- Đối chứng âm chỉ đạt nếu có một lần kích lỗi, sau đó xuất hiện đúng một UVM_FATAL với ID dự kiến, không có UVM_ERROR, có một bản tổng kết, `$finish` và mã thoát bằng 0. Không tính chương trình bị ngắt, quá thời hạn, thiếu nhật ký hoặc đồng thời báo thành công. Khi thiết kế xử lý đúng lỗi đầu vào dự kiến, phép thử đó được xếp vào nhóm dương.
- Hai đối chứng `+DROP_MASKED_DONE` và `+BAD_PRIORITY` dùng bản sao của bộ điều khiển, không sửa RTL gốc. Các đối chứng khác thay đổi tín hiệu trong mô phỏng hoặc thay mẫu tại đầu vào bộ kiểm tra. Bốn trường hợp thuộc nhóm thay mẫu là BAD_SUM, BAD_TAKE, BAD_COMPLETE và BAD_REPLAY. BAD_RESPONSE tạo phản hồi không có yêu cầu tương ứng trước khi tác vụ mới bắt đầu.
- VT-WRITE tạo bản sao môi trường kiểm chứng riêng trong thư mục kết quả, dùng lịch [panel_seq.svh](full/panel_seq.svh), bổ sung [ba đối chứng](full/inject.svh) và chỉ cho phép hủy dữ liệu đang giữ khi có `native_cancel`. Dữ liệu độ phủ của hai cấu hình không được gộp. Nhóm phục hồi kiểm tra các bất biến sau lỗi nghiêm trọng; phép thử tích hợp ngắn không bao quát hết trường hợp này.
- Khi đọc log cần tách 2 cảnh báo UVM do `UVM_NO_DPI` (NO_DPI_USED, NO_VISIT_CHECK) và 6 WIDTHEXPAND có sẵn ở `rtl/common/rv_fifo.sv:18,26,28` trong units/SoC. Đây là các cảnh báo còn tồn tại, không phải kết luận đã đạt yêu cầu kiểm tra tĩnh. Verilator là mô phỏng hai trạng thái.

## Giới hạn của kết quả

[Xem phạm vi từng dòng MDV](coverage.csv), [kết quả chạy](RESULTS.md) và [phản biện SPEC/vPlan, RTL và quy trình](REVIEW.md). Các kết quả chỉ áp dụng cho các cấu hình đã nêu. Chưa kiểm tra hết các độ trễ ISR/IRQ, tổ hợp hết hạn và tiến triển, bão hòa bộ đếm, quyền truy cập bộ nhớ và ngoại lệ ISA. Đợt thử này không bao gồm chứng minh hình thức, mô phỏng bốn trạng thái, độ phủ mã, mô phỏng mức cổng, DFT, khởi động trên phần cứng hoặc phân tích định thời. Trạng thái chính thức của kế hoạch kiểm chứng được giữ nguyên.
