# Donanım ve bağlantılar

## Pin haritası (`app/sketch/pins.h`)

| UNO Q pini | Bağlantı | Not |
|------------|----------|-----|
| D5 (PWM) | L298N ENA | Bant hızı |
| D7 | L298N IN1 | Bant yönü |
| D8 | L298N IN2 | Bant yönü |
| D6 (PWM) | Beyaz LED sürücü PWM girişi | 3 W, 700 mA sabit akım sürücü |
| D9 (PWM) | UV-A LED sürücü PWM girişi | 365 nm, 700 mA sabit akım sürücü |
| D10 | MG996R tabla servosu sinyal | Servo beslemesi ayrı 5–6 V hattan |
| D11 | MG996R kamera kolu servosu sinyal | Aynı 6 V hat; kol 0° üstte, 180° mikanın altında |
| D2 | E18-D80NK IR sensör çıkışı | NPN açık kollektör, `INPUT_PULLUP`, LOW = incir var |
| D3 | Kapak limit switch (C-168) | GND'ye, `INPUT_PULLUP`, LOW = kapak kapalı, kesme |
| D4 | Acil stop NC kontağı | GND'ye, `INPUT_PULLUP`, HIGH = basılı veya kablo kopuk, kesme |
| GND | Tüm modüllerin ortak toprağı | |

## Sepetteki parçaların görevleri

| Parça | Adet | Görev |
|-------|------|-------|
| 12V 40 RPM L redüktörlü DC motor | 1 | Bant tahriki |
| L298N çift motor sürücü | 1 | Bant motoru (kanal A); kanal B yedek |
| MG996R servo | 2 | Eğilen tabla + kamera kolu (ikincisi **sepete eklenmeli**) |
| MG90S servo | 1 | Yedek: hazne çıkışında tekleme kapağı (singulator) |
| 2–3 W power LED sürücü, PWM girişli (700 mA) | 2 | Beyaz ve UV LED sürücüsü |
| Sürücülü 3 W power LED kartı | 2 | Beyaz aydınlatma |
| D4184 MOSFET modülü | 3 | Alternatif LED anahtarlama / fan |
| 5 W 3,3 Ω taş direnç | 6 | Akım sınırlama / test yükü |
| Alüminyum soğutucu seti | 2 | UV LED ve sürücü soğutması |
| E18-D80NK IR sensör | 1 | Tablada incir algılama |
| TCRT5000 modül | 1 | Yedek: bant / hazne algılama |
| Mikro switch tekerlekli C-168 | 2 | Kapak limit switch (+1 yedek) |
| 16 mm acil durdurma butonu | 1 | Acil stop (NC kontak kullanın) |
| XL4015 ayarlı DC-DC | 1 | 12 V → servo için 6 V |
| 1000 µF 25 V kondansatör | 5 | Servo ve motor beslemesi dekuplaj |
| Sigorta yuvası + 2 A / 3 A cam sigorta | 3 + 5 + 5 | 12 V giriş ve LED hattı koruması |
| DC barrel jack, klemensler, pertinaks | – | Güç girişi ve sürücü kartı |

UNO Q, kamera ve USB-C PD hub sepette yok (kart yarışmadan gelecek).

## Besleme şeması (özet)

```
12 V adaptör ─ sigorta 3 A ─┬─ L298N 12 V ─ bant motoru
                            ├─ LED sürücü (beyaz) ─ 3 W LED
                            ├─ sigorta 2 A ─ LED sürücü (UV) ─ 365 nm LED + soğutucu
                            └─ XL4015 (6 V) ─ 1000 µF ─ 2 × MG996R (tabla, kol)
USB-C PD hub ─ UNO Q + USB kamera
Tüm GND'ler tek noktada birleşir.
```

## Servo PWM

`unoq_hal.cpp` varsayılan olarak Arduino `Servo` kütüphanesini kullanır
(`AFLA_SERVO_USE_LIB=1`). UNO Q Zephyr çekirdeğinde `Servo` desteği kart
gelince doğrulanmalıdır. Desteklenmiyorsa `AFLA_SERVO_USE_LIB=0` ile
`analogWrite` yoluna geçilir; bu yol yalnızca D10 / D11 PWM'i 50 Hz'de çalışıyorsa
doğrudur (gerekirse Zephyr devicetree overlay ile PWM periyodu 20 ms yapılır).

## UV-A güvenliği

- Kamera önüne sarı uzun dalga geçiren filtre: yansıyan UV/mor ışığı keser,
  floresansı geçirir.
- UV yalnızca kapalı kabinde, kapak switch'i kapalıyken ve 300 ms'yi geçmeyen
  darbelerle yanar.
- Kabin iç yüzeyi mat siyah olmalı; parlak yüzeyler UV yansıması ve sahte
  floresans üretir.

## Kontrolcü ve elektronik kutusu

İlk aşamada **T3 Gemstone O1**, ikinci aşamada **Arduino UNO Q** kullanılacak.
T3'ün 40 pinli başlığı 3,3 V'tur ve 5 V'a dayanıklı değildir: E18-D80NK'nın
5 V çıkışı BSS138 seviye dönüştürücüden geçmeli, ikinci servo (kamera kolu)
boş **pin 12 / GPIO18 / ECAP2** hattına bağlanmalıdır. Kamera doğrudan T3'ün
USB-A portuna girer; UNO Q'ya geçilince USB-C PD hub gerekir. T3 kendi
USB-C PD adaptöründen beslenir, 12 V baraya bağlanmaz.

Elektronik, karton kabinin **dışında** `hardware/3d/stl/electronics_tray.stl`
üzerinde durur. Tray T3'ün resmi korumalı kasasını (fanlı üst kapakla) alır;
sağdaki M3 ızgarasına L298N, XL4015 ve beyaz LED sürücüsü bağlanır. Karton
duvara doğrudan asılmaz: 3 mm kontrplak/MDF ara plaka kullanılır, tray arka
flanştaki 2 × M4 anahtar deliğiyle bu plakaya asılır. Kabine yalnızca tek
kablo demeti girer (motor, servo, LED, IR, switch, USB kamera); 12 V motor
kabloları USB kablosundan uzak tutulur ve bütün GND'ler tek noktada birleşir.

UV-102 fener kendi pili ve düğmesiyle kalır; UV LED sürücüsü ve D9/pin 33
bu tasarımda kullanılmaz. Fenerin otomatik flaşı istenirse kendi düğmesi
ayrı bir MOSFET/röle ile köprülenmelidir.

## Muayene istasyonu (mika tabla + dönen kamera kolu)

Tablanın tabanı saydam mikadır. Kamera ve beyaz LED, tabla menteşesiyle aynı
eksende dönen kolun ucundadır; UV-102 fener ise direk plakasına sabittir.
Önce üstten bakılır; incir üstten temiz görünürse kol mikanın altına döner
(180°), aynı karanlık / beyaz / UV üçlüsü alttan çekilir. Kol her zaman tabla
eğilmeden önce yukarı döner, düşen incir kola çarpmaz. Ayrılan incirler sağ
(temiz) ve sol (şüpheli) **raylardan** kayar.

- E18-D80NK IR sensörü kolda değil: kol yalnızca −y (şüpheli ray) tarafından
  döner, +y üst çeyrek hiç süpürülmez. Sensör orada sabit bir brakette,
  tablaya 42° eğik bakar.
- Ray sırtı eksenden 135 mm aşağıda; kol başı webcam yuvası ve plakayla en
  fazla ~133 mm'ye ulaşır.
- Yarıçap (kamera optik merkezi → eksen) ≈ 100 mm. Kamera G-Tek X52 720p USB
  webcam'in kasası sökülmeden yuvada kullanılır; yatay görüş açısı henüz
  ölçülmedi (cetvelle ölçülüp `config`/sim'e girilmeli). 120 × 35 mm kasa,
  42 mm derinliğe kadar yuva; lens merkezde varsayıldı.
- UV kaynağı Fenerix UV-102 fenerdir; 100 mm'lik gövdesi kolla birlikte
  dönmesin diye direk plakasına sabitlenir ve tabla ortasına bakar. Fener
  kendi pili/düğmesiyle çalışır; UNO Q D9 UV sürücüsü bu tasarımda kullanılmaz.
- Baskı parçaları ve montaj: `hardware/3d/README.md`.
