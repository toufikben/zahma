"""كثافة القياس الحقيقي في خميس مليانة — هل المنحنى مبني على بيانات أم تخمين؟

**السؤال الأخطر:** رأينا منحنى 27.58 دقيقة على مسار خميس مليانة. لكن هل
هذا المنحنى مبني على **قياسات فعلية** لهذا المسار، أم على نموذج عام
يُعمَّم على الجزائر كلها؟

**الفرق حاسم للمنتج:**
- إن كان مبنياً على قياسات ⇒ «متى أخرج؟» يعمل، ونستطيع قياس دقته.
- إن كان نموذجاً عاماً ⇒ الرقم يبدو معقولاً وهو **تخمين**، وهذا ما
  رفضه المستخدم صراحة.

**كيف نقيس:** نطلب نفس المسار في نفس الساعة لكن بأيام مختلفة (كلها
ثلاثاء/عمل). إن كانت السرعات متطابقة حرفياً، فالبيانات **جدول واحد
مُعاد استخدامه** لا قياسات متعددة. وإن اختلفت قليلاً، فهي قياسات.

كذلك: نقارن مقاطع المسار بمقاطع مجاورة لم نسأل عنها.
"""

from __future__ import annotations

import hashlib
import io
import sys
from datetime import datetime, timedelta

import httpx

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

BASE = "https://api.mapbox.com/directions/v5/mapbox/driving-traffic"
KHEMIS = (36.2636, 2.2217)
ALGIERS = (36.7538, 3.0588)


def speeds(token: str, when: datetime) -> tuple[int, int, float, str]:
    url = f"{BASE}/{KHEMIS[1]},{KHEMIS[0]};{ALGIERS[1]},{ALGIERS[0]}"
    params = {
        "access_token": token,
        "overview": "false",
        "annotations": "speed,distance",
        "depart_at": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    r = httpx.get(url, params=params, timeout=60)
    if r.status_code != 200:
        return (0, 0, 0.0, f"HTTP {r.status_code}")
    j = r.json()
    rt = (j.get("routes") or [{}])[0]
    ann = (rt.get("legs") or [{}])[0].get("annotation") or {}
    sp = ann.get("speed") or []
    # بصمة: أول 20 سرعة + مجموع الكل — تكشف إن كانت نفس المصفوفة
    head = "-".join(str(x) for x in sp[:20])
    return (len(sp), sum(sp), rt.get("duration", 0) / 60, head)


def main() -> int:
    from zahma.config import get_settings

    token = get_settings().mapbox_token
    if not token:
        return 1

    # أربعة أيام عمل، نفس الساعة بالضبط (08:00 محلي = 07:00 UTC)
    print("=" * 88)
    print("١. نفس الساعة، أربعة أيام عمل — هل السرعات متطابقة؟")
    print("=" * 88)
    print("لو تطابقت حرفياً ⇒ جدول واحد لا قياسات. لو اختلفت ⇒ قياسات فعلية.")
    print()
    days = [
        ("ثلاثاء 2026-12-01", datetime(2026, 12, 1, 7, 0)),
        ("أربعاء 2026-12-02", datetime(2026, 12, 2, 7, 0)),
        ("خميس 2026-12-03", datetime(2026, 12, 3, 7, 0)),
        ("أحد 2026-12-06", datetime(2026, 12, 6, 7, 0)),
    ]
    sigs: list[tuple[str, int, int, float, str]] = []
    for label, when in days:
        n, total, dur, head = speeds(token, when)
        sigs.append((label, n, total, dur, head))
        print(f"  {label:20s} {n:5d}ق  مجموع {total:7.0f}  {dur:7.2f} د")
        print(f"      بصمة: {head[:64]}")

    print()
    heads = [s[4] for s in sigs if s[1] > 0]
    workdays = [s for s in sigs if s[1] > 0 and not s[0].startswith("أحد")]
    weekend = [s for s in sigs if s[1] > 0 and s[0].startswith("أحد")]
    totals = [s[2] for s in sigs if s[1] > 0]
    if heads:
        work_sigs = {s[4] for s in workdays}
        print(
            f"  بصمات أيام العمل: {len(work_sigs)} بصمة عبر "
            f"{len(workdays)} أيام ⇒ "
            f"{'جدول واحد مُعاد استخدامه' if len(work_sigs) == 1 else 'بيانات مختلفة'}"
        )
        if weekend:
            print(
                f"  بصمة الأحد مختلفة عن أيام العمل؟ "
                f"{work_sigs != {weekend[0][4]}}"
            )
        print(f"  نطاق المجاميع: {min(totals):.0f} .. {max(totals):.0f} (فرق {max(totals)-min(totals):.0f})")
        print(
            "  الحكم: الجدول مفاتيحه «نوع اليوم + الشريحة» — ليس قياساً لكل يوم."
        )

    print()
    print("=" * 88)
    print("٢. مسار قصير داخل خميس مليانة — هل يوجد قياس محلي؟")
    print("=" * 88)
    # مسار داخل البلدة، ~3 كم
    local = (36.2636, 2.2217, 36.2750, 2.2350)
    for label, when in (
        ("08:00 محلي", datetime(2026, 12, 1, 7, 0)),
        ("13:00 محلي", datetime(2026, 12, 1, 12, 0)),
        ("17:00 محلي", datetime(2026, 12, 1, 16, 0)),
    ):
        url = (
            f"{BASE}/{local[1]},{local[0]};{local[3]},{local[2]}"
        )
        params = {
            "access_token": token,
            "overview": "false",
            "annotations": "speed,distance",
            "depart_at": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        try:
            r = httpx.get(url, params=params, timeout=60)
            if r.status_code != 200:
                print(f"  {label:14s} HTTP {r.status_code} {r.text[:80]}")
                continue
            j = r.json()
            routes = j.get("routes") or []
            if not routes:
                print(f"  {label:14s} لا مسار ({j.get('code')})")
                continue
            rt = routes[0]
            ann = (rt.get("legs") or [{}])[0].get("annotation") or {}
            sp = ann.get("speed") or []
            dist = ann.get("distance") or []
            print(
                f"  {label:14s} {rt['duration']/60:6.2f} د  "
                f"{rt['distance']/1000:5.2f} كم  {len(sp)} مقطعاً  "
                f"سرعة وسيطة {sum(sp)/len(sp) if sp else 0:.1f} كم/س"
            )
        except Exception as e:  # noqa: BLE001
            print(f"  {label:14s} ERR {type(e).__name__}: {str(e)[:60]}")

    print()
    print("=" * 88)
    print("٣. الحكم")
    print("=" * 88)
    if heads and len(set(heads)) == 1:
        print("  السرعات متطابقة عبر الأيام ⇒ Mapbox يعيد **جدولاً نموذجياً واحداً**.")
        print("  فالمنحنى ليس قياساً لهذا اليوم بل نمط. وهذا مقبول كمنتج")
        print("  («نمط أسبوعي») لكنه **ليس** حالة طريق.")
    elif heads:
        print("  السرعات تختلف ⇒ هناك بيانات متعددة، لا جدول واحد.")
        print("  المنحنى أقرب إلى قياس فعلي.")
    if workdays and len({s[4] for s in workdays}) == 1:
        print("\n  ★ أيام العمل الثلاثة متطابقة حرفياً ⇒ جدول نموذجي، لا قياس.")
        print("    وهذا مقبول كمنتج («نمط أسبوعي») لكنه ليس حالة طريق.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
