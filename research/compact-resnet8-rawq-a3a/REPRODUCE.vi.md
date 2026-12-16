# Tái lập A3a trên bộ nguồn đã khóa

Gói không chứa RTL sản phẩm, ảnh Chelsea, TFLite/model, tensor, SRAM
vendor, executable, log thô hay netlist. Chỉ tự dựng cục bộ từ nguồn
được phép dùng theo giấy phép nguồn và điều kiện của dự án.

## Các đầu vào cục bộ

- REPO chứa Git object [RC1 9796bb2](https://github.com/hoafff/da20261-gemm-reuse/tree/9796bb2eccb4771c404ca6f840f8cb461d099343).
- D1 là output thư mục raw của bước **staging D1** trong
  [Conv0 509e34b, §4](https://github.com/hoafff/da20261-gemm-reuse/blob/509e34bd46d6c7daca850809d80240b97230cfa6/research/compact-resnet8-conv0/REPRODUCE.vi.md).
  Chỉ tạo r4_core.sv ở bước này; không build firmware hay chạy SoC.
- WORK là thư mục work của **host oracle §1–2** trong cùng hồ sơ Conv0.
  Tải Chelsea và model từ revision có quyền sử dụng ghi ở đó; tự tạo
  chelsea-input.i8, weights.ohwi, bias.i32, corr.i32, quant.i32,
  chelsea-cpp.i8 bằng recipe host và công cụ đã pin. Không sử dụng log,
  firmware, ảnh RAM hoặc dữ liệu từ lịch sử nội bộ.
- MINI, REDUCE là hai file serial-rshift.sv và rawq_reduce.sv từ
  **staging nguồn** của [Mini U 42f214b](https://github.com/hoafff/da20261-gemm-reuse/blob/42f214b24259cf645feb633093e2a362b86297a9/research/compact-resnet8-rawq-rshift/REPRODUCE.vi.md).
- A2_STAGE và CTL_STAGE là RUN output của **chỉ lệnh stage** trong
  [A2a 60c990f](https://github.com/hoafff/da20261-gemm-reuse/tree/60c990ffd3e7f73d77df6bd60ee55de94da84593/research/compact-resnet8-rawq-a2a)
  và [A2b 44b76b6](https://github.com/hoafff/da20261-gemm-reuse/tree/44b76b6dd71c37422adb9dde16368b1dd7f17376/research/compact-resnet8-rawq-a2b).
  Không cần chạy SAT, LEC, STA hoặc RTL từ các gói tiền nhiệm.

## Dựng fixture và chạy

```sh
# Đường dẫn tuyệt đối; RUN phải mới, ở ngoài checkout.
(cd "$CUT" && sha256sum -c SHA256SUMS)
python3 -B "$CUT/stage.py" "$REPO" "$D1" "$A2_STAGE" "$CTL_STAGE" "$MINI" "$REDUCE" "$WORK" "$RUN"
cd "$RUN"
bash "$CUT/run.sh"
```

Stage xác minh SHA tất cả byte nguồn sử dụng, trích exact common reset.
Fixture dựng A từ ảnh đã center, W từ OHWI, P từ correction + requant
params rồi kiểm C signed32 và Q theo hai phép làm tròn độc lập; Q phải
khớp slice C++ TFLite tuyệt đối. Trật tự A/B được dựng từ layout 4 panel,
đọc A chỉ ở đầu dải hàng rồi giữ lại, B theo K-major ở nửa cột hiện tại.
Tất cả 11 tệp hex dựng phải trùng SHA với đợt ghi nhận gốc, kể cả A/B
và toàn bộ seed/expected. SRAM chỉ được seed A/W/P, giữ C/Q poison. Ảnh
expected không dùng để nạp SRAM. So với DMA C, store Q và A/B trace
lịch sử là bước audit riêng của đợt đã ghi; replay công bố không yêu
cầu tái lập log lịch sử.

Runner dùng Python không -O, Verilator 5.055 devel
v5.054-621-gdca5d296d (mod), g++ 14.2.0, seed73 và mô hình SRAM logic.
Lần Icarus 14.0 dừng trước mô phỏng (hai lỗi explicit cast tại
r4_core.sv:426); không có chạy Icarus nào để cộng vào số lượt. Giữ D1
nguyên văn và dùng Verilator lịch sử. Clock 12 ns chỉ chức năng: phiên
này không có STA, macro hoặc phép so chu kỳ firmware. Chỉ một job, sau
đó đối chiếu cả trace, độc lập re-pair old owner và đọc lại RAM.
Tool timeout, thiếu PASS, sai pin/trace hoặc early COMPLETE đều fail.
Khi đóng gói chỉ tái tạo byte đầu vào và chạy checker trên trace đã
niêm phong; không chạy EDA mới.
