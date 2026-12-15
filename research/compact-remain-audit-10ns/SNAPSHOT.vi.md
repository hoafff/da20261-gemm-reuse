# Giả thuyết: chụp C cũ khi chuyển p0 sang p1

**Trạng thái: mô hình cục bộ, chưa có bản RTL, chưa đo PPA.** Không dùng D1local đã bị loại làm nền. Điểm tựa là r4_core.sv của D1base (SHA-256 af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f). Không đổi E+2 hay thêm tầng pipeline.

## Giao kèo và câu hỏi bác bỏ

- Dòng 207–243: C có 16 context × 4 lane × 32 bit. Đường hiện tại đọc accum[p1_tag.ctx] rồi cộng sums signed, kiểm tràn trên 33 bit. Tách chọn context khỏi cạnh commit: lấy bản sao bốn lane của accum[p0_tag.ctx] cùng cạnh chốt sums. Kiểm cách tính, mở rộng dấu và overflow giữ nguyên. Không bỏ kiểm tra để rút timing.
- Dòng 245–276: điều kiện chụp phải trùng p1_ready && p0_live && rst_n && !flush. Nếu p1 đứng thì giữ bản sao, lúc không live thì dữ liệu bất định không được ảnh hưởng quan sát chức năng. Dữ liệu không cần reset riêng chỉ nếu chứng minh được tính che bằng valid. Thanh ghi phụ có chi phí 128 bit định danh payload; chưa tính lựa chọn giữ hay dây.
- Dòng 310–371: orphan chặn live ngoài compute; pipeline_fault chặn trùng p0/p1, nhầm slab/chủ sở hữu, phát trùng pending, mất thứ tự, tràn và sai trạng thái cuối. flush và fatal phải giữ nguyên. Trên cạnh chuyển hợp lệ, CLEAR_C không đồng thời ghi C vì khác pha. Nếu đồng thời commit p1 cũ, context đó phải khác p0 nên dữ liệu vừa chụp vẫn bằng giá trị C sau cạnh. Cạnh giữ không commit. Khi reset hoặc flush, không dùng lại snapshot cũ.
- Với bất biến “p1_live kéo theo snapshot bằng toàn bộ bốn lane C đang chọn”, kết quả cộng và tràn khi p1_live phải giữ nguyên. Không được dựa vào giả định không bao giờ overflow. Nếu khung RTL cho phép nguồn ghi khác, thanh ghi thay đổi ngoài tiến trình đang mô hình, hoặc tag đổi khi valid đứng thì bác bỏ. Không bao gồm can thiệp từ ngoài vào dữ liệu C giữa hai cạnh.
- Khối kiểm giữ các điều kiện fault dạng Boolean; gom các nguyên nhân khác vào ext tự do (kể cả sai owner/pending và lỗi khung). Vì vậy **không** tự chứng minh máy trạng thái owner/order/clear, hợp lệ của giao dịch hay ánh xạ source → gate. Không có kiểm bốn trạng thái X/Z, reset vật lý, LEC, hay số học toàn SoC trong phép chiếu này.

## Đã kiểm và chưa kiểm

snapshot_check.py kiểm quy nạp một bước trên 6 lớp trạng thái × 7 biến Boolean × 16² cặp context = 196.608 trường hợp trừu tượng, không phải test RTL. Mỗi lane là token (context, lane, phiên bản) khác sau ghi; giá trị dữ liệu được xem như ký hiệu. Mô hình nới lỏng có 5.056 lần chụp, trong đó 960 lần đồng thời commit, và 1.984 trường hợp giữ `p1_live`.

**Cả 1.984 trường hợp giữ đều không thể tồn tại qua cạnh trong RTL D1base với điều khiển nhị phân.** Khi không reset và không có lỗi, `p1_live` đòi hỏi `compute` để không thành `orphan`; `compute` kéo theo `chunk_phase`, từ đó `chunk_matches`, `c_matches` và `c_owned` phải đúng để không phát `ownership_fault`. Vì vậy `commit_ready = 1`; nếu mất quyền, `fatal_now` xóa pipeline thay vì giữ (dòng 76–79, 91–92, 233–239, 244–259, 312–321, 369–371). Biến `ext` tự do không bắt buộc quan hệ này. Các ca giữ và đối chứng bỏ giữ chỉ kiểm một mở rộng giả định, không phải bằng chứng thực thi stall trên RTL. 5.056 và 960 cũng là số đếm của mô hình, không phải số chuyển hợp lệ đã chứng minh trên RTL.

Hai đối chứng đơn giản chỉ ra: trùng context không bị chặn có thể dùng C cũ thay vì C vừa cập nhật; chụp khi hold có thể ghi đè sai ngữ cảnh. Kiểm lịch phát liên tục 1–16 vị trí, tổng 136 vị trí, cho E+2 khi không stall; không chứng minh độ trễ trên RTL khi có lỗi, flush hoặc gián đoạn. Không vượt quá pha giả thuyết nếu chưa kiểm owner và bốn trạng thái trực tiếp theo source.

## Tiêu chí dự kiến trước vòng sau

1. Kiểm nguồn và thuộc tính tuần tự độc lập, bao gồm mọi lane, K-tail, reset/flush và ngắt quãng. Chặn nếu khác commit, dữ liệu, tràn, ưu tiên lỗi, owner, ACK hoặc trễ yêu cầu. Giữ thanh ghi mới ngoài đường tạo quyết định valid và không để commit lệch một cạnh.
2. So D1base đối đầu cùng TK64, R32, chín macro, cùng công cụ, cả hai map ở 10.000 ps (10 ns); giữ ràng buộc thật. Đặt trước mức tăng area standard-cell tối đa 1%, không tăng footprint SRAM. Chỉ là đề xuất gate, không phải kết quả tổng hợp.
3. Đo riêng cả đường p0 tới snapshot, snapshot tới commit và phân phối commit tới accum; so cả WNS, TNS, hold, reset, P0/P1 và SRAM22. Không chọn nếu chỉ chuyển vi phạm sang nhóm mới, gây hồi quy ngoài ngân sách đã chốt, hoặc hiệu quả dựa trên ngoại suy vượt cap/slew. Kiểm tra độ nhạy bố trí trước bất kỳ kết luận khái quát. Không đồng nhất số liệu placement với sign-off.
