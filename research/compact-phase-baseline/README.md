# Compact V4: mốc đo pha trước khi thử nạp trước K4

**Chỉ có mốc nền RTL. Chưa cài đặt hoặc đo B-only, A-only hay A+B.** Nguồn [main1 508ccd28][1], Compact với `A_ONLY=RETAIN_A=DMA_E1=1`, TK64 và hai model SRAM chức năng trong repo. Dùng Verilator theo `tool.txt`, mô phỏng hai trạng thái, seed 73. Chỉ thay include để quan sát trong bản sao testbench; không sửa RTL thiết kế. [Bộ sinh ảnh RV32I][2] tạo firmware polling và dữ liệu, không phải ELF SDK. Testbench nạp ảnh và CRC qua chân, kiểm bộ nạp báo RUN sau đọc kiểm.

## Số đo mốc nền

| M×N×K | Cạnh launch→complete | LOAD_B / PLAN / A-read / ISSUE / RETIRE | P0 đọc A / đọc B / ghi C | Cơ hội cục bộ B / A / B+A |
|---|---:|---:|---:|---:|
| 8×8×64 | 1161 | 259 / 16 / 144 / 256 / 32 | 128 / 128 / 64 | 240 / 135 / 375 |
| 8×32×64 | 3804 | 1054 / 64 / 576 / 1024 / 128 | 128 / 512 / 256 | 960 / 540 / 1500 |
| 1×10×32 | 555 | 398 / 16 / 32 / 40 / 32 | 8 / 112 / 10 | 105 / 28 / 133 |
| 7×16×73 | 2665 | 602 / 38 / 324 / 608 / 76 | 138 / 292 / 112 | 520 / 282 / 802 |
| 16×25×65 | 15460 | 4866 / 136 / 1176 / 1768 / 272 | 1104 / 1198 / 400 | 2580 / 990 / 3570 |
| 1×1×1 | 24 | 6 / 1 / 2 / 1 / 2 | 1 / 1 / 1 | 0 / 0 / 0 |

Lấy mẫu ngay trước cập nhật thanh ghi ở cạnh lên, gồm **launch**, không gồm **complete**. Các pha trong bảng không cộng thành toàn cửa sổ; ví dụ còn LOAD_A, PACK và chờ hoàn tất. Kiểm thứ tự địa chỉ của mọi lần DMA đọc A/B được nhận tại P0. Kiểm đúng 843 địa chỉ và signed word C trên giao dịch DMA ghi được nhận, cùng sáu gói EXIT/VALUE/seen qua chân; không đối chiếu đầy đủ dữ liệu trả về A/B, mask ghi C hay đọc lại từng word C. `keep` của trace là byte mask giao tiếp **native vào**, không phải mask ghi P0.

Theo [core Compact][3], LOAD_B tính đến cạnh chép word cuối vào slab B; cạnh đó không phải cạnh nhận beat cuối của FIFO. Trong sáu mẫu, mỗi beat được chép sau đúng một cạnh. A-read là READ_WORDS, gồm cạnh phát từng lần đọc 1RW SRAM toán hạng và cạnh nhận response cuối; không phải số đọc A tại P0. ISSUE phát một context mỗi cạnh; commit của context đó cách hai cạnh. RETIRE là hai cạnh thoát pipeline; các commit sớm đã diễn ra trong ISSUE.

Tổng 271 nhóm K4 và 243 cặp liền nhau có cùng panel/chunk. Trong 243 cặp, beat B đầu tiên của nhóm sau **được nhận ngay ở cạnh LOAD_B đầu tiên của chính nhóm sau**. Điều này không chứng minh beat đó có thể đến sớm hơn nếu sửa điều khiển, hay toàn bộ nhóm đã sẵn sàng. Ví dụ, ở 1×10×32, khoảng giữa các beat có thể là 2/7/8/9 cạnh.

## Diễn giải cột “cơ hội cục bộ”

Chỉ tách các cặp liền nhau trong cùng panel/chunk. Từ độ dài pha trên lịch **gốc**:
- B = tổng `min(LOAD_B nhóm sau, PLAN + A-read + ISSUE + RETIRE nhóm trước)`.
- A = tổng `min(A-read nhóm sau, ISSUE + RETIRE nhóm trước)`.
- B+A là tổng hai số trên dưới giả thiết hai đường tài nguyên độc lập lý tưởng.

Đây là chỉ số giả thuyết lạc quan trên từng cửa sổ gốc, **không phải cận toán học cho mọi lịch**, không phải dự báo hoặc số chu kỳ đã giảm. Không xóa PLAN, không ưu tiên trước các nhóm ở ranh giới chunk/panel. Chưa giải lại lịch với hạn một truy cập/cạnh của SRAM, tín dụng FIFO, cạnh phát/nhận SRAM, tranh cổng P0 và reader/DMA. Payload thêm tối đa 32 byte cho B-only hay A-only, 64 byte cho A+B; chưa gồm tag, valid, owner, mux, cách xóa và timing. Một nhóm 1×1×1 là đối chứng cơ hội bằng 0. Không suy diện tích, Fmax, công suất, năng lượng, hoạt động trên FPGA hay signoff.

## Tái lập

Cần checkout sạch tại [508ccd28][1], Python ≥3.10, Verilator hỗ trợ `--binary --timing` (phiên bản gốc trong `tool.txt`), C++/make và `sha256sum`. Hai model và bộ sinh ảnh lấy từ chính checkout đã khóa, không cần tải firmware hoặc thư viện từ ngoài. Đứng trong thư mục chứa README. Đặt `REPO` là đường dẫn checkout.

```sh
sha256sum -c SHA256SUMS
d=$(mktemp -d)
python3 -B run.py "$REPO" "$d/out"
python3 -B verify.py "$d/out" "$d/groups.jsonl" > "$d/evidence.jsonl"
cmp evidence.jsonl "$d/evidence.jsonl"
cmp groups.jsonl "$d/groups.jsonl"
```

`--fixtures-only` với `run.py` chỉ kiểm 35+38 tệp nguồn và sinh sáu ảnh, không cần Verilator và không tạo trace. Lệnh đầy đủ kiểm thêm hai RTL sinh ra, build testbench và chạy sáu mô phỏng; khác phiên bản có thể khác SHA trace. `evidence.jsonl` là tóm tắt; `groups.jsonl` chứa lịch đã rút theo nhóm, dùng để kiểm lại chỉ số cục bộ. **Không phân phối** các trace từng cạnh, log thô, mã máy, executable hoặc model nhà cung cấp; kiểm oracle đầy đủ cần tái tạo chúng bằng lệnh trên. Trong trace tái tạo, thứ tự cột là `t state panel chunk kb rm rn kg hand pop fin re addr rsp rspaddr issue commit dma we byte data keep`; mô tả theo `phase.svh` và `verify.py`. `hand` là nhận beat native, `pop` là đưa beat ra khỏi FIFO vào đích, `addr` là word vật lý SRAM toán hạng, `rspaddr` là chỉ số word tương đối trong chunk, `byte` là địa chỉ DMA. Chỉ lấy `fin` cùng `pop`, `addr` cùng `re`, `rspaddr` cùng `rsp` và `byte/data/we` cùng `dma`.

[1]: https://github.com/hoafff/da20261-gemm-reuse/commit/508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb
[2]: https://github.com/hoafff/da20261-gemm-reuse/blob/508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb/front-end/standalone/image.py
[3]: https://github.com/hoafff/da20261-gemm-reuse/blob/508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb/front-end/rtl/compact/r4_core.sv#L390-L419
