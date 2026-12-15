# Compact V4 · Quyết định nghiên cứu và bằng chứng

**Giữ RTL phát hành hiện tại.** R23-shared là ứng viên giảm diện tích; lịch cùng nhóm K4 bản D là ứng viên giảm chu kỳ. Hai hướng được đo riêng và sau đó đối chứng khi ghép; bản ghép chưa qua cổng timing sau placement. Điều kiện chung của câu hỏi là bốn Dot4, 512 B SRAM toán hạng một cổng và 16 KiB SRAM hệ thống. [Đặc tả](../SPEC.md) · [Luận điểm giữ A và các đối chứng gốc](../report/luan-diem-compact.md)

## R23-shared: diện tích giảm, định thời tùy phạm vi đo

Với tối đa 128 tích INT8 có dấu trong đúng context, tổng dương có thể tới +2.097.152: 22 bit có dấu thiếu đúng một đơn vị, 23 bit đủ. R23-shared thu hẹp bộ tích lũy và dùng chung đường chọn đọc cho cộng dồn/PACK, vẫn trả C 32 bit. Năm cặp dual/shared không đổi chu kỳ; core shared giảm **15,96% diện tích standard-cell so với core gốc**, không tính SRAM. [Cận số học](compact-narrow23/README.md) · [Đối chứng core](compact-accumulator-shared/README.md)

Ở **toàn `r4_soc`**, tổ hợp hai thay đổi giảm **7,52% diện tích standard-cell**. Màn đo chưa có dây và dùng các góc PVT pha trộn cho WNS setup **−197,505 → −206,083 ns**, dù đường hồi tiếp bộ tích lũy tốt hơn 10,452 ns. Trong **phép thử khác** sau placement và sửa cây reset theo cặp, WNS nhóm clk của R23-shared tốt hơn R32 (**−94,629 so với −113,934 ns**), nhưng một số nhóm đường P0/P1 xấu hơn. Không trộn hai màn đo hoặc suy đã đạt 12 ns. [Ánh xạ toàn SoC](compact-r23-shared-soc/README.md) · [Sau sửa reset](compact-r23-reset-placement/README.vi.md)

## Lịch A/B cùng nhóm K4: giảm thời gian chờ, không thêm SRAM

Sau khi chunk A đã nạp, có thể đọc A từ SRAM cùng lúc đưa B từ FIFO vào thanh ghi nhóm hiện tại. Chỉ phát Dot4 khi **cả A lẫn B đủ dữ liệu và đúng tag**. Không tải trước nhóm kế hay thêm cổng SRAM. Đối chứng ba nhánh A gốc, B tắt, C bật giữ cùng firmware và dữ liệu: **A=B**; bật lịch giảm **4,62–16,82%** chu kỳ launch→complete ở 9 hình dạng, mỗi nhánh kiểm 969 word C có dấu và 5.301 DMA retire. D thay cách ghi cờ bằng một FF lịch sử có điều kiện che: vết D bật khớp C, **không giảm thêm chu kỳ so với C**. [Thử nghiệm ba nhánh](compact-samegroup-ab-pilot/README.vi.md) · [Bản D](compact-samegroup-ab-history/README.vi.md)

Ở màn ánh xạ **core**, area C/B tăng **0,506%** và D/B tăng **0,229%**, dưới ngưỡng +1%. D cải thiện WNS setup nhóm clk **0,163 ns** so với C (ngưỡng không xấu hơn 0,10 ns), nhưng WNS vẫn **−42,921 ns**, removal **−0,200 ns** và 2.073 endpoint chung có slack xấu hơn. Đây là cổng chênh lệch, không phải đạt timing. Với **warm reset có tranh P0**, bốn lượt C/D cho vết khớp theo cặp: một lượt đọc B cũ đang chờ trả bị hủy, và CPU đọc lại đúng 112 kết quả C cùng hai word canh biên của job mới. Chỉ kiểm một thời điểm reset đã quan sát. [Ánh xạ A/B/C](compact-samegroup-ab-core-map/README.vi.md) · [Cổng D](compact-samegroup-ab-history/README.vi.md) · [Warm-P0](compact-samegroup-warm-p0/README.vi.md)

## Đối chứng ghép R23-shared với lịch cùng nhóm K4

[Đối chứng chức năng 2×2](compact-history-r23-factorial/README.vi.md) giữ nguyên chế độ lịch khi so độ rộng: 56 job qua chân, cùng chu kỳ và vết quan sát được ở các cặp R32/R23, mỗi cấu hình kiểm 1.498 từ C đọc lại. [Tổng hợp toàn SoC](compact-history-r23-factorial-fullsoc-map/README.vi.md) cho bản ghép giảm **7,19% diện tích standard-cell so với R32 gốc** và giữ chín SRAM. Đây là diện tích cell, không tính SRAM hay diện tích die.

[Đối chứng placement-RC](compact-history-r23-factorial-fullsoc-place/README.vi.md) không qua cổng timing: WNS setup sau sửa reset là **−97,291 ns** ở bản ghép, kém R32 bật overlap **4,300 ns** và kém R23 tắt overlap **6,266 ns**. Phép so giữ nguyên floorplan và mốc clock 12 ns, dùng RC ước lượng và các view chưa đồng nhất PVT. Chưa chọn bản ghép cho RTL mặc định.

## Hiệu quả ứng dụng: đo riêng với FC2 nguyên trạng

[Smoke](compact-samegroup-optdigits/README.vi.md) trên 32 ảnh đầu có ba đối chứng, bản gốc khớp D tắt. Bật D giảm **4,56%** ở M=1 và **4,60%** ở M=32. [Phần còn lại](compact-samegroup-optdigits-heldout/README.vi.md) dùng đúng hai executable đã ghim và chỉ gồm ID 32–1796 (1.765 ảnh, không tính lại smoke):

| Lịch cùng 1.765 ảnh | Chu kỳ marker 1→6, D tắt → bật | Giảm |
|---|---:|---:|
| M=1 (1.765 lô) | 8.397.819 → 8.014.814 | 4,56% |
| M tối đa 32 (55 lô đủ + lô đuôi 5 ảnh) | 3.826.818 → 3.650.651 | 4,60% |

Cả 1.821 cặp khớp năm tensor và nhãn; không có lô chậm hơn. Lô đuôi đã tính trong bảng, giảm 552 chu kỳ (4,43%). Số P0 nhận theo A/B/C và ba pha ngoài GEMM không đổi. Hai lịch dùng cùng tập ảnh; kết quả không phải thử độc lập, không tính chuẩn bị trọng số, gom lô hay truyền host. Không cộng mức giảm với [padding FC2](compact-fc2-padding-app/README.md) hoặc với phép bật giữ A.

## Phương án không chọn và việc cần đóng

[Thay số học địa chỉ](compact-address-geometry/README.md) là kết quả âm có ích: G/FG giảm LUT và DSP khi ánh xạ XC7, nhưng area standard-cell tăng và setup SKY130 xấu hơn cùng mốc R23-shared. Không đưa các biến thể đã đo vào đường ASIC; kết quả XC7 không xác nhận chạy trên Gowin. Buffets đã nghiên cứu vòng đời dữ liệu và credit, OpenGeMM đã nghiên cứu đệm và prefetch ([đối chiếu tài liệu](../report/luan-diem-compact.md#1-bài-toán-đặt-ra-từ-ứng-dụng)). Đóng góp ở đây là kiểm định lịch cùng nhóm, lợi ích và giới hạn định lượng trên DA20261; không tuyên bố là cách tái sử dụng hay chồng xử lý đầu tiên.

**Trước khi chọn RTL**, cần đủ [view vật lý và đúng góc PVT](../back-end/macros/README.md), STA sau route trên ứng viên chính xác theo [mục tiêu hiện hành 100 MHz (10 ns) trên `main1`](../back-end/constraints/README.md), LEC cho các bước biến đổi và đóng các mục [VPLAN](../report/verification-plan.md) bị ảnh hưởng. Chu kỳ RTL và area ánh xạ không chứng minh tần số, công suất hoặc signoff tape-out.

