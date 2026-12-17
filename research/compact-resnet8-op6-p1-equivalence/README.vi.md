# Op6 P1: đối chiếu tương đương khi kiểm tra vùng nhớ nạp lệnh

**Kết luận:** Bản rút gọn ban đầu không giữ nguyên hành vi bốn trạng thái và bị loại. Một cách viết khác đạt kiểm tra tương đương ở phạm vi bộ điều phối truy cập SRAM. Kết quả này đủ để giữ hướng đó như một ứng viên nghiên cứu, chưa đủ để chọn cho RTL mặc định hay kết luận đạt 10 ns.

| Kiểm tra | Kết quả |
| --- | --- |
| Mô phỏng SystemVerilog bốn trạng thái, bản tham chiếu và ứng viên | 8 250 lượt đối chiếu **cho mỗi** cấu hình, có và không cho tái sử dụng tín dụng DMA cùng chu kỳ. 4 125 chu kỳ, gồm 28 bước nạp lệnh có kỳ vọng định trước và 4 096 bước giả ngẫu nhiên tái lập (2 048 bước có X/Z). Không sai khác. |
| Đối chứng cho bản rút gọn bị loại | 4/4 đối chứng phát hiện sai khác trong phép so sánh tách riêng. Không chạy bản bị loại như một bộ điều phối SRAM. |
| SAT hai trạng thái, không ràng buộc đầu vào hay trạng thái hiện tại chung | Cả hai cấu hình đều không có phản ví dụ ở lát cắt một bước. Đối chiếu các đầu ra của bộ điều phối, 63 bit tín hiệu vào SRAM (không tính clock) và 8 bit trạng thái kế tiếp; không ánh xạ sang thư viện cell. |

Phạm vi mô phỏng gồm chấp nhận yêu cầu cùng chu kỳ, xung đột với lệnh ghi vật lý đã được nhận, trả lỗi mà không truy cập SRAM, chuyển giao quyền lúc reset và giao diện CPU/DMA. Hai bản dùng cùng một mô hình SRAM **giả lập tất định** để đối chiếu giao diện, không dùng macro thật để kiểm chứng lưu trữ. Không có kết luận về tương đương toàn SoC, mô phỏng theo trễ cổng, công suất, diện tích hay thời gian của ứng viên.

## Thứ tự tối ưu

Trên **bản đã đo trước đó**, [chẩn đoán timing ở commit cố định](https://github.com/hoafff/da20261-gemm-reuse/commit/46f680f1ebcd02c9592ece3e5a8a4edc9cf2a7df) dùng góc thư viện hỗn hợp và không tính trễ dây. Ở một đường tới hạn được kiểm tra, tín hiệu địa chỉ nạp lệnh đã đến ở khoảng **72,81 ns**; đoạn từ đó đến chấp nhận yêu cầu mất thêm khoảng **5,67 ns**. Đây là phân đoạn của đường cũ, không phải lợi ích đo được hay dự đoán tốc độ của ứng viên. Nên phân tích logic điều khiển chung phía trước và kiểm tra riêng đường vào/ra SRAM trước khi chọn cách tối ưu. Không loại đường khỏi kiểm tra timing chỉ vì có điều kiện giao thức.

`RECEIPTS.tsv` ghi dấu vân tay của hồ sơ đối chiếu. Bản tóm tắt không chứa hiện vật gốc, nên không đủ để tự chạy lại thí nghiệm.
