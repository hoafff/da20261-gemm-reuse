# Optdigits: căn hàng trọng số FC2 trên Compact V4

Giữ nguyên RTL, bốn Dot4, SRAM toán hạng 512 B, SRAM hệ thống 16 KiB, E1 và cách giữ A. Thêm hai cột trọng số 0 vào FC2 để mỗi hàng B dài 12 thay vì 10 byte. MCU vẫn chỉ lấy argmax trên 10 lớp; bước đọc hàng C là 12 thay vì 10. Hai cột bổ sung phải bằng 0 trước khi kiểm nhãn. Mục tiêu là đo đổi chác giữa đọc B căn word và tính/ghi C dôi, không kiến nghị luôn thêm cột.

## Đối chứng

| Phương án | Vị trí W2 | FC2 | Firmware |
|---|---|---|---|
| Gốc | 0x3000 | IP, N=10 | Rowwise nguyên gốc, 2.688 B |
| Cùng địa chỉ | 0x3C00 | IP, N=10 | 2.692 B |
| Thêm cột 0 | 0x3C00 | IP, N=12 | 2.692 B |
| Hỗn hợp ấm | 0x3000 | CPU Dot4 khi M=1, IP khi M>1 | Bản layer dispatch 2.712 B, W2T đã xếp sẵn |

Không thể thêm cột vào vị trí W2 cũ: 320 B kết thúc ngay trước BIAS1 tại 0x3140. Dời **cả hai** nhánh ghép cặp tới 0x3C00, sau W2T; W2 mới chiếm 384 B, hết tại 0x3D80 (địa chỉ trên không gồm). BIAS1, BIAS2, LABELS và bố trí FC1 giữ nguyên. C bắt đầu 0x2000, tăng 8 B mỗi ảnh trong vùng đã dùng cho dữ liệu/tensor. Bốn nhánh dùng cùng một executable RTL có hai model SRAM chức năng và cùng lịch cold boot. Giữ cả hai bản trọng số chuyển vị của CPU trong RAM ở tất cả nhánh để so công bằng với đường ấm, mặc dù đường IP không đọc W2T. Các firmware khác byte, không mô tả đây là chạy cùng ELF. Cặp gốc/cùng địa chỉ đo tác dụng dịch mã hoặc bố trí, không cộng vào lợi ích padding.

## Kết quả

Xem [số liệu chi tiết](evidence.csv); `fc2_accelerator_launches` đếm tổng số job FC2 được IP chạy trong cả lịch. Mỗi cỡ lô chạy toàn bộ 1.797 ảnh test gốc. Đồng hồ từ marker 1 đến 6 tính tiền xử lý, FC1, kích hoạt, FC2 và ghi nhãn. Mỗi lần chạy đối chiếu năm tensor: đặc trưng từ bitmap, C1 có dấu, H INT8, C2 gồm cả cột 0 và nhãn. MCU xuất đủ 1.797 nhãn khớp oracle mỗi nhánh; trong đó 1.733/1.797 khớp nhãn UCI. Đó không phải cải thiện độ chính xác và không có thay đổi trọng số của 10 lớp.

Với M=1 (1.797 lần boot), cặp cùng địa chỉ **8.548.274 → 8.223.017 chu kỳ toàn ứng dụng (−3,80%)**, FC2 **1.834.737 → 1.507.683 (−17,83%)**. Mốc gốc và mốc CPU hỗn hợp ấm lần lượt **8.550.071** và **8.287.709**, khớp các tổng và hash firmware của [thí nghiệm đã công bố](../../evidence/compact/layer-dispatch/README.md). Padding nhanh hơn đường hỗn hợp **64.692 chu kỳ (0,78%)** trong phép đo này. Đường CPU vẫn không dùng DMA ở FC2; không có kết luận thắng về công suất, năng lượng hay tải bộ nhớ.

Với M tối đa 32 (57 lô, lô cuối 5 ảnh), so đúng cặp N=10 và N=12 cùng địa chỉ: **3.890.890 → 3.864.421 chu kỳ toàn ứng dụng (−0,68%)**, FC2 **270.704 → 244.178 (−9,80%)**. Mỗi lô đủ 32 có 1.024 lượt DMA ở FC2 trong cả hai nhánh. Cộng 57 lô, 57.546 → 57.540; sáu lượt khác nhau đều ở lô cuối. Lịch hỗn hợp chọn IP cho FC2 ở cả 57 lô, nên không có lợi thế do đổi đường thực thi ở M32. Vì vậy mức giảm chu kỳ không thể giải thích bằng giảm tổng lượt DMA. [Thí nghiệm cấp job](../compact-fc2-padding/) tách pha và thấy LOAD_B giảm dù có thêm issue, beat và store C.

Kiểm chứng trên **mô phỏng RTL**, không đo GHz/W/J hay tape-out. Ảnh RAM được nạp trong reset giống bộ thử Optdigits gốc. Trọng số W2T của đường ấm và W2 có cột 0 đều đã chuẩn bị trước; chưa tính pack, truyền host, gom lô, boot, đọc phần cứng hoặc thử nghiệm suy luận nhiều ảnh chạy chung một boot. Một mô hình host gửi ảnh RAM 16 KiB cố định không làm số byte khung test thay đổi; hệ thống truyền riêng W2 phải trả thêm 64 B và chi phí chuẩn bị. So sánh có điều kiện theo hai cỡ lô, một MCU, một mô hình và các trọng số đã ghim. Không suy diễn cho mọi N lẻ, thấy ít GATHER không bảo đảm thắng khi tăng C, hoặc so thắng cache warm khác firmware.

## Tái lập

Dùng Git, Python 3.10+, gzip, Clang/LLD 23.1.4, llvm-objcopy, llvm-nm, Make và Verilator 5.055 devel rev v5.054-129-g14bd81f66 (mod). Lệnh mặc định với ic-eda; nếu Verilator tương ứng đã có trong PATH thì dùng --eda verilator. Đường dẫn đầu ra không được tồn tại.

~~~sh
python3 -B run.py /path/to/da20261-gemm-reuse /path/to/fresh-output --batch probe 32 1
python3 -B verify.py /path/to/fresh-output /path/to/rebuilt.csv
diff -u evidence.csv /path/to/rebuilt.csv
~~~

Khóa `508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb`, [108 định danh Git blob](sources.tsv). Trình chạy xuất bản sao và sửa **chỉ firmware/TB nghiên cứu trong output**, rồi dựng simulator; không sửa checkout. Có thể chọn revision khác chỉ khi tất cả các blob giống nhau. Lượt lưu trên Arch đọc các blob trùng byte từ tổ tiên 60e312e. `--batch probe` chạy năm lô nhỏ trước; không đại diện cho toàn bộ 1.797 ảnh. Bộ tái lập được dựng lại trong thư mục mới trên cùng máy. JSON của 20 boot smoke và hai ma trận đầy đủ (7.416 boot mỗi lượt) trùng từng byte; CSV tổng hợp cũng trùng. Hồ sơ thực nghiệm giữ kết quả phân pha từng boot; log từng lô chỉ giữ ở M32 và smoke. Gói này chỉ đưa bảng số liệu và mã chạy, không nhân bản RTL, model, kho dữ liệu, ELF hoặc log thô.

