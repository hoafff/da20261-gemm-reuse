# Op1 M32: giảm đọc lặp khi gom đầu vào, giữ nguyên 16 KiB

**Giảm 1.240 chu kỳ** trên cả hai hàng Chelsea, với đúng hai tệp firmware RV32 đã khóa trước khi chạy hàng biên. Đây là đối chứng phần mềm cho Op1, không sửa RTL D1, không thêm SRAM và không chồng hai tác vụ.

Thay vì duyệt từng vị trí đầu ra rồi đọc lại những điểm đầu vào trùng nhau, duyệt từng vị trí nguồn và giữ bốn từ 32 bit của nó trong thanh ghi. Dùng bốn từ đó để ghi vào mọi vị trí tương ứng trong bộ đệm A. Hai lần gom K64/K80 vẫn tách riêng, dùng cùng vùng A; chỉ bắt đầu gom cho tác vụ hai sau khi đã xác nhận COMPLETE, PANELS, xóa trạng thái và đọc lại READY của tác vụ một. Bố trí A trước từng START, hai địa chỉ B/C, mọi vùng dữ liệu và đường hậu xử lý giữ nguyên. Hai điểm vào hàm gom giữ nguyên địa chỉ; mã máy ngoài vùng hai hàm không đổi.

| Chỉ số | Đối chứng bỏ qua lượng tử hóa sớm | Thêm gom theo vị trí nguồn |
| --- | ---: | ---: |
| y15: tổng chu kỳ | 33.408 | **32.168 (−3,71%)** |
| y0: tổng chu kỳ, đã đệm sẵn một hàng trên | 33.617 | **32.377 (−3,69%)** |
| Gom K64: chu kỳ / đọc X / ghi A | 2.157 / 500 / 512 | 1.661 / 252 / 512 |
| Gom K80: chu kỳ / đọc X / ghi A | 2.669 / 628 / 640 | 1.925 / 256 / 640 |

Mỗi cặp mô phỏng RTL hai trạng thái trên cùng SoC, seed 73. Cửa sổ đo từ trước gom đến sau khi ghi checksum. Cả hai hàng giảm 620 lượt đọc P0 và 620 lượt nhận/trả P1 mỗi phía. Giữ nguyên 1.793 lượt ghi CPU toàn cửa sổ, 5.120 lượt DMA, 2.071 đọc và 20 ghi APB, 16 ACK, 24 từ đệm hai bên. Thời gian START→COMPLETE là 6.828 và 9.524 chu kỳ; COMPLETE→READY là 39 chu kỳ mỗi tác vụ; cả hai giữ nguyên. Gộp/lượng tử hóa và đọc Q/ghi checksum giữ nguyên trong từng cặp. Lệnh hoàn tất khi gom giảm 620, nhưng không coi đó là phép quy đổi cố định ra chu kỳ; trễ nạp lệnh, địa chỉ nhánh và thứ tự truy cập đã nằm trong số đo.

Kiểm lại A lúc từng START, 1.024 từ partial C, toàn bộ 512 byte Q và 4.096 từ RAM cuối theo tham chiếu của từng lượt. Checksum y15 `26609cba`, y0 `e29881e2`, EXIT 0. Đối chiếu y15 ban đầu dừng ở một giá trị dữ liệu ghi không được dùng trên giao dịch APB đọc; giữ lần lỗi, sửa bộ đối chiếu chỉ xét dữ liệu ghi khi có lệnh ghi và kiểm nguyên kết quả đọc. Không chạy lại hay sửa firmware; y0 dùng quy tắc đối chiếu đó ngay từ đầu.

**Giới hạn.** y0 là hàng biên của cùng ảnh, không phải ảnh độc lập. Hàng đệm trên đã nạp sẵn, nên không tính chi phí tạo đệm ngoài SoC. Không suy ra tốc độ toàn mạng, timing ASIC 10 ns, năng lượng hay khả năng chạy trên FPGA.

**Biên nhận SHA-256 của hai cặp đã niêm:** y15 `ef8c135db669b5b0a930524e459744e300379eb3f26f23a5242f1b17973ff7f5`; y0 `f1d9cd36497ac9b496c04c3554d07dfd639ffedd6922a9527a029947fa80a6d0`.
