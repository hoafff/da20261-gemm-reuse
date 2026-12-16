# A3b-0: kiểm đường CPU/APB và từ chối cấu hình Q

**Hai lượt OFF/ON qua kiểm chứng.** Cả hai boot cùng ảnh firmware
RV32I/Zicsr, khởi phát từ PC=0 qua MCU RISC-V và bridge APB gốc, dùng
SRAM logic. Aperture 0x40002000 chỉ có trong harness nghiên cứu, một
nhánh elaboration tắt và một bật. Không thay product RTL, SDK, map ABI
cũ hay default. Mỗi lượt chỉ có hai truy cập P0 vật lý của firmware,
ghi VALUE và EXIT=0; không DMA, không cấu hình START hợp lệ và không GEMM.

| Hạng mục | OFF (decode cũ) | ON (harness) |
|---|---:|---:|
| APB SETUP / ACCESS | 5 / 5 | 45 / 45 |
| APB báo lỗi | 2 | 7 |
| APB load ghi thanh ghi đích | 2 | 26 |
| Trap CPU cause5 / cause7 | 1 / 1 | 2 / 6 |
| Ghi stage hợp lệ / CONFIG_REJECT | 0 / 0 | 2 / 1 |

- OFF: actual load tại PC0x138 và store PC0x904 vào 0x40002000
  nhận cause5/7; mtval đúng 0x40002000, không chọn aperture nghiên cứu
  và không sinh P0 collateral. ID và lệnh COMMAND=0 cũ vẫn hoạt động
  trong các ca chạy; **không** phải full stock compatibility.
- ON: ID/ABI/CAPS chính xác 0x52415751/0x00010000/0x0000000f. LW,
  LBU, LH và LBU ở byte +1 cùng đi PADDR=0x40002000, PSTRB=0; CPU nhận
  0x52415751, 0x51, 0x5751 và 0x57. Bridge **không có read-size**.
  LW lệch 0x40002015 trap trước khi phát APB, khác với byte store lệch
  lane hợp lệ ở CPU nhưng bị aperture reject vì strobe không đủ.
- Các lỗi thiếu stage, sai hướng/strobe/version hoặc offset reserved
  không đổi quyền/trạng thái. P và Q stage ghi/đọc được đúng base
  riêng, nhưng hai giá trị cố ý trùng 0x3400. START đúng encoding đến
  controller thật tại PC0x698 tạo từ chối **có** ERROR pending2,
  CODE=4/ADDR=0x3400, đồng thời CPU nhận cause7. Không launch/capture,
  SNAP vẫn 0. Ghi stage khi pending không được nhận. CPU SW W1C tại
  PC0x828 tới thanh ghi cũ 0x40001040 xóa pending/IRQ nhưng CODE vẫn
  giữ. MIE bị mask, chỉ kiểm IRQ pin, **không** kiểm ISR; không có event
  giả do harness bơm vào.
- Firmware tự so kết quả và recovery labels; observer đối chiếu đúng
  APB SETUP/ACCESS, actual GPR writeback, mepc/mcause/mtval, old state
  và P0 giao dịch. Audit độc lập kiểm lại địa chỉ/byte/opcode/trace.
  Full startup/SDK compatibility, valid START, epoch, live RAW+Q,
  behavior hai job/ISR, timing/10 ns, LEC hay signoff vẫn chưa được
  xác nhận. Không suy số chu kỳ ứng dụng từ số giao dịch của capsule.
