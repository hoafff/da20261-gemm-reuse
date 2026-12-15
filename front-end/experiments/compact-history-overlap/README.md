# Compact: overlap A/B theo nhóm K4, chỉ khi chọn

**Không phải đường build mặc định.** Đây là cấu hình Compact có lựa chọn tường minh, dùng bộ lập lịch FF lịch sử D với accumulator signed32. Không lấy bản ghép R23. Không chọn trong `main` hoặc bởi SDK, Make, filelist gốc, hay tùy chọn môi trường. Đọc [hợp đồng](SPEC.md) và [kế hoạch kiểm riêng](VPLAN.md) trước khi dùng.

**Câu hỏi review:** Khi P0 đang phục vụ DMA/CPU hoặc khi B tới trước A, có đường nào cấp tác vụ Dot4 sớm, dùng nhầm nhóm, đọc song song cổng SRAM 1RW, hoặc xuất gói C thay đổi khi bị chặn không? Cặp mặc định/opt-in và điều kiện dừng ở [kế hoạch kiểm](VPLAN.md), tách khỏi [sổ phản biện](../../../report/reviews/README.md).

## Tạo danh sách nguồn riêng

Từ gốc repo:

```sh
python3 -B front-end/experiments/compact-history-overlap/stage.py \
    --profile compact-history-overlap --top raw --out /tmp/compact-history-raw
python3 -B front-end/experiments/compact-history-overlap/stage.py \
    --profile compact-history-overlap --top standalone --out /tmp/compact-history-pins
```

Chọn thư mục mới ngoài repo, cha thư mục đã tồn tại, đường dẫn không có khoảng trắng hoặc ký tự đặc biệt của filelist. Chi tiết nguồn/hash, top, bộ tham số cố định, filelist và cờ model mô phỏng được ghi ở `profile.json`. Nếu không có manifest hợp lệ, không dùng output. Không đặt RTL tạo ra trong `front-end/rtl`.

- `raw`: top riêng `r4_soc_history_overlap` có ba pin số như raw SoC gốc, cố định A_ONLY=RETAIN_A=DMA_E1=1. Không có tham số profile ở biên top để đổi thành Base/serial. Raw cần đường nạp riêng của người tích hợp; không có boot loader.
- `standalone`: dùng top `r4_standalone` và giao tiếp nạp/chạy/kết quả đã có, giữ bộ ba tham số cố định. Chỉ biên dịch filelist riêng đã ghi, không dùng kèm filelist gốc. Đầu vào UART/CDC, pad ring và thiết kế vật lý vẫn ngoài phạm vi.

Khi gọi EDA, cwd là `front-end`. Ví dụ kiểm top raw bằng Verilator và hai model SRAM:

```sh
cd front-end
../tools/eda verilator --lint-only --assert -Wno-fatal \
    --top-module r4_soc_history_overlap standalone/sim/vendor_fix.vlt -DR4_MACRO_SIM \
    -f /tmp/compact-history-raw/compact-history-overlap.f \
    ../vendor/sky130-sram/sram22/sram22_128x32m4w8.v \
    ../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v
```

Hai [patch bộ lập lịch](../../../research/compact-samegroup-ab-pilot/candidate.patch) và [patch FF lịch sử](../../../research/compact-samegroup-ab-history/history.patch) đã được lưu độc lập. Công cụ tái tạo theo byte đã khóa; khi nguồn cha đổi, phải rà lại thay vì tự ghép gần đúng. Chưa khẳng định timing 12 ns, layout, FPGA, DFT, GLS/LEC hay tape-out.
