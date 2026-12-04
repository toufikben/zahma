"""حرّاس على `data_state` و`w_live` — الصدق بالبناء لا بالانتباه.

**لماذا هذا الملف:** `RouteEstimate` كان يحمل `confidence` و`basis_counts`
فقط. أي واجهة تنسى فحصهما تعرض تنبؤاً على أنه قياس. حقل `data_state`
الصريح يجعل ذلك مستحيلاً — لكن فقط إذا كان الحساب نفسه صحيحاً. هذه
الاختبارات تحرس الحساب، لا وجود الحقل.
"""

from __future__ import annotations

import pytest

from zahma.predict.engine import (
    LIVE_FADE_MIN,
    MEASURED_SHARE_MIN,
    SegmentEstimate,
    _aggregate,
    w_live,
)
from datetime import UTC, datetime


@pytest.fixture(autouse=True)
def _pure_aggregate(monkeypatch):
    """`_aggregate` يستدعي `weather_factor_now` و`incident_penalty_for`،
    وكلاهما يفتح جلسة قاعدة. هذه الاختبارات تحرس منطق التجميع نفسه،
    لا عامل الطقس — فنستبدلهما بقيمة ثابتة، فيُشغَّل هذا الملف في
    حزمة unit في CI (بلا PostGIS) كما يجب.

    بدون هذا: في CI، `psycopg.OperationalError: Connection refused`
    في 7 اختبارات «نقية» — فيصبح CI أحمر بلا أن يتغيّر أي منطق.
    """
    import zahma.predict.engine as engine

    monkeypatch.setattr(engine, "weather_factor_now", lambda now=None: 1.0)
    monkeypatch.setattr(engine, "incident_penalty_for", lambda ids: (1.0, []))


def _seg(basis: str, state: str, conf: float = 0.6, age: float | None = None) -> SegmentEstimate:
    return SegmentEstimate(
        segment_id=1, length_m=100.0, speed_kmh=40.0, duration_s=9.0,
        basis=basis, confidence=conf, data_state=state, age_min=age,
    )


NOW = datetime(2026, 12, 2, 8, 0, tzinfo=UTC)


class TestLiveWeight:
    """w_live(t) = max(0, 1 - t/120) — معلنة، رتيبة، وتصل للصفر."""

    def test_known_points(self):
        assert w_live(0) == pytest.approx(1.0)
        assert w_live(60) == pytest.approx(0.5)
        assert w_live(120) == pytest.approx(0.0)

    def test_flat_zero_after_horizon(self):
        """بعد 120 دقيقة الوزن صفر — لا وزن صغير «يبقى للأبد»."""
        assert w_live(121) == 0.0
        assert w_live(10_000) == 0.0

    def test_negative_age_counts_as_fresh(self):
        """عمر سالب (ساعة متقدمة) لا يُكافأ بوزن أكبر من 1."""
        assert w_live(-5) == 1.0

    def test_monotonic(self):
        ages = [0, 15, 30, 45, 60, 75, 90, 105, 119]
        weights = [w_live(a) for a in ages]
        assert weights == sorted(weights, reverse=True)


class TestAggregateDataState:
    """حالة المسار تُشتق من نسبة المقاطع المقاسة فعلاً."""

    def test_all_freeflow_is_unknown(self):
        est = _aggregate([_seg("freeflow", "unknown", 0.3) for _ in range(5)], NOW)
        assert est.data_state == "unknown"
        assert est.live_share == 0.0

    def test_all_profile_is_estimated_not_measured(self):
        """ملف تعريف جيد لا يجعل المسار «مقاساً»."""
        est = _aggregate([_seg("profile", "estimated", 0.6) for _ in range(5)], NOW)
        assert est.data_state == "estimated"
        assert est.live_share == 0.0

    def test_mostly_live_is_measured(self):
        n = 10
        need = int(MEASURED_SHARE_MIN * n + 0.999)
        segs = [_seg("live", "measured", 0.9, age=3.0) for _ in range(need)]
        segs += [_seg("profile", "estimated", 0.6) for _ in range(n - need)]
        est = _aggregate(segs, NOW)
        assert est.data_state == "measured"
        assert est.live_share >= MEASURED_SHARE_MIN

    def test_just_below_threshold_is_estimated(self):
        """حدّ العتبة يُحترم من الجهتين — لا تقريب كسول."""
        n = 10
        below = int(MEASURED_SHARE_MIN * n) - 1
        segs = [_seg("live", "measured", 0.9, age=3.0) for _ in range(below)]
        segs += [_seg("profile", "estimated", 0.6) for _ in range(n - below)]
        est = _aggregate(segs, NOW)
        assert est.live_share < MEASURED_SHARE_MIN
        assert est.data_state == "estimated"

    def test_oldest_live_age_reported(self):
        segs = [_seg("live", "measured", 0.9, age=2.0), _seg("live", "measured", 0.9, age=7.0)]
        est = _aggregate(segs, NOW)
        assert est.oldest_live_age_min == pytest.approx(7.0)

    def test_no_live_means_no_age(self):
        est = _aggregate([_seg("profile", "estimated", 0.6)], NOW)
        assert est.oldest_live_age_min is None

    def test_empty_estimate_is_unknown(self):
        est = _aggregate([], NOW)
        assert est.data_state == "unknown"
        assert est.live_share == 0.0


class TestUnroutableNeverMeasured:
    """`routable=False` يجب أن يمنع أي ادعاء معرفة."""

    def test_default_route_estimate_is_not_measured(self):
        from zahma.predict.engine import RouteEstimate

        e = RouteEstimate(duration_s=0.0, duration_p90_s=0.0, confidence=0.0, routable=False)
        assert e.data_state == "unknown"
        assert e.live_share == 0.0
        assert e.oldest_live_age_min is None
