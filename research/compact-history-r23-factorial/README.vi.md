# Compact V4 · Kiểm chức năng 2×2: lịch sử D × accumulator signed23 dùng chung đường đọc

**Phạm vi: mô phỏng RTL danh định, chưa ánh xạ, chưa đo PPA và chưa chọn vào thiết kế.** So R32 với R23-shared trong từng chế độ overlap, không đổi dữ liệu hay nhịp quan sát được. Cải thiện số chu kỳ khi bật overlap (nếu so với tắt) thuộc thí nghiệm bộ lập lịch. Không gán cải thiện đó cho việc thu hẹp accumulator.

## Cách ghép và chốt đối chứng

- Bốn cấu hình trên **cùng** bộ lập lịch D có FF lịch sử: W32off, W32on, W23off, W23on. Ở W23 chỉ thêm đúng hai patch cũ, cùng một yếu tố **thu hẹp + chọn đọc chung**, không tách riêng tác động ở thử nghiệm này. Hai thứ tự áp dụng patch cho cùng byte. Baseline nguồn `508ccd28…30cfb`; tra các manifest nghiên cứu tại main1 `8a1c587…d38a` và nghiên cứu R23 `c2d49df…1b70`. Core D = `af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f`; D+R23 = `73fb3c65dc8658023186c72d2794d306b87d531b1f01faa3dd8cc38909b473c8`. R32 nguyên, R23 dual và R23-shared không có D là dữ liệu đối chứng cũ riêng, không đếm vào bảng 2×2. D cũ khớp 9 ca theo mode; R23-shared cũ khớp 5 ca signed ở W23off.
- Tích của hai int8 từ −16.256 đến +16.384, Dot4 từ −65.024 đến +65.536 cần signed18. Với mọi tiền tố hợp lệ đến K=128, biên tổng là **−2.080.768 đến +2.097.152**. Đầu dương vượt signed22 đúng một đơn vị, nhưng cả hai vừa signed23. Hai toán hạng mở rộng dấu vào cộng signed24, kiểm lệch hai bit dấu. Đọc mã xác nhận chỉ kiểm overflow khi pha compute có p1 đang sống, lỗi ngăn commit, flush và ưu tiên chuyển FAILED; không bơm lỗi để tuyên bố đã kiểm nhánh bất thường. Chu kỳ bình thường kiểm từng giá trị thật. PACK dùng chỉ số ngữ cảnh PACK (không dùng ngữ cảnh p1), mở rộng dấu thêm 9 bit ra đúng int32 trước FIFO gốc.
- 9 ca hình dạng D và 5 ca signed cũ (hai cực trị K128, mixed-prefix, odd, wide) mỗi arm: **56 job**, không phải 56 shape/seed độc lập. Odd/wide lặp ảnh giữa hai bộ khi phù hợp thiết kế để giữ nguyên trình tự kiểm chứng. Nạp chương trình/dữ liệu qua chân boot và hai model SRAM gốc. Ảnh gửi vào là 4.097 word 32 bit (16 KiB payload + CRC32) được tuần tự hóa qua chân; gói **trả về** 65 bit gồm status 32 bit, XOR của C 32 bit và bit done. Kiểm toàn bộ C thực CPU đọc lại, thứ tự DMA và retire, tag issue/commit chính xác cách hai cạnh, delta signed18 và tiền tố từng lane kể cả lane đệm, giữ FIFO khi bị chặn và đường PACK dấu int32. Không có drive bằng hierarchy trong nhóm này.
- Warm/P0 là nhóm khác trên raw `r4_soc`: nạp SRAM đúng **một lần** ở cold init; sau đó chỉ điều khiển clk/reset, không nạp lại hoặc bẻ tín hiệu. Bốn đối chứng không cut trước. Chỉ hai cấu hình **on** chạy đúng một cut nếu khớp witness công bố. Không ép một cut cho off hoặc gọi đó là boot chân. Không locked/protected/scenario bơm lỗi.

## Kết quả rút từ trace

Mỗi arm có cùng bộ đếm sau, đã tính riêng các ca lặp theo kịch bản:

| Mỗi arm | 9 shape D | 5 ca signed |
|---|---:|---:|
| Job | 9 | 5 |
| C retire và CPU đọc lại | 969 | 529 |
| DMA retire | 5.301 | 3.645 |
| Tag issue–commit (2 cạnh) | 4.313 | 2.632 |
| Delta lane và prefix (mỗi loại) | 17.252 | 10.528 |
| Cạnh giữ packet đầu ra khi đang PACK | 1.606 | 868 |
| Cạnh PACK giữ đầu vào vì FIFO đầy | 1.481 | 797 |

Hai mức width cho cùng chu kỳ và trace được qualification trong từng mode. Ví dụ 8×32×64 off→on 3.804→3.164 cạnh trên **cả hai** độ rộng; 1×10×32 555→528. Trong các arm bật, kiểm 454 nhóm A tới trước, 66 nhóm B tới trước và 61 nhóm tới đồng thời trong hai bộ. K128 max là +2.097.152, min là −2.080.768. Giữ packet đầu ra khi PACK khác với FIFO đầy chặn PACK; hai bộ đếm không cộng.

Hai control tắt giống nhau và không cắt; hai control bật khớp đúng witness đã ghi. Cắt tại lượt chấp nhận đọc B **0x20a8**, cạnh 1079, sau cạnh xuống +1 ns; CPU và DMA đã tranh P0 trước đó, không cần cùng tranh ở đúng cạnh cut. Hai trace warm khớp toàn bộ trace bật D đã công bố. Trong epoch cũ, 267 lượt đọc nhận nhưng chỉ 266 retire (128 A + 138 B), đúng một B chưa retire và không được tính là response thành công. Có 64 C cũ đã retire và một ACK, không có complete, không kiểm rollback hay đọc lại C cũ sau reset. Epoch mới retire 138 A + 292 B, 112 C đúng từng giá trị và CPU đọc lại 112 C + 2 guard, hai ACK, một complete, mailbox `fffe8da0` / EXIT 0. Bốn cạnh lấy mẫu reset thấp, sau đó nhả qua hai mẫu đồng bộ. Đây không phải độ rộng xung tối thiểu hay bằng chứng trên silicon.

## Giới hạn và tái lập

Không suy equivalence mọi trạng thái, mọi kích thước, hoặc toàn bộ vPlan/UVM. Không dùng các phép thử trước sửa bộ đếm quan sát để cộng số lượng; xem `MONITOR_CHANGE.txt`. Không thêm phiên bản kiến trúc khác, không RTL phát hành, không push. Chưa tổng hợp, STA, placement, routing hoặc suy area/điện năng/tần số cho hồi quy 2×2.

Đặt baseline có đúng hai manifest 35+38, dùng Verilator 5.055 devel `v5.054-621-gdca5d296d`, Python 3.12 và đúng module macro gốc. Các lệnh kiểm bên dưới **bắt buộc** dùng `D_OLD` (raw output `integrated/` của phép thử D) và `R23_OLD` (raw output `proof/` của phép thử R23 cũ). Hai bộ raw không nằm trong các gói text công bố; dùng bản raw đã lưu riêng hoặc tái tạo bằng recipe lịch sử đã ghim. Không dùng ảnh khác để thay đối chứng. `run_raw.py` chỉ được chạy sau khi `check_pin.py` xong; đối chứng warm công bố đi kèm dưới dạng manifest/chỉ số, không cung cấp raw archive. Gói này có tất cả patch text đã công bố cần cho ghép, pin script/oracle, runner warm và kết quả rút gọn; không có ảnh firmware binary, log thô hay model vendor.

```sh
sha256sum -c SHA256SUMS
python3 -B compose.py "$REPO/front-end/rtl/compact/r4_core.sv" sources/pilot sources/history sources/r23
python3 -B run_pin.py "$REPO" pinned
python3 -B check_pin.py pinned "$D_OLD" "$R23_OLD" > pin-local.json
diff -u pin-evidence.json pin-local.json
python3 -B run_raw.py "$REPO" raw pin-local.json
diff -u warm-evidence.json raw/evidence.json
```
