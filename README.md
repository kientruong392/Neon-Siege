# NEON SIEGE

## 1. Giới thiệu

**NEON SIEGE** là game chiến hạm sinh tồn 2D một người chơi: vượt qua **5 chapter / 50 màn**, thu thập EXP, nâng cấp trang bị và mở khóa **13 chiến hạm** theo nhánh. Bản đồ vũ trụ tạo sinh liên tục, đồ họa neon, 18 loại quái thường và 15 mini boss hiếm (3 mẫu/chapter). Encounter Archive chia tab chapter, phân biệt quái thường/mini boss/boss và dạng elite; Upgrade Index lưu hệ thống đã khám phá. Mục chưa mở hiện mờ có khóa; chỉ số có card trực quan và animation.

**Công nghệ:** Python, Pygame 2.6.1; hình ảnh dựng bằng code kết hợp asset PNG, âm thanh tổng hợp với **5 bài riêng cho 5 chapter và 5 bài boss riêng biệt**; menu và trạm nghỉ dùng chung bản nhạc menu gốc. Tiếng laser và âm sắc riêng theo chiến hạm; PyInstaller đóng gói bản chơi độc lập. Chơi offline sau khi cài đặt.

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

Khi chạy source lần đầu, nhạc chapter còn thiếu được tạo bằng tiến trình nền ưu tiên thấp và lưu cache riêng (Windows: `%LOCALAPPDATA%/Neon-Siege/cache/audio/`). Nhạc đang phát vẫn tiếp tục trong lúc chuẩn bị; các lần sau dùng lại cache, không tổng hợp lại toàn bộ nhạc khi chơi.

### Cách 3 — Tải source, build rồi chạy EXE

Clone/pull source, tạo môi trường ảo và cài thư viện như cách 2, sau đó chạy **trên Windows**:

```powershell
.\.venv\Scripts\python.exe build.py
.\deployment\Neon-Siege\Neon-Siege.exe
```

Đổi tên bản build bằng `.\.venv\Scripts\python.exe build.py --name "Ten-Game"`. Kết quả luôn nằm trong `deployment/<tên-game>/`, đóng gói kiểu **onedir**. Đóng game trước khi build đè: script tự thay bản trùng tên, giữ save/cấu hình của bản cũ và không mang theo dữ liệu chơi cá nhân từ source. `deployment/` được Git bỏ qua; `build.py` vẫn có thể commit bình thường. Khi chia sẻ, gửi toàn bộ thư mục bản build.

Script tự dựng sẵn 10 bản nhạc để bản EXE không phải tạo nhạc trong lần chơi đầu. Lần build đầu sẽ lâu hơn; các lần build sau tái sử dụng cache trong `deployment/.music-cache/`.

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
| B / U / C | Túi đồ / nâng cấp đã chọn / **Character Status** với tàu động, chỉ số và buff; **trận vẫn chạy** |
| F1 | Hướng dẫn toàn bộ phím tắt |
| 1–9 trong trận | Dùng vật phẩm ở ô nhanh; khi đang chọn item trong túi thì gán vào ô |
| Kéo item / chuột phải ô nhanh | Kéo từ túi xuống ô, kéo đổi chỗ hai ô hoặc trả vào túi; click ô không dùng đồ; chuột phải để đổi phím |
| Lăn chuột / PgUp, PgDn trong bảng | Đổi trang card |
| ESC | Mở Settings để tạm dừng; đóng Settings để tiếp tục |
| 1–3 / click | Chọn nâng cấp; 1–4 / click để chọn tàu khi tiến hóa |
| Space / Skip ở bảng lựa chọn | Bỏ qua nâng cấp hoặc đổi tàu |
| F11 | Bật/tắt fullscreen |
| H sau khi nhập code | Mở/đóng Cheat Control; không cần bật toggle |
| R / Enter ở màn kết thúc | Chơi lại; M / ESC để về menu |

### Chỉ số và cơ động

| Chỉ số | Ý nghĩa |
| --- | --- |
| HP | Falcon 100; tier 1 khoảng 480–620, tier 2 khoảng 950–1.350, tăng thêm bằng nâng cấp; về 0 mất một mạng |
| Armor | Mỗi 1 giáp hiện có chặn 1% damage vào HP, tối đa 100%; mỗi đòn tiêu hao giáp bằng **5× sát thương gốc** |
| EXP | Nhặt tinh thể: thường 78% (x1), vàng 20% (x2), tím 2% (x10); quái mạnh cho nhiều hơn, boss rơi rất nhiều; cấp tối đa **25** |
| Energy | Tối đa 100; dùng cho Nitro và Boost, hồi tự nhiên chậm sau khi ngừng sử dụng |
| Damage / Fire rate / Speed | Sát thương, tốc đánh và tốc bay; mỗi tàu có chỉ số riêng, có thể tăng bằng nâng cấp |
| Mạng | **3 mạng/chapter**; chết dừng trận và đếm ngược **3 giây**, hồi sinh bất tử **5 giây** với hiệu ứng nhấp nháy; không hồi armor |

Mức chắn giáp tính trước khi đòn trúng: từ 100 giáp trở lên chặn hết HP damage của đòn đó nhưng vẫn mất giáp. Giáp **không tự hồi trong trận**, qua màn hay đổi tàu; cần sạc ở trạm. Shield là khiên chặn đòn và tự nạp riêng.

**Nitro:** tốc độ ×1,75, tốn khoảng **7,33 energy/giây**. **Boost (Space):** tốn **20 energy**, tốc độ cố định **1.127,5 đơn vị/giây** cho mọi tàu (không phụ thuộc speed/buff/giảm tốc khi tích lực), lao **0,3 giây**, đi tối đa **338,25 đơn vị**, hồi chiêu **1,2 giây** và **bất tử trong lúc lướt**, vẫn bị địa hình chặn. Đã bỏ mức tăng ×2; tốc độ cố định bằng mức lướt cơ bản cũ của tàu nhanh nhất. Energy hồi cơ bản **3,6/giây** sau thời gian nghỉ; khi cạn phải hồi đến 25 mới mở khóa tăng tốc. Camera zoom-out để thấy rộng hơn.

### Chiến dịch, nâng cấp và chiến hạm

- Chọn **New Game** để bắt đầu lại với Falcon, **Continue** để chơi tiếp checkpoint. Dọn hết các wave và kẻ địch còn sống để qua màn; không chỉ chờ hết giờ. Section Clear hiện trực tiếp, cảnh tối rồi sáng lại khi chuyển màn.
- Wave nhỏ hơn, tối đa 28 quái thường cùng lúc để giảm tải. Từ section 6 của **mỗi chapter**, mỗi wave có ít nhất một **elite**: hào quang tím, 2,7× HP, +15% speed, +50% sát thương và 3× EXP; dạng elite đã gặp có tab riêng trong archive. Ba mẫu mini boss/chapter có thể xuất hiện hiếm ở 9 màn thường. Mỗi chapter có 10 màn, boss ở màn cuối. Boss dùng pattern có cảnh báo, chuyển phase 2 dưới 50% HP và gọi viện binh theo đợt; phải hạ cả boss lẫn quái con mới clear.
- Lên cấp EXP được chọn một **System Upgrade** hoặc Skip; loại đã max không xuất hiện nữa. Có nâng damage/tốc đánh/tốc bay/HP/giáp/tầm hút EXP, robot, tên lửa, laser, orb, shield, cloak, hồi HP và hút máu khi hạ địch.
- Riêng **cấp EXP 10 và 20** là mốc tiến hóa tàu, không phải số màn. Chỉ chọn tàu **đã mở khóa** thuộc đúng nhánh, hoặc Skip. Xem thông số và chế tạo trong **Workshop** ngoài menu.

Từ **Falcon (tier 0)**, chọn một nhánh tier 1 ở cấp EXP 10; cấp EXP 20 chọn một trong hai tàu tier 2 của nhánh đó:

| Tier 1 | Hai lựa chọn tier 2 |
| --- | --- |
| Raptor — súng bắn hai viên/nhịp | **Tempest X:** 50 đạn chính trúng địch tích điện, đòn tiếp theo choáng **3 giây** và lan; sát thương ×2 lên địch đang choáng từ bất kỳ nguồn nào. **Prism Ray:** laser yếu/hẹp dần theo nhiệt; hồi **2 giây sử dụng mỗi giây nghỉ**, cạn ở 20 giây thì **OVERHEAT**, chờ 2 giây mới bắt đầu hồi |
| Dual Wing — hai tia song song | **Titan Omega:** một tia nhịp + **hai đạn laser tròn lớn vừa phải**, bay chậm hơn (1.100 đơn vị/giây) + bốn rocket chậm bám địch; không có địch thì theo chuột và nổ tại đó, nhịp bắn chậm hơn. **Lance Nova:** giữ tối đa **4,5 giây**, tốc bay còn 35% khi tích lực; giữ nguyên damage cực đại, va chạm đầu tiên gây nổ lớn |
| Trident — ba tia xòe | **Frost Array:** hai loạt năm tia băng xuyên, làm chậm cả **boss**. **Nova Bloom:** nảy ba lần, có nổ tại điểm chạm và lan tối đa ba mục tiêu; mỗi vụ nổ có **10%** rơi hoa hồi **25 HP**, biến mất sau **10 giây**; nhặt có dấu cộng xanh và số HP |
| Vanguard — giữ bắn để đánh cận chiến rộng | **Reaper:** quạt theo chuột, mỗi ba **mục tiêu** trúng đòn tích một nấc, mỗi nấc hồi **30% damage hiện tại + 20% HP đang thiếu**, tối đa **10 nấc**; tính một lần khi thả chuột và nhân số nấc, nhưng **mỗi nấc chỉ hồi tối đa 5% HP tối đa, đủ 10 nấc tối đa 50% HP tối đa mỗi lần xả**, không hồi vượt lượng HP đang thiếu; vòng tròn nhỏ theo cung quanh tàu như Tempest X báo số nấc, mỗi nấc tương ứng đúng một dải hắc huyết đỏ–đen uốn lượn. Đầy vẫn cho **+50% damage**; thả chuột hút hắc huyết vào tàu và hồi máu. **Aegis Prime:** tích lực đầy sau **1 giây** ở tốc đánh cơ bản (nhanh gấp đôi, giữ nguyên sức mạnh/tầm lướt), hồi cơ bản **5 giây**; đâm gần trong cooldown, mỗi mục tiêu trúng hoàn 0,5 giây; lướt trúng hoàn **20% energy đang thiếu** |

### Supply, trạm nghỉ và lưu tiến trình

- **Supply bí ẩn:** xám rơi 1 buff, xanh 2, tím 3; không biết trước bên trong, các loại buff có xác suất ngang nhau. Có máu +30, energy +35, damage/tốc bay/tốc đánh tạm hoặc bất tử 2 giây; thùng có thể đẩy đi. Quái không tự rơi medkit; riêng nội tại Nova Bloom có thể tạo hoa hồi máu. Đồ máu vẫn bị nhặt và tiêu thụ khi HP đầy.
- **Bẫy riêng từng chapter:** mìn/tesla, thiên thạch, bào tử/ion, plasma/lửa, trọng lực/stasis. Relay xanh chỉ hồi energy. Bẫy có hình riêng và tăng mật độ dần theo section trong chapter; mìn nổ lớn và có tiếng nổ riêng. Barrel nhiều hơn, **không nổ**, bắn vỡ rơi **8–20 credits**.
- **Tiếp tế từ hố đen:** xuất hiện trong vùng màn hình sau khoảng 5–15 phút; một thùng supply neon lớn, rất cứng được đẩy ra rồi hố đen đóng lại. Luôn rơi credits ngẫu nhiên (tối đa 100), có 10% khả năng thêm một part tàu. Các hoạt động nhận tiền hiện rõ **+xx CREDIT**.
- **Trạm nghỉ sau màn 5, 10…45:** E tại hangar để vào/ra và hồi HP/armor/energy từ từ. Có **ba tàu bán part** và **một thương gia serum/bẫy**: **chọn card → xem chi tiết → Buy** (click card không trừ tiền). E tại cổng **giữa vách phía nam** để đi tiếp qua hyperspace **3 giây**. Máy móc neon bắn vỡ được **3 credits/món**, hồi lại khi ghé trạm lần sau. Phá tích lũy **50 món** có cảnh báo; **100 món** có cảnh sát cùng còi báo truy đuổi cực nhanh. Tới cổng kịp sẽ **thoát, không phạt**; bị bắt hiện **under arrest**, tàu bị kéo đi, màn hình đen rồi thông báo **phạt 200 credits trong 5 giây** trước khi trả về trạm (thiếu thì trừ thu nhập tiếp theo). Không giao dịch, vào hangar hay ghi checkpoint trong lúc bị truy đuổi.
- **Mở khóa tàu:** cần 1 Hull Frame + 1 Weapon Array + 1 Power Core **đúng mẫu tàu**, đồng thời đã mở tàu cha. Bộ phận mua nằm trong hàng của run; rút lui để cất an toàn rồi vào Workshop chế tạo. Linh kiện là tiền, không trực tiếp thay thế bộ phận. Giá part tier 1 **180–250 credits**, tier 2 **480–550 credits**. Workshop hiện ảnh và số part thiếu; mở tàu xong có thể dùng part dư để tune: **Hull → HP/armor, Weapon → damage/fire rate, Core → speed/hồi energy**, **tier 1 tối đa 10 rank, tier 2 tối đa 20 rank mỗi loại**; giá part bằng rank tiếp theo. Save cũ được giữ tương thích; part đã dùng cho các rank tier 1 vượt 10 được hoàn lại khi cập nhật hồ sơ (nếu chồng part đầy, phần hoàn còn lại chờ lần tải hồ sơ sau).
- **Shop vật phẩm:** NPC bán serum máu/energy/damage/fire rate/speed loại Short/Medium/Long (10/25/50 giây, giá theo thời gian), mìn, bẫy băng/tesla và lựu đạn/EMP. Máu/energy từ serum hồi từ từ. B → Items/Parts để chọn card có **vòng vàng và lớp phủ mờ**, xem chi tiết bên phải; **Use** để dùng hoặc **Drop → chọn số lượng → xác nhận**. Chọn item rồi bấm số để gán ô; kéo-thả để xếp/hoán đổi ô hoặc trả về túi. Click/giữ chưa kéo không tạo ảnh trên chuột và click ô không tiêu thụ; dùng nhanh bằng phím đã gán. Dùng hết thì item biến mất khỏi túi và thanh số. Chuột phải ô để gán phím riêng.
- **Checkpoint:** tự lưu tại trạm, không lưu mỗi màn và không có Save tay. Quit/đóng game không phải Retreat; Continue trở về checkpoint gần nhất.
- **ESC → Retreat / Keep Loot:** cutscene 10 giây rồi về menu, giữ tiền và bộ phận của run. Continue chơi lại **đầu chapter đang chơi**, giữ tàu/cấp/nâng cấp và hồi đầy tài nguyên, đặt lại 3 mạng.
- **Hết cả 3 mạng:** có cutscene tàu nổ trước Game Over; mất tiền kiếm được và bộ phận chưa cất của run; tiền đã chi không được hoàn lại. Tàu đã mở và tài sản an toàn chưa chi vẫn giữ nguyên. Checkpoint trạm **không** tự bảo đảm chiến lợi phẩm. Thắng màn 50 giữ đồ và cho chọn Main Menu hoặc Play Again.

Dữ liệu cục bộ gồm `settings.json`, `savegame.json`, `workshop.json`: nằm cạnh EXE ở bản đóng gói, hoặc cạnh `game.py` khi chạy source. Sao lưu cả savegame và workshop nếu muốn giữ đồng bộ tài sản.

### Settings và cheat code

**ESC → Settings** có Master/Game/Music Volume, Resolution dạng dropdown, Fullscreen/Borderless và Game Speed 0,5×–2×. Settings là màn hình tạm dừng; chỉ có Retreat để kết thúc run và giữ đồ, không còn nút Quit ở đây. B/U/C/F1 không tạm dừng. Tàu/địch mới có card giới thiệu cơ chế với animation; bấm **Got It** để tiếp tục.

Để thử game: Settings → Access Code → nhập **`IMANOOB`** → Unlock → Back → nhấn **H**. Không còn công tắc Cheat Mode hay lối mở Cheat Control trong Settings; góc phải dưới có nhắc **Cheat Control / H**. Bảng H có các trang chỉnh damage, fire rate, HP/armor, energy, speed, tầm hút EXP, regen, shield, mạng, cấp/EXP và thời gian buff; thêm credits, spawn tiếp tế, chọn tàu/màn/trạm nghỉ và bật bất tử. Code **không tự bật bất tử**; chọn tàu bằng cheat không mở khóa vĩnh viễn trong Workshop.
