"""خميس مليانة: هل يصلح Mapbox لبناء منتج هناك؟ قياس 24 ساعة.

**السؤال:** المستخدم يريد تجربة التطبيق في بلديته. فهل مصدرنا الحالي
يعطي منحنى يومياً هناك، أم رقماً ثابتاً؟

**المقاس السابق على الجزائر:** نفس الساعة ±3 دقائق ⇒ بصمة سرعات
متطابقة (`b759d7`). لكن الساعة المختلفة تعطي سرعات مختلفة. أي أن
Mapbox يملك **نمطاً أسبوعياً** لا **حالة حية**. السؤال: هل ينطبق نفس
الشيء على خميس مليانة (وهي خارج نطاق ولاية الجزائر)؟

**ما نقيسه:**
1. منحنى 24 ساعة على مسار خميس مليانة ← وسط الجزائر.
2. هل `annotations=congestion` يعمل للجزائر (كان `unknown` 100%)؟
3. هل `driving-traffic` يختلف عن `driving` (أي: هل يطبّق حركة أصلاً)؟
4. مقارنة يوم عمل بيوم جمعة — هل يفرّق؟

**لماذا هذا حاسم:** لو كان المنحنى مسطّحاً، فالتطبيق في خميس مليانة
لا يستطيع الإجابة على «متى أخرج؟» — وهو سؤال المنتج كله.
"""

from __future__ import annotations

import io
import sys
from datetime import datetime, timedelta

import httpx

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

KHEMIS = (36.2636, 2.2217)
ALGIERS = (36.7538, 3.0588)
BASE = "https://api.mapbox.com/directions/v5/mapbox"


def fetch(
    token: str,
    profile: str,
    depart: datetime | None,
    annotations: str = "speed",
) -> dict | None:
    url = f"{BASE}/{profile}/{KHEMIS[1]},{KHEMIS[0]};{ALGIERS[1]},{ALGIERS[0]}"
    params = {
        "access_token": token,
        "overview": "false",
        "annotations": annotations,
    }
    if depart is not None:
        params["depart_at"] = depart.strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        r = httpx.get(url, params=params, timeout=45)
        if r.status_code != 200:
            return {"_err": f"HTTP {r.status_code} {r.text[:110]}"}
        return r.json()
    except Exception as e:  # noqa: BLE001
        return {"_err": f"{type(e).__name__}: {str(e)[:70]}"}


def summarize(j: dict) -> tuple[float, float, str]:
    if "_err" in j:
        return (0.0, 0.0, j["_err"])
    routes = j.get("routes") or []
    if not routes:
        return (0.0, 0.0, f"لا مسار ({j.get('code')})")
    rt = routes[0]
    ann = (rt.get("legs") or [{}])[0].get("annotation") or {}
    speeds = ann.get("speed") or []
    cong = ann.get("congestion")
    extra = ""
    if cong:
        vals = sorted(set(cong))
        extra = f"cong={vals[:4]}"
    elif "congestion" in ann:
        extra = "cong=فارغ"
    sig = f"{len(speeds)}ق/{sum(speeds)}" if speeds else "بلا سرعات"
    return (rt["duration"] / 60, rt["distance"] / 1000, f"{sig} {extra}".strip())


def main() -> int:
    from zahma.config import get_settings

    token = get_settings().mapbox_token
    if not token:
        print("لا مفتاح Mapbox.")
        return 1

    # يوم عمل: الثلاثاء 2026-12-01 (الجزائر UTC+1 ⇒ 05:00Z = 06:00 محلي)
    tuesday = datetime(2026, 12, 1, 5, 0)  # 06:00 محلي
    friday = datetime(2026, 12, 4, 5, 0)  # 06:00 محلي

    print("=" * 82)
    print("١. منحنى 24 ساعة — خميس مليانة ← وسط الجزائر (الثلاثاء)")
    print("=" * 82)
    print(f"{'محلي':>6}  {'دقيقة':>8}  {'كم':>7}  ملاحظة")
    print("-" * 82)
    tue_durs: list[float] = []
    for h in range(0, 24, 2):
        d = tuesday + timedelta(hours=h)
        j = fetch(token, "driving-traffic", d)
        mins, km, note = summarize(j)
        tue_durs.append(mins)
        print(f"{d.hour + 1:02d}:00  {mins:8.2f}  {km:7.2f}  {note}")
    valid = [x for x in tue_durs if x > 0]
    if valid:
        print(
            f"\nالمدى: {max(valid) - min(valid):.2f} دقيقة "
            f"({min(valid):.1f} ← {max(valid):.1f})"
        )

    print()
    print("=" * 82)
    print("٢. نفس الساعات يوم الجمعة — هل يفرّق؟")
    print("=" * 82)
    print(f"{'محلي':>6}  {'ثلاثاء':>9}  {'جمعة':>9}  فرق")
    print("-" * 82)
    for h in (7, 12, 17, 20):  # ساعات ذروة وهدوء (محلي)
        dt = tuesday + timedelta(hours=h - 1)
        df = friday + timedelta(hours=h - 1)
        mt, _, _ = summarize(fetch(token, "driving-traffic", dt))
        mf, _, _ = summarize(fetch(token, "driving-traffic", df))
        print(f"{h:02d}:00  {mt:9.2f}  {mf:9.2f}  {mf - mt:+7.2f}")

    print()
    print("=" * 82)
    print("٣. driving مقابل driving-traffic — هل يطبّق حركة أصلاً؟")
    print("=" * 82)
    d17 = tuesday + timedelta(hours=16)  # 17:00 محلي
    for prof in ("driving", "driving-traffic"):
        m, km, note = summarize(fetch(token, prof, d17))
        print(f"  {prof:16s} {m:8.2f} د  {km:7.2f} كم  {note}")

    print()
    print("=" * 82)
    print("٤. annotations=congestion — هل يعمل للجزائر؟")
    print("=" * 82)
    j = fetch(token, "driving-traffic", d17, annotations="congestion")
    if "_err" in j:
        print(f"  {j['_err']}")
    else:
        rt = (j.get("routes") or [{}])[0]
        ann = (rt.get("legs") or [{}])[0].get("annotation") or {}
        cong = ann.get("congestion")
        if cong is None:
            print("  لا حقل congestion في الاستجابة.")
        else:
            from collections import Counter

            c = Counter(cong)
            total = len(cong)
            print(f"  {total} مقطعاً:")
            for k, v in c.most_common():
                print(f"    {k:12s} {v:5d}  ({v / total * 100:.1f}%)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
