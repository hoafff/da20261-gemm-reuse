# DA20261 · Kế hoạch kiểm thử chip độc lập

**Mốc main1 `7805211`. [CMP-TEST-01][1] vẫn mở, [VT-TEST][2] vẫn ở PLAN.** Đã chứng minh trong mô phỏng rằng cùng một mẫu RTL có thể nhận ảnh mới qua chân, chạy GEMM và trả kết quả khác sau reset. Chưa có cơ sở báo tỷ lệ phát hiện lỗi chế tạo hay chốt số pad. Độc lập với harness của lab không có nghĩa độc lập với nguồn nạp.

## Có thể làm gì trước khi chọn công nghệ?

| Hạng mục | Hiện có và việc làm được ngay | Cần bên tích hợp/nhà cung cấp trước khi nghiệm thu |
|---|---|---|
| Chức năng | [Top số][3] có 4 đầu vào, 7 đầu ra. [KIWI][4] là host thử, một ảnh cố định mỗi bản; kiểm [gói 65 bit][5], không thu IRQ. Có thể chốt trình tự, giới hạn đợi, mẫu kỳ vọng và phản ứng khi lỗi. | Bo, tải, pad/ESD, điện áp/chuyển mức, vỏ, nguồn, thứ tự bật nguồn, kênh và cạnh lấy mẫu của máy kiểm tra. [Không mặc định nối trực tiếp][16]. |
| Logic và scan | [Ánh xạ][6]: 7.534 FF chức năng, không phải số FF đã vào chuỗi. Lập danh sách FF theo miền reset, điểm không quan sát được, nguồn X và điều kiện cô lập. Chưa có bằng chứng chèn scan hay sinh mẫu ATPG. | Cell scan và quy tắc DFT, ngân sách chân/kênh, giới hạn công suất dịch/chụp, kiểm chuỗi sau nối lại, mô phỏng mẫu, tương đương chế độ thường và timing sau chèn. |
| Clock/reset | Một clock chức năng; reset ngoài tác động bất đồng bộ. Hai FF đồng bộ nhả reset của bộ nạp; SoC còn giữ reset tới khi `boot_run` lên sau bước đọc lại và xác nhận CRC. [Thống kê ràng buộc thử][7]: 2 + 145 + 3.065 chân reset/preset. Phải đặc tả riêng nguồn clock, quyền reset, trạng thái an toàn khi vào/ra test, khi dịch và chụp. Không lấy 12 ns hay nhịp KIWI làm tốc độ test. | Máy phát clock và giới hạn độ rộng xung; kiểm recovery/removal, lệch clock/reset, CTS và ký sinh ở từng mode. Không bỏ đường reset để làm đẹp báo cáo. |
| Bộ nhớ | [8 OpenRAM][8] 512×32: boot dùng P0 đọc/ghi đủ từ, P1 bị chặn lúc nạp. [SRAM22][9] 128×32 ở lõi: 1RW, 4 byte-enable, rstb nối mức cao, không nằm trên đường quét CRC. Có thể lập ma trận cổng, mask, cạnh, quyền truy cập và lỗi cần phân biệt cho **9 instance**. | [Hợp đồng macro][14], chân test, thao tác đồng thời hợp lệ, model lỗi, thuật toán MBIST hoặc biện pháp thay thế được duyệt. Cần quan sát lỗi từng instance, kiểm cô lập và nạp lại sau kiểm phá hủy. |
| NVM | Chưa có NVM trong cấu hình chip này. ROM ảnh ở FPGA không phải flash/OTP trên ASIC. | Không tính NVM vào mẫu số. Nếu đổi cấu hình phải lập tiêu chí lập trình và đọc kiểm riêng. |

## Một phép kiểm chức năng đã chạy: A → B → A

Dùng [cổng nạp có sẵn][10] với host mô phỏng, không dùng bo hay RTL KIWI. Ba lần nạp trên **cùng một DUT**, mỗi lần quan sát reset mức thấp tại bốn cạnh lên của clock. Giữ nguyên mã máy của demo 1×1×73; đảo mẫu nền ở 2.816 từ không chứa dữ liệu sống trên tám bank. Riêng ảnh B đổi toán hạng đầu từ +42 sang −42. Vì hệ số tương ứng là −68 nên kết quả phải tăng 5.712 rồi trở về ban đầu. Nhờ vậy trả lại gói của lượt ngay trước không thể qua phép so.

| Ảnh | CRC-32 | C tính từ chân vào | VALUE nhận ở chân ra |
|---|---|---:|---|
| A | 65f75fa4 | −32.196 | FFFF823C |
| B | 5e2d0e83 | −26.484 | FFFF988C |
| A | 65f75fa4 | −32.196 | FFFF823C |

Cả ba lượt đều có EXIT=0, cờ VALUE=1 và đúng 65 bit liên tiếp. Kiểm độc lập 393.312 bit vào và 195 bit ra. Mỗi cặp ảnh kề nhau khác 90.112 bit tương ứng trong vùng nền. Đây là **khác biệt giữa ảnh đã truyền**, không phải số ô nhớ đo được. [CRC đọc lại][11] có thể trùng, không định vị lỗi, không kiểm đầy đủ P1, byte mask, SRAM22 hay lỗi phụ thuộc tốc độ. Ba lượt không phải ba mẫu silicon.

## Điều kiện để đóng VT-TEST

Báo cáo logic phải tách stuck-at và chuyển trạng thái, ghi mốc netlist, quy ước gộp lỗi, tổng số, phát hiện chắc chắn, có thể phát hiện, không kiểm được, chưa phát hiện, bỏ dở và loại trừ có người duyệt. Báo cả mẫu số gốc và mẫu số sau loại trừ. Với RAM, báo theo từng macro/cổng/mô hình lỗi, thời gian, công suất và khả năng định vị; không cộng với coverage UVM hay tỷ lệ boot thành công.

**Một phương án để cân nhắc trước khi chốt chân:** đường kiểm thử riêng, mặc định bất hoạt và tách khỏi host nạp. Chưa quyết định áp dụng, chưa thêm RTL hay chân truy cập. **Nút chặn:** cần xác nhận người chịu trách nhiệm DFT và lấy quy cách test từ chương trình chế tạo: số kênh khả dụng, quyền điều khiển clock/reset, thư viện scan, hỗ trợ test của hai loại SRAM và tiêu chí chấp nhận. Chưa đủ thông tin để chốt giao diện chip.

[1]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/SPEC.md#L217
[2]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/report/verification-plan.md#L171
[3]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/standalone/rtl/r4_standalone.sv#L2-L65
[4]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/fpga/kiwi-primer-20k/README.md#L3-L20
[5]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/fpga/kiwi-primer-20k/evidence.txt#L8-L11
[6]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/standalone/evidence/measurements.json#L35-L52
[7]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/back-end/constraints/standalone-boundary/evidence.txt#L13-L18
[8]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/rtl/sky130/r4_system_sram.sv#L13-L38
[9]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/rtl/sky130/r4_operand_sram.sv#L1-L13
[10]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/standalone/stage.py#L39-L51
[11]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/standalone/README.md#L44-L48
[12]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/standalone/image.py#L85-L99
[13]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/SPEC.md#L60
[14]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/back-end/macros/README.md#L9-L16
[15]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/standalone/evidence/measurements.json#L4-L10
[16]: https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/fpga/kiwi-primer-20k/IO.md#L18-L36
