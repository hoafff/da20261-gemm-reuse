# Câu hỏi để chuyên gia và agent cùng review

| Chủ đề | Điểm vào | Quyết định còn cần dữ kiện |
| --- | --- | --- |
| Ranh giới compute | RTL core, 4 lane Dot4 và operand store | Số pin, đường critical và diện tích khi harden cả tile trên PDK của lab |
| System RAM | Contract P0/P1 + directed collision test | Model macro hoặc phương án banking thỏa 1RW+1R với Q hold và mask byte |
| Verification | SoC TB, monitor DMA, formal issuer E2 | Bổ sung formal cho E1, coverage và GLS khi có netlist |
| Benchmark | Ma trận 4 cỡ lô × 6 mode, thời gian từng stage | Ngưỡng hiệu quả nếu chi phí I/O thực hoặc cách dùng weights thay đổi |

Mỗi ý kiến ghi commit/profile, câu hỏi, kết luận dự kiến, bằng chứng có thể bác bỏ, phép thử và log. Người tổng hợp ghi quyết định và những profile bị ảnh hưởng.
