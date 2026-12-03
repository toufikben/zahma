"""التوجيه والتقدير يجب أن يتفقا على نفس السرعات — وإلا فالمسار المختار ليس المسار الموصوف.

العطل الذي منع هذا الملف، مقاساً على خميس مليانة ← الجزائر في 08:00:

    التوجيه   اختار مساراً بوسط سرعة 100 كم/س  ← سرعة حرة بلا أولوية صنف
    التوجيه   قال 80.1 دقيقة
    التقدير  أعطى 156.6 دقيقة               ← أولوية صنف تخفض السرعة

أي أن التطبيق اختار طريقاً بمعيار، ثم وصفه برقم من معيار آخر. الفارق
ليس خطأ حسابي بل خطأ هيكلي: **المسار لم يُختَر بالرقم المعروض**.

والأثر العملي أسوأ من الرقم: Dijkstra كان يفضّل طريقاً سريعاً حرّاً
مزدحماً على طريق فرعي أقل ازدحاماً، لأن الأول أسرع «حرّاً» فقط. المنتج
يوصي بطريق ثم يصف زمن طريق آخر — وهذا يهدم الثقة التي بُني عليها.

الإصلاح: `speeds_at` تطبّق نسبة الصنف المقاسة، وهو نفس ما يفعله
`estimate_segment`. معيار الاختيار = معيار العرض.
"""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import numpy as np
import pytest
from sqlalchemy import text

from zahma.db import session_scope

TZ = ZoneInfo("Africa/Algiers")


def _db_available() -> bool:
    try:
        with session_scope() as s:
            s.execute(text("SELECT 1 FROM segments LIMIT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


pytestmark = pytest.mark.skipif(
    not _db_available(), reason="قاعدة البيانات غير متاحة"
)


def _when(hour: int) -> datetime:
    return datetime(2026, 12, 3, hour, 0, tzinfo=TZ).astimezone(UTC)


def test_matrix_carries_road_class():
    """المصفوفة تحمل صنف الطريق — شرط تطبيق أولوية الصنف في التوجيه.

    بلا هذا الحقل يعمل التوجيه بالسرعة الحرة وحدها، وهو العطل الأصلي.
    اختبار منفصل لأن فشله يفسّر فشل الاختبارات التالية كلها.
    """
    from zahma.predict.router import _load_matrix

    m = _load_matrix()
    assert m.get("road_class") is not None, (
        "المصفوفة بلا road_class — أعد بناءها بـbuild_matrix(force=True)"
    )
    assert len(m["road_class"]) == len(m["src"]), (
        "طول road_class لا يطابق عدد الحواف"
    )
    assert len(set(m["road_class"])) > 1, "صنف واحد لكل الشبكة — قراءة خاطئة"


@pytest.mark.slow
def test_router_duration_matches_estimate_duration():
    """الرقم الذي يُعرَض يجب أن يقارب الزمن الذي اختِير به المسار.

    لا نطلب تطابقاً تاماً: `estimate_route` تضيف طقساً وحوادث وضجيجاً
    فوق السرعات. نطلب ألا يكون الفارق **بنية مختلفة** — كان 1.96×.
    الحدّ 25% يسمح بالعوامل الإضافية ويمنع الانفصال الهيكلي.
    """
    from zahma.predict.engine import estimate_route
    from zahma.predict.router import route, speeds_at

    when = _when(8)
    speeds = speeds_at(when=when, now=when)
    p = route(36.256, 2.2206, 36.7700561, 3.0553706, speeds=speeds)
    assert p.found

    est = estimate_route(
        36.256, 2.2206, 36.7700561, 3.0553706, when=when, now=when
    )
    assert est.routable

    router_min = p.duration_s / 60.0
    ratio = est.minutes / router_min if router_min else 0.0

    assert 0.75 <= ratio <= 1.25, (
        f"التوجيه قال {router_min:.1f} دقيقة والتقدير {est.minutes:.1f} — "
        f"نسبة {ratio:.2f}. المسار المختار ليس المسار الموصوف."
    )


@pytest.mark.slow
def test_routing_speeds_reflect_class_priority_not_free_flow():
    """سرعة التوجيه على مقطع بلا ملف تعريف يجب أن تكون أقل من الحرة في الذروة.

    كان التوجيه يستعمل السرعة الحرة (100 كم/س على الطريق السريع) بينما
    التقدير يعرف أن الصنبور يُغلق في 08:00. هذان رقمان لعالمين.
    """
    from zahma.predict.router import _load_matrix, _seg_row, speeds_at

    when = _when(8)
    speeds = speeds_at(when=when, now=when)
    m = _load_matrix()
    seg_unique, inverse = _seg_row()

    # أول ظهور لكل مقطع = سرعته الحرة
    first = np.zeros(len(seg_unique), dtype=np.int64)
    first[inverse[::-1]] = np.arange(len(inverse) - 1, -1, -1)
    free_by_seg = dict(
        zip(seg_unique.tolist(), m["speed"][first].tolist(), strict=False)
    )

    # نأخذ عيّنة من مقاطع الطريق السريع — أكثر ما يتأثر بالذروة.
    motorway = [
        int(s)
        for s, c in zip(m["seg_id"], m["road_class"], strict=False)
        if c == "motorway"
    ][:400]

    lowered = 0
    checked = 0
    for sid in motorway:
        sp = speeds.get(sid)
        fr = free_by_seg.get(sid)
        if sp is None or not fr:
            continue
        checked += 1
        if sp < fr * 0.98:
            lowered += 1

    assert checked > 50, f"عيّنة صغيرة جداً: {checked}"
    assert lowered / checked > 0.5, (
        f"{checked - lowered} من {checked} مقطعاً لا يتأثر بأولوية الصنف — "
        "التوجيه يعمل بالسرعة الحرة وحدها"
    )


@pytest.mark.slow
def test_off_peak_router_still_works():
    """الإصلاح لا يكسر التوجيه في ساعة هادئة."""
    from zahma.predict.router import route, speeds_at

    when = _when(3)
    speeds = speeds_at(when=when, now=when)
    p = route(36.256, 2.2206, 36.7700561, 3.0553706, speeds=speeds)
    assert p.found
    assert p.duration_s > 0
    assert len(p.seg_ids) > 100
