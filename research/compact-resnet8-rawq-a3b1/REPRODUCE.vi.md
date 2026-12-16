# Tái lập A3b-1 từ các bản nghiên cứu đã khóa

Không chứa ảnh Chelsea, trọng số/tensor, ảnh RAM, firmware BIN/HEX,
log thô, executable, RTL gốc hay vendor/netlist. Chỉ chạy trên bản
được phép dùng theo điều kiện của repo và giấy phép nguồn.

1. Dùng [A3a b07a32f](https://github.com/hoafff/da20261-gemm-reuse/blob/b07a32f7532d72f1011e1e61a411e1780b6a714f/research/compact-resnet8-rawq-a3a/REPRODUCE.vi.md)
   đến hết lệnh `stage.py` (không chạy `run.sh`). RUN của A3a là
   `A3A_STAGE`. Đầu vào ảnh CC0 và model theo phiên bản/giấy phép
   trong recipe Conv0 mà A3a chỉ đến: tự dựng host oracle §1–2 và
   dùng staging RTL đã pin, không dùng artifact sống hay log nội bộ.
   Gói A3a có SHA manifest `2f14cb867329b64fc23a9ada77cf363622156b0b8073ec206697e52a6586b75c`.
2. Dùng [A3b-0 766cb40](https://github.com/hoafff/da20261-gemm-reuse/blob/766cb40a1c64b868d9ac2d5b82097ecfbb83e1fa/research/compact-resnet8-rawq-a3b0/REPRODUCE.vi.md)
   đến hết lệnh `stage.py` (không chạy `run.sh`). RUN của A3b-0 là
   `A3B0_STAGE`. Gói A3b-0 có SHA manifest
   `45b8248cfe6c99615fcdf06eab13d799d54f7c764f76540e88309118471d7a99`.
   Chỉ tái sử dụng capsule/nguồn MCU/bridge/những reference được pin,
   không dùng firmware hoặc seed của A3b-0.
3. Dựng A3b-1 ở thư mục mới ngoài checkout. Python 3.10+,
   không dùng `-O`; dùng đường dẫn tuyệt đối cho các biến.
   `stage.py` không chạy EDA:

~~~sh
(cd "$CUT" && sha256sum -c SHA256SUMS)
python3 -B "$CUT/stage.py" "$A3A_STAGE" "$A3B0_STAGE" "$RUN"
(cd "$RUN" && sha256sum -c STAGE_SHA256SUMS)
~~~

Stage đối chiếu byte các nguồn chuẩn và dùng `derive.py` tạo đúng
datapath/top. Stage kiểm SHA toàn bộ 11 hex fixture phục hồi từ A3a;
ba dòng lịch sử `oracle.py`, `PROVENANCE.txt`, `fixture.json` trong
`FIXTURE_SHA256SUMS` chỉ là receipt, không chứa nội dung các file đó.
Để khôi phục đúng firmware mà không mang theo ba file metadata cũ,
adapter **chỉ** bỏ yêu cầu mở ba file đó trong bộ nhớ. Vẫn kiểm mã
generator gốc, SHA nguyên bản manifest và mọi hex; stage bắt buộc
BIN, HEX và JSON oracle firmware sinh ra đều trùng SHA đã niêm phong.
Firmware chỉ phủ lệnh vùng dưới `0x1000`, không nạp trước C hay Q.
Stage sinh monitor đầu tiên từ đúng A3a, rồi chạy `fix-observer.py`
chuyển đúng một literal epoch. Hai SHA monitor và SHA nguồn DUT phải
khớp `DERIVED_SHA256SUMS` trong cả hai lượt.

Nếu cần replay mô phỏng độc lập, chạy bước sau **một lần** từ stage
rỗng theo recipe, Verilator `5.055 devel rev v5.054-621-gdca5d296d (mod)`,
g++ 14.2.0, GNU timeout, seed73 (có thể đặt `VERILATOR` là đường dẫn
tuyệt đối). Cả hai dùng logical SRAM, clock chức năng 12 ns, assertions
bật:

~~~sh
cd "$RUN"
bash "$CUT/run.sh"
~~~

Runner trước hết tái hiện lần **dừng ở monitor** và không được thấy
return, COMPLETE hoặc PASS; sau đó chạy đúng một lượt monitor đã sửa,
không thay DUT/firmware. Kiểm tiếp trật tự cạnh, firmware PCs,
APB/CPU P0/DMA, C/Q và cả ảnh SRAM bằng `audit.py`, rồi so
`results.json`. Hash log lịch sử trong `RECEIPTS.tsv` không yêu cầu
log mới trùng từng byte (đường dẫn và phần kết của tool có thể khác);
summary chuẩn hóa mới là đối chiếu chính. Khi đóng gói chỉ tái lập
byte đầu vào và kiểm offline trên hai log niêm phong, không chạy
thêm mô phỏng.
