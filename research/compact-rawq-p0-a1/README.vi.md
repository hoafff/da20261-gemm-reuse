# A1: warm reset trên cổng P0 của GEMM Compact

Hai lượt mô phỏng 4 trạng thái, một lượt cho mỗi mô hình SRAM, cùng vượt qua
78 cạnh lên. DUT là đúng `r4_fabric` và `r4_issuer` từ commit đã khóa; bộ đồng
bộ reset được trích nguyên byte từ `r4_soc`. Cấu hình TK64/E1, một P0 1RW và
một P1 1R. Peer CPU, fetch, producer DMA và lock do testbench lái, không có
CPU chạy firmware, bộ điều khiển GEMM hay đường RAW+Q.

| Ca | Kết quả quan sát trên cả hai mô hình |
|---|---|
| H: ghi C đang giữ, chưa được cấp P0 | Cạnh 31 CPU giành P0. DMA ghi C chỉ vào trạng thái giữ đề nghị, chưa được nhận tại cạnh lên nào. Reset sau cạnh này 2 ns; C0 đọc lại ở cạnh 39 vẫn là `0x55aabb99`, không phải dữ liệu đề nghị ghi. |
| R: reset sau nhận B0, trước cạnh xuống | DMA B0 được nhận ở cạnh 40. Khi đang reset, Q thô có thể mang `0x1020fdb7` nhưng valid vẫn bằng 0 và dữ liệu cổng phản hồi đã chặn về 0. Cạnh 47 nhận B1 cùng bank; cạnh 48 trả `0x09ee78c1` và đồng thời E1 nhận A0 khác bank; cạnh 49 trả đúng `0xae091ac3`. |
| W: reset sau nhận ghi C1, trước cạnh xuống | Ghi được nhận ở cạnh 50. Mô hình logic đã ghi trước cạnh xuống, còn OpenRAM giữ giá trị cũ rồi ghi tại cạnh xuống dù điều khiển đang reset. Không có `write_ok` cũ được lấy mẫu ở cạnh lên; CPU đọc `0x906bd42d` ở cạnh 58. |
| G: guard thật, không có quyền truy cập DMA | Cạnh 59 nhận logic yêu cầu A1 nhưng không có DMA truy cập vật lý; CPU vẫn dùng P0, fetch dùng P1. Ở cạnh 60 lỗi khớp địa chỉ `0x1004` và chặn E1 thay thế yêu cầu. Ca này cố ý hạ lock từ testbench, không phải lệnh hợp lệ của bộ điều khiển SoC. |

Mỗi lượt có **21 CPU accept, 20 CPU return** (một bị reset cắt);
**5 DMA accept logic, 4 truy cập DMA vật lý, 3 DMA return** (hai đọc OK và
một ERR; hai giao dịch bị reset cắt); **25 truy cập vật lý P0** (10 ghi),
một P1 accept/return và một lần E1 thay thế thành công. Oracle byte kiểm
trên tám từ nhớ / 32 byte được dùng, không đại diện toàn bộ 16 KiB. Hai vết
cạnh lên khớp nhau; chỉ khác mẫu dò nội bộ trước cạnh xuống ở ca W.

**Kết luận:** warm reset chung dừng trả kết quả của giao dịch cũ ở các ca đã
đo, nhưng không hoàn tác lần ghi vật lý đã được nhận. Đây là kiểm thử định
hướng của đường trả lời được giữ trong fabric, không phải bằng chứng mọi Q
thô đã sạch, một đáp ứng không tag từ ngoài không thể lọt vào nợ mới, hoặc
đã kiểm hết trạng thái. Chưa kiểm reset lệch miền, SoC/RAW+Q tích hợp, đăng ký
Q/metadata, ưu tiên lỗi đầu tiên, STA hay timing SRAM vật lý.

[Quy trình chạy lại](REPRODUCE.vi.md) · [Kết quả chuẩn hóa](results.json) ·
[Pin nguồn](PINS.tsv).
