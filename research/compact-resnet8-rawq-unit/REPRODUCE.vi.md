# Chạy lại phần chức năng Mini U

File nguồn hai DUT, monitor/oracle và harness SAT là mã thí nghiệm của dự án. Không có dữ liệu ảnh, model, binary, netlist hay log. Kiểm các hash, chỉ làm việc trong scratch mới:

```sh
(cd "$CUT" && sha256sum -c SHA256SUMS)
python3 -B "$CUT/stage.py" "$RUN"
cd "$RUN"
timeout 150s bash "$CUT/proof.sh" "$(command -v yosys)"
# Nếu cần các cover-depth control assertion cũ (không phải 7 cover witness):
timeout 270s bash "$CUT/proof.sh" "$(command -v yosys)" --bounded
```

Bản đo dùng Yosys 0.71+245 db1aa28dd (minisat) và Icarus 14.0 devel s20260301-1560-gfee03c0c0-dirty. Python 3.12+ không dùng `-O`. Mỗi proof positive đòi status thành công và dấu không có phản ví dụ; kiểm negative đòi đã có phản ví dụ, không chấp nhận timeout. `--bounded` thêm BMC 24/86 bước; không cần chạy cả hai dòng nếu muốn BMC. Recipe giữ đúng 7 proof positive (admission/serial/order) và 2 mutant mới; thêm 1 proof và 1 mutant reducer đã có từ trước, không chạy lại miter đã timeout. stage.py tái tạo proof-only copies và lỗi đối chứng từ source đã pin; không thay file RTL nguồn.

Để chạy Icarus, cần đúng 128 byte `work/quant.i32` tạo ở mục **Tạo oracle trên host**, bước `oracle.py prep` của [thí nghiệm Conv0 đã pin](https://github.com/hoafff/da20261-gemm-reuse/blob/509e34bd46d6c7daca850809d80240b97230cfa6/research/compact-resnet8-conv0/REPRODUCE.vi.md). Không cần bước compile C++ hay boot của hồ sơ đó để tạo riêng file này. Đặt `FIXTURE` là đường dẫn tuyệt đối tới file đã tự tạo hợp lệ. Script đọc đúng hai vector LE signed32 ×16 trong file và kiểm SHA trước/sau, không nhúng tham số upstream.

```sh
cd "$RUN"
python3 -B "$CUT/oracle.py" "$FIXTURE"
for s in 0 1; do
  iverilog -g2012 -s tb -Ptb.SERIAL="$s" -o "mini-$s.vvp" rawq_reduce.sv rawq_u.sv tb.sv
  timeout 20s vvp "mini-$s.vvp" > "mini-$s.log"
  grep -Fx "PASS SERIAL=$s accepted=2582 commits=638 complete_epochs=8 faults=12" "mini-$s.log"
done
```

Đối chứng Icarus: trong mỗi lần compile thay duy nhất một file `rawq_reduce.sv→reduce_mut.sv` hoặc `rawq_u.sv→pack_mut.sv`. Sẽ fail sau khi simulation bắt đầu với `Q_MISMATCH`, không tính lỗi compile hoặc timeout là bắt được mutant. Kỳ vọng host `HOST_ARITH_POINTS 3304688 PINNED_TUPLES 16 RTL_STIMULUS_VECTORS 2048`. Bản công bố giữ nguyên phép tính và testbench; oracle chỉ đổi cách nhận file và thêm check SHA. Bản công bố đã kiểm byte của các bản sao DUT/mutant và cú pháp recipe; không chạy lại EDA từ thư mục công bố. [Bước vật lý](PHYSICAL.vi.md) ghi phương pháp/pin đủ phạm vi, không đóng gói môi trường map/STA.
