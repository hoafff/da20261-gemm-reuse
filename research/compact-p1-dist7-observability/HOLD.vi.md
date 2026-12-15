# P1-DIST7 R2 · Quyết định HOLD sau phép dò khả năng công cụ trên B

**Không sinh T, không chạy lại B, không đổi RTL, không kết luận timing.** Đây là kết quả kiểm công cụ trên checkpoint **đối chứng cũ**, mức logic 9T SS 1,62 V/125 °C + SRAM22 SS 1,60 V/100 °C + OpenRAM TT 1,80 V/25 °C; OpenROAD v2.0-17598-ga008522d8 một luồng, parasitic ước lượng placement, clock lý tưởng 10 ns. Không có phép so hai thiết kế. Đã kiểm mã SHA đúng tool, ODB, Liberty, SDC và script SRAM trước một lần dò. Không đưa raw log, ODB, PDK hoặc đường dẫn hệ thống vào gói này.

|Điểm kiểm trực tiếp|B cho thấy gì|
|---|---|
|Một net ctx gốc có 522 chân nhận|Tải dùng trong kiểm max cap 4,139032841 pF so với giới hạn 0,189768001 pF; báo net cũng tách tải pin 2,398397923–3,310557127 pF và dây 0,828478575–0,828513682 pF.|
|Bảng nội suy ở gốc DFFRX1|Ceff báo cho CK↑→Q↑/max là 3,907820702 pF, khác tổng cap. CK lý tưởng 0 ns dưới ngưỡng 0,01 ns; còn giữ nguyên nếu có T. Các giá trị delay/slew tại đây là tool ngoại suy, không đủ để suy timing thật.|
|Một chân thu MX4X1|Slew ↑ max báo 43,384159088 ns, ngoài 2 ns của tất cả bảng S0→Y đã xem. Bảng báo vi phạm theo net chỉ có 39 dòng chân thu + 1 driver, **bỏ qua chính chân thu ví dụ này**; không thể dùng số hàng đó để suy toàn bộ 522 chân.|
|Độ nhạy theo điều kiện|Tcl lấy được min/max và hai sườn; MX4X1 có 13 nhóm S0→Y, 12 có điều kiện và 1 mặc định theo Liberty. Báo cáo hiện 28 kết quả phân cực mỗi mode, có giá trị đầu vào và Ceff, nhưng không in nhãn `when` cho phép gắn mỗi kết quả với bảng toàn miền một cách trực tiếp. Ngoài ra chỉ in phần lân cận điểm tra.|
|Setup/hold và RC|Lấy được hai trục của setup/hold: miền data slew 0,01–2 ns, related-clock 0,01–0,15 ns tại nhóm đã kiểm, CK thực dùng trong báo cáo 0. Lấy được 6.549 ID driver không annotate, 0 partial gồm clock lý tưởng; không phải bằng chứng bao phủ mọi đầu thu/arc.|

**Vì sao không mở thử nghiệm T.** Phép dò cho biết dữ liệu thu được cho điểm mẫu, chưa đủ reducer để kiểm từng chân thu và từng bảng của toàn diện tích tác động. Với logic có điều kiện, chỉ nên chấp nhận nếu gắn đúng model hoặc dùng giao miền bảo thủ của tất cả các bảng phù hợp, so đủ hai trục, hai sườn, cả hai mode, và đối chiếu số arc/danh tính với đồ thị. Không dùng bảng `report_check_types -net` làm mẫu số chân thu, không biến tổng Cpin + Cwire thành Ceff, không coi Ceff hoặc số slew bị ngoại suy là bằng chứng timing. Không có BUFX4 ở B để kiểm trên output thực của loại lá này. Chưa có dữ liệu kiểm spillover/census cho cây mới. Nguồn CK 0 ns làm cấm mọi kết luận timing của cặp đã đăng ký, kể cả sau khi bổ sung reducer. Giữ đây là chẩn đoán/thông tin phương pháp, không hứa giảm ns, đạt 100 MHz, ưu thế năng lượng hay signoff.

Tái lập **phép giảm dữ liệu đã lưu**, không khởi động tool:

```sh
sha256sum -c SHA256SUMS
python3 -B reduce_baseline.py "$B_CAPABILITY_LOG" "$STD_SS_LIB" | cmp - OBSERVATION.json
```

Digest đầu vào được ghim trong script. Tệp công bố ở đây chỉ là bản riêng để review, không công bố lên repo Lab hay cá nhân tự động.

