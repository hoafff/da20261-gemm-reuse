# Kiểm phần lợi riêng của Compact trên dữ liệu chữ số thật

**Câu hỏi.** Khi giữ nguyên bộ đọc, firmware và lịch lô, xếp liền A có giảm thời gian từ lúc phần mềm gọi GEMM tới khi có nhãn so với chia đôi SRAM hay không? Nếu được tự chọn cỡ lô trong tập đã thử, bên nào nhanh hơn?

## Dữ liệu, thí nghiệm và giấy phép

Robert Duin (1998), [Multiple Features, UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/72/multiple+features), [DOI 10.24432/C5HC70](https://doi.org/10.24432/C5HC70), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Giữ [mfeat.info](../../evidence/compact/rtl-study/digits/mfeat.info) và [mfeat-fou nén gzip](../../evidence/compact/rtl-study/digits/mfeat-fou.gz). Sau giải nén, dữ liệu số giữ nguyên. [Giao thức](protocol.json) ghi URL, hash gói nguồn và tệp. Các phép biến đổi và bộ phân loại dưới đây do nhóm thiết kế cho thí nghiệm này.

- Chọn tập Fourier vì K=76 tự nhiên. Dùng đủ 76 cột, 10 lớp, 200 mẫu mỗi lớp. Lấy 150 mẫu đầu mỗi lớp để tính trung bình, độ lệch chuẩn và tâm. Quy đổi theo 24 đơn vị mỗi độ lệch chuẩn, làm tròn gần nhất, hòa về số chẵn, chặn ở ±127. Làm tròn tâm của từng lớp trên các vector nguyên. Giữ 50 mẫu cuối từng lớp, xen kẽ lớp theo vị trí trong lớp. Đây là một cách chia cố định, chưa đo độ nhạy theo cách chia khác.
- [Firmware](classify.c) tính GEMM (M,10,76), lấy lớp có điểm 2×C−bình phương chuẩn của tâm lớn nhất, ưu tiên chỉ số nhỏ khi hòa. [Oracle](run.py) tính trực tiếp tổng bình phương khoảng cách và tính riêng từng tích vô hướng. [Monitor](tb_digits.sv) kiểm từng địa chỉ ghi và kết quả, chống ghi lặp, so từng nhãn, ngắt, descriptor, WD và các marker. Chủ động đổi tích đầu và nhãn đầu ở từng cấu hình, cả bốn ca phải trượt đúng lý do.
- Cùng ảnh RAM 16 KiB và ELF trong từng cặp. A ở 0x1000, B ở 0x2000, chuẩn bình phương ở 0x2400, C ở 0x3000. Hai build đều dùng decoder Compact mới. Chỉ đổi chính sách xếp A trong bản sao include. Mỗi lô khởi động lại với dữ liệu sẵn trong RAM. N=10 cần hai panel cột. Đuôi 5 hoặc 6 hàng cần 380 hoặc 456 B, vừa Compact. Đuôi 7 cần 532 B, tràn cả hai. Đuôi 4 trở xuống vừa cả hai. Kiểm cả lô cuối không đủ hàng.
- Thử 12 cỡ lô tối đa, hai chế độ chờ và hai cách xếp, tổng 4.356 lượt khởi động chính. Mỗi lịch phải ghi đúng 5.000 word C và 500 nhãn. Các lịch lặp lại cùng mẫu, không phải 4.356 mẫu thống kê độc lập.

## Ranh giới và kết quả

`job` là chênh lệch complete−launch, `app` là marker 2−1 gồm driver, chờ, tính điểm và ghi nhãn. `boot` đếm cạnh hoạt động đầu sau reset đến exit. Số liệu cộng trên 500 mẫu. Loại trừ huấn luyện, chuẩn hóa và chuẩn bị B, truyền host, thời gian reset và gom lô. Ở lô 6 polling, job giảm 187.139 → 167.302, app giảm 310.837 → 291.000 và boot giảm 326.461 → 306.624. Lượt đọc A giảm 18.962 → 9.500. Chênh lệch 9.462 bằng 83 lô đủ × 114 word, lô cuối 2 mẫu không hưởng lợi. B và C như nhau trong từng cặp. Trên cả hai cách xếp, lô 32 có app thấp nhất trong 12 lịch thử cho từng chính sách chờ. Không thể suy chi phí tốt nhất trên mọi lịch, đặc biệt nếu phải chờ đủ lô.

Tất cả kết quả khớp oracle. Độ chính xác với nhãn UCI là **367/500 (73,4%)**, giới hạn của bộ phân loại trên phép chia này. Chưa có bằng chứng phân bố lô triển khai thực tế. [Đủ các lịch](../../report/luan-diem-compact.md#uci-fourier) · [Số đo](../../evidence/compact/rtl-study/digits/result.json) · [Nhật ký và binary](../../evidence/compact/rtl-study/digits/runs.zip)

## Tái lập

Lệnh đầu dựng lại dữ liệu, oracle, ảnh và kiểm log ngoại tuyến. Lệnh sau cần cây Git của dự án với SDK, Clang/LLD và Verilator. Chọn thư mục mới mỗi lần chạy.

```sh
python3 -B research/compact-digits/run.py
python3 -B research/compact-digits/run.py --run "$PWD/build/digits-$(date +%Y%m%d-%H%M%S)"
```
