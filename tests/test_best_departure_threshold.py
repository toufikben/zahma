"""«اخرج الآن» يجب أن تكون توصية حقيقية، لا argmin على أرقام متقاربة.

العطل الذي منع هذا الملف:

`best_departure` كان `min(usable, key=lambda c: c.duration_s)` بلا أي حدّ
أدنى للفرق. القياس الفعلي على خميس مليانة ← الجزائر العاصمة:

    22:12  →  78.9 دقيقة
    01:12  →  78.7 دقيقة   ← «الأفضل»

تطبيق يقترح على سائقه أن يؤجّل رحلته ثلاث ساعات ليربح **12 ثانية** يخدعه
برقم يبدو دقيقاً. الدقة هنا ليست في الحساب بل في اختراع فرق لا وجود له:
ضجيج النموذج أوسع من الفارق بمئات الأضعاف.

هذه الاختبارات تثبّت أن التوصية تحتاج فارقاً يستحق، وأن «الآن» نتيجة
صحيحة ومعلنة — لا تراجعاً.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from zahma.predict.engine import DepartureOption, best_departure

T0 = datetime(2026, 12, 2, 22, 0, tzinfo=UTC)


def _opt(minutes: float, at_min: int, conf: float = 0.9, p90: float | None = None):
    depart = T0 + timedelta(minutes=at_min)
    return DepartureOption(
        depart_at=depart,
        arrive_at=depart + timedelta(seconds=minutes * 60),
        duration_s=minutes * 60,
        duration_p90_s=(p90 or minutes * 1.2) * 60,
        confidence=conf,
        saving_vs_now_s=0.0,
        data_state="estimated",
    )


def test_twelve_second_gain_is_not_a_reason_to_wait_three_hours():
    """الحالة الحقيقية التي كشفت العطل: 0.2 دقيقة بعد 3 ساعات."""
    curve = [_opt(78.9, 12), _opt(78.7, 192)]
    best = best_departure(curve)
    assert best is not None
    assert best.depart_at == curve[0].depart_at, (
        "التوصية أرجأت الرحلة 3 ساعات مقابل 12 ثانية"
    )


def test_real_gain_moves_the_recommendation():
    """فارق حقيقي (ساعة كاملة على 79 دقيقة) يستحق الانتظار فعلاً."""
    curve = [_opt(120.0, 12), _opt(79.0, 192)]
    best = best_departure(curve)
    assert best is not None
    assert best.depart_at == curve[1].depart_at


def test_threshold_is_relative_on_short_trips():
    """رحلة قصيرة: الفارق الصغير نسبياً لا يستدعي انتظاراً."""
    # 20 دقيقة ← 18 دقيقة = 10% < 12% => لا انتظار
    curve = [_opt(20.0, 5), _opt(18.0, 65)]
    best = best_departure(curve)
    assert best is not None
    assert best.depart_at == curve[0].depart_at


def test_threshold_accepts_gain_above_twelve_percent():
    # 30 دقيقة ← 25 دقيقة = 16.7% > 12% => يستحق
    curve = [_opt(30.0, 5), _opt(25.0, 65)]
    best = best_departure(curve)
    assert best is not None
    assert best.depart_at == curve[1].depart_at


def test_absolute_cap_limits_endless_wait_on_long_trips():
    """رحلة 3 ساعات: نسبة 12% تعني 21.6 دقيقة — توفير 20 لا يكفي.

    الحماية هنا من الطرف الآخر: عتبة نسبية وحدها كانت ستجعل الانتظار
    الطويل أسهل على الرحلات الطويلة بدل أصعب. 180 ← 160 = 11% فقط،
    فلا يُقترح انتظار أربع ساعات.
    """
    curve = [_opt(180.0, 5), _opt(160.0, 245)]
    best = best_departure(curve)
    assert best is not None
    assert best.depart_at == curve[0].depart_at


def test_long_trip_waits_only_for_a_genuinely_large_gain():
    """نفس الرحلة الطويلة: توفير 40 دقيقة (22%) يستحق الانتظار."""
    curve = [_opt(180.0, 5), _opt(140.0, 245)]
    best = best_departure(curve)
    assert best is not None
    assert best.depart_at == curve[1].depart_at


def test_low_confidence_options_are_not_recommended():
    curve = [_opt(79.0, 5, conf=0.9), _opt(60.0, 120, conf=0.1)]
    best = best_departure(curve, min_confidence=0.4)
    assert best is not None
    assert best.depart_at == curve[0].depart_at


def test_returns_none_when_nothing_is_usable():
    assert best_departure([_opt(79.0, 5, conf=0.1)], min_confidence=0.5) is None


def test_single_option_is_its_own_best():
    curve = [_opt(79.0, 5)]
    assert best_departure(curve) is curve[0]


def test_ordering_does_not_matter():
    """النتيجة لا تعتمد على ترتيب المدخلات."""
    a = _opt(79.0, 12)
    b = _opt(60.0, 192)
    assert best_departure([a, b]).depart_at == best_departure([b, a]).depart_at
