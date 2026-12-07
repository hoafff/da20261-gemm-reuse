# DA20261 · Tái sử dụng toán hạng A trong SoC GEMM INT8

**Tác giả đồ án** · **hoaf** · [GitHub @hoafff](https://github.com/hoafff)

SoC gồm MCU RISC-V, DMA và bộ tăng tốc nhân ma trận INT8, tích lũy INT32. Firmware nhận từng ô chữ số 32×32 trong RAM, trích 64 đặc trưng và chạy hai lớp dense. Thiết kế dùng 16 KiB RAM hệ thống và 512 B SRAM toán hạng trong IP. [Đặc tả và ba profile](SPEC.md)

**Kết quả trên RTL.** Với lô tối đa 32 ảnh, giữ A qua các panel cột giảm 12,94% tổng chu kỳ ứng dụng so với nạp lại A trên cùng cấu hình TK64/E1. Với lô đơn, CPU Dot4 dùng trọng số xếp sẵn nhanh nhất trong sáu đường đã đo. [Báo cáo cho đối tác, số đo và cách kiểm nhanh](report/README.md)

**Mốc nghiệm thu** là layout sau route và STA toàn `r4_soc` với A1-Compact tại **SS, 1,62 V, 125 °C, chu kỳ 12 ns**. Cấu hình đích dùng một SRAM toán hạng 512 B và tám bank 2 KiB. Repo đã có Liberty standard-cell 9T đúng SS. Hai master SRAM còn thiếu Liberty ở đúng PVT này. [Tiêu chí IC-PHY-01](SPEC.md#nghiệm-thu-vật-lý-toàn-soc) · [Trạng thái view SRAM](back-end/macros/README.md)

Đã xuất và đọc lại DEF detailed route toàn SoC có đủ chín macro. Sau một lượt sửa, router còn 160.755 vi phạm. Setup giữa thanh ghi ở global route của bản này là −73,17 ns theo RC ước tính. [DEF, phép kiểm hình học và tình trạng nghiệm thu](evidence/compact/layout/route-trial/README.md)

A1-Compact đã có filelist riêng. Chạy `make compact-regression RUN=build/compact-01` trên thư mục kết quả mới để kiểm hai model SRAM, DMA, native core, firmware polling/IRQ, đủ 1.797 ảnh Optdigits, formal địa chỉ và mapping logic 9T SS. Netlist đọc lại nằm ở `build/compact-01/compact/syn/r4_soc.v`. [Filelist Compact](front-end/rtl/compact.f) · [Bằng chứng tích hợp](evidence/compact/README.md)

![Cây instance của r4_soc, bốn lane Dot4 và hai bộ nhớ](front-end/diagrams/soc-hierarchy.svg)

## Đọc theo công việc

| Muốn kiểm tra | Điểm vào |
| --- | --- |
| Theo đường đi của một job | [Sơ đồ và tín hiệu](front-end/diagrams/README.md) · [Bản đồ RTL](front-end/rtl/README.md) · [Filelist](front-end/rtl/soc.f) |
| Đối chiếu kết quả kiểm chứng | [vPlan](report/verification-plan.md) · [Bằng chứng đã lưu](evidence/README.md) · [Waveform issuer E2](front-end/waveforms/README.md) |
| Chạy firmware hoặc thay workload | [SDK bare-metal](software/sdk/README.md) · [Optdigits, model và memory map](software/apps/optdigits_mlp/README.md) |
| Đánh giá tích hợp vật lý | [Hợp đồng SRAM](back-end/macros/README.md) · [Synthesis](back-end/syn/README.md) · [Bộ view Sky130 trong repo](back-end/tech/sky130/README.md) · [Layout](back-end/layout/README.md) |
| Truy nguồn hoặc góp ý | [Nguồn r4.5 và MCU](reference/README.md) · [Quy trình đóng góp](CONTRIBUTING.md) · [Sổ review](report/reviews/README.md) |

Hội đồng có thể đọc đặc tả, kế hoạch kiểm chứng, nguồn MCU và kết quả đo ngay trong repo này. Hai kho lịch sử `hoafff/DA20261` và `hoafff/MCU-Ngo-Binh-16KiB` ở chế độ riêng tư. Nếu cần đối chiếu một tệp hoặc commit trong hai kho đó, hãy liên hệ hoaf. [SPEC r4.5](reference/r4.5/SPEC.md) · [vPlan r4.5](reference/r4.5/verification-plan.md) · [Nguồn MCU đã khóa](vendor/mcu-8355/README.md) · [Kết quả đã đo](evidence/README.md) · [Yêu cầu quyền truy cập](https://github.com/hoafff/da20261-gemm-reuse/issues)

hoaf bảo lưu quyền đối với phần đồ án mình sở hữu và chưa cấp giấy phép mã nguồn mở cho phần này. MCU, bảy view Sky130 và dữ liệu UCI có hồ sơ quyền riêng. [Thông báo quyền của dự án](LICENSE)

## Chạy từ gốc repo

```sh
make check audit    # Kiểm nguồn, 7 view Sky130, gói evidence và oracle OCR
make ocr-smoke      # Boot MCU trên Verilator, chạy 32 ảnh đầu qua cả sáu mode
```

Phần kiểm offline dùng GNU Make, Python ≥3.10, awk, gzip và sha256sum. Để build OCR cần thêm Git, trình biên dịch C++, Verilator, Clang/LLD cho RISC-V, llvm-objcopy và llvm-nm. Các lệnh EDA dùng `tools/eda` với `EDA_LAUNCHER`, `ic-eda` hoặc công cụ trên `PATH`. Trọng số và tập UCI đã có trong repo. [Phiên bản của lần đo](evidence/standalone/tools.txt) · [Manifest build OCR](evidence/standalone/ocr/build.json)

`make regression` chạy kiểm nguồn và evidence, lint, 10 ca block DV, formal E2, tổng hợp ba profile, mapping Dot4 ở Sky130 TT, unit test và smoke test SDK, kiểm tra công cụ OCR và chạy toàn bộ tập Optdigits. Truyền `RUN` là thư mục mới cho mỗi lần chạy. `JOBS` giới hạn số profile biên dịch song song (tối đa ba), còn `WORKERS` giới hạn số mô phỏng OCR chạy song song. [Các target](Makefile) · [Kế hoạch kiểm chứng](report/verification-plan.md)

| Mục đích | Lệnh từ gốc repo | Cách đọc kết quả |
| --- | --- | --- |
| Tái lập các số trong báo cáo với bộ công cụ đã ghi | `make ocr-full JOBS=4` | Ở M = 1, 2, 3, 32, mỗi dòng `MATCH` xác nhận hash ELF, số đo chu kỳ và kết quả của mode khớp bản tham chiếu. |
| Kiểm chức năng với Clang/LLD 19.1.7 hoặc cỡ lô tự chọn | `make ocr-functional OCR_OPT=-Oz BATCHES=32` | `FUNCTIONAL PASS` xác nhận năm vùng đầu ra, nhãn, lưu lượng DMA và các bộ đếm từ log của lần chạy. Có thể chọn M từ 1 đến 32, chẳng hạn `BATCHES="4 8"`. |

Cả hai lệnh đều chạy đủ 1.797 ảnh cho mỗi cỡ lô và cả sáu đường thực thi. Đặt phiên bản `clang` và `ld.lld` cần dùng trên `PATH`. Bản tham chiếu dùng Clang/LLD 23.1.4 với `-Os`. Với Clang/LLD 19.1.7, `-Oz` cho firmware vừa vùng nhớ và qua cả sáu mode ở M=32. Dùng `make help` để đối chiếu lại một thư mục kết quả đã có. [Đối chiếu hai toolchain](evidence/README.md#đối-chiếu-compiler-cho-ocr) · [Kết quả và giới hạn nghiên cứu](report/README.md)
