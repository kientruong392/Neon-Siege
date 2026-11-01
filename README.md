# NEON SIEGE

## 1. Giới thiệu

**NEON SIEGE** là game chiến hạm sinh tồn 2D một người chơi: vượt qua **5 chapter / 50 màn**, thu thập EXP, nâng cấp trang bị và mở khóa **13 chiến hạm** theo nhánh. Bản đồ vũ trụ tạo sinh liên tục, vật thể trôi tự do, đồ họa neon và boss có nhiều giai đoạn.

**Công nghệ:** Python, Pygame 2.6.1; hình ảnh dựng bằng code kết hợp asset PNG, âm thanh tổng hợp; PyInstaller đóng gói bản chơi độc lập. Chơi offline sau khi cài đặt.

## 2. Hướng dẫn cài đặt

### Cách 1 — Tải bản chơi ngay từ Google Drive

**Link tải Google Drive: [[Neon-Siege]](https://drive.google.com/drive/folders/1Uk1kKAvubX5XanD6Hkb7ZfqcR6289M3R?usp=sharing)**

Tải và giải nén, sau đó mở `Neon-Siege.exe`. Không cần cài Python. Giữ nguyên **toàn bộ thư mục game**, bao gồm `_internal/`; không tách riêng EXE. Đặt game ở thư mục có quyền ghi để lưu tiến trình.

### Cách 2 — Tải source và chạy bằng Python

Cần **Git và Python 3.12** trong PATH. Các lệnh dưới đây dùng PowerShell trên Windows:

```powershell
git clone https://github.com/kientruong392/Neon-Siege.git
cd Neon-Siege
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe game.py
```

Nếu đã clone, chạy `git pull` trong thư mục dự án để cập nhật thay cho bước clone. Những lần chơi sau chỉ cần chạy dòng cuối. Giữ các file Python và `assets/` cùng nhau. Trên macOS/Linux, dùng `python3` và `./.venv/bin/python` thay cho Python trong `Scripts/`.

### Cách 3 — Tải source, build rồi chạy EXE

Clone/pull source, tạo môi trường ảo và cài thư viện như cách 2, sau đó chạy **trên Windows**:

```powershell
.\.venv\Scripts\python.exe build.py
.\deployment\Neon-Siege\Neon-Siege.exe
```

Đổi tên bản build bằng `.\.venv\Scripts\python.exe build.py --name "Ten-Game"`. Kết quả luôn nằm trong `deployment/<tên-game>/`, đóng gói kiểu **onedir**. Đóng game trước khi build đè: script tự thay bản trùng tên, giữ save/cấu hình của bản cũ và không mang theo dữ liệu chơi cá nhân từ source. `deployment/` được Git bỏ qua; `build.py` vẫn có thể commit bình thường. Khi chia sẻ, gửi toàn bộ thư mục bản build.

## 3. Hướng dẫn chơi game

### Phím tắt

| Phím / thao tác | Chức năng |
| --- | --- |
| WASD / mũi tên | Di chuyển; tàu xoay mượt theo cung ngắn nhất, camera theo tàu |
| Chuột / giữ chuột trái | Ngắm / bắn; tàu chỉ quay theo chuột khi đang bắn |
| Giữ rồi thả chuột trái | Lance Nova tích lực bắn; Aegis Prime tích lực lướt |
| Giữ Shift khi di chuyển | Nitro tăng tốc, tiêu hao energy |
| Space trong trận | Boost theo WASD đang giữ; đứng yên dùng hướng di chuyển gần nhất, không theo chuột |
| E khi ở gần | Dùng relay; vào/ra khoang sạc; giao dịch NPC; rời trạm |
| B / F1 | Túi đồ / bảng nâng cấp đã chọn; **trận vẫn chạy** |
| Lăn chuột / PgUp, PgDn trong bảng | Đổi trang card |
| ESC | Mở Settings để tạm dừng; đóng Settings để tiếp tục |
| 1–3 / click | Chọn nâng cấp; 1–4 / click để chọn tàu khi tiến hóa |
| Space / Skip ở bảng lựa chọn | Bỏ qua nâng cấp hoặc đổi tàu |
| F11 | Bật/tắt fullscreen |
| H khi Cheat Mode bật | Mở/đóng bảng cheat |
| R / Enter ở màn kết thúc | Chơi lại; M / ESC để về menu |

### Chỉ số và cơ động

| Chỉ số | Ý nghĩa |
| --- | --- |
| HP | Khởi đầu 100, thay đổi theo tàu/nâng cấp; về 0 mất một mạng |
| Armor | Mỗi 1 giáp hiện có chặn 1% damage vào HP, tối đa 100%; mỗi đòn tiêu hao giáp bằng **5× sát thương gốc** |
| EXP | Phải bay sát để nhặt tinh thể mới nhận kinh nghiệm; cấp tối đa **25** |
| Energy | Tối đa 100; dùng cho Nitro và Boost, hồi tự nhiên chậm sau khi ngừng sử dụng |
| Damage / Fire rate / Speed | Sát thương, tốc đánh và tốc bay; mỗi tàu có chỉ số riêng, có thể tăng bằng nâng cấp |
| Mạng | **3 mạng mỗi chapter**, reset khi sang chapter mới; hồi sinh không phục hồi armor |

Mức chắn giáp tính trước khi đòn trúng: từ 100 giáp trở lên chặn hết HP damage của đòn đó nhưng vẫn mất giáp. Giáp **không tự hồi trong trận**, qua màn hay đổi tàu; cần sạc ở trạm. Shield là khiên chặn đòn và tự nạp riêng.

**Nitro:** tốc độ ×1,75, tốn 22 energy/giây. **Boost:** tốn **20 energy**, lao 0,3 giây với tốc độ ×5,5, hồi chiêu 1,2 giây; không gây damage hay bất tử, vẫn bị địa hình chặn. Cạn energy sẽ khóa tăng tốc đến khi hồi đủ 25. Camera zoom-out khi tăng tốc để thấy rộng hơn.

### Chiến dịch, nâng cấp và chiến hạm

- Chọn **New Game** để bắt đầu lại với Falcon, **Continue** để chơi tiếp checkpoint. Dọn hết các wave và kẻ địch còn sống để qua màn; không chỉ chờ hết giờ. Section Clear hiện trực tiếp, cảnh tối rồi sáng lại khi chuyển màn.
- Mỗi chapter có 10 màn, boss ở màn cuối. Boss dùng pattern có cảnh báo, chuyển phase 2 dưới 50% HP và gọi viện binh theo đợt; phải hạ cả boss lẫn quái con mới clear.
- Lên cấp EXP được chọn một **System Upgrade** hoặc Skip; loại đã max không xuất hiện nữa. Có nâng damage/tốc đánh/tốc bay/HP/giáp/tầm hút EXP, robot, tên lửa, laser, orb, shield, cloak, hồi HP và hút máu khi hạ địch.
- Riêng **cấp EXP 10 và 20** là mốc tiến hóa tàu, không phải số màn. Chỉ chọn tàu **đã mở khóa** thuộc đúng nhánh, hoặc Skip. Xem thông số và chế tạo trong **Workshop** ngoài menu.

Từ **Falcon (tier 0)**, chọn một nhánh tier 1 ở cấp EXP 10; cấp EXP 20 chọn một trong hai tàu tier 2 của nhánh đó:

| Tier 1 | Hai lựa chọn tier 2 |
| --- | --- |
| Raptor — súng bắn hai viên/nhịp | **Tempest X:** bắn 50 viên, viên kế tiếp điện lan và gây choáng; **Prism Ray:** laser yếu/hẹp dần, giữ 20 giây sẽ tắt, nghỉ 5 giây để hồi |
| Dual Wing — hai tia song song | **Titan Omega:** pháo đôi và tên lửa bám mục tiêu khi giữ bắn; **Lance Nova:** pháo tích lực, nổ ở va chạm đầu tiên, tích càng lâu nổ càng lớn |
| Trident — ba tia xòe | **Hydra Array:** hai loạt năm tia xuyên; **Nova Bloom:** đạn nổ xòe, nảy địa hình ba lần |
| Vanguard — tự đánh cận chiến | **Reaper:** giữ chuột quét quạt, giữ lâu quạt lớn hơn; **Aegis Prime:** tích lực lướt theo chuột, đang hồi chiêu thì đâm gần |

### Supply, trạm nghỉ và lưu tiến trình

- **Supply:** phá thùng để nhận máu +30, energy +35 hoặc buff tạm: damage, tốc bay, tốc đánh, bất tử 2 giây. Thùng có thể đẩy đi; Energy Cell và relay xuất hiện khá hiếm. **Quái không rơi đồ hồi máu**; đồ máu vẫn bị nhặt và tiêu thụ khi HP đầy.
- **Bẫy:** mìn và pod nổ gây damage cho cả tàu lẫn địch; chú ý plasma, vùng hút và mây làm chậm. Relay xanh chỉ hồi energy bằng E, không gây damage.
- **Trạm nghỉ sau màn 5, 10…45:** đến cửa hangar, nhấn E để đưa tàu vào khoang kín và hồi HP/armor/energy từ từ; E lần nữa để ra. E cạnh NPC để mua bộ phận bằng linh kiện/credits; E ở cổng để đi tiếp. Có thể thử bắn ngoài khoang sạc nhưng không phá hay gây damage cho đồ trong trạm.
- **Mở khóa tàu:** cần 1 Hull Frame + 1 Weapon Array + 1 Power Core **đúng mẫu tàu**, đồng thời đã mở tàu cha. Bộ phận mua nằm trong hàng của run; rút lui để cất an toàn rồi vào Workshop chế tạo. Linh kiện là tiền, không trực tiếp thay thế bộ phận.
- **Checkpoint:** tự lưu tại trạm, không lưu mỗi màn và không có Save tay. Quit/đóng game không phải Retreat; Continue trở về checkpoint gần nhất.
- **ESC → Retreat / Keep Loot:** cutscene 10 giây rồi về menu, giữ tiền và bộ phận của run. Continue chơi lại **đầu chapter đang chơi**, giữ tàu/cấp/nâng cấp và hồi đầy tài nguyên, đặt lại 3 mạng.
- **Hết cả 3 mạng:** mất tiền kiếm được và bộ phận chưa cất của run; tiền đã chi không được hoàn lại. Tàu đã mở và tài sản an toàn chưa chi vẫn giữ nguyên. Checkpoint trạm **không** tự bảo đảm chiến lợi phẩm. Thắng màn 50 giữ đồ và cho chọn Main Menu hoặc Play Again.

Dữ liệu cục bộ gồm `settings.json`, `savegame.json`, `workshop.json`: nằm cạnh EXE ở bản đóng gói, hoặc cạnh `game.py` khi chạy source. Sao lưu cả savegame và workshop nếu muốn giữ đồng bộ tài sản.

### Settings và cheat code

**ESC → Settings** có Master/Game/Music Volume, Resolution dạng dropdown, Fullscreen/Borderless và Game Speed 0,5×–2×. Settings là màn hình tạm dừng; B/F1 không tạm dừng.

Để thử các tàu và màn: vào Settings → Access Code, nhập **`IMANOOB`** → Unlock → bật **Cheat Mode** → Back → nhấn **H**. Bảng cheat cho chỉnh damage, fire rate, HP, bật bất tử, chọn bất kỳ tàu/màn hoặc teleport tới trạm nghỉ. Nhập code chỉ mở công tắc, **không tự bật bất tử**; chọn tàu bằng cheat không mở khóa vĩnh viễn trong Workshop.
