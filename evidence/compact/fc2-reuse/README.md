# Khi nào đáng để MCU tự xếp W2 cho lớp FC2?

**Từ ảnh đơn thứ 11 trong cùng một lần boot**, phương án accelerator chạy FC1 và CPU Dot4 chạy FC2 ít chu kỳ hơn dùng accelerator cho cả hai lớp. Kết quả này giả định ban đầu chỉ có W2 row-major dùng được, MCU được cấp thêm 320 B RAM, và các ảnh dùng cùng một bộ trọng số. Lần dùng đầu cộng với **10 lần dùng lại** là đủ trong firmware xử lý chuỗi đã đo. [Kết quả của từng chuỗi và sáu lần boot ở biên](result.json)

| Chính sách cho cả 1.797 ảnh | Số lần MCU xếp W2 | Chu kỳ từ nhả reset tới thoát, cộng trên 58 chuỗi | Chênh so với toàn IP |
|---|---:|---:|---:|
| Accelerator cho cả hai lớp | 0 | 9.105.990 | Mốc |
| CPU FC2 với W2T đã sẵn | 0 | 8.784.327 | Tiết kiệm 321.663 |
| CPU FC2, MCU xếp một lần mỗi chuỗi | 58 | 8.895.861 | Tiết kiệm 210.129 (2,31%) |
| CPU FC2, MCU xếp lại trước mỗi ảnh | 1.797 | 12.238.161 | Tốn thêm 3.132.171 |

Mỗi chuỗi có 30 hoặc 31 ảnh khác nhau. 57 chuỗi sau pilot dùng các ảnh còn lại theo thứ tự tập UCI. Vùng W2T ban đầu của đường cold chứa phần bù từng byte của W2T đúng. Ảnh RAM cold và ảnh RAM toàn IP giống nhau ngoài word mode. Chương trình MCU chép từng bitmap từ vùng đã nạp trước, chạy pipeline Optdigits, phát nhãn rồi xử lý ảnh kế. Cùng một ELF và executable RTL, một SRAM toán hạng và tám bank RAM hệ thống. Mỗi prefix tính từ trước khi chuẩn bị weight tới marker nhãn của ảnh tương ứng. Bộ đếm reset tới exit gồm cả lần phát nhãn cuối.

Khoảng chuẩn bị đầu chuỗi trên mọi nhóm là 1.947 chu kỳ ở đường cold và 24 ở đường warm, chênh **1.923 chu kỳ**. Mỗi ảnh chạy warm tiết kiệm **179 chu kỳ** so với toàn IP. Cả 58 bộ prefix đều đo được chênh lệch `T_IP − T_cold` bằng **−133** chu kỳ sau 10 ảnh và **+46** sau 11 ảnh. Sáu boot kết thúc thật sau 10 hoặc 11 ảnh tại ba offset 37, 637 và 1.437 xác nhận hai chênh lệch đến tận khi thoát. Firmware chuỗi có binary và cách điều phối riêng. Phép đo trước trên firmware một ảnh mỗi boot cho mức tiết kiệm warm 146 chu kỳ. [Ranh giới và firmware một ảnh](../layer-dispatch/README.md)

Testbench so đúng địa chỉ, byte-enable và giá trị của 80 lần ghi word mỗi lần xếp W2T, rồi đọc cả 80 word từ mảng SRAM trước FC2. Mỗi ảnh được kiểm năm tensor, nhãn xuất, số job và DMA theo lớp. Bốn ca đối chứng gồm W2T lỗi ở mode warm, W2 gốc lỗi ở mode cold, cùng W2 gốc lỗi nhưng mode warm qua, và sửa oracle FC2 ở ảnh thứ 11. Ba ca cố ý lỗi dừng đúng điểm dự kiến. Kết quả 260 boot đã chạy lại từ build mới, JSON trùng từng byte với SHA-256 `8d2915227de5d80b0556e0afbd6c1ca47007ca13d30646c455f8541c2fc8386a`. Log, hash đầu vào, phiên bản công cụ và ELF có trong [gói thực nghiệm](boots.tar.gz).

Tài liệu XNNPACK của TensorFlow mô tả lưu static weights đã pack và chi phí bộ nhớ. Trong bản 2.18, lookup theo nội dung còn có thể pack vào buffer tạm trước khi tra cache. Vì vậy nghiên cứu này đếm các lần **thực sự ghi W2T**. Chi phí host chuyển 320 B, năng lượng và thời gian trên silicon vẫn cần số đo riêng. [Mục “Using the XNNPACK weights cache” của tác giả](https://github.com/tensorflow/tensorflow/blob/v2.18.0/tensorflow/lite/delegates/xnnpack/README.md#using-the-xnnpack-weights-cache)

Kiểm lại từ gốc repo bằng hai lệnh sau. Lệnh đầu dựng lại ảnh RAM và kiểm log. Lệnh thứ hai biên dịch firmware, simulator và chạy toàn bộ thí nghiệm.

```sh
python3 -B research/fc2-reuse/run.py --review evidence/compact/fc2-reuse
python3 -B research/fc2-reuse/run.py --out runs/fc2-reuse-repeat --workers 2
```
