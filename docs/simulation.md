# Gazebo simülasyonu

AFLA'nın tamamını kart ve kabin olmadan çalıştırır: bant, eğilen tabla,
kutular, IR sensör, kamera, beyaz ve 365 nm LED'ler, kabin ışık sızıntısı ve
floresan incirler. Simülasyonda çalışan MCU mantığı ve Linux uygulaması,
karta yüklenen kodla **aynı koddur**.

## Hızlı başlangıç

Gereken tek şey Docker (NVIDIA GPU varsa otomatik kullanılır).

```bash
sim/run.sh                  # 30 incir, başsız, panel http://localhost:7000
sim/run.sh --gui            # Gazebo arayüzü de açılır (önce hostta: xhost +local:)
sim/run.sh --figs 100 --seed 7
sim/run.sh --no-ambient-subtraction   # karşılaştırma (ablation) koşusu
sim/run.sh --keep-running   # parti bitince kapanmaz, panel açık kalır
sim/run.sh --shell          # konteynerde kabuk
AFLA_SAVE_RAW=1 sim/run.sh  # her incirin ham karelerini de kaydet (eğitim verisi)
```

`AFLA_` ile başlayan her ortam değişkeni uygulamaya aktarılır
(bkz. `docs/linux-app.md`). Konteyner kendi Docker ağında çalışır, yalnızca
panel portu (7000) dışarı açılır. Gazebo'nun süreçler arası keşfi multicast
kullandığından, simülasyon host'un internet bağlantısı kesilse bile çalışır.

İlk çalıştırmada `afla-sim:harmonic` imajı derlenir (Ubuntu 24.04 + Gazebo
Harmonic + OpenCV). Yavaş bağlantıda, gerekli paketleri zaten içeren bir
imaj taban alınabilir, bu durumda hiçbir şey indirilmez:

```bash
AFLA_BASE_IMAGE=px4io/px4-sitl-gazebo:latest-amd64 sim/run.sh
```

Koşu sonunda:

```
sim/results/run-<tarih>/summary.json   # yakalama oranı, yanlış ret, verim...
sim/results/run-<tarih>/figs.csv       # her incir: gerçek durum ve düştüğü kutu
sim/results/run-<tarih>/media/         # uygulamanın kaydettiği incir fotoğrafları
sim/results/run-<tarih>/*.log          # gazebo, mcu, app, world
sim/results/app_data/afla.db           # uygulamanın kayıtları (her koşu ayrı parti)
```

![Gazebo arayüzü](images/sim_gui.png)

*`sim/run.sh --gui`: beyaz LED yanarken kabin; sağda AFLA kamerasının canlı
ham görüntüsü (filtre öncesi), yeşil çizgiler IR sensörün ışınları.*

## Mimari

```mermaid
flowchart LR
    subgraph GZ[Gazebo Harmonic - sim/worlds/afla_cabin.sdf]
        BELT[bant<br/>TrackController]
        TRAY[tabla<br/>JointPositionController]
        CAM[kamera 640x480 30 fps]
        IR[IR: gpu_lidar]
        LED[white_led / uv_led<br/>ambient_leak]
    end
    subgraph MCU[afla_mcu_sim - C++]
        CORE[app/sketch/src/afla<br/>Controller - karttaki kodun aynısı]
        HAL[GzHal]
        TB[TcpBridge :5555]
    end
    subgraph APP[app/python/main.py - karttaki kodun aynısı]
        SB[SimBridge]
        GC[GzCamera + sarı filtre]
        PIPE[UV−Dark → dedektör → karar]
        WEB[panel :7000]
    end
    WM[world_manager.py<br/>besleyici · floresans · hakem]

    CORE --- HAL
    HAL -- track_cmd_vel / cmd_pos / light_config --> GZ
    IR -- /afla/ir --> HAL
    TB <-- JSON satırları --> SB
    CAM -- /afla/camera --> GC
    WM -- create / remove --> GZ
    HAL -- /afla/sim/uv --> WM
    WM -- material_color (emissive) --> GZ
    GZ -- dynamic_pose --> WM
```

| Gerçek donanım | Simülasyondaki karşılığı |
|----------------|--------------------------|
| STM32 + `sketch.ino` | `sim/mcu_sim` (aynı `Controller`, `GzHal` ile) |
| Arduino_RouterBridge | `TcpBridge` ↔ `SimBridge` (aynı yöntem adları) |
| L298N + DC motor + bant | `TrackController` yüzey hızı, 0,06 m/s |
| MG996R | Eklem konum kontrolcüsü, 350°/s dönüş hızı sınırıyla |
| E18-D80NK IR | Aşağı bakan 7×7 ışınlı `gpu_lidar`, 2 tarama debounce |
| Kapak switch / acil stop | `/afla/sim/lid_closed`, `/afla/sim/estop` konuları |
| USB kamera + sarı filtre | Gazebo kamera + `GzCamera` içinde kanal geçirgenliği |
| 365 nm LED + floresans | Mor ışık + leke görsellerinin emissive rengi (UV açıkken) |
| Kabine sızan ortam ışığı | Sürekli yanan yeşilimsi `ambient_leak` spot ışığı |

## Floresans nasıl taklit ediliyor?

Gazebo floresansı fiziksel olarak hesaplamaz. `world_manager.py`, MCU
simülatörünün yayımladığı `/afla/sim/uv` değerini dinler ve UV açıkken
enfekte incirlerdeki leke görsellerine (`afla_fluo_<güç>_<i>`) yeşilimsi-sarı
emissive renk verir (`/world/afla/material_color`, tüm eşleşen görseller).
Leke beyaz ışıkta yalnızca hafif açık renkli bir lekedir; asıl farkı UV
karesinde görülür. Bu, gerçek BGY floresansının davranışına karşılık gelir.

Gerçekçi zorluklar bilerek eklenmiştir:

- **Ortam ışığı sızıntısı:** sarı-yeşil bir sızıntı tablanın bir köşesini
  aydınlatır. Kare farkı alınmazsa floresans sanılır.
- **Şeker lekeleri:** temiz incirlerin bir kısmında beyaz ışıkta parlak,
  UV'de floresan vermeyen lekeler (renk tabanlı ayıklamanın klasik hatası).
- **Floresans gücü:** zayıf / orta / güçlü lekeler.
- **Alt yüzde leke (`--hidden`, varsayılan %10):** lekesi yalnızca alt yüzün
  ortasında olan enfekte incirler. Üstten bakan tek kamera bunları göremez.
  Bu, BGY yönteminin her aflatoksinli inciri yakalayamamasının bilinen bir
  karşılığıdır; yakalama oranı bu yüzden %100 çıkmaz. Gerçek makinede
  incirin çevrilmesi ya da ikinci bir alttan kamera ile kapatılabilir.

## Fiziksel modelden çıkan dersler

Simülasyon, kodu çalıştırmanın yanında mekanik tasarım hakkında da şunları
gösterdi:

- **Düşme yüksekliği ve tabla kenarı.** Bant ucu tabladan 2,6 cm yüksekte ve
  durdurucu duvar 3 cm iken incirler duvara eğik yaslanıp kalıyordu. Düşüş
  1,6 cm'ye, duvar 12 mm'lik alçak bir kenara indirildi.
- **Bant ek sürüşü.** IR inciri bant ucundan düşerken görür. Bant hemen
  durursa incir bant köşesinde asılı kalır. Firmware'deki `feed_overrun_ms`
  (200 ms) bu yüzden eklendi.
- **İncir şekli.** Kuru incir preslenmiş ve basıktır (≈ 35 × 13 mm) ve yalnızca
  geniş yüzü üzerinde kararlı durur. Çarpışma şekli silindir olunca incirler
  tekerlek gibi yan yatıyor, kutu olunca yan yüzünde dik durabiliyordu.
  Basık elipsoit kullanılıyor.
- **Pozlama payı.** Beyaz LED + ortam ışığı kamerayı doygunluğa
  götürmemeli; doygun pikselde ortam ışığı çıkarılamaz. Gerçek kurulumda
  pozlama, tabla beyaz ışıkta ~%60 parlaklıkta kalacak şekilde
  sabitlenmelidir.
- **Gama.** Ortam ışığı çıkarma doğrusal ışıkta yapılmalıdır (bkz.
  `docs/linux-app.md`). Kodlanmış piksellerde yapılınca ortam ışığının güçlü
  olduğu yerde "delik" kalıyordu.

## Hakem ve metrikler

`world_manager.py` her incirin gerçek durumunu bilir; AFLA uygulaması
bilmez (yalnızca pikselleri görür). İncir bir kutuda 0,8 s durağan kalınca
sonucu kaydedilir:

| Metrik | Tanım | Hedef (teklif) |
|--------|-------|----------------|
| `recall` | enfekte → şüpheli kutusu / tüm enfekte | ≥ 0,90 |
| `false_reject_rate` | temiz → şüpheli kutusu / tüm temiz | < 0,05 |
| `recall_visible_spots` | yalnızca lekesi görünen enfekteler | |
| `underside_only_caught` | alt yüzde lekeli enfekteler | |
| `sugar_figs_rejected` | şeker lekeli temiz incirlerden reddedilen | 0 |
| `throughput_figs_per_min` | dakikadaki incir sayısı | |
| `lost` | kutu dışına düşen | 0 |

Uygulama tarafındaki karar süresi ve incir başına döngü süresi panelde ve
`app_data/afla.db` içinde (`decision_ms`, `cycle_ms`) tutulur.

## Sonuçlar

`sim/evaluate.sh 60 2026` (28 Kasım 2026, klasik dedektör, YOLO modeli henüz
yok). Aynı 60 incirlik parti (18 enfekte, 42 temiz, 14'ünde şeker lekesi)
önce AFLA'nın yöntemiyle, sonra ortam ışığı çıkarılmadan ayıklandı:

| Metrik | UV − karanlık (AFLA) | Yalnızca UV karesi |
|---|---|---|
| Yakalama oranı (recall), hedef ≥ %90 | 88.9 % | 83.3 % |
| Lekesi muayenede kameraya bakan enfekteler | 100.0 % | 93.8 % |
| Lekesi kameradan görünmeyen enfekteler (alt yüz / ters düşen) | 0/2 | 0/2 |
| Tablaya ters düşen incir | 0 | 0 |
| Yanlış ret oranı, hedef < %5 | 0.0 % | 7.1 % |
| Şeker lekeli temiz incirlerden reddedilen | 0/14 | 0/14 |
| Kutu dışına düşen | 0 | 0 |
| Verim (incir/dk) | 15.7 | 15.7 |

Enfekte: 18, temiz: 42. İki koşu aynı tohumla birebir aynı incir partisini kullanır.

Uygulamanın kendi kayıtlarından: karar süresi ortalama **31 ms** (en fazla
67 ms); ilk kare isteğinden incirin kutuya düşmesine kadar ortalama
**1,14 s** (en fazla 1,25 s). İki incir arasındaki süre (≈ 3,8 s) besleme
tarafından belirleniyor: bant 0,06 m/s, incirler arası ≥ 9 cm.

Yorum:

- Lekesi muayene sırasında kameraya bakan enfekte incirlerin tamamı
  yakalandı. Kaçırılan iki enfekte incirin lekeleri yalnızca alt yüzdeydi.
  Bu bilinçli olarak eklenmiş bir sınırlama; genel yakalama oranı bu yüzden
  %88,9 ve hedefin altında. Tek kameranın gerçek sınırı bu; incir çevrilmeden
  ya da alttan ikinci bir kamera eklenmeden kapanmaz.
- Ortam ışığı çıkarılmadan, kabine sızan sarı-yeşil ışığın düştüğü
  yerdeki temiz incirler floresanslı sanıldı (yanlış ret %7,1). AFLA'nın
  yönteminde %0.
- Simülasyon fiziği koşudan koşuya küçük farklar gösteriyor (incirin
  tablaya düştüğü konum ve açı). Bir önceki koşuda, lekesi görünür olması
  gereken bir enfekte incir kaçırıldı; kaydedilen görüntüde leke
  görünmüyordu. Ters düşme ölçülerek elendi; kesin sebep belirlenemedi.
  Tek koşudaki ±1 incirlik fark bu yüzden yönteme bağlanmamalıdır.
- Bu sayılar simülasyondaki floresans emülasyonu ve klasik dedektör
  içindir. Gerçek eşikler ve YOLO modeli gerçek veriyle ayarlanmalıdır.

## Güvenlik senaryolarını denemek

Simülasyon çalışırken (`sim/run.sh --keep-running`) başka bir terminalde:

```bash
docker exec afla-sim gz topic -t /afla/sim/lid_closed -m gz.msgs.Boolean -p 'data: false'  # kapak açıldı
docker exec afla-sim gz topic -t /afla/sim/lid_closed -m gz.msgs.Boolean -p 'data: true'   # kapak kapandı
docker exec afla-sim gz topic -t /afla/sim/estop -m gz.msgs.Boolean -p 'data: true'        # acil stop
docker exec afla-sim pkill -STOP -f app/python/main.py   # Linux tarafını dondur
docker exec afla-sim pkill -CONT -f app/python/main.py   # devam ettir
```

Bu senaryolar 28 Kasım 2026'da simülasyonda denendi:

| Senaryo | Gözlenen (MCU günlüğü) |
|---|---|
| Kapak açıldı | `state=Fault fault=LidOpen`, UV / beyaz LED / bant kapandı, panelde kırmızı güvenlik şeridi |
| Kapak kapandı → Sıfırla → Başlat | `FaultCleared → Idle → Feeding`, ayıklama devam etti |
| Linux, tablada incir varken donduruldu | 2 × `FrameTimeout` → incir **zorunlu şüpheli** kutusuna, ardından 3 s sonra `HostLost` → bant durdu, `Idle` |

![Güvenlik duruşu](images/panel_fault.png)

## Ekran görüntüsü / video

```bash
docker exec afla-sim python3 /afla/sim/tools/snapshot.py --figs 3 --out /afla/sim/results/snapshots
```

Çalışan simülasyonda sonraki 3 incir için karanlık / beyaz / UV / UV−karanlık
karelerini ve genel bakış kamerasını (`/afla/sim/overview`) kaydeder.

## Bilinen sınırlamalar

- Floresans fiziksel değil, görsel bir emülasyondur; eşikler gerçek
  kamerayla yeniden ayarlanmalıdır.
- Kamera Gazebo'da gerçek zamanlı render edilir; gerçek USB kameranın
  pozlama gecikmesi `light_settle_ms` ile modellenir, birebir değildir.
- İncirler basit elipsoid + disk çarpışma geometrisidir.
