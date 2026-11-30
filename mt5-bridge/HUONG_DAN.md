# Cầu nối MT5 → Trạm Vàng

Đưa lãi/lỗ tiền thật, lệnh đang mở, lệnh đã đóng hôm nay và giá trị chỉ báo từ MT5 trên VPS lên trang Trạm Vàng
(thẻ **EA** ở cột phải, và nút lãi/lỗ cạnh giá trên thanh công cụ).

- **Chỉ đọc.** Cầu nối không đặt, sửa hay đóng lệnh.
- **Có mã khóa.** Chỉ trình duyệt nào đã dán chuỗi kết nối mới thấy tài khoản. Người khác mở trang không thấy.
- Không cần đưa mật khẩu MT5 cho ai: cầu nối đọc từ MT5 đang mở và đã đăng nhập sẵn trên VPS.

## 1. Tải về VPS

Trên VPS, mở https://github.com/nguyenvanchi-cmd/vang-dashboard → nút **Code** → **Download ZIP**.
Giải nén, lấy thư mục `mt5-bridge` và đặt ở chỗ cố định, ví dụ `C:\TramVang\mt5-bridge`.

## 2. Cài (làm một lần)

1. Cài Python 3.11 hoặc mới hơn từ https://www.python.org/downloads/windows/
   Lúc cài **tích ô "Add python.exe to PATH"**.
2. Bấm đúp `1_cai_dat.bat`. Tệp này cài thư viện MetaTrader5 và Cloudflare Tunnel (cloudflared).
   Nếu VPS không có `winget`: tải `cloudflared-windows-amd64.exe` ở https://github.com/cloudflare/cloudflared/releases ,
   đổi tên thành `cloudflared.exe`, đặt cạnh `bridge.py`.

## 3. Chạy

1. Mở MT5 trên VPS, đăng nhập tài khoản như bình thường. Cầu nối không cần bật thêm gì trong MT5.
2. Bấm đúp `2_chay_cau_noi.bat`. Sau vài giây cửa sổ in ra:

   ```
   CHUỖI KẾT NỐI (dán vào ô Tài khoản MT5 trên trang, GIỮ BÍ MẬT):
   https://xxxx-xxxx.trycloudflare.com#mã_khóa
   ```

   Chuỗi này cũng được lưu trong `chuoi_ket_noi.txt`.
3. Trên máy của anh, mở trang Trạm Vàng → thẻ **EA** → dán chuỗi vào ô **Tài khoản MT5** → **Kết nối**.

Lưu ý: địa chỉ `trycloudflare.com` **đổi mỗi lần cầu nối khởi động lại** (khởi động lại VPS, tắt cửa sổ).
Khi trang báo "Không kết nối được cầu nối", mở `chuoi_ket_noi.txt` trên VPS và dán lại chuỗi mới.
Mã khóa giữ nguyên (nằm trong `config.json`). Muốn địa chỉ cố định thì cần một tên miền trên Cloudflare (làm sau).

## 4. Tự chạy khi VPS khởi động

Task Scheduler → **Create Task**:
- General: tên `Cau noi Tram Vang`, chọn **Run only when user is logged on** (MT5 cũng phải đang mở trong phiên đăng nhập đó).
- Triggers: **At log on**.
- Actions: Start a program → chọn `2_chay_cau_noi.bat`, ô **Start in** điền thư mục `mt5-bridge`.

## 5. Hiện chỉ báo của anh (tùy chọn)

1. Trong MT5: **File → Open Data Folder** → vào `MQL5\Experts`, chép `TramVangChiBao.mq5` vào.
2. Mở MetaEditor (F4), mở tệp đó, bấm **Compile**.
3. Kéo EA **TramVangChiBao** vào biểu đồ vàng (khung anh muốn đọc chỉ báo). Ô **Danh sách chỉ báo** điền:

   ```
   tên_chỉ_báo|bộ_đệm,bộ_đệm;tên_khác|bộ_đệm
   ```

   - `tên_chỉ_báo` là đường dẫn trong thư mục `MQL5\Indicators`, không có đuôi. Ví dụ chỉ báo có sẵn: `Examples\RSI`, `Examples\MACD`.
     Chỉ báo tự cài nằm thẳng trong `Indicators` thì chỉ cần tên tệp, ví dụ `GoldSignal`.
   - `bộ_đệm` là số thứ tự đường/mũi tên của chỉ báo (0, 1, 2…). Xem trong cửa sổ **Data Window** (Ctrl+D) của MT5.
   - Chỉ báo dùng thông số mặc định của nó. Nếu cần thông số riêng, gửi tên và thông số để chỉnh EA.
4. EA không giao dịch nên không cần bật **Algo Trading**.

Trang hiện giá trị hiện tại, nến trước, và với chỉ báo vẽ mũi tên thì hiện mũi tên gần nhất cách mấy nến.

## Thử trước không cần MT5

Bấm đúp `chay_thu_gia_lap.bat`: cầu nối chạy số liệu giả (có chữ GIẢ LẬP trên trang) để xem giao diện.

## Bảo mật

- `config.json` chứa mã khóa. Không gửi tệp này hay chuỗi kết nối cho người khác, không dán vào kênh Telegram công khai.
- Lộ chuỗi thì xóa `config.json` rồi chạy lại cầu nối: mã khóa mới được tạo, chuỗi cũ hết tác dụng.
- Cầu nối chỉ nhận yêu cầu từ trang Trạm Vàng (và máy thử nội bộ), chỉ trả số liệu khi đúng mã khóa.
