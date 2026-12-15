# Phân tải một net ở mục tiêu 100 MHz: cả A và D1 bị loại

**Một cây buffer giảm tải và cải thiện slack trong mô hình, nhưng không đạt cổng slew.** Hai lần đo hoàn chỉnh không tạo ra ứng viên RTL/physical để chọn. 100 MHz vẫn chưa đạt.

## Phương pháp và kiểm cấu trúc

Giữ hai checkpoint Compact TK64 A/D1 sau xử lý reset, ánh xạ lịch sử 12 ns. Dùng đúng SDC mục tiêu 10 ns, một clock lý tưởng và placement-estimated RC, 9T SS 1,62 V/125 °C + SRAM22 SS 1,60 V/100 °C + OpenRAM TT 1,80 V/25 °C. Không CTS, route, SPEF hoặc thêm ngoại lệ timing. So từng arm với chính checkpoint 10 ns nguyên vẹn, **không** dùng A–D1 để quy hiệu ứng cho overlap.

| Cấu trúc đã kiểm | A | D1 |
|---|---:|---:|
| Driver NOR2X1 / net | _054638_/Y / _017479_ | _069496_/Y / _029758_ |
| Số sink trực tiếp cũ | 128 | 115 |
| Buffer thêm | 14 | 5 |
| Liberty area buffer thêm (µm², không phải die area) | 310,412 | 173,300 |
| Cấp buffer sâu nhất | 6 | 2 |
| Sink mới ở gốc / fanout nhánh lớn nhất | 2 / 32 | 2 / 32 |
| Cell cũ đổi hình học (trong đó đổi hướng) | 24 (11) | 7 (4) |
| Dịch x / y tối đa của cell cũ (µm) | 5,06 / 4,14 | 6,44 / 4,14 |
| Toàn bộ cell gốc giữ nguyên master | Có | Có |
| Instance khóa hình học (chứa cây reset) | 3.147 | 3.139 |

Đối chiếu tất cả chân gốc: co các buffer không đảo Y=A về net nguồn khôi phục đúng đồ thị chân, không mất hoặc thêm sink gốc. Chân ngoài, 9 macro, hàng đặt, khuôn và cây reset giữ nguyên. Legalization di chuyển một số cell cũ trong giới hạn, nên không quy mọi biến thiên RC chỉ cho một cạnh logic. Số 'resized 7' từ log resizer ở A không phải số master cell cũ đổi: so inventory trước/sau cho thấy 0 master cũ đổi. Cone A rộng, có hậu duệ tổ hợp tới tín hiệu addr/ce/we RAM toán hạng, không có clock/reset/top pin; D1 tới 115 chân D ở cone kiểm được, không macro/clock/reset/top pin. Không có chu trình tổ hợp.

Lượt đầu bị gián đoạn ở bước ghi ODB tạm của A; cả hai arm chưa có bố trí hợp lệ sau sửa, kết quả kiểm cấu trúc sau sửa hay STA. Khi chưa có kết quả nào để chấm, đã phê duyệt **một ngoại lệ duy nhất vì sự cố hạ tầng** đối với quy tắc không chạy lại trong PREREG. Lượt bị ngắt không được chấm điểm. Sau khi xác thực lại SHA-256 của hai checkpoint gốc, lượt chạy lại giữ nguyên lệnh, dữ liệu đầu vào, công cụ, SDC và toàn bộ tiêu chí. Hai arm hoàn tất và cả hai bị loại. Không chạy thêm hoặc đổi phương án.

## Bằng chứng bác bỏ

| Số đo cùng scope | A trước → sau | D1 trước → sau |
|---|---:|---:|
| WNS setup toàn nhóm clk (ns) | −115,934128 → −106,769081 | −94,991081 → −85,713226 |
| Slack đúng Q/D ban đầu (ns) | −115,934128 → −83,244095 | −94,991081 → −49,948887 |
| Slack đúng Q/D, buộc đi qua NOR đã chọn (ns) | −115,934128 → −77,888901 | −94,991081 → −49,948887 |
| Effective cap ở NOR trên đường đã chọn (pF) | 0,834922 → 0,014437 | 0,521480 → 0,028750 |
| Slew đầu ra NOR trên đường đã chọn (ns) | 37,577782 → **2,560209** | 44,084465 → **5,822088** |
| Slew chân B của NOR, bảng kiểm điện (ns) | 16,229628 → **16,229628** | 31,612101 → **31,617846** |

Cả hai qua giới hạn tải 0,0848777 pF của output NOR2X1, nhưng không qua slew 2 ns ở đầu vào và đầu ra. Số slew upstream Q/Y trên path và slew tại chân vào NOR là hai điểm đo khác nhau; không gộp chúng. Trong cây đích sau chia tải, vi phạm cap hết nhưng vẫn còn 3 chân vi phạm slew mỗi arm. Không diễn giải thay đổi slack khi còn ngoài miền Liberty thành thời gian cải thiện thật.

Nhóm clock hold, recovery/removal vẫn giữ nguyên. Cả 12 nhóm setup/hold qua hai chiều SRAM22/P0/P1 không xấu hơn quá 0,001 ns; A FF→SRAM22 setup cải thiện 8,354858 ns, còn lại trong nhóm này giữ nguyên; D1 giữ nguyên cả 12. Không mất endpoint hoặc phát sinh ca đổi dấu đạt→vi phạm trong 7.816/7.817 endpoint setup, nhưng D1 có **396 endpoint slack giảm**, xấu nhất −0,121796 ns tại D của control.counters[178], nên không nói 'không hồi quy' cho mọi path.

Worst setup đã chuyển: A vẫn chốt vào core.accum[13][127], nhưng xuất phát từ FF có alias core.oj[1]/core.pack_ctx[0]; D1 chuyển sang core.p1_tag[2] → core.remain[98]. Điều có thể kết luận là chia riêng net đã chọn làm giảm gánh tải của nó trong mô hình, nhưng đường upstream và các cone khác vẫn giới hạn. A/D1 có 6.538/6.549 driver chưa annotate, chưa phân loại, và thiếu ngân sách reset/IRQ bên ngoài như phép đo gốc. Chưa có timing signoff hay số Fmax, điện năng hoặc tuyến đi dây thực.

## Tái lập và giới hạn gói

sha256sum -c SHA256SUMS. Gói văn bản gồm phương pháp, mã audit/replay, kết quả và receipts; không có log thô, ODB, netlist hay PDK. Có thể chạy trình tổng hợp từ log raw đã giữ mà không cần CAD:

    python3 -B reduce.py "$ORIGINAL_10NS_DIAGNOSTIC" "$EXACT_COMPLETED_TRIAL" | diff -u decision.json -

Đợt tái lập EDA, nếu được cho phép riêng, cần exact bản gốc của bộ đo 10 ns, checkpoint, tech/Liberty SHA đã khóa, thực thi OpenROAD cùng hash và môi trường tương thích. Runner không đặt lại constraint hay sửa checkpoint gốc:

    python3 -B run.py "$EXACT_ORIGINAL_PLACEMENT" "$ORIGINAL_10NS_DIAGNOSTIC" "$SRAM_VIEWS" NEW_DIR

Không đưa trial lịch sử bị ngắt hoặc trial đã bị loại vào luồng mặc định.
