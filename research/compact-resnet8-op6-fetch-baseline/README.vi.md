# Op6: mốc đối chiếu nạp lệnh khi GEMM đổi quyền truy cập SRAM

**Kết luận.** Trong 10 lượt chạy có khởi động thành công, cả 40 lần bắt đầu hoặc hoàn tất tác vụ GEMM đều giữ cùng thứ tự: ngừng phát yêu cầu nạp lệnh ở cạnh đổi quyền, chấp nhận địa chỉ khởi động lại ở cạnh kế, rồi nhận và sử dụng lệnh sau một cạnh nữa. Đây là yêu cầu để so với bản tối ưu sau này. Chưa thay RTL và chưa chứng minh SoC đạt 10 ns.

## Quan sát trên SoC

Mô phỏng RTL hai trạng thái bằng Verilator, chu kỳ danh nghĩa 12 ns, seed 73. Mỗi bản U1 và U2 chạy bốn tổ hợp Chelsea/Coffee × FTX/FMA, một lần reset giữa lúc đọc kiểm tra rồi nạp lại và hai lần phải từ chối khởi động (sai CRC, sai ký hiệu kết thúc). Cả 14 lượt đều khớp kết quả tại chân của bản tham chiếu. Hai bản cho cùng dữ liệu ở 102 trường quan sát trên 7 cặp thử, gồm 110 300 cặp cạnh hoạt động tính cả phần truyền kết quả và chờ sau đó.

Bảng tính **cho một lần khởi động thành công**, từ cạnh lên đầu tiên thấy tín hiệu chạy đến **trước** cạnh đầu tiên thấy kết quả hợp lệ. P0 là cổng dùng chung CPU/DMA; P1 dành cho nạp lệnh.

| Số đếm trong cửa sổ trên | FTX | FMA |
| --- | ---: | ---: |
| Cạnh hoạt động | 19 466 | 25 591 |
| P1 chấp nhận yêu cầu | 15 112 | 13 582 |
| P0 truy cập SRAM | 2 882 | 1 858 |
| P0 ghi đồng thời P1 đọc, khác từ nhớ | 669 | 547 |
| P0 ghi trùng từ P1 yêu cầu đọc | 0 | 0 |
| Yêu cầu P1 bị từ chối do quyền hoặc phạm vi | 0 | 0 |

- **Khởi động:** P1 chấp nhận địa chỉ 0 ngay ở cạnh đầu, dùng lệnh ở cạnh +1; thanh ghi IF/ID hợp lệ ở +2.
- **Đổi quyền:** tại cạnh 0, bỏ phản hồi cũ nếu có và chặn lệnh trẻ ở ID/EX. P1 chấp nhận địa chỉ cần nạp lại ở +1, dùng lệnh ở +2 và IF/ID hợp lệ ở +3. Lần hoàn tất thứ hai của FTX trùng cả phản hồi P1 cũ lẫn xác nhận ghi CPU. Với FMA, lần này trùng lúc pipeline đang dừng. Không thấy chuyển hướng độc lập khác trong phạm vi ±1 cạnh quanh 40 lần đổi quyền.
- **Độ nhạy:** bộ kiểm tra phát hiện 13/13 sai lệch cố ý trên bản sao dữ liệu quan sát. Không sửa thiết kế để tạo lỗi.

## Thử riêng các ca còn thiếu

Bài thử bốn trạng thái bằng Icarus chỉ ghép khối nạp lệnh với bộ điều phối SRAM. Mỗi mô hình nhớ chạy cùng 29 cạnh. Hai ca ghi trùng từ, một ngay sau khi bộ thử kích tín hiệu xóa luồng nạp lệnh (flush) và một khi chuyển hướng, đều làm P1 chờ đúng một cạnh, sau đó đọc lại đúng địa chỉ và nhận từ mới. Đọc cùng từ hoặc ghi khác từ không gây chờ. Reset hủy phản hồi đang chờ; một phản hồi lỗi quyền bị loại khi bộ thử kích flush trong lúc khóa vẫn bật. DMA không hoạt động trong thử nghiệm này. Không suy ra các tổ hợp điều khiển đặt tại cổng vào của khối đều xuất hiện trên SoC.

Mô hình logic và bản OpenRAM tương thích cho cùng kết quả quan sát. Bản tương thích chỉ thay đổi vị trí của một dòng khai báo. Bản OpenRAM gốc không qua bước dựng mô hình của Icarus (32 lỗi), nên không tính là lượt chạy đạt. Hai lần thử đầu dừng ở cạnh 17 vì bộ kiểm tra yêu cầu nạp từ thứ ba khi hai vị trí đệm đã đầy. Hai lần sửa chỉ chỉnh kỳ vọng của bộ kiểm tra; giữ nguyên kích thích và RTL.

X/Z chỉ dùng trên dữ liệu đầu vào không được chọn. Kết quả không chứng minh tương đương tổng quát, thời gian vật lý hay mức tiêu thụ điện. `RECEIPTS.tsv` ghi mã băm của hồ sơ kiểm tra, không kèm hiện vật để tự chạy lại.
