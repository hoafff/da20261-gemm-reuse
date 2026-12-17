# K80: kiểm tra chạy lệnh liên tiếp và nạp lại sau reset

Hai lượt mô phỏng với seed 73 dùng cùng RTL thử nghiệm K80, một lượt tắt và một lượt bật tính năng giữ A. Phạm vi là một khối **M8/N16/K80** của Op1. Testbench phát lệnh APB, nạp dữ liệu vào mô hình bộ nhớ ngoài và trả phản hồi P0 theo kịch bản. SRAM toán hạng dùng mô hình chức năng; không có CPU hay toàn SoC.

| Lần START | Thao tác và kết quả |
|:--|:--|
| 1 | Chelsea y15, x0–7: hoàn tất. Xóa cờ hoàn tất rồi bộ điều khiển trở về READY. |
| 2 | Không reset sau lệnh 1. Khi đã READY, chỉ thay A bằng dữ liệu y15, x8–15; giữ nguyên B. Lệnh mới hoàn tất với kết quả C khác và khớp tham chiếu. |
| 3 | Thay A bằng dữ liệu y15, x16–23. Phản hồi đọc B được ghép đúng với yêu cầu đang chờ nhưng báo lỗi. Bộ điều khiển ghi lỗi đọc bộ nhớ, vào HALT và giữ khóa. Chỉ xóa cờ lỗi không cho START lại. |
| 4 | Reset chung khi P0 đã rỗng và không còn phản hồi chờ. Kiểm tra 128 từ C cũ còn nguyên trong bộ nhớ thử trước khi testbench nạp lại ảnh bộ nhớ, rồi chạy thành công ca y0, x0–7 với hàng đệm trên đã chuẩn bị sẵn. |

Mỗi lượt có **ba lần hoàn tất và một lần dừng vì lỗi**. Ở từng lệnh thành công, cả 128 từ C và toàn bộ 4.096 từ trong mô hình bộ nhớ khớp tham chiếu; có đúng hai ACK panel. Bản tắt đọc 320 từ A, bản bật đọc 192 từ; cả hai đọc 320 từ B và ghi 128 từ C. Bản bật kiểm tra nạp mới phần đầu A ở cả ba lệnh thành công và retire đủ 256 lần cập nhật khi dùng lại phần đầu ở mỗi lệnh.

Ở lệnh lỗi, mỗi bản nhận đủ phản hồi cho 128 lượt đọc A và hai lượt đọc B; không ghi C, không phát ACK hay COMPLETE. Bản bật đang giữ A khi lỗi xảy ra và đã hủy quyền tái sử dụng; bản tắt không có trạng thái giữ A thử nghiệm này. C của lệnh trước vẫn nguyên vẹn qua lỗi và qua lần reset khi P0 đã rỗng, trước khi testbench chủ động nạp lại dữ liệu.

Kết quả kiểm tra việc cách ly dữ liệu giữa các lệnh trên đúng cấu hình M8 nói trên. Chưa kiểm tra reset khi còn giao dịch, hành vi reset của SRAM vật lý, toàn hàng M32, thời gian chạy ứng dụng hay timing 10 ns.

