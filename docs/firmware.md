# MCU yazılımı (STM32U585)

UNO Q'nun mikrodenetleyici tarafında çalışan gerçek zamanlı kontrol. Bant,
LED strobe sırası, tabla servosu ve güvenlik kilitleri burada; "temiz /
şüpheli" kararı Linux tarafından Bridge ile gelir.

## Dosya düzeni

```
app/sketch/
├── sketch.ino          # yalnızca bağlantı: HAL + Bridge + Controller
├── sketch.yaml         # FQBN arduino:zephyr:unoq, kütüphaneler
├── pins.h              # pin haritası (docs/hardware.md)
├── unoq_hal.{h,cpp}    # Hal / HostLink'in gerçek donanım uygulaması
├── status_matrix.cpp   # 8x13 LED matris durum göstergesi
└── src/afla/           # TAŞINABİLİR ÇEKİRDEK (Arduino bağımlılığı yok)
    ├── types.{h,cpp}   # State, Phase, Verdict, Fault, Event, Command
    ├── config.h        # tüm zamanlamalar ve açılar
    ├── hal.h           # Hal + HostLink arayüzleri
    ├── controller.*    # durum makinesi
    └── protocol.h      # Bridge RPC adları
```

`src/afla/` hem karta hem Gazebo'daki MCU simülatörüne hem de birim
testlerine aynen derlenir. Simülasyonda doğrulanan mantık karta giden
mantıkla birebir aynıdır; yalnızca `Hal` uygulaması değişir.

## Durum makinesi

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Feeding: Start
    Feeding --> Settling: IR: incir tablada (bant 200 ms daha döner)
    Feeding --> Idle: feed_timeout / Stop / Linux kayıp
    Settling --> Illuminating: settle_ms (faz = Dark)
    Illuminating --> AwaitFrame: light_settle_ms → afla_capture
    AwaitFrame --> Illuminating: frame_done (sonraki faz: White, Uv)
    AwaitFrame --> Illuminating: frame_timeout (yeniden dene)
    AwaitFrame --> Sorting: tekrar da zaman aşımı → ŞÜPHELİ
    AwaitFrame --> AwaitVerdict: Uv karesi geldi, UV hemen kapanır
    AwaitVerdict --> Sorting: afla_verdict
    AwaitVerdict --> Sorting: verdict_timeout → ŞÜPHELİ
    Sorting --> Returning: sort_hold_ms
    Returning --> Sorting: incir düşmedi (1 kez daha)
    Returning --> Feeding: afla_sorted (çalışıyorsa)
    Returning --> Idle: afla_sorted (Stop sonrası)
    Returning --> Fault: TrayJam
    Fault --> Idle: Reset (kabin güvenli)
    Fault --> Sorting: Reset, tablada incir var → ŞÜPHELİ
```

Her durumdan, kapak açılınca ya da acil stop basılınca `Fault` durumuna
geçilir (diyagramda sadeleştirmek için çizilmedi).

### Tasarım kuralları

1. **Bloklamayan döngü.** `tick()` hiçbir zaman beklemez; güvenlik girişleri
   her döngüde okunur.
2. **Güvenli tarafta hata.** Linux tarafından beklenen her şeyin zaman aşımı
   vardır. Şüphede kalınan incir şüpheli kutusuna gider (`kSortForced`).
3. **UV tavanı.** UV, durum makinesinden bağımsız olarak
   `uv_max_pulse_ms` (300 ms) sonunda her koşulda kapatılır. İki darbe
   arasında en az `uv_min_off_ms` (250 ms) karanlık kalır; yüksek güçlü 365 nm
   LED'lerin ısınıp dalga boyu kaydırmasını önler.
4. **Tek iş parçacığı.** Bridge işleyicileri `provide_safe` ile `loop()`
   iş parçacığında çalışır, bu yüzden çekirdekte kilit gerekmez. Tek istisna
   `emergencyStop()`'tur: kesme (ISR) içinden çağrılabilir, yalnızca
   çıkışları keser ve bir bayrak kaldırır.

## Zamanlama bütçesi (varsayılan `Config`)

| Adım | Süre |
|------|------|
| Bant ek sürüşü (`feed_overrun_ms`) | 200 ms |
| Durulma (`settle_ms`) | 250 ms |
| 3 faz × (ışık oturması 80 ms + kare alma ~30 ms) | ~330 ms |
| Model çıkarımı (Linux) | ~150 ms (hedef) |
| Eğme + düzelme (`sort_hold_ms + return_ms`) | 850 ms |
| **Toplam (besleme hariç)** | **~1,8 s** |

`tests/firmware` içindeki `cycle_time_under_budget` testi bu bütçeyi ölçer
(şu an ~1,8 s, hedef < 2 s).

### Neden bant ek sürüşü?

IR sensör inciri, incir bant ucundan tablaya düşerken görür. Bant o anda
durursa incir bant köşesine yaslanmış kalabilir (simülasyonda tam olarak bu
gözlendi). Bant 200 ms daha dönerek inciri tamamen tablaya iter. Arkadaki
incir en az 9 cm geride olduğundan (0,06 m/s × 0,2 s = 1,2 cm) tablaya ikinci
incir düşmez.

### Neden `light_settle_ms = 80`?

USB kamera serbest akışlı (30 fps) çalışır, donanım tetiği yoktur. LED
değiştikten sonra gelen ilk karenin pozlaması eski ışığın altında başlamış
olabilir. 2 kare süresi (66 ms) + pay beklendikten sonra `afla_capture`
gönderilir; Linux tarafı bu istekten *sonra* gelen ilk kareyi alır
(`Camera.grab_fresh`). Böylece karanlık / beyaz / UV kareleri birbirine
karışmaz. Kamera pozlaması sabitlenmelidir (otomatik pozlama karanlık kareyi
"düzeltir" ve farkı bozar).

## Güvenlik

| Durum | Tepki |
|-------|-------|
| Kapak açıldı (limit switch) | Kesme → UV, beyaz LED, bant anında kapanır; `Fault/LidOpen` kilitlenir |
| Acil stop / kablo koptu | NC kontak: açık devre = basılı. Aynı tepki, `Fault/EStop` |
| Linux karar vermedi | `verdict_timeout_ms` sonra UV kapalı, incir şüpheli kutusuna |
| Linux kare almadı | 1 tekrar, sonra incir şüpheli kutusuna |
| Linux heartbeat yok | `host_timeout_ms` (3 s) sonra bant durur, yeni incir beslenmez |
| İncir tabladan düşmedi | 1 kez daha eğilir, sonra `Fault/TrayJam` |
| Açılışta kabin açık | Doğrudan `Fault` |

`Fault` mandallıdır: kabin güvenli hale gelse bile `Reset` komutu gerekir.
Reset anında tablada incir varsa, eksik incelendiği için şüpheli kutusuna
atılır.

## Birim testleri

```bash
cmake -S tests/firmware -B build/fw && cmake --build build/fw && ./build/fw/test_controller
```

Testler mutlu yolu, zaman aşımlarını, UV tavanını ve soğuma süresini, kapak /
acil stop davranışını, Linux kaybını, tabla sıkışmasını, eski mesajları ve
döngü süresini kapsar.

## Karta yükleme

`app/` klasörü bir Arduino App Lab uygulamasıdır. App Lab'de uygulamayı açıp
çalıştırmak sketch'i MCU'ya, Python kodunu Linux tarafına yükler. Ayrıntı ve
doğrulanması gereken noktalar için bkz. [`docs/deploy-unoq.md`](deploy-unoq.md).
