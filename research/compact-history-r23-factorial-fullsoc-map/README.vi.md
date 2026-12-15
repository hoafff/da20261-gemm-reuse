# Compact V4 · Tổng hợp toàn SoC D × R23-shared

**Một phép ánh xạ ghép 2×2, không có timing hoặc layout.** D đổi lịch nạp A/B cùng nhóm khi bật. R23-shared đổi đồng thời độ rộng accumulator và đường chọn đọc PACK/cộng dồn, không tách hai thay đổi đó trong thí nghiệm này. Mục đích: đo chênh lệch tài nguyên ánh xạ dưới cùng một recipe sau khi bộ thử RTL 56 job và hai ca warm danh định đã qua kiểm độc lập.

## Phạm vi và đối chứng

- Top raw `r4_soc`, 3 cổng `clk/sys_rst_n/irq_gemm`, TK64, A_ONLY=RETAIN_A=DMA_E1=1, bốn Dot4 thực sự được Yosys elaboration trước khi flatten. W32off/on từ D đúng SHA `af0b6653…e41f`; W23off/on từ bản ghép `73fb3c65…73c8`. D cùng một scaffold ở cả bốn. So trong cùng width chỉ đổi tham số `SAMEGROUP_AB=0/1` trên một chỗ khởi tạo; so trong cùng mode chỉ đổi file core. Bản A nguyên không có D, dùng làm **mốc tổng hợp riêng**, không tính vào 2×2.
- Cả bốn được synth mới và đọc lại output với cùng `mapping.ys` (sha `e8196098…40d9`), Yosys 0.71+245/slang/ABC 1.01, một lượt mỗi arm, chạy tuần tự. 35+38 hash nguồn, hai launcher và hai ELF được xác nhận. W32off/on sinh lại đúng byte netlist và đồ thị JSON D0/D1 lần trước. A lấy từ chứng cứ raw-SoC cùng recipe đã chốt, không tái chạy trong lượt này. Kiểm check-assert, SCC trước ABC và macro ABI, không phải LEC.
- Standard-cell: 9T Liberty SS 1,62 V/125 °C; SRAM blackbox khi synth. Một SRAM22 512 B + tám OpenRAM 2 KiB (tổng 16 KiB hệ thống), 1.063 tín hiệu macro gồm 17 clock, cùng pinmap và macro footprint LEF **2.369.795,395200 µm²**. Hai view timing có sẵn SRAM22 SS 1,60 V/100 °C và OpenRAM TT 1,80 V/25 °C chỉ được kiểm hash, không chạy timing và không coi là cùng corner. Area bên dưới là **tổng Liberty của standard-cell, không gồm macro, không phải diện tích die**. ABC `-D12000` là target của recipe, không phải đạt 12 ns.

## Số đo

| Cấu hình | Area std-cell (µm²) | Std-cell | FF |
|---|---:|---:|---:|
| W32off | 800.400,199 | 55.573 | 7.316 |
| W32on | 807.351,706 | 56.211 | 7.317 |
| W23off | 738.903,178 | 52.244 | 6.650 |
| W23on | 741.448,672 | 52.715 | 6.651 |
| A nguyên (mốc riêng) | 798.913,610 | 55.284 | 7.316 |

| Cặp/lượng thay đổi | Δ area (µm²) | Δ area % | Mẫu số area (µm²) | Δ FF / số FF đối chứng |
|---|---:|---:|---:|---:|
| Bật D ở R23 | +2.545,494 | +0,344496% | W23off = 738.903,178 | +1 / 6.650 |
| Bật D ở R32 | +6.951,507 | +0,868504% | W32off = 800.400,199 | +1 / 7.316 |
| Đổi sang R23-shared, D tắt | −61.497,021 | −7,683284% | W32off = 800.400,199 | −666 / 7.316 |
| Đổi sang R23-shared, D bật | −65.903,034 | −8,162866% | W32on = 807.351,706 | −666 / 7.317 |
| W23on so với A nguyên (gộp hai thay đổi) | −57.464,938 | −7,192885% | A = 798.913,610 | −665 / 7.316 |

**Tương tác cộng được đo** = (W23on − W23off) − (W32on − W32off) = **−4.406,013 µm², +0 FF**. Chuẩn hóa cùng một mẫu số W32off là −0,550476% area. Đây là khác biệt của hai hiệu tuyệt đối (cũng bằng chênh lệch tác động R23 giữa on/off), không lấy hai % có mẫu số khác nhau để trừ nhau. Ảnh hưởng do cùng một flow tổng hợp/ánh xạ, không đủ để kết luận tương tác vật lý, timing hoặc tối ưu trên mọi cấu hình.

## Tái lập

Cần baseline/sources đã ghim, thư mục gói chức năng đã dựng `composed/` và chứa `pin-evidence.json`, `raw/evidence.json`, archive chức năng R2, cùng thư mục `mapped/` của phép thử A/D0/D1 cũ có `evidence.json`. Cần các view TECH/SRAM đúng manifest và bản OSS CAD Suite đúng phiên bản. Lệnh chỉ tổng hợp và kiểm lại graph/Liberty, không chạy STA. Không chứa macro/PDK, netlist, binary hoặc raw log.

```sh
sha256sum -c SHA256SUMS
python3 -B map.py "$REPO" "$TECH" "$SRAM_VIEWS" "$FUNCTIONAL_DIR" "$PRIOR_MAP" _unused --audit-only
python3 -B map.py "$REPO" "$TECH" "$SRAM_VIEWS" "$FUNCTIONAL_DIR" "$PRIOR_MAP" mapped
python3 -B verify.py mapped
```

So các hash netlist/cell inventory và giá trị tổng hợp trong `evidence.json`; hash log có thể đổi cùng runtime/đường chạy. Không dùng số cũ khi recipe/source khác. Kết quả này không đưa RTL vào nhánh phát hành, không suy PPA/clock closure, không chốt lựa chọn vật lý.
