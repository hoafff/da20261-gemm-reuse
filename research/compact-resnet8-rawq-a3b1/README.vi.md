# A3b-1: một job RAW+Q từ firmware trên MCU RISC-V thật trong mô phỏng

Thử nghiệm riêng của RAW+Q: một tile Chelsea Conv0 INT8, M=N=16,
K=27 đệm đến 28, bốn panel. MCU RC1 khởi động ở PC0 qua P1, phát
lệnh MMIO qua APB bridge và điều khiển datapath D1 + Mini U của
[A3a](https://github.com/hoafff/da20261-gemm-reuse/tree/b07a32f7532d72f1011e1e61a411e1780b6a714f/research/compact-resnet8-rawq-a3a).
Aperture riêng kế thừa từ
[A3b-0](https://github.com/hoafff/da20261-gemm-reuse/tree/766cb40a1c64b868d9ac2d5b82097ecfbb83e1fa/research/compact-resnet8-rawq-a3b0);
không có CPU/APB giả lập bằng stimulus, C/DONE dựng sẵn hay đường SDK.
Firmware nhỏ RV32I/Zicsr kiểm đúng phiên bản ảnh đã biết, cấu hình
A/B/C trên trang legacy, stage P/Q và phát đúng lệnh `0x00010001`
tới `0x40002014`. Epoch cố định bằng 1. `Q_VALID` chỉ được chốt
từ COMPLETE thật sau khi cả C/Q đã hoàn tất đúng thứ tự.

| Quan sát | Kết quả trong một job hoàn tất |
| --- | --- |
| APB và controller | 351 cặp SETUP/ACCESS, 339 APB read ghi vào thanh ghi; 328 lượt đọc STATUS |
| D1 và P0 | 336 beat IV, 256 C signed32 từ MAC; 752 DMA request/return: A112, B224, C256, P96, Q64 |
| Quyền sở hữu | 4 C ACK và 4 Q ACK; 131 lượt E1 vừa kết thúc request cũ vừa nhận request mới; 27 grant CPU vật lý làm DMA phải giữ nguyên request và được nhận ở cạnh sau |
| Retire và trạng thái | Native DONE → ACK Q cuối → COMPLETE; STATUS `0x322`, Q status `0x00011140`; CPU ghi W1C thật, PENDING 1→0 và STATUS `0x32a` READY |
| Đọc kết quả | MCU dùng LW đọc lần lượt 256 từ C tại PC `0x2d8` rồi 64 từ Q tại PC `0x314`, kiểm dữ liệu ở writeback; digest C `d2ea32fd`, digest Q theo thứ tự byte `163a4a2f`; VALUE và EXIT=0 do CPU ghi |
| SRAM cuối | 4.096 từ so với ảnh chuẩn bằng quan sát thụ động, không phải 4.096 lượt LW của MCU; không có ghi ngoài vùng dự kiến |

327 lượt CPU đọc guard ngoài vùng khóa `0x3ffc` khi BUSY tạo tranh chấp
P0 tự nhiên ở 27 lần: 5 A, 13 B, 3 C, 6 P; không buộc READY/delay và
không có grant vật lý CPU/DMA cùng một cạnh. IRQ thiết bị thực sự lên
và xuống một lần; CPU mask `mie`/`mstatus.MIE`, không có trap/ISR.
Các chỉ số cạnh trong `results.json` chứng minh thứ tự, không phải
đo hiệu năng. Hai block log đếm cùng cạnh từ hai vị trí, nên checker
cộng 1 vào nguồn đếm của CPU/APB khi ghép với DMA; mốc START ACCESS
và launch trên cùng cạnh hiệu chuẩn chênh lệch đó.

**Hai lần khởi động, chỉ một job hoàn tất.** Lần đầu CPU đã START đúng
nhưng monitor kế thừa so sánh cứng epoch `8'h15` thay vì epoch 1.
Assertion dừng trước DMA return đầu tiên; không dùng lần này làm
bằng chứng C, Q hay các vế còn lại của assertion. Lần lại chỉ sửa đúng
literal monitor `8'h15` → `8'h01`; DUT, firmware, đầu vào và reset
giữ nguyên. Hiệu chỉnh sau đó của checker offline là chuẩn hóa
timestamp từ cùng trace, không chạy lại và không phải test âm của DUT.

Đây là **mô phỏng chức năng Verilator 2-state, SRAM logic**, một firmware
đã biết và một epoch. Không kiểm RAW chế độ mặc định, SDK/chuyển mode,
job thứ hai, reset giữa job, hồi đáp cũ ngoại sinh, SRAM macro/4-state,
FPGA, hiệu năng, PPA, timing 10 ns hay signoff. Không đổi RTL/ABI mặc
định. Xem [cách tái lập](REPRODUCE.vi.md), số liệu chuẩn hóa và
`RECEIPTS.tsv` để phân biệt nguồn đầu vào, lần dừng và lần hoàn tất.
