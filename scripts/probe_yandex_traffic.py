"""Yandex — مزوّد لم نفحصه: بلاطات حركة حية للجزائر؟

**السبب:** yandex.com/maps/20828/algiers/traffic/ يعلن صراحة
«Real-time traffic in Algiers on Yandex Maps». أي أن Yandex يملك telemetry
من سائقين في الجزائر — وهذا بالضبط ما افتقدناه عند Mapbox/TomTom.

**ما نقيسه:**
1. بلاطات traffic الرسمية: `traffic.tiles` / `maps-tiles` — هل تعيد ألوان؟
2. هل تتغيّر بين نداءين (حيّة)؟
3. هل توجد أحداث (incidents) عبر proxy منصف؟
4. شروط الاستخدام/التسعير — هل يُسمح بالعرض على خريطة غير Yandex؟

ملاحظة: نفحص تقنياً أولاً. القانون يُفحص بعد أن نعرف إن كان هناك ما يُفحص.
"""

from __future__ import annotations

import hashlib
import io
import sys
import time
from math import asinh, floor, pi, radians, tan

import httpx

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

SPOTS = [
    ("الجزائر وسط", 36.7538, 3.0588),
    ("خميس مليانة", 36.2636, 2.2217),
    ("موسكو (مرجع)", 55.7558, 37.6173),
]

# أنماط بلاطات Yandex المعروفة للمرور
URLS = [
    (
        "traffic.tiles",
        "https://traffic.tiles.yandex.net/tt/{z}/{x}/{y}?lang=ru&l=traffic",
    ),
    (
        "traffic-tiles-v2",
        "https://traffic-tiles.yandex.net/tt/{z}/{x}/{y}?l=traffic",
    ),
    (
        "maps-tiles-traffic",
        "https://tile.maps.yandex.net/tiles?l=traffic&x={x}&y={y}&z={z}",
    ),
]


def xy(lon: float, lat: float, z: int) -> tuple[int, int]:
    n = 2**z
    return (
        floor((lon + 180) / 360 * n),
        floor((1 - asinh(tan(radians(lat))) / pi) / 2 * n),
    )


def probe(url_tpl: str, z: int, x: int, y: int) -> tuple[int, bytes, str]:
    url = url_tpl.format(z=z, x=x, y=y)
    try:
        r = httpx.get(
            url,
            timeout=25,
            headers={"User-Agent": "Mozilla/5.0 (compatible; zahma-probe/1.0)"},
        )
        return (r.status_code, r.content, r.headers.get("content-type", ""))
    except Exception as e:  # noqa: BLE001
        return (0, b"", f"{type(e).__name__}: {str(e)[:50]}")


def main() -> int:
    print("=" * 90)
    print("١. بلاطات المرور — أي نمط يعمل؟")
    print("=" * 90)
    found: list[tuple[str, str, int, int]] = []
    for label, lat, lon in SPOTS:
        x, y = xy(lon, lat, 12)
        print(f"\n  {label} z12/{x}/{y}")
        for name, tpl in URLS:
            code, raw, ctype = probe(tpl, 12, x, y)
            h = hashlib.md5(raw).hexdigest()[:8]
            print(
                f"    {name:20s} HTTP {code:3d}  {len(raw):7d} بايت  "
                f"{ctype[:24]:24s} md5={h}"
            )
            if code == 200 and len(raw) > 200:
                found.append((name, label, x, y))

    print()
    print("=" * 90)
    print("٢. هل تتغيّر البلاطة خلال 90 ثانية؟")
    print("=" * 90)
    for name, label, x, y in found[:3]:
        tpl = next(t for n, t in URLS if n == name)
        _, r1, _ = probe(tpl, 12, x, y)
        time.sleep(90)
        _, r2, _ = probe(tpl, 12, x, y)
        same = hashlib.md5(r1).digest() == hashlib.md5(r2).digest()
        print(
            f"  {name}/{label:16s} "
            f"{'متطابقة' if same else 'تغيّرت ⇒ حيّة!'}"
        )

    print()
    print("=" * 90)
    print("٣. صفحة المرور الرسمية — هل فعلاً تعرض الجزائر؟")
    print("=" * 90)
    try:
        r = httpx.get(
            "https://yandex.com/maps/20828/algiers/traffic/",
            timeout=30,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        t = r.text.lower()
        print(f"  HTTP {r.status_code} — {len(t)} حرف")
        for needle in ("traffic", "algiers", "затор", "пробк"):
            print(f"    '{needle}': {t.count(needle)}")
    except Exception as e:  # noqa: BLE001
        print(f"  ERR {type(e).__name__}: {str(e)[:70]}")

    print()
    print("=" * 90)
    print("٤. الخلاصة التقنية")
    print("=" * 90)
    print("  إن وُجدت بلاطات حيّة للجزائر ⇒ لدينا أول مصدر بث حقيقي.")
    print("  يبقى فحص ToS: هل يُسمح بالعرض على خريطة غير Yandex؟")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
