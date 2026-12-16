# Tái lập directed và proof A0

Gói chỉ chứa source nghiên cứu được viết cho thí nghiệm, fixture generator, testbench, tài liệu và số liệu tổng hợp. Không đóng gói writer, Mini U hoặc reducer: dùng đúng nguồn dự án đã công bố theo các pin sau.

- `WRITER`: lấy `front-end/rtl/gemm/dma/writer/r4_writer.sv` từ [9796bb2 đã pin](https://github.com/hoafff/da20261-gemm-reuse/blob/9796bb2eccb4771c404ca6f840f8cb461d099343/front-end/rtl/gemm/dma/writer/r4_writer.sv). Git blob `3b7234f5c932faeafd3e85848a89beacca284be5`, cùng blob ở baseline 42f214b. Không thay writer mặc định khác revision.
- `MINI` và `REDUCE`: chỉ thực hiện bước staging nguồn trong [recipe right-shift tại 42f214b](https://github.com/hoafff/da20261-gemm-reuse/blob/42f214b24259cf645feb633093e2a362b86297a9/research/compact-resnet8-rawq-rshift/REPRODUCE.vi.md); lấy `serial-rshift.sv` và `rawq_reduce.sv` từ kết quả staging. Không cần chạy LEC, map, SAT hay mô phỏng của hồ sơ right-shift để chuẩn bị input A0.
- `CUT` là thư mục này; `RUN` là scratch mới ngoài mọi checkout. Dùng đường dẫn tuyệt đối và không dùng Python `-O` cho fixture và trích source.

```sh
set -eu
(cd "$CUT" && sha256sum -c SHA256SUMS)
mkdir "$RUN"
cd "$RUN"
bash "$CUT/verify.sh" "$WRITER" "$MINI" "$REDUCE"
```

Môi trường bản ghi: Icarus 14.0 devel `s20260301-1560-gfee03c0c0-dirty` và Yosys 0.71+245 `db1aa28dd`, minisat. Recipe kiểm SHA từng input, sinh lại fixture tổng hợp tại chỗ bằng `fixture.py`, xác minh cả sáu tệp địa chỉ/dữ liệu và fixture JSON, rồi trích các phương trình thật từ `a0.sv` bằng `e1-cut.py`. Numeric oracle tính hai tầng làm tròn và clipping số nguyên. Không cần dữ liệu ảnh, trọng số, mô hình SRAM, phần mềm RISC-V hay PDK để chạy. File sinh ra ở scratch không phải đầu vào tải kèm gói.

- **Fork:** SAT trên `a0_fork.sv` và `fork-proof.sv`, so fire của hai nhánh và excess ngay cả khi hết credit. Hai phép so sai phải cho model phân biệt, không tính timeout hay lỗi compile.
- **E1 seam:** cut lấy đúng các phương trình chọn offer, nợ và held/owner; môi trường symbolic cho candidate/eligibility/live/ready/callback. Hai nghĩa vụ dương: reset lấy mẫu, và một bước bảo toàn giữ bất biến no held+debt, held không đổi trừ reset, chỉ nợ cũ nhận response đủ điều kiện, không replacement trên ERR/orphan/ambiguous. Đột biến cho phép ghi đè held payload phải tạo phản ví dụ. Không proof CDC/reset ngoài miền hoặc cả A0, và không có liveness không giới hạn.
- **Directed:** bench cuối chạy một job danh định rồi các case lỗi riêng. Runner đòi đúng từng dòng kết quả và số đếm, không chỉ marker PASS. State machine thử giữ lock tới SUCCESS, fatal giữ lock, warm reset cho phép recovery theo điều kiện bench. Test xác minh trên mảng tổng hợp, không phát xung clock thực hoặc đo thời gian/timing FPGA hay ASIC.

Hồ sơ gốc giữ các lần chẩn đoán ban đầu (guard có X khi simulator không cập nhật đối số range qua hàm, thời điểm quan sát delta quanh DONE và địa chỉ A/B cũ ở test). Bản cuối chỉ sửa guard để liệt kê phụ thuộc descriptor cho Icarus; sửa testcase để kiểm đủ 91 bit held và quan sát/đặt địa chỉ đúng; thêm guard-error case đã có trong phạm vi. Không đổi các module protected hay nới VPlan. Gói công bố giữ nguyên source cuối, chuyển path runner thành đối số và kiểm nội dung bằng SHA; không chạy lại EDA trong bước đóng gói.
