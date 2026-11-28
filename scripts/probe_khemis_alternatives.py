"""بدائل حقيقية في خميس مليانة — قياس Mapbox alternatives=true.

السؤال: كيف نقترح بديلاً على طريق مزدحم؟
الجواب يجب أن يكون مقاساً، لا رأياً.

نختار مساراً داخل خميس مليانة ثم نسأل Mapbox عن بدائل في ساعات مختلفة.
ونحسب: الوقت، المسافة، ونسبة التوفير. ثم نبني روابط خرائط لكل مسار.
"""

from __future__ import annotations

import io
import sys
from datetime import datetime, timedelta

import httpx

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

BASE = "https://api.mapbox.com/directions/v5/mapbox/driving-traffic"

# مسار داخل خميس مليانة → وسط المدينة (منطقة نشاط محلية)
# نقطة البداية: حي قريب من وسط خميس مليانة
# الوجهة: وسط خميس مليانة
PAIRS = [
    ("خميس مليانة — حي → وسط", (36.2480, 2.2160), (36.2790, 2.2310)),
    ("خميس مليانة — مدخل A1 → وسط", (36.3010, 2.2570), (36.2790, 2.2310)),
    ("عين الدفلى — وسط → خميس مليانة", (36.4620, 2.3380), (36.2790, 2.2310)),
]

# ساعات ذروة وهدوء (محلي الجزائر = UTC+1)
# 08:00 = 07:00Z, 17:00 = 16:00Z
HOURS = [(8, "ذروة صباح"), (13, "نهار"), (17, "ذروة مساء")]


def fetch(
    token: str, pair: tuple[float, float], dest: tuple[float, float], when: datetime
) -> list[dict]:
    url = f"{BASE}/{pair[1]},{pair[0]};{dest[1]},{dest[0]}"
    params = {
        "access_token": token,
        "alternatives": "true",
        "overview": "full",
        "geometries": "geojson",
        "annotations": "speed,distance",
        "depart_at": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    r = httpx.get(url, params=params, timeout=60)
    if r.status_code != 200:
        return [{"_err": f"HTTP {r.status_code} {r.text[:100]}"}]
    return r.json().get("routes") or []


def mapbox_link(
    start: tuple[float, float], end: tuple[float, float], alt: int = 0
) -> str:
    # Mapbox Directions playground —.route مع بديل
    coords = f"{start[1]},{start[0]};{end[1]},{end[0]}"
    return f"https://www.mapbox.com/directions/?profile=driving-traffic&coordinates={coords}"


def osm_link(start: tuple[float, float], end: tuple[float, float]) -> str:
    # OSRM demo router with alternatives geometry — يعرض على خريطة OSM
    coords = f"{start[1]},{start[0]};{end[1]},{end[0]}"
    return f"https://routing.openstreetmap.de/routed-car/route/v1/driving/{coords}?alternatives=true&overview=full&geometries=geojson"


def main() -> int:
    from zahma.config import get_settings

    token = get_settings().mapbox_token
    if not token:
        print("لا مفتاح Mapbox.")
        return 1

    base_day = datetime(2026, 12, 1)  # ثلاثاء
    for label, start, end in PAIRS:
        print("=" * 88)
        print(label)
        print("=" * 88)
        print(f"  الرابط: {osm_link(start, end)}")
        print(f"  رابط Mapbox: {mapbox_link(start, end)}")
        print()
        for hour, hlabel in HOURS:
            when = base_day + timedelta(hours=hour - 1)
            routes = fetch(token, start, end, when)
            if routes and "_err" in routes[0]:
                print(f"  {hour:02d}:00 {hlabel}: {routes[0]['_err']}")
                continue
            if not routes:
                print(f"  {hour:02d}:00 {hlabel}: لا مسار")
                continue
            best = routes[0]["duration"] / 60
            print(f"  {hour:02d}:00 {hlabel} — {len(routes)} مسار(اً):")
            for i, rt in enumerate(routes[:3]):
                mins = rt["duration"] / 60
                km = rt["distance"] / 1000
                gain = best - mins
                tag = "الأساس" if i == 0 else f"+{mins - best:.1f} د"
                note = f"توفير {gain:.1f} د" if gain > 0.5 else ""
                print(
                    f"     [{i}] {mins:6.2f} د  {km:6.2f} كم  {tag:10s} {note}"
                )
        print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
