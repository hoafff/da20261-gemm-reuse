# SDK bare-metal

Từ gốc của repo hoặc gói SDK đã giải nén, chạy ứng dụng C trên CPU RISC-V thật trong mô phỏng RTL. Lệnh sau biên dịch, link, tạo ảnh RAM 16 KiB và lấy giá trị do firmware ghi ra mailbox.

```sh
python3 -B sdk/da20261.py run sdk/examples/gemm/main.c
python3 -B sdk/da20261.py build sdk/examples/gemm/main.c
python3 -B sdk/da20261.py pack -o /tmp/da20261-sdk-r4.5.tar.gz
```

Cần Clang/LLD, llvm-objcopy và Verilator (trực tiếp trong PATH hoặc qua ic-eda). Mỗi lần chạy tạo manifest và log mới trong thư mục tạm. Tùy chọn `--out DIR` chọn thư mục mẹ, `--cache DIR` chọn cache Verilator riêng. BSP dùng RV32IC/Zicsr, ILP32 và kiểm tra giới hạn trong linker. Header `include/da20261.h` xuất API. `bsp/gemm.h` định nghĩa descriptor, kết quả, polling và IRQ. SDK mẫu chạy profile base. Runner OCR của repo dùng driver cho phép thêm ABI nghiên cứu.
