# UVM cho A1-Compact V4

Phạm vi: controller APB/RAL, GEMM Core, issuer E1, DMA và SoC chạy firmware thật. Tầng controller dùng mã sẵn có ở thư mục bên cạnh. Chỉ sáu suite ctrl, units, soc, recovery, irq, full nằm trong phạm vi đã xác minh; bản thử phụ khác không thuộc baseline. Không sửa RTL, SDK hay danh sách nguồn của chip. Các kiểm tra này **bổ sung** cho [SPEC](../../../SPEC.md), [vPlan](../../../report/verification-plan.md) và [95 yêu cầu](../../../report/vplan/compact-traceability.csv), không thay thế signoff.

## Chạy từ gốc repo

Cần môi trường EDA của repo (`tools/eda`, Verilator có UVM và coverage, GCC, công cụ RISC-V của SDK), Python 3.12+ và ba đầu vào đã có trong working tree: [controller](../ctrl/), [bộ sinh CSR](../gen_csr.py), `front-end/uvm/third_party/uvm2020.3.2.gz`. Nếu chỉ lấy commit `420cf33` thì chưa đủ các tệp UVM chưa commit. Không tải thư viện qua mạng. Runner kiểm SHA-256 archive Accellera trước khi giải nén.

Dùng thư mục output **chưa tồn tại**. Mỗi lệnh dựng lại một executable; chạy tuần tự để giảm tải. Các lượt gốc chạy ctrl với `--jobs 1`, units với `--jobs 2`, soc với `--jobs 1`, các suite còn lại theo lệnh dưới. Máy ít RAM dùng `--jobs 1` và `--parallel 1`. Tạm thời cần khoảng 1 GB đĩa trống mỗi lần biên dịch và khoảng 250–400 MB cho mỗi bộ kết quả còn giữ đủ object. Thời gian chạy phụ thuộc máy. Các lần chạy không cần tài khoản hay phiên Codex.

```sh
D=front-end/uvm/dot
R=build/uvm-repro
python3 -B "$D/test_trace.py"
python3 -B "$D/test_oracle.py"
python3 -B "$D/run.py" ctrl  --out "$R/ctrl"  --seed 17 --extra-seed 73 --extra-seed 20261 --jobs 1
python3 -B "$D/run.py" units --out "$R/units" --seed 17 --extra-seed 73 --extra-seed 20261 --jobs 2
python3 -B "$D/run.py" soc   --out "$R/soc"   --seed 17 --extra-seed 73 --extra-seed 20261 --jobs 1
python3 -B "$D/test_manifest.py" "$R/units"
python3 -B "$D/test_evidence.py" "$R/ctrl/ctrl.dat" "$R/ctrl/drop_done.log"
nice -n 12 python3 -B "$D/recovery/run_recovery.py" --out "$R/warm" --seed 17 --jobs 1
nice -n 15 python3 -B "$D/irq/run_irq.py" --out "$R/irq" --seed 17 --jobs 2
nice -n 12 python3 -B "$D/full/run_full.py" --out "$R/full" --seed 17 --jobs 1 --parallel 2
python3 -B "$D/verify.py" "$R/ctrl" "$R/units" "$R/soc" "$R/warm" "$R/irq" "$R/full"
PYTHONDONTWRITEBYTECODE=1 make compact-docs
```

Một lệnh `run.py` chỉ có `--seed 17` dùng được để debug nhanh. [verify.py](verify.py) cố ý yêu cầu đúng ba seed trên cho ctrl, units và soc. Các ca âm chỉ chạy ở seed chính. Coverage .dat của ca âm nằm riêng và không được cộng vào mức đạt. `make compact-docs` chỉ kiểm tính nhất quán và replay bằng chứng gốc.

## Kiểm tra gì, tại cạnh nào?

| Cấu hình | Kích thích và quan sát | Tiêu chí |
| --- | --- | --- |
| B · controller | APB agent và peer chủ động; lấy mẫu ACCESS trước cập nhật; RAL sinh từ 25 CSR | 7 trạng thái × 25 offset × R/W × 16 strobe = 5.600 ô. Event × enable × W1C × strobe = 512 bin, mỗi bin đúng một lần mỗi seed. So mirror, lỗi, pending và IRQ; watchdog 0/4.096/8.192. |
| B · core | [units.sv](units.sv) dùng sequencer, driver và scoreboard. Stall ở input và sink; reset khi đang nhận, đang issue và đang giữ output | [Mô hình K4](units_model.py) dựng owner/ctx và bốn tổng signed 18 bit độc lập. Đối chiếu từng issue và retire, C 32 bit, sau đó DONE **đúng cạnh kế**. Phân biệt ca reset làm huỷ issue với job hợp lệ. |
| B · issuer | 32 ca chủ cũ R/W × chủ mới R/W × delay 0…3 × OK/lỗi. Thêm read B, AGU, orphan, response mơ hồ và reset held/debt | Owner cũ nhận response. Offer mới chỉ dành chỗ khi được phép, kể cả cạnh thay nợ. Không đổi payload khi held. Phản hồi mơ hồ không xóa nợ B. |
| C · tích hợp | [jobs.c](jobs.c) chạy trên MCU, [monitor UVM](dot_pkg.sv) thụ động. Virtual sequence chỉ cắt credit ở các lịch stress | [Core](core.svh): frame, keep/last, quota từ **beat B cuối do oracle dự báo**, từng kết quả. [DMA](dma.svh): nợ trước cạnh, địa chỉ và dữ liệu, P0, ACK. [SoC](soc.svh): IRQ/ISR, W1C, đọc lại C và hai guard, marker, exit. |
| C · phục hồi | [recovery](recovery/) dùng 1 ELF, duy nhất một lần preload. Reset chân ngoài, kiểm nhả hai FF, giữ RAM theo từng byte ghi có grant | Job đầu 8×9×4; job sau 7×9×73 chuyển A/B/C từ 1000/2000/3000 sang 1800/2800/3800 (hex). So shadow 4.096 word lúc reset, mọi địa chỉ đọc và ghi, hai guard, 63 C và 63 readback sau reset. |
| C · W1C/DONE | [irq](irq/) dùng STORE MCU thật, chỉ cắt credit DMA để căn thời điểm nhận ghi C cuối vào IDLE/SETUP/ACCESS của APB | W1C = DONE −1/0/+1 cạnh với hai mức enable. Đối chiếu pending, chân IRQ, đồng bộ hai FF, ISR và tiêu thụ đúng một lần. CPU tạm che ngắt lúc tạo collision. |
| C · VT-WRITE | [full](full/) dùng 1 ELF, 1 executable và 8 shard độc lập, mỗi shard một M do word 0x3ff0 chọn | M=9…16, N={8,9,16,32}, K={63,64,65,73,74,85,86,102,103,127,128}. Mỗi shape: polling và IRQ ở lịch tự nhiên, lặp cả hai với ba cạnh chờ tại lần ghi cuối **từng panel**. |

Ở C, các cấu hình dùng `rtl/compact.f`, `A_ONLY=RETAIN_A=DMA_E1=1`, `R4_MACRO_SIM` và hai model SRAM. Không lái APB song song với MCU. Lịch tự nhiên vẫn có thể gặp tranh P0. Lịch cưỡng bức không dùng để kết luận hiệu năng hay cận tiến triển bình thường.

[oracle.py](oracle.py) dựng các địa chỉ từ tọa độ dense, gom word liên tiếp trong từng frame, dự đoán luồng và C theo chỉ số toàn ma trận. Mô hình không nhập logic RTL hoặc reference cũ. [test_oracle.py](test_oracle.py) kiểm neo signed, keep 1/3/7/F, endianness, biên dương +65.536 của K4 và số word. [verify.py](verify.py) tính lại số word bằng hợp các khoảng căn 4 byte trong từng frame: với (15,32,73) và (15,32,74), số đọc (A,B) lần lượt là (770,1.168) và (1.168,1.184).

## Cách đọc bằng chứng

- Mỗi thư mục có `result.json`: trạng thái, git HEAD, hash nguồn đã dùng, lệnh, seed, thời gian, mã thoát, hash log/executable/fixture và hit count. VT-WRITE tách `m9/`…`m16/` có manifest con và SHA-256 trong manifest cha. Không ghi đè run cũ. Thay đầu vào khi test còn chạy khiến gate từ chối.
- **Phiên bản khi replay:** giữ nguyên commit gốc trong manifest. Verifier chỉ chấp nhận SHA đầy đủ, chữ thường, đúng HEAD hoặc là commit tổ tiên đã kiểm bằng Git, và vẫn so khớp toàn bộ đầu vào theo SHA-256. Không dùng replacement ref hoặc tự tải object. Thiếu lịch sử, nhánh không liên quan hay thay một nguồn đã đo đều không qua. Kiểm tại máy gốc với Git 2.56.0; cần bản Git hỗ trợ `--no-lazy-fetch`. So thêm `sha256sum --check --quiet front-end/uvm/dot/RUNS.sha256` để đối chiếu chính xác 6 manifest cũ và 8 shard (không áp dụng cho lần chạy mới).
- [evidence.py](evidence.py) kiểm đúng tên và số hit trong `SystemC::Coverage-3`; không coi một tệp có dữ liệu bất kỳ là bằng chứng. [test_evidence.py](test_evidence.py) phá dữ liệu trong bộ nhớ để thử các gate. [verify.py](verify.py) không thực thi câu lệnh lấy từ log. Nó đối chiếu cả đường dẫn tuyệt đối trong lệnh, seed và tập fixture. Chạy tại máy và đường dẫn đã tạo log. Số stage, hash, banner, tổng traffic và coverage phải khớp với dữ liệu ở checkout hiện tại.
- Đối chứng âm phải có đúng một lần kích lỗi trước đúng một UVM_FATAL với ID dự kiến, không UVM_ERROR, một summary, `$finish` và rc=0. Crash, signal, timeout, log thiếu, hoặc cùng có banner PASS đều không được tính. Lỗi được chủ động đưa vào rồi DUT **xử lý đúng** là test dương, không phải ca âm.
- Controller dùng bản sao run-local với nhánh `+DROP_MASKED_DONE`; probe W1C ở top có `+BAD_PRIORITY` trong filelist riêng; không đổi file RTL. Core, DMA và SoC có probe thay đổi tín hiệu mô phỏng; riêng BAD_SUM, BAD_TAKE, BAD_COMPLETE và BAD_REPLAY chỉ làm sai mẫu vào checker, không phải mutant sản phẩm. BAD_RESPONSE ép phản hồi mồ côi trước khi job mới bắt đầu.
- VT-WRITE sinh bản sao riêng của **testbench** trong thư mục run, thay lịch stress nhanh bằng [panel_seq.svh](full/panel_seq.svh), bổ sung [ba probe](full/inject.svh) và thu hẹp ngoại lệ hold về `native_cancel`. Bản ngắn và bản dài không gộp database. Kiểm bất biến sau fatal nằm ở phục hồi; bản ngắn không chứng minh hết trường hợp này.
- Khi đọc log cần tách 2 cảnh báo UVM do `UVM_NO_DPI` (NO_DPI_USED, NO_VISIT_CHECK) và 6 WIDTHEXPAND có sẵn ở `rtl/common/rv_fifo.sv:18,26,28` trong units/SoC. Không xem đây là miễn trừ lint. Verilator là mô phỏng hai trạng thái.

## Bàn giao

[Xem phạm vi từng dòng MDV](coverage.csv), [kết quả chạy](RESULTS.md) và [phản biện SPEC/vPlan, RTL và quy trình](REVIEW.md). Đây là các bằng chứng theo profile, không công bố 100% thiết kế. Chưa đóng mọi độ trễ ISR/IRQ, tổ hợp timeout/progress, bão hòa counter, quyền bộ nhớ và trap ISA. Chưa chạy lại signoff formal, 4-state, code coverage, GLS, DFT, boot vật lý hoặc timing. Không sửa trạng thái chính thức của vPlan.
