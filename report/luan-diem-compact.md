# Tái sử dụng toán hạng A trên SoC GEMM INT8 có SRAM một cổng 512 B

**Luận điểm nghiên cứu · 14/12/2026 · DA20261 · hoaf**

## 1. Bài toán đặt ra từ ứng dụng

MCU chạy suy luận INT8, dùng chung 16 KiB RAM cho mã, dữ liệu và kết quả. DMA và load/store của MCU cùng tranh cổng P0. Khi N lớn hơn 8, một dải hàng của A tham gia nhiều panel cột. Nếu nạp lại A cho mỗi panel, DMA lặp lại các lần đọc trên chính cổng dùng để ghi C và phục vụ MCU. Tăng số bộ nhân chưa giải quyết được phần chờ này. Đồ án giữ nguyên bốn Dot4, một cổng 1RW và 512 B SRAM toán hạng để hỏi **khi nào việc giữ A thực sự giảm chi phí thực thi**.

**Luận điểm đã chốt.** Có thể dự đoán chính xác dải hàng nào tránh được lần nạp A tiếp theo từ số hàng thực, K, số panel cột và cách phân vùng SRAM. Mức giảm chu kỳ còn phụ thuộc cách đọc và lịch firmware. Đóng góp của đồ án là triển khai quy tắc này trên RTL có MCU và DMA chia sẻ bộ nhớ, xác định miền có lợi và kiểm chứng bằng các cặp thí nghiệm có cùng điều kiện. Kết quả bao gồm cả những workload mà cách xếp Compact không mở rộng được miền tái sử dụng.

Tính mới được giới hạn ở thiết kế, phân tích miền và kết quả định lượng cho hệ thống này. [Buffets](https://ysshao.github.io/assets/papers/Buffet_ASPLOS19_Final.pdf) đã bàn về vòng đời và credit, [OpenGeMM](https://arxiv.org/html/2411.09543v2#S3.SS3) đã bàn về prefetch và đệm. Chiến lược giữ dữ liệu nói chung đã có tiền lệ. Việc chọn số lane, công nghệ bộ nhớ và mức 512 B là điều kiện đầu bài của thí nghiệm. Chưa có khảo sát đủ để kết luận đây là các giá trị tối ưu.

## 2. Từ ràng buộc tới vi kiến trúc

Với panel 8×8, A dài tối đa 8×128 B. Một dải lớn nhất cần 1.024 B. Chia K thành hai đoạn tối đa 64 giúp từng đoạn vừa 512 B. Core dành SRAM cho A và nhận B trực tiếp theo nhóm tối đa bốn phần tử K. Như vậy có thể giữ cả hai đoạn của dải ngắn và dùng lại qua cột. Vẫn phải trả chi phí lưu C, slab, FIFO, thanh ghi, thẻ, bộ chọn địa chỉ và điều khiển. [SPEC §3–5](../SPEC.md#compact-data)

Đặt `r=min(8,M−m0)` và `p=ceil(N/8)`. Dung lượng A tính theo word là `ceil(r×min(K,64)/4)+ceil(r×max(K−64,0)/4)`. Khi có đoạn hai thì đoạn một đã là bội của bốn byte. Vì vậy điều kiện vừa 128 word tương đương `r×K≤512`, kể cả số lẻ. Trong một dải vừa, số lần nạp toàn dải giảm từ p xuống 1. Số byte A hữu ích bỏ được là `(p−1)×r×K`. Số word P0 phải đo hoặc tính theo căn hàng, biên đoạn và cache của reader.

Đối chứng **chia đôi** được dựng trên cùng RTL Compact. Với K≤64 có thể dùng trọn 512 B cho đoạn duy nhất. Với K>64 mỗi đoạn có 64 word, đoạn đầu vừa khi r≤4. Vì thế Compact chỉ tạo thêm lượt dùng lại với N≥9 và một trong ba trường hợp sau.

| Số hàng ở dải cuối | K có thêm cơ hội | Cặp sát ngưỡng cần kiểm |
|---:|---:|---|
| 5 | 65…102 | 102 / 103 |
| 6 | 65…85 | 85 / 86 |
| 7 | 65…73 | 73 / 74 |

Bốn giá trị M cho mỗi hàng trong bảng, 24 giá trị N thỏa điều kiện. Tổng là **4 × 24 × (38 + 21 + 9) = 6.528** trong 131.072 hình dạng, khoảng 4,98% nếu đếm mỗi bộ (M,N,K) một lần. Dải đủ tám hàng không tạo phần tăng thêm. Đuôi bốn hàng trở xuống đã vừa cả hai cách. Nếu mốc chỉ giữ khi K≤64, miền tăng thêm gồm cả đuôi 1…4. Số hình dạng tăng từ 6.528 lên 31.104 trên cùng mẫu số 131.072. Đây là mức tăng cơ hội dùng lại, chưa phải tỷ lệ tăng tốc. [Mã tính độc lập](../tools/compact_workloads.py) · [Kết quả](../evidence/compact/rtl-study/workloads.json)

**Phân biệt với thử nghiệm giữ một phần A.** [Nhánh H4](../evidence/compact/a-overlap/domain/README.md) tận dụng những word còn sống sau khi dải tràn, còn A1-Compact nạp lại cả dải khi tràn. Con số 40.992 của thử nghiệm đó so H4 với A1-Compact. Con số 6.528 ở trên so A1-Compact với chia đôi. Không cộng hai miền này hoặc gán kết quả H4 cho RTL đích.

## 3. Câu hỏi, đối chứng và quy tắc bác bỏ

| Câu hỏi | Thay đổi được phép | Điều phải giữ và cách kết luận |
|---|---|---|
| Q1 · Khi reader đã nhanh, giữ A còn giảm bao nhiêu chu kỳ? | Bật/tắt `RETAIN_A` trong cùng reader. Lặp cặp đó với reader cũ ở K≤64 | Cùng ELF trong cặp, RAM, model, TK64/E1, 4 Dot4, lịch, batch. Kiểm word A, B, C và năm tensor. Nếu mất lượt đọc dự báo hoặc tăng lưu lượng B/C thì bác bỏ mô tả cơ chế. Chỉ xác nhận lợi ích chu kỳ ở từng cặp có tổng giảm |
| Q2 · Xếp hai đoạn liền nhau hơn gì chia đôi? | Chỉ đổi phép kiểm vừa và nền đoạn hai ở cả reader lẫn core | Cùng firmware, dữ liệu, hình dạng, chính sách chờ. So từng C và giao dịch. Trong miền trên phải giảm đọc A. Ngoài miền, nếu có chênh về số lần nạp phải điều tra lại giả thuyết. Báo cả ca hòa và thua |
| Q3 · Chọn đường thực thi nào cho ứng dụng? | CPU scalar, CPU Dot4 tự xếp, Dot4 đã xếp, IP polling | Giữ model, ảnh, layout đầu vào đã công bố và cửa sổ phần mềm. CPU không khởi động IP, IP hai job/lô. Tách so sánh cùng dữ liệu ban đầu khỏi trọng số chuẩn bị sẵn. Chỉ xếp hạng các đường đã chạy |
| Q4 · Miền tăng thêm có xuất hiện trong ứng dụng đã chọn? | Đọc lại chuỗi descriptor, giữ cách chia tile đã ghi | Kiểm hash và đối chiếu số job, C từng toán tử. Chỉ cần tần suất bằng 0 là đủ loại lập luận rằng lợi ích của ứng dụng đó đến từ xếp liền hai đoạn |

Đây là tổng hợp sau thực nghiệm. Cần cố định trước trace và tiêu chí nếu dùng một tập mới để xác nhận khả năng khái quát. Không loại ca sau khi thấy kết quả. Một lần sai dữ liệu, mất giao dịch hoặc khác điều kiện so sánh làm vô hiệu kết luận hiệu năng của cặp đó.

## 4. Số đo và phản ví dụ

**Q1 · Optdigits, 1.797 ảnh, polling, tổng chu kỳ từ marker 1 đến 6.** Ở M tối đa 32 có 56 lô đủ và một lô 5 ảnh. Reader cũ được ghép vào cùng core cho đối chứng K≤64. [Dữ liệu 10 cặp](../evidence/compact/rtl-study/effects.csv) Thay reader thay cả đường lấy word căn chỉnh và đọc sớm.

| Firmware | M tối đa | Reader | Nạp lại | Giữ A | Giảm trên mốc nạp lại |
|---|---:|---|---:|---:|---:|
| Tham chiếu | 32 | Cũ | 5.458.606 | 4.752.207 | 12,94% |
| Tham chiếu | 32 | Compact | 4.206.494 | 4.000.450 | 4,90% |
| Rowwise | 32 | Cũ | 5.354.323 | 4.647.924 | 13,19% |
| Rowwise | 32 | Compact | 4.102.211 | 3.896.167 | **5,02%** |
| Rowwise | 2 | Compact | 6.071.717 | 5.849.785 | 3,66% |
| Rowwise | 1 | Compact | 8.776.493 | 8.550.071 | 2,58% |

Ở M=32 cả bốn cặp đều bỏ đúng `1797 × [16 × (4−1) + 8 × (2−1)] = 100632` word A. A từ 143.760 xuống 43.128, B giữ 140.400 và C giữ 75.474 word. Tổng DMA giảm 27,98%. Chênh lệch lợi ích giữa hai reader là `706399−206044=500355` chu kỳ, dù số word tránh đọc bằng nhau. Với firmware rowwise, các phần ngoài hai FC chiếm 2.747.300 / 3.896.167 chu kỳ. Giả sử chi phí đó cố định, triệt hết hai FC cũng chỉ tăng tốc tối đa 1,418 lần trên chính cấu hình này.

**Q2 · Tám hình dạng × hai chính sách chờ.** So ngang từng dòng. Chu kỳ là hiệu hai chỉ số cạnh `complete−launch`, chưa gồm chi phí cấu hình, ISR sau complete hay toàn ứng dụng. Cả hai bản dùng cùng hai model Verilog SRAM. Đã dựng lại từ bản Git sạch và so khớp cả 16 dòng với kết quả lần đầu. [Log dựng lại](../evidence/compact/rtl-study/rebuild.zip) [Dữ liệu ghép cặp](../evidence/compact/rtl-study/jobs.csv)

| M,N,K | Word A chia đôi → Compact | Chu kỳ polling chia đôi → Compact | Tiết kiệm polling / IRQ |
|---|---:|---:|---:|
| 6,32,80 | 480 → 120 | 4.581 → 3.840 | 741 / 747 |
| 7,32,73 | 552 → 138 | 6.713 → 4.610 | **2.103 / 2.128** |
| 7,32,74 | 544 → 544 | 6.029 → 6.029 | 0 / 0 |
| 6,8,80 | 120 → 120 | 1.161 → 1.161 | 0 / 0 |
| 6,32,88 | 528 → 528 | 4.981 → 4.981 | 0 / 0 |
| 28,24,72 | 1.368 → 1.368 | 13.567 → 13.567 | 0 / 0 |
| 29,16,85 | 1.318 → 1.205 | 15.055 → 14.572 | 483 / 489 |
| 32,32,128 | 4.096 → 4.096 | 33.749 → 33.749 | 0 / 0 |

Ở 7×32×73, 511 B chiếm 128 word SRAM nhưng cần 138 lần đọc qua P0 vì các hàng và đoạn K cắt word khác nhau. Ở K=74, 518 B buộc nạp lại. Không trừ chu kỳ giữa hai K vì lượng tính, căn hàng và B đều đổi. N=8 là đối chứng khi vừa chỗ mà không có cột tiếp. M=29 cho thấy riêng đuôi năm hàng cũng tạo chênh lệch.

**Q3 · Rowwise, 1.797 ảnh.** Đường scalar, tự xếp và IP khởi đầu cùng bố trí trọng số gốc. Đường tự xếp ghi 592 word mỗi lô bên trong cửa sổ. Khi đánh giá Dot4 xếp sẵn, host chuẩn bị thêm 2.368 B. Đối chứng riêng đưa cả hai bản trọng số cho cả CPU và IP, chỉ thay word mode. [Dữ liệu đường thực thi](../evidence/compact/rtl-study/modes.json) · [Điều kiện đo cùng RAM](../evidence/compact/dispatch/README.md)

| M tối đa | Scalar | Dot4 tự xếp | Dot4 xếp sẵn | IP polling | Giảm so với Dot4 xếp sẵn |
|---:|---:|---:|---:|---:|---:|
| 1 | 67.707.311 | 38.002.901 | 12.036.251 | 8.550.071 | 28,96% |
| 32 | 67.253.171 | 10.237.909 | 9.414.259 | 3.896.167 | 58,61% |

Ở M=1, riêng FC2 trên IP chậm hơn Dot4 xếp sẵn 274.941 chu kỳ. [Lịch hỗn hợp](../evidence/compact/layer-dispatch/README.md) có thể thắng cả hai lớp chạy IP. Chi phí host, gom lô, truyền nhãn và tần số thực chưa được tính. Năm tensor phải khớp oracle, 1.797 nhãn khớp mô hình, trong đó 1.733 khớp nhãn dữ liệu. Hai tiêu chí trả lời hai câu hỏi khác nhau.

**Q4 · Đọc lại trace ứng dụng.** Optdigits dùng (N,K)=(32,64) và (10,32), nên mọi job đều ngoài miền tăng thêm. Trên [Visual Wake Words](../evidence/compact/vww-network/README.md), lịch gốc của ảnh cat, host 1 chu kỳ/word, các gói GEMM có M thuộc {1,4,9,16}. Đã kiểm hash gói, fixture và log, đối chiếu số job và số word C theo từng toán tử trong 31 toán tử.

| Trace | Job GEMM | Job có dải dùng lại được | Job có thêm dải nhờ Compact | Word C |
|---|---:|---:|---:|---:|
| VWW gốc | 698 | 472 | **0** | 145.156 |
| VWW rút gọn | 566 | 406 | **0** | 119.828 |

Đây là phân tích điều kiện dùng lại trên descriptor đã lưu. Không có phép đo mới về chu kỳ VWW chia đôi. Không có cơ hội giảm thêm lượt đọc A trong hai lịch này. Để kết luận về chi phí toàn mạng cần đo cả hai triển khai trên cùng trace.

<a id="uci-fourier"></a>
### Q4 mở rộng · 76 hệ số Fourier trên dữ liệu UCI

[Multiple Features của Robert Duin](https://archive.ics.uci.edu/dataset/72/multiple+features) có sẵn 76 hệ số Fourier mỗi mẫu. Dùng đủ đặc trưng để phân loại theo 10 tâm lượng tử hóa. Tập học có 1.500 mẫu, tập kiểm tra có 500 mẫu. Chọn bài này vì K tự nhiên nằm trong miền phân biệt. Đây là thí nghiệm thăm dò do nhóm thiết kế, không có trace thương mại xác nhận tần suất lô. [Giao thức, giấy phép và oracle](../research/compact-digits/README.md)

Mỗi ô là tổng trên cùng 500 mẫu theo thứ tự **chia đôi → Compact**. Cỡ lô là giới hạn trên. Hai cột cuối đo marker 1→2, bao gồm driver, chờ và tính điểm ghi nhãn, với đặc trưng, B và bảng chuẩn đã nằm trong RAM. Cột thứ hai đếm job có dải hưởng lợi riêng trên tổng job trong mỗi lịch.

| Lô | Job có lợi | Word A đọc qua P0 | Chu kỳ polling | Chu kỳ IRQ |
|---:|---:|---:|---:|---:|
| 1 | 0/500 | 9.500 → 9.500 | 946.744 → 946.744 | 1.017.244 → 1.017.244 |
| 4 | 0/125 | 9.500 → 9.500 | 352.994 → 352.994 | 369.994 → 369.994 |
| 5 | 100/100 | 19.000 → 9.500 | 339.744 → 319.244 | 353.744 → 333.944 |
| 6 | 83/84 | 18.962 → 9.500 | 310.837 → 291.000 | 322.447 → 302.610 |
| 7 | 0/72 | 18.943 → 18.943 | 295.803 → 295.803 | 306.096 → 306.096 |
| 8 | 0/63 | 18.924 → 18.924 | 278.346 → 278.346 | 287.472 → 287.472 |
| 14 | 35/36 | 18.962 → 14.972 | 276.071 → 267.706 | 282.451 → 274.086 |
| 16 | 0/32 | 18.924 → 18.924 | 264.613 → 264.613 | 269.833 → 269.833 |
| 22 | 22/23 | 19.000 → 16.492 | 266.081 → 260.669 | 270.601 → 265.343 |
| 24 | 0/21 | 18.924 → 18.924 | 259.530 → 259.530 | 263.559 → 263.559 |
| 30 | 16/17 | 18.924 → 17.100 | 262.074 → 258.266 | 265.843 → 262.019 |
| 32 | 0/16 | 18.924 → 18.924 | 257.395 → 257.395 | 260.714 → 260.714 |

**Kết luận ở cùng lịch.** Lô 6 có 83 job đủ hàng và một job 2 hàng. Compact bỏ 83×114 = 9.462 word đọc A, giảm 19.837 chu kỳ ở mỗi chế độ, tương ứng **6,38% polling và 6,15% IRQ**. Lô 7 vượt dung lượng, lô 4 vừa cả hai, đúng như dự báo. Các lô 14, 22 và 30 chỉ hưởng lợi ở dải đuôi. B/C bằng nhau giữa hai cách xếp. Mỗi lịch ghi đúng 5.000 tích vô hướng và 500 nhãn theo oracle. Với nhãn UCI, bộ phân loại đúng 367/500 mẫu.

**Kết luận khi tự chọn lô.** Trong 12 cỡ đã thử, lô 32 nhanh nhất cho cả hai cách xếp với 257.395 chu kỳ polling và 260.714 chu kỳ IRQ. Lợi ích riêng của Compact khi đó bằng **0%**. Phần giảm 6,38% chỉ có ý nghĩa nếu có ràng buộc giữ cùng lô 6. Chưa tính thời gian chờ gom mẫu và host. [Bảng gốc](../evidence/compact/rtl-study/digits/result.json) · [Nhật ký 4.356 lượt khởi động](../evidence/compact/rtl-study/digits/runs.zip)

**Độ đúng khi đường ghi bị chặn.** Một cách giải thích cần loại trừ là thời gian hoặc lưu lượng giảm vì mất giao dịch khi qua biên panel. Trên 352 hình dạng ở ranh giới K và dung lượng, chạy bình thường rồi ép chờ cuối từng panel cho tổng cộng 704 job. Mọi lần ghi và đọc lại 143.000 word C khớp phép nhân độc lập. Tổng byte đọc A+B khớp dự đoán theo địa chỉ word ở từng job. Trong đó 36 hình dạng có dải cuối chỉ vừa Compact. Đây là tập chọn có chủ đích nhằm thử các biên, không ước lượng tần suất gặp trong ứng dụng. Không dùng số chu kỳ khi ép chờ làm phép đo tăng tốc. [Ma trận, phương pháp và giới hạn](verification-plan.md) · [Log gốc](../evidence/compact/rtl-study/front-end-logs.zip)

**Phạm vi đo sau tích hợp.** Decoder cũ tạo sáu store và hai load ngoài profile. Decoder C chặn đủ tám truy cập ở hai đích thử. Đối chiếu hai bản trên 704 job, 8 ca IRQ và 57 lô Optdigits tham chiếu cho cùng kết quả. Giữ nguồn đo cũ của Q1–Q3 và VWW. Cặp Fourier dùng decoder C ở cả hai phía. [Kiểm hồi quy](verification-plan.md#compact-mcu-evidence) · [Cận tiến triển có điều kiện](../research/compact-bounds/README.md)

## 5. Quyết định và điều kiện xét lại

Giữ **A1-Compact** làm cấu hình tích hợp và đối tượng kiểm chứng. Với ngân sách SRAM đã cho, chính sách xử lý được nhiều dải hơn cách chia đôi. Nếu chỉ nhắm Optdigits và hai lịch VWW trên, chưa có căn cứ chọn xếp liền vì lợi ích riêng về tốc độ. Việc bỏ hẳn SRAM là câu hỏi khác. [Đối chứng Stream-0B](../evidence/compact/stream-reference/README.md) dùng RAM hành vi cho thấy độ nhạy theo lịch. Cần đo lại cùng top và tài nguyên ngoài SRAM trước khi xếp hạng chi phí.

**Cách áp dụng kinh nghiệm công nghiệp.** [Meta mô tả MTIA](https://engineering.fb.com/2024/08/22/ml-applications/meta-mtia-hardware-co-design/) qua phối hợp mô hình, phần mềm và phần cứng. Với A1-Compact, câu hỏi tương ứng là lịch triển khai có thực sự sinh ra đuôi 5–7 hàng trong miền K có lợi hay không. [NVDLA](https://nvdla.org/hw/v2/verif_guide.html) tách tạo trace và chạy lại. Ở đây, ảnh RAM cố định, oracle giao dịch và log hai cấu hình cho phép kiểm từng khác biệt. [OpenTitan](https://opentitan.org/book/doc/project_governance/checklist/index.html) phân biệt kiểm tra thiết kế, miễn trừ và duyệt mức trưởng thành. Do vậy kết quả đo có thể dùng bảo vệ luận điểm trong khi kiểm ISA đầy đủ, rà reset, loại lỗi sai và duyệt coverage vẫn còn mở. Đây là các ví dụ có tài liệu công khai, chưa phải khảo sát đại diện toàn ngành.

Một quyết định sản phẩm đòi hỏi trace mục tiêu độc lập, phần trăm job và tỷ trọng chu kỳ đối chứng trong miền, tổng chu kỳ ở cùng biên, chi phí pack và host, cùng tiêu chí đánh đổi tài nguyên đã thống nhất. Chưa có kết luận về hiệu năng silicon hay năng lượng. [Đặc tả](../SPEC.md) · [Kế hoạch kiểm chứng](verification-plan.md) · [Sổ bằng chứng và cách tái lập](../evidence/compact/rtl-study/README.md)
