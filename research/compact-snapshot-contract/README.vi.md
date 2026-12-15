# Chốt tổng từng phần ở p0 → p1: đúng trên mô hình nhị phân, không thể chỉ dời tải chọn

**Quyết định.** Không lấy bản sửa chỉ chuyển nguyên mạng chọn từ p1 sang p0. Một phương án khác có phân phối lại tải cần được đánh giá riêng. Không có RTL mới, phép tổng hợp mới hay kết quả STA cho ứng viên. Đây là kiểm tra nguồn và phân tích vật lý trên **D1base** đã có, không phải D1local bị loại. Phạm vi là thí nghiệm trên cấu hình tùy chọn của repo cá nhân, không phải gói tích hợp Lab.

**Đính chính R2.** R1 chọn min của ba thuộc tính điện dung dạng số đơn; số cũ đúng với cách tính đó nhưng không phải cận dưới trên cả giá trị range của Liberty. R2 giữ đúng netlist, năm SHA nguồn, các nút/đường được kiểm và hồ sơ SMT. Chỉ đổi phép chiếu tải chân sang công thức có cả range, cùng nhãn và phạm vi diễn giải. Gói R1 nguyên bản vẫn có SHA-256 `018764f73320198f7a22245e6fd1dc8d6b8923c165b98a5be2703e99b46c8d9c`. Không đo lại timing, không chạy EDA, không thêm RTL.

**Giả thuyết.** Mỗi lệnh Dot4 cập nhật một vi ô 2×2. Cần tổng đã tích lũy của các nhóm K4 trước thuộc chính panel hiện tại, gọi là `prefix_C`. Đây là giá trị trong 16 context × 4 lane trên lõi, không phải C có sẵn trong RAM đầu ra. Giữ 4 × 32 = 128 bit thêm (16 B) tại cạnh chốt `sums` để bỏ mux chọn từ trước phép cộng cuối. Kiểu trả kết quả Dot4 vẫn là 4 × 18 bit. Không thay giao diện, thứ tự, cổng nhớ hay băng thông ở mức giả thuyết. Nếu thử phải ghi đủ ngân sách +128 bit và đường chọn/giữ; không suy ra diện tích hay điện năng từ số bit.

## Mốc nguồn và phạm vi

Bản tạo từ đường [opt-in Compact](https://github.com/hoafff/da20261-gemm-reuse/tree/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/front-end/experiments/compact-history-overlap), cấu hình A_ONLY=RETAIN_A=DMA_E1=SAMEGROUP_AB=1, TK64, INT32. Tệp `r4_core.sv` của D1base khớp SHA-256 `af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f`, gồm cả phần tạo khi bật profile. Không dùng số dòng của file mặc định để tra các dòng trong mô tả dưới đây. Các ngữ nghĩa liên quan: [CMP-DATA-01 và lịch Compact](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/SPEC.md#L46) và [hợp đồng Dot4 V2-BANK-003 của nền](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/reference/r4.5/SPEC.md#L1023-L1030). Độ rộng kbase của bản Compact là 6 bit, không phải 5 như TK32 lịch sử.

## Bất biến và đối chiếu nguồn

Xét hai máy có cùng trạng thái cũ, cùng đầu vào và cùng trạng thái bên ngoài lát cắt. Thêm duy nhất một biến payload chụp bốn lane, không thêm valid hay tầng. Bất biến cần duy trì tại đầu mỗi cạnh:

    p1_live ⇒ prefix_C[3:0] bằng cả bốn lane accum[p1_tag.ctx]

Ở đây [3:0] chỉ bốn lane, không phải cắt bốn bit. Mô hình SMT dùng vector 128 bit và bộ nhớ 16×128. `v0/v1` là hai valid, `x0/x1` chỉ context, `tag0/tag1` chỉ phần còn lại gồm panel, chunk, kbase (12 bit). `extra` là cùng một biến tự do cho OR của các nguyên nhân internal_error không liên quan tới payload đang thay đổi. `frame_error` tách riêng; không giả định chúng bằng 0. Cách chiếu này cho phép cả tổ hợp không tới được; một phép SAT không phải bằng chứng khả đạt trên SoC.

| Nguồn D1base | Điều cần giữ |
|---|---|
| 68–92, 206–243, 244–271 | E0: `issue_fire` chốt A/B và (slab_tag,issue_ctx) vào p0. E1: chỉ chụp `accum[p0_tag.ctx]` trước cạnh khi `p1_ready && p0_live && rst_n && !flush`, cùng cạnh và cùng điều kiện với `sums`; p1 nhận đủ tag. E2: khi không reset, fatal hay hủy, p1 commit đúng context; không thêm cạnh. Mệnh đề e+2 là hợp thành ba mệnh đề tiến cục bộ, không phải kiểm toàn giao dịch. |
| 231–262, 312–321, 360–371 | Khi sống qua cạnh, p1 phải thuộc compute, nếu không là orphan. Tại compute, không vi phạm ownership kéo theo chunk_matches, c_matches và c_owned; do đó commit_ready. Không có trạng thái giữ p1_live qua cạnh không hủy trong mô hình nguồn này. Không dùng 1.984 ca giữ của mô hình nới lỏng làm coverage. Đề xuất vẫn giữ payload khi không enable. |
| 240–262, 360–367 | Hai live trùng context làm pipeline_fault; ở cạnh hợp lệ, p1 cũ và p0 chuyển lên khác context. Pending là hợp hai bit live, cấp phát context đang pending bị chặn **trước** khi gỡ bit commit, kể cả cùng cạnh. Nếu commit cuối thì ở RETIRE và p0 phải rỗng, không thể cấp phát lại hay chụp cùng lúc. |
| 271–276, 317–321, 422–427, 448–476 | C chỉ có hai đường ghi: xóa toàn bộ ở CLEAR_C không lỗi hoặc commit ghi một context. CLEAR_C, RESERVE, PACK có live/pending sẽ bị chặn; không có xóa xen vào cạnh chụp hợp lệ. Commit đồng thời không thay word vừa lấy ở p0. PACK dùng trực tiếp cùng mảng, giữ C qua chuyển nhóm/chunk; không chọn snapshot làm nguồn xuất. |
| 211–229, 360–371, 375–394 | Sau reset/flush không có p1_live; payload được phép cũ khi chết. Khi sống, cập nhật 33 bit, tràn từng lane và phân loại lỗi đều khớp. Khi chết, số cộng và overflow tổ hợp có thể khác; không đi vào commit hay pipeline_fault. Các điều kiện còn lại về thông tin chủ, gán lỗi, quay vòng/ghi FIFO, ACK và điều khiển ngoài không nhận payload mới; đây là lý luận không can thiệp theo nguồn, **không** phải đã chạy kiểm chứng ACK toàn SoC. |

Mô hình bao gồm kiểm `internal_error` thắng `frame_error`, không để commit cùng fatal. Bản gốc giữ/đặt tag chẩn đoán, thay đổi `state`, `error_code`, `native_tag_valid`, `native_panel/chunk` dựa vào các cờ và metadata không bị đổi. Không mô phỏng trực tiếp toàn bộ mạch này trong SMT. Giữ các điểm quan sát white-box của bench kế thừa khi dựng ứng viên; đường `add_lane[].old_c` có người dùng trong `front-end/dv/tb/tb_native_r45.sv`. Không suy ngược bí danh, coverage hoặc kết quả bench cũ sang thiết kế mới.

### Số học và kết quả kiểm tra

`proof.py` duyệt đủ 65.536 cặp byte có dấu cho tích [−16.256, 16.384]. Bốn tích độc lập trong miền này, kể cả zero padding, cho tổng vừa signed 18. Kiểm các tổng tiền tố bằng một biểu thức 20 bit. Với K≤128, cận toàn phần [−2.080.768, 2.097.152] giả định mỗi chỉ số đóng góp đúng một lần. Mô hình commit vẫn để bốn kết quả 18 bit và bốn C 32 bit **tự do**, không dùng cận đó để loại tràn. So kết quả và phát hiện tràn với tổng có dấu 34 bit theo từng lane. Số liệu trong `proof.json`: 23 phủ định thuộc tính UNSAT và 8 phép kiểm có nhân chứng SAT, gồm commit/chụp/phát đồng thời, commit cuối, khác biệt khi valid=0, lấy nhầm context cũ và khả năng kích tràn riêng mỗi lane trong mô hình. Không phải 31 test RTL. Riêng phép SAT mang nhãn lịch sử `capture_requires_preedge_source` duy trì ràng buộc `x0 != x1` và cho phép `C[x1]` cũ khác `C_ref[x1n]` tại cạnh chụp, với `x1n = x0`: đây là đối chứng **chọn nhầm context p1 cũ**, không phải phản ví dụ phân biệt đọc trước cạnh với đọc sau cạnh nếu cùng chọn đúng context trong mô hình. Đẳng thức giữa ảnh chụp trước cạnh đúng context và C sau cạnh tại p1 mới được kiểm riêng bởi thuộc tính UNSAT `snapshot_inductive_local_read`.

Điều kiện khởi tạo là reset thực trước hoạt động và các trạng thái tương ứng của hai máy khớp. Chứng minh này dùng logic hai trạng thái, không bao gồm dữ liệu đầu vào không xác định, X/Z, chỉnh trạng thái bên ngoài, reset vật lý, điều kiện thư viện, hiệu ứng điện hoặc hành vi ngoài giao kèo. Không có phép kiểm tương đương tự động từ RTL, không phải LEC hay đủ điều kiện chọn bản sửa. Nếu thử cần kiểm riêng 4 trạng thái, mọi tag/lane trên giao dịch thật, reset nóng, clear, kết thúc K, backpressure, commit/ưu tiên lỗi và thời điểm ACK với hai bản.

## Vì sao dời nguyên mux là không đủ?

Đọc lại **D1base**, placement sau sửa cây reset, clock lý tưởng 10 ns, RC ước lượng, standard cell 9T SS 1,62 V/125 °C, SRAM22 SS 1,60 V/100 °C và OpenRAM TT 1,80 V/25 °C. Không phải post-route, không xác nhận Fmax. `inspect_select.py` lần ngược đồ thị netlist về chân Q/QN, đòi đúng 16 FF cùng một cột C và bốn FF địa chỉ p1, không nhận tín hiệu khác. Với mỗi nút nhận được, tính hàm Boolean thực từ các cell, thử mọi giá trị 16 bit của cột trên cả 16 địa chỉ, chấp nhận cực tính nguyên hoặc đảo nhất quán. Kết quả: **124 nút cho 121/128 cột khác nhau**, bảy cột không phân loại không đóng góp vào phép tính. Không khẳng định bảy cột thiếu logic; có thể đã gộp với cổng khác.

Mỗi chân vào trực tiếp do Q của bit p1 tương ứng lái trong hợp các cây chọn được đếm một lần. Với từng chân, lấy min của đúng bảy số trong Liberty đã ghim SHA: `capacitance`, `rise_capacitance`, `fall_capacitance`, hai đầu mút `rise_capacitance_range` và hai đầu mút `fall_capacitance_range`. Script kiểm đủ cả hai cặp đầu mút cho tất cả chân được đếm, rồi cộng các min. Bỏ qua tải dây, tải cũ của p0 và tải chưa phân loại. Bảng kiểm giả định **chuyển nguyên mạng đó** với các chân đang dùng sang Q tương ứng của p0, cùng cell nguồn, không thêm tầng phân phối. Cận dưới này chỉ áp dụng cho các giá trị điện dung chân đã liệt kê trong đúng mô hình Liberty, không phải đặc trưng tải thực hay cận qua mọi PVT, kiến trúc và cell. `net.json` giữ cả cột số đơn cũ để đối chiếu; kết luận dùng cột có range.

| Bit context | Số chân Q đang lái, p0 / p1 | Chân của mạng chọn | Cận tải chân có range (pF) | So với giới hạn Q 0,189768 pF |
|---:|---:|---:|---:|---:|
| 0 | 7 / 522 | 484 | 2,24739108 | 11,8428× |
| 1 | 13 / 381 | 352 | 0,91383502 | 4,8155× |
| 2 | 18 / 278 | 244 | 0,63903709 | 3,3675× |
| 3 | 9 / 12 | 5 | 0,01174763 | 0,0619×, chưa đủ để kết luận đạt |

Không được diễn giải hàng 3 như bảo đảm an toàn: chỉ đếm chân trực tiếp nhận Q, chưa kiểm các tầng fanout sau nó. Trên đường đã báo từ p1_tag[2] đến remain[98], nút chọn đã nhận dạng ở cột phẳng 40 (đảo) có arrival **57,852257 ns**; ngay trước đó là NOR fanout 128, slew 36,771286 ns. Giá trị này đến từ đường có vi phạm điện, ngoài miền tin cậy; không dùng làm độ trễ dự báo sau khi dời sang p0. Tương tự, setup tại D của p0_tag[0:3] trong báo cáo gốc là −74,869 / −74,854 / −71,373 / −74,830 ns, **không** phải slack của đường mới từ Q của p0 đến snapshot.

Không thể suy ra từ số đo cũ rằng chuyển sang p0 sẽ tiết kiệm bao nhiêu ns. Phép thử tiếp theo chỉ hợp lý nếu có kế hoạch phân phối tín hiệu địa chỉ/chọn, so sánh cả hai bên với cùng quy trình khắc phục tải, không bỏ qua chi phí dây và buffer. Cần theo dõi riêng p0→snapshot, snapshot→commit, p1→enable ghi C và các đường SRAM. Giữ điều kiện +1% diện tích, WNS/TNS/hold không hồi quy theo đăng ký; không thay D1base, không đưa vào RTL mặc định. Các tầng p0/p1 không phải cổng P0/P1 của SRAM.

## Lặp lại

Chạy ở thư mục sau giải nén. Dùng Python 3.10+ và libz3; môi trường kiểm: libz3 4.13.3. Không yêu cầu package Python z3.

```sh
sha256sum -c SHA256SUMS
python3 -B proof.py --smt | cmp - contract.smt2
python3 -B proof.py > replay.json
python3 -B -c 'import json; a,b=[json.load(open(f)) for f in ("proof.json","replay.json")]; assert a.pop("solver") and b.pop("solver") and a==b'
```

Để kiểm phép chiếu vật lý, cần bộ hồ sơ gốc được phép dùng với năm SHA trong `net.json`: log STA, đồ thị mapped, hai nguồn và Liberty. Chúng không có trong gói, không gửi kèm thư viện/PDK hay đường dẫn máy. Nếu không có dữ liệu gốc đúng SHA thì chỉ kiểm lại được tính nhất quán của dữ liệu dẫn xuất và mô hình SMT, không tự tái lập được phép chiếu vật lý từ đầu. `PREREG.vi.md`, `contract.smt2`, `proof.py` và `proof.json` giữ nguyên byte từ R1; đính chính không hồi tố tiêu chí đăng ký trước.

```sh
python3 -B inspect_select.py "$D1BASE_RECORD_ROOT" | cmp - net.json
```
