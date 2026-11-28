"""خميس مليانة: هل هي داخل شبكتنا؟ وهل يغطيها أي مزوّد؟

**السياق:** المستخدم يسكن عين الدفلى/خميس مليانة ويريد تجربة التطبيق
هناك ليراقب الطرق بنفسه. لكن شبكتنا الحالية مبنية على
`ALGIERS_BBOX = (36.60, 2.65, 36.85, 3.35)` — ولاية الجزائر فقط.

**ما نقيسه:**
1. المسافة الحقيقية من خميس مليانة إلى حدود الشبكة.
2. هل تُسحب النقطة إلى مقطع قريب أم تُرفض (SNAP_MAX_KM = 2.0)؟
3. هل TomTom وMapbox يغطيانها أصلاً (توجيه + سلوك حركة)؟
4. كم تبعد عن أقرب محور في شبكتنا (الطريق السيار شرق-غرب يمر بها).

**لماذا هذا مهم:** لو كانت خميس مليانة خارج الشبكة، فالتجربة الميدانية
تحتاج إعادة بناء شبكة لعين الدفلى — قرار منتج قبل قرار تقني.
"""

from __future__ import annotations

import io
import math
import sys

import httpx

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

# خميس مليانة، عين الدفلى
KHEMIS = (36.2636, 2.2217)
# وسط الجزائر (مرجع شبكتنا)
ALGIERS = (36.7538, 3.0588)
BBOX = (36.60, 2.65, 36.85, 3.35)  # lat_min, lon_min, lat_max, lon_max


def haversine(a: tuple[float, float], b: tuple[float, float]) -> float:
    """المسافة بالكيلومترات على سطح كرة نصف قطرها 6371."""
    lat1, lon1 = a
    lat2, lon2 = b
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def bbox_gap(lat: float, lon: float) -> tuple[float, float]:
    """انزياح خط العرض وخط الطول عن أقرب حدّ للـbbox."""
    lat_min, lon_min, lat_max, lon_max = BBOX
    dlat = 0.0 if lat_min <= lat <= lat_max else min(abs(lat - lat_min), abs(lat - lat_max))
    dlon = 0.0 if lon_min <= lon <= lon_max else min(abs(lon - lon_min), abs(lon - lon_max))
    return dlat, dlon


def main() -> int:
    print("=" * 72)
    print("١. الهندسة: أين تقع خميس مليانة من شبكتنا؟")
    print("=" * 72)
    lat, lon = KHEMIS
    lat_min, lon_min, lat_max, lon_max = BBOX
    print(f"خميس مليانة     : {lat:.4f}, {lon:.4f}")
    print(f"حدود الشبكة     : lat {lat_min}..{lat_max} | lon {lon_min}..{lon_max}")
    inside = lat_min <= lat <= lat_max and lon_min <= lon <= lon_max
    print(f"داخل الشبكة؟    : {'نعم' if inside else 'لا'}")
    dlat, dlon = bbox_gap(lat, lon)
    print(f"انزياح         : {dlat:.4f}° عرض، {dlon:.4f}° طول")
    print(f"≈ المسافة       : {haversine(KHEMIS, (lat_min, lon_min)):.1f} كم عن أقرب ركن")
    print(f"عن وسط الجزائر  : {haversine(KHEMIS, ALGIERS):.1f} كم")
    print()

    print("=" * 72)
    print("٢. هل يوجّه TomTom إلى خميس مليانة؟ (لدينا مفتاح)")
    print("=" * 72)
    from zahma.config import get_settings

    s = get_settings()
    tt_key = getattr(s, "tomtom_key", None)
    if not tt_key:
        print("لا مفتاح TomTom في البيئة.")
    else:
        url = (
            f"https://api.tomtom.com/routing/1/calculateRoute/"
            f"{KHEMIS[0]},{KHEMIS[1]}:{ALGIERS[0]},{ALGIERS[1]}/json"
        )
        for label, extra in (
            ("بلا حركة", {}),
            ("مع حركة حيّة", {"traffic": "true"}),
            ("مع حركة + departAt الآن", {"traffic": "true", "departAt": "now"}),
        ):
            params = {"key": tt_key, **extra}
            try:
                r = httpx.get(url, params=params, timeout=40)
                if r.status_code != 200:
                    print(f"{label:26s} HTTP {r.status_code} {r.text[:90]}")
                    continue
                j = r.json()
                route = j["routes"][0]
                secs = route["summary"]["travelTimeInSeconds"]
                dist = route["summary"]["lengthInMeters"] / 1000
                print(f"{label:26s} {secs/60:6.2f} د  {dist:7.2f} كم")
            except Exception as e:  # noqa: BLE001
                print(f"{label:26s} ERR {type(e).__name__}: {str(e)[:70]}")
    print()

    print("=" * 72)
    print("٣. هل يعطي Mapbox مساراً لخميس مليانة؟ وهل يتغيّر بوقت اليوم؟")
    print("=" * 72)
    mb = getattr(s, "mapbox_token", None)
    if not mb:
        print("لا مفتاح Mapbox.")
    else:
        base = (
            f"https://api.mapbox.com/directions/v5/mapbox/driving-traffic/"
            f"{KHEMIS[1]},{KHEMIS[0]};{ALGIERS[1]},{ALGIERS[0]}"
        )
        for label, extra in (
            ("بلا depart_at", {}),
            ("الآن", {"depart_at": "now"}),
            ("07:30 محلي غداً", {"depart_at": "2026-12-01T06:30:00Z"}),
            ("17:00 محلي غداً", {"depart_at": "2026-12-01T16:00:00Z"}),
        ):
            params = {"access_token": mb, "overview": "false", "annotations": "speed", **extra}
            try:
                r = httpx.get(base, params=params, timeout=40)
                if r.status_code != 200:
                    print(f"{label:20s} HTTP {r.status_code} {r.text[:80]}")
                    continue
                j = r.json()
                if not j.get("routes"):
                    print(f"{label:20s} لا مسار ({j.get('code')})")
                    continue
                rt = j["routes"][0]
                speeds = rt.get("legs", [{}])[0].get("annotation", {}).get("speed", [])
                sig = (
                    f"{len(speeds)} قياس، مجموع {sum(speeds)}"
                    if speeds
                    else "بلا سرعات"
                )
                print(
                    f"{label:20s} {rt['duration']/60:6.2f} د  "
                    f"{rt['distance']/1000:7.2f} كم  [{sig}]"
                )
            except Exception as e:  # noqa: BLE001
                print(f"{label:20s} ERR {type(e).__name__}: {str(e)[:70]}")

    print()
    print("=" * 72)
    print("٤. الطريق السيار شرق-غرب: هل يمرّ بخميس مليانة؟")
    print("=" * 72)
    print("محور A1 (شرق-غرب) يمرّ جنوب الجزائر عبر عين الدفلى/خميس مليانة.")
    print("إن صحّ، فالشبكة قابلة للتوسيع بمحور واحد لا مدينة كاملة.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
