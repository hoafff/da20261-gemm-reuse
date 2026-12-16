# Mô hình credit cho đầu ra C32 + Q8 trên một P0

**Kết quả mô hình, không phải RTL mới.** Đối chứng mạnh là [Qpack đã chạy](../compact-resnet8-qpack/README.vi.md): D1 **40.650 chu kỳ**, CPU Dot4 **59.028** trên cùng dải Conv0 Chelsea. D1 đã có 25.084 chu kỳ requant/ghi Q và 2.874 đọc lại/hash. Bỏ hết thời gian LAUNCH→DONE (3.826 chu kỳ) cũng chỉ là trần **9,41%** cho thay đổi ở khâu đó. Hai job dùng 13.824 MAC hữu ích, 896 context issue; 1.184 yêu cầu A/B/C, không phải 1.184 chu kỳ stall.

## Mô hình so gì?

- Từ LAUNCH, bản nền sinh lại yêu cầu cạnh một theo FIFO input 2 / output 8, 1 slot raw C, một P0, E1 tối đa một nợ đã nhận. Cả hai epoch khớp đủ 592 REQ, 592 RET, 4 ACK và 1.914 dòng ABX/epoch, bao gồm DONE ở 1.913. CPU store đầu +8 là kích thích đã hiệu chuẩn; poll, mốc setup/return và phần mềm ngoài job lấy theo lần đo, **không mô phỏng lại ISA CPU hay toàn SoC**.
- Phương án giả định vẫn ghi đầy đủ C32 rồi có thêm Q8 đóng gói. Mỗi panel trả chi phí 24 lượt đọc tham số (cache 8×3 word, 96 B), thêm một slot ghi Q, một word ghép, một lane MULH với độ trễ bằng II. Cả dải vẫn có 224/448/512 giao dịch A/B/C, thêm 192 lượt đọc tham số, 128 lượt ghi Q và **128 lượt CPU đọc lại Q thật trong mô hình**; không gộp hash vào producer. E1 dùng chung P0, ưu tiên C→Q→tham số→A/B; READY và DONE phải tính cả nợ Q. Sinh yêu cầu từ trạng thái đã cập nhật sau mỗi cạnh, không nhét timestamp DMA đo sẵn vào phương án. Giữ 2.874 chu kỳ đọc Q/hash, bao gồm vòng đọc tuần tự thực hiện trên vùng Q đã ghi trong mô hình.
- Q-cache/FIFO phải có tag epoch/panel, quyền riêng vùng tham số và Q, giữ offer đến ACK hoặc drain, không chuyển ownership trước khi Q cuối được trả. Không được công bố Q sau lỗi. Giới hạn mô hình là M=N=16, K=28 đã đệm, đúng one-MULH Conv0 đã ghim. Ca rìa ngoài miền bị từ chối ở mô hình, không phải test RTL shape lẻ.

| L=II giả định / đầu ra | Tổng chu kỳ mô hình | Kèm cộng nhạy +200 chu kỳ setup | So với D1 nền, chưa cộng +200 |
|---:|---:|---:|---:|
| 1 / 3 | 15.580 | 15.780 | giảm 61,67% |
| 8 | 17.862 | 18.062 | giảm 56,06% |
| 32 | 29.216 | 29.416 | giảm 28,13% |
| 48 | 37.350 | 37.550 | giảm 8,12%, dưới ngưỡng 10% |
| 64 | 45.540 | 45.740 | tăng 12,03% |

Chi phí mode/config mới **chưa đo**; +200 chỉ kiểm độ nhạy, không phải bảo đảm. Các mốc ở bảng không suy ra tần số chạy. Kết quả cho thấy đáng đánh giá một lane chậm, ít tài nguyên; nếu không đạt chi phí thật hoặc giữ hợp đồng dữ liệu thì dừng, không coi mô hình là bằng chứng phần cứng.

## Biên lỗi và phần chưa chứng minh

Phép kiểm khám phá 15.600 chuyển trạng thái arbiter có cận và thử giữ offer, lỗi trả về, reset ở các pha. Phép chứng riêng cho thấy **FATAL không liên quan ở chính cạnh hiện tại có thể trùng offer đã hiển thị trước cạnh**; offer đó được trả nợ một lần, halt đã chốt chặn lần mới. Trái lại, lỗi của response DMA không cấp quyền thay E1 trên chính cạnh đó. Không rollback word đã ghi và không công bố Q sau lỗi trong mô hình; chưa chứng minh biên tạo offer Q của tích hợp tương lai, ưu tiên lỗi đầy đủ, deadlock tổng quát hay signoff. Xem [chi tiết tái lập](REPRODUCE.vi.md).

[Gemmini và NVDLA đã có cơ chế bias/scale/activation trước ghi ra](../literature-inheritance/NGUON.vi.md). Đóng góp cần kiểm là điều kiện trao đổi giữa phí metadata/output/credit và thời gian end-to-end trên **một** cổng E1 trong 16 KiB, với cả raw C và consumer thật, không phải tuyên bố mới vì có requant trong phần cứng. Không đo diện tích, năng lượng, FPGA hoặc đạt 10 ns.
