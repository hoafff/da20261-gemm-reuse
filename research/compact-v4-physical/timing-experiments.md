# A1-Compact V4: phương án nào cải thiện timing 12 ns?

**Giữ A làm đối chứng. Chưa có bản nào đạt 12 ns.** Tách tải cho một tín hiệu điều khiển giúp đường chậm nhất ở cả bốn cặp định tuyến, nhưng chỉ giảm tổng vi phạm setup ở một cặp. Kiểm tra song song hai nguồn DMA giúp một nhóm đường tới thanh ghi commit, song làm xấu cả hai chỉ số toàn chip sau placement. Không tích hợp các bản thử vào RTL phát hành.

## Mốc và cách so

- **A** xuất phát từ [`4316a02`](https://github.com/hoafff/da20261-gemm-reuse/tree/4316a025848d70fdcb611bb26d9cb698d6d0c41a) **có thêm** hai bản vá thử nghiệm `grant` và `preflight`: tách đường chuyển tiếp dữ liệu, chốt hạn mức frame và kiểm tra sớm cấu hình trước APB ACCESS. Yêu cầu giao dịch có SETUP. Netlist A có SHA-256 bắt đầu bằng `05a234b3`. Đây không phải RTL nguyên trạng của commit hay bản V4 trong [phép so phiên bản](README.md).
- `r4_soc`, `A_ONLY=RETAIN_A=DMA_E1=1`, die cố định 3.000 × 1.550 µm, một SRAM22 tại (68; 676,130) µm và tám OpenRAM. Yosys 0.71+245 (`db1aa28dd`), Slang, OpenROAD `v2.0-17598-ga008522d8`, một luồng, clock 12 ns, không thêm ngoại lệ timing. Cùng quy tắc sửa tải reset → tag → fanout → chín bit địa chỉ P1, không nhất thiết chọn cùng số net. Mỗi bản thử so riêng với A; không cộng dồn thay đổi.
- **Mixed:** standard cell 9T SS 1,62 V / 125 °C, SRAM22 SS 1,60 V / 100 °C, OpenRAM TT 1,80 V / 25 °C. **TT:** cả ba TT 1,80 V / 25 °C. Đọc hai bộ thư viện trên cùng dữ liệu vật lý của mỗi lượt. [Mã băm các view SRAM](views.sha256). So trong cùng bước và cùng bộ thư viện.
- **WNS** là slack setup xấu nhất, **TNS** là tổng slack setup âm theo báo cáo công cụ. Cả hai tính bằng ns, càng gần 0 càng tốt khi đang âm. TNS phụ thuộc tập điểm cuối; cực trị có thể đổi đường. [Bảng số đo](timing-experiments.csv) lưu cả slack min và diện tích ngoài macro.

## Sau global route: clock đã qua CTS, RC ước tính từ tuyến

| Bản, tuyến mặc định | WNS mixed | TNS mixed | WNS TT | TNS TT |
|---|---:|---:|---:|---:|
| A · đối chứng | −49,5866 | −170.617,42 | −22,5387 | −56.012,02 |
| C · tách điều kiện COMPLETE | −57,0625 | −176.746,47 | −26,8438 | −59.695,54 |
| D · chia một net 50 tải | −48,4609 | −172.172,00 | −22,1364 | −56.947,55 |
| E · lưu cờ tăng địa chỉ IF | −56,4677 | −164.524,09 | −26,2891 | −52.657,03 |

**C** xét song song trường hợp đủ panel khi slot rỗng và nhận ACK cuối. WNS và TNS đều xấu hơn. **E** dùng `return_addr` và cờ `advance4` thay thanh ghi `next_lookup`, giảm 31 FF. TNS tốt hơn nhưng WNS xấu hơn: điểm cuối chậm nhất chuyển sang chân chọn SRAM P1. Khi thay 32 chân D bằng một chân D cùng các chân reset tương ứng, tập điểm cuối cũng thay đổi. Ở mixed, số điểm âm giảm từ 7.721 xuống 7.694, nhưng trên 10.774 điểm ghép được giữa hai bản, số điểm âm tăng từ 7.689 lên 7.693.

**D** dùng đúng placement A sau sửa địa chỉ (`f36dc338`), tăng sức lái NAND3X1 → NAND3X4 và chia 50 tải thành 32 + 18 qua hai buffer không đảo. Sau đặt lại hợp lệ, dựng lại CTS và định tuyến, điện dung ngay tại cổng gốc giảm từ 251,69 xuống 24,63 fF ở mixed. Đó không phải điện dung cả cây.

### F · Kết luận về D có phụ thuộc cách đi dây?

Cố định checkpoint CTS **riêng từng bản** (A: `c11fe654`, D: `39d009bb`). Đọc lại hai tuyến mặc định và chạy thêm ba cặp seed, chỉ đổi thứ tự định tuyến, không điều chỉnh ngẫu nhiên dung lượng. Kiểm tra hình học guide thực sự khác nhau. Chênh lệch D − A dưới đây tính bằng ns; dấu dương là cải thiện.

| Tuyến | ΔWNS mixed | ΔTNS mixed | ΔWNS TT | ΔTNS TT |
|---|---:|---:|---:|---:|
| Mặc định | +1,1257 | −1.554,58 | +0,4023 | −935,53 |
| 17 | +0,9881 | +2.975,03 | +0,3250 | +3.089,58 |
| 73 | +0,9885 | −2.653,64 | +0,3618 | −1.453,42 |
| 20261 | +1,3459 | −4.220,84 | +0,5224 | −2.381,88 |

Ví dụ, trên tuyến mặc định, một net khác trong GEMM giữ nguyên chân và vị trí nhưng dài 610,65 µm ở A và 3.053,25 µm ở D. Ở seed 73, cả hai đều dài 569,25 µm mà TNS của D vẫn xấu hơn. Đường vòng đó không giải thích hết chênh lệch. Đây là phép thử độ nhạy, không phải bốn mẫu ngẫu nhiên độc lập.

## G1 · Kiểm tra trước khi chọn giao dịch DMA

G1 tính điều kiện địa chỉ và tag của nhánh đọc và nhánh ghi song song trước khi chọn nguồn. **Sau ánh xạ, clock lý tưởng, chưa tính RC dây**, slack riêng nhóm `state → commit_prev/D` tăng từ −22,8474 lên −9,7069 ns ở mixed, từ −4,2884 lên +0,8995 ns ở TT. Nhưng xét mọi FF trừ FF đồng bộ cấp `rst_n` tới cùng điểm đích, TT vẫn còn −0,2978 ns. Truy vấn nhóm không loại đường nào khỏi phân tích toàn chip.

**Sau placement, clock lý tưởng, RC ước tính từ vị trí**, đo lại toàn chip sau sửa chín đường địa chỉ P1. Cả bốn checkpoint placement của A khớp từng byte với mốc lưu trước.

| Bản | WNS mixed | TNS mixed | WNS TT | TNS TT | Diện tích ngoài macro (µm²) |
|---|---:|---:|---:|---:|---:|
| A | −44,0778 | −141.954,77 | −19,3875 | −40.190,14 | 840.459,33 |
| G1 | −53,3797 | −155.072,05 | −24,1588 | −47.191,54 | 848.215,95 |

Ở TT, số điểm cuối âm giảm từ 7.055 xuống 6.775, nhưng TNS xấu thêm 7.001,40 ns. Diện tích ngoài macro tăng 0,923%. **Dừng G1 trước CTS**, không so hàng placement này với số sau định tuyến của A.

## Phạm vi bằng chứng

- C, E và G1 có kiểm tra tương đương nhị phân tại khối thay đổi và so chu kỳ trên một nhóm firmware danh định dùng lại: 8 kích thước × polling/IRQ = 16 job, 8 IRQ, kiểm tra 6.080 lần ghi C bằng tích vô hướng INT8 có dấu ở mỗi bản. Không cộng các lần chạy lại thành mẫu mới. D kiểm tra kết nối và cực tính của cây đệm. Không suy thành tương đương toàn chip hay đóng VPLAN.
- CSV lấy từ các bảng kết quả lưu riêng. `init`, `tag`, `fanout`, `address` là bốn bước placement; `grt` là sau global route, `default` là tuyến mặc định. `alltt` tương ứng TT. Ô trống là không áp dụng. Mã băm SHA-256 nhận diện checkpoint OpenDB; hai dòng cùng mã là hai phép đọc, không phải hai layout. Bản vá, checkpoint và log đầy đủ không kèm trong kho. Script của phép so phiên bản không tái tạo các thí nghiệm này.
- Overflow global route bằng 0 và slack min dương không đủ nghiệm thu. Một số tải và slew vượt miền đặc trưng; chưa có SS đồng nhất cho SRAM, detailed route, RC trích xuất, DRC/LVS hoặc IR/EM cho các bản này. Không suy ra Fmax hay đóng `IC-PHY-01`.
