# Waveform DMA khi issuer E2 bị stall

Sau một bước có `rst_n && req && !ready`, issuer phải giữ `req` cùng `write/addr/data` cho tới khi fabric nhận. Hai VCD dưới đây do Yosys-SMTBMC xuất từ hai lần chạy formal riêng. Witness `.yw` của mỗi lần chạy khớp byte với witness đã lưu trong evidence. Trục ngang là **bước formal**. [Issuer đang build](../rtl/gemm/dma/issuer/r4_issuer.sv) · [Assertion và cover](../formal/issuer_e2.sv)

![Hai witness theo từng bước. RTL gốc giữ req ở bước 2. Bản tiêm lỗi làm rơi req dù dma_held vẫn bằng 1.](issuer-e2-stall.svg)

| Trace | Quan sát | Tệp để kiểm |
| --- | --- | --- |
| **RTL gốc · cover đạt** | Bước 1 phát yêu cầu đọc `0x2000` khi `ready=0`. Bước 2 giữ `req=1` và địa chỉ cũ, `halt=1`, `ready=1`. Cover `dma_held && halt && fire` đạt. | [VCD nén](issuer-e2-cover.vcd.gz) · [Witness trace2](../../evidence/standalone/formal/cover/engine_0/trace2.yw) · [Log cover](../../evidence/standalone/formal/cover/logfile.txt) |
| **Có tiêm lỗi · phản ví dụ** | Patch bỏ nhánh `held` khi tạo `req`. Bước 1 phát yêu cầu đọc `0x26f4` bị stall. Bước 2 `dma_held=1` nhưng `req=0`, vi phạm `assert(req)`. | [VCD nén của bản tiêm lỗi](issuer-e2-injected-fail.vcd.gz) · [Patch](../../evidence/standalone/formal/negative/stall-mutation.patch) · [Witness](../../evidence/standalone/formal/negative/trace.yw) · [Log FAIL](../../evidence/standalone/formal/negative/logfile.txt) |

Giải nén một tệp `.vcd.gz` bằng `gzip -dc` rồi mở VCD trong GTKWave. Trong scope `issuer_e2_formal`, xem `rst_n`, `req`, `ready`, `dma_held`, `halt`, `addr` và `fire` (`req && ready`). Hai witness có kích thích khác nhau. Harness cố định M=N=32, K=128 và các vùng A/B/C. [Cấu hình prove và cover](../formal/issuer_e2.sby) · [Kết quả prove trên RTL gốc](../../evidence/standalone/formal/prove/PASS)

## Tái lập từ gốc repo

Dùng bộ công cụ của lần ghi để so byte witness. Task `prove` của bản tiêm lỗi trả mã 2 và báo `assert(req)` sai ở bước 2. Lệnh dưới đây chỉ áp patch vào bản sao trong thư mục tạm. [Phiên bản công cụ](../../evidence/standalone/tools.txt)

```sh
w=$(mktemp -d)
make formal RUN="$w/base"
cmp "$w/base/formal/cover/engine_0/trace2.yw" evidence/standalone/formal/cover/engine_0/trace2.yw

mkdir -p "$w/mutant/rtl/gemm/dma/issuer"
cp -R front-end/formal "$w/mutant/formal"
cp front-end/rtl/gemm/dma/issuer/r4_issuer.sv "$w/mutant/rtl/gemm/dma/issuer/"
patch -s --fuzz=0 -p1 -d "$w/mutant" < evidence/standalone/formal/negative/stall-mutation.patch
eda="$PWD/tools/eda"
rc=0
(cd "$w/mutant/formal" && "$eda" sby -d "$w/fail" issuer_e2.sby prove) || rc=$?
test "$rc" -eq 2 && cmp "$w/fail/engine_0/trace.yw" evidence/standalone/formal/negative/trace.yw
```
