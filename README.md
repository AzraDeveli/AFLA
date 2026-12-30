<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/afla-logo-dark.svg">
    <img src="docs/brand/afla-logo.svg" alt="AFLA - kuru incir ön ayıklama" width="420">
  </picture>
</p>

<p align="center">
  Kuru incirde aflatoksin şüphesi taşıyan meyveleri<br>
  UV ışık ve yapay zekâ ile otomatik ayıran, düşük maliyetli açık kaynak ünite.
</p>

---

Bugün bu iş karanlık odalarda, işçilerin UV lamba altında incirleri tek tek
elle seçmesiyle yapılıyor. AFLA aynı işi kapalı bir kabinde yapar: bant
incirleri tek tek tablaya bırakır, incir sırasıyla **karanlık**, **beyaz ışık**
ve **365 nm UV-A darbesi** altında görüntülenir. UV karesinden karanlık kare
çıkarılarak ortam ışığı temizlenir, model inciri ve parlak yeşilimsi-sarı
(BGY) floresans bölgelerini bulur. İncir üstten temiz görünürse kamera kolu
mikanın altına döner ve aynı üç kare alttan çekilir; iki görüşten biri
şüpheli derse tabla servo ile eğilerek inciri **temiz** ya da **şüpheli**
rayına bırakır. Her incirin kaydı ve fotoğrafı tutulur; sistem internetsiz
çalışır ve işçinin UV ışığa maruz kalmasını ortadan kaldırır.

> AFLA laboratuvar analizinin yerini almaz; UV altında elle yapılan ön
> ayıklamayı otomatikleştirir.

## Tanıtım videosu

[![AFLA 3D tanıtım videosu](https://img.youtube.com/vi/CEGGuroUj24/hqdefault.jpg)](https://youtu.be/CEGGuroUj24)

*[AFLA: UV Işığıyla Kuru İncir Ön Ayıklama Sistemi | 3D Tanıtım](https://youtu.be/CEGGuroUj24)*

![AFLA operatör paneli](docs/images/panel.png)

*Operatör paneli (simülasyondan): canlı son görüntü (üst/alt görüş; beyaz
ışık | UV − karanlık floresans, tespit kutularıyla), çalışma durumu, parti
sayaçları, ret oranı ve her incirin kaydı. Telefondan ya da bilgisayardan
`http://<uno-q>:7000`.*

## Nasıl çalışır

```mermaid
sequenceDiagram
    participant MCU as STM32 (gerçek zamanlı)
    participant LNX as Linux (görüntü + karar)
    Note over MCU: IR: incir tablada → bant durur
    MCU->>LNX: karanlık kare al
    MCU->>LNX: beyaz LED → beyaz kare al
    MCU->>LNX: UV darbesi (≤300 ms) → UV karesi al
    LNX->>LNX: UV − karanlık, beyaz − karanlık (doğrusal ışıkta)<br/>incir + floresans tespiti
    LNX-->>MCU: temiz / şüpheli
    opt üstten temiz
        MCU->>LNX: kol mikanın altına döner, karanlık / beyaz / UV (alttan)
        LNX-->>MCU: temiz / şüpheli
    end
    MCU->>MCU: kol yukarı, tabla eğilir, incir raya düşer
```

![Karanlık, beyaz ve UV kareleri](docs/images/capture_phases.png)

*Temiz ve enfekte iki incirin üç ışık fazı ve ortam ışığı çıkarılmış
floresans görüntüsü (Gazebo simülasyonundan, 71 × 71 × 3 mm mika tabanlı
tabla ve kameranın önündeki sarı filtre dahil). Karanlık karedeki sarımsı
leke kabine sızan ortam ışığıdır; doğrusal ışıkta yapılan UV − karanlık
farkında tamamen kaybolur. Şeker lekeleri beyaz ışıkta parlar ama floresans
vermez, enfekte incirdeki lekeler ise UV altında yeşilimsi-sarı yanar.*

Şu anki kartımızın (UNO Q) iki işlemcisi iş bölümü yapar:

| | STM32U585 (MCU) | Qualcomm QRB2210 (Linux) |
|---|---|---|
| Görev | Bant, LED strobe sırası, tabla ve kamera kolu servosu, kapak / acil stop | Kamera, ortam ışığı çıkarma, iki görüşlü tespit ve karar, kayıt, web paneli |
| Kod | [`app/sketch/`](app/sketch) | [`app/python/`](app/python), [`app/assets/`](app/assets) |
| Güvenlik | UV ≤ 300 ms, kapak açılınca her şey anında kesilir, Linux yanıt vermezse incir şüpheli rayına gider | Yalnızca karar verir; MCU'yu bekletemez |

Kritik zamanlama ve güvenlik tamamen MCU'dadır. Linux tarafı takılsa bile UV
kapanır, incir güvenli tarafa (şüpheli rayı) gider ve bant durur.

## Hızlı başlangıç

**Kart (donanım):** `app/` klasörü bir Arduino App Lab uygulamasıdır; App Lab'de açıp
çalıştırmak yeterlidir. Bkz. [docs/deploy-unoq.md](docs/deploy-unoq.md).

**Simülasyon (donanımsız):** yalnızca Docker gerekir.

```bash
git clone https://github.com/AzraDeveli/AFLA.git && cd AFLA
sim/run.sh                 # 30 incir ayıklanır, panel: http://localhost:7000
sim/run.sh --gui           # Gazebo arayüzüyle (önce hostta: xhost +local:)
sim/evaluate.sh            # ortam ışığı çıkarma açık/kapalı karşılaştırması
```

| | |
|---|---|
| ![Gazebo'da AFLA kabini](docs/images/sim_overview.png) | ![Gazebo arayüzü](docs/images/sim_gui.png) |

*Gazebo Harmonic'te güncel istasyon: bant ve sıradaki incirler, 71 × 71 × 3 mm
mika tabanlı eğilen tabla, mikanın altına dönebilen kamera kolu (G-Tek X52
webcam + UV-102 fener), temiz (yeşil) ve şüpheli (mavi) raylar. MCU simülatörü
karttaki firmware çekirdeğinin aynısını çalıştırır; Linux uygulaması karttaki
kodun aynısıdır. Ayrıntılar ve metrikler: [docs/simulation.md](docs/simulation.md).*

**Testler:**

```bash
cmake -S tests/firmware -B build/fw && cmake --build build/fw && ./build/fw/test_controller
python3 -m pytest tests/python
```

## Depo düzeni

```
app/                       Arduino App Lab uygulaması (karta giden her şey)
├── sketch/                MCU: sketch.ino, pin haritası, donanım HAL'i
│   └── src/afla/          taşınabilir çekirdek: durum makinesi + HAL arayüzü
├── python/afla/           Linux: kamera, görüntü işleme, dedektör, karar, kayıt, panel API
├── assets/index.html      internetsiz web paneli
└── models/                YOLO ONNX modeli (depoda değil, bkz. docs/model.md)
sim/                       Gazebo simülasyonu (main ile birlikte gelir)
├── worlds/afla_cabin.sdf  kabin dünyası
├── mcu_sim/               firmware çekirdeğini Gazebo'ya bağlayan MCU simülatörü
├── tools/                 incir besleyici + floresans + hakem, anlık görüntü, sentetik veri seti
└── run.sh, evaluate.sh    tek komutla Docker içinde çalıştırma ve değerlendirme
hardware/3d/               71×71×3 mm mika tabla, kamera kolu/kafası (G-Tek X52 + UV-102),
                           raylar, T3 elektronik tepsisi ve uç kapağı: OpenSCAD + STL
tests/                     firmware (C++), uygulama (pytest) ve bileşen test sketch'leri
docs/                      mimari, protokol, donanım, model, kurulum, logo
```

Temel tasarım kararı: MCU mantığı donanımdan bağımsız bir C++ çekirdekte,
Linux mantığı ince platform adaptörlerinin arkasında. Simülasyonda test edilen
kod karta yüklenen kodla birebir aynıdır; yalnızca en alttaki katman (pinler ↔
Gazebo, Bridge ↔ TCP, USB kamera ↔ Gazebo kamerası) değişir.

| Doküman | İçerik |
|---------|--------|
| [docs/firmware.md](docs/firmware.md) | Durum makinesi, zamanlama bütçesi, güvenlik |
| [docs/protocol.md](docs/protocol.md) | MCU ↔ Linux Bridge mesajları |
| [docs/linux-app.md](docs/linux-app.md) | Görüntü işleme, karar kuralı, panel API'si, ayarlar |
| [docs/hardware.md](docs/hardware.md) | Pin haritası, parçalar, besleme, UV güvenliği |
| [hardware/3d/README.md](hardware/3d/README.md) | 3D baskı parçaları, baskı ayarları, montaj |
| [docs/model.md](docs/model.md) | YOLO model biçimi ve girdisi |
| [docs/deploy-unoq.md](docs/deploy-unoq.md) | Karta kurulum ve doğrulama listesi |
| [docs/simulation.md](docs/simulation.md) | Gazebo simülasyonu, metrikler, değerlendirme |
| [docs/brand/](docs/brand) | Logo dosyaları ve renkler |

## Dallar

| Dal | Amaç |
|-----|------|
| `main` | Güncel üretim kodu, Gazebo simülasyonu, 3D baskı parçaları, sentetik veri seti ve testler |
| `simulation` | `main` ile senkron tutulan simülasyon dalı |

`simulation-synth-dataset` dalındaki Roboflow sentetik veri seti üreticisi de
`main`'e birleştirildi. Her özellik ayrı bir dalda geliştirilir ve PR ile
birleştirilir.

## Lisans

MIT, bkz. [LICENSE](LICENSE).
