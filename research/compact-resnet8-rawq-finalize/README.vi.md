# Mini U serial: tách một cạnh để xuất Q8

**NO-GO.** Một cạnh xử lý bổ sung bỏ toàn bộ **32 endpoint setup vi phạm ở pack**, nhưng nhóm accumulator lại tăng **9→19** và slack tệ nhất xấu đi **3,253 ns**, vượt mức cho phép **0,25 ns**. Toàn khối vẫn **không đạt 10 ns**.

## Đối chứng thay đúng một bước

Hai mẫu giữ `SERIAL=1` của [bản ingress đã pin](https://github.com/hoafff/da20261-gemm-reuse/tree/976ff5763fba165752459eaddb4a980df64deb9d/research/compact-resnet8-rawq-ingress/). Sau 18 bước shift/add, [patch](finalize.patch) giữ tổng cuối trong thanh ghi `acc` 49 bit có sẵn và giữ `busy=1` với `remain=0`. Cạnh 19 mới đưa `acc` qua reducer hiện tại và ghi byte vào pack. Không thêm FF dữ liệu, bit cờ pha, buffer hay cổng; giữ nguyên số hạng, phép làm tròn, miền hợp lệ và thứ tự lane. Bản trực tiếp không thuộc thí nghiệm này.

**Đã đo cục bộ ở RTL:** mỗi scalar tốt thêm một cạnh xử lý. Khi producer gửi ngay và sink luôn ready, khoảng cách nhận giữa các lane là 19→20 cạnh, qua ranh giới word 20→21; từ lane đầu word này đến lane đầu word kế 77→81. Cả hai word thử khớp oracle `0x7f8089a0`. Kill trước cạnh mới có thể hủy byte còn pending; word đã hiển thị vẫn phải giữ tới lúc drain, không được tính commit/DONE sau khi kill. Reset đồng bộ vẫn ưu tiên. Do thời điểm nhìn thấy word thay đổi, **không** có tương đương theo từng cạnh với cùng lịch kill.

**Gates chức năng:** Yosys SAT hai trạng thái: kiểm miền ingress với toàn bộ 128 bit tuple, mỗi nhóm prefix và order có chứng minh reset-base và một bước bảo toàn (tổng 5 ca). Prefix 50 bit theo tổng độc lập 18 số hạng, không mất bit khi giữ 49 bit; khi `remain=0` và busy thì prefix đã đủ. Mô hình đóng gói dùng byte bất kỳ ở delay 19, không giả định mẫu dữ liệu; chỉ phần tính byte sử dụng proof reducer đã có. Không chạy miter nguyên khối đầy đủ.

Icarus bốn trạng thái, cùng bộ vector và testbench: 2.582 scalar fire, 638 word commit, 8 epoch xong, 12 fault event mỗi nhánh. Hai thời điểm kết thúc 512.370→538.060 ns là thời gian mô phỏng chức năng, không phải timing. Test riêng kiểm kill/reset cùng cạnh chuẩn bị xuất, giữ/drain word đã hiển thị và rearm. Bản sao thử lỗi bỏ phép ghi tổng cuối cho `0x7f808980` thay vì `0x7f8089a0`; bản sao bỏ ưu tiên kill ở cạnh mới làm lộ word chưa được phép. Cả hai bị bắt. Không suy ra coverage đột biến hay tương đương với mọi X/Z.

## Sàng lọc vật lý cùng điều kiện

Cùng SKY130 9T SS 1,62 V/125 °C, Yosys/ABC và OpenSTA: clock ideal 10 ns, cùng slew, load và I/O delay. Bản map đối chứng khớp từng byte với map ingress trước. Không placement/CTS/route/PEX.

| Chỉ số | Ingress gốc | Thêm cạnh xuất Q |
|---|---:|---:|
| Worst slack reg→reg nhóm pack (ns); endpoint vi phạm | −5,47161436; 32 | +1,20638168; 0 |
| WNS reg→reg tại accumulator (ns); endpoint vi phạm | −1,52419686; 9 | −4,77725410; 19 |
| Worst slack input→reg (ns); không có endpoint âm | +1,14870965 | +2,06096029 |
| Setup WNS / TNS toàn khối (ns) | −5,47161 / −176,97163 | −4,77725 / −47,64414 |
| Endpoint setup vi phạm toàn khối | 41 | 19 |
| Worst hold slack (ns); không có endpoint âm | +0,04490 | +0,17089 |
| Pin bị báo vi phạm slew / cap | 0 / 0 | 0 / 0 |
| Standard cell / FF | 1.750 / 218 | 1.812 / 218 |
| Diện tích standard-cell (µm²) | 22.892,563 | 23.043,057 |

Dù tổng slack âm giảm, [quy tắc đã khóa](PREREG.txt) không cho phép đổi lấy suy giảm accumulator lớn hơn 0,25 ns. Đường tệ nhất chuyển từ `xrem[0]→partial[15]` sang `xrem[0]→acc[47]`. Area tăng 0,6574%; số FF giữ nguyên. Hai kết quả là ảnh hưởng của thay đổi cùng phép map lại toàn đồ thị, không chứng minh một cell riêng lẻ gây dịch nút thắt. Không đưa biến thể vào RTL mặc định hay dùng để báo Fmax, năng lượng, throughput GEMM, timing SoC, LEC hoặc signoff.

[Hướng dẫn tái lập](REPRODUCE.vi.md) · [Kết quả chuẩn hóa](results.json) · [Dấu vết](receipts.txt) · [Manifest](SHA256SUMS).
