# Conv0 hẹp: chi phí gọi GEMM và một đối chứng âm trong SDK

**Kết luận:** ở hai tile Chelsea M=1, N=4 và N=8, rút ba phép nhân với 1 giảm 5 chu kỳ trước LAUNCH, không đảo lợi thế CPU. Giữ kết quả nghiên cứu và không đổi SDK sản phẩm. Đây là thay đổi firmware thử nghiệm, không phải cải tiến RTL.

## Đo cái gì?

Mỗi phép đo dùng cùng D1, seed 73, Clang/LLD 23.1.4, cùng một pixel nội vùng và N kênh đầu của Conv0 ResNet8 INT8 (K thật 27, lưu 28). So hai firmware qua bốn boot D1 có cùng ứng dụng; chỉ ba biểu thức trong phiên bản sao `job-identified.c` khác nhau. Baseline CPU Dot4 ở [nghiên cứu N4/N8](../compact-resnet8-narrow/README.vi.md) đã kiểm trước, không chạy thêm CPU. Marker 1→4 gồm tạo A, gọi và chờ GEMM hoặc CPU tạo C, đọc C và lượng tử hóa, ghi và đọc lại Q để tính checksum. Không tính tải từ host và đóng gói trọng số preloaded.

| Chu kỳ | N4 cũ → mới | N8 cũ → mới |
|---|---:|---:|
| D1 marker 1→4 | 1064 → 1059 | 1399 → 1394 |
| CPU Dot4 marker 1→4, đã đo trước | 793 | 1259 |
| D1 mới chậm hơn CPU | 266 | 135 |
| D1 marker 2→LAUNCH | 303 → 298 | 303 → 298 |
| D1 LAUNCH→DONE | 120 → 120 | 202 → 202 |
| D1 DONE→marker 3 | 107 → 107 | 108 → 108 |
| D1 marker 2→3 | 530 → 525 | 613 → 608 |
| WB marker 2→LAUNCH | 159 → 162 | 159 → 162 |
| Tick không WB cùng khoảng | 144 → 136 | 144 → 136 |
| MUL thực thi trong gemm_run | 4 → 1 | 4 → 1 |

WB là mẫu valid EX/MEM và enable, gồm cả branch/store, không phải số ghi thanh ghi. Không quy thay đổi tick vắng WB cho riêng latency MUL. Firmware mới dài 1820 B, bản cũ 1784 B; phần layout/link địa chỉ thay đổi, không làm phép đo chi phí phần cứng. Kết quả không phải dự báo trên model, shape, clock khác hoặc timing signoff.

## Tách khoảng gọi D1 cũ

Marker là cạnh store CPU P0 vào 0xf90, cạnh WB của store marker đến sau một tick. Các phần dưới tính theo (mốc trái, mốc phải]; quan sát WB/APB tương ứng trong [phase-audit.json](phase-audit.json). Mốc PC là **bản cũ**, không dùng cho firmware đã dời địa chỉ.

| Marker 2→LAUNCH, cả N4/N8 | Mốc phải tick / WB PC | Chu kỳ |
|---|---:|---:|
| Chọn nhánh và gọi SDK | 403 / 0x592 | 9 |
| Frame, lưu CSR và mask ngắt | 428 / 0x2aa | 25 |
| Đọc/đối chiếu ID, ABI, caps, geometry, giới hạn và memory | 471 / 0x314 | 43 |
| Kiểm STATUS và pending cũ | 484 / 0x330 | 13 |
| Range/watchdog/footprint/alignment/không overlap | 586 / 0x410 | 102 |
| Snapshot descriptor, expected_panels, reset kết quả IRQ | 632 / 0x454 | 46 |
| ENABLE và bảy MMIO ghi cấu hình descriptor | 677 / 0x472 | 45 |
| READY gate | 683 / 0x478 | 6 |
| Arm lỗi START, gọi helper, giao dịch START / LAUNCH | 697 / 0xfc | 14 |

| DONE→marker 3 | Mốc phải N4 / N8 | Chu kỳ N4 / N8 |
|---|---:|---:|
| Poll STATUS thấy hoàn tất, tại WB 0x4f2 | 824 / 907 | 7 / 8 |
| Đọc PENDING, WB 0x4fc | 831 / 914 | 7 / 7 |
| Gọi consume, đọc PANELS, WB 0x1ec | 838 / 921 | 7 / 7 |
| Snapshot, kiểm event/panels, W1C, WB 0x278 | 881 / 964 | 43 / 43 |
| Đọc lại PENDING, WB 0x27a | 884 / 967 | 3 / 3 |
| Lưu after_ack, trở về consume, WB 0x28a | 889 / 972 | 5 / 5 |
| Khôi phục CSR/frame, trở về gemm_run, WB 0x4ba | 920 / 1003 | 31 / 31 |
| main kiểm return, ghi marker 3 | 924 / 1007 | 4 / 4 |

Có 15/27 lượt STATUS **trong** LAUNCH→DONE, không cộng lần nữa vào 410/411 tick nằm ngoài. Chi phí DMA, phần cứng và polling có thể chồng thời gian; không suy ra đổi IRQ sẽ bỏ cả khoảng chờ. Native ACK cùng tick DONE, khác W1C của phần mềm. Giao dịch APB được quan sát theo địa chỉ/hướng/lỗi, không log payload. Marker 3 chưa tính các lượt đọc C cho hậu xử lý. Các số đo khung nêu biên chương trình, không cho biết phần nào có thể bỏ một cách an toàn.

## Tính đúng số học và giới hạn

[Patch](sdk-m1-arithmetic.patch) giữ nguyên đường M khác 1, kiểm range/WD/fit/alignment/alias và trình tự MMIO. Ở đường M=1 đã qua điều kiện kích thước, (1·k=k), (1·n=n), và `((1+7)>>3)=1`. B vẫn k×n. Phép kiểm host exhaustively so 131.072 bộ `1≤M,N≤32,1≤K≤128` (4.096 bộ M1), max footprint A/B/C ≤4096 B và panel ≤16. Dạng bất hợp lệ được trả trước ba chỗ sửa bởi cùng code cũ. Đây là chứng minh biểu thức và bốn lượt polling danh định, không phải regression runtime các nhánh reject/fault, reset, IRQ hay M khác 1.

Ở cả bốn lượt: A/C/Q khớp oracle signed và Q C++ TensorFlow Lite; đọc lại Q, checksum (N4 0x004864a5, N8 0x01ccd5fb) và EXIT=0. Từng lượt 4096/4096 word SRAM khớp replay byte mask và guard. Vùng 0xf80→0x3fff trùng old/new, không nói cả 16 KiB hai ELF trùng. DMA giữ thứ tự/dữ liệu và +1 tick response: 7 A +28/56 B +4/8 C, một native ACK. APB không lỗi và giữ cùng chuỗi địa chỉ/hướng. Hai lượt baseline mới khớp semantic digest đã đo trước. Định danh đầy đủ ở [pins](receipts.txt), [số đo](results.json) và [cách tái lập](REPRODUCE.vi.md).
