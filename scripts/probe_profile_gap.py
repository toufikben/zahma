"""هل Mapbox يطبّق حركة أصلاً في الجزائر؟ الفصل الحاسم.

**المقاس على خميس مليانة:** `driving` و`driving-traffic` أعطيا نفس
النتيجة حرفياً (84.42 د، مجموع سرعات 41799.4). لو كان `driving-traffic`
يُطبّق حركة، لاختلفا — لأن `driving` لا يعرف الحركة أصلاً.

**الفرضية:** الفرق بين الملفين صفر في الجزائر، أي أن كل منحنى نراه
يأتي من جدول زمني لا من حالة طريق. وهذا يعني أن «driving-traffic»
اسم بلا مضمون عندنا.

**ما نقيسه:**
1. مسار داخل الجزائر: driving مقابل driving-traffic في 6 ساعات.
2. حقل `congestion` مع `overview=full` (شرطه) — هل يعطي قيماً أم
   `unknown`؟
3. نفس الاختبار على مسار في فرنسا (مرجع مغطى) — للمقارنة الحاسمة.

**لماذا حاسم:** لو كان الفرق صفراً في الجزائر وليس صفراً في فرنسا،
فالدليل قاطع: الجزائر بلا حركة، وفرنسا بحركة. وهذا يحدد ما نبنيه.
"""

from __future__ import annotations

import io
import sys
from collections import Counter
from datetime import datetime, timedelta

import httpx

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

BASE = "https://api.mapbox.com/directions/v5/mapbox"

# مسار داخل الجزائر: باب الزوار ← وسط الجزائر
DZ = (36.7167, 3.1833, 36.7705, 3.0589)
# مرجع: باريس، شارعان مزدحمان
FR = (48.8566, 2.3522, 48.8840, 2.3190)


def call(
    token: str,
    profile: str,
    coords: tuple[float, float, float, float],
    when: datetime,
    annotations: str = "speed",
    overview: str = "false",
) -> dict:
    flat, flon, tlat, tlon = coords
    url = f"{BASE}/{profile}/{flon},{flat};{tlon},{tlat}"
    params = {
        "access_token": token,
        "overview": overview,
        "annotations": annotations,
        "depart_at": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    try:
        r = httpx.get(url, params=params, timeout=45)
        if r.status_code != 200:
            return {"_err": f"HTTP {r.status_code} {r.text[:100]}"}
        return r.json()
    except Exception as e:  # noqa: BLE001
        return {"_err": f"{type(e).__name__}: {str(e)[:60]}"}


def dur_of(j: dict) -> float:
    if "_err" in j:
        return 0.0
    routes = j.get("routes") or []
    return routes[0]["duration"] / 60 if routes else 0.0


def main() -> int:
    from zahma.config import get_settings

    token = get_settings().mapbox_token
    base = datetime(2026, 12, 1, 5, 0)  # 06:00 محلي الجزائر

    print("=" * 84)
    print("١. الجزائر: driving مقابل driving-traffic — الفرق عند 6 ساعات")
    print("=" * 84)
    print(f"{'محلي':>6}  {'driving':>9}  {'traffic':>9}  {'فرق':>8}  الحكم")
    print("-" * 84)
    dz_diffs = []
    for h in (6, 8, 10, 14, 17, 20):
        w = base + timedelta(hours=h - 6)
        a = dur_of(call(token, "driving", DZ, w))
        b = dur_of(call(token, "driving-traffic", DZ, w))
        d = b - a
        dz_diffs.append(d)
        verdict = "متطابق" if abs(d) < 0.01 else f"يختلف {d:+.2f}"
        print(f"{h:02d}:00  {a:9.2f}  {b:9.2f}  {d:+8.2f}  {verdict}")
    print(f"\nأقصى فرق في الجزائر: {max(abs(x) for x in dz_diffs):.3f} دقيقة")

    print()
    print("=" * 84)
    print("٢. فرنسا (مرجع مغطى): نفس الاختبار")
    print("=" * 84)
    print(f"{'محلي':>6}  {'driving':>9}  {'traffic':>9}  {'فرق':>8}  الحكم")
    print("-" * 84)
    fr_base = datetime(2026, 12, 1, 5, 0)  # 06:00 باريس
    fr_diffs = []
    for h in (6, 8, 10, 14, 17, 20):
        w = fr_base + timedelta(hours=h - 6)
        a = dur_of(call(token, "driving", FR, w))
        b = dur_of(call(token, "driving-traffic", FR, w))
        d = b - a
        fr_diffs.append(d)
        verdict = "متطابق" if abs(d) < 0.01 else f"يختلف {d:+.2f}"
        print(f"{h:02d}:00  {a:9.2f}  {b:9.2f}  {d:+8.2f}  {verdict}")
    print(f"\nأقصى فرق في فرنسا: {max(abs(x) for x in fr_diffs):.3f} دقيقة")

    print()
    print("=" * 84)
    print("٣. حقل congestion (overview=full) — الجزائر مقابل فرنسا")
    print("=" * 84)
    for label, coords, w in (
        ("الجزائر 17:00", DZ, base + timedelta(hours=11)),
        ("فرنسا 17:00", FR, fr_base + timedelta(hours=11)),
    ):
        j = call(token, "driving-traffic", coords, w, annotations="congestion", overview="full")
        if "_err" in j:
            print(f"  {label:16s} {j['_err']}")
            continue
        routes = j.get("routes") or []
        if not routes:
            print(f"  {label:16s} لا مسار")
            continue
        ann = (routes[0].get("legs") or [{}])[0].get("annotation") or {}
        cong = ann.get("congestion")
        if cong is None:
            print(f"  {label:16s} لا حقل congestion")
            continue
        c = Counter(cong)
        tot = len(cong)
        parts = ", ".join(f"{k}={v * 100 / tot:.0f}%" for k, v in c.most_common())
        print(f"  {label:16s} {tot} مقطعاً: {parts}")

    print()
    print("=" * 84)
    print("الخلاصة المقاسة")
    print("=" * 84)
    dz = max(abs(x) for x in dz_diffs)
    fr = max(abs(x) for x in fr_diffs)
    if dz < 0.01 and fr > 0.01:
        print("الجزائر: الملفان متطابقان تماماً ⇒ لا حركة تُطبَّق.")
        print(f"فرنسا: يختلفان حتى {fr:.2f} د ⇒ الحركة تُطبَّق.")
        print("الدليل قاطع: عندنا جدول زمني، وليس حالة طريق.")
    elif dz < 0.01 and fr < 0.01:
        print("الملفان متطابقان في الاثنين ⇒ الإعداد لا يفعّل الحركة أصلاً.")
    else:
        print(f"الجزائر تختلف حتى {dz:.2f} د — يحتاج تفسيراً أعمق.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
