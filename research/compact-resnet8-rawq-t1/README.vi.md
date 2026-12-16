# T1: RAW+Q trên dải Conv0 giáp biên trên

**32.536 → 26.168 chu kỳ**, giảm 6.368 (**19,57%**) so với D1 ghi C thô
rồi MCU lượng tử hóa có tái sử dụng tham số. Ngưỡng giảm tối thiểu 10%
là 29.282 chu kỳ theo A đo được; B thấp hơn 3.114 chu kỳ.
Chỉ một lần khởi động danh định mỗi phương án, trên cùng mô hình chức
năng RV32/D1/Mini U/OpenRAM/SRAM22 của T0, không có reset giữa hai job.

## Dải dữ liệu và biên

Cùng Conv0 ResNet8 đã ghim, ảnh Coffee đã được chuẩn hóa như trước.
Hai job M=N=16, K hợp lệ 27 và lưu 28; hàng y=0/y=1, cột x=8–23. Đây
là một dải thử mới của **cùng lớp/cùng model**, không phải model giữ lại
độc lập hay kết quả nhận diện. Tại y=0, MCU tự chèn 144 byte
`0x80` (zero point INT8 −128, biểu diễn zero thật) cho hàng y=−1;
không đọc SRAM thay cho các byte ngoài ảnh. Byte thứ 28 của mỗi
vector A là `0x00` (đệm K khác với đệm không gian), 32 byte cho
cả hai job. Bộ kiểm bắt đối chứng âm *trên host*: dùng `0x00` làm
đệm không gian làm sai 198/512 byte Q so với tham chiếu TFLite C++.
Không chạy thêm DUT cho đối chứng âm.

Đoạn [im2col.S](im2col.S) phát sinh 84 byte trong đúng vùng 90 byte
`[0x6a2,0x6fc)` ở cả A và B, không relink hai firmware và không làm
dịch mốc đo, vùng lượng tử, trình điều khiển hoặc hàm đọc Q. Ngoài
phần im2col chung, hai ảnh chỉ thay X sang Coffee so với T0; mọi vị
trí 644 byte khác nhau giữa hai phương án T0 được giữ nguyên.

| Cửa sổ đo (WB PC 0x580 → 0x680) | A: RAW + hoist | B: RAW+Q |
|---|---:|---:|
| Chuẩn bị A/im2col | 10.378 | 10.378 |
| Cấu hình, chạy phần cứng và xử lý trạng thái | 4.640 | 12.774 |
| Hậu xử lý CPU | 14.550 | 48 |
| CPU đọc lại Q và tính digest | 2.874 | 2.874 |
| Phần giữa job và cuối | 94 | 94 |
| **Tổng** | **32.536** | **26.168** |

B có thêm 8.134 chu kỳ ở cửa sổ cấu hình/chạy, giảm 14.502 ở cửa sổ
hậu xử lý CPU; 48 chu kỳ không phải thời gian phần cứng lượng tử.
So với T0, cả A và B có thêm 2.420 chu kỳ trong **im2col chung**; T1
đổi đồng thời ảnh, dải và mã im2col, nên số này **không phải** chi phí
riêng của zero-fill. Dấu vết theo từng cạnh trong im2col và đọc Q khớp
giữa A và B. Không trừ chi phí discovery, config, W1C hoặc đọc kết quả.

## Điều đã kiểm

- 288/432 lần đọc byte X thật, 448 lần ghi byte A ở mỗi job, đúng PC,
  thứ tự địa chỉ P0 và byte mask. Cả 512 từ C INT32 có dấu được so ngay
  lúc ghi trước khi dùng lại RAM; chỉ C2 còn trong vùng C cuối. Hai
  vùng Q vẫn còn, MCU đọc 128 từ Q theo đúng thứ tự qua cùng lệnh
  LW, dữ liệu tới WB và digest Q `0xbbf09091` khớp. Digest chỉ là kiểm
  thêm, không thay so từng từ C/Q. So cả 4.096 từ RAM cuối bằng
  quan sát thụ động, không tuyên bố CPU đã đọc toàn bộ RAM.
- Mỗi job của cả hai phương án có DMA A112/B224/C256, bốn C ACK.
  B thêm P96/Q64 và bốn Q ACK, đúng epoch 1 rồi 2, chủ phản hồi ở
  cạnh kế tiếp, Q cuối trước COMPLETE. APB ACCESS 588/1.539,
  lệnh cấu hình/trạng thái/W1C thật. Không có giả định Q có thể đọc
  giữa chừng khi đang ghi.
- Ngoài phạm vi: nạp lạnh, biên trái/phải/dưới, model/lớp/kích thước
  khác, đánh giá độ chính xác hay năng lượng, 10 ns/100 MHz vật lý,
  gate-level, signoff hay thay đổi RTL/SDK mặc định.

Xem [đăng ký trước](PREREG.md), [số đo](results.json),
[dấu kiểm](RECEIPTS.tsv) và [cách tái lập](REPRODUCE.vi.md).
