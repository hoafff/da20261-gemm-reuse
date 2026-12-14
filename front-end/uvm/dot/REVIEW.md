# Phụ lục UVM · rà soát SPEC, vPlan và quy trình nghiệm thu

**Bản làm việc 14/12/2026, A1-Compact V4, HEAD `420cf33`.** Đọc cùng [kết quả](RESULTS.md), [bản đồ phạm vi](coverage.csv) và [lệnh tái lập](README.md). Đây là phụ lục của vPlan đang dùng; không thay chuẩn, không đổi tập 95 yêu cầu hay 43 testpoint. Tách kết quả test khỏi quyết định đóng yêu cầu.

## 1. SPEC: giữ quy tắc; làm rõ cách quan sát

[§1](../../../SPEC.md#compact-scope) cho Compact ưu tiên tại điểm thay đổi, phần còn lại kế thừa r4.5. Đánh giá theo chân trước cạnh lên và theo từng profile. Không dùng kết quả test để định nghĩa lại hành vi. Trong phần đã kiểm, chưa thấy mâu thuẫn buộc sửa `SPEC.md`. Có ba chỗ người viết kế tiếp dễ diễn giải sai:

| Vấn đề | Cách viết tiêu chí có thể bác bỏ | Cơ sở / phần chưa quyết |
| --- | --- | --- |
| DONE của core và SUCCESS toàn hệ | Nếu fire output cuối ở t thì lấy mẫu `native_done` ở t+1, không sớm/muộn/lặp. Chỉ kết luận SUCCESS sau ACK đủ owner, quota và panel, khi hết nợ sau cạnh. Không suy SUCCESS chỉ từ DONE. | [SPEC §4](../../../SPEC.md#compact-strip), [§5](../../../SPEC.md#compact-dma). Lịch ép chờ không thuộc giả thiết cận tiến triển thông thường [§8](../../../SPEC.md#compact-perf). |
| DRAIN, HALT và dữ liệu C | Ghi rõ kiểm `STATE=6`, không dùng riêng cờ `halt` vì nó cũng bật ở 5. Fatal giữ khóa, có thể trả nợ cũ, cấm commit mới. Phải tách “word đã ghi” và “panel đã commit”. | [§7](../../../SPEC.md#compact-fault). Bằng chứng cùng một panel đã commit nhưng 64 hoặc 65 word được nhận. C của job lỗi đều không hợp lệ. |
| ACK, IRQ pin và vào ISR | Phân biệt cạnh ACCESS ghi W1C, cạnh sự kiện, mức pin và quyết định CPU. Sự kiện thắng W1C cùng cạnh; hạ pin không đồng nghĩa ISR đã dừng. Cho phép một lần vào trễ khi pending=0 nếu không tiêu thụ lại hoặc tạo START. | [§7](../../../SPEC.md#compact-fault) và [V2-IRQ-002](../../../reference/r4.5/SPEC.md#req-v2-irq-002). Nên dẫn chiếu ngoại lệ kế thừa ngay tại quy tắc IRQ trong lần duyệt SPEC sau. Không quy định số chu kỳ ISR cố định từ số đo. |

**Hai quyết định thật sự còn mở:** [CMP-BOOT-01 và CMP-TEST-01](../../../SPEC.md#compact-integration), dòng 197 và 217. Nhóm tích hợp cần chọn ai giữ CPU, giao thức nạp/xác thực/timeout/readback và cách truy cập SRAM, clock/reset trong chế độ test. Khi có giao diện, chốt điều kiện nhả CPU, phản ứng ảnh lỗi/timeout và cách quan sát qua cổng công bố; không đặt ngưỡng tùy ý hoặc tính preload testbench là boot sản phẩm. V2-RST-004, V2-PERF-004 và IC-PHY-01 vẫn DEFERRED.

## 2. VPLAN: bổ sung, không viết lại lịch sử

- [vPlan §3.1](../../../report/verification-plan.md), dòng 63–75 mô tả đúng run lịch sử: 704 job, mỗi hình dạng một chính sách, báo tổng byte. [VT-WRITE UVM](full/) là **một run khác**, 352 hình dạng × 2 cách nhận kết quả × 2 lịch. Báo riêng số A và B từ danh sách địa chỉ oracle đã được chấm từng giao dịch, kiểm lại bằng hợp khoảng word. Không cộng 704 và 1.408 để tính coverage. Kế hoạch MDV trước đó ngoài repo cũng đã có một phép thử 1.408 job **SV + firmware**. Đóng góp ở đây là triển khai ma trận bằng UVM trong repo, kiểm chuỗi địa chỉ, thêm phép thử độ nhạy và replay. Không nhận đã phát minh ma trận hoặc chứng minh UVM tốt hơn SV.
- Dòng 94 nêu lỗ hổng ở bộ cũ. [Recovery](recovery/) bổ sung lỗi đọc A/B, reset khi còn held/debt, đổi shape và cả ba base. [IRQ](irq/) bổ sung W1C ở −1, 0, +1 cạnh quanh DONE với MCU thật. Các witness thu hẹp **đúng các điều kiện ấy**, không đóng toàn bộ VT-FAULTIRQ/V2-RST-003.
- [coverage.csv](coverage.csv) nối M01…M18 tới 37 ID và các VT đã có. Cột cuối nêu điều kiện chưa chứng minh; cột phạm vi chỉ mô tả phép đo. [test_trace.py](test_trace.py) bắt lỗi tham chiếu và sai mẫu số, không chấm nội dung. Giữ bảng chính ở 90 PARTIAL, 2 OPEN, 3 DEFERRED. Việc thay trạng thái cần chủ ID xác nhận và hồ sơ tái lập.
- [V2-ERR-005](../../../reference/r4.5/SPEC.md#req-v2-err-005), [V2-JOB-004](../../../reference/r4.5/SPEC.md#req-v2-job-004) và [FW-CHAIN](../../../reference/r4.5/verification-plan.md#fw-chain) vẫn chưa có bằng chứng tích hợp trọn chuỗi theo đúng vector, thứ tự job, PC và dữ liệu CPU thực dùng. Không thay case này bằng recovery 8×9×4 hay số job của VT-WRITE. V2-BANK-008 còn thiếu chứng cứ đổi **nội dung A** giữa hai success không reset trong cùng cấu hình tích hợp. V2-IRQ-001 còn cross thay enable quanh pending/reject; V2-IRQ-002 còn khôi phục PC, context và stack. Chưa chứng minh độc lập hết reset trên mọi kênh và mọi cạnh.

## 3. RTL và tài sản cũ: điểm đã đối chiếu

| Điểm kiểm | Nguồn và kết luận trong phạm vi thử |
| --- | --- |
| Giữ A và kết thúc native | [r4_a_pack.svh](../../rtl/compact/r4_a_pack.svh) và [r4_core.sv](../../rtl/compact/r4_core.sv) dòng 70–78, 434–435: ngưỡng theo rm và chuyển WAIT_LAST → DONE_PULSE phù hợp với các ca biên và kiểm từng tag. Chỉ số SRAM 0…127 được kiểm, chưa chứng minh mọi địa chỉ từng chu kỳ. |
| Reader, issuer, writer | [reader](../../rtl/compact/r4_reader.sv) dòng 58–68, [issuer](../../rtl/gemm/dma/issuer/r4_issuer.sv) dòng 47–86, [writer](../../rtl/gemm/dma/writer/r4_writer.sv) dòng 36–51. Oracle xác nhận grant ở beat B cuối, nợ cũ, ưu tiên ghi, giữ offer và ACK. Chưa có phản ví dụ RTL trên profile đã chạy. |
| Controller | [r4_control.sv](../../rtl/gemm/control/r4_control.sv) dòng 45, 146, 234–236, 296, 347–357 phân biệt HALT, timeout, completion, pending và DRAIN. Probe đảo ưu tiên cho thấy checker bắt mất DONE trên bản sao run-local, **không phải** lỗi đã phát hiện trong RTL gốc. |
| Tài sản trước đó | Giữ nguyên [controller UVM](../ctrl/), [generator](../gen_csr.py), archive Accellera, SDK, báo cáo cũ và hồ sơ baseline. Chạy lại controller qua runner mới. `COMPACT_DOCS_OK` chỉ kiểm tính nhất quán và replay hồ sơ; không phải regression/STA mới. |

Không có cơ sở sửa RTL hay nới SPEC vì lỗi của testbench. Những thay đổi cần thiết thuộc cách đo: tách quota khỏi DUT, lấy DONE đúng một cạnh, chấm take_r/take_w, phân biệt DRAIN/HALT và loại log giả dương. Các bản chạy thử không qua gate được giữ tách biệt, không cộng vào tổng.

## 4. Phản biện các luận điểm

| Luận điểm có thể bảo vệ | Bằng chứng | Điểm reviewer có thể bác / phép kiểm phân biệt |
| --- | --- | --- |
| 512/512 cho **cross IRQ xác định** | ID trong log và covergroup khớp tất cả bin, một hit/bin/seed. | Ba seed không tạo 1.536 tình huống logic khác nhau. Pause và mọi pha CPU không nằm trong mẫu số 512. Muốn kết luận rộng hơn phải định nghĩa cross mới trước khi đo. |
| Đã mở rộng coverage VT-WRITE | 1.408 job có kiểm mode thực, dữ liệu và ACK, 9.504 cạnh ép chờ. | Số job không nói xác suất silicon đúng, cũng không chứng minh UVM tốt hơn SV. Cần DUT, cùng oracle, lỗi giữ lại và ngân sách bằng nhau để so phương pháp. |
| A được giữ đúng tại các biên đã chọn | Hai mô hình đếm và đối chiếu từng địa chỉ; (15,32,73)/(15,32,74) khác 770/1.168 word A. | K tăng cũng đổi khối lượng tính và traffic B. Muốn kết luận **lợi ích nhân quả** phải bật/tắt giữ A ở cùng K, cùng reader, ảnh RAM, ELF và lịch không ép. |
| Checker phát hiện các lỗi cụ thể | Mất pending, sai quota, ACK, dữ liệu, owner, địa chỉ và thời điểm đều có ca âm riêng. | 15 đối chứng gồm 2 biến thể RTL cục bộ, 9 lần ép tín hiệu và 4 lần đổi mẫu checker. Không biến tỷ lệ ca đã chọn thành mutation score của thiết kế. Các campaign dùng chung oracle.py; bản ngắn còn dùng cùng shape/header với firmware. Neo số học và đếm theo khoảng giảm rủi ro lỗi chung, không thay thế một mô hình số học thứ hai đã lưu trọn vẹn. |
| Bằng chứng tái kiểm được trên checkout này | Hash nguồn, ELF, fixture, executable và log; replay xác nhận ID, lệnh và coverage. | Manifest và log cùng nơi không phải chữ ký chống sửa. Chưa tái lập độc lập từ clone sạch; thư mục UVM chưa commit. Verilator 2-state, thiếu X/RDC, coverage cấu trúc và signoff vật lý. |

## 5. Quy trình tác giả và người duyệt

1. **Trước khi sửa:** chủ SPEC khóa profile, điều kiện trước cạnh, hành vi và ngoại lệ, trạng thái sau cạnh cùng một ca có thể bác bỏ. Nếu thiếu quyết định giao diện, ghi OPEN thay vì chọn hành vi theo RTL hiện có.
2. **Trước khi chạy:** DV ghi ID → VT → cấu hình → stimulus → sự kiện lấy mẫu → oracle → bin bắt buộc và ca âm. Khóa seed, phiên bản model, số shape, lịch, địa chỉ, marker và tiêu chí loại. Tách run tự nhiên và ép tín hiệu.
3. **Khi có sai khác:** giữ run lỗi và chẩn đoán đầu. Phân loại RTL, oracle, stimulus, công cụ hay yêu cầu chưa rõ. Chỉ sửa lớp sai; chạy lại ca tối thiểu, ca âm và toàn bộ profile bị ảnh hưởng trong thư mục mới. Không giảm mẫu số sau khi xem dữ liệu.
4. **Trước khi đề nghị đóng ID:** tái chạy [các lệnh](README.md) từ bản nguồn đầy đủ trong môi trường thứ hai, lưu cả git SHA và diff chưa commit, hash fixture và thư viện. Reviewer DV độc lập tái tính bin/counter và thách thức giả định; chủ RTL/SDK xác nhận phiên bản; chủ SPEC duyệt ngoại lệ. Ghi quyết định cùng phạm vi và điều kiện mở lại. Đổi RAM, lịch, tham số, compiler, RTL hoặc oracle thì chạy lại các ID phụ thuộc.

**Cơ sở phương pháp, không phải chứng nhận.** [Thư viện UVM của Accellera](https://www.accellera.org/downloads/standards/uvm) là nền triển khai testbench; từng yêu cầu có nguồn, ID và cách kiểm theo cách tổ chức của [NASA Systems Engineering Handbook, Appendix D](https://www.nasa.gov/reference/system-engineering-handbook-appendix/). Tách khả năng kiểm artifact khỏi tái lập kết quả độc lập theo tinh thần [ACM SIGSIM PADS Artifact Evaluation](https://sigsim.acm.org/conf/pads/2026/blog/artifact-evaluation/). Chưa công bố bộ artifact hoặc nhận chứng nhận tuân thủ.
