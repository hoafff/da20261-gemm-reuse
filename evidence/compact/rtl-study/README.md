# Sổ bằng chứng A1-Compact · 14/12/2026

[Luận điểm](../../../report/luan-diem-compact.md) · [Đặc tả](../../../SPEC.md) · [Kế hoạch kiểm chứng](../../../report/verification-plan.md) · [Truy vết](../../../report/vplan/compact-traceability.csv)

## Hồ sơ ngày 14/12

- [Chứng minh ghép](../../../research/compact-bounds/README.md) và [log, VCD](bounds.zip). [Hai phản ví dụ của mô hình thiếu điều kiện](bounds-debug.zip) được giữ riêng. Kiểm ngoại tuyến bằng `python3 -B research/compact-bounds/run.py`.
- [UCI Fourier](../../../research/compact-digits/README.md), [số đo](digits/result.json) và [4.356 lượt chạy](digits/runs.zip). Kiểm ngoại tuyến bằng `python3 -B research/compact-digits/run.py`.
- Hai thí nghiệm này độc lập với 99 lệnh dưới đây. [Hồ sơ 99 bước lần ba](previous-99-v3.zip) giữ cấu hình trước khi đổi decoder. Ký hiệu C, D trong bản hiện hành theo vPlan lần bốn.

## A1-Compact V4 · Hồi quy trước khi đưa lên main

[Manifest của bản bàn giao](run.json) ghi 99 lệnh cấp điều phối, 143 hash đầu vào, revision, trạng thái Git lúc bắt đầu và mã thoát. [Gói log](front-end-logs.zip) giữ log của 99 bước, các log con, JSON, ảnh firmware, ELF của các bài thử mới khi có. Đường dẫn tuyệt đối trong log chỉ môi trường ghi nhận. Dùng lệnh từ gốc dự án để tạo thư mục độc lập.

Lần chạy này dùng cây làm việc dựa trên main `a655de3`, với bộ nguồn V4 lấy từ nhánh nghiên cứu. Cả 143 đầu vào đều có SHA-256. Trong đó 142 tệp trùng bản thử ban đầu, bao gồm toàn bộ RTL, firmware và bộ kiểm. Makefile được giới hạn lại theo phạm vi front-end của bản công bố. Trường `git` chỉ commit nền khi bắt đầu chạy, cần dùng cả `input_sha256` để nhận dạng thiết kế. Các phép đo đối chứng lịch sử nằm trong các gói riêng ở cuối trang.

```sh
make compact-docs
make compact-rtl RUN="$PWD/build/compact-$(date +%Y%m%d-%H%M%S)"
python3 -B tools/compact_mutations.py --out "$PWD/build/mutations-$(date +%Y%m%d-%H%M%S)"
```

[Runner](../../../tools/compact_rtl.py) kiểm đầu vào trước và sau, trạng thái formal, điểm cover, ca âm, bộ đếm và số đo OCR tham chiếu. Mốc của lần này là Verilator 5.055 devel, Yosys 0.70+360, SBY 0.70, Clang/LLD 23.1.4. Có 138 cảnh báo lint chưa duyệt, không phát sinh dòng cảnh báo mới so với lần đo đầu. Kết quả `CHECKS_PASSED` chỉ xác nhận các phép kiểm đã lập trình. Lệnh cuối kiểm Optdigits với decoder gốc D. C là cấu hình đã sửa, CMP-ISA-01 ở mức PARTIAL. [Phân loại lint](../../../report/vplan/compact-lint-review.csv) chưa có miễn trừ. Không gọi tổng hợp, bố trí hay đi dây. Bài thử panels dùng danh sách HDL hiện hành và ghi hash phụ thuộc trong inputs.json.

**Đọc kết quả.** Có 94 lệnh trả 0. Năm lệnh âm chủ đích trả 1 và phải có lỗi đầu đúng loại, vị trí. Trình kiểm còn đối chiếu cả thứ tự 99 lệnh, 21 trạng thái prove/cover, sáu manifest firmware kể cả bản sao trong thử nghiệm panels và dựng lại 10 ảnh từ firmware và 15 ảnh RV32 từ mã sinh độc lập. Các ca âm con như sai trọng số, overrun và carry có cơ chế kiểm riêng. [Runner kiểm giao dịch và tạo ảnh](../../../tools/compact_transactions.py) · [Trình đối chiếu ngoại tuyến](../../../tools/check_compact_docs.py) · [Hồ sơ 38 lệnh](previous-38-20261213.zip) · [Hồ sơ lịch sử 17 lệnh trước khi mở rộng](previous-20261213.zip)

| Chứng cứ | Vị trí trong gói log hoặc repo | Cách đọc |
|---|---|---|
| MCU, MMIO và fetch | `mcu-*.hex`, `locked-*.log`, `fixed-*.log` | 15 ảnh giống nhau ở hai bản, trong đó 9 ảnh chạy GEMM cùng CPU. Thử lane, snapshot, vùng không ánh xạ, RVC, bốn mã ngoài profile |
| Sửa decoder | `candidate/instruction_decoder.v`, `locked-write.log`, `locked-irq-*.log`, `locked-ocr/` | Đổi đúng một tệp. Đối chiếu 704 dòng job, phục hồi đủ 8 ISR lỗi và chu kỳ từng lô ở 57 lô tham chiếu |
| Tranh quyền và tiến triển | `locked-p-*.log`, `fixed-p-*.log`, `no-credit.log` | Mỗi bản 5.160 cạnh tranh P0. Ép mất credit phải trượt DMA_GRANT_BOUND. Xem các số liệu ở [vPlan §3.5](../../../report/verification-plan.md#compact-wd-evidence) |
| Formal bổ sung | `fabric`, `reader_wait`, `writer_wait`, `core_steps`, `fifo2`, `fifo8`, `decode` | Mỗi tên có `-prove.log`, `-cover.log` và VCD ở thư mục cover. 7 cặp, 22 điểm cover, tách khỏi 7 tác vụ gốc |
| Kiểm độ nhạy formal | [mutations.zip](mutations.zip) | 7 ca chạy riêng ngoài 99 lệnh. Mỗi ca có log và trace.vcd, kèm hash nguồn và vị trí assertion trong manifest |
| Cận allocator và signed | `contract.log`, `contract-fw/` | Firmware từ chối 0x0FF0 qua SDK, cùng job đi qua ghi CSR trực tiếp. Bốn cạnh hoàn thành cách launch lần lượt 24, 348, 349, 351 chu kỳ |
| Ghi C và đọc lại | `write-sweep.log`, `write-352.hex` | 352 hình dạng chạy hai lần, 143.000 word ghi đúng, 3.168 ACK panel. Có 4.752 cạnh chờ chủ động trên 4.986 cạnh chờ ghi. Tổng byte đọc A+B khớp dự đoán ở 704 job |
| Độ nhạy của checker | `write-address.log`, `write-data.log`, `write-ack.log`, `irq-drop.log` | Ba sai lệch tại chỉ số 64 và một lần ngắt bị ép mất, đều trượt đúng chỗ |
| IRQ, lỗi và reset ấm | `irq-0.log` tới `irq-7.log`, `faultirq-0.hex` tới `faultirq-7.hex` | So riêng ca 4 và 6 có W1C trùng ERROR. Cùng PANELS và bộ chẩn đoán, một ca ghi muộn rồi HALT, một ca reset ở DRAIN. MCU ghi và đọc đúng 81 word mới trong từng ca |
| Watchdog và PERF | `control-edges.log`, `control-base.log`, `write-sweep.log`, `irq-7.log` | Controller Compact kiểm timeout thực ở 4.096 và 8.192, Base hồi quy riêng. 34 là gap lớn nhất trong 704 job tốt. Không dùng làm cận mọi lịch |
| C ghi một phần | `panels/case2.log` và `panels/case4.log` | Cùng chẩn đoán, 65 và 64 write. Kiểm trap, reset và readback |
| Preflight và stream | `compact-preflight.log`, `compact/reader-boundary/result.json` | Hai sweep khác biên. Ca lỗi carry và overrun phải trượt đúng vị trí |
| Mô phỏng ứng dụng | `compact/blocks/compact-ocr/` | 57 lô và 4.000.450 chu kỳ của firmware tham chiếu. Lỗi trong negative.log là lỗi trọng số có chủ ý |
| Formal | `apb-prove.log`, `apb-cover.log`, `compact-formal.log` | 7 tác vụ. Đọc đúng giả định và cutpoint trong vPlan |
| Phân bố ứng dụng | [workloads.json](workloads.json) | Chạy `python3 -B tools/compact_workloads.py` từ gốc để đối chiếu 131.072 shape với quy tắc theo word và đọc hai trace đã lưu |

### Tự kiểm sai lệch LOAD/STORE

Mở hai log của cùng chương trình `mcu-reserved.hex`. Các PC 0x12C và 0x268 dùng cùng mã lệnh `0x0020C023`, còn 0x138 và 0x274 đọc lại. Dòng P0/APB ghi PC, địa chỉ bus, hướng, strobe, dữ liệu và lỗi. Dòng TRAP ghi mepc, mcause và mtval.

```sh
for version in locked fixed
do
  unzip -p evidence/compact/rtl-study/front-end-logs.zip "$version-reserved.log" |
    grep -E '^(P0|APB|TRAP|WB) 00000(12c|138|268|274) |^ACCESS_END'
done
```

D thực hiện hai lần ghi strobe 1 trong đoạn trích và đọc lại 0x807FF35A ở cả hai địa chỉ. C phát hai trap 2 tương ứng và đọc lại 0x807FF381. Cả ảnh thử có 16 trap trên C, 8 trên D. [Bản sửa](../../../front-end/rtl/variants/load-store-funct3.patch) được áp vào bản sao đã chuẩn hóa LF trong RUN. SHA-256 nguồn gốc là `bb5cf94fe9296d578c02e70f32b7d602588d340c28ea701296550fb5f13a7f0e`. Sau khi áp, SHA-256 là `49a482398e493ef885627f567a290c7c64a213e7e98d5e965235d56384136a32`. Đúng hash và đúng danh sách nguồn là hai yêu cầu riêng.

[Trình sinh biến thể](../../../tools/compact_mutations.py) dùng bản gốc trong ca decode và tạo sáu thay đổi sai trong bản sao các khối khác. Kiểm đầu ra SBY, vị trí assertion và VCD. Ca `decode/trace.vcd` của bộ này là phản ví dụ tại cổng decoder. Ảnh SoC ở trên mới chứng minh hậu quả trên RAM và MMIO.

**Hiệu chỉnh thử nghiệm.** Khi thử (32,32,128), A chiếm trọn [0x1000,0x2000), nên 0x1FFE đã bị khóa. Ca này dùng fetch 0x2000, còn các dải A ngắn dùng 0x1FFE để thử lỗi nửa sau. Vòng tạo tải ngắn ban đầu cũng kết thúc trước DONE. Bản lưu yêu cầu đọc đúng pending trước dùng C. Bài formal core ban đầu cắt cả fatal nên cho phép trạng thái vi phạm kiểm tra nội bộ. Bản lưu giữ logic fatal thật, chỉ cắt required. Kết quả ban đầu là lỗi giả định trong môi trường kiểm tra.

### Đọc lại một giao dịch lỗi

Từ gốc repo, đối chiếu một cặp khác nhau ở việc có trả xong giao dịch cũ trước reset hay không.

```sh
for i in 4 6
do
  unzip -p evidence/compact/rtl-study/front-end-logs.zip "irq-$i.log" | grep '^IRQ_'
done
```

Cả hai phải ghi `collision=1`, đọc ERROR pending, cùng CODE/ADDR/INFO và PANELS. STATUS trước reset khác nhau ở DRAIN và HALT. Đọc C lúc khóa gây trap 5. Trong `IRQ_RESET`, lần lượt có `partial=65 late=1` và `partial=64 late=0`. Dòng cuối mỗi ca có `fresh=81 readbacks=81 done_isr=1`. [Chi tiết cấu hình và các ca còn thiếu](../../../report/verification-plan.md)

**Lưu ý về phương pháp.** Hai lần dựng thử monitor đã phát hiện sai giả định của testbench. CPU có thể gây chờ ngoài cuối panel. Việc ép tín hiệu rảnh chung P0 có thể làm sai luồng response và sinh lỗi 0x14 giả. Bản chạy lưu ở đây tách tranh chấp CPU khỏi các cạnh chờ chủ động và chỉ chặn credit nhận yêu cầu DMA. Không ghi nhận lỗi 0x14 thử nghiệm đó là lỗi RTL. Các phép thử dùng mô phỏng hai trạng thái, ảnh RAM nạp trong reset và tiêm lỗi nội bộ. Không suy ra khả năng khởi động lạnh từ reset ấm.

## Đối chứng nghiên cứu trước khi thay tài liệu

[Gói gốc ngày 13/12](review-20261213.zip) có SHA-256 `02fa03d231f4025490eef20ec382fe86f374c76327a12d53c63792acfbcb25fe`. Các tài liệu và bảng 81 ID bên trong là ảnh chụp trước khi sửa. Kế hoạch hiện hành và bảng 95 ID nằm ngoài gói. Các bảng trích [effects.csv](effects.csv), [jobs.csv](jobs.csv) và [modes.json](modes.json) giữ nguyên giá trị và thứ tự, CSV chuẩn hóa xuống dòng LF. `!` trong cột evidence phân cách tên ZIP và tệp bên trong.

Để kiểm lại 33 phép đo ứng dụng, 16 cặp job, mã máy và log formal cũ mà không biên dịch, chạy từ gốc repo. Tắt tùy chọn tối ưu Python khi dùng verify.py vì trình kiểm lịch sử có assert.

```sh
D=$(mktemp -d)
unzip -q evidence/compact/rtl-study/review-20261213.zip -d "$D"
P="$D/DA20261-evidence"
(cd "$P" && sha256sum --check --quiet SHA256SUMS && python3 -I -B verify.py)
```

Việc dựng lại đầy đủ 33 phép đo lịch sử cần checkout nghiên cứu `7600d0367defcf5814fd5086ee0b69fdc11df94f` với đúng 123 tệp đã khóa, bao gồm README, Makefile và SPEC cũ. Commit này không thuộc lịch sử công bố trên main. Các bước kiểm ngoại tuyến phía trên và hồi quy V4 chạy được từ bản clone main. Nếu có kho nghiên cứu chứa commit cũ, đặt biến `RESEARCH` thành đường dẫn tới kho đó, rồi tiếp tục trong cùng shell.

```sh
git clone --quiet --local --no-checkout "$RESEARCH" "$D/source"
git -C "$D/source" checkout --quiet --detach 7600d0367defcf5814fd5086ee0b69fdc11df94f
(cd "$D/source" && sh "$P/reproduce.sh" "$D/rebuilt")
```

### Kiểm riêng ISA và đối chứng chia đôi

Đã chạy hai phép kiểm trên bản sao Git sạch tại revision trên sau khi đối chiếu đủ 123 hash đầu vào. [Gói dựng lại](rebuild.zip) lưu mã biến thể, lệnh build, ELF và ảnh RAM, hai trace, kết quả giải mã và manifest SHA-256. Cả 16 dòng jobs.csv trùng bản lưu từng byte. Ba word store lần lượt là 0x46, 0 và 0x46. Với biến thể chia đôi, chỉ đổi hàm tính điều kiện giữ và địa chỉ nền dùng chung cho core và reader. Monitor đo cửa sổ giống nhau trên cả hai bản.

Sau khi tạo `D`, `P` và checkout `$D/source` như trên, có thể chạy riêng hai ca này mà không cần chạy cả reproduce.sh.

```sh
(
  set -eu
  cd "$D/source"
  sha256sum --check --quiet "$P/logs/inputs.sha256"
  sh "$P/isa/execute.sh" "$D/replay-isa"
  python3 -B "$P/strip.py" "$D/replay-strip"
  cmp "$P/strip1/jobs.csv" "$D/replay-strip/jobs.csv"
)
```

Các lệnh sao chép và dựng lại toàn bộ là hướng dẫn cho người duyệt có kho Git đầy đủ và toolchain phù hợp. Trong đợt sửa tài liệu, đã kiểm lại gói đối chứng ngoại tuyến và chạy hồi quy front-end mới. Chưa dựng lại trọn bộ 33 phép đo, chưa chạy VWW lần nữa, chưa thu coverage mã toàn chip. Các phép kiểm đang mở, giới hạn phần cứng và trách nhiệm tích hợp xem trong vPlan.
