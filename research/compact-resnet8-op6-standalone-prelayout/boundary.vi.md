# Hợp đồng dữ liệu trước khi dùng SDC 10 ns ở top độc lập
Đây là cổng kiểm dữ liệu, **không phải SDC chốt timing**. Chỉ 10 ns là mục tiêu
đã chốt. Tên đích là r4_standalone 11 chân số, chưa có pad/vỏ. Thử luận chứng
setup nội bộ dùng duty giả định 50%, clock lý tưởng, zero wire, không gán
min/max I/O, tải I/O, delay reset hay margin do chưa có nguồn độc lập.

- **clk**: một clock vật lý cấp cho CPU/GEMM, P0/P1, loader và serial result.
  Lấy oscillator/host thực cùng tolerance, duty min/max cả sườn, min pulse,
  slew vào, jitter/skew và uncertainty setup/hold; xét cả rise/fall và reset.
  Nối 17 chân SRAM trực tiếp clk. OpenRAM command capture cạnh lên, Q phát
  cạnh xuống (half-cycle tới FF); SRAM22 Q phát cạnh lên. Sau CTS dùng latency
  thật, propagated clocks, RC corners và duty có thể thay đổi.
- **sys_rst_n**: assert thấp bất đồng bộ, synchronizer nhả theo clk có hai FF
  khởi động loader. CPU/GEMM reset nhả từ một FF boot_run chỉ sau CRC RAM thực.
  Không tự buộc ngoại lệ reset; nếu chỉ biết reset nhả async, cần POR/min pulse,
  CDC/RDC, placement 2FF, recovery/removal/tỉ lệ metastability và phương án
  xử lý biên có căn cứ. Nếu host nhả định pha, khai input delay min/max nhả lên
  tham chiếu clock launch; không áp giả định đó cho POR/đổi nguồn. Cần phân
  loại mode boot, run/khởi động lại, test nếu được định nghĩa, không tự giả scan.
- **load_valid / load_data**: host dùng clock đồng bộ, không FIFO CDC trong RTL
  này; 16 KiB liên tục 1 bit/edge khi bắt đầu, CRC32 32 bit và 1 delimiter.
  Cần nguồn launch/sample thực và min/max tCO + trễ board/vỏ/pad tới input
  lõi, driver/slew rise/fall, uncertainty; dùng clock ảo TX chỉ nếu chứng
  minh pha chung ở mốc clock được chọn. Không dùng clock thử FPGA làm cam kết
  ASIC; nếu host async cần respec ABI (không tự dùng clock group cắt đường).
- **load_ready, boot_run, boot_error, boot_timeout, result_valid, result_data**:
  nếu host lấy mẫu theo pha chung, cần clock RX ảo cùng pha được xác nhận,
  min/max delay dựa vào setup/hold host, tải từng pin và driver/pad, route clock
  và data từng sườn. Phân biệt result_valid/result_data (65 bit liền, không
  backpressure), boot_run vừa ra chân vừa là nguồn nhả reset nội bộ (tách tải
  pad và check nội bộ); boot error flags latch cho tới reset.
- **irq_gemm**: trước hết xác nhận là probe-only hay đầu vào host timed.
  Probe-only vẫn cần model tải/DRC, được ghi cụ thể lý do không có thời hạn RX,
  không dùng false path ảnh hưởng IRQ nội bộ. Nếu host đọc, cần receiver/budget
  hoặc synchronizer bên nhận. Không phỏng đoán.
- **Đủ điều kiện:** Phiên bản sơ đồ/pad/vỏ, kịch bản active/test/POR, nguồn và
  đơn vị của các con số do bên tích hợp xác nhận; SDC kiểm dùng đúng chiều
  min/max, có check_setup no_clock/unconstrained/loops, không ẩn tie-off, có
  per-group endpoint coverage, check clock pulse, STA tại setup/hold chân
  đúng PVT và RC. Đủ Liberty của cả hai macro đúng bộ công nghệ; hiện chưa đủ.
