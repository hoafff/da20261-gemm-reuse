# Dựng lại thí nghiệm Conv0 16×16×28

Đây là hướng dẫn cho đúng bốn boot danh định. Các nguồn bên ngoài, thiết kế SoC, mô hình SRAM, công cụ và ảnh dữ liệu **không** được đóng gói kèm. Bản công bố chỉ có mã nguồn thử nghiệm, pin và số đo, không có snapshot thư viện, ảnh, tensor, model, firmware nhị phân, log thô, PDK hay database vật lý. Tự lấy nguồn theo quyền sử dụng phù hợp. Các phần gốc của DA20261 theo [điều kiện dự án](../../LICENSE), không mặc nhiên là mã nguồn mở.

## 1. Nguồn đã xác định

- [ResNet8 đã lượng tử hóa](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/trained_models/pretrainedResnet_quant.tflite), blob `0e2f5df6b930c58bd0727ce63e3f01a18aa600f1`. Kho MLCommons Tiny công bố [Apache 2.0](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/LICENSE.md). Xem [converter](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/model_converter.py#L34-L37) và [quy ước pixel trừ 128](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/tflite_test.py#L59). Không dùng ảnh CIFAR-10 hoặc suy quyền đối với bộ dữ liệu từ giấy phép kho.
- scikit-image v0.25.2, revision `e8a42ba85aaf5fd9322ef9ca51bc21063b22fcae`: [Chelsea](https://github.com/scikit-image/scikit-image/blob/e8a42ba85aaf5fd9322ef9ca51bc21063b22fcae/skimage/data/chelsea.png) của Stefan van der Walt, blob `fae212d2befa8926f05d7cf06c799f06b81545ab`; [Coffee](https://github.com/scikit-image/scikit-image/blob/e8a42ba85aaf5fd9322ef9ca51bc21063b22fcae/skimage/data/coffee.png) của Rachel Michetti, blob `f8350bf7e6e22734667f8c86fd230a741370fbcb`. [Xác nhận CC0 của tác giả cho cả hai](https://github.com/scikit-image/scikit-image/blob/e8a42ba85aaf5fd9322ef9ca51bc21063b22fcae/skimage/data/_fetchers.py#L890-L929).
- C++ reference portable dùng [ConvPerChannel](https://github.com/tensorflow/tensorflow/blob/fcc4b966f1265f466e82617020af93670141b009/tensorflow/lite/kernels/internal/reference/integer_ops/conv.h) và [QuantizeMultiplier](https://github.com/tensorflow/tensorflow/blob/fcc4b966f1265f466e82617020af93670141b009/tensorflow/lite/kernels/internal/quantization_util.cc) ở TensorFlow `fcc4b966f1265f466e82617020af93670141b009` ([Apache 2.0](https://github.com/tensorflow/tensorflow/blob/fcc4b966f1265f466e82617020af93670141b009/LICENSE)) và [gemmlowp](https://github.com/google/gemmlowp/tree/719139ce755a0f31cbf1c37f7f98adcc7fc9f425) ([Apache 2.0](https://github.com/google/gemmlowp/blob/719139ce755a0f31cbf1c37f7f98adcc7fc9f425/LICENSE)). [upstream.tsv](upstream.tsv) liệt kê Git blob và tên nguồn cho 17 file đã xác minh, gồm cả file phụ không nhất thiết được gọi.
- Firmware dùng SDK và hàm nhận dạng ABI từ [60e312e](https://github.com/hoafff/da20261-gemm-reuse/tree/60e312e632421817802e776a023b0891a0e9b82b/software); byte đầu vào SDK khớp RC1. Hồ sơ RTL: [gốc ba8a9f4](https://github.com/hoafff/da20261-gemm-reuse/tree/ba8a9f4588066363c75e1fbb8246efca2264319a/front-end) **cộng** [script RC1](https://github.com/hoafff/da20261-gemm-reuse/blob/9796bb2eccb4771c404ca6f840f8cb461d099343/front-end/experiments/compact-history-overlap/stage.py) ở `9796bb2eccb4771c404ca6f840f8cb461d099343`. Bản gốc riêng lẻ chưa có script này. [Testbench](tb.sv) dùng lại cách nạp RAM của [compact_boot.svh](https://github.com/hoafff/da20261-gemm-reuse/blob/ba8a9f4588066363c75e1fbb8246efca2264319a/front-end/dv/tb/compact_boot.svh) trong chính dự án, không chứa định nghĩa DUT hay mã vendor. [Nguồn và license hai model SRAM chức năng](https://github.com/hoafff/da20261-gemm-reuse/blob/ba8a9f4588066363c75e1fbb8246efca2264319a/vendor/sky130-sram/README.md).

## 2. Tạo oracle trên host

Làm việc trong thư mục tạm sạch ngoài checkout. Đặt các file văn bản của thư mục này tại đó, cùng đúng ba file nhị phân gốc từ mục 1: `pretrainedResnet_quant.tflite`, `chelsea.png`, `coffee.png`. Dưới `upstream/`, đặt các file theo đúng cột đường dẫn tương đối của TSV: `tensorflow/...` từ TensorFlow, hai file còn lại từ gemmlowp. Không bật tùy chọn bỏ assert của Python. Bản ghi dùng Python 3.12, NumPy 2.3.5, Pillow 13.0.0, g++ 14.2.0. Đặt `RUN` là thư mục tạm đó; `FWROOT` và `RC1` là hai checkout được nêu ở cuối mục 1 (60e312e và 9796bb2). Dùng giá trị tuyệt đối cho ba biến khi chạy lệnh.

```sh
cd "$RUN"
mkdir work
python3 -B oracle.py prep
c++ -std=c++17 -O2 -ffunction-sections -fdata-sections -Wl,--gc-sections \
  -I upstream ref.cc upstream/tensorflow/lite/kernels/internal/quantization_util.cc -o work/ref
./work/ref
python3 -B oracle.py check
```

Cắt vuông ở tâm, cạnh S bằng chiều ngắn hơn, gốc lấy phần nguyên xuống. Ranh giới ô i là floor(i×S/32). Mỗi kênh lấy trung bình trong ô, làm tròn nửa lên rồi trừ 128. Đây là quy ước riêng trước khi đưa ảnh vào hệ thống. Tensor TFLite: input 0, OHWI 8, bias 3, output 22. Đường scalar duyệt từng pixel, tap và kênh; đường int64 nhân patch matrix. So Q với kernel C++ trên cả 32×32×16 byte/ảnh. Các phép thử nhiễu có chủ đích trên host: lật bit thấp đầu A gây sai 16 C/ảnh, nhầm layout gây sai 256 C/ảnh, bỏ correction do zero point làm sai 172/144 Q.

Firmware dùng `max(0,C+corr)` rồi nhân multiplier Q31 dương qua MULH/MUL. Bước làm tròn cao: `(hi<<1)+(lo>>31)+((lo>>30)&1)`; dịch phải làm tròn thêm 7…11 bit tùy kênh, clip và trừ 128. Dạng rút gọn này dựa vào chính ReLU và zero point đầu ra −128, không dùng như quy tắc chung cho các op. Kiểm tra riêng toàn bộ 13.160.848 cặp kênh và giá trị trước activation (16 × [−411.276,411.276]) khớp quy tắc signed hai lần làm tròn. Đây là kiểm tra số học host, không phải bấy nhiêu vector đã chạy trên RTL.

## 3. Một firmware cho cả hai nhánh

Dựng trên Arch Linux với Clang và LLD 23.1.4. Các cờ tương thích ứng dụng được giữ từ build chuẩn; `HIDDEN_SHIFT` không điều khiển postprocess Conv0. Đọc [tile.c](tile.c), kiểm BSS, stack, lệnh custom và hash trước khi dùng ảnh RAM.

```sh
cd "$RUN"
SDK="$FWROOT/software/sdk"
BSP="$SDK/bsp"
clang -fstack-usage --target=riscv32-unknown-elf -fuse-ld=lld -march=rv32ic_zicsr \
  -mabi=ilp32 -Os -ffreestanding -fno-builtin -fno-stack-protector -msmall-data-limit=0 \
  -nostdlib -ffunction-sections -fdata-sections -DR4_DEMO45 -DMLP_RESEARCH_ABI \
  -DMLP_ROWWISE_ACTIVATION -DHIDDEN_SHIFT=6 -I"$BSP" -I"$SDK/include" \
  -Wl,--gc-sections,--no-relax,--wrap=main,-Map,firmware.map \
  -T "$BSP/ram.ld" -T "$SDK/host.ld" "$BSP/start.S" \
  "$FWROOT/software/apps/optdigits_mlp/job-identified.c" "$SDK/runtime.c" \
  "$SDK/memory.c" "$RUN/tile.c" -o firmware.elf
llvm-objcopy -O binary firmware.elf firmware.bin
llvm-nm -n firmware.elf
llvm-objdump -d firmware.elf
sha256sum firmware.elf firmware.bin
python3 -B pack.py
```

Yêu cầu chính: binary dài 1.884 B, BSS [0x75c,0x7ac), trần 0xb00. Phân tích stack bằng disassembly và thông tin stack hàm: wrapper 16 B + main 16 B + tối đa 32 B ở gemm_run (CPU 16 B), không tính IRQ riêng. Lệnh đánh dấu 1…4 ở 0x558, 0x564, 0x572, 0x57e. Bốn địa chỉ Dot4 là 0x630, 0x634, 0x638, 0x63c. Đây là địa chỉ của ELF đã ghim, không cố định nếu đổi compiler.

| Byte base | Vùng | Dung lượng |
|---|---|---:|
| 0x0000 | FW, BSS, stack, mailbox | 4.096 B dành riêng |
| 0x1000 | Ảnh NHWC | 3.072 B |
| 0x1c00 | A đệm K28, MCU ghi | 448 B |
| 0x2000 | C INT32, CPU hoặc DMA ghi | 1.024 B |
| 0x2800, 0x3000 | W, Wᵀ đệm K28 | 448 B mỗi bản |
| 0x3400, 0x3440, 0x3480 | correction, multiplier, shift | 64 B mỗi bảng |
| 0x3800 | Q INT8, MCU ghi | 256 B |

Khởi tạo RAM bằng 0xA5, chép binary ở 0, xóa mailbox 0xf80…0xfff, mode word tại 0xf8c là 1 cho CPU và 0 cho IP. Chỉ đặt ảnh, hai layout trọng số, tham số tĩnh ở ngoài vùng firmware. [pack.py](pack.py) kiểm SHA-256 của 16.384 byte thô trước khi ghi mỗi file hex 4.096 word little-endian. Không ghi vào SRAM từ host sau khi nhả reset.

## 4. Profile và đối chiếu trace

Verilator 5.055 devel `v5.054-621-gdca5d296d (mod)`, g++ 14.2.0. Dùng thư mục đầu ra mới. Profile raw RC1 khóa A_ONLY=RETAIN_A=DMA_E1=SAMEGROUP_AB=1, TK64, không sửa filelist mặc định. Cấu hình testbench `always #6` là clock mô phỏng chức năng, **không** phải kiểm tra timing 10 ns.

```sh
cd "$RC1/front-end"
python3 -B experiments/compact-history-overlap/stage.py \
  --profile compact-history-overlap --top raw --out "$RUN/raw"
verilator --binary --timing --assert -j 3 --top-module tb_r8 \
  -Wno-fatal -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-TIMESCALEMOD \
  -MAKEFLAGS 'VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=' \
  --Mdir "$RUN/obj" --timescale 1ns/1ps -Idv/tb standalone/sim/vendor_fix.vlt \
  -DR4_MACRO_SIM -f "$RUN/raw/compact-history-overlap.f" \
  ../vendor/sky130-sram/sram22/sram22_128x32m4w8.v \
  ../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v "$RUN/tb.sv"
cd "$RUN"
for arm in chelsea-cpu chelsea-gemm coffee-cpu coffee-gemm; do
  timeout 35s ./obj/Vtb_r8 +verilator+seed+73 "+IMAGE=$RUN/$arm.hex" > "$arm.log" || exit 1
done
```

- Kiểm profile bằng SHA core và top trong [summary.json](summary.json). Bản đo đã xác minh 100 pin của cây nguồn và 76 pin đầu vào stage, ba sản phẩm stage. Không dùng default thay D1. Reset thấp bốn cạnh lên, nhả ở cạnh xuống, tick bắt đầu sau reset đồng bộ. Ngưỡng testbench 500.000 tick, watchdog job 8.192.
- Một trace hợp lệ có bốn store đủ mask ở 0xf90 theo thứ tự 1…4. Xác nhận PC writeback tương ứng ở tick kế tiếp. Đếm WB bằng `w_ex_mem_valid && w_hz_wb_en` trong (marker trước, marker sau]; phần còn lại là chu kỳ không có WB hợp lệ, không quy hết cho stall bộ nhớ. Kiểm toàn bộ chuyển PC tuần tự trừ lệnh điều khiển, và đúng ba lời gọi tạo A, tính C, xuất Q. Kiểm tra ban đầu bỏ sót khi xóa dòng WB tại tick 144; yêu cầu kiểm chuyển PC và địa chỉ gọi hàm đã bắt được trường hợp này trên cùng log, không chạy lại DUT.
- Phát lại CPU/REQ theo byte mask, giữ dữ liệu chưa ghi, so A sau marker 2, C sau marker 3 và Q sau marker 4 với oracle. Mọi cặp REQ/RET phải khớp địa chỉ, loại, dữ liệu hợp lệ và cách một tick; ACK sau mỗi 64 ghi C được phản hồi. Kiểm mọi store ngoài vùng sống, đối chiếu 4.096 word RAM cuối cùng và exit tại 0xff8 = 0. Tính checksum từ Q theo `h=(33*h+uint8(q)) mod 2^32`, bắt đầu 0, so store tại 0xffc. Không thay đối chiếu tensor bằng checksum.
- Bản công bố đã đổi đường dẫn tương đối của oracle, tách bước tạo ảnh RAM và bỏ phụ thuộc vào biên bản nội bộ; phần tính và cặp source firmware/testbench giữ nguyên. Lệnh trên mô tả cách tái lập; chưa chạy lại từ gói văn bản độc lập và không kèm trình phân tích trace nội bộ. Mã băm log gốc chỉ để nhận diện lần chạy, không kỳ vọng log trùng byte khi khác thời gian host.
