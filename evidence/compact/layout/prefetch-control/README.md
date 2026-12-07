# Đối chứng prefetch của DMA Compact

Ở bản đang dùng, reader có thể xin word kế tiếp ngay trong trạng thái EMIT khi core nhận beat hiện tại. Phương án thử chỉ xin word khi sang GATHER. Sửa đúng một biểu thức tạo `want` để kiểm tra ảnh hưởng của đường tổ hợp từ `ir` qua DMA. Hai phép thử dùng cùng top r4_soc, PDK, ràng buộc và flow cho placement, CTS và global route. Mỗi phương án được Yosys map và OpenROAD đặt lại độc lập. [Patch](experiment.patch) · [Số liệu và hash](results.json)

| Phép đo | Có prefetch | Bỏ prefetch trong EMIT |
| --- | ---: | ---: |
| Cell logic ở SS 1,62 V / 125 °C | 55.391 | 55.200 |
| Diện tích logic trước layout (µm²) | 799.477,953 | 798.346,529 |
| Chiều dài dây global route (µm) | 5.592.612 | 5.501.490 |
| Setup ước tính giữa thanh ghi (ns) | −73,17 | −78,55 |
| Hold ước tính giữa thanh ghi (ns) | +0,47 | +0,46 |
| 16 job GEMM trên SoC (chu kỳ) | 18.524.350 | 18.555.030 |
| 1.797 ảnh Optdigits, marker 1 đến 6 (chu kỳ) | 4.000.450 | 4.147.977 |

Cả hai phép quét DMA E1 và E2 qua 441 check mỗi cấu hình. Trên 16 job, mỗi bộ đếm word đọc A/B và ghi C khớp ở cả polling lẫn IRQ. Năm tensor của Optdigits khớp oracle cả 57 lô, trong đó 1.733/1.797 ảnh đúng nhãn. Phương án bỏ prefetch cần thêm 147.527 chu kỳ Optdigits (+3,69%) và có slack setup xấu hơn 5,38 ns. Đường xấu nhất của phương án này đi từ `control.cfg[131]` tới `cpu.u_stage_if.next_lookup[15]`. Giữ reader có prefetch trong RTL tích hợp. Timing ở đây dùng RC từ global route và chưa có Liberty SS của SRAM. [Log của phương án thử](global.log) · [Bản đang dùng](../pin-access/fanout-global.log)
