# Op1 M32: đối chứng phần mềm bỏ qua lượng tử hóa khi z không dương

**33.408 chu kỳ, giảm 3.890 (10,43%)** so với 37.298 của đối chứng ReLU trước đó. Hai lượt mô phỏng RTL trên cùng SoC D1, không sửa RTL, cùng Chelsea y=15, x=0…31, M32/N16/K144 và seed 73. Hai tác vụ K64+80 có cùng thời điểm START, COMPLETE và READY; mỗi lượt có 16 ACK. Phần mềm chỉ tái dùng A sau COMPLETE, xác nhận số panel, xóa trạng thái và đọc lại READY. Cửa sổ đo từ trước gom dữ liệu đến sau khi ghi checksum; không tính khởi động hay EXIT.

## Thay đổi và kiểm chứng

Sau khi cộng hai phần tích, phần mềm vẫn ghi raw C, rồi cộng hiệu chỉnh để được z. Với bộ lượng tử Op1 đã kiểm tra, hệ số nhân dương, số dịch s≥1 và trung gian không tràn INT32, z≤0 cho kết quả không dương sau làm tròn. Khi kẹp ReLU và đổi miền, byte tương ứng là −128. Vì vậy có thể bỏ nhân cao và dịch cho trường hợp này mà không đổi raw C hay Q. Làn 0 đặt thanh ghi đóng gói về 0 trước XOR cuối; ba làn còn lại bỏ thao tác ghép một byte 0. Phép tính số nguyên độc lập từ đầu vào và trọng số kiểm lại hai phần tích, raw C và đủ 512 byte Q. Không áp dụng suy luận này cho Op2 không ReLU hay lượng tử hóa tổng quát.

| Quan sát trong cửa sổ đo | ReLU trước | Bỏ qua sớm |
| --- | ---: | ---: |
| Tổng chu kỳ | 37.298 | 33.408 |
| Gộp và lượng tử hóa | 14.903 | 11.013 |
| Đọc Q và ghi checksum | 910 | 910 |
| Lệnh hoàn tất, toàn cửa sổ | 21.540 | 19.728 |
| MULH trong khâu gộp | 512 | 280 |
| P1 nhận/trả, mỗi phía | 21.828 | 20.026 |

P0 CPU giữ nguyên 2.328 đọc và 1.793 ghi, trong đó pha gộp dùng 1.712 lượt. DMA vẫn chuyển 1.792 từ A, 2.304 từ B và 1.024 từ C. APB giữ 2.071 đọc và 20 ghi. Hai luồng partial C tổng cộng 1.024 từ 32 bit, 512 byte Q và 4.096 từ RAM cuối đều khớp tham chiếu của từng lượt; checksum `26609cba`, EXIT 0. P1 giảm là số đếm quan sát, không cộng thêm vào số chu kỳ tiết kiệm. Các nhánh sớm được lấy 47/57/64/64 lần; từ khi nhánh hoàn tất đến khi lệnh kế hoàn tất là 2/3/3/2 chu kỳ tương ứng, còn khi không lấy là 1. Vị trí nhánh và bố trí mã thay đổi trong pha gộp: chênh lệch chu kỳ bao gồm các hiệu ứng này, không tách chúng thành những khoản lợi riêng.

Lượt chạy lại đối chứng khớp mốc 37.298 đã niêm. Phép so sánh chéo ban đầu lệch vì một phía còn giữ cột PC khi so bản ghi trả dữ liệu. Đã giữ lần kiểm tra lỗi và đối chiếu lại đúng các trường; không chạy lại hai lượt, không đổi thiết kế hay kích thích.

## Hệ quả cho hướng phần cứng

Nếu mục tiêu là giảm ít nhất 5% toàn cửa sổ, tổng dự kiến phải ≤31.737 chu kỳ. Giữ 21.485 chu kỳ trước mốc gộp và 910 chu kỳ đọc Q/checksum, ngân sách thay thế phần gộp là **D ≤9.342 chu kỳ**. Đây là ngưỡng sàng lọc, không phải timing đo. Phần cố định giữ cả 9 chu kỳ từ READY cuối đến mốc gộp cũ; không cộng khoản tiết kiệm giả định ở đó. D phải tính bàn giao, tính toán, mọi lượt truy cập/trả lời P0 và chờ kết quả Q sẵn sàng. So sánh này chỉ xét bàn giao sau READY; không giả định truy cập SRAM trước khi tác vụ cũ nhả quyền.

Mô hình sau READY trên đúng hàng này ước tính D=8.488 khi không chờ thêm và MULH chiếm bốn cạnh, nhưng **13.032** khi mỗi yêu cầu chờ thêm hai cạnh và MULH chiếm tám cạnh. Do không đạt ngưỡng ở điều kiện thận trọng, chưa chọn hướng phần cứng này để triển khai. Đây là đối chứng phần mềm trên một hàng ảnh, không phải cải tiến RTL GEMM, số đo toàn mạng, năng lượng hay chứng minh ASIC đạt 10 ns.

**Biên nhận SHA-256:** cặp đo `10dff0375e1c0c36255f436f0ad00c6d07fc33bc5b95e9d3b190f38ea3c943b2`; hồ sơ đối chứng `8dc35d889ebdd6c33c0a854ee6b19c72b04f8a0c9b8ebfe41b2bed5b49698a04`; mô hình `2c0e0a438da9a9f3e173cd20c4e279668833559345a97f53deb1adda8ae99b03`.
