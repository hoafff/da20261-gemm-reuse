# Tái lập T1 từ hiện vật đã được phép

Gói chỉ có văn bản/mã thí nghiệm và dấu kiểm. Không kèm ảnh, tensor,
firmware nhị phân, executable, trace thô, mô hình SRAM, mã nguồn
hoặc danh mục thiết kế sản xuất, PDK/netlist. Tự lấy các nguồn theo
quyền sử dụng phù hợp. Phiên công bố chỉ kiểm offline gói văn bản,
không tạo thêm lượt chạy phần cứng mô phỏng.

## Đầu vào đóng băng

1. T0 ở commit **cae676f244054efc160e086a23a94e5d63ec41bc**, mục
   [compact-resnet8-rawq-t0](https://github.com/hoafff/da20261-gemm-reuse/tree/cae676f244054efc160e086a23a94e5d63ec41bc/research/compact-resnet8-rawq-t0).
   `T0_CUT` là thư mục gói văn bản khớp manifest
   `c0a5fb0b24e358cfbe176620861cfd4933696e79f7dcc93e880184714c01a1c6`. Dùng quy trình T0 dựng cặp ảnh
   gốc `A/image.hex` và `B/image.hex` trong `T0_STAGE`. Không đổi
   chuỗi ABI, RTL/Mini U, các tham số, macro và clock giữa hai
   test. Hai executable của bản đo T1 là **chính hai** executable
   A/B đã xác minh ở T0, không dựng lại RTL. Không cần hai
   executable để phát lại trace T1 offline; SHA ở [dấu kiểm](RECEIPTS.tsv)
   chỉ nhận diện bản đã đo.
2. `CONV0` trỏ vào thư mục dữ liệu đã dựng theo mục 1–2 của
   [Conv0 509e34b](https://github.com/hoafff/da20261-gemm-reuse/blob/509e34bd46d6c7daca850809d80240b97230cfa6/research/compact-resnet8-conv0/REPRODUCE.vi.md).
   Cần Coffee gốc (Rachel Michetti), TFLite gốc pinned MLCommons,
   cùng các đầu ra tham chiếu trong `work/`. Đây là đúng thao tác
   cắt vuông/box mean/chuyển thành 32×32×3 đã công bố; không làm
   lớp viền bằng host. Script kiểm SHA-256 của ảnh, model, X, W,
   bias, bảng lượng tử và kết quả C++ trước khi dùng.
3. Để dựng leaf: Clang/LLD/LLVM 23.1.4, RISC-V RV32IC+Zicsr, ABI
   ilp32, tắt relax. `build-im2col.sh` bắt mọi đầu ra linker/nm/
   objdump khớp [dấu nguồn](IM2COL_SHA256SUMS); bản đo dùng đúng
   binary 84 byte, entry `0x6a2`, LBU `0x6ce`, ghi phần không
   gian `0x6d2` và ghi K-pad `0x6e6`. Linker không động tới
   hai firmware T0; lắp overlay vào cùng vị trí trên ảnh RAM.

## Tạo ảnh và so bằng chứng

Gọi `CUT` là thư mục T1 này, `EMIT` và `RUN` là hai thư mục mới,
rỗng theo nghĩa chưa tồn tại, ngoài checkout, dùng đường dẫn tuyệt
đối. Python ≥ 3.10, không bật `-O`.

~~~sh
(cd "$CUT" && sha256sum -c SHA256SUMS)
bash "$CUT/build-im2col.sh" "$EMIT"
python3 -B "$CUT/stage.py" "$T0_CUT" "$T0_STAGE" "$CONV0" "$EMIT" "$RUN"
(cd "$RUN" && sha256sum -c STAGE_SHA256SUMS)
~~~

Stage chỉ sinh ảnh và đối chiếu C/Q; transform kiểm dấu vết T0 thành
check T1, không dùng mức chu kỳ T0 để ép A. So những lần P0 chấp nhận
LBU theo từ đã căn hàng, kiểm PC và từng byte ghi A bằng oracle;
địa chỉ byte chỉ được tái dựng từ lệnh đã giải mã và thứ tự truy cập.
Kiểm sai đệm âm ở đây, không chạy DUT với dữ liệu sai.

Nếu đã có trace hợp lệ, đặt hai trace **của chính cặp T1** ở
`RUN/A/run.log` và `RUN/B/run.log`, rồi:

~~~sh
cd "$RUN"
python3 -B audit.py pair > comparison.json
cmp results.json comparison.json
~~~

Gói này không có launcher hoặc bộ đầu vào phần cứng; không tự dựng
lại hay dùng đầu vào khác để chạy mô phỏng. Nếu không có hai trace
mà người kiểm đã được cấp quyền đọc, có thể đối chiếu oracle và
số liệu chuẩn hóa nhưng không tái audit đầy đủ giao thức. Các dấu
raw log chỉ nhận diện log đã kiểm độc lập; footer thời gian host
không dùng để kiểm tương đương chức năng.
