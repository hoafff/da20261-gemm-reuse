# Khóa phép thử, giới hạn và cổng đi tiếp

- **Baseline:** dùng chính đồ thị netlist đã kiểm LEC ở bài Mini U
  right-shift và [sàng lọc trước layout 42f214b](https://github.com/hoafff/da20261-gemm-reuse/tree/42f214b24259cf645feb633093e2a362b86297a9/research/compact-resnet8-rawq-rshift).
  Biến thể parser chỉ bỏ chú thích kiểu signed ở khai báo, không
  thay bit, cổng, kết nối hay lớp cell. Đồ thị ở khâu trước và sau
  đặt cell được đối chiếu với netlist và với nhau; kiểm cả cổng alias.
  Bản phát hành không đính kèm đồ thị, netlist, vị trí, pinplan hay
  bộ launch.
- **Placement và boundary:** OpenROAD v2.0-17598-ga008522d8, một luồng,
  một floorplan và một lần global placement + legalization. Giữ
  các nhóm bit pin đã định trước, không đặt lại theo kết quả timing,
  không timing/routability-driven hoặc resize/repair. Tính dấu chân
  cell từ abstract vật lý khác với diện tích cell Liberty; cổng
  158 input gồm một clock và 61 output, có 57 net output riêng do
  alias. 48 hàng, không chồng lấn trong hình học đã kiểm. Không có
  tap/filler hay cây cấp nguồn trong phép thử này.
- **Ràng buộc:** clock lý tưởng 10 ns, slew clock/data 0,100 ns,
  input và output delay min/max 0/1 ns, tải 20 fF cho từng output.
  Reset đồng bộ và kill vẫn được tính timing, không false/multicycle
  path. Giữ cùng đồ thị và điều kiện cho góc cell SS 1,62 V/125 °C
  và FF 1,98 V/0 °C; mỗi góc có baseline không gán RC dây và phép
  đọc cùng một placement với RC nominal ước lượng (met2 cho tín hiệu,
  met4 cho cấu hình RC clock; clock vẫn lý tưởng). Baseline SS
  tái hiện chính xác +0,84178442 ns setup WNS trước layout.
- **Đọc số:** báo cả WNS/TNS, điểm âm, nhóm input→reg, reg→reg,
  reg→output, input→output, reset/kill và đường hồi tiếp. Kiểm đủ
  243 điểm ở cả setup và hold, tách các chân không tải khỏi lý do
  không gán RC. Trong góc SS, cùng đường hồi tiếp đi từ arrival
  8,99034595 đến 9,89323521 ns, required từ 9,83213043 thành
  9,82444286 ns. Chênh lệch gồm tác động RC nominal và thay đổi
  slew/tải theo mô hình, không phải phép đo silicon. Ở FF, endpoint
  setup tệ nhất không phải chính đường hồi tiếp đã chọn ở SS.
- **Bảo toàn bằng chứng:** hai lần dừng kỹ thuật trước placement
  (loader chưa mở công cụ và xung đột tên khi nạp abstract) được giữ
  trong hồ sơ riêng. Chỉ sửa đường tìm thư viện đã có và tên cục bộ
  cho cùng byte abstract. Sau placement, chỉ sửa lỗi ghi báo cáo
  ngoại tuyến trên snapshot bất biến; tiếp tục đúng bốn phép đọc
  timing dự kiến, không chạy lại placement. Receipt dùng nhãn vai
  trò và SHA‑256; không chứa đường dẫn nguồn, danh sách file, log,
  thư viện, tọa độ, lệnh hoặc dữ liệu đầu vào đã khóa.
- **Đi tiếp:** không tiến thẳng tới route khi cấu hình này còn
  setup âm. Nếu thử biện pháp riêng cho feedback, phải khóa trước
  đối chứng và cách đo, giữ boundary 10 ns, kiểm lại đồ thị/LEC
  phù hợp, hạch toán chi phí và yêu cầu SS setup WNS ≥0, TNS=0,
  FF hold WNS ≥0 với không điểm âm, không thiếu endpoint hoặc vi
  phạm slew/cap. Chỉ kết quả đó mới cho phép cân nhắc bước CTS và
  route thử riêng. Quyền truy cập bộ công nghệ gốc, tap/endcap,
  RCmin/max hiệu chỉnh và deck signoff tương ứng vẫn phải được
  giải quyết; không trộn thư viện/corner tạm để báo đạt.
