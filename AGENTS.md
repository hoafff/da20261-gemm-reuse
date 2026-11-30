# Làm việc trên đồ án

Đọc README, SPEC, vPlan và UPSTREAM.lock. Một thay đổi timing hoặc chức năng cần ghi profile, instance/port liên quan, testcase, lệnh và log có thể chạy lại. Dùng đường dẫn tương đối từ gốc repo trong filelist. Ghi phiên bản công cụ, hash model/ELF và đủ mode khi sửa benchmark.

- RTL hoạt động nằm trong rtl. Thay đổi module con phải xét cả hierarchy, filelist, backdoor của testbench và hợp đồng macro.
- Giữ nguyên blob của vendor và hai RTL tham chiếu. Khi đổi baseline, ghi revision và ánh xạ mới để người review tái tạo được cả hai bản.
- Dùng RUN riêng cho lần thử. Kiểm tra thay đổi theo thứ tự phụ thuộc và ghi cả kết quả kém hơn, thất bại, hoặc chờ dữ liệu lab.
- Mở review bằng câu hỏi kỹ thuật cụ thể trong docs/reviews. Chỉ push hoặc publish khi chủ repo yêu cầu.
