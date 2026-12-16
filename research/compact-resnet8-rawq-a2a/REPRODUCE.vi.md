# Tái lập A2a

Gói không kèm RTL sản phẩm, OpenRAM, netlist hoặc log. Stage đọc nguồn
đã khóa và dựng trong RUN mới, không ghi vào checkout. REPO phải có
object [9796bb2](https://github.com/hoafff/da20261-gemm-reuse/tree/9796bb2eccb4771c404ca6f840f8cb461d099343).
Dùng đúng các bản đã công bố:

- A0: [fixture/adapter tại 458bbb7](https://github.com/hoafff/da20261-gemm-reuse/tree/458bbb70027245199bdb267539a1813960855a31/research/compact-resnet8-rawq-a0).
- A1: [adapter macro tại 8b7a919](https://github.com/hoafff/da20261-gemm-reuse/tree/8b7a9195c20921369e06d8830502fda8556e6dd2/research/compact-rawq-p0-a1).
- MINI và REDUCE: serial-rshift.sv và rawq_reduce.sv, chỉ làm staging
  từ [requant right-shift 42f214b](https://github.com/hoafff/da20261-gemm-reuse/blob/42f214b24259cf645feb633093e2a362b86297a9/research/compact-resnet8-rawq-rshift/REPRODUCE.vi.md),
  không chạy STA, LEC hay mô phỏng của hồ sơ cũ.

```sh
# Dùng đường dẫn tuyệt đối, RUN mới nằm ngoài mọi checkout.
(cd "$A0" && sha256sum -c SHA256SUMS)
(cd "$A1" && sha256sum -c SHA256SUMS)
(cd "$CUT" && sha256sum -c SHA256SUMS)
python3 -B "$CUT/stage.py" "$REPO" "$A0" "$A1" "$MINI" "$REDUCE" "$RUN"
cd "$RUN"
bash "$CUT/run.sh"
```

Cần Python 3.12+ không -O, Bash/coreutils, Icarus 14.0 devel
s20260301-1560-gfee03c0c0-dirty; Yosys 0.71+245 db1aa28dd với slang
và minisat trên PATH. Stage kiểm SHA đầu vào RC1/A0/A1/Mini U, sinh
fixture tổng hợp, trích nguyên byte common reset, dựng hai module và
proof cut rồi kiểm SHA đầu ra. Adapter OpenRAM dời đúng một dòng
khai báo như A1, không đổi port, timing hoặc logic. A2a chỉ chạy bản
macro đã xác minh adapter; lỗi elaboration nguyên văn đã được ghi ở A1,
không lặp lại ở hai lượt A2a.

Runner kiểm miter mode-off, cut ưu tiên/join/fork và chạy một lượt hữu
hạn cho mỗi view. Kiểm số dương, negative/witness và oracle dữ liệu.
Clock 12 ns là mô phỏng chức năng; các mẫu ngoài cạnh chỉ dò trạng thái
reset hoặc bộ nhớ, không tính làm handshake. Tool timeout, compile error,
thiếu PASS hay oracle sai đều không đạt. Gói đã được kiểm dựng lại tệp
dẫn xuất và replay log gốc ngoại tuyến; không chạy thêm EDA khi đóng gói.

Lần đầu dừng trước transport danh định: CPU contender chọn A đang khóa,
nên thành guard logic chứ không tranh P0 vật lý. Chỉ đổi địa chỉ của peer
đó sang word mở 0x0040; không đổi ứng viên, fixture hoặc logic cắt.
Receipt giữ SHA log lỗi, không kèm log. Replay xét old RET trước new REQ
trên cùng tick, không lấy thứ tự in log làm thứ tự owner.
