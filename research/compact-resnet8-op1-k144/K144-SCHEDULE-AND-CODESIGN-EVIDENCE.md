# Compact K144: kiểm tra lịch, đối chứng CPU và phối hợp CPU–D1

**Phạm vi.** Bổ sung cho [mốc chức năng Op1 đã công bố ở `ef2844a`](https://github.com/hoafff/da20261-gemm-reuse/blob/ef2844af5bfc1c651052f1bbadb15937457bd524/research/compact-resnet8-op1-k144/K144-SMOKE-AND-SCHEDULE.md). Dùng D1 history-overlap với chế độ RAW+Q thử nghiệm tắt, trên cùng mô hình SoC, SRAM hành vi và clock mô phỏng 12 ns. Không thay RTL/SDK. Mỗi descriptor vẫn có K≤128, không cộng C tự động giữa các job. Đây là **chu kỳ mô phỏng**, không phải STA, mốc đạt 10 ns, FPGA, đo điện năng hay signoff.

Workload là conv INT8 3×3×16, N16, K144 của [MLCommons Tiny ResNet8 đã ghim](https://github.com/mlcommons/tiny/tree/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/trained_models), đối chiếu [TensorFlow Lite 2.3.1 đã ghim](https://github.com/tensorflow/tensorflow/tree/fcc4b966f1265f466e82617020af93670141b009/tensorflow/lite). Ảnh đặc trưng HWC, trọng số và hệ số đã nạp sẵn trước cửa sổ đo; layout trọng số theo từng phương án, không tính truyền lạnh. Đo từ trước chuẩn bị/tính đến sau ghi checksum của lần CPU đọc Q theo thứ tự. Tính mọi gom/đóng gói **trên SoC**, cấu hình, polling, tính toán, merge, lượng tử hóa không LUT, đọc Q trong cửa sổ. Giữ raw C signed INT32 và Q INT8 tham chiếu; đối chiếu toàn RAM 4.096 từ, DMA/ACK/APB, CPU P0 và fetch P1. EXIT chỉ để xác nhận kết thúc, nằm ngoài cửa sổ.

## 1. Op1 Chelsea: ba lịch D1 dùng cùng khuôn gom đã unroll

Cùng y=15, x bắt đầu 8; M7, M8 và M16 lấy tiền tố của cùng dải ảnh. Unroll 4 LW/4 SW, cùng bố trí PC và thuật toán gom/ghép/tiêu thụ; khác immediate hợp lệ và chọn vùng A khi ghi. **27/27 lượt qua audit độc lập**, gồm chín cấu hình ở các seed 73/17/20261; số đo lặp lại theo cấu hình, không phải ba ảnh độc lập.

| M | K128+16 | K64+80 | K72+72 | Tốt nhất so K128+16 cùng khuôn |
|---:|---:|---:|---:|---:|
| 7 | 9.429 | 9.261 | **8.989** | −440 chu kỳ (−4,67%) |
| 8 | 10.341 | **10.149** | 10.421 | −192 (−1,86%) |
| 16 | 20.002 | **19.618** | 20.163 | −384 (−1,92%) |

M16 K128+16 thêm một lệnh nạp riêng kích thước N mỗi descriptor so với mẫu 20.000 chu kỳ cũ; so trong bảng trên đúng cùng khuôn. K72+72 **thua** K64+80 tại M8/M16; không có lịch cố định thắng cả ba ca. Giữ được A khi 7×72=504 B nhưng không khi 8×72=576 B là lời giải thích phù hợp với lưu lượng, **chưa** cô lập được nguyên nhân: K64+80 và K72+72 cũng khác số chunk K64 trên mỗi panel (3 so với 4). M7 là ca sát ngưỡng, không phải trọng số mặc định của ảnh/lớp. Vòng gom tổng quát của bản trước không dùng làm đối chứng cho bảng này.

## 2. Cùng tile Op1 M16: CPU trực tiếp, hybrid và đối chứng không vùng tạm

CPU Dot4 4×4 đọc HWC trực tiếp, không tạo im2col. Hybrid: D1 tính 128 hệ số ngoài tap giữa; CPU tính 16 hệ số của tap giữa. Cặp hybrid dùng vùng tạm có **cùng binary và footprint**, chỉ đổi lịch CPU trước/sau khi chờ COMPLETE. CPU chỉ chạm halo, trọng số và vùng C riêng ngoài lock khi chạy chồng. Bản tuần tự mạnh hơn nạp C sau COMPLETE vào thanh ghi, cộng tap giữa, ghi raw C cuối và lượng tử hóa từ thanh ghi, không ghi C tạm hay đọc lại raw C cho Q. Bản này là đối chứng mạnh hơn, **không** phải thay duy nhất một biến so với cặp có vùng tạm.

| Phương án | Chu kỳ | CPU P0 đọc/ghi | DMA P0 tổng | APB tổng | P1 nhận/trả, mỗi phía |
|:--|--:|--:|--:|--:|--:|
| D1 K64+80 | 19.618 | 1.200/897 | 2.560 | 1.072 | 11.789 |
| CPU Dot4 trực tiếp, 4×4 | 36.601 | 4.976/321 | 0 | 0 | 29.000 |
| Hybrid tuần tự, có vùng tạm | 22.166 | 1.649/1.089 | 2.304 | 919 | 14.132 |
| Hybrid chạy chồng, có vùng tạm | **18.251** | 1.649/1.089 | 2.304 | 422 | 11.648 |
| Hybrid tuần tự, gộp trong thanh ghi | 20.814 | 1.536/833 | 2.304 | 920 | 13.340 |

CPU/hybrid: mỗi arm một lượt seed73 đã audit; D1 là mốc đã lặp ba seed ở trên. Khớp 256 raw C và 256 byte Q mỗi arm, cùng checksum `ee694999`. CPU trực tiếp retire 9.216 lệnh Dot4, mỗi hybrid 1.024. P0 tính theo giao dịch từ 32 bit thực, không tính EXIT; APB là tổng đọc và ghi.

- Cặp cùng binary: chạy chồng giảm **3.915 chu kỳ (17,66%)**, không giảm số từ P0. Toàn bộ 512 đọc và 256 ghi của tap giữa diễn ra khi DMA active; **156 cạnh hai bên cùng tranh quyền**, CPU được cấp 93, DMA được cấp 63 (số đếm hậu kiểm đã sửa, không chạy lại). Thời gian START→COMPLETE của D1 tăng từ 7.172 lên 7.256, trong khi cửa sổ polling của firmware giảm từ 7.210 xuống 3.232. Đây là thay đổi lịch và chờ, không phải bớt phép MAC hay mỗi lần tranh quyền tương ứng một chu kỳ stall.
- Tuần tự không vùng tạm giảm 1.352 chu kỳ và 369 giao dịch P0 so với tuần tự có vùng tạm; vẫn **chậm hơn D1 1.196 chu kỳ**. Chạy chồng nhanh hơn đối chứng tuần tự mạnh hơn 2.563 (12,31%) và hơn D1 tốt nhất đã thử 1.367 (6,97%) trên đúng tile. Nó dùng tổng **5.042** giao dịch P0, nhiều hơn D1 **4.657**; không suy ra tiết kiệm bus hay năng lượng.
- Kết quả CPU là đối với **một kernel** trực tiếp, không phải giới hạn của mọi Dot4/CPU. Không dùng việc CPU chậm hơn để tuyên bố thay đổi kiến trúc phần cứng; mọi arm chạy trên SoC sẵn có.

## 3. B giữ lại cho hiệu năng: Op2 Coffee M7

B giữ nguyên M7/N16/K144 như đối chứng M7 Chelsea, nhưng thay ảnh và operator (y=17, x=12…18). **Giữ lại cho hiệu năng, không phải dữ liệu số chưa từng xem**: các tensor đã được dùng trong bước đối chiếu số học host. Op2 dùng lượng tử hóa signed, không ReLU, zero-point đầu ra +4. Dự đoán được khóa trước khi dựng fixture hiệu năng: K72+72 nhanh hơn K64+80. Chỉ chạy một cặp seed73 và không chỉnh theo kết quả.

- **9.088 → 8.816 chu kỳ**, giảm **272 (2,99%)**, đúng chiều dự đoán. Cùng 112 raw C, 112 byte TFLite, checksum `fbd17a06`, đủ 4.096 từ RAM, hai descriptor và bốn ACK mỗi arm. DMA đọc A 392→252 từ, B576/C224 không đổi; CPU P0 945 giao dịch mỗi arm. Cùng chiều M7 Op1, ngược thứ tự M16 Op1; chỉ nói về **hai lịch** đã khóa, không thay cho đánh giá cả lớp/mạng.
- Ca này phát hiện zero-point sai (112/112 byte) và gắn ReLU sai (71/112 byte); biến thể làm tròn luôn cộng +1 lại không bị phân biệt trên **tile này**, nên không dùng làm bằng chứng đã kiểm hết trường hợp tie âm. Không kiểm tuyên bố độ chính xác phân loại.

## 4. Điều kết quả không chứng minh

Không tuyên bố split-K, hiệu chỉnh zero-point hay gộp epilogue là mới. [CUTLASS](https://github.com/NVIDIA/cutlass/blob/main/media/docs/cpp/efficient_gemm.md) đã có partition-K và giảm tổng. [Jacob et al.](https://arxiv.org/abs/1712.05877) mô tả phép lượng tử hóa affine và tách hiệu chỉnh zero-point. [DORY](https://arxiv.org/abs/2008.07127) cân nhắc chi phí partial INT32 khi chia tile theo bộ nhớ, còn [Gemmini](https://people.eecs.berkeley.edu/~ysshao/assets/papers/genc2021-dac.pdf) có scratchpad nhiều bank và accumulator rộng riêng. Không lấy số giữa các nền tảng làm mốc tốc độ ngang bằng.

Đã định lượng một miền nhỏ: chia K cho D1 bị giới hạn descriptor, chọn lịch theo kích thước, và chạy CPU/DMA song song dưới lock thật trên bộ nhớ nhỏ. **Chưa** thử mọi lịch/CPU/hybrid, chưa so hybrid trên Op2, chưa đo cả lớp, tải lạnh, năng lượng, timing hay xác minh tính mới nghiên cứu. Chưa cô lập tác động A-retention vì độ dài/số chunk có thể khác. Nếu mở rộng, so các lịch có cùng số chunk, bao gồm biên, và tính theo phân bố tile tự nhiên trước khi kết luận lợi ích ứng dụng.

### Biên nhận kiểm chứng (SHA-256)

| Biên nhận | SHA-256 |
|:--|:--|
| 27 lượt D1 tối ưu | `a07e14568aac925e988656a44f2b8c5fa04ab21f1b70f78f04b339a02cfbc7d2` |
| CPU Dot4 trực tiếp | `cf4882cb76f3aaa8272bf95bef01d8ce1f72cb4b5ead27c9e9c57faef2aaa257` |
| Cặp hybrid, hậu kiểm đếm tranh quyền đã sửa | `f1235c290bb221ba27a8c957fc802c6e487595884338c531594a597e5535a937` |
| Hybrid tuần tự không vùng tạm | `2109fe1142388503ebdcb02ea31e7b83e3acdf77f608e760d4d36187912482e7` |
| Dự đoán cho cặp giữ lại B | `680921351f9d1b985d2444cc40dd2cc37217588ea83213c9fdb2b1e5c4730cd4` |
| Kết quả cặp giữ lại B | `dd4fd7dc5bfed0c0abb61f606d930571fa8cb79e8870b2b7e6357846cb06e3a6` |

