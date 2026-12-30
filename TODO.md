# AFLA — yapılacaklar

Son güncelleme: 30 Aralık 2026. Biten maddeyi işaretleyin (`[x]`), yeni bulunan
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
      bant kapanıyor mu, acil stop, Linux donunca `FrameTimeout` → şüpheli rayı,
      `HostLost` → bant duruyor mu (simülasyonda geçti, `docs/simulation.md`)

## Kamera ve ışık kalibrasyonu

- [ ] Pozlamayı sabitle: tabla beyaz ışıkta ~%60 parlaklıkta kalmalı; doygun
      pikselde ortam ışığı çıkarılamaz
- [ ] Sarı filtrenin gerçek kanal geçirgenliğini ölç, simülasyondaki değerle karşılaştır
- [ ] 365 nm LED ile floresans eşiklerini gerçek incirlerle yeniden ayarla
      (simülasyondaki floresans yalnızca görsel bir taklit)
- [ ] Kabin ışık sızıntısını ölç; UV − karanlık çıkarmasının gerçekte işe yaradığını doğrula

## 3D baskı ve mekanik

- [ ] Baskı parçalarını basıp monte et; servo boynuzu açılarını ve `electronics_tray`
      yuva boşluğunu kumpasla doğrula (`hardware/3d/README.md` sonundaki "Doğrulanmadı")
- [ ] G-Tek X52 webcam derinliği, klipsi, lens konumu ve yatay görüş açısını ölçüp
      `app/python/afla/config.py` ile simülasyondaki kamera değerlerine gir
- [ ] Fenerix UV-102 kafa çapı, düğme yeri ve pil tipini ölçüp `torch_clamp` ölçülerini doğrula
- [ ] Baskı seti paketini (`hardware/3d/stl/afla_baski_seti.zip`) ilk gerçek baskıdan
      sonra güncelle

## Model ve veri

- [ ] Gerçek veri topla: hedef en az 1000 görüntü (karanlık / beyaz / UV
      üçlüsü, `AFLA_SAVE_RAW=1` ile kaydedilir)
- [ ] Etiketleme: `fig` ve `fluorescence` sınıfları, `docs/model.md`'deki girdi
      biçimiyle (`fused` varsayılan)
- [ ] Takım arkadaşının YOLO modelini `app/models/afla_yolo.onnx` olarak entegre et
- [ ] Modeli simülasyonda ve gerçek veride klasik dedektörle karşılaştır
- [ ] Karar süresini kartın işlemcisinde (QRB2210) ölç; simülasyonda 31 ms ama YOLO ile kartta ölçülmedi
- [x] Sentetik veri seti üreticisi (`sim/tools/synth_dataset.py`, Roboflow YOLO
      segment/detect) eklendi ve `main`'e birleştirildi
- [ ] (İsteğe bağlı) gerçek kayıtları etiketleme biçimine dönüştürme, train/val ayırma

## Performans hedefleri

| Metrik | Hedef | 60 incir, eski tek kamera | 30 incir, iki görüşlü (27 Ara 2026) |
|---|---|---|---|
| Yakalama oranı (recall) | ≥ %90 | %88,9 | %100 (9/9, alttaki 1/1) |
| Yanlış ret | < %5 | %0 | %0 |
| İncir başına döngü | < 2 s | 1,14 s | — |
| Verim | ? | 15,7 incir/dk | 10,5 incir/dk |

- [x] **Yakalama oranı hedefin altında.** İki görüşlü muayene ile çözüldü:
      üstten temiz görünen incir için kamera kolu mikanın altına dönüp alttan
      üçlü çekiyor; 30 incirlik koşuda lekesi altta olan 1/1 yakalandı
- [ ] Verim hedefini teklifle karşılaştır; iki görüşlü modda her temiz incir
      için iki ek kol hareketi var; gerekirse kol hızı / bekleme süreleri ayarlanır

## Depo ve süreç

- [x] Birleşmiş özellik dallarını sil: `feat/mcu-core`, `feat/linux-app`, `feat/sim-environment`
- [x] `simulation` ve `simulation-synth-dataset` dallarını `main` ile birleştir (30 Aralık 2026)
- [x] README'ye tanıtım videosunu ekle (30 Aralık 2026)
- [ ] Her `main` birleşmesinden sonra `main` → `simulation` senkronunu koru
