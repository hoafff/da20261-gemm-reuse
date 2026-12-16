# Tái lập mô hình C32 + Q8

Mô hình Python ngoại tuyến, không chạy EDA hoặc ghi Git. Nguồn và mẫu đã đo là [Qpack tại aa050a05d23ac3fc078a81e7193065c98caa18ef](https://github.com/hoafff/da20261-gemm-reuse/tree/aa050a05d23ac3fc078a81e7193065c98caa18ef/research/compact-resnet8-qpack). Giữ `QPACK_CUT` trỏ tới thư mục công bố đó và `QPACK_RUN` trỏ tới thư mục dữ liệu lần đo/tái lập, chứa `packed/M16-D1.{hex,log}`. `BASE` là thư mục oracle Conv0 gốc, chứa `work/chelsea-cpp.i8`; xem recipe Qpack để lấy đúng ảnh Chelsea, trọng số và tham chiếu C++ đã ghim quyền sử dụng. Không phân phối các payload này. Dùng log nền đã có; không cần chạy boot lại để thực hiện mô hình này. Nếu không có log từ phép đo Qpack, mô hình không xác nhận được calibration.

```bash
set -euo pipefail
export BASE QPACK_RUN QPACK_CUT
(cd "$CUT"; sha256sum -c SHA256SUMS)
python3 -B "$CUT/normalize.py" | cmp - "$CUT/results.json"
python3 -B "$CUT/fault_scope.py"
```

`CUT` chỉ đến gói này, dùng đường dẫn tuyệt đối. `model_portable_v1.py` chỉ thích nghi chỗ lấy input và pin từ bản nguyên gốc `model_v1.py` SHA `e5a4bcb9e02fdc79ed2d86eb1e6f6297068f63c0f82a1e1a2ba2f6f7b0600dee`. Không sửa quy tắc timing/credit hoặc kết quả. Log nền ở gói công bố được kiểm bằng digest chuẩn hóa: bỏ footer simulator `- `, sort tập dòng để không phụ thuộc thứ tự in trên cùng cạnh, sau đó model vẫn so REQ/RET/ACK/ABX theo tick riêng từng epoch. Kết quả chuẩn hóa phải khớp byte với `results.json`. `fault_scope.py` là phép chứng nhỏ gọi model với ba tình huống; không sửa bản seal gốc và không chạy mô phỏng RTL.

## Điểm bám của giao thức và giới hạn

- [r4_fabric.sv dòng 31–53](https://github.com/hoafff/da20261-gemm-reuse/blob/9796bb2eccb4771c404ca6f840f8cb461d099343/front-end/rtl/soc/fabric/r4_fabric.sv#L31-L53): P0 một lần cấp, một owner, E1 có thể thay nợ DMA thành công. Mô hình lấy capture run làm kích thích CPU +8 và đường poll +18 rồi 7 chu kỳ; tối ưu khác làm đổi host cadence thì cần đo lại.
- [r4_issuer.sv dòng 44–86](https://github.com/hoafff/da20261-gemm-reuse/blob/9796bb2eccb4771c404ca6f840f8cb461d099343/front-end/rtl/gemm/dma/issuer/r4_issuer.sv#L44-L86): lỗi response chặn quyền E1, offer giữ nguyên, `examine` dùng halt đã chốt. [r4_control.sv dòng 44–46](https://github.com/hoafff/da20261-gemm-reuse/blob/9796bb2eccb4771c404ca6f840f8cb461d099343/front-end/rtl/gemm/control/r4_control.sv#L44-L46) và [346–357](https://github.com/hoafff/da20261-gemm-reuse/blob/9796bb2eccb4771c404ca6f840f8cb461d099343/front-end/rtl/gemm/control/r4_control.sv#L346-L357): first fatal có thể dẫn DRAIN nếu chưa yên; không hứa hủy mọi offer cùng cạnh. [r4_writer.sv dòng 43–51](https://github.com/hoafff/da20261-gemm-reuse/blob/9796bb2eccb4771c404ca6f840f8cb461d099343/front-end/rtl/gemm/dma/writer/r4_writer.sv#L43-L51): RAM handshake trước cạnh độc lập chọn first fault, ACK thành công bị chặn. [SPEC dòng 146–161](https://github.com/hoafff/da20261-gemm-reuse/blob/9796bb2eccb4771c404ca6f840f8cb461d099343/SPEC.md#L146-L161): giữ offer đã thấy, drain/reset, không rollback.
- Gần ứng dụng: mỗi yêu cầu P, C, Q của mô hình có địa chỉ/tag và được hạch toán; giữ raw C, Q và checksum. Mô hình gắn oracle signed C, không tái hiện rộng bit-level datapath hoặc chứng minh tính đúng của phần cứng Q trong tương lai. Cần SPEC/VPLAN mới cho mode này, quyền Q/meta, lỗi/reset/đuôi, backpressure, kiểm phase timing/area và regression raw path. Không kết luận chủ đề đã chuẩn bị tape-out.

[Receipts](receipts.txt) nêu SHA của nguồn, run và mô hình đã dùng. Gói chỉ gồm văn bản/mã Python, không chứa ảnh, model dữ liệu, log, firmware nhị phân, netlist hay IP vendor.
