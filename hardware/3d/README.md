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
hardware/3d/build.sh               # stl/ altındaki 12 parçayı yeniden üret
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
| `camera_arm.stl` | 1 | 76 × 127 × 26 | 56 cm³ | Yok | Yan yatık basılır; göbek deliği yatay. %40 dolgu, 4 duvar. Kameradan bağımsız: bom, kart başlamadan biter. |
| `camera_head.stl` | 1 | 124 × 40 × 17 | 37 cm³ | Yok | Ters basılır, LED takozları yukarı bakar. Mat siyah. 38 × 38 mm'ye kadar kamera kartı (delikler 28 veya 34 mm kare). |
| `arm_gear.stl` | 1 | Ø48 × 8 | 10 cm³ | Yok | 30 diş, modül 1,5. %100 dolgu. |
| `servo_gear.stl` | 1 | Ø48 × 8 | 11 cm³ | Yok | Aynı dişli; Ø20 servo boynuzu yuvalı, yuva yukarı bakar. %100 dolgu. |
| `hub_collar.stl` | 1 | Ø26 × 6 | 2 cm³ | Yok | Kolu tüpte tutan bilezik. |
| `tray_coupler.stl` | 1 | Ø20 × 14 | 3 cm³ | Yok | 8 mm mil → tabla servosu boynuzu. %100 dolgu. |
| `post_head.stl` | 1 | 92 × 78 × 134 | 86 cm³ | **Var** (tüp ve servo braketi altı) | Ayağı üstünde basılır. Tüp, iki servo yuvası, IR braketi oturağı. %40 dolgu. |
| `post_column.stl` | 1 | 80 × 90 × 132 | 205 cm³ | Yok | Zemine 4 × M4 ile vidalanır. %25 dolgu. |
| `ir_bracket.stl` | 1 | 142 × 84 × 44 | 18 cm³ | Yok | E18-D80NK'yı 42° eğik tutar (M18 iki somunla). |
| `rail.stl` | **2** | 86 × 214 × 21 | 75 cm³ | Yok | Aynı parça; ikincisi montajda 180° çevrilir. Siyah, yeşil veya mavi basın (kırmızı / kahverengi / gri olmasın, mikadan görünür). |
| `rail_stand.stl` | 1 | 100 × 80 × 74 | 169 cm³ | **Var** (68 mm'lik iç köprü) | Ray sırtını taşıyan A ayak. %20 dolgu. |

Toplam ≈ 770 cm³ (tam dolu ≈ 1 kg PETG: ≈ 30 g açık gri, gerisi siyah). Ortak ayarlar: 0,2 mm katman, 0,4 mm meme,
3 duvar, aksi yazmıyorsa %30 dolgu. Boyutlar 220 × 220 × 250 mm tablaya
(Ender 3 sınıfı) sığar.

## Satın alınacak / kesilecek

| Parça | Adet | Not |
|---|---|---|
| Mika levha 71 × 71 × 3 mm | 1 (+ yedek) | Tabla cebine gıdaya uygun silikonla yapıştırılır, üstü çerçeveyle aynı hizada. Cepte kenar başına 0,3 mm boşluk ve 0,3 mm yapıştırma payı var. |
| MG996R servo | 2 | Tabla + kol. Sepette 1 tane var, **1 tane daha gerekli**. Kol 180° ister; TowerPro MG996R için 0–159° verir, **dişlileri basmadan önce servonun gerçek açısını ölçün**. |
| 25T alüminyum disk servo boynuzu, Ø20 × 4,5 mm, 4 × M3 (delik çemberi 14 mm) | 2 | `HORN_*` değerleri bu standart boynuza göredir. |
| 8 mm çelik / alüminyum mil | 1 × 98 mm | İki ucuna M3 için 3,2 mm enine delik (parça yerindeyken eşleyerek delin). |
| USB kamera modülü, M12 lens, 32 × 32 veya 38 × 38 mm | 1 | Yatay görüş ≈ 63°. Kart ile kafa arasına lens yüksekliği kadar M2 takoz; kart üstü 27 mm'yi geçmemeli. |
| Sarı uzun dalga geçiren filtre, Ø25,4 | 1 | Lensin önündeki yuvaya yapıştırılır. |
| M3 vida + somun | ~30 | Kol dişlisi 4 × M3×20, kafa 2 × M3×20, kaplin 4 × M3×16 + 1 × M3×20, servo dişlisi 4 × M3×8, tabla mili M3×16, bilezik M3×8. |
| M4 vida | 8 | Direk başı ↔ kolon, kolon ↔ zemin. |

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
   bileziği tüpün ucuna sıkın. Servo dişlisini boynuza vidalayın; iki dişli
   45 mm eksen mesafesiyle kavrar (1:1, servonun 180°'si = kolun 180°'si).
5. **Tabla mili:** kaplini 4 × M3×16 ile boynuza bağlayın, boynuzun orta
   vidasını kaplinin deliğinden sıkın. Mili tüpün içinden kapline sokun, delip
   M3×20 ve somunla sabitleyin. Tabla yatayken servo 90°.
6. **Kamera kafası:** kamera kartını M2 vida ve takozlarla, UV yıldız kartını
   (Ø20) termal yapıştırıcıyla, sürücülü beyaz LED kartını (en çok 28 × 40 mm)
   termal bantla yerleştirin (beyaz +x, UV −x; ikisi de tabla ortasına 15,6°
   bakar, LED x = ±28 mm'ye gelsin). Kafayı bomun ucuna 2 × M3 ile bağlayın, USB
   kablosunu bomun üstünden götürüp kabloyla bağlayın. Kablo kol dönerken gerilmemeli:
   göbek çevresinde gevşek bir ilmek bırakın.
7. **IR:** braketi direk başının +y oturağına vidalayın, E18-D80NK'yı iki M18
   somunla sıkın. Algılama mesafesini tablada incir yokken tetiklemeyecek,
   12 mm kalınlığındaki incirde tetikleyecek şekilde ayarlayın.
8. **Raylar:** A ayağını tablanın altına (sırt eksenden 135 mm aşağıda)
   yerleştirin, iki rayı sırtta birleştirip 4 × M3 ile ayağa vidalayın.
9. **Kontrol:** kolu elle (servo bağlı değilken) 0° → 180° çevirin: hiçbir
   yere değmemeli. Kol başı eksenden en fazla 132 mm uzaklaşır (27 mm yüksek kamera
   kartıyla), ray sırtı
   135 mm'de.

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
- Mika 0,5 mm'den 3 mm PMMA'ya kalınlaştı; üst yüz aynı hizada kaldığı için
  üstten netleme ve LED açısı (15,6°) değişmedi. Alttan görüşte 3 mm PMMA
  etkin odak mesafesini ~1,2 mm uzatır; M12 lensi alttan görünüşte tablaya
  yeniden odaklayın (veya geniş alan derinliğinde kullanın).
- Servo ölçüleri TowerPro çizimindendir; klonlar birkaç onda mm oynar.
  `post_head`'i basmadan önce `SERVO_*` ve `HORN_*` değerlerini kumpasla
  doğrulayın.
- Dişli diş profili kaba bir evolventtir; dişliler sıkı geliyorsa
  `gear2d` içindeki `clearance` değerini 0,25'e çıkarın.
