# Tái lập phép kiểm controller A2b

Chuẩn bị checkout có object RC1
[9796bb2](https://github.com/hoafff/da20261-gemm-reuse/tree/9796bb2eccb4771c404ca6f840f8cb461d099343).
Tạo A2_STAGE qua **lệnh stage, không chạy mô phỏng** ở bản A2a
[60c990f](https://github.com/hoafff/da20261-gemm-reuse/tree/60c990ffd3e7f73d77df6bd60ee55de94da84593/research/compact-resnet8-rawq-a2a).
Stage A2b chọn đúng chín tệp, kiểm SHA và đối chiếu ba Git blob gốc.
Không copy SRAM macro, nguồn vendor, netlist, waveform hoặc log vào
gói này. A2b chỉ dùng view SRAM logic. Yêu cầu Python 3 không chạy với
-O, Bash/coreutils và Icarus Verilog/vvp (lượt đã chạy ghi ở RECEIPTS).

~~~sh
# Các đường dẫn tuyệt đối; RUN chưa tồn tại và ở ngoài checkout.
(cd "$CUT" && sha256sum -c SHA256SUMS)
python3 -B "$CUT/stage.py" "$REPO" "$A2_STAGE" "$RUN"
cd "$RUN"
bash "$CUT/run.sh"
~~~

Stage tạo đúng overlay của lượt đã đóng băng; đảo các hunk trong bộ
sinh phải khôi phục byte controller gốc. Ba đoạn mã chuẩn bị/đọc lại
chỉ chuyển đường dẫn fixture sang inputs/src cho gói này. Testbench
thực thi setup/access APB, kiểm đường đọc lại qua peer CPU/P1 giả lập và dùng assertion
ở cạnh CLK. audit.py đối chiếu các cặp REQ/RET, địa chỉ/dữ liệu, tóm tắt hậu kiểm
guard, kết cục và mốc thứ tự với bảng chuẩn hoá. Một REQ mới và RET cũ
có thể cùng cạnh, không lấy owner từ thứ tự dòng log. Các kiểm tra IRQ
race, dữ liệu đọc lại và quyền truy cập gồm assertion trong testbench;
chúng không được suy từ riêng bảng đếm.

Cần PASS từ testbench và observed.json khớp results.json. Thiếu tool,
timeout, sai dữ liệu, sai hash hoặc thiếu bản ghi đều không đạt. Khi
đóng gói chỉ dựng nguồn và chạy audit trên log đã khóa, không chạy
EDA lại; mới ở đây là recipe tái lập trong workspace sạch, không tuyên
bố đã chạy mô phỏng mới từ checkout sạch.
