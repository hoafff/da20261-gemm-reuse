# C0: phép đo Conv0 từ bit nạp đầu tiên đến bit kết quả cuối

**300.756 → 294.388 cạnh mô phỏng**, giảm **6.368 cạnh (2,117%)** khi dùng
RAW+Q thay cho D1 ghi C thô rồi MCU lượng tử hóa với tham số tái sử dụng.
Đây là phép đo mới qua chân đồng bộ trong mô hình chức năng, không phải
cộng số chu kỳ bộ nạp vào một kết quả cũ. Đường **xử lý riêng** vẫn lặp lại
đúng T0: **30.116 → 23.748 (21,145%)**. Nạp và xác nhận SRAM chiếm
89,90% số cạnh từ chân vào đến chân ra ở phương án A, nên cùng một số
cạnh tiết kiệm nhưng tỷ lệ toàn lượt nhỏ hơn.

## Kết quả đo

Cùng hai job Conv0 M=N=16, K=27 đệm thành 28 trên dải Chelsea của
[T0](https://github.com/hoafff/da20261-gemm-reuse/tree/cae676f244054efc160e086a23a94e5d63ec41bc/research/compact-resnet8-rawq-t0).
[T1](https://github.com/hoafff/da20261-gemm-reuse/tree/91387295b1b6ded72a51e4ecd8fe3c92dba56279/research/compact-resnet8-rawq-t1)
là phép đo riêng cho Coffee có đệm biên, **không** phải đối tượng nạp lạnh ở đây.
Hai phương án C0 dùng cùng giao thức và độ dài khung; mỗi khung có
firmware tương ứng đã khóa, không tuyên bố hai chuỗi bit giống nhau.

| Cửa sổ đo | A: RAW + hoist | B: RAW+Q |
|---|---:|---:|
| Bit tải đầu tiên được nhận → RUN đã xác nhận (tính cả hai cạnh) | 270.369 | 270.369 |
| RUN → mốc bắt đầu firmware | 172 | 172 |
| Mốc bắt đầu → mốc kết thúc xử lý | 30.116 | 23.748 |
| Mốc kết thúc → CPU ghi EXIT thật | 34 | 34 |
| EXIT → bit kết quả cuối cùng được lấy mẫu | 65 | 65 |
| **Tổng, gồm cả cạnh đầu và cuối** | **300.756** | **294.388** |

Chỉ hàng đầu đếm gồm hai điểm đầu/cuối; bốn hàng sau tính hiệu cạnh.
Không đếm trùng mốc. Giữ riêng chi phí trước bit đầu (chẳng hạn chờ
nguồn dữ liệu) và sau bit kết quả cuối. Kết quả không gồm thời gian
host chuẩn hóa ảnh, tính/chuẩn bị trọng số hay chờ người dùng.

## Kiểm chứng

- Đúng một chủ P0 tại một thời điểm, loader dùng đúng giao thức
  [bộ nạp qua chân đã công bố](https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/standalone/README.md).
  Bộ nạp không đổi, không gán trực tiếp mảng SRAM từ testbench.
  Từng khung ghi 4.096 từ và đọc lại đủ 4.096 từ vật lý. CRC trailer
  đến từ dòng bit vào; **RUN chỉ lên ở bit cuối của lần tính CRC từ
  SRAM vừa đọc lại** sau delimiter, không lên ngay khi nhận xong
  trailer. CPU/P1 chưa hoạt động lúc nạp; bắt đầu bằng fetch PC 0.
- Cả hai lặp lại dấu vết hoạt động T0 sau khi nhả core: đủ 512 từ
  C signed32 được so lúc ghi trước khi tái sử dụng vùng C, hai vùng Q
  giữ đủ 512 byte, MCU đọc 128 từ Q theo đúng thứ tự. Giữ ACK/W1C và
  điều kiện Q cuối trước hoàn tất của B. Cả 4.096 từ RAM cuối được
  so thụ động độc lập với CPU đọc Q. Từng gói kết quả có đúng 65 bit
  với EXIT=0, digest Q `0x29873398`, cờ đã ghi giá trị=1.
- Lượt A ban đầu dừng bởi bộ quan sát cấm mọi giao dịch dữ liệu sau
  EXIT, ngay sau bit kết quả đầu tiên. A đã tới EXIT, nhưng lượt ấy
  không có gói đủ bit hay RAM cuối, nên **không tính là PASS**.
  Sửa duy nhất bộ quan sát để nhận diện lệnh khôi phục địa chỉ trở về
  `C.LWSP` có sẵn tại PC `0x536` và phản hồi CPU đúng ở cạnh kế;
  không cho phép ghi sau EXIT, không đổi mạch, firmware, dữ liệu
  hay cấu hình. Sau đó có đúng **một A và một B hoàn tất** đã qua
  kiểm độc lập.

[Phương pháp và phạm vi kiểm tra](METHOD.vi.md) · [Số liệu](results.json) · [Dấu kiểm](RECEIPTS.tsv)

Không suy ra thời gian vật lý, tần số, năng lượng, hiệu quả nạp của
các thiết bị khác, kiểm tra trên board hay tape-out. Đây không phải
luồng khởi động tự trị hoặc thay đổi sản phẩm/SDK mặc định.
