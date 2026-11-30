# DA20261 · Tái sử dụng toán hạng A trong SoC GEMM INT8

Repo đồ án vi mạch cho MCU RISC-V, DMA và bộ tăng tốc GEMM INT8/INT32. Bài toán ứng dụng là nhận dạng một lô ô chữ số viết tay đã phân đoạn. MCU nhận bitmap 32×32, tạo đặc trưng 8×8, điều phối hai lớp dense và ghi nhãn. Câu hỏi thiết kế là khi nào giữ A qua các panel cột có lợi trong ngân sách 512 B SRAM của IP và 16 KiB RAM của SoC. [Đặc tả](SPEC.md) · [Bản đồ RTL](rtl/README.md)

## Đường đi của dữ liệu trong r4_soc

```mermaid
flowchart LR
    cpu["MCU RISC-V"] -->|APB| ctrl["Control / CSR"]
    ctrl -->|lệnh GEMM| core["Compute · 4 lane Dot4"]
    cpu <-->|fetch và data| fabric["Fabric"]
    fabric <-->|P0 dữ liệu, P1 fetch| ram["RAM hệ thống 4096 × 32"]
    dma["DMA issuer"] <-->|P0| fabric
    reader["DMA reader"] <-->|đọc A, B| dma
    reader -->|stream A, B| core
    core <-->|1RW| operand["SRAM toán hạng 128 × 32"]
    core -->|stream C| writer["DMA writer"]
    writer -->|ghi C| dma
```

Ở profile Retain, core dùng lại A trong SRAM toán hạng khi chuyển sang panel cột tiếp theo. Cặp Reload/Retain dùng cùng TK64 và DMA E1, nên có thể kiểm tác động riêng của thay đổi này bằng số word DMA đọc và số chu kỳ toàn ứng dụng.

## Bắt đầu theo vai trò

| Việc cần làm | Tệp vào việc |
| --- | --- |
| Đọc kiến trúc, biên khối, ABI và chọn profile | [SPEC](SPEC.md), [filelist synth/sim](rtl/soc.f), [khóa r4.5](UPSTREAM.lock) |
| Thiết kế RTL và chuẩn bị harden macro | [Cây instance](rtl/README.md), [hai wrapper SRAM](rtl/macros), [manifest macro](layout/macros/manifest.json) |
| Viết firmware hoặc đổi workload | [SDK bare-metal](sdk/README.md), [Optdigits, model và memory map](apps/optdigits_mlp/README.md) |
| Làm DV | [vPlan](docs/verification-plan.md), [tích hợp MCU](docs/vplan/mcu.md), [TB, environment, sequences, tests](docs/vplan/testpoints.md), [formal issuer](formal/issuer_e2.sby) |
| Làm synthesis, timing, physical implementation | [Synthesis](syn/README.md), [SDC](constraints/README.md), [STA](sta/README.md), [layout, DFT và signoff](layout/README.md) |
| Thẩm định phép đo hoặc thảo luận | [Kết quả lần chạy](evidence/README.md), [hướng dẫn đóng góp](CONTRIBUTING.md), [sổ review](docs/reviews/README.md), [AGENTS](AGENTS.md) |

## Chạy từ bản clone

Cần Python ≥3.10, GNU Make/C++, Git, gzip, Clang/LLD và llvm-objcopy/llvm-nm cho RISC-V. Lần bàn giao dùng Verilator 5.055 và Clang/LLD 23.1.4. Lint, mô phỏng, formal và Yosys chạy qua `tools/eda`, tự tìm `ic-eda` hoặc dùng công cụ từ PATH. Có thể dùng `EDA_LAUNCHER=/đường/dẫn/launcher`. File UCI và trọng số đã nằm trong repo. NumPy chỉ dùng cho huấn luyện lại.

```sh
make audit
make sdk-smoke
make ocr-smoke
make ocr-full
make blocks
make formal
make syn
```

`make regression` chạy các nhóm trên và lint ba profile. Mỗi lần chạy dùng thư mục build mới. Để lưu bộ kết quả cùng một chỗ, truyền `RUN=/đường/dẫn/mới` cho một lần gọi Make. Các lệnh OCR so mọi mẫu bằng oracle và xuất số liệu cho sáu mode. Khi chỉ cần tái lập hai cỡ lô, dùng `make ocr-full BATCHES="2 32"`. [Luồng benchmark](apps/optdigits_mlp/README.md) · [Ma trận 24 cấu hình](evidence/standalone/ocr/cycles.csv)

## Kết quả trên tập UCI writer-independent

Tổng chu kỳ từ trước tiền xử lý bitmap đến sau ghi nhãn trên 1.797 ảnh. M là số ảnh tối đa mỗi lô. Cả sáu đường dùng cùng một ELF và nhận đúng 1.733/1.797 ảnh (96,44%). Dot4 xếp sẵn có sẵn bản chuyển vị trong RAM trước marker. CPU Dot4 xếp lúc chạy tính cả thời gian tạo bản chuyển vị.

| M tối đa | CPU scalar | CPU Dot4 xếp sẵn | CPU Dot4 xếp lúc chạy | IP Base | IP Reload | IP Retain |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 67.813.334 | 12.142.274 | 38.108.924 | 15.673.379 | 13.905.131 | 13.186.331 |
| 2 | 67.578.058 | 9.791.310 | 22.781.860 | 9.927.077 | 9.031.685 | 8.313.783 |
| 3 | 67.499.458 | 10.403.976 | 19.059.526 | 8.204.448 | 7.608.443 | 6.899.227 |
| 32 | 67.357.454 | 9.518.542 | 10.342.192 | 5.680.744 | 5.458.606 | 4.752.207 |

Ở M=1 CPU Dot4 xếp sẵn nhanh nhất. Ở M=2 Retain đã vượt đường CPU này 1,178× và ở M=32 là 2,003×. Khi cố định TK64/E1 ở M=32, việc giữ A giảm 12,94% tổng chu kỳ so với Reload. Boot và truyền ảnh từ host nằm ngoài cửa sổ. [CSV có đủ 5 giai đoạn](evidence/standalone/ocr/cycles.csv)

## Trạng thái vật lý

Yosys kiểm được biên hai RAM và bốn Dot4 ở cả ba cấu hình. Hai SRAM hiện ở dạng RTL hành vi, compute tile ở dạng RTL tổng hợp được. Mốc 12 ns trong SDC là mục tiêu. STA theo PVT, hardening, GDS/LEF và DRC/LVS cần PDK cùng thư viện thực của lab. [Điều kiện bàn giao macro](layout/macros/README.md)
