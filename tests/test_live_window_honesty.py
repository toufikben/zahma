"""حرّاس نافذة القياس الحي — «الآن» ليست «بعد ساعتين».

**العيب الحقيقي الذي يمنعه هذا الملف:** كان `departure_curve` يمرّر سرعة
اللحظة الحاضرة إلى تقدير رحلة تخرج بعد ساعتين أو ثلاث. النتيجة أن منحنى
الخروج يبدو مبنياً على قياس، بينما هو نسخة من اللحظة مكرّرة على الأفق
كله. نفس العيب كان قائماً في `estimate_route` عند طلب وقت مستقبلي.

**الفرق بين هذا وبين «تقدير جيد»:** التقدير الجيد يستعمل ملف التعريف
(«الثلاثاء 07:30 عادةً 22 دقيقة»). القياس الحي يقول «الآن 31 دقيقة».
استعمال الثاني للأول ليس تقديراً أدق، بل ادعاء معرفة لا نملكها.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from zahma.predict import engine
from zahma.predict.engine import (
    LIVE_APPLIES_WITHIN_MIN,
    LIVE_MAX_AGE_MIN,
    RouteEstimate,
    estimate_on_path,
    estimate_route,
)


@pytest.fixture(autouse=True)
def _no_db_collaborators(monkeypatch):
    """`estimate_route`/`estimate_on_path` تلامس القاعدة في عدة
    مواضع (day_type_of, calendar_flags, fetch_*, session_scope) حتى
    لمسارٍ فارغ. هذه الاختبارات تحرس نافذة القياس الحي، لا قاعدة
    البيانات — فنستبدل كل المتعاونين بـ fakes ثابتة، فيُشغَّل الملف في
    حزمة unit بلا PostGIS.

    بدون هذا، في CI: `psycopg.OperationalError: Connection refused`
    في 4 اختبارات — فيصبح CI أحمر رغم أن المنطق سليم.

    الاختبارات التي تتعمد مراقبة `fetch_live_speeds_bulk` تملك spy
    خاصاً بها — وsetattr الخاص بالاختبار يُنفَّذ بعد setattr الخاص
    بالـfixture في نفس monkeypatch، فيغلب spy الاختبار على الـfake.
    """
    import contextlib

    monkeypatch.setattr(engine, "day_type_of", lambda now=None: "workday")
    monkeypatch.setattr(
        engine, "calendar_flags",
        lambda now=None: {"is_ramadan": False, "is_school": True, "is_summer": False},
    )
    monkeypatch.setattr(engine, "weather_factor_now", lambda now=None: 1.0)
    monkeypatch.setattr(engine, "incident_penalty_for", lambda ids: (1.0, []))
    monkeypatch.setattr(engine, "fetch_live_speeds_bulk", lambda *a, **k: {})
    monkeypatch.setattr(engine, "fetch_profile_speeds_bulk", lambda *a, **k: {})
    monkeypatch.setattr(engine, "fetch_class_speeds_bulk", lambda *a, **k: {})
    monkeypatch.setattr(engine, "fetch_class_ratios_bulk", lambda *a, **k: {})

    class _R:
        def mappings(self):
            return self

        def all(self):
            return []

        def first(self):
            return None

    class _S:
        def execute(self, *a, **k):
            return _R()

    @contextlib.contextmanager
    def _fake_scope():
        yield _S()

    monkeypatch.setattr(engine, "session_scope", _fake_scope)


NOW = datetime(2026, 12, 2, 7, 0, tzinfo=UTC)


class TestWindowConstant:
    def test_window_is_small_and_declared(self):
        """نافذة صغيرة معلنة — لا «ساعة تقريباً» غامضة."""
        assert 0 < LIVE_APPLIES_WITHIN_MIN <= 30
        assert LIVE_APPLIES_WITHIN_MIN >= LIVE_MAX_AGE_MIN


class TestEstimateOnPathRespectsAllowLive:
    """`allow_live=False` يجب أن يمنع أي أساس حي — لا تقليل وزنه."""

    def _spy(self, monkeypatch) -> dict:
        """يعترض قراءة السرعات الحيّة ويعيد خريطة ثابتة."""
        calls = {"n": 0}

        def fake(now, max_age_min=10.0):  # noqa: ANN001
            calls["n"] += 1
            return {}

        monkeypatch.setattr(engine, "fetch_live_speeds_bulk", fake)
        return calls

    def test_allow_live_false_never_queries_live(self, monkeypatch):
        """**الأهم:** لا استعلام حي إطلاقاً، لا مجرد تجاهل النتيجة."""
        calls = self._spy(monkeypatch)

        # مسار وهمي: لا مقاطع ⇒ يعيد routable=False بلا لمس القاعدة.
        est = estimate_on_path([], when=NOW + timedelta(hours=2), now=NOW, allow_live=False)
        assert est.routable is False
        assert calls["n"] == 0, "قرأ قياساً حياً رغم allow_live=False"

    def test_allow_live_true_does_query(self, monkeypatch):
        """الطرف الآخر: النافذة القريبة تقرأ الحي فعلاً."""
        calls = self._spy(monkeypatch)
        estimate_on_path([], when=NOW, now=NOW, allow_live=True)
        assert calls["n"] == 1


class TestEstimateRouteWindow:
    """نفس الشرط في `estimate_route` — لا يُصلح في مكان ويُنسى في آخر."""

    def test_far_future_does_not_query_live(self, monkeypatch):
        calls = {"n": 0}

        def fake(now, max_age_min=10.0):  # noqa: ANN001
            calls["n"] += 1
            return {}

        monkeypatch.setattr(engine, "fetch_live_speeds_bulk", fake)

        # نمنع التوجيه الحقيقي: نكتفي بأن الاستدعاء لا يصل للحي.
        from zahma.predict.router import PathResult

        not_found = PathResult(seg_ids=[], length_m=0.0, found=False)
        monkeypatch.setattr(
            "zahma.predict.router.route", lambda *a, **k: not_found
        )
        monkeypatch.setattr(
            "zahma.predict.router.speeds_at", lambda **k: {}
        )

        est = estimate_route(
            36.7, 3.0, 36.75, 3.05,
            when=NOW + timedelta(hours=3), now=NOW,
        )
        assert est.routable is False
        assert calls["n"] == 0, "طلب مستقبل بثلاث ساعات قرأ قياس اللحظة"

    def test_near_now_queries_live(self, monkeypatch):
        calls = {"n": 0}

        def fake(now, max_age_min=10.0):  # noqa: ANN001
            calls["n"] += 1
            return {}

        monkeypatch.setattr(engine, "fetch_live_speeds_bulk", fake)

        from zahma.predict.router import PathResult

        not_found = PathResult(seg_ids=[], length_m=0.0, found=False)
        monkeypatch.setattr("zahma.predict.router.route", lambda *a, **k: not_found)
        monkeypatch.setattr("zahma.predict.router.speeds_at", lambda **k: {})

        estimate_route(36.7, 3.0, 36.75, 3.05, when=NOW, now=NOW)
        assert calls["n"] == 1


class TestFutureNeverClaimsMeasured:
    """مسار مستقبلي لا يجوز أن يخرج `data_state="measured"` بلا قياس."""

    def test_unroutable_future_is_unknown(self):
        e = RouteEstimate(
            duration_s=0.0, duration_p90_s=0.0, confidence=0.0, routable=False
        )
        assert e.data_state == "unknown"
        assert e.live_share == 0.0


class TestDepartureCurveWindow:
    """منحنى الخروج: النقاط البعيدة لا تُبنى على اللحظة."""

    def test_curve_marks_near_option_measured_far_estimated(self, monkeypatch):
        """نقطة 0 دقيقة يمكن أن تكون مقاسة، نقطة +120 مقدَّرة حتماً."""
        import zahma.predict.router as router_mod

        class _Path:
            found = True
            seg_ids = [1]

        monkeypatch.setattr(router_mod, "route", lambda *a, **k: _Path())
        monkeypatch.setattr(router_mod, "speeds_at", lambda **k: {})

        def fake_route(*a, **k):  # noqa: ANN001
            return RouteEstimate(
                duration_s=1200.0, duration_p90_s=1500.0, confidence=0.9,
                data_state="measured", live_share=1.0,
            )

        def fake_on_path(seg_ids, when, now=None, allow_live=True):  # noqa: ANN001
            # **السلوك المتوقع:** البعيد يُستدعى بـ allow_live=False.
            if allow_live:
                return RouteEstimate(
                    duration_s=1100.0, duration_p90_s=1300.0, confidence=0.9,
                    data_state="measured", live_share=1.0,
                )
            return RouteEstimate(
                duration_s=900.0, duration_p90_s=1200.0, confidence=0.6,
                data_state="estimated", live_share=0.0,
            )

        monkeypatch.setattr(engine, "estimate_route", fake_route)
        monkeypatch.setattr(engine, "estimate_on_path", fake_on_path)

        curve = engine.departure_curve(
            36.7, 3.0, 36.75, 3.05, horizon_min=180, step_min=15, now=NOW
        )
        assert curve
        assert curve[0].data_state == "measured"
        # كل نقطة تتجاوز النافذة يجب أن تكون مقدَّرة.
        far = [o for o in curve if (o.depart_at - NOW).total_seconds() / 60 > LIVE_APPLIES_WITHIN_MIN]
        assert far, "المنحنى لم يُنتج نقاطاً بعيدة"
        assert all(o.data_state == "estimated" for o in far), (
            "نافذة مستقبلية وُسمت مقاسة — القياس الحي تسرّب إلى المستقبل"
        )

    def test_curve_option_carries_state(self, monkeypatch):
        """كل نقطة تحمل حالتها — لا حالة واحدة للمنحنى."""
        from zahma.predict.engine import DepartureOption

        o = DepartureOption(
            depart_at=NOW, arrive_at=NOW + timedelta(minutes=20),
            duration_s=1200.0, duration_p90_s=1400.0,
            confidence=0.6, saving_vs_now_s=0.0, data_state="estimated",
        )
        assert o.data_state == "estimated"

