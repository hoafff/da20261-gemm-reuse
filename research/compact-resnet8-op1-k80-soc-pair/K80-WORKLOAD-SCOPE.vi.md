# K80: phạm vi có cơ hội tái sử dụng A

**Giữ ở chế độ nghiên cứu, không bật cho ứng dụng nhận diện chữ số.** Bản SoC đã đo chỉ bật đường mới với descriptor **M32/N16/K80**, dùng cùng SRAM toán hạng 512 B một cổng. Trong mỗi dải 8 hàng, 512 B đầu của A được dùng lại cho panel cột thứ hai. Lượt đọc có thể tránh là 128 từ 32 bit mỗi dải đủ, 512 từ mỗi descriptor phù hợp. K80 là chiều của **một descriptor sau khi chia K**, không phải kích thước của lớp gốc.

## Lịch đã có bằng chứng

| Workload và lịch đã kiểm | Descriptor GEMM có K80 |
|---|---:|
| Optdigits, hai lớp dense K64/N32 và K32/N10, mọi cỡ lô đã công bố | 0 |
| Visual Wake Words, lịch gốc đã lưu, 698 descriptor | 0 |
| Visual Wake Words, lịch rút gọn đã lưu, 566 descriptor | 0 |

Với Optdigits, mốc lô đơn gọi GEMM cho cả hai lớp có 3.594 descriptor trên 1.797 ảnh; mốc lô tối đa 32 có 114 descriptor. Cả hai đều không thể kích hoạt bản K80; phân tuyến FC2 sang CPU ở lô đơn không thay đổi kết luận. Hai tệp descriptor Visual Wake Words được giải nén, kiểm SHA-256 và đếm lại, không suy từ tên mô hình. K của lịch gốc thuộc {8,16,27,32,64,128}; lịch rút gọn thuộc {8,16,19,22,27,30,32,57,60,64,107}. Xem [Optdigits](https://github.com/hoafff/da20261-gemm-reuse/blob/379be6848f5d46647ca9e3e6cde934b7b7dbd83a/software/apps/optdigits_mlp/README.md) và [biên nhận hai lịch Visual Wake Words](https://github.com/hoafff/da20261-gemm-reuse/blob/379be6848f5d46647ca9e3e6cde934b7b7dbd83a/evidence/compact/rtl-study/workloads.json).

## ResNet8: cơ hội có điều kiện, chưa đo toàn mạng

Đọc trực tiếp kích thước tensor của [FlatBuffer INT8 được chốt](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/trained_models/pretrainedResnet_quant.tflite), SHA-256 `3c002613d1b2475eb51dd78dfb85a546c8ae658dee71cf6ade43b022fe205415`. Trong 9 CONV_2D và 1 FULLY_CONNECTED, ba lớp có đúng K144. Giả định cả ba chọn K64+80, gom đủ M32, và chia N32 của Op4 thành hai nhóm 16 kênh:

| Lớp | Vị trí / kênh ra / K trước chia | Descriptor K80 nếu chọn lịch trên | Số từ A đọc lặp có thể tránh |
|---|---:|---:|---:|
| Op1 | 1.024 / 16 / 144 | 32 | 16.384 |
| Op2 | 1.024 / 16 / 144 | 32 | 16.384 |
| Op4 | 256 / 32 / 144 | 16 | 8.192 |
| Tổng | | 80 | 40.960 |

Đây là phép đếm 320 dải đủ hàng, không phải số chu kỳ hay tần suất triển khai. SoC mới chỉ đo hai hàng Op1. Trong cặp Op2 M7 đã đo, K72+72 nhanh hơn K64+80 và không kích hoạt đường K80; chưa chọn lịch cho toàn Op2 hay Op4. K288 và K576 không được tính vì phải đưa thêm một cách chia K chưa đo. Chỉ riêng các hệ số trọng số của mô hình đã chiếm 77.360 B, chưa tính bias hay vùng làm việc; không thể mặc định toàn mạng chạy với dữ liệu đã nạp trong SRAM hệ thống 16 KiB.

## Đối chứng Op4 cần vượt nếu mở lại hướng này

Tính cho cùng hai hàng đầu ra Op4, đủ 32 vị trí × 32 kênh. Ước lượng dưới đây chỉ đếm DMA A/B/C theo kích thước dải và địa chỉ căn từ; không tính chu kỳ, chi phí dựng A, chuyển thứ tự kênh, dữ liệu trung gian hoặc đọc kết quả.

| Lịch giả định | Descriptor | Từ DMA |
|---|---:|---:|
| Bản thử, mỗi nhóm N16 dùng M32 và K64+80 | 4 | 9.216 |
| Bản gốc, mỗi hàng M16/N32 dùng K64+80 | 4 | 9.728 |
| Bản gốc, mỗi hàng M16/N32 dùng K64 rồi chia K80 thành M6+6+4 | 8 | 9.088 |
| Bản gốc, gom cả hai hàng M32/N32, K64 rồi chia K80 thành M14+6+6+6 | 5 | 8.928 |

Dải 6 hoặc 4 hàng giữ trọn A của K80 trong 512 B. Lịch gom hai hàng của bản gốc vẫn phải đọc lại A ở đúng một dải 8 hàng. Hai lịch chia dự báo ít DMA hơn bản thử, đổi lại có thêm lệnh. Không gọi 8.928 là mức tối ưu nếu chưa xét đủ lịch và chi phí bố trí. Chưa chạy Op4. Ví dụ, một hàng N32 nếu giữ đồng thời 4.096 B cho mã/ngăn xếp, 1.536 B cho ba hàng đầu vào, 4.608 B trọng số, 1.280 B vùng A, 4.096 B cho hai tích riêng phần, 512 B Q, 384 B tham số và 4 B checksum cần 16.516 B trước vùng bảo vệ. Muốn vừa 16 KiB phải kiểm lại vòng đời hoặc phân vùng cụ thể cho từng lịch. Nếu mở lại, phải so với bản gốc nhanh nhất thực đo, giữ đủ đầu ra C/Q theo tham chiếu và tính cả chi phí bố trí lại dữ liệu. Không dùng mức giảm chu kỳ cục bộ của hàng Op1 để dự báo toàn mạng, năng lượng hoặc timing.
