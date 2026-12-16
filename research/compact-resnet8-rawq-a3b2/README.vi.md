# A3b-2: hai job RAW+Q liên tiếp qua MCU thật

**Kiểm chứng chức năng qua hai job trong một boot, epoch 1→2, không
reset giữa hai job.** MCU phát cả START và W1C qua cầu APB thật. Hai
job chạy reader/D1, writer C, Mini U và cache metadata trên cùng P0
1RW. Q-mode chỉ bật ở wrapper nghiên cứu. Không sửa RTL mặc định,
driver/SDK hay ABI. Wrapper vẫn chụp epoch tại cạnh START được
admit; chỉ START nghiên cứu thật mới làm tăng bộ đếm. Có chặn wrap
trong RTL thử nghiệm, chưa chạy test rollover hay trộn RAW/Q.

Cả hai cùng M=N16, K27 đệm thành 28. Dùng hai lát Chelsea y15/y16
với cùng trọng số. CPU tự copy 112 word A2 vào vùng A dùng lại, sau
khi đã đọc cả C/Q job1. P2 đổi hai correction hợp lệ (c0+2048,
c9−1024) để phát hiện dùng lại metadata cũ; riêng thay đổi này làm
14 byte Q của y16 khác đầu ra TFLite gốc. Đây là ca kiểm cache/tag,
không phải điểm chính xác mô hình hay kết quả MLPerf. Cả 256 word C
khác giữa 2 job; hai tile Q khác 173 byte.

| Kiểm tra | Job1 | Job2 |
|---|---:|---:|
| Epoch đã chụp | 1 | 2 |
| DMA A / B / C / P / Q accept và return | 112 / 224 / 256 / 96 / 64 | 112 / 224 / 256 / 96 / 64 |
| ACK panel C / Q | 4 / 4 | 4 / 4 |
| CPU đọc lại C / Q qua P0 | 256 / 64 word | 256 / 64 word |
| Digest C / Q | d2ea32fd / 163a4a2f | 4dad1d0a / 0bf8c498 |

Old-owner, vai trò, mask, giá trị trả về và epoch của DMA đều khớp;
request held giữ nguyên payload qua tranh chấp do tải guard thật từ
CPU. Job2 đọc đủ metadata mới, cache chỉ chuyển panel sau ACK Q.
Cả hai lần vẫn giữ lock ở phản hồi Q cuối; controller chỉ SUCCESS
ở cạnh sau khi quiet. Hai SW W1C từ CPU đã xóa pending/IRQ pin,
MIE vẫn tắt; **không** phải kiểm ISR. Chưa kiểm bảo vệ khỏi phản hồi
stale không gắn tag ngoài miền reset đóng.

CPU đọc toàn bộ C1 trước khi tái dùng buffer C; cuối chỉ C2 còn tại
buffer đó. Q0 và Q1 vẫn ở hai vùng riêng; CPU đọc Q theo thứ tự và
trả digest chung **6b9aeec7**, EXIT=0. Toàn bộ 4.096 word RAM cuối
được quan sát thụ động, khớp replay từ giao dịch đã kiểm; đó không
phải 4.096 lệnh load CPU.

**Lịch sử thử nghiệm:** lượt đầu đã thấy cả hai job đúng giá trị và
CPU ghi EXIT=0, nhưng checker cuối dừng trước dump vì bộ đếm chỉ
nhìn poll lúc active, bỏ một lần đọc STATUS cuối mỗi job. Lượt chạy
lại chỉ sửa một dòng trên monitor, đếm theo hai PC lệnh poll đã
khóa, không thay DUT/firmware/fixture hay điều kiện PASS. Toàn bộ
8.675 bản ghi trước dump giống từng byte; lượt sau PASS với dump
đầy đủ. Các giao dịch trong báo cáo dùng để kiểm chức năng, không
phải benchmark. Chưa chạy cặp hiệu năng, đóng timing 10 ns, STA,
LEC, area/power hay tape-out.
