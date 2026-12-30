# Muayene istasyonu: 3D baskı parçaları

Mika tabanlı tabla, mikanın altına dönebilen kamera kolu ve iki ray.
Bütün parçalar tek parametrik dosyada: `afla.scad`. Ölçüler simülasyondaki
dünya ile birebir aynıdır (`sim/worlds/afla_cabin.sdf`); birinde değişen ölçü
öbüründe de değiştirilmelidir.

| Kol yukarıda (üstten bakış) | Kol aşağıda (mikanın altından) |
|---|---|
| ![](img/assembly_top.png) | ![](img/assembly_bottom.png) |

Koordinatlar: orijin tabla üst yüzeyinin ortası, tabla menteşesi ve kamera
kolu aynı eksendedir (x, bant yönü). Eksen zeminden 220 mm yüksekte. Kol
yalnızca −y (şüpheli ray) tarafından döner; +y üst çeyrek IR sensörüne kalır.

## Dosyaları üretmek / incelemek

```bash
hardware/3d/build.sh               # stl/ altındaki bütün parçaları yeniden üret
hardware/3d/build.sh rail          # tek parça
python3 hardware/3d/view.py        # döndürülebilir montaj penceresi (kol yukarıda)
python3 hardware/3d/view.py --arm 180          # kol mikanın altında
python3 hardware/3d/view.py --arm 90 --tray 45 # ara konumlar
```

Yerelde `openscad` yoksa iki betik de `openscad/openscad` Docker imajını
kullanır. `view.py` için yalnızca `numpy` ve `matplotlib` gerekir.

## Parça listesi

`stl/` altındaki her dosya baskı tablasına yatırılmış hâldedir, dilimleyicide
döndürmeye gerek yok. Önerilen malzeme **PETG** (tabla ve raylar gıdaya temas
eder; PLA kabinde ısınan UV LED'in yanında yumuşar).

| Dosya | Adet | Ölçü (mm) | Malzeme ≈ | Destek | Not |
|---|---|---|---|---|---|
| `tray_frame.stl` | 1 | 103 × 80 × 24 | 24 cm³ | Yok | **Açık gri, opak** bas: dedektör tablayı çerçevenin nötr gri rengiyle bulur. Üst yüz yukarı. 71 × 71 × 3 mm mika cebi (kenar başına 0,3 mm boşluk, 3,3 mm derinlik, üst yüz çerçeveyle aynı hizada). Stoper 18 mm; ray tarafındaki iki kenarda 2 mm'lik, içe doğru 20° rampalı çıkıntı (`LIP_H`, `LIP_RUN`). |
| `camera_arm.stl` | 1 | 60 × 127 × 26 | 51 cm³ | Yok | Yan yatık basılır; göbek deliği yatay. %40 dolgu, 4 duvar. Bom −x ucunda 120 mm'lik webcam için kısaltıldı (x = 62..110); kafa vidaları için 2 × M3 diş açma deliği. |
| `camera_head.stl` | 1 | 143 × 40 × 46 | 37 cm³ | Yok | Ters basılır (arka plaka yatağa, yuvalar yukarı). Mat siyah PETG. G-Tek X52 kasası 120 × 35 mm, 42 mm derinliğe kadar; 4 × M3 yandan sıkma vidası. Kamera arkası plakaya yaslanır, lens aşağı bakar. |
| `camera_lamp.stl` | 1 | 136 × 40 × 20 | 35 cm³ | Yok | Ters basılır (plaka yatağa, filtre halkası ve LED takozu yukarı). Mat siyah PETG. Merkezde plakayı tamamen geçen Ø22 mm lens deliği var; Ø25,4 mm sarı filtre halkaya alttan sokulup plaka omzuna dayanır. 28 × 40 mm beyaz LED kartı yuvası. `camera_head` altına 2 × M3×12 ile bağlanır. |
| `torch_clamp.stl` | 1 | 56 × 37 × 30 | 10 cm³ | Yok | Yeni: UV-102 fenerini direk plakasının önüne sabitler, tabla ortasına bakar. Ø20,3 mm gövde yuvası, M3 sıkma vidası, 2 × M3×16 ile plakaya. Mat siyah PETG. |
| `arm_gear.stl` | 1 | Ø48 × 8 | 10 cm³ | Yok | 30 diş, modül 1,5. %100 dolgu. |
| `servo_gear.stl` | 1 | Ø48 × 8 | 12 cm³ | Yok | Aynı dişli; Ø20 servo boynuzu yuvalı, yuva yukarı bakar. %100 dolgu. |
| `arm_cap.stl` | 1 | Ø36 × 12 | 9 cm³ | Yok | Kolun tüpten çıkmasını önleyen geniş uç kapağı ([kesit](img/arm_cap_section.png)). Küçük yüzü yatağa basılır. Mil ortasından geçer; 3 × M3×8 tüpe dıştan bastırır. |
| `hub_collar.stl` | (1) | Ø26 × 6 | 2 cm³ | Yok | `arm_cap` yerine kullanılabilen eski dar bilezik; ikisi birlikte takılmaz. |
| `tray_coupler.stl` | 1 | Ø20 × 14 | 3 cm³ | Yok | 8 mm mil → tabla servosu boynuzu. %100 dolgu. |
| `post_head.stl` | 1 | 92 × 78 × 134 | 86 cm³ | **Var** (tüp ve servo braketi altı) | Ayağı üstünde basılır. Tüp, iki servo yuvası, IR braketi oturağı ve fener kelepçesi için 2 × M3 diş açma deliği (x = 146, z = 13 / 21). %40 dolgu. |
| `post_column.stl` | 1 | 80 × 90 × 132 | 205 cm³ | Yok | Zemine 4 × M4 ile vidalanır. %25 dolgu. |
| `ir_bracket.stl` | 1 | 142 × 84 × 44 | 18 cm³ | Yok | E18-D80NK'yı 42° eğik tutar (M18 iki somunla). |
| `rail.stl` | **2** | 86 × 214 × 21 | 75 cm³ | Yok | Aynı parça; ikincisi montajda 180° çevrilir. Siyah, yeşil veya mavi basın (kırmızı / kahverengi / gri olmasın, mikadan görünür). |
| `rail_stand.stl` | 1 | 100 × 80 × 74 | 169 cm³ | **Var** (68 mm'lik iç köprü) | Ray sırtını taşıyan A ayak. %20 dolgu. |
| `electronics_tray.stl` | 1 | 200 × 112 × 24 | 82 cm³ | Yok | T3 Gemstone O1'in **resmi korumalı kasası** (105,4 × 85,4 × 25 mm; fanlı üst kapak 97,4 mm) için açık yuva. Sağdaki 10 mm M3 ızgarası L298N, XL4015 ve LED sürücüsünü vidalemek/zip tie ile bağlamak için. Arka flanşta 2 × M4 anahtar deliği; masaya lastik ayaklarla veya 3 mm kontrplak ara plakaya asılır. PETG, desteksiz. |

Toplam ≈ 901 cm³ (`arm_cap` ile, `hub_collar` hariç; tam dolu ≈ 1,14 kg PETG: ≈ 30 g açık gri, gerisi siyah). Ortak ayarlar: 0,2 mm katman, 0,4 mm meme,
3 duvar, aksi yazmıyorsa %30 dolgu. Boyutlar 220 × 220 × 250 mm tablaya
(Ender 3 sınıfı) sığar.

**Renkli montaj görselleri (baskı dosyası değil):** STL formatı parça başına renk
taşımaz. Renkleri görmek için `stl/afla_kamera_montaji.3mf` (kamera kafası,
lamba, fener kelepçesi + temsili webcam/fener/filtre/LED) ve
`stl/afla_istasyon_montaji.3mf` (tüm istasyon) 3MF olarak eklendi;
`stl/afla_kamera_montaji.stl` aynı kafanın tek parça renksiz birleşik STL'sidir.
Önizlemeler `img/camera_assembly_*.png` dosyalarında: `below` açık lens deliğini
ve filtre halkasını, `exploded` webcam → kafa → lamba → LED/filtre sırasını
gösterir. 3MF/STL içindeki webcam, fener, filtre ve LED temsili ölçü bloklarıdır;
basılacak parçalar tek tek STL dosyalarıdır. `img/electronics_tray.png`
T3 kasası, L298N ve XL4015 yerleşimini temsili olarak gösterir.

## Satın alınacak / kesilecek

| Parça | Adet | Not |
|---|---|---|
| Mika levha 71 × 71 × 3 mm | 1 (+ yedek) | Tabla cebine gıdaya uygun silikonla yapıştırılır, üstü çerçeveyle aynı hizada. Cepte kenar başına 0,3 mm boşluk ve 0,3 mm yapıştırma payı var. |
| MG996R servo | 2 | Tabla + kol. Sepette 1 tane var, **1 tane daha gerekli**. Kol 180° ister; TowerPro MG996R için 0–159° verir, **dişlileri basmadan önce servonun gerçek açısını ölçün**. |
| 25T alüminyum disk servo boynuzu, Ø20 × 4,5 mm, 4 × M3 (delik çemberi 14 mm) | 2 | `HORN_*` değerleri bu standart boynuza göredir. |
| 8 mm çelik / alüminyum mil | 1 × 98 mm | İki ucuna M3 için 3,2 mm enine delik (parça yerindeyken eşleyerek delin). |
| G-Tek X52 720p USB webcam | 1 | Kasa sökülmeden kullanılır; kullanıcı ölçüsü ≈ 120 × 35 mm (derinlik ve klips ölçülmedi, yuva 42 mm'ye kadar). Yatay görüş açısı henüz ölçülmedi (cetvelle ölçülüp `config`/sim'e girilmeli). |
| Fenerix UV-102 365 nm UV fener | 1 | Kullanıcı ölçüsü ≈ 100 mm uzunluk, ≈ Ø20 mm gövde; Ø20,3 mm kelepçe. Kafa çapı, düğme yeri ve pil tipi henüz ölçülmedi. |
| Sarı uzun dalga geçiren filtre, Ø25,4 | 1 | `camera_lamp` içindeki yuvaya alttan yapıştırılır. |
| Beyaz LED kartı (sürücülü, 28 × 40 mm) | 1 | `camera_lamp` takozuna termal bantla; ışık tabla ortasına bakar. UV sürücüsü/fener sürücüsü bu tasarımda kullanılmıyor. |
| M3 vida + somun | ~35 | Kol dişlisi 4 × M3×20, kafa 2 × M3×25 (üstten), kamera yan sıkma 4 × M3×8, lamba 2 × M3×12, fener kelepçesi 2 × M3×16 + 1 × M3 sıkma, kaplin 4 × M3×16 + 1 × M3×20, servo dişlisi 4 × M3×8, tabla mili M3×16, uç kapağı 3 × M3×8. |
| M4 vida | 8 | Direk başı ↔ kolon, kolon ↔ zemin. |
| T3 Gemstone O1 korumalı kasa | 1 takım | Resmi `t3-gem-o1-protective-case.zip`: `Bottom_Part.stl` + `Top_Part_Suitable_for_cooling_fan.stl`. 6 × M2.5 vida. Fanlı üst kapak ağır YOLO kullanımı için önerilir. |
| Lastik ayak | 4 | Ø10 mm, `electronics_tray` altındaki 1,5 mm derin yuvalara. |
| M4 × 16 + geniş pul | 2 | Tray'i 3 mm kontrplak ara plakaya asmak için (karton duvara doğrudan asmayın). |
| Cırt cırtlı bant | 1 | ~300 mm; T3 kasasını yuvada tutar. |
| 3 mm kontrplak / MDF ara plaka | 1 | ≈ 220 × 130 mm; karton kabinin dışına sabitlenir, tray anahtar delikleriyle buna asılır. |
| USB-C PD adaptör | 1 | T3 için kendi USB-C PD güç kaynağı; 12 V baraya bağlanmaz. |

## Montaj sırası

1. **Tabla:** mikayı cebe yapıştırın (gıdaya uygun silikon, ince fitil),
   24 saat kurusun. Mili göbeğe sokup delin, M3×16 vidayı alttan geçirip üstteki
   yuvada somunla sıkın.
2. **Direk:** kolonu zemine, direk başını kolona vidalayın. Boynuzları
   ve kaplini servolara önceden takın (3. ve 5. adım). Tabla servosunu
   arka brakete arkadan (+x) sürün, kol servosunu plakanın alt yuvasına tabla
   tarafından; kulakları plakanın tabla tarafındaki yüzüne gelir.
3. **Servoları ortalayın** (takmadan önce): kartı çalıştırın, firmware
   açılışta tabla servosunu 90°'ye, kol servosunu 0°'ye götürür. Boynuzları
   bu konumda takın.
4. **Kol:** dişliyi kol göbeğine 4 × M3×20 ile bağlayın, kolu tüpe geçirin,
   `arm_cap`'i tüpün ucuna dayanana kadar itip 3 × M3×8 ile hafifçe sıkın. Servo dişlisini boynuza vidalayın; iki dişli
   45 mm eksen mesafesiyle kavrar (1:1, servonun 180°'si = kolun 180°'si).
5. **Tabla mili:** kaplini 4 × M3×16 ile boynuza bağlayın, boynuzun orta
   vidasını kaplinin deliğinden sıkın. Mili tüpün içinden kapline sokun, delip
   M3×20 ve somunla sabitleyin. Tabla yatayken servo 90°.
6. **Kamera kafası:** sarı filtreyi `camera_lamp` halkasına alttan içeri
   itip plaka omzuna dayayın ve alt kenardan yapıştırın (plakanın merkezindeki
   Ø22 mm delik açıktır; kamera bu delikten filtreye bakar). Beyaz LED kartını
   takozun eğik yüzüne termal bantla yapıştırın ve kablolarını deliklerinden
   geçirin; beyaz LED kontrol yazılımındaki `white` karesi için gereklidir
   (`dark`/`white`/`uv` üçlü çekim). `camera_lamp`'ı `camera_head` altına
   2 × M3×12 ile vidalayın. Webcam'i kasasından sökmeden yuvaya yerleştirin
   (ön yüz ve lens aşağı, arkası plakaya yaslı); 4 × M3 yan sıkma vidasını
   webcam'e zarar vermeyecek kadar sıkın. Kafayı bomun ucuna üstten 2 × M3×25
   ile bağlayın. USB kablosunu bomun üstünden götürüp bağlayın; göbek
   çevresinde gevşek bir ilmek bırakın.
7. **UV fener:** `torch_clamp`'i direk plakasının ön yüzüne (x = 146, y = 0)
   2 × M3×16 ile vidalayın. UV-102'yi Ø20,3 mm halkaya geçirip tabla ortasına
   nişan alacak şekilde ayarlayın ve M3 sıkma vidasını sıkın. Fener kelepçeye
   sabitlendiği için 100 mm'lik gövdesi kolun 135 mm'lik dönüş zarfına girmez;
   pil kafayı sökmeden değiştirilebilir. Fenerin kendi düğmesi vardır; otomatik
   PWM ile açılıp kapanması isteniyorsa düğme ayrı bir MOSFET/röle ile
   köprülenmelidir.
8. **IR:** braketi direk başının +y oturağına vidalayın, E18-D80NK'yı iki M18
   somunla sıkın. Algılama mesafesini tablada incir yokken tetiklemeyecek,
   12 mm kalınlığındaki incirde tetikleyecek şekilde ayarlayın.
9. **Raylar:** A ayağını tablanın altına (sırt eksenden 135 mm aşağıda)
   yerleştirin, iki rayı sırtta birleştirip 4 × M3 ile ayağa vidalayın.
10. **Kontrol:** kolu elle (servo bağlı değilken) 0° → 180° çevirin: hiçbir
   yere değmemeli. Kol başı eksenden en fazla ~133 mm uzaklaşır (kafa plakası
   ve M3 vidalarıyla), ray sırtı 135 mm'de.
11. **Elektronik (T3 Gemstone O1):** resmi korumalı kasayı 6 × M2.5 ile
   kapatın, `electronics_tray` yuvasına koyun ve cırt bantla sabitleyin.
   L298N, XL4015 ve beyaz LED sürücüsünü sağdaki M3 ızgarasına vidalayın
   veya zip tie ile bağlayın. Tray'i karton kabinin **dışına** alın: masaya
   lastik ayaklarla koyun ya da 3 mm kontrplak ara plakaya 2 × M4 ile asın.
   Kameranın USB kablosunu ve sinyal demetini karton duvardaki tek bir
   delikten/rekordan geçirin; 12 V motor kablolarını USB kablosundan uzak
   tutun. T3'ün kendi USB-C PD adaptörünü kullanın; 12 V baraya bağlamayın.
   UV-102 fener kendi pili/düğmesiyle kalır; UV sürücü hattı boş bırakılır.
   T3'te ikinci servo (kamera kolu) için boş **pin 12 / GPIO18 / ECAP2**
   kullanılır; IR sensörü BSS138 seviye dönüştürücüden geçer.

## Bant yüksekliği

Bant ve bant motoru yatağı bu dosyada yok (motor: redüktör 46 × 32 mm, 6 mm D mil,
14 mm uzun; 40 dev/dk ile 0,06 m/s için tahrik silindiri Ø28,6 mm). Bant üstü tabla üstünden **10 mm** yüksekte (zeminden
230 mm) olmalı ve x = −18 mm'de bitmeli (tablayla arada 1,5 mm boşluk):
incir bant ucunun ~17 mm ilerisinde, x ≈ −1 mm'de (kamera ekseninde) durur.
Yeni 71 mm mika ve 82,5 mm tabla yalnızca +x yönünde büyüdüğü için
(cepler x = −15..56 mm, tabla x = −16,5..66 mm) bu nokta tablanın geometrik
ortası değildir: fig, mikadaki açık pencerenin bant kenarına ~13,5 mm,
stoper kenarına ~55 mm uzaktadır. Tabla −x'e uzatılamaz (bant taşıyıcısıyla
çakışır); bant ucu değişmeden fig kamera ekseninde ortada kalır. Bandın x = −50 ile
−18 mm arasındaki kısmı, altındaki taşıyıcı dahil, eksenden 80 mm'den uzağa
taşmamalı (kamera kolu çevresinden döner) ve yan korkulukları x = −45 mm'de
bitmeli (IR ışınını keser). Simülasyonda daha yüksek düşüşte
incirlerin duvara yaslandığı görüldü (`docs/simulation.md`).

## Doğrulanmadı

- Parçalar henüz basılıp birleştirilmedi; ölçüler simülasyon ve CAD
  kontrolüyle doğrulandı.
- Tablanın yan çıkıntıları ve incirin ortada durması gerçek incirle
  denenmedi (simülasyon sonuçları: `docs/simulation.md`).
- Kamera ve fener ölçüleri kullanıcının kumpassız verdiği yaklaşık değerlerdir
  (webcam 120 × 35 mm, fener ≈ 100 mm × Ø20 mm). Webcam derinliği, klipsi,
  lensin kasa içindeki konumu ve fenerin kafa çapı/düğme yeri henüz
  ölçülmedi; yuva ve kelepçe ilk baskıdan sonra bu ölçülere göre
  ayarlanmalıdır. Webcam yuvaya 42 mm'den derin girmemeli, lens merkezde
  varsayıldı.
- G-Tek X52'nin yatay görüş açısı henüz ölçülmedi; cetvelle ölçülüp
  `app/python/afla/config.py` ve simülasyondaki kamera değerlerine
  girilmelidir.
- UV-102 feneri sabit direk kelepçesine takılır; kolu dönerken 100 mm'lik
  gövdesi 135 mm zarfına girmez. Fener kendi pili ve düğmesiyle çalışır,
  UNO Q PWM'iyle doğrudan sürülmez; otomatik UV flaşı için ayrı anahtarlama
  gerekir.
- Mika 0,5 mm'den 3 mm PMMA'ya kalınlaştı; üst yüz aynı hizada kaldığı için
  üstten netleme değişmedi. Alttan görüşte 3 mm PMMA etkin odak mesafesini
  ~1,2 mm uzatır; webcam lensi alttan görünüşte tablaya yeniden odaklanmalı
  veya geniş alan derinliğinde kullanılmalıdır.
- Servo ölçüleri TowerPro çizimindendir; klonlar birkaç onda mm oynar.
  `post_head`'i basmadan önce `SERVO_*` ve `HORN_*` değerlerini kumpasla
  doğrulayın.
- Dişli diş profili kaba bir evolventtir; dişliler sıkı geliyorsa
  `gear2d` içindeki `clearance` değerini 0,25'e çıkarın.
- `electronics_tray` T3'ün resmi korumalı kasasının STL ölçülerine göre
  çizildi (alt parça 105,4 × 85,4 × 23 mm, fanlı üst kapakla 25 mm yükseklik).
  Kasa varyantı veya baskı toleransı değişirse 1 mm'lik yan boşluk yetmeyebilir;
  ilk baskıdan sonra kumpasla doğrulayın. L298N/XL4015 delik desenleri
  modellenmedi; sağdaki 10 mm M3 ızgarası farklı kartları bağlamak için
  bilerek genel bırakıldı. Karton duvara doğrudan asmak denenmedi; 3 mm
  kontrplak ara plaka kullanın.
