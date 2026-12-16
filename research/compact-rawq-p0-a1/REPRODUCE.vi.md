# Chạy lại A1

Cần bản sao Git của kho này có object commit
`9796bb2eccb4771c404ca6f840f8cb461d099343`, Python 3, Bash, coreutils
và Icarus Verilog/vvp 14.0 devel
`s20260301-1560-gfee03c0c0-dirty`. Thành phần công cụ đã dùng được ghi trong
`TOOL_SHA256.tsv`. Biến `PATH` chỉ ra `iverilog` và `vvp` cần chạy.

Trong thư mục gói, kiểm manifest và số liệu chuẩn hóa ngoại tuyến trước:

```sh
sha256sum -c SHA256SUMS
python3 -B normalize.py --verify-published
```

Để chạy mô phỏng (thư mục cha của output phải có sẵn; không cần checkout sang nhánh khác; các object nguồn
được đọc bằng `git show` từ commit cố định, có kiểm cả Git blob và SHA-256):

```sh
bash run.sh /path/to/repo /path/to/new-output-dir
```

Chỉ thư mục kết quả mới nhận bản nguồn tại chỗ, model, compile log và
trace. Gói này không chứa các tệp đó. Không ghi vào repo. `stage.py` dựng đúng
bench từ template và nguyên byte reset block, kiểm SHA-256 của bench dựng.
Testbench không force hoặc nạp trực tiếp SRAM; CPU peer ghi trước tám từ
nhớ, gồm một ghi mặt nạ `0x5`. Cạnh lên được đọc trước NBA, stimulus
đổi ngoài cạnh lấy mẫu. Mô phỏng 12 ns 4 trạng thái, first rising tại 6 ns,
kết thúc tại 931 ns (không phải phép đo throughput hay timing signoff).
OpenRAM mô phỏng với `T_HOLD=1ns`, `DELAY=3ns` kế thừa timescale bench;
hai giá trị là giả định chức năng của model.

Flow giữ lỗi biên dịch đầu của **nguyên văn OpenRAM** (32 lỗi elaboration
của đúng trình Icarus đã ghim: tham chiếu `mem[addr*_reg]` trong dòng
hiển thị đứng trước khai báo). Không có lần `vvp` trên văn bản nguyên đó.
Sau khi kiểm lỗi, helper dùng đúng phép biến đổi trong [standalone review
probe đã ghim](https://github.com/hoafff/da20261-gemm-reuse/blob/9796bb2eccb4771c404ca6f840f8cb461d099343/front-end/standalone/review/probe.py#L14-L26):
dời một dòng khai báo mảng `mem` lên trước khối thủ tục sử dụng đầu tiên,
giữ nguyên mọi byte khác; phép nghịch khôi phục được nguyên văn và SHA được
kiểm cả hai phía. Wrapper, fabric, issuer, clock, reset và stimulus không
đổi. Nếu Icarus khác không báo lỗi như kỳ vọng thì dừng, không tự coi là
replay của phép thử đã ghim.

Có đúng một `vvp` hữu hạn cho logical và một cho macro đã chuyển khai
báo. `check.py` đối chiếu theo byte và owner tại cạnh lên; chỉ các mẫu dò
riêng ở H/R/W mới đọc ngoài cạnh. `normalize.py` đối chiếu tất cả 78 dòng
cạnh lên giữa hai mô hình, rồi kiểm các số đo dưới dạng chuẩn hóa. Bộ đối
chứng `negative.py` chỉ sửa bản sao văn bản của trace để kiểm độ nhạy của
checker, không sửa DUT và không chạy thêm sim. Receipt SHA trong
`RESULTS.receipts.tsv` nhận diện chứng cứ gốc; compile log/binary và đường dẫn
cài đặt cục bộ có thể không đồng nhất byte ở máy khác, nên tiêu chí replay
là số đo và địa chỉ/dữ liệu/số cạnh đã chuẩn hóa.
