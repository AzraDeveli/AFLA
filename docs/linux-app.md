# Linux uygulaması (Python)

UNO Q'nun Linux tarafında çalışan kısım: kamera, ortam ışığı çıkarma,
nesne tespiti, karar, kayıt ve web paneli. Aynı kod simülasyonda da
çalışır; yalnızca platform adaptörleri değişir.

## Modüller

```
app/python/
├── main.py                 # giriş noktası: bileşenleri kurar ve bağlar
└── afla/
    ├── config.py           # Config dataclass, AFLA_* ortam değişkenleri / YAML
    ├── protocol.py         # Bridge yöntem adları ve enum'lar (sketch ile ortak)
    ├── platform/           # get_bridge(): arduino Bridge  |  SimBridge (TCP)
    ├── camera/             # UsbCamera (V4L2)  |  GzCamera (gz-transport)
    ├── imaging.py          # CaptureSet, UV − Dark, model girdisi, çizim
    ├── detection/          # YoloOnnxDetector  |  ClassicalDetector (yedek)
    ├── decision.py         # kutu içinde floresans → şüpheli
    ├── sorter.py           # bir incirin Linux tarafı akışı
    ├── storage.py          # SQLite: partiler, incir kayıtları, CSV
    └── web/                # panel API'si + WebUI brick / stdlib sunucu
```

```mermaid
flowchart LR
    MCU((MCU)) -- afla_capture --> S[Sorter]
    S -- grab_fresh --> C[Camera]
    S -- afla_frame_done --> MCU
    S -- 3 kare --> I[imaging<br/>UV − Dark]
    I --> D[Detector<br/>YOLO / klasik]
    D --> K[decide]
    K -- afla_verdict --> MCU
    MCU -- afla_sorted --> S
    S --> DB[(RecordStore)]
    S --> M[assets/media<br/>fotoğraflar]
    DB --> W[Web paneli]
    M --> W
```

## İş parçacıkları

Bridge'in `provide` işleyicileri tek ve özel bir iş parçacığında sırayla
çalışır ve içlerinden `Bridge.call` yapılamaz. Bu yüzden işleyiciler yalnızca
işi kuyruğa koyar. Kamera ve model işini bir worker yapar, cevapları
`notify` ile gönderir. Heartbeat ayrı bir iş parçacığındadır. `afla_status`
(tek `call`) yalnızca web/ana iş parçacığından çağrılır.

## Karar kuralı

1. `UV − Dark` (ve incir tespiti için `White − Dark`): ortam ışığı ve kabin
   sızıntısı çıkar, geriye floresans kalır. Fark, kameranın sRGB gama
   kodlaması çözülerek **doğrusal ışıkta** alınır; ışık doğrusal toplanır,
   piksel değerleri toplanmaz.
2. Dedektör `fig` ve `fluorescence` kutuları döndürür. Tablada her seferinde
   tek incir olduğundan, ve kamera tablanın üstüne ortalandığından, yalnızca
   görüntü merkezine en yakın incir değerlendirilir. Kenarda görünen,
   kutulara önceden düşmüş incirler hesaba katılmaz.
3. Bir floresans kutusunun en az %50'si (`fluo_inside_ratio`) bir incir
   kutusunun içindeyse incir **şüpheli**.
4. IR sensör incir gördüğü halde model incir bulamazsa incir **şüpheli**
   (`reject_if_no_fig`). Kaçırılan tespit asla "temiz"e dönüşmez.

## Yapılandırma

Tüm alanlar `afla/config.py` içinde. Ortam değişkeniyle değiştirilir:

| Değişken | Varsayılan | Açıklama |
|----------|------------|----------|
| `AFLA_PLATFORM` | `auto` | `unoq`, `sim` |
| `AFLA_DETECTOR` | `auto` | `yolo` (model varsa), `classical` |
| `AFLA_MODEL_PATH` | `app/models/afla_yolo.onnx` | |
| `AFLA_MODEL_INPUT` | `fused` | `fused`, `white`, `uv` |
| `AFLA_AMBIENT_SUBTRACTION` | `true` | Karşılaştırma deneyi için kapatılabilir |
| `AFLA_USB_EXPOSURE` | `-1` | Gerçek kamerada sabit pozlama verin |
| `AFLA_WEB_PORT` | `7000` | |
| `AFLA_MEDIA_DIR` | `app/assets/media` | İncir fotoğrafları (panelde `/media/...`) |
| `AFLA_BATCH_NAME` | – | Verilirse açılışta bu adla yeni parti açılır |
| `AFLA_SAVE_RAW` | `false` | Her incirin ham karanlık / beyaz / UV karelerini `media/raw/` altına PNG kaydeder (eğitim verisi, çevrimdışı ayar) |
| `AFLA_CONFIG` | – | Bu alanları içeren YAML dosyası |

## Web paneli

`http://<adres>:7000`. Canlı son görüntü (üst/alt görüş; beyaz | floresans, kutularla),
durum hattı, sayaçlar, ret oranı, ortalama döngü süresi, olay günlüğü,
her incirin fotoğrafı, parti açma ve CSV indirme. İnternetsiz çalışır
(harici font / kütüphane yok).

| Uç nokta | |
|---|---|
| `GET /api/status` | MCU durumu, parti özeti, olaylar |
| `GET /api/figs?limit=N` | Son kayıtlar |
| `GET /api/batches` | Partiler |
| `GET /api/batch.csv?id=N` | CSV rapor |
| `POST /api/command?cmd=start\|stop\|reset` | |
| `POST /api/batch?name=X` | Yeni parti |

## Testler

```bash
python3 -m pytest tests/python
```

Sentetik görüntülerle dedektör ve karar, ortam ışığı çıkarmanın sarı
sızıntıyı temizlediği, şeker lekesinin floresans sayılmadığı, kayıt / CSV,
SimBridge gidiş-dönüş ve uçtan uca Sorter akışı test edilir.
