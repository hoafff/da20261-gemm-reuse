# Design for test

Khi lab chốt quy trình test, ghi phương án scan cho logic, clock/reset trong test mode, quyền điều khiển cổng nhớ cho MBIST và đường đọc fail status. Với phương án banked SRAM, lập mapping bank/address để chẩn đoán lỗi. Bàn giao sơ đồ test-mode, model cell scan/SRAM test, kết quả DFT rule check, báo cáo ATPG logic và kết quả MBIST. Trạng thái hiện tại là thiết kế chức năng và mô phỏng RTL.
