#!/usr/bin/env python3
from pathlib import Path
from decimal import Decimal
import json,sys
j=json.loads(Path(sys.argv[1]).read_text())
arm={z['arm']:z for z in j['arm_summaries']}
a=j['original_A_separate']['reference']
fmt=lambda x,p=3:format(Decimal(str(x)),f',.{p}f').translate(str.maketrans(',.','.,'))
def signed(v,p=3):
    return ('+' if Decimal(v)>=0 else '−')+fmt(abs(Decimal(v)),p)
def s(v):return fmt(v,0)
print('''# Compact V4 · Tổng hợp toàn SoC D × R23-shared

**Một phép ánh xạ ghép 2×2, không có timing hoặc layout.** D đổi lịch nạp A/B cùng nhóm khi bật. R23-shared đổi đồng thời độ rộng accumulator và đường chọn đọc PACK/cộng dồn, không tách hai thay đổi đó trong thí nghiệm này. Mục đích: đo chênh lệch tài nguyên ánh xạ dưới cùng một recipe sau khi bộ thử RTL 56 job và hai ca warm danh định đã qua kiểm độc lập.

## Phạm vi và đối chứng

- Top raw `r4_soc`, 3 cổng `clk/sys_rst_n/irq_gemm`, TK64, A_ONLY=RETAIN_A=DMA_E1=1, bốn Dot4 thực sự được Yosys elaboration trước khi flatten. W32off/on từ D đúng SHA `af0b6653…e41f`; W23off/on từ bản ghép `73fb3c65…73c8`. D cùng một scaffold ở cả bốn. So trong cùng width chỉ đổi tham số `SAMEGROUP_AB=0/1` trên một chỗ khởi tạo; so trong cùng mode chỉ đổi file core. Bản A nguyên không có D, dùng làm **mốc tổng hợp riêng**, không tính vào 2×2.
- Cả bốn được synth mới và đọc lại output với cùng `mapping.ys` (sha `e8196098…40d9`), Yosys 0.71+245/slang/ABC 1.01, một lượt mỗi arm, chạy tuần tự. 35+38 hash nguồn, hai launcher và hai ELF được xác nhận. W32off/on sinh lại đúng byte netlist và đồ thị JSON D0/D1 lần trước. A lấy từ chứng cứ raw-SoC cùng recipe đã chốt, không tái chạy trong lượt này. Kiểm check-assert, SCC trước ABC và macro ABI, không phải LEC.
- Standard-cell: 9T Liberty SS 1,62 V/125 °C; SRAM blackbox khi synth. Một SRAM22 512 B + tám OpenRAM 2 KiB (tổng 16 KiB hệ thống), 1.063 tín hiệu macro gồm 17 clock, cùng pinmap và macro footprint LEF **2.369.795,395200 µm²**. Hai view timing có sẵn SRAM22 SS 1,60 V/100 °C và OpenRAM TT 1,80 V/25 °C chỉ được kiểm hash, không chạy timing và không coi là cùng corner. Area bên dưới là **tổng Liberty của standard-cell, không gồm macro, không phải diện tích die**. ABC `-D12000` là target của recipe, không phải đạt 12 ns.

## Số đo

| Cấu hình | Area std-cell (µm²) | Std-cell | FF |
|---|---:|---:|---:|''')
for k in ('W32off','W32on','W23off','W23on'):
    d=arm[k];print(f"| {k} | {fmt(d['stdcell_area_um2'])} | {s(d['stdcell_count'])} | {s(d['ff_count'])} |")
print(f"| A nguyên (mốc riêng) | {fmt(a['stdcell_area_um2'])} | {s(a['stdcell_count'])} | {s(a['ff_count'])} |")
print('''
| Cặp/lượng thay đổi | Δ area (µm²) | Δ area % | Mẫu số area (µm²) | Δ FF / số FF đối chứng |
|---|---:|---:|---:|---:|''')
n={'D_effect_at_W32':'Bật D ở R32','D_effect_at_W23':'Bật D ở R23',
   'R23_shared_effect_at_off':'Đổi sang R23-shared, D tắt','R23_shared_effect_at_on':'Đổi sang R23-shared, D bật'}
for name,ctr in j['contrasts'].items():
    z=arm[ctr['denominator']]
    print(f"| {n[name]} | {signed(ctr['effect_area_um2'])} | {signed(ctr['effect_area_pct'],6)}% | {ctr['denominator']} = {fmt(ctr['denominator_area_um2'])} | {signed(ctr['effect_ff'],0)} / {s(z['ff_count'])} |")
g=j['original_A_separate']['aggregate_W23on_vs_A']
print(f"| W23on so với A nguyên (gộp hai thay đổi) | {signed(g['effect_area_um2'])} | {signed(g['effect_area_pct'],6)}% | A = {fmt(g['denominator_area_um2'])} | {signed(g['effect_ff'],0)} / {s(a['ff_count'])} |")
t=j['interaction']
print(f'''
**Tương tác cộng được đo** = (W23on − W23off) − (W32on − W32off) = **{signed(t['area_um2'])} µm², {signed(t['ff'],0)} FF**. Chuẩn hóa cùng một mẫu số W32off là {signed(t['area_pct_common_denominator_W32off'],6)}% area. Đây là khác biệt của hai hiệu tuyệt đối (cũng bằng chênh lệch tác động R23 giữa on/off), không lấy hai % có mẫu số khác nhau để trừ nhau. Ảnh hưởng do cùng một flow tổng hợp/ánh xạ, không đủ để kết luận tương tác vật lý, timing hoặc tối ưu trên mọi cấu hình.

## Tái lập

Cần baseline/sources đã ghim, thư mục gói chức năng đã dựng `composed/` và chứa `pin-evidence.json`, `raw/evidence.json`, archive chức năng R2, cùng thư mục `mapped/` của phép thử A/D0/D1 cũ có `evidence.json`. Cần các view TECH/SRAM đúng manifest và bản OSS CAD Suite đúng phiên bản. Lệnh chỉ tổng hợp và kiểm lại graph/Liberty, không chạy STA. Không chứa macro/PDK, netlist, binary hoặc raw log.

```sh
sha256sum -c SHA256SUMS
python3 -B map.py "$REPO" "$TECH" "$SRAM_VIEWS" "$FUNCTIONAL_DIR" "$PRIOR_MAP" _unused --audit-only
python3 -B map.py "$REPO" "$TECH" "$SRAM_VIEWS" "$FUNCTIONAL_DIR" "$PRIOR_MAP" mapped
python3 -B verify.py mapped
```

So các hash netlist/cell inventory và giá trị tổng hợp trong `evidence.json`; hash log có thể đổi cùng runtime/đường chạy. Không dùng số cũ khi recipe/source khác. Kết quả này không đưa RTL vào nhánh phát hành, không suy PPA/clock closure, không chốt lựa chọn vật lý.''')
