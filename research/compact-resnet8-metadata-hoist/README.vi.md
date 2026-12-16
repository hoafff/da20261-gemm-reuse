# Conv0 M16: nạp tham số một lần cho mỗi nhóm bốn kênh

**Giảm 10.534 chu kỳ trên cả CPU Dot4 lẫn D1** bằng cùng một đoạn firmware hậu xử lý. Sau tối ưu, CPU chạy **48.494 chu kỳ**, D1 **30.116 chu kỳ** trong đúng cửa sổ thí nghiệm. Khoảng cách tuyệt đối vẫn là **18.378 chu kỳ**; phần tiết kiệm mới đến từ phần mềm, không phải sửa IP GEMM.

Bốn lượt mô phỏng chức năng: hai firmware (Qpack gốc và gom tham số), mỗi firmware chạy một lượt CPU và một lượt D1. Mỗi lượt xử lý hai job M16×N16×K27 đệm K28, 32 điểm Conv0 bên trong cùng ảnh Chelsea. Cùng executable mô phỏng RTL, seed 73, cổng P0 và dữ liệu. Trong mỗi cặp CPU/D1 dùng **cùng ELF**; ảnh RAM khác đúng byte mode `0xf8c`. Giữa hai firmware, mọi byte ngoài vùng producer `0x7a4–0x9bf`, toàn bộ bảng symbol, marker, hai điểm gọi và byte/địa chỉ consumer `0x9c0` đều bất biến. [Qpack gốc đã công bố](https://github.com/hoafff/da20261-gemm-reuse/tree/aa050a05d23ac3fc078a81e7193065c98caa18ef/research/compact-resnet8-qpack).

## Điều thay đổi và điều không đổi

Bản gốc nạp correction/multiplier/shift cho từng scalar. [Bản thử](quant-hoist.patch) đọc một bộ tham số của **bốn kênh liền nhau**, giữ để dùng cho 16 hàng, rồi mới sang nhóm bốn kênh khác. Giữ công thức one-MULH, `+1` làm tròn, saturation, Q32 đóng gói little-endian. Giữ **cả hai** lần gọi producer: ở vùng C nửa đầu, lần gọi thứ nhất xử lý đủ 16 hàng; lần gọi nửa sau không đọc/ghi tensor, trả về và vẫn bị tính chi phí gọi/stack. Bản thử chỉ thay thứ tự ghi Q trung gian theo nhóm kênh. Không có Q data-port load hay đường trap/IRQ trước khi hai lần gọi producer đều trả về. Consumer sau đó đọc thật 128 word Q theo địa chỉ tăng dần như cũ; không chứng minh giao tiếp đọc song song, streaming hoặc quan sát Q chưa ghi xong.

Ở cả bốn lượt, từng C32 của **cả hai job** khớp oracle khi sinh ra và trước khi tái dùng vùng C `0x2000`. RAM cuối **chỉ giữ C của job hai**; giữ đủ **hai tile Q** ở `0x3800–0x39ff`. Đối chiếu C có dấu, từng Q byte với oracle hai lần làm tròn và tham chiếu C++, toàn bộ 4.096 word RAM, byte mask, guard, lệnh đọc đã retire và digest `0x29873398`. Observer ghi nhận lần đọc qua P0 và digest, không xuất wire dữ liệu trả về riêng của CPU.

| Chu kỳ, cùng cửa sổ từ pack đến đọc đủ Q | CPU Qpack | CPU mới | D1 Qpack | D1 mới |
|---|---:|---:|---:|---:|
| Pack | 7.958 | 7.958 | 7.958 | 7.958 |
| Compute + điều khiển | 23.018 | 23.018 | 4.640 | 4.640 |
| Lượng tử hóa + lưu Q | 25.084 | 14.550 | 25.084 | 14.550 |
| Đọc Q + checksum | 2.874 | 2.874 | 2.874 | 2.874 |
| Chuyển job và phần cuối | 94 | 94 | 94 | 94 |
| **Tổng** | **59.028** | **48.494** | **40.650** | **30.116** |

Với firmware mới, D1 cần **ít hơn 37,90% chu kỳ** so CPU Dot4 trong đúng thí nghiệm này, tương đương 1,610× theo tỷ số chu kỳ CPU/D1. D1 có 224/448/512 DMA word A/B/C, 8 ACK, 548 STATUS + 40 thao tác APB khác; CPU có 3.584 Dot4 đã retire, không DMA/ACK/APB/ABX. Luồng pack/compute/consumer và thời điểm DMA tương đối trong từng backend không đổi khi đổi firmware.

| Giao dịch P0 trong producer, mỗi backend có số giống nhau | Gốc | Gom tham số |
|---|---:|---:|
| Đọc tham số | 1.536 | 96 |
| Đọc C32 | 512 | 512 |
| Đọc mode bổ sung | 0 | 2 |
| Ghi Q, word/cùng mask đầy đủ | 128 | 128 |
| Ghi stack | 4 | 74 |
| Đọc stack | 4 | 110 |
| **Tổng trong producer** | **2.184** | **922** |

Stack đã tính đầy đủ: 52 lần save và 52 restore ở bản mới, thêm 22 lần ghi và 58 lần đọc frame khác. Lượt đọc Q của consumer (128) không nằm trong hàng tổng producer. Tiết kiệm 1.440 lượt đọc tham số, sau chi phí stack/mode còn giảm 1.262 giao dịch P0 trong producer. Hiệu quả thời gian là của **toàn thân hàm đã sửa** (gộp tham số, hoist hằng làm tròn, mở bốn lane và thay thứ tự duyệt), không phải phép đo riêng tác động của một lệnh đọc tham số.

## Đối chứng mới cho mô hình phần cứng

Mốc D1 phần mềm mạnh hơn cho strip này là **30.116 chu kỳ đã đo trên RTL mô phỏng**. [Mô hình RAW+Q cũ](https://github.com/hoafff/da20261-gemm-reuse/tree/c7b1df79e0b526b238d5972f8864fb5aa7650e51/research/compact-resnet8-rawq-model) có điểm giả định II=32, chưa tính phí config bổ sung, là **29.216 chu kỳ mô hình**, chỉ thấp hơn mốc mới **900 chu kỳ / 2,99%**. Đây là so độ nhạy, **không** phải tốc độ đã đo của phần cứng sidecar. So với Qpack cũ thì điểm mô hình đó cho khoảng 28,1%, cũng không phải mức cải thiện phần cứng thực nghiệm. Muốn vượt mốc mới 10% cần ≤27.104 chu kỳ cùng hợp đồng, kể cả mọi phí setup, metadata và Q readback.

Kết luận giới hạn ở đúng nội dung mã, workload và RTL đã ghim. Không đổi SDK, IP hoặc thiết lập mặc định; không đưa thử nghiệm này thành tính năng. Không suy rộng speedup cho shape khác, throughput toàn SoC, năng lượng, timing/layout/tape-out hay tính mới khoa học.

[Hướng dẫn tái lập](REPRODUCE.vi.md) · [Số đo từng lượt](results.json) · [Biên nhận](receipts.txt) · [Manifest](SHA256SUMS).
