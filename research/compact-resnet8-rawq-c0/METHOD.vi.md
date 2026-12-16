# C0: cách đọc bằng chứng đã công bố

Gói này chỉ gồm số đo chuẩn hóa, dấu kiểm và trình kiểm số học trên
**bảng đã chuẩn hóa**. Không có thiết kế hay danh mục nguồn phần cứng,
trình chạy, hiện vật nhị phân, dữ liệu ảnh, log thô, model thư viện
hay tài liệu vật lý. Không tự tái chạy mô phỏng từ gói này.
Bộ kiểm dưới đây không thay thế đối chiếu trace vật lý đã thực hiện.

Quy ước các cạnh trong `results.json`: mốc bit tải đầu tiên được
chấp nhận có chỉ số 0; mỗi chỉ số tiếp theo là số cạnh đã trôi qua.
Ở phương án A và B, 131.072 bit payload và 32 bit trailer đều được
chấp nhận liên tục; trailer kết thúc ở chỉ số 131.103, delimiter ở
131.104. Sau delimiter, 4.096 từ SRAM được đọc/capture rồi đưa qua
CRC tại chỗ. RUN chốt ở cạnh 270.368 (tức 270.369 cạnh tính cả cạnh
0). Hai CRC được kiểm lại từ bit lấy mẫu bằng cách tính độc lập;
không dùng digest C/Q để thay thế CRC hay dùng CRC để thay đối chiếu
C/Q. Dòng bit ra gồm 32 bit EXIT, 32 bit digest và cờ đã ghi digest,
bit thấp trước. CRC là kiểm lỗi truyền/ghi đọc, không xác thực nguồn.

Cửa sổ 1 được tính từ bit vào đầu tiên qua RUN; bốn hiệu cạnh sau
lần lượt từ RUN đến bắt đầu, bắt đầu đến kết thúc, kết thúc đến EXIT
và EXIT đến bit ra cuối. Tách pin–đến–pin khỏi cửa sổ warm của
[T0](https://github.com/hoafff/da20261-gemm-reuse/tree/cae676f244054efc160e086a23a94e5d63ec41bc/research/compact-resnet8-rawq-t0);
[T1 Coffee](https://github.com/hoafff/da20261-gemm-reuse/tree/91387295b1b6ded72a51e4ecd8fe3c92dba56279/research/compact-resnet8-rawq-t1)
chỉ là tham chiếu lịch sử cho dải khác, không gộp làm hai lần đo cold.
Phạm vi giao tiếp nguồn xem
[giao thức pin gốc](https://github.com/hoafff/da20261-gemm-reuse/blob/78052111dd0b23635c515db0ab738fb2ef0bf2a8/front-end/standalone/test-plan/REPLAY.vi.md).

Kiểm tính nhất quán của gói văn bản (không chạy DUT):

~~~sh
sha256sum -c SHA256SUMS
python3 -B verify_results.py
~~~

Các SHA của lần chạy gốc chỉ nhận diện hồ sơ đã được kiểm độc lập.
Hồ sơ lần A đầu (một bit kết quả) và cặp đạt đều có dấu riêng.
Không tính một bản phát lại, một bản ghi lỗi hay một kiểm số học
offline thành lượt mô phỏng thành công.
