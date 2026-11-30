# Làm việc trên đồ án

Đọc [README](README.md), [SPEC](SPEC.md), [vPlan](report/verification-plan.md) và [khóa nguồn](UPSTREAM.lock). Khi thay đổi timing hoặc chức năng, ghi profile, instance/port liên quan, testcase, lệnh và log có thể chạy lại. Khi sửa benchmark, ghi phiên bản công cụ, hash model/ELF và đủ các mode đã so.

- RTL hoạt động nằm trong `front-end/rtl/`. Đường dẫn `rtl/…` và `+incdir+rtl/mcu/defines` trong [filelist](front-end/rtl/soc.f) tính từ `front-end/`. Khi đổi module con, kiểm cả hierarchy, filelist, backdoor của testbench và hợp đồng macro.
- Giữ nguyên byte của MCU trong `vendor/` và hai RTL cha trong `reference/r4.5/`. Khi đổi baseline, ghi revision và ánh xạ để reviewer tái tạo được cả hai bản.
- Dùng `RUN` riêng cho mỗi lần thử. Kiểm tra theo thứ tự phụ thuộc và ghi cả kết quả kém hơn, ca thất bại hoặc dữ liệu còn chờ từ lab.
- Mở review bằng câu hỏi kỹ thuật trong [sổ review](report/reviews/README.md). Chỉ push hoặc publish khi chủ repo yêu cầu.
