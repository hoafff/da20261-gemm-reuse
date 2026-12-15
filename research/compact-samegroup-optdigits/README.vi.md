# Compact V4 · Cổng thử ứng dụng cho lịch A/B cùng nhóm K4

So cùng lõi nghiên cứu **D** với lịch chồng A/B **tắt** và **bật**. D không tải trước nhóm kế và không thêm dung lượng SRAM. Bản gốc, D tắt và D bật chạy **cùng ảnh 16 KiB và firmware Optdigits rowwise** cho mỗi ca. Cả hai phép GEMM chạy qua IP; FC2 giữ nguyên **N=10**, không ghép padding hay CPU Dot4. Dùng bốn Dot4, 512 B SRAM toán hạng 1RW, bộ nhớ hệ thống 16 KiB và A_ONLY=RETAIN_A=DMA_E1=1.

## Kết quả đã chốt trước tập thử

[Dữ liệu từng ca tắt](d_serial.json) · [bật](d_overlap.json) · [tham chiếu](reference.json) · [tổng hợp và lưu lượng DMA](summary.json) · [đề cương đã khóa trước đo](preregister.md)

| Lịch cùng 32 ảnh test đầu | Chu kỳ toàn ứng dụng, tắt → bật | FC1 theo marker | FC2 theo marker |
|---|---:|---:|---:|
| M=1, 32 lần reset | 152.252 → 145.308 (−4,56%) | 69.856 → 63.552 | 32.640 → 32.000 |
| M=32, một lần reset | 69.349 → 66.156 (−4,60%) | 15.621 → 13.068 | 4.809 → 4.169 |

Hai lịch dùng **cùng 32 ảnh**, không phải 64 mẫu độc lập. Mỗi nhánh kiểm 33 lượt boot, 66 job; tổng 99 lượt boot. Ở M=1 cả 32 cặp nhanh hơn, ở M=32 cặp duy nhất nhanh hơn. So năm tensor (đặc trưng, C1, H, C2, nhãn), cả nhãn do firmware xuất; bộ dựng gold có hai cách tính số nguyên đối chiếu. Tiền xử lý, kích hoạt, ghi nhãn, và số truy cập P0 nhận theo A/B/C đều giữ nguyên ở từng cặp. D tắt khớp bản gốc từng dòng kết quả; hai executable Verilator cũng trùng SHA-256 `095c0584f33cae0c18c241867b6b680b5102b3e9569f2118064cdda89cd5433a` (D bật `7671b7ebd9961c35de34ed332ddceacc260c585eda68e5f8789aa1582e5cde90`). Không suy tương đương hình thức.

Đo từ marker 1 đến 6 như [đối chứng ứng dụng gốc](../../evidence/compact/dispatch/README.md), với ảnh RAM nạp lúc reset trong testbench. Không tính host I/O, gom lô, chuẩn bị weight hay tần số chip. Cột `jobs` từng ca có thứ tự **lớp, launch→complete, số đọc A, số đọc B, số ghi C**; chu kỳ job không phải chu kỳ marker của lớp. Chỉ đo hai lịch cold boot trên một workload, không đánh giá accuracy hoặc tốc độ tổng quát. Đối chiếu này tắt/bật **lịch chồng A/B ở D**, không phải mức tăng riêng của FF history so với C. Không ngoại suy kết quả kết hợp với [padding FC2](../compact-fc2-padding-app/), hoặc kết luận timing, điện năng, P&R và tape-out.

## Ghim nguồn và tái lập

- [Mốc 508ccd28](https://github.com/hoafff/da20261-gemm-reuse/commit/508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb), [108 Git blob](sources.tsv). Lần đo dùng các blob lấy từ 60e312e, kiểm tất cả giống từng byte với mốc ghim. Hai SRAM chức năng lấy từ cây nguồn. Lượt build đầu dừng trước mô phỏng do lỗi chẩn đoán khai báo OpenRAM của Verilator; bản đo dùng cùng [waiver công khai, phạm vi đúng file](https://github.com/hoafff/da20261-gemm-reuse/blob/508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb/front-end/standalone/sim/vendor_fix.vlt) cho cả ba nhánh, không sửa SRAM. Verilator 5.055 devel rev v5.054-621-gdca5d296d (mod), seed 73.
- SDK không build lại: `firmware.bin` gốc đọc từ `evidence/compact/dispatch/runs.tar.gz` (Git blob `9f193422b21ae558edb71482dd16c9e7d4518396`; SHA-256 firmware `a04bd9b3c91f5dae249651929cfa3c748d2d14137e7d7443eab4b265900a71d7`). Mỗi cặp chạy đúng cùng ảnh, không cần SDK toolchain cho replay. Không phân phối firmware, model/dữ liệu, nội dung SRAM, thư viện timing hay trace thô trong gói này.
- Lõi C rồi D dựng bằng phương pháp công bố trước tại [pilot](../compact-samegroup-ab-pilot/) và [history](../compact-samegroup-ab-history/) (các script tại [f8ff14f](https://github.com/hoafff/da20261-gemm-reuse/commit/f8ff14f76c6e80967bb7600a9c15e96918c16ccb)). SHA-256 C `295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897`; D `af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f`. Gói chỉ chứa kết quả số và runner; không chứa lại RTL ứng viên hay cần kết quả timing trước.

Dùng Python ≥3.10, Git, gzip, Make/C++ và Verilator ghim. `REPO` là repo có historic Git objects và các script tạo C/D. `WORK` là thư mục mới. Không chạy vào checkout hay thư mục đã có dữ liệu. Từ thư mục gói nghiên cứu:

~~~sh
sha256sum -c SHA256SUMS
python3 -B verify.py
git -C "$REPO" show 508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb:front-end/rtl/compact/r4_core.sv > "$WORK/base.sv"
python3 -B ../compact-samegroup-ab-pilot/candidate.py "$WORK/base.sv" "$WORK/C.sv"
python3 -B ../compact-samegroup-ab-history/history.py "$WORK/C.sv" "$WORK/D.sv"
python3 -B run.py "$REPO" "$WORK/D.sv" "$WORK/replay"
python3 -B verify.py "$WORK/replay"
~~~

`--prepare-only` kiểm nguồn, công cụ, diễn lại ảnh/gold và dừng trước khi chạy; `verify.py` không có đối số chỉ kiểm các bảng số đã lưu. Bản runner bỏ phụ thuộc đường dẫn nội bộ; cổng chuẩn bị dựng trùng từng byte cả 33 cặp ảnh/gold và manifest; bộ đối chiếu số cũng khớp lần đo. 99 ca không được chạy thêm để chốt gói. Đây là bằng chứng ứng dụng có phạm vi, chưa chọn RTL phát hành.

