# Ưu tiên từ phép đo toàn ứng dụng và thay đổi firmware

Đo trên A1-Compact dùng SRAM vật lý theo model Verilog, cùng model INT8, 1.797 ảnh Optdigits và Clang/LLD 23.1.4. MCU đo từ marker 1 đến 6. Các khoảng tương ứng với trích đặc trưng, FC1, activation, FC2 và nhãn. Testbench đối chiếu năm tensor với oracle, kiểm byte được ghi vào vùng activation, kiểm nhãn MCU trả và thử lật một weight để buộc sai từ FC1. Dữ liệu/weight đã có trong RAM trước marker 1. Thời gian gom lô, boot, host I/O và tần số vật lý nằm ngoài phép đo này.

Ở M tối đa 32, Compact tham chiếu dùng 1.175.922 / 878.220 / **1.380.552** / 270.647 / 295.109 chu kỳ ở năm khoảng. Tổng 4.000.450 khớp bản công bố. Activation chiếm 34,51%, hai lớp FC cộng lại chiếm 28,72%. Dữ kiện này làm phát sinh thí nghiệm ở firmware. [Số đo theo từng trường hợp](results.json)

## Quyết định

Giữ tùy chọn **rowwise** duyệt score và bias theo hàng, dùng store byte và cùng phép lượng tử. So với firmware tham chiếu ở -Os, các khoảng ngoài activation có cùng số chu kỳ ở cả năm kích thước lô. Số store activation bằng nhau, 57.504, ở mọi cỡ. Binary tăng từ 2.680 lên 2.688 B. BSS kết thúc ở 0xad0, còn 560 B dưới user stack 0xd00, đáp ứng hợp đồng 512 B. Cả 1.797 nhãn của từng lần chạy đều khớp oracle và có 1.733 nhãn trùng nhãn thật.

| Lô tối đa | Chu kỳ tham chiếu | Chu kỳ rowwise | Chu kỳ tiết kiệm | Giảm toàn ứng dụng |
|---:|---:|---:|---:|---:|
| 1 | 8.656.094 | 8.550.071 | 106.023 | 1,22% |
| 2 | 5.954.910 | 5.849.785 | 105.125 | 1,77% |
| 3 | 5.250.180 | 5.145.355 | 104.825 | 2,00% |
| 8 | 4.169.458 | 4.065.007 | 104.451 | 2,51% |
| 32 | 4.000.450 | 3.896.167 | 104.283 | 2,61% |

Đối chứng gom bốn activation thành một word giảm store còn 14.376. Ở M32, -Os, activation tiết kiệm 71.823 chu kỳ nhưng tiền xử lý tăng 102.429, tổng tăng 30.663. M8 cũng chậm hơn. Hai chương trình đều đặt main ở 0x542 nhưng sinh mã máy khác nhau. Đánh dấu preprocess noinline cho cả hai phía: bản byte chạy được, còn bản word vượt giới hạn BSS 12 B ở -Os. Bốn phép so -Oz chạy được và lưu đầy đủ; chúng cũng không vượt bản rowwise -Os ở hai lô đã so. Chưa quy thay đổi của preprocess cho một nguyên nhân vi kiến trúc cụ thể.

## Tái lập

- Dùng `python3 -B research/activation/review.py` để kiểm lại 22 tổ hợp variant/cỡ lô từ log và kiểm bản bị linker loại. [Ảnh firmware, log mô phỏng và đối chứng âm](boots.tar.gz)
- Để tạo simulator Compact, chạy `python3 -B front-end/dv/tests/blocks.py --compact --case compact-ocr --out runs/activation-sim`. Để so hai firmware, chạy `python3 -B research/activation/run.py --sim runs/activation-sim/compact-ocr/obj/Vtb_compact_mlp --out runs/activation-replay --variants baseline byte-rows --batches 1 2 3 8 32`. Mỗi lần dùng thư mục đầu ra mới.
- Đường build ứng dụng chính thức hỗ trợ `make ocr-full OCR_ACTIVATION=rowwise BATCHES=32 RUN=runs/ocr-rowwise`. Lệnh này kiểm sáu đường CPU/IP trên ba profile baseline. Lệnh mặc định chọn firmware reference và vẫn đối chiếu đúng ELF/chu kỳ lịch sử ở các cỡ lô đã khóa. Bản tích hợp rowwise và bản thí nghiệm có ELF trùng byte, SHA-256 `a9ca37cc94a33de38373358e89549cdf0eb6617ccd83c0de0092e7b90d246a39`.
