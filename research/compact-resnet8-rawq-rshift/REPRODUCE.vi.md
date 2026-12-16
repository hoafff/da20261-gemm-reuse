# Tái lập cặp A/B right-shift RAW+Q

Dùng các thư mục mã nguồn bất biến:
- `UNIT`: [Mini U tại 60a3c19](https://github.com/hoafff/da20261-gemm-reuse/tree/60a3c194cbdfe4f537c7b1001b4be01ba9a51360/research/compact-resnet8-rawq-unit).
- `INGRESS`: [carry-select tại 976ff57](https://github.com/hoafff/da20261-gemm-reuse/tree/976ff5763fba165752459eaddb4a980df64deb9d/research/compact-resnet8-rawq-ingress), chỉ để dựng lại nguồn.
- `FINAL`: [finalize tại 8c93641](https://github.com/hoafff/da20261-gemm-reuse/tree/8c9364171a782ac3075b35037b06c1e1bc3770ae/research/compact-resnet8-rawq-finalize), chính là đối chứng A.
- `CUT`: thư mục bộ hồ sơ này. Các `RUN_I`, `RUN_F` và `RUN_R` là ba thư mục scratch mới, không lồng nhau hay đặt trong checkout. Đường dẫn tuyệt đối cho mọi biến.

```sh
set -eu
for source in "$UNIT" "$INGRESS" "$FINAL" "$CUT"; do
  (cd "$source" && sha256sum -c SHA256SUMS)
done
python3 -B "$INGRESS/stage.py" --base "$UNIT" --out "$RUN_I"
python3 -B "$FINAL/stage.py" --ingress "$RUN_I/serial-split.sv" --unit "$UNIT" --out "$RUN_F"
python3 -B "$CUT/stage.py" --finalize "$RUN_F" --out "$RUN_R"
cd "$RUN_R"
bash "$CUT/verify.sh" "$VECTORS"
```

`VECTORS` chỉ tới file `vectors.hex` tự tạo từ [oracle/fixture đúng hash của Mini U](https://github.com/hoafff/da20261-gemm-reuse/blob/60a3c194cbdfe4f537c7b1001b4be01ba9a51360/research/compact-resnet8-rawq-unit/REPRODUCE.vi.md), cùng file cho cả hai nhánh. Yosys 0.71+245 db1aa28dd/minisat, Icarus 14.0 devel s20260301-1560-gfee03c0c0-dirty, Python 3.12+ không `-O`. Script có giới hạn riêng cho từng phép chạy, kiểm đúng PASS, số đếm, thời gian chức năng, và lỗi đúng của hai mutant; không tính timeout/lỗi compile là bằng chứng. Không cần ảnh/tensor/raw model dưới dạng tệp đã xuất; chỉ cần fixture hợp lệ như recipe trước.

Stage tái tạo từng byte RTL thử nghiệm, hai harness SAT, hai mutant và cadence-v2. Bản cadence B kiểm cùng điều kiện với A, nhưng đọc `dut.prod_r` thay cho `dut.acc` vì tên thanh ghi đã đổi. Lần compile đầu có một biểu thức chỉ dùng in thông báo lỗi còn tên cũ; bản đã pin sửa đúng đối số đó, không đổi assertion, vector hay RTL. File công bố đã so exact byte dẫn xuất và recipe được kiểm cú pháp; không chạy thêm EDA từ gói công bố.

## Phương pháp sàng lọc vật lý

Dùng [flow và envelope Mini U](https://github.com/hoafff/da20261-gemm-reuse/blob/60a3c194cbdfe4f537c7b1001b4be01ba9a51360/research/compact-resnet8-rawq-unit/PHYSICAL.vi.md). Cùng top rawq_u, SERIAL=1 và reducer, chỉ thay RTL `serial-finalized.sv` bằng `serial-rshift.sv`; không thêm ràng buộc, retime qua flop, khác library hay đổi constraint. Yosys 0.71+245, ABC 10000 ps/BUFX2/20 fF và OpenSTA 2.6.0 aa598a2f14. Clock ideal 10 ns, slew clock/data 0,10 ns, min/max delay I/O 0/1 ns, 0,020 pF/bit output. Reset/kill được tính như I/O thường. Không có SPEF. Bỏ đúng tám annotation `signed` để đọc view STA và kiểm toàn bộ port/cell/pin/connectivity/alias hiển thị trước khi đọc timing; kiểm view không thay cho RTL-to-mapped equivalence.

Dùng các truy vấn FULL/INPUT/REG trong [extra-endpoints.tcl](https://github.com/hoafff/da20261-gemm-reuse/blob/976ff5763fba165752459eaddb4a980df64deb9d/research/compact-resnet8-rawq-ingress/extra-endpoints.tcl) và cách nhóm [vai trò register của finalize](https://github.com/hoafff/da20261-gemm-reuse/blob/8c9364171a782ac3075b35037b06c1e1bc3770ae/research/compact-resnet8-rawq-finalize/REPRODUCE.vi.md). Chọn pin D của flip-flop dựa vào alias Q, không dựa vào tên cell tổng hợp. PACK gồm 32 bit như cũ; feedback gồm 49 bit `acc` ở A hoặc `prod_r` ở B; B kiểm riêng 31 bit `prod_m`. Xét đường reg→reg tệ nhất từng nhóm kể cả không có lỗi, đếm endpoint âm từ truy vấn REG tương ứng. Không map lại để lấy bảng theo nhóm. Xác nhận không endpoint sống thiếu timing, setup/hold và các vi phạm slew/cap từ cùng báo cáo. [Kết quả chuẩn hóa](results.json) chỉ lược tên pin riêng của netlist; không kèm netlist, log hay PDK. Đây là phép sàng lọc một corner, không phải mô phỏng thời gian, PPA toàn SoC hay signoff.
