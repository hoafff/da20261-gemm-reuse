# Op1 toàn hàng: đối chứng phần mềm cho lượng tử hóa ReLU (R2)

Tiếp theo [báo cáo hàng 32 cột R3 ở `018c2ee`](https://github.com/hoafff/da20261-gemm-reuse/commit/018c2ee4424020a45e419e6b6ae2b136224f5804). Đây là **hai bản dựng mới**, Chelsea Op1 y=15, đủ x0…31, M32/N16/K144, hai lệnh K64+80 trên D1 không đổi. Một lượt seed73 mỗi arm, dữ liệu warm và SRAM hành vi. Cửa sổ bắt đầu trước gom, kết thúc sau khi ghi checksum Q theo thứ tự; startup/EXIT ngoài cửa sổ. 38.834 chu kỳ của arm signed **trùng về số** với mốc lịch sử, không phải tái mở hay chạy lại ảnh/log cũ.

## Thay đúng bước sửa dấu, giữ raw C và Q

Đường chuẩn đã cộng hai partial C, lưu raw C, lượng tử hóa từ tổng còn trên thanh ghi và đọc các tham số mỗi kênh một lần. Không dùng LUT. Với riêng Op1 ReLU, đặt `t = floor(4*z*m/2^32)`. Nếu `t < 0`, dùng `+1` thay `−1` vẫn cho kết quả sau dịch không dương, cùng bị clip về 0 trước khi cộng zero-point −128. Nếu `t ≥ 0`, hai công thức đều dùng `+1`. Do đó bỏ ba lệnh lấy dấu, mask và cộng sửa dấu mỗi đầu ra, **không** bỏ phép cộng partial, raw C, tham số hay bước đọc Q.

Đối chiếu host với công thức nguyên tham chiếu [TensorFlow Lite đã ghim](https://github.com/tensorflow/tensorflow/tree/fcc4b966f1265f466e82617020af93670141b009/tensorflow/lite): 18.755.776 điểm trong miền z/kênh; 34.512 khác trước clip nhưng **0 khác sau clip**, 512/512 byte Q của hàng thật khớp. Không áp dụng cho Op2 tuyến tính hoặc chỗ cần giá trị signed trước clip (ví dụ thay −1 bằng +1 có thể đổi kết quả làm tròn −1 thành 0). Không tuyên bố đây là phần cứng mới hay tính mới của gộp epilogue.

| Quan sát trong cửa sổ đo | Signed chuẩn | Rút gọn cho ReLU |
|:--|--:|--:|
| Tổng chu kỳ | 38.834 | **37.298** |
| Ghép/lượng tử hóa | 16.439 | **14.903** |
| Lệnh retire trong cửa sổ | 23.076 | **21.540** |
| P0: đọc/ghi CPU | 2.328/1.793 | 2.328/1.793 |
| P0 DMA: tổng từ 32 bit | 5.120 | 5.120 |
| APB đọc/ghi | 2.071/20 | 2.071/20 |
| P1 nhận/trả, mỗi phía | 23.364 | 21.828 |

Giảm **1.536 chu kỳ (3,96%)** trên đúng cặp mới; phần ghép/lượng tử giảm 1.536 và luồng retire bỏ đúng 1.536 lệnh theo các vị trí đã định. 222 lượt rẽ nhánh clip âm, hai khoảng START→COMPLETE (tổng 16.352), gom, hash và P0/APB giữ nguyên. P1 giảm 1.536 lượt nhận và trả; đó là số đếm cùng cặp, không phải một khoản tiết kiệm cộng thêm. Hai biên SAME vẫn chèn đúng 24 từ pad; guard SRAM nguyên vẹn. Cả hai khớp hai partial lúc DMA ghi; cuối lượt giữ C1 và C0 đã thay bằng 512 raw C tổng, cùng 512 byte Q/T23, đủ 4.096 từ RAM và checksum `26609cba`. Mỗi lượt có 16 ACK và chỉ tái dùng A sau khi nhả lock.

Đây là mốc phần mềm mạnh hơn cho đúng hàng này. Nếu xét phối hợp với phần cứng sau, biên đầu tư 5% tương ứng **thời gian gia tăng D ≤13.038 chu kỳ** trên đường producer tương đương, khi phần ghép/lượng tử 14.903 thực sự được thay thế. Đây chỉ là ngưỡng mô hình, không phải số đo của thiết kế phần cứng. Chưa đo toàn lớp/mạng, công suất, năng lượng, timing 10 ns hay signoff.

Hai lượt mới và chuỗi biên nhận đã được mở lại đối chiếu và audit độc lập. **SHA-256 biên nhận:** preboot `0ae93c9a5f64b49c39c9176d0fecf354e058658e1c7305aa4918667992780bfd`; cặp kết quả `3c05fe5e509e61a3697369a33a19c2ab5f284e5f4eeacd2ff392f2e176f70224`.

