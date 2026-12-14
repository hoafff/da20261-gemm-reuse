# Visual Wake Words từ input INT8 đến hai byte phân loại

Trên A1-Compact, việc bỏ kênh hằng và cột có đóng góp bằng 0 giảm số chu kỳ cho ảnh `cat` từ 35.732.144 xuống 28.371.773. Khi tăng thời gian giao một word từ 1 lên 16 chu kỳ, tổng giảm từ 42.373.853 xuống 32.651.247. Các số này đo trên một lần boot thực thi đủ 31 toán tử bằng Verilator, MCU và hai loại macro SRAM có model hành vi. Phương pháp tạo graph và bằng chứng về kênh hằng ở lượt nghiên cứu trước.

| Ảnh cat, cùng ELF | Model gốc | Model rút gọn |
|---|---:|---:|
| Kích thước FlatBuffer | 333.288 B | 93.288 B |
| MAC dense theo shape của conv, depthwise và FC | 7.489.664 | 3.742.091 |
| Descriptor GEMM được chấp nhận | 698 | 566 |
| Word đọc A / đọc B / ghi partial C bởi DMA | 165.632 / 241.984 / 145.156 | 61.794 / 100.717 / 119.828 |
| Tổng số word host, gồm header, token và kết thúc | 442.936 | 285.425 |
| Số lần tham chiếu byte tensor ngoài để gom input | 1.166.261 | 823.185 |
| Byte padding cấp cho kernel ở biên | 84.173 | 47.404 |
| Tổng byte output kiểm ở cổng ghi CPU và đường đọc host | 232.068 | 190.821 |
| Chu kỳ toàn mạng, 1 chu kỳ/word | 35.732.144 | 28.371.773 |
| Chu kỳ toàn mạng, 16 chu kỳ/word | 42.373.853 | 32.651.247 |

Mười toán tử đầu có số chu kỳ, số word và lịch job trùng ở hai mô hình. Trên `cat` chúng chiếm 23.779.372 chu kỳ ở host nhanh. Phần ấy bằng 83,81% tổng của bản rút gọn. Ở bản này 13 lớp depthwise chiếm 17.952.470 chu kỳ, trong đó host phục vụ 183.741 chu kỳ. Chu kỳ launch→complete của accelerator cộng lại chỉ 1.071.013 trên 28.371.773. Các nhóm thời gian theo loại toán tử và theo IP có biên khác nhau. Bảng theo từng op nằm trong capture để tách chi phí. Capture đầu

## Biên hệ thống và phép đối chứng

- Phần cứng là `r4_soc` A_ONLY=1, RETAIN_A=1, DMA_E1=1, tám bank 2 KiB và một bộ nhớ toán hạng 512 B. Hai graph dùng cùng firmware 2.236 byte. Một tile có tối đa 16 vị trí không gian, 16 kênh ra và 128 phần tử K mỗi lần gọi accelerator. Các lát K liên tiếp cộng vào `TOTAL`. Convolution và fully connected dùng GEMM. Depthwise chín tap, pooling 3×3, reshape và softmax hai lớp chạy trên MCU. Softmax dùng LUT theo hiệu hai logit, kiểm toàn bộ 65.536 cặp INT8 với TFLite reference và optimized.
- Input là RGB 96×96 đã resize, trừ 128 và nạp vào bộ đệm host trước boot. Testbench dùng hai vùng tensor ngoài, mỗi vùng chứa tối đa 36.864 byte. Host gom tile từ ảnh hoặc tensor do SoC vừa xuất, chèn zero point ở biên rồi chuyển word qua bank SRAM bằng backdoor có đếm chu kỳ. Host cung cấp trọng số đã xếp theo thứ tự kernel và tham số per-channel đã tính từ model. Trọng số để lại trong bank khi lịch dùng lại. Mỗi lần nhả mailbox cũng tốn một word. Số chu kỳ từ cạnh đầu có reset nội đã nhả đến lúc SDK ghi mã exit gồm cả host, firmware, IP và polling.
- Nhịp 1 và 16 là hai giả định băng thông nối tiếp, không có overlap giữa host và job. Ranh giới chưa có controller ngoài, bus host vật lý, cache, thời gian gom/pack trên CPU host, resize ảnh hay đọc FlatBuffer từ storage. Các bảng index và oracle chỉ phục vụ mô phỏng. Số word giữa host và SRAM khác với tổng giao dịch DRAM hay năng lượng. Hai ảnh đầu và ảnh kiểm thêm cung cấp quan sát về tính đúng và chu kỳ. Chỉ số accuracy tập có nhãn và thời gian trên board còn mở.
- Mỗi tensor từ TFLite reference được lấy tại đầu ra tương ứng trong graph đã cho phép quan sát. Oracle số nguyên độc lập tính phép nhân với trọng số gốc, bias hiệu chỉnh, làm tròn và clamp. Bộ kiểm so từng partial ngay lúc DMA ghi, từng byte lúc CPU ghi, và cả word host đọc ra. Mỗi output phải xuất hiện đúng một lần trong tensor. Dữ liệu truyền cho op kế luôn tới từ buffer chứa output đã đọc trong cùng lần chạy. Log đối chiếu cả descriptor, tín hiệu complete, độ phủ output, số word và tổng các pha.
- Với `cat`, lật bit thấp ở trọng số đầu ra 0, tap K=1 của gói đầu làm raw partial 18.393 thành 18.415. Cùng lỗi trên `bird` làm −29.183 thành −29.187. Ca âm thứ hai lật một bit trong **đường đọc host** sau khi CPU đã ghi đúng, byte đầu `cat` từ 243 thành 242 và `bird` từ 128 thành 129. Với K=0, partial đầu tiên của ảnh `bird` có sai số 0 vì input tương ứng bằng 0. Phép tiêm thật vẫn bị bắt tại partial số 8 với sai số −40. Đổi sang K=1 làm cả ba ảnh xuất hiện sai số ngay tại partial số 0. Đây là lý do kiểm độ nhạy của mutation cho từng ảnh. Chương trình dựng oracle · Quan sát bus và luồng tensor

## Kiểm lại miền hưởng lợi của A1-Compact

Số đo toàn mạng phía trên là kết quả lịch sử. Phép kiểm V4 đọc lại [descriptor gốc](transport/original-packets.hex.gz), [descriptor rút gọn](transport/narrow-packets.hex.gz) và [fixture cùng log](capture.tar.gz) của ảnh cat, với giao thức 1 chu kỳ mỗi word. Trình kiểm đối chiếu SHA-256, tổng số job, số word đầu ra và thống kê theo toán tử. Không cần chạy lại mô hình phân loại để kiểm tra câu hỏi này.

```sh
python3 -B tools/compact_workloads.py
make compact-docs
```

Trong 698 job gốc và 566 job rút gọn, không có job nào giữ được thêm dải A nhờ xếp liền so với chia đôi. [Số liệu theo lịch](../rtl-study/workloads.json) · [Phương pháp và giới hạn](../../../report/luan-diem-compact.md)
