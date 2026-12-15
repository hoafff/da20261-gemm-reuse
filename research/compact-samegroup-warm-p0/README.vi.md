# Compact V4 · Warm reset khi DMA đang hoạt động và có tranh cổng P0 với CPU

**Hai ứng viên C và D cho cùng vết giao dịch quan sát được trong bốn lần mô phỏng đối chứng.** Sau đúng một reset đã chọn từ vết đối chứng, phần cứng khởi động lại bằng SRAM đã giữ nội dung và chạy bài toán khác đúng oracle. Đây là bằng chứng cho một thời điểm reset có ích, không phải toàn bộ UVM/VPLAN, không xác nhận mọi trường hợp reset và không phải đã thử board.

## Phép thử

- Raw `r4_soc`, Compact TK64, A_ONLY=RETAIN_A=DMA_E1=1, overlap bật. C: `295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897`; D lịch sử: `af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f`. Các nguồn còn lại từ baseline `508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb`, kiểm 35+38 hash. Chỉ chọn tham số core trên bản thử r4_soc. Không thay các module SRAM/dây reset, không sửa Git.
- Một ảnh RV32I và dữ liệu chung, nạp đúng một lần vào tám bank SRAM hệ thống khi khởi động mô phỏng. Từ đó bench chỉ điều khiển clock và `sys_rst_n`, không ghi trực tiếp SRAM nữa và không thay tín hiệu DUT. Không dùng standalone boot loader trong phép thử này. Firmware khởi động đọc cookie; lúc nguội ghi cookie 1, chạy 8×32×64; lúc khởi động lại đọc 1, dùng vùng nhớ khác cho 7×16×73.
- Trong mỗi job, firmware dùng load word căn chỉnh trên vùng scratch riêng, ngoài mọi vùng A/B/C, xen với APB poll. Predicate `cpu_wants_ram && dma_wants_ram && p0_free` và chủ được cấp quyền xác nhận tranh cổng thực, không chỉ thấy cả hai master đang bận. Checker ghép mọi accept với return theo chủ và cạnh, kiểm dữ liệu signed từ ảnh, mặt nạ vật lý, thứ tự địa chỉ, thứ tự ACK, trạng thái SUCCESS, W1C và CPU đọc C sau unlock.
- Trước tiên chạy C/D không reset; chỉ dùng cùng byte event stream đã qua oracle để chốt witness. Reset ngay sau khi đã nhận đọc B cũ tại cạnh lên 1079, địa chỉ **0x20a8**, panel 1, kbase 4, đúng lúc gather A còn có read và return. Có tranh CPU/DMA đã quan sát trước đó; không cần cả hai tranh ở đúng cạnh reset. Chốt `895b7543…563a` cho vết đến điểm cut; cả hai lần warm khớp toàn bộ vết đó với control. Tại lúc assert (sau cạnh xuống 1 ns, trước cạnh lên sắp tới), quan sát owner DMA, slot P0 read còn valid và issuer còn debt. Không tính giá trị dữ liệu tại thời điểm async assert là một response retire. Reset thấp ở bốn cạnh lấy mẫu 1080–1083; sau nhả thấy hai mẫu đồng bộ 1084–1085. Không phải phép đo độ rộng xung reset tối thiểu.
- Không kích thích lỗi, không IRQ, không truy cập vùng đang khóa. Không cố tình thay đổi nút thắt/tính hiệu năng. Không suy diễn khả năng boot độc lập hoặc lưu nội dung SRAM vật lý từ mô phỏng.

## Kết quả trên mỗi ứng viên

| Điều quan sát | Control cũ chạy hết | Phần cũ rồi bị reset | Bài mới sau reset |
|---|---:|---:|---:|
| DMA đọc A retire | 128 | 128 | 138 |
| DMA đọc B retire | 512 | 138 | 292 |
| DMA đọc nhận mà chưa retire khi reset | 0 | **1** | 0 |
| C DMA nhận/retire đúng signed oracle | 256 | 64 | 112 |
| Owner thắng tranh P0 CPU/DMA | 61/153 | 17/38 | 20/111 |
| CPU đọc scratch retire | 1.112 | 361 | 808 |
| ACK có thứ tự / complete | 4/1 | 1/0 | 2/1 |
| CPU đọc lại từng C / hai guard | 256/2 | Không đọc | 112/2 |
| Mailbox VALUE / EXIT | `0000ce00` / 0 | Không ghi | `fffe8da0` / 0 |

C và D giống byte sau khi chỉ giữ dòng sự kiện ổn định (không so đồng hồ tường hay đường dẫn mô phỏng). Không có dòng retire cho B đã nhận tại cut; không áp dụng bảo đảm rollback cho 64 C đã ghi trước reset, và không đọc lại chúng trong bài mới. Phần mới kiểm dữ liệu toàn bộ 430 lượt đọc từ vùng mới, 112 C hợp lệ, hai guard và cookie từ chính CPU. Đây không phải kiểm tất cả pha có P0 contention, reset polarity/timing vật lý, mô phỏng 4 trạng thái hay SoC formal. Không suy timing/layout từ thử chức năng.

## Tái lập

Verilator 5.055 devel rev v5.054-621-gdca5d296d, Python 3.12, hai SRAM model ghim trong `BASE.sha256`. C xuất phát từ gói cùng nhóm A/B R2; D tạo bằng `history.py` của gói FF lịch sử. `provenance.txt` ghim hash raw, gói chứa các vết ổn định không có đường dẫn riêng. Không có firmware binary, macro/PDK view, RTL nguyên file, netlist hoặc file build.

```sh
sha256sum -c SHA256SUMS
python3 -B fixture.py fixture
python3 -B check.py traces fixture/firmware.bin --include-warm | diff -u evidence.json -
python3 -B run_controls.py "$REPO" "$C" "$D" trials
python3 -B check.py trials fixture/firmware.bin > witness-local.json
diff -u witness.json witness-local.json
python3 -B run_warm.py trials witness-local.json
python3 -B check.py trials fixture/firmware.bin --include-warm | diff -u evidence.json -
```

Lần prevalidation đã dừng trước firmware do kiểm thanh ghi chưa qua cạnh reset đầu trong mô hình Verilator hai trạng thái. Thay đổi bộ quan sát, không thay ảnh/cạnh clock/seed/DUT. Cạnh reset đầu vẫn kiểm không có bắt tay; liability P0/debt lạnh chỉ xét từ cạnh thứ hai. Khi warm, mọi cạnh trong reset đều kiểm cả handshake và liability. Marker CUT ghi valid/owner/debt, không lấy giá trị Q trước trễ danh định của macro. Checker còn cho phép giao dịch scratch CPU mới ở cạnh đã retire lần ghi DMA cuối (đúng cổng chia sẻ và đã quan sát), không nhầm với DMA debt.
