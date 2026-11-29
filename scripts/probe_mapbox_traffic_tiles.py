"""المخرج الأخير: بلاطات Mapbox Traffic v1 الحية بأي token عام.

**لماذا هذا مختلف عن كل ما فحصناه:**
كل اختباراتنا السابقة كانت عبر Directions API — وهو يعيد جدولاً أسبوعياً
للجزائر (driving و driving-traffic متطابقان حرفياً). لكن Mapbox يملك
منتجاً منفصلاً: `mapbox.mapbox-traffic-v1` — بلاطات متجهية تُحدَّث كل
~8 دقائق من telemetry الأجهزة، وتحمل حقول `congestion` و`closed`.

السؤال الحاسم: **هل تغطي هذه البلاطات الجزائر؟** إن نعم، فالدفع لا
يحتاج Enterprise — token العادي يكفي، ويمكننا قراءة السرعة/الازدحام
مباشرة من البلاطة بلا ToS Directions.

**ما نقيسه:**
1. Tilequery عند نقاط في الجزائر — هل يعيد ميزات roads؟
2. مقارنة باريس/الدار البيضاء (مرجع مغطى).
3. حجم البلاطة المتجهية z12/z13 عند الجزائر — فارغة أم تحمل بيانات؟
4. هل تتغيّر البلاطة بين نداءين بفاصل 90 ثانية (حيوية فعلاً)؟
5. حقول congestion/closed/speed داخل البلاطة إن وُجدت.
"""

from __future__ import annotations

import hashlib
import io
import sys
import time
from collections import Counter
from math import asinh, floor, pi, radians, tan

import httpx

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

TILESET = "mapbox.mapbox-traffic-v1"
BASE = "https://api.mapbox.com/v4"

POINTS = [
    ("الجزائر — وسط", 36.7538, 3.0588, 12),
    ("الجزائر — باب الزوار", 36.7167, 3.1833, 13),
    ("الجزائر — الحراش", 36.7360, 3.2000, 13),
    ("خميس مليانة", 36.2636, 2.2217, 12),
    ("الدار البيضاء (مرجع)", 33.5731, -7.5898, 12),
    ("باريس (مرجع)", 48.8566, 2.3522, 12),
]


def lonlat_to_tile(lon: float, lat: float, z: int) -> tuple[int, int]:
    """تحويل Web Mercator الصحيح: y يستخدم asinh(tan(lat)) لا atan."""
    n = 2**z
    x = floor((lon + 180.0) / 360.0 * n)
    lat_r = radians(lat)
    y = floor((1.0 - asinh(tan(lat_r)) / pi) / 2.0 * n)
    return x, y


def tilejson(token: str) -> dict | None:
    url = f"{BASE}/{TILESET}.json"
    try:
        r = httpx.get(url, params={"access_token": token}, timeout=30)
        print(f"  TileJSON HTTP {r.status_code}")
        if r.status_code != 200:
            print(f"  {r.text[:200]}")
            return None
        return r.json()
    except Exception as e:  # noqa: BLE001
        print(f"  ERR {type(e).__name__}: {str(e)[:80]}")
        return None


def tilequery(token: str, lon: float, lat: float) -> tuple[int, list]:
    url = f"{BASE}/{TILESET}/tilequery/{lon},{lat}.json"
    try:
        r = httpx.get(
            url,
            params={"access_token": token, "radius": 150, "limit": 10},
            timeout=40,
        )
        if r.status_code != 200:
            return (r.status_code, [{"error": r.text[:160]}])
        feats = r.json().get("features", [])
        return (200, feats)
    except Exception as e:  # noqa: BLE001
        return (0, [{"error": f"{type(e).__name__}: {str(e)[:70]}"}])


def fetch_tile(token: str, z: int, x: int, y: int) -> tuple[int, bytes]:
    url = f"{BASE}/{TILESET}/{z}/{x}/{y}.vector.pbf"
    try:
        r = httpx.get(url, params={"access_token": token}, timeout=40)
        return (r.status_code, r.content)
    except Exception as e:  # noqa: BLE001
        return (0, str(e).encode()[:80])


def decode_pbf(raw: bytes) -> list[dict]:
    """محاولة فكّ البلاطة المتجهية — إن توفرت المكتبة."""
    try:
        import mapbox_vector_tile  # type: ignore
    except ImportError:
        return []
    try:
        decoded = mapbox_vector_tile.decode(raw)
        out = []
        for layer_name, layer in decoded.items():
            for f in layer.get("features", []):
                out.append({"layer": layer_name, **f.get("properties", {})})
        return out
    except Exception:  # noqa: BLE001
        return []


def summarize(feats: list[dict], source: str) -> None:
    if not feats:
        print(f"    {source}: صفر معالم")
        return
    if "error" in feats[0]:
        print(f"    {source}: {feats[0]['error']}")
        return
    cong = Counter(f.get("congestion", "missing") for f in feats)
    closed = Counter(str(f.get("closed", "missing")) for f in feats)
    classes = Counter(f.get("class", "?") for f in feats)
    speeds = [f.get("speed") for f in feats if f.get("speed") is not None]
    print(f"    {source}: {len(feats)} معلماً")
    print(f"      congestion: {dict(cong)}")
    print(f"      closed: {dict(closed)}")
    print(f"      classes: {dict(classes.most_common(5))}")
    if speeds:
        print(f"      speed: min={min(speeds)} med={sorted(speeds)[len(speeds)//2]} max={max(speeds)}")
    else:
        print("      speed: لا حقل speed")


def main() -> int:
    from zahma.config import get_settings

    token = get_settings().mapbox_token
    if not token:
        print("لا مفتاح.")
        return 1
    kind = "public pk" if token.startswith("pk.") else "secret sk"
    print(f"المفتاح: {kind} — طول {len(token)}")
    print()

    print("=" * 84)
    print("١. TileJSON — هل البلاطة متاحة لهذا الحساب؟")
    print("=" * 84)
    tj = tilejson(token)
    if tj:
        print(f"  name: {tj.get('name')}  |  bounds: {tj.get('bounds')}")
        print(f"  minzoom/maxzoom: {tj.get('minzoom')}/{tj.get('maxzoom')}")
        attrs = str(tj.get("attribution", ""))[:120]
        print(f"  attribution: {attrs}")

    print()
    print("=" * 84)
    print("٢. Tilequery — نقاط الجزائر مقابل المراجع")
    print("=" * 84)
    for label, lat, lon, z in POINTS:
        code, feats = tilequery(token, lon, lat)
        print(f"\n  {label} ({lat}, {lon}) HTTP {code}")
        summarize(feats, "tilequery")

    print()
    print("=" * 84)
    print("٣. البلاطة المتجهية — حجم ومحتوى")
    print("=" * 84)
    for label, lat, lon, z in POINTS:
        x, y = lonlat_to_tile(lon, lat, z)
        code, raw = fetch_tile(token, z, x, y)
        digest = hashlib.md5(raw).hexdigest()[:10]
        print(f"\n  {label} z{z}/{x}/{y} HTTP {code} — {len(raw)} بايت — md5={digest}")
        if code == 200 and len(raw) > 20:
            feats = decode_pbf(raw)
            if feats:
                summarize(feats, "pbf")
            else:
                print("      (مكتبة mapbox_vector_tile غير مثبتة — لا يمكن فك المحتوى)")

    print()
    print("=" * 84)
    print("٤. هل البلاطة حيّة؟ نداءان بفاصل 90 ثانية على الجزائر وباريس")
    print("=" * 84)
    samples = []
    for label, lat, lon, z in (POINTS[0], POINTS[-1]):
        x, y = lonlat_to_tile(lon, lat, z)
        _, r1 = fetch_tile(token, z, x, y)
        samples.append((label, z, x, y, hashlib.md5(r1).hexdigest()))
    time.sleep(90)
    for label, z, x, y, h1 in samples:
        _, r2 = fetch_tile(token, z, x, y)
        h2 = hashlib.md5(r2).hexdigest()
        print(
            f"  {label:22s} {'متطابقة ⇒ لا تحدّث في 90 ث' if h1 == h2 else 'تغيّرت ⇒ بيانات حيّة!'}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
