# Dải Conv0 M16: một MULH và ảnh hưởng của vị trí mã đọc Q

**So sánh firmware trên cùng RTL, không thay SDK hay bộ điều khiển GEMM.** Bốn boot danh định: cũ/mới × CPU Dot4/D1, seed 73, một dải Chelsea y=15…16, x=8…23, đủ 512 Q của Conv0. Cùng lịch hai nhóm M16, N16, K thật 27/đệm 28; chỉ D1 phát hai lệnh GEMM, cùng oracle, pack, cấu hình và hàm đọc lại Q. Gói này không liên quan phép đo M32, không xác nhận cả mạng, Fmax, điện năng hoặc timing vật lý.

| Biên chu kỳ | CPU cũ | CPU mới | D1 cũ | D1 mới |
|---|---:|---:|---:|---:|
| Tạo A | 7958 | 7958 | 7958 | 7958 |
| Tính C + gọi | 23018 | 23018 | 4640 | 4640 |
| Requant + ghi Q | 31316 | 27220 | 31316 | 27220 |
| Đọc Q + checksum | 4670 | 3642 | 4670 | 3642 |
| Điều phối và tail | 94 | 94 | 94 | 94 |
| Tổng | **67056** | **61932** | **48678** | **43554** |

Cửa sổ từ marker trước pack đầu tới sau ghi checksum; không tính boot, nạp X và xếp W/Wᵀ bên ngoài. Cả hai đường giảm 5124 chu kỳ. Chênh lệch CPU−D1 vẫn đúng **18378**, không phải phần tăng đóng góp mới của RTL. Không lấy CPU cũ so với D1 mới để quy hết chênh cho IP.

## Tách hai hiệu ứng

- **4096 chu kỳ ở pha requant + ghi Q.** Tính cả hai nhóm M16; mỗi nhóm 15658→13610. Vòng trong: 61→53 giữa hai mẫu WB của lệnh nhánh, 512 lượt trên mỗi boot. 512 MULH giữ nguyên, 512 MUL→0 trong `quantize8`; mã và vị trí lệnh cùng đổi, không coi −4096 là độ trễ riêng của MUL. Vẫn 512 SB có đúng địa chỉ và lane.
- **1028 chu kỳ ở pha đọc Q + checksum.** `consume8` giữ nguyên 26 byte machine code, địa chỉ entry **0x82e→0x820**, PC LBU **0x832→0x824**. Vẫn 512 LBU, 1558 mẫu WB mỗi nhóm, cùng thứ tự hash. Khoảng giữa các mẫu WB của LBU bên trong vòng 9→7 chu kỳ (508 khoảng); từ JALR caller đến entry 3→2, entry đến RET 1155→899, RET đến caller 2→2 tick mỗi lời gọi. Đây là khác biệt **đi cùng** thay đổi vị trí mã; chưa biến thiên có kiểm soát riêng alignment hay đo fetch stall nên chưa kết luận nguyên nhân. Không gộp −1028 vào hiệu ứng số học.
- Cùng biên marker nop trong `main`; CPU/D1 khớp WB/P0 tương đối trong requant và đọc lại ở từng firmware. Không thay protocol mô phỏng hay thêm marker. WB là mẫu EX/MEM hợp lệ và được enable, gồm cả store và branch.

## Miền số học và kiểm đúng

Dùng chính [biến đổi một MULH đã kiểm ở tile Conv0](../compact-resnet8-requant/README.vi.md): với v=max(0,C+corr), M dương, s=−shift, t=MULH(4v,M), y=(t+1+2^s)>>(s+1); giữ cả hai lần làm tròn, clip 255, trừ 128 và luồng ghi/đọc Q. Cận bảo thủ của 16 kênh model với đúng 27 hệ số INT8 và one zero lane: v≤206542, 4v≤826168<2^31, tử số t+1+2^s≤404442, 7≤s≤11. Không dùng thay requant tổng quát cho hệ số âm hoặc activation/zero point khác. Chạy oracle host kiểm cả 512 output, cùng byte C++ TFLite, checksum `0x29873398`. Dải thật không chạm clip trên (y tối đa 80) và không tự bắt lỗi bỏ +1. Chương trình host UBSan kiểm riêng witness v=6382/kênh 9 (−119, mutant −120) và các ngưỡng clip với kênh 15; không gọi witness đó là stimulus RTL.

Mỗi lượt replay đủ 4096 word RAM, guard, A/C cho hai nhóm, toàn bộ 512 Q, địa chỉ/mask/tick tương ứng của SB/LBU và EXIT=0. Giữa firmware cũ/mới, mailbox và vùng vận hành từ 0xf80 không đổi nội dung cuối; khu vực code/BSS và stack có thể khác. Không suy dữ liệu đọc từ WD. Mỗi D1 có hai lệnh, 1184 REQ/RET đúng +1 (224 A, 448 B, 512 C) và tám ACK đúng tick phản hồi ghi thứ 64. D1 giữ nguyên chuỗi APB hướng/địa chỉ/lỗi và giao dịch DMA, ABX theo tick tương đối mỗi job; APB không log payload. CPU không DMA, 3584 Dot4 ở cả hai bản. Hậu kiểm giữ nguyên dấu vết pack và pha tính C không đổi. Bản cũ 2184 B, bản mới 2172 B; đây không phải diện tích phần cứng.

Nếu cần đo riêng ảnh hưởng bố trí mã: dùng bản sao ngoài SDK, neo **cùng địa chỉ** cho entry/vòng LBU của `consume8` và PC caller trong hai firmware; kiểm symbol, byte mã hàm và cùng lệch theo word fetch trước khi so arithmetic. Sau đó mới dùng hai bản arithmetic không đổi với một padding được kiểm soát để đo nhạy địa chỉ riêng nếu cần. So CPU/D1 với cùng phép hậu xử lý và cùng readback; không bỏ `consume8` để làm đẹp số. Chưa thực hiện phép đo neo địa chỉ này.

Xem [tái lập](REPRODUCE.vi.md), [số đo chuẩn hóa](results.json) và [pins](receipts.txt).
