# Dựng dữ liệu và kiểm ngoại tuyến T0

Đây không phải gói tái chạy phần cứng tự chứa. Không gồm danh sách
nguồn/runner/harness phần cứng, trace thô, firmware/ảnh RAM, ảnh gốc,
model/tensor, mã vendor, PDK hay executable. Hai lượt mô phỏng gốc
đã hoàn tất và được kiểm độc lập; không có lượt chạy nào trong bước
đóng gói. Các công việc có thể kiểm riêng dưới đây chỉ cần nguồn và
dữ liệu phù hợp quyền truy cập.

1. **Đầu vào A và dữ liệu chuẩn.** Dùng bộ đầu ra firmware/ảnh ban đầu
   của hoist đúng [mốc công bố ec40e4a](https://github.com/hoafff/da20261-gemm-reuse/tree/ec40e4a49e70052d3aa14cddb2dca07830454f6f/research/compact-resnet8-metadata-hoist)
   mà người thực hiện được phép truy cập: ELF, BIN, bảng ký hiệu và ảnh
   M16-D1 trong thư mục `HOIST`. `WORK` là đầu ra host Conv0
   đúng Chelsea CC0 và model đã pin trong nghiên cứu; cần input
   Chelsea, OHWI weights, bias, correction, lượng tử và Q tham chiếu
   C++ đã sinh từ nguồn được phép, không dùng fixture P2 thử nghiệm.
   `stage-data.py` kiểm hash trước khi tạo đầu ra.
2. **Sinh adapter B và oracle.** Dùng Clang/LLVM/LLD 23.1.4, Python
   3.10+ không dùng `-O`. Thư mục `OVERLAY` và `RUN` phải mới, ngoài
   checkout, đường dẫn tuyệt đối. Bộ assembler/linker trên Arch đã
   tái tạo đúng bốn đầu ra overlay; bước ghép và trích lại dữ liệu
   kiểm đúng SHA firmware B. Không chạy firmware:

   ~~~sh
   (cd "$CUT" && sha256sum -c SHA256SUMS)
   bash "$CUT/build-overlay.sh" "$HOIST" "$OVERLAY"
   python3 -B "$CUT/stage-data.py" "$HOIST" "$OVERLAY" "$WORK" "$RUN"
   (cd "$RUN" && sha256sum -c "$CUT/DATA_SHA256SUMS")
   ~~~

   Stage chỉ dựng lại hai ảnh (cùng dữ liệu ngoài các byte lệnh B đã
   khóa) và ba oracle đã pin: A, C signed32 và Q INT8. Q được tính lại
   với hai bước làm tròn và đối chiếu C++ TFLite. Không đọc hoặc dựng
   các đầu vào phần cứng.
3. **Kiểm trace đã có.** Chỉ khi đã có quyền với hai trace phù hợp,
   đặt chúng vào `A/run.log` và `B/run.log` ở scratch `RUN`.
   Không thêm log vào repo. Chạy:

   ~~~sh
   cd "$RUN"
   python3 -B audit.py A
   python3 -B audit.py B
   python3 -B compare.py > comparison.json
   cmp results.json comparison.json
   ~~~

   Audit kiểm lại dữ liệu có dấu và mọi địa chỉ/byte mask qua P0,
   quyền sở hữu/ACK, đủ 128 Q LW thật, toàn bộ RAM và đúng cửa sổ
   30.116/23.748 chu kỳ. A còn được đối chiếu với fingerprint của
   15 lớp sự kiện: SHA-256 của các mảng token theo thứ tự, riêng RAM
   sắp xếp theo địa chỉ; footer thời gian host không dùng. Fingerprint
   không thay cho trace: nếu không có trace được phép, người đọc chỉ
   có thể kiểm nguồn, oracle và số liệu chuẩn hóa, không tái audit
   toàn bộ giao thức.

Phép thử gốc sử dụng bộ hồ sơ khởi chạy phần cứng đã khóa mà người
thực hiện chỉ được dùng khi đã có quyền truy cập. File đầu vào chọn
nguồn của lượt đo cũ không kèm theo, không được tạo hay suy lại
từ gói này. Chỉ để kiểm phiên bản của bản cục bộ **đã được cấp sẵn**,
SHA-256 được yêu cầu là
`69e1f4f0a7e144cfbbd04fd9e61ad029834919653fa6aec9ef3e150a1282e9bf`;
đối chiếu trực tiếp với đầu ra `sha256sum -- "$AUTHORIZED_LOCAL_INPUT"`.
Một file đó không đủ để chạy lại mô phỏng. Nếu không có đủ bộ đầu
vào đã được phép, dừng ở phần dữ liệu và phân tích ngoại tuyến;
không thay thư viện, mô hình SRAM, nguồn hay launcher để lấy số khác.
