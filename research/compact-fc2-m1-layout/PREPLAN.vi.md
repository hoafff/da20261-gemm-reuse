# FC2 ở lô một ảnh: đổi vai toán hạng có đáng thử?

**Có thể giữ nguyên byte của H và C; chưa biết có nhanh hơn.** Hợp đồng dưới đây là suy luận từ mã, không phải kết quả mô phỏng. Chỉ áp dụng cho M=1 với W2T đã có. Không đổi RTL, số lớp, mô hình, ngưỡng nhận diện hay tham số lượng tử hóa. Không tính phép chuyển vị là đóng góp mới: [đối chiếu nguồn 7–10](PRIORS.vi.md).

## 1. Chứng minh địa chỉ

Mốc [96eff4a](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/SPEC.md#L46-L58); [danh sách Git blob](GIT-BLOBS.txt). Mọi ma trận dưới đây có hạng 2, thứ tự descriptor (M,N,K), stride theo **byte**, khoảng [đầu,cuối). Gọi X là một vector K byte, W là K×N byte. Với Wᵀ đã xếp từng hàng, Wᵀ[j,t] tại offset jK+t chính là byte W[t,j] tại tN+j. Đây là chuyển vị **thật** của trọng số, không phải đổi tên con trỏ W. [Đóng gói little-endian](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/software/apps/optdigits_mlp/mlp.c#L98-L123) · [Bản nạp sẵn bằng zip(*W)](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/research/layer_dispatch.py#L57-L71).

| Vùng | Lịch gốc (1,N,K) | Lịch đảo (N,1,K) |
|---|---|---|
| X ở 0x1000 | A[1,K], stride (K,1), A[0,t] ở +t | B′[K,1], (1,1), B′[t,0] ở +t |
| Trọng số | B[K,N], (N,1), B[t,j] ở +tN+j | A′[N,K], (K,1), A′[j,t] ở +jK+t của Wᵀ |
| C ở 0x2000 | C[1,N], (4N,4), C[0,j] ở +4j | C′[N,1], (4,4), C′[j,0] ở +4j |

C′[j,0] = Σₜ signed8(Wᵀ[j,t])·signed8(X[t]) = C[0,j]. Cùng chỉ số t, tích lũy INT32 chính xác, không đọc C cũ. Thứ tự byte kết quả không đổi; không đòi thứ tự giao dịch theo chu kỳ giống nhau. Với M>1, offset của Xᵀ là tM+i thay vì iK+t, và Cᵀ là 4(jM+i) thay vì 4(iN+j); không áp dụng lời hứa miễn sao chép này cho các lô khác.

| Lớp | Descriptor gốc → đảo | A′ = trọng số chuyển vị | B′ = vector | C′ |
|---|---|---|---|---|
| FC2, phép chính | (1,10,32) → (10,1,32) | [0x3A80,0x3BC0), 320 B | [0x1000,0x1020), 32 B | [0x2000,0x2028), 40 B |
| FC1, chỉ chứng minh biên | (1,32,64) → (32,1,64) | [0x3280,0x3A80), 2.048 B | [0x1000,0x1040), 64 B | [0x2000,0x2080), 128 B |

Ba khoảng của từng job rời nhau, căn 8 B, không nở sau round4, dưới 0x4000. Dải A′ lớn nhất mỗi lần 8×32=256 B ở FC2, 8×64=512 B ở FC1. B′ đi đường stream. Không cần hai cổng SRAM A. W1, W2 gốc ở [0x1800,0x2000), [0x3000,0x3140); bias [0x3140,0x31C0), [0x31C0,0x31E8); nhãn [0x3200,0x3204). 4 KiB thấp dành cho hệ thống. FC2 riêng chỉ cần thêm **320 B** nếu giữ đồng thời W2 gốc; cả hai lớp thêm **2.368 B** nếu giữ cả hai bản gốc. Dùng riêng layout phù hợp tại triển khai có thể tiết kiệm bản sao, không phải số đo của đối chứng này.

**Bẫy thực thi:** [ram_image](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/front-end/dv/sequences/optdigits.py#L36-L60) khởi tạo 0xA5 và mode 0 mặc định không nạp Wᵀ. Phải bật preload rõ ràng hoặc tính phí chuyển vị 80 word W2T; xác nhận từng byte trước khi nhả reset. Mode 4 trong [bản thử CPU](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/evidence/compact/layer-dispatch/README.md) không phải mode đảo. [Firmware gốc](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/software/apps/optdigits_mlp/mlp.c#L110-L141) không có descriptor đảo. Không được tuyên bố chỉ cần đổi mode hiện hành. Kiểm tra bản ELF mới, linker map, stack và [giới hạn BSS 0xB00](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/software/apps/optdigits_mlp/build.py#L84-L86); bản mode 4 cũ đã tới 0xAE8. Vừa dữ liệu không đảm bảo vừa chương trình.

## 2. Vòng đời và oracle

1. [MCU](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/software/apps/optdigits_mlp/mlp.c#L131-L169) đọc hết bitmap tại 0x2000, tạo X 64 byte ở 0x1000 trước khi FC1 ghi C1 lên bitmap. Chờ gemm_run thành công, không cho CPU đụng vùng còn khóa. MCU đọc C1, ghi H đè X sau khi FC1 xong; FC2 chỉ được ghi đè C1 sau khi tính xong toàn bộ H.
2. [Mô hình khóa](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/software/apps/optdigits_mlp/model.json): với j=0…31, H[j] = min(127, (max(0,C1[j]+b1[j])+32) >> 6). Số 250 chỉ là b1[0]. C2 có 10 score; chọn chỉ số nhỏ nhất đạt max(C2[j]+b2[j]) do cập nhật bằng dấu >. Với padding, bỏ qua hai cột thừa **sau khi** xác nhận chúng bằng 0. Không thêm bias lần nữa trong IP.
3. Tại marker 2,3,4,5,6 so byte X,C1,H,C2,nhãn với [oracle dùng W gốc](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/front-end/dv/env/scoreboard.py#L10-L17), không tái dùng packer để sinh đáp án. Đối chiếu địa chỉ, byte, số giao dịch nhận **và trả**, ACK, completion, guard, stack; không chỉ nhãn đúng. Với ảnh có H[t] ≠ 0, đảo bit thấp duy nhất của W2T[j,t]; C2[j] phải lệch ±H[t] ở đường đảo và CPU, không lệch ở đường W2 gốc. Thử đối xứng với bản gốc tại địa chỉ thực của nhánh. Không đòi nhãn phải đổi.

## 3. Dự báo có thể bác bỏ trước khi đo

Đếm DMA vật lý 32 bit trong FC2 thành công, không tính giao dịch CPU. Theo [đường địa chỉ](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/front-end/rtl/compact/r4_reader.sv#L18-L45) và [quy tắc cache, đổi frame/panel](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/front-end/rtl/compact/r4_reader.sv#L74-L135), E1, TK64, RETAIN_A=1, base căn 8 B. **Các số là dự báo tĩnh**, kiểm sai thì dừng và giải thích trace, không thay tiêu chí sau đo.

| FC2 | A đọc | B đọc | C ghi | Tổng | MAC thực theo kích thước |
|---|---:|---:|---:|---:|---:|
| Gốc N10 | 8 | 112 | 10 | 130 | 320 |
| Đệm N12 | 8 | 96 | 12 | 116 | 384 |
| Đảo 10×1 | 80 | 16 | 10 | 106 | 320 |

N10: panel 8 cột chạm 16×2 + 16×3 word do stride 10; panel 2 cột chạm 32×1. N12: mỗi hàng chạm 2+1. Cả hai giữ A. Đảo: W2T là 80 word, H được đọc 2 lần cho hai dải 8+2 hàng, mỗi dải 8 word nhờ cache cùng tag. Tuy vậy B′ chỉ rộng 1 byte mỗi hàng nên không đạt điều kiện fast_word; đừng suy ít giao dịch là nhanh hơn. Đối chứng FC1 có xu hướng ngược về lưu lượng: A+B gốc 16+512, đảo 512+4×16. Giữ FC1 gốc trong phép chính.

## 4. Tiêu chí định trước và phạm vi đã thực hiện

Chỉ triển khai [smoke](README.vi.md) ở ID0 và ID2 trên D1 và Compact gốc. Smoke đã đủ để không chọn lịch đảo cho bước tiếp; các bước replay dài, chạy cùng core history tắt lịch, đối chứng âm trên RTL và đo chi phí cold-pack dưới đây là điều kiện cho thử nghiệm tiếp theo, **chưa chạy**.

**Câu hỏi duy nhất:** ở M=1, với D bật cố định, đảo FC2 có giảm tổng chu kỳ marker 1→6 so với **tốt nhất trong các lịch cố định** N10, N12, CPU Dot4 nạp sẵn trên cùng SoC không? Lấy min của ba tổng, không phải tổng min từng ảnh. Thắng khi tổng nhỏ hơn nghiêm ngặt, mọi oracle và kiểm soát âm đạt, không tràn RAM/stack. Nếu thua hoặc hòa, không chọn đảo. Chỉ là điều kiện thắng trong menu, không là ngưỡng công bố.

- Khóa [D](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/research/compact-samegroup-optdigits-heldout/README.vi.md), cùng simulator, hai model SRAM, SDK TK64/E1, MCU rowwise, polling và FC1 gốc. D tắt với cùng ELF từng lịch là đề xuất kiểm tra độ nhạy, không chọn D hậu nghiệm; Compact gốc ở smoke không phải D tắt. Không cộng phần trăm riêng của hai nghiên cứu cũ.
- Dữ liệu: giữ model seed 20261, 3.823 ảnh huấn luyện. Nếu một thử nghiệm tiếp theo được mở, dùng ID 0–31 kiểm dây nối trước, khóa chương trình, sau đó ghép cặp 32–1796 theo cùng thứ tự, 1.765 lần boot/lịch. Các ID đã dùng ở nghiên cứu D: gọi là **replay**, không phải holdout mới; không huấn luyện hoặc điều chỉnh theo nhãn. Không gán 1.765 ca là 1.765 hình dạng độc lập.
- Dùng bản sao W2T tại 0x3A80 cho lịch đảo và [CPU packed_fc](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/software/apps/optdigits_mlp/mlp.c#L47-L77). Giữ [N10 và N12 cùng base 0x3C00](https://github.com/hoafff/da20261-gemm-reuse/blob/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/research/compact-fc2-padding-app/README.md#L9-L14), dự trữ tới 0x3D80. Thêm N10 ở 0x3000 vào kiểm tra độ nhạy địa chỉ. RAM giữa các nhánh giữ cùng vùng dự trữ. Nếu khác ELF, công khai SHA, kích thước, mã máy và chi phí dispatch; không quy mọi chênh lệch cho lõi. Kiểm tra phụ nếu cần phân lập base: lần lượt nạp từng layout riêng vào 0x3C00, không khai báo hai layout sống đè nhau.
- Báo tổng, chênh lệch từng cặp và ca xấu nhất; tách FC2 marker 4→5, launch→complete, CPU/DMA P0, lần append byte và stall. Không gán thời gian IP cho nhánh CPU. Đối chứng chính **đã nạp sẵn**: không tính boot, host I/O hay đóng gói trước marker. Nếu báo kết quả lạnh, phải tính chi phí tạo từng bản W2T/N12 thực từ cùng W2 gốc cho mọi nhánh liên quan, báo riêng. Không suy từ phép này ra năng lượng, đóng timing 10 ns, hiệu năng batch, novelty hay chất lượng nhận dạng.
