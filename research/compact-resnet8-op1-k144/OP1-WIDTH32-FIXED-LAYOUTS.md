# Compact K144: một hàng đủ 32 cột và hai biên SAME (R3)

Tiếp theo [mốc chức năng Op1 ở `ef2844a`](https://github.com/hoafff/da20261-gemm-reuse/blob/ef2844af5bfc1c651052f1bbadb15937457bd524/research/compact-resnet8-op1-k144/K144-SMOKE-AND-SCHEDULE.md). Dùng Op1 Chelsea y=15, **mọi x=0…31**, N16, K144. D1 RQ=0 sẵn có, SRAM hành vi và clock mô phỏng 12 ns, **một lượt seed73 cho mỗi lịch**, không đổi RTL hay SDK. Cửa sổ đo bắt đầu trước gom và dừng sau khi CPU đọc Q theo thứ tự và ghi checksum, trước EXIT. Halo thực và một bản trọng số K×N nạp sẵn; không đo truyền lạnh.

**Tình trạng hồ sơ.** Các số đo dưới đây đã được phản biện độc lập từ log gốc trước khi vùng lưu tạm bị dọn. Bản này được dựng lại từ số liệu và biên nhận đã xác nhận. Không truy cập lại được log/fixture gốc trên máy đã dùng để kiểm trực tiếp; không có lượt mô phỏng mới. Tài liệu Op1 đã công bố được dẫn ở trên vẫn là mốc riêng, không bị thay thế.

## Bằng chứng đầu ra và sức chứa

- Cả hai lịch so khớp 512 kết quả raw INT32, 512 byte TFLite T23, 4.096 từ RAM, 128 lần đọc Q có thứ tự, checksum `26609cba`; 16 panel ACK mỗi lượt. Positive control bốn descriptor thực đã qua kiểm. Repack chỉ sau COMPLETE, ACK/pending và kiểm W1C/READY, không viết đè A khi còn khóa.
- Hai biên x=0 và x=31 chèn đúng **24 từ 32 bit `0x80808080` (96 byte INT8 −128)** (không đọc ngoài halo). Mã hóa pad thành INT8 số 0 làm sai 32 raw/27 Q; tráo hai biên làm sai 32 raw/30 Q ở đối chứng host. Không thay cách đo để bỏ biên.
- Cả hai giữ đủ C0/C1 qua các job rồi dùng **chung phần ghép + lượng tử không LUT + tiêu thụ**; tọa độ C ghi trực tiếp vào nửa phù hợp, không copy/scatter ẩn. Dành 15.356/16.384 B gồm mã/stack và canary; dư 1.028 B. ELF mỗi arm 2.736 B, không spill/stack access. Không giữ thêm Wt hoặc mượn vùng C còn sống.

## Hai bố trí cố định K64+80

| Phần đo | M32, hai job | M16+M16, bốn job |
|:--|--:|--:|
| Gom/đóng gói A | 4.826 | 4.748 |
| Chu kỳ còn lại trước ghép | 16.659 | 17.009 |
| Ghép C và lượng tử hóa | 16.439 | 16.439 |
| Đọc Q/checksum | 910 | 910 |
| **Tổng chu kỳ** | **38.834** | **39.106** |
| CPU P0 đọc/ghi | 2.328/1.793 | 2.328/1.793 |
| DMA P0 đọc A/đọc B/ghi C | 1.792/2.304/1.024 | 1.792/2.304/1.024 |
| APB đọc/ghi | 2.071/20 | 2.104/40 |
| P1 nhận/trả, mỗi phía | 23.364 | 23.522 |

M32 thấp hơn **272 chu kỳ (0,70%)** trên đúng cặp này, dù gom A lâu hơn 78 chu kỳ. Tổng START→COMPLETE thấp hơn 40 chu kỳ; phần còn lại ngoài gom và khoảng chạy D1 trước ghép thấp hơn 310. Cả chi phí điều khiển lẫn polling đã tính; không gọi 272 chu kỳ là tác động thuần túy của giảm descriptor. Lưu lượng P0 bằng nhau. Ghép và lượng tử hóa chiếm 42,3% số chu kỳ M32, là hướng cần có đối chứng tiếp theo.

## Vì sao chưa chạy lịch thích ứng của hàng này

Đếm trước, chưa boot: M15+M15 trong ảnh dùng 72+72, ghép hai biên vào M2 K64+80 dự kiến 5.632 từ DMA (+512) và 6 job thay vì 2, thêm hai vùng partial nhỏ cho x0/x31. Trong mô hình N16, hai phần K bội 4 và pad đặc, năm tile M7+7+6+6+6 chạy 72+72 mỗi tile là một cách xuống 5.056 từ DMA (−64) nhưng cần 10 job, thêm ít nhất 184 truy cập APB cố định và thêm ACK/poll. Không đủ căn cứ chọn chúng để chạy ngay; đây là **quyết định sàng lọc, không phải đo thấy chậm hơn**. Một arm sau này phải có cùng C/Q, tính mọi chi phí mép/scratch và đạt **dưới 38.834 chu kỳ** trong so sánh ngang bằng; hòa hoặc chậm hơn là kết quả âm. K128+16 cho M32 chưa có chứng minh bố trí/lifetime, không đưa vào bảng.

Không suy ra lịch tốt nhất cho mọi hàng, cả lớp hay toàn mạng. Không có số timing ASIC, FPGA, năng lượng hoặc tuyên bố novelty từ phép đo này.

**Biên nhận SHA-256 lịch sử (không phải các tệp hiện còn để tải hoặc tái kiểm):** đối chiếu host `ef44f2c56b34e666401ffd0d0163b76db853c962b7147acd5653db61a4db9bdb`; cặp mô phỏng đã phản biện `e2318cd31e84c69198cd25550e6d0d807945fb6947a566da2407de05df518889`; sổ đếm lựa chọn chưa chạy `8523c07b7ed5b9bd8d3ef660933af6715559827707ca022f6e148478ae09da2b`.

