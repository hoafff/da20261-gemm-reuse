# Tái lập LEC trên đúng cặp artifact

Gói này chỉ có mã dựng miter, recipe và phiếu kết quả, **không** có netlist, PDK, Liberty hoặc hàm cell trích từ thư viện. Chỉ lấy artifact công nghệ theo quyền của dự án. Hash là điều kiện dừng, không phải cho phép tải hoặc phân phối dữ liệu. Dùng Yosys 0.71+245 (db1aa28dd) và ABC đúng bộ pin trong [receipts.txt](receipts.txt).

1. Dựng nguồn `serial-rshift.sv` và `rawq_reduce.sv` bằng ba bước staging ở [recipe right-shift công bố 42f214b](https://github.com/hoafff/da20261-gemm-reuse/blob/42f214b24259cf645feb633093e2a362b86297a9/research/compact-resnet8-rawq-rshift/REPRODUCE.vi.md). Không cần chạy mô phỏng, host oracle hay bộ test right-shift cho bước này.
2. Nếu có sẵn đúng `mapped.v` và `machine.json` đã niêm phong, dùng hai file đó; không thử ánh xạ một file khác để thế chỗ. Nếu tái lập map ở nơi có quyền dùng Liberty đã pin, dùng [map-template.ys](map-template.ys) và [abc.constr](abc.constr) nguyên bản. Biến `CUT` là thư mục bộ hồ sơ, `RTL`, `REDUCE`, `LIB`, `YOSYS` và `ABC` là đường dẫn tuyệt đối tương ứng. Dùng đường dẫn đơn giản (không khoảng trắng hay ký tự shell/Tcl đặc biệt), trỏ `RUN_MAP` tới scratch mới. Recipe tạo file riêng, không sửa nguồn.

```sh
set -eu
(cd "$CUT" && sha256sum -c SHA256SUMS)
mkdir -p "$RUN_MAP/arm"
cp "$CUT/abc.constr" "$RUN_MAP/abc.constr"
sed -e "s|@U@|$RTL|g" -e "s|@REDUCE@|$REDUCE|g" -e "s|@SERIAL@|1|g" \
    -e "s|@LIB@|$LIB|g" -e "s|@ABC@|$ABC|g" "$CUT/map-template.ys" > "$RUN_MAP/arm/map.ys"
(cd "$RUN_MAP/arm" && timeout 240s "$YOSYS" -Q -T -s map.ys > map.log 2>&1)
```

Chỉ chuyển bước nếu hashes Verilog **và** machine JSON đúng trong [receipts](receipts.txt). Nếu map cục bộ không tạo đúng artifact, dừng đối chiếu với kết quả đã chứng minh này và điều tra môi trường, không coi netlist khác tương đương. File chạy STA với view parser đã sửa chú thích không phải input LEC; dùng file `mapped.v` chưa sửa.

3. Tạo thư mục scratch mới `RUN_LEC` ngoài checkout. Đặt `MAP_V`, `MAP_JSON` lần lượt là đường dẫn tuyệt đối của hai artifact chính xác ở trên.

```sh
mkdir "$RUN_LEC"
cd "$RUN_LEC"
bash "$CUT/prove.sh" "$RTL" "$REDUCE" "$MAP_V" "$MAP_JSON" "$LIB" "$YOSYS"
```

Script kiểm pin trước khi elaborate, nhập mô hình chức năng ngay từ Liberty cục bộ đã kiểm hash, chỉ cắt cổng state và tạo miter. Có thể xuất mô hình từ thư viện vào scratch **chỉ dùng nội bộ theo quyền hiện hữu**; không đưa JSON/netlist/miter/log vào gói công bố. Miter mang metadata môi trường/path nên hash lịch sử của miter chỉ là dấu vết; các artifact đầu vào ở trên có kiểm byte bắt buộc. Kết quả hợp lệ đòi 8 `PROVEN` và 2 `DETECTED`, không `UNKNOWN`, theo [phiếu phân vùng](partition-receipt.json). Negative dùng `-falsify` và một model phân biệt; timeout hoặc lỗi parse không tính.

Quy trình công bố đổi đường dẫn cứng sang đối số và giữ nguyên logic dựng cut, các ràng buộc SAT, phân vùng, negative và giới hạn riêng mỗi truy vấn. Đã kiểm cú pháp, cấu trúc và pin với hồ sơ gốc; không elaborate hoặc chạy proof lại khi đóng gói.
