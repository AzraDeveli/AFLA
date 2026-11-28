# UNO Q'ya kurulum

`app/` klasörü tek başına bir Arduino App Lab uygulamasıdır:

```
app/
├── app.yaml        # uygulama tanımı ve brick'ler
├── sketch/         # MCU (STM32U585) tarafı
├── python/         # Linux (Qualcomm QRB2210) tarafı, giriş: main.py
└── assets/         # web paneli (WebUI brick'i bu klasörü sunar)
```

## Adımlar

1. UNO Q'yu App Lab'e bağlayın (USB-C veya ağ).
2. `app/` klasörünü App Lab'de yeni uygulama olarak açın / kopyalayın.
3. USB kamerayı PD destekli USB-C hub üzerinden bağlayın.
4. Model dosyasını `app/models/afla_yolo.onnx` olarak koyun (yoksa klasik
   renk eşiği dedektörü devreye girer, bkz. `docs/model.md`).
5. Çalıştırın. Panel: `http://<uno-q-adresi>:7000`.

## Kart gelince doğrulanacaklar

Aşağıdakiler bu depo hazırlanırken gerçek kartla veya App Lab ile
derlenemedi. Kaynak olarak Arduino'nun `app-bricks-py` ve
`Arduino_RouterBridge` depoları kullanıldı. İlk açılışta tek tek kontrol
edin:

- [ ] `sketch.yaml` FQBN'i (`arduino:zephyr:unoq`) ve kütüphane adları
- [ ] `Bridge.provide_safe` ile `int` parametreli ve `String` dönen
      işleyicilerin derlenmesi
- [ ] `Servo` kütüphanesinin Zephyr çekirdeğinde çalışması (bkz.
      `docs/hardware.md`, "Servo PWM")
- [ ] `Arduino_LED_Matrix` sınıf adı ve `draw()` imzası (gerekirse
      `-DAFLA_ENABLE_MATRIX=0` ile kapatın)
- [ ] `attachInterrupt` için D3 / D4'ün kesme destekli olması
- [ ] `app.yaml` içindeki brick tanım sözdizimi
- [ ] WebUI `expose_api` ile sorgu parametresi alan fonksiyonlar
- [ ] Python bağımlılıkları (`python/requirements.txt`) App Lab
      konteynerine kuruluyor mu

Herhangi biri tutmazsa düzeltme yalnızca ilgili ince adaptör katmanında
yapılır (`unoq_hal.cpp`, `status_matrix.cpp`, `afla/platform`,
`afla/web/server.py`); çekirdek mantık değişmez.
