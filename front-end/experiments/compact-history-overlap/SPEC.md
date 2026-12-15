# Hợp đồng bổ sung của Compact history-overlap

Chỉ áp dụng khi chọn rõ `compact-history-overlap`. [SPEC chính](../../../SPEC.md) và các profile đã công bố không đổi. Các mục HO bên dưới **không** là yêu cầu mới trong bảng 95 yêu cầu chính thức.

<a id="ho-select"></a>
## HO-1 · Chọn đúng profile

Chỉ dùng TK64, A_ONLY=RETAIN_A=DMA_E1=1 và SAMEGROUP_AB=1; giữ signed32 accumulator và bốn Dot4 có đầu ra signed18. `raw` có top riêng ba pin số, không tham số profile ở top. `standalone` giữ cổng nạp, định dạng frame/kết quả và boot/check CRC của top đã công bố; không có lệnh đọc SRAM mới. Không dùng bản này như Base/TK32 hay biến thể R23. Hai filelist mặc định, top/boot, SDK, controller, reader/issuer/writer, MCU và ABI phần mềm giữ nguyên; từ mã ABI không phân biệt được lịch overlap. Ghi tên top/filelist, mode, nguồn và hash khi trình bày số liệu.

<a id="ho-join"></a>
## HO-2 · Hội tụ đúng nhóm, không tăng bộ nhớ

Sau khi chunk A đã được giữ đúng quyền sở hữu, nhóm K4 hiện tại được phép đọc A ở SRAM toán hạng 1RW và đồng thời nhận/pop B cùng nhóm vào phần B của slab. Không đọc/ghi đồng thời cổng 1RW, không tải trước nhóm kế, không thêm SRAM/port/slab hay Dot4. FF lịch sử đặt ở cạnh đang LOAD_B; cờ hiệu lực chỉ cho phép gather khi **cả LOAD_B hiện tại lẫn FF lịch sử** hợp lệ. Không dùng bit còn giữ sang nhóm khác.

Chỉ được issue Dot4 sau khi dữ liệu A đã **trả và nhận đủ mặt nạ**, B đã **pop/commit đủ mặt nạ** và khung B của chính nhóm đã chốt nhận. Nếu cùng cạnh thì chỉ issue từ cạnh tiếp theo. Nếu A xong trước, không đọc lại A trong khi đợi B. Nếu B xong trước, khóa nhận B của chính nhóm đó trong khi đợi A. Không lấy tag của nhóm kế. Reservation/return gắn đúng panel, chunk, kbase và epoch; đệm ở biên không được tạo tích ngoài miền. Tag và trật tự issue/retire, độ rộng của kết quả, quota C/ACK/DONE và hợp đồng E1 giữ nguyên.

<a id="ho-hold-reset"></a>
## HO-3 · Giữ gói khi đợi, hủy epoch ở reset

Nếu output hợp lệ mà chưa có ready, giữ data, keep, last và thứ tự; không ghi C/ACK thay cho một retire chưa xảy ra. Giao dịch đã được SRAM nhận ghi có thể còn sau reset; không suy rollback. Reset theo [CMP-BOOT-01](../../../SPEC.md#compact-integration): không bắt tay mới khi reset, hủy slab/valid, reservation, nhóm/quota, nợ DMA của epoch cũ, FF lịch sử và trách nhiệm giao tiếp; không tính lần đọc cũ chưa được retire là đã hoàn tất. Raw không hứa nội dung SRAM lúc cấp nguồn. Đường khởi động thử nghiệm không thay quy trình reset/boot chính; không công bố bao phủ mọi pha reset, lỗi hoặc toàn bộ vPlan.

<a id="ho-boundary"></a>
## HO-4 · Biên kết luận

Chỉ xét cấu hình và bằng chứng trong [vPlan bổ sung](VPLAN.md). Không thay điều kiện target, DFT, FPGA, timing, PVT, routing hay signoff của bản chính. Cấu hình opt-in không che WNS xấu hoặc trở thành build mặc định. Lợi ích chu kỳ đo từ launch→complete trên các cặp cùng ảnh; không suy tần số, thời gian thực hay công suất.
