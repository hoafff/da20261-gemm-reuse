# Kiểm tra tương đương trước layout: r4_standalone

**Kết quả đã kiểm tra:** 21/21 nhóm, đủ **18.806 đầu so sánh** giữa mạng logic đã tổng hợp nhưng chưa ánh xạ cell và netlist Verilog sau ánh xạ. Kiểm độc lập còn đối chiếu trực tiếp **riêng bộ nạp** từ RTL tới chính netlist này, kể cả giao quyền cho SoC. Không cộng hai phép kiểm thành kết luận toàn bộ RTL gốc tương đương netlist. Không phải kết quả sau layout.

Netlist duy nhất thuộc kết luận: `r4_standalone.v`, SHA-256 `7c223b56a450f1af5c67c015384b04dc2cd4727a0746141f88f22e82529f70d7`. Dùng đúng đầu vào của [phép tổng hợp](../mapping.py) và cấu hình Compact 1/1/1. Đọc thêm [đánh giá độc lập](../review/README.md).

## Cách lập bài toán

1. `early.ys` chạy lại phần đầu của script tổng hợp, cùng filelist, top, tham số và `synth -flatten -noabc -noshare`, không có vòng tổ hợp. `gold.ys` chuyển enable/reset đồng bộ vào logic D để thống nhất đầu so sánh. Mọi phép biến đổi trước điểm này là **tiền đề** của phép kiểm ánh xạ.
2. `gate.ys` đọc lại Verilog đã xuất và hàm tổ hợp của thư viện Liberty 9T SS. Không biến Q và QN thành hai trạng thái độc lập. `cut.py` kiểm mô tả ba loại FF trong Liberty: cùng cạnh lên, ngõ D, Q/N bù nhau, không reset hoặc clear/preset bất đồng bộ mức thấp. Đối chiếu 7.534 cặp Q bằng tên công khai và chỉ số bit, yêu cầu song ánh và cùng loại FF. Không cho phép bỏ qua trạng thái không ghép được.
3. Bốn đầu vào chip, 7.534 Q và 544 bit đầu ra của chín macro tạo 8.082 biến chung. Thêm 203 biến Boolean độc lập cho 203 nhánh dữ liệu mux chưa xác định ở phía tham chiếu; không buộc 0, không bỏ đầu so sánh. Đây không phải mô phỏng lan truyền X/Z. Cắt tám OpenRAM và một SRAM22 tại đúng các cổng; mỗi bit trả về được dùng chung cho hai phía, không có giả định về nội dung nhớ.
4. So toàn bộ **7.534 D + 7.534 CK + 3.212 reset bất đồng bộ + 519 đầu vào macro (gồm clock) + 7 chân ra chip = 18.806**. Mỗi phép kiểm là một bước tổ hợp với Q hiện tại đã ghép. Nếu hai phía bắt đầu cùng trạng thái, clock/reset số lý tưởng và macro trả về tương ứng, thì quan hệ được bảo toàn qua bước đó. Không giả định mọi Q ở nguồn cấp bằng 0.
5. Lần chạy nguyên khối ban đầu chạm giới hạn 240 giây. Không dùng kết quả dở dang làm bằng chứng. `split.py` chỉ chọn lại danh sách đầu ra theo 21 nhóm rời nhau, không thêm điểm cắt logic. ABC CEC kiểm mọi đầu ra của từng nhóm. `collect.py` đối chiếu dữ liệu mạch, đầu vào, thứ tự, hash, kết luận solver, tổng số và bản giao giữa các nhóm. Log hoặc nhóm thiếu, chưa quyết định hay timeout không tính là đạt.
6. Sáu đối chứng âm đảo duy nhất một **đầu so sánh**: RUN, dữ liệu kết quả, CSB0 của bank 0, CK, D và reset của FF đầu tiên. Yêu cầu báo đúng tên đầu sai. Người kiểm độc lập phát lại toàn bộ 8.285 bit đầu vào của từng phản ví dụ trên hai mạng gốc và tính lại đủ 18.806 kết quả, rồi kiểm phép đảo. Đây là kiểm độ nhạy của bộ so sánh, không phải số liệu bao phủ lỗi RTL.

## Phép kiểm bổ sung và giới hạn

- Một miter SAT độc lập đọc RTL bộ nạp **không mã hóa lại FSM** và chính netlist cell. Kiểm 140 bit trạng thái RTL so với 145 bit sau mã hóa, đầu ra bộ nạp, chọn bank, dữ liệu đọc lại và điều kiện cách ly host trong RUN. Không có nghiệm cho mệnh đề sai khác trong miền trạng thái hợp lệ. Có nghiệm cho 16 đối chứng âm và chín mã pha. Xem chi tiết, phạm vi và các điều kiện trong `../review/README.md`.
- Lớp thanh ghi MCU có 1.024 bit khởi tạo 0 trong mô hình tham chiếu, nhưng netlist đích không có bảo đảm này. Phép kiểm Boolean lấy Q hai bên bằng nhau và tùy ý, không chứng minh khởi tạo vật lý. Hai demo bốn trạng thái không dùng initial cho GPR là bằng chứng chức năng riêng.
- Chưa chứng minh mô hình bên trong SRAM, thời gian đọc/ghi thực, CDC/RDC, glitch, recovery/removal, test sản xuất hay tương đương sau chèn scan, CTS, ECO hoặc routing. Sau khi đổi netlist phải kiểm tra lại. GLS/SDF, STA, DRC và LVS có mục tiêu khác, chưa được thay thế bằng CEC.

## Chạy lại

Từ gốc repo có cả `front-end/standalone` và thư mục này. Cần công cụ của [hướng dẫn boot](../README.md), Yosys với slang, ABC, `stdbuf`, Linux và đủ chỗ cho JSON, BLIF, log tạm. Tham chiếu dùng Yosys 0.71+245 (db1aa28dd). Không kèm lại PDK, model hay netlist.

```bash
f=front-end/standalone/lec
o=$(mktemp -d)
PARALLEL=4 bash "$f/run.sh" "$o/map"
M="$o/map/r4_standalone"
python3 -B "$f/collect.py" "$M" > "$o/endpoints.json"
(cd "$f/.." && sha256sum -c SHA256SUMS)
python3 -B "$f/../review/lec_audit.py" "$M"
python3 -B "$f/../review/audit_blif.py" "$M"
python3 -B "$f/../review/audit_parts.py" "$M"
```

Nếu cần, thêm `--tech DIR` sau tham số thư mục mới của `run.sh`. Giữ lại các mạch trung gian để đánh giá độc lập. Một số script kiểm định cố ý dừng khi khác hash của bộ đã kiểm. Đường dẫn nguồn có thể đổi hash JSON và thời gian có thể đổi hash log. So sánh hash netlist và hai BLIF gốc trước khi áp dụng kết luận. `../evidence` lưu mã định danh đầu vào, tóm tắt từng nhóm kèm kết quả ABC, log và phép kiểm độc lập; không lưu hàng trăm MB mạch tạm.

## Dữ liệu lưu và lần tái lập

`../evidence/measurements.json` lưu riêng trong hai phần tử của trường `cec` hai lượt trên cùng môi trường. Lần thứ hai tạo lại từ đầu cả hai phép tổng hợp, tất cả JSON và từng mạng BLIF. Trùng SHA-256 netlist, bảng ghép, hai BLIF gốc, 42 BLIF con và sáu đối chứng; 21/21 nhóm đều đạt trong cả hai lượt. Không được tính hai lần cùng một bằng chứng thành hai thiết kế độc lập. Chưa xác nhận trên một máy khác.
