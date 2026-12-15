# Compact V4 · Cổng ánh xạ core A/B/C cho chồng A+B cùng K4

**Đạt cổng chênh lệch area/WNS và không làm xấu chuyển trạng thái pass→fail ở endpoint chung. Không đóng timing, không duyệt RTL.** Core C hoạt động đúng và giảm chu kỳ danh định ở gói chức năng riêng, nhưng không đạt 12 ns trong phép đo này và có một endpoint scheduler mới đang vi phạm setup.

## Ghép cặp

Cùng nguồn Compact `508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb`, 35+38 SHA ghim, top **r4_core**, TK64, A_ONLY=RETAIN_A=1. Ba bản ánh xạ mới: A/reference, B/candidate `SAMEGROUP_AB=0`, C/candidate `SAMEGROUP_AB=1`. SHA core A `81379e0fa3f1045d7e8af2fb5ce3aa39a1cddca241f4c8f22191fee4540f9500`; code B/C giống byte `295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897`, chỉ đổi tham số. Cả ba cùng bốn Dot4 (trước flatten), một SRAM22 1RW (sau ánh xạ), giữ port/cỡ đúng và 512 B SRAM không nhân thêm. Đọc lại netlist từ file và Yosys check-assert, không có SCC tổ hợp; **không phải LEC**.

Yosys 0.71+245 db1aa28dd + slang, cùng DFF/ABC 12.000 ps, 9T SS 1,62 V/125 °C cho standard-cell. OpenSTA 2.6.0, SRAM22 có timing (SS 1,60 V/100 °C), đúng 46 input +32 output arc bits, một clock macro. Clock lý tưởng 12 ns, không RC dây, không pad/CTS, budget **giả lập để so ngang** 1,0 ns max/0,1 ns min cho input và output, 0,10 ns transition, 20 fF tải ra, budget cho reset để thấy recovery/removal, không case analysis/cắt đường. Hai PVT không bằng nhau; không suy timing silicon. `GATES.txt` được chốt trước khi build.

| Đại lượng | A nguyên trạng | B cùng candidate tắt | C cùng candidate bật |
|---|---:|---:|---:|
| Area standard-cell (µm², không gồm macro) | 391.535,649 | 391.652,179 | 393.632,839 |
| Cell std 9T | 27.664 | 27.778 | 27.968 |
| FF | 3.558 | 3.558 | 3.559 |
| WNS setup nhóm clk (ns) | −56,220966 | −47,105072 | −43,084518 |
| Slack hold nhóm clk (ns) | +0,228678 | +0,367642 | +0,386351 |
| Recovery/removal (ns) | +11,041395/−0,200282 | +11,041395/−0,200282 | +11,041395/−0,200282 |
| Dữ liệu input→FF setup (ns) | +6,785384 | +0,583266 | +6,120336 |
| FF→output setup (ns) | −43,558010 | −34,017185 | −34,716095 |
| FF→SRAM setup (ns) | −43,168098 | −33,528610 | −34,601849 |
| SRAM→FF setup (ns) | +4,984334 | +4,953570 | +4,885798 |

C vs B có **+0,505719% area**, +1 FF, **ΔWNS = +4,020554 ns**, vượt hai ngưỡng chênh lệch mô phỏng đã chốt (+1% area, không xấu hơn −0,10 ns WNS). C vs A +0,535632% area, ΔWNS +13,136448 ns. A/B chạy cùng kết quả chu kỳ/chức năng trong gói kia nhưng map/STA không giống byte, nên không lấy C so A để gán trọn cải thiện cho overlap. C vs B tệ hơn FF→output 0,698910 ns, FF→SRAM 1,073239 ns, SRAM→FF 0,067772 ns. Các delta theo nhóm phải đọc cùng kết quả toàn bộ. TNS của OpenSTA trong JSON là max-delay không lọc nhóm, không suy riêng setup hoặc recovery từ tổng đó.

## Kiểm kê endpoint đã đo

So một lần max setup theo mỗi endpoint trên các netlist đã chốt, giữ nguyên SDC và bộ view. Ghép FF theo alias Q công khai, duy nhất hai phía; không so tên cell abc riêng của hai arm. Hai chiều kiểm chung 3.663 endpoint: **3.558 chân D của FF, 60 output động, 45 input macro động**. Không endpoint chung nào từ đạt sang trượt hoặc mất đo. C có thêm **một** chân D `a_started` được đo ở **−34,420277 ns**, không có đối chứng cùng endpoint; đây là vi phạm của logic mới, không phải hồi quy trên FF cũ. Tổng vi phạm 3.570→3.571, với 93 endpoint đạt không đổi. Bảy endpoint không xuất hiện trong bảng path là hằng ở cả ba: error_code[2:3]=0, okeep[3:0]=1, SRAM22 rstb=1. Không đổi cut/unconstrained nhóm quan sát. Kiểm kê alias này không chứng minh equivalence hoặc toàn bộ điều kiện thực tế.

**Kết luận giới hạn:** so chênh lệch C/B chấp nhận được trong màn core đo, chưa chấp nhận release. Setup tuyệt đối âm nặng, removal vẫn âm, endpoint mới âm. Chưa có tập warm-P0/CPU tranh cổng có kiểm đủ retire, UVM/vPlan, mixed/corner hợp lệ cho signoff, placement hoặc STA toàn SoC của ứng viên này. Không dùng PPA của ứng viên accumulator khác để lấp chỗ trống. Không push hoặc sửa RTL phát hành.

## Chạy lại ở scratch

Đặt REPO đúng baseline, CAND là file thử khôi phục bằng `candidate.py` của gói chức năng R2, TECH trỏ 9T view đúng SHA, SRAM22_LIB trỏ đúng file SS 1,60 V/100 °C. Yosys có read_slang và ABC; Python ≥3.10 và OpenSTA 2.6.0. Không chứa RTL, macro view, netlist hoặc log thô trong gói.

```sh
sha256sum -c SHA256SUMS
p=$(mktemp -d)
python3 -B map.py "$REPO" "$TECH" "$CAND" "$p/map"
bash screen.sh "$p/map" "$SRAM22_LIB"
python3 -B reduce.py "$p/map" | diff -u evidence.json -
python3 -B check_census.py "$p/map" | diff -u endpoint-evidence.json -
```

Nếu khác tool hoặc đường phục vụ làm biến tên/hash report, đối chiếu số riêng và giữ cả khác biệt, không sửa mốc để ép khớp.

