# Mini U: một phép sàng lọc placement chưa đạt mục tiêu 10 ns

Với đúng Mini U right-shift độc lập đã [qua LEC](../compact-resnet8-rawq-rshift-lec/README.vi.md),
một lần placement hợp lệ và ước lượng RC làm setup WNS tại góc SS giảm
từ **+0,842 ns xuống −0,069 ns**. Chỉ một điểm setup âm; TNS **−0,069 ns**.
Đường tệ nhất vẫn là hồi tiếp `prod_r[0] → prod_r[47]`. Đây là kết quả
**chưa đạt 10 ns trong phép sàng lọc này**, không phải kết luận post-route
hay giới hạn cố hữu của khối.

| Góc và điều kiện dây | Setup WNS (ns) | Setup TNS (ns) | Điểm setup âm | Hold WNS (ns) |
| --- | ---: | ---: | ---: | ---: |
| SS, lý tưởng trước gán RC | +0,84178 | 0 | 0 | +0,17322 |
| SS, RC ước lượng sau placement | **−0,06879** | **−0,06879** | **1** | +0,18633 |
| FF, lý tưởng trước gán RC | +6,55691 | 0 | 0 | +0,08239 |
| FF, RC ước lượng sau placement | +6,26587 | 0 | 0 | +0,08849 |

Cả bốn phép đọc timing vẫn dùng clock lý tưởng, cùng I/O và cùng
kết nối logic. So 243 điểm setup và 243 điểm hold mỗi lần; không thấy
thiếu ràng buộc, vi phạm slew/cap hay điểm hold âm. Hai báo cáo sau
placement có đúng 164 nguồn phát tín hiệu chưa gán RC: một cổng
clock lý tưởng và 163 ngõ ra QN không tải. Không có nguồn phát nào
chỉ được gán một phần hoặc chưa giải thích.
RC dây dùng chung một mô hình nominal, không phải RC chậm/nhanh
đã được hiệu chuẩn.

Placement có **1.492 cell, 182 DFF và 219 bit cổng vật lý**; không
thêm buffer hay sửa RTL. Tổng footprint abstract của cell là
19.615,32 µm², tương ứng 49,67% diện tích core thử nghiệm; không phải
diện tích chip. Số liệu chi tiết trong [metrics.json](metrics.json);
[phương pháp và điều kiện đi tiếp](METHOD.vi.md), cùng
[receipt SHA‑256](RECEIPTS.tsv). Hồ sơ công bố chỉ tóm tắt và khóa
bằng chứng, không chứa đầu vào để tự chạy lại phần cứng.

**Phạm vi:** một khối độc lập, một placement và một phép ước lượng
RC, chưa CTS, PDN, routing, SRAM, DRC/LVS, điện năng hay signoff.
Không suy Fmax hoặc timing của toàn MCU.
