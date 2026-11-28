# AFLA

Arduino UNO Q tabanlı, kuru incirde aflatoksin şüphesi taşıyan meyveleri ön
ayıklama aşamasında otomatik ayıran masaüstü ünite.

Bir bant incirleri tek tek tablaya bırakır; incir kapalı kabinde sırasıyla
karanlık, beyaz ışık ve 365 nm UV-A darbesi altında görüntülenir. UV karesinden
karanlık kare çıkarılarak ortam ışığı temizlenir, YOLO tabanlı model incir ve
parlak yeşilimsi-sarı floresans bölgelerini bulur; tabla servo ile eğilerek
inciri temiz ya da şüpheli kutusuna bırakır.

> AFLA laboratuvar analizinin yerini almaz; UV altında elle yapılan ön
> ayıklamayı otomatikleştirir.

## Dallar

| Dal | Amaç |
|-----|------|
| `main` | Karta yüklenen üretim kodu (MCU sketch + Linux uygulaması) |
| `simulation` | `main` + Gazebo simülasyonu, Docker ortamı ve test araçları |

Her özellik ayrı bir dalda geliştirilir ve PR ile birleştirilir.

## Lisans

MIT, bkz. [LICENSE](LICENSE).
