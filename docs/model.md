# Model

## Sınıflar ve girdi

| id | sınıf | anlamı |
|----|-------|--------|
| 0 | `fig` | incirin tamamı |
| 1 | `fluorescence` | parlak yeşilimsi-sarı (BGY) floresans bölgesi |

Model girdisi `AFLA_MODEL_INPUT` ile seçilir:

- `fused` (varsayılan): beyaz ışık karesi × 0,6 + (UV − Dark) × 2,5.
  Tek 3 kanallı görüntüde hem incir şekli hem floresans görünür, böylece tek
  bir YOLO modeli iki sınıfı birden öğrenir.
- `white`: yalnızca beyaz ışık (yalnızca incir bulmak için).
- `uv`: yalnızca UV − Dark.

Etiketleme hangi girdiyle yapılırsa çalışma zamanında da o seçilmelidir.

## Biçim

`app/models/afla_yolo.onnx`, kare girdi (`AFLA_MODEL_SIZE`, varsayılan 320),
OpenCV DNN ile çalışır. Desteklenen çıktı düzenleri:

- YOLOv8 / v11: `(1, 4 + 2, N)`
- YOLOv5: `(1, N, 5 + 2)`

Ultralytics ile dışa aktarma:

```bash
yolo export model=best.pt format=onnx imgsz=320 opset=12 simplify=True
```

Edge Impulse ile eğitilen model için Linux (UNO Q) dağıtım çıktısı
kullanılacaksa `afla/detection/` altına aynı `Detector` arayüzünü uygulayan
yeni bir sınıf eklemek yeterlidir; `decide()` ve geri kalan akış değişmez.

## Model yokken

Model dosyası yoksa `ClassicalDetector` devreye girer: beyaz karede
kahverengi bloblar = incir, UV − Dark karesinde parlak yeşil-sarı pikseller =
floresans. Simülasyonda ilk çalıştırmalar ve modelle karşılaştırma için
temel çizgidir.

## Veri seti

Simülasyon, her incir için üç kareyi ve doğru etiketleri (hangi incirin
floresan olduğu) kaydedebilir; gerçek veri toplanana kadar boru hattını uçtan
uca denemek için kullanılır (bkz. `docs/simulation.md`, simulation dalı).
Gerçek model için en az 1000 görüntülük gerçek veri hedeflenir.
