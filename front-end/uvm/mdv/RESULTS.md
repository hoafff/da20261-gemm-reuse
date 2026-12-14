# A1-Compact V4 · Kết quả kiểm chứng UVM

**Ngày thực nghiệm: 14/12/2026.** Ma trận VT-WRITE bao gồm 352 hình dạng, mỗi hình dạng có hai chế độ nhận kết quả và hai lịch cấp quyền. Trong 1.408 lượt thực thi, bộ kiểm tra đã đối chiếu 286.000 từ kết quả C trên cả đường ghi và đường đọc lại bằng MCU. Đây là phạm vi của một ma trận xác định, không phải 1.408 mẫu ngẫu nhiên độc lập hay tỷ lệ hoàn tất toàn bộ kế hoạch kiểm chứng.

| Thành phần | Cấu hình thí nghiệm |
| --- | --- |
| Nguồn | Nền `420cf33f7d81c64769f663a3efd753d1592e9ac2` cùng các tệp UVM bổ sung tại thời điểm chạy. Bảng kê SHA-256 và bộ kiểm tra tương ứng được lưu ở phiên bản `73aa7f8`. |
| Mô phỏng | Verilator 5.055 devel `v5.054-129-g14bd81f66 (mod)`, Accellera UVM 2020.3.2, `UVM_NO_DPI`, mô phỏng hai trạng thái |
| Công cụ | Python 3.14.9, GCC 16.2.1; firmware dùng Clang/LLD 23.1.4, `rv32ic_zicsr`/`ilp32` |

## Bộ điều khiển, khối tính toán và tích hợp SoC

| Nhóm kiểm chứng | Kết quả với các seed 17, 73, 20261 |
| --- | --- |
| Điều khiển APB | Mỗi seed có 14.236 giao dịch, đủ 5.600 tổ hợp quyền truy cập và 512/512 tổ hợp ngắt, mỗi tổ hợp ngắt xuất hiện đúng một lần. Cả 7 thuộc tính độ phủ đều được kích hoạt. Mô hình RAL gồm 25 thanh ghi và 27 lần truy cập qua giao diện bus. |
| Lõi GEMM | 60 tác vụ, 7.374 từ kết quả C, 47.856 lần hoàn tất phép tính K4 có đối chiếu thẻ định danh và bốn tổng con. |
| Bộ phát yêu cầu E1 | 96 phép kiểm (32 tổ hợp × 3 seed). Có 48 phản hồi thành công cho phép nhận yêu cầu thay thế, kể cả khi cùng loại chủ. 48 phản hồi lỗi khớp chủ chỉ kết thúc giao dịch cũ, không nhận yêu cầu mới. |
| DMA và SoC | 18 hình dạng × 2 chế độ (thăm dò/ngắt) × 2 lịch × 3 seed = 216 tác vụ, 108 ngắt, 191.256 lượt đọc DMA, 183.060 lượt truyền đầu vào, 29.472 lần ghi C và 636 lần xác nhận panel. |

**Cách diễn giải các bộ đếm:**

- Ma trận APB được duyệt theo thứ tự xác định; seed chỉ thay đổi thời gian tạm dừng. Trên mỗi seed có 528 lần khởi phát, 256 DONE, 268 lỗi, 6 lần từ chối, 24 lần chụp bộ đếm, 3 lần hết hạn và 5 lần hủy. Các đại lượng này không loại trừ lẫn nhau nên không được cộng lại để tính số tác vụ.
- Mỗi seed có 15.952 phép K4 được đối chiếu với mô hình tham chiếu. Phép thử reset phát thêm hai lệnh và hoàn tất một lệnh, nên dữ liệu độ phủ ghi nhận 15.954 lệnh phát và 15.953 lệnh hoàn tất. Bộ phát yêu cầu có thêm các trường hợp kênh B, sinh địa chỉ, phản hồi không khớp và reset khi còn yêu cầu đang chờ. Giao dịch B vẫn được giữ khi không xác định được chủ của phản hồi.
- Mỗi seed có 4.520 cạnh tranh chấp cổng P0, 1.162 cạnh đồng thời nhận phản hồi và cấp quyền, 106.784 cạnh chờ ở đầu vào và 19.336 cạnh chờ ở đầu ra. Tại seed 17, lỗi trên các giao dịch đọc A tại 0x1000, đọc B tại 0x2000 và ghi C tại 0x3400 lần lượt cho mã 0x10, 0x10 và 0x11. Phép kiểm đối chiếu thêm `ERR_INFO`, điều kiện không xác nhận panel và `STATE=6` thay vì chỉ dựa vào cờ chung HALT/DRAIN.

## Khôi phục sau lỗi

Với seed 17, cả bảy trường hợp đều dùng chân reset ngoài. Mỗi trường hợp chỉ nạp RAM một lần, đối chiếu 4.096 từ với mô hình bộ nhớ, sau đó thực thi phép nhân 7×9×73 tại các địa chỉ A/B/C mới và đọc lại đúng 63 từ C. Kết quả C của phép tính bị lỗi không được coi là hợp lệ. Số lần ghi đã được nhận và số panel đã xác nhận là hai đại lượng khác nhau.

| Trường hợp 8×9×4 trước reset | Số từ đã nhận ghi | Số panel đã xác nhận |
| --- | ---: | ---: |
| Lỗi ở xác nhận cuối cùng đồng thời với lỗi siêu dữ liệu | 72 | 1 |
| Yêu cầu đang chờ khi phát sinh lỗi nghiêm trọng, được nhận muộn và trả về lỗi, DRAIN → HALT | 65 | 1 |
| Reset khi còn giao dịch chờ phản hồi trong DRAIN | 65 | 1 |
| Reset khi yêu cầu chưa được cấp quyền | 64 | 1 |
| Giữ ghi cuối ba cạnh rồi hoàn thành bình thường | 72 | 2 |
| Lỗi đọc A đầu tiên | 0 | 0 |
| Lỗi đọc B đầu tiên | 0 | 0 |

Trong trường hợp nhận muộn, hệ thống ở DRAIN trong 4 cạnh, nhận một phản hồi lỗi sau lỗi nghiêm trọng đầu tiên và giữ đầu ra trong 270 cạnh ở DRAIN/HALT. Chẩn đoán đầu tiên không bị ghi đè. Giao dịch cũ được phép nhận phản hồi, nhưng không được truyền kết quả, xác nhận panel hoặc báo hoàn tất sau lỗi nghiêm trọng. Một đối chứng tạo phản hồi khi vừa nhả reset; đối chứng còn lại thay **mẫu quan sát** của giao dịch ghi mới chứ không sửa RTL. Chưa thay thế kiểm chứng V2-ERR-005: `lw` vào C bị khóa ở đúng 8×9×32, chủ giao dịch, cause=5 và PC của trap.

## W1C tại MCU

Mỗi trường hợp thực thi một phép nhân 1×1×1 với seed 17. Δ là số thứ tự cạnh ACCESS ghi W1C trừ số thứ tự cạnh hoàn thành. Lệnh STORE do MCU thực thi; môi trường kiểm chứng điều chỉnh thời điểm cấp quyền DMA mà không điều khiển trực tiếp APB.

| IRQ_ENABLE.DONE | Δ = −1 | Δ = 0 | Δ = +1 |
| --- | --- | --- | --- |
| 0 | 0 cạnh pin cao / 0 ISR | 0 / 0 | 0 / 0 |
| 1 | 134 / 1 | 138 / 1 | 1 / 0 |

Mỗi trường hợp xử lý đúng một sự kiện. Khi W1C trùng cạnh với DONE, cờ chờ xử lý vẫn được đặt. Nếu W1C trễ một cạnh trong lúc CPU đang che ngắt, chân IRQ có thể chỉ ở mức cao một cạnh. Thời lượng đo được chỉ áp dụng cho firmware này, không phải cận trên của độ trễ. Phép thử dùng MMIO trực tiếp và trình phục vụ ngắt của SDK, không gọi `gemm_run()` để thiết lập `expected_panels` (xem [job.c](../../../software/sdk/bsp/job.c), dòng 57, 68–71, 105). Giá trị trả về `GEMM_OK` được kiểm tra riêng bằng firmware thông thường trong hai nhóm soc và full.

## VT-WRITE với UVM

Với seed 17, cả tám nhóm M=9…16 đều đạt các tiêu chí đã định. Tổng cộng có 704 IRQ và 6.336 xác nhận panel. Môi trường kiểm chứng chủ động trì hoãn lần ghi cuối của 3.168 panel, mỗi lần ba cạnh. Do đó, 9.504 trong số 9.995 cạnh chờ ghi quan sát được là do lịch thử. Còn có 26.052 cạnh chờ đọc và 1.751.052 lượt truyền đầu vào.

Cả 1.844.492 giao dịch đọc DMA đều khớp với địa chỉ và dữ liệu dự báo. Trong đó A chiếm 773.516 từ và B chiếm 1.070.976 từ. Mô hình đếm độc lập theo hợp các khoảng địa chỉ kiểm tra lại tổng này cho từng hình dạng. Tám ảnh RAM dùng **một họ toán hạng**, chỉ khác từ chọn M. Ở M=9, các đối chứng phát hiện truy cập nhầm từ vùng B sang A tại chỉ số đọc 126, xác nhận sớm và dữ liệu C sai tại chỉ số 64.

## Độ nhạy của bộ kiểm tra

Trong **15 đối chứng âm có chủ đích**, mỗi trường hợp gây ra đúng một UVM_FATAL với định danh dự kiến. Kết quả này chỉ chứng minh độ nhạy với các sai lệch đã chọn, không đo tỷ lệ phát hiện mọi đột biến có thể có trên thiết kế.

| Loại | Số | Tên ca |
| --- | ---: | --- |
| Biến thể RTL riêng cho lần chạy | 2 | ctrl/drop_done, irq/bad_priority |
| Ép tín hiệu mô phỏng | 9 | soc/core_value, dma_order, soc_readback, core_quota, core_done_timing; recovery/stale_response; full/bad_region, bad_ack64, bad_data64 |
| Thay đổi mẫu tại đầu vào bộ kiểm tra | 4 | units/false_reservation, sum_bit; recovery/early_complete, stale_replay |

Các lần chạy ban đầu có lỗi nhiều nguồn điều khiển, cảnh báo độ rộng hoặc báo lỗi dây chuyền đã bị loại. Những kết quả trên chỉ tính các lần chạy đạt tiêu chí sau khi sửa môi trường kiểm chứng. Bộ kiểm tra ngoại tuyến cũng đã từ chối 15 mẫu dữ liệu độ phủ sai, 7 trường hợp kết thúc hoặc đối chứng âm không hợp lệ và 8 hồ sơ bị thay đổi.

## Kiểm tra sau khi chuẩn hóa tên mô-đun

Cấu hình tích hợp và cấu hình VT-WRITE với mô-đun `mdv_tb` đều qua bước phân tích tĩnh của Verilator, còn sáu cảnh báo độ rộng đã biết trong `rv_fifo.sv`. Một lượt kiểm tra tích hợp riêng với seed 17, không chèn lỗi, hoàn tất 72 tác vụ và ghi nhận 36 ngắt, 63.752 giao dịch đọc DMA, 61.020 lượt truyền đầu vào, 9.824 lần ghi C và 212 xác nhận panel. Các bộ đếm khớp với lần chạy cùng seed trước khi đổi tên. Lượt kiểm tra này **không được cộng vào số liệu trên** và không thay cho việc chạy lại cả sáu nhóm.

Mã SHA-256 của `build/mdv-soc-smoke-01/result.json` cục bộ: `224e6523cc1e8fc7bd6d6e99e56658ae702fe6667a5d18da057360aa48f1ea44`.

## Phạm vi xác nhận và đối chiếu hồ sơ

[Bảng đối chiếu](coverage.csv) liên kết 18 chỉ tiêu với 37 mã yêu cầu. 95 yêu cầu trong kế hoạch gốc vẫn gồm 90 PARTIAL, 3 DEFERRED và 2 OPEN. Các lệnh `make check` và `make compact-docs` xác nhận cấu trúc, tính nhất quán và hồ sơ gốc; không phải một lượt mô phỏng mới.

Có hai mục đích kiểm tra khác nhau:

1. **Kiểm tra hồ sơ đã lưu.** Các tệp mô phỏng nằm trong `build/` trên máy thực nghiệm, không được phân phối qua Git. Từ thư mục gốc, chạy `python3 -B front-end/uvm/mdv/check_archive.py` để đối chiếu SHA-256 của sáu hồ sơ chính, tám hồ sơ con và liên kết giữa chúng với bảng kê gốc trong Git. Lệnh chỉ đọc, không chuyển phiên bản, không chạy mã từ hồ sơ và không thay thế việc kiểm lại nhật ký.
2. **Tạo kết quả mới.** Dùng [mã nguồn và lệnh chạy hiện hành](README.md) tại đường dẫn MDV. Bộ kiểm tra yêu cầu đường dẫn, tên mô-đun và mã băm chính xác của lần chạy mới. Không dùng dữ liệu cũ để chứng minh đã mô phỏng lại toàn bộ phiên bản đổi tên.

Để kiểm lại chi tiết nhật ký cũ, cần đúng cây nguồn `73aa7f8`, các đầu vào ngoài Git và dữ liệu gốc tại đường dẫn tuyệt đối đã ghi. Chỉ dùng đoạn lệnh sau trong môi trường lịch sử đó. Không áp dụng với bản nguồn MDV hiện hành.

```sh
set -eu
test "$(git rev-parse HEAD)" = 73aa7f8a78f60861722f2f9d1ffff0b7162678cb
INDEX=$(git ls-tree -r --name-only HEAD front-end/uvm | grep '/RUNS.sha256$')
D=$(dirname "$INDEX")
sha256sum --check --quiet "$D/VERIFIED.sha256"
sha256sum --check --quiet "$INDEX"
awk -F'  ' '{print $2}' "$INDEX" | awk -F/ 'NF == 3 {print $1 "/" $2}' |
    xargs python3 -B "$D/verify.py"
```

### Mã băm SHA-256 của hồ sơ thực nghiệm

| Nhóm phép thử | SHA-256 của `result.json` |
| --- | --- |
| Điều khiển APB | `0920bd7c32be3ad4ce116e19a4a8ca930e2766dbe93944d554ebb0265d4a4aec` |
| Lõi GEMM và E1 | `682b1a404ae694588fcecc1aef445fee4f32b6b5b94755c25fca84486f7618ab` |
| Tích hợp SoC | `db11d78e3c049b8c17dfd9b7b1691e4a724779a9648a54bea77691c75ad7e31f` |
| Phục hồi | `9b257b1fed894a220e4a9ceb1b8255e9590e4e7d70dc2cbf7e4d477b5f76e3eb` |
| Ngắt W1C/DONE | `60d6771f3b961c24f4de927fac133178c827b1b2d6ba45688998cb01f0a86ae7` |
| Ma trận VT-WRITE | `64e9d5fe94398c0b53714c899ae86cee1f7310f91b1d0386432854873fa2177e` |
