# SKY130 · thư viện standard-cell 9T

Bảy tệp trong `lef/`, `lib/` và `qrc/` được chép nguyên byte từ `Back-End Design/Sky130/` của **binhkbb2004-hash/APB_SPI**, commit `61b78903886700e482efa3997590eadc3f4697da`. README nguồn ghi Phan Thanh Bình là tác giả IP APB_SPI. Ngày 30/11/2026, **hoaf**, tác giả đồ án DA20261, xác nhận nhóm có quyền đăng lại bảy tệp nguyên bản trong repo công khai này để báo cáo đồ án. Hồ sơ bàn giao ghi nhận lời xác nhận của hoaf. Phạm vi sử dụng hoặc phân phối ở dự án khác cần căn cứ điều khoản của từng tệp và quyền từ chủ thể tương ứng. [Cây nguồn đã khóa](https://github.com/binhkbb2004-hash/APB_SPI/tree/61b78903886700e482efa3997590eadc3f4697da/Back-End%20Design/Sky130) · [README nguồn](https://github.com/binhkbb2004-hash/APB_SPI/blob/61b78903886700e482efa3997590eadc3f4697da/README.md) · [Phạm vi quyền](../../../LICENSE)

## Dùng và kiểm bản clone

`make sky130-dot4` map Dot4 bằng Liberty **TT 1,80 V / 25 °C** và đối chiếu các cell đã dùng với `sky130_scl_9T.lef`. Hai corner FF/SS và tệp QRC hiện được lưu, kiểm checksum để truy nguồn. Phép đo Dot4 đã công bố sử dụng riêng corner TT. [Script mapping](../../syn/sky130_dot4.py) · [Manifest của lần đo](../../../evidence/sky130-dot4/summary.json)

Từ gốc repo, kiểm SHA-256 của cả bảy tệp ngay cả khi ngoại tuyến. Tổng kích thước là **23.481.304 byte**. Mỗi dòng của manifest còn ghi kích thước và Git blob SHA-1 để đối chiếu với commit nguồn. [Manifest](manifest.tsv)

```sh
cd back-end/tech/sky130
awk -F '\t' 'NR > 1 {print $4 "  " $1}' manifest.tsv | sha256sum --strict --check -
```

| Đầu vào | Cách dùng và kết quả đối chiếu dữ liệu |
| --- | --- |
| `lib/*_nldm.lib` | Chọn Liberty theo PVT cho synthesis/STA. FF 1,98 V / 0 °C, TT 1,80 V / 25 °C, SS 1,62 V / 125 °C. Cả ba cùng 112 cell, cùng tên và hướng chân. |
| `lef/sky130_scl_9T.tlef` | Nạp tech LEF trước các cell LEF. Có 1.000 DBU/µm, site `CoreSite` 0,46 × 4,14 µm và năm lớp routing từ `met1` đến `met5`. |
| `lef/sky130_scl_9T.lef` | 112 abstract khớp 112 tên cell Liberty. Trên toàn thư viện, 331 chân input, 132 output và 224 chân nguồn/đất khớp giữa hai view. Sáu chân `Eint` trong nhóm ICG là chân nội bộ Liberty. |
| `lef/sky130_scl_9T_phyCells.lef` | Thêm 12 abstract cho antenna, filler, decap và tie. Cả ba Liberty đi kèm đều thiếu model cho 12 master này, kể cả `TIEHI` và `TIELO`. |
| `qrc/qrcTechFile_RCgen` | Tệp công nghệ nhị phân tìm thấy trong thư viện PGV `techonly.cl`. Mục đích và giới hạn đối chiếu ghi bên dưới. |

Đích layout của toàn SoC dùng một master 128×32 1RW và tám bank 512×32 1RW+1R. Hai bộ macro đã có nguồn cho model Verilog, LEF, GDS và netlist transistor. Còn thiếu Liberty của cả hai master ở **SS 1,62 V / 125 °C** dùng để nghiệm thu. Ở mức standard-cell, repo còn thiếu model Verilog, layout GDS và netlist CDL của release tương ứng. Signoff của SoC cần thêm deck DRC/LVS và parasitic SPEF của thiết kế sau route. [Hợp đồng hai macro SRAM](../../macros/README.md) · [Đầu vào STA](../../sta/README.md)

## Attribution và phạm vi giấy phép

- **Tech LEF** mang dòng `Copyright 2020 The SkyWater PDK Authors` và SPDX `Apache-2.0`. Thông báo và toàn văn giấy phép kèm riêng cho `lef/sky130_scl_9T.tlef`. Bộ foundry `sky130_fd_sc_hd` có site 0,46 × 2,72 µm. [Thông báo tech LEF](NOTICE-tech-LEF.txt) · [Các thư viện foundry](https://skywater-pdk.readthedocs.io/en/main/contents/libraries/foundry-provided.html)
- **Hai cell LEF và ba Liberty** không ghi giấy phép trong header. Ba Liberty ghi Cadence Liberate 24.1.0.930 là công cụ sinh model ngày 1–2/10/2025. Một snapshot VLSITHON độc lập khớp ba Git blob LEF và ba SHA-256 Liberty sau giải nén. Kho 9T mang MIT của Ahmed Abdelazeem chứa ba blob Liberty khác. [LEF đối chứng](https://github.com/atsh/vlsithon3/tree/3c6c0a34dbc0485d0ed7c7341a2259f8533ee910/db/vlsithon3_testcase0.inn.dat/libs/lef) · [Liberty đối chứng](https://github.com/atsh/vlsithon3/tree/3c6c0a34dbc0485d0ed7c7341a2259f8533ee910/db/vlsithon3_testcase0.inn.dat/libs/mmmc) · [Bản 9T mang MIT](https://github.com/abdelazeem201/skywater130_scl_9T/tree/c7493720adcc11c006860263e710a022523974a2)
- **QRC** không có header giấy phép dạng văn bản. Git blob `43d87787…` và SHA-256 khớp tệp cùng tên trong bản Cornell C2S2. Thông báo cạnh tệp ghi quyền của Cadence Design Systems đối với cấu trúc và bố trí thư viện PGV, dẫn chiếu đến thỏa thuận với Cadence. Deck Quantus `extraction/typical/qrcTechFile` ở cùng snapshot là blob `7c34f3df…`, dài 17.825.620 byte. Trong gói Viterbi có SHA-256 `28fde8e3b5cdc18133dadb357026ba690e918d40a3a510e06d7d84b982522f18`, log Innovus ghi tQuantus đã nạp CAPMODEL/RESMODEL của đúng `RCgen` và hoàn thành trích RC cho Viterbi ở RC 25 °C. Việc trích trên layout `r4_soc` còn mở. Flow OpenRCX cần bộ quy tắc extraction tương thích riêng. [Tệp PGV và thông báo Cadence](https://github.com/cornell-c2s2/SKY130_PDK/tree/7be5f297762929abe04e13510d7923f3e97204a7/sky130_scl_9T/pgv/tech_pgv/techonly.cl) · [Deck Quantus typical](https://github.com/cornell-c2s2/SKY130_PDK/tree/7be5f297762929abe04e13510d7923f3e97204a7/sky130_release/quantus/extraction/typical)

Cadence công bố kênh tải SKY130 qua cổng hỗ trợ. Cây APB_SPI xác định được từng blob. Bản bàn giao ghi nhận xác nhận của hoaf cho phạm vi đồ án. Hồ sơ hiện chưa kèm văn bản cấp quyền riêng của Cadence và chưa xác định được số release gốc hoặc giấy phép chung cho bộ 9T. [Kênh phát hành của Cadence](https://community.cadence.com/cadence_blogs_8/b/can/posts/cadence-and-skywater-fostering-the-next-generation-of-innovators)
