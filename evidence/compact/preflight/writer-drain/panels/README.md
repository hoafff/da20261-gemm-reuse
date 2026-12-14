# Trạng thái C giữa hai panel và khả năng đọc sau HALT

Trong job M=N=9, K=4, năm lần boot dùng cùng ELF SDK và cùng dữ liệu. Tại ngõ ra của job, phần tử C hàng `r`, cột `c` bằng `4×(r+1)×(c+1)`. Panel đầu gồm 64 phần tử rải trong tám hàng có stride 9. Phần tử kế tiếp thuộc panel thứ hai, chỉ số 8 tại địa chỉ 0x3220, giá trị dự kiến 36. Hai word guard nằm sát hai đầu C luôn giữ sentinel. [Dự báo trước boot](decision.json) · [Địa chỉ thực sự thay đổi và kết quả SDK](result.json)

| Ca thử | Panel đã ACK | Số word C thay đổi | C tại 0x3220 | Kết quả SDK | Cờ sự kiện trước / sau W1C |
|---|---:|---:|---:|---|---:|
| Job thành công | 4 | 81 | 36 | GEMM_OK | 1 / 0 |
| Giữ yêu cầu ghi bốn cạnh rồi nhả | 4 | 81 | 36 | GEMM_OK | 1 / 0 |
| Lỗi metadata khi offer đang giữ | 1 | 65 | 36 | GEMM_FATAL, 0x13 | 2 / 0 |
| Lỗi trả lời sau khi RAM đã nhận ghi | 1 | 65 | 36 | GEMM_FATAL, 0x11 | 2 / 0 |
| KEEP sai ở beat đầu panel thứ hai | 1 | 64 | 0x12345678 | GEMM_FATAL, 0x13 | 2 / 0 |

Hai ca metadata cùng báo CODE=0x13, INFO=0xff017004, ADDR=0 và PANELS=0x01000401. Tuy vậy nội dung C khác nhau đúng một word. Ca lỗi phản hồi có INFO=0xff017702, ADDR=0x3220. Bộ đếm panel cho biết panel đã nhận ACK. Trong các ca này, một panel tiếp theo đã có thể ghi một phần xuống RAM khi job kết thúc bằng lỗi. [Log vòng bộ nhớ và bitmask do firmware tính](boots.tar.gz)

### Phát hiện khi thử đọc từ MCU

Lượt đầu định cho app đọc C ngay sau khi `gemm_run` báo lỗi. Ca giữ offer hết 150.000 chu kỳ thử mà không thoát. Đọc RTL cho thấy HALT vẫn giữ khóa các vùng A, B và C. Lượt thử tiếp theo lưu chẩn đoán SDK ngoài ba vùng này, cho MCU đọc đúng C[0] khi khóa còn hiệu lực và quan sát sự kiện trap. Cả ba ca lỗi trả về pending 2, được SDK ACK về 0. Khi đó debt đã về 0, nhưng lệnh `lw` tại PC 0x626 vẫn bị từ chối với load access fault, mcause=5. [Dự báo phục hồi sau lần đọc bị chặn](recovery-decision.json)

Testbench xác nhận cause và PC từ mailbox của trình xử lý trap, sau đó phát reset SoC. Khi khởi động lại, firmware nhận cookie ở vùng RAM riêng và kiểm lại cả 81 word C cùng hai guard, giữ nguyên dữ liệu và số lần khởi chạy GEMM bằng một. Các lần đọc C sau reset được quan sát trên bus. Bitmask của chính firmware, ảnh bank SRAM và trace ghi DMA đều khớp. Đây là thử nghiệm reset do testbench điều khiển, trên mô hình hai trạng thái Compact/E1. [Firmware](../../../../../research/writer-drain/panels.c) · [Testbench](../../../../../research/writer-drain/tb_panels.sv)

Replay hồ sơ tại gốc repo bằng `python3 -B research/writer-drain/panels.py`. Để build ELF và chạy lại năm ca, dùng `EDA_LAUNCHER=/home/hoaff/.local/bin/ic-eda python3 -B research/writer-drain/panels.py --run runs/writer-panels-repeat`.
