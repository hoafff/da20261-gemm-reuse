# Tái lập A3b-2 từ nguồn có quyền truy cập

Gói gồm recipe và harness; **không** gồm ảnh/tensor, firmware BIN/HEX,
traces, executable, mã RTL gốc/PDK hay netlist. Chỉ dùng nguồn được
phép theo repo và giấy phép ghi tại các bản research đã khóa.

- Dùng đúng
  [A3b-1 e2dfb13](https://github.com/hoafff/da20261-gemm-reuse/tree/e2dfb137f7af5223ca16f76ae4fc376be1dac8cf/research/compact-resnet8-rawq-a3b1)
  đến hết staging, không chạy mô phỏng. RUN từ A3b-1 là A3B1_STAGE.
  Recipe đó pin toàn bộ các nguồn MCU/bridge/D1/RAW+Q/logic SRAM.
- WORK là thư mục dữ liệu host trong Conv0 mà recipe A3b-1/A3a dẫn
  tới, từ đúng ảnh Chelsea CC0/MLCommons model được cấp phép theo
  revision ghi ở đó. Cần chelsea-input.i8, weights.ohwi, bias.i32,
  corr.i32, quant.i32, chelsea-cpp.i8 do dữ liệu đầu vào đã pin tạo
  ra (so SHA đầy đủ). Không dùng ảnh RAM hay log từ các lượt cũ.

~~~sh
# Các đường dẫn tuyệt đối; RUN mới và ở ngoài checkout.
(cd "$CUT" && sha256sum -c SHA256SUMS)
python3 -B "$CUT/stage.py" "$A3B1_STAGE" "$WORK" "$RUN"
(cd "$RUN" && sha256sum -c STAGE_SHA256SUMS)
~~~

Stage kiểm byte nguồn và sinh lại chính xác wrapper epoch (4 thay
đổi đảo được) cùng hai bản testbench khác nhau đúng một dòng monitor.
Fixture lấy A theo hai lát ảnh thực, khớp C/Q job1 với fixture đã
khóa, khớp kết quả chuẩn y16 với host oracle rồi kiểm thay đổi Q
bởi P2 thử nghiệm. Tất cả fixture, digest và firmware RV32I/Zicsr
tạo ra phải khớp SHA lịch sử. Dòng oracle.py trong manifest fixture
là receipt cho recipe lịch sử, không kèm file/path lịch sử; stage
kiểm mọi byte fixture và chỉ bỏ yêu cầu mở receipt đó khi tạo
firmware. Không cần toolchain RV32 hay model chạy phía MCU.

Nếu muốn tự replay sim, dùng Python 3.10+ không -O, Verilator 5.055
devel v5.054-621-gdca5d296d (mod), g++ 14.2.0, GNU timeout; seed73,
logic SRAM, clock mô phỏng chức năng 12 ns. Có thể đặt VERILATOR
thành đường dẫn tuyệt đối.

~~~sh
cd "$RUN"
bash "$CUT/run.sh"
~~~

Runner kiểm lại lần dừng observer END_ACCOUNTING (đã tới EXIT0,
không có dump trực tiếp), sau đó chạy đúng một lần monitor đã sửa.
Audit kiểm chuỗi CPU/APB/DMA/observer, nhãn PC, dữ liệu trả về,
epochs, toàn bộ ảnh RAM và prefix giống nhau. Chỉ tool logs có thể
khác đường dẫn/timestamp. Bất kỳ lỗi công cụ khác, lệch hash, sai
thứ tự, bắt tay trùng hoặc không đủ dump đều fail, không có thêm
retry. Khi đóng gói chỉ stage và replay offline hai trace niêm
phong, không chạy thêm EDA. Không dùng kết quả này để so chu kỳ
firmware hoặc suy thời gian/năng lượng/signoff.
