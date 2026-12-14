# Vòng đời dải A qua hai lệnh GEMM thành công

**Kết quả.** Trong hai cặp thử đổi A, cả 224 phần tử C của lệnh sau đều khác lệnh trước và khớp kết quả dự báo, ở cả K = 73 và K = 74. Trong từng cặp đối chứng chỉ ghi lại nguyên nội dung A, cả 224 phần tử C đều giữ nguyên. Phép thử kiểm tra việc nạp lại A ở đầu lệnh kế tiếp, không phải đo hiệu năng.

## Thiết kế phép thử

Mỗi cặp dùng [một lần khởi động](../../../dv/tb/compact_boot.svh) trên RTL Compact TK64 (A_ONLY, RETAIN_A, DMA_E1 đều bằng 1). [Firmware](pair.c) chạy trên MCU, gọi `gemm_run` hai lần, luôn theo thứ tự thăm dò rồi ngắt. Hai lệnh dùng cùng M = 7, N = 32, K, địa chỉ A/B/C = `0x1000/0x2000/0x3400` và WD = 4096. Chế độ nhận kết quả khác nhau giữa hai lệnh nhưng cố định giữa các cặp so sánh.

Sau khi đọc xong toàn bộ C của lệnh đầu, MCU đọc rồi ghi lại từng byte A qua cổng dữ liệu P0. Giữa hai lệnh không có reset, không nạp lại RAM từ máy chủ, không sửa B và không xóa C. Với cùng K, hai ảnh khởi động chỉ khác mặt nạ tại `0x3ff4`:

- XOR 0: giữ nguyên giá trị từng byte A.
- XOR 255: đảo cả tám bit. Với số có dấu, A′ = −A − 1. Vì B không đổi, từng phần tử phải thỏa C′[i,j] = −C[i,j] − Σₜ B[t,j].

[Chương trình kiểm tra](run_pair.py) tính C theo tích vô hướng của hàng và cột, hợp các khoảng địa chỉ căn word trong từng frame và đóng gói riêng luồng byte. Trước khi mô phỏng, dự báo phải trùng với [mô hình hiện có](../oracle.py). Ở mỗi cạnh lấy mẫu, [bộ kiểm tra DMA](../dma.svh) xử lý phản hồi của giao dịch cũ trước khi ghi nhận giao dịch mới. Các phép so sánh bao gồm địa chỉ, dữ liệu đọc, giao dịch P0, [beat và kết quả native](../core.svh), vị trí ghi C, ACK cuối panel, [giá trị do MCU đọc lại](../soc.svh) và hai từ canh biên.

## Số liệu mỗi lệnh

| K | Dung lượng A | Số word đọc A | Số word đọc B | Beat đầu vào | C[0,0] trước → sau, XOR 255 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 73 | 511 byte | 138 | 584 | 712 | −63.519 → 62.190 |
| 74 | 518 byte | 544 | 592 | 1.112 | −63.843 → 62.508 |

K = 73: panel đầu đọc A0/A1 lần lượt 117 và 21 word; ba panel cột sau không đọc lại A trong cùng lệnh. K = 74: mỗi panel đọc lại 115 và 21 word. **Cả hai trường hợp đều nạp A lại khi sang lệnh thứ hai.** Mỗi lệnh ghi 224 từ C, MCU đọc lại đủ 224 từ và có bốn ACK panel.

[Bảng kết quả](pairs.json) ghi bốn cặp thử chính: tám tác vụ, bốn lần vào ISR, 7.432 lượt đọc DMA, 7.296 beat đầu vào, 1.792 từ C ghi và đọc lại, 32 ACK panel. Các trường `aligned_reads_per_frame`, `first_c` và `sum_c` là giá trị dự báo, không phải dữ liệu trích từ một dạng sóng riêng. `observed` chứa các dòng JOB thực tế theo thứ tự `columns`. Mỗi dòng chỉ được tính khi toàn bộ phép so sánh và kết thúc mô phỏng đều đạt.

**Đối chứng độ nhạy.** Với từng K, giữ nguyên ảnh XOR 255 nhưng cấp nhầm tệp dự báo của XOR 0. Lệnh đầu vẫn đạt. Lệnh sau bị từ chối tại `DMA_READ_DATA job=2 read=1`. Đây là sai lệch tạo ở dữ liệu tham chiếu, không phải lỗi RTL. Hai lượt đối chứng âm này chạy thêm ngoài bốn lượt khởi động chính, tức sáu lần gọi trình mô phỏng. Chúng không nằm trong các tổng trên.

## Cách chạy

Từ gốc kho, chuẩn bị [chiến dịch SoC ba seed](../README.md) gồm 17, 73, 20261 trên đúng bộ nguồn hiện hành. Chạy lại tại đường dẫn tạo chiến dịch và chọn thư mục kết quả mới:

```sh
D=front-end/uvm/mdv
SOC=build/uvm-repro/soc
OUT=build/uvm-repro/bank-epoch
python3 -B "$D/bank_epoch/run_pair.py" --soc "$SOC" --out "$OUT"
```

Chương trình gọi `verify.py` trước và sau phép thử, dùng lại đúng tệp mô phỏng SoC đã kiểm tra và biên dịch firmware TK64 mới. Dòng cuối phải là `BANK_EPOCH_PASS boots=4 jobs=8 changed_pairs=2 control_pairs=2 stale_rejections=2`. Trong mẫu lệnh ở `pairs.json`, CASE là thư mục `OUT/k<K>-xor<mask>`; CHANGED và UNCHANGED lần lượt dùng mặt nạ 255 và 0 tại cùng K. Mã băm xác định đúng hồ sơ đã chạy. Thời gian chạy ở cuối nhật ký có thể thay đổi. Một lần lặp độc lập trên cùng tệp mô phỏng và máy đã cho cùng ELF, ảnh RAM, tệp dự báo, dữ liệu độ phủ và các dòng JOB.

**Phạm vi.** Bổ sung cho [M05](../coverage.csv) và [V2-BANK-008](../../../../report/vplan/compact-traceability.csv) theo [lịch Compact](../../../../SPEC.md#compact-strip). Trạng thái chính thức vẫn là PARTIAL. Không quan sát trực tiếp từng bit valid nội bộ, không bao phủ mọi dải, thứ tự chế độ, lịch stall hoặc vị trí reset. Không cộng kết quả này vào 216 tác vụ SoC hay 1.408 tác vụ VT-WRITE đã công bố.
