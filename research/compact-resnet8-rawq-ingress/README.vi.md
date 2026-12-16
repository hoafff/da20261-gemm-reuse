# Mini U serial: tách carry ở đường nhập C32 + correction

**Đường input→register hết vi phạm setup trong phép thử 10 ns (155→0 endpoint), nhưng bản thử vẫn không đạt timing 10 ns: còn 41 endpoint setup và slack tệ nhất −5,47161 ns.** Đây là cải thiện pre-layout của khối Q8 độc lập, không phải của GEMM/MCU tích hợp.

## Thay đổi có đối chứng

Cả hai mẫu dùng `SERIAL=1` của [Mini U đã pin](https://github.com/hoafff/da20261-gemm-reuse/tree/60a3c194cbdfe4f537c7b1001b4be01ba9a51360/research/compact-resnet8-rawq-unit). [Patch một hunk](ingress.patch) chỉ thay mạch tổng signed33 và xét miền/ReLU trước khi nhận scalar. Tách tổng thành low 16 bit có carry và tổng high signed17 chưa cộng carry; chọn trước một trong hai phép so vì `206542 = 3×65536 + 9934`. Khi có carry, high thô so với 2 thay vì 3; nếu bằng thì so low với 9934. High âm chỉ hết âm nếu high thô là −1 và có carry. Không thêm FF/chu kỳ hay đổi tag, handshake, vòng nhân serial, reducer và cách đóng gói. Không tuyên bố kỹ thuật carry-select nói chung là mới.

**Kiểm đúng:** SAT hai trạng thái, không ràng buộc 128 bit tổng cộng của C, correction, multiplier, shift. Trích nguyên cụm dây từ cả hai RTL, đối chiếu dấu, giới hạn, metadata, điều kiện nhận tuple, `v[17:0]` kể cả trước gate, và độ lớn shift. UNSAT cho phản ví dụ. Test tham chiếu signed64 riêng: 22/22; hai nhánh Icarus với vector/harness đã pin cho transcript giống nhau: 2.582 scalar fire, 638 word commit, 8 epoch xong, 12 fault, kết thúc tại 512.370 ns mô phỏng chức năng. Thời gian đó không phải kết quả STA.

| Đột biến proof; m=1, shift=−7 | C + corr | Phản ví dụ |
|---|---:|---|
| Bỏ carry khi xét giới hạn | 65.535 + 141.008 = 206.543 | Bản đúng loại, mutant cho qua |
| Lệch một ở ngưỡng low | 65.535 + 141.007 = 206.542 | Bản đúng cho qua, mutant loại |
| Bỏ carry khi xác định dấu | −17 + 18 = 1 | Bản đúng v=1, mutant v=0 |

Đây là proof tổ hợp cho phần thay đổi và test dọc wrapper, không chạy lại proof tuần tự nguyên khối, không chứng minh mọi X/Z hoặc RTL↔netlist.

## Cặp đo cùng flow

Cùng SKY130 9T SS 1,62 V/125 °C, cùng ABC, OpenSTA và envelope I/O của Mini U. Clock ideal 10 ns, chưa placement/CTS/route/PEX. Bản map đối chứng khớp từng byte với bản serial trước đó. Số dưới đây là slack/area cell dưới đúng flow đó; không phải Fmax, die area hay điện năng.

| Chỉ số | Serial gốc | Tách carry |
|---|---:|---:|
| Setup slack tệ nhất input→reg (ns) | −2,08530617 | +1,14870965 |
| Endpoint vi phạm input→reg / tổng slack âm của nhóm (ns) | 155 / −262,06597696 | 0 / 0 |
| Setup WNS reg→reg (ns) | −5,97319698 | −5,47161436 |
| Endpoint vi phạm reg→reg / tổng slack âm của nhóm (ns) | 42 / −192,60243277 | 41 / −176,97158752 |
| Setup toàn khối WNS / TNS (ns) | −5,97320 / −408,36496 | −5,47161 / −176,97163 |
| Endpoint setup vi phạm toàn khối | 163 | 41 |
| Worst hold slack (ns), 0 endpoint hold vi phạm ở cả hai | +0,14882 | +0,04490 |
| Pin được báo vi phạm slew / cap | 4 / 1 | 0 / 0 |
| Standard cell / FF | 1.812 / 218 | 1.750 / 218 |
| Diện tích standard cell (µm²) | 23.174,401 | 22.892,563 |

**155 không phải 130:** nếu chọn đường tệ nhất mỗi endpoint trong toàn bộ báo cáo, 130/163 endpoint vi phạm của bản gốc có đầu đường ở input, 33 từ thanh ghi xrem. Nếu chỉ xét các đường input→reg, 155 endpoint có ít nhất một đường input vi phạm, kể cả khi đường tệ nhất toàn cục của endpoint đó đến từ thanh ghi. Vì các nhóm đường có thể trùng endpoint, không cộng số vi phạm hoặc tổng slack âm của hai nhóm để ra toàn cục. [Số liệu chuẩn hóa](results.json) chứa cả tổng slack từ báo cáo OpenSTA và tổng các dòng trích xuất; hai con số toàn cục có chênh làm tròn nhỏ.

Bản thử còn 32 endpoint thuộc requant→payload và 9 thuộc phản hồi accumulator; worst path reg→reg vẫn `xrem[0]→partial[15]`. Giảm area cell 1,216%, không giảm FF; dự trữ hold nhỏ hơn. Không thấy endpoint sống bị bỏ constraint. Toàn đồ thị được ABC map lại nên không gán thay đổi reg→reg hay slew/cap cho một cổng riêng lẻ.

**Quyết định:** đạt [ngưỡng tiến thêm ở bước sàng lọc](PREREG.txt), **NO-GO 10 ns**, không tích hợp. Cần tách riêng giả thuyết bước cuối requant và vòng phản hồi accumulator, rồi kiểm lại chu kỳ và các giao thức trước bất kỳ kết luận ở cấp hệ thống. Không có thay đổi RTL mặc định, SRAM/test SoC, LEC, thiết kế vật lý hay số đo công suất.

[Chạy lại & phương pháp](REPRODUCE.vi.md) · [Dấu vết](receipts.txt) · [Manifest](SHA256SUMS).
