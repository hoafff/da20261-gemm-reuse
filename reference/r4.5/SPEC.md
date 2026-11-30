# DA20261 · System SPEC 2.0-r4.5 · MCU–DMA–GEMM

| Thuộc tính | Giá trị |
| --- | --- |
| Mã tài liệu | DA20261-SYS-SPEC-020 |
| Phiên bản / ngày | **2.0-r4.5 · 19/11/2026** · MMIO ABI 3.0, native GEMM 3.0 |
| Trạng thái | Hợp đồng mục tiêu r4.5 và tiêu chí nghiệm thu demo RTL. Kết quả đã đo thuộc lát cắt `8b37043`. Còn các phản ví dụ trên MCU, DMA và firmware. [Điều kiện nghiệm thu và bằng chứng](#nghiem-thu-demo) |
| Đối tượng sử dụng | Người thiết kế RTL, tích hợp MCU, viết firmware và kiểm chứng hệ thống |
| Phạm vi r4.5 | Fetch RVC chính xác, ưu tiên store khi P0/P1 trùng word, xử lý fatal/IRQ, hợp đồng driver và kiểm chứng xuyên hệ thống. [Thay đổi so với r4.4](#thay-doi-r45) · [vPlan](verification-plan.md) |
| Chủ thể soạn | Codex, theo quyết định và quyền tự cụ thể hóa kỹ thuật được người dùng giao |
| Nguồn thực nghiệm | RTL/FW `8b3704340a92a87cee5d0a1c1719b2eb0ee352e3`. Các phép thử bổ sung có testbench riêng. [Nguồn RTL](rtl/) · [Firmware](fw/) · [Đợt chạy gốc](evidence/8b37043/README.md) · [Bộ kiểm phản biện và log gốc](evidence/DA20261-r44-bang-chung-phan-bien.zip) |
| Source MCU đích | `ngobinh1/AI_ACCELATOR@8355b21accc4675f857f009f7e14b558ae672818` |
| Profile mục tiêu | RAM hệ thống 16 KiB 1RW + 1R; SRAM IP 512 B 1RW; panel 8×8/TK = 32; 4 Dot4; native 32 bit |
| Nhận dạng | ABI ở MMIO và cổng native GEMM là 3.0. R4.5 sửa hợp đồng nội bộ giữa IF và fabric P1. Driver và người tích hợp tra revision tài liệu, commit và bằng chứng theo [§17.1](#thay-doi-r45). |

> **Tên đề tài làm việc:** “Nghiên cứu chính sách lưu giữ và chuyển tiếp toán hạng cho bộ gia tốc GEMM INT8 dùng SRAM đơn cổng trên MCU RISC-V”.
> **Bài toán và đóng góp dự kiến:** Nghiên cứu khi nào nên giữ toán hạng trong SRAM hoặc chuyển tiếp vào slab theo nhu cầu tái sử dụng, nhằm giảm độ trễ toàn hàm dưới ngân sách lưu trữ và cổng truy cập hữu hạn. Đóng góp cần là quy tắc phần cứng cụ thể cùng điều kiện hiệu quả; baseline 512 B hiện tại chưa chứng minh tính mới.

Phần quy phạm mô tả hành vi phải đạt của `base`. Hồ sơ đo tại từng revision ghi cả trường hợp sai với hợp đồng. Các ví dụ tính tay mang nhãn CALC. Mỗi quan sát mô phỏng gắn với cấu hình, cửa sổ đo và phiên bản nguồn.

Bản demo dùng `base` (TK32/E2). Phép thử lưu giữ A so hai cấu hình TK64/E1. Một đối chứng riêng chỉ thay E1/E2 trên cấu hình TK64 `reload`. [Thực nghiệm giữ A](#giu-a) · [Đối chứng E1/E2](#doi-chung-e1-e2) · [Kế hoạch kiểm chứng](verification-plan.md)

## Mục lục

- [1. Tổng quan, luồng vận hành và quy ước](#s1)
- [2. Kiến trúc và ranh giới trách nhiệm](#s2)
- [3. Số học, kích thước và bố trí dữ liệu](#s3)
- [4. Bản đồ địa chỉ và quyền sở hữu](#s4)
- [5. Các giao diện và timing](#s5)
- [6. Thanh ghi và APB programmer’s model](#s6)
- [7. DMA, stream, SRAM và lịch tính](#s7)
- [8. Đặc tả theo khối chức năng](#s8)
- [9. Phân xử CPU/DMA và tính tiến triển](#s9)
- [10. Vòng đời job và sự kiện đồng thời](#s10)
- [11. Hoàn tất, tiến độ và ngắt](#s11)
- [12. Lỗi, watchdog và phục hồi](#s12)
- [13. Clock/reset và giả định tích hợp](#s13)
- [14. Hợp đồng firmware và đo hiệu năng](#s14)
- [15. Ví dụ tính toán hợp đồng](#s15)
- [16. Danh mục yêu cầu để truy vết](#s16)
- [17. Phiên bản, quyết định và mục còn mở](#s17) · [Nghiệm thu demo](#nghiem-thu-demo)
- [Phụ lục A. Lý do thiết kế và hướng nghiên cứu — không quy phạm](#appendix-a) · [Thực nghiệm giữ A](#giu-a)
- [Phụ lục B. Minh họa timing hiện hành — không quy phạm](#appendix-b)
- [Phụ lục C. Nguồn và lịch sử đối chiếu](#appendix-c)

<a id="s1"></a>

## 1. Tổng quan, luồng vận hành và quy ước

### 1.1. Mục đích và phạm vi

DA20261 là hệ thống MCU RISC-V điều khiển bộ gia tốc nhân ma trận qua APB. Firmware đặt kích thước và địa chỉ các ma trận; DMA đọc A/B từ RAM dùng chung, đưa toán hạng tới GEMM và ghi kết quả C trở lại RAM. CPU được báo hoàn tất sau khi kết quả đã được ghi thành công và các điều kiện kết thúc job đều thỏa mãn.

Phép tính mục tiêu là `C=A×B`, với A/B signed INT8, tích lũy và kết quả signed INT32. Baseline hỗ trợ M/N từ 1 đến 32 và K từ 1 đến 128, gồm cả kích thước lẻ. Ma trận lưu liên tục theo hàng; không có thanh ghi stride và firmware không phải chuyển vị B.

| Đặc tính | Baseline `base` của r4.5 |
| --- | --- |
| Vai trò MCU | Cấu hình, kiểm layout bộ nhớ, xử lý hoàn tất/lỗi; RAM data và MMIO giữ thứ tự |
| RAM hệ thống | Tổng 16 KiB, 4096×32; P0 đọc/ghi chia sẻ CPU-data/DMA, P1 chỉ fetch instruction |
| SRAM toán hạng IP | Một array 512 B, 128×32, một cổng 1RW; A và B là hai vùng của cùng array |
| Lịch tính | Panel C tối đa 8×8; chunk K tối đa 32; nạp A → nạp B → gather K4 → issue/commit |
| Datapath | 4 Dot4 theo microtile 2×2; mỗi Dot4 cộng bốn tích signed INT8 |
| Lưu trữ ngoài SRAM IP | Slab 64 B, C contexts 256 B, input FIFO 2 beat và output FIFO 8 beat, pipeline/metadata riêng |
| Giao diện phần mềm | APB4, MMIO base 0x40001000; MMIO ABI 3.0 |
| Giao diện GEMM | Native riêng 32 bit, keep 4 bit, last 1 bit; native ABI 3.0 |
| Hoàn tất và phục hồi | IRQ mức hoặc polling; lỗi runtime cần reset chung toàn hệ |

Baseline nhận từng job nối tiếp. Biến thể nghiên cứu dùng cùng SRAM 512 B nhưng dành cả array cho A. B đi vào slab K4. Việc bàn giao C cho firmware và phục hồi sau lỗi được xác định tại [§17.4](#nghiem-thu-demo).

### 1.2. Một lượt chạy GEMM

Hình 1 dẫn từ thao tác phần mềm tới dữ liệu trong RAM. Các bước mô tả thứ tự phụ thuộc; DMA writer có thể tiến triển độc lập khi đã có kết quả.

![Hình 1. Trình tự một job GEMM](spec/figures/08_Luong-job.png)

**Hình 1 — Trình tự một job.** Mốc trao quyền buffer, pack C, native done và hoàn tất RAM được phân biệt. [Mở ảnh vector](spec/figures/08_Luong-job.svg).

1. Firmware kiểm nhận dạng và trạng thái của job trước, lưu chẩn đoán rồi ack các bit pending đã xử lý. Sau đó, driver chuẩn bị A/B và các vùng không chồng lấn, kiểm DIM/base/watchdog, lập trình staging và kiểm READY trước START.
2. START hợp lệ chốt snapshot và lấy ownership của ba footprint RAM. Mọi cấu hình của job giữ nguyên tới khi kết thúc; CPU tiếp tục dùng phần RAM ngoài các vùng đang khóa.
3. DMA đọc từng word RAM cần thiết, lấy byte đúng lane và ghép thành beat native. Core nhận đủ frame A, ghi xong vào SRAM, rồi mới nhận frame B của cùng panel/chunk.
4. Reader gom các byte cho một K4 vào slab. Bốn Dot4 dùng chung bundle A/B để cập nhật các context 2×2; C được giữ qua mọi K4 và mọi chunk của panel.
5. Khi panel tính xong, packer chuyển lần lượt C vào output FIFO. Sau push cuối, C context có thể được tái sử dụng; FIFO giữ bản sao kết quả cũ.
6. DMA writer nhận từng C INT32, tính địa chỉ hàng/cột trong RAM và ghi qua P0. Một panel chỉ commit sau response thành công của write cuối panel.
7. Native done báo rằng beat output cuối job đã handshake. Controller vẫn đợi đủ RAM commit, native trở về ready/idle và các điều kiện sạch nợ trước JOB_DONE.
8. JOB_DONE trả quyền sở hữu và đặt IRQ_PENDING.DONE. Firmware kiểm STATUS và PANELS rồi mới công bố C cho bên gọi. W1C xác nhận ngắt. Sau runtime fault, quyền sở hữu chỉ trả qua reset chung và C của job lỗi bị loại khỏi kết quả ứng dụng.

Để đọc luồng này bằng dữ liệu cụ thể, xem [ví dụ 2×3×5](#example-2x3x5). Bảng dưới thống nhất các cấp xử lý; các sự kiện đồng bộ và định nghĩa đầy đủ được nêu ở §1.4.

| Cấp | Phạm vi | Khi nào dữ liệu được tái sử dụng? |
| --- | --- | --- |
| Job | Toàn bộ M×N×K | Job mới sau completion/ack và admission; runtime fault cần reset |
| Panel | Một vùng C tối đa 8×8 | C context free sau pack cuối panel; ownership RAM vẫn giữ tới job success/reset |
| Chunk | Tối đa 32 giá trị theo K của một panel | SRAM A/B được nạp lại sau toàn bộ K4 của chunk đã retire |
| K4/slab | Tối đa 4 giá trị theo K; A 8×4 và B 4×8 | Slab free sau commit cuối của K4 |
| Context | Bốn C INT32 của một microtile 2×2 | Tích lũy xuyên K4/chunk; không clear ở mỗi issue |
| Beat | Một handshake data/keep/last | Producer được đổi payload sau handshake, theo hợp đồng của kênh |


### 1.3. Ngôn ngữ quy phạm và phân loại thông tin

<a id="req-v2-doc-001"></a>

**V2-DOC-001 — Cách đọc hợp đồng.** PHẢI và KHÔNG ĐƯỢC là nghĩa vụ bắt buộc. NÊN là khuyến nghị có thể điều chỉnh khi ghi lý do. CÓ THỂ cho biết lựa chọn hợp lệ. Mỗi mã `V2-…` ở thân tài liệu cùng các bảng và công thức kèm theo xác định một yêu cầu. §16 là chỉ mục. Phụ lục, ví dụ CALC và quan sát SOURCE giải thích thiết kế hoặc cung cấp bằng chứng theo revision. Khóa truy vết là **(revision SPEC, mã V2)**. Nhóm chức năng giữ mã V2 ổn định qua các phiên bản. Nếu thay hành vi quan sát được, phải ghi quy tắc cũ, quy tắc thay thế và phép thử cần chạy lại ở §17.1. Chỉ cấp mã nhóm mới cho nghĩa vụ độc lập mới. Kết quả của revision trước giữ liên kết với hợp đồng đã dùng khi chạy.

| Nhãn | Thẩm quyền / cách dùng |
| --- | --- |
| USER | Quyết định người dùng đã chốt tạm, được giữ trong v2; không tự coi là phê duyệt ASIC |
| SPEC | Chi tiết người soạn tự quyết theo quyền được giao; có hiệu lực cho baseline tài liệu này, cần review khi hiện thực |
| ENV | Giả định/ràng buộc môi trường để chứng minh tiến triển; vi phạm không được dùng để suy thành RTL PASS |
| SOURCE | Hành vi thấy trực tiếp trong revision đã ghim; không suy sang v2 |
| CALC | Kết quả tính toán từ công thức, không phải số đo phần cứng |
| Mô phỏng RTL | Giá trị quan sát trong một cấu hình DUT, firmware và testbench đã xác định. Phạm vi của phép đo được ghi tại bản kết quả. |
| OPEN | Cơ chế nghiên cứu, công nghệ, bằng chứng thực nghiệm hoặc ứng dụng còn mở ở §17; không dùng để bỏ trống hành vi baseline |

Các bảng quy phạm không chứa lựa chọn “tùy triển khai”. Số chu kỳ logic là hợp đồng đồng bộ; tần số vật lý đạt được là câu hỏi khác. Ưu tiên thẩm quyền khi có mâu thuẫn: yêu cầu người dùng hiện tại → các điều khoản v2 trong tài liệu này → draft → tài liệu/source v1. Một lỗi phát hiện trong SPEC phải được sửa bằng revision minh bạch, không dùng thứ tự này để che mâu thuẫn.

### 1.4. Đơn vị, thuật ngữ và sự kiện

<a id="req-v2-doc-002"></a>

**V2-DOC-002 — Quy ước chung.** Địa chỉ là địa chỉ byte unsigned 32-bit; khoảng `[lo,hi]` gồm hai đầu, `[lo,end)` không gồm `end`. `B` là byte 8 bit, KiB = 1024 B; “chu kỳ” (`cycle`) là một chu kỳ clock `clk`, khác một sự kiện tại cạnh clock. Ký hiệu ma trận **B** được nhận biết qua ngữ cảnh. Thứ tự kích thước trong toàn tài liệu là **M, N, K**. Hex ghi bit cao bên trái; byte/lane đầu tiên ở bit thấp. `ceil(x/y)` là chia nguyên làm tròn lên. Tất cả sự kiện đồng bộ được lấy mẫu từ giá trị **trước cạnh lên**; hiệu ứng thanh ghi thấy **sau cạnh đó**.

| Thuật ngữ / ký hiệu | Định nghĩa |
| --- | --- |
| job | Một phép GEMM với snapshot M/N/K/base/watchdog; tối đa một job được chấp nhận tồn tại |
| panel | Hình chữ nhật C tối đa 8×8, chỉ số tuyến tính `p`, duyệt hàng panel trước rồi cột panel |
| chunk | Đoạn K tối đa 32, chỉ số `c`, bắt đầu `k0=32c` |
| frame | Một A-chunk hoặc B-chunk của cùng panel p/chunk c; bắt đầu ở lane 0 beat mới |
| beat | Một lần truyền native 32 bit với `keep[3:0]`, `last`; mỗi output beat chứa đúng một C INT32 |
| offer | Request đã đưa `valid=1`, kể cả chưa được `ready` nhận; không được rút tùy tiện |
| outstanding | Request đã handshake nhưng chưa thu response; không đồng nhất với offer |
| `apb_fire` | `PSEL && PENABLE && PREADY` khi không reset |
| `apb_ok` | `apb_fire && !PSLVERR` |
| `mem_req_fire`, `mem_rsp_fire` | `d_req_valid && d_req_ready`, `d_rsp_valid && d_rsp_ready` của DMA |
| `cmd_fire`, `in_fire`, `out_fire` | Handshake trên command, input hoặc output native |
| `panel_commit` | Sự kiện ở §11: mọi word C của panel đã nhận response thành công |
| `job_complete` | Sự kiện hoàn tất hệ thống ở §11; khác xung native `done` |
| `fatal_event` | Lỗi runtime mới được phân loại tại §12; không phải lỗi APB truy cập thông thường |
| `progress_event` | Một trong các sự kiện tiến triển cụ thể ở §12.3 |

<a id="s2"></a>

## 2. Kiến trúc và ranh giới trách nhiệm

<a id="req-v2-arch-001"></a>

**V2-ARCH-001 — Phạm vi chức năng (USER).** Subsystem PHẢI thực hiện `C=A×B` bằng MCU điều khiển APB, DMA đọc/ghi RAM hệ thống dùng chung với MCU và GEMM nhận/trả native stream. Không có PIO payload, copy engine tổng quát, descriptor chain, nhiều job đồng thời, bias, activation, requantization, cộng C cũ, soft-reset hoặc abort register. Polling và ngắt cuối job/lỗi được hỗ trợ; không có ngắt từng panel.

![Hình 2. Sơ đồ hệ thống MCU RAM DMA GEMM](spec/figures/01_He-thong.png)

**Hình 2 — Toàn hệ ở r4.3.** Các trang phóng to ở §5.7 mô tả 127 đoạn nối của bản lưu. Khi dựng IF và RAM fabric r4.5, dùng thêm bảng chân và các cạnh request/response tại [P1 r4.5](#p1-r45). [Sơ đồ nguồn r4.3](spec/figures/01_He-thong.svg)

RAM gốc MCU được mở rộng thành **một không gian RAM hệ thống tổng 16 KiB**; không giữ RAM 2 KiB riêng hoặc thêm RAM 16 KiB ngoài. P1 chỉ lấy lệnh CPU; CPU load/store và DMA chia sẻ P0, tối đa một access dữ liệu mỗi cạnh. SRAM 512 B nằm trong IP, không được CPU/DMA truy cập trực tiếp bằng địa chỉ hệ thống. Hai vùng A/B trong SRAM này là hai khoảng địa chỉ của **cùng một bank**, không phải hai cổng/bank đọc song song.

<a id="req-v2-arch-002"></a>

**V2-ARCH-002 — Phân quyền trạng thái (SPEC).** PHẢI có đúng một chủ cho mỗi trạng thái sau; chỉ job controller tạo completion hệ thống.

| Chủ | Trạng thái sở hữu | Trách nhiệm |
| --- | --- | --- |
| Register/job controller | Staging, snapshot, locks, STATUS, first-error, IRQ, counters | Admission; JOB_DONE sau commit RAM |
| DMA input producer | p/c/frame/byte, cache 32 bit, pack 32 bit, quota đã gửi | Gather A-chunk rồi B-chunk, không tự suy SRAM IP đã written |
| DMA output writer | Chỉ số C, result slot 32 bit, write/commit count | Scatter và output quota; drain độc lập input-ready |
| DMA issuer | Một OFFER/OUTSTANDING record | Chọn write/read, giữ offer, route response |
| Core controller | p/c/kbase, A/B validity, slab/context lifetime | Nạp–gather–tính theo pha; native done/error |
| RAM fabric | Một turn CPU/DMA, owner/response-valid P0 | Một access dữ liệu/cạnh; P1 fetch riêng |
| MCU adapter | Instruction, issued latch, size/offset/sign/trap | Không phát lặp store hoặc retire trước response |
| Firmware | Allocation/lifetime của RAM không khóa | Chọn A/B/C; chỉ dùng C khi job thành công |

<a id="req-v2-arch-003"></a>

**V2-ARCH-003 — Thông số tổng hợp cố định (USER/SPEC).** Baseline r4 PHẢI dùng bảng sau. MCU/RAM hệ thống và một SRAM IP 512 B là quyết định USER; các lựa chọn cụ thể về datapath, buffer, lịch và ABI là SPEC theo ủy quyền chốt tạm.

| Thông số | Giá trị baseline |
| --- | --- |
| `M_MAX,N_MAX,K_MAX` | 32,32,128 |
| `BASE_TILE, BLOCK_RM, BLOCK_RN, TM,TN,TK` | 2,4,4,8,8,32; một microtile 2×2, panel 8×8 |
| Datapath | 4 Dot4 theo 2×2; mỗi Dot4 bốn tích INT8; tổng 16 multiplier, 4 kết quả signed 18/issue |
| C contexts | 16 nhóm ×4 INT32 =256 B; context id=4*cm + cn; một panel sống |
| SRAM IP | Một `sram22_128x32m4w8`:128×32=512 B; một cổng 1RW, mask 4 theo byte |
| Phân vùng SRAM | A word 0…63=256 B; B word 64…127=256 B; packed trong từng chunk |
| Operand slab | Một slot `A[8][4]+B[4][8]` INT8=64 B payload; dùng chung qua tối đa 16 context |
| Pipeline | Hai stage; tối đa hai issue đang bay; scoreboard 16 context |
| Native stream/FIFO | Input/output 32, keep 4, last 1; input FIFO 2×37 bit, output FIFO 8×37 bit |
| RAM hệ thống | 4096×32=16 KiB; P0=1RW/mask 4 CPU-data + DMA; P1=1R instruction |
| Memory transactions | Một outstanding/master, không ID/burst; DMA riêng tối đa một word mỗi hai chu kỳ theo §5 |
| Lịch bật | A-chunk → B-chunk → gather/tính; giữ C qua mọi chunk; output FIFO tách pack khỏi commit RAM |
| Lịch không bật | Retained-A toàn K, B ping-pong, slab kép, overlap load/compute, bypass input → compute, cache qua job |

Một issue cập nhật microtile 2×2 bằng Dot4 K4; không tính cả panel hoặc toàn K trong một chu kỳ. 4 Dot4 là mốc triển khai tiết kiệm tài nguyên, chưa có số đo chứng minh tốt hơn 8/16. Khi khảo sát cấu hình khác phải công bố thay đổi tài nguyên; không coi nó là cùng baseline r4.

### 2.1. Ranh giới tích hợp MCU và các thay đổi cần thực hiện

<a id="req-v2-arch-004"></a>

**V2-ARCH-004 — Nghĩa vụ tích hợp MCU (SPEC, dựa trên SOURCE).** PHẢI thay các điểm sau trước khi gọi hệ thống là triển khai r4:

| SOURCE đã quan sát | Thay đổi mục tiêu |
| --- | --- |
| `core_top.v` giới hạn data 0x7FF, SRAM always-ready | Full range[0,0x4000), addr 12[13:2]; CPU data dùng request/response adapter |
| P0 phát trực tiếp ID/EX, P1 fetch | Bỏ đường SRAM ID/EX; adapter lấy một instruction hợp lệ MEM/WB, issued latch tới response; P0 chia sẻ DMA |
| Hazard có i_dmem_ready, IRQ chờ memory | Giữ pipeline/retirement/trap đúng khi stall; không bỏ nợ bus khi flush |
| APB 32/PSTRB/PREADY/PSLVERR, device byte cao 0x40 | Full-address decode 0x40001000/4 KiB và default-error responder |
| IRQ qua sync_2ff; CSR mie/mip[11], mstatus[3] | Nối irq_gemm và kiểm trình tự ISR theo §11 |
| IF và FIFO prefetch nguồn dùng data word và theo dõi request đang chờ | Thêm handshake P1, response valid/data/error theo từng word, phát lại sau collision và loại response đã bị redirect/đổi quyền. Trap chính xác tại PC lệnh tiêu thụ. [Hợp đồng P1](#p1-r45) |
| Core GEMM/PIO cũ khác miền, width và banking | Validation 32/32/128; một SRAM 128×32 1RW; datapath 2×2 Dot4; frame A/B theo TK = 32; DMA/MMIO/native 3.0 |

MCU có MUL subset và `smdot.i8`, không đủ DIV/REM của RV32M. Build dùng `rv32ic_zicsr/ilp32`; không bật toàn rv32imc rồi coi mọi instruction được hỗ trợ. Không giả định có mcycle trong source đã ghim.

Khi MEM/WB giữ pipeline, kết quả của một MUL đã tính xong phải sẵn sàng tới cạnh ID/EX nhận kết quả hoặc tới reset/flush hợp lệ. Nếu valid còn giữ nguyên do stall, bộ nhân vẫn đang phục vụ cùng lệnh. Bản vá nối `i_result_ready` với khả năng tiến của ID/EX. Ca load bị giữ 14 chu kỳ theo sau bởi 7×9 và 3×11 nhận 63 rồi 33. [Bản vá MUL](mcu/mul-consume.patch) · [Đối chứng trước và sau sửa](results.md)

### 2.2. Bảy nhóm chức năng trong GEMM

<a id="req-v2-arch-005"></a>

**V2-ARCH-005 — Hợp đồng chia khối (SPEC).** PHẢI có bảy chức năng sau; không bắt RTL tách đúng bảy module. DMA/APB/RAM hệ thống ngoài core; SRAM, C và FIFO/slab là các chi phí lưu trữ riêng.

| Nhóm | State/dữ liệu sở hữu | Hoạt động/backpressure |
| --- | --- | --- |
| 1. Controller/scheduler | p/c/kbase, chunk epoch, context scoreboard | Chỉ chạy khi chunk written và C/slab đúng chủ |
| 2. Input FIFO/loader | FIFO 2, accepted/written, A/B descriptor | Kiểm metadata; một write 32/cạnh; chặn biên frame |
| 3. SRAM/port owner | Array 128×32 và cổng 1RW | Loader write hoặc reader read; không đồng thời |
| 4. Reader/slab | Một slab 64 B, required/have/issued, pending read tag | Gộp word trong một K4, fan-out, dùng qua mọi context live |
| 5. Dot4 | Hai stage A 64/B 64 → 4 signed 18, tag | Ready/valid, giữ payload khi stall |
| 6. Accumulator C | 16×4 INT32, pending/pack state | Clear một lần/panel; cộng qua mọi K4/chunk |
| 7. Packer/output FIFO | q, FIFO 8 word 32 cùng keep/last | Một C/beat; C chỉ free sau pack hết panel |

![Hình 3. Bảy nhóm chức năng GEMM](spec/figures/03_GEMM-Core.png)

**Hình 3 — Datapath và điều khiển GEMM. C, slab, FIFO và pipeline là storage ngoài SRAM 512 B. Các nhóm chức năng có thể được tổ chức thành module RTL khác nhau.** [Xem vector](spec/figures/03_GEMM-Core.svg).

### 2.3. Baseline và phạm vi nghiên cứu

Baseline `base` dùng SRAM 512 B, chia A/B mỗi vùng 256 B cho một chunk 8×8×32; C 256 B và slab 64 B tính riêng. Các thông số cụ thể ở V2-ARCH-003 có hiệu lực để triển khai. Quy tắc E2 và lịch nạp–gather–tính tuần tự là lựa chọn đơn giản hóa baseline, không phải giới hạn tất yếu của SRAM 1RW hoặc một cấu hình đã tối ưu.

**Câu hỏi nghiên cứu làm việc:** Trong GEMM INT8 trên MCU đã chọn, khi nào nên giữ toán hạng trong SRAM và khi nào nên chuyển tiếp vào slab để giảm độ trễ toàn hàm, với ngân sách lưu trữ và cổng truy cập hữu hạn?

Mục tiêu cần phân biệt giảm đọc/ghi SRAM IP, giảm traffic RAM hệ thống và giảm thời gian toàn hàm. Một kết quả ở tầng trước không tự chứng minh lợi ích ở tầng sau. SRAM đọc mỗi word một lần vẫn tốn thời gian phục vụ và lưu trữ. Các ví dụ ở §15.6 làm rõ giới hạn của giữ word qua K4.

Tiêu chí chọn chính sách toán hạng, chi phí cần tính và các đối chứng được mô tả ở [Phụ lục A](#appendix-a). Bảng đo hiện hành có đủ cả kích thước được lợi và kích thước hòa. [Kết quả thực nghiệm](results.md)

<a id="s3"></a>

## 3. Số học, kích thước và bố trí dữ liệu

<a id="req-v2-math-001"></a>

**V2-MATH-001 — Phép tính và dấu (USER).** Với `0≤i<M`, `0≤j<N`, GEMM PHẢI trả:

\[
C[i,j] = \sum_{k=0}^{K-1} \operatorname{signed8}(A[i,k])\operatorname{signed8}(B[k,j]).
\]

A/B là two’s-complement signed INT8 `[-128,127]`; từng tích có dấu 16 bit, mở rộng dấu lên 18 bit trước cộng bốn tích. Tổng Dot4 18-bit được mở rộng dấu lên 32 bit trước cộng context. Context được khởi tạo 0 đúng một lần đầu panel, giữ qua mọi K chunk; không đọc C cũ từ RAM. Không saturation, wrap có chủ ý hoặc làm tròn.

CALC: mỗi tích thuộc `[-16256,16384]`; tại K=128, tổng thuộc `[-2080768,2097152]`, nằm trong signed INT32. Dot4 thuộc `[-65024,65536]`, cần 18 bit có dấu. INT32 không overflow trong miền này, kể cả mọi toán hạng -128. Việc cắt xuống 16/17 bit trước sign-extension là sai.

<a id="req-v2-math-002"></a>

**V2-MATH-002 — Miền cấu hình (USER).** DIM_M/N/K PHẢI được kiểm trên đủ 32 bit trước khi snapshot sang cổng native 16 bit: `1≤M≤32`, `1≤N≤32`, `1≤K≤128`. Giá trị 0, vượt giới hạn, giá trị có bit cao hoặc two’s-complement âm ghi vào thanh ghi unsigned đều bị BAD_DIM; không truncation thành số hợp lệ. Kích thước lẻ trong miền được hỗ trợ đầy đủ.

<a id="req-v2-math-003"></a>

**V2-MATH-003 — Tail và padding (SPEC).** Không lưu padding trong ma trận RAM. Với context biên hoặc K4 cuối, lane không thuộc rm/rn/rk PHẢI dùng literal zero; không đọc SRAM chưa nạp. Padding lane native có `keep=0` được DMA phát 0, core bỏ qua; output luôn chứa đúng một INT32 hợp lệ với `keep=0xF`; không có nửa high giả. Chỉ phần tử hợp lệ được ghi RAM. Việc zero padding nội bộ không tăng chiều dài frame hoặc footprint RAM.

<a id="req-v2-layout-001"></a>

**V2-LAYOUT-001 — Dense, endian và base (USER/SPEC).** Chỉ hỗ trợ row-major dense, little-endian, ba base độc lập có thể thay đổi giữa các job, mỗi base căn 8 byte. Không có thanh ghi stride: `stride_A=K`, `stride_B=N`, `stride_C=4N` byte. Địa chỉ phần tử:

```text
addr_A(i,k) = A_BASE + i*K + k
addr_B(k,j) = B_BASE + k*N + j
addr_C(i,j) = C_BASE + 4*(i*N+j)
LA=M*K; LB=K*N; LC=4*M*N
```

Byte thứ b của INT32 C tại địa chỉ `addr_C+b` là `C[8b+:8]`, b=0…3. Một hàng A/B có thể bắt đầu giữa word 32; không được làm tròn stride theo hàng. Mọi C element vẫn căn 4 byte kể cả N lẻ. B được DMA gather từ row-major; firmware không bắt buộc chuyển vị B.

<a id="s4"></a>

## 4. Bản đồ địa chỉ và quyền sở hữu

![Hình 4. Mapping và quyền sở hữu bộ nhớ](spec/figures/05_Mapping.png)

**Hình 4 — Ba tầng địa chỉ và lifetime.** RAM hệ thống dùng stride K/N; SRAM chunk dùng rk/rn; slab dùng tọa độ K4. CPU chỉ lấy lại ownership sau job success hoặc reset. [Xem vector](spec/figures/05_Mapping.svg).

<a id="req-v2-mem-001"></a>

**V2-MEM-001 — Decode toàn địa chỉ (USER/SPEC).** Bản đồ mục tiêu PHẢI như dưới đây. Không có MMU, cache data, alias window hoặc khối RAM ngoài bổ sung. Base MMIO `0x40001000` là lựa chọn SPEC trong device region của MCU; `0x40000000` vẫn reserved.

| Khoảng địa chỉ gồm hai đầu | CPU data | CPU instruction | DMA | Dung lượng / hành vi |
| --- | --- | --- | --- | --- |
| `0x00000000–0x00003FFF` | RW qua adapter P0, ownership guard | P1, fetch guard và layout firmware | A/B read, C write theo job và layout firmware | Tổng 16 KiB dùng chung code/rodata/data/bss/stack/buffers |
| `0x00004000–0x3FFFFFFF` | Lỗi truy cập | Không thực thi | Cấm | Không map |
| `0x40000000–0x40000FFF` | APB default-error | Không thực thi | Cấm | Reserved |
| `0x40001000–0x40001FFF` | APB slave ABI 3.0 | Không thực thi | Cấm | Cửa sổ 4 KiB; chỉ offset §6 hợp lệ |
| `0x40002000–0x40FFFFFF` | APB default-error | Không thực thi | Cấm | Reserved |
| `0x41000000–0xFFFFFFFF` | Lỗi truy cập | Không thực thi | Cấm | Không map |

`PSEL_gemm = o_apb_psel && (o_apb_paddr[31:12] == 20'h40001)`; chỉ sau kiểm này mới dùng offset12 bit. Default-error trả PREADY=1, PSLVERR=1, PRDATA=0 ở ACCESS. CPU data ngoài RAM/MMIO hợp lệ trả bus error và load/store access fault 5/7; không ghi SRAM.

Mỗi lần tra một word để lấy lệnh PHẢI kiểm toàn bộ địa chỉ byte trước khi cắt xuống địa chỉ macro. Word hợp lệ nằm trọn trong [0,0x4000), căn 4 và không giao RA/RB/RC đang khóa. Tra ngoài RAM hoặc vào word khóa sinh một response P1 có error, cổng macro không đọc. IF mang trạng thái lỗi của từng word đến quyết định giải mã lệnh. Lệnh thật sự cần word lỗi sinh một illegal-instruction trap theo quy ước MCU ở bản này, `mcause=2`, `mepc=PC` của lệnh. Địa chỉ P1 dùng word căn 4 ngay cả khi PC của lệnh RVC chỉ căn 2. [Cổng, replay và bảng quyết định](#p1-r45)

<a id="req-v2-mem-002"></a>

**V2-MEM-002 — Firmware chọn allocation (USER/SPEC).** Firmware PHẢI chọn A_BASE/B_BASE/C_BASE và chứng minh footprint không đè lên mã, stack hoặc đối tượng sống khác. Giá trị reset `0x1000/0x2000/0x3000` là ví dụ thuận tiện, không phải ba bank vật lý, vùng hardware dành riêng hoặc bộ cấp phát tự động. Có thể đặt base khác trong RAM nếu mọi điều kiện range/ownership/layout đều đúng.

| Allocation ví dụ cho job lớn nhất | Đầu–cuối | Dung lượng |
| --- | --- | ---: |
| Firmware, stack, dữ liệu phụ | `0x00000000–0x00000FFF` | 4096 B |
| A | `0x00001000–0x00001FFF` | 4096 B |
| B | `0x00002000–0x00002FFF` | 4096 B |
| C | `0x00003000–0x00003FFF` | 4096 B |

Ở job 32×32×128, A, B và C chiếm 12.288 B. 4.096 B còn lại chứa toàn bộ code, dữ liệu phụ và stack. Firmware mô phỏng đặt điểm cuối BSS tại `0x43c` và mailbox chính 40 B tại `0xf80`. Tổng tĩnh kể cả mailbox là 1.124 B. Golden C đầy đủ nằm trong testbench. Stack user và IRQ sâu nhất quan sát trong 74 ca số học lần lượt là 48 và 32 B. [Linker](fw/ram.ld) · [Điều kiện đo](results.md)

<a id="req-v2-mem-003"></a>

**V2-MEM-003 — Footprint vật lý và kiểm range (SPEC).** Admission PHẢI tính bằng phép toán unsigned ít nhất 33 bit, sau khi dimensions hợp lệ:

```text
EX = X_BASE + LX                          # exclusive logical end, không wrap32
HX = (EX + 3) & ~3                        # exclusive rounded word32 end
RX = [X_BASE,HX)                          # vùng được giữ quyền sở hữu
X ∈ {A,B,C}; LC chia hết 4 nên HC=EC
hợp lệ khi 0 <= X_BASE < EX <= HX <= 0x4000
```

Phép `EX+3` cũng dùng 33 bit. Không nhận range chỉ vì phần thấp 32 bit rơi về RAM. Mỗi bus read phát `word_addr = logical_addr & ~3`; bốn byte `[word_addr,word_addr+4)` PHẢI nằm trong RX và RAM hệ thống. Cuối A/B có thể đọc thêm tối đa 3 byte ngoài payload nhưng trong RX; các byte đó không đưa vào frame. Không đọc thêm một word chỉ để lấp đủ beat 32. Mỗi C write chỉ một element 32 bit, `wstrb=0xF`; không ghi padding.

Ngoài preflight, AGU PHẢI kiểm địa chỉ bus thực trước mỗi offer, đúng object/direction và range. Sai invariant này là INTERNAL trước request, không “sửa” bằng truncate. DMA giữ quyền sở hữu và khóa toàn RX kể cả các byte làm tròn trong job, vì một word read thật quan sát chúng. CPU không được read/write vùng này tới success (`job_complete`) hoặc reset chung; runtime fault giữ khóa tới reset, đúng V2-MEM-005.

<a id="req-v2-mem-004"></a>

**V2-MEM-004 — Chồng lấn (SPEC).** Ba vùng RA/RB/RC PHẢI pairwise disjoint; điều kiện hai vùng không chồng là `HX≤Y_BASE || HY≤X_BASE`. Cấm cả alias A–B dù đều chỉ đọc, và cấm C đè input. Lựa chọn này giảm các ngoại lệ lifetime và range checks; firmware dùng base khác cho job kế tiếp nếu cần in-place ở mức ứng dụng. Kiểm theo vùng làm tròn, không chỉ byte hữu ích; không cấm hai allocation mặc định chưa dùng hết nằm liền nhau.

<a id="req-v2-mem-005"></a>

**V2-MEM-005 — Sở hữu và tính hợp lệ C (USER/SPEC).** Tại cạnh START được chấp nhận, controller PHẢI khóa RA/RB/RC cho DMA. CPU data bị từ chối **mọi read hoặc write** tới word 32 giao với các vùng khóa; lỗi CPU không làm hỏng job hay tự đặt IRQ_ERROR của DMA. Không ghi RAM cho request bị từ chối. CPU vẫn được dùng phần RAM hệ thống ngoài ba vùng; các request hợp lệ tranh chấp qua arbiter.

Khóa trả sau cạnh `job_complete`, hoặc khi reset chung hủy job; không trả chỉ vì panel đã commit, native done hoặc IRQ đã ack. Runtime error giữ khóa đến reset. Sau config reject chưa có job mới, không lấy khóa. C của job thành công chỉ được phần mềm sử dụng khi `JOB_DONE=1 && ERROR=0` cho job đó. Sau lỗi/reset giữa job, toàn C được coi là **không hợp lệ ở API**, kể cả một số panel đã ghi đúng; không có rollback SRAM. `PANELS.COMPLETED` chỉ phục vụ chẩn đoán. A/B không bị DMA ghi.

Với cả MCU single-issue lẫn master kiểm chứng APB độc lập, START chỉ được nhận nếu adapter CPU đã rỗng **trước cạnh ACCESS hoàn tất của chính store START**: không có request P0 CPU đang offer, outstanding hoặc response chưa thu. Nếu response cuối của giao dịch P0 cũ được thu đúng cạnh ACCESS đó, pre-state vẫn bận. START trả PSLVERR vì admission, không tạo lock, diagnostic hoặc IRQ mới và không được queue lại. Lần START riêng sau khi CPU rỗng mới có thể hợp lệ. Chính store APB START không phải giao dịch P0 cũ. Nếu master ngoài cho CPU bắt đầu một offer P0 cùng cạnh START, START thấy adapter bận và bị từ chối. Bản tích hợp có thể chứng minh các điều kiện tương đương từ pipeline tuần tự hoặc xuất một tín hiệu `cpu_mem_idle` đầy đủ tới controller. P1 suy đoán có vòng đời riêng theo V2-MEM-001/007.

<a id="req-v2-mem-006"></a>

**V2-MEM-006 — Mapping RAM hệ thống 1RW + 1R (USER/SPEC).** PHẢI có một không gian địa chỉ tuyến tính 4096×32 với hai cổng logic cùng clock: P0 đọc/ghi, P1 chỉ đọc. Với bus_addr căn 4 đã qua range guard, `sys_word=bus_addr//4=bus_addr[13:2]`, miền 0…4095, lane byte=`addr[1:0]`. Không có sys_bank trong hợp đồng tích hợp, không có grant song song cho hai request dữ liệu CPU/DMA.

P0 nhận request từ arbiter CPU/DMA; P1 nhận instruction fetch CPU. DMA A-read/B-read/C-write là ba công việc logic nhưng chỉ dùng một master request/response và một P0. Nếu triển khai vật lý ghép nhiều macro, wrapper PHẢI giữ đúng dung lượng, hai cổng, latency, mask và collision contract này; không công bố thêm băng thông hay cổng ở giao diện. Chưa có macro 16 KiB được chứng minh phù hợp.

<a id="req-v2-mem-007"></a>

**V2-MEM-007 — Mã lệnh và buffer trong RAM chung (SPEC).** Firmware/linker PHẢI giữ toàn RA/RB/RC, kể cả byte làm tròn, không giao các word chứa instruction/rodata cần giữ, stack/heap sống, ISR/trap state hoặc metadata cần dùng trong job. Không hỗ trợ self-modifying code trong khi chạy. Vùng readonly A/B của DMA cũng bị khóa đối với CPU data/fetch tới success/reset như V2-MEM-005.

Hardware START kiểm range, căn chỉnh và overlap giữa A/B/C; không có thanh ghi MPU hoặc knowledge về linker để tự chứng minh chúng không đè chương trình/stack. Trách nhiệm này thuộc firmware preflight và bằng chứng map/stack §14.1, V2-SW-003. Nếu chọn buffer đè chương trình thì cấu hình có thể qua kiểm range phần cứng nhưng không phải chương trình hợp lệ theo SPEC; không quảng cáo bảo vệ executable-memory đầy đủ.

<a id="p1-r45"></a>

**Cổng lấy lệnh giữa IF và RAM fabric.** Sáu tín hiệu dưới đây là hợp đồng logic của r4.5, dùng cùng clock/reset. Chiều lấy theo phía IF. Các chân macro vật lý vẫn ở §5.3. Word P1 được **accept** khi `fetch_req_valid && fetch_req_ready` trước cạnh và reset không active.

| Tín hiệu | Chiều / width | Hành vi |
| --- | --- | --- |
| `fetch_req_valid` | IF → fabric, 1 | IF có địa chỉ cần đọc, đã dành chỗ cho response. Reset=0. |
| `fetch_req_addr` | IF → fabric, 32 | Địa chỉ byte của word căn 4. IF giữ ổn định khi đang chờ cùng request. |
| `fetch_req_ready` | fabric → IF, 1 | Reset=0. Ngoài reset, fabric nhận lookup đang offer, trừ khi **P0 store hợp lệ thực sự handshake** cùng cạnh vào chính word P1 được phép đọc. Store chỉ đang offer hoặc có grant nhưng chưa fire không hạ P1 ready. |
| `fetch_rsp_valid` | fabric → IF, 1 | Reset=0. Mỗi lookup accept tại E trả đúng một response được lấy mẫu ở E+1, kể cả lookup bị guard từ chối. Có thể nhận lookup khác đúng cạnh đang trả response cũ. |
| `fetch_rsp_data` | fabric → IF, 32 | Word little-endian khi valid và error=0. Khi valid và error=1, fabric trả 0 để quan sát xác định. IF quyết định trap từ bit lỗi của word cần dùng. |
| `fetch_rsp_error` | fabric → IF, 1 | 1 cho word ngoài range, sai căn word hoặc giao vùng khóa tại lookup. Bằng 0 khi response invalid hoặc khi đọc thành công. |

P1 không có `rsp_ready`. IF dành chỗ **trước offer** cho địa chỉ, dữ liệu và bit lỗi, kể cả khi CPU có thể stall ở chu kỳ sau. Lookup stalled không tạo response. IF chỉ tăng con trỏ phát word khi lookup được nhận. Khi redirect/flush thay luồng, IF được rút offer suy đoán cũ chưa được nhận. Nếu offer bị redirect trước handshake, giải phóng chỗ đã giữ cho offer đó tại cạnh hủy. Yêu cầu mới có thể dùng lại chỗ trống mà không đợi một response chưa từng được tạo. Nếu lookup cũ đã handshake, fabric vẫn trả đúng một lần và IF loại response lỗi thời. Khi redirect trùng một handshake, tag thuộc đúng địa chỉ/luồng thực sự handshake trước cạnh. IF chỉ cấp token cho luồng đích nếu chính địa chỉ/tag đích đã được nhận. Reset chung hủy cả response đang bay. Khi có back-to-back, response ở một cạnh thuộc địa chỉ đã accept ở cạnh trước.

**Phân xử cùng word.** Xét các request dữ liệu sau guard quyền, range, direction, byte enables và sau khi arbiter P0 đã chọn owner. Khi một CPU store hợp lệ thực sự được P0 accept và một lookup P1 hợp lệ cần **cùng word**, P0 ghi đúng một lần theo byte mask, trả OK theo latency P0. Fabric hạ `fetch_req_ready` và giữ CE của P1 bằng 0 ở cạnh đó. IF thử lại đúng địa chỉ nếu lookup còn thuộc luồng hiện tại. Store hợp lệ không được sinh `mcause=7` chỉ do prefetch. Lỗi alignment/range/ownership thật của store vẫn sinh `mcause=7`. CPU load vi phạm quyền vẫn sinh `mcause=5`.

| Sự kiện tại cạnh | P0 | P1 |
| --- | --- | --- |
| E0, CPU store hợp lệ thực sự handshake trên P0 và fetch hợp lệ cùng word W | Accept store và commit đúng một lần trước response OK | ready=0, CE=0, không accept W và không lập response cho W |
| E1, cùng lookup W vẫn cần, không reset/redirect/đổi khóa | Master thu response OK. Dưới E2, cùng CPU không phát store kế ở E1. | Accept W, CE=1. Đọc word sau store, giữ cả byte không nằm trong mask. |
| E2 | CPU có thể phát giao dịch kế | Lấy mẫu response đúng W với valid=1, error=0. |

Ví dụ, word ban đầu là `0x44332211`. SB ghi `0xAA` ở byte 1 dùng mask 0010. Fetch phát lại phải trả `0x4433AA11`. Nếu SH ghi `0xBEEF` ở byte 2 trên word ban đầu, mask 1100 cho `0xBEEF2211`. Đối với SW, cả bốn byte đều bằng word vừa ghi.

Hai access read/read cùng word hoặc đọc/ghi khác word dùng được đồng thời nếu đủ credit. Store bị guard từ chối không dùng array và không chặn fetch hợp lệ. Fetch bị guard từ chối được accept để trả error mà không bật CE và không cản P0. Trong job hợp lệ, DMA chỉ ghi C đã khóa, do đó P1 hợp lệ không thể va chạm vật lý cùng word với DMA write. Nếu cùng tra một word C đang khóa, DMA có thể ghi còn P1 nhận response error. P0 arbitration và các guard-error giữ các quyền cũ. Cận phát lại ở E1 áp dụng cho baseline E2 với request còn sống và quyền không đổi.

**Lệnh nào sử dụng lỗi.** FIFO và đường bypass IF phải giữ địa chỉ, bit lỗi và tính còn hiệu lực của mỗi word. Một lỗi của word thứ nhất được xử lý ở PC đó mà không cần đọc thêm word để đoán độ dài. Khi word thứ nhất hợp lệ, dùng halfword ở vị trí PC để phân loại độ dài theo ISA đã hỗ trợ. Trình tự cần thỏa các hàng sau.

| Lệnh đang xét | Word bắt buộc | Hiệu ứng khi đến lượt lệnh, đúng luồng |
| --- | --- | --- |
| PC căn 2, word đầu bị guard từ chối | Word chứa PC | Một trap `mcause=2`, `mepc=PC`. |
| Lệnh nén hợp lệ 16 bit | Chỉ word chứa PC | Bỏ qua lỗi của word đọc trước chưa dùng. Lệnh nén mã hóa illegal đi đường illegal của decoder. |
| Lệnh 32 bit, PC[1]=0 | Word chứa PC | Dùng toàn bộ 32 bit của word hợp lệ. |
| Lệnh 32 bit, PC[1]=1 | Hai word liên tiếp, kể cả word thứ hai ở ranh giới RAM/vùng khóa | Chỉ ghép hai halfword khi cả hai word hợp lệ. Nếu word thứ hai lỗi, chốt một trap tại **PC gốc**, không phát sinh store, write-back hoặc redirect từ lệnh lỗi. |
| Word của đường dự đoán đã bị hủy | Không dùng cho lệnh đang thực thi | Có thể nhận response để trả chỗ đã reserve. Không phát trap, commit hay chuyển điều khiển do word cũ. |

Khi nhận START hoặc `job_complete` làm đổi bản đồ khóa, các lookup của cùng cạnh xét quyền trước cạnh. Trước khi cho lệnh trẻ sử dụng word sau khi quyền đã đổi, IF phải hủy/đánh giá lại các word suy đoán bị ảnh hưởng, kể cả entry FIFO, response đang bay và word lỗi chưa tiêu thụ. Thực hiện lại lookup dưới quyền mới nếu còn cần. Reset loại mọi tag/valid và lệnh suy đoán cũ. Có thể dùng generation/tag hoặc invalidation tương đương để không nhận nhầm response của luồng cũ cho PC mới. Mỗi trap chỉ lấy tại lệnh còn sống theo thứ tự commit. Trap cập nhật CSR và chuyển tới handler theo đường exception; bản thân opcode lỗi không được retire, ghi GPR/CSR đích hoặc phát load/store/MMIO. Các fetch sai luồng hoặc lỗi của lệnh trẻ bị flush do trap cũ không tạo thêm exception. Giữ chẩn đoán của fetch riêng với IRQ_ERROR/ERR_CODE của DMA.

Hai ELF lịch sử tại PC `0x41C` đã chạy được khi padding là 0 và 16 B. Phép quét khác trên SoC cũ có 2/160 layout trong đó store vào biến bị `mcause=7`. Một witness dùng `sw` ở `0x0100`, `ret` ở `0x0104`, biến tại `0x010C`, giá trị định ghi 42. R4.5 yêu cầu store retire đúng một lần và biến nhận 42. Firmware hợp lệ có thể đặt dữ liệu ghi được sát .text theo alignment và lifetime. Padding do linker lựa chọn không phải điều kiện để được bảo vệ khỏi collision. [Đối chứng ELF cũ](evidence/8b37043/guard-control.zip) · [Kết quả quét layout](evidence/DA20261-r44-bang-chung-phan-bien.zip)

<a id="s5"></a>

## 5. Các giao diện và timing

### 5.1. Clock, reset, IRQ và APB

<a id="req-v2-if-001"></a>

**V2-IF-001 — Profile APB (SPEC).** PHẢI dùng giao thức APB4, address/data hệ thống 32-bit, strobe 4-bit; slave nhận offset 12-bit sau decoder. Các chân tùy chọn PPROT không có ở hai đầu baseline; không có phân quyền theo PPROT. Nếu một wrapper tích hợp bắt buộc chân này, buộc `3'b000` và không dùng nó để cấp thêm quyền. Không có PWAKEUP, PNSE, user hay parity signals. Không gọi bridge MCU là APB5 chỉ vì tham khảo Issue E.

Trong bảng, I/O tính từ subsystem register/DMA, mọi tín hiệu thuộc domain `clk`; `PCLK=clk`, `PRESETn=rst_n`. `—` ở data idle nghĩa không được tiêu thụ, implementation có thể giữ giá trị cũ. Các output valid/enable vẫn có giá trị bắt buộc.

| Tín hiệu | Hướng | Bit | Reset / idle | Ý nghĩa |
| --- | --- | ---: | --- | --- |
| `clk` | I | 1 | Tiếp tục chạy | Cạnh lên duy nhất cho baseline |
| `rst_n` | I | 1 | 0 active | Reset chung, xem §13 |
| `irq_gemm` | O | 1 | 0 | OR của pending đã enable; nối `i_ext_irq` MCU |
| `PADDR` | I | 12 | Master đưa 0 khi reset | Offset byte; không phải base tuyệt đối |
| `PSEL`, `PENABLE` | I | 1 mỗi | 0 | SETUP/ACCESS của slave này |
| `PWRITE` | I | 1 | 0 | 1 ghi, 0 đọc |
| `PWDATA` | I | 32 | 0 khi master reset | Dữ liệu ghi |
| `PSTRB` | I | 4 | 0 | Mỗi bit chọn byte; read bắt buộc 0 |
| `PREADY` | O | 1 | 0 reset; 1 ngoài reset | Slave không chèn wait state |
| `PRDATA` | O | 32 | 0 reset/không select/lỗi/write | Giá trị đọc trước cạnh ACCESS cuối |
| `PSLVERR` | O | 1 | 0 ngoài ACCESS hoàn tất | Lỗi truy cập/command được nêu ở §6 |

Các cổng MCU `o_apb_paddr[31:0]`, `o_apb_pwrite`, `o_apb_pstrb[3:0]`, `o_apb_psel`, `o_apb_penable`, `o_apb_pwdata[31:0]` nối qua decoder; các input `i_apb_prdata[31:0]`, `i_apb_pready`, `i_apb_pslverr` nhận từ return mux. Không đổi width của bridge cũ.

<a id="req-v2-if-002"></a>

**V2-IF-002 — Cạnh APB và lỗi (SPEC).** Slave PHẢI thực hiện side effect thông thường đúng tại `apb_ok`, không tại SETUP. Ngoại lệ có chủ ý: START đủ điều kiện nhưng cấu hình sai chốt diagnostic/IRQ tại `apb_fire && PSLVERR`, không khởi động job (§6). Read trả mẫu trước cạnh; một completion nội bộ cùng cạnh chỉ thấy ở lần đọc sau. APB write lỗi không cập nhật staging hay thực hiện lệnh; ngoài ngoại lệ diagnostic vừa nêu, không đổi trạng thái slave. PRDATA lỗi bằng 0.

| Cạnh | Tín hiệu trước cạnh | Sự kiện |
| --- | --- | --- |
| E0 | PSEL=1, PENABLE=0, address/control/data ổn định | SETUP; không side effect |
| E1 | PSEL=1, PENABLE=1, PREADY=1 | Hoàn tất đúng một transfer; effect sau E1 nếu hợp lệ |
| E2 | PENABLE=0; PSEL có thể 0 hoặc SETUP tiếp | Không được lặp effect của E1 |

Master PHẢI giữ PADDR/PWRITE/PWDATA/PSTRB/PSEL/PENABLE trong ACCESS nếu một target khác giữ PREADY=0. Baseline slave GEMM luôn ready ngoài reset, nên không có ca stall APB hợp lệ do slave này tự tạo. Bridge MCU đi IDLE sau ACCESS; hai pha APB không phải cam kết một instruction MMIO chỉ tốn hai CPU chu kỳ. Các ví dụ stall hợp lệ của DMA/native ở dưới.

### 5.2. Cổng request/response RAM dữ liệu

<a id="req-v2-if-003"></a>

**V2-IF-003 — Tín hiệu memory (SPEC).** DMA dùng prefix `d_`; CPU adapter dùng `c_` với cùng widths/semantics. Hướng bảng tính từ master tương ứng; domain `clk`.

| Tín hiệu (`d_`, tương tự `c_`) | Hướng | Bit | Reset / idle | Hợp đồng |
| --- | --- | ---: | --- | --- |
| `d_req_valid` | O | 1 | 0 | Request đang offer |
| `d_req_ready` | I | 1 | 0 reset | Arbiter chọn request tại cạnh |
| `d_req_addr` | O | 32 | — | Địa chỉ byte tuyệt đối, căn 4 |
| `d_req_write` | O | 1 | — | 0 read, 1 write |
| `d_req_wdata` | O | 32 | — | Little-endian word; read đưa 0 |
| `d_req_wstrb` | O | 4 | 0 idle/read | DMA write luôn 0xF; CPU theo byte store hợp lệ |
| `d_rsp_valid` | I | 1 | 0 | Có response cho request đã accepted |
| `d_rsp_ready` | O | 1 | 0 reset; 1 ngoài reset | Thu response độc lập native stall, kể cả trạng thái lỗi |
| `d_rsp_rdata` | I | 32 | —; 0 cho write/error | Read word; chỉ dùng nếu không error |
| `d_rsp_error` | I | 1 | 0 khi invalid | 1: giao dịch thất bại |

<a id="req-v2-if-004"></a>

**V2-IF-004 — Outstanding, hold và response (SPEC).** Mỗi master CPU/DMA PHẢI có tối đa một request outstanding. P0 có một response slot chung cho giao dịch SRAM, tối đa một giao dịch SRAM chưa thu response; thêm một guard-error response slot riêng mỗi master, tổng không quá hai outstanding trong fabric. P1 fetch độc lập, không thuộc hai cổng request/response dữ liệu. Mỗi cạnh tối đa một request được đưa vào P0; hai request khác địa chỉ vẫn phải phân xử. Guard-error có thể được accepted bằng slot riêng cùng cạnh master kia access P0 vì không dùng array.

Không ID, burst, reorder hoặc retry. Owner và loại/tag giao dịch được chốt tại acceptance. Valid/payload giữ từ offer tới handshake/reset chung, kể cả timeout/lỗi. Master không phát request mới ngay cạnh thu response của chính nó: accepted E0, response thu E1 thì offer mới sớm nhất E2. Master kia có thể được accepted vào P0 tại E1.

Server trả đúng một response mỗi accepted read/write. Accepted E0 tạo kết quả trong chu kỳ E0 → E1, response lấy mẫu E1, latency logic1. Write OK chỉ trả sau khi write đã commit; không yêu cầu macro vật lý ghi ngay posedge E0. Guard-error không access array, rdata 0, cùng latency; không được vừa ghi vừa báo error cho cùng giao dịch. c_rsp_ready=d_rsp_ready=1 ngoài reset là ENV baseline.

P0 giữ owner/valid/error và read data đến response handshake. Khi response cũ được consume, P0 có thể nhận master khác ngay cạnh đó. `c_rsp_ready` và `d_rsp_ready` là hai input logic độc lập của fabric. Trong SoC `base`, hai master buộc ready=1 ngoài reset. Phép kiểm độc lập có thể hạ ready: P0 phải giữ valid/payload/owner, chỉ dùng lại slot tại cạnh consume, không ghi đè dout; guard-error của từng master cũng giữ đến handshake. Việc trì hoãn response từ server để thử watchdog là một ca chèn lỗi riêng. Nếu một master có hai nguồn response cùng valid thì báo INTERNAL theo §12 trong ngữ cảnh DMA liên quan. P1 thuộc kênh fetch riêng.

| Cạnh | CPU data / DMA | Instruction P1 và kết quả |
| --- | --- | --- |
| E0 | Cả hai offer hợp lệ, turn CPU | CPU accepted P0; DMA giữ; P1 có thể fetch độc lập |
| E1 | CPU thu response; DMA vẫn offer | DMA accepted P0; P1 fetch nếu CPU cho phép |
| E2 | DMA thu response; CPU có thể offer lại | CPU có thể accepted; mỗi response đúng owner |
| E3 | CPU thu response | Không response tự phát hoặc store lặp |

<a id="req-v2-if-005"></a>

**V2-IF-005 — CPU adapter và kích thước truy cập (SPEC).** Adapter PHẢI nhận đúng một load/store từ instruction hợp lệ tại MEM/WB, căn địa chỉ bus xuống word 32, giữ byte offset/size/sign để dùng `load_align`. Byte không cần căn; halfword cần căn 2; word cần căn 4. Truy cập CPU misaligned hoặc size reserved trả bus error trước SRAM, không tự chia hai word. Không suy decoder cũ đã có kiểm này. `c_req_wstrb=0` cho read; write CPU dùng mask tương ứng size/offset và wdata đã được `st_align` dịch. Zero-mask write từ cổng kiểm chứng bị trả error; CPU hợp lệ không sinh nó.

Adapter kéo `w_dmem_ready_mux=0` từ khi instruction load/store RAM hệ thống cần xử lý tới response; `i_dmem_ready` của hazard giữ PC, IF/ID, EX/MEM, ngăn write-back. Issued latch chặn việc `w_dmem_we` giữ nhiều chu kỳ phát lặp store. Khi response được nhận, trả data/error, cho retirement hoặc trap một lần; instruction kế tiếp mới có thể phát request. IRQ đến lúc chờ không hủy request; lỗi đồng bộ khác của instruction phải xác định trước offer hoặc đợi nợ bus hoàn tất. Không cho flush xóa issued latch khi còn request ngoài reset chung. Đường phát SRAM từ ID/EX của source PHẢI được vô hiệu hóa cho toàn RAM mở rộng; request MEM/WB đã capture không được gate bằng chính stall PC do nó tạo ra, để không tạo vòng chờ grant. Giữ thứ tự retirement giữa RAM chung và MMIO; không thêm store buffer, speculation hoặc bypass thứ tự.

Ở biên CPU–APB, kiểm alignment theo size/địa chỉ gốc trước khi căn `PADDR[1:0]=0`. SB ở offset 1 và SH ở offset 2 giữ đúng byte lane. SW lệch gây store access fault (`mcause=7`) trước mọi side effect. LB/LBU và LH/LHU hợp lệ tạo **một APB word read** với PSTRB=0. CPU chọn đúng lane rồi sign-extend hoặc zero-extend theo instruction. Side effect xảy ra một lần tại ACCESS thành công của **word** đã căn. Vì vậy LBU tại PERF_LO+1 hoặc LH tại PERF_LO+2 đều chốt đầy đủ snapshot 64 bit, và HI kế tiếp đọc được. LH lệch ở offset lẻ gây `mcause=5` trước APB, không thay snapshot. Các quy tắc lỗi RO/WO/reserved và HI-invalid áp dụng như word access. [Patch lịch sử](mcu/integration.patch) · [Ca subword thực trên MCU](evidence/DA20261-r44-bang-chung-phan-bien.zip)

Các điểm nối phía CPU dưới đây là tín hiệu source hiện có hoặc net tích hợp được nêu ở trên, không phải thanh ghi MMIO; domain đều là clk. “Reset vô hiệu” nghĩa pipeline valid đã clear nên không có instruction retirement, không ép một giá trị combinational khác source nếu không cần.

| Điểm nối | Hướng / bit / reset-idle | Hành vi mục tiêu |
| --- | --- | --- |
| `w_dmem_ready_mux` → hazard.`i_dmem_ready` | Vào hazard, 1; reset vô hiệu, idle 1 | 0 trong memory wait, 1 tại completion/không request; chọn đúng RAM chung/APB; SRAM không còn ready cố định 1 |
| hazard.`o_stall_pc`, `o_stall_if_id`, `o_stall_ex_mem` | Ra hazard, 1 mỗi; idle 0 | Giữ pipeline theo source khi memory busy; không phát lặp instruction |
| hazard.`o_wb_en` → MEM/WB.`i_wb_en` | Ra hazard/vào stage, 1; reset vô hiệu, idle 1 | 0 trong wait hoặc exception; write-back đúng một lần |
| `w_dmem_rdata_mux` → MEM/WB.`i_dmem_rdata` | Vào stage, 32; reset/idle không dùng | Chọn dữ liệu của transaction hiện tại, giữ tới retirement |
| `w_mem_bus_error` → CSR.`i_bus_error` | Vào CSR, 1; reset/idle 0 | Lỗi completion hoặc guard CPU, tương ứng instruction đang giữ; không pulse trước response khi còn nợ bus |
| `w_dmem_we` | Ra MEM/WB, 4; idle 0 | Mask store đã align; adapter lấy một lần, không coi mask giữ cao là nhiều request |
| MCU.`i_ext_irq` | Vào MCU, 1; reset/idle 0 | Mức irq_gemm, đi qua 2 FF nguồn |
| MCU.`i_timer_irq` | Vào MCU, 1; buộc 0 baseline | Không tự thêm timer peripheral hoặc dùng IRQ timer cho DMA |

### 5.3. SRAM logic

<a id="req-v2-if-006"></a>

**V2-IF-006 — Hợp đồng SRAM logic (USER/SPEC).** IP PHẢI dùng một array 128×32, một cổng 1RW. RAM hệ thống 4096×32 có P0=1RW và P1=1R; không tráo hai loại giao diện.

| Chân logic | SRAM IP, một cổng | RAM hệ thống P0/P1 | Reset/idle |
| --- | --- | --- | --- |
| ce, we | I, 1 mỗi; we 0 đọc, we 1 ghi | P0 ce/we; P1 ce, chỉ đọc | ce=0; we=0 |
| addr | I, 7; word 0…127 | I, 12 mỗi cổng; word 0…4095 | Bỏ qua khi ce 0 |
| din, dout | I/O32 | P0 I/O32; P1 chỉ dout32 | Không giả dout zero sau reset |
| wmask | I, 4; mỗi bit một byte | P0 I, 4; không mask P1 | 0 idle/read |
| clk,rst_n wrapper | I, 1 mỗi | Clock/reset chung | Gate ce, clear validity/tag, không xóa array |

Địa chỉ byte được kiểm đầy đủ trước cắt addr 7/addr 12. Read accepted E0 cho dữ liệu ổn định trước cạnh E1; consumer nhận ở E1. Một read có thể được issue mỗi chu kỳ nếu destination đã reserve; không áp dụng khoảng nghỉ DMA ở §5.2 cho reader SRAM nội bộ. Write giữ dout cũ, không tạo read response. Mask bit 0 chọn byte thấp; zero-mask write không đổi array và không được producer hợp lệ phát.

Binding IP tới `sram22_128x32m4w8`: clk=clk, rstb=rst_n, ce/we/wmask/addr/din/dout cùng cực tính/width bảng trên; ce/we active-high, rstb active-low. Model SRAM22 cập nhật ở posedge bằng nonblocking assignment; đọc E0 lấy ở E1. rstb chỉ vô hiệu access trong model, không xóa mem/dout. Wrapper phải reset pending-tag/valid; không thêm register làm latency thành 2 mà vẫn báo 1.

Mux cổng IP chọn duy nhất LOADER hoặc READER theo §7.3. Không có port 1 IP; nếu logic yêu cầu write và read cùng cạnh, không phát cả hai: trạng thái hợp lệ đã loại trừ trường hợp đó, invariant vi phạm báo native code 3. Pending read tag chứa word 7, p4/c2/kbase5 và thông tin fan-out/have; destination cố định là slab duy nhất.

RAM hệ thống giữ P0/P1 và collision contract V2-MEM-007. Với wrapper OpenRAM nguồn, csb0/csb1 active-low, web0 active-low, addr 12, wmask0[3:0], din0/dout0/dout1[31:0], clk0=clk1=clk; không nối cực tính này trực tiếp sang ce/we của SRAM22. Model RAM 512×32 nguồn cập nhật negedge sau chốt posedge; latency quan sát vẫn 1. Chưa chứng minh binding vật lý RAM 16 KiB/timing 12 ns; tham số delay model không phải timing silicon. Hợp đồng chân P1 trong V2-MEM-007 nằm giữa IF và fabric. Sáu tín hiệu handshake/response đi qua wrapper, không được đấu `fetch_req_valid` thẳng vào CE khi guard/replay đang chặn.

### 5.4. Native GEMM

<a id="req-v2-if-007"></a>

**V2-IF-007 — Cổng native mục tiêu (SPEC).** Tập cổng chức năng PHẢI như sau; hướng tính từ GEMM, cùng `clk/rst_n`. Đây là **native stream riêng**, không tuyên bố AXI-Stream compliant. Data/metadata chỉ có ý nghĩa khi valid, trừ yêu cầu giữ khi stall.

| Tín hiệu | Hướng | Bit | Reset / idle | Ý nghĩa |
| --- | --- | ---: | --- | --- |
| `clk`, `rst_n` | I | 1 mỗi | §13 | Clock/reset chung |
| `cmd_valid`, `cmd_ready` | I / O | 1 mỗi | 0 / 0 trong reset. Ngoài reset, ready=1 ở IDLE, kể cả khi đang báo lỗi dimension | Nhận đúng một command tại mỗi `cmd_fire` |
| `cmd_m`, `cmd_n`, `cmd_k` | I | 16 mỗi | — | Ba số nguyên không dấu, lấy mẫu đủ 16 bit tại `cmd_fire`. Đường DMA đã kiểm đủ 32 bit ở admission |
| `in_valid`, `in_ready` | I / O | 1 mỗi | 0 / 0 reset | Nhận beat A/B tại in_fire |
| `in_data`, `in_keep`, `in_last` | I | 32 / 4 / 1 | — / 0 / 0 khi invalid | Layout ở §7 |
| `out_valid`, `out_ready` | O / I | 1 mỗi | 0 / 0 reset | Thu beat C tại out_fire |
| `out_data`, `out_keep`, `out_last` | O | 32 / 4 / 1 | — / — / — khi invalid | C panel-major; last cuối job |
| `busy` | O | 1 | 0 | Job native đang thực thi, không phải STATUS.BUSY hệ thống |
| `done` | O | 1 | 0 | Xung sau handshake cuối C, timing dưới đây |
| `error`, `error_code` | O | 1 / 4 | 0 / 0 | Code 0=none, 1=dimension, 2=frame keep/last, 3=internal; 4…15 reserved |

Các chân chẩn đoán `stat_sel[3:0]` vào và `stat_data[63:0]` ra của top v1, nếu giữ để bind source, PHẢI tie `stat_sel=0`, bỏ `stat_data` ở wrapper v2; không phải API counter v2, không được lấy chúng thay counter DMA. Tập cổng chức năng không yêu cầu bus selector này. Không có panel-done hoặc địa chỉ RAM ở native.

<a id="req-v2-if-008"></a>

**V2-IF-008 — Handshake và timing native (SPEC).** Bên phát PHẢI giữ valid và toàn bộ payload khi stalled; handshake mới tăng chỉ số. Core không đợi `in_valid` mới nâng `in_ready` trong pha có thể nhận, để DMA có thể bắt đầu đọc RAM theo cửa sổ nhận. FIFO input admission chặn đúng cuối frame dù loader còn dữ liệu chờ commit. Native không đặt watchdog riêng khi host thiếu input hoặc sink stall.

| Cạnh | Trước cạnh | Hiệu ứng sau cạnh |
| --- | --- | --- |
| E0 | in_valid=1, in_ready=0 | Beat giữ nguyên |
| E1 | in_valid=1, in_ready=0 | Không tăng accepted count |
| E2 | in_valid=1, in_ready=1 | Nhận đúng một beat; loader có thể commit sau đó |
| t | `out_fire` của phần tử C cuối job, đúng count/keep/last | Core đặt `busy=0, done=1, cmd_ready=0`. Controller mở cửa sổ lấy mẫu `done` cho đúng một cạnh |
| t+1 | `done=1`, `cmd_ready=0` | Controller chốt `native_done_seen` cho job còn hoạt động trước cạnh. Fatal cùng cạnh vẫn chặn commit/completion. Core hạ `done` và nâng `cmd_ready` sau cạnh |
| t+2 | `done=0`, `cmd_ready=1` | Sớm nhất có thể nhận command native mới ở cổng trực tiếp. Hệ thống chỉ có thể báo success nếu thỏa mọi điều kiện §11, kể cả ACK ghi C cuối |

Tại cổng trực tiếp, command sai một trong các miền M/N/K của V2-MATH-002 vẫn handshake ở IDLE. Sau cạnh, core báo `error=1, error_code=1`, giữ `busy=done=out_valid=in_ready=0` và cho `cmd_ready=1`. Command sai kế tiếp vẫn báo code 1. Ngay `cmd_fire` hợp lệ kế tiếp, core xóa `error/error_code`, bắt đầu job theo kích thước mới ngay cả khi producer giữ `cmd_valid=1` liên tiếp. Khi nhận đủ operand và sink có ready, core phải trả đủ C và đúng một xung done cho command mới trong cùng lần boot. Mã 2 (sai frame) và 3 (lỗi nội bộ) là fatal của chính core. Core hủy stream đang chạy, hạ `in_ready/out_valid/cmd_ready`, giữ `error=1` và mã lỗi đầu tới reset chung. Nếu kích hoạt đồng thời cả hai detector ở cùng cạnh đầu tiên, core chốt code 3 cho lỗi nội bộ. Các command đi qua APB đều đã qua preflight. Khi job hệ thống đã được nhận, một lỗi native thỏa điều kiện ở §12.1 là một ứng viên fatal.

Với lỗi do DMA hoặc hệ thống, command và beat input đã hiện với `valid=1` mà chưa fire phải giữ valid cùng payload. Chỉ handshake, reset chung hoặc việc chính core hủy stream đang chạy vì native fatal theo quy tắc trên mới kết thúc nghĩa vụ tương ứng. Ở cạnh lỗi, lấy mẫu cả handshake đã hiện trên chân. Sau cạnh, giữ offer còn treo, cấm tạo RAM request, command hoặc input beat mới. Một `cmd_fire` muộn chỉ kết thúc command đã treo trong controller. DMA vẫn ở trạng thái fatal và giữ khóa.

![Hình 5. Timing SRAM Dot4 và hoàn tất hệ thống](spec/figures/07_Timing.png)

**Hình 5 — Timing minh họa.** (a) SRAM read E0/consume E1; (b) Dot4 issue E0/commit E2; (c) native done khác JOB_DONE, fatal cùng cạnh chặn completion. Các trace là lịch minh họa hợp đồng, không phải log RTL. [Xem vector](spec/figures/07_Timing.svg).

### 5.5. Giao tiếp giữa bảy nhóm chức năng

<a id="req-v2-if-009"></a>

**V2-IF-009 — Internal handshakes và tags (SPEC).** Các kênh logic dưới đây PHẢI giữ width, ownership, sự kiện và timing dù RTL đổi tên/module. Cùng clk/rst_n; valid/ready/enable reset 0. Producer giữ valid/payload khi stall, trừ reset/native fatal hủy pipeline. Khi có credit, ready không chờ valid.

| Kênh/hướng | Payload(bit) | Credit/sự kiện |
| --- | --- | --- |
| Chunk descriptor controller → loader | valid/ready 1; p4, c2, rm4, rn4, rk6 | SRAM chunk FREE, C panel đúng chủ; reserve trước A đầu |
| Input FIFO → loader | valid/ready 1; data 32, keep 4, last 1 | Đúng pha LOAD_A/LOAD_B; pop một write |
| Loader → controller | a_written1,b_written1; descriptor snapshot | Chỉ lên sau write cuối đã commit, FIFO frame rỗng |
| Gather descriptor controller → reader | valid/ready 1; p4, c2, kbase5 | A/B cùng descriptor VALID, slab FREE |
| Reader → Dot4 | valid/ready 1; A 64, B 64; tag p4, c2, kbase5, context 4 | Slab READY/ISSUING, context live và không pending |
| Dot4 → accumulator | valid/ready 1; result 72; tag như trên | Bốn signed 18; commit đúng một lần; latency không stall 2 chu kỳ |
| Accumulator → packer | panel_ready1; p4, rm4, rn4; một read-index 6 và data 32 | K cuối/pipeline rỗng; packer đọc một C/beat |
| Packer → output FIFO | valid/ready 1; data 32, keep 4, last 1 | q tăng tại push; FIFO không empty-bypass |
| Controller → native status | busy 1, done 1, error 1, error_code 4 | Code 1 cho dimension sai được xóa khi nhận lệnh hợp lệ kế tiếp. Native fatal 2/3 giữ tới reset. Timing ở §5.4. |

`p<16; c=0…3; kbase∈{0,4,…,28}; context=0…15`. rm/rn1…8, rk1…32; c2 là **chỉ số hợp lệ**, còn counter cần chứa Q=4 hoặc giá trị “đã hết” phải dùng 3 bit/flag riêng. Tương tự count input 0…64 và C count 0…64 cần 7 bit dù địa chỉ/q hợp lệ chỉ 6 bit. out_count/out_budget toàn job cần 11 bit chứa 1024; cursor panel phải chứa 16 bằng 5 bit hoặc cờ exhausted riêng, không wrap p4 về 0 sau panel cuối. Job epoch dùng validity fence clear trên command/reset/fatal; không cần bộ đếm epoch ABI.

Bundle cho context(cm, cn), id=4*cm + cn: A lane 4*i + kk, i0…1, kk0…3. B lane 2*kk + j, j0…1. Như vậy A 64 có 8 byte, B 64 có 8 byte. Metadata bất hợp miền là lỗi invariant, không truncate. SRAM không có ready; reader phải reserve đích/tag trước ce.

### 5.6. Cách đọc payload, tag và các nhóm dây trên sơ đồ

| Viết tắt trong hợp đồng | Trường đầy đủ | Miền giá trị |
| --- | --- | --- |
| p4 | p[3:0], chỉ số panel | 0…15; cursor exhausted cần thêm bit/flag |
| c2 | c[1:0], chỉ số chunk | 0…3; count tới Q=4 cần biểu diễn riêng |
| kbase5 | kbase[4:0], vị trí K4 trong chunk | 0,4,…,28 |
| context4 | context[3:0] | 4*cm+cn, 0…15 |
| A64/B64 | A[63:0], B[63:0] | Mỗi bundle chứa tám byte signed INT8 |
| result72 | Bốn lane result[17:0] có dấu | 4×18 bit; thứ tự lane 2*i+j |
| tag15 | p4+c2+kbase5+context4 | Metadata của một issue, không phải dữ liệu số học |

Hình 2 và Hình 9–16 vẽ từng tín hiệu riêng: CPU/DMA giữ tên c_*/d_* ở §5.2, APB theo §5.1, native theo §5.4. Một bus dữ liệu nhiều bit vẫn là một dây có width; các tín hiệu valid, ready, data, keep, last luôn tách riêng. Các hình chức năng 3/6/7 bổ trợ cách hoạt động; bản đấu nối chi tiết nằm ở §5.7. Tên nội bộ chưa có trong tập cổng SPEC được đánh dấu LOGICAL trong danh mục tín hiệu; đó là cách biểu diễn trường/event đã mô tả, không chốt tên hoặc storage RTL mới.

### 5.7. Sơ đồ đấu nối từng chân

Hình 9–16 và danh mục tín hiệu bên dưới lưu hình vẽ r4.3. Hình 2, 10, 13, 14 chưa vẽ handshake/replay/error mới của P1. Khi đấu nối r4.5, dùng bảng sáu tín hiệu và bảng E0/E1/E2 ở [V2-MEM-007](#p1-r45). Với FAULT_DRAIN/HALT và ERR_INFO, dùng bảng trong [§12](#loi-r45). Các hình vẫn mô tả đường APB, native và port macro ở revision ghi trên hình.

Đọc bản vector hoặc draw.io ở mức zoom phù hợp. Không thu poster toàn hệ vào một trang A4 rồi dùng cỡ chữ đó để đọc tên chân. [Danh mục từng tín hiệu và nguồn–đích](spec/DANH-MUC-TIN-HIEU.md) có thể tra bằng tìm kiếm văn bản.

#### 5.7.1. APB4 — từng chân từ CPU qua decoder tới register slave và return mux

![Hình 9. APB4 — từng chân từ CPU qua decoder tới register slave và return mux](spec/figures/09_APB-Pin.png)

**Hình 9.** Đủ 11 chân profile APB4 khi tính PCLK/PRESETn. Địa chỉ master 32 bit được kiểm đầy đủ trước khi đưa offset 12 bit vào slave. PRDATA, PREADY và PSLVERR có ba đường trả riêng qua return mux; default-error có đường chọn và phản hồi riêng. [Mở SVG](spec/figures/09_APB-Pin.svg).

#### 5.7.2. RAM hệ thống — CPU, DMA, P0/P1 và từng chân macro wrapper

![Hình 10. RAM hệ thống — CPU, DMA, P0/P1 và từng chân macro wrapper](spec/figures/10_RAM-Pin.png)

**Hình 10 (r4.3).** Hai cổng c_ và d_ có request và response riêng. `req_ready` và `rsp_ready` đi ngược chiều producer tương ứng. R4.5 bổ sung giao diện fetch và điều kiện CE khi cùng word ở [bảng P1](#p1-r45). [Mở SVG lưu trữ](spec/figures/10_RAM-Pin.svg).

#### 5.7.3. Native GEMM 3.0 — command, operand, result và status tách từng tín hiệu

![Hình 11. Native GEMM 3.0 — command, operand, result và status tách từng tín hiệu](spec/figures/11_Native-Pin.png)

**Hình 11.** Đủ 21 chân chức năng của GEMM, bao gồm clk/rst_n. cmd_m/n/k đều 16 bit. Data 32, keep 4, last 1, valid và ready tách riêng cho cả input/output. busy/done/error/error_code trả về job controller; native done không thay thế JOB_DONE. [Mở SVG](spec/figures/11_Native-Pin.svg).

#### 5.7.4. Clock, reset và IRQ — nguồn, fan-out, đồng bộ và chân buộc hằng

![Hình 12. Clock, reset và IRQ — nguồn, fan-out, đồng bộ và chân buộc hằng](spec/figures/12_Clock-Reset-IRQ.png)

**Hình 12.** Nguồn clk đi trực tiếp tới distribution; không đi xuyên qua FF reset như một clock mới. sys_rst_n vào reset synchronizer hai FF để sinh rst_n chung. irq_gemm đi vào i_ext_irq của MCU rồi qua synchronizer; timer IRQ buộc 0. Các symbol clk/rst_n trên các trang là cùng net toàn hệ. [Mở SVG](spec/figures/12_Clock-Reset-IRQ.svg).

#### 5.7.5. CPU adapter — MEM/WB, return mux, hazard, CSR và ownership

![Hình 13. CPU adapter — MEM/WB, return mux, hazard, CSR và ownership](spec/figures/13_CPU-Adapter.png)

**Hình 13.** Các điểm nối MEM/WB, return path, hazard và CSR thể hiện riêng. Tên source có thể tra core_top.v; access_size/load_signed là alias logic của việc decode instruction, không tuyên bố source có port đúng tên này. Stall PC/IF_ID/EX_MEM và wb_en đi về pipeline, không đi vào DMA. [Mở SVG](spec/figures/13_CPU-Adapter.svg). Bảng P1 r4.5 bổ sung đường response-error, reserve và hủy word suy đoán trước decoder/CSR.

#### 5.7.6. Memory macros — P0/P1 OpenRAM và SRAM22 một cổng

![Hình 14. Memory macros — P0/P1 OpenRAM và SRAM22 một cổng](spec/figures/14_Macro-Pin.png)

**Hình 14.** OpenRAM dùng csb0/csb1/web0 active-low, khác ce/we active-high của SRAM22. RAM hệ thống 16 KiB là mục tiêu binding, không phải macro 16 KiB đã được chứng minh. SRAM22 có đủ clk/rstb/ce/we/addr7/din32/wmask4/dout32; array không bị xóa bởi reset. [Mở SVG](spec/figures/14_Macro-Pin.svg).

#### 5.7.7. GEMM nội bộ — descriptor, FIFO, slab, tag và C pack tách từng field

![Hình 15. GEMM nội bộ — descriptor, FIFO, slab, tag và C pack tách từng field](spec/figures/15_Core-Pin.png)

**Hình 15.** Các trường chunk/gather/issue/result được tách riêng; ready quay về producer. Tách cả p, c, kbase và context khỏi payload A/B/result. Giao tiếp đọc C gồm read-index 6 và data 32; packer/output FIFO giữ đúng keep/last và backpressure. Tên nội bộ là alias LOGICAL, không ép số module RTL. [Mở SVG](spec/figures/15_Core-Pin.svg).

#### 5.7.8. Job controller, DMA và ownership — từng field snapshot và event

![Hình 16. Job controller, DMA và ownership — từng field snapshot và event](spec/figures/16_Job-Ownership.png)

**Hình 16.** Nguồn snapshot và ownership là U_JOB. Range/lock đi trực tiếp từ nhóm chân U_JOB.OWNERSHIP tới các guard; không đặt chúng thành output giả của DMA. Các field end address 33 bit minh họa phép kiểm range không wrap, không ép thêm thanh ghi 33 bit vào implementation. [Mở SVG](spec/figures/16_Job-Ownership.svg).

<a id="s6"></a>

## 6. Thanh ghi và APB programmer’s model

### 6.1. Register map

<a id="req-v2-reg-001"></a>

**V2-REG-001 — ABI và bảng thanh ghi (SPEC).** Mọi register PHẢI rộng 32 bit, word-aligned, little-endian. Địa chỉ tuyệt đối = `0x40001000 + offset`. Reset mask của mỗi word là `0xFFFFFFFF`: mọi bit có giá trị logic xác định sau nhả reset; WO không có readback hợp lệ. “Mask field” là các bit có nghĩa; bit còn lại reserved, đọc 0. “Mask SW” là bit phần mềm được phép tác động khi state/access hợp lệ, không miễn kiểm reserved bits. HW không tự sửa staging DIM/base/WD/IRQ_ENABLE/PERF_SEL ngoài reset.

| Offset | Tên | SW | Reset |
| --- | --- | --- | --- |
| `0x000` | `DEVICE_ID` | RO | `0x44413236` |
| `0x004` | `ABI_VERSION` | RO | `0x00030000` |
| `0x008` | `CAPS` | RO | `0x0000F07F` |
| `0x00C` | `GEOMETRY` | RO | `0x20080802` |
| `0x010` | `LIMITS` | RO | `0x00802020` |
| `0x014` | `MEM_INFO` | RO | `0x10048001` |
| `0x018` | `COMMAND` | WO | `0x00000000` |
| `0x01C` | `STATUS` | RO | `0x00000028` |
| `0x020` | `DIM_M` | RW | `0x00000000` |
| `0x024` | `DIM_N` | RW | `0x00000000` |
| `0x028` | `DIM_K` | RW | `0x00000000` |
| `0x02C` | `A_BASE` | RW | `0x00001000` |
| `0x030` | `B_BASE` | RW | `0x00002000` |
| `0x034` | `C_BASE` | RW | `0x00003000` |
| `0x038` | `WD_LIMIT` | RW | `0x00002000` |
| `0x03C` | `PANELS` | RO | `0xFFFF0000` |
| `0x040` | `IRQ_PENDING` | RW1C | `0x00000000` |
| `0x044` | `IRQ_ENABLE` | RW | `0x00000000` |
| `0x048` | `ERR_CODE` | RO | `0x00000000` |
| `0x04C` | `ERR_ADDR` | RO | `0x00000000` |
| `0x050` | `ERR_INFO` | RO | `0x00000000` |
| `0x054` | `PERF_SEL` | RW | `0x00000000` |
| `0x058` | `PERF_LO` | RO + snapshot | `0x00000000` |
| `0x05C` | `PERF_HI` | RO | `0x00000000` |
| `0x060` | `WD_COUNT` | RO | `0x00000000` |

**Mask và quyền cập nhật.** Mask bit được giải thích ngay trước bảng; cả hai bảng mô tả cùng 25 register.

| Tên | Mask field | Mask SW | HW / side effect / state |
| --- | --- | --- | --- |
| `DEVICE_ID` | `0xFFFFFFFF` | `0x00000000` | Hằng nhận diện DA26 |
| `ABI_VERSION` | `0xFFFFFFFF` | `0x00000000` | Hằng major/minor |
| `CAPS` | `0x0000F07F` | `0x00000000` | Hằng capability |
| `GEOMETRY` | `0xFFFFFFFF` | `0x00000000` | Hằng tile/panel/chunk |
| `LIMITS` | `0xFFFFFFFF` | `0x00000000` | Hằng M/N/K tối đa |
| `MEM_INFO` | `0xFFFFFFFF` | `0x00000000` | Hằng bank IP và tổng RAM hệ thống |
| `COMMAND` | `0x00000001` | `0x00000001` | Write-one START; không lưu bit lệnh |
| `STATUS` | `0x0000FF7F` | `0x00000000` | HW cập nhật; đọc không clear |
| `DIM_M` | `0xFFFFFFFF` | `0xFFFFFFFF` | CFG; staging full 32 |
| `DIM_N` | `0xFFFFFFFF` | `0xFFFFFFFF` | CFG; staging full 32 |
| `DIM_K` | `0xFFFFFFFF` | `0xFFFFFFFF` | CFG; staging full 32 |
| `A_BASE` | `0xFFFFFFFF` | `0xFFFFFFFF` | CFG; absolute byte address |
| `B_BASE` | `0xFFFFFFFF` | `0xFFFFFFFF` | CFG; absolute byte address |
| `C_BASE` | `0xFFFFFFFF` | `0xFFFFFFFF` | CFG; absolute byte address |
| `WD_LIMIT` | `0xFFFFFFFF` | `0xFFFFFFFF` | CFG; chu kỳ watchdog; 0 disable |
| `PANELS` | `0xFFFF1F1F` | `0x00000000` | Tiến độ HW, không clear khi đọc |
| `IRQ_PENDING` | `0x00000003` | `0x00000003` | Mọi state; HW set thắng SW clear |
| `IRQ_ENABLE` | `0x00000003` | `0x00000003` | Mọi state; chỉ gate đường IRQ |
| `ERR_CODE` | `0x000000FF` | `0x00000000` | First-error; §12 |
| `ERR_ADDR` | `0xFFFFFFFF` | `0x00000000` | Địa chỉ liên quan nếu ADDR_VALID=1 |
| `ERR_INFO` | `0xFFFFF7FF` | `0x00000000` | Metadata lỗi; §6.2 |
| `PERF_SEL` | `0x00000007` | `0x00000007` | Mọi state; low-byte write làm snapshot invalid |
| `PERF_LO` | `0xFFFFFFFF` | `0x00000000` | Đọc chốt mẫu64, trả low 32 |
| `PERF_HI` | `0xFFFFFFFF` | `0x00000000` | Trả high 32 mẫu đã chốt; chưa có mẫu thì PSLVERR |
| `WD_COUNT` | `0xFFFFFFFF` | `0x00000000` | Đếm khoảng không tiến triển hiện tại / đóng băng lúc lỗi |

CFG ghi được trong IDLE/SUCCESS/CFG_REJECT khi không có job sở hữu buffer, **không cần IRQ_PENDING=0**. CFG đọc được mọi state. Trong CMD_PENDING/ACTIVE/FAULT_DRAIN/FAULT_HALT, mọi ghi CFG bị lỗi, kể cả zero-strobe. Mọi RO đọc được mọi state ngoài reset, riêng PERF_HI có điều kiện snapshot. Mọi offset `0x064–0xFFF` và mọi offset không căn 4 đều lỗi. Không có stride register, PIO register, error-clear register, abort hoặc soft-reset register.

### 6.2. Mọi field và encoding

<a id="req-v2-reg-002"></a>

**V2-REG-002 — Field definitions (SPEC).** Field PHẢI được diễn giải theo bảng này. Field đơn `VALUE[31:0]` áp dụng cho DIM_M/N/K, A/B/C_BASE, WD_LIMIT, ERR_ADDR, PERF_LO/HI và WD_COUNT theo các mục tương ứng. Reserved bit không phải storage có thể dùng cho firmware.

| Register | Bit / tên field | Encoding / reset / cập nhật |
| --- | --- | --- |
| DEVICE_ID | [31:0] VALUE | 0x44413236, immutable |
| ABI_VERSION | [31:16] MAJOR; [15:0] MINOR | 3; 0, immutable |
| CAPS | [0] DMA; [1] RELOC_BASE; [2] DENSE; [3] IRQ; [4] WATCHDOG; [5] PERF64; [6] OWNERSHIP_GUARD; [12] SYS_SHARED_1RW1R; [13] IP_SINGLE_1RW; [14] NATIVE32; [15] CHUNK_AB | Bit 0…6 và 12…15=1, reset 0xF07F. Bit 7…11 và 31:16 reserved 0; không tái sử dụng các capability r3 đã bỏ |
| GEOMETRY | [7:0] BASE_TILE; [15:8] PANEL_M; [23:16] PANEL_N; [31:24] CHUNK_K | 2,8,8,32; BASE_TILE là cạnh microtile 2×2, không phải số Dot4 |
| LIMITS | [7:0] M_MAX; [15:8] N_MAX; [31:16] K_MAX | 32,32,128 |
| MEM_INFO | [7:0] BANK_COUNT; [15:8] BANK_WORDS; [23:16] BANK_WORD_BYTES; [31:24] DATA_RAM_KIB | 1,128,4,16; SRAM IP=1×128×4=512 B. Byte cao là tổng RAM hệ thống chung code/data; hai vùng A/B không tăng BANK_COUNT |
| COMMAND | [0] START; [31:1] reserved | Effective START=1 yêu cầu admission; 0 no-op; đọc WO lỗi |
| STATUS | [0] BUSY | 1 từ accepted START đến success, hoặc giữ 1 sau runtime fault tới reset |
| STATUS | [1] JOB_DONE | Sticky success; reset/accepted START/config reject clear; IRQ ack không clear |
| STATUS | [2] ERROR | `ERR_CODE!=0`; có thể là config reject không fatal |
| STATUS | [3] READY | Predicate admission ở §6.4; không đơn giản là !BUSY |
| STATUS | [4] FATAL | Sticky runtime fault; chỉ reset clear |
| STATUS | [5] MEM_QUIET | DMA không còn offer hoặc outstanding; không nói CPU/core đang idle |
| STATUS | [6] PERF_SAT | Có ít nhất một counter 64 bit chạm trần; reset/accepted START clear |
| STATUS | [7] reserved; [11:8] STATE; [15:12] DMA_PHASE; [31:16] reserved | STATE và DMA_PHASE ở §10; reserved=0 |
| PANELS | [4:0] COMPLETED; [7:5] reserved; [12:8] TOTAL; [15:13] reserved | 0…16; TOTAL chốt accepted START; reset=0 cả hai |
| PANELS | [23:16] LAST; [31:24] CURRENT | LAST=0xFF khi chưa commit, sau đó p; CURRENT=0xFF khi không có panel đang xử lý, nếu có là p=0…15 |
| IRQ_PENDING | [0] DONE; [1] ERROR; [31:2] reserved | HW set theo sự kiện; SW ghi 1 để ack, ghi 0 giữ |
| IRQ_ENABLE | [0] DONE; [1] ERROR; [31:2] reserved | 1 cho phép nguồn pending tương ứng ra chân; reset=0 |
| ERR_CODE | [7:0] CODE; [31:8] reserved | §12; reset=0 |
| ERR_INFO | [3:0] SOURCE | 0 none, 1 config, 2 memory, 3 native, 4 checker nội bộ/stream, 5 watchdog; 6…15 reserved |
| ERR_INFO | [7:4] NATIVE_CODE | Mẫu `error_code[3:0]` của sự kiện NATIVE thắng ưu tiên. Mọi nguồn khác ghi 0 |
| ERR_INFO | [8] ADDR_VALID, [9] WRITE, [10] ACCEPTED, [11] reserved | ADDR_VALID xác nhận ERR_ADDR. WRITE chỉ hướng ghi C. ACCEPTED chỉ request RAM của chính sự kiện đã handshake. Bit 11 luôn bằng 0 |
| ERR_INFO | [15:12] PHASE, [23:16] PANEL, [31:24] CHUNK | Runtime lấy DMA_PHASE trước cạnh và tag theo sự kiện thắng ở §12.1. Config reject dùng PHASE=0, PANEL=CHUNK=0xFF. Reset và accepted START xóa toàn INFO về 0 |
| PERF_SEL | [2:0] INDEX; [31:3] reserved | 0…7, §14.2; reset=0 |

Đọc STATUS trả mẫu trước cạnh APB và giữ nguyên các cờ. PANELS.CURRENT theo `p_commit`. Sau commit panel cuối, CURRENT=0xFF. Cạnh first fatal chặn commit nên CURRENT/LAST/COMPLETED giữ giá trị trước cạnh, kể cả khi ERR_INFO.PANEL chỉ một panel khác. Config reject giữ counters/progress của job đã nhận gần nhất và xóa JOB_DONE. Phần mềm chỉ dùng C của job đã trả ownership với JOB_DONE=1 và ERROR=0.

### 6.3. Byte strobes và validation APB

<a id="req-v2-reg-003"></a>

**V2-REG-003 — Validation trước no-op (SPEC).** Với write, đặt `BMask = Σ(0xFF << 8b)` cho các `PSTRB[b]=1`, `effective = PWDATA & BMask`. PHẢI kiểm theo thứ tự:

1. Offset mapped/căn 4, quyền đọc/ghi; read có PSTRB khác 0 bị lỗi.
2. Với write, `effective` chứa bit 1 trong reserved mask thì lỗi; bit ở byte không được strobe bỏ qua.
3. Ghi CFG: kiểm state cho phép **trước** zero-strobe; chỉ rồi mới merge `(old & ~BMask) | effective`.
4. COMMAND: nếu effective START=0 thì no-op; nếu 1 mới kiểm admission và cấu hình theo §6.4.
5. IRQ_PENDING/ENABLE và PERF_SEL: cập nhật đúng field được strobe; zero-strobe hợp lệ là no-op. PERF_SEL chỉ có bit [2:0], mọi encoding 0…7 hợp lệ.

Staging chấp nhận cả giá trị DIM/base/WD chưa hợp lệ để phần mềm có thể ghi từng byte. Chỉ một effective START đủ điều kiện mới chạy preflight. Ghi bị PSLVERR ở bước kiểm quyền, reserved hay admission không tạo ack, snapshot, IRQ hoặc diagnostic. Riêng START qua admission nhưng trượt preflight trả PSLVERR và phát sự kiện CFG_REJECT theo §6.4. Các sự kiện phần cứng độc lập ở cùng cạnh vẫn được xử lý. Master phải giữ đúng SETUP/ACCESS và giữ địa chỉ khi stall.

| Thao tác | Kết quả bắt buộc |
| --- | --- |
| Ghi DIM_M aligned, idle, PSTRB=0 | OK; giữ staging |
| Ghi DIM_M, BUSY=1, PSTRB=0 | PSLVERR; không thay job/cấu hình/lỗi job |
| Ghi DEVICE_ID, PSTRB=0 | PSLVERR vì RO |
| Đọc COMMAND | PSLVERR vì WO, PRDATA=0 |
| Ghi offset 0x064 hoặc 0x021, kể cả PSTRB=0 | PSLVERR; không alias |
| COMMAND dữ liệu 1, PSTRB=0 khi busy | OK no-op; không kiểm START |
| COMMAND dữ liệu 2, PSTRB[0]=1 | PSLVERR reserved-bit; không START |
| COMMAND START khi busy hoặc IRQ_PENDING khác 0 | PSLVERR admission; không fatal, không đổi diagnostic của job |
| IRQ_PENDING ghi DONE=1 cùng job_complete | DONE pending vẫn bằng 1 |
| Ghi byte không chứa bit PERF_SEL, effective reserved=0 | OK, không đổi selector/snapshot |

### 6.4. Admission và snapshot

<a id="req-v2-reg-004"></a>

**V2-REG-004 — START acceptance (SPEC).** READY PHẢI bằng 1 khi và chỉ khi tất cả điều kiện trước cạnh đều đúng. Reset đã nhả, STATE thuộc IDLE/SUCCESS/CFG_REJECT, BUSY=FATAL=0, IRQ_PENDING=0, DMA hết offer/outstanding/beat treo, native cmd_ready=1 và CPU adapter đã kết thúc mọi giao dịch dữ liệu cũ. Một request CPU đang chờ grant hoặc một response CPU chưa handshake đều chặn admission. Điều kiện này cũng áp dụng khi master kiểm chứng phát APB trực tiếp. Một effective START lúc READY=0 trả PSLVERR ngay. Controller không xếp hàng lệnh.

Khi READY=1, preflight xét lần lượt dimension M, N, K, căn base A, B, C, range/overflow A, B, C, overlap A–B, A–C, B–C rồi WD_LIMIT. Lỗi đầu tiên trong lần kiểm cho biết cấu hình bị từ chối. Mỗi lần từ chối như vậy đặt STATE=CFG_REJECT, JOB_DONE=0, IRQ_PENDING.ERROR=1 và trả PSLVERR. BUSY=FATAL=0. Không lấy khóa, phát command native hay truy cập RAM cho cấu hình này.

Chỉ lần reject đầu tiên kể từ reset hoặc accepted START ghi bộ ERR_CODE/ADDR/INFO. Sửa staging rồi W1C cho ERROR giữ nguyên bộ đó. Sau ack, READY có thể lên dù STATUS.ERROR còn bằng 1. Một START tiếp tục sai sẽ đặt pending ERROR trở lại nhưng giữ cả ba word của **lần reject đầu**. Khi pending chưa được ack, START bị từ chối ở bước admission và không phát sự kiện mới. Muốn biết field nào sai ở lần thử sau, phần mềm phải kiểm chính cấu hình vừa thử theo thứ tự trên. Chỉ accepted START hoặc reset chung mới xóa bộ chẩn đoán.

Ví dụ, nếu ngoài field đang thử mọi field đều hợp lệ, START với M=0 cho `(CODE,ADDR,INFO)=(0x01,0,0xFFFF0001)`. Ack ERROR, sửa M=1 rồi thử với A_BASE=0x1001. START thứ hai trả PSLVERR và đặt lại pending ERROR, còn cả ba word vẫn bằng `(0x01,0,0xFFFF0001)`. Ack lần nữa, sửa A_BASE về 0x1000 rồi START hợp lệ. Sau cạnh nhận job mới, cả ba word bằng 0.

Accepted START PHẢI chốt M/N/K, các base, WD_LIMIT, các end/range đã kiểm và TOTAL. Cùng cạnh, xóa cả ERR_CODE/ADDR/INFO, JOB_DONE, PERF_SAT và WD_COUNT, khởi tạo tám counter 64 bit theo §14.2 (JOB_CYCLES=1, bảy counter còn lại bằng 0), vô hiệu snapshot PERF. Đặt COMPLETED=0, LAST=0xFF, CURRENT=0, `p_in=c_in=p_accept=q_accept=p_commit=0`, `out_count=out_budget=0`, lấy khóa buffer, đặt BUSY=1 và STATE=CMD_PENDING. IRQ_ENABLE giữ giá trị đã ghi. IRQ_PENDING đã bằng 0 trước cạnh. `cmd_valid` xuất hiện sau cạnh admission, giữ dimensions đã chốt tới `cmd_fire` hoặc reset chung. DMA chỉ được bắt đầu đọc sau `cmd_fire` của job còn hoạt động. Ghi CFG khi busy trả lỗi. START trùng `job_complete` thấy BUSY cũ bằng 1 và bị từ chối, còn completion của job cũ vẫn được ghi nhận.

<a id="req-v2-reg-005"></a>

**V2-REG-005 — Counter snapshot (SPEC).** PERF_LO đọc hợp lệ PHẢI lấy toàn counter 64 bit trước cạnh, lưu cùng mẫu và selector vào snapshot, trả low 32. PERF_HI trả high 32 **của mẫu này**, không lấy counter sống. Có thể đọc HI nhiều lần; đọc LO lần nữa thay mẫu. Reset, accepted START hoặc một write PERF_SEL có PSTRB[0]=1 làm snapshot invalid, kể cả ghi lại cùng selector. Đọc HI khi invalid trả PSLVERR/0, không đặt job error. Sự kiện counter tăng đồng thời LO không nằm trong mẫu vừa đọc; low/high vẫn thống nhất. IRQ, fault và đọc register khác không tự invalidate. Firmware phải khóa truy cập PERF selector/snapshot giữa main/ISR nếu cả hai dùng.

### 6.5. Cách sử dụng các thanh ghi điều khiển và chẩn đoán

Các mục dưới giải thích cách đọc programmer’s model. Offset/reset/mask chuẩn ở §6.1, encoding từng field ở §6.2; điều kiện state và ưu tiên cập nhật giữ theo các yêu cầu đã dẫn.

#### COMMAND và STATUS

COMMAND ở offset 0x018, WO, reset 0; bit START[0] là write-one action, không phải bit được lưu. Ghi effective START=0 là no-op sau validation cơ bản; START=1 chỉ hợp lệ nếu READY trước cạnh bằng 1. Đọc COMMAND hoặc ghi bit reserved được strobe là APB error.

```text
COMMAND [31:1] reserved | [0] START
STATUS  [31:16] reserved | [15:12] DMA_PHASE | [11:8] STATE
        [7] reserved | [6] PERF_SAT | [5] MEM_QUIET | [4] FATAL
        [3] READY | [2] ERROR | [1] JOB_DONE | [0] BUSY
```

STATUS ở offset 0x01C, RO, reset 0x00000028. READY là predicate admission đầy đủ, không chỉ !BUSY. MEM_QUIET chỉ nói DMA hết memory debt, không xác nhận core idle. Sau runtime fault, BUSY=1/FATAL=1/READY=0 dù MEM_QUIET đã lên 1. IRQ ack không clear JOB_DONE/ERROR. Xem V2-REG-004, V2-JOB-001/003 và V2-DONE-002.

#### PANELS

PANELS ở offset 0x03C, RO, reset 0xFFFF0000. Bit layout:

```text
[31:24] CURRENT | [23:16] LAST | [15:13] reserved | [12:8] TOTAL
[7:5] reserved  | [4:0] COMPLETED
```

TOTAL chốt tại accepted START. COMPLETED tăng sau response OK cuối panel, không tăng khi pack hoặc nhận output beat. LAST/CURRENT=0xFF biểu thị không có panel tương ứng; CURRENT theo writer commit, không theo panel core đang tính. Ví dụ một job có TOTAL=6, đã commit hai panel và đang chờ panel 2 có PANELS=0x02010602. Đây là ví dụ field packing, không phải kết quả chạy RTL. Xem V2-REG-002 và V2-DONE-001.

#### IRQ_PENDING và IRQ_ENABLE

Hai register ở 0x040/0x044, reset 0; bit [0]=DONE, [1]=ERROR, [31:2] reserved. IRQ_PENDING là RW1C; IRQ_ENABLE là RW. Pending ghi nhận event ngay cả khi enable=0; enable chỉ gate chân irq_gemm.

| Ghi/sự kiện | Hiệu ứng |
| --- | --- |
| Ghi IRQ_PENDING=1, strobe byte 0 | Ack DONE; ERROR giữ |
| Ghi IRQ_PENDING=2, strobe byte 0 | Ack ERROR; DONE giữ |
| Ghi 0 hoặc không strobe byte 0 | Không clear bit pending |
| W1C hợp lệ trùng sự kiện cùng bit | `job_complete` đặt lại DONE. First fatal đặt lại ERROR. Mỗi bit vừa được HW set vẫn bằng 1 sau cạnh |
| Enable một nguồn đang pending | Chân IRQ lên theo enable mới |
| Ack IRQ sau fatal | Chỉ clear pending; error/lock/BUSY vẫn giữ tới reset |

Firmware xử lý kết quả trước ack; đọc lại pending sau ack. Một lần ISR thấy pending=0 do độ trễ synchronizer vẫn hợp lệ. Xem V2-IRQ-001/002.

#### ERR_CODE, ERR_ADDR và ERR_INFO

Ba register 0x048/0x04C/0x050 đều RO, reset 0. First-error chốt nguyên tử cả bộ; read và IRQ ack không clear. ERR_ADDR chỉ có ý nghĩa khi ADDR_VALID=1.

```text
ERR_INFO [31:24] CHUNK | [23:16] PANEL | [15:12] PHASE | [11] reserved
         [10] ACCEPTED | [9] WRITE | [8] ADDR_VALID
         [7:4] NATIVE_CODE | [3:0] SOURCE
```

PHASE lấy trước cạnh, còn tag PANEL/CHUNK và ba cờ truy cập lấy theo sự kiện đã chọn. Config reject dùng PANEL=CHUNK=0xFF. C write, lỗi output và lỗi done đều dùng CHUNK=0xFF. Khi ADDR_VALID=0 thì ERR_ADDR=0. Một request đã được nhận có thể kết thúc bằng response lỗi dù ACCEPTED=1. Cách chọn tag và ví dụ giải mã toàn word nằm ở [§12.1](#loi-r45).

#### PERF_SEL, PERF_LO và PERF_HI

Offsets 0x054/0x058/0x05C; selector 3 bit chọn một trong tám counter 64 bit. Firmware ghi PERF_SEL, đọc LO để chốt mẫu 64 bit, rồi đọc HI của cùng mẫu. Ghi lại selector ở byte 0 cũng invalidate mẫu. HI trước LO hợp lệ trả PSLVERR/0; một read LO mới thay mẫu cũ.

Nếu counter tăng cùng cạnh LO, mẫu đọc là giá trị trước cạnh. Không cộng các stall counter để suy JOB_CYCLES vì các predicate có thể đồng thời đúng. Main/ISR cần bảo vệ selector/snapshot nếu cả hai truy cập. Xem V2-REG-005 và §14.2.



<a id="s7"></a>

## 7. DMA, stream, SRAM và lịch tính

### 7.1. Vòng lặp và byte order

![Hình 6. APB job controller và ba tiến trình DMA](spec/figures/02_DMA-Control.png)

**Hình 6 — Điều khiển job và DMA.** Cache/pack input, result slot, memory record và đường thu response có lifetime riêng; C writer tiến triển độc lập input-ready. [Xem vector](spec/figures/02_DMA-Control.svg).

<a id="req-v2-dma-001"></a>

**V2-DMA-001 — Thứ tự input và thứ tự kết quả (USER/SPEC).** DMA/core PHẢI thống nhất native 3.0 dưới đây. Một command cho toàn job; counters xác định frame, không có command mới mỗi panel. A/B đều nạp lại từng chunk của từng panel.

```text
Pm=ceil(M/8); Pn=ceil(N/8); P=Pm*Pn; Q=ceil(K/32)
for pm=0..Pm-1:
  m0=8*pm; rm=min(8,M-m0)
  for pn=0..Pn-1:
    n0=8*pn; rn=min(8,N-n0); p=pm*Pn+pn
    đợi C context set FREE; clear C đúng một lần cho panel p
    for c=0..Q-1:
      k0=32*c; rk=min(32,K-k0)
      A frame: for i=0..rm-1, k=0..rk-1:
                 byte tại A_BASE+(m0+i)*K+k0+k
      B frame: for k=0..rk-1, j=0..rn-1:
                 byte tại B_BASE+(k0+k)*N+n0+j
      đợi cả A/B written, FIFO input rỗng
      for kbase=0,4,.. < rk:
        gather một slab; issue mọi context live; đợi commit hết
      giải phóng chunk, không clear C
    pack C row-major của panel vào FIFO đầu ra
    C context FREE sau push cuối panel
# DMA writer chạy độc lập:
nhận C theo p tăng dần, scatter RAM; commit sau response cuối panel
```

Không nạp chunk kế trong lúc gather/tính/pack của chunk/panel hiện tại. Core chỉ mở frame A kế khi chunk cũ đã hết đọc/kết quả đang bay và, nếu đổi panel, pack C cũ đã xong. Sau pack, input panel kế có thể nạp/tính trong khi FIFO/DMA còn ghi C panel trước; không đợi CPU ack hoặc panel_commit RAM. Với c chưa cuối, giữ C và chuyển thẳng sang LOAD_A chunk kế. B được nạp lại cho từng pm, A cho từng pn; không có retained-A toàn K.

<a id="req-v2-dma-002"></a>

**V2-DMA-002 — Framing và keep/last (SPEC).** A frame dài rm*rk≤256 byte, B frame dài rk*rn≤256 byte. Với L>0, W=ceil(L/4); byte q nằm lane q%4 của beat q//4. Frame mới bắt đầu beat mới; không gộp đuôi hai frame hoặc padding theo hàng. Beat đủ 4 byte có keep=0xF, cuối còn r=1…3 byte dùng keep=(1<<r)-1; byte không keep bằng 0. in_last=1 duy nhất tại beat cuối B(p=P−1, c=Q−1); mọi A frame có last 0.

Core kiểm keep/last trước SRAM write. Accepted count tăng tại in_fire; written count tăng khi SRAM commit. Sau accepted-last chặn frame kế tới khi FIFO cũ rỗng và written-last; không suy dữ liệu hợp lệ từ accepted count. Beat metadata sai gây native code 2, không ghi beat đó. Thiếu beat làm chờ/watchdog.

Panel có E=rm*rn phần tử C, đúng E output beats. Beat q chứa C[i=q//rn, j=q%rn] trong 32 bit, keep luôn 0xF; last 1 duy nhất ở q=E−1 của panel cuối. Không có output beat thiếu byte hoặc gộp hai C element. DMA suy ranh giới panel từ E, không dùng last làm panel-done.

<a id="req-v2-dma-003"></a>

**V2-DMA-003 — Gather DMA và pack 32 bit (SPEC).** Với byte địa chỉ x, DMA PHẢI đọc word a=x&~3, lane=x%4. Cache một word 32/tag32, invalidate đầu mỗi A/B frame. Hit lấy byte; miss reserve cache, offer read(a), đợi response OK; không dùng response error. Địa chỉ tăng đơn điệu trong từng frame, nên miss count bằng số word 32 khác nhau của frame.

A-chunk có thể nhảy K−rk byte giữa hai hàng hệ thống; B nhảy N−rn byte. Không coi A-chunk là một khoảng liên tục khi rk<K. AGU dùng con trỏ hàng/byte tăng dần, tránh bộ chia/nhân runtime; các công thức địa chỉ trong SPEC định nghĩa giá trị, không ép dùng toán tử tổ hợp đắt. Không đọc word không chứa byte payload cần.

Producer chỉ bắt đầu frame khi core mở credit, rồi mới gather. Pack đủ bốn byte hoặc hết frame thì phát `in_data/keep/last` và giữ tới `in_fire`. Native 32 bit vẫn cần ghép byte vì địa chỉ hàng có thể lệch word. Không đọc qua frame chưa có credit. Cache/pack hoạt động độc lập với result slot và C writer. Ở cạnh first fatal, kể cả khi cache hit, response vừa về hoặc vừa ghép đủ byte cuối, producer phải chặn bước đưa beat **mới** ra `in_valid` sau cạnh. Beat đã hiện trước cạnh được xử lý theo V2-IF-008. Request RAM đã hiện phải giữ tới accept/response hoặc reset. Chỉ áp dụng ưu tiên C write khi chọn record mới.

<a id="req-v2-dma-004"></a>

**V2-DMA-004 — Scatter 32 và output quota (SPEC).**

#### Ghi một word C và giữ result slot

DMA PHẢI thu mỗi output beat vào một result slot 32 bit khi slot rỗng và p_accept=p_commit. Với q của panel, i=q//rn, j=q%rn, địa chỉ write=C_BASE + 4*((m0 + i)*N + n0 + j). Một beat tạo đúng một request aligned32, wstrb=0xF; slot chỉ rỗng sau response OK. Trong hàng AGU tăng 4; từ phần tử cuối hàng panel sang đầu hàng kế tăng 4*(N−rn + 1), tương đương tính từ row-start với stride4N. Không mặc định mọi beat cùng panel đều liên tiếp. Không có lane low/high hoặc write thứ hai của một beat.

DMA PHẢI kiểm expected keep/last, panel index và số beat tại `out_fire` trước khi cho beat đó phát write. Độc lập với kiểm metadata tại handshake, DMA PHẢI giám sát `out_valid` mỗi cạnh của accepted job bằng các đại lượng **trước cạnh** sau:

| Đại lượng logic | Định nghĩa / cập nhật |
| --- | --- |
| `monitor_live` | Có accepted job chưa đóng bằng success/reset, kể cả CMD_PENDING, mọi pha ACTIVE và trạng thái fatal; không tắt chỉ vì native done/busy=0, đủ count hoặc panel đã commit |
| `out_count` | Tổng số `out_fire` đã nhận của job tại các cạnh trước; khởi tạo 0 khi accepted START; không reset ở ranh giới panel |
| `out_budget` | Tổng `Wc=rm*rn` của các panel đã gửi mọi A/B chunk, gồm `in_fire` cuối B chunk cuối tại các cạnh trước; khởi tạo 0, chỉ tăng đúng Wc sau cạnh gửi hết B của panel đó |

```text
out_excess = monitor_live && out_valid && (out_count >= out_budget)
```

`out_excess` PHẢI tạo ứng viên STREAM_META ngay tại cạnh lấy mẫu `out_valid`, độc lập `out_ready`, `out_fire`, độ đầy slot và DMA_PHASE. Một beat cuối hợp lệ khi stall vẫn có `out_count=out_budget-1`. Khi beat đó fire, count mới tăng. Nếu valid còn xuất hiện ở cạnh sau trong khi quota đã hết, đó là offer dư. Keep/last/index sai được xét tại `out_fire`. Beat lỗi bị bỏ và không tạo C write. `out_fire` đã xảy ra vẫn được ghi nhận. Nhiều vi phạm output/done cùng cạnh dùng chung tag của V2-ERR-002.

#### Quota ở ranh giới panel

Quota tích lũy PHẢI giữ qua `panel_commit`, pha PANEL_COMMIT và lúc feed panel kế; không tự tăng vì CURRENT/p đổi. Sau khi đã thu đủ output panel p, mọi out_valid trước khi **đã gửi hết** B cuối của panel p + 1 là STREAM_META, kể cả cùng cạnh gửi B cuối (xét quota trước cạnh). Sau cạnh đó, output đúng p + 1 được phép giữ valid theo quota mới; chỉ handshake khi writer đã commit p và có result slot rỗng. A/B panel p + 1 có thể đã nạp sau khi pack panel p nhưng trước commit RAM p, nên out_valid panel kế tại response cuối panel trước không tự là lỗi nếu quota đã mở. `out_count/out_budget` chỉ là ký hiệu trạng thái logic, có thể suy từ indices hiện có; không thêm thanh ghi MMIO, port hoặc buffer payload.

#### Completion và lỗi đồng thời

Monitor PHẢI bao gồm chính cạnh dự kiến `panel_commit`/`job_complete`: out_excess mới cùng cạnh response C cuối hoặc completion tạo fatal_event và thắng cả hai sự kiện thành công (§10–11). Request write đã offer/accepted từ beat trước vẫn giữ/thu response, không rollback. Sau first fatal, quan sát tiếp không ghi đè first-error hay tạo incident mới; job chỉ đóng bằng reset. Sau success/reset, monitor của job cũ đóng: tín hiệu chỉ xuất hiện ở cạnh sau không hồi tố kết quả cũ. Không thêm cửa sổ chờ output im lặng hoặc chờ vô hạn để đoán lỗi tương lai; khi mọi điều kiện §11 đúng tại cạnh hiện tại và không lỗi, đóng job tại cạnh đó.

#### Độ rộng và giới hạn kiểm tra

Hai bộ đếm tích lũy out_count/out_budget có ít nhất 11 bit để biểu diễn 0…1024; không wrap ở 1024. Quota không chứng minh nội dung số học: một beat giả nhưng đúng count/keep/last không nhất thiết bị detector phát hiện; tính đúng C là nghĩa vụ số học riêng.

<a id="req-v2-dma-005"></a>

**V2-DMA-005 — Ba tiến trình DMA đồng thời (SPEC).** PHẢI tách input producer, output writer và memory issuer. Khi issuer được phép chọn request mới, C write có sẵn được ưu tiên trước input read. Từ cạnh đầu thấy offer đến cạnh lấy mẫu response tương ứng, một record xác định duy nhất kind (`A_READ`, `B_READ`, `C_WRITE`), địa chỉ byte của word, p8, c8 và q của C. Đối với read, chốt p/c của frame cần word ngay khi tạo offer. Đối với C write, lấy p/q từ result slot và đặt c=0xFF. Giữ nguyên định danh này qua stall, accept và drain, kể cả khi các cursor tiến lên. Response read OK của job còn chạy đi vào cache. Response write thuộc slot C. Mỗi đường đều phải có nơi thu response độc lập với `in_ready/out_ready`.

`p_in,c_in` có thể đi trước output. `p_accept,q_accept` tiến tại `out_fire`. Chỉ response C OK khớp record của job chưa fatal và không gặp fatal ở cạnh đó mới cập nhật `p_commit,ack_words`. PANELS.CURRENT chỉ panel chưa commit. Writer chỉ nâng `out_ready` khi ACTIVE, FATAL đã chốt bằng 0, result slot rỗng và `p_accept=p_commit<P`. Các điều kiện này dùng trạng thái trước cạnh. Checker quota/metadata quan sát độc lập với cách cấp ready. Beat đầu panel kế có thể giữ valid trong FIFO cho tới lúc writer mở ready. Sau accept cuối panel, `p_accept` tăng, `q_accept=0`. Tag cũ trong result slot giữ tới response.

Write priority không làm reader chờ vô hạn: mỗi panel chỉ tối đa 64 C writes; muốn sinh panel mới core cần input mới, FIFO hữu hạn và chỉ một C context set. Dù input bị chặn, result slot có đường write → response → free độc lập. Sau input cuối, producer chuyển INPUT_DONE, không phát read thừa; writer và monitor vẫn chạy đến success/reset.

### 7.2. Buffer, FIFO và giới hạn dữ liệu đang bay

<a id="req-v2-buf-001"></a>

**V2-BUF-001 — Sức chứa bắt buộc (SPEC).** PHẢI có các storage logic dưới đây. “Payload” không bao gồm toàn metadata/control/mux/decoder; không dùng bit count thay diện tích ASIC.

| Nơi | Dữ liệu lưu | Metadata/quyền cấp chỗ |
| --- | --- | --- |
| DMA read cache | Một word 32 | Tag 32, valid; reserve trước read offer |
| DMA input pack | 32 bit data + 4 bit keep + 1 bit last = 37 bit | Valid, byte-count 3, frame cursor; không overwrite stalled |
| DMA result slot | 37 bit | Valid, panel 4, q6; giữ tới một write response |
| DMA request record | Addr 32/write 1/wdata32/wstrb4 | Kind, p/c; FREE/OFFER/OUTSTANDING |
| RAM fabric/CPU adapter | Response P0/read 32, fetch P1/read 32; một CPU context | Owner/valid/error, guard slots, size/offset/sign/issued/trap; không thuộc SRAM IP |
| Input FIFO IP | 2×37=74 bit; payload 8 B | Count 2, pointers, descriptor accepted/written |
| Output FIFO IP | 8×37=296 bit; payload 32 B, keep/last 5 B | Count 4 (0…8), pointers; head giữ khi stall |
| C contexts IP | 16×4×32=2048 bit=256 B | Panel tag, pending 16, pack q/count |
| Operand slab IP | A 256 + B 256=512 bit=64 B | p/c/kbase, state, required/have 32 mỗi A/B, issued-word bookkeeping |
| Dot4 pipeline IP | A 64 + B 64=128 bit đầu vào và 4×18=72 bit kết quả | Hai valid/tag, ready; tối đa hai issue đang bay |
| SRAM IP | 128×32=4096 bit=512 B | A/B validity và chunk descriptor ngoài array, pending-read tag |

CALC phần storage IP đã nêu: SRAM 512 B + C 256 B + slab 64 B + payload FIFO 40 B + pipeline 25 B =897 B dữ liệu; keep/last của 10 FIFO entries thêm 50 bit=6,25 B. Tổng 903,25 B-equivalent **chưa gồm** tags, counters, masks, scoreboard, FSM, DMA/APB/RAM hệ thống. Metadata kiểu issued bitmap hoặc FIFO pointers cũng phải tính khi báo tài nguyên thực. Không gọi toàn bộ IP là “512 B memory”.

<a id="req-v2-buf-002"></a>

**V2-BUF-002 — Queue và reservation (SPEC).** FIFO dùng `pop=valid&&ready`, `push=in_valid&&in_ready`, `out_valid=(count>0)`, `in_ready=(count<DEPTH)||pop`, `count_next=count+push−pop`. Full + pop cho phép thay entry. Empty không bypass tổ hợp. FIFO giữ head khi stalled. Reset chung hoặc code fatal 2/3 của chính core xóa validity của stream bị hủy. Lỗi DMA riêng giữ nguyên nghĩa vụ trên các beat đã offer. Input-ready của core còn phụ thuộc credit descriptor và giới hạn frame.

DMA pack/result slot không nhận thay thế cùng cạnh free; ready dựa vào empty trước cạnh. Mỗi SRAM read phải reserve đúng lane/tag trong slab duy nhất trước issue; không được cấp read nếu destination có thể bị tái dùng trước response. Chỉ slot FREE mới được clear required/have để cấp descriptor mới. Slab FILLING/READY/ISSUING/DRAINING không bị loader hoặc descriptor kế ghi đè. Một response memory của CPU không làm mất reservation response DMA.

### 7.3. Mapping SRAM và lịch core

![Hình 7. SRAM một cổng và datapath bốn Dot4](spec/figures/04_SRAM-Dot4.png)

**Hình 7 — Chủ cổng SRAM, read-tag và các lane Dot4.** Hình số học không chốt thêm vị trí cắt pipeline ngoài hợp đồng hai stage. [Xem vector](spec/figures/04_SRAM-Dot4.svg).

<a id="req-v2-bank-001"></a>

**V2-BANK-001 — Bank/word/lane (SPEC).** IP PHẢI có một bank vật lý với mapping packed theo chunk:

```text
A: x=i*rk+k_local; word=x//4;      lane=x%4; 0<=word<=63
B: x=k_local*rn+j; word=64+x//4;   lane=x%4; 64<=word<=127
0<=i<rm; 0<=j<rn; 0<=k_local<rk; rm,rn<=8; rk<=32
```

A frame ghi từ word 0, B frame từ word 64; một native beat 32 → một write 32, mask=in_keep. SRAM chỉ chứa **chunk hiện tại**, nên stride A nội bộ là rk, còn địa chỉ A trong RAM hệ thống vẫn dùng K/k0. B stride nội bộ rn, hệ thống N. Mỗi nửa tối đa 64 word; kiểm trước cắt addr 7. Không padding hàng. Reader chỉ dùng byte thuộc frame written, còn lane ngoài shape tạo literal0; không đọc word hoàn toàn ngoài payload.

<a id="req-v2-bank-002"></a>

**V2-BANK-002 — Lịch cổng và quyền sở hữu (SPEC).** Một cạnh có tối đa một read hoặc một write. Controller PHẢI chọn owner theo pha:

| Pha core | Owner cổng 1RW | Tác vụ được phép |
| --- | --- | --- |
| LOAD_A | Loader | Write word 0…63; B chưa được nhận |
| LOAD_B | Loader | Write word 64…127; A written giữ nguyên |
| GATHER | Reader | Read word A/B, một word/cạnh; input-ready=0 |
| ISSUE/DRAIN | Không owner | Slab cấp Dot4; đợi mọi result của K4 commit |
| PACK_C | Không owner | C register → FIFO; không nạp panel kế trước pack cuối |
| Idle/reset/native fatal | Không owner | ce=0; clear control theo §13 |

Chuyển LOAD_A → LOAD_B và LOAD_B → GATHER chỉ sau written-last/FIFO-empty. Chuyển chunk chỉ sau pending read=0, slab FREE, pipeline/pending-context rỗng. Không có read/write đồng thời hoặc multipumping/clock gấp đôi. Mux không tăng băng thông cổng. Nếu hai owner trái pha cùng yêu cầu, gate access sai và báo native code 3; không chọn ngầm ưu tiên để che sai state.

<a id="req-v2-bank-003"></a>

**V2-BANK-003 — Slab, Dot4 và update C (SPEC).** Slab duy nhất giữ `A_slab[8][4]` và `B_slab[4][8]` signed 8 cho(p, c, kbase). Lane ngoài rm/rn/rk bằng 0. Reader gom các byte cần vào các word 32 duy nhất; phát word thiếu theo địa chỉ tăng dần(A trước B), đánh dấu issued trước ce, fan-out response vào mọi vị trí cần word đó. Không đọc lại word cho từng context trong cùng slab. Không giữ cache word ngoài slab qua hai K4; các byte cùng word nhưng chưa cần không được tính là retained trong baseline.

Issue cm=0…ceil(rm/2)−1 rồi cn=0…ceil(rn/2)−1, id=4*cm + cn. Bundle A lane 4*i + kk=A_slab[2cm + i][kk], B lane 2*kk + j=B_slab[kk][2cn + j], i/j0…1, kk0…3. Dot4(i, j) tính bốn tích và trả result lane 2*i + j signed 18; update C ở hàng2cm + i, cột2cn + j. C ngoài rm/rn không ghi RAM.

Pipeline hai stage, tối đa một issue/cạnh. Không stall: issue tại E0, result-valid sau E1, accumulator commit E2. Tag p4, c2, kbase5, context 4 giữ cùng data khi stall. Scoreboard 16 bit cấm issue một context đang pending; không forwarding ngầm hoặc reissue cùng cạnh commit. Kết quả sai tag/order, context không live hoặc commit lặp gây native code 3. Bốn signed 18 mở rộng dấu 32 trước cộng.

Slab FREE → FILLING → READY/ISSUING → DRAINING → FREE; **chỉ free sau commit cuối K4**, không gather K4 kế khi K4 cũ còn đang tính. C clear một lần trước panel, giữ xuyên K4/chunk. Baseline không có gather/compute overlap; thêm overlap là thay đổi thiết kế cần cập nhật ngân sách/timing.

<a id="req-v2-bank-004"></a>

**V2-BANK-004 — Timing logic và cận tiến triển (SPEC).** Đặt R bằng số word SRAM IP khác nhau của một slab K4 theo V2-BANK-001. Với A, mỗi hàng dùng tối đa bốn byte liền nhau. Hàng i=0 và i=4 (khi tồn tại) bắt đầu ở lane 0 vì kbase chia hết cho 4. Sáu hàng còn lại mỗi hàng chạm tối đa hai word. Với ít hơn năm hàng, tổng cũng nhỏ hơn 14. Do đó A cần tối đa **14 word**. B bắt đầu tại byte kbase×rn chia hết cho 4 và dùng tối đa 32 byte liền, tức tối đa **8 word**. **R≤22** đạt ở (rm,rn,rk,kbase)=(8,8,7,0). Vét đủ 9.216 tổ hợp (2.048 bộ rm/rn/rk, mỗi bộ có một hay nhiều kbase) cho cùng kết quả. Số issue I=ceil(rm/2)×ceil(rn/2)≤16. [Bộ kiểm phản biện và log gốc](evidence/DA20261-r44-bang-chung-phan-bien.zip)

| Mốc không stall, so với gather descriptor | Cạnh |
| --- | --- |
| Reserve slab, chốt required/tag | 0 |
| Phát R read liên tiếp | 1…R |
| Thu response cuối | R + 1 |
| Issue I context khác nhau | R + 2…R + I + 1 |
| Commit cuối theo lịch không có cạnh chờ của bảng | R + I + 3 ≤ 41 |

Một K4 PHẢI hoàn tất trong 48 chu kỳ từ cạnh chốt descriptor đến cạnh commit cuối khi A/B đã written, C thuộc panel và không có downstream stall. Lịch ở bảng dùng tối đa 41 chu kỳ, còn bảy chu kỳ dự phòng cho điều khiển hữu hạn. Tổng overhead clear panel và chuyển tối đa bốn chunk là 16 chu kỳ, loại thời gian nạp input. Clear song song toàn C chiếm một cạnh trước panel. Pack panel khi FIFO luôn có chỗ mất tối đa 64 chu kỳ (một C/cạnh). Cận bảo thủ tổng công việc compute/control/pack là

```text
K4_per_panel_max = ceil(128/4) = 32
Ccore_max = 16 + 48*32 + 64 = 1616 cycles
```

Load chunk tạo progress input/memory riêng; C FIFO đầy thì writer có đường drain. 1616 là cận logic có điều kiện cho các đoạn không chờ tài nguyên bên ngoài, không là latency toàn panel/job đã đo. Cận không dựa vào SRAM hai cổng, slab kép hoặc băng thông native 64 bit.

<a id="req-v2-bank-007"></a>

**V2-BANK-007 — C pack và output lifetime (SPEC).** Sau K cuối và pipeline rỗng, packer đọc **một** C INT32 theo q row-major trong panel, đặt keep=0xF/last theo §7.1 và push FIFO. q chỉ tăng tại push, tối đa một/cạnh. Đây là đọc C registers, không lấy cổng SRAM IP: từ i=q//rn, j=q%rn, chọn context=4*(i//2) + j//2 và lane=2*(i%2) + j%2. Có thể dùng con trỏ hàng/cột tăng dần thay bộ chia runtime. FIFO đầy không pop thì giữ q/C/payload, không clear hoặc tích lũy panel mới.

Sau push cuối panel, C context set FREE và core được nạp/tính panel kế; FIFO sở hữu bản sao C cũ, giữ thứ tự dù DMA chưa commit. Không bắt FIFO chứa trọn panel; panel 64 word phải được pack và drain dần qua FIFO 8 word. Native done chỉ sau out_fire cuối job, không sau pack/compute/SRAM-write cuối. Native/system completion giữ tách biệt theo §5/§11.

<a id="req-v2-bank-008"></a>

**V2-BANK-008 — Vòng đời A-chunk (SPEC).** Thay nghĩa vụ retained-A của r3. A có EMPTY → FILLING → VALID, gắn descriptor{job_epoch, p, c, rm, rk}. Reserve A khi chunk trước FREE và C sẵn sàng. VALID chỉ lên sau write A cuối/FIFO rỗng. B chỉ bắt đầu sau mốc này. A giữ tới tất cả K4 của đúng chunk đã đọc/tính/retire; không giữ qua c hoặc pn. Invalidate A/B cùng lúc giải phóng chunk, không kế thừa bytes-valid qua command dù array còn dữ liệu.

<a id="req-v2-bank-009"></a>

**V2-BANK-009 — Vòng đời B-chunk (SPEC).** Thay nghĩa vụ hai slot/prefetch B của r3. B có EMPTY → FILLING → VALID → READING → EMPTY, một vùng 256 B duy nhất, cùng descriptor p/c/rn/rk với A. Chỉ READ khi A/B đều VALID khớp job/chunk. Không nhận frame B thứ hai hoặc A kế khi chunk đang dùng. Giải phóng sau pending SRAM=0, slab FREE và mọi Dot4 chunk commit; C giữ nếu chưa K cuối. Metadata mismatch gây native code 3.

Reset/native fatal invalidate A/B/slab/pipeline cùng epoch, không xóa array. DMA fatal chưa là native fatal: core có thể giữ dữ liệu hoặc chạy dở, DMA dừng offer mới và giữ nợ cũ theo §12; không được nhận job mới trước reset.

<a id="s8"></a>

## 8. Đặc tả theo khối chức năng

Chương này tập hợp cách vận hành của từng khối theo các yêu cầu đã định danh. Mỗi bảng state mô tả trạng thái logic và sự kiện; tên hoặc encoding nội bộ RTL có thể khác. Các bundle chưa có tên cổng trong §5 được ghi là kênh logic, không tự tạo thêm port hoặc thanh ghi MMIO. Chương này không thay đổi phần cứng r4 hoặc ABI 3.0.

### 8.1. Controller và scheduler GEMM

**Chức năng.** Controller quản lý panel, chunk và K4; cấp descriptor khi tài nguyên đích rảnh, điều phối chủ cổng SRAM và chỉ kết thúc job native sau output handshake cuối. Hình 3 thể hiện đường điều khiển giữa bảy chức năng core; Hình 8b thể hiện các pha scheduler.

| Kênh vào/ra | Nội dung và điều kiện sử dụng |
| --- | --- |
| Nhận command | cmd_valid/ready; cmd_m/n/k 16 bit mỗi trường; chỉ chốt tại cmd_fire |
| Cấp chunk descriptor | p 4, c 2, rm/rn 4 mỗi trường, rk 6 bit; valid/ready theo §5.5 |
| Thu trạng thái loader | a_written, b_written, mỗi tín hiệu 1 bit; descriptor đi kèm đã snapshot |
| Cấp gather descriptor | p 4, c 2, kbase 5 bit; chỉ khi A/B written và slab FREE |
| Thu tiến độ tính/pack | Commit của context, pipeline/pending rỗng, pack cuối panel; kênh logic nội bộ |
| Phát native status | busy/done/error 1 bit mỗi tín hiệu; error_code 4 bit |

**State sở hữu.** Chỉ số panel/chunk/K4, descriptor hiện tại và các điều kiện cấp tài nguyên. Chỉ số hợp lệ p=0…15, c=0…3, kbase=0,4,…,28 khác với counter cần biểu diễn trạng thái đã hết. Các counter exhausted có bit/flag riêng theo V2-IF-009.

| Pha | Hành động và điều kiện ra |
| --- | --- |
| IDLE | Chờ cmd_fire; command hợp lệ tạo job mới và chuẩn bị C cho panel đầu |
| LOAD_A | Loader sở hữu cổng; chuyển LOAD_B sau A written-last và FIFO frame rỗng |
| LOAD_B | Loader sở hữu cổng; chuyển GATHER sau B written-last và FIFO frame rỗng |
| GATHER | Cấp slab và thu các word SRAM; input-ready hạ trong pha này |
| ISSUE/DRAIN | Issue mọi context live của K4; đợi toàn bộ result commit rồi mới giải phóng slab |
| K4/chunk kế | Còn K4 thì gather tiếp; hết chunk thì giải phóng A/B và nạp chunk kế, giữ C |
| PACK_C | Sau K cuối và pipeline rỗng, pack C; sau push cuối cho phép chuẩn bị panel kế |
| Kết thúc native | Chờ out_fire cuối job; phát done theo §5.4, không thay completion RAM hệ thống |

**Ưu tiên và backpressure.** Không dùng accepted-last thay written-last. Không nạp A/B trong gather/compute; không gather K4 kế khi K4 cũ còn result chưa commit. FIFO output có thể đang drain panel cũ khi core bắt đầu panel mới sau pack cuối. Reset/native fatal invalidate điều khiển và epoch; DMA fatal riêng không tự reset core.

**Yêu cầu:** [V2-ARCH-005](#req-v2-arch-005), [V2-IF-008/009](#req-v2-if-009), [V2-DMA-001](#req-v2-dma-001), [V2-BANK-002/004/007/008/009](#req-v2-bank-002), [V2-RST-002](#req-v2-rst-002).

### 8.2. Input FIFO và loader

**Chức năng.** Nhận beat native, giữ tạm và ghi byte hợp lệ vào vùng A hoặc B của SRAM IP. Input FIFO sâu 2, mỗi entry gồm data 32, keep 4, last 1 bit. Metadata/count điều khiển không nằm trong 512 B SRAM.

| Kênh | Width và cập nhật |
| --- | --- |
| Native vào FIFO | in_data 32, in_keep 4, in_last 1; in_valid/in_ready 1 mỗi tín hiệu |
| FIFO tới loader | Cùng payload 37 bit; pop chỉ khi beat được loader xử lý trong pha đúng |
| Loader tới SRAM | ce/we 1, addr 7, din 32, wmask 4; một write tại một cạnh |
| Descriptor và written | Descriptor §5.5; accepted count và written count riêng, mỗi count phải chứa 0…64 |

**Hoạt động.** Frame A bắt đầu word 0; B bắt đầu word 64. Beat số q ghi word base+q với wmask=in_keep. Loader kiểm keep/last trước write; byte ngoài keep không tạo dữ liệu hợp lệ. Hàng không được padding riêng, nên một beat có thể chứa cuối hàng này và đầu hàng tiếp theo.

| Tình huống | Hành vi |
| --- | --- |
| Còn credit và chưa nhận hết frame | in_ready có thể lên độc lập in_valid |
| Đã nhận beat cuối frame, FIFO chưa ghi hết | Hạ quyền nhận frame kế; đợi written-last và FIFO rỗng |
| A written xong | Báo a_written; mở pha nhận B đúng descriptor |
| B written xong | Báo b_written; chuyển quyền cổng sang reader |
| Metadata beat sai | Native error code 2; không ghi beat sai |
| Thiếu beat | Chờ input; core không có watchdog riêng, watchdog hệ thống theo §12.3 |

FIFO full+pop có thể nhận thay entry cùng cạnh, nhưng quyền nhận còn bị chặn bởi descriptor/frame. Empty+push không tạo pop xuyên FIFO trong cùng cạnh. Reset/native fatal clear count/valid; array SRAM giữ dữ liệu nhưng dữ liệu cũ không còn validity.

**Yêu cầu:** [V2-IF-008/009](#req-v2-if-008), [V2-DMA-002](#req-v2-dma-002), [V2-BUF-001/002](#req-v2-buf-001), [V2-BANK-001/008/009](#req-v2-bank-001).

### 8.3. SRAM wrapper và chủ cổng

**Chức năng.** Wrapper cung cấp một array 128×32, một cổng 1RW, byte mask. Vùng word 0…63 lưu A-chunk; 64…127 lưu B-chunk. C context, slab và FIFO là storage khác. Hình 7 mô tả mux và read-tag; Hình 5a mô tả timing SRAM.

| Chân logic | Width | Nghĩa |
| --- | ---: | --- |
| ce / we | 1 / 1 | ce bật access; we=0 đọc, we=1 ghi |
| addr | 7 | Địa chỉ word 0…127 sau guard |
| din / dout | 32 / 32 | Dữ liệu một word; dout chỉ tiêu thụ với tag/valid tương ứng |
| wmask | 4 | Bit b cho phép ghi byte b; read đưa mask 0 |
| clk / rst_n | 1 / 1 | Clock chung; reset validity/control, không xóa array |

**Chọn owner.** LOAD_A/LOAD_B chọn loader. GATHER chọn reader. ISSUE/DRAIN/PACK_C/idle/reset không phát access IP. Owner là lựa chọn theo pha, không phải arbiter làm hai yêu cầu cùng cạnh thành hai access. Nếu hai chủ cùng yêu cầu trái hợp đồng, gate access sai và báo native code 3.

**Timing.** Read accepted tại E0 cho response tiêu thụ tại E1. Reader reserve nơi nhận và tag trước ce; có thể phát một read mỗi cạnh. Write không sinh read response và giữ dout cũ. Adapter không được thêm stage làm latency thành hai rồi vẫn quảng cáo một chu kỳ.

**Reset và binding.** ce bị gate khi reset; pending tag/valid clear. Cực tính và binding SRAM22 giữ như §5.3. RAM hệ thống có hai cổng P0/P1 và dung lượng khác, không dùng nhầm portlist của wrapper IP.

**Yêu cầu:** [V2-IF-006](#req-v2-if-006), [V2-BANK-001/002](#req-v2-bank-001), [V2-RST-002](#req-v2-rst-002).

### 8.4. Reader và slab toán hạng

**Chức năng.** Reader lấy word SRAM cần cho một K4, fan-out các byte vào slab 64 B và tạo bundle A/B cho các context live. Slab gồm A_slab[8][4] và B_slab[4][8] signed INT8. Trong một K4, một word được đọc một lần rồi dùng cho mọi context cần nó; baseline không giữ byte dư ngoài slab sang K4 kế.

| Kênh hoặc state | Nội dung |
| --- | --- |
| Descriptor vào | p 4, c 2, kbase 5 bit; valid/ready; nhận khi slab FREE |
| Cổng SRAM | Read addr 7 bit; response 32 bit ở chu kỳ kế tiếp, không có ready của array |
| Bundle tới Dot4 | A 64, B 64 bit; tag p 4 + c 2 + kbase 5 + context 4 = 15 bit |
| Theo dõi byte | required/have 32 bit cho A và 32 bit cho B; issued-word và pending-read tag |
| Điều kiện hoàn trả | Commit cuối K4; descriptor, slab và pending state không được tái dùng trước mốc này |

**Mapping và issue.** Lane ngoài rm/rn/rk nhận zero. Reader gom địa chỉ word duy nhất, phát theo thứ tự tăng dần A trước B. Với context(cm,cn), A lane 4i+kk lấy A_slab[2cm+i][kk]; B lane 2kk+j lấy B_slab[kk][2cn+j]. Context id=4cm+cn; cm tăng chậm hơn cn. Hình 3/7 và [ví dụ 2×3×5](#example-2x3x5) cho thấy mapping ở từng tầng.

| State logic | Công việc | Điều kiện chuyển |
| --- | --- | --- |
| FREE | Có thể nhận descriptor, tạo required/tag mới | Gather descriptor handshake → FILLING |
| FILLING | Reserve, issue read thiếu, thu response và fan-out | Đủ byte cần và các read cần đã trả → READY/ISSUING |
| READY/ISSUING | Issue context live; giữ bundle/tag khi Dot4 stall | Issue hết context của K4 → DRAINING |
| DRAINING | Giữ slab và theo dõi commit; không gather K4 kế | Result cuối K4 commit → FREE |

**Timing và lỗi.** Khi đã giữ chỗ cho response, reader có thể phát một read mỗi cạnh. Mỗi slab cần tối đa 22 read. Deadline K4 là 48 chu kỳ dưới điều kiện V2-BANK-004. Sai tag/context/issue bookkeeping do detector phát hiện phải sinh native code 3. Reset hoặc native fatal hủy valid của slab/pipeline. DMA fatal riêng giữ quy tắc về beat đã offer ở §12.

**Yêu cầu:** [V2-IF-006/009](#req-v2-if-009), [V2-BUF-001/002](#req-v2-buf-002), [V2-BANK-001/003/004](#req-v2-bank-003).

### 8.5. Datapath bốn Dot4

**Chức năng.** Một issue cập nhật microtile 2×2. Hai vector A 4 byte và hai vector B 4 byte được dùng chung để tạo bốn dot product. Mỗi Dot4 tính bốn tích signed INT8; tổng có dấu 18 bit. Hình 7 tách bốn lane và phép mở rộng dấu.

| Kênh | Payload và hợp đồng |
| --- | --- |
| Input ready/valid | A[63:0], B[63:0], tag 15 bit; chốt một issue tại handshake |
| Output ready/valid | Bốn result signed 18 bit, tổng 72 bit; tag đi cùng result |
| Pipeline | Hai stage, tối đa hai issue đang bay, tối đa một issue/cạnh |
| Reset/fatal | Clear valid/tag; kết quả epoch cũ không được commit |

Dot4(i,j) trả result lane 2i+j. Tích signed 16 bit được sign-extend lên 18 trước cộng; tổng 18 bit được sign-extend lên 32 trước cập nhật C. Trường hợp -128×-128 cần biểu diễn đúng giá trị dương; không cắt tổng Dot4 còn 16 hoặc 17 bit.

Không stall: issue E0, result-valid sau E1, accumulator commit E2. Khi downstream stall, stage giữ valid/payload/tag; producer chỉ đổi dữ liệu theo handshake. Sơ đồ số học không chốt thêm vị trí cắt register giữa từng multiplier/adder ngoài hợp đồng hai stage này.

**Yêu cầu:** [V2-MATH-001/003](#req-v2-math-001), [V2-IF-009](#req-v2-if-009), [V2-BUF-001](#req-v2-buf-001), [V2-BANK-003](#req-v2-bank-003).

### 8.6. Accumulator C và scoreboard

**Chức năng.** Lưu 16 context, mỗi context bốn INT32, tổng 256 B; tích lũy qua mọi K4/chunk của một panel. C không nằm trong SRAM toán hạng và không đọc C cũ từ RAM để khởi tạo.

| Giao tiếp/state | Ý nghĩa |
| --- | --- |
| Dot4 result | 72 bit result + tag 15 bit, ready/valid; commit đúng một lần |
| Scoreboard | 16 pending bit; cấm issue context đang pending và không reissue cùng cạnh commit |
| Điều khiển panel | Clear song song toàn C một lần trước panel; giữ qua chuyển K4/chunk |
| Packer read | read-index 6 bit và data 32 bit; panel_ready 1, p 4, rm/rn 4 mỗi trường |

Một commit cộng bốn result đã mở rộng dấu vào bốn lane của đúng context. Tag phải khớp panel/chunk/K4 và context live. Kết quả sai chủ, commit lặp hoặc context không hợp lệ gây native code 3. Các lane C ngoài rm/rn không được ghi RAM.

| Giai đoạn | C và quyền tái sử dụng |
| --- | --- |
| Bắt đầu panel | Clear một lần, đặt chủ panel mới |
| Tích lũy | Giữ giá trị qua tất cả K4/chunk; scoreboard bảo vệ cập nhật |
| Panel ready | K cuối đã commit và pipeline rỗng; cho packer đọc |
| Đang pack | Giữ toàn C khi FIFO gây backpressure |
| Pack cuối đã push | C context set FREE; FIFO giữ bản sao, không cần chờ RAM commit |

**Yêu cầu:** [V2-MATH-001](#req-v2-math-001), [V2-IF-009](#req-v2-if-009), [V2-BUF-001](#req-v2-buf-001), [V2-BANK-003/007](#req-v2-bank-007).

### 8.7. Packer và output FIFO

**Chức năng.** Duyệt q row-major trong panel, lấy một C INT32 và push một beat vào FIFO sâu 8. Một panel 64 word được pack/drain dần; không đòi FIFO chứa trọn panel.

| Kênh/state | Hợp đồng |
| --- | --- |
| C read | i=q//rn, j=q%rn; context=4(i//2)+j//2; lane=2(i%2)+j%2 |
| FIFO entry | data 32, keep 4, last 1 bit; keep luôn 0xF |
| Last | Chỉ beat cuối panel cuối có out_last=1 |
| q/đếm | q tăng tại push; counter kết thúc phải chứa 64, không wrap địa chỉ 6 bit |
| Native output | out_valid/data/keep/last từ head; out_ready đi ngược từ DMA |

| Count trước cạnh và sự kiện | Kết quả FIFO |
| --- | --- |
| Không push, không pop | Giữ count và entry |
| Push, không pop | Thêm một entry; count tăng 1 |
| Pop, không push | Trả head cũ; count giảm 1 |
| Push và pop | Tiêu thụ head cũ và nhận entry mới; count giữ |
| Full và pop | Cho phép push thay entry cùng cạnh, nếu upstream có valid |
| Empty và push | Nhận entry mới; không bypass thành out_fire cùng cạnh |
| Reset/native fatal | Clear validity/count, thắng push/pop |

FIFO giữ head khi out_valid và chưa out_ready. Packer giữ q/C nếu không thể push; C được trả sau push cuối panel, còn native done chỉ gắn với out_fire cuối job. DMA result slot có quy tắc khác FIFO: không nhận thay thế cùng cạnh free, xem §8.8.

**Yêu cầu:** [V2-DMA-002](#req-v2-dma-002), [V2-BUF-001/002](#req-v2-buf-002), [V2-BANK-007](#req-v2-bank-007), [V2-IF-008](#req-v2-if-008).

### 8.8. DMA input producer, output writer và memory issuer

**Chức năng.** DMA chuyển ma trận dense trong RAM hệ thống thành native frames và scatter C về đúng địa chỉ. Ba tiến trình phối hợp qua cache/pack/result slot, nhưng cùng dùng một request record và tối đa một outstanding của DMA. Hình 6 thể hiện đường dữ liệu và đường phản hồi.

| Kênh/storage | Dữ liệu và quyền sở hữu |
| --- | --- |
| Job snapshot vào | M/N/K/base/watchdog/range đã kiểm; bất biến trong job |
| Memory request | d_req_addr 32, write 1, wdata 32, wstrb 4; valid/ready 1 mỗi tín hiệu |
| Memory response | d_rsp_rdata 32, error 1; valid/ready 1 mỗi tín hiệu |
| Input pack tới core | in_data 32, keep 4, last 1; giữ payload đến in_fire |
| Output core tới result slot | out_data 32, keep 4, last 1; chỉ nhận khi slot rỗng và writer đúng panel |
| Cache | Một word 32 + tag địa chỉ 32 + valid; invalidate đầu mỗi A/B frame |
| Request record | Addr/write/wdata/wstrb; kind A_READ/B_READ/C_WRITE, p/c 8 bit mỗi trường; giữ tới response |
| Result slot | Một C beat 37 bit và tag panel/q; giữ tới write response |

**Input producer.** Duyệt panel/chunk theo §7.1. Tính địa chỉ byte trong RAM, đọc word chứa byte cần, lấy lane và ghép vào pack. A-chunk có thể nhảy K−rk byte giữa hàng; B-chunk nhảy N−rn. Cache hit không tạo read mới; miss reserve cache trước offer. Chỉ bắt đầu frame khi core mở credit; pack đủ 4 byte hoặc hết frame mới phát beat. Không nạp trước frame không có credit.

**Output writer.** Mỗi out_fire hợp lệ chốt một C word. Địa chỉ write là C_BASE+4((m0+i)N+n0+j), wstrb=0xF. p_accept/q_accept cập nhật theo output handshake; p_commit/ack_words cập nhật theo write response OK. Writer chưa nhận panel kế trước commit panel hiện tại. Monitor quota quan sát out_valid độc lập out_ready, xem V2-DMA-004.

| State request record | Hành động | Chuyển trạng thái |
| --- | --- | --- |
| FREE | Khi còn được phát request, chọn C write đã sẵn sàng trước input read có reservation. Kiểm object, hướng và địa chỉ trước khi đưa request lên chân | Một request đã hiện trên chân phải tuân quy tắc OFFER từ cạnh đó |
| OFFER | Giữ `d_req_valid` và toàn bộ payload. Nếu ready=0 thì record còn nguyên, kể cả qua cạnh first fatal | `mem_req_fire` chuyển đúng record sang OUTSTANDING. Reset chung hủy offer |
| OUTSTANDING | Giữ kind, địa chỉ và p/c/q của request đã nhận | `mem_rsp_fire` khớp owner lấy record trước cạnh rồi mới giải phóng. Trong fatal/drain chỉ trả nợ. Reset chung hủy epoch ở cả hai đầu |

Trong ENV tích hợp, `c_rsp_ready=d_rsp_ready=1` ở mọi cạnh ngoài reset, kể cả khi DMA fatal. Với cả read và write, request nhận ở E0 phải có response đúng owner ở E1 và handshake tại E1. Chính master đó được phát request kế sớm nhất ở cạnh sau cạnh thu response, tức E2 nếu response fire ở E1. P0 có thể phục vụ master kia ngay E1. Pack/result slot chưa nhận beat thay thế cùng cạnh giải phóng. C writer có đường tới RAM độc lập với input stall và tôn trọng read đang offer.

Ở biên fabric có `c_rsp_ready` hoặc `d_rsp_ready` đưa ra để nối đối tác, nếu ready thấp thì server giữ `rsp_valid`, owner, `rsp_error` và `rsp_rdata` của response cho đến handshake hoặc reset chung. Giữ credit của slot P0 hoặc guard tương ứng, tránh ghi đè response và không cho cùng request hoàn tất hai lần. Dưới backpressure, E1 là cạnh response đầu tiên phải có valid nếu backend vẫn đúng latency. Một backend trì hoãn cả valid là ca tiêm lỗi để kiểm timeout/drain, ngoài ENV latency cố định. Counter số 5 `MEM_WAIT_CYCLES` lấy mẫu trước cạnh trong cửa sổ §14.2, gồm cả cạnh first fatal. Tăng **một** nếu `(d_req_valid && !d_req_ready) || (outstanding && !mem_rsp_fire)`, ngược lại tăng 0. `outstanding` là nợ RAM đã accept của DMA. Chờ response khi `d_req_valid=0` vẫn được đếm.

Trong đối chứng TK64 A-only `reload` tại nguồn `8b37043`, bảng `issuer/paired.csv` có 17 cặp chỉ đổi lịch issuer. Ở 32×32×64, toàn lời gọi E1 mất 37.592 chu kỳ và E2 mất 37.564 chu kỳ. Baseline của hợp đồng này dùng E2. [Bằng chứng phản biện](evidence/DA20261-r44-bang-chung-phan-bien.zip)

**Fatal.** Từ cạnh lỗi, cấm tạo offer RAM, command hoặc input beat mới cho job. Một result slot chưa từng phát write sẽ không được phát write trong drain. Các offer đã hiện và các fire ngay cạnh lỗi tuân [V2-ERR-004](#req-v2-err-004).

**Yêu cầu:** [V2-DMA-001/002/003/004/005](#req-v2-dma-005), [V2-IF-003/004](#req-v2-if-004), [V2-BUF-001/002](#req-v2-buf-002), [V2-DONE-001](#req-v2-done-001), [V2-ERR-004](#req-v2-err-004).

### 8.9. APB register block và job controller

**Chức năng.** Cung cấp programmer’s model, preflight/snapshot, ownership, counters, diagnostics và IRQ. Đây là controller hệ thống; STATE trong STATUS không phải state của scheduler GEMM.

| Giao tiếp/state | Nội dung |
| --- | --- |
| APB slave | PADDR 12, PWDATA/PRDATA 32, PSTRB 4; các control/response 1 bit |
| Native command | cmd_m/n/k 16 bit mỗi trường; cmd_valid giữ tới cmd_ready |
| Native status vào | busy/done/error 1 bit mỗi tín hiệu, error_code 4 bit |
| Progress từ DMA | Memory/input/output handshakes, panel commit, request liability; kênh logic |
| Guard configuration | Snapshot các rounded range RA/RB/RC và lock lifetime; kênh logic tới CPU/fetch guards |
| IRQ ra | irq_gemm = rst_n && OR(IRQ_PENDING & IRQ_ENABLE) |

**Hoạt động.** APB hoàn tất ACCESS không wait ngoài reset. Ghi staging chưa kiểm giá trị toàn job; effective START mới kiểm admission và cấu hình. START hợp lệ chốt snapshot, clear kết quả job cũ, lấy lock và chuyển CMD_PENDING. Sau cmd_fire mới cho DMA đọc RAM. APB read lấy giá trị trước cạnh nên completion cùng cạnh xuất hiện ở lần đọc sau.

**Đồng thời.** APB read hợp lệ lấy giá trị trước cạnh. Quyền ghi, effective START và W1C cũng xét trên transfer hiện tại. Ghi thất bại không ack IRQ. Reset chung thắng mọi cập nhật. Với job đang chạy, fatal mới chặn `panel_commit/job_complete` nhưng vẫn ghi nhận các handshake đã xảy ra. HW set thắng W1C theo từng bit. START bị lỗi admission ở cạnh `job_complete` vì BUSY trước cạnh còn bằng 1. CFG_REJECT qua preflight phát IRQ_ERROR tại chính ACCESS trả PSLVERR. Runtime fatal giữ khóa tới reset.

**Tra cứu:** §6 quy định register/masks; §10 quy định STATE và precedence; §11 quy định completion/IRQ; §12 quy định lỗi/watchdog; §14.2 quy định counters. Hình 8a và 5c minh họa vòng đời job và completion.

**Yêu cầu:** [V2-REG-001/002/003/004/005](#req-v2-reg-004), [V2-JOB-001/003](#req-v2-job-003), [V2-DONE-002](#req-v2-done-002), [V2-IRQ-001](#req-v2-irq-001), [V2-WD-001](#req-v2-wd-001).

### 8.10. CPU memory adapter và instruction guard

**Chức năng.** Adapter chuyển một instruction load/store hợp lệ ở MEM/WB thành một request c_ và giữ CPU tới response; fetch guard bảo vệ P1. Hai đường này độc lập về tài nguyên nhưng cùng chịu các ràng buộc pipeline và ownership của hệ thống.

| Đường | Tín hiệu và xử lý |
| --- | --- |
| MEM/WB → adapter | Address/store data/size/sign/valid của instruction; các điểm nối source cụ thể ở §5.2 |
| Adapter → fabric | c_req_* và c_rsp_* có cùng widths/semantics với d_*; wstrb theo size/offset |
| Adapter → hazard/WB | w_dmem_ready_mux/i_dmem_ready, stall và o_wb_en như bảng §5.2; retire/trap một lần |
| Instruction fetch → P1 | Request có ready, response có valid/data/error tại E+1. FIFO giữ địa chỉ và bit lỗi/luồng cùng word đã nhận. |
| MMIO | APB bridge 32 bit và decoder cửa sổ đầy đủ, giữ thứ tự với giao dịch RAM |

**Các giai đoạn data access.** Kiểm alignment/size/range trước SRAM; capture context và issued latch; offer request và giữ nếu chưa được grant; chờ response; align/sign-extend read hoặc nhận lỗi rồi retire/trap một lần. Không phát store lặp khi pipeline đứng. Không gate request đã capture bằng chính stall PC nó tạo ra. Flush/IRQ không được xóa liability ngoài reset chung.

**Fetch và ownership.** Guard P1 kiểm đủ địa chỉ trước khi bật macro. IF chỉ dùng lỗi của các word bắt buộc cho lệnh còn sống và quy về `mcause=2, mepc=PC`. Fetch stalled do store cùng word được phát lại. Quyền RAM được kiểm độc lập cho các giao dịch CPU data nhập qua P0. [Bảng quyết định RVC và replay](#p1-r45)

**Reset.** Clear issued/context/valid cùng server response epoch. Request cũ không retire hoặc lặp lại sau reset. RAM phải có image firmware hợp lệ trước lấy lệnh; mô tả adapter không tự cung cấp boot path vật lý.

**Yêu cầu:** [V2-ARCH-004](#req-v2-arch-004), [V2-IF-005](#req-v2-if-005), [V2-MEM-001/005/007](#req-v2-mem-007), [V2-RST-003](#req-v2-rst-003), [V2-SW-003](#req-v2-sw-003).

### 8.11. RAM fabric, arbiter và system RAM wrapper

**Chức năng.** Phân xử CPU-data/DMA lên P0, trả response đúng owner và giữ collision contract với instruction P1. Một không gian 4096×32 có P0 1RW và P1 1R; phân vùng địa chỉ không tạo thêm cổng vật lý.

| Cổng/state | Hợp đồng |
| --- | --- |
| Hai master data | c_req/c_rsp và d_req/d_rsp theo §5.2; mỗi master tối đa một outstanding |
| P0 | ce/we 1, word addr 12, din/dout 32, wmask 4; một access/cạnh |
| P1 | Request byte address 32 từ IF, handshake/response theo V2-MEM-007. Macro chỉ nhận CE/word-addr[11:0] khi lookup vật lý hợp lệ. |
| Response state | Một response slot P0 cùng owner; guard-error slot riêng mỗi master; tổng fabric không quá hai outstanding |
| Arbiter | Turn CPU sau reset; mỗi SRAM acceptance đổi turn sang master còn lại |

Khi P0 có credit, một requester hợp lệ được grant; cả hai hợp lệ thì grant turn. Guard-error không dùng array/turn và có thể cùng cạnh master kia access P0. P0 có thể nhận master khác tại cạnh response cũ được consume; response cũ vẫn thuộc owner trước cạnh. Nếu response stall ngoài ENV, giữ owner/data và gate P0 tới consume.

Successful write có hiệu lực trước response OK. Read P0 sau write đã ack thấy giá trị mới. Read/read cùng word trên P0/P1 được phép. Khi CPU store hợp lệ thực sự handshake trên P0 và trùng word với lookup P1 hợp lệ, ghi P0 tiến triển và lookup P1 được phát lại. Nếu P1 bị guard từ chối thì trả lỗi qua kênh P1 và không bật CE. [Cạnh chấp nhận và mask](#p1-r45)

**Reset và tiến triển.** Reset clear response-valid/owner và turn, không xóa array. Cận grant G=4 và latency L=1 dùng đúng ENV ở §9. Macro vật lý 16 KiB, timing và wrapper binding vẫn phải có bằng chứng riêng ở §17.3.

**Yêu cầu:** [V2-MEM-006/007](#req-v2-mem-006), [V2-IF-004/006](#req-v2-if-004), [V2-ARB-001/002](#req-v2-arb-001), [V2-RST-003](#req-v2-rst-003).



<a id="s9"></a>

## 9. Phân xử CPU/DMA và tính tiến triển

<a id="req-v2-arb-001"></a>

**V2-ARB-001 — Grant cổng P0 dùng chung (SPEC).** PHẢI có một round-robin arbiter hai master CPU-data/DMA; reset turn=CPU. Khi P0 có credit và một request hợp lệ thì grant request đó; cả hai hợp lệ thì grant turn. Mỗi acceptance SRAM đổi turn sang master còn lại. Khác địa chỉ không tạo grant đồng thời. P1 fetch không tranh turn P0 và DMA không được dùng P1.

P0 có thể grant tại cạnh response cũ được consume; owner mới chỉ có hiệu lực sau cạnh, response trước trả owner trước. Guard-error được accepted bằng slot lỗi riêng của master, không dùng P0, không đổi turn. Response stall ngoài ENV giữ P0 busy tới consume. Không cấp CPU ưu tiên tuyệt đối hoặc giữ P0 cho toàn job.

| Cạnh | P0, ban đầu turn CPU | P1 |
| --- | --- | --- |
| E0 | CPU accepted P0, DMA tiếp tục giữ offer | Fetch phù hợp có thể accept đồng thời, trừ collision với store đã grant cùng word. |
| E1 | CPU response; DMA accepted | Fetch không chiếm cổng dữ liệu |
| E2 | DMA response, CPU có thể accepted khi offer lại | P1 nhận đúng response theo cạnh lookup thực sự được accept. |

Dưới ENV fixed-latency 1, response luôn ready và clock liên tục, giữ cận bảo thủ G=4 chu kỳ từ offer hợp lệ có credit đến acceptance, L=1 đến response. Một master giữ offer không bị quá một grant đối thủ vượt trước tại arbitration opportunities. Cận không bao gồm decode/pipeline CPU hoặc firmware ISR. Ownership khóa footprint buffers, không khóa toàn RAM; P0 còn phục vụ địa chỉ CPU không bị khóa.

<a id="req-v2-arb-002"></a>

**V2-ARB-002 — Thứ tự và visibility (SPEC).** P0 PHẢI giữ thứ tự acceptance toàn cục cho CPU-data và DMA. Mỗi master giữ thứ tự riêng, write có hiệu lực trước response OK và CPU retire sau response. Read P0 accepted sau write đã ack thấy dữ liệu mới. P1 được replay do cùng word phải quan sát word sau khi áp byte mask của store. Phần mềm giữ mã không tự sửa và layout tách các đối tượng sống theo V2-MEM-007.

Guard CPU kiểm toàn word trước array và trả lỗi hữu hạn mà không làm hỏng job. Mọi access P0 phải căn 4 và thuộc 0…0x3FFC; allocation đi qua mốc 4 KiB không tạo bank-switch, alias hoặc grant bổ sung. Physical macro decomposition nếu có phải giữ đúng thứ tự và visibility này.

<a id="req-v2-live-001"></a>

**V2-LIVE-001 — Không tạo vòng chờ (SPEC/ENV).** Output drain PHẢI độc lập input-ready. Result slot rỗng và panel writer được phép nhận thì out_ready không chờ cache/input/CPU ack. Slot đầy tạo C write ưu tiên; response luôn có nơi nhận. Chunk đang dùng hạ input-ready nhưng compute tiêu thụ A/B; nếu compute chờ C context, pack/output có đường drain; nếu output chờ RAM commit, issuer/response hoạt động độc lập. Không giữ quyền chunk hoặc C context để chờ một A/B read mà chính tài nguyên đó đang chặn.

Mỗi thao tác byte/cache/pack không bị bus/native stall phải được phục vụ trong tối đa 2 chu kỳ; tổng chuyển control phụ giữa hai cơ hội progress không quá D=16 chu kỳ. Cận core ở §7.3, grant/response ở trên và WD ở §12 là các nghĩa vụ logic định lượng. Thành công hữu hạn giả định không reset/fault, clock chạy, response always-ready, memory và core đúng hợp đồng. Nếu backend không trả hoặc môi trường giữ rsp_ready0, vẫn phải giữ offer/response/liability; không cam kết success và không giả lập response để thoát lỗi.

<a id="s10"></a>

## 10. Vòng đời job và sự kiện đồng thời

![Hình 8. Vòng đời job và các pha core](spec/figures/06_FSM.png)

**Hình 8 — Hai lớp điều khiển.** (a) STATE quan sát được của hệ thống; (b) các pha scheduler và slab của core. DMA_PHASE là giá trị chẩn đoán có ưu tiên, không phải FSM tuần tự thứ ba. [Xem vector](spec/figures/06_FSM.svg).

<a id="req-v2-job-001"></a>

**V2-JOB-001 — State và số job (SPEC).** Một accepted job PHẢI tồn tại từ admission tới success/reset; runtime fault không tự giải phóng nó. STATE là encoding quan sát được trong STATUS. Internal FSM có thể nhiều state hơn, nhưng phải ánh xạ duy nhất như bảng. Không có queued second job; CMD_PENDING chỉ là command của job đã lấy khóa.

| STATE | Encoding | BUSY/FATAL | Điều kiện vào / action | Điều kiện ra |
| --- | ---: | --- | --- | --- |
| IDLE | 0 | 0/0 | Reset; không buffer ownership | START hợp lệ → CMD_PENDING; config sai → CFG_REJECT |
| CMD_PENDING | 1 | 1/0 | Snapshot tồn tại, giữ cmd_valid và dimensions | `cmd_fire` khi không fatal → ACTIVE. Fatal → FAULT_DRAIN/HALT theo nợ RAM sau cạnh |
| ACTIVE | 2 | 1/0 | Feed/compute/drain/write/commit theo DMA_PHASE | `job_complete` → SUCCESS. Fatal chặn completion và chọn FAULT_DRAIN/HALT theo nợ RAM sau cạnh |
| SUCCESS | 3 | 0/0 | JOB_DONE=1, IRQ_DONE set, khóa trả, CURRENT=FF | START hợp lệ mới; config reject; reset |
| CFG_REJECT | 4 | 0/0 | ERROR=1, JOB_DONE=0, không có job mới | Được sửa staging cả khi ERROR còn pending. Sau ack, một START vẫn sai giữ CFG_REJECT. Accepted START → CMD_PENDING. Reset → IDLE |
| FAULT_DRAIN | 5 | 1/1 | Còn ít nhất một offer hoặc outstanding RAM của DMA sau cạnh. MEM_QUIET=0 | Trả hết nợ → FAULT_HALT ngay sau cạnh đó. Reset → IDLE |
| FAULT_HALT | 6 | 1/1 | Hết offer/outstanding RAM của DMA, MEM_QUIET=1. Core có thể còn command/beat treo | Chỉ reset chung |
| Reserved | 7…15 | Không được phát | Illegal encoding nội bộ → INTERNAL nếu detector hoạt động | Reset recovery |

<a id="req-v2-job-002"></a>

**V2-JOB-002 — DMA_PHASE khi hoạt động chồng lấp (SPEC).** Đây là giá trị chẩn đoán được suy từ các tiến trình, không phải FSM tuần tự cấm chúng chạy đồng thời. PHẢI chọn hàng ưu tiên đầu tiên đúng trong bảng sau; phase lấy pre-state cho ERR_INFO. Pulse commit được latch một chu kỳ nếu job vẫn ACTIVE.

| Phase | Mã | Điều kiện theo thứ tự ưu tiên |
| --- | --- | --- |
| NONE | 0 | Không ACTIVE, gồm CMD_PENDING và fatal |
| PANEL_COMMIT | 5 | Commit-pulse của cạnh trước, còn ACTIVE |
| WAIT_DONE | 6 | COMPLETED=TOTAL, chờ native flags/debt/input sạch |
| OVERLAP | 7 | Input producer còn frame chưa gửi xong và writer có result slot, C request, hoặc native out_valid |
| WRITE_C | 4 | Writer có công việc như trên, input producer đã INPUT_DONE |
| FEED_A | 1 | Input producer đang A-chunk, không điều kiện ưu tiên trên |
| FEED_B | 2 | Input producer đang B frame, không điều kiện ưu tiên trên |
| WAIT_CORE | 3 | ACTIVE, input hết nhưng chờ core output, chưa có writer work |
| Reserved | 8…15 | Không được phát |

FEED_A/FEED_B có thể phản ánh frame kế đang chờ credit khi core tính; baseline không ghi SRAM để prefetch lúc compute; software không suy core-idle từ phase. Khi input còn việc mà writer chưa có beat, phase phản ánh frame đang chờ, không chặn output-ready. Completion có thể chuyển thẳng SUCCESS, không buộc WAIT_DONE hiện một chu kỳ. PANELS.CURRENT là p_commit; p_in/p_accept không phải register API.

<a id="req-v2-job-003"></a>

**V2-JOB-003 — Ưu tiên cập nhật (SPEC).** Mọi bảng sau PHẢI dùng trạng thái trước cạnh để xét quyền APB/handshake, rồi cập nhật theo thứ tự này. Không được sử dụng ready/counter mới trong cùng cạnh để chấp nhận lệnh vốn không đủ điều kiện.

| Ưu tiên / trường hợp | Hành vi bắt buộc |
| --- | --- |
| 1. Reset active | Không handshake hữu hiệu. Reset control/valid/status theo §13 và hủy memory epoch toàn hệ |
| 2. Lấy mẫu các kênh | Chốt `mem_req_fire`, `mem_rsp_fire`, `cmd_fire`, `in_fire`, `out_fire` từ valid/ready trước cạnh. Chỉ response khớp request đã accepted mới trả được nợ. Write đã accepted có thể đã sửa RAM |
| 3. First fatal của job | Chọn một sự kiện theo §12.1, chốt cả bộ ERR_CODE/ADDR/INFO, đặt FATAL/ERROR/IRQ_PENDING.ERROR và xóa JOB_DONE. Chặn `panel_commit/job_complete` và việc phát RAM request, command, input beat mới sau cạnh |
| 4. START và ghi CFG | Xét pre-state. START/CFG khi ACTIVE vẫn bị từ chối ở cạnh hoàn tất. Effective START qua admission thì snapshot hoặc CFG_REJECT theo preflight |
| 5. Thành công bình thường | Response OK đúng record C cuối cho phép panel_commit. Completion xét tiến độ và nợ sau cạnh, `native_done_seen`, busy và cmd_ready trước cạnh, cùng monitor V2-DMA-004 |
| 6. W1C và IRQ_ENABLE | `pending_next=(pending & ~ack) OR events`. HW set thắng clear từng bit. IRQ_ENABLE mới chỉ tác động lên chân IRQ sau cạnh. W1C giữ nguyên ERROR/JOB_DONE và khóa |
| 7. Counters và snapshot đọc | Đếm các fire đã xảy ra trong cửa sổ §14.2, kể cả ở cạnh first fatal. PERF_LO lấy mẫu trước cạnh. Accepted START và reset khởi tạo theo quy định riêng |

Bảng trên quy định giá trị thanh ghi **sau cạnh**. Logic phát hiện lỗi không được hồi tiếp để rút valid/ready, xóa một fire đã hiện hoặc tạo vòng chờ tổ hợp `handshake → fatal_event → handshake`. Phải chặn việc nạp offer mới vào output của producer, kể cả khi CACHE/GATHER vừa đủ điều kiện phát, đồng thời bảo toàn offer đang stall. Ví dụ `mem_req_fire` cùng native error vẫn chuyển record sang outstanding và cần response. `out_fire` cùng metadata sai vẫn được đếm ở cổng, nhưng payload của beat đó bị bỏ.

| Tổ hợp cụ thể | Kết quả |
| --- | --- |
| Response OK đúng lúc WD_COUNT sắp hết | progress thắng timeout; không TIMEOUT |
| Response lỗi khớp record outstanding đúng cạnh WD_COUNT sắp hết | MEM_READ/MEM_WRITE lấy toàn bộ dữ liệu từ record trả về. Thu response. Chính handshake này đã là progress |
| Last C response OK cùng native error | Có thể C word đã được ghi; không panel_commit, không JOB_DONE; native error giữ |
| Last C response OK cùng out_valid dư, slot đầy trước cạnh | out_ready=out_fire=0 vẫn STREAM_META; thu response/xóa debt nhưng không tăng COMPLETED, không JOB_DONE; write accepted không rollback |
| WAIT_DONE đủ điều kiện success cùng out_valid dư, slot rỗng | STREAM_META thắng completion; beat nếu đã out_fire bị bỏ, không tạo C write, không JOB_DONE |
| Response lỗi khớp record hoặc native error cùng `out_excess` | Ưu tiên memory, rồi native, rồi STREAM_META. Mọi bit chẩn đoán đi theo sự kiện thắng. `out_excess` cùng lỗi keep/last hoặc done sai cũng chỉ tạo một bộ tag output |
| Response DMA vô chủ có hoặc không có `d_rsp_error` | Tạo ứng viên INTERNAL. Một request mới fire cùng cạnh vẫn để lại nợ của chính nó. Response vô chủ không thể trả nợ đó |
| IRQ ack cùng lỗi mới / done mới | Bit sự kiện tương ứng vẫn pending=1 |
| Runtime fault cùng IRQ_ENABLE write | Fault luôn chốt; chân IRQ sau cạnh theo enable mới |
| CFG write bị lỗi APB cùng progress/commit job | CFG không đổi; job tiếp tục/commit nếu không có lỗi runtime |
| Reset cùng write acceptance/response edge | Reset thắng, không coi là handshake; write accepted **trước** reset không được rollback |
| START ở SUCCESS khi IRQ_PENDING vẫn khác 0 | Reject không side effect, kể cả firmware định dùng START để ack |
| START qua admission sau W1C của CFG_REJECT | Nếu cấu hình vẫn sai thì đặt lại IRQ_PENDING.ERROR và giữ nguyên diagnostic đầu. Nếu hợp lệ thì xóa bộ đó, lấy snapshot mới và đặt JOB_CYCLES=1 |

<a id="req-v2-job-004"></a>

**V2-JOB-004 — Back-to-back và tính nguyên tử (SPEC).** Firmware PHẢI đọc/ack kết quả job trước, bảo đảm pending=0 và READY=1 rồi mới START tiếp. Không có thừa kế DIM/base snapshot ngầm: staging còn giá trị cũ nên có thể dùng lại có chủ ý, nhưng mỗi START luôn tạo snapshot mới. Mọi state ERROR fatal giữ READY=0, BUSY=1 đến reset dù memory đã quiet. Chính quy tắc này cùng reset epoch ngăn response cũ thay đổi job mới.

Nghiệm thu V2-JOB-004 trên RTL thực hiện r4.5 (`NOT_RUN`) dùng hai job tốt trong **cùng lần boot**, job đầu polling, job sau IRQ. Đổi dữ liệu A/B sao cho C kỳ vọng khác nhau, lưu shape, base và các byte A/B do firmware chuẩn bị trước mỗi accepted START. Mỗi job phải có đúng một `job_complete`, đủ số panel, trả khóa rồi MCU mới đọc và dùng C. W1C và kiểm pending=0 trước khi cấp START kế. Theo dõi PC của lệnh `lw`, địa chỉ, response CPU, giá trị nhận khi lệnh hoàn tất và cách firmware dùng dữ liệu. So đủ M×N word theo địa chỉ `C_BASE+4*(i*N+j)` và kiểm canary. Chữ ký do MCU tính có thể chứng minh chương trình đã dùng C. Giá trị testbench đọc thẳng từ RAM không chứng minh MCU đã thực hiện lệnh load.

Oracle dưới đây nhận `a`, `b` là hai dãy byte 0…255, đúng thứ tự hàng của **ảnh đầu vào** cho mỗi job. Mã tính độc lập với trace DMA, cách chia panel, gather và RAM kết quả. Mỗi số trong danh sách trả về là một signed INT32 theo thứ tự toàn ma trận. Khi so với word bus, dùng `giá_trị & 0xFFFFFFFF`.

```python
def golden_c(m, n, k, a, b):
    assert 1 <= m <= 32 and 1 <= n <= 32 and 1 <= k <= 128
    assert len(a) == m * k and len(b) == k * n

    def signed8(byte):
        return byte if byte < 128 else byte - 256

    result = []
    for i in range(m):
        for j in range(n):
            total = 0
            for u in range(k):
                total += signed8(a[i * k + u]) * signed8(b[u * n + j])
            result.append(total)
    return result
```

<a id="s11"></a>

## 11. Hoàn tất, tiến độ và ngắt

<a id="req-v2-done-001"></a>

**V2-DONE-001 — Panel commit (USER/SPEC).** Mỗi panel PHẢI có bộ đếm số element 32 bit đã được write response OK xác nhận, từ 0 tới rm×rn. Chỉ tăng khi response thuộc C write đúng panel, FATAL trước cạnh=0, fatal_event mới cùng cạnh=0 và không response error. `panel_commit` chỉ xảy ra tại cạnh response OK cuối khi đồng thời: đã thu đủ native beat đúng metadata; không còn element của panel trong result slot sau cạnh; không còn offer/outstanding khác của panel; FATAL trước cạnh=0 và fatal_event cùng cạnh=0, trong đó out_excess của V2-DMA-004 là một nguồn fatal_event. Phải xét monitor từ out_valid/count/quota trước cạnh trước khi chấp nhận commit, dù slot sẽ rỗng sau response. Tại cạnh đó tăng PANELS.COMPLETED đúng một lần, đặt LAST=p. Không tăng khi nhận C beat, khi offer write, khi SRAM vừa nhận request hoặc native done. Lỗi ở cạnh sau một panel_commit hợp lệ không giảm COMPLETED đã chốt; toàn C vẫn không hợp lệ ở API khi job fatal.

COMPLETED luôn ≤TOTAL≤16. Panel hoàn tất theo thứ tự p=0…P−1, LAST=COMPLETED−1 khi COMPLETED>0. Khi còn panel kế: CURRENT=p + 1; writer mở quyền nhận C panel kế sau bookkeeping. Input panel kế có thể đã nạp sau pack panel trước; credit core không phụ thuộc commit RAM này. Khi hết panel: CURRENT=0xFF. Core không cần biết counter RAM này. CPU không phải ack để tiếp tục.

<a id="req-v2-done-002"></a>

**V2-DONE-002 — JOB_DONE hệ thống (USER/SPEC).** Gọi t là cạnh `out_fire` của **đúng phần tử cuối job**, đủ quota và đúng keep/last. Cạnh được phép lấy mẫu xung `done` cho lần truyền đó là **t+1 duy nhất**. Với job còn hoạt động, `done=1` trước t+1 và chưa từng thấy done hợp lệ thì chốt `native_done_seen=1` tại t+1. Done sớm, trễ hoặc lặp (kể cả giữ mức 1 tới t+2) tạo STREAM_META khi job còn mở. Nếu thiếu xung ở t+1, cửa sổ vẫn đóng, không chốt seen. Job tiếp tục chờ watchdog hoặc reset. `WD_LIMIT=0` cho phép chờ vô hạn.

Controller chỉ phát `job_complete` đúng một lần khi đồng thời thỏa các điều kiện sau.

- Trước cạnh, STATE=ACTIVE, FATAL=0, `native_done_seen=1`, native `busy=0, cmd_ready=1`. Do seen chỉ có sau t+1 và `cmd_ready=0` trước t+1, cạnh success sớm nhất là **t+2**.
- Sau khi tính các handshake thật ở cạnh xét, mọi C write đã có response OK đúng record, `COMPLETED_next=TOTAL`, input đã gửi hết, command/pack/result slot rỗng và DMA hết offer/outstanding. Response OK cuối có thể chốt commit và hoàn thành job tại cùng cạnh nếu thỏa các điều kiện khác.
- Monitor kiểm tới và gồm cạnh này. `out_valid` dư vẫn được phát hiện khi `out_ready=0`. Mọi first fatal ở cạnh xét chặn commit/completion. Một xung done hợp lệ ở t+1 tự nó chưa đủ phát success.

Khi và chỉ khi đủ điều kiện, controller đặt STATE=SUCCESS, BUSY=0, JOB_DONE=1, IRQ_PENDING.DONE=1 và trả khóa sau chính cạnh đó. `JOB_DONE` giữ đến reset, accepted START mới hoặc config reject. W1C chỉ xác nhận pending. Nếu đã nhận đủ C nhưng native chưa trở về idle, job vẫn phải chờ. Một lỗi đến sau khi job đã đóng không hồi tố kết quả.

<a id="req-v2-irq-001"></a>

**V2-IRQ-001 — Pending, enable và ack (USER/SPEC).** Chân `irq_gemm` PHẢI là mức `rst_n && |(IRQ_PENDING & IRQ_ENABLE)`. DONE event là job_complete; ERROR event là config reject mới hoặc lần đầu vào fatal. Pending ghi nhận event dù enable=0. Mask không xóa pending; unmask nguồn đang pending nâng IRQ ngay sau cập nhật enable. W1C chỉ clear bit ghi 1 ở byte được strobe:

```text
ack = effective_write(IRQ_PENDING) & 0x3 nếu apb_ok write, ngược lại 0
events = (job_complete ? 1 : 0) | (new_error_event ? 2 : 0)
IRQ_PENDING_next = (IRQ_PENDING & ~ack) | events
```

`new_error_event` là first fatal của job đang chạy hoặc **mỗi** START đã qua admission nhưng trượt preflight. Trường hợp thứ hai phát event ngay tại `apb_fire` trả PSLVERR. Chỉ ghi W1C có `apb_ok` mới tạo `ack`. Một cổng APB không thể hoàn tất cả START và W1C ở cùng cạnh. Pending là cờ sự kiện, nên đọc STATUS, mask IRQ hay ERROR còn giữ mức 1 đều không tự tạo event. Sau first fatal, lỗi lặp hoặc response về trong drain giữ nguyên chẩn đoán và không tự đặt lại pending đã ack. Sau W1C của CFG_REJECT, một START tiếp tục sai đặt lại pending ERROR đúng một lần dù chẩn đoán vẫn thuộc lần reject đầu. Không có bit IRQ cho từng panel.

<a id="req-v2-irq-002"></a>

**V2-IRQ-002 — Nối MCU và ISR (SPEC/SOURCE).** IRQ PHẢI nối trực tiếp `irq_gemm` đến `i_ext_irq` trong common-clock; giữ hai FF đồng bộ đã có ở MCU. Với tín hiệu ổn định trước E0, `r_meta` lấy E0, `r_sync` thấy sau E1; CSR/hazard lấy giá trị mới ở cạnh tiếp theo. Không hứa số chu kỳ tới ISR cố định vì hazard hoãn IRQ khi memory busy. Source CSR đã xác minh hỗ trợ `mie[11]`, `mstatus[3]`, `mip[11]`, direct mtvec và `mcause=0x8000000B`. Firmware mẫu đã nhận IRQ trong mô phỏng. Trình tự phục vụ IRQ_ERROR có sai lệch đã đo ở [§17.4](#nghiem-thu-demo).

Firmware ISR PHẢI đọc IRQ_PENDING rồi STATUS, nếu ERROR đọc ERR_CODE/ADDR/INFO trước khi ack, nếu DONE kiểm JOB_DONE/ERROR/COMPLETED trước khi dùng C; ghi W1C đúng các bit đã xử lý. Đọc lại pending sau ack để không bỏ event mới. Ack không thay reset recovery. Đường IRQ có độ trễ hạ qua synchronizer, nên một lần vào ISR nữa với pending=0 là hợp lệ; ISR trả về an toàn, không START giả để hạ IRQ. Phần mềm đặt mtvec và context save/restore trước bật `mie[11]` và `mstatus[3]`, không giả định nesting. Nếu CPU đang treo trên một memory transaction không trả response, IRQ không bảo đảm ngắt được stall; phục hồi vẫn có reset ngoài toàn hệ.

Ở nhánh ERROR, MCU phải đọc IRQ_PENDING, STATUS rồi thu và lưu đủ `ERR_CODE`, `ERR_ADDR`, `ERR_INFO` trước lần W1C xác nhận ERROR. Trên trace APB phải thấy ba ACCESS đọc thành công ở `0x048`, `0x04C`, `0x050` trước ACCESS ghi `0x040` có bit 1 và strobe byte 0. Ngay cả khi ADDR_VALID=0 vẫn phải đọc ERR_ADDR để lưu đủ snapshot. Thứ tự này thuộc firmware. Phần cứng thực hiện mọi W1C hợp lệ dù phần mềm chưa đọc chẩn đoán. Ở CFG_REJECT, phần mềm ghi rõ bộ đã lưu mô tả lần reject đầu của chuỗi. Ở fatal, W1C giữ nguyên khóa và toàn bộ C vẫn không hợp lệ. Ca hai panel ở nguồn `8b37043` ghi W1C tại chu kỳ 2.337, rồi mới đọc ERR_CODE tại 2.379. Trace kết thúc ở 2.400, thiếu cả ERR_ADDR và ERR_INFO trước W1C. Xem `probes/logs/irq.log`. [Bằng chứng phản biện](evidence/DA20261-r44-bang-chung-phan-bien.zip)

<a id="s12"></a>

## 12. Lỗi, watchdog và phục hồi

<a id="loi-r45"></a>

### 12.1. Phân loại và chẩn đoán

<a id="req-v2-err-001"></a>

**V2-ERR-001 — Policy lỗi (SPEC).** PHẢI phân biệt ba lớp:

| Lớp | Báo lỗi | Ảnh hưởng job/C | Phục hồi |
| --- | --- | --- | --- |
| APB access/admission sai (offset, quyền, reserved, busy, pending chưa ack, snapshot HI chưa hợp lệ) | PSLVERR ở ACCESS, PRDATA=0; MCU có thể trap | Không đổi job, không IRQ_ERROR/ERR_CODE của DMA; không side effect lệnh | Xử lý trap/sửa truy cập; không cần reset DMA |
| START đủ điều kiện nhưng cấu hình không hợp lệ | PSLVERR và first config diagnostic + IRQ_ERROR | Không nhận job/native cmd, không memory request, không ghi C; không FATAL | Sửa staging, ack pending, START lại; không cần reset |
| Runtime fault sau accepted START | ERR_CODE/ADDR/INFO first-error, ERROR=FATAL=1, IRQ_ERROR; không PSLVERR tự phát nếu APB đang đọc hợp lệ | JOB_DONE=0, ngừng launch; C không hợp lệ; BUSY giữ 1 | Drain memory liability khi có response rồi vẫn chờ reset chung |

CPU truy cập buffer bị khóa là load/store bus error của CPU; vì quyền đã bị chặn trước RAM, không làm DMA job lỗi. Lỗi CPU không được âm thầm biến thành thành công hoặc ghi sai buffer.

<a id="req-v2-err-002"></a>

**V2-ERR-002 — Mã lỗi và dữ liệu liên quan (SPEC).** Mỗi sự kiện có đúng một bộ gồm CODE, ERR_ADDR và toàn bộ ERR_INFO. Sau reset hoặc accepted START, cả ba thanh ghi đều đọc 0 cho tới khi có lỗi. Khi lấy lỗi, dùng cách ghép sau. Các phép dịch trong công thức là trên số nguyên không dấu đủ 32 bit.

```text
ERR_INFO = (CHUNK << 24) | (PANEL << 16) | (PHASE << 12)
         | (ACCEPTED << 10) | (WRITE << 9) | (ADDR_VALID << 8)
         | (NATIVE_CODE << 4) | SOURCE
```

Bit 11 luôn bằng 0. NATIVE_CODE chỉ lấy mẫu `error_code[3:0]` khi NATIVE thắng. Với mọi nguồn khác, NATIVE_CODE=0. Khi ADDR_VALID=0, ghi ERR_ADDR=0. PHASE của lỗi runtime là DMA_PHASE trước cạnh phát hiện lỗi. Config reject dùng SOURCE=1, PHASE=0, PANEL=CHUNK=0xFF, WRITE=ACCEPTED=0, địa chỉ theo bảng dưới.

PANEL và CHUNK là hai trường unsigned 8 bit. Trước khi đóng gói, so cursor với giới hạn ở đủ độ rộng chứa cả giá trị đã hết. Gọi `panel_commit_live` là có job đã nhận và `0 <= p_commit < TOTAL` trước cạnh. Panel dự phòng bằng `p_commit` khi điều kiện này đúng, bằng 0xFF trong mọi trường hợp còn lại. Quy tắc này bao gồm CMD_PENDING đã lấy snapshot và WAIT_DONE đã commit hết. Với lỗi native/nội bộ có descriptor xác định duy nhất của chính sự kiện, lấy p/c hợp lệ từ descriptor đó, dùng 0xFF cho chunk không áp dụng. Khi chỉ biết chân error/code hoặc không quy được về một descriptor còn hợp lệ, dùng panel dự phòng và CHUNK=0xFF. Không suy tag từ một cursor đang thay đổi ở tiến trình khác.

**Ví dụ giải mã toàn bộ chẩn đoán.** Job 8×9×32 đã nhận 72/72 word C. Một `out_valid` dư trùng response OK của write C cuối ở pha WRITE_C. STREAM_META thắng, ghi `ERR_CODE=0x13`, `ERR_ADDR=0`, **`ERR_INFO=0xFFFF4004`**. CHUNK[31:24]=0xFF vì lỗi output, PANEL[23:16]=0xFF vì đã hết output, PHASE[15:12]=4, bit 11=0, ACCEPTED[10]=WRITE[9]=ADDR_VALID[8]=0, NATIVE_CODE[7:4]=0 và SOURCE[3:0]=4. Thu response của write cũ nhưng chặn commit panel 1. Sau cạnh, `COMPLETED=1`, `TOTAL=2`, `LAST=0`, `CURRENT=1`, `JOB_DONE=0` và không còn nợ RAM nên vào thẳng FAULT_HALT. Ở source `8b37043`, trace ghi đủ 72 write nhưng trả `ERR_INFO=0x00014004`. Giá trị phải so trong r4.5 là cả word `0xFFFF4004`. Xem `probes/logs/irq.log`. [Bằng chứng phản biện](evidence/DA20261-r44-bang-chung-phan-bien.zip)

| CODE | Tên | Điều kiện | SOURCE / ADDR / phục hồi |
| --- | --- | --- | --- |
| `0x00` | NONE | Không lỗi | Tất cả diagnostic=0 |
| `0x01` | BAD_DIM | M/N/K ngoài miền, ưu tiên M → N → K | Config, không địa chỉ; sửa/ack/START |
| `0x02` | BAD_ALIGN | Base A/B/C không căn 8 | Config; ERR_ADDR=base đầu tiên sai; ADDR_VALID=1 |
| `0x03` | BAD_RANGE | Footprint overflow hoặc ngoài RAM hệ thống 16 KiB | Config; ERR_ADDR=base của object sai (không phải end bị wrap), ADDR_VALID=1 |
| `0x04` | OVERLAP | RA/RB/RC giao nhau | Config; ERR_ADDR=base object thứ hai trong cặp kiểm đầu tiên (B cho A–B, C cho A–C/B–C); ADDR_VALID=1 |
| `0x05` | BAD_WD | WD_LIMIT khác 0 nhưng <4096 | Config, không địa chỉ |
| `0x10` | MEM_READ | `mem_rsp_fire` có error cho record A_READ/B_READ đã accepted và khớp owner/epoch | SOURCE=2. ERR_ADDR, PANEL và CHUNK lấy từ record đang trả response. ADDR_VALID=1, WRITE=0, ACCEPTED=1 |
| `0x11` | MEM_WRITE | `mem_rsp_fire` có error cho record C_WRITE đã accepted và khớp owner/epoch | SOURCE=2. ERR_ADDR và PANEL lấy từ record đang trả response, CHUNK=0xFF. ADDR_VALID=WRITE=ACCEPTED=1 |
| `0x12` | NATIVE | Trong job đã nhận, lấy mẫu `error=1` với bất kỳ mã nào, kể cả 0, hoặc encoding status dành riêng 4…15 | SOURCE=3. Giữ nguyên bốn bit native của nguồn thắng. Tag theo descriptor hoặc panel dự phòng. ERR_ADDR và ba cờ truy cập bằng 0 |
| `0x13` | STREAM_META | Keep/last/index sai tại `out_fire`, `out_excess` tại `out_valid` kể cả stall, hoặc done sớm/trễ/lặp | SOURCE=4. PANEL=`p_accept` trước cạnh nếu `0 <= p_accept < TOTAL`, nếu không bằng 0xFF. CHUNK=0xFF ở **mọi pha** và với **mọi** lỗi output/done. ERR_ADDR và ba cờ truy cập bằng 0 |
| `0x14` | INTERNAL | Response vô chủ hoặc mơ hồ, AGU sai trước offer, invariant/tag/index/encoding nội bộ bị vi phạm | SOURCE=4. Chỉ lỗi của ứng viên AGU trước offer mới có thể mang địa chỉ dự định, theo quy tắc dưới đây. ACCEPTED=0 |
| `0x15` | TIMEOUT | WD_LIMIT khác 0 và đủ số cạnh không progress của §12.3 | SOURCE=5. Nếu có offer hoặc outstanding, lấy tag, địa chỉ và hướng của chính record. Nếu không có record thì dùng panel dự phòng, CHUNK=0xFF, ERR_ADDR=0 và cả ba cờ bằng 0 |

**Response.** Khi có `d_rsp_valid`, xác định trước hết có đúng một record DMA **đã accepted trước cạnh** khớp với response đó hay không. Chỉ khi khớp và có `mem_rsp_fire` mới dùng `d_rsp_error` để phân loại MEM_READ/MEM_WRITE. Fabric giữ owner, mỗi master có tối đa một nợ và reset chung hủy epoch ở cả hai đầu. Không thêm ID vào giao diện. Dùng record đang trả về trước khi xóa nó hoặc đổi owner của P0. Response DMA không có nợ khớp, dù `d_rsp_error=0` hay 1, tạo INTERNAL. Hai nguồn cùng tự nhận là response của một nợ cũng tạo INTERNAL. Nếu cổng response đang stall, valid vô chủ vẫn là vi phạm, nhưng chưa có fire và không xóa nợ. Sự kiện này mang panel dự phòng, CHUNK=0xFF, ERR_ADDR=0, ADDR_VALID=WRITE=ACCEPTED=0. Không ghép nó với request mới fire cùng cạnh. Response thực sự của CPU thuộc cổng CPU và không tham gia bộ chọn lỗi DMA.

**AGU trước offer.** Chỉ gắn metadata cho đúng ứng viên mà issuer đang xét. Nếu phép tính đủ rộng cho một địa chỉ bus dự định xác định và biểu diễn được trong 32 bit, chụp đúng giá trị đó dù sai range/căn chỉnh, ADDR_VALID=1, WRITE=1 chỉ khi biết đây là C write. Nếu không xác định được địa chỉ hoặc phép tính tràn 32 bit, ERR_ADDR=0 và cả ba cờ bằng 0. Ứng viên sai chưa bao giờ được phát request nên ACCEPTED luôn bằng 0. Chỉ dùng p/c khi descriptor của ứng viên xác định và các chỉ số còn hợp lệ. Mọi INTERNAL khác dùng tag theo sự kiện như đã nêu, ERR_ADDR=0 và cả ba cờ bằng 0.

**TIMEOUT.** Một record là offer đã thấy `d_req_valid` hoặc nợ đã `mem_req_fire` đang chờ response. Một C word trong slot chưa từng offer không phải record RAM. Với record, ADDR_VALID=1, ERR_ADDR là địa chỉ word đã giữ, WRITE theo kind, PANEL theo tag. A/B lấy CHUNK của frame, C lấy CHUNK=0xFF. Với C write đang offer nhưng chưa accepted, `[10:8]={ACCEPTED,WRITE,ADDR_VALID}=3'b011`. Khi write đã accepted mà thiếu response, ba bit là `3'b111`. Với read, hai trường hợp lần lượt là `3'b001` và `3'b101`. Ở biên có backpressure, `d_rsp_valid=1, d_rsp_ready=0` vẫn để record ở OUTSTANDING. Nếu hết hạn tại đó, TIMEOUT lấy record này. Một request hoặc response fire ở cạnh ngưỡng tạo progress nên TIMEOUT không thắng cạnh đó. Khi đã hết panel, không có record và PHASE=WAIT_DONE (6), TIMEOUT có `ERR_ADDR=0, ERR_INFO=0xFFFF6005`.

<a id="req-v2-err-003"></a>

**V2-ERR-003 — First-error và đồng thời (SPEC).** Reset chung có ưu tiên cao nhất, xóa cả bộ. Ngoài reset, trên cạnh first fatal của job, lập các ứng viên từ các tín hiệu đủ điều kiện và record trước cạnh, rồi chọn đúng **một sự kiện** theo thứ tự `MEM_READ/MEM_WRITE với nợ khớp > NATIVE > STREAM_META > INTERNAL > TIMEOUT`. Ghi nguyên tử CODE/ADDR/INFO của sự kiện đó, kể cả mọi bit bằng 0. Sau cạnh, cả ba thanh ghi phải cùng chỉ một nguyên nhân dù có nhiều nguồn báo đồng thời. Không OR các cờ độc lập và không lấy NATIVE_CODE, địa chỉ hay tag của nguồn thua.

Trong cùng một lớp, áp dụng các quy tắc sau để xác định duy nhất dữ liệu chẩn đoán.

- MEM có đúng một record DMA đang trả response. Kind của record quyết định READ/WRITE. NATIVE có đúng một cặp `error/error_code` trên chân. TIMEOUT có đúng một sự kiện watchdog.
- Với STREAM_META, kiểm quota, keep/last/index và thời điểm done cùng dùng một bộ `PHASE, p_accept hoặc 0xFF, CHUNK=0xFF`, không có địa chỉ. Hai hay nhiều lý do cùng đúng vẫn cho cùng một bộ bit, kể cả khi `out_fire` làm `p_accept` tăng **sau** cạnh.
- Với nhiều INTERNAL cùng cạnh, ưu tiên response vô chủ/mơ hồ, kế đến lỗi kiểm tra trước offer của ứng viên issuer đã chọn, cuối cùng là các invariant khác. Issuer chọn C write đủ điều kiện trước read của frame A hoặc B hiện hành. Khi không thể xác định duy nhất một ứng viên theo lịch này, dùng bộ INTERNAL mơ hồ (panel dự phòng, CHUNK=0xFF, địa chỉ và ba cờ bằng 0). Các invariant còn lại chỉ được mang tag khi tất cả detector cùng chỉ đúng một descriptor của sự kiện. Nếu chúng bất đồng hoặc thiếu descriptor, dùng cùng bộ mơ hồ.

APB access lỗi hay START không qua admission không tham gia bộ chọn runtime. Với CFG_REJECT, thứ tự trong một lần kiểm là thứ tự §6.4, còn giữa các lần reject thì **giữ bộ của lần đầu** qua cả sửa staging lẫn W1C. Accepted START xóa nguyên bộ trước khi job mới có thể phát sinh lỗi runtime. Với first fatal của job, giữ bộ tới reset chung. W1C, đọc MMIO, lỗi muộn trong drain và một `cmd_fire` muộn đều không đổi các bit đó.

**Đối chiếu ngày 2026-11-19.** Bảng dưới ghi quan sát trên source `8b37043`. Các ca `edges` dùng controller/issuer hoặc core ở biên khối. Ca `feed` dùng SoC với ELF và xung done tiêm vào. Toàn bộ phép kiểm nghiệm thu trên RTL thực hiện hợp đồng r4.5 vẫn là **`NOT_RUN`**. Tên các entry và mã thoát gốc có trong `directed/observations.json`. [Bằng chứng phản biện](evidence/DA20261-r44-bang-chung-phan-bien.zip)

| Entry trong ZIP | Quan sát tại `8b37043` | Kết quả yêu cầu khi kiểm r4.5 |
| --- | --- | --- |
| `directed/edges-0.log` | WD_COUNT=4096, STATE=5 dù quiet=1 | Ngay sau cạnh timeout hết nợ RAM phải có STATE=6 |
| `directed/edges-1.log` | STREAM_META cùng hạn watchdog cho CODE=0x13 nhưng SOURCE=5 | SOURCE=4, cả INFO thuộc lỗi stream |
| `directed/edges-2.log` | CMD_PENDING bị timeout trong khi cmd_ready=0, cmd_valid hạ | Command cũ giữ valid và dimensions tới fire/reset chung |
| `directed/edges-3.log` | Read 0x1000 đã accepted, thiếu response, sau 4.096 cạnh trả ERR_ADDR=0 và counter số 5 bằng 0 | ERR_ADDR=0x1000, ba cờ [10:8]=101, MEM_WAIT_CYCLES=4.096 và còn nợ trong FAULT_DRAIN |
| `directed/edges-4.log` | Response vô chủ có err=0 lại cho CODE=0x10 | INTERNAL, SOURCE=4, ERR_ADDR=0, ba cờ bằng 0 |
| `directed/edges-5.log` | Sau command M=0 rồi command 1×1×1, chỉ một handshake, cmd_ready=0, error_code=1 | Command hợp lệ kế tiếp phải handshake và xóa code 1 ngay trong cùng lần boot |
| `directed/edges-6.log` | C write 0x3000 trả error cùng native code 2, ERR_INFO=0x00001722 | MEM_WRITE, địa chỉ 0x3000, NATIVE_CODE=0, CHUNK=0xFF và ba cờ [10:8]=111 |
| `directed/feed-0.log`, `directed/feed-1.log` | Cả hai đều có in_valid từ 0 lên 1. Ở ca 1, beat mới fire sau khi đã chốt fatal | Ca đối chứng phát beat bình thường. Ca fatal không được công bố beat mới |

### 12.2. Drain liability và reset recovery

<a id="req-v2-err-004"></a>

**V2-ERR-004 — Không bỏ request (USER/SPEC).** Cạnh first fatal vẫn công nhận mọi `mem_req_fire/mem_rsp_fire`, `cmd_fire/in_fire/out_fire` đã xảy ra. Sau cạnh đó, DMA PHẢI ngừng tạo RAM request, command và input beat mới. RAM request đã hiện và đang stall phải giữ `d_req_valid/addr/write/wdata/wstrb` ổn định tới accept hoặc reset chung. Request đã được nhận phải giữ record cho tới response khớp hoặc reset chung. Một accept muộn chỉ chuyển offer đã treo thành outstanding. Không retry, không phát write từ slot C chưa từng offer, không phát lại operand. Trong ENV tích hợp, giữ `d_rsp_ready=1` đến khi reset kể cả lúc drain. Response khớp đến cùng cạnh first fatal hoặc đến muộn chỉ giải phóng nợ. Bỏ data, chặn write mới, giữ nguyên số panel đã commit.

Nợ RAM **sau cạnh** được tính từ các tín hiệu trước cạnh như sau. Công thức áp dụng ở cạnh first fatal và các cạnh đang drain, khi reset không tác động và việc tạo offer mới đã bị chặn.

```text
offer_sau       = d_req_valid && !d_req_ready
outstanding_sau = (outstanding_trước && !rsp_fire_khớp_record) || mem_req_fire
còn_nợ_RAM      = offer_sau || outstanding_sau
```

Nếu còn nợ thì sau cạnh phải có `STATE=FAULT_DRAIN, MEM_QUIET=0`. Nếu đã hết nợ thì ngay sau **chính cạnh đó** phải có `STATE=FAULT_HALT, MEM_QUIET=1`. Vì vậy một response lỗi đã thu cho record cuối hoặc một timeout khi không có offer/outstanding đi thẳng vào HALT. Trong cả hai trạng thái giữ BUSY=1, FATAL=1, READY=0, JOB_DONE=0 và khóa A/B/C. Nếu backend không cấp ready hoặc không trả response, có thể ở DRAIN vô hạn. Trạng thái HALT không yêu cầu core rảnh.

Đối với `cmd_valid` và `in_valid` đã hiện trước cạnh lỗi, nếu chưa fire thì producer giữ valid và toàn bộ payload cũ đến fire hoặc reset chung. Chỉ native fatal 2/3 của chính core mới hủy stream mà core đang thực thi theo V2-IF-008. Một command chưa được core nhận vẫn là nghĩa vụ của bên phát. Nếu `cmd_fire` hoặc `in_fire` muộn, chỉ kết thúc offer đang giữ. Controller vẫn fatal, không trở lại ACTIVE, không mở credit/reader, không khởi động lại watchdog/counters hoặc phát thêm lệnh/beat/request. Sau cạnh lỗi, `out_ready=0`. Core chưa tự fatal vẫn giữ output đã stall. Những nghĩa vụ trên cổng native không tham gia MEM_QUIET hay phép chọn DRAIN/HALT. Write đã accepted có thể đã sửa RAM và không bị rollback.

<a id="req-v2-err-005"></a>

**V2-ERR-005 — Đường phục hồi (USER/SPEC).** Phục hồi runtime PHẢI dùng reset chung MCU, DMA, GEMM, APB bridge, arbiter và toàn bộ response register của memory server. Cả hai đầu hủy validity/owner của epoch cũ. Ngay cả khi CPU đang stall, môi trường vẫn có đường reset toàn hệ. Sau reset, firmware nạp lại dữ liệu và phát START mới. Bộ nhớ vật lý có thể còn các word C cũ, nhưng C của job bị lỗi không được dùng làm kết quả.

Nghiệm thu IRQ lỗi 8×9×32 phải theo dõi cả các lần CPU đọc. Đường phần mềm bình thường chỉ được đọc C của job vừa thành công sau khi xác nhận `JOB_DONE=1, ERROR=0` và đủ panel. Khi busy, sau reject hoặc sau fatal, phần mềm không được lấy C làm kết quả, kể cả C của panel đã commit. Riêng ca kiểm khóa chủ động cho **chính MCU** thực hiện `lw C[0]` sau W1C ERROR trong trạng thái fatal. Ghi PC của lệnh, địa chỉ C[0], response lỗi đúng owner CPU và trap `mcause=5, mepc=PC của lw`. Guard chặn read trước array, lệnh không ghi giá trị C vào thanh ghi đích và không làm phát sinh incident DMA mới. Sau reset chung, dùng A/B mới cho C kỳ vọng khác, kiểm rằng không có response/commit/DONE của epoch cũ rồi theo các load hoàn tất và việc MCU sử dụng **toàn bộ C mới**, so từng word với `golden_c` ở §10. Ca phục hồi này trên RTL thực hiện r4.5 là `NOT_RUN`. [Oracle của hai job tốt](#req-v2-job-004) · [Nghiệm thu demo](#nghiem-thu-demo)

### 12.3. Watchdog định lượng

<a id="req-v2-wd-001"></a>

**V2-WD-001 — Sự kiện và phép đếm (SPEC).** WD_LIMIT snapshot unsigned 32, đơn vị cạnh `clk`, reset staging=8192. Giá trị 0 vô hiệu watchdog và giữ WD_COUNT=0. Giá trị 4096…0xFFFFFFFF hợp lệ, 1…4095 bị BAD_WD trước job. Watchdog hoạt động từ sau accepted START tới success hoặc first fatal, dùng ngưỡng đã chốt. `progress_event` là OR của `cmd_fire`, `in_fire`, `out_fire`, `mem_req_fire`, `mem_rsp_fire`, `panel_commit` và lần đầu lấy mẫu done **đúng cửa sổ t+1**. Các fire lấy trên chân trước cạnh. `panel_commit` luôn kéo theo một `mem_rsp_fire`, nên khi tính watchdog chỉ cần handshake ấy, tránh vòng tổ hợp qua `fatal_event`. Clock chạy, BUSY, native busy, poll APB, grant chưa handshake, tra cache và chuyển state riêng lẻ đều không tạo progress.

```text
accepted START: WD_COUNT=0
mỗi cạnh tiếp theo khi job đang được đo và WD_LIMIT!=0:
    nếu progress_event: WD_COUNT_next=0
    nếu không:
        WD_COUNT_next=min(WD_COUNT+1, 0xFFFFFFFF)
        TIMEOUT nếu WD_COUNT == WD_LIMIT-1
success: WD_COUNT=0
first fatal: giữ giá trị next vừa tính ở cạnh lỗi, rồi đóng băng đến accepted START/reset
```

So ngưỡng trên giá trị **trước cạnh** và chỉ xét `WD_LIMIT-1` khi WD_LIMIT khác 0. Tính `WD_COUNT+1` đủ 33 bit trước khi bão hòa về 0xFFFFFFFF. Ở cạnh có progress, WD_COUNT về 0, kể cả khi một nguồn fatal khác thắng. Một response OK khớp nợ ở cạnh ngưỡng ngăn TIMEOUT. Một response lỗi khớp nợ ở cùng điều kiện tạo MEM_READ/MEM_WRITE từ record đang trả. Nếu STREAM_META trùng cạnh không progress thứ WD_LIMIT thì WD_COUNT có thể đóng băng tại ngưỡng nhưng SOURCE phải bằng 4. WD_LIMIT=0 cho phép chờ vô hạn, chỉ reset chung hủy được nợ treo.

<a id="req-v2-wd-002"></a>

**V2-WD-002 — Căn cứ ngưỡng r4 (SPEC/CALC).** Ngưỡng PHẢI theo single-port/4 Dot4; không kế thừa số chu kỳ của 16 Dot4/hai cổng:

```text
R_bound=22 cạnh phát read/slab (tối đa 14 word A và 8 word B)
I_bound=16 issue/slab
K4_per_panel_max=ceil(128/4)=32
Ccore_max=16+48*32+64=1616 cycles        [§7.3]
G=4; L=1; D=16                         [§9]
Bsafe=Ccore_max+G+L+D=1637 cycles
WD_MIN=2*2^ceil(log2(Bsafe+1))=4096    # hệ số an toàn bằng 2
WD_RESET=2*WD_MIN=8192
```

Feed/write tạo progress bằng memory/stream handshake; CPU traffic và truy cập SRAM nội bộ không reset WD DMA. Khi output FIFO đầy, writer vẫn có đường tiến triển; khi cần input, loader mở credit độc lập valid. Bsafe bảo thủ cộng toàn công việc compute một panel dù việc nạp chunk chia nhỏ các khoảng im lặng. Ngưỡng là hợp đồng logic có điều kiện SRAM latency 1, fairness và deadline đúng; không phải đo latency job/Fmax. Nếu thay scheduler/latency phải tính lại cận, không tăng WD để che deadlock.

<a id="s13"></a>

## 13. Clock/reset và giả định tích hợp

<a id="req-v2-rst-001"></a>

**V2-RST-001 — Domain và nhả reset (SPEC).** MCU/core/APB/DMA/arbiter/RAM hệ thống và GEMM PHẢI dùng common clock `clk`; không gated clock trong baseline. Reset ngoài active-low `sys_rst_n` assertion bất đồng bộ; bộ reset synchronizer hai FF ở cấp hệ thống tạo `rst_n`, assertion bất đồng bộ, deassertion sau hai cạnh clock. Mọi khối chức năng cùng nhận `rst_n`, không tự nhả từng khối ở cạnh khác. `sys_rst_n` là input 1 của reset controller; `rst_n` output 1; cùng polarity. Giữ reset ngoài thấp ít nhất hai chu kỳ clock trước nhả là yêu cầu môi trường bring-up; không thay kiểm recovery/removal vật lý.

Không có CDC data/command trong baseline. Giữ IRQ synchronizer MCU như §11 là trường hợp tín hiệu mức; không dùng nó để suy mọi bus crossing đã giải quyết. Nếu sau này tách clock thì phải đổi SPEC, xác định async FIFO/request acknowledgment, reset epoch và RDC cho từng crossing; đó không phải tùy chọn baseline.

<a id="req-v2-rst-002"></a>

**V2-RST-002 — Trạng thái reset (SPEC).** Khi rst_n=0 PHẢI gate mọi handshake: PREADY=0, PSLVERR=0, PRDATA=0, irq_gemm=0; req_valid/req_ready/rsp_valid/rsp_ready=0; native cmd_valid/cmd_ready/in_valid/in_ready/out_valid/out_ready/busy/done=0. SRAM ce=0. Clear job/FSM, config về reset map, counters/IRQ/error, command/input/result valid, cache valid, FIFO counts, pending SRAM tags, A/B chunk-valid và descriptor, slab valid/have/issued, context scoreboard 16, một arbiter turn P0 và mọi owner/response-valid (cả guard-error slots). Context C được clear/invalid; array SRAM IP 512 B và RAM hệ thống chung 16 KiB không reset.

Sau nhả reset, STATUS reset observable=0x28, PANELS=0xFFFF0000; native cmd_ready=1 khi IDLE và CPU/memory không có nợ cũ. Data khi valid=0 không có ý nghĩa; không đòi dout SRAM=0. Mỗi job/panel/chunk phải nạp A/B frames mới; không kế thừa chunk-valid qua command/reset dù array giữ bytes. Clear C đúng một lần mỗi panel; mọi pending read/result cũ bị hủy cùng epoch.

Trước khi CPU lấy lệnh, RAM hệ thống PHẢI có image firmware hợp lệ; trước START, A/B và vùng stack/metadata cần dùng PHẢI được khởi tạo. SRAM không tự có dữ liệu sau reset. Tích hợp phải chỉ rõ đường nạp chương trình/dữ liệu; baseline không tự thêm Flash/QSPI/boot-ROM. Khởi tạo trong mô phỏng thuộc vPlan riêng và không là bằng chứng boot path vật lý.

Lần fetch đầu sau nhả reset phải accept word tại RESET_VEC=0x00000000 rồi mới đưa response hợp lệ vào IF. Reset chung xóa handshake valid, reservation và mọi cặp data/error cũ trong front-end và fabric. `fetch_rsp_error=0` khi response invalid. Dữ liệu còn trên dout khi CE thấp không được sinh lệnh hoặc trap. [Quy tắc P1](#p1-r45) · [Đối chứng fetch cũ](evidence/8b37043/slice-run.zip)

<a id="req-v2-rst-003"></a>

**V2-RST-003 — Reset trong giao dịch (USER/SPEC).** Assertion chung PHẢI hủy epoch của tất cả request/response/APB/native, không chỉ master. Memory response accepted trước reset nhưng chưa consume bị invalidate ở server **và** master; không phát lại sau reset. Request chỉ offer chưa accepted không có tác dụng; write đã accepted trước reset có thể đã sửa SRAM và không rollback. Response đang có lúc reset không tạo panel_commit. Reset trùng cạnh tiềm năng handshake thì reset thắng. Sau reset, firmware/master bỏ valid cũ; job mới phải có START mới, không giữ command cũ qua reset để vô tình nhận lại.

Baseline không nối backend không thể reset/cancel response cùng epoch. Nếu macro SRAM không reset array, vẫn reset wrapper response-valid/tag: đó là phần cần hủy, không phải xóa dữ liệu. Không dựa vào timeout để nhận response tùy tiện làm thuộc job mới.

<a id="req-v2-rst-004"></a>

**V2-RST-004 — Constraint và bằng chứng (SPEC/SOURCE).** Khi đánh giá timing PHẢI phân biệt: source MCU SDC đặt period 12 ns (≈83,33 MHz), TB MCU dùng 10 ns; cả hai không chứng minh Fmax hệ v2. Hướng khởi đầu dùng một constraint tích hợp 12 ns để thử synthesis/STA, có thể không đạt. Latency một chu kỳ RAM là model logic cần macro/wrapper đáp ứng hoặc SPEC sửa. Macro/PVT/Liberty/LEF/GDS, clock uncertainty, IO delays và STA thực tế còn OPEN; không ghi tần số “đạt” hay PPA từ các con số logic trên.

<a id="s14"></a>

## 14. Hợp đồng firmware và đo hiệu năng

### 14.1. Quy trình lập trình

<a id="req-v2-sw-001"></a>

**V2-SW-001 — Trình tự polling (SPEC).** Driver của `base` PHẢI kiểm sáu thanh ghi nhận dạng trong §17.1. CPU dùng truy cập MMIO volatile word 32 căn hàng cùng compiler barrier khi giao và nhận ownership. Các store tạo A/B phải retire trước START. Các load C sau success phải nằm sau barrier nhận. MCU trong cấu hình này dùng adapter ordered/non-posted và không có data cache. Lệnh FENCE của nguồn hiện tại được xử lý như NOP. Truy cập byte/halfword ở mức lệnh CPU tuân phép căn và side effect APB trong §5.2.

Mỗi job có một chủ phần mềm cho START và ack. Main và ISR tuần tự hóa việc đọc/lưu/xóa cùng một sự kiện IRQ. Phải ghi descriptor và điểm phục hồi trap trước khi phát START. Duy trì ảnh chụp sự kiện mới tới khi caller nhận được. Có thể che ngắt ngoài tại MCU trong đoạn START/thu ngữ cảnh trap hoặc cho ISR bàn giao bản chụp đủ trước W1C. IRQ_ENABLE ở ngoại vi vẫn theo mode đã chọn. ERR_CODE cũ còn sticky khi pending=0 tự nó không xác nhận lần START mới bị CFG_REJECT. `preflight` kiểm miền kích thước, alignment, địa chỉ đầy đủ, ba footprint làm tròn và đối tượng sống theo linker. `wr_start_checked` thực hiện một store MMIO duy nhất với điểm trở về đã biết cho handler. `xử_lý_pending` đọc STATUS, lưu CODE/ADDR/INFO nếu ERROR, kiểm PANELS nếu DONE, ghi W1C đúng các bit đã xử lý rồi đọc lại pending. Bộ chẩn đoán cũ có thể thuộc lần reject đầu của một chuỗi theo §6.4.

```text
gemm_dma_poll(M,N,K,a,b,c,wd):
    kiểm nhận dạng cho profile base
    s = rd(STATUS)
    nếu s.FATAL:
        lưu s, rd(ERR_CODE), rd(ERR_ADDR), rd(ERR_INFO), rd(PANELS)
        xử_lý_pending_nếu_có()
        trả FATAL_NEEDS_SYSTEM_RESET
    nếu s.BUSY: trả SOFTWARE_BUSY
    xử_lý_pending_nếu_có()
    nếu preflight(M,N,K,a,b,c,wd) sai: trả INVALID_ARGUMENT
    wr(IRQ_ENABLE,0)
    ghi DIM_M/N/K, A_BASE/B_BASE/C_BASE, WD_LIMIT
    compiler_barrier()
    nếu !rd(STATUS).READY: trả NOT_READY
    nếu wr_start_checked(COMMAND,1) gây store access fault:
        chụp mcause, mepc, STATUS và IRQ_PENDING trong đường trap
        nếu mepc đúng store START vừa phát, pending đã sạch trước START,
           và ảnh chụp mới có STATE=CFG_REJECT, ERROR=1, FATAL=0, IRQ_PENDING.ERROR=1:
            lưu ERR_CODE, ERR_ADDR, ERR_INFO, PANELS và tham số của lần thử
            ack bit ERROR đã xử lý, đọc lại IRQ_PENDING
            trả CONFIG_REJECT cùng chẩn đoán đầu chuỗi
        trả MMIO_ACCESS_FAULT cùng ngữ cảnh trap
    lặp cho tới khi s = rd(STATUS) có ERROR hoặc JOB_DONE
    nếu s.ERROR:
        lưu s, ERR_CODE, ERR_ADDR, ERR_INFO, PANELS
        ack ERROR nếu pending và đã xử lý, đọc lại IRQ_PENDING
        trả FATAL_NEEDS_SYSTEM_RESET nếu s.FATAL, ngược lại trả CONFIG_REJECT
    panels = rd(PANELS)                        # một lần đọc word
    nếu !s.JOB_DONE hoặc s.BUSY hoặc panels.TOTAL != ceil(M/8)*ceil(N/8)
       hoặc panels.COMPLETED != panels.TOTAL:
        lưu s và panels, trả INCONSISTENT_STATUS, không công bố C
    compiler_barrier()
    ack DONE nếu pending và đã xử lý, đọc lại IRQ_PENDING
    trả SUCCESS, người gọi có thể đọc C
```

Với một exception đồng bộ, handler phải gắn `mepc` với đúng lệnh và xử lý theo cause. Đường phục hồi của store START quay về nhánh lỗi đã định, không lặp store. Lỗi quyền, offset hoặc admission không tạo diagnostic job mới. Lỗi cấu hình khi START đủ điều kiện có thể đồng thời tạo `mcause=7` của CPU và event CFG_REJECT của ngoại vi. Một worker cần biết nguyên nhân của từng lần thử có thể dùng kết quả preflight và tham số đã lưu. CODE/ADDR/INFO của chuỗi reject chỉ thay khi START được chấp nhận hoặc reset. Các tên trả về trong mã giả là kết quả phần mềm, không bổ sung thanh ghi hoặc mã ERR_CODE.

<a id="req-v2-sw-002"></a>

**V2-SW-002 — IRQ, lỗi và job tiếp (SPEC).** Chế độ IRQ PHẢI hoàn tất cùng preflight, lắp handler và bật mask MCU, ghi IRQ_ENABLE=3 trước START. ISR đọc IRQ_PENDING và STATUS rồi xử lý từng bit. Với ERROR, phải đọc đủ ERR_CODE, ERR_ADDR, ERR_INFO và lưu để hàm gọi nhận được trước W1C. Với DONE, dùng cùng predicate như polling trước khi báo thành công: JOB_DONE=1, BUSY=ERROR=0 và COMPLETED=TOTAL=ceil(M/8)×ceil(N/8) theo descriptor của job. Lưu một mẫu PANELS. Nếu bất nhất, báo INCONSISTENT_STATUS và không công bố C. ISR đọc lại pending sau W1C và báo kết quả cho hàm gọi qua vùng RAM hợp lệ ngoài RA/RB/RC. Main dùng barrier khi nhận kết quả. Lần ISR muộn thấy pending=0 trở về an toàn. Job kế tiếp chỉ START khi pending=0, READY=1. Phục hồi runtime fatal dùng reset chung và chuẩn bị lại buffers. [Trình tự IRQ](#req-v2-irq-002) · [Ca nghiệm thu qua MCU](#nghiem-thu-demo)

<a id="req-v2-sw-003"></a>

**V2-SW-003 — Linker, ISA và ngân sách (USER/SPEC).** Firmware/ISR/helper/stack và dữ liệu PHẢI cùng fit một RAM 16384 B. Tổng peak theo lifetime gồm text, rodata, data, bss, alignment, heap nếu có, stack peak, A/B/C, reference/transpose/scratch/metadata; buffer đã nằm data/bss/stack không được đếm hai lần. Cần linker map, khoảng stack có biên và bằng chứng chạy; giá trị LENGTH=16K không tự chứng minh fit.

RAM vật lý có địa chỉ [0,0x4000) và reset vector 0. Linker PHẢI thể hiện các vùng code, rodata, data, BSS, stack user/IRQ, mailbox và buffers theo allocation đã chọn. Có thể dùng một MEMORY 16 KiB có ASSERT theo biên, hoặc một vùng FW 4 KiB trong 16 KiB và ba vùng A/B/C tách khỏi FW. ELF đã đo dùng cách thứ hai về mặt bố trí: `FW=[0,0x1000)`, A/B/C lần lượt ở 0x1000/0x2000/0x3000, stack user tại 0x0D00 và IRQ tại 0x0F80. Stack đi xuống và phải còn khoảng cách với các đối tượng sống. Nếu đặt stack tại 0x4000 hoặc 0x3E80 trong ví dụ max job, nó sẽ chồng C. Không quy định padding tối thiểu giữa .text và dữ liệu ghi được để tránh prefetch. Store hợp lệ tại biên này tuân V2-MEM-007. [Linker ELF đo](fw/ram.ld) · [Quy tắc P1](#p1-r45)

Max A/B/C dùng 12288 B, phần còn lại 4096 B phải chứa toàn firmware/stack/phụ trợ; không có 4 KiB dự phòng độc lập. Max A/B/C cộng C_ref đầy đủ đã chiếm 16384 B trước code; muốn kiểm reference phải chọn job nhỏ hơn, kiểm ở host hoặc quản lý lifetime/chunk và tính overhead thật. Không suy firmware fit từ phép cộng capacity này.

Compiler target rv32ic_zicsr/ilp32; MUL/SIMD qua wrapper/encoding/disassembly được kiểm, không sinh DIV/REM trái ISA. SIMD tail pack signed 8 đúng lane, zero-pad K4, cộng INT32 cho toàn GEMM. Firmware phải kiểm layout theo V2-MEM-007 trước START và giữ code/stack/ISR sống tách khỏi buffer DMA trong toàn job.

### 14.2. Counter phần cứng v2

<a id="req-v2-perf-001"></a>

**V2-PERF-001 — Cửa sổ và overflow counter (SPEC).** Tám counter PHẢI là unsigned 64, saturating ở `0xFFFFFFFFFFFFFFFF`, không wrap. Reset clear; accepted START clear rồi JOB_CYCLES=1; các counter khác=0. Mỗi cạnh sau đó tới và gồm cạnh job_complete hoặc first fatal, cập nhật theo bảng rồi đóng băng; fault-drain sau first fatal không nằm trong cửa sổ. Nếu một phép tăng đạt hoặc vượt trần, giữ trần và set PERF_SAT; không dùng mẫu saturated để kết luận latency/traffic. Config reject không khởi tạo lại counters của job accepted trước đó. IRQ ack/enable không đổi counter.

| PERF_SEL.INDEX | Counter | Predicate / lượng tăng trong cửa sổ |
| --- | --- | --- |
| 0 | JOB_CYCLES | + 1 mỗi cạnh job đang đo; gồm admission và cạnh success/fault; đơn vị chu kỳ clk |
| 1 | DMA_RD_BYTES | + 4 tại mem_req_fire với write=0; lưu lượng bus **accepted**, kể cả request sau này error |
| 2 | DMA_WR_BYTES | + 4 tại mem_req_fire với write=1; baseline wstrb=F |
| 3 | NATIVE_IN_BYTES | + popcount(in_keep) tại in_fire |
| 4 | NATIVE_OUT_BYTES | + popcount(out_keep) tại out_fire, kể cả beat bị metadata checker kết luận lỗi cùng cạnh; dữ liệu đó không được ghi |
| 5 | MEM_WAIT_CYCLES | +1 nếu trước cạnh có `(d_req_valid && !d_req_ready) \|\| (dma_outstanding && !mem_rsp_fire)`. Cùng đúng chỉ tăng một. Cạnh response handshake của một outstanding đơn lẻ đóng khoản nợ đó. |
| 6 | INPUT_STALL_CYCLES | + 1 nếu in_valid && !in_ready |
| 7 | OUTPUT_STALL_CYCLES | + 1 nếu out_valid && !out_ready |

COUNTERS 5–7 có thể cùng tăng, không là phân hoạch JOB_CYCLES. Native busy không thay JOB_CYCLES. Byte counters trên job lỗi không phải tổng lưu lượng đến reset vì offer cũ có thể được nhận sau first fatal; báo rõ cửa sổ khi chẩn đoán. Với job success, mọi request đã response xong nên accepted traffic chính là traffic toàn job. Không có MMIO counter compute-phase/bank_reads riêng trong baseline; nếu cần phân tích pha, dùng monitor/sự kiện source trong lần chạy sau và công bố định nghĩa, không tự tạo register không có ở §6.

Ở phép thử chèn chậm response sau khi đã accept read A tại 0x1000, 4.096 cạnh không có progress với WD_LIMIT=4096 phải tạo MEM_WAIT_CYCLES=4.096 nếu không có cạnh chờ trước đó. Cạnh đầu fatal vẫn tính trong cửa sổ. Memory server tích hợp bình thường trả ở E1 nên cần phép thử riêng ở biên issuer để kích trường hợp này. Mỗi counter bão hòa khi tăng vừa chạm hoặc vượt trần, lưu đúng selector và mẫu LO/HI như V2-REG-005.

<a id="req-v2-perf-002"></a>

**V2-PERF-002 — Dữ liệu duy nhất và replay (SPEC/CALC).** PHẢI phân biệt dung lượng, valid bytes, beat count và traffic bus:

```text
Pm=ceil(M/8); Pn=ceil(N/8); Q=ceil(K/32)
Unique bytes = M*K + K*N + 4*M*N
Native input valid bytes = Pn*M*K + Pm*K*N
Native output valid bytes = 4*M*N
Input frames = 2*Pm*Pn*Q
Native input beats = Σpanel,chunk [ceil(rm*rk/4)+ceil(rk*rn/4)]
Native output beats = Σpanel rm*rn = M*N
DMA read bytes = 4 * Σframe |{floor(addr(q)/4) : q trong frame}|
DMA write bytes = 4*M*N
SRAM IP load writes = native input beats
SRAM IP reads = Σpanel,chunk,K4 số word32 duy nhất cần cho slab đó
Useful MACs = M*N*K
Dot4 bundle issues = ceil(M/2)*ceil(N/2)*ceil(K/4)
```

DMA cache một word invalidate mỗi frame và địa chỉ frame tăng đơn điệu. Không cộng số word từng hàng riêng nếu hai hàng cùng dùng một word; không dùng A + B unique thay read traffic qua nhiều panel. Native beats*4 có thể lớn hơn valid bytes ở tail. Mỗi issue là bốn Dot4, tương đương 16 tích, nhưng các lane padding không phải useful MAC.

Với E2, n≥1 giao dịch liên tiếp không lỗi có các lần accept sớm nhất ở E0,E2,…,E(2n−2) và response cuối ở E(2n−1). Hiệu chỉ số cạnh là 2n−1 chu kỳ. Nếu đếm cả hai đầu thì có 2n cạnh lấy mẫu. Đó là cận bus của master DMA, tối đa 0,5 word/chu kỳ. JOB_CYCLES dùng cửa sổ riêng của V2-PERF-001. Nếu dùng 2×MAC để tính OPS phải nêu quy ước.

### 14.3. Ranh giới đánh giá hiệu năng và PPA

<a id="req-v2-perf-003"></a>

**V2-PERF-003 — So sánh công bằng (USER).** Khi công bố lợi ích toàn hệ, PHẢI đối chiếu CPU scalar, CPU có `smdot.i8` và CPU + DMA + GEMM với cùng INT8/INT32, input/layout/RAM/toolchain/clock. Thời gian toàn hàm tính từ trước lời gọi tới sau return khi C đã nằm đầy đủ trong RAM và phần mềm biết hoàn tất; gồm cấu hình, packing riêng của thuật toán, DMA, memory/compute waits, writeback và polling/ISR. JOB_CYCLES là subwindow accelerator, không thay thời gian toàn hàm. Đo hai marker của firmware theo vPlan và ghi policy polling/IRQ. Đặt chi phí copy/transpose/pack đặc thù thuật toán vào cửa sổ ứng dụng. Driver demo có thể đọc C để kiểm tra sau marker nếu cả hai phía đã đưa C hợp lệ về cùng RAM.

Đánh giá cơ chế nghiên cứu phải phân biệt lợi ích do chính sách giữ/cấp dữ liệu với lợi ích do tăng buffer hoặc thay số multiplier. Giữ nghĩa phép tính, giới hạn cổng và công bố mọi chênh lệch tài nguyên. `ceil(MNK/16)` chỉ là cận số học, không phải latency SoC. Không cộng các stall counter có thể trùng nhau; không gán MODEL/CALC thành speedup RTL.

<a id="req-v2-perf-004"></a>

**V2-PERF-004 — Ranh giới vật lý và claim (SPEC).** PPA PHẢI ghi source/config, memory views/PVT/constraint và ranh giới module. Báo riêng macro area, standard-cell area(context/slab/FIFO/control/DMA/arbiter) và tổng tích hợp; nếu claim toàn hệ phải tính RAM hệ thống/MCU theo cùng phạm vi. LEF bounding box và số bit storage không thay synthesis/STA/P&R. Đổi SRAM 2 KiB → 512 B giảm 75% capacity toán hạng, không tự chứng minh giảm 75% area hoặc tăng tốc.

Chu kỳ toàn hàm trong các bảng là hiệu hai marker firmware trước/sau lời gọi. Harness nạp A/B trước cửa sổ này và kiểm C trong RAM sau cửa sổ. Nếu so biến thể cần đổi layout, tính cả bước đóng gói/đổi layout trong phép đo ứng dụng. Thời gian để CPU đọc hoặc in kết quả riêng cho buổi demo được ghi riêng. [Bảng CPU, polling và IRQ](results.md) · [Phép so giữ A](#giu-a)

<a id="s15"></a>

## 15. Ví dụ tính toán hợp đồng

Mục này chỉ là **CALC**, dùng M, N, K và default bases, cache một word invalidate mỗi frame. Không là danh sách testcase hoặc kết quả kiểm thử. Các ví dụ diễn giải address/framing/traffic; vPlan sẽ định nghĩa cách kiểm riêng.

### 15.1. Tổng hợp năm shape

| M, N, K | A / B / C duy nhất(B) | Panel × chunk/panel | Native input bytes / beats | Native output bytes / beats | DMA read words / bytes | DMA write words / bytes | Dot4 issues |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1,1,1 | 1 / 1 / 4 | 1×1 | 2 / 2 | 4 / 1 | 2 / 8 | 1 / 4 | 1 |
| 8,8,64 | 512 / 512 / 256 | 1×2 | 1024 / 256 | 256 / 64 | 256 / 1024 | 64 / 256 | 256 |
| 16,16,64 | 1024 / 1024 / 1024 | 4×2 | 4096 / 1024 | 1024 / 256 | 1024 / 4096 | 256 / 1024 | 1024 |
| 9,17,65 | 585 / 1105 / 612 | 6×3 | 3965 / 995 | 612 / 153 | 1337 / 5348 | 153 / 612 | 765 |
| 32,32,128 | 4096 / 4096 / 4096 | 16×4 | 32768 / 8192 | 4096 / 1024 | 8192 / 32768 | 1024 / 4096 | 8192 |

### 15.2. Job nhỏ nhất và dấu

Với A[0,0]=B[0,0]=−128, C=16384=0x00004000. A/B input mỗi frame một beat data 0x00000080, keep 1; A last 0, B last 1. C một beat 32 data 0x00004000, keepF, last 1. RAM đọc 0x1000/0x2000 mỗi word 4 byte để lấy một byte; C write 0x3000/wstrbF. Native done theo out_fire cuối, nhưng JOB_DONE còn đợi write response và điều kiện §11. Nếu A=−128, B=127 thì C=−16256=0xFFFFC080.

### 15.3. Chunk đầy và replay qua panel

(8,8,64) có c0/rk32 và c1/rk32. Mỗi chunk ghi A 256 B vào word 0…63, B 256 B vào 64…127; bốn input frames, mỗi frame 64 beat 32. Slab kbase0 đọc A word 0,8,16,24,32,40,48,56 và B word 64…71:16 read qua một cổng, không phải 16 word/chu kỳ. Mỗi slab issue 16 context;16 slab toàn panel tạo 256 issue. C64 word giữ qua hai chunk, rồi pack/drain dần qua FIFO 8 word. Mọi A/B=−128 cho C=1048576=0x00100000.

(16,16,64) có panel order(0,0),(0,8),(8,0),(8,8). A-chunk được nạp lại khi đổi pn; B-chunk nạp lại khi đổi pm. Input 4096 B so với 3072 B của retained-A r3; output 1024 B không đổi. Native 32 bit và FIFO nhỏ không thay kết quả hoặc điều kiện commit.

### 15.4. Tail (9,17,65)

Pm=2, Pn=3, P=6, Q=3; k0=0,32,64 tương ứng rk=32,32,1. Logical ends A/B/C=0x1249/0x2451/0x3264; rounded A/B=0x124C/0x2454; unique 2302 B.

| p | m0, n0 | rm, rn | A c0/c1: byte/read-word mỗi frame | A c2: byte/read-word | B c0/c1: byte/read-word mỗi frame | B c2: byte/read-word | C word/beat |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 0,0 | 8,8 | 256/70 | 8/8 | 256/88 | 8/2 | 64/64 |
| 1 | 0,8 | 8,8 | 256/70 | 8/8 | 256/88 | 8/2 | 64/64 |
| 2 | 0,16 | 8,1 | 256/70 | 8/8 | 32/32 | 1/1 | 8/8 |
| 3 | 8,0 | 1,8 | 32/8 | 1/1 | 256/88 | 8/2 | 8/8 |
| 4 | 8,8 | 1,8 | 32/8 | 1/1 | 256/88 | 8/2 | 8/8 |
| 5 | 8,16 | 1,1 | 32/8 | 1/1 | 32/32 | 1/1 | 1/1 |

Ví dụ A[7,64] của panel m0=0/chunk c2 lấy từ RAM 0x1207; trong SRAM packed chunk rk1, x=7, word 1, lane 3. Không dùng K=65 làm stride SRAM nội bộ. Panel p5/c2 có A một byte 0x1248 rồi B một byte 0x2450; B cuối keep 1, last 1. Nếu A/B đều 1, output cuối data 0x00000041, keepF, last 1, write 0x3260; không ghi 0x3264.

Scatter rn1: C[0,16] ở 0x3040 và C[1,16] ở 0x3084, cách 68 B, nay là hai beat 32 riêng. Tổng 995 input beats/3965 valid bytes khác 1337 read words/5348 read bytes do word chứa các byte ngoài cột/chunk. Không dùng input_beats làm bus read count.

### 15.5. Job lớn nhất và dung lượng

(32,32,128) có 16 panel, mỗi panel 4 chunk;128 input frames, 8192 input beat và 1024 output beat. Mỗi chunk lấp A 256 B + B 256 B; C 256 B giữ qua cả bốn chunk. DMA read 32768 B, write 4096 B, tổng 36864 B; số transaction 9216 cho cận bus 18431 chu kỳ từ acceptance đầu tới response cuối. Đây là cận, chưa gồm các khoảng chờ khác.

R3 retained-A đọc 20480 B và ghi 4096 B: r4 tăng 60% read traffic, tăng 50% tổng traffic, đổi lấy capacity SRAM toán hạng từ 2048 B xuống 512 B. Các tỷ lệ không phải speedup/area silicon. Mọi A/B=−128 cho C=2097152=0x00200000. A/B/C ends 0x2000/0x3000/0x4000; cả ba chiếm 12288 B, còn 4096 B cho code/stack/phụ trợ.

Ví dụ range độc lập layout firmware: A_BASE = 0x3FF8 với LA = 8 có rounded-end 0x4000 hợp lệ; LA = 9 vượt RAM. Base 0xFFFFFFF8 không được wrap, C_BASE = 0x3003 không căn 8. Đi qua 0x2000 hoặc mốc 4 KiB không tạo bank hệ thống mới. Firmware vẫn phải tránh code/stack theo §4.

### 15.6. Đọc SRAM IP và đọc RAM hệ thống là hai đại lượng khác nhau

CALC theo mapping packed, gộp word trong một slab và invalidate cache DMA mỗi frame của baseline. “Đọc một lần/chunk” là số word khác nhau cần dùng trong chunk, không phải kết quả của một cache đã hiện thực. Cột này chỉ là cận đếm truy cập nếu mỗi word được đọc nhiều nhất một lần, chưa tính storage cần giữ dữ liệu giữa các K4.

| M, N, K | Ghi word SRAM IP | Đọc word SRAM IP | Đọc một lần/chunk | Đọc word RAM qua DMA |
| --- | ---: | ---: | ---: | ---: |
| 1,1,1 | 2 | 2 | 2 | 2 |
| 8,8,64 | 256 | 256 | 256 | 256 |
| 16,16,64 | 1024 | 1024 | 1024 | 1024 |
| 9,17,65 | 995 | 995 | 995 | 1337 |
| 32,32,128 | 8192 | 8192 | 8192 | 8192 |
| 8,8,5 | 20 | 28 | 20 | 20 |
| 8,8,31 | 124 | 172 | 124 | 124 |

Năm shape của §15.1 không đọc lặp word SRAM IP giữa các K4 trong cùng chunk. Với (9,17,65), các rk là 32,32,1; chunk cuối chỉ có một K4, nên chỉ “K lẻ” chưa đủ tạo cơ hội tail-word retention. Hai shape bổ sung thể hiện cơ hội giảm 8 và 48 lượt đọc nội bộ, không tự giảm read DMA hoặc chứng minh speedup.

Ở (32,32,128), A + B duy nhất là 8192 B nhưng DMA nạp 32768 B vì replay qua các panel; SRAM IP có 8192 write và 8192 read. Tổng 16384 access chỉ là lượng công việc của cổng 1RW. Lượt ghi SRAM có thể diễn ra trong thời gian nạp DMA, còn gather và issue của baseline bị phân pha. Không cộng các con số này như những đoạn latency độc lập, không suy “đọc một lần” thành “SRAM không gây mất thời gian”.

<a id="example-2x3x5"></a>

### 15.7. Ví dụ xuyên suốt với M=2, N=3, K=5

Ví dụ CALC này nối cấu hình, layout, native beat, SRAM/slab và C trong RAM.

Chọn M=2, N=3, K=5; base A/B/C lần lượt là 0x1000/0x2000/0x3000. Giả định các vùng này không giao code/stack hoặc đối tượng sống khác. Ma trận lưu dense row-major:

```text
A = [-128,  1, 2, 3, 4]       B = [-1,  0,  1]
    [   5,  6, 7, 8, 9]           [ 2, -2,  3]
                                  [ 4,  1, -3]
                                  [ 0,  5,  2]
                                  [-2,  4,  1]

C = [130, 31, -121]
    [ 17, 71,   27]
```

Firmware ghi DIM_M/N/K và bases, chọn WD_LIMIT hợp lệ, xử lý pending cũ và đợi READY trước START theo §14.1. Job có một panel, một chunk với rm=2, rn=3, rk=5. Các frame trên native 32 bit là:

| Frame / beat | in_data | in_keep | in_last | Word SRAM IP |
| --- | --- | --- | ---: | ---: |
| A / 0 | 0x03020180 | 0xF | 0 | 0 |
| A / 1 | 0x07060504 | 0xF | 0 | 1 |
| A / 2 | 0x00000908 | 0x3 | 0 | 2 |
| B / 0 | 0x020100FF | 0xF | 0 | 64 |
| B / 1 | 0x010403FE | 0xF | 0 | 65 |
| B / 2 | 0x020500FD | 0xF | 0 | 66 |
| B / 3 | 0x000104FE | 0x7 | 1 | 67 |

Ví dụ này làm rõ ba điểm thường bị nhầm: hàng A dài 5 byte nên có thể vắt qua word; frame B bắt đầu beat mới; `in_last` đánh dấu input cuối job, không đánh dấu mỗi hàng hoặc mọi frame.

Sau written-last của B, reader xử lý hai K4 với kbase=0 và 4. Slab thứ nhất cần A word 0/1/2 và B word 64/65/66; slab thứ hai cần A word 1/2 và B word 67. Tổng cộng có **9 lượt đọc SRAM IP**, dù DMA chỉ đọc **7 word RAM hệ thống**. Các byte ngoài K=5 và cột thứ tư của microtile được zero-pad. C được clear một lần, giữ qua cả hai K4. Có bốn bundle issue 2×2, nhưng chỉ 30 MAC thuộc các phần tử hữu ích.

Đầu ra gồm sáu beat, `keep=0xF`, `last=1` chỉ ở beat cuối:

| C element | Giá trị signed | Word output | Địa chỉ write RAM |
| --- | ---: | --- | --- |
| C[0,0] | 130 | 0x00000082 | 0x3000 |
| C[0,1] | 31 | 0x0000001F | 0x3004 |
| C[0,2] | -121 | 0xFFFFFF87 | 0x3008 |
| C[1,0] | 17 | 0x00000011 | 0x300C |
| C[1,1] | 71 | 0x00000047 | 0x3010 |
| C[1,2] | 27 | 0x0000001B | 0x3014 |

Packer/FIFO chuyển bản sao C cho DMA. CPU chỉ sử dụng C sau JOB_DONE của hệ thống; native done riêng chưa đủ. Completion vẫn cần response C cuối, input/debt sạch, điều kiện native và không fatal theo §11. Không gán một tổng số chu kỳ cố định cho ví dụ này khi chưa chốt lịch stall/arbitration cụ thể.

<a id="s16"></a>

## 16. Danh mục yêu cầu để truy vết

Chỉ mục trỏ tới hợp đồng quy phạm, không thay vPlan hoặc tạo kết quả kiểm thử. Mã yêu cầu được giữ ổn định; thứ tự trình bày MEM/BANK đã sắp tăng dần. Hai mã lifetime r3 được thay theo §17.1.

### 16.1. Tra cứu theo khối và hình

| Khối/chủ đề | Mục đặc tả | Hợp đồng chính | Hình/ví dụ |
| --- | --- | --- | --- |
| Controller/scheduler | §8.1 | V2-ARCH-005, V2-DMA-001, V2-BANK-002/004 | Hình 3, 8b |
| Input FIFO/loader | §8.2 | V2-IF-008, V2-DMA-002, V2-BUF-002, V2-BANK-008/009 | Hình 3, ví dụ §15.7 |
| SRAM wrapper | §8.3 | V2-IF-006, V2-BANK-001/002 | Hình 4, 5a, 7 |
| Reader/slab | §8.4 | V2-IF-009, V2-BUF-002, V2-BANK-003/004 | Hình 3, 7, ví dụ §15.7 |
| Dot4 | §8.5 | V2-MATH-001/003, V2-BANK-003 | Hình 5b, 7 |
| C/scoreboard | §8.6 | V2-BUF-001, V2-BANK-003/007 | Hình 3, 7 |
| Packer/output FIFO | §8.7 | V2-DMA-002, V2-BUF-002, V2-BANK-007 | Hình 3, 5c |
| DMA | §8.8 | V2-DMA-001…005, V2-IF-004, V2-ERR-004 | Hình 2, 6 |
| APB/job/IRQ | §6, §8.9 | V2-REG-001…005, V2-JOB-001/003, V2-DONE-002, V2-IRQ-001 | Hình 2, 5c, 8a |
| CPU adapter/fetch | §8.10 | V2-IF-005, V2-MEM-001/005/007 | Hình 2, 4 |
| RAM fabric | §8.11, §9 | V2-MEM-006/007, V2-IF-004, V2-ARB-001/002 | Hình 2 |

Danh mục gồm 76 mã nhóm. Mỗi kết quả phải ghi cặp (revision SPEC, mã yêu cầu), revision RTL/FW, cấu hình và phạm vi đã kiểm. Thay đổi điều kiện ở cùng mã được truy trong [§17.1](#thay-doi-r45).

### 16.2. Danh mục yêu cầu

| ID | Hợp đồng | Điều khoản |
| --- | --- | --- |
| V2-DOC-001 | Cách đọc hợp đồng | [Chi tiết](#req-v2-doc-001) |
| V2-DOC-002 | Quy ước chung | [Chi tiết](#req-v2-doc-002) |
| V2-ARCH-001 | Phạm vi chức năng (USER) | [Chi tiết](#req-v2-arch-001) |
| V2-ARCH-002 | Phân quyền trạng thái (SPEC) | [Chi tiết](#req-v2-arch-002) |
| V2-ARCH-003 | Thông số tổng hợp cố định (USER/SPEC) | [Chi tiết](#req-v2-arch-003) |
| V2-ARCH-004 | Nghĩa vụ tích hợp MCU (SPEC, dựa trên SOURCE) | [Chi tiết](#req-v2-arch-004) |
| V2-ARCH-005 | Hợp đồng chia khối (SPEC) | [Chi tiết](#req-v2-arch-005) |
| V2-MATH-001 | Phép tính và dấu (USER) | [Chi tiết](#req-v2-math-001) |
| V2-MATH-002 | Miền cấu hình (USER) | [Chi tiết](#req-v2-math-002) |
| V2-MATH-003 | Tail và padding (SPEC) | [Chi tiết](#req-v2-math-003) |
| V2-LAYOUT-001 | Dense, endian và base (USER/SPEC) | [Chi tiết](#req-v2-layout-001) |
| V2-MEM-001 | Decode toàn địa chỉ (USER/SPEC) | [Chi tiết](#req-v2-mem-001) |
| V2-MEM-002 | Firmware chọn allocation (USER/SPEC) | [Chi tiết](#req-v2-mem-002) |
| V2-MEM-003 | Footprint vật lý và kiểm range (SPEC) | [Chi tiết](#req-v2-mem-003) |
| V2-MEM-004 | Chồng lấn (SPEC) | [Chi tiết](#req-v2-mem-004) |
| V2-MEM-005 | Sở hữu và tính hợp lệ C (USER/SPEC) | [Chi tiết](#req-v2-mem-005) |
| V2-MEM-006 | Mapping RAM hệ thống 1RW + 1R (USER/SPEC) | [Chi tiết](#req-v2-mem-006) |
| V2-MEM-007 | Mã lệnh và buffer trong RAM chung (SPEC) | [Chi tiết](#req-v2-mem-007) |
| V2-IF-001 | Profile APB (SPEC) | [Chi tiết](#req-v2-if-001) |
| V2-IF-002 | Cạnh APB và lỗi (SPEC) | [Chi tiết](#req-v2-if-002) |
| V2-IF-003 | Tín hiệu memory (SPEC) | [Chi tiết](#req-v2-if-003) |
| V2-IF-004 | Outstanding, hold và response (SPEC) | [Chi tiết](#req-v2-if-004) |
| V2-IF-005 | CPU adapter và kích thước truy cập (SPEC) | [Chi tiết](#req-v2-if-005) |
| V2-IF-006 | Hợp đồng SRAM logic (USER/SPEC) | [Chi tiết](#req-v2-if-006) |
| V2-IF-007 | Cổng native mục tiêu (SPEC) | [Chi tiết](#req-v2-if-007) |
| V2-IF-008 | Handshake và timing native (SPEC) | [Chi tiết](#req-v2-if-008) |
| V2-IF-009 | Internal handshakes và tags (SPEC) | [Chi tiết](#req-v2-if-009) |
| V2-REG-001 | ABI và bảng thanh ghi (SPEC) | [Chi tiết](#req-v2-reg-001) |
| V2-REG-002 | Field definitions (SPEC) | [Chi tiết](#req-v2-reg-002) |
| V2-REG-003 | Validation trước no-op (SPEC) | [Chi tiết](#req-v2-reg-003) |
| V2-REG-004 | START acceptance (SPEC) | [Chi tiết](#req-v2-reg-004) |
| V2-REG-005 | Counter snapshot (SPEC) | [Chi tiết](#req-v2-reg-005) |
| V2-DMA-001 | Thứ tự input và thứ tự kết quả (USER/SPEC) | [Chi tiết](#req-v2-dma-001) |
| V2-DMA-002 | Framing và keep/last (SPEC) | [Chi tiết](#req-v2-dma-002) |
| V2-DMA-003 | Gather DMA và pack 32 bit (SPEC) | [Chi tiết](#req-v2-dma-003) |
| V2-DMA-004 | Scatter 32 và output quota (SPEC) | [Chi tiết](#req-v2-dma-004) |
| V2-DMA-005 | Ba tiến trình DMA đồng thời (SPEC) | [Chi tiết](#req-v2-dma-005) |
| V2-BUF-001 | Sức chứa bắt buộc (SPEC) | [Chi tiết](#req-v2-buf-001) |
| V2-BUF-002 | Queue và reservation (SPEC) | [Chi tiết](#req-v2-buf-002) |
| V2-BANK-001 | Bank/word/lane (SPEC) | [Chi tiết](#req-v2-bank-001) |
| V2-BANK-002 | Lịch cổng và quyền sở hữu (SPEC) | [Chi tiết](#req-v2-bank-002) |
| V2-BANK-003 | Slab, Dot4 và update C (SPEC) | [Chi tiết](#req-v2-bank-003) |
| V2-BANK-004 | Timing logic và cận tiến triển (SPEC) | [Chi tiết](#req-v2-bank-004) |
| V2-BANK-007 | C pack và output lifetime (SPEC) | [Chi tiết](#req-v2-bank-007) |
| V2-BANK-008 | Vòng đời A-chunk (SPEC) | [Chi tiết](#req-v2-bank-008) |
| V2-BANK-009 | Vòng đời B-chunk (SPEC) | [Chi tiết](#req-v2-bank-009) |
| V2-ARB-001 | Grant cổng P0 dùng chung (SPEC) | [Chi tiết](#req-v2-arb-001) |
| V2-ARB-002 | Thứ tự và visibility (SPEC) | [Chi tiết](#req-v2-arb-002) |
| V2-LIVE-001 | Không tạo vòng chờ (SPEC/ENV) | [Chi tiết](#req-v2-live-001) |
| V2-JOB-001 | State và số job (SPEC) | [Chi tiết](#req-v2-job-001) |
| V2-JOB-002 | DMA_PHASE khi hoạt động chồng lấp (SPEC) | [Chi tiết](#req-v2-job-002) |
| V2-JOB-003 | Ưu tiên cập nhật (SPEC) | [Chi tiết](#req-v2-job-003) |
| V2-JOB-004 | Back-to-back và tính nguyên tử (SPEC) | [Chi tiết](#req-v2-job-004) |
| V2-DONE-001 | Panel commit (USER/SPEC) | [Chi tiết](#req-v2-done-001) |
| V2-DONE-002 | JOB_DONE hệ thống (USER/SPEC) | [Chi tiết](#req-v2-done-002) |
| V2-IRQ-001 | Pending, enable và ack (USER/SPEC) | [Chi tiết](#req-v2-irq-001) |
| V2-IRQ-002 | Nối MCU và ISR (SPEC/SOURCE) | [Chi tiết](#req-v2-irq-002) |
| V2-ERR-001 | Policy lỗi (SPEC) | [Chi tiết](#req-v2-err-001) |
| V2-ERR-002 | Mã lỗi và dữ liệu liên quan (SPEC) | [Chi tiết](#req-v2-err-002) |
| V2-ERR-003 | First-error và đồng thời (SPEC) | [Chi tiết](#req-v2-err-003) |
| V2-ERR-004 | Không bỏ request (USER/SPEC) | [Chi tiết](#req-v2-err-004) |
| V2-ERR-005 | Đường phục hồi (USER/SPEC) | [Chi tiết](#req-v2-err-005) |
| V2-WD-001 | Sự kiện và phép đếm (SPEC) | [Chi tiết](#req-v2-wd-001) |
| V2-WD-002 | Căn cứ ngưỡng r4 (SPEC/CALC) | [Chi tiết](#req-v2-wd-002) |
| V2-RST-001 | Domain và nhả reset (SPEC) | [Chi tiết](#req-v2-rst-001) |
| V2-RST-002 | Trạng thái reset (SPEC) | [Chi tiết](#req-v2-rst-002) |
| V2-RST-003 | Reset trong giao dịch (USER/SPEC) | [Chi tiết](#req-v2-rst-003) |
| V2-RST-004 | Constraint và bằng chứng (SPEC/SOURCE) | [Chi tiết](#req-v2-rst-004) |
| V2-SW-001 | Trình tự polling (SPEC) | [Chi tiết](#req-v2-sw-001) |
| V2-SW-002 | IRQ, lỗi và job tiếp (SPEC) | [Chi tiết](#req-v2-sw-002) |
| V2-SW-003 | Linker, ISA và ngân sách (USER/SPEC) | [Chi tiết](#req-v2-sw-003) |
| V2-PERF-001 | Cửa sổ và overflow counter (SPEC) | [Chi tiết](#req-v2-perf-001) |
| V2-PERF-002 | Dữ liệu duy nhất và replay (SPEC/CALC) | [Chi tiết](#req-v2-perf-002) |
| V2-PERF-003 | So sánh công bằng (USER) | [Chi tiết](#req-v2-perf-003) |
| V2-PERF-004 | Ranh giới vật lý và claim (SPEC) | [Chi tiết](#req-v2-perf-004) |
| V2-COMPAT-001 | Phân biệt revision (SPEC) | [Chi tiết](#req-v2-compat-001) |

<a id="s17"></a>

## 17. Phiên bản, quyết định và mục còn mở

### 17.1. Revision và tương thích

<a id="req-v2-compat-001"></a>

**V2-COMPAT-001 — Phân biệt revision (SPEC).** Driver PHẢI đọc đủ sáu word ở bảng sau trước khi cấu hình. `base` là ABI MMIO 3.0 và native GEMM 3.0. Các producer native 64 bit của revision cũ khác framing/geometry. Hai build nghiên cứu dùng cùng mã profile thí nghiệm. Ghi tham số build `RETAIN_A` và policy issuer vào manifest để phân biệt các phép đo. ABI phần mềm giữ giá trị cũ, còn các wrapper P1 và firmware ISR cần đáp ứng hợp đồng r4.5.

| Thanh ghi (offset) | `base` TK32/E2 | A-only TK64 `reload/hold` đã đo |
| --- | --- | --- |
| DEVICE_ID (0x000) | `0x44413236` | `0x44413236` |
| ABI_VERSION (0x004) | `0x00030000` | `0x80030001` |
| CAPS (0x008) | `0x0000F07F` | `0x0000707F` |
| GEOMETRY (0x00C) | `0x20080802` | `0x40080802` |
| LIMITS (0x010) | `0x00802020` | `0x00802020` |
| MEM_INFO (0x014) | `0x10048001` | `0x10048001` |

Tên r4.5 là revision tài liệu. Hai cấu hình nhận cùng ABI có thể có mức tuân thủ khác nhau. [Thanh ghi nguồn đã đo](rtl/r4_control.sv) · [Driver nguồn đã đo](fw/job.c)

| Mốc | Vai trò |
| --- | --- |
| v1.2-r2 trong repo fd8eb6a | Source IP/PIO cũ; không phải triển khai r4 |
| SPEC 2.0/r1 và r2,11/11 | Lịch sử: RAM MCU 2 KiB + RAM thêm 16 KiB; r2 đề xuất hai bank IP 2RW, retained-A/prefetch |
| SPEC 2.0-r3,16/11 | RAM hệ thống 16 KiB 1RW + 1R; IP còn 2 KiB/2RW/native 64 bit |
| SPEC 2.0-r4,16/11 | Chốt baseline một SRAM IP 512 B 1RW, TK = 32, 4 Dot4, native 32 bit, một slab/FIFO 8 |
| SPEC 2.0-r4.1,16/11 | Biên tập, sắp thứ tự điều khoản, làm rõ giới hạn baseline/nghiên cứu và bổ sung CALC; giữ phần cứng và ABI 3.0 |
| SPEC 2.0-r4.2,16/11 | thêm luồng vận hành, đặc tả theo khối, register guide, ví dụ 2×3×5 và bộ hình tín hiệu; giữ 76 ID và ABI 3.0 |
| SPEC 2.0-r4.3,17/11 | Sơ đồ tín hiệu từng chân, poster và tám trang phóng to. [Bản Markdown và checksum lưu trữ](spec/README.md) |
| SPEC 2.0-r4.4,18/11 | Ghi hành vi fetch, MUL và APB đã đo, minh họa tag lỗi và thứ tự ISR, tiêu chí demo qua MCU, đối chứng giữ A và giới hạn suy rộng. 76 mã V2, 25 thanh ghi và ABI 3.0. |
| **SPEC 2.0-r4.5, 19/11** | Chốt P1 báo lỗi từng word và phát lại fetch khi store đụng prefetch, atomic first-error, native hold/recovery, firmware và nghiệm thu bốn job. Cùng 76 nhóm V2 và 25 thanh ghi. |

| Hạng mục | r3 → r4 |
| --- | --- |
| MMIO/native | 2.2/2.1 → 3.0/3.0; ABI_VERSION = 0x00030000 |
| CAPS | 0x1F7F → 0xF07F; bit 7…11 reserved 0; bit 12 giữ, bit 13/14/15 mới |
| GEOMETRY/MEM_INFO | 0x40080804/0x10088002 → 0x20080802/0x10048001 |
| SRAM/lifetime | Hai bank 128×64 2RW → một 128×32 1RW; A/B mỗi nửa 256 B cho một chunk |
| Datapath/C | 16 Dot4/4 nhóm C → 4 Dot4/16 nhóm C; tổng C vẫn 256 B |
| Slab/FIFO | Hai slab 128 B → một 64 B; output 32×73 bit → 8×37 bit; input 2×37 bit |
| Stream/quota | 64 bit → 32 bit; C một word/beat; quota tối đa 1024, cần 11 bit |
| Watchdog | Min 2048/default 4096 → min 4096/default 8192 theo cận r4 |
| Bất biến hệ thống | MCU đã ghim, RAM 16 KiB 1RW + 1R, RR P0, ownership, số học INT8/INT32, DONE sau RAM response |
| Yêu cầu thay nghĩa | V2-BANK-005/006 r3 ngừng áp dụng; V2-BANK-008/009 quy định lifetime chunk mới |
<a id="thay-doi-r45"></a>

**Các nghĩa vụ phải kiểm lại ở r4.5**

| Mã nhóm | r4.4 và dữ liệu nguồn | Điều kiện r4.5 để ký nghiệm thu |
| --- | --- | --- |
| MEM-001/005/007, IF-005/006, ARB-002 | Guard trả word 0. Collision ghi cùng word từng gây store access fault để P1 đọc dữ liệu cũ. | Word fetch mang valid/error và thuộc đúng đường điều khiển. P0 ghi hợp lệ đúng một lần. P1 bị hoãn và đọc dữ liệu mới theo mask nếu yêu cầu còn hiệu lực. |
| IF-008, DMA-002/004/005, JOB-001/003, ERR-004 | Ranh giới offer ở cạnh fatal dễ bị suy khác nhau giữa producer và controller. | Ghi nhận handshake trên chân trước cạnh, giữ offer cũ còn hợp lệ, chặn mọi offer mới sau cạnh lỗi, tách nợ native và nợ RAM. |
| ERR-002/003, IRQ-002, SW-001/002 | Mẫu hai panel có PANEL sai và ISR ack sớm. CHUNK của lỗi output ở WRITE_C trước đây thiếu giá trị cố định. | Một nguồn thắng xác định trọn CODE/ADDR/INFO. Output/done dùng CHUNK=FF. MCU lưu chẩn đoán trước W1C, đọc C sau success, chứng minh trap và reset. |
| REG-003/004/005, BANK-004, PERF-001/003, COMPAT-001 | Hành vi subword, reject liên tiếp, cận gather và hai policy E1/E2 cần được đối chiếu với đúng profile. | Subword tác động theo word APB đã căn. CFG_REJECT giữ lỗi đầu đến START hợp lệ/reset. Cận read 22, deadline K4 48. Phép đo E1/E2 khóa các tham số còn lại. |

SPEC r4.3 và r4.4 cùng hồ sơ thử ban đầu là các mốc lịch sử. Điều kiện mới chỉ được đóng sau phép thử phù hợp với r4.5.
### 17.2. Nhật ký quyết định baseline

| ID | Thẩm quyền | Quyết định/lý do/đánh đổi |
| --- | --- | --- |
| DEC-01 | USER | MCU Ngô Bình đã ghim; INT8/INT32; M/N/K≤32/32/128 |
| DEC-02 | USER/SPEC | Firmware chọn base; dense row-major, căn 8 giữ để đơn giản guard/allocation; native 32 bit không buộc đổi căn 4 |
| DEC-03 | SPEC | MMIO 0x40001000/4 KiB, full-address/default-error, ABI 3.0 |
| DEC-04 | USER | Tổng RAM hệ thống 16 KiB 1RW + 1R; P1 fetch, CPU-data/DMA chia sẻ P0, không RAM bổ sung |
| DEC-05 | SPEC | Khóa rounded RA/RB/RC; CPU dùng phần còn lại; lỗi runtime giữ khóa tới reset |
| DEC-06 | SPEC | A/B/C không overlap; không alias/in-place |
| DEC-07 | USER | Một macro 512 B 1RW; chốt tạm sram22_128x32m4w8, không dùng hai vùng địa chỉ làm hai bank |
| DEC-08 | SPEC | Một DMA record/outstanding, cache 32 bit, pack/result 32; writer ưu tiên khi chọn record mới |
| DEC-09 | USER | Panel commit sau response; IRQ cuối/lỗi; reset chung; C lỗi không hợp lệ, không rollback |
| DEC-10 | SPEC | APB/config/runtime tách riêng; first-error, drain nợ; reset-only runtime recovery |
| DEC-11 | SPEC | Pending W1C event-wins; START đòi pending 0; ack không clear STATUS |
| DEC-12 | SPEC | WD0 disable, min 4096/reset 8192; giữ 8 counter 64 bit với snapshot |
| DEC-13 | SPEC | MEM/WB adapter non-posted, issued latch, full range/fetch/ownership guards |
| DEC-14 | ENV | Một clock/reset epoch; SRAM latency 1; response always-ready và RR fairness |
| DEC-15 | USER/SPEC | Panel 8×8/TK = 32, A/B 256 B mỗi chunk; chấp nhận reload A qua pn |
| DEC-16 | SPEC | Nạp A → B → gather/tính; không B ping-pong/retained-A hoặc load/compute overlap |
| DEC-17 | SPEC | Một slab 64 B, không gather K4 kế trước commit K4 cũ; policy nghiên cứu tách baseline |
| DEC-18 | SPEC | C 256 B/FIFO output 8 word 32; C free sau pack hết, không chờ RAM commit |
| DEC-19 | SPEC | Bảy chức năng, không ép đúng bảy file/module RTL |
| DEC-20 | SPEC | 4 Dot4 2×2, 16 multiplier; microtile 2, 16 context; cấu hình khởi đầu, chưa tối ưu PPA |
| DEC-21 | SPEC | Native 32 bit cả hai chiều, keep 4/last 1; input FIFO 2, output FIFO 8 |
| DEC-22 | USER | Bản hệ thống dùng Markdown làm nguồn quy phạm. Gói hình và bản in r4.3 được định danh theo revision. |
| DEC-23 | SPEC r4.4 | Demo hệ thống chọn `base`. Câu hỏi nghiên cứu là khi nào lưu giữ A qua panel cột giảm được thời gian toàn hàm, ở ngân sách lưu trữ và số cổng xác định. |
| DEC-24 | SPEC r4.5 | Coi P1 là cổng fetch có request được chấp nhận và response valid/error. Store CPU hợp lệ thắng khi đụng cùng word. Cơ chế replay thuộc front-end/fabric và không yêu cầu linker chèn guard tối thiểu. |
| DEC-25 | SPEC r4.5 | Mỗi lỗi runtime chọn một record trước khi mã hóa các field. Runtime fatal cô lập các offer mới và giữ nợ hiện hữu. CHUNK của output/done bằng FF. |
| DEC-26 | SPEC r4.5 | Giữ chính sách first diagnostic trong chuỗi CFG_REJECT và bộ đếm saturating 64 bit. Giữ E2 cho demo. Kết quả đối chứng tích hợp nằm ở phụ lục A.2. |

Các thông số trên tạo một baseline cụ thể để triển khai. Khi thay phải cập nhật cùng lúc mapping, interface, counters, timing và version; không suy lựa chọn baseline thành nghiệm thu hoặc xác nhận điểm mới.

### 17.3. Mục còn mở ngoài baseline

| ID/loại | Nội dung còn thiếu | Kết quả cần có |
| --- | --- | --- |
| OPEN-RES-01/nghiên cứu | Hai bản A-only TK64 đã đo được lợi ích giữ A trên 6/17 kích thước. | Đối chứng streaming 0 B trên cùng E1, tính cả storage ngoài array và đo trên workload đã chọn trước. Khảo sát panel ít hàng có đủ chỗ chứa nhiều chunk A. |
| OPEN-PHY-01/công nghệ | Binding SRAM22 IP và RAM hệ thống 16 KiB 1RW + 1R | Views/PVT, latency/mask/collision và timing phù hợp; RAM 16 KiB có thể ghép macro nhưng không thêm cổng/băng thông |
| OPEN-PHY-02/PPA | Diện tích, công suất, tần số với constraint khởi đầu 12 ns | Kết quả vật lý có provenance; không suy từ LEF/model timing |
| OPEN-APP-01/ứng dụng | Workload GEMM đại diện có căn chỉnh/tail, lớn/nhỏ và shape bất lợi | Cơ sở chọn workload; chạy model AI đầy đủ chỉ khi có graph/pipeline thực |
| EVID-01/triển khai | `8b37043` boot và ghi C trên các job đã đo. Đã thấy lỗi ở guard fetch, store/prefetch theo mục tiêu mới, first-error, direct native và beat phát thêm sau fatal. | Chạy lại các witness trước/sau sửa, đóng các nhánh reset, stall và các detector theo vPlan. |
| EVID-02/phần mềm | ELF cũ fit và chạy trên RAM hành vi đã preload. ISR ghi W1C trước chẩn đoán và đầu vào driver có thể xóa pending cũ quá sớm. | Trace MCU dùng C sau success, bị chặn khi fatal rồi đọc C mới đúng sau reset. Đường nạp ảnh trên phần cứng thuộc bước tích hợp vật lý. |
| EVID-03/timing logic | Cận CALC 22 read/slab. Mô phỏng base đã quan sát tối đa 41 chu kỳ/K4 trên tập ca gốc. | Phủ miền shape và các giả thiết để đóng K4≤48, Ccore≤1.616, overhead/deadline DMA≤16 và grant≤4. |
| EVID-04/lợi ích | Có CPU scalar/SIMD, polling/IRQ, 17 cặp giữ A và 17 cặp chỉ đổi issuer E2/E1 trên TK64 reload. | Chốt workload mục tiêu và đo đối chứng streaming 0 B. Khi công bố diện tích, tần số hoặc điện năng, thêm mapping/STA/activity cùng ranh giới. |

Số bank/cổng, width, mapping, frame order, buffer baseline và policy lỗi đã có giá trị cụ thể. Cơ chế mới và kết quả nghiên cứu vẫn là công việc phải làm; không gắn nhãn hoàn tất nghiên cứu chỉ vì SPEC đã cập nhật.

<a id="nghiem-thu-demo"></a>

### 17.4. Phạm vi nghiệm thu demo RTL

Đối tượng là SoC `base`, dùng MCU chạy firmware thật. Một job thành công phát đúng một xung `job_complete`. Job gặp fatal hoặc bị reset khi còn chạy phát 0 xung hoàn tất cho lần START đó. Trong bốn job dưới đây, số xung theo thứ tự phải là **1, 1, 0, 1**. Phần mềm có thể đọc `STATUS.JOB_DONE` sticky nhiều lần. TB phải quan sát cả hai đầu P0 (owner CPU/DMA), retirement/trap của MCU và các transfer APB. Golden C tính độc lập theo (i,j,k) trên ma trận gốc, không sao chép logic gather của DUT.

| Bước | Kích thích và quan sát bắt buộc | Oracle nghiệm thu r4.5 |
| --- | --- | --- |
| 1 · Hai job tốt cùng boot | Job 1 polling, job 2 IRQ. Dùng A/B khác nhau để ít nhất một phần tử C tại địa chỉ dùng lại phải đổi. Ghi lại hai START đã nhận, từng lần DMA ghi và từng `job_complete`. | Mỗi job ghi đủ M×N word đúng địa chỉ, đúng giá trị, không ghi trùng, các word canary ở ngoài vùng C giữ nguyên giá trị. Sau JOB_DONE, CPU retire load C và thực sự dùng kết quả (ví dụ lưu checksum vào mailbox). So checksum với host và đối chiếu độc lập từng C cùng các load CPU. IRQ/DONE và W1C thuộc đúng job. |
| 2 · Job 3, lỗi IRQ ở 8×9×32 | START sau khi đã xử lý pending. Tại response OK cho C cuối của panel thứ hai, đặt output dư khi trước cạnh slot đầy, count=budget=72 và PHASE=WRITE_C (4). | Lấy đúng cạnh tiêm lỗi. `ERR_CODE=0x13`, `ERR_ADDR=0`, `ERR_INFO=0xFFFF4004`, COMPLETED=1, TOTAL=2, JOB_DONE=0. Cạnh lỗi đặt `IRQ_PENDING.ERROR=1` và giữ `panel_commit=job_complete=0`. `PANELS.COMPLETED` giữ bằng 1 tới reset. Lưu ba word CODE/ADDR/INFO trong ISR trước W1C ERROR, đọc lại pending. |
| 3 · Đọc C khi còn khóa | Sau W1C, chính MCU thực thi `lw C[0]` ở panel 0 đã commit, địa chỉ căn 4 và vẫn locked. | `mcause=5`, `mepc` đúng địa chỉ lệnh load, không có write-back dữ liệu cho đích của lệnh. Lock, first-error và trạng thái C của job lỗi giữ đến reset. |
| 4 · Reset và job 4 | Reset chung tất cả owner, memory server và MCU. Cài lại handler, nạp dữ liệu mới, thực hiện START mới rồi cho MCU dùng C mới. | Không có response/commit/DONE thuộc job cũ sau reset. Mọi C và kết quả MCU khớp golden mới. Nếu ca lỗi ở bước 2 đã quiet, dùng thêm một phép reset giữa giao dịch còn nợ để kích hoạt kiểm epoch trong vPlan. |

Bộ kích thích xác định dùng cùng base cho cả bốn job. Job 1 và 2 có M×N×K=2×3×5, checksum signed của C lần lượt là 155 và 11. Job 4 có 1×1×1, A=−7, B=9 nên C=−63. Cần kèm source/ELF/hashes, dữ liệu đầu vào và log theo cạnh để đóng chuỗi. [Ảnh A/B và golden chạy được](verification-plan.md#gemm-c) · [Bốn START và từng kết quả](verification-plan.md#fw-chain)

Ở bản `8b37043`, nhóm kiểm thử đã có 74 lượt số học với 18.316 giá trị C được so (base 26 lượt/6.890, A-only 34/6.818, CPU 14/4.608). Monitor hai panel thấy INFO=0x00014004. MCU ack ở chu kỳ 2.337 và đọc CODE ở 2.379. Chuỗi bốn job cùng lịch boot/reset trên đang chờ RTL/firmware phù hợp. [vPlan](verification-plan.md) · [Trace đã đo](evidence/8b37043/irq.log)

Mô phỏng dùng chu kỳ TB 12 ns. Nghiệm thu demo chức năng kết thúc ở các oracle trên. Công bố tần số vật lý cần STA theo V2-RST-004. Công bố ưu thế SRAM 512 B trước streaming 0 B cần phép so riêng ở Phụ lục A.

<a id="appendix-a"></a>

## Phụ lục A. Lý do thiết kế và hướng nghiên cứu — không quy phạm

Phụ lục này ghi cơ chế nghiên cứu, kết quả đo và giả thuyết tiếp theo. Các biến thể dùng build riêng. Phần quy phạm ở trên áp dụng cho `base`.

### A.1. Những lựa chọn bảo thủ và chi phí của chúng

| Lựa chọn baseline | Lý do chọn ban đầu | Chi phí và điều chưa được kết luận |
| --- | --- | --- |
| Request kế sớm nhất E2 | Tách retire response khỏi tạo request mới, giảm trạng thái cập nhật đồng thời | Chặn DMA ở tối đa 0,5 word/chu kỳ dù P0 có thể nhận một access/chu kỳ; không phải ràng buộc vật lý của SRAM |
| Một slab, nạp–gather–issue theo pha | Ownership rõ, không cần overwrite byte còn sống hoặc phân xử loader/reader cùng pha | Các khoảng chờ nối tiếp làm multiplier/cổng SRAM rảnh từng pha; chưa tối ưu throughput |
| 4 Dot4 và FIFO nhỏ | Giảm tài nguyên khởi đầu, giữ một cấu hình cụ thể để triển khai | Không chứng minh tối ưu hơn 8/16 Dot4 hoặc buffer lớn hơn |
| Monitor runtime, counter và guards | Giữ chẩn đoán, hợp đồng lỗi và tính đúng khi tích hợp | Có chi phí area/timing; chưa được đo riêng hoặc tự động loại bỏ |

Issuer cho phép E1 vẫn có thể giữ tối đa một outstanding sau cạnh. Khi bật E1, điều kiện retire/chọn request, lịch pack và tranh chấp vẫn quyết định thời gian. [Đối chứng cùng TK64 reload](#doi-chung-e1-e2)

Thời gian toàn hàm phụ thuộc cấp credit, pack, tranh chấp cổng, fill/drain và backpressure. Số chu kỳ của từng profile được đo tại cùng hai marker firmware. [Bảng đo](results.md)

### A.2. Ứng viên để xác định cơ chế, chưa phải tính năng baseline

| Ứng viên | Quy tắc dự kiến | Cơ hội và giới hạn |
| --- | --- | --- |
| B-bypass | Giữ A-chunk trong SRAM; đưa B từng nhóm K4 vào slab, giữ slab tới khi mọi context dùng xong | Bỏ đường B ghi rồi đọc SRAM; không tự giảm traffic DMA; có thể tăng khoảng ngắt quãng cấp dữ liệu |
| Giữ A qua panel cột | Profile A-only với một chunk TK64 có thể giữ A cho panel N kế tiếp. | Hiệu quả quan sát ở N>8 và K≤64. Miền có lợi khi thay cách chứa nhiều chunk còn cần đo. |
| Streaming A/B theo K4 | DMA gather đúng thứ tự slab, đưa cả hai toán hạng vào slab mà không qua SRAM IP | Đối chứng để xét SRAM có cần thiết không; đổi thứ tự cấp dữ liệu và phải tính chi phí AGU, tail, pack, backpressure |
| Giữ word/byte dư qua K4 | Giữ phần còn cần ở K4 sau thay vì đọc lại | Tập trung shape có đọc lặp như §15.6; không kỳ vọng giảm reads ở mọi shape |

Với B-bypass ở max job, CALC có thể bỏ 4096 write và 4096 read B trong SRAM, tức 8192 trong tổng 16384 access nội bộ, nếu giữ nguyên lượng dữ liệu gửi. Traffic DMA A/B vẫn 32768 B theo lịch panel/chunk đó. Frame B hiện tại duyệt k rồi j, nên các nhóm K4 nối tiếp nhau trong stream đã packed; trong RAM hệ thống, giữa các hàng vẫn có thể có khoảng nhảy N−rn byte. Nhận từng nhóm K4 có thể giữ nguyên chuỗi byte/frame bên ngoài và chỉ đổi credit/lịch bên trong, nhưng điều kiện “B viết xong toàn chunk rồi mới tính” của baseline phải thay. Bản A-only đã đo dùng đồng thời TK64 và DMA E1. Để tách lợi ích riêng của B-bypass cần một cặp cấu hình chỉ đổi đường B. PPA còn mở.

Giữ A với Q=1 không cần tăng C: hoàn tất và pack từng panel rồi tái dùng C 256 B trong khi A vẫn sống. Nếu đổi vòng lặp để dùng chung một A-chunk qua nhiều panel còn thiếu các chunk K sau, mới cần giải quyết nhiều partial-C hoặc spill về RAM. Không đồng nhất hai trường hợp.

Khi so sánh, cần có đối chứng DMA/overlap đơn giản và streaming trực tiếp, đồng thời công khai chênh lệch buffer/control. Nếu phương án không SRAM thắng trên workload mục tiêu sau tính toàn bộ chi phí, dung lượng 512 B cần được xem lại; nó là lựa chọn tạm thời, không phải kết luận phải bảo vệ bằng mọi giá.

<a id="giu-a"></a>

#### A.2.1. Kết quả giữ A và thí nghiệm quyết định

Cặp `reload/hold` cùng ABI thí nghiệm `0x80030001`, dùng SRAM A-only 512 B, một slab K4, B streaming, TK64, E1, bốn Dot4 và một outstanding. Chỉ `RETAIN_A` đổi giữa hai build. Mỗi cặp dùng cùng ELF, seed, layout, RAM, chế độ polling và clock. Một word P0 bằng 4 B. Số đọc A/B ở hai kích thước dưới đây lấy tại các giao dịch DMA thực. [Bằng chứng mẫu dữ liệu và số đếm](evidence/8b37043/fixture.json)

| M×N×K | Cấu hình | A đọc (word) | B đọc (word) | C ghi (word) | Chu kỳ toàn hàm |
| --- | --- | ---: | ---: | ---: | ---: |
| 32×32×64 | reload | 2.048 | 2.048 | 1.024 | 37.592 |
| 32×32×64 | hold | 512 | 2.048 | 1.024 | 26.819 |
| 1×32×128 | reload và hold, mỗi bản | 128 | 1.024 | 32 | 8.850 |

Ở 32×32×64, bốn dải panel M tránh ba lần nạp lại mỗi dải. Mỗi lần nạp A là 8×64/4 = 128 word. Tổng giảm 1.536 word, tương đương 37,50% tổng số word DMA đọc. Toàn hàm giảm 10.773 chu kỳ, tức 28,66%. Đọc SRAM IP vẫn là 2.048 lần ở mỗi bản. Với 17 kích thước đã chạy, sáu cặp nhanh hơn và 11 cặp hòa. Ở 32×32×128 hai bản đều mất 72.298 chu kỳ. Chín kích thước thuộc kế hoạch ban đầu và tám kích thước được bổ sung để khảo sát. [Số đo từng cặp](results.md)

Mẫu ban đầu lặp giá trị sau 1.024 byte. Khi điểm tiêm lỗi đảo riêng bit 10 địa chỉ đọc A hoặc B, mẫu này vẫn cho đủ C đúng ở 32×32×64. Mẫu thưa đặt A[0,0]=1, A[16,32]=−2, B[0,0]=3 và B[32,8]=5, các ô còn lại bằng 0. Golden tính tay chỉ có C[0,0]=3 và C[16,8]=−10 khác 0. Mẫu thưa bắt được cả hai lỗi tại C[0,0]. Khi trả địa chỉ về đúng, toàn bộ C khớp và cả hai số chu kỳ trùng bảng trên.

**Giả thuyết tiếp theo.** Điều kiện K≤64 phản ánh cách bố trí chunk của RTL hiện tại. Ở 1×32×128 có bốn panel cột nhưng cả A chỉ chiếm 128 B, tức 32 word. Số đo 128 word A tạo cơ hội loại tối đa 96 lượt đọc nếu giữ được cả hai chunk qua các panel. Cần thiết kế địa chỉ/valid của từng chunk và đo lại chi phí. Dung lượng vừa SRAM tự nó chưa xác lập mức giảm chu kỳ.

Để quyết định giữ macro 512 B, đối chứng là streaming cả A và B qua slab với **0 B SRAM toán hạng**. Hai phía dùng cùng bốn Dot4, số slab, giới hạn cổng và outstanding, DMA E1, chính sách host, dữ liệu, layout, ELF và cách đo toàn hàm. Công bố thứ tự đọc bắt buộc của từng bên, traffic A/B/C, read/write SRAM IP, FF/mux/FIFO/slab, area và timing ở cùng library/PVT. Chốt workload trước lượt so, giữ cả tiny, GEMV và tail. Đường pack nguyên word và phương án hai slab là thí nghiệm riêng, mỗi phép bật/tắt giữ cùng profile để đo hiệu quả của chính nó. [Kế hoạch đối chứng](experiment.md)

<a id="doi-chung-e1-e2"></a>

#### A.2.2. Đối chứng chỉ đổi thời điểm issuer nhận yêu cầu

Từ cùng source, chỉ đổi tham số cho issuer giữa E2 và E1. Cả hai dùng TK64, A-only `reload`, một slab, polling, seed 37, cùng ELF, dữ liệu và cùng scoreboard. Cả 17 cặp cho toàn bộ C đúng và số lượt DMA/SRAM giống nhau. So chu kỳ **toàn hàm**, E1 hòa 11 ca và chậm hơn E2 ở 6 ca (7 hoặc 28 chu kỳ). Ở 32×32×64, E2 mất 37.564 chu kỳ toàn hàm và 37.420 chu kỳ job. E1 tương ứng 37.592 và 37.450, với 60 acceptance liền cạnh trên 5.120 giao dịch. Delta toàn hàm E1−E2 là +28 chu kỳ. Phép so này có phạm vi TK64 reload và lịch đã đo. Baseline chức năng TK32 vẫn dùng E2. Bảng trong ZIP có quy ước cột `delta_call=call_E2−call_E1`. [Diff một tham số và bảng `issuer/paired.csv`](evidence/DA20261-r44-bang-chung-phan-bien.zip)

### A.3. Diện tích SRAM, FF và chi phí ngoài array

Macro đang chọn là [SRAM22 sram22_128x32m4w8, revision de0a9a7](https://github.com/ucb-substrate/sram22_sky130_macros/tree/de0a9a7cdabf941c807a5ab35864f80d97fccfea/sram22_128x32m4w8), có một cổng 1RW và byte-mask. LEF cho bounding box 416,760×224,320 µm, diện tích khoảng 0,093488 mm². CALC từ cell `sky130_fd_sc_hd__dfxtp_1` kích thước 7,36×2,72 µm: riêng 4096 DFF lưu bit là khoảng 0,081999 mm².

Hai số chưa chứng minh register file nhỏ hơn macro: phía FF còn mux đọc, decode/enable ghi, clock tree và routing; phía macro còn wrapper, halo và routing. So sánh công bằng cần cùng dung lượng, port, latency, mask và ranh giới vật lý. RF nhiều cổng là cấu hình khác, không phải cùng ngân sách một cổng. Không gán lợi thế năng lượng cho SRAM khi chưa có số đo.

§7.2 đã tính C, slab, FIFO, pipeline và chỉ rõ phần metadata/control chưa cộng. Chi phí ngoài macro cần được báo riêng, thay vì chỉ nêu “SRAM 512 B”.

### A.4. Monitor, counter và guards không tự chuyển thành SVA

`out_excess`, kiểm metadata/done, first-error và các guards đang là nghĩa vụ phần cứng của baseline. SVA chỉ quan sát trong mô phỏng/formal không thay khả năng báo lỗi khi triển khai. Muốn chuyển một detector thành giả định môi trường hoặc assertion-only cần thu hẹp hợp đồng lỗi rõ ràng; không giữ nguyên lời hứa runtime sau khi bỏ detector.

Baseline dùng tám counter 64 bit và snapshot LO/HI. Mã đã đo khai báo 576 bit cho tám counter và snapshot, trong đó chỉ phần cao của snapshot phục vụ PERF_HI. Số FF thực cần số liệu sau mapping. Tại 32×32×128, `base` polling mất 78.894 chu kỳ toàn hàm và 78.748 chu kỳ JOB_CYCLES. Counter khởi tạo lại mỗi accepted START, còn WD_LIMIT=0 cho phép khoảng chờ dài. Phương án counter 32 bit cần đánh giá saturation, driver, diện tích và timing như một biến thể riêng.

Quyền sử dụng C phụ thuộc response cuối, success toàn job và reset epoch. Các phép thử định hướng còn bộc lộ lỗi ở fetch, chẩn đoán, ISR, trực tiếp native và ranh giới fatal. [Trạng thái demo](#nghiem-thu-demo) · [Bộ kiểm phản biện và log gốc](evidence/DA20261-r44-bang-chung-phan-bien.zip)

### A.5. Điều gì mới có thể được gọi là đóng góp

[Buffets, §3](https://ysshao.github.io/assets/papers/Buffet_ASPLOS19_Final.pdf) đã mô tả quản lý vòng đời dữ liệu và cấp credit; [OpenGeMM, §3.3](https://arxiv.org/html/2411.09543v2) đã dùng prefetch/output buffering để giảm chờ. Vì vậy B-bypass, giữ A, overlap hoặc lựa chọn 512 B tự thân chưa xác lập tính mới. Cần xác định quy tắc phần cứng khác cơ chế gần nhất, lợi ích và trường hợp không có lợi.

Đóng góp ở cấp hệ thống cần nêu miền tái sử dụng, số truy cập được loại bỏ, chu kỳ toàn hàm và chi phí phần cứng ở điều kiện đo tương đương. Đối chứng streaming 0 B và workload ứng dụng sẽ quyết định liệu lợi ích quan sát được có đáng chi phí SRAM. [Thí nghiệm và giới hạn](#giu-a)

<a id="appendix-b"></a>

## Phụ lục B. Minh họa timing hiện hành — không quy phạm

Các cột là giá trị/sự kiện tại cạnh lên, lấy từ tín hiệu trước cạnh theo §1.4, trừ dòng ghi rõ “sau cạnh”. Các waveform rời rạc sau minh họa hợp đồng đã có; không là testcase, tổng latency cam kết hoặc kết quả mô phỏng. Giả định không reset/lỗi và điều kiện credit thích hợp.

### B.1. DMA một outstanding, response một chu kỳ

```text
Cạnh                  E0    E1    E2    E3
req_valid              1     0     1     0
req_ready              1     1     1     1
req_fire               1     0     1     0
rsp_valid              0     1     0     1
rsp_ready              1     1     1     1
rsp_fire               0     1     0     1
Giao dịch              A   rspA   B   rspB
```

E1 không nhận request mới của chính master đó trong baseline. P0 vẫn có thể nhận master còn lại ở E1. Một request bị stall phải giữ valid/payload tới acceptance hoặc reset chung; waveform trên chưa có tranh chấp.

### B.2. Native giữ payload khi stalled

```text
Cạnh                  E0    E1    E2    E3
in_valid               1     1     1     0
in_ready               0     0     1     1
in_data/keep/last       D     D     D     -
in_fire                0     0     1     0
```

Beat D chỉ được nhận một lần tại E2. Giá trị “-” không được tiêu thụ; đây không phải yêu cầu ép data về 0 sau mọi handshake.

### B.3. Native done và JOB_DONE hệ thống

```text
Cạnh                            E0    E1    E2    E3
out_fire của beat cuối            1     0     0     0
native done trước cạnh            0     1     0     0
native cmd_ready trước cạnh       0     0     1     1
req_fire C write cuối             0     0     1     0
rsp_fire C write cuối, OK          0     0     0     1
panel_commit                     0     0     0     1
job_complete                     0     0     0     1
STATUS.JOB_DONE sau cạnh          0     0     0     1
```

Ở lịch này, `out_fire` cuối tại E0, hệ thống lấy mẫu native done khi cmd_ready=0 tại E1, rồi dùng cờ đã chốt từ E2. Write cuối được chấp nhận tại E2 và có response OK ở E3. Tại E3 phải đồng thời đủ input, nợ sạch, core idle/ready và không có lỗi mới. Nếu response đến muộn, JOB_DONE đợi đến cạnh đủ toàn bộ điều kiện. [V2-DONE-002](#req-v2-done-002)


<a id="appendix-c"></a>

## Phụ lục C. Nguồn và lịch sử đối chiếu

### C.1. Nguồn và provenance

Các revision r4 và r4.1 đã đối chiếu nguồn IP v1.2-r2 ở `fd8eb6a`, SPEC r3 và draft ngày 11/11/2026 có SHA-256 `ed03232e8c98393d09ad7b2dbc002d11b67751ada0390c826f54b18f352e36ee`. Các phép tính ở những revision đó mô tả traffic DMA và truy cập SRAM IP. Số chu kỳ từ mô phỏng RTL được dẫn riêng theo commit ở [§17.4](#nghiem-thu-demo) và [Phụ lục A.2.1](#giu-a).

| Nguồn đã đọc chọn lọc | Nội dung dùng / giới hạn |
| --- | --- |
| Draft ngày 11/11/2026 — lịch sử | Miền 32/32/128, SRAM IP 2 KiB, DMA thay PIO, panel commit/IRQ/reset; phương án RAM bổ sung đã được USER thay ngày 16/11 |
| USER ngày 16/11/2026 | RAM MCU tổng 16 KiB, giữ 1RW + 1R; bỏ RAM bổ sung; SRAM IP một macro 512 B 1RW; đồng ý cụ thể hóa các thông số phụ thuộc trong r4 |
| `SPEC.md` v1.2-r2, `docs/module-contracts.md`, `docs/ip-interface.json` | Native command/stream, frame/panel order, Dot4/context, reset; miền kích thước và ABI cũ không có hiệu lực cho v2 |
| `docs/apb-registers.json`, `docs/apb-register-map.md` | Đối chiếu ABI 1, byte strobes, snapshot; không sao chép PIO hoặc sticky adapter-fault policy sang v2 |
| `docs/mcu-source-authority.md`, `docs/mcu-target-source.json`, `docs/mcu-integration-contract-draft.md`, `docs/mcu-source-update-20261111.md` | Source authority, MCU 2 KiB, APB, giới hạn bằng chứng; các OPEN về kiến trúc được người dùng giao đóng nay được thay bằng SPEC này |
| `docs/decision-log.md`, `docs/sram-static-schedule.md`, `docs/research-phase2/architecture-eco.md`, `docs/research-phase2/literature.md` | Lịch 1RW, compact-bank 64 word, chi phí context/FIFO; folded Dot4 và cache nghiên cứu không tự nhập baseline |
| `docs/traceability-matrix.md` | Phân biệt intent, observer và evidence cũ; không ánh xạ PASS v1 thành PASS v2 |
| `rtl/gemm_subsystem_top.sv`, `rtl/datapath/operand_staging.sv`, `rtl/memory/sram_wrapper.sv`, `rtl/memory/sram_1rw_behav.sv` | Kiểm trực tiếp legal-command cũ, LOAD/COMPUTE/DRAIN, bank parity, accepted/written counts, FIFO, latency đọc và giới hạn compact |

Nguồn MCU được ghim bằng commit và Git blob. Bảng tra file cần để dựng MCU, hai patch tích hợp và script chuẩn bị nằm trong repository. [Source lock](mcu/source-lock.json) · [MCU tại commit gốc](https://github.com/ngobinh1/AI_ACCELATOR/tree/8355b21accc4675f857f009f7e14b558ae672818)

Đã đọc trực tiếp `rtl/core/core_top.v`, `rtl/bus/apb_bridge.v`, linker và phần liên quan của instruction decoder. Đã tải thêm đúng revision và đối chiếu blob cho `hazard_unit.v`, `stage_mem_wb.v`, `csr.v`, `sync_2ff.v`, `stage_if.v`, `be_gen.v`, `firmware/Start.S` vào thư mục làm việc của chat để kiểm đường stall/trap/IRQ. Đã đọc và đối chiếu blob model `rtl/memory/sky130_sram_2kbyte_1rw1r_32x512_8.v` cho timing RAM cũ. Không sửa snapshot nguồn. [Cây source MCU đã ghim](https://github.com/ngobinh1/AI_ACCELATOR/tree/8355b21accc4675f857f009f7e14b558ae672818).

### C.2. Tham khảo chính thức đã đọc ngày 11/11/2026

| Tài liệu / phiên bản / phần thực sự đọc | Vai trò áp dụng và giới hạn |
| --- | --- |
| [IEEE/ISO/IEC 29148-2018](https://standards.ieee.org/ieee/29148/6937/) và [ISO, edition 2, 2018-11](https://www.iso.org/standard/72089.html): trang giới thiệu và abstract | Tham khảo mục đích kỹ nghệ yêu cầu, thông tin yêu cầu và chất lượng phát biểu. **Không có toàn văn**, không viện dẫn số điều khoản hay tuyên bố tuân thủ toàn chuẩn |
| [Arm IHI 0024E, ID022823, 2023](https://documentation-service.arm.com/static/63fe2c1356ea36189d4e79f3?token=): PDF, phần APB Revisions; §2.1; §3.1–3.5; state diagram chương 4 | Căn cứ giao thức APB; chọn profile APB4 với PSTRB, PREADY, PSLVERR. Không chọn APB5, PWAKEUP, user/parity/RME. Trang HTML [Arm support](https://support.arm.com/documentation/ihi0024/e/?sc_lang=en) không có văn bản đọc được; đã dùng PDF chính thức, đối chiếu [danh mục AMBA](https://www.arm.com/architecture/system-architectures/amba/amba-specifications) |
| [IEEE 1685-2022](https://standards.ieee.org/ieee/1685/10583/): abstract; [Accellera IP-XACT](https://www.accellera.org/downloads/standards/ip-xact); [User Guide 2023](https://www.accellera.org/images/downloads/standards/ip-xact/IPXACT-2022_user_guide.pdf), phần khái niệm, §3.1.4–3.1.6 đọc chọn lọc | Dùng checklist metadata về port/interface, address space, memory map, register/field và tham số. Không đọc toàn văn IEEE 1685; Markdown này không phải XML IP-XACT compliant |
| [SystemRDL 2.0, January 2018](https://www.accellera.org/images/downloads/standards/systemrdl/SystemRDL_2.0_Jan2018.pdf), §9.4–9.6, §9.10 và bảng thuộc tính liên quan; [trang phát hành](https://www.accellera.org/downloads/standards/systemrdl) | Tham khảo tách quyền SW/HW, reset, write-one-clear và precedence. Chọn quy tắc cụ thể tại §6/§10; không tạo SystemRDL hoặc tuyên bố đã sinh/kiểm RTL |
| [OpenTitan Hardware Design](https://opentitan.org/book/doc/contributing/hw/design.html), Detailed Specification và Initial Skeleton Design; [Register Tool](https://opentitan.org/book/util/reggen/), access/field/reset definitions; [DMA Theory of Operation](https://opentitan.org/book/hw/ip/dma/doc/theory_of_operation.html), memory regions, operation và lỗi/hang | Thực hành tham khảo cho cấu trúc hợp đồng, register descriptions và chẩn đoán. Các trang nhánh `master` tại ngày đọc, không có release bất biến được ghim. Không nhập TL-UL, security perimeter, hash, mailbox hoặc DMA tổng quát của OpenTitan |

Các URL là nguồn tham khảo tùy chọn, không chứa điều khoản cần đọc thêm để lập trình baseline này. Quyết định riêng DA20261 được đặc tả đầy đủ bên dưới. Không dùng cụm “đạt chuẩn công nghiệp” cho tài liệu.


### C.3. Ghi chú biên tập r4.2

R4.2 được biên tập từ r4.1 SHA-256 `782a2768b8c93d614cd0e211e37d7ec5c62715725abb3fbbfc02e8d3da19ad31`. Các chương từ §8 cũ chuyển thành §9 trở đi để dành §8 cho đặc tả theo khối; requirement ID và ABI giữ nguyên. Phần nguồn ở §1.3–1.4 cũ chuyển vào C.1–C.2. Kiểm bảo toàn điều khoản, register, phép tính và bản vẽ được ghi trong hồ sơ bàn giao r4.2; không chuyển kết quả kiểm tài liệu thành RTL/PPA PASS.

Bộ hình r4.3 lưu tại [draw.io](spec/DA20261_Kien-truc_SPEC-2.0-r4.3.drawio) và thư mục `spec/figures/`. Các hình giữ giá trị minh họa của revision phát hành. Giao diện P1, retry do collision và trường lỗi của r4.5 dùng bảng trong [§4](#p1-r45) và [§12](#loi-r45).

### C.4. Ghi chú biên tập r4.3

Bản này phát triển từ r4.2 SHA-256 `1437ed208515d47a7000065f8964c526b851a27f0fbea11592e5c80d15979747`. Giữ nguyên các cụm hợp đồng, bảng register/reset/mask, code block và phép tính; cập nhật nhãn phiên bản tại V2-COMPAT-001. Hình 2 được thay bằng poster từng chân; thêm Hình 9–16, §5.7 và [danh mục tín hiệu](spec/DANH-MUC-TIN-HIEU.md).

Khi biên tập r4.3, tác giả tham khảo cách trình bày của `i2c_spec_v2.docx` và `APB-SPI Specification version 12_11_26.pdf`. Sơ đồ mô tả kiến trúc mục tiêu DA20261. Tên cổng MCU/APB đối chiếu với source MCU `8355b21`.

Gói r4.3 chứa Markdown, draw.io, SVG/PNG và hồ sơ kiểm tra tại thời điểm xuất. [Báo cáo r4.3](spec/BAO-CAO-r4.3.md)

### C.5. Nguồn r4.4

R4.4 kế thừa đầy đủ hợp đồng r4.3 có SHA-256 `b975e2a317cc8c4631e41001a2d7f0ea6166b5b92fa71df4a2f6e49d1a81bd96`. Hình vẽ của r4.3 mô tả baseline phần cứng dùng cho demo. Lượt chạy ở `8b37043` và các probe bổ sung dùng cùng ELF SHA-256 `79f54b1bcc6411af7bc91a7ce5c32751f3242c425a8a1e3f42cdf51d659ea161`. [Markdown gốc](spec/SPEC-2.0.md) · [Checksum gói r4.3](spec/SHA256SUMS.txt) · [Bộ bằng chứng của commit đã đo](evidence/8b37043/README.md)

### C.6. Nguồn và phạm vi kiểm của r4.5

Bản gốc để đối chiếu là r4.4 tại `25852f858df9dd2483f9c43c7cf19498e323d2a4`, SPEC SHA-256 `39fec33f6932987be085dea8180f9a81d0da79515254e8669f69433b63e46886`. RTL và dữ liệu thực nghiệm tham chiếu `8b37043`. Các con số tốc độ dùng ELF SHA-256 `79f54b1bcc6411af7bc91a7ce5c32751f3242c425a8a1e3f42cdf51d659ea161`. Các ca fetch/store/subword bổ sung dùng các chương trình thử riêng ghi trong testbench. RISC-V C cho phép lệnh 32 bit bắt đầu ở biên 16 bit. Việc chọn `mcause=2` khi một word P1 bắt buộc bị guard chặn là quy ước tích hợp của DA20261. Ca beat mới sau fatal dùng lại firmware đã ghim. [RISC-V C, IALIGN=16](https://docs.riscv.org/reference/isa/v20260120/unpriv/c-st-ext.html) · [Bản gốc r4.4](https://github.com/hoafff/DA20261/blob/25852f858df9dd2483f9c43c7cf19498e323d2a4/system/r4/SPEC.md) · [Bằng chứng kiểm tra và lệnh chạy](evidence/DA20261-r44-bang-chung-phan-bien.zip)

ZIP phản biện có SHA-256 `15b32b4f5d73d0e985625ba12c02453573bf3601747dc3168506efb70d92ae62`. Bên trong, `directed/observations.json` ghi kết quả từng ca, `directed/software-3.log` ghi 160 layout, `issuer/paired.csv` ghi đối chứng E1/E2. `replay/manifest.json` và `probes/logs/irq.log` lưu lần tái lập runner và trace IRQ. Đợt này phát hành tài liệu mục tiêu r4.5. Phép tính mô hình, lượt chạy ở revision cũ và kết quả nghiệm thu RTL/FW mới có trường provenance riêng trong vPlan.
