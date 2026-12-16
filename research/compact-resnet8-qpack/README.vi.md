# Dải Chelsea M16: ghi và đọc lại Q theo word 32 bit

**Cùng firmware one-MULH và RTL, chỉ đổi cách ghi/đọc Q.** Bốn boot danh định: byte/word × CPU Dot4/D1, seed 73, 32 vị trí nội vùng × 16 kênh của Chelsea, K thật 27 đệm thành 28. Giữ hai nhóm M16, chỉ D1 phát hai lệnh GEMM. Cả hai phiên bản ghi đủ 512 Q vào SRAM rồi đọc lại để băm theo đúng thứ tự. Không hợp nhất hash vào producer và không thay SDK mặc định.

| Chu kỳ | CPU byte | CPU word | D1 byte | D1 word |
|---|---:|---:|---:|---:|
| Tạo A | 7958 | 7958 | 7958 | 7958 |
| Tính C và gọi | 23018 | 23018 | 4640 | 4640 |
| Requant + ghi Q | 27220 | 25084 | 27220 | 25084 |
| Đọc lại + checksum | 3642 | 2874 | 3642 | 2874 |
| Điều phối/tail | 94 | 94 | 94 | 94 |
| Tổng marker | **61932** | **59028** | **43554** | **40650** |

Cả hai phía giảm **2904 chu kỳ**, tách **2136** ở pha tạo/ghi Q và **768** ở pha đọc lại/hash. D1 giảm 6,67% so với chính D1 bản byte. Lợi thế tuyệt đối CPU−D1 **không đổi: 18378 chu kỳ**. Phép đo tính từ trước pack đến sau ghi checksum, không tính boot, nạp ảnh và xếp W/Wᵀ ngoài SoC.

## Vì sao so được, và giới hạn ở đâu

So với [one-MULH M16](../compact-resnet8-strip-requant/README.vi.md) ở `17eba6dbca26e6a00f0d23d1c5ff325b85a7a5e7`, giữ giá trị toán học và cùng biên marker. Bài [đổi vị trí consumer](../compact-resnet8-consumer-layout/README.vi.md) từng tái tạo 1028 chu kỳ khác nhau dù hàm byte-identical, nên lần này dùng hai fixed-slot firmware:

- Cùng mọi symbol, các marker và byte mã caller, gọi requant tại PC 0x63c, gọi consumer tại 0x658, trở về 0x65c. Entry `quantize8` = 0x7a4, `consume8` = 0x9c0, địa chỉ lệnh đọc Q = 0x9c4 cho cả hai. Hai bin byte-identical trước 0x7a4 và từ 0xa30 đến hết; chứa cả descriptor/SDK giống nhau. BSS [0xa78,0xac8), stack, mailbox và vùng tensor giống nhau. BIN cùng 2680 B do pad giữ chỗ, không phải diện tích.
- Bên trong kernel vẫn khác mã và vị trí nhánh, vd. đầu vòng requant 0x7ba/0x7c6 (cùng mod4=2), SB tại 0x814, SW tại 0x82e. Tại PC 0x9c4 dùng LBU hoặc C.LW (ngữ nghĩa LW). Đây là phép so hai triển khai đã khóa VMA/call-site, **không** là phép đo riêng stall bộ nhớ. Kernel đóng gói dùng thêm s0 và thay lịch instruction. Giữ số WB quan sát và không suy nguyên nhân stall từ khoảng WB trống.
- Lượt byte dùng fixed slot mới vẫn khớp mọi số chu kỳ pha đã công bố. Không lấy kết quả byte từ layout cũ thay cho lượt đối chứng mới.

## Dữ liệu và kiểm chứng

Q là bốn lát 128 byte bắt đầu 0x3800, 0x3880, 0x3900, 0x3980, đủ word căn 4, kết thúc tại byte 0x39ff; không có tail. Dùng RV32 little-endian: nối b0 vào byte thấp của word, sau đó b1,b2,b3. Đọc word lại từ SRAM sau khi producer hoàn tất, lấy byte thấp đến cao, cập nhật `h=(33*h+b) mod 2^32` cho từng byte. Giữ đọc C, tham số, đúng một MULH/đầu ra, hai lần làm tròn, bảo hòa, zero point và thứ tự đầu ra. Phải có chủ sở hữu Q duy nhất và không quan sát các byte trung gian khi đang ghi. Không suy tương đương khi có consumer đồng thời, lỗi một phần, reset trong pha ghi, đuôi lẻ hoặc địa chỉ lệch.

- Lượt byte có **512 SB + 512 LBU**; lượt word có **128 SW + 128 LW**, giảm **768 yêu cầu Q trên P0**. Giữ 2048 đọc C/tham số; word thêm bốn lượt lưu s0 và bốn lượt nạp lại. **Tổng CPU P0 hậu xử lý 3072→2312**, hạ 760 yêu cầu. Đây là số giao dịch đã nhận, không tự động là 760 chu kỳ stall giảm hoặc số năng lượng.
- Cả bốn boot khớp oracle A/C có dấu từng nhóm và 512 Q của C++ TFLite, replay theo mask đủ 4096 word SRAM mỗi lượt, guard, đọc lại Q đúng địa chỉ/độ rộng/thứ tự, checksum 0x29873398, EXIT=0. Dấu yêu cầu P0 + PC WB xác nhận lượt đọc; không nói WD trong log là dữ liệu phản hồi. Biến thể word đổi độ hạt của giao dịch, không đổi byte output.
- D1 giữ cùng thứ tự/payload/tick tương đối cho 1184 DMA REQ/RET +1 và tám ACK mỗi boot; mỗi ACK cùng tick phản hồi ghi C thứ 64 của panel. Giữ chuỗi APB hướng/địa chỉ/lỗi và ABX; APB không log payload. CPU vẫn 3584 Dot4, không DMA; pack/compute/điều phối không đổi. Không thay RTL/SDK, không xác nhận tính mới, cả mạng, điện năng hay timing vật lý.

Xem [hướng dẫn tái lập](REPRODUCE.vi.md), [kết quả](results.json) và [biên nhận SHA](receipts.txt).
