"""حجم شبكة «محور خميس مليانة ← الجزائر» — هل هي قابلة للبناء؟

**السؤال:** اقترحتُ البدء بمحور واحد بدل شبكة كاملة. لكن ما حجمه فعلاً؟
لو كان 200 ألف مقطعاً، فالفكرة بلا قيمة. ولو كان 20 ألفاً، فهي عملية.

**ما نقيسه:** عدد مقاطع OSM (highway) داخل صندوق يحيط بالمحور:
- من خميس مليانة (36.2636, 2.2217) إلى وسط الجزائر (36.7538, 3.0588)
- عرض الصندوق: ~0.15° حول الخط الواصل

**نستخدم Overpass API** (مجاني، بلا مفتاح) لعدّ المقاطع وتصنيفها.

**لماذا هذا حاسم:** إن كانت الشبكة صغيرة، فبناء المحور ممكن على GitHub
في دقائق. وإن كانت كبيرة، نضيّق أكثر (الطريق السيار فقط).
"""

from __future__ import annotations

import io
import sys
from collections import Counter

import httpx

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

OVERPASS = "https://overpass-api.de/api/interpreter"

# صندوق يحيط بالمحور خميس مليانة ← الجزائر
# lat 36.20..36.82 | lon 2.10..3.15
BBOX = "36.20,2.10,36.82,3.15"


def overpass(query: str, label: str) -> dict | None:
    try:
        r = httpx.post(
            OVERPASS,
            data={"data": query},
            timeout=180,
            headers={"User-Agent": "zahma-probe/1.0"},
        )
        if r.status_code != 200:
            print(f"  {label:34s} HTTP {r.status_code} {r.text[:100]}")
            return None
        return r.json()
    except Exception as e:  # noqa: BLE001
        print(f"  {label:34s} ERR {type(e).__name__}: {str(e)[:60]}")
        return None


def main() -> int:
    print("=" * 80)
    print("١. كل طرق السيارات في صندوق المحور")
    print("=" * 80)
    q_all = f"""
    [out:json][timeout:170];
    way["highway"~"^(motorway|trunk|primary|secondary|tertiary|motorway_link|trunk_link|primary_link|secondary_link)$"]
      ({BBOX});
    out count;
    """
    j = overpass(q_all, "كل الطرق الرئيسية")
    if j:
        tags = j.get("osm3s", {})
        total = j.get("elements", [{}])[0].get("tags", {})
        print(f"  المقاطع: {total.get('ways', '?')} | العقد: {total.get('nodes', '?')}")

    print()
    print("=" * 80)
    print("٢. الطريق السيار فقط (motorway + trunk) — المحور الصلب")
    print("=" * 80)
    q_hw = f"""
    [out:json][timeout:170];
    way["highway"~"^(motorway|trunk|motorway_link|trunk_link)$"]({BBOX});
    out count;
    """
    j2 = overpass(q_hw, "الطريق السيار فقط")
    if j2:
        t = j2.get("elements", [{}])[0].get("tags", {})
        print(f"  المقاطع: {t.get('ways', '?')} | العقد: {t.get('nodes', '?')}")

    print()
    print("=" * 80)
    print("٣. تصنيف الطرق بالعدد — أين الكتلة؟")
    print("=" * 80)
    q_cls = f"""
    [out:json][timeout:170];
    way["highway"~"^(motorway|trunk|primary|secondary|tertiary)$"]({BBOX});
    out tags;
    """
    j3 = overpass(q_cls, "تصنيف")
    if j3:
        c = Counter()
        for e in j3.get("elements", []):
            c[e.get("tags", {}).get("highway", "?")] += 1
        for k, v in c.most_common():
            print(f"  {k:16s} {v:6d}")

    print()
    print("=" * 80)
    print("٤. الطريق الوطني رقم 1 / A1 — هل يمرّ بخميس مليانة؟")
    print("=" * 80)
    q_ref = f"""
    [out:json][timeout:170];
    way["highway"]["ref"~"A1|N1|RN1"]({BBOX});
    out tags;
    """
    j4 = overpass(q_ref, "A1/N1")
    if j4:
        refs = Counter()
        for e in j4.get("elements", []):
            t = e.get("tags", {})
            refs[f"{t.get('ref', '?')} ({t.get('highway', '?')})"] += 1
        for k, v in refs.most_common(10):
            print(f"  {k:26s} {v:5d} مقطعاً")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
