# Conv0 RAW C32 + Q8: khối thí nghiệm Mini U

**Khối độc lập tính và đóng gói Q8 đúng trong phạm vi đã kiểm chứng. Bản serial giảm 47,92% diện tích cell so với bản nhân trực tiếp; cả hai chưa đạt 10 ns.** Không chọn cấu hình nào để tích hợp vào GEMM ở bước này.

Mini U nhận các scalar C32 đã có cùng correction, multiplier và shift; trả một word chứa bốn Q8 theo thứ tự. Thí nghiệm so hai datapath dưới cùng wrapper: nhân trực tiếp hoặc shift/add 18 lần cho mỗi scalar được chấp nhận. Không có core GEMM, P0/E1, DMA, CSR, firmware hay SRAM trong khối. Chỉ thay tham số `SERIAL` giữa hai cấu hình; mặc định hệ thống không đổi. Xem [hợp đồng đóng băng](CONTRACT.txt), [vPlan và giới hạn](VPLAN.vi.md).

## Kiểm chứng chức năng

- Icarus bốn trạng thái: **mỗi cấu hình** có 2.582 scalar fire (kể cả các ca lỗi), 638 word commit, 8 epoch hoàn tất × 64 word và 12 fault. Đối chiếu 2.048 vector RTL định trước mỗi nhánh với oracle hai lần lấy phần nguyên. Thử hold, reset, kill, epoch/lane sai và phép làm tròn thiếu `+1`. Hai đột biến (bỏ `+1`, đảo vị trí byte) đều bị bắt trên cả hai cấu hình.
- 3.304.688 điểm số học trên host: 16 bộ tham số Conv0 cố định × 206.543 giá trị `v`. Đây **không** phải từng ấy vector RTL, không có ảnh được đưa qua khối. SAT hai trạng thái: chứng minh riêng hàm reducer trên mọi product không dấu 49 bit và shift hợp lệ, rồi ghép với kiểm miền signed32, bất biến serial và bằng chứng đóng gói/thứ tự hai cấu hình. Kiểm đối chứng sai bit nhân và sai thứ tự byte cho hai phản ví dụ tới được sau reset. Miter nguyên khối 79 bước trước đó hết thời gian, **OPEN**, không được ghi PASS.
- Ví dụ dễ kiểm: `v=6382, m=1464338136, s=9` cho Q = −119 (byte `89` hex); bỏ `+1` cho −120 (`88` hex). Nếu sink chưa sẵn sàng và epoch bị kill, word đã hiển thị vẫn giữ đến lúc drain: handshake vật lý không được tính là commit hay DONE.

## Sàng lọc vật lý cùng điều kiện

SKY130 9T SS 1,62 V, 125 °C; cùng ABC và ràng buộc OpenSTA 10 ns, không placement hay SPEF. So sánh area Liberty, không phải diện tích die.

| Chỉ số | Nhân trực tiếp | Serial |
|---|---:|---:|
| Số standard cell | 4.137 | 1.812 |
| Flip-flop | 92 | 218 |
| Diện tích standard cell (µm²) | 44.498,095 | 23.174,401 |
| Setup WNS (ns) | −11,88400 | −5,97320 |
| Setup TNS (ns) | −373,20023 | −408,36496 |
| Endpoint setup vi phạm | 32 | 163 |
| Worst hold slack (ns) | +0,16535 | +0,14882 |
| Endpoint hold vi phạm | 0 | 0 |
| Pin bị liệt kê vi phạm slew / cap | 0 / 0 | 4 / 1 |

Serial bớt 21.323,694 µm² standard cell nhưng thêm 126 FF và 18 cạnh xử lý sau mỗi scalar fire; WNS đỡ hơn 5,91080 ns không bù được TNS xấu hơn 35,16473 ns và 131 endpoint setup vi phạm tăng thêm. Không suy ra Fmax, điện năng hay lợi thế ở mức chương trình. Đọc [phương pháp và giới hạn timing](PHYSICAL.vi.md).

**Quyết định:** giữ làm kết quả nghiên cứu âm ở mốc 10 ns, chưa chuyển sang tích hợp. Đường cuối serial (accumulation → giảm độ rộng/làm tròn → pack) là nơi cần thử tách phép tính, chưa khẳng định có phương án đóng timing. Phép thử kế tiếp phải tính latency mới, diện tích, proof/đối chứng lại và sau đó mới đo luồng ứng dụng đủ C32 + đọc lại Q8. [Qpack đã đo](https://github.com/hoafff/da20261-gemm-reuse/blob/aa050a05d23ac3fc078a81e7193065c98caa18ef/research/compact-resnet8-qpack/README.vi.md) vẫn là đối chứng phần mềm của nhánh D1; [mô hình RAW+Q](https://github.com/hoafff/da20261-gemm-reuse/tree/c7b1df79e0b526b238d5972f8864fb5aa7650e51/research/compact-resnet8-rawq-model) không biến kết quả độc lập thành số đo tích hợp.

[Hướng dẫn chạy lại](REPRODUCE.vi.md) · [Dấu vết nguồn](receipts.txt) · [Manifest của phần công bố](SHA256SUMS).
