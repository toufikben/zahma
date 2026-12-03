"""اختبارات الـAPI — العقد بين المحرك والواجهة.

**لماذا اختبارات API لا اختبارات محرك فقط:** المحرك يمكن أن يكون صادقاً
والواجهة تكذب عليه. هذه الاختبارات تفحص ما يخرج فعلاً من HTTP: هل
`data_state` موجود؟ هل المسار غير القابل للتوجيه يعيد 200 مع سبب؟ هل
النقطة خارج التغطية تُقال لها الحقيقة؟

**ما لا تحتاجه هذه الاختبارات:** قاعدة بيانات حقيقية لكل حالة. نستعمل
`TestClient` مع محاكاة للدوال البطيئة، ونترك القاعدة للاختبارات المتكاملة
(`@pytest.mark.integration`).
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from zahma.api.app import app

client = TestClient(app)


class TestHealth:
    def test_health_reports_coverage_explicitly(self):
        """الصحة تكشف التغطية: من يقرأها يعرف النطاق بلا تخمين."""
        r = client.get("/api/health")
        assert r.status_code == 200
        j = r.json()
        assert j["service"] == "zahma"
        assert len(j["coverage"]["core_bbox"]) == 4
        assert len(j["coverage"]["pilot_bbox"]) == 4
        # النواة داخل المحور — علاقة ثابتة يجب أن تبقى.
        cs, cw, cn, ce = j["coverage"]["core_bbox"]
        ps, pw, pn, pe = j["coverage"]["pilot_bbox"]
        assert ps <= cs and pw <= cw and pn >= cn and pe >= ce

    def test_health_declares_whether_data_is_synthetic(self):
        """الصحة تكشف مصدر الأرقام: اصطناعي أم مقيس.

        بلا هذا الحقل يقرأ المراجع أرقاماً ويظنها قياساً. إعلان الوسم
        في أول نقطة يفتحها أي أحد يجعل السؤال مطروحاً قبل أن يُطرح.
        """
        j = client.get("/api/health").json()
        assert "profiles_synthetic" in j
        assert isinstance(j["profiles_synthetic"], bool)

    def test_health_never_claims_db_ok_without_checking(self):
        """`db` موجود دائماً، لكن `ok` صادق."""
        j = client.get("/api/health").json()
        assert "db" in j
        assert isinstance(j["db"]["ok"], bool)


class TestCoverage:
    @pytest.mark.parametrize(
        "lat,lon,expected",
        [
            (36.7763, 3.0582, "core"),      # الجزائر العاصمة
            (36.2560, 2.2206, "pilot"),     # خميس مليانة
            (36.1587, 2.0843, "pilot"),     # عين الدفلى
            (33.0000, 3.0000, "outside"),   # الصحراء
            (48.8566, 2.3522, "outside"),   # باريس
        ],
    )
    def test_coverage_classification(self, lat, lon, expected):
        r = client.get(f"/api/coverage?lat={lat}&lon={lon}")
        assert r.status_code == 200
        assert r.json()["area"] == expected

    def test_outside_has_its_own_message_not_an_error(self):
        """«خارج التغطية» ليست خطأ 404 — ليست معرفة، وهذا جواب."""
        j = client.get("/api/coverage?lat=33.0&lon=3.0").json()
        assert j["area"] == "outside"
        assert "لا ندّعي" in j["message"] or "خارج" in j["message"]

    def test_invalid_coordinates_are_rejected(self):
        r = client.get("/api/coverage?lat=999&lon=3.0")
        assert r.status_code == 422


class TestPlaces:
    def test_places_keep_the_pilot_towns(self):
        """بلدات المحور الأربع تبقى موجودة — هي أول سوق.

        كان هذا الاختبار يطلب `== 4` بالضبط، وهو ما يثبّت العطل: الشاشة
        الأولى كانت تعرض أربع بلدات فقط، فمن يفتح التطبيق في العاصمة لا
        يجد مدينته. القائمة الآن 4 بلدات + 30 محوراً نواتيّاً محقّقاً.
        العقد الصحيح ليس «أربعة فقط» بل «الأربعة موجودة».
        """
        j = client.get("/api/places").json()
        labels = [p["label"] for p in j["places"]]
        assert any("خميس" in x for x in labels)
        assert any("الجزائر" in x for x in labels)
        pilots = [p for p in j["places"] if p.get("kind") == "pilot"]
        assert len(pilots) == 4, f"بلدات المحور تغيّرت: {[p['label'] for p in pilots]}"

    def test_places_include_algiers_hubs(self):
        """العاصمة موجودة في القائمة — لا بلدات المحور فقط."""
        from zahma.graph.corridors import HUBS_CORE

        labels = {p["label"] for p in client.get("/api/places").json()["places"]}
        assert "باب الزوار" in labels
        assert len(labels) >= len(HUBS_CORE)

    def test_places_are_inside_pilot_bbox(self):
        """نقطة في القائمة لكنها خارج النطاق = واجهة تعرض خياراً لا يعمل."""
        from zahma.config import in_bbox, PILOT_BBOX

        for p in client.get("/api/places").json()["places"]:
            assert in_bbox(p["lat"], p["lon"], PILOT_BBOX), p["label"]


class TestEstimateHonesty:
    """**جوهر المنتج:** كل استجابة تحمل تصنيفها."""

    def test_unroutable_returns_200_with_reason(self, monkeypatch):
        """نقطة خارج الشبكة ليست خطأ عميل — هي «لا أعرف»."""
        from zahma.predict.engine import RouteEstimate

        def fake(*a: Any, **k: Any) -> RouteEstimate:
            return RouteEstimate(
                duration_s=0.0, duration_p90_s=0.0, confidence=0.0,
                routable=False, warnings=["النقطة خارج الشبكة"],
            )

        monkeypatch.setattr("zahma.predict.engine.estimate_route", fake)
        r = client.post(
            "/api/estimate",
            json={
                "origin": {"lat": 36.5, "lon": 2.5},
                "destination": {"lat": 36.7, "lon": 3.0},
            },
        )
        assert r.status_code == 200
        j = r.json()
        assert j["routable"] is False
        assert j["data_state"] == "unknown"
        assert j["warnings"]

    def test_every_estimate_carries_state_and_share(self, monkeypatch):
        """لا استجابة بلا `data_state` و`live_share` — ولو كانت 0."""
        from zahma.predict.engine import RouteEstimate

        monkeypatch.setattr(
            "zahma.predict.engine.estimate_route",
            lambda *a, **k: RouteEstimate(
                duration_s=600.0, duration_p90_s=720.0, confidence=0.6,
                data_state="estimated", live_share=0.0,
            ),
        )
        j = client.post(
            "/api/estimate",
            json={
                "origin": {"lat": 36.5, "lon": 2.5},
                "destination": {"lat": 36.7, "lon": 3.0},
            },
        ).json()
        assert j["data_state"] in {"measured", "estimated", "unknown"}
        assert "data_state_label" in j
        assert isinstance(j["live_share"], float)
        assert "oldest_live_age_min" in j

    def test_engine_failure_is_503_not_fake_number(self, monkeypatch):
        """فشل المحرك لا يُزيَّن برقم. 503 مع سبب صريح."""

        def boom(*a: Any, **k: Any):
            raise RuntimeError("db down")

        monkeypatch.setattr("zahma.predict.engine.estimate_route", boom)
        r = client.post(
            "/api/estimate",
            json={
                "origin": {"lat": 36.5, "lon": 2.5},
                "destination": {"lat": 36.7, "lon": 3.0},
            },
        )
        assert r.status_code == 503
        assert r.json()["detail"]["error"] == "engine_unavailable"

    def test_bad_body_is_422(self):
        r = client.post("/api/estimate", json={"origin": {"lat": 999, "lon": 3}})
        assert r.status_code == 422


class TestDepartureHonesty:
    def test_empty_curve_is_unknown_not_zero(self, monkeypatch):
        """منحنى فارغ = «لا نعرف»، لا «مدة صفر»."""
        monkeypatch.setattr("zahma.predict.engine.departure_curve", lambda *a, **k: [])
        j = client.post(
            "/api/departure",
            json={
                "origin": {"lat": 36.5, "lon": 2.5},
                "destination": {"lat": 36.7, "lon": 3.0},
            },
        ).json()
        assert j["routable"] is False
        assert j["data_state"] == "unknown"
        assert j["options"] == []
        assert j["best"] is None

    def test_departure_engine_failure_is_503(self, monkeypatch):
        """فشل حساب المنحنى 503 صريح — لا `routable:false` يُقرأ كجهلنا.

        كان هذا الفرع موجوداً في الخادم بلا اختبار، والواجهة لا تفحص
        رمزه: 503 يُترجم إلى «لا نعرف هذه الرحلة» فيتوقف المستخدم عن
        محاولة كانت ستنجح. الاختبار يثبّت الطرفين: الخادم يقول 503،
        والواجهة (`test_pwa_integrity`) تفحص الرمز.
        """

        def boom(*a: Any, **k: Any):
            raise RuntimeError("db down")

        monkeypatch.setattr("zahma.predict.engine.departure_curve", boom)
        r = client.post(
            "/api/departure",
            json={
                "origin": {"lat": 36.5, "lon": 2.5},
                "destination": {"lat": 36.7, "lon": 3.0},
            },
        )
        assert r.status_code == 503
        assert r.json()["detail"]["error"] == "engine_unavailable"
        # ولا حقل `routable` في الرد: لا شيء يُقرأ كحكم على الطريق
        assert "routable" not in r.json()

    def test_horizon_is_capped(self):
        """أفق 100 يوم مرفوض — الحد معلن."""
        r = client.post(
            "/api/departure",
            json={
                "origin": {"lat": 36.5, "lon": 2.5},
                "destination": {"lat": 36.7, "lon": 3.0},
                "horizon_min": 100_000,
            },
        )
        assert r.status_code == 422


class TestFrontendContract:
    def test_index_is_arabic_rtl(self):
        """الواجهة عربية من اليمين لليسار من أول سطر — لا إضافة لاحقة."""
        r = client.get("/")
        assert r.status_code == 200
        html = r.text
        assert 'lang="ar"' in html
        assert 'dir="rtl"' in html

    def test_frontend_never_promises_live_state(self):
        """الواجهة نفسها لا يجوز أن تدّعي «الآن»."""
        html = client.get("/").text
        # الصياغة المسموحة: نفي صريح. الممنوع: وعد بحالة آنية.
        assert "لا من حالة الطريق الآن" in html or "نمط أسبوعي" in html

    def test_manifest_is_valid_json(self):
        r = client.get("/manifest.webmanifest")
        assert r.status_code == 200
        j = r.json()
        assert j["dir"] == "rtl"
        assert j["lang"] == "ar"
