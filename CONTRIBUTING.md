# Hướng dẫn review

1. Từ gốc repo, chạy `make check audit`. Chọn một khối hoặc một yêu cầu để review. [Báo cáo cho đối tác](report/README.md) · [SPEC](SPEC.md) · [vPlan](report/verification-plan.md)
2. Trong bản đề xuất ghi câu hỏi, file/instance sở hữu, giả thuyết có thể bác bỏ, tham số giữ cố định và cách đo. Ví dụ kiểm ảnh hưởng của A reuse bằng cặp Reload/Retain có cùng TK64/E1.
3. Thay đổi RTL kèm filelist, ràng buộc hoặc test liên quan. Thay đổi SDK kèm ELF, map, giới hạn SRAM và oracle. Với physical design, nêu PDK, corner, cell/macro version và chính xác flow đã chạy.
4. Gửi cho chủ repo diff, commit, lệnh tái lập, log, các cấu hình pass/fail và mục chưa đo. Bảng kết quả độc lập cần có mọi mode đã so. Các quyết định kỹ thuật có thể ghi tại [sổ review](report/reviews/README.md).
