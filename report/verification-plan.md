# DA20261 · Kế hoạch kiểm chứng A1-Compact từ yêu cầu đến RTL

**Ngày 14/12/2026 · Lần kiểm tra thứ tư · Nền nghiên cứu cục bộ `7600d0367defcf5814fd5086ee0b69fdc11df94f`**

[Đặc tả](../SPEC.md) · [Truy vết từng ID](../report/vplan/compact-traceability.csv) · [Sơ đồ thanh ghi](../report/vplan/compact-csr.csv) · [Luận điểm và phép đo](../report/luan-diem-compact.md) · [Hồ sơ lần chạy](../evidence/compact/rtl-study/README.md)

## 1. Mục tiêu, cấu hình và nguyên tắc ra quyết định

Mục tiêu là tìm sai lệch từ descriptor do MCU lập tới từng word C trong RAM và trạng thái mà phần mềm nhận. Mọi lỗi tính toán, truy cập sai quyền, mất hoặc lặp giao dịch, hoàn thành sớm, dùng C lỗi hoặc không tái lập được điều kiện so sánh đều chặn kết luận tương ứng. Hồi quy chạy xong cho phép xem xét bằng chứng theo phạm vi. **Chưa phê duyệt đóng băng RTL hoặc nghiệm thu toàn chip.**

| Mã | Đối tượng và cấu hình | Dùng khi |
|---|---|---|
| C | `r4_soc`, `front-end/rtl/compact.f` tính từ `front-end/`, `A_ONLY=1, RETAIN_A=1, DMA_E1=1`, `R4_MACRO_SIM`, model SRAM22 128×32 và OpenRAM 512×32 | Tích hợp [decoder Compact](../front-end/rtl/compact/instruction_decoder.v), DMA, core, tám bank và một SRAM toán hạng |
| D | Cùng profile C, đổi duy nhất đường dẫn decoder sang [bản gốc đã khóa](../front-end/rtl/mcu/core/instruction_decoder.v) | Mốc lịch sử tái hiện alias. Trong log, D là `locked`, C là `fixed` hoặc build Compact mặc định |
| B | Chỉ khối sản xuất ghi ở từng dòng. CSR dùng `r4_control.EXPERIMENT=1`. Reader Compact dùng TK64, E1. Native dùng A_ONLY, RETAIN_A và COMPACT bằng 1 | Cô lập hành vi. Nếu dùng filelist `soc.f` để lấy controller chung, chỉ kết luận cho controller |
| F | Đúng top, giả định và động cơ chứng minh ở §4 | Thuộc tính hình thức, tách chứng minh và khả năng đạt điều kiện |
| X | Cặp đã khóa ở §6. Nạp lại tắt RETAIN_A, chia đôi thay điều kiện và nền, reader cũ chỉ kiểm K≤64 | Cô lập tác động kiến trúc hoặc firmware |
| L | `front-end/rtl/soc.f` với Base, Reload, Retain, RAM hành vi | Sáu đường và bốn M tối đa lịch sử. Kết quả này không đóng mục tiêu C |
| I | Wrapper, boot, kiểm thử sản xuất chưa có ở top C | Mục tiêu tương lai cần quyết định giao diện, chưa tính đạt |

Trạng thái **ở mức yêu cầu** trong CSV gồm `BLOCKED` khi có phản ví dụ trực tiếp trên cấu hình đích, `PARTIAL` khi đã kiểm một phần, `OPEN` khi chưa đủ chứng cứ trực tiếp hoặc đang thiếu quyết định, `DEFERRED` khi phần vật lý ngoài vòng này. Không gán PASS theo số lần nhắc ID. Trạng thái **ca thử** bên dưới gồm `RUN` chạy mới và đã kiểm kết quả, `REPLAY` kiểm lại dữ liệu lưu, `PLAN` chưa có kết quả cho điều kiện nêu, `DEFER` ngoài phạm vi. Một dòng có thể nối nhiều ID, không dùng tỷ lệ ca qua thay mức bao phủ. Cột `applies` của CSV phân biệt `INHERIT`, `OVERRIDE` chỉ thay điểm nói rõ trong SPEC, `PROJECT` cho tiêu chí riêng, `BASELINE` để giữ đối chứng cũ, `NEW` cho nghĩa vụ Compact, `DEFERRED` cho các mục ngoài đợt. Đường dẫn trong CSV tính từ gốc repo. Chủ phụ trách là vai trò cần duyệt, chưa chỉ định cá nhân.

**Quyết định lần bốn.** C dùng decoder đã sửa, đối chiếu từng byte với kết quả [áp patch](../front-end/rtl/variants/load-store-funct3.patch) trên bản sao D. CMP-ISA-01 chuyển sang `PARTIAL`. Mọi alias trong VT-DECODE phải biến mất trên C và tái hiện trên D. Ngược lại, chênh lệch ở chương trình hợp lệ phải được điều tra. `CHECKS_PASSED` chỉ xác nhận các điều kiện của runner. Các bảng lịch sử trước lần bốn giữ nguyên cấu hình lúc đo.

## 2. Môi trường và oracle độc lập

1. MCU chạy bare metal. Nạp ảnh vào tám bank khi reset, lấy mẫu ở cạnh lên. Monitor thụ động phân biệt truy cập được đưa ra, được nhận, response và commit. Dùng `fabric.dma_access` cho word thực trên P0 và `dreq && dready` cho counter request. Ghi riêng guard error, stall và thay giao dịch. Không suy response từ chính request cùng cạnh.
2. Oracle GEMM lấy dữ liệu theo chỉ số toàn ma trận, signed 8 bit, tổng kiểu đủ rộng. Tính trước kích thước, vùng theo nửa khoảng, tọa độ C và giá trị kỳ vọng. Không gọi hàm xếp A của DUT trong oracle. So địa chỉ, mask, dữ liệu, số lần ghi, các word bảo vệ, commit và kết quả MCU đọc lại. Các monitor chưa có đủ ở tất cả cấu hình được nêu tại §5.
3. Ở APB, mô hình độc lập giữ staging, snapshot, trạng thái trước cạnh, pending, nợ và bộ lỗi đầu. Kiểm SETUP không có hiệu ứng, ACCESS đúng một lần, W1C trùng sự kiện và thay đổi đồng thời. Mô hình reset tách quyền sở hữu và nội dung RAM. Sau fatal đánh dấu vô hiệu toàn C ngay cả khi đọc lại có vài word đúng.
4. Ở ứng dụng, oracle đối chiếu feature, C1, activation, C2 và nhãn trên từng lô theo mô hình đã khóa, kể cả kết quả trước bước argmax. Kiểm mode, job, ảnh RAM, hash binary, số lần pack và marker. Không coi độ chính xác phân loại là độ đúng RTL. [Testbench Compact](../front-end/dv/tb/tb_compact_mlp.sv) · [Trình chạy và oracle](../front-end/dv/tests/compact_ocr.py)
5. Mỗi testcase phải có điều kiện dừng và phát hiện sai lệch. Khi sửa checker, dùng ít nhất một thay đổi sai có chủ ý trong thư mục thử. Test âm chỉ đạt nếu lỗi đầu tiên khớp loại và vị trí dự báo. Build hỏng hay timeout ngoài dự báo là thất bại. Không thay đổi nguồn chuẩn để tạo lỗi.

## 3. Ma trận test và kết quả có giới hạn

Mốc 7600d03 ghi nhận nguồn đối chứng lịch sử. Bản bàn giao dựa trên main a655de3 cùng các thay đổi trong [manifest chạy lại](../evidence/compact/rtl-study/run.json). Các log tương đối bên dưới thuộc [gói lần chạy front-end](../evidence/compact/rtl-study/front-end-logs.zip), trừ khi chỉ rõ hồ sơ khác. Đường dẫn RTL, chủ phụ trách và phần còn thiếu của từng yêu cầu ở [ma trận CSV](../report/vplan/compact-traceability.csv). Tên testcase không ngụ ý mọi nghĩa vụ đi kèm đã đóng.

| Test | DUT · trạng thái | Kích thích và phép kiểm | Tiêu chí, quan sát và bằng chứng |
|---|---|---|---|
| VT-CONFIG | C · RUN | Kiểm nguồn khóa, hai filelist và model, lint top với tham số tường minh. So đầu vào trước và sau, lưu lệnh và phiên bản | `sources.log` và `run.json`. 143 đầu vào do runner liệt kê ổn định. Cần kiểm hierarchy độc lập khi bàn giao |
| VT-LINT | C · RUN | Verilator `-Wall -Wno-fatal`. Đối chiếu từng dòng tiêu đề cảnh báo, kể cả số lần lặp | `lint.log` có 138 cảnh báo, 15 ở model vendor. Cảnh báo mới ngoài [danh sách đã thấy](../report/vplan/compact-lint-baseline.txt) làm trượt hồi quy. [Phiếu phân loại từng cảnh báo](../report/vplan/compact-lint-review.csv). Chưa cấp miễn trừ |
| VT-CSR | B · RUN | [tb_registers](../front-end/dv/tb/tb_registers.sv) quét 25 offset × 2 hướng × 16 strobe × 7 state, kiểm quyền, staging, ID/reset, reject liên tiếp, snapshot và terminal ACK | `csr.log` có 5.600 ô quyền, 5.946 transfer, 2 launch. Ma trận dùng dữ liệu dành riêng bằng 0 và bỏ qua một số giá trị động. Ghi sai reserved có ca riêng |
| VT-ADMIT | B · RUN | [Oracle 64 bit](../front-end/dv/tests/preflight.cpp) phát bảy word CFG rồi START. So launch, cận, số panel, lỗi và chẩn đoán | `compact-preflight.log` có 131.072 shape và 618 ca biên. Bản mất carry tại A=0xFFFFFFF8 phải trượt bằng PREFLIGHT_MISMATCH, mã thoát 1 |
| VT-PORT | B · RUN | [tb_compact_ports](../front-end/dv/tb/tb_compact_ports.sv) đổi bank, mask, trùng word, giữ response. So word và cạnh bằng scoreboard | `compact-blocks.log` có 8 bank, 16 mask, 87 mẫu, retry=1, giữ 7 cạnh. Không chứng nhận đặc tính điện |
| VT-READER | B · RUN | [Reader + issuer](../front-end/dv/tests/reader_boundary.cpp) đối chiếu stream byte, địa chỉ, tag, keep/last, quota, credit, prefetch và cạnh tranh | `compact/reader-boundary/result.json` có 131.072 shape tĩnh và 925 ca riêng có stress. Mutant overrun bị chặn tại 0x2000 khi A mới nhận 2 read. Không có core tính C trong sweep |
| VT-DMA | B · RUN | [tb_r45_dma](../front-end/dv/tb/tb_r45_dma.sv) thử fast E1/TK64, fast E2/TK32 đối chiếu riêng, ưu tiên ghi, fault và stall | `compact-blocks.log` có 441 kiểm tra cho từng cấu hình. Không gộp số kiểm tra E2 vào độ phủ E1 |
| VT-CORE | B · RUN | [Native TB](../front-end/dv/tb/tb_native_r45.sv) kiểm C, context, thẻ K4, FIFO, reset, stall, lỗi, deadline khi không stall | `compact/blocks/compact-native/sim.log` có 36 job, 3.004 C, 1.560 nhóm, 17 lỗi, 3 đợt reset. R lớn nhất 14, hiệu cạnh lớn nhất quan sát 33, `sweep=0` |
| VT-SOC | C · RUN | [Firmware](../front-end/dv/sequences/compact_jobs.c) khởi tạo A/B, tính từng C bằng tọa độ gốc và so sau polling/IRQ. [Monitor](../front-end/dv/tb/tb_compact_soc.sv) đếm transfer và tiêm AGU overflow | `compact/blocks/compact-soc/sim.log` có 16 job và 8 IRQ. `agu.log` có mã 0x14, accepted=0, debt=0. Đếm C và kiểm giá trị cuối chưa chứng minh mọi lần ghi trung gian |
| VT-CONTRACT | C · RUN | [Chương trình kiểm](../front-end/dv/sequences/compact_contract.c) dành riêng word 0x0FF0. SDK phải từ chối trước START rồi ghi APB trực tiếp với cùng descriptor. [Monitor](../front-end/dv/tb/tb_compact_contract.sv) kiểm mỗi lần ghi C, số lần launch và IRQ | `contract.log` có 4 job, 1 IRQ. Thử K=1 tại base thấp, K=128 toàn −128 và tích −128×127, K=127 dấu xen kẽ. C phải lần lượt là −16.256, 2.097.152, −2.080.768, −16.256. Kiểm guard C[1] ba ca sau |
| VT-DRAIN | C · RUN | [Writer tại biên panel](../research/writer-drain/panels.py) thử bình thường, 4 stall, fatal khi đang giữ write, write error sau accept, keep cuối sai | `panels/case0.log` đến `case4.log`. Ca 2/4 cùng code 0x13, INFO=0xff017004, PANELS=0x01000401, lần lượt 65/64 word ghi. Đòi trap cause 5 và đọc lại sau reset. Đây là đường polling |
| VT-WRITE | C · RUN | [Firmware](../front-end/dv/sequences/compact_write.c) và [scoreboard từng word](../front-end/dv/tb/tb_compact_write.sv). So giá trị native, quota, tọa độ C, mask, dữ liệu tại P0, owner response, ACK, khóa và dữ liệu MCU đọc cả hai guard | `write-sweep.log` có 704 job, 143.000 word C, 3.168 ACK panel và 352 IRQ. Ba lỗi tại word thứ 65 bị bắt riêng. Còn thiếu các địa chỉ nền khác, stall kéo dài ở giữa panel và chứng minh tổng quát |
| VT-FAULTIRQ | C · RUN | [Firmware phục hồi](../front-end/dv/sequences/compact_faultirq.c) và [monitor](../front-end/dv/tb/tb_compact_faultirq.sv). Gây lỗi khi ghi ở đầu panel thứ hai, theo dõi ISR, W1C, truy cập bị chặn, reset, nạp toán hạng mới và đọc lại | `irq-0.log` đến `irq-7.log` có 8 ca theo §3.2. Mỗi ca đúng một ISR ERROR và một ISR DONE của job mới, đủ 81 word. `irq-drop.log` bắt lỗi IRQ. Chưa thử đủ mọi pha và loại nợ |
| VT-WATCH | B/C · RUN | [Controller](../front-end/dv/tb/tb_control_edges.sv) với EXPERIMENT=1, peer có điều khiển. Kiểm cạnh ngưỡng, ưu tiên lỗi, DRAIN, bão hòa và snapshot. Trên C đối chiếu 8 counter cho từng job VT-WRITE và gây timeout thật ở VT-FAULTIRQ | `control-edges.log` có 70 job, 40 kiểm tra first fault, 5 completion, 8 phase và 8 counter. `control-base.log` đối chiếu riêng 66 job TK32. `irq-7.log` ghi WD_COUNT trước lỗi bằng 4.095. Cận hệ thống ở VT-BOUND và VT-FLINK |
| VT-OCR | C · RUN | M tối đa 32, firmware tham chiếu, 57 lô. Tiêm sai W1 và yêu cầu lỗi ở marker 3 | `compact/blocks/compact-ocr/result.json` và `negative.log`. Khớp 1.797/1.797 nhãn oracle, 1.733 đúng nhãn thật, 4.000.450 chu kỳ, đuôi 5 |
| VT-MCU | C/D · RUN | [Ảnh máy và oracle](../front-end/dv/tests/compact_access.py), [monitor SoC](../front-end/dv/tb/tb_compact_access.sv). Thử lane và alignment ở RAM, APB, snapshot, địa chỉ cao, fetch cắt bank, redirect qua RVC | `locked-` và `fixed-` với hậu tố `lanes, apb, unmapped, fetch, rvc`. Kiểm thứ tự tại §3.4. Chưa kiểm toàn bộ retire, stack hoặc vùng đệm |
| VT-DECODE | C/D · RUN | Cùng `mcu-reserved.hex`, cả RAM và DIM_M. Đếm đúng store/load, đọc lại sau từng lệnh. So PC, cause, mtval, ghi đích và request | `locked-reserved.log` tái hiện 8 giao dịch ngoài ý định trên D. `fixed-reserved.log` có 16 trap và không phát 8 giao dịch đó. Kiểm lại 704 job, 8 IRQ và 57 lô trên cả C và D |
| VT-PRESS | C/D · RUN | Với 9 hình dạng, CPU tranh P0, thử cả load/store và fetch trong A/B/C đang khóa. Monitor kiểm tiến triển, nợ, đổi quyền, thay request và K4 | `locked-p-*.log` và `fixed-p-*.log`. Trên mỗi cấu hình có 5.160 cạnh tranh P0, 81 trap dự báo, 1.396 nhóm K4. `no-credit.log` phải trượt đúng DMA_GRANT_BOUND |
| VT-DISPATCH | X · REPLAY | [Hồ sơ dispatch](../evidence/compact/dispatch/README.md), hồ sơ trước sửa decoder, so ảnh RAM ngoài mode, đường thực thi, số job và tổng từng pha | `dispatch-replay.log` kiểm lại số lưu. Không tính là biên dịch và chạy lại các cấu hình rowwise |
| VT-ISA | D · REPLAY | Đối chiếu mã máy pack, zext.h và Dot4, kiểm 3 store thực vào 0x0FF0/4/8 | `logs/isa.log` trong gói đối chứng và bản dựng lại đều ghi 0x46, 0, 0x46. Xung đột với tính năng tùy chọn được tái hiện. Kiểm ISA đầy đủ còn mở |
| VT-HISTORY | L · REPLAY | Đối chiếu 6 đường × M tối đa 1/2/3/32, 5 pha, 4×/2× số đọc A, lưu các ca CPU thắng | [CSV lịch sử](../evidence/standalone/ocr/cycles.csv) · [trình đối chiếu](../tools/compare_ocr.py). Bằng chứng lịch sử tách khỏi chạy C |

### 3.1. Ma trận ghi C và tính đúng của lưu lượng

Chạy tích đầy đủ M=9…16, N thuộc {8,9,16,32} và K thuộc {63,64,65,73,74,85,86,102,103,127,128}. Mỗi hình dạng có dải đầu đủ tám hàng và dải cuối r=M−8. Chạy hai lần liên tiếp với cùng cách nhận kết quả. Lần đầu cho phép tranh chấp tự nhiên. Lần sau buộc DMA chờ ba cạnh ở yêu cầu ghi cuối mỗi panel bằng cách chặn credit nhận yêu cầu. Không tạo response giả. Polling và IRQ luân phiên theo cặp nên **mỗi hình dạng chỉ chạy một chính sách**. Dữ liệu A và B cố định tại 0x1000 và 0x2000, C tại 0x3400. Tính dot product theo chỉ số ma trận gốc từ ảnh RAM đầu vào.

| Điều kiện ở dải cuối | Hình dạng polling | Hình dạng IRQ | Job sau hai lần chạy |
|---|---:|---:|---:|
| Một panel cột, N=8 | 48 | 40 | 176 |
| N>8, tràn ở cả hai cách xếp | 34 | 38 | 144 |
| N>8, vừa ở cả hai cách xếp | 76 | 80 | 312 |
| N>8, chỉ Compact vừa | 18 | 18 | 72 |
| Tổng | 176 | 176 | 704 |

[Trình kiểm ngoại tuyến](../tools/check_compact_docs.py) dựng tập địa chỉ word của từng frame A/B từ các khoảng byte theo hàng. Mỗi frame bắt đầu với cache rỗng và duyệt địa chỉ tăng dần. Bỏ frame A ở panel cột sau nếu dải vừa. Tổng số word dự đoán nhân 4 phải bằng `dma_r` của từng job. Log này chỉ cho tổng byte đọc, chưa tách số đọc A và B ngoài phần dự đoán. VT-READER kiểm chuỗi địa chỉ ở biên khối. VT-SPLIT mới là đối chứng chạy cả hai cách xếp.

Có 4.986 cạnh chờ ghi, trong đó 4.752 cạnh được chủ động gây ra. Kiểm payload không đổi khi bị giữ, ACK cuối trước hoặc cùng cạnh hoàn tất, không còn nợ khi nhả khóa. Ở chỉ số 64 tính từ 0, ba lần chạy âm lần lượt đổi địa chỉ, dữ liệu và báo ACK sớm. Đòi lỗi đầu khớp `WRITE_ADDR_MISMATCH`, `WRITE_DATA_MISMATCH` hoặc `WRITE_ACK_MISMATCH` tại chính chỉ số đó. Chưa có kết luận cho mọi M, N, K, mẫu dữ liệu, lịch arbitration hoặc giá trị X.

### 3.2. Lỗi, ngắt và job mới sau reset

Job (9,9,4) dùng C tại 0x3200. Sau 64 word của panel đầu, tạm giữ yêu cầu ghi 0x3220. Hai loại kích thích là ép tín hiệu lỗi nội bộ khi mô phỏng và giữ credit để chính watchdog phát hiện hết hạn. Với lỗi RAM, cho ghi thật trước khi ép lỗi response. Với W1C trùng lỗi, firmware thử ghi xóa ERROR khi CPU đang che ngắt, sau đó mở ngắt và dùng ISR của SDK. Mục tiêu là thử thứ tự cập nhật tại giao diện phần cứng. Driver vận hành chỉ ghi ACK sau khi đã lưu chẩn đoán.

| Log | Sự kiện ở cạnh fatal | W1C trùng | Mã / ERR_INFO | Trạng thái trước reset | Word C đã đổi / nhận muộn |
|---|---|---|---|---|---:|
| irq-0 | Sai metadata khi giữ write | Không | 0x13 / 0xff017004 | HALT | 65 / 1 |
| irq-1 | Response lỗi sau nhận write | Không | 0x11 / 0xff017702 | HALT | 65 / 0 |
| irq-2 | Response lỗi cùng metadata sai | Không | 0x11 / 0xff017702 | HALT | 65 / 0 |
| irq-3 | Sai metadata, giữ đến reset | Không | 0x13 / 0xff017004 | DRAIN | 64 / 0 |
| irq-4 | Như irq-0 | Có | 0x13 / 0xff017004 | HALT | 65 / 1 |
| irq-5 | Như irq-1 | Có | 0x11 / 0xff017702 | HALT | 65 / 0 |
| irq-6 | Như irq-3 | Có | 0x13 / 0xff017004 | DRAIN | 64 / 0 |
| irq-7 | Giữ 4.096 cạnh thiếu tiến triển | Không | 0x15 / 0xff017305 | HALT | 65 / 1 |

Với 0x13, bit địa chỉ hợp lệ bằng 0. Hai mã khác cho ERR_ADDR=0x3220. Mọi ca đều giữ PANELS=0x01000401. Ghi muộn chỉ được trả giao dịch đã xuất hiện, cấm commit thêm panel và cấm DONE của job lỗi. ISR đọc pending 2, STATUS, PANELS, CODE, ADDR, INFO, ghi W1C=2 rồi đọc pending 0. W1C cùng cạnh fatal không làm mất ERROR. ACK trong ISR hạ IRQ, khóa vẫn giữ, MCU đọc C gây trap cause 5. Ép mất IRQ ở ca 4 phải trượt với `IRQ_LEVEL_MISMATCH`.

Reset ấm trong DRAIN hoặc HALT xóa trạng thái điều khiển. Đọc phần RAM còn sót để chẩn đoán, bỏ toàn bộ kết quả lỗi, đổi dấu A, chạy lại cùng kích thước và kiểm đủ 81 lần ghi, 81 lần đọc của MCU cùng hai guard. Còn thiếu lỗi ở đường đọc, reset với nợ đang chờ response, thay đổi kích thước và base giữa hai job, W1C trùng DONE tại top. Ca bị giữ đến reset không chứng minh khả năng tự thoát DRAIN.

### 3.3. Phân biệt bộ đếm, watchdog và cận hệ thống

- VT-ADMIT và VT-CSR kiểm giới hạn lập trình, gồm reject 4.095. Ở controller, kiểm tắt bằng 0 và chạy thật đến 4.096 hoặc 8.192. Response OK ngay cạnh ngưỡng làm count về 0. Response báo lỗi cũng là tiến triển và phải báo lỗi RAM. Không có response thì báo 0x15, giữ counter qua DRAIN. Tiêm giá trị gần trần để kiểm 32 bit và 64 bit, tránh suy diễn rằng mô phỏng đã đợi đủ 2⁶⁴ cạnh.
- Mô hình đếm độc lập lấy sự kiện tại chân handshake và stall, đối chiếu tám cặp LO/HI qua phần mềm sau từng job thành công. Controller kiểm carry từ LO sang HI, đọc lại HI theo mẫu trước cạnh, bão hòa đúng ngưỡng và vượt ngưỡng, giữ PERF_SAT, ghi nhận giao dịch ở cạnh fatal. Chưa kiểm mọi tổ hợp snapshot, reset và lỗi tại top.
- `cycles` trong WRITE_JOB là JOB_CYCLES tính cả hai cạnh. `gap` là chuỗi liên tiếp sau launch thiếu command, input, output, request, response hoặc native done trong các job thành công. Lớn nhất đo được là **34 cạnh**. Mốc 33 ở VT-CORE đo một đoạn khác, từ PLAN tới commit trong nhóm K4. VT-BOUND chứng minh 44 bằng quy nạp độc lập với hai số đo này.

<a id="compact-mcu-evidence"></a>
### 3.4. Phản ví dụ ở decoder và phép so hai bản

Đặt địa chỉ trong x1 và dữ liệu trong x2. Chương trình đặt mtvec, handler ghi địa chỉ tiếp tục vào mepc rồi MRET. Mỗi lần lỗi phải trùng PC, mcause, mtval, không ghi đích. Oracle tạo danh sách sự kiện P0, REPLY, APB, TRAP và WB của x10 theo thứ tự. Cùng ảnh nhị phân được đưa cho cả hai bản. Kiểm thêm P1 bị từ chối, trạng thái khóa và response ở cạnh sau. Chưa đối chiếu mọi thanh ghi kiến trúc hoặc toàn bộ luồng fetch suy đoán.

| Ảnh | Phạm vi và quan sát trên mỗi bản |
|---|---|
| lanes | Địa chỉ word 0x3FFC, năm loại load và ba loại store với từng offset 0…3, đọc lại và kiểm dấu. 12 trap do sai căn |
| apb | Cùng ma trận trên DIM_M. LH lẻ ở PERF_LO+1 không chốt snapshot, HI sau đó lỗi. LBU +1 và LH +2 hợp lệ cho phép đọc HI. 14 trap. Dữ liệu counter tại đây bằng 0, VT-WATCH kiểm carry riêng |
| unmapped | 11 địa chỉ × hai hướng ở ngoài RAM, cửa sổ và offset chưa ánh xạ. Đủ 22 trap đúng địa chỉ gốc |
| fetch / rvc | Lệnh 32 bit bắc qua 7 biên bank nội bộ ghi 42 vào x10. PC 0x3FFE cần nửa sau bị từ chối và bốn đích ngoài RAM khác đều trap. Tại cùng PC, C.JR hoàn thành và x10 nhận 57 sau redirect dù prefetch 0x4000 lỗi |
| reserved | Trên từng đích 0x3000 và 0x40001020, đặt word 0x807FF381 rồi thử STORE 100/101/110/011/111 và LOAD 110/011/111. Mỗi lệnh đều có LW kiểm tra sau đó |

Với STORE 100 (`0x0020C023`), D ghi byte 0x5A, lần đọc tiếp theo trả 0x807FF35A. Hai mã sau ghi nửa word và cả word, dẫn tới 0x807F5A5A và 0x55AA5A5A. LOAD 110 đọc như LW. C báo trap 2 ở cả bốn lệnh trên từng đích và giữ 0x807FF381. Cả C và D đều giữ tám trap access fault do size 11. Tổng số trap của ảnh này là 16 trên C, 8 trên D. So sánh log với đúng oracle riêng, không bỏ qua sai khác ngoài mẫu lỗi. VT-FDEC áp dụng hợp đồng yêu cầu, VT-MUTATE dùng chính D làm phản ví dụ độc lập.

[Trình chạy](../tools/compact_progress.py) chuẩn hóa xuống dòng LF trên bản sao decoder, áp patch với `--fuzz=0`, kiểm hash và thay đúng một đường dẫn khi build. Với D, yêu cầu `locked-write.log` trùng toàn bộ dòng WRITE_JOB của C, mỗi `locked-irq-i.log` đạt cùng chuỗi sự kiện đã quy định, `locked-ocr/sim.log` trùng 57 cặp (hàng, chu kỳ) của firmware tham chiếu. So 5 tensor từng lô, 1.797 nhãn khớp oracle, 1.733 nhãn khớp dữ liệu, tổng 4.000.450 chu kỳ. Biến đổi trọng số phải trượt tại FC1 trên cả hai cấu hình. Chưa so mọi ELF, mode và tổ hợp ngoại lệ đồng thời.

<a id="compact-wd-evidence"></a>
### 3.5. Khi MCU và DMA cùng yêu cầu RAM

Mỗi ảnh đặt A/B/C ở 0x1000/2000/3000, WD_LIMIT=4096, thử đọc, ghi và tìm nạp code ở cả ba vùng khóa. Tám ảnh thực hiện 1.600 vòng, mỗi vòng tám lần load ở 0x0F00…0x0F1C. Ảnh lớn nhất thực hiện 3.000 vòng. MCU phải thấy DONE trước ACK và trước ba lần đọc C tại chỉ số 0, N−1, M×N−1. Đây là ba mẫu số học trong mỗi ca tranh chấp. Kiểm toàn bộ C ở VT-WRITE là thí nghiệm khác.

| M,N,K | Tranh quyền | DMA chờ | CPU chờ | Nhóm K4 | Gap lớn nhất | PLAN đến commit lớn nhất |
|---|---:|---:|---:|---:|---:|---:|
| 9,9,65 | 443 | 31 | 412 | 68 | 31 | 27 |
| 16,32,63 | 429 | 92 | 337 | 128 | 34 | 33 |
| 15,32,73 | 946 | 85 | 861 | 152 | 34 | 33 |
| 15,32,74 | 839 | 86 | 753 | 152 | 32 | 31 |
| 14,16,85 | 445 | 39 | 406 | 88 | 34 | 33 |
| 14,16,86 | 376 | 34 | 342 | 88 | 32 | 31 |
| 13,16,102 | 348 | 37 | 311 | 104 | 32 | 31 |
| 13,16,103 | 490 | 37 | 453 | 104 | 34 | 33 |
| 32,32,128 | 844 | 150 | 694 | 512 | 31 | 27 |

Bảng trên áp dụng riêng cho từng cấu hình. Mỗi bản có 3.441 giao dịch ghi C, 591 cạnh DMA chờ và 4.569 cạnh CPU chờ do tranh quyền. Tổng cả 15 ảnh là 379.853 sự kiện oracle ở C và 379.859 ở D. Chênh lệch đến từ ảnh reserved, một transfer RAM có request và reply riêng. Các sự kiện liên quan P1 và chỉ số kiểm bổ sung được đếm riêng. Ca âm duy nhất ở đây ép mất credit DMA trên C ở (15,32,73). Ca này kiểm độ nhạy monitor, không dùng làm phản ví dụ cho fabric đúng hợp đồng.

**Nguồn gốc ngưỡng của monitor.** Duyệt 34.816 bộ (rm, rn, rk, kb) với rm,rn=1…8, rk=1…64, kb=0,4,… nhỏ hơn rk. Đếm tập word SRAM của từng slab có R≤14, I≤16, max(R+I+3)=33. Số này tính từ mô hình hình học và lịch không stall. `gap` đo chuỗi thiếu tiến triển theo CMP-WD-01. Monitor bắt gap>48 theo tổng dự kiến gồm 2 cạnh cho đầu FIFO, 34 cạnh từ PLAN đến commit kể cả hai đầu, 1 cạnh điều khiển, 5 cạnh reader, 1 cạnh tranh quyền, 1 cạnh bắt đầu pack và 4 cạnh dự phòng. Bốn cạnh dự phòng là lựa chọn kiểm thử. Không dùng tổng giả định này làm chứng minh.

**Bằng chứng ghép.** VT-FLINK chứng minh từ reset các điều kiện trong `shell.svh`. VT-BOUND dùng cùng biểu thức trong tiền đề quy nạp. Bộ giải không được phép giả định có progress hay job thành công. Trong ACTIVE bình thường, hạng giảm nghiêm ngặt trên bước im lặng và không vượt 44. Vì vậy trước sự kiện hoặc lỗi đầu tiên có tối đa 44 cạnh im lặng liên tiếp. Mỗi bước bình thường sang bình thường trước complete làm tăng cặp thứ tự hữu hạn. Vì vậy kể cả khi tắt WD vẫn phải có complete hoặc first fatal trong 4.977.409 cạnh tính cả launch. Tính cả hai cạnh có thể cần để báo lỗi, khoảng im lặng tối đa 46. Thử ép mất credit để gây timeout ở VT-FAULTIRQ nằm ngoài giả định này.

**Phạm vi còn mở.** Kiểm từng frame, quota và dữ liệu trên mọi đường đi để bác bỏ khả năng báo lỗi sai hoặc hoàn tất với kết quả sai. Kiểm phần mềm phát START và phục vụ IRQ riêng. Chạy lại proof khi đổi lịch, E1, reset, độ trễ, FIFO, cơ chế báo lỗi hoặc cách cắt dữ liệu. [Các bước suy luận và phản ví dụ](../research/compact-bounds/README.md) · [Log, mô hình và VCD](../evidence/compact/rtl-study/bounds.zip)

## 4. Formal, giả định và tính không rỗng

| Test | DUT · trạng thái | Mục tiêu và giả định | Tiêu chí, quan sát và ranh giới |
|---|---|---|---|
| VT-FLINK | F · RUN | [SoC với peer tự do](../research/compact-bounds/link.sv), ABC PDR từ reset. Kiểm mỗi giao dịch có đúng một chủ thể chờ phản hồi, giữ offer qua stall, cấp cạnh kế, trả response, PENDING và lối ra DRAIN | `bounds.zip` có link-prove PASS, 8 cover bằng Yices. Bỏ grant phải trượt assertion. Sau fatal HALT trực tiếp hoặc trong hai cạnh DRAIN khi fabric đúng hợp đồng |
| VT-BOUND | F · RUN | [Core thật và logic điều khiển tích hợp](../research/compact-bounds/global.sv), kiểm cơ sở và bước quy nạp với Bitwuzla depth 3 từ trạng thái tùy ý. Xem §3.5 | 14 cover cục bộ. Kẹt CREDIT phải trượt hạng, kẹt READ_WORDS phải trượt chuyển ISSUE. BTORMC từ reset đạt SUCCESS ở bước 45 trên 1×1×1, WD tắt, không cắt tín hiệu core. Lưu riêng `global-prove.log`, `global-cover.log` và `reach.log` |
| VT-FAPB | F · RUN | [Bridge](../front-end/formal/apb_bridge_phase.sv), reset ban đầu, input và ready/error tự do, SMTBMC/Yices, prove và cover depth 16 | Đúng pha, payload giữ qua wait và lỗi đúng cạnh. `apb-prove.log` và `apb-cover.log` qua, 9 điểm cover. Không bao trùm CSR slave |
| VT-FADDR | F · RUN | [Hàm địa chỉ](../front-end/formal/compact_addr.sv), 1…8 hàng, 1…128 chiều sâu. SMTBMC/Yices depth 2, kiểm vị trí khi index trong đoạn | Fits tương đương 512 B, hai đoạn rời nhau, địa chỉ ≤127, cover 7×73 tại 127 và 7×74 tràn. Không suy mọi index thực luôn hợp lệ |
| VT-FE1 | F · RUN | [Issuer FAST=1](../front-end/formal/issuer_e2.sv), reset đầu, 32×32×128, base 0x1000/2000/3000, peer tự do. ABC PDR cho safety và SMTBMC/Yices depth 10 cho cover | Dựng nợ từ chân request, kiểm giữ và thay cùng response OK. 7 điểm cover. Không có kết luận liveness hay mọi descriptor |
| VT-FCOL | F · RUN | [Bất biến cột](../front-end/formal/compact_column_history.sby), ABC PDR, trừu tượng hóa `state, fatal_now, pack_ready, pack_last, last_panel` | Kiểm n0 căn 8, miền và chuyển cột. Không chứng minh FSM đầy đủ. Ba bài Compact có tổng 5 tác vụ PASS trong `compact-formal.log` |
| VT-FFAB | F · RUN | [Fabric E1](../front-end/formal/compact_fabric.sv), reset đầu, ready nhận response bằng rst_n, địa chỉ và master tự do, dữ liệu SRAM thay bằng 0 | `fabric-prove/cover`. Mutual exclusion cho truy cập hợp lệ, guard, phản hồi sau 1 cạnh, hoãn P1 khi trùng ghi và ready cạnh sau tranh quyền theo §5 SPEC. 5 cover, depth 8. Chưa chứng minh dữ liệu RAM hoặc issuer giữ offer |
| VT-FWAIT | F · RUN | [Reader](../front-end/formal/compact_reader_wait.sv) TK64 giữ A, reset đầu, chỉ xét khi đang cấp dữ liệu, ir=1, không beat, response, want, waiting hay hủy. [Writer](../front-end/formal/compact_writer_wait.sv) giả sử M/N hợp lệ và ổn định khi live, monitor_live=live OR start, live nối từ start/live, không halt/fatal, chosen cần want, write_ok cần pending, đầu ra nhận đúng metadata | `reader_wait` không có chuỗi quá 5 cạnh thỏa toàn bộ tiền đề. `writer_wait` có slot thì want hoặc pending, giữ chỉ số khớp commit, slot rỗng còn panel phải ready. Mỗi khối 2 cover, depth 14 và 10. Sự phù hợp giữa giả định và pha PENDING của top còn phải kiểm |
| VT-FSTEP | F · RUN | [Chuyển trạng thái core](../front-end/formal/compact_core_steps.sv), [cutpoint](../front-end/formal/compact_core_steps.sby) ở bitmap required, trạng thái đầu tùy ý, dùng logic fatal thật, SRAM hành vi | `core_steps` kiểm các bước nạp, PLAN, giảm remain, issue, retire và pack có điều kiện. 5 cover, depth 5, đều ở step 1. Chỉ chứng tỏ tiền đề cục bộ có nghiệm. Không suy ra đường chạy từ boot, bitmap thực hay cận hoàn tất |
| VT-FFIFO | F · RUN | [FIFO thật](../front-end/formal/compact_fifo.sv), độ sâu 2 và 8, WIDTH=1. Đối chiếu hàng đợi dịch, clear, đếm, thứ tự và pop/push đồng thời lúc đầy | `fifo2` và `fifo8`, mỗi cấu hình 2 cover, depth 22. Kiểm điều khiển và một bit payload. Chưa kiểm kết nối mọi bit của hai FIFO 37 bit trong core |
| VT-FDEC | F/C · RUN | [Decoder Compact](../front-end/formal/compact_decode.sv). Word đầu vào tự do, kiểm read, write, writeback, illegal và size tương ứng nhóm LOAD/STORE. Opcode khác không phát giao dịch nhớ | `decode`, SMTBMC/Yices depth 2, 4 cover. Kiểm decoder tổ hợp. Adapter size 11 và đường trap ở SoC được thử riêng bằng mô phỏng |
| VT-MUTATE | F · RUN | [Lệnh dựng bản sai](../tools/compact_mutations.py) dùng BMC/Yices depth 14 ở thư mục riêng. Khôi phục decoder gốc, bỏ chặn P1 trùng ghi, kẹt CREDIT, hạ ordy, xóa bitmap PLAN, cấm thay đầu FIFO đầy ở D=2 và D=8 | [7 log, manifest và VCD phản ví dụ](../evidence/compact/rtl-study/mutations.zip). Mỗi ca phải trả 2 và trượt đúng assertion. Không chấp nhận lỗi build hay timeout. Chỉ kiểm độ nhạy với các lỗi này, chưa đo mutation coverage |

Bảy cặp prove/cover bổ sung có tổng 22 điểm cover. Fabric, reader, writer, core và hai FIFO dùng ABC PDR cho bước chứng minh và SMTBMC/Yices cho cover. Độ sâu cover giới hạn độ dài tìm witness. Bước chứng minh PDR chỉ áp dụng cho từng mô hình và tiền đề nêu trên. VCD có trong thư mục `*-cover/engine_0/` của gói log. Phản ví dụ ở decoder gốc cho thấy ngay cả khi không dùng mô hình RAM, `0x00005023` vẫn kích hoạt mem_write với size 01 và không báo illegal.

Mỗi lần sửa property phải ghi giả định, antecedent nào đạt được, witness và lỗi có chủ ý mà property bắt. Không cộng các điểm reachability thành độ phủ chức năng toàn chip. Khi đổi parameter, độ sâu, engine, cutpoint hoặc mô hình RAM, mở lại kết luận liên quan. Phân biệt safety với tiến triển có giả định môi trường.

## 5. Nghĩa vụ chưa đóng và tiêu chí kết thúc

| Test | DUT · trạng thái | Kích thích hoặc phạm vi bắt buộc | Điều kiện đóng và chủ trì |
|---|---|---|---|
| VT-CLOSURE | B/C/F · PLAN | Chốt danh mục assertion, cross chức năng, line/branch/FSM/toggle, phân tích X, clock/reset, cảnh báo, cấu hình và giả định. Mở rộng issuer nhiều descriptor | DV và RTL duyệt từng bin bắt buộc có hit hoặc lý do loại được duyệt. Có harness phản ví dụ, log seed, so sánh nguồn, kết quả kiểm cấu trúc và biên bản độc lập |
| VT-BOOT | I · PLAN | RAM đầu không xác định, nạp hai firmware cho kết quả khác nhau, ảnh lỗi, reset giữa nạp, timeout và readback qua cổng công bố | Tích hợp và SDK chứng minh giữ CPU đúng lúc, fetch đầu có ảnh hợp lệ và đọc kết quả không cần backdoor. Chưa có cổng này |
| VT-TEST | I · PLAN | Xác định wrapper, quyền điều khiển clock/reset, đường truy cập RAM và quan sát logic | Người phụ trách test chốt scan/ATPG, MBIST hoặc biện pháp thay thế, cách cô lập chế độ test và kế hoạch quan sát lỗi. Chưa có signoff |
| VT-PHY | I · DEFER | Giữ nghĩa vụ vật lý V2-RST-004, V2-PERF-004 và IC-PHY-01 | Thuộc đợt khác. [Điều kiện gốc](../SPEC.md#nghiệm-thu-vật-lý-toàn-soc) tiếp tục có hiệu lực |

**Phần MCU còn thiếu.** Thử ghi trùng tìm nạp lệnh 16/32 bit đúng lúc redirect và đổi quyền, IRQ cùng trap và truy cập bị chặn, phục hồi đủ ngữ cảnh, canary stack, disassembly thư viện, cấu hình tùy chọn của ISA và rà toàn bộ pipeline của decoder đã tích hợp. [Danh mục MCU cũ](../report/vplan/mcu.md) dùng để đối chiếu. Độ phủ của VT-MCU và VT-DECODE chỉ ở các mẫu nêu trong §3.4.

**Rà lint.** [138 dòng có nguồn, vị trí, ưu tiên, trách nhiệm và phép kiểm tiếp](../report/vplan/compact-lint-review.csv). P1 có một cảnh báo reset và hai cảnh báo nhiều process ghi đầu ra OpenRAM. P2 có 51 cảnh báo liên quan logic hoặc model cần kiểm chức năng. P3 có 84 mục về khai báo và định dạng. Đây là phân loại ban đầu, mọi dòng vẫn OPEN. Ở stage_if.v dòng 96, reset điều khiển enable đồng bộ của payload, còn valid bị xóa bất đồng bộ. Cần xác nhận đường nhả và RDC với ràng buộc thật.

Mỗi cross phải dùng mẫu tại đúng sự kiện. Thống kê keep ở input fire, grant ở RAM accept, error ở first fatal, commit ở ACK, state trước và sau cạnh. Không đánh dấu đã bao phủ tích Descartes chỉ vì từng trục có giá trị. Tổ hợp bất khả thi cần lý do hoặc proof, ví dụ dải 8 hàng K>64 luôn tràn. Cảnh báo cần phân loại trước gồm 6 WIDTHEXPAND của FIFO, 1 SYNCASYNCNET tại rst_n và 2 MULTIDRIVENPROC trong model OpenRAM. Một clock vẫn cần xem reset bất đồng bộ, cách nhả và phân tích đường qua miền reset. Cảnh báo trong danh sách ban đầu chưa được miễn xem xét.

## 6. Đối chứng để kiểm luận điểm

| Câu hỏi trong luận điểm | Yêu cầu quyết định | Ca kiểm và phản ví dụ |
|---|---|---|
| Q1 · Bật giữ A | CMP-STRIP-01, CMP-MEAS-01, IC-REUSE-01 | VT-REUSE, VT-OCR, VT-HISTORY. Giữ cùng reader trong từng cặp. Cùng số word giảm chưa bảo đảm cùng số chu kỳ giảm |
| Q2 · Xếp liền hai đoạn | CMP-STRIP-01, CMP-STREAM-01, IC-REUSE-02 | VT-SPLIT, VT-UCI, VT-FADDR, VT-READER, VT-SOC, VT-WRITE. Kiểm cả 7×32×74 tràn và 6×8×80 chỉ có một panel cột |
| Q3 · CPU và IP | V2-PERF-003, CMP-MEAS-01, IC-OCR-01 | VT-MODES, VT-DISPATCH, VT-OCR. Quan sát trường hợp FC2 với lô đơn CPU thắng |
| Q4 · Đại diện cho ứng dụng | V2-PERF-002, V2-PERF-003, CMP-MEAS-01 | VT-TRACE, VT-UCI, VT-PRODUCT. Nếu trace không chứa job trong miền tăng thêm, không quy lợi ích ứng dụng cho cách xếp liền |

Trạng thái REPLAY của VT-ISA và VT-SPLIT trong kế hoạch mô tả cách kiểm hồ sơ qua `make compact-docs`. Ngoài lần chạy 99 bước, hai ca này đã được biên dịch và chạy lại trên bản Git sạch của nhánh nghiên cứu 7600d03. Bản clone main có thể đối chiếu hồ sơ đã lưu. [Gói dựng lại và log của cả hai cấu hình](../evidence/compact/rtl-study/rebuild.zip) · [Lệnh tái lập riêng](../evidence/compact/rtl-study/README.md)

| Test | DUT · trạng thái | Thiết kế thí nghiệm | Điều kiện và nguồn |
|---|---|---|---|
| VT-REUSE | X · REPLAY | Reader cũ/nhanh × nạp lại/giữ A theo từng ELF. Với rowwise chạy M tối đa 1,2,32. Với tham chiếu chạy 1,32. Mỗi nhóm còn có CPU đã xếp | [10 cặp](../evidence/compact/rtl-study/effects.csv). A giảm 100.632 word ở M=32, B và C không đổi. M=32 rowwise reader nhanh giảm 206.044 chu kỳ. Chênh lệch chu kỳ là kết quả đo |
| VT-SPLIT | X · REPLAY | Compact và bản chia đôi dựng từ cùng nguồn. Tám hình dạng × polling/IRQ. Kiểm firmware và trace ngang cùng K | [16 cặp](../evidence/compact/rtl-study/jobs.csv) khớp bản dựng lại từng dòng. Giảm A đúng miền, B/C không đổi. Đòi khớp cả ca K=74 và N=8 có chênh bằng 0 |
| VT-MODES | X · REPLAY | Cùng build rowwise, M tối đa 1 và 32. Scalar, Dot4 tự xếp, Dot4 xếp sẵn, IP. Kiểm mode/pack và dữ liệu chuẩn hóa | [8 kết quả](../evidence/compact/rtl-study/modes.json). Tự xếp đúng 592 store word/lô, CPU 0 job và IP 2 job/lô. Marker 1→6 bao gồm chi phí riêng trong firmware |
| VT-TRACE | X · REPLAY | Duyệt toàn miền hình học theo word, kiểm trace VWW cat hai graph và log SoC host 1 chu kỳ/word | [Bộ đếm](../tools/compact_workloads.py) đối chiếu SHA, job và C của 31 op mỗi graph. Có 6.528 hình dạng tăng thêm nhưng 0/698 và 0/566 job thực trong hai trace |
| VT-UCI | C/X · RUN | [Hệ số Fourier UCI và oracle khoảng cách](../research/compact-digits/README.md), 500 mẫu, N=10, K=76, 12 cỡ lô × polling/IRQ × chia đôi/Compact. Kiểm ảnh RAM, ELF, 5.000 tích vô hướng và 500 nhãn mỗi lịch | [4.356 lượt khởi động](../evidence/compact/rtl-study/digits/runs.zip), [24 cặp](../evidence/compact/rtl-study/digits/result.json). Kiểm A giảm đúng đuôi 5/6, B/C bằng nhau, khớp mọi mẫu oracle, 367/500 nhãn thật. Bốn ca âm phải bắt sai tích hoặc nhãn đầu tiên. Lô 6 giảm 6,38% polling và 6,15% IRQ. Lô 32 nhanh nhất đã thử và hòa |
| VT-PRODUCT | X · PLAN | Khóa trước ứng dụng độc lập, lịch tile, firmware, phân bố lô, chính sách host và ngưỡng đánh đổi. So Stream-0B, chia đôi và Compact trên cùng điều kiện | Kiến trúc và firmware báo tổng chu kỳ, phần job thuộc miền, tỷ trọng chu kỳ mốc, traffic, storage ngoài SRAM và chi phí chuẩn bị. Không dùng các bảng hiện có để tuyên bố tối ưu sản phẩm |

## Chạy lại và đọc coverage

Từ gốc repo với môi trường EDA của dự án, dùng thư mục chưa tồn tại cho lần chạy mới. Công cụ dùng Python 3.10 trở lên, make, GNU patch, Verilator, Yosys/SBY, ABC, Yices, Bitwuzla, BTORMC, trình C++ và Clang/LLD RISC-V. Hồ sơ [run.json](../evidence/compact/rtl-study/run.json) ghi lệnh, tham số, hash đầu vào và log.

```sh
make compact-docs
make compact-rtl RUN="$PWD/build/compact-$(date +%Y%m%d-%H%M%S)"
python3 -B research/compact-bounds/run.py --run "$PWD/build/bounds-$(date +%Y%m%d-%H%M%S)"
python3 -B research/compact-digits/run.py --run "$PWD/build/digits-$(date +%Y%m%d-%H%M%S)"
python3 -B tools/compact_mutations.py --out "$PWD/build/mutations-$(date +%Y%m%d-%H%M%S)"
```

`compact-docs` kiểm tính nhất quán của hồ sơ đã lưu. `compact-rtl` tạo lần chạy 99 bước kèm replay dispatch. Hai lệnh trong research chạy lại proof ghép và ứng dụng UCI riêng ngoài 99 bước. Lệnh cuối chạy VT-MUTATE riêng và lưu manifest cùng các phản ví dụ. Đối chứng X có quy trình riêng trong [sổ bằng chứng](../evidence/compact/rtl-study/README.md). Trạng thái `CHECKS_PASSED` chỉ áp dụng các điều kiện runner kiểm. Xem cả `lint_review`, `rtl_signoff` và cột còn thiếu của CSV. Khi lỗi, giữ thư mục cũ và dùng RUN mới. Không tái sử dụng log của build khác để đóng lỗi.

**Quy trình duyệt.** Người giữ SPEC duyệt thay đổi giao diện và ảnh hưởng profile. Người thiết kế rà RTL và nguyên nhân. DV độc lập xác nhận checker, lỗi âm, coverage và giả định. SDK xác nhận trình biên dịch, API, khởi động và khôi phục. Mỗi ngoại lệ ghi ID, cấu hình, lý do, rủi ro còn lại, người duyệt, revision và điều kiện mở lại. Bất kỳ thay đổi giao thức, lịch, firmware, oracle, model hoặc cờ dựng nào đều cần đánh giá lại các ID phụ thuộc. Hiện chưa có chữ ký độc lập.

Cách tách trạng thái thiết kế, DV và phần mềm tham khảo [các giai đoạn OpenTitan](https://opentitan.org/book/doc/project_governance/development_stages.html) và [checklist công khai](https://opentitan.org/book/doc/project_governance/checklist/index.html). Việc tách kế hoạch kiểm thử khỏi các điểm cần đo độ phủ dựa trên [phương pháp DV của OpenTitan](https://opentitan.org/book/doc/contributing/dv/methodology/index.html). Cách ghi register map tham khảo [regtool](https://opentitan.org/book/util/reggen/index.html). Việc tách trace, bộ phát lại và mô hình tham chiếu có tiền lệ trong [hướng dẫn kiểm chứng NVDLA](https://nvdla.org/hw/v2/verif_guide.html). Dự án dùng SystemVerilog, C/C++, Python và formal theo hồ sơ. Bộ kiểm chứng UVM bổ sung được công bố trong phụ lục bên dưới. Chưa đánh giá tuân thủ AMBA đầy đủ hoặc xác nhận đạt chứng nhận của tổ chức khác.

[vPlan của main trước V4](https://github.com/hoafff/da20261-gemm-reuse/blob/a655de3b3e0e4b2b8efbcf2f2ebbbf021d8fb9ce/report/verification-plan.md) · [vPlan gốc r4.5](../reference/r4.5/verification-plan.md). Bản chuẩn để chỉnh là `report/verification-plan.md`. Bản ở `docs/verification-plan.md` phải giống từng byte.

**Phụ lục kiểm chứng UVM.** [Phương pháp đo, đối chiếu yêu cầu và giới hạn](../front-end/uvm/mdv/REVIEW.md) · [Kết quả thực nghiệm](../front-end/uvm/mdv/RESULTS.md). Các phép đo bổ sung không thay đổi số liệu gốc, trạng thái yêu cầu hay phạm vi của kế hoạch này.
