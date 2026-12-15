# A1-Compact ở mục tiêu 100 MHz: chẩn đoán timing, chưa đạt

**Cả A và D1 đều trượt setup với clock 10 ns trong mô hình này.** D1 khá hơn A ở WNS tổng thể, nhưng có đường SRAM và các endpoint khác xấu hơn. Đây là hai lần đọc checkpoint placement đã cố định, không tái tổng hợp, không đổi RTL, không đổi bố trí hoặc cây reset. Không dùng số liệu này để suy Fmax, điện năng, setup/hold signoff hoặc khả năng tape-out.

## Đối chứng

A = Compact gốc cấu hình 111, không phải Base TK32. D1 = Compact history-overlap ON, cùng signed32, bốn Dot4, 8 OpenRAM và 1 SRAM22. Bản opt-in mới khóa 111 trong top riêng; checkpoint lịch sử của D1 dùng cùng thân RTL (tham số 111 được cố định khi ánh xạ), nhưng không phải lần ánh xạ mới từ tên top opt-in. Không chạy D0 ở vòng này, nên D1−A không cô lập riêng hiệu ứng bật overlap.

Cả hai dùng exact checkpoint sau cùng luật reset-only và original mapping 12 ns. ODB và DEF được xác minh hash trước/sau. Cùng OpenROAD v2.0-17598-ga008522d8, một thread, placement RC signal met2/clock met4, không CTS/route/SPEF. Chỉ thay clock constraint được chốt tại back-end/constraints/r4_soc_100mhz.sdc (SHA-256 21d6e2bd…766f58); waveform lý tưởng 0/5 ns, không thêm false/multicycle/clock-group hoặc cắt reset. 9T SS 1,62 V/125 °C, SRAM22 SS 1,60 V/100 °C và OpenRAM TT 1,80 V/25 °C là mixed PVT, không thay cho corner thống nhất.

## Kết quả ns

| Nhóm tại 10 ns | A setup | D1 setup | A hold | D1 hold |
|---|---:|---:|---:|---:|
| WNS nhóm clk | −115,934128 | −94,991081 | +0,459236 | +0,461578 |
| Sync reset Q → chân async (recovery / removal) | +6,276207 | +6,579834 | +0,938614 | +0,838474 |
| Accumulator Q → D | −63,381359 | −28,535435 | +0,619459 | +0,628491 |
| FF → SRAM22 | −75,105766 | −67,461159 | +0,803976 | +0,778723 |
| SRAM22 → FF | +2,580029 | +2,580983 | +6,366899 | +6,333889 |
| FF → P0 OpenRAM | −40,739418 | −40,703499 | +2,054438 | +2,201508 |
| P0 OpenRAM → FF | −50,109795 | **−55,104088** | +6,675052 | +6,703568 |
| FF → P1 OpenRAM | −78,436584 | −78,316162 | +2,265865 | +1,996102 |
| P1 OpenRAM → FF | −33,494480 | −28,626070 | +6,639812 | +6,628420 |
| D1 history FF D | — | +7,249226 | — | +1,666787 |

Worst clk setup từng arm vẫn trùng cặp Q/D từng thấy ở 12 ns, đã đo riêng cả đường qua pin overload: A core.p1_tag[2] → core.accum[13][127], D1 sync reset Q → D của control.counters[271] (đường dữ liệu thường, **không** phải recovery). Trong D1, hai NOR2X1 tải 354/115 sink cho effective cap 1,504824/0,521480 pF, đều vượt max cap 0,0848777 pF; slew 31,611532/44,084465 ns vượt 2 ns. Hai arc vẫn cộng 22,273365 + 49,078735 ns vào arrival 104,660973 ns. Từ cạnh launch lý tưởng tới đầu ra lá reset fanout21/Y là 2,194518 ns, gồm 0,602022 ns từ cạnh clock đến Q của FF đồng bộ. Riêng đoạn từ Q đến đầu ra lá là 1,592496 ns. Đây là bằng chứng xếp hạng bottleneck cho phân phối điều khiển sau cây reset; delay ngoài miền đặc trưng không phải lượng thời gian có thể lấy lại trên mạch thật. A cũng có NOR2X1 tải 128 sink tới 0,834922 pF. Chưa thiết kế hay chạy ECO.

Đổi 12→10 ns **không** trừ đều 2 ns: nhóm setup OpenRAM→FF trong hai mẫu lấy cạnh xuống 5 ns để chốt cạnh lên 10 ns, chênh gần −1 ns so cặp 6→12 ns cũ. Các nhóm FF→OpenRAM đo cặp cạnh lên, chênh −2 ns. Phân tích giữ nguyên cạnh thư viện; không suy áp pha này cho tất cả path. TNS max-delay OpenSTA **không lọc nhóm** A/D1 −499241,1875 / −441734,875 ns. Cả hai có 7.712 endpoint setup clk bị âm trong 7.816 / 7.817 endpoint đo; không mất endpoint hoặc sinh ca đổi đạt→trượt khi chỉ đổi chu kỳ trong từng arm. Ghép alias cấu trúc D1/A: 7.816 cặp, 1.223 slack D1 thấp hơn; chân history D mới đạt. Ghép alias không phải LEC và không chứng minh mọi path tốt hơn.

## Giới hạn và bước tiếp theo

Không có input delay reset bên ngoài và output delay irq_gemm; ba endpoint unconstrained đã biết là irq_gemm, D nối 1 của FF đồng bộ đầu và rstb nối 1 của SRAM22. Cây reset qua hành lang đã thử không còn vi phạm cap/slew, nhưng toàn thiết kế vẫn có 893/880 pin vi phạm cap và 28.659/29.916 pin vi phạm slew (A/D1). 6.538/6.549 driver chưa annotate parasitic, chưa phân loại; không có driver annotate một phần. Không diễn giải các phần thiếu là đã đạt. Cần giao diện/pad/clock thực, view SRAM phù hợp setup/hold corners, PDN/CTS và RC trích từ route trước khi xác nhận 100 MHz. Phân tích nguyên nhân kế tiếp: chứng minh nhánh phân phối đa tải có thể chỉnh và kiểm route/RC rồi mới thử can thiệp phạm vi hẹp; giữ cả P0/P1, hold và reset làm điều kiện không xấu thêm. Chưa dùng công suất để chọn giữa hai phiên bản.

## Tái lập

Gói chỉ chứa text, tóm tắt, đúng SDC đã duyệt, phương pháp và script; không có raw netlist/ODB/log, dữ liệu công nghệ hay PDK. Cần giữ nguyên thư mục báo cáo placement 12 ns, thư mục synthesis mapped, cùng các timing view được khóa và OpenROAD đúng phiên bản. Script từ chối đầu vào khác hash và chỉ đọc checkpoint. Runner kiểm phiên bản OpenROAD và ghi hash binary thực tế vào receipt, nhưng cùng chuỗi phiên bản chưa bảo đảm transcript giống. Khi chạy mới, đối chiếu hash binary và từng input với receipt đã lưu, dùng môi trường tương thích, rồi kiểm tra log và kết quả, không mặc định giống byte. Tái giảm trừ số liệu từ raw log đã lưu cho kết quả trùng byte, không cần chạy CAD.

    sha256sum -c SHA256SUMS
    python3 -B run.py "$PLACEMENT_12" "$MAPPED_12" "$SRAM_VIEWS" r4_soc_100mhz.sdc observed
    python3 -B reduce.py "$PLACEMENT_12" "$MAPPED_12" observed | diff -u evidence.json -

Các file preflight.json, completed.json là receipt của đợt đã chạy; measure_100mhz.tcl là bản sinh từ measurement Tcl lịch sử chỉ đổi nguồn SDC và thêm báo cáo. Không thêm các file này vào cấu hình mặc định.
