# A2 preflight r0: khóa P/Q và hai nhánh commit

Chỉ là đặc tả ứng viên. Không sửa RTL/filelist/SDK/SPEC sản phẩm, không chạy EDA.
Đối chứng nguồn: `9796bb2eccb4771c404ca6f840f8cb461d099343`, các blob A2 bên
dưới cũng đã khớp main1 `56abff15fbde2ad06e33498acc290c8764581b30`.
Kế thừa A0 thử vận chuyển độc lập có proxy, seal `9c2ea2a6f2cf75ace632b77847193d4e139ebbd5c2aaa3ce475685daffc178d6`
(text release `458bbb70027245199bdb267539a1813960855a31`); A1 thử reset
legacy trên issuer+fabric thật trong hai mô hình SRAM, seal
`330619af088a4570ef7477c117c3734ceaa0ac0e6d3960b3feed88ab5339b4b9`.
Không nói hai kết quả ấy đã kiểm P/Q trên fabric thật hoặc đóng yêu cầu SoC.

## 1. Profile opt-in, quyền và snapshot

Chỉ TK64/E1, M=N=16,K=28 (27 tap data + một lane A/B pad 0 theo fixture).
Không đặt giá trị CSR/capability mới, không suy mặc định Q mode. Hướng thử
dùng tuple sideband tin cậy của harness ở cạnh launch, không cấp API.
Elaboration default bỏ hẳn nhánh nghiên cứu, chọn các module/giao diện legacy
nguyên byte. Kể cả build chứa nhánh nghiên cứu nhưng job không chọn Q, các dữ
liệu/valid phụ không có tác động lên các chân, counters hoặc quyền RAW.

Một launch được nhận hợp lệ chốt **pre-edge** một snapshot bất biến gồm
mode/epoch, M/N/K, base/end A/B/C/P/Q và schema P. Không đọc giá trị đang ghi
vào CFG hay tuple sideband sau launch; tuple đang hiệu lực không đổi trong
PENDING/ACTIVE/DRAIN/HALT. Dùng 33 bit hoặc rộng hơn trước truncate, kiểm
\(end = \{0,base\}+size\) và cả \(\{0,addr\}+4\), không cộng 32 bit để wrap:
448 B cho A và B, 1,024 B cho C raw signed32, 192 B cho P (ba vector 16
word), 256 B cho Q (hàng 16 byte). Base căn 8 B, cận cuối căn word, mọi
footprint `[base,end)` không rỗng trong `[0x1000,0x4000)`; end=0x4000
hợp lệ, end lớn hơn hoặc end≤base loại. Kiểm cả 10 cặp nửa mở
`!(base_i<end_j && base_j<end_i)`; hai vùng tiếp giáp được, một word chồng
bị loại. Floor 0x1000 chỉ cho Q nghiên cứu; phần cứng RAW cũ vẫn dùng
quy tắc riêng. Pad zero và vùng sống của chương trình nằm ngoài năng lực
guard (host tin cậy). Reject trước launch không bắt lease/không DMA; mã lỗi
preflight P/Q ở harness, không mượn số CSR xuất xưởng.

| Tác nhân khi lock=1 | RAW mode-off | Q mode-on thực nghiệm |
|---|---|---|
| CPU data P0 | Địa chỉ từ word hợp lệ, deny A/B/C cho cả load/store; bên ngoài giữ mask hiện hành (read mask 0, write mask khác 0) | Cùng luật cộng P/Q vào footprint, cả read lẫn write; deny nhận logic guard rồi trả ERR/data=0, không nhận vật lý |
| CPU fetch P1 | Chặn A/B/C, logical ERR/data=0, không CE1 | Cùng luật cộng P/Q. Chỉ P0 ghi **đã nhận vật lý**, trùng word của fetch **được phép**, mới làm defer P1; guard không giả làm collision |
| DMA một port P0 | Read hợp A∪B, write chỉ C, căn word và mask 0/f; không dựa vào kind mới | Typed A_RD chỉ A, B_RD chỉ B, P_RD chỉ P; C_WR chỉ C, Q_WR chỉ Q. Kind/rd-wr phải nhất quán, reserved kind không được phép, word đầy trong footprint; no subword DMA (mask 0/f). C/Q đọc DMA hoặc A/B/P ghi DMA bị chặn. |

Cùng một comparator footprint tạo khóa P0 CPU và P1, không có window mở
nửa chừng cho Q. Guard slot độc lập với slot vật lý: denied DMA có thể
logical-accept cùng cạnh CPU P0 hợp lệ (và P1 hợp lệ nếu không collision);
denied CPU có thể cùng cạnh DMA P0 hợp lệ. Đếm logical vs physical riêng. Mệnh đề ERR/data=0 nói về guard riêng
trong trạng thái đạt được ở fabric bình thường; nếu ép đồng thời guard và
ram slot cùng chủ cho fault injection, raw data không có giá trị ngữ nghĩa,
chỉ `ambiguous`/no retire là căn cứ (không tự đổi data wires của legacy).
Khi lock=0 DMA không được phép, CPU có quyền bình thường đối với vùng RAM
hợp lệ. Khi lock=1 giữ chặt qua PENDING, ACTIVE, DRAIN và HALT; quyền DMA
trong DRAIN/HALT chỉ để cấp quyền cho đề nghị đã visible/held và lấy phản hồi của nợ cũ,
không phát việc mới dựa riêng trên lock, không đổi record khi q_mode hoặc payload
nguồn nhiễu. Trạng thái điều khiển đã khóa chặn sửa cấu hình, không thay đổi
do ISR/W1C, không mở vì raw DONE, số panel C đủ hoặc q_done riêng.

- Cạnh launch thấy map **cũ**; điều kiện `!cpu_debt` loại cả data offer,
  in-flight và response CPU tại cạnh đó. Real IF khi `launch||complete`
  hạ `fetch_req_valid`, ngăn consume, bỏ reply cũ/buffer và tái bắt đầu
  trong quyền mới. Điều này là hợp đồng/wiring cần giữ, không tự suy proven
  CPU trong harness A2.
- Cạnh SUCCESS vẫn dùng **lock cũ**; c_rvalid/c_error của guard nhận ở cạnh
  đó vẫn là lỗi ở cạnh kế kể cả đã mở quyền. Quyền mới chỉ ở cạnh kế;
  khi đã có debt cũ CPU vẫn theo credit hiện có. Fetch thật flush tại
  cạnh complete; nếu peer A2 cố tạo fetch probe đúng cạnh complete thì đó
  chỉ là phép thử map pre-edge ở fabric, không phải trace IF sản phẩm.
- Trên first-FATAL hoặc DRAIN/HALT: không consumer đọc C/Q, không dùng
  digest từng phần; `ERR_PENDING` W1C không mở lock. Đã ghi vật lý có thể
  tồn tại sau fatal/reset dù không hề commit logic. Sau reset lạnh không
  bảo đảm SRAM có giá trị còn lại; sau warm dùng phần mềm overwrite/kiểm
  lại job, không resume từ panel cũ.

## 2. Một issuer, một nợ, hai nhánh kết quả

Chỉ thêm kind cho record ở đường opt-in, width/mã hóa là nội bộ scratch:
A_RD/B_RD/P_RD/C_WR/Q_WR, epoch/tag, panel, word/lane nếu áp dụng, addr,
data, mask. Chỉ có 1 held **hoặc** 1 debt; không nhầm một Q slot/pending
trong packer là DMA credit thứ hai. Dùng arbitration cố định cho cut
nghiên cứu C_W > Q_W > P_R > AB_R trong những offer hợp lệ (duy trì
C_W > AB_R legacy khi off), giữ fabric turn quy tắc cũ. Không suy cận trễ
44 hoặc fairness/liveness mới từ policy; proof safety không cần giả định
grant hữu hạn, tests tiến triển phải gói bounded ready và finite demand.
P/Q producer chỉ mở sau cmd_fire hợp lệ, không dùng lock PENDING làm
trigger phát fresh. P cache chụp word đúng vector/channel/epoch, retain
đến khi mọi phần tử cần tuple đã chụp; invalid P tuple/correction fault
trước sinh Q cho phần tử đó. Không xem claim arithmetic mới; dùng Mini U
đã pin hoặc stimulus A0 đã có đáp án độc lập.

`matched = rst_n && rv && pre_debt && !rv_ambiguous`; bit kind từ
**pre-edge record**, không lấy từ cùng cạnh candidate. Một accepted
request chỉ `dreq&&dready` tạo debt. `take_kind` là first-visible reserve,
không tính physical access. Khi held, giữ toàn bộ record/valid đến grant
kể cả halt (trừ reset chung); nếu first-FATAL cùng cạnh mà offer đã
visible, có thể nhận một lần rồi drain. Response match OK cho phép E1
replace với candidate hợp lệ, không replace khi ERR, ambiguous hoặc
orphan; một handshake không được làm chủ cho response đang trả. Quan
sát orphan khi rv không có nợ, còn ambiguous không match và không
tự xóa nợ nếu không có response rõ owner/reset. Thanh ghi/slot bị tombstone
trong producer sau matched ERR không phải physical debt, không tạo ghost ACK.
Giữ A1: không thêm nguồn response bất đồng bộ hay nhân bản auth/addr.

Fork raw phải atomically accept khi cả raw-writer và Mini U sẵn sàng (hoặc
dùng một record cấp phát hai lần có cờ); tách check ungated native.excess
như A0 vì writer gốc dùng `ov` để kiểm cả khi `ordy=0`. Các sidecar
`accept/read/write/return` vật lý không được gate vòng về
`first_fatal`; sau nhận, consumer/logical ack được qualify bằng đúng
live/epoch/key và `!fatal_edge&&!halt`. Trên fault, chỉ cấm tạo việc mới
sau registered halt; nếu có cached P/Q chưa lộ, vô hiệu hóa theo protocol
local, còn visible hold hoặc physical debt phải drain theo old owner.
Đảm bảo old A/B response vào reader, P vào cache, C/Q OK vào **đúng**
writer; ERR giải phóng physical debt nhưng không commit/ACK bất kỳ nhánh.

C giữ raw order 64 word/8×8 panel, `PANELS.COMPLETED` chỉ phản ánh
C ACK; bốn panel / 256 C word. Q ghép little-endian bốn byte cùng
(panel,i,word), `word=2*i+(j>>2)`, cùng lane j mod 4:
`q_base+16*(r0+i)+c0+4*(word&1)`. Q 16 word/panel, 64 word/job, ACK do
Q cuối đúng tag retired OK, không ACK từ Mini U DONE. Một write-response
của P0 không thể nâng **cả** C và Q count; có thể retire C và accept Q
(hoặc ngược lại) cùng một cạnh, không có hai retire trên P0. Prove unique
key/ordered/zero-overrun mỗi nhánh; Q/C panel ACK lẻ đến ở các cạnh khác
nhau. Q ACK trung gian không đợi DONE nhưng không mở quyền.

Tách `raw_complete_candidate` khỏi quyết định `complete` cuối trong
wrapper thực nghiệm. Khi mode-off, xuất đúng predicate cũ (kể cả
`final_commit` fast edge). Đề xuất Q-mode bảo thủ: Q và C counters đạt
quota **ở trạng thái trước cạnh**, nguyên raw native done hợp lệ và đã
sample, A/B/P kết thúc, cả hai producer sạch (không buffered/held/pending
hợp lệ), không `cmd`, không in/out offer, issuer quiet (không req/debt),
không đang fatal. SUCCESS sớm nhất cạnh **sau** last necessary retirement,
không làm OR từ raw_complete hoặc q_done. Có thể thêm một cạnh so với
completion kiểu xem next-state khi Q on; không claim chu kỳ hoặc điều
chỉnh RAW để che. Khi fatal trùng last word/native_done/W1C, ERROR thắng,
không SUCCESS/ACK mới; old physical write không rollback.

## 3. First-FATAL: giữ chính xác thứ tự tầng hiện hành

Thứ tự tại `r4_control.sv:134–158` khi measuring=PENDING/ACTIVE:
(1) matched response + data_fault (0x10 read / 0x11 write);
(2) native_err hoặc native_code>=4 (0x12);
(3) meta_bad hoặc wrong_done (0x13);
(4) orphan hoặc dma_agu_bad (0x14);
(5) timeout (0x15).
`progress` dựa actual handshake/response và sample_done, không lấy ACK
đã gate fatal; preserve reset/admission reject tách khỏi first fatal.
Tại tầng 3 nếu cả legacy stream và sidecar sai, legacy diagnostic thắng;
nếu chỉ sidecar, đề xuất thứ tự cố định P tuple > Q domain/pack (đều 0x13
trong nghiên cứu), lưu kind nội bộ không xuất CSR. Nếu checked overflow
hoặc wrong kind/tag ở issuer **trước offer** thì 0x14/AGU; không giả lập
memory response. Trong tầng 4 orphan/ambiguous không lấy địa chỉ từ
record dù request mới xuất hiện cùng cạnh; giữ priority chẩn đoán orphan
cũ và `addr_valid=0`. Chỉ dùng ERR accepted flag/addr/panel **record cũ**
cho fault matched. Với raw C/A/B giữ ERR_CODE/ADDR/INFO, addr_valid,
source/phase/panel/chunk theo nguồn cũ. Đề xuất P matched ERR → 0x10 read,
Q matched ERR → 0x11 write, accepted=1 và đúng address old record; P/Q
không có raw input chunk thì 0xff. Phân biệt P/Q bằng diag kind/word
riêng của harness, không sửa reserved bits. Nếu nhóm muốn public error
code/capability riêng, đây là quyết định ABI/integration sau A2, không
được chèn làm đổi priority thí nghiệm. W1C vẫn
`(old_pending & ~W1C) | {fatal||reject, complete}`;
`DRAIN -> HALT` khi DMA thực quiet, lock vẫn giữ; chỉ reset nhả HALT.

## 4. Reset và phạm vi kết luận

Kế thừa structural invariant **trong closed topology**: common async
assert + release qua hai FF reset slot fabric P0 valid/owner/read, guard,
P1 valid và issuer held/debt/record; extension cũng clear staged
mode/epoch lease/cache/queue/gating/commit tại cùng reset. Không accept
mới khi reset thấp; sau reset fabric chỉ sinh valid từ accept/c_guard/
d_guard **mới**, SRAM array Q không có quyền sinh valid. Q thô có thể còn
cũ/X ngoài cửa sổ; check chính xác tại rising sample như A1; macro write
đã được nhận có thể commit sau assert trước falling; memory không
reset/rollback. Nếu đối tác ngoài/CDC hoặc reset bất đồng miền có thể gửi
untagged late response khi nợ mới đã có, issuer không phân biệt được và
hợp đồng này **NO-GO** trừ khi khóa flush/epoch tagging ở giao tiếp.
Không suy cận timing vật lý hay vPlan tổng thể.
