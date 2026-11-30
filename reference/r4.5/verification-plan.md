# Kế hoạch kiểm chứng DA20261 · System SPEC 2.0-r4.5

Ngày 2026-11-19 · [System SPEC 2.0-r4.5](SPEC.md) · SHA-256 của SPEC `a8dc9bb71f4a5e0cce3463152d54cf0c2ac3a2bfdbdfd233fc477588077fadd9`.

Đối tượng nghiệm thu logic là `base`, ABI MMIO/native 3.0, 25 offset, DMA E2, RAM hệ thống 16 KiB 1RW+1R, SRAM toán hạng 512 B 1RW, panel 8×8, TK32, bốn Dot4 và tám counter bão hòa 64 bit. Các phép thử tiến tới r4.5 đều **NOT_RUN trên RTL thực hiện hợp đồng mới**. Từng dòng dưới đây giữ mức bằng chứng lúc phát hành r4.4, bổ sung cả kết quả đúng lẫn phản ví dụ tại `8b37043`. Mức cũ gồm 1 dòng tĩnh, 69 dòng một phần và 6 dòng chưa chạy trực tiếp. [Hồ sơ nguồn](#nguon) · [18 phép thử phản biện](#dinh-huong) · [Bằng chứng phản biện](evidence/DA20261-r44-bang-chung-phan-bien.zip)

[Demo bốn job qua MCU](#fw-chain) · [Fetch và replay P1](#if-lookup) · [Oracle chẩn đoán](#err-select) · [Phép so E1/E2 và giữ A](#perf-pair) · [Điều kiện nghiệm thu](#dong)

## Ma trận 76 yêu cầu

ID theo thứ tự định nghĩa tại §16. Cột ca dẫn tới stimulus, điểm lấy mẫu và oracle. Cột lịch sử ghi phần đã quan sát trên nguồn cũ. Việc đóng một yêu cầu r4.5 cần kết quả của các ca và các bin liên quan trên cùng cấu hình ứng viên. [Danh mục yêu cầu trong SPEC](SPEC.md#s16) · [Điều kiện đóng](#dong)

| ID | Điều kiện chấp nhận r4.5 | Ca kiểm | Mức r4.4 và quan sát lịch sử | r4.5 |
| --- | --- | --- | --- | --- |
| V2-DOC-001 | Khóa revision, SHA, profile, nghĩa của USER/SPEC/SOURCE/ENV/CALC và nguồn mỗi số đo. | [DOC-ABI](#doc-abi) | Tĩnh · Đối chiếu hash và danh mục ở bản đã phát hành. [Kiểm tài liệu](#src-doc) | Đã kiểm tĩnh (tài liệu) |
| V2-DOC-002 | So byte/word, KiB, thứ tự M,N,K, endian, khoảng [lo,hi) và giá trị trước/sau cạnh trên một trace có đọc và ghi. | [DOC-ABI](#doc-abi) · [BUS-RANGE](#bus-range) | Một phần · Đã kiểm lane/mask ở fabric. [Fabric](#src-fabric) | NOT_RUN |
| V2-ARCH-001 | CPU cấu hình qua APB. Từ một START, DMA tự đọc A/B và ghi đủ C, firmware chờ và đọc kết quả. | [GEMM-C](#gemm-c) · [FW-CHAIN](#fw-chain) | Một phần · Đã boot và so C bằng TB ở polling/IRQ riêng. [SoC](#src-job) | NOT_RUN |
| V2-ARCH-002 | Mỗi command, beat, response, panel_commit và job_complete có đúng một chủ và cập nhật đúng một lần, kể cả cạnh lỗi. | [DMA-ISSUE](#dma-issue) · [OUT-QUOTA](#out-quota) · [ERR-DRAIN](#err-drain) | Một phần · Scoreboard C và beat dư ở ACK cuối đã hoạt động. [Trace IRQ](#src-irq) | NOT_RUN |
| V2-ARCH-003 | Elaborate đúng RAM 4096×32 P0/P1, SRAM 128×32 1RW, 4 Dot4, TK32, FIFO 2/8, slab đơn và 16 context. | [DOC-ABI](#doc-abi) · [CORE-TAG](#core-tag) · [PPA-12](#ppa-12) | Một phần · Đã elaborate logic và chạy base với array hành vi. [Cấu trúc](#src-struct) | NOT_RUN |
| V2-ARCH-004 | Luồng MCU MEM/WB, P0 dùng chung, fetch P1 nhận trả tường minh, trap và IRQ hoạt động qua stall/redirect. | [IF-LOOKUP](#if-lookup) · [IF-TRAP](#if-trap) · [IF-EPOCH](#if-epoch) · [CPU-ACCESS](#cpu-access) · [FW-ERROR](#fw-error) | Một phần · Boot/MUL đã có, IF để lọt lệnh ở cả bốn biên cấm. [MCU](#src-cpu) · [Fetch](#h-fetch-1) | NOT_RUN |
| V2-ARCH-005 | Bảy chức năng core bảo toàn credit, thứ tự descriptor và quyền sở hữu từ loader tới C writer. | [CORE-TAG](#core-tag) · [DMA-FRAME](#dma-frame) · [DMA-ISSUE](#dma-issue) | Một phần · Đã thấy luồng nhiều panel/chunk. [SoC](#src-job) | NOT_RUN |
| V2-MATH-001 | Từng C bằng tổng signed INT8 toàn K. Dot4 đủ 18 bit, mở dấu 32, kể cả toàn −128 và −128×127. | [GEMM-C](#gemm-c) · [CORE-TAG](#core-tag) | Một phần · Đã chạy hai mẫu cực trị. [SoC](#src-job) | NOT_RUN |
| V2-MATH-002 | Nhận min/max, từ chối 0, max+1 và high bits của từng DIM trước truncate 32→16. | [REG-START](#reg-start) · [NATIVE-CMD](#native-cmd) | Một phần · Đã thấy reject high bit M và hai shape đầu/cuối miền. [APB](#src-reg) · [SoC](#src-job) | NOT_RUN |
| V2-MATH-003 | Lane ngoài tail bằng 0, không lấy SRAM chưa nạp, không ghi C ngoài shape. So mọi mask đuôi M/N/K. | [GEMM-C](#gemm-c) · [DMA-FRAME](#dma-frame) · [CORE-TAG](#core-tag) | Một phần · Đã so tail 9×17×65 và canary. [SoC](#src-job) | NOT_RUN |
| V2-LAYOUT-001 | Base căn 8, row-major dense, stride byte K/N/4N. So từng địa chỉ và byte C khi relocation và đầu hàng lệch word. | [GEMM-C](#gemm-c) · [DMA-FRAME](#dma-frame) · [BUS-RANGE](#bus-range) | Một phần · Đã chạy stride lẻ tại bases cố định. [SoC](#src-job) | NOT_RUN |
| V2-MEM-001 | Giải mã trọn địa chỉ trước cắt bit. CPU data lỗi 5/7. P1 ngoài RAM hoặc bị khóa trả lỗi theo word, lệnh cần word đó trap 2 tại PC gốc. | [BUS-RANGE](#bus-range) · [IF-TRAP](#if-trap) · [IF-EPOCH](#if-epoch) | Một phần · Có guard P0. Cả word cấm và nửa sau cấm từng trở thành NOP/ADDI hợp lệ. [Fabric](#src-fabric) · [Fetch](#h-fetch-1) | NOT_RUN |
| V2-MEM-002 | Map, stack khi ISR và lifetime ở max job nằm trong 16 KiB, RA/RB/RC tách code/stack/metadata. | [FW-CHAIN](#fw-chain) · [BUS-RANGE](#bus-range) | Một phần · Có map và watermark user/IRQ cho ELF cũ. [MCU](#src-cpu) | NOT_RUN |
| V2-MEM-003 | Dùng ít nhất 33 bit tính end và round-up, cho kết thúc tại 0x4000, từ chối tràn/range sai. Mọi word DMA nằm trọn trong object đúng hướng. | [REG-START](#reg-start) · [BUS-RANGE](#bus-range) · [DMA-FRAME](#dma-frame) | Một phần · Đã thử base gần trần 32 bit. [APB](#src-reg) | NOT_RUN |
| V2-MEM-004 | Quét A–B, A–C, B–C theo vùng đã làm tròn. Chạm biên được phép, giao nhau trả OVERLAP và base object thứ hai theo ưu tiên. | [REG-START](#reg-start) · [BUS-RANGE](#bus-range) | Chưa chạy · Chưa có phép quét trực tiếp từng cặp trong gói gốc. [Kiểm tài liệu](#src-doc) | NOT_RUN |
| V2-MEM-005 | Khóa từ START tới success/reset. Sau fatal kể cả W1C, load CPU vào panel đã commit trap 5, store trap 7. IF tái xét quyền của word đang chờ. | [BUS-RANGE](#bus-range) · [IF-EPOCH](#if-epoch) · [FW-ERROR](#fw-error) | Một phần · Đã thấy lock=1 sau W1C, trace dừng trước load C của MCU. [Trace IRQ](#src-irq) | NOT_RUN |
| V2-MEM-006 | P0 1RW, P1 1R, một acceptance vật lý/cổng/cạnh. Ánh xạ word 0…4095, P1 trả đúng lookup ở E+1. | [IF-LOOKUP](#if-lookup) · [BUS-ARB](#bus-arb) · [BUS-ELASTIC](#bus-elastic) | Một phần · Đã quan sát latency/owner ở RAM hành vi. [Fabric](#src-fabric) | NOT_RUN |
| V2-MEM-007 | Cùng word, store CPU P0 hợp lệ thắng, P1 bị hoãn rồi đọc đủ word sau ghi. Cho read/read. Mọi layout hợp lệ chạy được với padding 0. | [IF-LOOKUP](#if-lookup) · [IF-EPOCH](#if-epoch) · [CPU-ACCESS](#cpu-access) | Một phần · TB cũ đòi chặn write. Quét chương trình có 2 trap store trong 160 bố trí. [Fabric](#src-fabric) · [160 ảnh lệnh](#h-software-3) | NOT_RUN |
| V2-IF-001 | APB4 32 bit, PSTRB 4, offset 12 sau decode toàn base. Default-error và byte lanes đúng trên MCU. | [REG-ACCESS](#reg-access) · [CPU-ACCESS](#cpu-access) · [CPU-PERF](#cpu-perf) | Một phần · MCU SB/SH qua bridge, polling vào slave thật. [MCU](#src-cpu) | NOT_RUN |
| V2-IF-002 | SETUP không side effect. ACCESS hoàn tất đúng một lần. START eligible cấu hình sai tạo đúng một diagnostic/event dù PSLVERR. | [REG-ACCESS](#reg-access) · [REG-START](#reg-start) · [RST-EPOCH](#rst-epoch) | Một phần · Đã đếm transfer, START và config reject. [APB](#src-reg) | NOT_RUN |
| V2-IF-003 | Theo dõi req/rsp từng master, hướng và mask, response guard cho đúng owner với data=0 và không ce. P1 có valid/error riêng. | [BUS-ARB](#bus-arb) · [BUS-ELASTIC](#bus-elastic) · [IF-LOOKUP](#if-lookup) | Một phần · Đã có guard song song P0 hợp lệ bằng RAM 4 trạng thái. [Fabric](#src-fabric) | NOT_RUN |
| V2-IF-004 | Mỗi master ≤1 outstanding. Nếu nhận ở E0, thu response ở E1 thì sớm nhất E2 mới offer kế. Giữ request/response ổn định khi stall. | [BUS-ELASTIC](#bus-elastic) · [DMA-ISSUE](#dma-issue) · [ERR-DRAIN](#err-drain) | Một phần · Có monitor base không accept liền cạnh. Hold response ngoài ENV còn phải thử. [Fabric](#src-fabric) · [SoC](#src-job) | NOT_RUN |
| V2-IF-005 | Adapter phát một lần ở MEM/WB, kiểm lệch theo size trước align, load sign/offset đúng, IRQ/stall không gây lặp write-back hay store. | [CPU-ACCESS](#cpu-access) · [CPU-PERF](#cpu-perf) | Một phần · SB/SH và SW lệch đúng. Đối chứng MUL trước/sau sửa trả 63/63 và 63/33. [MCU](#src-cpu) | NOT_RUN |
| V2-IF-006 | Read SRAM IP E→E+1 đúng tag, 1RW, mask thấp ứng byte thấp, write không tạo read response. Reset xóa valid, giữ array. | [CORE-TAG](#core-tag) · [IF-LOOKUP](#if-lookup) · [RST-EPOCH](#rst-epoch) · [PPA-12](#ppa-12) | Một phần · Có array hành vi, chưa có binding macro vật lý. [Cấu trúc](#src-struct) | NOT_RUN |
| V2-IF-007 | Đúng widths command/stream/status, reset, code native 0/1/2/3. Đưa command sai rồi command tốt vào core trực tiếp. | [NATIVE-CMD](#native-cmd) · [DMA-FRAME](#dma-frame) | Một phần · Native32 đã chạy. Direct sau lỗi dimension chỉ nhận command đầu. [Direct native](#h-edges-5) | NOT_RUN |
| V2-IF-008 | Giữ valid/payload khi stall. Tách lỗi dimension khỏi fatal 2/3 và DMA fatal. Kiểm done tại t+1, cmd_ready sớm nhất t+2. | [NATIVE-CMD](#native-cmd) · [OUT-DONE](#out-done) · [ERR-DRAIN](#err-drain) | Một phần · Có log last/done. Đã thấy mất cmd khi timeout và sinh input mới sau fatal. [CMD](#h-edges-2) · [Input](#h-feed-1) | NOT_RUN |
| V2-IF-009 | Theo tag p/c/kbase/context và từng handshake tới commit qua stall, flush/reset, sai tag có detector và code 3. | [CORE-TAG](#core-tag) · [NATIVE-CMD](#native-cmd) · [RST-EPOCH](#rst-epoch) | Chưa chạy · Chưa có monitor tag đầu-cuối hay phép tiêm kích detector code 3. [Cấu trúc](#src-struct) | NOT_RUN |
| V2-REG-001 | Đọc/ghi cả 25 offset, reset/mask/quyền mỗi state, lỗi WO/RO/reserved/unaligned, so sáu hằng nhận diện. | [REG-ACCESS](#reg-access) · [FW-ENTRY](#fw-entry) | Một phần · Có APB trực tiếp và firmware đọc ID/capability. [APB](#src-reg) · [SoC](#src-job) | NOT_RUN |
| V2-REG-002 | Từng bit STATUS/PANELS/ERR_INFO/reserved theo snapshot cạnh, so cả word ở mọi nguồn lỗi và counter. | [REG-ACCESS](#reg-access) · [ERR-SELECT](#err-select) · [PERF-COUNT](#perf-count) | Một phần · Đã thấy trường NATIVE_CODE lẫn vào lỗi memory và tag panel sai. [C-write](#h-edges-6) · [Trace IRQ](#src-irq) | NOT_RUN |
| V2-REG-003 | Map/quyền/reserved/state xét trước no-op, merge byte và W1C đúng. Ghi CFG zero-strobe khi BUSY vẫn lỗi. | [REG-ACCESS](#reg-access) · [CPU-ACCESS](#cpu-access) | Một phần · Đã thử RO/WO, read strobe sai và zero-strobe. [APB](#src-reg) | NOT_RUN |
| V2-REG-004 | READY xét nợ CPU/DMA, cmd_ready và pending trước cạnh. Snapshot bất biến. CFG_REJECT giữ đủ bộ lỗi đầu qua W1C/lần reject kế. | [REG-START](#reg-start) · [BUS-ELASTIC](#bus-elastic) · [FW-ENTRY](#fw-entry) | Một phần · BAD_DIM rồi BAD_RANGE giữ lỗi đầu và START tốt tiếp theo. [APB](#src-reg) | NOT_RUN |
| V2-REG-005 | LO snapshot trước cạnh, HI trả cùng mẫu/selector qua rollover/IRQ. Ghi SEL byte 0 kể cả cùng giá trị, START hoặc reset xóa valid. | [PERF-COUNT](#perf-count) · [CPU-PERF](#cpu-perf) | Một phần · HI invalid và ba lệnh LBU/LH/LW vào PERF_LO đã quan sát. [APB](#src-reg) · [CPU subword](#h-software-0) | NOT_RUN |
| V2-DMA-001 | Một command cả job, A rồi B từng chunk của từng panel, output row-major theo panel. Đối chiếu từng byte/word. | [DMA-FRAME](#dma-frame) · [GEMM-C](#gemm-c) | Một phần · Nhiều panel/chunk đã đúng C trên các shape đo. [SoC](#src-job) | NOT_RUN |
| V2-DMA-002 | Keep đầu thấp, tail mở beat mới theo frame, last chỉ ở cuối toàn job. Beat input sai không ghi SRAM, core báo 2. | [DMA-FRAME](#dma-frame) · [NATIVE-CMD](#native-cmd) | Một phần · Đã thử frame tail hợp lệ. [Traffic](#src-traffic) | NOT_RUN |
| V2-DMA-003 | Invalidate cache đầu frame, đếm hợp các word chứa byte cần của frame và so data/keep ở native. | [DMA-FRAME](#dma-frame) · [DMA-ISSUE](#dma-issue) | Một phần · Đã so word đọc theo oracle độc lập cho từng job. [Traffic](#src-traffic) | NOT_RUN |
| V2-DMA-004 | Mỗi C một write mask F và một response. Quota xét trước cạnh cả khi ready=0 tại biên panel hoặc ACK cuối. | [OUT-QUOTA](#out-quota) · [DMA-FRAME](#dma-frame) · [ERR-SELECT](#err-select) | Một phần · Đã bắt beat dư ở ACK cuối nhưng diagnostic nguồn output có PANEL sai. [Trace IRQ](#src-irq) | NOT_RUN |
| V2-DMA-005 | Writer tiến khi input stall. Record A/B/C giữ tới response, write ưu tiên khi chọn mới. Fatal giữ offer cũ, cấm phát offer mới. | [DMA-ISSUE](#dma-issue) · [ERR-DRAIN](#err-drain) | Một phần · Có overlap. Đã thấy timeout mất metadata của read outstanding và input mới sau lỗi. [Read A](#h-edges-3) · [Input](#h-feed-1) | NOT_RUN |
| V2-BUF-001 | Kiểm depth/width và số bản sao qua elaboration. 512 B array tách khỏi context 256 B, slab 64 B, FIFO 2/8, pipeline và các slot DMA. | [CORE-TAG](#core-tag) · [DMA-ISSUE](#dma-issue) · [PPA-12](#ppa-12) | Một phần · Có cấu trúc RTL, chưa có diện tích mapped. [Cấu trúc](#src-struct) | NOT_RUN |
| V2-BUF-002 | FIFO full+pop cho phép push, empty không bypass. Giữ head khi stall, reserve đích trước SRAM read, reset và native fatal hủy đúng chỗ. | [CORE-TAG](#core-tag) · [OUT-QUOTA](#out-quota) · [RST-EPOCH](#rst-epoch) | Một phần · FIFO đã chuyển dữ liệu qua SoC. [SoC](#src-job) | NOT_RUN |
| V2-BANK-001 | A word 0…63, B word 64…127 theo rk/rn. So địa chỉ, mask, tất cả byte được phép và lane zero ở tail. | [DMA-FRAME](#dma-frame) · [CORE-TAG](#core-tag) · [GEMM-C](#gemm-c) | Một phần · Đã so số IP access và C cho shape đầy/đuôi. [Traffic](#src-traffic) | NOT_RUN |
| V2-BANK-002 | Mỗi cạnh 1RW có duy nhất owner đúng pha. Đổi owner sau written-last/drain, tiêm xung đột phải chặn access sai và báo native 3. | [CORE-TAG](#core-tag) · [NATIVE-CMD](#native-cmd) | Một phần · Có monitor một access/cạnh ở base. [SoC](#src-job) | NOT_RUN |
| V2-BANK-003 | Đúng một clear/panel, mỗi issue live có một commit đúng p/c/kbase/context sau pipeline, giữ C qua chunk, không reissue context còn pending. | [CORE-TAG](#core-tag) · [GEMM-C](#gemm-c) | Một phần · Có số học cực trị và shape nhiều chunk. [SoC](#src-job) | NOT_RUN |
| V2-BANK-004 | Đếm R/I từng descriptor. So cạnh PLAN→commit cuối khi đủ ENV, ≤48/K4, overhead ≤16, pack ≤64 và tổng compute/control/pack ≤1616. | [CORE-BOUND](#core-bound) · [WD-TICK](#wd-tick) | Một phần · Mẫu RTL base lớn nhất quan sát 41. CALC vét hết R chỉ đóng phép đếm địa chỉ. [Kiểm tài liệu](#src-doc) · [Traffic](#src-traffic) | NOT_RUN |
| V2-BANK-007 | Pack một C theo q, giữ C/q ở FIFO đầy, chỉ free context sau push cuối, FIFO sở hữu bản sao tới out_fire. | [CORE-TAG](#core-tag) · [OUT-QUOTA](#out-quota) | Một phần · Đã so thứ tự C/last nhiều panel. [SoC](#src-job) | NOT_RUN |
| V2-BANK-008 | Base invalidate A cuối chunk/panel sau retire cuối, nạp lại cho pn kế. Không tái dùng byte-valid sau START/reset. | [DMA-FRAME](#dma-frame) · [CORE-TAG](#core-tag) · [RST-EPOCH](#rst-epoch) | Một phần · Có số đọc lại A cho base. [Traffic](#src-traffic) | NOT_RUN |
| V2-BANK-009 | A/B cùng p/c/epoch mới được read, B giữ tới hết pending/slab/pipeline, clear cùng A, descriptor mới không đè response cũ. | [CORE-TAG](#core-tag) · [RST-EPOCH](#rst-epoch) | Một phần · Đã chạy nhiều pm/pn/chunk. [SoC](#src-job) | NOT_RUN |
| V2-ARB-001 | Turn reset=CPU, chỉ P0 SRAM accept đổi turn. Cả hai master giữ request, đúng owner với G≤4 trong ENV. P1 và guard không lấy turn. | [BUS-ARB](#bus-arb) · [IF-LOOKUP](#if-lookup) | Một phần · Đã có 4 grant CPU và 4 grant DMA trong 8 grant. [Fabric](#src-fabric) | NOT_RUN |
| V2-ARB-002 | Read sau write thấy đúng byte đã merge. Guard response song song P0 đúng master. Replay P1 thấy toàn word mới. | [BUS-ARB](#bus-arb) · [BUS-ELASTIC](#bus-elastic) · [IF-LOOKUP](#if-lookup) | Một phần · Mask và guard song song đã có, oracle collision cũ trả word cũ. [Fabric](#src-fabric) | NOT_RUN |
| V2-LIVE-001 | C writer/response tiến độc lập input. Chứng minh liveness với fairness/latency đã nêu, và giữ giao dịch an toàn khi backend đứng. | [DMA-ISSUE](#dma-issue) · [CORE-BOUND](#core-bound) · [BUS-ELASTIC](#bus-elastic) · [ERR-DRAIN](#err-drain) | Một phần · Có job poll/IRQ hoàn tất. [SoC](#src-job) | NOT_RUN |
| V2-JOB-001 | Một job giữ snapshot/khóa. Kiểm STATE, BUSY, READY, FATAL và MEM_QUIET ngay sau admission/success/fatal/drain. | [REG-START](#reg-start) · [ERR-DRAIN](#err-drain) · [OUT-DONE](#out-done) | Một phần · Có timeout vào STATE=5 dù đã quiet. [Timeout](#h-edges-0) | NOT_RUN |
| V2-JOB-002 | So DMA_PHASE từ sự kiện/credit trước cạnh, gồm OVERLAP, WRITE_C, PANEL_COMMIT, WAIT_DONE và NONE trong CMD_PENDING/fatal. | [DMA-ISSUE](#dma-issue) · [OUT-QUOTA](#out-quota) · [ERR-SELECT](#err-select) | Chưa chạy · Chưa có oracle bao mọi phase. Probe có một mốc WRITE_C. [Trace IRQ](#src-irq) | NOT_RUN |
| V2-JOB-003 | Reset thắng. Ghi sổ fire hiện hữu, fatal thắng commit/success, START xét pre-state và event IRQ thắng W1C. | [ERR-SELECT](#err-select) · [ERR-DRAIN](#err-drain) · [REG-ACCESS](#reg-access) · [OUT-DONE](#out-done) | Một phần · Đã chặn success khi beat dư trùng ACK OK cuối. [Trace IRQ](#src-irq) | NOT_RUN |
| V2-JOB-004 | Hai success trong cùng boot sau ack đúng bit. Dữ liệu, snapshot, tiến độ, cờ done và kết quả của từng job độc lập. | [FW-CHAIN](#fw-chain) · [REG-START](#reg-start) | Một phần · Đã retry sau config reject, các success cũ thuộc lượt boot riêng. [APB](#src-reg) · [SoC](#src-job) | NOT_RUN |
| V2-DONE-001 | Chỉ response OK cuối panel với quota đủ, slot/nợ sạch và không lỗi mới tăng COMPLETED một lần. Giữ các panel đã commit khi fatal. | [OUT-QUOTA](#out-quota) · [OUT-DONE](#out-done) · [FW-ERROR](#fw-error) | Một phần · Một panel chặn được commit, hai panel giữ 1/2 dù 72 write đã tới RAM. [Trace IRQ](#src-irq) | NOT_RUN |
| V2-DONE-002 | Last fire tại t, lấy mẫu done đúng một lần tại t+1, success sớm nhất tại t+2 nếu đủ điều kiện. Thiếu/sớm/trễ/lặp phân xử đúng. | [OUT-DONE](#out-done) · [OUT-QUOTA](#out-quota) · [FW-CHAIN](#fw-chain) | Một phần · Đã so last ACK/done/success trên job thường, có phép chèn done sớm. [SoC](#src-job) · [Input](#h-feed-1) | NOT_RUN |
| V2-IRQ-001 | IRQ mức theo pending AND enable. Event cùng W1C thắng, mask không xóa pending, ack không clear STATUS/lock. | [REG-ACCESS](#reg-access) · [FW-ERROR](#fw-error) · [FW-ENTRY](#fw-entry) | Một phần · Đã quan sát DONE, ERROR, enable và ack. [APB](#src-reg) · [Trace IRQ](#src-irq) | NOT_RUN |
| V2-IRQ-002 | ISR đọc CODE/ADDR/INFO trước W1C lỗi, ghi nhận cả ba, đọc lại pending, chịu được IRQ trễ/spurious pending=0. | [FW-ERROR](#fw-error) · [FW-ENTRY](#fw-entry) | Một phần · Phản ví dụ trực tiếp. W1C tại 2.337, lần đọc CODE tại 2.379. [Trace IRQ](#src-irq) | NOT_RUN |
| V2-ERR-001 | Tách lỗi CPU/APB, reject cấu hình và fatal của job. So trap, IRQ, thay đổi staging, C, khóa và khả năng retry ở từng lớp. | [REG-START](#reg-start) · [BUS-RANGE](#bus-range) · [FW-ENTRY](#fw-entry) · [FW-ERROR](#fw-error) | Một phần · Đã thấy ba lớp ở ca riêng. [APB](#src-reg) · [Fabric](#src-fabric) | NOT_RUN |
| V2-ERR-002 | Chọn đúng CODE và toàn bộ ADDR/INFO của sự kiện thắng, gồm orphan, pre-offer, TIMEOUT có/không record, output/done ở mọi quota. | [ERR-SELECT](#err-select) · [WD-TICK](#wd-tick) · [FW-ERROR](#fw-error) | Một phần · PANEL=01 sau hết output, orphan bị báo memory, nợ read mất địa chỉ, trộn native vào lỗi write. [IRQ](#src-irq) · [Orphan](#h-edges-4) · [Write](#h-edges-6) | NOT_RUN |
| V2-ERR-003 | Reset rồi MEM có nợ khớp > NATIVE > STREAM_META > INTERNAL > TIMEOUT. Chốt nguyên tử một bộ, giữ diagnostic đầu qua W1C và sự kiện sau. | [ERR-SELECT](#err-select) · [REG-START](#reg-start) | Một phần · Đã giữ lỗi reject đầu. STREAM_META cùng timeout từng trả CODE=13 nhưng SOURCE=5. [APB](#src-reg) · [Hai nguồn](#h-edges-1) | NOT_RUN |
| V2-ERR-004 | Giữ offer RAM/cmd/input đã thấy. Sau fatal cấm sinh mới, chỉ drain nợ RAM, chọn DRAIN/HALT ngay theo nợ sau cạnh. Late cmd_fire chỉ trả offer cũ. | [ERR-DRAIN](#err-drain) · [DMA-ISSUE](#dma-issue) · [NATIVE-CMD](#native-cmd) | Chưa chạy · Ở lần phát hành chưa có ca trực tiếp. Phản biện tái hiện mất cmd, sinh input mới và DRAIN khi quiet. [CMD](#h-edges-2) · [Input](#h-feed-1) · [Timeout](#h-edges-0) | NOT_RUN |
| V2-ERR-005 | FATAL giữ BUSY và khóa tới reset chung dù memory quiet. Sau reset nạp A/B mới, chỉ epoch mới được commit. | [RST-EPOCH](#rst-epoch) · [FW-ERROR](#fw-error) · [FW-CHAIN](#fw-chain) | Một phần · Có HALT/lock sau lỗi. Chuỗi phục hồi MCU còn thiếu. [APB](#src-reg) · [Trace IRQ](#src-irq) | NOT_RUN |
| V2-WD-001 | WD_LIMIT=0/4096/max, tính next đúng cạnh, chỉ progress được định nghĩa mới clear. Đóng băng đúng tại first fatal. | [WD-TICK](#wd-tick) · [ERR-SELECT](#err-select) · [PERF-COUNT](#perf-count) | Một phần · Đúng ngưỡng 4.096. Read chờ response lộ sai bộ chẩn đoán và counter #5. [Timeout](#h-edges-0) · [Read A](#h-edges-3) | NOT_RUN |
| V2-WD-002 | Dưới ENV, đối chiếu G=4, L=1, D=16, Ccore≤1616 và Bsafe=1637. WD_MIN=4096 không cắt job hợp lệ. | [CORE-BOUND](#core-bound) · [BUS-ARB](#bus-arb) · [WD-TICK](#wd-tick) | Một phần · Có mẫu K4/max job, chưa đóng cận tiến triển toàn miền. [Traffic](#src-traffic) | NOT_RUN |
| V2-RST-001 | Một clock, assert bất đồng bộ, release đồng bộ sau hai cạnh tới mọi khối. Kiểm logic và recovery/removal đúng flow ở các mức tương ứng. | [RST-EPOCH](#rst-epoch) · [PPA-12](#ppa-12) | Một phần · Có boot với synchronizer hai FF. [MCU](#src-cpu) | NOT_RUN |
| V2-RST-002 | Gate valid/ready/ce khi reset, khôi phục map/turn/descriptor. Giữ image, word đầu đúng RESET_VEC, không ăn dout cũ. | [RST-EPOCH](#rst-epoch) · [IF-TRAP](#if-trap) · [REG-ACCESS](#reg-access) | Một phần · Fetch đỏ/xanh, readback reset và fabric đã chạy. [MCU](#src-cpu) · [APB](#src-reg) | NOT_RUN |
| V2-RST-003 | Hủy cùng epoch ở master, server, IF, native và APB. Write accepted trước reset có thể còn trong RAM, không tái phát ACK/commit/DONE cũ. | [RST-EPOCH](#rst-epoch) · [IF-EPOCH](#if-epoch) · [FW-CHAIN](#fw-chain) | Một phần · Đã xóa response tại fabric, chưa quét reset có nợ ở toàn SoC. [Fabric](#src-fabric) | NOT_RUN |
| V2-RST-004 | SDC tích hợp, đường macro và recovery/removal có coverage, setup/hold tại corner quy định. Đọc slack thật tại mục tiêu 12 ns. | [PPA-12](#ppa-12) | Chưa chạy · Chưa có STA của hệ r4. [Cấu trúc](#src-struct) | NOT_RUN |
| V2-SW-001 | Poll qua CPU, preflight và barrier, kiểm pending/STATUS/PANELS trước dùng C. START PSLVERR đi đúng handler, không tiếp tục đường success. | [FW-ENTRY](#fw-entry) · [FW-CHAIN](#fw-chain) · [FW-ERROR](#fw-error) | Một phần · Có polling dùng base cố định. Source driver cũ ack pending ngay khi vào. [MCU](#src-cpu) | NOT_RUN |
| V2-SW-002 | IRQ và poll trả đúng trạng thái. Hai success, lỗi IRQ, load C bị khóa, reset và success dữ liệu mới có trace CPU/PC. | [FW-CHAIN](#fw-chain) · [FW-ERROR](#fw-error) · [FW-ENTRY](#fw-entry) | Một phần · Đã chạy poll/IRQ riêng và thấy sai thứ tự ISR. [SoC](#src-job) · [Trace IRQ](#src-irq) | NOT_RUN |
| V2-SW-003 | Map, ISA/disassembly, stack peak và mọi đối tượng sống vừa 16 KiB. Store dữ liệu hợp lệ độc lập padding sau mã. | [FW-CHAIN](#fw-chain) · [CPU-ACCESS](#cpu-access) · [IF-LOOKUP](#if-lookup) | Một phần · Có ELF/watermark và hai ca guard 16/0 B chạy được. Quét layout mới tìm thấy hai trap. [MCU](#src-cpu) · [Layout](#h-software-3) | NOT_RUN |
| V2-PERF-001 | So đủ tám counter theo cạnh, snapshot trước cạnh, bão hòa 64 bit, PERF_SAT và cửa sổ kết thúc tại success/first fatal. | [PERF-COUNT](#perf-count) · [CPU-PERF](#cpu-perf) · [WD-TICK](#wd-tick) | Một phần · JOB_CYCLES đã so observer. Counter #5 giữ 0 qua 4.096 cạnh nợ read. [SoC](#src-job) · [Read A](#h-edges-3) | NOT_RUN |
| V2-PERF-002 | Tách byte duy nhất, native byte/beat, word P0 A/B/C và IP read/write theo frame/slab. Không tính padding thành MAC có ích. | [DMA-FRAME](#dma-frame) · [GEMM-C](#gemm-c) · [PERF-PAIR](#perf-pair) | Một phần · 32×32×64 TK64, A 2048→512 word, B=2048, C=1024. [Probe địa chỉ](#src-alias) | NOT_RUN |
| V2-PERF-003 | So CPU scalar/SIMD/base theo toàn lời gọi, tách hiệu ứng giữ A và E1/E2, cùng ELF/workload/điều kiện. Đối chứng streaming cho claim tương ứng. | [PERF-PAIR](#perf-pair) · [FW-CHAIN](#fw-chain) | Một phần · Có 17 cặp reload/hold và 17 cặp reload E1/E2. [Số đo ghép cặp](#src-issuer) · [Probe địa chỉ](#src-alias) | NOT_RUN |
| V2-PERF-004 | Ghi riêng stdcell, macro, boundary, corner, timing, activity và energy với flow thực cho mỗi claim vật lý. | [PPA-12](#ppa-12) | Chưa chạy · Chưa có mapped area, STA hoặc power r4. [Cấu trúc](#src-struct) | NOT_RUN |
| V2-COMPAT-001 | Chỉ START khi tuple nhận diện khớp với driver. ABI 3.0 và profile TK64 có CAPS/GEOMETRY riêng. Driver cũ/sai tuple dừng trước START. | [DOC-ABI](#doc-abi) · [FW-ENTRY](#fw-entry) | Một phần · Firmware cũ phân biệt hai profile. Chưa có ca driver legacy âm. [SoC](#src-job) | NOT_RUN |

## Stimulus, điểm đo và oracle

Một cạnh ký hiệu E lấy mẫu tín hiệu trước cạnh lên, trạng thái mới được đọc sau cập nhật thanh ghi. Monitor lập sổ từ các chân hai đầu giao diện, có dấu cạnh, owner, payload và PC/epoch khi áp dụng. Tín hiệu valid đã hiện mà ready thấp là một offer. Chỉ valid và ready cùng cao ngoài reset mới chuyển giao. Ca âm cần ghi cả điều kiện đã kích hoạt và kết quả mà checker bắt được.

### D0 · Tài liệu và nhận dạng

<a id="doc-abi"></a>

**DOC-ABI.** So thứ tự các định nghĩa V2 trong thân SPEC với danh mục §16 và ma trận trên, mỗi nơi đúng 76 ID duy nhất. So từng offset, quyền, reset, field mask và SW mask ở 25 word `0x000…0x060` với readback/driver theo AT03. Kiểm link, SHA của SPEC ghi tại đầu vPlan, SHA của cặp tệp bàn giao và từng entry sử dụng trong ZIP. Truy ngược một số đo tới profile, source, ELF, log và oracle. Phân biệt số tính, quan sát mô phỏng và kết quả vật lý trong bảng kết luận. Các hình cũ là tư liệu lịch sử. Danh sách thay đổi phần cứng phải chỉ rõ chân request/response giữa IF–fabric, gate macro P1, lưu tag/đường báo illegal qua RVC, dây ready của response data, record lỗi và logic giữ offer ở controller/reader. Đối chiếu theo hợp đồng chữ r4.5 khi hình còn vẽ đường fetch/guard cũ. [Yêu cầu nhận dạng](SPEC.md#req-v2-compat-001)

### AT01 · IF, RAM P1 và tính chính xác của trap

<a id="if-lookup"></a>

**IF-LOOKUP.** IF → fabric có `fetch_req_valid` và `fetch_req_addr[31:0]` là địa chỉ byte của word căn 4. Fabric → IF có `fetch_req_ready`, `fetch_rsp_valid`, `fetch_rsp_data[31:0]` và `fetch_rsp_error`. Ngoài reset, lập một mục theo địa chỉ, đường điều khiển còn hiệu lực và cạnh `E` cho mỗi `fetch_req_valid && fetch_req_ready`. Tại **E+1**, đối chiếu đúng một response cho mục đó. Lookup ngoài RAM hoặc giao vùng khóa vẫn được nhận và trả lỗi tổng hợp (data 0, error=1), `ce1=0`. Lookup vật lý thành công trả word đúng, error=0. Request bị stall, bị từ chối trước acceptance hoặc đã bị hủy trước khi được nhận không tạo response. Vẫn thu đúng response của acceptance cạnh trước khi request mới đang stall. Trong stall còn hiệu lực, IF giữ valid và địa chỉ, không tăng con trỏ phát hoặc ghi nhận in-flight trước fire. IF dự trữ chỗ để nhận response tại E+1 kể cả khi pipeline dừng. P1 không có bắt tay ready ở chiều response.

| Cạnh | Kích thích tại fabric | Quan sát bắt buộc |
| --- | --- | --- |
| E | CPU store đủ quyền đã được P0 nhận tại word W. Cùng cạnh IF yêu cầu đọc vật lý W. | Store ghi đúng một lần theo mask, P1 ready=0, `ce1=0`, không có mục response P1 mới. Không có cạnh hai macro port cùng thành công write/read một word. |
| E+1 | Giữ request W hiện hành, quyền giữ nguyên, không redirect/reset. | Response OK duy nhất cho CPU. P1 nhận retry **ngay cạnh này**, đọc W đúng một lần. E2 ngăn CPU phát store kế ở cạnh trả response của nó. DMA chỉ ghi RC khóa nên không thể ghi cùng một word P1 được phép đọc. |
| E+2 | IF nhận response của lần retry. | Một word đầy đủ `(old & ~BMask) OR (wdata & BMask)`, error=0 và đúng tag W. Các lane không ghi vẫn mang byte trước đó. Nếu đường điều khiển đã đổi, bỏ token cũ theo IF-EPOCH. |

Khởi tạo W=`0x11223344`, dùng `wdata=0xA1B2C3D4` và mask 0101 tại cổng fabric, kết quả `0x11B233D4`. Quét 15 mask khác 0 ở fabric, kể cả mask byte/halfword của lệnh thật. Đề nghị P0 write chưa được accept không đủ để chặn P1 theo quy tắc va chạm. Cho cả hai đọc W, và cho P0 ghi W khi P1 đọc W+4. Cả hai cổng tiến, dữ liệu khớp. Lặp với P1 bị guard và DMA ghi C hợp lệ cùng word, P1 nhận lỗi tổng hợp, C write vẫn đúng. Nhánh DMA write và P1 **đều** được cấp quyền vật lý cùng W bị loại bởi ownership, lưu lý do loại bin trên job hợp lệ.

Tại fabric, giữ response P0 của **DMA** bằng `d_rsp_ready=0`. Cho CPU đang rảnh offer một store hợp lệ tới W cùng lúc IF yêu cầu W. CPU chưa thể handshake vì slot P0 còn thuộc DMA. P1 phải được nhận và thấy word trước store. Khi store thật sự fire ở một cạnh khác, kiểm quy tắc replay với một lookup mới. Phân biệt acceptance trên chân với grant nội bộ của arbiter.

<a id="if-trap"></a>

**IF-TRAP.** Nạp ảnh lệnh như `tests/tb_fetch_guard.sv`, lấy cả trace IF/decode/RVC, exception-valid, PC, `trap_taken`, CSR và retire. Dùng opcode `0xFFFFFFFF` tại 0x0100 làm đối chứng trap. Chạy bốn đích 0x4000, 0x3FFE, 0x1000, 0x0FFE. Hai đích sau dùng MCU mở job 8×8×32 khóa A. Khi word **đầu** bị lỗi, phải báo illegal khi lệnh đó tới lượt, cả khi không hề có response word thứ hai. Khi word đầu OK, chỉ dùng dữ liệu và bit lỗi của word sau nếu lệnh 32 bit bắt đầu tại PC[1]=1. IF có thể đã đọc suy đoán word đó. Nếu word sau cần thiết bị lỗi, trap tại **PC bắt đầu lệnh**, kể cả PC cuối word. Kiểm đúng một `mcause=2` với `mepc=PC` và vector đúng. Đường illegal tường minh phải đến decoder/exception sau hoặc xuyên bộ giải nén. Có thể xác minh bằng một encoding luôn illegal sau ghép kèm valid đúng. Mẫu 0 cấp trước RVC từng thành NOP hoặc nửa cao của ADDI.

Tại 0x3FFE đặt một `c.jr` hợp lệ quay về code trong RAM. Có thể đã speculative-lookup 0x4000 và nhận lỗi, nhưng lệnh 16 bit phải retire, đích quay về chạy và không trap vì halfword thừa. Thử lệnh 32 bit vắt qua hai word hợp lệ có nội dung dễ phân biệt. Quét `PC[1]`, độ dài 16/32, loại word đầu/thứ hai, range/lock, phản hồi bình thường/lỗi và stall trước ghép/giải mã. Gài lệnh store/MMIO, nhánh và ghi GPR dễ nhận diện vào đường sai. So PC thực thi, target nhánh, write-back, CSR, APB/P0 với dấu vết lệnh chuẩn. Lệnh lỗi không được gây side effect hay chuyển hướng điều khiển như một nhánh hợp lệ.

<a id="if-epoch"></a>

**IF-EPOCH.** Cho redirect (nhánh taken, trap, return) trùng lượt retry, trùng response OK/lỗi và khi chỉ mới ghép một halfword. Đổi target giữa hai địa chỉ có cùng các bit thấp, giữ stall 0/1/nhiều cạnh. So đủ địa chỉ word, PC/halfword, dữ liệu, lỗi và hiệu lực đường điều khiển trong mọi mục pending và đã trả về. Khi redirect hủy một request chưa fire, không replay đường cũ. Response đúng giao thức của lookup cũ vẫn có thể tới, nhưng không được tạo lệnh, trap, redirect hoặc giao dịch dữ liệu trên đường mới.

Đặt một speculative word vào từng vị trí đang offer, đã nhận, response vừa về, FIFO đã giữ word hoặc lỗi, lệnh đang ghép. Cho START lấy khóa đúng vùng đó, rồi trong ca riêng cho success trả khóa. Dùng bộ kích tại biên nếu firmware chuẩn không tạo được đúng lịch. Một word OK cũ nay bị khóa phải bị vô hiệu hoặc kiểm lại trước khi lệnh trẻ dùng. Một lỗi **đã trả về** do khóa vừa bỏ cũng phải bị loại/kiểm lại, fetch mới có thể trả data hợp lệ. Kiểm word ngoài vùng đổi quyền vẫn cho kết quả kiến trúc đúng. Firmware đi vào nhánh khác không chịu lỗi prefetch cũ. W1C sau fatal giữ nguyên khóa. Reset chung bỏ cả epoch, kể cả pending replay, sau nhả fetch đúng word tại PC=0. Sổ đối chiếu theo địa chỉ và hiệu lực, cho phép hiện thực flush bảo thủ hay revalidate từng mục. [Quyền bộ đệm](SPEC.md#req-v2-mem-005)

Với đúng một chỗ trống cho P1, cho W bị stall rồi redirect tới V trước khi W được nhận. Kiểm reservation của W được trả ở cạnh hủy, V có thể được nhận mà không đợi response W, và chỉ V sinh response. Nếu W đã fire trước khi redirect, vẫn nhận và gỡ response của W theo đúng địa chỉ/luồng. Thêm ca reset trùng cạnh response dự kiến để kiểm toàn epoch bị hủy.

### AT02 · Adapter CPU, lệnh thật và MMIO

<a id="cpu-access"></a>

**CPU-ACCESS.** Chạy SB/SH/SW và LB/LBU/LH/LHU/LW vào RAM và MMIO. Với từng lane hợp lệ, so PADDR/addr, byte enable, dữ liệu đọc mở dấu và PC retire. Giữ grant load 14 cạnh khi hai MUL 7×9 và 3×11 nối tiếp, kiểm 63 rồi 33 cả khi bỏ stall. Chèn IRQ vào memory wait, issued latch giữ nợ đến một completion, IRQ được xử lý đúng thứ tự. SW lệch 0x40001021, store ra ngoài range hoặc tới word khóa phải vẫn trap `mcause=7` đúng mepc, đồng thời RAM/đích APB nguyên. Load bị cấm trả `mcause=5`. Phân biệt access fault thật với một CPU store hợp lệ đụng P1.

Quét lại 160 ảnh trong `tests/tb_cpu_software.sv`. Entry 0x100/0x102 × store 16/32 × return 16/32 × 0/1/2/3 NOP16 × padding 0/4/8/12/16 B. Đối chiếu cả vị trí store 0x0100, ret 0x0104, dữ liệu 0x010C. Mỗi ảnh phải ghi 42 đúng một lần, nhận một OK, return đúng và không trap. Ghi cả số lần **gặp** tranh chấp lẫn số bị trap, checker cũ chấp nhận store bị chặn phải đổi. Tái phát collision có chủ đích ở IF-LOOKUP kể cả khi lịch IF mới không đụng trong một ảnh. Padding tối thiểu không phải điều kiện của chương trình hợp lệ. Điều kiện layout về code/stack/buffer sống vẫn áp dụng.

<a id="cpu-perf"></a>

**CPU-PERF.** Sau invalidate snapshot, thực hiện riêng `LBU PERF_LO+1`, `LH PERF_LO+2` và `LW PERF_LO`, sau mỗi lệnh đọc HI. Bus CPU phải tạo đúng một APB read offset 0x058, PSTRB=0, latch 64 bit trước cạnh, rồi một read 0x05C OK. Chọn mẫu có các byte khác nhau và bit dấu của halfword bằng 1, so kết quả viết GPR với byte/halfword của LO. Lệnh lệch theo size trap trước side effect, HI vẫn invalid. Driver bình thường dùng MMIO word 32 căn hàng.

### AT03 · APB, admission và phép đếm

<a id="reg-access"></a>

**REG-ACCESS.** Master phát SETUP rồi ACCESS, ghi sổ `apb_fire/apb_ok`, PRDATA, PSLVERR và trạng thái sau cạnh. Dùng bảng quyền/mask ở §6 làm oracle dữ liệu độc lập. Quét 25 offset × read/write × 16 PSTRB × các state có thể đạt, cộng địa chỉ lệch, reserved và sai cửa sổ. Liệt kê encoding/reset tất cả field, RO ghi/WO đọc bị lỗi, PRDATA lỗi=0. Byte không strobe không sửa field, reserved effective=1 phải lỗi. Kiểm cả CFG zero-strobe khi BUSY và COMMAND effective START=0. Thử W1C từng bit và cả hai, pending mới thắng clear cùng cạnh, enable chỉ gate chân IRQ, đọc pre-state khi trùng completion. Stall PREADY là phép thử **bridge với target thay thế**. Slave GEMM tích hợp PREADY=1 ngoài reset. [Map ABI](SPEC.md#req-v2-reg-001)

<a id="reg-start"></a>

**REG-START.** So READY trước cạnh từ state, pending=0, fatal/busy=0, native ready, pack/slot/offer/debt DMA sạch và CPU không còn transaction từ lúc offer tới response. Thử external master chặn CPU offer hoặc giữ response khi cho APB START, không nhận job. Thử START khi busy, tại chính cạnh completion và khi chỉ còn pending. Nếu eligible, tính DIM M→N→K trên 32 bit, align A→B→C, range A→B→C bằng 33 bit, overlap A–B→A–C→B–C, rồi WD. Với mỗi lỗi thử riêng và hai lỗi đồng cạnh, so PSLVERR/diagnostic một lần, không command/lock/RAM/C. Lặp `BAD_DIM → W1C → BAD_RANGE`, lần hai vẫn tạo IRQ_ERROR mới nhưng giữ **nguyên CODE/ADDR/INFO đầu tiên**. Ghi lại staging, ack rồi START tốt phải tạo snapshot mới, clear diag/counter/snapshot cũ đúng quy tắc. Sau START được nhận, cmd_valid lên sau cạnh, DMA chỉ bắt đầu phát RAM sau cmd_fire hợp lệ. [Admission](SPEC.md#req-v2-reg-004)

<a id="perf-count"></a>

**PERF-COUNT.** Scoreboard 8×64 lấy pin pre-edge từ accepted START (JOB_CYCLES=1, bảy counter khác=0) tới **gồm** cạnh success/first fatal, sau đó đóng băng cả khi drain. Các selector 0…7 lần lượt đếm chu kỳ job, +4/read fire, +4/write fire, popcount keep tại in_fire, popcount keep tại out_fire, chờ RAM, in_valid stalled, out_valid stalled. Beat đã fire trên cạnh lỗi vẫn tính. Selector #5 `MEM_WAIT_CYCLES` tăng 1 khi *request đang offer mà chưa ready* **hoặc** *có nợ accepted chưa có rsp_fire*, lấy OR một lần/cạnh. Response OK/error đã fire giải phóng nợ đúng cạnh. #5–7 có thể cùng tăng. Kiểm từng vế riêng với nhiều cạnh chờ và cạnh trả response. Kiểm phép OR ở logic khi hai vế cùng đúng, ghi loại trừ nếu E2 một record làm tổ hợp này không tới được ở chân tích hợp.

Đưa từng counter tới gần `2^32` và `2^64−1` bằng preload xác định ở biên khối hoặc chứng minh phép cộng kế tiếp bằng formal đủ width. Thử tăng 0, 1, 4 và các popcount hợp lệ, chạm đúng trần và vượt trần. So saturate, PERF_SAT sticky, giữ qua W1C/reject, clear ở START được nhận/reset. LO lặp thay mẫu, HI đọc lặp ổn định qua rollover/IRQ/fatal. Ghi lại cùng SEL với strobe byte 0 cũng invalidate, ghi byte khác với effective reserved=0 giữ mẫu. Đối chứng đọc HI khi invalid, counter wrap giả và sai một cạnh ở giới hạn đo. [Tám counter](SPEC.md#req-v2-perf-001)

### AT04 · Fabric, phân xử và quyền truy cập

<a id="bus-range"></a>

**BUS-RANGE.** Với mỗi X=A/B/C, tính `EX=base+length` và `HX=round_up(EX,4)` không wrap. Thử word ngay trước base, đầu/cuối [base,HX), tại HX, RAM cuối 0x3FFC, ngoài RAM 0x4000, địa chỉ có 12 bit/thấp của word RAM trùng và base gần 0xFFFFFFFF. Quét độ dài dư 0…3 byte, end vừa 0x4000 và vượt 1 byte khi kích thước cho phép. Đặt các cặp vùng chạm nhau, trùng, chứa nhau và giao một phần, dùng cả padding cuối object khi kiểm quyền word. CPU load/store và P1 tới vùng khóa phải bị guard trước array. DMA hợp lệ chỉ đọc A/B và ghi C với mask F. Yêu cầu sai hướng bị chặn, CPU truy cập ngoài vùng khóa vẫn tiến. Cấm DMA đọc C để khởi tạo accumulator và cấm ghi A/B. Không dùng dữ liệu C đã commit một phần sau lỗi. Trace controller tách IRQ lỗi job với lỗi truy cập CPU.

<a id="bus-arb"></a>

**BUS-ARB.** Cho CPU và DMA giữ request hợp lệ cùng/khác địa chỉ, xen request đơn, P1 và hai guard-error. Ghi owner trước cạnh, ce0, turn, data/strobe tại acceptance rồi đối chiếu response với queue riêng từng master. Mỗi cạnh ≤1 access thực P0. Reset turn=CPU, chỉ acceptance SRAM đổi turn. Hai guard độc lập có thể trả hai lỗi, hoặc một guard trả song song với P0 của owner kia. Chủ mới có thể lấy P0 ngay cạnh trả response cho chủ cũ. Bật ready=1, kiểm latency 1, G≤4 với clock chạy, không quá một grant đối thủ vượt qua một offer có credit. Kiểm đọc lại sau write từng byte mask. Tiêm đảo owner, mất strobe, dùng turn trước reset hoặc cho guard đổi turn để xác nhận checker.

<a id="bus-elastic"></a>

**BUS-ELASTIC.** Tích hợp baseline có response đúng E+1, `c_rsp_ready=d_rsp_ready=1` ngoài reset, tối đa một outstanding/master, một slot vật lý P0 và các slot guard riêng (tối đa hai outstanding data toàn fabric). Master E2 không phát lại ở cạnh đang thu response của chính nó. Tại ranh giới RAM **có ready/valid**, giữ `c_rsp_ready` rồi `d_rsp_ready` thấp độc lập 1, 2, 7 cạnh. Scoreboard yêu cầu valid, data, error, owner đứng yên, tài nguyên đang giữ response không bị ghi đè, giải phóng đúng handshake/reset, không nhân đôi write. Thử stall OK read, OK write, guard error và hai response đồng thời. Đổi request-ready độc lập và giữ response sau acceptance ở backend kiểm thử để tạo nợ thật. Các giả định thời hạn G/L của SoC cố định chỉ áp dụng trong ENV của nó. P1 là lookup có response cố định E+1 và IF dự trữ chỗ riêng. [Giao diện P0](SPEC.md#req-v2-if-004)

### AT05 · Golden toàn ma trận

<a id="gemm-c"></a>

**GEMM-C.** Đầu vào oracle là bản sao byte A/B đã chuẩn bị **trước START** và thông số yêu cầu, độc lập với địa chỉ do DUT phát. Đoạn Python sau là toàn bộ phép tính tham chiếu cho C và dữ liệu bốn job demo. Chạy trên host, dùng tích lũy nguyên chính xác. Thứ tự list là thứ tự word trong RAM, địa chỉ của phần tử x là `C_BASE+4*x`, byte thấp ở địa chỉ thấp. Mẫu của job thứ ba dùng công thức lịch sử seed 37 để tái lập đường lỗi.

```python
def byte_image(values):
    return bytes(value & 255 for value in values)

def signed8(byte):
    return byte - 256 if byte >= 128 else byte

def golden(m, n, k, a, b):
    assert 1 <= m <= 32 and 1 <= n <= 32 and 1 <= k <= 128
    assert len(a) == m*k and len(b) == k*n
    return [sum(signed8(a[i*k+t]) * signed8(b[t*n+j]) for t in range(k))
            for i in range(m) for j in range(n)]

def original_input(length, is_b, seed=37):
    mul, bias = (17, 19) if is_b else (29, 7)
    return byte_image(((x*mul + seed*bias + 3*(x//4)) % 256) - 128
                      for x in range(length))

jobs = [
    (2, 3, 5, byte_image([-128,1,2,3,4, 5,6,7,8,9]),
               byte_image([-1,0,1, 2,-2,3, 4,1,-3, 0,5,2, -2,4,1])),
    (2, 3, 5, byte_image([1,0,0,0,0, 0,1,0,0,0]),
               byte_image([-3,2,7, 5,-1,1] + [0]*9)),
    (8, 9, 32, original_input(8*32, False), original_input(32*9, True)),
    (1, 1, 1, byte_image([-7]), byte_image([9])),
]
expected = [golden(*job) for job in jobs]
assert expected[0] == [130,31,-121,17,71,27] and sum(expected[0]) == 155
assert expected[1] == [-3,2,7,5,-1,1] and sum(expected[1]) == 11
assert len(expected[2]) == 72 and expected[3] == [-63]
```

Với job thành công, so **mọi** word ở RAM và từng DMA write fire với địa chỉ global, giá trị, strobe F, seen bitmap và canary. So lại các read data/retire của CPU ở AT10. Đối với job lỗi, sổ bus vẫn kiểm mọi giao dịch đã fire, API giữ C invalid. Dùng canary trước/sau vùng khi còn chỗ, ở biên RAM dùng monitor toàn địa chỉ. Test thêm min/max, M/N=1,7,8,9,31,32, K=1,2,3,4,5,31,32,33,63,64,65,127,128, zero, đổi dấu, toàn −128/−128 và −128/127. Với K=128 hai cực tích lũy là 2.097.152 và −2.080.768. Dùng mẫu thưa 32×32×64, chỉ A[0,0]=1, A[16,32]=−2, B[0,0]=3, B[32,8]=5 khác 0. Golden chỉ có C[0,0]=3, C[16,8]=−10 khác 0. Đảo riêng bit địa chỉ byte 10 của read A, rồi B. Mẫu seed 37 lặp sau 1024 B có thể bỏ lọt, mẫu thưa phải phát hiện cả hai. Lưu seed, image và lần sai đầu tiên của từng mutation. [Số học](SPEC.md#req-v2-math-001)

### AT06 · SRAM IP, FIFO, tag và cận tính toán

<a id="core-tag"></a>

**CORE-TAG.** Bind ở descriptor, accepted/written, ce/we/wmask, read tag/return, slab/issue, pipeline/commit, pack/push/pop. Dùng sổ (epoch,p,c,kbase,context) và tọa độ độc lập. Từ bytes của frame xác định A word 0…63, B word 64…127, reserve trước read, latency 1, have/issued fan-out một lần/word. Một cạnh chỉ loader write hoặc reader read. Mỗi context hợp lệ có bốn lane signed, chỉ issue nếu chưa pending. Khi không stall, issue E0, commit E2. So data/tag khi stall và kiểm mỗi kết quả chỉ commit một lần. Slab chỉ được tái dùng sau retire cuối. Kiểm C clear một lần/panel, vẫn giữ qua chunk, C free sau **push cuối** dù out FIFO còn giữ dữ liệu. Quét empty/full/full+pop, wrap, backpressure đầu/cuối frame ở FIFO 2 và FIFO 8, không empty bypass. Đổi descriptor, sai context/owner/pending trong ca tiêm có quan sát native code 3, gate access/commit sai. Đo activation của detector thật. Khi test logic cùng DUT đúng loại trừ được một xung đột, lưu proof loại trừ riêng với kết quả test detector.

<a id="core-bound"></a>

**CORE-BOUND.** Vét `rm=1…8, rn=1…8, rk=1…32` (2.048 bộ ba) và `kbase=0,4,…<rk` (9.216 descriptor). Tạo tập word riêng của A từ `(i*rk+k)//4`, của B từ `64+(k*rn+j)//4` cho từng k thực trong K4. Đếm số phần tử của mỗi tập rồi cộng. CALC cực đại **R=22 = 14 A + 8 B** tại (8,8,7,0). Cận 24 trong r4.4 là cận bảo thủ của bản trước. Số issue `I=ceil(rm/2)*ceil(rn/2)≤16`. Với reserve ở E0, read E1…ER, response cuối E(R+1), commit cuối lý tưởng E(R+I+3), muộn nhất **E41**. Monitor RTL đếm từ reserve/PLAN tới commit cuối, deadline **48 chu kỳ/K4**, tính hiệu chỉ số hai cạnh khi A/B written và không downstream stall. So số read thực và trật tự tag, không cộng các cạnh bị stall vào phép đo không-stall. Kiểm overhead chuyển/clear ≤16/panel, pack ≤64 khi FIFO nhận liên tục. Cận compute/control/pack **1616** loại thời gian nạp/chờ bên ngoài. Chạy lại descriptor nhân chứng, full/tail và toàn miền bằng sweep hoặc proof bao trùm. Số lớn nhất 41 cạnh từng quan sát ở một số job base là một phép đo riêng. [Điều kiện deadline](SPEC.md#req-v2-bank-004)

### AT07 · DMA, lưu lượng và tiến triển

<a id="dma-frame"></a>

**DMA-FRAME.** Sinh địa chỉ byte A từ tọa độ (m0+i,k0+k), B từ (k0+k,n0+j), với bước hàng global K và N. Lập tập word căn 4 **cho cả frame**, gộp word chung giữa hai hàng trong frame rồi xóa tập khi đổi frame. So các read P0 thực theo object, cache hit/miss, byte/keep/last mỗi in_fire và data ở từng write SRAM. Cho tail 1/2/3/4 byte, giữ các byte chưa written bằng poison. Frame mới bắt đầu lane 0, in_last chỉ ở B cuối toàn job. Quota mở sau in_fire cuối B của panel. Kiểm pack 1 C/beat rồi scatter đúng global row-major. Với base 2×3×5 (fixture job 1) phải có 7 word DMA đọc, 6 word C ghi, 9 read SRAM IP. Với base 9×17×65 kiểm 995 beat vào, 1.337 word DMA đọc, 765 bundle Dot4. Đảo stride thành độ rộng panel, alias bit cao, gộp hai tail hoặc đếm riêng trùng word theo hàng phải làm scoreboard báo sai.

<a id="dma-issue"></a>

**DMA-ISSUE.** Giữ OFFER/OUTSTANDING gồm kind A_READ/B_READ/C_WRITE, addr, direction, mask, wdata, panel/chunk, q nếu có và epoch. Thay p_in/p_accept/p_commit ở các tốc độ khác nhau, buộc read/write xen kẽ. Ưu tiên write khi record rỗng, đã offer read thì giữ đến fire/response. Dừng riêng reader, writer, RAM request/response và core consumer theo lịch 0/1/7 cạnh rồi nhả. Đối chiếu cache/result slot nào được điền, chỉ ACK OK đủ điều kiện mới commit. Ghi sổ `DMA_PHASE` trước cạnh từ điều kiện độc lập theo thứ tự NONE khi chưa ACTIVE, sau đó PANEL_COMMIT, WAIT_DONE, OVERLAP, WRITE_C, FEED_A/B, WAIT_CORE. Kiểm reader có việc lúc writer chờ và writer còn tiến lúc in_ready thấp. Cho CPU tranh P0, kiểm E2, ≤2 cạnh cho thao tác byte/pack không bị chặn và overhead D≤16 giữa cơ hội progress theo §9. Riêng 32×32×128 ở base có 8.192 read + 1.024 write. Nếu giao dịch đầu được nhận ở E0, response thứ 9.216 sớm nhất ở E18431 theo E2. Khi nguồn ngoài ngừng đáp ứng, chỉ yêu cầu an toàn của nợ cho tới reset. [Các tiến trình](SPEC.md#req-v2-dma-005)

### AT08 · Native, quota, hoàn tất

<a id="native-cmd"></a>

**NATIVE-CMD.** Vào core trực tiếp, không qua APB preflight. Thử M/N/K sai riêng, cmd_fire một lần, code 1, không nhận operand, không out/done. Đưa ngay command hợp lệ, giữ valid/snapshot tới fire, không reset giữa hai command. Phải có handshake thứ hai xóa code 1 và job hợp lệ hoàn tất với golden. Với keep/last sai đã fire, yêu cầu code 2, không ghi beat sai. Tiêm sai tag/context/owner vào đầu vào detector nội bộ để kích code 3. Cả **2/3 là fatal sticky** của core, stream job đó bị hủy theo ngoại lệ native, command mới bị chặn đến reset chung. Thử sai mã native hoặc error/code bất nhất tại wrapper để kiểm chuyển thành NATIVE của job hệ thống. Không sửa trực tiếp bit error đầu ra để làm bằng chứng detector code 3.

Tại cổng detector, cho sai frame (code 2) trùng một lỗi nội bộ xác định (code 3) trong cùng cạnh đầu tiên. Nếu tổ hợp bị lịch core loại trừ ở đường tốt, kích đúng hai điều kiện ở biên detector. Yêu cầu native chốt code 3 và giữ qua các sự kiện muộn đến reset. Nếu có job hệ thống, kiểm cả chẩn đoán SOURCE=3 lấy đúng NATIVE_CODE của sự kiện thắng.

<a id="out-quota"></a>

**OUT-QUOTA.** Duy trì riêng số output đã nhận, quota mở bởi B cuối và panel đã commit. Tính `out_excess` bằng out_valid và `out_count >= out_budget` trước cạnh, kể cả ready thấp. So keep/last/index riêng tại out_fire. Thử output ở CMD_PENDING, cùng cạnh B cuối trước khi quota mở, beat cuối hợp lệ bị giữ nhiều cạnh, output sớm của panel sau khi quota chưa mở, và output hợp lệ panel kế đã có quota nhưng đang chờ commit cũ. Ca dư ở slot đầy lẫn rỗng, ACK cuối, WAIT_DONE và ngay cạnh có thể success phải báo STREAM_META, cấm C write từ beat sai và chặn commit cùng cạnh. Sau success, tín hiệu tới muộn không được sửa kết quả job cũ. Bound 0…1024, không wrap count/budget ở max. Trường hợp hai panel có oracle toàn word ở ERR-SELECT/FW-ERROR.

<a id="out-done"></a>

**OUT-DONE.** Cho `t` là cạnh out_fire cuối hợp lệ của job. Ngay trước cạnh t+1 phải thấy `done=1, busy=0, cmd_ready=0`. Bộ điều khiển **lấy mẫu done đúng một lần và chốt `native_done_seen` ngay tại cạnh t+1**. Giá trị chốt thấy sau cạnh đó. Ở trace native bình thường, t+2 lấy mẫu done=0 và cmd_ready=1. Cạnh success sớm nhất **t+2** nếu RAM đã ACK đủ (có thể ACK cuối tại chính cạnh xét), `COMPLETED_next=TOTAL`, không slot/pack/cmd/offer/nợ sau cạnh, native idle/ready, done_seen của job và không fatal/out_excess. Nếu ACK hay ready tới muộn hơn, kiểm đúng cạnh đầu tiên mọi điều kiện đều đủ. Dùng cả SoC và controller với lịch tạo được tại biên khối, không đòi RAM tích hợp làm được mọi cách xếp cạnh. Thiếu done giữ chờ tới watchdog, xung sớm/trễ/lặp khi job còn mở là STREAM_META. So đúng một job_complete, cạnh trả lock và set IRQ_DONE, phân biệt xung sự kiện với bit JOB_DONE sticky. [Hoàn tất](SPEC.md#req-v2-done-002)

### AT09 · Lỗi đầu, watchdog và reset

<a id="err-select"></a>

**ERR-SELECT.** Mỗi cạnh của job, xác định các sự kiện từ pin và sổ nợ **trước cạnh**. Reset thắng tất cả. Sau đó chọn đúng **một** sự kiện theo thứ tự MEM error có response khớp nợ accepted → NATIVE → STREAM_META → INTERNAL → TIMEOUT. Một response được nhận khi không có nợ phù hợp được phân loại **INTERNAL trước khi xét bit error**, kể cả error=1. Response CPU cùng cạnh được hạch toán riêng. Mọi bit của CODE, ADDR và INFO lấy từ cùng sự kiện thắng. PHASE từ pre-state, bit 11 và reserved bằng 0. So **toàn bộ** ba word tại first fatal, sau W1C, trong drain và khi có lỗi thứ hai. Dùng oracle pack độc lập dưới đây, p/c là byte hoặc FF khi thiếu tag.

```text
INFO = (c<<24) | (p<<16) | (phase<<12) | (accepted<<10) | (write<<9)
     | (addr_valid<<8) | (native_code<<4) | source
```

| Sự kiện thắng | Nguồn của từng field |
| --- | --- |
| MEM_READ 0x10 / MEM_WRITE 0x11 | SOURCE=2, NATIVE_CODE=0. Record accepted đã khớp cho addr, ADDR_VALID=1, WRITE theo hướng, ACCEPTED=1. A/B dùng p,c của frame đã phát. C dùng p của result slot, c=FF. |
| NATIVE 0x12 | SOURCE=3, NATIVE_CODE bằng mã thực của sự kiện. Không địa chỉ, cờ RAM=0. Lấy tag descriptor nếu xác định duy nhất. Nếu descriptor mơ hồ, luôn đặt c=FF. Dùng p=p_commit khi còn panel sống, hết panel thì p=FF. |
| STREAM_META 0x13 từ output hoặc done | SOURCE=4, NATIVE_CODE=0, ADDR=0, cả ba cờ=0. p=p_accept trước cạnh nếu còn output mong đợi, hết thì FF. **c=FF trong mọi phase**. Sai keep/last/index, vượt quota, done sớm/trễ/lặp, kể cả nhiều nguyên nhân con đồng cạnh đều cho tag theo đúng quy tắc này. |
| INTERNAL 0x14 | SOURCE=4, NATIVE_CODE=0. Orphan không có record, ADDR=0, cả ba cờ=0, tuyệt đối không lấy addr/hướng/tag của giao dịch trước. AGU sai trước offer luôn có ACCEPTED=0. Chỉ ghi addr/ADDR_VALID=1 và hướng khi chính sự kiện xác định địa chỉ bus 32 bit cùng giao dịch dự định. Khi địa chỉ không xác định, ADDR=0 và cờ địa chỉ bằng 0. Chỉ dùng tag có nghĩa. Tag nội bộ không quy được về descriptor dùng p_commit sống hoặc FF, c=FF. |
| TIMEOUT 0x15 | SOURCE=5, NATIVE_CODE=0. Khi còn offer hoặc nợ, addr, hướng, p,c lấy từ record đó, ADDR_VALID=1, ACCEPTED phân biệt chưa/đã fire, C write có c=FF. **Không record** dùng p_commit nếu còn panel sống, nếu không dùng FF, c=FF, ADDR=0, ADDR_VALID=WRITE=ACCEPTED=0. |
| CFG_REJECT trước job | SOURCE=1, phase=0, p=c=FF. BAD_DIM/BAD_WD không địa chỉ. BAD_ALIGN/BAD_RANGE có base sai, OVERLAP có base object thứ hai của cặp ưu tiên. NATIVE_CODE=WRITE=ACCEPTED=0. Giữ nguyên bộ lỗi đầu theo REG-START. |

Tiêm từng lớp riêng và cho va chạm từng cặp lớp có thể đồng thời. Dùng các descriptor có p_in, p_accept, p_commit khác nhau, đặt trước record có địa chỉ/mã khác để bắt dùng stale field. Thử orphan với cả err=0 và 1, orphan+native, lỗi response read A/B, write C trùng native 2 và meta. Cho lỗi metadata không kèm fire trùng ngưỡng timeout, cho out_excess và wrong_done cùng cạnh, cho invalid AGU với/không có địa chỉ hợp lệ. Kiểm thứ tự cả khi ACK/START/W1C tranh cập nhật. Ca ngưỡng có progress không thể đồng thời tạo TIMEOUT thật. Kiểm ưu tiên với progress tại ngưỡng và phân xử các sự kiện độc lập có thể đồng thời. Ca 8×9×32 tại WRITE_C, pre-count=quota=72, ACK OK cuối cùng và beat dư khi ready=0 phải cho `(CODE,ADDR,INFO)=(0x13,0,0xFFFF4004)`, không tăng COMPLETED sau cạnh. [Metadata lỗi](SPEC.md#req-v2-err-002)

Bổ sung ca hai INTERNAL cùng cạnh. Orphan response trùng AGU sai trước offer phải chọn orphan với các cờ địa chỉ bằng 0. Khi có hai invariant cùng lớp và không suy được một descriptor duy nhất, kiểm tag dự phòng theo V2-ERR-003. Lặp có lỗi memory/native/stream ưu tiên cao hơn để kiểm detector nội bộ không làm rò địa chỉ hay tag vào sự kiện thắng.

<a id="err-drain"></a>

**ERR-DRAIN.** Ghi một sổ offer trước cạnh fatal riêng cho RAM req, native cmd, native input và vị trí của output. Giữ dấu giao dịch và toàn bộ payload, gồm mask hoặc keep/last. Trên từng kênh, thử bốn trường hợp gồm chưa thấy valid, valid stalled, fire đúng cạnh lỗi và đã fire ở cạnh trước. Reset là ngoại lệ chung. Fire đã xuất hiện trên chân tại cạnh lỗi vẫn được ghi nhận, write đã nhận có thể đã sửa RAM. Từ sau cạnh đó không sinh **bất kỳ offer RAM/cmd/input mới** kể cả pack vừa ghép xong nhưng trước cạnh chưa valid. RAM offer cũ phải giữ tới fire rồi chờ đúng một response, luôn thu theo ENV, bỏ data/progress của drain. Giữ cmd/input đã visible và stalled tới fire hoặc reset chung, áp dụng ngoại lệ hủy stream của chính core khi native fatal 2/3. Không dùng fatal của DMA để hủy offer cũ. Một **cmd_fire muộn** chỉ kết thúc offer cũ. Kiểm reader/writer không khởi động lại, state không về ACTIVE, không phát RAM/input, không mở quota hay nới khóa. Với input_fire muộn cũng không sinh beat kế. Core chưa fatal giữ output đang stall khi DMA hạ out_ready.

Oracle tại **ngay sau cạnh lỗi**, rồi tại từng cạnh drain, dùng nợ RAM sau khi đã hạch toán tất cả fire. Còn offer RAM chưa nhận hoặc outstanding chưa trả ⇒ FAULT_DRAIN (5), MEM_QUIET=0. Hết cả hai ⇒ **trực tiếp FAULT_HALT (6)**, MEM_QUIET=1. Cả hai giữ BUSY=FATAL=1, READY=0, JOB_DONE=0, khóa và first-error. Cmd/input/output native còn treo hoặc core còn busy không làm MEM_QUIET hạ, không trì hoãn IRQ_ERROR. Giữ backend im vô hạn trong proof an toàn hoặc nhiều cạnh rồi reset ở TB. Ở ca backend trả nợ, kiểm DRAIN→HALT ngay cạnh response cuối. Lặp với ACK cuối trùng lỗi, lỗi sau commit panel trước, offer mới bị cấm và offer có sẵn phải có thể retire.

<a id="wd-tick"></a>

**WD-TICK.** Kiểm 0 disable (count giữ 0), 1/4095 BAD_WD, 4096, reset mặc định 8192 và max 0xFFFFFFFF. Dùng 4.096 cạnh thật cho min và kiểm max bằng preload sát ngưỡng hoặc proof full width. Tạo từng progress hợp lệ gồm cmd/in/out fire, RAM req/rsp fire, panel_commit, lần lấy mẫu done hợp lệ đầu. Poll APB, native busy, grant thiếu valid và đổi state riêng lẻ không reset watchdog. Tại count=limit−1 thử không progress, response OK, response error, meta và reset. Đếm next kể cả cạnh fatal rồi đóng băng. Giữ CMD khi không có nợ, giữ RAM offer, hoặc trì hoãn response read A đã accept 0x1000, phân biệt 0 và 4096 ở #5, addr_valid/accepted và p,c của record. Bsafe=1616+4+1+16=1637 và WD_MIN=4096 chỉ dùng khi đủ ENV ở AT04/06/07.

<a id="rst-epoch"></a>

**RST-EPOCH.** Assert chung MCU, IF, DMA, core, APB, arbiter và server RAM, cả slot guard/return. Giữ reset ngoài thấp ít nhất hai clock, thử assert giữa hai cạnh và đè lên cạnh fire, nhả qua hai FF. Quét APB SETUP/ACCESS, CMD_PENDING, P1 retry/lookup/response cũ kể cả lỗi đã về, RAM offer chưa fire/nợ đã fire/response đứng, FIFO full, tag SRAM/Dot4 đang bay, pack, ACK cuối, done, DRAIN/HALT. So valid/ce/ready/IRQ theo reset, STATUS=0x28, PANELS=0xFFFF0000 sau nhả khi rảnh. Không access/commit/DONE từ epoch cũ. Write accepted trước reset có thể vẫn trong array. Giữ hai word ở PC 0/4 khác nhau để phát hiện dout cũ và kiểm fetch đầu. Đổi image dữ liệu công việc, không dùng C dở. Thử hủy tại master mà bỏ quên server bằng mutation để checker phát hiện stale response khi job mới bắt đầu. [Reset giao dịch](SPEC.md#req-v2-rst-003)

### AT10 · Demo bốn job qua MCU và đường phần mềm lỗi

<a id="fw-chain"></a>

**FW-CHAIN.** Nạp ELF từ reset vector, đặt handler/stack và mailbox ngoài vùng A/B/C, chạy trên chính MCU qua MEM/WB, P0 và bridge APB. Các bước dưới đây tạo **đúng bốn START được nhận**. Gắn bộ đếm xung `job_complete` với từng START và epoch. Bốn giá trị phải là **1, 1, 0, 1**, tổng bằng 3. Job 1–3 ở cùng boot. Chỉ có reset phục hồi giữa job 3 và 4 sau khi đã lấy bằng chứng trap. Canh bases 0x1000/0x2000/0x3000 cho cả bốn. Lấy dữ liệu và toàn bộ golden từ GEMM-C. Giữ một log xuyên suốt, đánh số epoch/START. So từng edge START/lock/pending/ACK/DONE và từng CPU load (PC ở ELF, byte address/size, req/rsp/error, data retire). Firmware ghi chữ ký có sử dụng giá trị đã load vào mailbox ngoài C. Nếu TB chỉ đọc array thì chưa đạt đường firmware.

| Job | Kích thích | Kết quả cần thấy ở chân và firmware |
| --- | --- | --- |
| 1 · polling | 2×3×5 theo ví dụ §15.7, IRQ bị mask. | Một job_complete, COMPLETED=TOTAL=1, DONE pending được ack. Sau success MCU load đủ C theo thứ tự [130,31,−121,17,71,27], tổng signed ghi mailbox 155. |
| 2 · IRQ | Cùng shape và địa chỉ. Nạp lại A/B theo fixture thứ hai sau khi đã xử lý job 1. | START mới, không reset giữa hai job. IRQ mức, ISR xác nhận status/panels và xử lý pending. Một job_complete, MCU đọc đủ [−3,2,7,5,−1,1], tổng 11. Phải kiểm cả sáu word để bắt dữ liệu job 1 còn sót. |
| 3 · IRQ lỗi | 8×9×32. Chèn đúng một output dư tại response OK của C cuối panel 1, slot đầy, pre-count=quota=72. | 72 write có thể đã vào RAM, panel 0 đã commit. Giữ COMPLETED=1/2, LAST=0, CURRENT=1, 0 job_complete, JOB_DONE=0, ERROR=FATAL=1 và diag `0x13 / 0 / 0xFFFF4004`. ISR lưu cả ba word trước W1C. Sau ack, MCU thử đúng một `lw` tại C[0] và ghi lại trap theo FW-ERROR. |
| 4 · sau reset chung | Sau khi đã lưu trace trap, reset cả hệ thống, boot lại rồi **nạp A=−7, B=9** tại cùng bases, 1×1×1. | Đếm mới từ START thứ tư, mọi write/commit/DONE quy được về epoch mới. MCU đọc đúng một word C=−63, mailbox lưu −63. Sổ cả demo có ba job_complete, một fatal và đúng một lần từ chối load C chẩn đoán. |

Lưu source FW/ISR, ELF, HEX, linker map, disassembly, băm ảnh và các byte A/B mỗi job. Đối chiếu code/rodata/bss/mailbox và đỉnh stack user/IRQ với cả footprint làm tròn. Tại max 32×32×128 các buffer chiếm 12.288/16.384 B, còn 4.096 B cho firmware/phụ trợ. Linker có thể chia riêng vùng FW 4 KiB nếu map và các lifetime toàn hệ vừa RAM. Dùng `rv32ic_zicsr/ilp32`, kiểm MUL/smdot và không có DIV/REM ngoài tập lệnh. Các ca đổi shape/base giữa hai success và quét reset giữa giao dịch là regression riêng của REG-START/RST-EPOCH.

Ca độc lập dưới master kiểm chứng dùng response P0 cũ fire đúng cạnh ACCESS của START. Pre-state còn nợ nên APB trả PSLVERR, không lấy khóa và không phát sự kiện cấu hình. START mới ở một transfer sau, khi đã rỗng, có thể được nhận. Với firmware, gài hai lần store access fault có cùng mcause=7: một CFG_REJECT mới có pending.ERROR và một lỗi admission có diagnostic cũ còn sticky nhưng pending=0. Chỉ trường hợp đầu cho phép lưu/ack sự kiện mới. Từ PC của store, snapshot trước W1C và các lệnh APB kế tiếp phải phân biệt được hai đường. Thử ISR báo DONE với M=8,N=9 nhưng COMPLETED=TOTAL=1 do tiêm sai readback: caller phải báo INCONSISTENT_STATUS, không đọc C làm kết quả.

<a id="fw-error"></a>

**FW-ERROR.** Trong job 3, theo các ACCESS thật của MCU với PC ở ISR. IRQ_ERROR pending, đọc PENDING/STATUS và đủ `ERR_CODE 0x048, ERR_ADDR 0x04C, ERR_INFO 0x050`, ghi nhận chẩn đoán rồi mới `W1C 0x040` đúng bit và đọc lại pending. W1C không mở khóa. Từ sự kiện fatal tới reset, API không được đọc/tiêu thụ C làm kết quả, kể cả panel đã commit. Lần duy nhất firmware cố tình probe C là lệnh `lw` sau ack để kiểm bảo vệ. Yêu cầu thấy request CPU đến **0x3000**, bị guard trước ce0, response error và đúng một synchronous load access fault **mcause=5**, **mepc bằng địa chỉ chính lệnh lw** từ disassembly của ELF đã nạp. Không có dữ liệu C được retire vào GPR hay mailbox như success. Handler lưu cause và PC ở vùng an toàn trước reset. TB đọc C hoặc tự đọc CSR không thay chứng cứ MCU đã thực thi và ghi nhận. Sau reset xác nhận dữ liệu mới bằng CPU load hợp lệ của job 4.

<a id="fw-entry"></a>

**FW-ENTRY.** Các ca driver riêng dùng trước START một tuple sai ở DEVICE_ID/ABI/CAPS/GEOMETRY/LIMITS/MEM_INFO và driver legacy, yêu cầu trả lỗi không START. Trên đường tốt đủ cả sáu giá trị. Test vào hàm khi còn pending cũ, khi BUSY hoặc FATAL, đọc/sao chẩn đoán cần thiết trước ack, không xóa mù hoặc START để ack. Với START lỗi PSLVERR bắt trap store 7 tại PC của store, phân biệt admission từ chối với config reject, không rơi tiếp vào vòng poll thành công. Test IRQ bị mask rồi unmask và ISR vào do đồng bộ trễ với pending=0, trả an toàn. Khi polling thấy BUSY=1, ERROR=JOB_DONE=0, driver tiếp tục chờ và chưa đọc C. Thử riêng ERROR=1, IRQ_PENDING.DONE=1 kèm JOB_DONE=0 tại ISR và JOB_DONE=1 kèm COMPLETED≠TOTAL. Với hai mẫu DONE bất nhất, tiêm dữ liệu tại biên đọc của driver và yêu cầu INCONSISTENT_STATUS. Với từng nhánh lỗi, trace phải có **0 lần đọc C** và firmware phải trả trạng thái lỗi. Compiler barrier và adapter theo thứ tự bảo đảm A/B store đã retire trước START, C load chỉ retire sau success đúng job. [Trình tự phần mềm](SPEC.md#req-v2-sw-001)

### AT11 · Phép so kiểm soát biến

<a id="perf-pair"></a>

**PERF-PAIR.** Baseline chức năng là E2, TK32. Đo CPU scalar, CPU smdot, base polling/IRQ bằng cùng ảnh/lịch tương ứng, toán học, input row-major, clock và toàn C đúng. CPU-only phải có 0 request DMA. Phân biệt chu kỳ job (START tới success, tính cả hai cạnh) với độ chênh marker toàn lời gọi (gồm chuẩn bị/packing trong hàm, chờ DMA/CPU/ISR và writeback). Nêu input đã có trong RAM, SIMD ghép B theo cột, đọc C cho demo được ghi riêng. Nếu so ứng dụng có chuyển layout/đọc kết quả thì tính chi phí đó như nhau. Mẫu kết quả cũ ở max base polling có 78.748 chu kỳ job và 78.894 chu kỳ toàn hàm.

| Phép so | Biến thay và điều kiện cố định | Số đo, tiêu chí |
| --- | --- | --- |
| Giữ A | TK64 A-only reload/hold, chỉ thay giữ A. E1, một outstanding, SRAM 512 B, cùng B streaming, slab, bốn Dot4, ELF, seed 37, polling. | 17 shape cũ (9 chọn trước, 8 khảo sát). 6 nhanh hơn, 11 hòa. 32×32×64 giảm A 2048→512 word, B=2048, C ghi 1024, đọc DMA tổng giảm 37,50%, toàn hàm 37.592→26.819 (−28,66%). Với K=128, 32×32 hai bản cùng 72.298. |
| E1/E2 | Chỉ đổi tham số issuer của **TK64 A-only reload**, không giữ A. Giữ reader/writer/host/bus/ELF/seed và tập shape. | 17 cặp đúng C và bằng traffic DMA/SRAM. E1 hòa 11, chậm hơn E2 6 ở toàn hàm (7 hoặc 28 cạnh). Ở 32×32×64, E1/E2 có 60/0 acceptance liền cạnh trên 5.120 giao dịch, job 37.450/37.420, call 37.592/37.564. Phạm vi này không cho suy hiệu ứng trên TK32, hold hay nguyên nhân vi mô. |
| 512 B so với streaming 0 B | Nếu tuyên bố ưu thế của SRAM, phải có RTL đối chứng streaming **cả A và B**, 0 B SRAM toán hạng, cùng E1 cho hai phía trong phép so A-only, cùng số slab, Dot4, cổng, outstanding, ELF, RAM, layout, host và dữ liệu. | NOT_RUN. Chốt workload trước (tiny, GEMV, tail, K=63/64/65, N=8/9, max và tải ứng dụng). So toàn C, A/B/C traffic, read/write SRAM IP, packing, job/call cùng chi phí FF/FIFO/slab/mux. Giữ cả cặp hòa/chậm. Claim area/energy dùng AT12 cùng corner. |

Lưu manifest cả hai build, diff cấu hình, raw pairs, số lần fire và biên marker, không trộn speedup của ba phép so. [Nguồn cặp E1/E2](#src-issuer) · [Nguồn probe giữ A](#src-alias)

### AT12 · Timing và chi phí vật lý

<a id="ppa-12"></a>

**PPA-12.** SDC tích hợp mới, synthesis/mapping, STA, P&R và power trên thiết kế phù hợp r4.5 đều **NOT_RUN**. Ghi top/config, library stdcell, Liberty/LEF/layout và model của SRAM IP 128×32 1RW và RAM 16 KiB P0/P1 có byte mask. Kiểm polarity, latency và gate chống va chạm sau binding. SDC có clock mục tiêu 12 ns, uncertainty, IO delay, exceptions có lý do và kiểm đường unconstrained. Lưu reports check_timing, setup/hold WNS/TNS, endpoint, recovery/removal và corner min/max thực. Báo area macro và stdcell riêng, phạm vi core/DMA/MCU/RAM, power/energy với activity trên workload đã nêu. Các bit storage, period TB hay Yosys elaborate chỉ hỗ trợ mô tả logic. Nghiệm thu demo logic dùng FW-CHAIN và FW-ERROR. [Yêu cầu vật lý](SPEC.md#req-v2-perf-004)

<a id="nguon"></a>

## Nguồn và phạm vi của số đo cũ

Bản tài liệu r4.4 tại `25852f858df9dd2483f9c43c7cf19498e323d2a4:system/r4` có SHA-256 của SPEC là `39fec33f6932987be085dea8180f9a81d0da79515254e8669f69433b63e46886`. Nguồn đã chạy là **`8b3704340a92a87cee5d0a1c1719b2eb0ee352e3`**. MCU `ngobinh1/AI_ACCELATOR@8355b21accc4675f857f009f7e14b558ae672818` có 23 blob được khóa trước hai patch tích hợp/fix MUL. ZIP dưới đây có SHA-256 **`15b32b4f5d73d0e985625ba12c02453573bf3601747dc3168506efb70d92ae62`**. Tên trong bảng là đường dẫn từ gốc ZIP. `README.md` ghi lệnh dựng và `SHA256SUMS` kiểm nội dung từng tệp. [Bằng chứng phản biện](evidence/DA20261-r44-bang-chung-phan-bien.zip)

| Nguồn dùng ở ma trận | Thành viên ZIP và kết quả có thể kiểm lại |
| --- | --- |
| <a id="src-doc"></a>Tài liệu và CALC | `tests/check_contract.py`, `checks/contract-check.log`. Có 76 ID, 25 thanh ghi, các ví dụ §15 của r4.4, 9.216 descriptor và nhân chứng R=22. |
| <a id="src-job"></a>Job SoC | `replay/manifest.json`, `replay/logs/base-1x1x1-m0-p0-s37.log`, `replay/logs/base-9x17x65-m0-p0-s37.log`, `replay/logs/base-32x32x128-m0-p0-s37.log`, `replay/logs/base-32x32x128-m1-p0-s37.log`. 105 lệnh gồm hai đối chứng âm, 74 lượt số học so 18.316 phần tử C bằng TB. Trong đó base 26 lượt/6.890 phần tử, A-only 34/6.818 và CPU 14/4.608. Mẫu cực trị ở `replay/logs/base-32x32x128-m0-p1-s37.log` và `replay/logs/base-9x17x65-m0-p2-s37.log`. |
| <a id="src-cpu"></a>MCU, firmware và ELF | `replay/firmware.elf` (SHA-256 `79f54b1bcc6411af7bc91a7ce5c32751f3242c425a8a1e3f42cdf51d659ea161`), `replay/firmware.hex` (`41bd2262b29416a59ea8415ea417f92a06ca0e70397cd89e9e59f39811023403`), `replay/firmware.map`, `replay/logs/disassembly.log`, `replay/logs/elf-symbols.log`. Đối chứng boot `replay/logs/fetch-red.log`, `replay/logs/fetch-green.log`. Đường trap/MUL/store có `replay/logs/base-1x1x1-m4-p0-s37.log`, `replay/logs/prior-mul-1x1x1-m5-p0-s37.log`, `replay/logs/base-1x1x1-m5-p0-s37.log`, `replay/logs/base-1x1x1-m6-p0-s37.log` và `replay/logs/base-1x1x1-m7-p0-s37.log`. Ảnh guard 0 B của phép so hai ELF nằm riêng ở `evidence/8b37043/guard-control.zip` trong gói r4.4. |
| <a id="src-fabric"></a>Fabric | `replay/logs/fabric.log`, `replay/logs/fabric-compile.log`. Icarus bốn trạng thái kiểm mask 0101, guard/response song song, grant 4/4 và reset. Assertion collision ở bản này dùng chính sách chặn write cũ. |
| <a id="src-reg"></a>APB | `replay/logs/registers.log`, `replay/logs/regs-compile.log`. 37 transfer, một START được nhận, hai config reject với diagnostic đầu giữ nguyên, timeout 4096. |
| <a id="src-traffic"></a>Traffic và core | `replay/logs/base-8x8x31-m0-p0-s37.log`, `replay/logs/base-9x17x63-m0-p0-s37.log`, `replay/logs/base-9x17x65-m0-p0-s37.log`, `replay/logs/base-32x32x128-m0-p0-s37.log`. So DMA read/write, SRAM IP read/write, C, K4 và call/job với số đo từng shape trong manifest. |
| <a id="src-alias"></a>Probe địa chỉ | `probes/manifest.json`, `probes/logs/reload-p3-unaltered.log`, `probes/logs/hold-p3-unaltered.log`, `probes/logs/hold-p3-ALIAS_A10.log`, `probes/logs/hold-p3-ALIAS_B10.log`. Các đối chứng mẫu lặp ở `probes/logs/hold-p0-ALIAS_A10.log` và `probes/logs/hold-p0-ALIAS_B10.log`. |
| <a id="src-irq"></a>Quota và CPU IRQ | `replay/logs/excess-at-final-response.log` ở job một panel, `probes/logs/irq.log` ở 8×9×32. Probe thứ hai có lỗi được tiêm ở biên output trên SoC, các ACCESS APB sau đó do MCU thật tạo. Cạnh 2298 giữ 1/2 panel, code 13, addr 0, INFO **`0x00014004`**. ISR W1C ở 2337 trước lần đọc CODE ở 2379. Kết thúc ở lock=1, pending=0. |
| <a id="src-issuer"></a>Issuer và nghiên cứu | `issuer/paired.csv`, `issuer/E1-to-E2.diff`, `tests/compare_issuer.py`, `issuer/32x32x64.log` (E2), `replay/logs/reload-32x32x64-m0-p0-s37.log` (E1). Trong CSV, delta_call=call_E2−call_E1. Cặp giữ A dùng thêm `replay/logs/hold-32x32x64-m0-p0-s37.log` và 17 cặp từ `replay/manifest.json`. |
| <a id="src-struct"></a>Cấu trúc | `replay/logs/rtl-structure.log`, `replay/logs/build-base.log`. Yosys/slang elaborate/check, đã có cảnh báo reset dữ liệu. Chưa có netlist mapped hay báo cáo STA/PPA tích hợp. |

Để tái lập lịch sử, dùng lệnh ở `README.md` của ZIP trên checkout ghim và cây MCU chuẩn bị theo source-lock. Filelist cần cả `rtl/common/rv_fifo.sv` ngoài `system/r4`. Runner nguồn `system/r4/tools/run_slice.py` tạo manifest/ELF/HEX/map. Inputs chính gồm `system/r4/fw/job.c`, `system/r4/fw/start.S`, `system/r4/fw/ram.ld`, `system/r4/tb/tb_soc.sv` và oracle lưu lượng `system/r4/tools/traffic.py`. Bản đo dùng Icarus 14.0 devel, Verilator 5.055 devel, Yosys 0.70+360 với slang, Clang/LLD 23.1.4. Dựng ca directed bằng `tests/run_directed.py` với 4 TB trong gói, chạy `+CASE=n`. Fetch/software nạp chương trình mã máy do TB dựng, feed nạp HEX của ELF ghim, edges kích ở biên controller/issuer/core. Chế độ `--reference` chỉ xác minh đúng quan sát cũ kể cả assertion dừng. Khi có RTL/FW ứng viên, ghi pin mới, dùng test đã port theo pin mới và oracle r4.5, lưu cả log build và runtime. Benchmark dùng chung ELF cho các biến thể được so. Demo dùng ELF/ISR mới, lưu hash từ chính lượt chạy.

<a id="dinh-huong"></a>

## 18 bản ghi directed tại 8b37043

Bảng khớp `directed/observations.json` theo từng cặp test/case. Có **11 assertion trả mã khác 0**. Trong bảy lượt rc=0, phép quét store vẫn chứa **hai lỗi kiến trúc đối với r4.5**, và ca timeout đối chứng cho thấy sai state ngay sau cạnh dù ngưỡng đúng. Cột cuối chỉ điều kiện cho lần chạy ứng viên. Trong bảng, chữ số hex của CODE/INFO được ghi theo log. [Bằng chứng phản biện](evidence/DA20261-r44-bang-chung-phan-bien.zip)

| Entry nguyên tên | rc | Ranh giới và quan sát trên nguồn cũ | Oracle khi chạy r4.5 |
| --- | ---: | --- | --- |
| <a id="h-fetch-0"></a>`directed/fetch-0.log` | 0 | SoC, ảnh lệnh đối chứng, word FFFFFFFF ở PC 0100 cho đúng một trap cause 2, mepc=0100. | Giữ đối chứng illegal thật và vector. [IF-TRAP](#if-trap) |
| <a id="h-fetch-1"></a>`directed/fetch-1.log` | 1 | SoC, nhảy 4000 ngoài RAM. Tại đích xuất 00000013, không trap dù P1 bị chặn. | Word đầu lỗi tự gây một trap 2 ở 4000. [IF-TRAP](#if-trap) |
| <a id="h-fetch-2"></a>`directed/fetch-2.log` | 1 | SoC, lệnh 32 bit tại 3FFE thiếu nửa sau. Ghép thành 00000093, không trap. | Một trap 2 tại 3FFE, không retire ADDI. [IF-TRAP](#if-trap) |
| <a id="h-fetch-3"></a>`directed/fetch-3.log` | 1 | SoC, CPU khởi động job rồi nhảy vào A khóa tại 1000. Xuất 00000013, không trap. | P1 không ce, lỗi tổng hợp theo lookup, một trap 2 ở 1000. [IF-LOOKUP](#if-lookup) · [IF-TRAP](#if-trap) |
| <a id="h-fetch-4"></a>`directed/fetch-4.log` | 1 | SoC, lệnh 32 bit tại 0FFE cần word 1000 thuộc A khóa. Xuất 00000093, không trap. | Trap 2 ở 0FFE, không branch/write-back từ payload ghép. [IF-TRAP](#if-trap) |
| <a id="h-edges-0"></a>`directed/edges-0.log` | 0 | Khối control/issuer, đối tác không tạo progress. WD=4096, code=15 đúng assertion cũ, state=5 dù quiet=1 và debt=0. | Kiểm **ngay cạnh đầu** state=6, diag timeout không record. [WD-TICK](#wd-tick) · [ERR-DRAIN](#err-drain) |
| <a id="h-edges-1"></a>`directed/edges-1.log` | 1 | Khối control, tiêm meta_bad ở ngưỡng WD, code=13 nhưng info=00001005 mang SOURCE=5. | Toàn bộ word diagnostic là của STREAM_META, SOURCE=4. [ERR-SELECT](#err-select) |
| <a id="h-edges-2"></a>`directed/edges-2.log` | 1 | Tạo backpressure tại cmd sau admission đến timeout. cmd=0 dù chưa fire, không còn nợ RAM. | HALT ngay, cmd_valid/payload còn giữ, nhả ready tạo một fire muộn và không restart. [ERR-DRAIN](#err-drain) |
| <a id="h-edges-3"></a>`directed/edges-3.log` | 1 | Backend trì hoãn response read A 1000. debt=1, WD=4096, addr=0, flags=0, counter #5=0. | TIMEOUT lấy record A, addr=1000, flags `[10:8]=101`, p/c khớp, #5=4096, DRAIN đến response/reset. [PERF-COUNT](#perf-count) · [ERR-SELECT](#err-select) |
| <a id="h-edges-4"></a>`directed/edges-4.log` | 1 | Tiêm response vô chủ, bit err=0, code=10, SOURCE=2. | INTERNAL 14/4, không địa chỉ và cờ RAM. Lặp cả err=1 sau một record có addr khác để bắt dùng nhầm. [ERR-SELECT](#err-select) |
| <a id="h-edges-5"></a>`directed/edges-5.log` | 1 | Chức năng **direct native** của core, M=0 rồi M=1. Chỉ một handshake, sau tám cạnh ready=0, code=1. APB vốn loại M=0. | Command tốt kế tiếp được nhận và chạy đúng không cần reset. [NATIVE-CMD](#native-cmd) |
| <a id="h-edges-6"></a>`directed/edges-6.log` | 1 | Tại biên control/issuer, response lỗi của write C 3000 có debt khớp, trùng native error 2. CODE=11 đúng, INFO=00001722. | Lấy riêng record C, addr=3000, cờ RAM=111, SOURCE=2, NATIVE_CODE=0, CHUNK=FF. [ERR-SELECT](#err-select) |
| <a id="h-software-0"></a>`directed/software-0.log` | 0 | SoC, `LBU PERF_LO+1`. Một APB LO đã align, một HI OK, snap_valid=1, cause=0. | Lặp với byte khác 0 và so GPR, snapshot. [CPU-PERF](#cpu-perf) |
| <a id="h-software-1"></a>`directed/software-1.log` | 0 | SoC, `LH PERF_LO+2`. Một LO, một HI OK, snap_valid=1, cause=0. | Kiểm mở dấu halfword trên cùng mẫu LO. [CPU-PERF](#cpu-perf) |
| <a id="h-software-2"></a>`directed/software-2.log` | 0 | SoC, `LW PERF_LO` đối chứng. Một LO, một HI OK, snap_valid=1, cause=0. | Kiểm word và HI coherent cả qua rollover. [CPU-PERF](#cpu-perf) · [PERF-COUNT](#perf-count) |
| <a id="h-software-3"></a>`directed/software-3.log` | 0 | Chương trình hợp lệ trên SoC. 160 layout, số trap theo padding 0/4/8/12/16 là 0/2/0/0/0. Ở PC 0100 ghi 42 vào 010C thì cause=7, mepc=0100 và RAM vẫn 0. Harness cũ coi quan sát này là đúng. | **Đỏ so với r4.5**. Sửa oracle để đòi cả 160 store OK, 0 trap, đúng một lần, replay ở fabric khi thực có collision. [CPU-ACCESS](#cpu-access) · [IF-LOOKUP](#if-lookup) |
| <a id="h-feed-0"></a>`directed/feed-0.log` | 0 | Đối chứng SoC dùng ELF ghim, 1×1×1 và A=2, B=3. Beat vừa pack chuyển in_valid 0→1, có in_fire, halt=0. | Khi bình thường beat phải xuất và fire đúng data/keep/last. [DMA-FRAME](#dma-frame) |
| <a id="h-feed-1"></a>`directed/feed-1.log` | 1 | Cùng SoC/ELF, **tiêm** done sớm khi pack chưa visible. Sau cạnh halt=1, code=13, in_valid 0→1 và có in_fire kế. | Không sinh beat mới sau fatal. Ca song đôi giữ beat đã visible trước lỗi tới fire/reset. [ERR-DRAIN](#err-drain) |

Bốn nguồn test đúng tên là `tests/tb_fetch_guard.sv`, `tests/tb_contract_edges.sv`, `tests/tb_cpu_software.sv` và `tests/tb_fault_feed.sv`. Fetch/software dùng đường lệnh MCU thật. Các ca nhảy vào vùng cấm là lỗi truy cập có thể kích bằng chương trình, còn hai store đỏ phát sinh trong bố trí **hợp lệ**. Handshake CMD sai dimension là chức năng direct của core. Backpressure kéo dài, orphan, metadata/response lỗi, xung done được chèn và xung đột tag tiêm chỉ xác nhận cách xử lý ở biên tương ứng. Không suy tần suất xảy ra trong job bình thường từ các ca đó.

Khi port TB, đổi assertion trong `tb_fabric.sv` từ lỗi P0 + dữ liệu cũ sang P0 OK + chặn/replay P1 và kiểm cả dữ liệu word sau ghi. Giữ RED/GREEN lúc boot nhưng kích và ghép tag bằng handshake mới. TB fetch quan sát exception/PC kiến trúc, chấp nhận việc chặn lệnh lỗi trước khi thành instruction-valid thông thường. Nâng `tb_registers.sv` từ kiểm HALT sau nhiều cạnh sang kiểm nợ và state ngay cạnh fatal, vẫn đòi giữ chẩn đoán đầu qua chuỗi CFG_REJECT. Probe IRQ phải đổi giá trị INFO mong đợi thành toàn word 0xFFFF4004, lưu ba lần đọc trước W1C và tiếp tục tới trap/reset/job 4. Chỉ sửa oracle theo điều khoản mới và giữ nguyên log đỏ cũ để thử độ nhạy của checker.

<a id="dong"></a>

## Coverage và điều kiện đóng

| Nhóm | Bin/cross cần có mẫu | Điều kiện kiểm |
| --- | --- | --- |
| IF, quyền và collision | Địa chỉ OK/ngoài RAM/RA/RB/RC × word đầu/word sau × cần/không cần × PC[1]. P1 vật lý hay lỗi tổng hợp × P0 read/write/guard/idle × cùng/khác word × mask. Stall/retry × redirect, reset, lấy/trả khóa × vị trí pending/returned. | Số lookup nhận = số response E+1 cùng epoch, tách mục hủy do reset. Mỗi va chạm thật có dấu ce/ready của cả hai cổng và đường retry/flush. Kiểm lỗi bị loại khi sai đường và trap đúng một lần khi lệnh thực sự cần word cấm. |
| P0 và APB | Turn CPU/DMA × 0/1/2 master × P0/slot guard × response ready thấp/cao × đổi owner. Mask fabric 0…F, mask SB/SH/SW theo lane/size. Map/quyền × 16 PSTRB × state, pending/enable/W1C × done/fatal. | Mỗi grant, thay byte, response/owner và side effect khớp oracle. Guard không đổi turn. Zero write-mask data là ca lỗi ở biên kiểm, còn APB zero-strobe có hiệu lực tùy register/state. |
| Shape, buffer, tiến triển | Biên tile/panel/chunk/K4 × residue byte/keep × vị trí đầu/giữa/cuối. FIFO empty/full/full+pop/wrap × stall/reset/native fatal. SRAM owner chuyển pha × outstanding read/Dot4 × clear/free. | So toàn C/địa chỉ và tag từ issue đến commit, đánh dấu mẫu thực của đủ 2.048 bộ ba và 9.216 descriptor hoặc proof bao phủ theo miền. Tách bin CALC và bin RTL. Deadline 48/1616/G/L/D chỉ đóng dưới giả định ghi rõ. |
| Lỗi và thời điểm | Mỗi class thắng × class đồng thời × phase/loại record A/B/C/không record. Thử tag p_in, p_accept và p_commit khác nhau theo những tổ hợp đạt được, nhiều nguyên nhân output, hai giá trị err của orphan. Từng kênh RAM/cmd/input trước fatal (rỗng/stall/fire/nợ nếu có) × reset/handshake muộn. | So đủ 96 bit CODE/ADDR/INFO, state cạnh đầu, late fire và nợ cạnh sau. Kiểm timeout threshold−1/threshold với/không progress, ack cuối trùng lỗi, cờ nội bộ không rò sang SOURCE khác. |
| PERF và watchdog | Tám selector × tăng/giữ/freeze × LO/HI/SEL × rollover 32 và đạt/vượt trần 64. #5 với request bị stall hoặc nợ thiếu response, #6/7 đồng thời. WD=0/min/max × progress/timeout/reset. | So mỗi counter trước/sau cạnh, PERF_SAT, giá trị snapshot và cửa sổ đo bằng scoreboard độc lập. Lưu rõ preload/formal, có ca chạy đủ 4.096 cạnh ở backend kiểm thử. |
| Reset, phần mềm | Mỗi pha đại diện trước/đúng/sau fire × reset, nợ RAM/native/P1 và lỗi đã trả × epoch mới. Poll/IRQ × success/reject/fatal/spurious × quyền C × job liên tiếp. | Đọc trace CSR/retire, MMIO, dữ liệu load và mailbox của MCU, không chấp nhận checker đọc hộ. Xác nhận đủ bốn START demo, ba kết quả C hợp lệ, hiện diện và vị trí lệnh load bị trap. |

Mỗi bin bắt buộc cần bộ đếm hit khác 0 **và** oracle đúng. Đối với assertion, ghi số lần tiền đề được kích, lần thất bại đầu, seed và witness/mutation âm (sai owner, mất tag, wrap, dữ liệu alias, mất offer, commit sớm hoặc IRQ ack sớm). Với formal, lưu assumptions, cover reachability, engine, depth và kết quả bounded/unbounded. Tổ hợp trái invariant như DMA ghi RC và P1 vật lý cùng được phép tại ngay word RC có thể được loại bằng lập luận hoặc proof có thể rà lại. Một lỗi đã tiêm được gắn nhãn injection, không bù cho thiếu ca chương trình hợp lệ. Lưu các bin chưa đạt cùng điều kiện còn thiếu, không dùng tỷ lệ tổng thay cho từng nghĩa vụ.

| Quyết định nghiệm thu độc lập | Bằng chứng đủ để ký | Tình trạng của vPlan này |
| --- | --- | --- |
| Bộ tài liệu r4.5 | SPEC/vPlan chốt SHA thực, cùng 76 ID/25 offset, ABI, chân, timing, thuật toán chọn lỗi, ví dụ và đường dẫn vào archive đều nhất quán. Hình cũ được nhận diện trong nội dung. | Đã kiểm tĩnh trên cặp Markdown phát hành. Hash SPEC đã ghi ở đầu vPlan. Đã kiểm 76 ID, 25 bộ offset/quyền/reset/mask, bảng và đích liên kết, ví dụ golden, công thức cùng checksum hồ sơ đo. |
| Demo logic qua MCU | FW-CHAIN/FW-ERROR đạt bốn job với trace CPU, ELF, oracle toàn C, diag/W1C, trap và epoch mới. Có filelist, RAM hành vi và cách nạp ảnh để chạy lại. | NOT_RUN trên ứng viên r4.5. Có thể nghiệm thu demo ở mức mô phỏng logic khi đủ bằng chứng này, độc lập tiến độ vật lý. |
| Tuân thủ hành vi RTL/FW | Toàn bộ ca chức năng bắt buộc theo ma trận ở base E2 qua cả ca hợp lệ lẫn ca lỗi, cổng tích hợp và biên elastic đã khai báo. Đóng các bin hoặc có loại trừ đã xác minh. Chạy lại từng phản ví dụ trên pin ứng viên và lưu kết quả. | NOT_RUN. Đường đo/RTL cũ chỉ xác lập từng quan sát lịch sử. Nghĩa vụ timing/PPA được theo dõi ở dòng riêng khi tuyên bố đủ toàn hợp đồng. |
| Kết luận nghiên cứu | PERF-PAIR cho đúng giả thuyết, các cặp cùng điều kiện, giữ cả ca hòa/chậm, toàn C và traffic kiểm độc lập. Muốn kết luận 512 B vượt streaming phải có đối chứng 0 B tương ứng. | Kết quả TK64 giữ A và reload E1/E2 đã có ở nguồn cũ. Streaming và phép đo mới trên r4.5 đều NOT_RUN. |
| Vật lý, PPA | PPA-12 với SDC cho top tích hợp, macro/Liberty/PVT, đường timing và report theo ranh giới claim. Power/energy cần activity, P&R hậu layout cần báo đúng stage. | SDC mới, RTL mapped, STA 12 ns, P&R, power r4.5 đều NOT_RUN. |

Mỗi kết quả nghiệm thu ghi revision SPEC/RTL/TB/FW, manifest filelist/defines/parameters và MCU patches, SHA ELF/HEX/map, nguồn input/golden, công cụ/câu lệnh, seed, cấu hình clock/latency/stall/reset/injection, PC/cạnh trigger, log thô, assertion/coverage và verdict theo từng ca–ID. Bảo lưu lượt đỏ và lý do đối chứng âm. Chỉ cập nhật mức bằng chứng của ca có artifact thực thi hoặc proof đã xem trên đúng nguồn.
