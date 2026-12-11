# Bridge protokolü (MCU ↔ Linux)

UNO Q'da iki işlemci Arduino_RouterBridge (msgpack-RPC) ile konuşur.
AFLA'nın kullandığı tüm yöntemler burada. Kaynak gerçeği:
`app/sketch/src/afla/protocol.h` ve `app/python/afla/protocol.py`.
Protokol sürümü: **2** (v2: `afla_capture` görünüm alır, `ArmMoving` durumu).

## Yöntemler

### Linux → MCU (sketch `provide_safe` ile sunar)

| Yöntem | Parametreler | Açıklama |
|--------|--------------|----------|
| `afla_command` | `cmd:int` | 1 Start, 2 Stop (eldeki inciri bitir), 3 Reset |
| `afla_frame_done` | `seq:int, phase:int` | O faz için kare alındı |
| `afla_verdict` | `seq:int, verdict:int` | 1 Clean, 2 Suspicious |
| `afla_heartbeat` | – | Linux canlı (her 0,5 s) |
| `afla_status` | – → `String` | `"state,fault,seq,run,clean,susp,forced"` |

`afla_status` dışındakiler `Bridge.notify` ile gönderilir. Sebep: Python
tarafında `provide` edilen işleyicilerin içinden `Bridge.call` yapılamaz;
kare onayı ve karar zaten cevap beklemez.

### MCU → Linux (Python `Bridge.provide` ile sunar)

| Yöntem | Parametreler | Açıklama |
|--------|--------------|----------|
| `afla_capture` | `seq:int, phase:int, view:int` | Işık hazır, bir sonraki taze kareyi al. `view`: 0 üst, 1 alt (mikadan) |
| `afla_sorted` | `seq:int, verdict:int, flags:int` | İncir kutuya düştü. `flags & 1`: zorunlu ret |
| `afla_event` | `event:int, arg:int` | Bkz. olay tablosu |

## Bir incirin akışı

```mermaid
sequenceDiagram
    participant M as MCU (STM32)
    participant L as Linux (Python)
    Note over M: IR: incir tablada, bant durur, 250 ms durulma
    M->>M: tüm LED'ler kapalı, 80 ms
    M->>L: afla_capture(seq, Dark)
    L-->>M: afla_frame_done(seq, Dark)
    M->>M: beyaz LED açık, 80 ms
    M->>L: afla_capture(seq, White)
    L-->>M: afla_frame_done(seq, White)
    M->>M: UV darbesi başlar (≤300 ms)
    M->>L: afla_capture(seq, Uv)
    L-->>M: afla_frame_done(seq, Uv)
    M->>M: UV kapanır
    L->>L: UV − Dark, YOLO, karar
    L-->>M: afla_verdict(seq, Clean | Suspicious)
    opt üstten Clean
        M->>M: kol mikanın altına döner (ArmMoving)
        M->>L: afla_capture(seq, Dark / White / Uv, view=1)
        L-->>M: afla_frame_done ... afla_verdict(seq, ...)
        M->>M: kol yukarı döner
    end
    M->>M: tabla eğilir, düzelir
    M->>L: afla_sorted(seq, verdict, flags)
```

## Sayısal değerler

| Phase | | Verdict | | Fault | |
|---|---|---|---|---|---|
| 0 | Dark | 0 | None | 0 | None |
| 1 | White | 1 | Clean | 1 | LidOpen |
| 2 | Uv | 2 | Suspicious | 2 | EStop |
| | | | | 3 | TrayJam |

| State | | | |
|---|---|---|---|
| 0 Idle | 1 Feeding | 2 Settling | 3 Illuminating |
| 4 AwaitFrame | 5 AwaitVerdict | 6 Sorting | 7 Returning |
| 8 Fault | 9 ArmMoving | | |

| Event | arg |
|-------|-----|
| 1 StateChanged | yeni State |
| 2 FaultRaised | Fault |
| 3 FaultCleared | 0 |
| 4 FeedEmpty | 0 |
| 5 FrameTimeout | Phase |
| 6 VerdictTimeout | seq |
| 7 UvPulseCapped | açık kalma süresi (ms) |
| 8 HostLost | son heartbeat'ten beri ms |
| 9 StaleMessage | gelen seq |

## Sağlamlık kuralları

- Her mesaj `seq` taşır. Eski bir incire ait onay ya da karar
  (`StaleMessage`) yok sayılır, yanlış incir yanlış kutuya gidemez.
- Karar, MCU `AwaitVerdict`'e geçmeden gelirse saklanır ve kullanılır.
- Bağlantı koparsa MCU zaman aşımlarıyla güvenli tarafa geçer; Linux
  yeniden bağlanınca `afla_status` ile durumu okur.

## Simülasyonda

Gazebo MCU simülatörü aynı yöntem adlarını satır başına bir JSON nesnesi
olarak TCP üzerinden taşır (`app/python/afla/platform/sim_bridge.py`).
Python kodu iki ortamda da aynı `call / notify / provide` arayüzünü görür.
