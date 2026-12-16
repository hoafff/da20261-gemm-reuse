# Đối chứng D0/D1: một bit overlap A/B cho Conv0 Chelsea

## Phạm vi đã chạy

Hai boot mới có cùng model, ảnh RAM, profile raw Compact, firmware nguyên bản Conv0 tại `509e34bd46d6c7daca850809d80240b97230cfa6`, seed 73, reset và công cụ. Không dùng firmware một MULH. Cả hai cùng exact core history `af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f` được tạo từ RC1; các điều kiện A_ONLY, RETAIN_A, DMA_E1 đều 1, TK64. D0 không phải stock: trong bản sao của top stage raw, binding `.SAMEGROUP_AB(1)` thành `.SAMEGROUP_AB(0)`, đúng một byte. Hai compile dùng riêng filelist trỏ vào top tương ứng; cùng mã core, SRAM, testbench và monitor quan sát. D1 chạy trước, mọi dòng log gốc ngoài footer khớp với replay clean đã niêm phong sau bỏ hai loại dòng mới. Không chỉnh file checkout, SDK, firmware hoặc PDK. Kiểm 76 nguồn stage và 22 SHA của evidence clean.

## Số liệu

| Cửa sổ | D0 | D1 | Chênh lệch |
|---|---:|---:|---:|
| Ghi marker 1 → 2 (im2col) | 4352 | 4352 | 0 |
| Ghi marker 2 → 3 (tính C gồm điều khiển) | 2599 | 2319 | −280 (−10,77%) |
| LAUNCH → DONE (nằm trong cửa sổ trên) | 2193 | 1913 | −280 (−12,77%) |
| Ghi marker 3 → 4 (requant/ghi Q/checksum) | 18207 | 18207 | 0 |
| Ghi marker 1 → 4 | 25158 | 24878 | −280 (−1,11%) |

D0 marker: 141, 4493, 7092, 25299. D1 marker: 141, 4493, 6812, 25019. Đếm elapsed tick bằng hiệu hai mốc. Các dòng quan sát theo tick tương đối trong im2col/hậu xử lý trùng giữa hai bên. Không tính boot trước marker 1, exit sau marker 4, đóng gói trọng số hay vận chuyển dữ liệu từ host.

## Bằng chứng cơ chế

Theo sampling chung ở cạnh lên, đếm từng tick từ LAUNCH qua tick DONE. D1 thực hiện 224 lượt đọc SRAM toán hạng A trong trạng thái LOAD_B. LOAD_B vẫn 472 tick, không còn riêng 28 tick PLAN và 252 tick READ_WORDS như D0. Phân bố tick các trạng thái còn lại không đổi. Cả hai có 112 lượt ghi SRAM toán hạng A, 224 lượt trả dữ liệu A, 224 lần ghi dữ liệu B vào slab, và 448 issue + 448 commit, 16 issue/commit cho từng nhóm K4 (7 nhóm × 4 panel). D0 có 0 tick đọc SRAM toán hạng A đồng thời với ghi B vào slab; D1 có 106 (27/26/27/26 theo panel), và 108 tick đồng thời phản hồi đọc A với lần ghi B. Hai tập giao nhau 82 tick, hợp là 132 tick; không cộng thành 214 hay đồng nhất 106 với mức giảm 280 chu kỳ. Cơ chế là dời lượt đọc A và wait/prepare khỏi trạng thái nối tiếp; không biến SRAM 1RW thành 2 cổng và không có hai master dùng P0 cùng tick.

## Gate chức năng

- Một LAUNCH, một DESC (16×16×28, K thật 27, lane cuối pad 0), một DONE, cùng EXIT=0, checksum 0x163a4a2f. A 448 B, C 256 INT32, Q 256 INT8 khớp oracle theo marker, sau cùng và cả 4.096 word dump; cả hai cùng SHA RAM cuối. Oracle scalar kiểm số có dấu và khớp lát cắt C++ TensorFlow Lite chuẩn của cùng ảnh.
- Chương trình đọc lại Q trong test, không bỏ checksum. Trace không có lỗi CPU/APB/DMA, không hai P0 master cùng tick. Hai arm cùng thứ tự và payload REQ/RET sau bỏ tick, 112 A + 224 B đọc, 256 ghi C, 592 phản hồi tick +1, 4 ACK. APB ngoài STATUS trùng thứ tự/loại/địa chỉ/giao dịch không lỗi. Tổng đọc STATUS 314→274 lượt, trong đó hai lượt trước LAUNCH ở mỗi arm; nếu chỉ tính cửa sổ LAUNCH→DONE thì 311→271 lượt. Trace APB không trực tiếp chứa payload đọc/ghi; không đòi toàn bộ APB byte-for-byte.
- Kiểm bằng replay độc lập trên hai trace đã khóa. Dữ liệu tải động không đi kèm bản công bố. Xem [tái lập](REPRODUCE.vi.md), [số đo chuẩn hóa](results.json) và [định danh đầu vào/kết quả](inputs-and-receipts.txt).

**Kết luận:** Giữ overlap làm ứng viên nghiên cứu sau khi đo một workload Conv0 nội vùng dưới hai profile D0/D1 cố định trên mô phỏng chức năng. Đây là phần đóng góp từ cơ chế RTL tách được khỏi 2.559 chu kỳ của tối ưu firmware một MULH trong thí nghiệm khác. Chưa có phân bố qua nhiều shape, đo diện tích/công suất, timing 10 ns, bằng chứng layout/signoff, so sánh với mọi kiến trúc khác hay tuyên bố tính mới. Không suy ra D1 ưu việt toàn bộ mạng hoặc toàn bộ ảnh.
