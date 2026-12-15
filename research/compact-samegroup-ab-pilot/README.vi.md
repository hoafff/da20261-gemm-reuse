# Compact V4 · Thử chồng nạp B và gom A cho cùng một nhóm K4

**Vượt cổng chức năng và chu kỳ danh định, chưa chọn RTL phát hành.** Biến thể không dùng A/B ping-pong hoặc tải trước nhóm kế, không thêm payload hay cổng SRAM. Trong TK64/A_ONLY, luồng B lấy từ FIFO vào slab B; cùng lúc cổng SRAM toán hạng 1RW có thể đọc A, khi A của chunk đã nạp xong. Mỗi nhóm giữ nguyên owner/panel/chunk/kbase. Khi A hoặc B xong trước, phần đã xong được giữ, B không nhận thêm sau nợ cuối. Chỉ ISSUE sau khi cả hai phía commit đủ lane/mask, tag đúng và hết nợ đọc/FIFO. Không forward cùng cạnh. Dùng lại response tag, bitmap/phần giữ của hai slab và b_written; thêm **một bit scheduler a_started**, không thêm data/valid storage ở bus hay ping-pong. Không sửa giao diện SoC, DMA/E1, FIFO capacity, 4 Dot4, writer hoặc 512 B SRAM. Khi tắt mode hoặc A_ONLY=0, hành vi LEGACY theo nhánh cũ; không tuyên bố chứng minh cho mọi trạng thái.

## Nguồn và đối chứng

- Baseline Compact V4 `508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb`, core blob Git `49a7d9c7d9b8b959cd64901cc9daf3ce875ba927` / SHA256 `81379e0fa3f1045d7e8af2fb5ce3aa39a1cddca241f4c8f22191fee4540f9500`. SHA256 core thử `295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897`. Kiểm toàn bộ 35+38 đầu vào ghim và hai file SoC/fabric sinh ra; hai model SRAM thật ở mức chức năng. Verilator 5.055 devel (v5.054-621-gdca5d296d), seed 73, hai trạng thái.
- A = reference nguyên trạng. B = candidate SAMEGROUP_AB=0. C = cùng candidate với SAMEGROUP_AB=1. Wrapper tích hợp thử chỉ truyền giá trị tham số, cùng ảnh RV32I polling truyền qua chân, cùng reset, dữ liệu, 1RW và Toplevel có boot kiểm CRC. **A và B trùng byte ở log pha và giao dịch thuộc chín hình dạng**; không bỏ trừ overhead của ứng viên từ kết quả.
- Báo cáo khả thi `6d633b1d…`, replay `5ca61964…`: kiểm độc lập SHA archive, 4 kiểm điều kiện đúng và 2 ca dự kiến bị loại ở **mô hình cạnh** (FIFO rỗng không bypass, một cổng không R/W đồng thời). 271 nhóm baseline mô hình hóa 239 A-first/32 B-first/0 tie. Mô hình cửa sổ cố định không phải số đo tăng tốc. Ví dụ 1×10×32 dự báo 48 cạnh cục bộ, thực nghiệm job chỉ giảm 27 cạnh vì các pha tương tác.
- Warm reset có kiểm riêng ở **native unit**, trước cạnh nhận A, trước B-last, và trước join đồng thời; không trộn với số chu kỳ tích hợp. Native B gap 0/1/5 cho B-first/tie/A-first, ký dấu hai cực tích −128×−128 và −128×127, làm chờ output bằng `ordy=0`, kiểm data/keep/last giữ nguyên; cả 3 ca hủy chạy lại đúng kết quả trên dữ liệu khác, không ghi trực tiếp SRAM. Native candidate-serial và A_ONLY=0 cũng pass ca scalar hợp lệ. Không có reset tích hợp lúc DMA bận, cố ý sai frame phần cứng, fault/locked-C, thay đổi lỗi hệ thống, hay chứng minh 4-state trong gói này.

## Đo từ cạnh launch đến trước complete

| M×N×K | Reference | Candidate-serial | Candidate-concurrent | Giảm so với serial |
|---|---:|---:|---:|---:|
| 8×8×64 | 1161 | 1161 | 1001 | 13,78% |
| 8×32×64 | 3804 | 3804 | 3164 | 16,82% |
| 1×10×32 | 555 | 555 | 528 | 4,86% |
| 7×16×73 | 2665 | 2665 | 2313 | 13,21% |
| 16×25×65 | 15460 | 15460 | 14388 | 6,93% |
| 1×1×1 | 24 | 24 | 21 | 12,50% |
| 7×16×74 | 3024 | 3024 | 2672 | 11,64% |
| 1×7×3 | 65 | 65 | 62 | 4,62% |
| 7×1×3 | 82 | 82 | 74 | 9,76% |

Mỗi nhánh gồm chín job: **969** word C đúng phép toán signed độc lập Python, khớp lần ghi và lần CPU đọc lại **dữ liệu SRAM thật sau hoàn tất**, không chỉ XOR mailbox. Xác nhận 5.301 DMA retire gồm 1.786 đọc A, 2.546 đọc B và 969 ghi C, thứ tự đúng theo địa chỉ/word, kiểm data từng response đọc, strb 0/0xf và không nợ hoặc response thừa; 22 panel ACK sau khi toàn bộ C của panel đã retire. Kiểm chính xác trình tự 311 nhóm (panel, K64 chunk, K4 group), 2.268 yêu cầu/response SRAM toán hạng đúng địa chỉ và cạnh, 4.313 lần issue/commit đúng số và độ trễ hai cạnh. Không tuyên bố theo dõi từng tag context bên trong hoặc từng tổng tiền tố accumulator. C ghi nhận 276 A-first, 34 B-first, 1 tie; 841 cạnh B-pop cùng A-request, 659 cùng A-response. Gói pin 65 bit tiếp tục khớp từng job. 1×1×1 không phải đối chứng “không lợi ích”: đây là chồng **cùng** nhóm, không cần nhóm sau.

Median năm hình dạng phi scalar gốc **13,21%**; tất cả 9 phép thử không xấu đi. Chỉ đạt cổng chu kỳ **danh định**, chưa thử theo cặp các lịch P0/CPU contention, writer backpressure tích hợp cưỡng bức, nhiều seed, VPLAN/UVM đầy đủ, formal LEC hoặc signoff. Tăng cơ hội chuyển mức không suy điện năng. Chưa đo area, WNS, Fmax hoặc silicon; không chuyển số chu kỳ giảm thành tỷ lệ performance vật lý. Giữ dạng nghiên cứu. Môi trường ngắt giữa lô C; hai log đã xong giữ nguyên, bảy lượt còn thiếu tiếp tục bằng chính executable đã build. Không sửa ứng viên/ảnh.

## Tái lập scratch

Cần Python ≥3.10, Verilator --binary --timing, make/C++ và bản nguồn nói trên. Khởi tạo một thư mục thử bằng gói này; chỉ lưu patch/code tạo ứng viên, không chứa RTL full, log thô, firmware nhị phân hoặc vendor source. Đặt REPO tới checkout ghim, ARCHIVE tới hai JSONL phase baseline đã công bố:

```sh
sha256sum -c SHA256SUMS
d=$(mktemp -d)
python3 -B independent_edges.py "$ARCHIVE"
python3 -B candidate.py "$REPO/front-end/rtl/compact/r4_core.sv" r4_core_candidate.sv
bash native.sh "$REPO" "$d/native" | diff -u native-evidence.txt -
python3 -B integrated.py "$REPO" "$d/integrated"
python3 -B verify_integrated.py "$d/integrated" | diff -u evidence.jsonl -
```

Khi phiên bản công cụ khác, ghi nhận thời gian/seed/hành vi đích, không sửa chữ ký tham chiếu cho qua. Không dùng các log của thử nghiệm này để quảng bá hoàn tất layout/GDS.

