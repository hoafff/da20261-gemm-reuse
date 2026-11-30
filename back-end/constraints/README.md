# Clock của SoC

SDC tích hợp tạo một clock ở cổng `clk` của `r4_soc` với chu kỳ mục tiêu 12 ns. Top dùng chung clock cho MCU, accelerator và hai RAM, đồng bộ nhả reset qua hai flip-flop. [SDC](r4_soc.sdc) · [RTL top](../../front-end/rtl/soc/r4_soc.sv)

Trước khi đánh giá timing toàn SoC, cần chọn corner cho cell/SRAM và bổ sung uncertainty, input/output delays, drive/load cùng điều kiện reset. [View Sky130 hiện có](../tech/sky130/README.md) · [Script STA và đầu vào](../sta/README.md)
