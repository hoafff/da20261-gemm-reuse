# A2 preflight: cửa kiểm quyết định và lát cắt thực

## Điểm nối nguồn (commit 9796bb2, main1 56abff15 cùng blob)

| File / blob upstream | Phần phải giữ hoặc nối trong bản sao scratch có opt-in |
|---|---|
| `front-end/rtl/soc/fabric/r4_fabric.sv` `9a329d7cd106c38bff9d0b1cd38d2312f13e60c8` | L14–29 addr/guard, L61–69 cùng predicate footprint cho fetch. Chỉ nhập P/Q footprint và kind dưới Q opt-in; L31–59 slot P0/guard/turn/E1 và L76–100 async reset/term signals không đổi cơ chế. |
| `front-end/rtl/gemm/dma/issuer/r4_issuer.sv` `68a150864bc497f8d02d865f4ac1ad9f883bf1ad` | L21–42 record/candidate 5 kinds, L44–68 RA+4/credit/match, L69–86 offer/hold/quiet, L89–124 old diag, L126–136 reset và cập nhật nợ. Bypass về đúng legacy ở mode off. |
| `front-end/rtl/gemm/control/r4_control.sv` `564d97ec8835f859e77eacd219deb735c930c43a` | L43–51 lock/live/admission, L62–95 bounds/reject/launch, L134–158 priority/watchdog, L169–227 diag, L229–236 completion, L276–357 snapshot/reset/IRQ/first fatal. Phase A2a dùng cut kiểm chứ không thay controller; A2b cần split raw completion, bổ sung grouped Q preflight và commit; không đổi các tier nguồn. |
| `front-end/rtl/soc/r4_soc.sv` `6bb69857e3911b352555143e6b38d95092b186e0` | L12–20 common synchronizer, L56–75 start/fetch permission change, L97–116 reader/writer, L118–142 issuer/fabric one return and ready=rst. Không tích hợp full top trong A2. |
| `front-end/rtl/gemm/dma/writer/r4_writer.sv` `3b7234f5c932faeafd3e85848a89beacca284be5` | L31–51 raw/native excess và ACK; L59–104 slot, cursor, logical counter. Giữ writer và raw output C; adapter có quan sát ungated excess riêng khỏi atomic accept. |
| `front-end/rtl/mcu/core/core_top.v` `e03b5e37ae40b77f8def808b49b908c8ce2c95f5`; `stage_if.v` `21972e94d65ad6e87be2cb2621b2151cb7eae6c8` | L141–163 CPU data debt/response, IF L40–47 L67–91 L93–126 flush/retire; ghi như yêu cầu A2b/SoC, không claim có CPU trong A2a. |
| `front-end/rtl/macros/r4_system_sram.sv` `db4cdccbe782ba0a0741d13852c477edeef80135`; `front-end/rtl/sky130/r4_system_sram.sv` `9b793766a689d4e1315d5ed42280b04b8e31f899`; OpenRAM vendor `7da432760649601734bc20de01d68dae7a0b9db3` | Cùng hai view A1, không tạo thêm port. Nếu chạy Icarus macro, chỉ dùng adapter dịch khai báo đã pin như A1 và báo rõ, không suy timing. |

**Chọn A2a tối thiểu cho lượt triển khai kế tiếp (chưa được chạy):** research
filelist riêng, hai bản sao thực fabric+issuer có nhánh opt-in, common reset
trích nguyên từ SoC, actual raw writer, kho SRAM thật theo từng view.
Reuse đúng a0 fork/Mini U đã khóa nếu nối hữu hạn; không sản sinh thêm core
GEMM/CPU/test firmware. Một fixture M=N16, K28 là convention kích thích,
không claim GEMM tính tích. Peer data/P1/launch và A/B read có script rõ;
P/Q monitor thực sự dựa typed response từ fabric/issuer, cùng một P0.
Nhánh join và first-FATAL là **cut được kiểm với logic gốc** (trích/cite
bất biến, không mô phỏng cả APB/controller). Handoff A2a GO chỉ nói seam
thật qua P0 và gate nghiên cứu được kiểm; quyền/timing của CPU và actual
CSR/IRQ vẫn chưa được kiểm. Nếu cần chứng minh official lock trên
controller không được gọi A2a là xong.

**A2b là hạng mục sau, chưa được duyệt thực hiện:** dùng research copy
controller+latch snapshot cùng thực wiring của nó, scripted APB để kiểm
malformed START, on/off CAPS/CSR isolation, explicit permission-change
line và IRQ/W1C. Admission sideband dành test, không gán offset ABI;
tới đây vẫn không tuyên bố whole SoC. Sau đó mới xét top/firmware, kinh
phí PPA và signoff khác. Dừng nếu đụng đổi ABI mặc định, thêm cổng SRAM,
suy thuộc tính tag response ngoại vi, hay yêu cầu EDA ngoài lượt.

## Gate prereg đề xuất (đều OPEN)

1. **A2-MODE-OFF.** (a) default exact generator/filelist byte pin;
   (b) combinational miter đối với RAW branch: cùng arbitrary input hợp
   đồng và **cùng pre-state** legacy, lắp các input P/Q ở nondet/tiêm X
   với mode-off đã biết. So ra req/ready/return/ERR/data/P0/P1 CE/masks,
   diagnostic/status/IRQ phía cut, và trạng thái kế của slot/issuer/
   guard/arbitration/commit. So cả E1/E2 legacy profiles, chặn d_rsp_active
   ambiguity/guard không được vô tình thay ngữ nghĩa illegal path.
   Pair initial/reset và induction next-state cho state nâng bậc; bốn
   trạng thái directed riêng để tránh đếm SAT hai-trạng thái là X-proof.
   Không nói full ABI miter nếu A2a không kéo controller vào.
2. **A2-BOUND / GUARD.** Exact span, 10 alias pairs, touching, end=0x4000,
   end=0x4001/32-bit wrap, zero/sai size/misaligned base, mismatch tag and
   mode, shift INT_MIN invalid content sau P read. Một bảng oracle độc lập
   áp dụng đầu/cuối/equal/exclusive + mask và loại. Đo P0 CPU R/W và P1
   cả P/Q, A/B/C off và on; DMA cả read/write trên năm vùng với kind
   đúng/sai, wrong mask, misalign, invalid kind, unlocked; dùng phương thức
   đúng điểm quan sát: AGU pre-offer cho issuer tính sai, probe vào
   fabric để kiểm guard fail-safe không ép tín hiệu lỗi nội bộ. Guard
   trả ERR không CE và được phép song song đúng một P0 actor vật lý.
   Giữ đúng P1 defer khi trùng write vật lý, P1 guard không collision,
   transition pre-edge launch/SUCCESS và busy/fatal lock. Mọi footstep
   chưa do actual controller tạo phải ghi test-only.
3. **A2-DUAL.** So đủ C256/Q64/P96 của bốn panel với oracle byte theo
   địa chỉ (P96 là 48 địa chỉ đọc hai lần theo fixture), không dựa checksum
   thay từng word; phân định metadata cache reuse mini trong cùng panel.
   Checker independent queue (epoch,kind,panel,seq,addr,data/mask),
   first-reserve/accept/retire/ACK, write data giữ qua stall. Kiểm positive
   một E1 retire C/accept Q hoặc retire Q/accept C, quá quota/wrong
   tag, branch stall mỗi phía, duplicate fork, split lane 0..3, Q trước
   hoặc sau raw done, C-final và Q-final ở cạnh khác nhau, guard memory
   err không ack. Dùng mode-on join SAT nhỏ để chứng minh C/Q exclusive
   on single old credit, SUCCESS only after both/prestate quiet, and
   first-fatal wins; chứng minh ungated excess.
4. **A2-PRIORITY / DRAIN.** Đối chiếu truth table cùng legacy selector
   với mọi bit lỗi legacy/SIDE không ưu tiên lấn. Ca pair trên từng tầng,
   P/Q matched ERR đồng thời core native/metadata và W1C; orphan+ERR
   không được lên MEM tier; legacy-vs-sidecar metadata tie, same-edge
   final return + unrelated fatal + replacement already visible
   (nếu hợp lệ chỉ drain không ACK); unmatched old ambiguity, hold
   request giữ payload qua CPU grant và registered halt, HALT không mở.
   Kiểm lỗi accepted có địa chỉ record **cũ**; timeout/progress không vòng.
   Admissible vs rejected START nếu A2b, không review APB qua proxy a0.
5. **A2-RESET.** Common boundary assert giữa 2 cạnh, chọn H held-not-
   accepted, R/A/B/P read or metadata response cũ khi nợ mới same-bank, W C/Q
   accepted write pre-falling giữ lại dù không logical retire; reset 2 FF,
   arrays không xóa; first new E1 cross bank đúng data real sampled
   edge. Không ép external stale rồi claim guaranteed; nếu inject lỗi
   ở abstraction, mất ownership với untagged+fresh debt là giả định
   ranh giới, phải báo NO-GO. Test structural partition: rv do fabric
   internal valid/guard và new access tạo; chứng minh bất biến cận closed
   thích hợp hoặc giới hạn claim là directed.
6. **Advance/stop.** Freeze hashes/control maps/oracle before execution;
   giữ lỗi đầu, cần independent replay, không che mismatch bằng no-op/
   fatal assumptions, và ít nhất mutation cho mode leakage, guard false
   physical accept, ACK nhầm kind/old vs new, stale logical valid và
   bỏ ưu tiên fatal. Dừng nếu một gate sai hoặc case không quan sát được;
   chưa pass bất kỳ gate nào ở tài liệu này. Cả hai view vẫn là RTL
   chức năng (12 ns mô phỏng ≠ timing mục tiêu 10 ns).
