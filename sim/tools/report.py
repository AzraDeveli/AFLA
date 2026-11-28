#!/usr/bin/env python3
"""Format two summary.json files (subtraction on / off) as a Markdown table."""
import json
import sys


def pct(v):
    return "–" if v is None else f"{v * 100:.1f} %"


def main() -> None:
    on, off = (json.load(open(p)) for p in sys.argv[1:3])
    rows = [
        ("Yakalama oranı (recall), hedef ≥ %90", pct(on["recall"]), pct(off["recall"])),
        ("Lekesi muayenede kameraya bakan enfekteler", pct(on.get("recall_spots_seen")), pct(off.get("recall_spots_seen"))),
        ("Lekesi kameradan görünmeyen enfekteler (alt yüz / ters düşen)", on.get("spots_not_facing_camera_caught", "–"), off.get("spots_not_facing_camera_caught", "–")),
        ("Tablaya ters düşen incir", on.get("figs_upside_down", "–"), off.get("figs_upside_down", "–")),
        ("Yanlış ret oranı, hedef < %5", pct(on["false_reject_rate"]), pct(off["false_reject_rate"])),
        ("Şeker lekeli temiz incirlerden reddedilen", on["sugar_figs_rejected"], off["sugar_figs_rejected"]),
        ("Kutu dışına düşen", on["lost"], off["lost"]),
        ("Verim (incir/dk)", on["throughput_figs_per_min"], off["throughput_figs_per_min"]),
    ]
    print(f"### Değerlendirme: {on['figs_sorted']} incir, tohum {on['seed']}\n")
    print("| Metrik | UV − karanlık (AFLA) | Yalnızca UV karesi |")
    print("|---|---|---|")
    for name, a, b in rows:
        print(f"| {name} | {a} | {b} |")
    print()
    print(f"Enfekte: {on['infected_caught'] + on['infected_missed']}, "
          f"temiz: {on['clean_rejected'] + on['clean_passed']}. "
          "İki koşu aynı tohumla birebir aynı incir partisini kullanır.")


if __name__ == "__main__":
    main()
