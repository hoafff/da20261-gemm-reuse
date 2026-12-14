# CPU Dot4 và accelerator trên cùng SoC A1-Compact

Đã đo lại lựa chọn thực thi cho ứng dụng Optdigits. Ở cả ba cỡ lô thử nghiệm, accelerator ít chu kỳ hơn CPU Dot4 dùng weight đã xếp sẵn, kể cả ở M=1. So trên cùng một executable mô phỏng `r4_soc`, hai model SRAM vật lý, cùng ELF rowwise, cùng 1.797 ảnh và cả hai bố trí weight đều có sẵn. Từng cặp ảnh RAM boot chỉ khác word mode tại 0x0f8c. Phép kiểm offline dựng lại từng cặp 16 KiB và so trực tiếp từng byte sau khi chuẩn hóa word này. [Số liệu và hash](result.json)

| Lô tối đa | Chu kỳ Compact | Chu kỳ CPU Dot4 | Giảm chu kỳ so với CPU | DMA accept của Compact | DMA accept của CPU |
|---:|---:|---:|---:|---:|---:|
| 1 | 8.550.071 | 12.036.251 | 28,96% | 1.239.930 | 0 |
| 2 | 5.849.785 | 9.686.185 | 39,61% | 679.578 | 0 |
| 32 | 3.896.167 | 9.414.259 | 58,61% | 259.002 | 0 |

Mỗi lô chạy từ reset mới. Đếm từ marker 1 đến 6, bao gồm tiền xử lý, hai lớp FC, activation và ghi nhãn. Accelerator phát và hoàn tất đúng hai job mỗi lô. CPU phát 0 job và 0 giao dịch DMA. Từng lần chạy so năm tensor; 1.797 nhãn khớp oracle, 1.733 khớp nhãn thật. Đối chứng âm lật cùng W1[k,0] ở cả layout gốc và chuyển vị, chạm sai ở FC1 cho cả hai mode.

CPU warm dùng thêm 2.368 B weight chuyển vị đã được nạp trước. Thời gian nạp weight, gom lô, I/O phía host và tần số vật lý chưa nằm trong kết quả. Thứ hạng cũ trong báo cáo sáu mode là cho các profile baseline của báo cáo đó. Ba số đo ở đây chưa xác định một ngưỡng chung cho mọi shape hay workload.

Kiểm lại bằng `python3 -B research/dispatch.py --review evidence/compact/dispatch`. [Firmware và log gốc](runs.tar.gz)

Chạy trên RTL từ gốc repo bằng các thư mục RUN mới.

```sh
make ocr-build OCR_ACTIVATION=rowwise JOBS=1 RUN=runs/dispatch-fw
python3 -B front-end/dv/tests/blocks.py --compact --case compact-ocr --out runs/dispatch-sim
python3 -B research/dispatch.py --sim runs/dispatch-sim/compact-ocr/obj/Vtb_compact_mlp --firmware runs/dispatch-fw/ocr-build/firmware.bin --out runs/dispatch-pairs --batches 32 2 1
```
