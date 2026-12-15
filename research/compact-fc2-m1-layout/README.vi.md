# FC2 trên Compact: ít lượt DMA hơn chưa chắc ít chu kỳ hơn

**Không chọn lịch đảo A/B sau smoke.** Với hai ảnh Optdigits, lô M=1 và profile D1, lịch đảo dùng 106 giao dịch DMA 32 bit ở FC2 thay vì 116 của N12. Tuy vậy, tổng cửa sổ ứng dụng của hai ảnh chậm hơn **256 chu kỳ so với N12**, và **432 chu kỳ so với CPU Dot4**. Kết quả này giữ đúng vai trò đối chứng: không đề xuất thay RTL hay coi phép đổi vai là tính mới. [Giả thuyết và chứng minh bố trí byte](PREPLAN.vi.md) · [Tiền lệ](PRIORS.vi.md) · [Số đo và mã băm](summary.json).

## Đo gì

Mỗi cấu hình khởi động bằng ảnh RAM nạp trong reset. FC1 vẫn dùng IP. FC2 chọn đúng một trong bốn lịch: IP N10, IP N12 có hai kênh 0, IP đảo dùng W2T, hoặc CPU Dot4 với W2T. N10/N12 dùng cùng địa chỉ trọng số 0x3C00. W2T đã nạp đủ 320 B tại 0x3A80; lịch đảo không sao chép H hay C, chỉ hợp đồng đó ở M=1. Bốn firmware cùng nguồn, cùng compiler/SDK, khác ảnh nhị phân theo lịch. Cùng seed 73; hai ca khóa trước: ID0 nhãn thật/dự đoán 0/0, ID2 nhãn thật/dự đoán 2/8. Không dùng nhãn thật làm oracle của RTL.

Đo marker 1→6, từ trước tạo đặc trưng đến sau ghi nhãn. Marker 4→5 là cửa sổ FC2 có phần mềm; launch→complete chỉ của IP. Cả bốn lịch dùng dữ liệu đã nạp sẵn. Không tính chuẩn bị W2T/N12, boot, I/O ngoài hay chờ gom lô. Không có số cold-pack.

| Profile | Lịch FC2 | Descriptor (M,N,K) | Marker 1→6, hai ảnh | Marker 4→5 mỗi ảnh | Launch→complete FC2 mỗi ảnh | DMA FC2 A/B/C mỗi ảnh |
|---|---|---|---:|---:|---:|---:|
| D1 | N10 | (1,10,32) | 9.042 | 961 | 529 | 8/112/10 |
| D1 | N12 | (1,12,32) | 8.486 | 749 | 324 | 8/96/12 |
| D1 | Đảo | (10,1,32) | 8.742 | 809 | 378 | 80/16/10 |
| D1 | CPU Dot4 | Không có job FC2 | 8.310 | 631 | — | 0/0/0 |
| Compact gốc | N10 | (1,10,32) | 9.476 | 981 | 556 | 8/112/10 |
| Compact gốc | N12 | (1,12,32) | 8.984 | 801 | 372 | 8/96/12 |
| Compact gốc | Đảo | (10,1,32) | 9.220 | 851 | 419 | 80/16/10 |
| Compact gốc | CPU Dot4 | Không có job FC2 | 8.704 | 631 | — | 0/0/0 |

CPU Dot4 vẫn dùng P0: 120 đọc + 10 ghi trong cửa sổ FC2 mỗi ảnh, gồm 80 word W2T. Mỗi lịch IP ngoài DMA còn 25 đọc + 30 ghi của CPU. Ở D1, chênh lệch đảo–N12 mỗi ảnh là 54 chu kỳ trong cửa sổ launch→complete, 6 chu kỳ phần còn lại của FC2, 68 chu kỳ ngoài FC2. Chênh lệch ngoài FC2 không thể quy cho lõi vì firmware khác. Đầu dò thấy B đầu tiên sau launch ở +136 chu kỳ khi đảo, so với +24 ở N12, nhưng việc này không phân lập nguyên nhân như đường gom byte, cách chạy dải A hay stall. Cũng không lấy số đo stock→D1 làm ablation riêng của cờ overlap: stock là core gốc, không phải cùng core history tắt cờ.

## Kiểm chứng và các lần dừng

- 16 lần boot hợp lệ; 28 descriptor được quan sát, 10.368 DMA được nhận và trả đúng cặp E1, 88 ACK. Đọc đúng byte A/B, ghi đúng C và mask, không có CPU và DMA cùng được nhận ở P0 một cạnh. Nhánh CPU đọc 40 word H (lượt đọc lặp) + 80 word W2T và ghi đủ C2, không có DMA. Bộ ghi ghép phản hồi với yêu cầu đang nợ theo E1; bus phản hồi không mang địa chỉ. Không đo số lệnh Dot4 retire.
- Rà độc lập bằng cách dựng lại ảnh SRAM theo các giao dịch ghi CPU/DMA có mask trong trace, không gọi lại bộ kiểm của runner và không chạy EDA. Khớp **1.080 word**: 16×67 word đặc trưng, C1, H, C2, nhãn, cộng 8 word đệm 0. Đã kiểm 76 pin nguồn D1 + 3 file sinh bởi stage, 13 pin firmware. BSS cao nhất 0x808, dưới 0xB00; địa chỉ store stack thấp nhất thấy được 0xC90, **không phải** cận stack worst-case.
- Hai lần dựng đầu dừng ở cạnh 6 ns: reset ngoài còn thấp, reset đồng bộ bên DUT chưa lấy mẫu, bộ quan sát đã đọc phản hồi. Cùng nguồn DUT/firmware; lần thứ ba chỉ khởi tạo trạng thái TB và cho quan sát khi cả hai reset đã nhả. Trace reset giống nhau ở cả 16 lượt, cùng seed và dữ liệu. Đây là lỗi điều kiện quan sát trước reset, không phải lỗi GEMM. Các dấu băm của bằng chứng gốc được giữ trong JSON, không công bố log thô.
- Oracle host độc lập so phép nhân gốc, đệm và đảo trên 1.797 đầu vào, khớp 17.970 score hữu ích; có kiểm sai khác một bit **trên host**. Không chạy đối chứng âm ở simulator. **Không chạy lại toàn bộ 1.765 ảnh trên RTL**, không có UVM closure, FPGA, năng lượng hay timing. Chu kỳ clock TB không phải tần số phần cứng.

## Mốc nguồn để dựng lại thử nghiệm

1. Dùng Git `ba8a9f4588066363c75e1fbb8246efca2264319a` cho RTL và filelist Compact gốc, A_ONLY=RETAIN_A=DMA_E1=1, `R4_MACRO_SIM`, cả hai model SRAM sẵn trong repo. D1 dùng [profile explicit RC1](../../front-end/experiments/compact-history-overlap/README.md), `stage.py --profile compact-history-overlap --top raw --out` đến thư mục mới bên ngoài checkout; đối chiếu hash script, core và top trong JSON. Không chỉnh đường mặc định; tuyệt đối không ghép R23. Cwd khi biên dịch filelist là `front-end`.
2. Lấy byte firmware gốc từ `60e312e632421817802e776a023b0891a0e9b82b`, các input được đối chiếu byte với RC1. Giữ `software/apps/optdigits_mlp/mlp.c` và `build.py` làm gốc. Giới hạn mailbox M=1, mode=0; giữ nguyên FC1, marker, bias, làm tròn, argmax. Thay duy nhất nhánh gọi FC2 theo [mô tả descriptor](PREPLAN.vi.md), polling, watchdog 8.192. N10/N12 đọc W2 bố trí riêng ở 0x3C00, đảo đọc W2T trước H, CPU gọi `packed_fc(1,10,32,W2T)`. Dựng riêng từng lịch cùng Clang/LLD 23.1.4, `-Os`, RV32IC_Zicsr/ilp32, activation rowwise, SDK chế độ nghiên cứu. Kiểm các SHA-256 của ảnh nhị phân và BSS trong JSON.
3. Chuẩn bị fixture bằng `front-end/dv/sequences/optdigits.py`, nạp W2T tường minh, khóa ID0/2 và model. Dùng `front-end/dv/tb/tb_compact_mlp.sv`/ `compact_boot.svh` làm gốc: chỉ nạp backdoor lúc reset, cả ba lịch IP có job FC2, nhánh CPU thì không. Kiểm năm tensor theo marker và hai word đệm ở N12; ghi P0 accept/retire, descriptor/ACK, CPU store và reset riêng. Verilator 5.055 devel rev `v5.054-621-gdca5d296d (mod)`, `--binary --timing --assert`, seed 73, `+verilator+rand+reset+2`.
4. [summary.json](summary.json) là bản rút gọn chỉ chứa kết quả, cấu hình, hash và địa chỉ logic. Đây là recipe và pin, **không phải bộ replay độc lập hoàn chỉnh**: không kèm boot image, firmware, dataset/model, log thô hoặc mô hình vật lý. [Các Git blob dùng trong chứng minh](GIT-BLOBS.txt) tra ở mốc `96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27`; không nhầm với commit RTL của smoke.

## Quan hệ với kết quả cũ

[Phép đệm đã công bố](../compact-fc2-padding-app/README.md) từng nhanh hơn firmware hỗn hợp 0,78% trên 1.797 ảnh, với bản firmware và cấu hình khác. [Phép bật D trên 1.765 ảnh](../compact-samegroup-optdigits-heldout/README.vi.md) giữ N10. Không cộng các tỷ lệ hoặc xem hai ảnh này bác bỏ kết quả lịch sử. Kết quả mới chỉ bác lựa chọn **đảo vai** trong cửa sổ cùng điều kiện đã đo, dù đếm ít lượt DMA hơn.
