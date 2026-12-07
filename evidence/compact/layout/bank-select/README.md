# Thử giảm độ dài đường timing tới thanh ghi chọn bank

Bản đã route chốt `bank0` khi P0 đọc, chốt `bank1` khi P1 đọc. Thử chốt hai số bank mỗi cạnh clock. Cờ `read0/read1` vẫn quyết định khi nào trả dữ liệu SRAM hoặc giữ kết quả cũ. Mục tiêu là bỏ tín hiệu cho phép khỏi ngõ D của thanh ghi chọn bank. Mười đường setup xấu nhất trên bản chốt đều xuất phát từ `core.nd[5]`. Ba đường đầu tới ba bit `bank1`. Bảy đường tiếp theo tới `read1` và `cpu.u_stage_if.next_lookup`. [Patch đối chứng](experiment.patch) · [Tên đầu cuối từ netlist và log](results.json)

| Cùng Yosys, floorplan, ECO reset/tag/fanout, clock 12 ns | Bản đang dùng | Chốt bank mỗi cạnh |
| --- | ---: | ---: |
| Cell logic sau mapping SS | 55.391 | 55.433 |
| Diện tích logic sau mapping (µm²) | 799.477,953 | 800.817,188 |
| Chiều dài global route (µm) | 5.592.612 | 5.620.029 |
| Setup xấu nhất giữa thanh ghi, RC global route (ns) | −73,17 | −88,89 |
| Hold xấu nhất giữa thanh ghi, RC global route (ns) | +0,47 | +0,44 |

Cả hai bản có zero overflow. Sau khi map và đặt lại, đường setup xấu nhất của phương án thử chuyển từ `core.nd[5] → fabric.u_sysram.bank1[1]` sang `core.kd[1] → cpu.u_stage_if.next_lookup[31]`. Slack giảm 15,72 ns trong lần đo này. Giữ RTL hiện tại trên nhánh tích hợp. Mỗi thử nghiệm tổng hợp và đặt lại toàn SoC, vì vậy số chênh còn bao gồm cả ảnh hưởng của mapping và placement. [Log ứng viên](candidate-global.log) · [Log bản đang dùng](../pin-access/fanout-global.log)

SymbiYosys chứng minh hai ngõ đọc luôn giống nhau khi các adapter có cùng trạng thái đầu và quan sát cùng chuỗi Q bất kỳ từ tám bank. Đảo bit 0 của `bank1` trong đối chứng âm làm assertion sai ở bước 1. Mô phỏng thêm với macro thật theo model Verilog đã kiểm tám bank, 16 mask, 87 lần lấy mẫu, giữ kết quả và xử lý va chạm. Toàn SoC qua 16 job, 8 IRQ và phép tiêm lỗi AGU. Optdigits khớp năm tensor trên 57 lô và 1.797 ảnh, 1.733 ảnh đúng nhãn, 4.000.450 chu kỳ. [Harness](compare.sv) · [Log chứng minh](formal.log) · [Số liệu đo](results.json)

Để chạy lại chứng minh ở gốc repo, áp patch trong một worktree riêng rồi dùng đường dẫn đến hai adapter.

```sh
exp=evidence/compact/layout/bank-select
git worktree add --detach build/bank-select-review HEAD
git -C build/bank-select-review apply "$PWD/$exp/experiment.patch"
python3 "$exp/prepare_formal.py" front-end/rtl/sky130/r4_system_sram.sv \
    build/bank-select-review/front-end/rtl/sky130/r4_system_sram.sv --out build/bank-select-proof
(cd build/bank-select-proof && ../../tools/eda sby -d result compare.sby)
```

Các số timing ở bảng dùng Liberty standard cell SS và RC ước tính. Để đối chiếu mười đầu cuối của một checkpoint, đặt GUIDED_ODB tới global_route.odb và chạy script trong OpenROAD từ gốc repo. [Script đo](path-groups.tcl) · [Tiêu chí STA hậu route](../../../../back-end/sta/README.md)
