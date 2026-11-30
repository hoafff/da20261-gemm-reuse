# Bằng chứng của bản RTL tách mô-đun

Từ gốc repo, chạy `make audit` để kiểm SHA-256 của bảy tệp Sky130 từ APB_SPI, các hình tham chiếu và gói `standalone/`, rồi tính lại oracle OCR trên máy reviewer. Lệnh này dùng Python, awk, gzip và sha256sum. Để thực thi lại thiết kế trên Verilator, dùng `make ocr-smoke` cho 32 ảnh đầu hoặc `make ocr-full` cho bốn cỡ lô trên toàn bộ tập kiểm tra.

| Phép kiểm | Kết quả ngày 30/11/2026 | Dữ liệu để đối chiếu |
| --- | --- | --- |
| Nguồn và SDK | 31 tệp tham chiếu r4.5, 23 blob MCU, 33 tệp RTL trong filelist. Áp lại bốn patch offline cho kết quả khớp toàn bộ `front-end/rtl/mcu/`. SDK đóng gói chạy được sau khi giải nén sang vị trí khác. | [Kiểm nguồn](standalone/source-check.log) · [Hash từng file MCU dựng lại](standalone/mcu-rebuild.json) · [Test SDK](standalone/sdk/sdk-tests.log) |
| MCU và GEMM | Polling rồi IRQ cùng trả `23, −13, 3, 6`. Hai job hoàn tất trong lần chạy mẫu, 1 IRQ và 8 word DMA ghi. | [Log mailbox và counter](standalone/sdk/rtl.log) · [vPlan MCU](../report/vplan/mcu.md) |
| DV từng khối | Đủ 10/10 ca. Macro qua 16 byte mask và 260 vector Dot4. Fabric quan sát 20 xung đột fetch/ghi. Mỗi cấu hình native core chạy 32 job và 17 ca tiêm lỗi. | [Tổng hợp 10 ca](standalone/blocks/summary.json) · [Log từng testbench](standalone/blocks) |
| Formal issuer E2 | ABC PDR chứng minh 18 thuộc tính. SMTBMC/Yices đạt 4/4 cover trong giới hạn 10 bước. Harness cố định M=N=32, K=128, vùng A/B/C, clock và reset khởi đầu. Các tín hiệu đối tác được phép thay đổi. | [Harness](../front-end/formal/issuer_e2.sv) · [Prove](standalone/formal/prove/logfile.txt) · [Cover và witness](standalone/formal/cover) |
| Lint ba profile | Verilator hoàn tất với `-Wall -Wno-fatal`. Mỗi profile ghi 123 cảnh báo, gồm 6 `WIDTHEXPAND` ở FIFO và 1 `SYNCASYNCNET` liên quan reset. Build testbench có thêm cảnh báo `MULTIDRIVEN` ở các điểm tiêm lỗi. | [Ba log lint](standalone/lint) · [Provenance của block DV](standalone/blocks/provenance.json) |
| Tổng hợp cấu trúc | Cả ba profile có SRAM toán hạng 128×32 1RW, RAM hệ thống 4096×32 1RW+1R và 4 instance Dot4. Tên chân, chiều và độ rộng từng wrapper khớp manifest. Ca sửa riêng địa chỉ P0 của manifest từ 12 xuống 11 bit đã bị bộ kiểm từ chối. | [Manifest macro](../back-end/macros/manifest.json) · [Ba báo cáo và RTLIL JSON nén](standalone/syn) · [Log ca âm](standalone/syn/negative-pin.log) |
| OCR cấp SoC | 6 mode × 4 cỡ lô, mỗi cấu hình chạy đủ 1.797 ảnh. Tất cả đạt 1.733/1.797 nhãn đúng. Năm đầu ra trung gian/cuối, chu kỳ từng giai đoạn và lượng DMA đọc/ghi khớp kiểm tra. | [24 dòng đo của bản tách module](standalone/ocr/cycles.csv) · [Đối chiếu sau khi chuyển thư mục](relocation-check.json) · [So với r4.5](standalone/compare-ocr.log) · [Dữ liệu từng lô](standalone/ocr) |

`make sky130-dot4` tái lập phép mapping riêng của `r4_dot4` tại TT và mô phỏng chức năng zero-delay. Đọc `stage`, `corner`, `cell_types` và `testbench_marker` trong [kết quả của block](sky130-dot4/summary.json).

## Cách đọc phép đo OCR

M=1, 2, 3, 32 lần lượt cho 1.797, 899, 599 và 57 lô ở mỗi mode. Hai lô đuôi có 1 ảnh khi M=2 và 5 ảnh khi M=32. Ma trận đo gồm 20.112 lần chạy lô. Runner còn chạy 24 singleton và 4 ca đảo một bit của trọng số FC1 để kiểm oracle. Các ca bổ sung được lưu riêng khỏi tổng chu kỳ.

Trong mỗi thư mục `m*`, `logs.jsonl.gz` chứa log Verilator và `runs.jsonl.gz` chứa bản ghi theo lô và mode. Khi đóng gói, công cụ đọc dump của từng mode, so SHA-256 rồi lưu một bản byte chung cho mỗi lô đã đo. Khi audit, công cụ dựng lại ảnh RAM và tính độc lập năm vùng feature, FC1, activation, FC2 và nhãn từ đặc trưng UCI cùng model. Bản dump khi đảo bit trọng số nằm trong `negative-stages.bin.gz`. [Công cụ đóng gói](../tools/archive_ocr.py) · [Oracle và kiểm log](../tools/audit_evidence.py)

Ví dụ ở M=32, giữ A làm số word A của cả tập giảm từ 115.008 xuống 28.752 ở FC1 và từ 28.752 xuống 14.376 ở FC2. Số word B/C giữ nguyên. Tổng chu kỳ từ bitmap trong RAM tới nhãn trong RAM giảm từ 5.458.606 xuống 4.752.207 so với Reload. Boot, truyền ngoại vi và chờ gom lô nằm ngoài khoảng đo. [Counter của cả sáu mode](standalone/ocr/m32/summary.json)

## Phiên bản và giới hạn

Nền DA20261 được khóa tại `c6c55c1`. Các clone sạch của repo độc lập dùng `b57bb25` cho block DV và lint, `945b95e` cho OCR và SDK, `ea7683d` cho formal, `eeff924` cho bộ kiểm chân và cạnh clock trong Yosys. Cây RTL và các testbench HDL giống từng byte giữa những revision này. Manifest OCR ghi SHA-256 firmware ELF, model, dữ liệu, filelist cùng phiên bản compiler và simulator. Các lệnh của cây hiện hành nằm trong báo cáo. [Báo cáo](../report/README.md) · [Commit và lệnh gốc](standalone/provenance.json) · [Manifest build OCR](standalone/ocr/build.json) · [Phiên bản công cụ EDA](standalone/tools.txt)

Trong các bản log và manifest dạng văn bản, `${SOURCE_REPO}` chỉ thư mục repo lúc đo, `${OSS_CAD_SUITE}` chỉ thư mục cài bộ EDA và `${EDA_LAUNCHER}` chỉ chương trình khởi chạy bộ công cụ. Bản công bố thay ba đường dẫn cá nhân này bằng ký hiệu để người đọc dùng đường dẫn trên máy mình. Hai danh sách SHA-256 kiểm tra các tệp đang phát hành. Muốn kiểm lại byte gốc trước khi thay đường dẫn, dùng cùng tệp tại commit `15d0e4a`. [Checksum gói](standalone/SHA256SUMS) · [Checksum block DV](standalone/blocks/SHA256SUMS)

Trong một clone thử nghiệm, bỏ nhánh giữ `req` khi DMA bị stall làm assertion thất bại ở bước 2. Task prove dùng `-flatten` để SBY xuất được phản ví dụ VCD. Trong hai bản sao của gói OCR, checker cũng phát hiện khi tăng sai một word đọc A trong cả log lẫn record và khi lật một bit ở dump FC1 của đối chứng âm. [Hai waveform và cách tái lập bản tiêm lỗi](../front-end/waveforms/README.md) · [Hai phép thử độ nhạy của audit OCR](standalone/ocr-audit-negative.json)

Các phép kiểm trong `standalone/` dừng ở RTL và RTLIL trước mapping. Mốc 12 ns là mục tiêu SDC. STA toàn SoC, hardening hai SRAM, DFT, P&R và signoff còn mở. [Bộ view Sky130](../back-end/tech/sky130/README.md) · [Hồ sơ layout](../back-end/layout/README.md)

## Đối chiếu compiler cho OCR

Với Verilator 5.055 và cùng 1.797 ảnh ở M=32, Clang/LLD 23.1.4 (`-Os`) cho **4.752.207 chu kỳ** ở Retain. Debian Clang/LLD 19.1.7 (`-Oz`) cho **5.103.883 chu kỳ**. Ở bản 19.1.7, sáu mode đều qua phép kiểm chức năng và nhận đúng 1.733 ảnh. Lệnh so `--exact-reference` từ chối bản này khi đối chiếu với ELF và chu kỳ đã khóa. [Bộ so sánh](../tools/compare_ocr.py) · [Tham chiếu M=32](reference/m32.json)

Ở Clang/LLD 19.1.7, `-Os` đặt `__bss_end` tại `0x0B30`, vượt trần `0x0B00` dành cho firmware trước 512 byte stack user. Với `-Oz`, `__bss_end=0x0A80`, firmware nhị phân dài 2.608 byte và SHA-256 của ELF là `cb65cc7a4f0c6c123d5b8b6c42e446f2d2c48f0ac21951d242c4fa874bb708e0`. Để tái lập, đặt Clang/LLD 19.1.7 trên `PATH` và chạy `make ocr-functional OCR_OPT=-Oz BATCHES=32` từ gốc repo. [Linker script](../software/sdk/bsp/ram.ld) · [Lệnh biên dịch](../software/apps/optdigits_mlp/build.py)
