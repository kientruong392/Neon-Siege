# NEON SIEGE

## 1. Giới thiệu

**NEON SIEGE** là game chiến hạm sinh tồn 2D một người chơi mang phong cách đồ họa neon không gian: vượt qua **5 chapter / 100 màn**, đối đầu **25 loại quái thường**, **10 mini boss** và **10 boss**, thu thập tài nguyên, nâng cấp trang bị và mở khóa **13 chiến hạm** theo nhánh tiến hóa.

**Công nghệ:** Python, Pygame 2.6.1; đồ họa neon kết hợp asset PNG, nhạc nền tổng hợp gồm **5 bản nhạc chiến đấu theo chapter, 5 bản nhạc boss và 1 bản nhạc đặc trưng cho màn Golden Salvage** (menu và trạm nghỉ giữ nguyên bản nhạc gốc); âm thanh vũ khí riêng theo từng chiến hạm; đóng gói bản chơi độc lập bằng PyInstaller, chơi hoàn toàn offline.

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

Khi chạy source lần đầu, nhạc còn thiếu được tổng hợp bằng tiến trình nền ưu tiên thấp và lưu cache riêng (Windows: `%LOCALAPPDATA%/Neon-Siege/cache/audio/`). Các lần chơi sau tự tái sử dụng cache.

### Cách 3 — Tải source, build rồi chạy EXE

Clone/pull source, tạo môi trường ảo và cài thư viện như cách 2, sau đó chạy **trên Windows**:

```powershell
.\.venv\Scripts\python.exe build.py
.\builds\Neon-Siege\Neon-Siege.exe
```

Đổi tên bản build bằng `.\.venv\Scripts\python.exe build.py --name "Ten-Game"`. Kết quả nằm trong `builds/<tên-game>/`, đóng gói kiểu **onedir**. Đóng game trước khi build đè: script tự thay bản trùng tên, giữ lại save/cấu hình của bản cũ và dựng sẵn 11 bản nhạc (tái sử dụng cache tại `builds/.music-cache/`). Khi chia sẻ, gửi toàn bộ thư mục bản build.

## 3. Tính năng nổi bật

- **Chiến dịch 5 Chapter / 100 màn:** Khám phá 5 vùng không gian khác biệt (*Orbital Ruins*, *Asteroid Frontier*, *Nebula Storm*, *Supernova*, *Event Horizon*) với hiểm họa môi trường riêng, quái thường, dạng elite, mini boss hiếm và 2 trận boss ở mỗi chapter.
- **13 chiến hạm tiến hóa theo nhánh:** Bắt đầu với *Falcon MK-I*, mở khóa và tiến hóa qua 4 nhánh chiến đấu (bắn liên thanh, pháo đôi/tích lực, đạn chùm diện rộng và cận chiến áp sát), mỗi tàu có bộ vũ khí và cơ chế nội tại riêng biệt.
- **Màn thưởng Golden Salvage:** Chạy đua với đồng hồ đếm ngược để phá hủy các thùng tiếp tế vàng, săn thật nhiều credits và linh kiện hiếm.
- **Trạm nghỉ (Rest Station) & Workshop:** Sau mỗi 5 màn, ghé trạm nghỉ để hồi phục tàu, giao dịch linh kiện, mua serum tăng cường cùng bẫy chiến thuật; tích lũy tài nguyên để chế tạo và tinh chỉnh chiến hạm vĩnh viễn tại Workshop.
- **Nâng cấp đa dạng & Kho lưu trữ:** 15 hệ thống nâng cấp trong trận (vũ khí, giáp, drone, tên lửa, laser, khiên, hồi phục...), cùng *Encounter Archive* và *Upgrade Index* lưu lại toàn bộ địch thủ và công nghệ đã khám phá.
- **Điều khiển nhanh gọn:** `WASD` / phím mũi tên để lái tàu, chuột trái để bắn, `Shift` kích hoạt Nitro, `Space` lướt né đòn, `E` tương tác, `ESC` mở Settings / tạm dừng (nhấn `F1` trong game để xem bảng phím tắt đầy đủ).

### Một số chiến hạm

| <img src="assets/sprites/ships/player/falcon.png" width="110" alt="Falcon MK-I" /> | <img src="assets/sprites/ships/player/tempest.png" width="110" alt="Tempest X" /> | <img src="assets/sprites/ships/player/titan.png" width="110" alt="Titan Omega" /> |
| :---: | :---: | :---: |
| **Falcon MK-I**<br/>Chiến hạm khởi đầu cơ động, cân bằng | **Tempest X**<br/>Liên thanh tốc độ cao, tích điện gây choáng diện rộng | **Titan Omega**<br/>Pháo xung nhịp kết hợp tia laser đôi và tên lửa tầm nhiệt |

| <img src="assets/sprites/ships/player/lance.png" width="110" alt="Lance Nova" /> | <img src="assets/sprites/ships/player/reaper.png" width="110" alt="Reaper" /> | <img src="assets/sprites/ships/player/aegis.png" width="110" alt="Aegis Prime" /> |
| :---: | :---: | :---: |
| **Lance Nova**<br/>Tích lực hỏa lực cực đại, bùng nổ mạnh khi va chạm | **Reaper**<br/>Cận chiến quét rộng, tích hắc huyết cường hóa và hồi phục | **Aegis Prime**<br/>Tiên phong giáp dày, tích lực lướt xung kích phá đội hình |

### Cheat Code

`IMANOOB`
