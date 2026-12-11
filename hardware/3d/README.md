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
| `tray_frame.stl` | 1 | 77 × 80 × 24 | 24 cm³ | Yok | Açık gri bas: dedektör tablayı çerçevenin gri rengiyle bulur. Üst yüz yukarı. Stoper 18 mm; ray tarafındaki iki kenarda 2 mm'lik, içe doğru 20° rampalı çıkıntı (`LIP_H`, `LIP_RUN`). |
| `camera_arm.stl` | 1 | 167 × 134 × 26 | 69 cm³ | Yok | Yan yatık basılır; göbek deliği yatay. %40 dolgu, 4 duvar. |
| `camera_head.stl` | 1 | 90 × 40 × 14 | 23 cm³ | Yok | Ters basılır, LED takozları yukarı bakar. Mat siyah. |
| `arm_gear.stl` | 1 | Ø48 × 8 | 11 cm³ | Yok | 30 diş, modül 1,5. %100 dolgu. |
| `servo_gear.stl` | 1 | Ø48 × 8 | 11 cm³ | Yok | Aynı dişli; servo boynuzu yuvalı. %100 dolgu. |
| `hub_collar.stl` | 1 | Ø26 × 6 | 2 cm³ | Yok | Kolu tüpte tutan bilezik. |
| `tray_coupler.stl` | 1 | Ø25 × 14 | 3 cm³ | Yok | 8 mm mil → tabla servosu boynuzu. %100 dolgu. |
| `post_head.stl` | 1 | 94 × 72 × 134 | 82 cm³ | **Var** (tüpün altı) | Ayağı üstünde basılır. Tüp, iki servo yuvası, IR braketi oturağı. %40 dolgu. |
| `post_column.stl` | 1 | 80 × 90 × 132 | 205 cm³ | Yok | Zemine 4 × M4 ile vidalanır. %25 dolgu. |
| `ir_bracket.stl` | 1 | 142 × 84 × 44 | 18 cm³ | Yok | E18-D80NK'yı 42° eğik tutar (M18 iki somunla). |
| `rail.stl` | **2** | 86 × 214 × 21 | 80 cm³ | Yok | Aynı parça; ikincisi montajda 180° çevrilir. 220 mm tablada çapraz sığar. Temiz rayı yeşil, şüpheliyi mavi basın (kırmızı / kahverengi / gri olmasın, mikadan görünür). |
| `rail_stand.stl` | 1 | 100 × 80 × 74 | 169 cm³ | Yok | Ray sırtını taşıyan A ayak. %20 dolgu. |

Toplam ≈ 780 cm³ (≈ 1 kg PETG). Ortak ayarlar: 0,2 mm katman, 0,4 mm meme,
3 duvar, aksi yazmıyorsa %30 dolgu. Boyutlar 220 × 220 × 250 mm tablaya
(Ender 3 sınıfı) sığar.

## Satın alınacak / kesilecek

| Parça | Adet | Not |
|---|---|---|
| Mika levha 45 × 68 × 0,5 mm | 1 (+ yedek) | Tabla cebine gıdaya uygun silikonla yapıştırılır, üstü çerçeveyle aynı hizada. |
| MG996R servo | 2 | Tabla + kol. Sepette 1 tane var, **1 tane daha gerekli**. |
| 25T alüminyum disk servo boynuzu (Ø25) | 2 | Delik çemberi `HORN_PCD` (18 mm varsayıldı, kumpasla ölçün). |
| 8 mm çelik / alüminyum mil | 1 × 135 mm | Bir yüzüne set vidası için hafif düzlük açın. |
| USB kamera modülü 32 × 32 mm (M2 delikler 28 mm kare, M12 lens) | 1 | Farklı modülde `camera_head` delikleri değişir. |
| Sarı uzun dalga geçiren filtre, Ø25,4 | 1 | Lensin önündeki yuvaya yapıştırılır. |
| M3 vida + somun | ~30 | Dişliler, kafa, braket, ray. |
| M4 vida | 8 | Direk başı ↔ kolon, kolon ↔ zemin. |

## Montaj sırası

1. **Tabla:** mikayı cebe yapıştırın (gıdaya uygun silikon, ince fitil),
   24 saat kurusun. Mili göbeğe sokup üstteki M3 set vidasıyla düzlüğe sıkın.
2. **Direk:** kolonu zemine, direk başını kolona vidalayın. Tabla servosunu
   arka brakete (çıkış mili eksende, −x'e bakar), kol servosunu plakanın
   alt yuvasına takın; kulakları plakanın tabla tarafındaki yüzüne gelir.
3. **Servoları ortalayın** (takmadan önce): kartı çalıştırın, firmware
   açılışta tabla servosunu 90°'ye, kol servosunu 0°'ye götürür. Boynuzları
   bu konumda takın.
4. **Kol:** dişliyi kol flanşına 3 × M3 ile bağlayın, kolu tüpe geçirin,
   bileziği tüpün ucuna sıkın. Servo dişlisini boynuza vidalayın; iki dişli
   45 mm eksen mesafesiyle kavrar (1:1, servonun 180°'si = kolun 180°'si).
5. **Tabla mili:** mili tüpün içinden geçirin, kaplini tabla servosu
   boynuzuna takıp mile set vidasıyla sıkın. Tabla yatayken servo 90°.
6. **Kamera kafası:** kamera kartını M2 ile, LED yıldız kartlarını termal
   yapıştırıcıyla takozlara yapıştırın (beyaz +x, UV −x; ikisi de tabla
   ortasına 15,6° bakar). Kafayı bomun ucuna 2 × M3 ile bağlayın, USB
   kablosunu bomdaki delikten geçirin. Kablo kol dönerken gerilmemeli:
   göbek çevresinde gevşek bir ilmek bırakın.
7. **IR:** braketi direk başının +y oturağına vidalayın, E18-D80NK'yı iki M18
   somunla sıkın. Algılama mesafesini tablada incir yokken tetiklemeyecek,
   12 mm kalınlığındaki incirde tetikleyecek şekilde ayarlayın.
8. **Raylar:** A ayağını tablanın altına (sırt eksenden 135 mm aşağıda)
   yerleştirin, iki rayı sırtta birleştirip 4 × M3 ile ayağa vidalayın.
9. **Kontrol:** kolu elle (servo bağlı değilken) 0° → 180° çevirin: hiçbir
   yere değmemeli. Kol başı eksenden en fazla 115 mm uzaklaşır, ray sırtı
   135 mm'de.

## Bant yüksekliği

Bant bu dosyada yok. Bant üstü tabla üstünden **10 mm** yüksekte (zeminden
230 mm) olmalı ve x = −18 mm'de bitmeli (tablayla arada 1,5 mm boşluk):
incir bant ucunun ~17 mm ilerisinde, tam ortada durur. Bandın x = −50 ile
−18 mm arasındaki kısmı, altındaki taşıyıcı dahil, eksenden 80 mm'den uzağa
taşmamalı (kamera kolu çevresinden döner) ve yan korkulukları x = −45 mm'de
bitmeli (IR ışınını keser). Simülasyonda daha yüksek düşüşte
incirlerin duvara yaslandığı görüldü (`docs/simulation.md`).

## Doğrulanmadı

- Parçalar henüz basılıp birleştirilmedi; ölçüler simülasyon ve CAD
  kontrolüyle doğrulandı.
- Tablanın yan çıkıntıları ve incirin ortada durması gerçek incirle
  denenmedi (simülasyon sonuçları: `docs/simulation.md`).
- MG996R klonlarının gövde ve kulak ölçüleri farklılık gösterir. Baskıdan
  önce `SERVO_*` ve `HORN_PCD` değerlerini kumpasla ölçüp `afla.scad`'de
  güncelleyin.
- Dişli diş profili kaba bir evolventtir; dişliler sıkı geliyorsa
  `gear2d` içindeki `clearance` değerini 0,25'e çıkarın.
