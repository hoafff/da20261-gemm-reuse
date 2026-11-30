# SKY130 · thư viện standard-cell 9T

Bảy tệp trong `lef/`, `lib/` và `qrc/` được chép nguyên byte từ `Back-End Design/Sky130/` của **binhkbb2004-hash/APB_SPI**, commit `61b78903886700e482efa3997590eadc3f4697da`. README nguồn ghi Phan Thanh Bình cho IP APB_SPI. Chủ dự án đã xác nhận quyền đăng lại bảy tệp nguyên bản trong repo này. [Cây nguồn đã khóa](https://github.com/binhkbb2004-hash/APB_SPI/tree/61b78903886700e482efa3997590eadc3f4697da/Back-End%20Design/Sky130) · [README nguồn](https://github.com/binhkbb2004-hash/APB_SPI/blob/61b78903886700e482efa3997590eadc3f4697da/README.md)

## Dùng và kiểm bản clone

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

Để harden SoC còn cần view SRAM toán hạng 128×32 1RW và SRAM hệ thống 4096×32 1RW+1R, gồm model chức năng, Liberty theo corner, LEF, GDS và CDL. Ở mức standard-cell còn thiếu model Verilog, layout GDS và netlist CDL. Signoff của SoC cần thêm deck DRC/LVS và parasitic SPEF của thiết kế sau route. [Hợp đồng hai macro SRAM](../../macros/README.md)

## Attribution và phạm vi giấy phép

- **Tech LEF** mang dòng `Copyright 2020 The SkyWater PDK Authors` và SPDX `Apache-2.0`. Thông báo và toàn văn giấy phép kèm riêng cho `lef/sky130_scl_9T.tlef`. Bộ foundry `sky130_fd_sc_hd` có site 0,46 × 2,72 µm. [Thông báo tech LEF](NOTICE-tech-LEF.txt) · [Các thư viện foundry](https://skywater-pdk.readthedocs.io/en/main/contents/libraries/foundry-provided.html)
- **Hai cell LEF và ba Liberty** không ghi giấy phép trong header. Ba Liberty ghi Cadence Liberate 24.1.0.930 là công cụ sinh model ngày 1–2/10/2025. Một snapshot VLSITHON độc lập khớp ba Git blob LEF và ba SHA-256 Liberty sau giải nén. Kho 9T mang MIT của Ahmed Abdelazeem chứa ba blob Liberty khác. [LEF đối chứng](https://github.com/atsh/vlsithon3/tree/3c6c0a34dbc0485d0ed7c7341a2259f8533ee910/db/vlsithon3_testcase0.inn.dat/libs/lef) · [Liberty đối chứng](https://github.com/atsh/vlsithon3/tree/3c6c0a34dbc0485d0ed7c7341a2259f8533ee910/db/vlsithon3_testcase0.inn.dat/libs/mmmc) · [Bản 9T mang MIT](https://github.com/abdelazeem201/skywater130_scl_9T/tree/c7493720adcc11c006860263e710a022523974a2)
- **QRC** không có header giấy phép dạng văn bản. Git blob `43d87787…` và SHA-256 khớp tệp cùng tên trong bản Cornell C2S2. Thông báo cạnh tệp ghi quyền của Cadence Design Systems đối với cấu trúc và bố trí thư viện PGV, dẫn chiếu đến thỏa thuận với Cadence. Deck Quantus `extraction/typical/qrcTechFile` ở cùng snapshot là blob `7c34f3df…`, dài 17.825.620 byte. Đã kiểm danh tính tệp `RCgen`; extraction bằng Quantus chưa được kiểm chứng. Flow OpenRCX cần bộ quy tắc extraction tương thích riêng. [Tệp PGV và thông báo Cadence](https://github.com/cornell-c2s2/SKY130_PDK/tree/7be5f297762929abe04e13510d7923f3e97204a7/sky130_scl_9T/pgv/tech_pgv/techonly.cl) · [Deck Quantus typical](https://github.com/cornell-c2s2/SKY130_PDK/tree/7be5f297762929abe04e13510d7923f3e97204a7/sky130_release/quantus/extraction/typical)

Cadence công bố kênh tải SKY130 qua cổng hỗ trợ. Cây APB_SPI chỉ rõ từng blob. Số release gốc của kit Cadence và giấy phép chung cho cả bộ chưa được xác định từ commit này. [Kênh phát hành của Cadence](https://community.cadence.com/cadence_blogs_8/b/can/posts/cadence-and-skywater-fostering-the-next-generation-of-innovators)
