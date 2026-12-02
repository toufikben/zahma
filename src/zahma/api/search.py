"""البحث عن مكان بالاسم — بلا خدمة خارجية، بلا إرسال موقع المستخدم.

**المشكلة التي يحلّها:** الواجهة كانت تعرض أربع نقاط فقط. شخص يريد
«باب الزوار» لا يجدها، فيظن أن التطبيق لا يعرف مدينته. المنتج يُحكم
عليه في أول ثلاث ثوانٍ.

**المصدر:** شبكتنا نفسها. كل مقطع في `segments` يحمل `name` من OSM.
هذا يعني:

- لا Nominatim، لا Mapbox، لا Google. لا يوجد ما يُرسَل إلى طرف ثالث.
- لا جمع: نص البحث يُستعمل في استعلام ثم يُنسى. لا سجل.
- البحث محدود بما نعرفه: إن لم يكن الشارع في شبكتنا، لا نعرف موقعه
  الدقيق — وهذا صادق أفضل من نتيجة من مصدر لا ن coverه.

**الحدّ المقصود:** نبحث في أسماء الشوارع والأحياء، لا في العناوين
(رقم منزل، مبنى). النتيجة = مقطع، فموقعها مركزه. دقة أقل، صدق أعلى.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy import text

from zahma.db import session_scope

# حدّ البحث — يُعلن لا يُخبّأ.
MAX_RESULTS = 8
MIN_QUERY_LEN = 2

# فئات الطرق ذات الأهمية: البحث في `residential` وحدها يعطي شوارع
# صغيرة لا يتعرّف عليها أحد. نُرتّب بالأهمية لا بالأبجدية.
CLASS_PRIORITY = {
    "motorway": 1.0, "trunk": 0.95, "primary": 0.85,
    "secondary": 0.7, "tertiary": 0.55,
    "residential": 0.3, "unclassified": 0.25,
    "living_street": 0.2, "service": 0.1,
}


@dataclass(frozen=True, slots=True)
class PlaceHit:
    """نتيجة بحث واحدة — مكان يمكن أن يكون طرف رحلة."""

    label: str
    lat: float
    lon: float
    road_class: str | None
    # كم مقطعاً يحمل هذا الاسم — مؤشر على أنه مكان معروف لا شارع عابر.
    seg_count: int


def _normalize(q: str) -> str:
    """تطبيع عربي بسيط: التشكيل والتطويل والهمزات.

    **لماذا:** «الجزائِر» و«الجزائر» و«الجزآئر» نفس المكان. بحث حرفي
    يعطي «لا نتيجة» لمستخدم كتب الكلمة صحيحة.
    """
    q = q.strip()
    # التشكيل
    q = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", q)
    # الهمزات
    q = re.sub(r"[أإآٱ]", "ا", q)
    q = q.replace("ى", "ي").replace("ة", "ه")
    # مسافات متعددة
    return re.sub(r"\s+", " ", q)


def _sql_pattern(q: str) -> str:
    """نمط ILIKE مع تطبيع، وتجنّب أحرف LIKE الخاصة."""
    safe = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{safe}%"


def search_places(query: str, limit: int = MAX_RESULTS) -> list[PlaceHit]:
    """يبحث في أسماء مقاطع شبكتنا.

    الاستعلام يُجمَّع على الاسم لأنه المكان الذي يتعرّف عليه المستخدم، لا
    على المقطع. مقطع واحد من A1 اسمه مكرّر 40 مرة؛ نعطي المكان مرة واحدة.
    """
    q = _normalize(query)
    if len(q) < MIN_QUERY_LEN:
        return []

    pattern = _sql_pattern(q)

    sql = text(
        """
        SELECT
            name,
            road_class,
            count(*) AS seg_count,
            ST_Y(ST_Centroid(ST_Collect(geom))) AS lat,
            ST_X(ST_Centroid(ST_Collect(geom))) AS lon
        FROM segments
        WHERE name IS NOT NULL
          AND length(name) > 0
          AND (name ILIKE :pat OR coalesce(name_ar, '') ILIKE :pat)
        GROUP BY name, road_class
        ORDER BY count(*) DESC
        LIMIT :lim
        """
    )

    with session_scope() as s:
        rows = s.execute(sql, {"pat": pattern, "lim": limit * 4}).mappings().all()

    hits: list[PlaceHit] = []
    for r in rows:
        lat, lon = r["lat"], r["lon"]
        if lat is None or lon is None:
            continue
        hits.append(
            PlaceHit(
                label=str(r["name"]),
                lat=float(lat),
                lon=float(lon),
                road_class=str(r["road_class"]) if r["road_class"] else None,
                seg_count=int(r["seg_count"]),
            )
        )

    # الترتيب: أهمية الصنف أولاً، ثم كثرة المقاطع (اسم معروف).
    hits.sort(
        key=lambda h: (
            -CLASS_PRIORITY.get(h.road_class or "", 0.05),
            -h.seg_count,
        )
    )

    # إزالة التكرار المكاني: اسمان مختلفان لنفس النقطة تقريباً يربكان.
    out: list[PlaceHit] = []
    for h in hits:
        if any(
            abs(h.lat - o.lat) < 0.002 and abs(h.lon - o.lon) < 0.002 for o in out
        ):
            continue
        out.append(h)
        if len(out) >= limit:
            break

    return out
