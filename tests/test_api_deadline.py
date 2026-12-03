"""الموعد موصولاً بالـAPI: العقد الذي يراه المستخدم، لا الدالة وحدها.

`test_latest_departure.py` يختبر المنطق معزولاً. هذا الملف يختبر أن
المنطق يصل فعلاً إلى الاستجابة — لأن العطل الأصلي كان أن الدالة صحيحة
ومكتوبة ومُختبَرة، ولا شيء يستدعيها.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from zahma.db import session_scope

KHEMIS = {"lat": 36.256, "lon": 2.2206}
ALGER = {"lat": 36.7700561, "lon": 3.0553706}


def _db_available() -> bool:
    try:
        with session_scope() as s:
            s.execute(text("SELECT 1 FROM segments LIMIT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="قاعدة البيانات غير متاحة")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    from zahma.api.app import app

    return TestClient(app)


def _departure(client, **extra):
    body = {
        "origin": KHEMIS,
        "destination": ALGER,
        "at": "2026-12-03T07:00:00+01:00",
        "horizon_min": 240,
        "step_min": 15,
    }
    body.update(extra)
    r = client.post("/api/departure", json=body)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.slow
def test_deadline_produces_latest_departure(client):
    """موعد داخل المنحنى يُنتج آخر خروج صالحاً، مع أساس p90 صريح."""
    from datetime import datetime

    j = _departure(client, deadline="2026-12-03T11:30:00+01:00")
    ld = j["latest_departure"]
    assert ld is not None, "الموعد أُرسل ولم يُحسب له شيء — الصلة مقطوعة"
    assert ld["basis"] == "p90", "الوعد يجب أن يكون بهامش 80% لا 50%"
    assert ld["duration_p90_min"] >= ld["duration_min"]

    # **الوعد الحقيقي: الوصول بـp90 يسبق الموعد.** فحص p50 وحده يسمح
    # بجواب يفي بالوعد لنصف الرحلات فقط — وهو بالضبط ما نتجنّبه.
    arrive = datetime.fromisoformat(ld["arrive_at"])
    deadline = datetime.fromisoformat(ld["deadline"])
    slack = (ld["duration_p90_min"] - ld["duration_min"]) * 60
    assert (deadline - arrive).total_seconds() >= slack - 60, (
        "الوصول بـp90 يتجاوز الموعد — الوعد كاذب لخمس الرحلات"
    )


@pytest.mark.slow
def test_no_deadline_no_answer(client):
    """بلا موعد لا سؤال: الحقل يبقى غائباً لا صفراً ولا «الآن»."""
    j = _departure(client)
    assert j["latest_departure"] is None


@pytest.mark.slow
def test_deadline_beyond_curve_is_refused(client):
    """موعد خارج أفق المنحنى: اعتراف بالجهل، لا رقم من الحافة."""
    j = _departure(client, deadline="2026-12-05T09:00:00+01:00")
    assert j["latest_departure"] is None, (
        "المنحنى لا يغطي الموعد، فأي رقم هنا هو تخمين من حافة البيانات"
    )


@pytest.mark.slow
def test_deadline_does_not_change_the_curve(client):
    """إضافة موعد لا تغيّر توصية الخروج — سؤالان مختلفان، منحنى واحد."""
    with_dl = _departure(client, deadline="2026-12-03T12:00:00+01:00")
    without = _departure(client)
    assert [o["depart_at"] for o in with_dl["options"]] == [
        o["depart_at"] for o in without["options"]
    ]
    assert with_dl["best"]["depart_at"] == without["best"]["depart_at"]

@pytest.mark.slow
def test_reason_is_too_late_for_impossible_window(client):
    """موعد أقرب من أقصر رحلة: `too_late`، لا `beyond_curve`.

    القياس الحقيقي: خروج 07:00، موعد 09:00، منحنى يمتد خمس ساعات وأقرب
    وصول 09:20. المنحنى يغطي الموعد تماماً، فـ«وسّع الأفق» نصيحة خاطئة.
    """
    j = _departure(client, deadline="2026-12-03T08:00:00+01:00")
    assert j["latest_departure"] is None
    assert j["latest_departure_reason"] == "too_late"
    # وللدقة: المنحنى يمتد فعلاً إلى ما بعد الموعد — هذا سبب التمييز
    assert len(j["options"]) > 1
    assert max(o["depart_at"] for o in j["options"]) > "2026-12-03T08:00"


@pytest.mark.slow
def test_reason_is_beyond_curve_for_far_deadline(client):
    j = _departure(client, deadline="2026-12-05T09:00:00+01:00")
    assert j["latest_departure"] is None
    assert j["latest_departure_reason"] == "beyond_curve"


@pytest.mark.slow
def test_reason_is_found_when_answer_exists(client):
    j = _departure(client, deadline="2026-12-03T13:00:00+01:00")
    assert j["latest_departure"] is not None
    assert j["latest_departure_reason"] == "found"


@pytest.mark.slow
def test_no_deadline_has_no_reason(client):
    j = _departure(client)
    assert j["latest_departure"] is None
    assert j["latest_departure_reason"] is None


@pytest.mark.slow
def test_times_are_always_algiers_regardless_of_input_offset(client):
    """التوقيت المُعاد بتوقيت الجزائر، مهما أرسل العميل.

    العطل المقاس: الواجهة ترسل `at` بصيغة `...Z` (من `toISOString()`),
    والخادم يعيد `depart_at` بنفس المنطقة `+00:00`. والواجهة تقتطع النص:

        أُدخل 07:30 → أُرسل 06:30Z → أُعيد «06:30+00:00» → عُرض 06:30

    كل ساعة في التطبيق كانت متأخرة ساعة كاملة عن ساعة المستخدم. تطبيق
    يعطي مواعيد بتوقيت آخر أسوأ من تطبيق لا يعطي مواعيد.

    الاختبار يرسل نفس اللحظة بصيغتين مختلفتين ويطلب نفس العرض: التوحيد
    في الخادم لأن العميل ليس مصدر الحقيقة للتوقيت.
    """
    z = _departure(client, at="2026-12-03T06:00:00.000Z")
    plus = _departure(client, at="2026-12-03T07:00:00+01:00")

    assert z["options"][0]["depart_at"] == plus["options"][0]["depart_at"], (
        "نفس اللحظة بصيغتين أعطت عرضين مختلفين — عطل التوقيت عاد"
    )
    # وللدقة: 07:00 بتوقيت الجزائر، لا 06:00
    assert z["options"][0]["depart_at"].startswith("2026-12-03T07:00"), (
        f"العرض {z['options'][0]['depart_at']} — يجب أن يكون بتوقيت الجزائر"
    )
    # والإزاحة معلنة صراحةً، والواجهة تقتطع النص فهي لا تقرأ الإزاحة
    assert z["options"][0]["depart_at"].endswith("+01:00")


@pytest.mark.slow
def test_deadline_echo_is_algiers_too(client):
    """حقل `deadline` في الرد بتوقيت الجزائر أيضاً.

    خلل التوقيت لو بقي هنا وحده لقال المستخدم «لماذا الوقت صحيح في
    المنحنى وخاطئ في الموعد؟» — وهو أسوأ من الخطأ الشامل.
    """
    j = _departure(
        client,
        at="2026-12-03T06:00:00.000Z",
        deadline="2026-12-03T11:00:00.000Z",
    )
    ld = j["latest_departure"]
    assert ld is not None, "لا خروج صالح في هذا النافذة — الاختبار لا يفحص شيئاً"
    # الموعد نفسه يُعاد بتوقيت الجزائر، لا بتوقيت الطلب
    assert ld["deadline"].startswith("2026-12-03T12:00")
    assert ld["deadline"].endswith("+01:00")
    assert ld["depart_at"].endswith("+01:00")
    assert ld["arrive_at"].endswith("+01:00")
