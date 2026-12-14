# SDK bare-metal DA20261 r4.5

SDK biên dịch ứng dụng C cho RV32IC/Zicsr, ABI ILP32, rồi chạy firmware trên RTL của MCU và bộ tăng tốc GEMM ở profile Base. Trên Linux cần Python ≥3.10, Clang có target RISC-V, LLD, llvm-objcopy, GNU Make, trình biên dịch C++ và Verilator. SDK tìm `verilator` hoặc `ic-eda` trong `PATH`. Có thể chỉ định launcher bằng `EDA_LAUNCHER`.

## Chạy từ gốc checkout

```sh
python3 -B software/sdk/da20261.py run software/sdk/examples/gemm/main.c
python3 -B software/sdk/da20261.py build software/sdk/examples/gemm/main.c
python3 -B -m unittest discover -v -s software/sdk/tests
```

CLI lấy BSP từ `software/sdk/bsp/`, đọc filelist `front-end/rtl/soc.f` và testbench `front-end/dv/tb/tb_sdk.sv`. Các mục `rtl/...` và `+incdir+` trong filelist tính từ `front-end/`. Khi gọi CLI từ thư mục khác, đường dẫn ứng dụng, `--out`, `--cache` và `-o` tính từ thư mục gọi lệnh.

## Xuất và chạy kit offline

Từ gốc checkout, tạo archive rồi giải nén vào một thư mục riêng. Kit chứa mã SDK, BSP, ứng dụng mẫu, tests, toàn bộ RTL trong filelist, header Verilog và testbench SDK. Với toolchain đã cài, có thể mang archive sang máy Linux khác để build và chạy offline.

```sh
python3 -B software/sdk/da20261.py pack -o /tmp/da20261-sdk-r4.5.tar.gz
kit_dir=$(mktemp -d "/tmp/DA20261 SDK.XXXXXX")
tar -xzf /tmp/da20261-sdk-r4.5.tar.gz -C "$kit_dir"
cd "$kit_dir/da20261-sdk-r4.5"
sha256sum -c SHA256SUMS
python3 -B sdk/da20261.py run sdk/examples/gemm/main.c
python3 -B -m unittest discover -v -s sdk/tests
```

Trong kit, `sdk/`, `rtl/` và `dv/` nằm cùng cấp. Filelist `rtl/soc.f` giữ nguyên từng byte từ checkout. Có thể chạy `python3 -B sdk/da20261.py pack -o /tmp/repacked.tar.gz` từ gốc kit. Với cùng bộ nguồn và công cụ đóng gói, hai archive giống nhau từng byte.

## Giá trị trả về và log

Mẫu GEMM nhân ma trận signed INT8, đợi bằng polling ở lượt đầu và IRQ ở lượt sau. Mỗi lượt in bốn dòng `SDK_VALUE` lần lượt mang giá trị `23, -13, 3, 6`. Dòng `SDK_EXIT` của mẫu có `code=0`, hai start, hai complete, một IRQ và tám word DMA ghi.

| Kết quả của `run` | Mã thoát CLI | Trong `manifest.json` |
| --- | ---: | --- |
| `main()` trả 0 | 0 | `status=ok`, `exit.code=0` |
| `main()` trả giá trị khác 0 | 1 | `status=application_failed`, `exit.code` giữ nguyên giá trị signed 32-bit |
| Lỗi build, trap hoặc timeout | 1 | `status=failed`, trường `error` ghi nguyên nhân |

`build` và `run` in đường dẫn `Output` của lần chạy. Thư mục này chứa manifest, `build.log`, ELF và ảnh RAM 16 KiB sau khi build thành công. `run` ghi thêm `rtl.log` khi thực thi mô phỏng. Dùng `--out DIR` để chọn thư mục mẹ, `run --cache DIR` để dùng cache Verilator riêng và `--max-cycles N` để đặt giới hạn chu kỳ sau reset.

BSP kiểm tra giới hạn firmware và stack khi link. Hàm `da20261_put_i32` ghi một word signed ra mailbox. Kiểu descriptor, mã kết quả GEMM và giao diện polling/IRQ nằm trong hai header. [API ứng dụng](include/da20261.h) · [Driver GEMM](bsp/gemm.h)

Khi `gemm_run` trả `GEMM_FATAL` trên Compact, lấy CODE, ADDR, INFO, PANELS và pending từ `gemm_event`. Các vùng A/B/C của job còn khóa với MCU trong HALT ngay cả sau khi W1C đã xóa pending. Trong ca 9×9 đã đo, cùng giá trị PANELS và cùng lỗi metadata đi với 64 hoặc 65 word C đã đổi. Firmware phục hồi trong thí nghiệm lưu chẩn đoán ra RAM ngoài các vùng toán hạng trước khi reset, rồi đọc C trên lần boot tiếp theo. [Ví dụ đã kiểm và dữ liệu từng lần boot](../../evidence/compact/preflight/writer-drain/panels/README.md)

Firmware chạy trên `r4_soc` A1-Compact dùng ABI TK64. Từ gốc repo, `python3 software/sdk/da20261.py build --research-abi front-end/dv/sequences/compact_jobs.c --out build/fw` tạo ELF, ảnh RAM và manifest. `make compact-blocks RUN=build/compact-fw-test` boot ảnh kiểm chứng bằng model của chín instance SRAM. [Chương trình đối chiếu từng phần tử C](../../front-end/dv/sequences/compact_jobs.c)
