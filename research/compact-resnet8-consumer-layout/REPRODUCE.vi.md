# Tái lập đối chứng vị trí mã

- Lấy `STRIP_CUT` từ [nghiên cứu dải Conv0](https://github.com/hoafff/da20261-gemm-reuse/tree/984fd8592c66791af7e90b465c30c9aed5981712/research/compact-resnet8-strip) tại `984fd8592c66791af7e90b465c30c9aed5981712`, dựng đúng `BASE` (đầu vào Chelsea từ ảnh CC0, ResNet8 Tiny INT8 và oracle C++ TFLite) cùng D1 multi-job `D1_EXE` theo quy trình đó. Không cần chạy các boot cũ.
- `EPI_CUT` trỏ [one-MULH đã công bố](https://github.com/hoafff/da20261-gemm-reuse/tree/17eba6dbca26e6a00f0d23d1c5ff325b85a7a5e7/research/compact-resnet8-strip-requant) tại `17eba6dbca26e6a00f0d23d1c5ff325b85a7a5e7`. Dùng phần dựng firmware và `pack.py` để tạo `EPI_RUN`, chứa old/new firmware theo đúng ABI và `new/M16-D1.hex`. Không chạy bốn boot requant cũ. Công cụ/RTL/model/ảnh giữ nguyên provenance: Arch Clang/LLD 23.1.4, SDK `60e312e`, raw RC1, Verilator 5.055 devel v5.054-621-gdca5d296d (mod), g++ 14.2.0.
- Ở đây `CUT` là thư mục này; `OUT` là thư mục mới ngoài checkout. Mọi đường dẫn là tuyệt đối. Giữ assert Python. `control.py` kiểm chính xác code gốc và oracle rồi tạo hai ảnh đầu vào mới. Đối chứng chỉ sửa ảnh khởi tạo, không tạo/ghi đè ELF gốc và không force sau reset.

```bash
set -euo pipefail
set -o noclobber
ulimit -c 0
export BASE EPI_RUN EPI_CUT STRIP_CUT
(cd "$CUT"; sha256sum -c SHA256SUMS)
mkdir "$OUT"
cd "$OUT"
mkdir pc82e pc820
python3 -B "$CUT/control.py"
sha256sum "$D1_EXE" pc*/M16-D1.hex > before.sha256
for arm in pc82e pc820; do
  f="$arm/M16-D1"
  timeout 60s "$D1_EXE" +verilator+seed+73 "+IMAGE=$OUT/$f.hex" > "$f.log" 2> "$f.stderr"
  test ! -s "$f.stderr"
  sha256sum -c before.sha256
done
python3 -B "$CUT/audit.py"
```

Hai ảnh chung slot 0x820…0x847 và các bản sao nguyên vẹn descriptor 0x900, hàm phụ 0x940 trong vùng chương trình trống (sau BSS, trước stack). Kiểm overlay diff chỉ chứa các byte đã định, byte mode không đổi, đích call đúng, không retire lệnh ở vùng dữ liệu/hàm phụ, cùng chuỗi PC tương đối trong consumer, cửa sổ đo và truy cập Q đúng thứ tự. Đối chiếu byte A/C/Q ở marker, RAM theo mask, DMA từng job, checksum và số chu kỳ qua bộ kiểm strip đã ghim hash. Không suy diễn payload APB không được quan sát.

[Receipts](receipts.txt) ghi các SHA nguồn, simulator và trace gốc. Digest chuẩn hóa bỏ footer simulator, sắp xếp toàn bộ dòng; thứ tự theo tick và giao dịch được kiểm riêng. Đường dẫn dựng và footer có thể đổi SHA raw. Gặp lỗi thì dừng và lưu sai khác, không thêm seed hoặc rerun. Gói văn bản không kèm firmware nhị phân, ảnh boot, model, log thô, PDK hay dữ liệu vật lý.
