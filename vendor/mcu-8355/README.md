# Nguồn MCU tại 8355b21

Thư mục này chứa 23 blob RTL gốc của MCU `ngobinh1/AI_ACCELATOR` tại commit `8355b21accc4675f857f009f7e14b558ae672818`. Git blob ID của từng tệp nằm trong khóa nguồn. Giữ nguyên byte và kết thúc dòng để runner kiểm được định danh trước khi dùng. [Revision upstream](https://github.com/ngobinh1/AI_ACCELATOR/tree/8355b21accc4675f857f009f7e14b558ae672818) · [Khóa 23 blob](../../reference/mcu-patches/source-lock.json)

Khi tái lập bản MCU tích hợp từ nguồn gốc, trình chuẩn bị tạo một thư mục CPU riêng rồi áp các patch tích hợp, giữ kết quả MUL và cập nhật fetch r4.5 theo thứ tự. Bản MCU nguyên gốc vẫn dùng được cho các ca đối chứng. [Trình chuẩn bị MCU](../../reference/mcu-patches/prepare.py) · [Cách chạy](../../reference/README.md)
