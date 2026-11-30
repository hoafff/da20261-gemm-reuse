# Kiểm chứng tích hợp MCU RISC-V trong SoC

MCU khởi động ở địa chỉ 0 trong RAM hệ thống. Testbench nạp ELF đã chuyển thành ảnh RAM rồi nhả reset. Firmware thực thi trên RTL MCU và giao tiếp với IP qua APB. Bảng này dùng các tình huống quan sát được tại ranh giới MCU, fabric và GEMM. Các nghĩa vụ ISA, fetch/redirect và fault khác của r4.5 được liệt kê trong [vPlan nguồn](../../reference/r4.5/verification-plan.md).

| Điểm kiểm | Kích thích | Quan sát và tiêu chí |
| --- | --- | --- |
| Boot, driver và IRQ · V2-ARCH-001/004 | Gọi cùng phép GEMM 2×2×3 hai lần, đợi bằng polling rồi bằng IRQ | Mailbox trả hai dãy `23, −13, 3, 6`. Monitor tại cạnh thực đếm 2 lần start, 2 lần complete, 8 word ghi DMA và 1 IRQ được MCU nhận. |
| Ngoại lệ load · một trường hợp của V2-MEM-001 | Chương trình đọc word tại `0x4000`, ngay sau RAM | Firmware trap và TB ghi cause 5. Runner phân biệt trap với firmware thoát bình thường. |
| MCU chạy mã người dùng từ SDK | Nhân hai toán hạng ở hai translation unit, kiểm các hàm bộ nhớ và sửa riêng tệp header | MCU trả `−12345`, mã thoát đổi từ 37 thành 0 sau khi sửa header. Hash ELF thay đổi, bốn counter của IP bằng 0 ở chương trình đối chứng. |
| Timeout của môi trường | Giới hạn chương trình GEMM ở 1 chu kỳ | TB xuất `SDK_TIMEOUT cycles=1` và runner ghi kết quả lỗi. |
| Lấy lệnh khi ghi cùng word · V2-MEM-007 | TB fabric phát P0 write và P1 fetch cùng word, rồi giữ yêu cầu fetch để thử lại | Fabric chặn P1 tại cạnh ghi. Giá trị trả cho fetch sau đó khớp word đã cập nhật trong model độc lập. |

[Firmware polling/IRQ](../../software/sdk/examples/gemm/main.c) · [TB và monitor](../../front-end/dv/tb/tb_sdk.sv) · [Ca SDK đóng gói](../../software/sdk/tests/test_sdk.py) · [TB fabric](../../front-end/dv/tb/tb_fabric.sv)

Từ gốc repo, chạy `make sdk-smoke` để xem trực tiếp giá trị mailbox và các counter. Chạy `python3 -B -m unittest discover -v -s software/sdk/tests` để đóng gói SDK, giải nén sang đường dẫn khác và thực hiện các ca SDK trong bảng. Chạy `make blocks` để kiểm fabric. Log bàn giao nằm ở [SDK](../../evidence/standalone/sdk) và [hồi quy khối](../../evidence/standalone/blocks).
