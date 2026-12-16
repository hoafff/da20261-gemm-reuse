# Chạy lại phép thử có kiểm soát

Cần mã [Mini U chính xác tại 60a3c19](https://github.com/hoafff/da20261-gemm-reuse/tree/60a3c194cbdfe4f537c7b1001b4be01ba9a51360/research/compact-resnet8-rawq-unit) và một thư mục làm việc mới ngoài checkout. Giữ nguyên mã gốc; patch chỉ áp vào bản sao.

```sh
(cd "$CUT" && sha256sum -c SHA256SUMS)
python3 -B "$CUT/stage.py" --base "$BASE" --out "$RUN"
cd "$RUN"
for which in exact mut-omit-carry mut-clip-early mut-sign-carry; do
  mode=-verify
  expect='no model found: SUCCESS'
  if [ "$which" != exact ]; then mode=-falsify; expect='model found: FAIL'; fi
  timeout 60s yosys -Q -T -p "read_verilog -sv proof-$which.sv; prep -top proof_ingress -flatten; sat $mode -prove ok 1 -show-inputs -show-outputs" > "sat-$which.log" 2>&1
  grep -F "$expect" "sat-$which.log" || exit 1
done
iverilog -g2012 -s directed -o directed.vvp proof-exact.sv directed.sv
timeout 15s vvp directed.vvp > directed.log
grep -Fx 'SIGNED64_DIRECTED_PASS n=22' directed.log
```

Chạy trong shell fail-fast (`set -eu`). Ba chứng nhân cố định có thể replay bằng tham số SAT `-set in_c ... -set in_corr ... -set in_m 1 -set in_shift -7`, với hai cặp số dương trong README; cho ca C=−17, dùng scalar bit pattern unsigned `4294967279` như lần đo. Giữ `-falsify -prove ok 1` và kiểm đúng thông báo tìm được model, không lấy timeout hay lỗi compile làm chứng nhân. Stage tạo đúng năm file đã pin: một RTL đã patch, một miter, ba biến thể chỉ dành cho proof.

Tạo `vectors.hex` theo [recipe Mini U](https://github.com/hoafff/da20261-gemm-reuse/blob/60a3c194cbdfe4f537c7b1001b4be01ba9a51360/research/compact-resnet8-rawq-unit/REPRODUCE.vi.md) bằng `oracle.py` và fixture đúng hash. Trong thư mục `RUN` có cùng file vector:

```sh
printf '%s  %s\n' 87fea3355899034c1d10187f6323ec00caa448c8a659c93db3a1b884372b79e7 vectors.hex | sha256sum -c -
for src in rawq_u serial-split; do
  iverilog -g2012 -s tb -Ptb.SERIAL=1 -o "$src.vvp" tb.sv rawq_reduce.sv "$src.sv"
  timeout 90s vvp "$src.vvp" > "$src.log"
  grep -Fx 'PASS SERIAL=1 accepted=2582 commits=638 complete_epochs=8 faults=12' "$src.log"
  grep -F '512370000 (1ps)' "$src.log"
done
cmp rawq_u.log serial-split.log
```

Bản ghi: Icarus 14.0 devel s20260301-1560-gfee03c0c0-dirty, Yosys 0.71+245 db1aa28dd/minisat. Patch/miter/đột biến đã được tái tạo và đối chiếu từng byte; không chạy lại EDA từ thư mục công bố.

## Sàng lọc timing đã đo

Theo đúng [phương pháp map/STA Mini U trước đó](https://github.com/hoafff/da20261-gemm-reuse/blob/60a3c194cbdfe4f537c7b1001b4be01ba9a51360/research/compact-resnet8-rawq-unit/PHYSICAL.vi.md), map hai RTL chỉ khác hunk, cùng top rawq_u và `SERIAL=1`, giữ reducer. Yosys 0.71+245, ABC 10.000 ps với BUFX2/20 fF, OpenSTA 2.6.0 aa598a2f14 và đúng Liberty SS. Cùng envelope: ideal clock 10 ns, transition 0,100 ns, delay min/max 0/1 ns mỗi I/O, output load 0,020 pF trên mỗi bit. Không đổi exception. Đọc lại mapping bằng cùng rule loại tám chú thích signed khỏi view STA (bốn port vào signed32, bốn wire tương ứng), rồi kiểm đẳng cấu port/cell/pin và alias công khai. Kiểm view parser không thay cho LEC RTL↔gate.

Dùng [extra-endpoints.tcl](extra-endpoints.tcl) sau khi đặt cùng `data_i` (non-clock input ports), `reg_q` (register-output pins), `reg_d` (register-data pins) trong OpenSTA. Báo cáo FULL, INPUT và REG độc lập: một đường tệ nhất mỗi endpoint trong **từng truy vấn**, threshold slack dưới −10⁻⁶ ns (tuỳ chọn cutoff), tối đa 1.000 trong mỗi truy vấn; mọi lần đo dưới cap. Đọc minimum của mỗi nhóm cả khi không còn vi phạm. Tính tổng slack âm từ các dòng theo nhóm, không lẫn với `report_tns` toàn cục. Kiểm hold, setup completeness và slew/cap riêng; bộ đếm DRV là các pin được công cụ liệt kê dưới điều kiện này. File kết quả định danh bản in đã chuẩn hóa; không kèm netlist, bảng từng endpoint hay log. Bản công bố ghi phương pháp/pin, không dựng lại trọn môi trường vật lý.
