# Giữ A qua bốn dải ở M32/K80: kiểm tra RTL cục bộ

Phép thử dùng một lệnh **M32/N16/K80** với A và B từ hàng Chelsea Op1 y15. D1, reader, issuer, writer và controller chạy RTL; SRAM toán hạng dùng mô hình chức năng. Testbench phát lệnh APB, tạo đáp ứng P0 và chặn nhận C tại cả bốn điểm chuyển N0→N8. Không có CPU hay toàn SoC. Mỗi ca chạy một lần với seed 73: tắt tính năng, bật tính năng, và bật tính năng có thay thẻ dải để thử phát hiện lỗi.

| Giao dịch trên ca thành công | Tắt giữ A | Bật giữ A |
|:--|--:|--:|
| Đọc A qua P0 | 1.280 | **768** |
| Đọc B qua P0 | 1.280 | 1.280 |
| Ghi raw C qua P0 | 512 | 512 |
| Phản hồi P0 | 3.072 | 2.560 |
| ACK panel | 8 | 8 |

Mỗi dải tám hàng ở bản bật ghi 128 từ của phần đầu K64 vào SRAM toán hạng. Phần đuôi của panel N0 chuyển trực tiếp bốn nhóm K4, tổng cộng 32 từ A và 32 từ B. Ở N8, phần đầu dùng lại SRAM và retire đủ 256 lượt cập nhật có thẻ; chỉ sau khi các lượt đó retire và hết nợ đọc thì phần đuôi mới ghi 32 từ vào SRAM. Quyền tái sử dụng không chuyển sang dải kế tiếp.

Cả hai ca thành công khớp 512 từ C theo tham chiếu nhân số nguyên có dấu, đúng thứ tự địa chỉ, quota và dấu kết thúc luồng. Bộ thử **kiểm đủ 4.096 từ RAM sau COMPLETE, rồi đọc lại STATUS xác nhận READY**. Kết quả là giảm 512 lượt đọc A qua P0 (40%) trên lệnh K80 này; không thay đổi lượt đọc B, ghi C hay ACK.

Trong ca thử lỗi, testbench thay thẻ của từ A trực tiếp đầu tiên ở phần đuôi dải thứ hai bằng thẻ dải trước, ngay tại đầu vào FIFO native. Bộ kiểm tra khung trong RTL phát hiện sai thẻ và controller ghi lỗi native cho đúng panel và đoạn K; testbench không tiêm cờ lỗi vào controller. Cả 770 lượt đọc A/B và 128 lượt ghi C đã chấp nhận đều có phản hồi. 128 từ C và hai ACK của dải trước được bảo toàn; không ghi C ở các dải sau và không phát COMPLETE. Xóa cờ lỗi không cho phép START lại.

Phép thử chưa đo chu kỳ của toàn tác vụ K64+80, chưa kiểm tra reset khi còn giao dịch, và chưa có kết luận về timing 10 ns, diện tích hoặc năng lượng.

