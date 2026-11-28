"""هل مفتاح TomTom يفتح البث الحي فعلاً؟ وما يرجعه للجزائر؟

**المقاس الأول:** `routing` و`search` أعطيا 403 (المفتاح بلا هذين
المنتجين)، لكن `traffic` أعطى 400 — أي أن النقطة موجودة والطلب وصل،
والمشكلة في المعاملات لا في الصلاحية.

**ما نختبره:**
1. `flowSegmentData` عند نقطة في الجزائر — هل يعيد سرعة حقيقية؟
2. هل تتغيّر السرعة بين نداءين متتاليين (أي: هل هي حيّة)؟
3. `incidents` في نافذة bbox الجزائر — هل توجد حوادث؟
4. نفس النقطة في المغرب (مغطاة رسمياً) — للمقارنة.

**لماذا هذا حاسم:** لو أعاد TomTom سرعة حيّة للجزائر، فكل ما بنيناه
من «نمط أسبوعي» يصبح طبقة احتياطية لا المنتج.
"""

from __future__ import annotations

import io
import sys
import time

import httpx

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ALGIERS = (36.7538, 3.0588)
KHEMIS = (36.2636, 2.2217)
CASABLANCA = (33.5731, -7.5898)  # مغطاة رسمياً — مرجع
TUNIS = (36.8065, 10.1815)

FLOW = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
INC = "https://api.tomtom.com/traffic/services/4/incidentDetails"


def flow(key: str, pt: tuple[float, float], label: str) -> dict | None:
    try:
        r = httpx.get(
            FLOW, params={"key": key, "point": f"{pt[0]},{pt[1]}"}, timeout=30
        )
        if r.status_code != 200:
            print(f"  {label:12s} HTTP {r.status_code}  {r.text[:110]}")
            return None
        j = r.json()
        f = j.get("flowSegmentData", {})
        print(
            f"  {label:12s} سرعة {f.get('currentSpeed')} / حرّة {f.get('freeFlowSpeed')} "
            f"كم/س  ثقة {f.get('confidence')}  طريق «{f.get('frc')}» "
            f"{f.get('currentTravelTime')}ث/{f.get('freeFlowTravelTime')}ث"
        )
        return f
    except Exception as e:  # noqa: BLE001
        print(f"  {label:12s} ERR {type(e).__name__}: {str(e)[:70]}")
        return None


def main() -> int:
    from zahma.config import get_settings

    key = get_settings().tomtom_key
    if not key:
        print("لا مفتاح.")
        return 1

    print("=" * 78)
    print("١. flowSegmentData — سرعة نقطة واحدة")
    print("=" * 78)
    print("الجزائر (وسط):")
    a1 = flow(key, ALGIERS, "الجزائر")
    print("خميس مليانة:")
    k1 = flow(key, KHEMIS, "خميس مليانة")
    print("الدار البيضاء (مرجع مغطى):")
    c1 = flow(key, CASABLANCA, "الدار البيضاء")
    print("تونس (مرجع غير مغطى):")
    flow(key, TUNIS, "تونس")

    print()
    print("=" * 78)
    print("٢. هل البيانات حيّة؟ نداءان بفاصل 45 ثانية")
    print("=" * 78)
    if a1:
        time.sleep(45)
        a2 = flow(key, ALGIERS, "الجزائر #2")
        if a2:
            same = (
                a1.get("currentSpeed") == a2.get("currentSpeed")
                and a1.get("currentTravelTime") == a2.get("currentTravelTime")
            )
            print(f"  متطابقة؟ {'نعم — ليست حيّة أو لا تغيّر' if same else 'لا — تتغيّر'}")
    if c1:
        c2 = flow(key, CASABLANCA, "الدار البيضاء #2")
        if c2:
            same = (
                c1.get("currentSpeed") == c2.get("currentSpeed")
                and c1.get("currentTravelTime") == c2.get("currentTravelTime")
            )
            print(f"  المغرب متطابقة؟ {'نعم' if same else 'لا — تتغيّر'}")

    print()
    print("=" * 78)
    print("٣. incidents — هل توجد حوادث في نافذة الجزائر؟")
    print("=" * 78)
    bbox = "36.55,2.60,36.85,3.55"  # minLat,minLon,maxLat,maxLon
    for label, params in (
        ("الجزائر bbox", {"bbox": bbox}),
        (
            "الجزائر bbox + حركة",
            {"bbox": bbox, "categoryFilter": "0,1,2,3,4,5,6,7,8,9,10,11,14"},
        ),
    ):
        try:
            r = httpx.get(
                INC,
                params={
                    "key": key,
                    "bbox": params["bbox"],
                    "fields": "{incidents{type,geometry{coordinates},properties{iconCategory,magnitudeOfDelay,events{description,code},from,to,length,delay,roadNumbers}}}",
                    "language": "ar",
                    "timeValidityFilter": "present",
                },
                timeout=40,
            )
            if r.status_code != 200:
                print(f"  {label:22s} HTTP {r.status_code} {r.text[:110]}")
                continue
            j = r.json()
            incs = j.get("incidents", [])
            print(f"  {label:22s} {len(incs)} حادثاً")
            for i in incs[:5]:
                p = i.get("properties", {})
                ev = (p.get("events") or [{}])[0]
                print(
                    f"      • {ev.get('description', '?')[:50]:50s} "
                    f"تأخير {p.get('delay', 0)}ث طول {p.get('length', 0)}م"
                )
        except Exception as e:  # noqa: BLE001
            print(f"  {label:22s} ERR {type(e).__name__}: {str(e)[:70]}")

    print()
    print("=" * 78)
    print("٤. المغرب bbox — للمقارنة (يجب أن يعطي حوادث)")
    print("=" * 78)
    try:
        r = httpx.get(
            INC,
            params={
                "key": key,
                "bbox": "33.40,-7.80,33.75,-7.35",
                "fields": "{incidents{type,properties{iconCategory,magnitudeOfDelay,events{description},delay}}}",
                "language": "ar",
                "timeValidityFilter": "present",
            },
            timeout=40,
        )
        if r.status_code == 200:
            incs = r.json().get("incidents", [])
            print(f"  الدار البيضاء: {len(incs)} حادثاً")
            for i in incs[:3]:
                p = i.get("properties", {})
                ev = (p.get("events") or [{}])[0]
                print(f"      • {ev.get('description', '?')[:60]}")
        else:
            print(f"  HTTP {r.status_code} {r.text[:110]}")
    except Exception as e:  # noqa: BLE001
        print(f"  ERR {type(e).__name__}: {str(e)[:70]}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
