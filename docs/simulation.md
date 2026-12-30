# Gazebo simülasyonu

AFLA'nın tamamını kart ve kabin olmadan çalıştırır: bant, mika tabanlı
eğilen tabla, mikanın altına dönebilen kamera kolu (kamera + beyaz ve 365 nm
LED'ler), sağ / sol raylar, IR sensör, kabin ışık sızıntısı ve floresan
incirler. Simülasyonda çalışan MCU mantığı ve Linux uygulaması,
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
sim/results/run-<tarih>/figs.csv       # her incir: gerçek durum ve indiği ray
sim/results/run-<tarih>/media/         # uygulamanın kaydettiği incir fotoğrafları
sim/results/run-<tarih>/*.log          # gazebo, mcu, app, world
sim/results/app_data/afla.db           # uygulamanın kayıtları (her koşu ayrı parti)
```

Son tamamlanmış koşudan yalnızca ilk, orta ve son tam boy kareleri (varsa alt
yüz eşleriyle) stage edip commit etmek ve push etmek için:

```bash
sim/publish-samples.sh --dry-run  # seçilecek görselleri göster, işlem yapma
sim/publish-samples.sh            # yalnızca seçilen görselleri commit et ve push et
sim/publish-samples.sh --no-push  # commit et, push etme
```

Küçük resimler, canlı görüntü, loglar ve koşudaki diğer fotoğraflar seçime
alınmaz; mevcut diğer staged değişiklikler de bu commit'e eklenmez.

![Gazebo arayüzü](images/sim_gui.png)

*`sim/run.sh --gui`: beyaz LED yanarken kabin; sağda AFLA kamerasının canlı
ham görüntüsü (filtre öncesi), yeşil çizgiler IR sensörün ışınları.*

## Mimari

```mermaid
flowchart LR
    subgraph GZ[Gazebo Harmonic - sim/worlds/afla_cabin.sdf]
        BELT[bant<br/>TrackController]
        TRAY[mika tabla<br/>JointPositionController]
        ARM[kamera kolu<br/>JointPositionController]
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
    HAL -- track_cmd_vel / tabla ve kol cmd_pos / light_config --> GZ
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
| MG996R (tabla) | Eklem konum kontrolcüsü, 350°/s dönüş hızı sınırıyla |
| MG996R (kamera kolu) | Tabla menteşesiyle eş eksenli eklem, aynı hız sınırı; 0° üst, 180° alt |
| Mika tabla | Gri çerçeve (`x = −16,5..66 mm`, `y = ±40 mm`) + saydam görsel (68 × 64 mm pencere, 71 × 71 × 3 mm mika), 18 mm stoper (`x = 60..66 mm`), ray tarafında 2 mm rampalı çıkıntı |
| Sağ / sol raylar | Çatı biçimli ayırıcı, sırtı eksenden 135 mm aşağıda |
| E18-D80NK IR | +y üstünde sabit, bant ucunun hemen ilerisine 42° eğik 7×3 ışınlı `gpu_lidar`, 2 tarama debounce |
| Kapak switch / acil stop | `/afla/sim/lid_closed`, `/afla/sim/estop` konuları |
| USB kamera + sarı filtre | Gazebo kamera + `GzCamera` içinde kanal geçirgenliği |
| 365 nm LED + floresans | Mor ışık + leke görsellerinin emissive rengi (UV açıkken) |
| Kabine sızan ortam ışığı | Sürekli yanan yeşilimsi `ambient_leak` spot ışığı |

## İncir modeli

![Simülasyondaki kuru incirler](images/sim_figs.jpg)

`sim/tools/fig_mesh.py` her incir için ayrı bir mesh ve doku üretir: basık
gövde, sap ucu, saptan ostiole uzanan kıvrımlar, kıvrım içlerinde koyulaşan
kabuk ve şeker tozu. Aynı `--seed` aynı partiyi verir. Çarpışma şekli basit
elipsoittir, yani kıvrımlar fiziği etkilemez. Floresan leke, kabuğun
yüzeyini izleyen düzensiz bir yamadır; şeker lekesi dokuya işlenir.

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
  ortasında olan enfekte incirler. Üstten bakış bunları göremez; incir
  üstten temiz görünürse kol mikanın altına döner ve aynı üç kareyi alttan
  çeker. Hakem bunları `spots_down_caught` olarak ayrıca sayar.

## İki görüşlü muayene (mika tabla + dönen kol)

1. İncir tablaya iner, kol yukarıdadır: karanlık / beyaz / UV kareleri
   (`view=0`).
2. Karar **şüpheli** ise kol hiç dönmez, tabla şüpheli raya eğilir.
3. Karar **temiz** ise kol −y tarafından mikanın altına döner (`ArmMoving`,
   700 ms), aynı üç kare alttan çekilir (`view=1`), ikinci karar verilir.
4. Kol yukarı döner, ancak ondan sonra tabla eğilir: düşen incir kola
   çarpmaz. Firmware testi bunu her durumda denetler
   (`tilts_with_arm_down == 0`).

Panel kaydında alttan verilen kararın gerekçesi `bottom:` ile başlar,
görüntüsü `*_bottom.jpg` olarak saklanır.

Simülasyonda bu tasarımdan çıkan dersler:

- **IR kolda olamaz.** E18-D80NK 45 mm uzunluğunda; kolun ucunda olunca kol
  aşağı döndüğünde raylara çarpar. Kol yalnızca −y tarafından döndüğü için
  +y üst çeyrek boştur; sensör oraya sabitlendi.
- **IR tablanın bant tarafını da görmeli.** İncirler çoğu zaman bant
  ucundaki kenarda durur. Sensör yalnızca ortayı görünce ilk incir
  algılanmadı, bant ikinci inciri de tablaya itti.
- **Kameranın uzun kenarı bant yönünde olmalı.** Aksi hâlde kenarda duran
  incirin bir kısmı kadraj dışında kalıyor ve leke kaçıyordu.
- **İncir tablanın ortasında durmalı (12 Aralık 2026).** Bant ucu tabla
  ortasından 45 mm uzaktayken incir ortadan ~3 cm geride, çerçevenin üstünde
  duruyordu. Bandın ittiği incir her zaman bant ucunun ~17 mm ilerisinde
  kalıyor; bu, tabla sürtünmesi 0,25 ya da 0,7 iken aynı. Bant ucu ortaya
  18 mm'ye getirildi, tabla bant yönünde kısaltıldı. İncir artık ortadan
  en fazla 5 mm sapıyor (`rest_x_mm_min_mean_max`). Enine sapma (±9 mm)
  incirin banda bırakıldığı yerden gelir. Mika 71 × 71 × 3 mm'ye büyüyünce
  (17 Aralık 2026) tabla yalnızca +x yönünde uzadı (`x = −16,5..66 mm`);
  bant ucu −18 mm'de, bant tarafındaki 3 mm çerçeve ve 1,5 mm boşluk aynı
  kaldı. İncir yine bant ucunun ~17 mm ilerisinde, `x ≈ −1 mm`'de (kamera
  ekseninde) durur; yeni tablanın geometrik ortası `x = 24,75 mm` olduğu
  için fig ortada değil, bant tarafına 13,5 mm uzaktadır.
- **Çerçeve bant tarafında ince (3 mm).** İlk düzende çerçeve 8 mm
  iken kenardaki incirin altı opak çerçevenin üstüne geliyordu.

## Fiziksel modelden çıkan dersler

Simülasyon, kodu çalıştırmanın yanında mekanik tasarım hakkında da şunları
gösterdi:

- **Düşme yüksekliği ve tabla kenarı.** Bant ucu tabladan 2,6 cm yüksekte ve
  durdurucu duvar 3 cm iken incirler duvara eğik yaslanıp kalıyordu. Düşüş
  1,6 cm'ye, duvar 12 mm'lik alçak bir kenara indirildi. Duvar sonradan
  18 mm yapıldı (aşağıdaki test): 1,6 cm düşüşte yaslanan incir eğimde
  yine kurtuluyor.
- **Tabla kenarı ve sürtünme (12 Aralık 2026).** Ray tarafındaki 2 mm'lik
  çıkıntı (20° rampa) incirin yuvarlanmasını önlemek içindir. İncirler
  stopere ve yan kenarlara eğik bırakılıp tabla eğildi; 40 bırakmada tablada
  takılı kalan incir sayısı:

  | Tabla sürtünmesi | Düz kenar, 12 mm, 45° | Çıkıntılı, 18 mm, 45° | Çıkıntılı, 18 mm, 55° |
  |---|---|---|---|
  | 0,25 (dünya dosyası) | 0 | 0 | – |
  | 0,5 | 0 | 0 | – |
  | 0,7 | 0 | 5 | 0 |
  | 0,85 | 0 | 12 | 0 |

  Bu yüzden tabla 55° eğilir (`tray_clean_deg` / `tray_suspect_deg` =
  35 / 145).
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
bilmez (yalnızca pikselleri görür). İncir bir rayda 0,8 s durağan kalınca
sonucu kaydedilir:

| Metrik | Tanım | Hedef (teklif) |
|--------|-------|----------------|
| `recall` | enfekte → şüpheli ray / tüm enfekte | ≥ 0,90 |
| `false_reject_rate` | temiz → şüpheli ray / tüm temiz | < 0,05 |
| `recall_spots_up` | lekesi muayenede yukarı bakan enfekteler (üstten görüş) | |
| `spots_down_caught` | lekesi mikaya bakan enfekteler (yalnızca alttan görüş) | |
| `sugar_figs_rejected` | şeker lekeli temiz incirlerden reddedilen | 0 |
| `throughput_figs_per_min` | dakikadaki incir sayısı | |
| `lost` | ray dışına düşen | 0 |

Uygulama tarafındaki karar süresi ve incir başına döngü süresi panelde ve
`app_data/afla.db` içinde (`decision_ms`, `cycle_ms`) tutulur.

## Sonuçlar

### İki görüşlü muayene (11 Aralık 2026)

`sim/run.sh --gui --figs 20 --seed 5`, klasik dedektör, UV − karanlık:

| Metrik | Sonuç |
|---|---|
| Yakalama oranı (recall) | 100 % (6/6) |
| Lekesi altta olan enfekteler (alttan görüşle) | 1/1 |
| Yanlış ret oranı | 0 % (0/14) |
| Ray dışına düşen | 0 |
| Verim (incir/dk) | 10,5 |

Verim tek kameralı düzenin 15,7 incir/dk'sından düştü: üstten temiz görünen
her incir için kol iki kez döner (2 × 0,7 s) ve üç kare daha çekilir.
20 incir küçük bir örnek; aşağıdaki 60 incirlik karşılaştırma eski
(tek kameralı) düzene aittir ve yeni düzende yeniden koşulmalıdır.

Yükseltilmiş tabla kenarları ve gerçekçi incir modeliyle aynı parti yeniden
koşuldu (12 Aralık 2026): yine 6/6 yakalama, 0/14 yanlış ret, 0 düşen,
11,1 incir/dk.

İncir ortada, tabla eğimi 55° (12 Aralık 2026),
`sim/run.sh --gui --figs 60 --seed 11 --hidden 0.4`: 18/18 yakalama (lekesi
altta olan 4/4), 0/42 yanlış ret, 0 düşen, 9,9 incir/dk.

71 × 71 × 3 mm mika ve uzun tabla ile kısa doğrulama koşusu (17 Aralık 2026,
`sim/run.sh --figs 5 --seed 42`, CPU): 5/5 ayıklama, 0 yanlış ret, 0 düşen;
incirlerin tablada kalış x'i −2,0..−0,1 mm (ortalama −1,1), y'i −7,2..5,0 mm
— kamera ekseninde ortada.

Mika tabla, kamera kafası ve kıvrımlı incir modeliyle 30 incirlik koşu
(27 Aralık 2026, `sim/run.sh --figs 30 --seed 7`, CPU): 9/9 enfekte yakalandı
(lekesi altta olan 1/1), 0/21 yanlış ret, 0 düşen, 0/1 şeker lekeli incir
reddedildi, verim 10,5 incir/dk; incirlerin tablada kalışı x −4,6..0,8 mm
(ortalama −1,5), y −7,6..8,0 mm (ortalama −0,2).

### Tek kameralı eski düzen (28 Kasım 2026)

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
67 ms); ilk kare isteğinden incirin raya düşmesine kadar ortalama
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

## Roboflow için sentetik veri seti

`sim/results/<koşu>/media` altındaki görseller uygulamanın panel kayıtlarıdır:
beyaz ve floresans karesi yan yana birleşiktir, üzerine dedektörün kutuları,
sıra numarası ve karar şeridi çizilmiştir. Bu yüzden eğitim verisi olarak
kullanılamazlar.

Eğitim verisi için `sim/tools/synth_dataset.py` kullanılır. Gazebo, Docker
veya GPU gerekmez, yalnızca Python + NumPy + OpenCV yeterlidir. Simülasyondaki
incir modeli (`fig_mesh.py`) kabin tablası üzerinde, karanlık / beyaz / 365 nm
UV ışığı altında ve sarı uzun geçiren filtrenin arkasından render edilir.
Enfekte incirlerde BGY (parlak yeşilimsi-sarı) lekeler bulunur. Kareler
çizimsizdir ve etiketler otomatik yazılır: renderer hangi pikselin incir,
hangisinin **görünen** bir BGY lekesi olduğunu bildiği için elle kutu çizmek
gerekmez.

```bash
python3 sim/tools/synth_dataset.py --figs 60 --views 8 --zip            # 480 görüntü
python3 sim/tools/synth_dataset.py --figs 5 --views 2 --preview --out /tmp/bak   # hızlı bakış
python3 sim/tools/synth_dataset.py --task detect --input uv --names incir,bgy  # kutu, ham UV karesi
```

Varsayılanlar uygulamayla aynıdır: sınıflar 0 = `fig`, 1 = `fluorescence`
(alfabetik sırada; Roboflow dışa aktarırken sınıfları alfabetik
numaralandırır), görüntüler uygulamanın model girdisiyle aynı fonksiyonlarla
(`afla.imaging.fluorescence_image` + `fused_image`) birleştirilir.

`--task segment` (varsayılan) poligon, `--task detect` kutu yazar.
Ultralytics bir *detect* modelini poligon etiketlerle de eğitir (her poligonun
kutusunu kullanır); uygulamanın ONNX okuyucusu yalnızca kutu çıktısını okur. Poligonlar
render maskesinden çıkarılır: `incir` incirin dış hattını, her `bgy` poligonu
görünen lekenin dış hattını izler. Roboflow'da Object Detection projesine
kutulu, Instance Segmentation projesine poligonlu zip yüklenir.

Çıktı (`sim/results/synth/`, Roboflow'a YOLO veri seti olarak yüklenir ve
bölmeleri korunur):

```
data.yaml                          # sınıflar: 0 fig, 1 fluorescence
train|valid|test/images/*.jpg      # synth_f0001_v1.jpg = 1. incir, 1. görüş
train|valid|test/labels/*.txt      # YOLO: sınıf cx cy w h  |  segment: sınıf x1 y1 x2 y2 ... (0..1)
manifest.csv                       # her görüntünün gerçek durumu (enfekte, güç, görüş, ...)
../synth-preview.jpg               # --preview: etiketleri çizilmiş örnekler (veri setinin dışında)
raw/                               # --raw: karanlık / beyaz / uv kareleri (PNG)
```

- **Bölme incire göredir.** Bir incirin bütün görüşleri aynı kümeye düşer,
  enfekte / temiz oranı kümeler arasında dengelenir. Roboflow'da *Rebalance*
  kullanılmamalıdır.
- **Görüşler:** her görüşte incir rastgele döner, ters yatabilir, tabla
  üzerinde kayar; `--bottom` oranında görüş mikanın altından alınır. Işık,
  pozlama, odak ve sensör gürültüsü her karede değişir.
- **Etiket kuralı rehberle aynıdır:** leke incirin kameraya bakmayan
  yüzündeyse o kareye `bgy` kutusu çizilmez. Çok küçük lekeler
  (`--min-spot-px`, varsayılan 12 piksel) etiketlenmez.
- **Zor negatifler:** temiz incirlerin bir kısmında şeker kabuğu
  (`--sugar`) vardır ve UV altında soluk parlar. Bazı karelerde tablada toz
  ve tüy de bulunur. Bunların hiçbiri `bgy` değildir.
- `--input`: `fused` (varsayılan; beyaz × 0,6 + (UV − karanlık) × 2,5,
  `AFLA_MODEL_INPUT=fused`), `fluo` (UV − karanlık), `uv` (ham UV karesi)
  veya `white`. Eğitimde hangisi kullanılırsa çalışma zamanında da o
  seçilmelidir.

Sentetik görüntüler gerçek fotoğrafların yerini tutmaz. Roboflow'da ayrı bir
batch'te (veya ayrı projede) tutulmalı, **gerçek test kümesine
karıştırılmamalı** ve sonuçlar raporlanırken sentetik veriyle elde edildiği
belirtilmelidir.

## Bilinen sınırlamalar

- Floresans fiziksel değil, görsel bir emülasyondur; eşikler gerçek
  kamerayla yeniden ayarlanmalıdır.
- Kamera Gazebo'da gerçek zamanlı render edilir; gerçek USB kameranın
  pozlama gecikmesi `light_settle_ms` ile modellenir, birebir değildir.
- İncirlerin çarpışma geometrisi basit elipsoittir; kıvrımlar yalnızca görseldir.
- Kamera kolunun çarpışma geometrisi yoktur (yalnızca görseldir); kolun
  raylara ve tablaya değmediği CAD'de ölçülerek doğrulandı
  (`hardware/3d/README.md`).
- Mika saydam bir görseldir; gerçek mikanın yansıması, çizilmesi ve tozu
  modellenmez.
