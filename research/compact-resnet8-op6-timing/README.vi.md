# Op6: kiểm tra chu kỳ 10 ns cho khối lượng tử hóa có dấu

**U2-D còn dư 49 ps setup tại góc SS, với trễ dây RC danh định ước lượng sau placement và clock lý tưởng.** Kết quả chỉ áp dụng cho khối lượng tử hóa đứng riêng, chưa qua CTS, routing hay signoff và không xác nhận toàn SoC đạt 100 MHz.

Khối nhận kết quả tích lũy INT32 của nhánh chiếu Op6, lượng tử hóa có dấu rồi đóng gói bốn giá trị INT8 thành một từ. Phép thử đánh giá hai việc: rút ngắn đường tổ hợp từ phép làm tròn tới byte đầu ra mà không thêm chu kỳ và kiểm tra sức lái các cổng sau placement.

## Kết quả sau placement

| Bản | Setup WNS tại SS (ns) | Setup TNS tại SS (ns) | Điểm setup âm | Hold WNS tại FF (ns) | Vi phạm slew / cap tại SS | Diện tích Liberty (µm²) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| U0 | −0,88182 | −10,98967 | 33 | +0,07242 | 0 / 1 | 20.114,248 |
| U1 | −0,92549 | −22,40331 | 35 | +0,08559 | 4 / 1 | 20.771,129 |
| U1-D | −0,12344 | −0,73468 | 12 | +0,08559 | 0 / 0 | 20.932,999 |
| U2 | +0,04901 | 0 | 0 | +0,08898 | 10 / 2 | 19.702,748 |
| **U2-D** | **+0,04901** | **0** | **0** | **+0,08898** | **0 / 0** | **19.717,984** |

WNS là độ dư nhỏ nhất; TNS là tổng các độ dư âm. Slew và cap đếm các chân vi phạm giới hạn thời gian chuyển mức và điện dung tải, không phải số đường setup âm. Diện tích là tổng diện tích cell theo Liberty, không phải diện tích chip.

- **U0 → U1:** gộp bước nhân đầu tiên vào cạnh nhận dữ liệu, còn 17 thay vì 18 vòng dịch và cộng. Sau placement, U1 có 32 điểm trễ ở nhánh tạo byte và đóng gói, ba điểm ở đường hồi tiếp tích. Kết quả setup trước khi tính dây (+0,101 ns) không đại diện cho kết quả sau placement.
- **U1 → U1-D:** chỉ tăng cỡ 31 cell tổ hợp. Không còn vi phạm điện hoặc điểm trễ trên đường hồi tiếp nhưng vẫn còn 12 điểm setup âm ở nhánh đóng gói. Đây là phép đối chứng riêng, không ghép vào U2.
- **U1 → U2:** thay phép cộng làm tròn nối tiếp với bão hòa bằng cách tính song song hai byte ứng với hai khả năng của bit làm tròn, rồi chọn ở cuối. Vẫn phân biệt đúng trường hợp số âm nằm chính giữa hai mức. Đường chậm nhất chuyển về hồi tiếp tích. Hai đường điều khiển đầu ra còn quá tải, nên riêng U2 chưa đạt điều kiện điện.
- **U2 → U2-D:** tăng sức lái đúng hai cổng quá tải, không di chuyển cell hoặc đổi kết nối. Không còn vi phạm điện và không thêm thanh ghi. So với U1, diện tích Liberty giảm 5,07%, số cell từ 1.687 xuống 1.506, cả hai giữ 183 flip-flop. Đây không phải kết quả đo điện năng.

## Điều kiện và giới hạn

Dùng cùng thư viện 9T, chu kỳ 10 ns, chuyển mức đầu vào và clock 0,1 ns, trễ I/O tối thiểu 0 ns và tối đa 1 ns, tải 20 fF mỗi đầu ra. Mỗi RTL có một lần placement với cùng vùng đặt cell, vị trí chân và mật độ đích 0,58. Hai bản hậu tố D chỉ hợp thức hóa lại vị trí sau khi đổi cỡ cell trên bố trí tương ứng.

Góc SS (1,62 V, 125 °C) và FF (1,98 V, 0 °C) dùng chung RC dây ước lượng, không phải hai góc RC đã hiệu chuẩn. Mỗi phép kiểm setup và hold bao phủ 244 đầu cuối: 183 đầu vào thanh ghi và 61 bit đầu ra. Chỉ chấp nhận khi cả hai góc không có độ dư âm, không vi phạm điện và không thiếu đầu cuối.

**Lề setup chưa đến 0,5% chu kỳ.** Độ trễ thực sau dựng cây clock và đi dây có thể làm mất phần dư này. Cần kiểm lại trong thiết kế tích hợp có bộ nhớ, với clock thực và RC trích xuất. Bảng trên không đo số chu kỳ chạy firmware hay thời gian thực thi của toàn hệ thống.

## Kiểm chức năng, tách khỏi phép đo timing

1. Đối chiếu bằng SAT với biểu thức số nguyên có dấu 52 bit cho mọi độ lớn tích 49 bit, cả hai dấu và từng mức dịch 7, 8, 9. Ba đối chứng làm sai cách xử lý điểm giữa âm và hai ngưỡng bão hòa đều bị phát hiện.
2. So U1 và U2 ở mức RTL bằng quy nạp nhị phân sau reset đồng bộ. Khi khối bận, lượng dịch phải hợp lệ. Kiểm đủ 183 bit trạng thái và 61 bit đầu ra theo từng cạnh; kiểm thêm 33.792 giá trị, 8.448 từ đóng gói và 8 trường hợp chặn đầu vào trong mô phỏng. Không thêm cạnh xử lý cho từng giá trị.
3. Kiểm tương đương logic riêng giữa RTL U2 và sơ đồ cell U2-D sau hai thay đổi sức lái: tám nghĩa vụ SAT đạt, hai đối chứng đảo bit được phát hiện. Phạm vi là hàm logic danh định hai trạng thái sau reset đồng bộ, không bao gồm X/Z, mô phỏng trễ SDF hay tương đương toàn hệ thống.

[Số liệu tổng hợp và phiên bản công cụ](metrics.json) · [Mã kiểm của từng phép thử](RECEIPTS.tsv). Gói này không chứa thiết kế, thư viện hoặc dữ liệu chạy gốc nên không thể tự tái lập phép đo STA hay chứng minh SAT chỉ từ các tệp ở đây.
