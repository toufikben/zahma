"""«وبأي طريق؟» — جوابه اسم طريق، لا عدد مقاطع.

الواجهة كانت تصف كل بديل بـ«317 مقطعاً». رقم صحيح تماماً ولا يقول للمستخدم
شيئاً: لا أحد يعرف طريقه بعدد مقاطعه. أسوأ من ذلك، رقمان متقاربان
(317 مقابل 302) يبدوان كأنهما نفس الطريق بينما هما طريقان مختلفان.

`route_waypoints` تأخذ الأسماء الحقيقية من `segments.name` / `name_ar`
وترتّبها بالطول الذي تشغله على المسار — الطريق الذي يشكّل 3% من الرحلة
ليس معلَماً عليها، والاسم الذي لا يتجاوز الحدّ لا يُذكر.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from zahma.db import session_scope
from zahma.predict.engine import compare_routes, route_waypoints

KHEMIS = (36.256, 2.2206)
ALGER = (36.7700561, 3.0553706)


def _db_available() -> bool:
    try:
        with session_scope() as s:
            s.execute(text("SELECT 1 FROM segments LIMIT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="قاعدة البيانات غير متاحة")


def test_empty_path_gives_no_names():
    """مسار بلا مقاطع لا يُنسب إليه اسم — لا قائمة افتراضية."""
    assert route_waypoints([]) == []


@pytest.mark.slow
def test_names_come_from_the_real_route():
    """الأسماء من مقاطع المسار نفسه، لا من قائمة ثابتة في الكود.

    نتحقق من الاتجاه المعاكس أيضاً: لو كان الاسم مخترعاً لما ظهر في
    `segments` أصلاً.
    """
    names = route_waypoints(
        [int(r[0]) for r in _some_segments()]
    )
    assert names, "لا أسماء لمسار يمرّ بطرق مسمّاة"
    with session_scope() as s:
        known = {
            r[0]
            for r in s.execute(
                text(
                    "SELECT DISTINCT COALESCE(NULLIF(name,''), NULLIF(name_ar,'')) "
                    "FROM segments WHERE name IS NOT NULL OR name_ar IS NOT NULL"
                )
            ).all()
        }
    unknown = [n for n in names if n not in known]
    assert not unknown, f"أسماء ليست في الشبكة: {unknown}"


def _some_segments():
    """مقاطع الطريق السيار — أطول ممر مسمّى في الشبكة."""
    with session_scope() as s:
        return s.execute(
            text(
                "SELECT seg_id FROM segments "
                "WHERE name ILIKE '%Autoroute Est-Ouest%' LIMIT 40"
            )
        ).all()


@pytest.mark.slow
def test_alternatives_have_different_names():
    """بديلان مختلفان يجب أن يُوصفا بطرق مختلفة.

    هذا هو الاختبار الذي يهم: لو أعطى البديلان نفس الأسماء، فإما أنهما
    نفس الطريق (وعلى `route_with_alternatives` أن يرفضه)، أو أن التسمية
    لا تميّز شيئاً ولا قيمة لها في الواجهة.
    """
    routes = compare_routes(*KHEMIS, *ALGER)
    assert len(routes) >= 2, "لم أجد بديلاً لأقارن به"

    described = [r for r in routes if r.waypoints]
    assert described, "لا مسار واحد له أسماء طرق — التسمية لا تعمل"
    if len(described) >= 2:
        assert described[0].waypoints != described[1].waypoints, (
            "بديلان بأسماء متطابقة رغم اختلاف مسارهما"
        )


@pytest.mark.slow
def test_waypoints_are_capped():
    """لا نعرض عشرين اسماً — ثلاثة تكفي لتمييز الطريق."""
    routes = compare_routes(*KHEMIS, *ALGER)
    for r in routes:
        assert len(r.waypoints) <= 3
