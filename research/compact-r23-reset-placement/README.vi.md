# Compact r4_soc · Thử xử lý riêng mạng rst_n sau placement

**Cả hai nhánh qua kiểm cấu trúc cây reset, nhưng chưa đạt 12 ns.** Phép thử điện trên placement, không phải STA hậu route: RC ước lượng theo placement (met2 cho signal, met4 cho clock), clock lý tưởng, giữ nguyên SDC chỉ có clock 12 ns, chạy OpenROAD v2.0-17598-ga008522d8 một thread. 9T SS 1,62 V/125 °C, SRAM22 SS 1,60 V/100 °C, OpenRAM TT 1,80 V/25 °C. Giữ nguyên 1+8 SRAM và kiểm đủ 3 nhóm arc macro. Không pin budget vật lý, pad, lưới nguồn, CTS, route, SPEF, DRC/LVS hay signoff.

## Ghép cặp và quy tắc cô lập

Dùng đúng ODB placement khóa ở gói trước (R32 22927cb2…54c; R23-shared 94c519e7…339). Mỗi nhánh đo trước/sau trên chính cấu hình đó. Chỉ gọi sửa một net nội bộ `rst_n` do FF đồng bộ thứ hai lái. Mục tiêu fanout 32, max chiều dài heuristic 500 µm, margin resizer 0/0, giới hạn 256 buffer không đảo/nhánh. Lệnh fanout là mục tiêu trong riêng tiến trình resizer, **không** ghi ràng buộc này hoặc ngoại lệ vào STA. Tiến trình STA mới đọc đúng SDC không đổi.

Lượt đầu chèn 125/122 buffer nhưng đổi DFFRX1→DFFRX4 ở root cả hai nên **loại**, không dùng để báo timing. Một lượt đối chứng lại theo chỉ dẫn cùng loại trừ tám cell-class FF khỏi các ứng viên resizer. Nhánh đạt chứng minh contract khi thu gọn các buffer có chức năng Liberty Y=A thì mọi cell/master/chân gốc, nghĩa net không thuộc reset, top pin, macro và các sink reset trùng với trước. Không thêm trạng thái, không thay chức năng FF, polarity, clock, các chân SRAM và nguồn. Placement kiểm hợp lệ lại bằng site/row/halo và giao nhau. Không giả sử tọa độ stdcell giữ nguyên sau legalization: các thay đổi bbox/hướng dưới đây là hệ quả đặt lại cục bộ sau chèn buffer, dù đồ thị kết nối ngoài reset không đổi. Vì vậy chênh timing gồm thay đổi dây do local legalization, chưa tách được riêng tác động của buffer.

| Đối tượng | R32 | R23-shared |
|---|---:|---:|
| Sink reset đúng danh sách gốc | 3.019 | 2.997 |
| Buffer mới | 125 | 122 |
| Diện tích buffer theo Liberty (µm²) | 4.606,740 | 4.482,954 |
| Fanout root sau sửa | 2 | 2 |
| Fanout tối đa bất kỳ nhánh | 32 | 32 |
| Số tầng buffer sâu nhất | 12 | 10 |
| Đổi bbox cell sẵn có khi legalization | 357 | 361 |
| Đổi hướng cell sẵn có hợp lệ theo row | 124 | 117 |

ODB thử hợp lệ R32 `619fd865013c2d5f0a531d72e8ef57c4326517de3968cffee807038c7e9d0ee4`, R23-shared `37152bb94eeed64fb60f7dcd1fd490a561ec8537632311da6cbb0edc6291634b`.

## Số đo trước → sau, không nới ràng buộc

| Chỉ số | R32 | R23-shared |
|---|---:|---:|
| WNS setup nhóm clk (ns) | −322,811 → −113,934 | −337,337 → −94,629 |
| Hold nhóm clk (ns) | +0,459 → +0,459 | +0,459 → +0,459 |
| Recovery qua reset root (ns) | −223,294 → +8,276 | −222,488 → +8,582 |
| Removal qua reset root (ns) | +85,747 → +0,939 | +83,179 → +0,959 |
| accQ→accD setup (ns) | −76,085 → −61,381 | −44,818 → −35,686 |
| TNS max-delay chưa lọc nhóm (ns) | −2.623.106,750 → −483.818,625 | −2.552.787,500 → −274.475,531 |
| Slew/cap pins vi phạm trên cây reset | 3.020 / 1 → 0 / 0 | 2.998 / 1 → 0 / 0 |
| Slew/cap pins vi phạm toàn SoC | 32.349 / 894 → 28.659 / 893 | 26.354 / 881 → 22.764 / 881 |

Bộ kiểm dùng các truy vấn setup/hold qua nhóm clk, recovery/removal đích async và nguồn Q đồng bộ reset, không lấy một đường mẫu không phân nhóm làm WNS. Đối chiếu số điểm slew/cap theo từng net reset với giao của bảng toàn chip trên đúng danh sách pin cây. Các số removal cũ rất lớn không đáng lấy làm margin vì root vượt xa bảng Liberty ở baseline. Dọc đường recovery hiện quan sát, effective cap tại Q từ 17,132053→0,042930 pF (R32) và 17,058432→0,045217 pF (R23-shared); slew tại Q 178,849014→0,465565 ns và 178,357437→0,488932 ns. Các giá trị này là bảng đường recovery, không đồng nhất với cap hình học dùng để báo vi phạm ràng buộc. Sau sửa, removal sát hơn (+0,939/+0,959 ns) trong mô hình lý tưởng; chưa đóng removal vật lý. Root reset vẫn là nguồn của đường setup xấu nhất R23-shared qua logic phía sau cây; ở R32 đường xấu nhất đã chuyển sang FF tag của core. Đối chiếu hai nhánh sau cùng phép sửa: R23-shared có setup clk tốt hơn R32 (−94,629 so với −113,934 ns), nhưng **xấu hơn** ở P0 đọc→FF (−57,021 so với −49,110 ns) và FF→đầu vào P1 (−82,098 so với −76,437 ns). Không ưu thế đồng loạt. Các nhóm đường SRAM/accumulator vẫn cần phân tích riêng. Trong cả bốn log còn một input thiếu delay, một output thiếu delay và ba điểm unconstrained; không giả định timing pad. Số chỉ có ý nghĩa trên netlist/geometry và bộ view dùng ở đây, không phải Fmax, lợi ích silicon hay kết quả có thể cộng với số zero-wire.

## Tái lập nội bộ

Yêu cầu Python ≥3.10, OpenROAD đúng phiên bản và thư viện runtime, ODB placement theo hash, gói ánh xạ R2 chứa macro view manifest/checker, view SRAM đúng hash. Không chứa RTL, mô hình, ODB/DEF, netlist hoặc log thô trong ZIP; chỉ giữ script/check, thống kê, mã băm. Tất cả đầu ra của replay ở thư mục mới.

```sh
sha256sum -c SHA256SUMS
d=$(mktemp -d)
python3 -B replay.py "$PLACEMENT_OUT" "$MAPPING_RECIPE" "$SRAM_VIEWS" "$d/result"
diff -u timing.json "$d/result/timing.json"
diff -u geometry.json "$d/result/trial-v2/geometry.json"
```

Điểm tiếp theo nên chọn một nhóm vi phạm mới sau khi xem đường chi tiết, không mở đồng thời nhiều ECO hoặc đánh giá thành công theo riêng một WNS.

