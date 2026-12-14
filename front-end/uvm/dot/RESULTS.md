# Bằng chứng chạy cục bộ · 14/12/2026

Repo `da20261-gemm-reuse`, nhánh `main` tại `420cf33f7d81c64769f663a3efd753d1592e9ac2`, có thay đổi chưa commit trước khi chạy. Verilator 5.055 devel `v5.054-129-g14bd81f66 (mod)`, Accellera UVM 2020.3.2, `UVM_NO_DPI`. Máy chạy Python 3.14.9 và GCC 16.2.1; manifest firmware ghi Clang/LLD 23.1.4, `rv32ic_zicsr`/`ilp32`. Mỗi thư mục dưới đây ở `build/` (bị Git bỏ qua). Xem `result.json` và từng log/.dat để phân biệt kết quả mô phỏng với kiểm tra lại bằng Python. Các số dưới đây là kết quả đo trong phạm vi đã nêu, không phải tỷ lệ đóng vPlan.

## Controller, Core và Issuer

- **dot-ctrl-03**, seed 17, 73, 20261. Mỗi seed 14.236 giao dịch APB, 5.600 ô quyền, 512/512 bin IRQ (mỗi bin 1 hit), 7 cover property có kích hoạt, RAL 25 thanh ghi với 27 frontdoor access. Có 528 launch, 256 DONE, 268 error, 6 reject, 24 snapshot, 3 timeout, 5 abort. Không cộng các đại lượng này thành số job. Ma trận chính duyệt xác định; seed chỉ thay pause.
- **dot-units-02**, cùng ba seed. Tổng 60 job, 7.374 word C, 47.856 retire K4 có đối chiếu tag và bốn tổng con, 96 phép kiểm issuer (32 tổ hợp × 3 seed): 48 response OK cho phép thay nợ, kể cả cùng loại chủ, và 48 response lỗi khớp chủ trả nợ cũ nhưng không nhận yêu cầu thay thế. Nợ B chỉ được giữ trong probe response mơ hồ riêng. Mỗi seed có thêm hai issue và một commit trong probe reset, nên raw coverage 15.954 issue / 15.953 commit khác 15.952 retire chấm theo oracle. Mỗi seed 16 lần thay nợ, 16 response lỗi, có witness B, AGU, orphan, response mơ hồ, reset ở held/debt, issue và output đang stall.
- **dot-soc-04**, cùng ba seed. 18 hình dạng × polling/IRQ × 2 lịch × 3 seed = 216 job, 108 IRQ, 191.256 đọc DMA, 183.060 beat input, 29.472 ghi C và 636 ACK panel. Mỗi seed có 4.520 cạnh tranh P0, 1.162 cạnh chồng response và grant, 106.784 stall input và 19.336 stall output. Kích lỗi response A tại 0x1000, B tại 0x2000 và ghi C tại 0x3400 ở seed 17: lần lượt 0x10, 0x10, 0x11; kiểm cả ERR_INFO, không commit và STATE=6, không chỉ nhìn tín hiệu chung HALT/DRAIN.

## Khôi phục sau lỗi

**dot-warm-02**, seed 17. Cả 7 ca đều reset bằng chân ngoài, chỉ nạp RAM một lần, so shadow 4.096 word, chạy job mới 7×9×73 ở A/B/C khác, ghi và đọc lại đúng 63 word C. Không coi C của job lỗi hợp lệ. Cột thứ hai đếm **ghi đã nhận**, không suy ra bằng số panel.

| Ca 8×9×4 trước reset | Word đã ghi | Panel đã commit |
| --- | ---: | ---: |
| Lỗi ACK cuối cùng trùng lỗi metadata | 72 | 1 |
| Offer bị giữ, fatal, nhận muộn, response lỗi, DRAIN → HALT | 65 | 1 |
| Reset khi vừa có nợ trong DRAIN | 65 | 1 |
| Reset khi offer còn bị giữ | 64 | 1 |
| Giữ ghi cuối ba cạnh rồi hoàn thành bình thường | 72 | 2 |
| Lỗi đọc A đầu tiên | 0 | 0 |
| Lỗi đọc B đầu tiên | 0 | 0 |

Ở ca nhận muộn có 4 cạnh DRAIN, 1 response lỗi sau fatal đầu, 270 cạnh output còn giữ trong DRAIN/HALT. Chẩn đoán đầu không bị ghi đè. Tín hiệu cũ có thể trả nợ, nhưng cấm output handshake, panel ACK hoặc complete sau fatal. Ca stale-response cưỡng bức một response khi vừa nhả reset. Ca stale-write đổi **mẫu quan sát** của giao dịch mới, không phải lỗi RTL thật. Chưa thay thế kiểm chứng V2-ERR-005: `lw` vào C bị khóa ở đúng 8×9×32, chủ giao dịch, cause=5 và PC của trap.

## W1C tại MCU

**dot-irq-02**, seed 17. Một job 1×1×1 mỗi ca. Δ là cạnh ACCESS của W1C trừ cạnh complete. MCU thật phát STORE; testbench điều chỉnh thời điểm cấp credit DMA, không lái APB.

| IRQ_ENABLE.DONE | Δ = −1 | Δ = 0 | Δ = +1 |
| --- | --- | --- | --- |
| 0 | 0 cạnh pin cao / 0 ISR | 0 / 0 | 0 / 0 |
| 1 | 134 / 1 | 138 / 1 | 1 / 0 |

Mỗi ca tiêu thụ đúng một sự kiện. Cùng cạnh thì DONE còn pending; ghi trễ một cạnh khi CPU đang che ngắt có thể chỉ bật pin một cạnh. Đây là số đo trên firmware này, không phải cận latency. Probe dùng MMIO trực tiếp và ISR SDK; nó không đi qua `gemm_run()` để thiết lập `expected_panels` (xem [job.c](../../../software/sdk/bsp/job.c), dòng 57, 68–71, 105). Không dùng probe này làm bằng chứng trả `GEMM_OK`; phần đó do firmware thường trong soc/full kiểm.

## VT-WRITE với UVM

**dot-full-01**, seed 17. Cả 8 shard M=9…16 qua gate; 352 shape × 2 chế độ × 2 lịch = **1.408 job**, 704 IRQ, 286.000 word C kiểm ở đường ghi và đọc lại MCU, 6.336 panel ACK. 3.168 lần giữ ghi cuối panel, 9.504 cạnh chủ động trong 9.995 cạnh chờ ghi quan sát. Có 26.052 cạnh chờ đọc và 1.751.052 beat đầu vào.

Tổng 1.844.492 DMA read khớp stream dự báo từng địa chỉ và dữ liệu. Tách theo địa chỉ dự báo đã đối chiếu: A 773.516 word, B 1.070.976 word; mô hình khoảng độc lập kiểm lại từng shape. Đây là **một họ toán hạng** trong tám ảnh khác word chọn M, không phải 1.408 lần lấy mẫu ngẫu nhiên độc lập. Ở M=9 đã bắt đổi vùng B → A tại lượt đọc chỉ số 126, ACK sớm và sai dữ liệu C ở chỉ số 64.

## Kiểm độ nhạy và xác minh

**15 đối chứng âm có chủ đích**, mỗi ca bắt đúng một UVM_FATAL dự kiến, không tính là lỗi của run dương. Không xem đây là mutation coverage của chip.

| Loại | Số | Tên ca |
| --- | ---: | --- |
| Bản sao RTL run-local | 2 | ctrl/drop_done, irq/bad_priority |
| Ép tín hiệu mô phỏng | 9 | soc/core_value, dma_order, soc_readback, core_quota, core_done_timing; recovery/stale_response; full/bad_region, bad_ack64, bad_data64 |
| Làm sai mẫu đưa vào checker | 4 | units/false_reservation, sum_bit; recovery/early_complete, stale_replay |

Các lần thử lỗi không được đổi nhãn: ctrl-01 có vấn đề nhiều driver; soc-01 có cảnh báo chiều rộng; warm-01 và irq-01 báo dây chuyền ở ca âm nên bị từ chối. Bản sau sửa chẩn đoán để dừng ở nguyên nhân đầu, giữ nguyên gate. Tệp thử nghiệm ở thư mục `locked/` không thuộc sáu chiến dịch đã xác nhận, không có kết quả mô phỏng được công nhận. Không dùng làm chứng cứ nghiệm thu.

Bộ kiểm tra offline đã từ chối 15 dữ liệu coverage sai, 7 biến thể kết thúc/ca âm không hợp lệ, 8 manifest sai. Bản SHA-256 của tập tệp được công bố trong [bảng kê](VERIFIED.sha256); chạy từ gốc repo để kiểm. Không tính dữ liệu chưa xác minh vào bảng kê.

```sh
D=front-end/uvm/dot
sha256sum --check --quiet "$D/VERIFIED.sha256"
python3 -B "$D/test_trace.py"
python3 -B "$D/test_oracle.py"
python3 -B "$D/test_evidence.py" build/dot-ctrl-03/ctrl.dat build/dot-ctrl-03/drop_done.log
python3 -B "$D/test_manifest.py" build/dot-units-02
python3 -B "$D/verify.py" build/dot-ctrl-03 build/dot-units-02 build/dot-soc-04 build/dot-warm-02 build/dot-irq-02 build/dot-full-01
```

`make check` kiểm khóa nguồn và cấu trúc; `make compact-docs` báo `COMPACT_DOCS_OK (consistency and replay only)`. 95 yêu cầu gốc vẫn có 90 PARTIAL, 3 DEFERRED, 2 OPEN. [Bản đồ](coverage.csv) liên kết 18 mục MDV với 37 ID, **không** tuyên bố đã đóng 37 yêu cầu. Xem [hướng dẫn chạy lại](README.md).

## Mốc đối chiếu artifact

SHA-256 dưới đây dành cho `build/dot-<tên>/result.json` của lần chạy tại máy này. Một lần chạy khác có đường dẫn/thời gian khác nên không đòi hash manifest mới giống hệt. Hash nguồn, kích thích và tiêu chí so sánh có ý nghĩa riêng. Dùng `VERIFIED.sha256` để đối chiếu danh sách đầu vào và tài liệu trước khi tái chạy. Không có cam kết tái lập chỉ từ commit `420cf33`.

| Run | SHA-256 của manifest |
| --- | --- |
| ctrl-03 | `0920bd7c32be3ad4ce116e19a4a8ca930e2766dbe93944d554ebb0265d4a4aec` |
| units-02 | `682b1a404ae694588fcecc1aef445fee4f32b6b5b94755c25fca84486f7618ab` |
| soc-04 | `db11d78e3c049b8c17dfd9b7b1691e4a724779a9648a54bea77691c75ad7e31f` |
| warm-02 | `9b257b1fed894a220e4a9ceb1b8255e9590e4e7d70dc2cbf7e4d477b5f76e3eb` |
| irq-02 | `60d6771f3b961c24f4de927fac133178c827b1b2d6ba45688998cb01f0a86ae7` |
| full-01 | `64e9d5fe94398c0b53714c899ae86cee1f7310f91b1d0386432854873fa2177e` |
