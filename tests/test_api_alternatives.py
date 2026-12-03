"""عقد الـAPI للمسارات البديلة — الشكل الذي تعتمده الواجهة.

الواجهة تقرأ `alternatives` و`alternatives_note` و`is_primary`. أي تغيير
في هذه الأسماء يكسر الشاشة بلا خطأ خلفي — الاختبار يثبّت العقد.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from zahma.db import session_scope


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

KHEMIS = {"lat": 36.256, "lon": 2.2206}
ALGER = {"lat": 36.7700561, "lon": 3.0553706}


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    from zahma.api.app import app

    return TestClient(app)


@pytest.mark.slow
def test_alternatives_payload_shape(client):
    r = client.post(
        "/api/estimate",
        json={"origin": KHEMIS, "destination": ALGER, "alternatives": True},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["routable"]

    alts = d["alternatives"]
    assert len(alts) >= 1
    assert d["alternatives_n"] == len(alts)

    for a in alts:
        # الحقول التي تقرأها الواجهة حرفياً
        for key in (
            "duration_min", "segments_n", "data_state",
            "data_state_label", "live_share", "is_primary",
        ):
            assert key in a, f"حقل مفقود من البديل: {key}"

    # الأساسي واحد فقط، والأسرع أولاً
    assert sum(1 for a in alts if a["is_primary"]) == 1
    durs = [a["duration_min"] for a in alts]
    assert durs == sorted(durs), f"البدائل غير مرتّبة: {durs}"


@pytest.mark.slow
def test_alternatives_off_by_default(client):
    """الطلب العادي لا يحمل بدائل — لا نحمّل المستخدم كلفة سؤال لم يسأله."""
    r = client.post("/api/estimate", json={"origin": KHEMIS, "destination": ALGER})
    d = r.json()
    assert "alternatives" not in d


@pytest.mark.slow
def test_no_fake_alternative_when_none_exists(client):
    """حين لا يوجد بديل مختلف، نقول ذلك — ولا نختلق واحداً."""
    r = client.post(
        "/api/estimate",
        json={
            "origin": {"lat": 36.7700561, "lon": 3.0553706},
            "destination": {"lat": 36.7725, "lon": 3.0600},
            "alternatives": True,
        },
    )
    d = r.json()
    if d["alternatives_n"] == 1:
        assert d.get("alternatives_note"), (
            "بديل واحد بلا تفسير — الفراغ يُقرأ كعطل لا كحقيقة عن الشبكة"
        )
    else:
        for a in d["alternatives"][1:]:
            assert not a["is_primary"]


@pytest.mark.slow
def test_alternatives_agree_with_single_estimate(client):
    """أسرع طريق في المقارنة = نتيجة الطلب المفرد. تناقضهما كذب."""
    single = client.post(
        "/api/estimate", json={"origin": KHEMIS, "destination": ALGER}
    ).json()
    multi = client.post(
        "/api/estimate",
        json={"origin": KHEMIS, "destination": ALGER, "alternatives": True},
    ).json()
    best = multi["alternatives"][0]
    assert abs(single["duration_min"] - best["duration_min"]) < 1.0, (
        f"طلب مفرد {single['duration_min']} ضد {best['duration_min']} في المقارنة"
    )

@pytest.mark.slow
def test_no_alternative_duplicates_the_primary(client):
    """لا بديل بنفس مدة الأساسي ونفس أسماء طريقه.

    العطل المقاس: الرد حمل بديلين، أولهما 140.5 دقيقة وأسماء
    «Autoroute Est-Ouest ← Autoroute Nord-Sud» — أي المسار الأساسي
    نفسه. `compare_routes` تفرزه أولاً لأنه الأسرع، فيصل إلى الواجهة
    صفاً أول. الرقم يمرّر أي فحص «هل البديل موجود»، لكنه لا يميّز
    شيئاً، ولا وجود لبديل حقيقي حينها إلا الثاني.
    """
    d = client.post(
        "/api/estimate",
        json={"origin": KHEMIS, "destination": ALGER, "alternatives": True},
    ).json()
    alts = d["alternatives"]
    primary = [a for a in alts if a["is_primary"]]
    assert len(primary) == 1
    p = primary[0]
    for a in alts:
        if a is p:
            continue
        same_time = abs(a["duration_min"] - p["duration_min"]) < 0.6
        same_route = a["waypoints"] == p["waypoints"] and a["waypoints"]
        assert not (same_time and same_route), (
            f"بديل مكرر: {a['duration_min']} دقيقة و{a['waypoints']} — "
            "هذا هو الأساسي لا بديلاً عنه"
        )


@pytest.mark.slow
def test_alternatives_carry_road_names(client):
    """كل بديل يحمل `waypoints` — والعقد يفرّق «لا اسم» عن «حقل غائب».

    `waypoints: []` تعني «ممر بلا اسم معروف في بياناتنا»، وهذا صادق:
    10.6% فقط من مقاطع الشبكة مسمّاة. الحقل الغائب كان سيعني «الواجهة
    القديمة»، وهو فرق لا يراه المستخدم لكن يراه من يقرأ العقد.
    """
    r = client.post(
        "/api/estimate",
        json={"origin": KHEMIS, "destination": ALGER, "alternatives": True},
    )
    assert r.status_code == 200
    alts = r.json()["alternatives"]
    assert alts
    for a in alts:
        assert "waypoints" in a, "العقد لا يحمل أسماء الطرق"
        assert isinstance(a["waypoints"], list)

    # على هذا الزوج نعرف فعلياً أن الممرين مسمّيان ومختلفان — وهذا ما
    # يجعل الفحص معنىً لا شكلًا.
    named = [a for a in alts if a["waypoints"]]
    assert named, "لا مسار واحد مسمّى على محور معروف الأسماء"
    if len(named) >= 2:
        assert named[0]["waypoints"] != named[1]["waypoints"]
