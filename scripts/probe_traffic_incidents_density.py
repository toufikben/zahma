"""فحص أخير قبل حفظ القرار: حوادث + كثافة على محور التجربة.

١. هل توجد بلاطات حوادث Mapbox (mapbox.mapbox-traffic-incidents-v1)؟
٢. كثافة بلاطات المرور على خميس مليانة والجزائر عند z12/z13/z14.
٣. هل تظهر أصناف congestion غير low على المحور؟
"""

from __future__ import annotations

import io
import sys
from collections import Counter
from math import asinh, floor, pi, radians, tan

import httpx
import mapbox_vector_tile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

BASE = "https://api.mapbox.com/v4"
SETS = ["mapbox.mapbox-traffic-v1", "mapbox.mapbox-traffic-incidents-v1"]
SPOTS = [
    ("الجزائر وسط", 36.7538, 3.0588),
    ("خميس مليانة", 36.2636, 2.2217),
    ("عين الدفلى", 36.4620, 2.3380),
]


def xy(lon: float, lat: float, z: int) -> tuple[int, int]:
    n = 2**z
    return (
        floor((lon + 180) / 360 * n),
        floor((1 - asinh(tan(radians(lat))) / pi) / 2 * n),
    )


def fetch(token: str, tileset: str, z: int, x: int, y: int):
    r = httpx.get(
        f"{BASE}/{tileset}/{z}/{x}/{y}.vector.pbf",
        params={"access_token": token},
        timeout=40,
    )
    if r.status_code != 200:
        return r.status_code, []
    try:
        d = mapbox_vector_tile.decode(r.content)
    except Exception:
        return r.status_code, []
    props = []
    for layer in d.values():
        for f in layer.get("features", []):
            props.append(f.get("properties", {}))
    return r.status_code, props


def main() -> int:
    from zahma.config import get_settings

    token = get_settings().mapbox_token
    print("=" * 86)
    print("١. هل توجد بلاطات حوادث؟")
    print("=" * 86)
    for s in SETS:
        code, props = fetch(token, s, 12, *xy(3.0588, 36.7538, 12))
        print(f"  {s:42s} HTTP {code}  {len(props)} ميزة")

    print()
    print("=" * 86)
    print("٢. كثافة بلاطات المرور حسب التكبير")
    print("=" * 86)
    for label, lat, lon in SPOTS:
        for z in (12, 13, 14):
            code, props = fetch(token, SETS[0], z, *xy(lon, lat, z))
            c = Counter(p.get("congestion", "?") for p in props)
            print(f"  {label:14s} z{z}: HTTP {code} {len(props):4d} ميزة  {dict(c)}")

    print()
    print("=" * 86)
    print("٣. حقول بلاطة الحوادث إن وُجدت")
    print("=" * 86)
    code, props = fetch(token, SETS[1], 12, *xy(3.0588, 36.7538, 12))
    if props:
        print("  أول ميزة:", props[0])
        keys = sorted({k for p in props for k in p})
        print("  الحقول:", keys)
    else:
        print("  لا بلاطات حوادث متاحة بهذا الاسم")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
