# Clock của SoC

SDC tích hợp tạo một clock ở cổng `clk` của `r4_soc` với chu kỳ mục tiêu 12 ns. Top dùng chung clock cho MCU, accelerator và hai RAM, đồng bộ nhả reset qua hai flip-flop. [SDC](r4_soc.sdc) · [RTL top](../../front-end/rtl/soc/r4_soc.sv)

Corner nghiệm thu đã chốt là **SS 1,62 V / 125 °C** cho standard-cell 9T và cả hai master SRAM. SDC tích hợp hiện chỉ có `create_clock`. Bản SDC sau CTS cần khai báo propagated clock, uncertainty, input/output delays, drive/load và điều kiện reset theo môi trường chip. Đối chiếu riêng launch cạnh xuống của bank hệ thống với capture cạnh lên ở logic nhận. [View Sky130 hiện có](../tech/sky130/README.md) · [Đầu vào cho STA hậu route](../sta/README.md)
