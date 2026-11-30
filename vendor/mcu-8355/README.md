# Nguồn MCU tại 8355b21

Thư mục này chứa 23 blob RTL gốc của MCU `ngobinh1/AI_ACCELATOR` tại commit `8355b21accc4675f857f009f7e14b558ae672818`. Git blob ID của từng tệp nằm trong khóa nguồn. Giữ nguyên byte và kết thúc dòng để runner kiểm được định danh trước khi dùng. [Revision upstream](https://github.com/ngobinh1/AI_ACCELATOR/tree/8355b21accc4675f857f009f7e14b558ae672818) · [Khóa 23 blob](../../reference/mcu-patches/source-lock.json)

Ngày 30/11/2026, **hoaf**, chủ dự án DA20261 (GitHub `hoafff`), xác nhận nhóm có quyền đưa 23 tệp MCU và bản tích hợp vào repo công khai này để bàn giao, báo cáo đồ án. Người xác nhận trong hồ sơ là hoaf. Repo nguồn ở revision trên chưa công bố tệp LICENSE. Tên người cấp quyền ban đầu và văn bản cấp quyền chưa được cung cấp cho bản bàn giao. Người cần quyền cho phạm vi khác nên liên hệ chủ thể quyền của MCU. [Phạm vi quyền của repo](../../LICENSE)

Để tái lập bản trong `front-end/rtl/mcu/`, trình chuẩn bị áp bốn patch theo thứ tự `integration`, `mul-consume`, `r45`, `irq-csr` vào một thư mục riêng. [Trình chuẩn bị MCU](../../reference/mcu-patches/prepare.py) · [Cách chạy](../../reference/README.md)
