# AFLA — yapılacaklar

Son güncelleme: 28 Kasım 2026. Biten maddeyi işaretleyin (`[x]`), yeni bulunan
eksikleri ilgili başlığın altına ekleyin.

## Kart gelince doğrulanacaklar (UNO Q)

Bu kod gerçek kartla veya App Lab ile hiç derlenmedi. Ayrıntılar:
`docs/deploy-unoq.md`. Bir madde tutmazsa düzeltme yalnızca ince adaptör
katmanında yapılır (`unoq_hal.cpp`, `status_matrix.cpp`, `afla/platform`,
`afla/web/server.py`); çekirdek mantık değişmez.

- [ ] Sketch'in UNO Q çekirdeğiyle derlenmesi (`sketch.yaml` FQBN'i
      `arduino:zephyr:unoq`, kütüphane adları)
- [ ] `Bridge.provide_safe` ile `int` parametreli ve `String` dönen işleyiciler
- [ ] `Servo` kütüphanesinin Zephyr çekirdeğinde çalışması (`docs/hardware.md`, "Servo PWM")
- [ ] `Arduino_LED_Matrix` sınıf adı ve `draw()` imzası (gerekirse `-DAFLA_ENABLE_MATRIX=0`)
- [ ] D3 / D4'ün `attachInterrupt` için kesme destekli olması
- [ ] `app.yaml` brick tanım sözdizimi
- [ ] WebUI `expose_api` ile sorgu parametresi alan fonksiyonlar
- [ ] `python/requirements.txt` bağımlılıklarının App Lab konteynerine kurulması
- [ ] Güvenlik senaryolarının gerçek donanımda tekrarı: kapak açılınca UV / LED /
      bant kapanıyor mu, acil stop, Linux donunca `FrameTimeout` → şüpheli kutu,
      `HostLost` → bant duruyor mu (simülasyonda geçti, `docs/simulation.md`)

## Kamera ve ışık kalibrasyonu

- [ ] Pozlamayı sabitle: tabla beyaz ışıkta ~%60 parlaklıkta kalmalı; doygun
      pikselde ortam ışığı çıkarılamaz
- [ ] Sarı filtrenin gerçek kanal geçirgenliğini ölç, simülasyondaki değerle karşılaştır
- [ ] 365 nm LED ile floresans eşiklerini gerçek incirlerle yeniden ayarla
      (simülasyondaki floresans yalnızca görsel bir taklit)
- [ ] Kabin ışık sızıntısını ölç; UV − karanlık çıkarmasının gerçekte işe yaradığını doğrula

## Model ve veri

- [ ] Gerçek veri topla: hedef en az 1000 görüntü (karanlık / beyaz / UV
      üçlüsü, `AFLA_SAVE_RAW=1` ile kaydedilir)
- [ ] Etiketleme: `fig` ve `fluorescence` sınıfları, `docs/model.md`'deki girdi
      biçimiyle (`fused` varsayılan)
- [ ] Takım arkadaşının YOLO modelini `app/models/afla_yolo.onnx` olarak entegre et
- [ ] Modeli simülasyonda ve gerçek veride klasik dedektörle karşılaştır
- [ ] Karar süresini kartın işlemcisinde (QRB2210) ölç; simülasyonda 31 ms ama YOLO ile kartta ölçülmedi
- [ ] (İsteğe bağlı) veri seti araçları: kayıtları etiketleme biçimine dönüştürme, train/val ayırma

## Performans hedefleri

| Metrik | Hedef | Simülasyon (60 incir, klasik dedektör) |
|---|---|---|
| Yakalama oranı (recall) | ≥ %90 | %88,9 |
| Yanlış ret | < %5 | %0 |
| İncir başına döngü | < 2 s | 1,14 s |
| Verim | ? | 15,7 incir/dk |

- [ ] **Yakalama oranı hedefin altında.** Kaçan iki incirin lekesi yalnızca alt
      yüzdeydi; üstten bakan tek kamera bunu göremez. Karar gerekiyor: incir
      çevirme mekanizması mı, alttan ikinci kamera mı, yoksa sınırlamanın
      raporda belirtilmesi mi?
- [ ] Verim hedefini teklifle karşılaştır; yetmiyorsa bant hızı (0,06 m/s) ve
      incirler arası mesafe (≥ 9 cm) artırılabilir mi?

## Depo ve süreç

- [ ] Birleşmiş özellik dallarını sil: `feat/mcu-core`, `feat/linux-app`, `feat/sim-environment`
- [ ] Her `main` birleşmesinden sonra `main` → `simulation` senkron PR'ı aç
