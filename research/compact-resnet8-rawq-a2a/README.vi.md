# A2a: vận chuyển C + Q trên fabric P0 thực

A2a là phép thử chức năng opt-in. Hai mô hình SRAM (logic và OpenRAM với
adapter Icarus của A1) cho **4.944 dòng trace giống hệt từng byte**. Mỗi
lượt có một tile 16×16, bốn panel, 418 yêu cầu DMA nhận vật lý và 418 phản
hồi đúng owner: C256, Q64, P96 và hai probe A/B. 48 địa chỉ P được đọc
hai lần. Có 4 ACK C, 4 ACK Q và đúng 2 cạnh E1 trả C cuối panel đồng thời
nhận A/B. Peer CPU đọc lại **4.096 word** qua P0: C/Q khớp oracle, P và
mẫu canh ngoài vùng không đổi. Không có CPU chạy firmware hay lõi GEMM
tính tích trong phép thử.

| Điểm kiểm | Kết quả có bằng chứng |
|---|---|
| Quyền P0/P1 | 88 ca DMA và 10 cặp CPU data/P1 có khóa; tách nhận lỗi logic khỏi truy cập vật lý. Ba descriptor alias, lệch và wrap bị chặn trước khóa, không đại diện mọi cặp alias. |
| P/Q gặp lỗi guard thật | Peer cố ý đặt lock=0. DMA nhận logic nhưng không chạm P0; CPU P0 và P1 hợp lệ vẫn chạy. Lỗi P/Q khớp owner báo 0x10/0x11, thắng lỗi đồng thời và chặn thay thế E1. Không có APB. |
| Giữ và drain | C cũ trả OK, Q đã hiển thị có thể được nhận đúng cạnh fatal khác rồi drain. Probe dùng issuer/fabric và bộ chọn lỗi, không có writer để quan sát ACK tại cạnh này. Ca Q đã giữ không đổi payload qua halt; nguồn mới đã nhả fresh=0, chưa thử tranh với nguồn khác đủ điều kiện. |
| Warm reset chung | P cũ có thể còn trên Q thô khi valid bằng 0. P mới cùng bank rồi A khác bank trả đúng. Ghi Q đã nhận có thể commit khi reset thấp; không có ACK cũ được lấy mẫu. Không xác nhận chống phản hồi ngoài không tag trùng nợ mới. |

Mode-off có 16 nghĩa vụ SAT hai trạng thái trên E2/TK32 và E1/TK64:
so toàn bộ cổng legacy, các chân vào SRAM và trạng thái kế/reset trong
quan hệ biểu diễn cũ–mới. Ba cut khác kiểm bộ chọn lỗi, commit/ACK và
fork. Hai witness ACK chỉ là đầu vào cut thỏa được, không chứng minh
reachability toàn sản phẩm; ACK danh định được quan sát riêng.

Kết quả chưa đóng vPlan sản phẩm; không kiểm controller/MCU/CSR/ABI/IRQ,
timing 10 ns, công suất hay tăng tốc. Mốc firmware D1 30.116 chu kỳ là
đối chứng riêng, không so trực tiếp với đồng hồ chức năng A2a.
[Phạm vi](COVERAGE.tsv) · [Số liệu](results.json) · [Tái lập](REPRODUCE.vi.md).
