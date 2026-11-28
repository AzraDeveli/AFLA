# AFLA logosu

| Dosya | Kullanım |
|-------|----------|
| `afla-logo.svg` | Açık zemin, işaret + kelime işareti |
| `afla-logo-dark.svg` | Koyu zemin |
| `afla-mark.svg` | Yalnızca işaret: favicon, panel başlığı, profil görseli |
| `source/` | Düzenlenebilir kaynaklar (yazı, metin olarak). Yukarıdakiler, fonta bağımlı olmasın diye yazıları yola çevrilmiş hâlleridir |

İşaret: basık bir kuru incir (kısa sap, alttaki incir gözü), onu kesen mor
UV-A tarama çizgisi ve UV altında parlayan yeşilimsi-sarı floresans lekesi.
AFLA'nın yaptığı işin kendisi.

| Renk | Hex | Anlamı |
|------|-----|--------|
| Mürekkep | `#1d1b17` | Metin |
| Kâğıt | `#f3efe6` | Açık zemin |
| İncir | `#6b4423` | Ürün |
| BGY floresansı | `#b8f02a` / `#d8ff5c` | Şüpheli işareti |
| UV-A | `#6c3bd1` | Işık / tarama |

Yazı tipi: Inter Display Bold (kelime işareti), Inter Medium (alt satır).
Kaynaktan yeniden üretmek için:

```bash
inkscape source/afla-logo.svg --export-text-to-path --export-plain-svg --export-filename=afla-logo.svg
```
