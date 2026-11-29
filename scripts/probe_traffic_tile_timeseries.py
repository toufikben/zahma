"""هل بلاطات Mapbox Traffic تعطي حالة حقيقية أم جدولاً؟

**المقاس السابق:** البلاطة تغطي الجزائر (19 مقطعاً، congestion heavy/moderate/low)
وخميس مليانة (13 مقطعاً). لكن نداءان بفاصل 90 ثانية متطابقان — وهذا متوقع
لأن التحديث كل ~8 دقائق، لا كل ثانية.

**الاختبار الحاسم الآن:**
1. نداءات كل 10 دقائق لمدة ~30 دقيقة ⇒ هل تتغيّر أصناف congestion؟
2. مقارنة نفس البلاطة بـDirections `depart_at` → إن اختلفت، فالبلاطة
   مستقلة عن الجدول = حالة حقيقية.
3. مقارنة بلاطة الجزائر ببلاطة باريس عبر نفس الفترة — باريس مرجع حي.
4. فحص حقول البلاطة كاملة (قد يوجد `speed` باسم آخر).
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import time
from collections import Counter
from math import asinh, floor, pi, radians, tan

import httpx
import mapbox_vector_tile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

TILESET = "mapbox.mapbox-traffic-v1"
BASE = "https://api.mapbox.com/v4"


def lonlat_to_tile(lon: float, lat: float, z: int) -> tuple[int, int]:
    n = 2**z
    x = floor((lon + 180.0) / 360.0 * n)
    y = floor((1.0 - asinh(tan(radians(lat))) / pi) / 2.0 * n)
    return x, y


def fetch(token: str, z: int, x: int, y: int) -> list[dict]:
    r = httpx.get(
        f"{BASE}/{TILESET}/{z}/{x}/{y}.vector.pbf",
        params={"access_token": token},
        timeout=40,
    )
    if r.status_code != 200:
        return []
    try:
        d = mapbox_vector_tile.decode(r.content)
    except Exception:  # noqa: BLE001
        return []
    out = []
    for layer in d.values():
        for f in layer.get("features", []):
            p = f.get("properties", {})
            out.append(p)
    return out


def snapshot(feats: list[dict]) -> tuple[str, dict]:
    c = Counter(f.get("congestion", "?") for f in feats)
    # بصمة حتمية: كل الخصائص مرتبة
    sig = hashlib.md5(
        json.dumps(
            [dict(sorted(f.items())) for f in feats], ensure_ascii=False
        ).encode()
    ).hexdigest()[:10]
    return sig, dict(c)


def main() -> int:
    from zahma.config import get_settings

    token = get_settings().mapbox_token
    # الجزائر وسط z12 وباريس z12 وخميس مليانة z12
    spots = [
        ("الجزائر", 36.7538, 3.0588),
        ("باريس", 48.8566, 2.3522),
        ("خميس مليانة", 36.2636, 2.2217),
    ]
    coords = {}
    for label, lat, lon in spots:
        x, y = lonlat_to_tile(lon, lat, 12)
        coords[label] = (x, y)

    print("=" * 88)
    print("١. محتوى كامل لحقل واحد من بلاطة الجزائر")
    print("=" * 88)
    feats = fetch(token, 12, *coords["الجزائر"])
    if feats:
        print(json.dumps(feats[0], ensure_ascii=False, indent=2)[:900])
        keys = sorted({k for f in feats for k in f})
        print(f"\n  كل الحقول: {keys}")

    print()
    print("=" * 88)
    print("٢. أربع لقطات بفاصل 10 دقائق — هل تتغيّر؟")
    print("=" * 88)
    history = {label: [] for label, _, _ in spots}
    for n in range(4):
        if n:
            time.sleep(600)
        stamp = time.strftime("%H:%M:%S")
        for label, _, _ in spots:
            sig, cong = snapshot(fetch(token, 12, *coords[label]))
            history[label].append(sig)
            print(f"  {stamp} {label:14s} {sig}  {cong}")

    print()
    print("=" * 88)
    print("٣. الحكم")
    print("=" * 88)
    for label, sigs in history.items():
        uniq = len(set(sigs))
        verdict = (
            "بيانات ثابتة (لا حالة حية)" if uniq == 1 else f"تغيّرت {uniq} مرة ⇒ حيّة!"
        )
        print(f"  {label:14s} {uniq}/4 بصمات — {verdict}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
