"""لوحة القرار الهجينة موصولة بالـAPI — العقد الذي يراه المستخدم.

الاختبارات النقية (بوابة غوغل، سقف البلاغات) في
test_hybrid_foundation.py. هنا نختبر أن اللوحة تصل فعلاً:
أزمنة موسومة المصدر، أزرار طرقي بأسمائها، وغوغل مقفل بلا موافقة/
ترخيص — وأرقامنا تعمل كلياً بدونه.

البلاغات: مغلقة افتراضياً بقفلين — الاختبار يثبت الرفض الصريح بدل
أن يفترض أن أحداً لن يفعّلها صدفة.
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


def _decision(client, **extra):
    body = {
        "origin": KHEMIS,
        "destination": ALGER,
        "at": "2026-12-03T07:00:00+01:00",
    }
    body.update(extra)
    r = client.post("/api/decision", json=body)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.slow
def test_panel_times_and_routes_without_google(client):
    """بلا طلب غوغل: لوحة كاملة بنمطنا، وأزرار طرق بأسماء حقيقية."""
    j = _decision(client)
    assert j["routable"] is True
    assert j["google"]["status"] == "not_wanted"
    assert len(j["times"]) >= 3
    for t in j["times"]:
        assert t["google"] is None
        assert t["ours"]["duration_min"] > 0
        assert t["ours"]["data_state_label"]
    assert j["routes"], "لا أزرار طرق في اللوحة"
    assert any(r.get("waypoints") for r in j["routes"]), "لا اسم طريق واحد معروف"
    # هندسة خريطتنا تصل مع كل زر طريق
    assert all("geometry" in r for r in j["routes"])


@pytest.mark.slow
def test_google_requires_explicit_consent(client):
    """طلب بلا موافقة صريحة ⇒ لا إرسال، وحالة معلنة لا صمت."""
    j = _decision(client, want_google=True, consent=False)
    assert j["google"]["status"] == "consent_required"
    assert all(t["google"] is None for t in j["times"])


@pytest.mark.slow
def test_google_disabled_until_flags_and_key(client):
    """موافقة بلا بوابات إعدادات ⇒ disabled معلن، وأرقامنا تعمل."""
    j = _decision(client, want_google=True, consent=True)
    # الافتراضي في CI/الجهاز: القفلان False. إن فُعّلا محلياً يتغير
    # الشرط — الحارس الحقيقي أن الحالة ليست ok بلا مفتاح صالح.
    assert j["google"]["status"] in ("disabled", "unavailable")
    assert all(t["google"] is None for t in j["times"])
    assert j["times"], "اللوحة يجب أن تعمل بنمطنا حتى وغوغل معطّل"


@pytest.mark.slow
def test_reports_disabled_by_default(client):
    """البلاغات مقفلة افتراضياً بقفلين — رفض صريح 503."""
    r = client.post(
        "/api/report",
        json={"lat": 36.7, "lon": 3.05, "kind": "accident"},
    )
    assert r.status_code == 503, r.text
    assert r.json()["detail"]["error"] == "user_reports_disabled"


@pytest.mark.slow
def test_report_kind_validated(client):
    """نوع حدث مخترع لا يدخل قاعدتنا — التحقق عند الحدّ."""
    r = client.post(
        "/api/report",
        json={"lat": 36.7, "lon": 3.05, "kind": "aliens"},
    )
    assert r.status_code == 422
