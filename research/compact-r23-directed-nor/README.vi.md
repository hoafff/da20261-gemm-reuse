# Một phép chẩn đoán đã đăng ký trước: đệm _029603_ trên R23-shared

**Đạt tiêu chí cục bộ; chưa đạt 12 ns.** Chạy đúng một lần xử lý net _029603_ của _066244_/Y (NOR2X1), từ ODB post-reset R23-shared đã kiểm. So với chính ODB nguyên trạng, không phải với R32 hay mô hình zero-wire. Giữ clock lý tưởng 12 ns, cùng placement RC và view pha trộn: 9T SS 1,62 V/125 °C, SRAM22 SS 1,60 V/100 °C, OpenRAM TT 1,80 V/25 °C. OpenROAD v2.0-17598-ga008522d8, 1 thread. Không nới SDC, không sửa reset, không chạy CTS/route hay trích SPEF. Kết quả lớn xuất phát từ việc giảm tải ra khỏi miền ngoại suy, không phải số đo silicon.

## Cô lập phép thử

`PREREG.txt` ghi tiêu chí trước khi chạy. ODB nguồn SHA 37152bb94eeed64fb60f7dcd1fd490a561ec8537632311da6cbb0edc6291634b. 15 buffer không đảo (13 BUFX16, 1 BUFX8, 1 CLKBUFX8; +537,040 µm² Liberty), root fanout 1, tối đa 32 pin tải/nhánh, tối đa 5 tầng. Co cây buffer về một net được đúng cả 361 pin tải cũ, không đổi master hay kết nối nào khác. Khóa toàn bộ 3.120 instance thuộc cây reset, cổng NOR gốc, chín macro và vị trí chân top; các chốt này không di chuyển. Legalization chỉ đổi hình học ở 51 cell cũ (17 đổi hướng hàng hợp lệ), max displacement theo trục 8,28/4,14 µm; đúng site/row, không đè cell. ODB thử SHA e6259247b1382ad8a0ff8fa0f3f404a397a3ecf04c16f083bb426820565a8e46.

## Kết quả trước → sau

| Đại lượng | Nền nguyên trạng | Thử một net |
|---|---:|---:|
| Điện dung đầu ra NOR, giới hạn 0,0848777 pF | 1,533257 | 0,006986 |
| Slew xấu nhất trên chính net đầu ra, giới hạn 2 ns | 32,252659 | 0,200650 |
| Setup cùng Q reset FF → đúng D counter, ns | −94,629158 | −27,742580 |
| Setup WNS nhóm clk, ns | −94,629158 | −83,678719 |
| Hold nhóm clk, ns | +0,458584 | +0,458584 |
| Recovery / removal qua root reset, ns | +8,582369 / +0,958668 | +8,582369 / +0,958668 |
| FF→P0 / P0→FF, ns | −31,977365 / −57,021351 | −31,973721 / −57,021351 |
| FF→P1 / P1→FF, ns | −82,097549 / −30,364086 | −82,097549 / −30,364086 |

Đường Q→D đã đăng ký cải thiện **66,886578 ns** trong chẩn đoán. WNS clk cải thiện **10,950439 ns**, không phải 66,9 ns, vì điểm xấu nhất đổi sang cặp _098193_→_103940_. Bốn nhóm P0/P1 không xấu đi trong dung sai 0,001 ns, 123 nhánh reset vẫn không có vi phạm slew/cap báo trong cùng bộ kiểm. Không kết luận mọi đường đều cải thiện, đủ timing I/O/hold trên chip hoặc ECO nên phát hành. Dừng sau một phép thử. Một lần đọc STA bị ngắt do môi trường mất kết nối ngay sau kiểm arc; file log ngắn được giữ riêng. Chỉ đo lại ODB không đổi hash để hoàn tất log, **không** đặt lại hay thêm lần xử lý net.

## Tái lập scratch

Cần OpenROAD đúng phiên bản, ngôn ngữ Python ≥3.10, đầu vào exact post-reset, placement, gói ánh xạ R2 và view SRAM khớp hash. `POST_RESET` trỏ thư mục của R23-shared có trial.odb, trial-pins.tsv, trial-places.tsv, trial-ports.tsv và verified-tree.txt. `PLACEMENT` trỏ output geometry trước sửa reset có thư mục inputs và r23-shared, `MAPPING` trỏ gói SDC/manifest/helper, `SRAM_VIEWS` trỏ view SRAM. Chọn thư mục tạm bên ngoài checkout.

```sh
sha256sum -c SHA256SUMS
d=$(mktemp -d)
python3 -B replay.py "$POST_RESET" "$PLACEMENT" "$MAPPING" "$SRAM_VIEWS" "$d/out"
diff -u decision.json "$d/out/decision.json"
```

Gói gồm recipe/checker/số liệu và mã băm, không chứa ODB, RTL, DEF, log thô, model hay PDK.

