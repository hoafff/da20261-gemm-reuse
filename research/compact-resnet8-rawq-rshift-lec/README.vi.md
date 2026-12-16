# Mini U dịch phải: tương đương RTL và netlist sau tổng hợp

**PASS LEC hai trạng thái sau reset cho đúng khối Mini U `SERIAL=1` và đúng netlist đã map trong thí nghiệm right-shift.** Đây là bằng chứng ở cấp khối độc lập, không phải LEC của GEMM tích hợp hay signoff.

Đối chiếu [RTL right-shift đã pin tại 42f214b](https://github.com/hoafff/da20261-gemm-reuse/tree/42f214b24259cf645feb633093e2a362b86297a9/research/compact-resnet8-rawq-rshift) với đúng Verilog netlist dùng trong phép sàng lọc 10 ns trước layout. Không map hay đo timing lại trong phép LEC đã lưu. Parser xác nhận graph cổng, từng cell/pin/kết nối và alias công khai trùng bản đã niêm phong. 1.492 cell, đúng 182 DFF cạnh lên dùng cùng một clock trực tiếp; không thấy state ẩn, latch, clock gate hoặc reset bất đồng bộ. Cả 27 master type **được dùng** có mô hình hàm danh định trong Liberty đã pin, không giả sử black box. Mô hình import có cell không dùng bị bỏ qua do thiếu hàm; không có cell như vậy trong DUT. QN của DFF dùng phần bù Q khi clock/reset hợp lệ, sau khi đối chiếu khai báo chức năng và mô hình đã import.

| Nghĩa vụ SAT | Độ rộng | Kết quả |
|---|---:|---|
| Tất cả bit cổng ra | 61 | Không có phản ví dụ |
| Ba dải next-state của `prod_r` | 16 + 16 + 17 | Không có phản ví dụ ở cả ba |
| Next-state operand / shift / remain | 40 | Không có phản ví dụ |
| Next-state pack / payload đang hiển thị | 56 | Không có phản ví dụ |
| Next-state điều khiển / tag | 37 | Không có phản ví dụ |
| Cạnh reset đồng bộ đưa toàn bộ state về 0 | 182 bit mỗi nhánh | Không có phản ví dụ |
| Hai đối chứng lỗi trên dây so sánh | 2 | Cả hai tìm được mẫu phân biệt |

Sáu phân vùng next-state phủ đủ 182 bit, không trùng. Chỉ tách tại Q của FF: cả hai hàm tổ hợp đầy đủ nhận cùng 182 bit state nhị phân tự do và 158 bit input (đếm cả clock chung). Không cắt bên trong datapath/carry; không đặt giả thiết thuận lợi về ready/valid, epoch, giá trị toán hạng hoặc seed. Cạnh dương đầu tiên có `rst=1` đưa hai state về cùng 0. Sau đó, ở mỗi cạnh kế tiếp, chung state và input cho cùng next-state và output; quy nạp giữ tương đương. Phép so này không đòi khởi tạo trước reset đã trùng.

Đối chứng âm 1 đảo riêng D phía mapped tại bit `prod_r[0]` trong **view dùng để so**, với `rst=1`. Đối chứng âm 2 đảo riêng `out_commit` phía mapped trong điều kiện `rst=0, kill=0, out_ready=1`. Hai đối chứng bắt đúng đường reset và output, không sửa netlist gốc và không thay cho mutation coverage.

**Giới hạn:** không chứng minh arbitrary X/Z, glitch/pre-reset, SDF/CDC, timing setup/hold, DFT/scan, hậu layout, LVS hay toàn SoC. Chỉ danh tính được pin của cặp nguồn/netlist này được hưởng kết quả; thay netlist, ánh xạ hoặc hợp đồng tích hợp cần kiểm lại. LEC không nâng phép sàng lọc pre-layout của khối thành cam kết 100 MHz trên chip.

[Chạy lại với artifact hợp lệ](REPRODUCE.vi.md) · [Phiếu phân vùng](partition-receipt.json) · [Dấu vết định danh](receipts.txt) · [Manifest](SHA256SUMS).
