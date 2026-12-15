# Đăng ký trước: C cũ tại cạnh p0 → p1 của Compact D1

Phạm vi duy nhất: SHA-256 r4_core.sv af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f, cấu hình D1 32 bit đã dùng trong thử nghiệm 10 ns trước (không áp dụng bản remain). Không thay RTL, không dựng netlist, không chạy placement mới ở bước này. Chỉ nghiên cứu cá nhân.

Giả thuyết: lưu 4 lane C cũ theo tag p0 ở chính cạnh chốt tổng vào p1, không thêm cạnh, vẫn dùng cùng luật overflow/fatal và ghi. Giá trị snapshot không cần xác định khi không có p1_live nếu mọi quan sát được chặn. Cần chứng minh điều này kể cả khi cổng vào hợp lệ nhưng pipeline, trạng thái lỗi, tín hiệu ra hay nhánh ghi khác đọc giá trị đó.

1. Tìm mọi đường đọc/ghi accumulator và mọi phủ định hợp lệ; nêu rõ va chạm commit cùng ngữ cảnh, cấp phát/clear, đóng khung, reset, lỗi, đóng băng, điều kiện đổi tag; thử bác bỏ với đối chứng bỏ guard. Không coi 1.984 trạng thái giữ trừu tượng trước đây là trường hợp RTL đã chạy.
2. Viết mô hình kiểm tra chuyển trạng thái SMT-LIB bit-vector và kiểm tra độc lập bằng libz3 sẵn trên máy. Không viện dẫn lần chạy RTL. Chứng minh quy nạp trên trạng thái điều khiển nhị phân sau reset, tách phạm vi X và trạng thái hỏng; kiểm tra đường số có dấu, 4 lane, quy tắc fatal, latency e+2 trên đường tiến hợp lệ. Nếu không đủ bất biến hoặc có phản ví dụ thực thì dừng, đưa dấu vết và không chọn. Không thay quy tắc khi biết kết quả.
3. Đọc dữ liệu timing đã có của D1base, tìm ngân sách p0 / đường chọn C; định lượng lớp fan-in/endpoint, ngưỡng cần thử với công cụ vật lý. Không dự báo WNS hay Fmax khi chưa có bản chụp mới được tổng hợp. Nếu sau này làm thử, cần giữ chu kỳ, không thêm cổng, không quá +1% diện tích standard-cell cả SoC so với D1base, không xấu hơn WNS/TNS, giữ hold, SRAM và tín hiệu điều khiển; cùng điều kiện SDC 10 ns.
4. Đóng gói tài liệu, dữ liệu dẫn xuất rút gọn và công cụ kiểm tra không chứa RTL, thư viện hay PDK. Lưu hạn chế, không ký duyệt sản xuất, không đẩy git.
