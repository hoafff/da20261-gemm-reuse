# Tái lập capsule A3b-0

Không lưu firmware binary/hex, RTL gốc/PDK, log hay executable vào gói.
Đầu vào đọc từ [RC1 9796bb2](https://github.com/hoafff/da20261-gemm-reuse/tree/9796bb2eccb4771c404ca6f840f8cb461d099343)
và generator controller từ
[A2b 44b76b6](https://github.com/hoafff/da20261-gemm-reuse/tree/44b76b6dd71c37422adb9dde16368b1dd7f17376/research/compact-resnet8-rawq-a2b).
A2B là bản materialize của đúng thư mục research trên; chỉ cần
SHA256SUMS và gen.py đã pin, **không** cần chạy A2b, Mini U hay A3a.
[A3a b07a32f](https://github.com/hoafff/da20261-gemm-reuse/tree/b07a32f7532d72f1011e1e61a411e1780b6a714f/research/compact-resnet8-rawq-a3a)
là mốc tương ứng controller này dùng trên datapath ngoài capsule,
không phải nguồn dữ liệu fixture hoặc chứng minh CPU đã chạy A3a.

~~~sh
# REPO có đầy đủ Git objects của RC1, CUT/A2B/RUN là đường dẫn tuyệt đối.
# RUN mới, nằm ngoài checkout.
(cd "$CUT" && sha256sum -c SHA256SUMS)
python3 -B "$CUT/stage.py" "$REPO" "$A2B" "$RUN"
cd "$RUN"
bash "$CUT/run.sh"
~~~

Python 3 không -O; Verilator 5.055 devel v5.054-621-gdca5d296d (mod),
g++ 14.2.0, seed73. Stage so exact input hashes, dựng lại overlay nguyên
byte và sinh firmware/hex/expected JSON từ code generator. Ảnh RAM chứa
firmware tự sinh, không cần toolchain assembler, ảnh, model hay data
từ ứng dụng. Hai instance hằng compile trong một harness; chỉ selected
reset được nhả trong mỗi lần thực thi. 12 ns clock chỉ dùng mô phỏng
chức năng. Fail nếu source/firmware SHA, timeout, trace, physical P0
hoặc CSR/firmware PASS không khớp. Phần offline audit kiểm lại chuỗi
SETUP→ACCESS, loại trap/địa chỉ/opcode và end mailbox; các assertion
ở bench vẫn bắt buộc cho boot, absence of unintended writes và
controller không khởi chạy. Khi đóng gói chỉ stage và đọc lại trace
đã khóa, không chạy EDA lại.
