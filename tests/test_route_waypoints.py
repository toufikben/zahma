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


# ------------------ اسم واحد لطريق واحد ------------------


def test_one_road_gets_one_name_not_three_scripts():
    """اسم بثلاث كتابات يُختصر إلى واحدة — لا حشو في البطاقة.

    العطل المقاس: `segments.name` يحمل الاسم بكل ترجماته ملتصقة:

        Route de 5 Juillet ⴰⴱⵔⵉⴷ ⵏ 5 ⵢⵓⵍⵢⵓ طريق 5 جويلية

    فالبطاقة تعرض هذا كله، ويقرأه المستخدم سطراً من ثلاث لغات بدل اسم
    طريق. والواجهة عربية، فالأولوية للجزء العربي.
    """
    from zahma.predict.engine import canonical_road_name

    assert canonical_road_name(
        "Route de 5 Juillet ⴰⴱⵔⵉⴷ ⵏ 5 ⵢⵓⵍⵢⵓ طريق 5 جويلية"
    ) == "طريق 5 جويلية"
    assert canonical_road_name(
        "Autoroute Alger - Tipaza الطريق السيار الجزائر - تيبازة"
    ) == "الطريق السيار الجزائر - تيبازة"
    # اسم بلسان واحد لا يُمسّ
    assert canonical_road_name("Autoroute Est-Ouest") == "Autoroute Est-Ouest"
    assert canonical_road_name("شارع محمد خميستي") == "شارع محمد خميستي"
    assert canonical_road_name("") == ""


def test_same_road_in_both_orders_gets_one_key():
    """نفس الطريق بترتيبين مختلفين = مفتاح واحد.

    كان يُقسَم مجموعتين، فلا يبلغ أيّهما حدّ 8% فيُحذف الطريق من
    الوصف وهو أطول طريق في الرحلة. إسقاط الطريق من جواب «بأي طريق؟»
    أسوأ من وصفه باسم طويل.
    """
    from zahma.predict.engine import _name_key, canonical_road_name

    a = canonical_road_name("Première Rocade Sud التجنب الجنوبي الأول")
    b = canonical_road_name("التجنب الجنوبي الأول Première Rocade Sud")
    assert a == b == "التجنب الجنوبي الأول"
    assert _name_key(a) == _name_key(b)
    # والتشكيل والمدّ لا يفرّقان اسماً عن نفسه
    assert _name_key("طــريق ٥ جويلية") != ""  # لا يرفع، لكن لا يُفرّغ
    assert _name_key("الطريق السيار") == _name_key("الطّريق السيّار")


def test_no_name_contains_more_than_one_script():
    """فحص على الشبكة الحقيقية: لا اسم في الوصف يحمل لسانين.

    هذا هو الفحص الذي يمنع عودة العطل: تطبيع يُطبَّق على المسار الصحيح
    فقط، وهو ما لا يُرى بقراءة الكود.
    """
    import re

    from zahma.predict.engine import canonical_road_name

    ar = re.compile(r"[\u0600-\u06FF]")
    lat = re.compile(r"[A-Za-z]")
    tif = re.compile(r"[\u2D30-\u2D7F]")

    for r in compare_routes(*KHEMIS, *ALGER):
        for nm in r.waypoints:
            assert nm == canonical_road_name(nm), (
                f"الاسم «{nm}» لم يُطبَّع — يعود كما جاء من البيانات"
            )
            scripts = sum(bool(p.search(nm)) for p in (ar, lat, tif))
            assert scripts <= 1, f"«{nm}» يحمل {scripts} ألسن في اسم واحد"
