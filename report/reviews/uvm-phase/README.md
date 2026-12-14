# Kiểm tra thứ tự sự kiện ở bộ quan sát SoC

**Câu hỏi.** Nếu cờ DONE xuất hiện sớm trong chế độ thăm dò nhưng biến mất trước khi firmware đọc, bộ kiểm tra có phát hiện không? Ở bản `60e312e`, chân IRQ bị che và phép so sánh cờ chỉ bắt đầu sau `complete`. Vì vậy một xung sớm trong mẫu quan sát có thể lọt qua dù kết quả C cuối cùng vẫn đúng. Nhánh `launch` cũng bỏ qua một số kiểm tra giao dịch ngay tại cạnh nhận lệnh.

Bản sửa kiểm tra mẫu **trước cạnh lên**. Khi `complete` bằng 1, cờ DONE chưa được đặt trong mẫu đó. Cạnh kế tiếp mới quan sát SUCCESS và DONE. Lịch sử nhận lệnh native quyết định lúc được phát luồng và DMA. Đây là thay đổi của bộ kiểm tra, không phải phát hiện lỗi phần cứng.

## Thí nghiệm mức mẫu

[Tập đối chứng](cases.csv) dùng cùng [chuỗi mẫu](trace.sv) trước và sau khi sửa. Chuỗi mô tả hai phép nhân 1 × 1 × 1 với `(−2) × 7 = −14`, lần đầu thăm dò và lần sau dùng ngắt. Thay đổi ở một mẫu của lần đầu, trừ trường hợp bổ sung một cạnh chờ. Kết quả ghi **chẩn đoán đầu tiên**.

| Đối chứng | Trước | Sau |
| --- | ---: | ---: |
| Xung pending sớm, gồm cả cạnh hoàn tất | 0/3 | 3/3 |
| Trạng thái sai hoặc thiếu lệnh native | 0/3 | 3/3 |
| Lệnh thừa khi không còn PENDING | 0/2 | 2/2 |
| Giao dịch hoặc tín hiệu ngoài thời gian sở hữu | 0/6 | 6/6 |
| Địa chỉ đọc, giá trị C hoặc cờ sau hoàn tất sai | 3/3 | 3/3 |

Các phân số là **số mẫu bị từ chối trên số mẫu sai được chọn**, không phải độ phủ đột biến. Cả hai bản chấp nhận hai đối chứng còn lại: chuỗi thường và chuỗi chèn một cạnh chờ. Cạnh chờ là tình huống nhân tạo để tách thứ tự khỏi thời hạn. Theo SPEC §8, ở cấu hình E1 tự nhiên không cưỡng bức, PENDING phải nhận lệnh hoặc báo lỗi ngay cạnh đầu tiên.

[Chương trình so sánh](probe.py) kiểm SHA-256 của sáu tệp nguồn, giữ phần khai báo biến, `begin_job`, `write` và các hàm kiểm tra được include. Bộ thử dùng module SV thay cho lớp UVM, đặt thời gian sống tự động của các hàm và thay báo lỗi UVM bằng chốt chẩn đoán đầu tiên. **Không mô phỏng RTL hay các pha UVM** trong phép so sánh này. Phép thử độc lập `tests/phase_tb.sv` dùng 22 mẫu của riêng hàm `check_job_phase`; không cộng mẫu của hai bộ thử.

### Tái lập

Chạy tại gốc kho có bản sửa, có đối tượng Git `60e312e`, Verilator và trình biên dịch C++. Biến `P` trỏ tới thư mục chứa tệp này. Mỗi lần dùng một thư mục kết quả mới.

```sh
set -eu
P=report/reviews/uvm-phase
R=build/phase-comparison
mkdir -p build
mkdir "$R" "$R/original"
git archive 60e312e632421817802e776a023b0891a0e9b82b tools/eda front-end/uvm/mdv | tar -x -C "$R/original"
python3 -B "$P/probe.py" baseline "$R/original" "$R/before"
python3 -B "$P/probe.py" revised . "$R/after"
```

Hai lệnh phải trả về `PHASE_COMPARISON_OK`, mỗi bản 19 ca. Mẫu kích thích và vị trí trích nguồn được cố định cho hai phiên bản này. Thay đổi tệp nguồn làm thay đổi mã băm và cần đánh giá lại đối chứng.

## Hồi quy SoC tách biệt

[Tóm tắt lượt chạy](soc-summary.json) ghi phiên bản công cụ, nền Git, hai đầu vào đã đổi, mã băm và số đếm cho từng seed. Khác thí nghiệm mức mẫu, ở đây MCU chạy mã C đã biên dịch trên RTL Compact, kết nối hai mô hình SRAM. Mỗi seed có 18 hình dạng × 4 lượt. Tổng cộng **216 tác vụ**, 108 ngắt, 191.256 lượt đọc DMA, 29.472 từ C ghi và đọc lại, 636 ACK panel. Năm đối chứng âm của nhóm SoC và ba trường hợp kiểm tra phản hồi DMA lỗi đều đạt tiêu chí công bố.

Sau khi chuẩn bị UVM như hướng dẫn ở `front-end/uvm/mdv/README.md`:

```sh
D=front-end/uvm/mdv
R=build/phase-soc
python3 -B "$D/run.py" soc --out "$R" --seed 17 --extra-seed 73 --extra-seed 20261 --jobs 1
python3 -B "$D/verify.py" "$R"
```

Mã băm của chương trình, nhật ký và `result.json` định danh lượt chạy gốc; đường dẫn, thời gian và môi trường có thể làm chúng khác ở lần chạy mới. Tóm tắt không thay thế hồ sơ gốc. Để so kết quả, dùng `verify.py` với hồ sơ mới rồi đối chiếu số đếm theo seed. Đây không phải lần chạy lại 1.408 tác vụ, kiểm chứng đầy đủ thời hạn, hay thay đổi trạng thái vPlan.
