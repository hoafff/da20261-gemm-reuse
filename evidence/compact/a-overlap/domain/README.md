# Phạm vi lợi ích của việc giữ phần A còn sống

So A1-Compact với RTL thử nghiệm H4. Cả hai dùng một SRAM 512 B, bốn Dot4, TK64 và cùng quy tắc chia panel. Khi hai đoạn K không cùng vừa SRAM, H4 chỉ nạp lại những word A bị ghi đè. Tính các lần đọc A phía DMA với địa chỉ byte của từng hàng, kể cả hàng lệch biên word. Kiểm riêng số word ghi SRAM bằng độ dài hai vùng còn sống. Với `P` panel cột, hai đoạn dài `H,T` word và `H+T>128`, H4 cần ghi `H+T+2(P−1)(H+T−128)` word cho một strip hàng. Mỗi strip mới bắt đầu ở địa chỉ canh word. [Dự báo và cách chọn ca](decision.json)

| Tập khảo sát | Descriptor có ít lần đọc A hơn | Số word DMA đọc A, Compact → H4 |
|---|---:|---:|
| Mỗi bộ M,N,K hợp lệ một lần | 40.992 / 131.072 (31,27%) | 72.097.856 → 59.566.400 |
| 15 lớp pointwise MobileNetV2 có K ≤ 128, theo số tile của graph | 422 / 3.810 (11,08%) | 1.928.768 → 1.629.760 |
| 12 lớp pointwise Visual Wake Words có K ≤ 128, theo số tile của graph | 0 / 184 | 113.664 → 113.664 |
| Hai lớp Optdigits, mỗi M hợp lệ tính một lần cho mỗi lớp | 0 / 64 | 12.672 → 12.672 |

Trong miền đều, 32.768 kích thước chỉ có một panel cột. 49.152 kích thước khác có nhiều panel nhưng K ≤ 64. Cả hai nhóm có cùng lưu lượng. Trong 49.152 kích thước còn lại, 40.992 giảm. Ở MobileNetV2, toàn bộ phần giảm 299.008 word thuộc các op 5, 39, 43 và 47. 20 lớp pointwise MobileNetV2 và một lớp VWW có K > 128 cần chính sách tách descriptor riêng. Tần suất tile trong bảng thuộc đúng hai graph và cách chia tile đang xét. [Dữ liệu từng lớp và phép kiểm toàn miền](result.json)

Đã so số đọc A và số ghi SRAM với toàn bộ 76 phép đối chứng RTL đã lưu. Trước khi boot thêm, đã chốt quy tắc chọn hai kích thước nhiều strip chưa có trong hai tập RTL dùng để lọc. Một ca có tỉ lệ giảm đọc lớn nhất, ca kia có lưu lượng gốc lớn nhất trong nhóm dự báo hòa. Nếu cùng hạng, chọn theo M,N,K tăng dần. Hai simulator và firmware được đối chiếu SHA-256 với build đã lưu. [Log bốn lần boot](logs)

| Kích thước, polling | DMA đọc A (word) | Ghi SRAM A (word) | Chu kỳ MCU từ marker trước cấu hình đến marker sau job |
|---|---:|---:|---:|
| 16 × 25 × 65 | 1.104 → 342 | 1.040 → 284 | 15.869 → 11.498 |
| 32 × 25 × 128 | 4.096 → 4.096 | 4.096 → 4.096 | 42.924 → 42.924 |

Ở ca đầu, mức giảm là 69,02% số đọc A và 27,54% chu kỳ. Ở ca thứ hai, mỗi đoạn chiếm đủ 128 word, nên nạp đoạn mới sẽ ghi đè hết đoạn trước. Cả hai RTL khớp từng giao dịch đọc A, địa chỉ/mask/dữ liệu ghi SRAM, kết quả GEMM INT32 có dấu, số word B/C và hash đầu vào dùng cho từng cặp. Cả hai lớp Optdigits có K bằng 64 hoặc 32, thuộc nhóm có cùng lưu lượng. Các số trên phục vụ kết luận có điều kiện theo workload. Việc chọn một RTL để nghiệm thu vật lý còn phụ thuộc chi phí diện tích và timing.


Số liệu này thuộc đối chứng lịch sử H4. Xem [số đếm và trace](result.json), [quy tắc chọn ca](decision.json) và [nhật ký nén](logs). [Phép so chính của V4](../../../../report/luan-diem-compact.md) dùng cách chia đôi làm mốc.
