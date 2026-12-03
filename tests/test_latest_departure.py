"""«وصلني قبل 08:00 — متى أخرج؟» — الميزة التي كانت مكتوبة وغير موصولة.

`latest_departure_for_deadline` كانت موجودة ومُختبَرة في الكود، لكنها لم
تكن موصولة بأي مسار في الـAPI. ميزة موجودة لا يراها المستخدم أسوأ من
ميزة غائبة: تُوهم من يقرأ الكود أنها تعمل.

**والعطل الثاني أخطر، وهو في المنطق نفسه:**

موعد 08:00 صباح الغد، ومنحنى 6 ساعات يبدأ الآن. الدالة كانت تعيد
«اخرج 14:56» — أي **آخر نقطة في المنحنى**. الرقم صحيح حرفياً (14:56
تصل قبل 08:00) وكاذب كإجابة: المستخدم سمع «آخر موعد للخروج» ففهم أنه
يستطيع الانتظار حتى ذلك الوقت، بينما الحقيقة أننا لا نملك تقديراً
للخمس عشرة ساعة التي تليه.

`max(ok)` لا تستطيع التمييز بين «هذا آخر وقت ممكن» و«هذا آخر وقت
نعرفه». التمييز يحتاج فحص تغطية المنحنى للموعد.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from zahma.predict.engine import (
    COVERAGE_SLACK_MIN,
    DepartureOption,
    latest_departure_for_deadline,
)

T0 = datetime(2026, 12, 3, 6, 0, tzinfo=UTC)


def _opt(depart_min: int, dur_min: float, p90_extra: float = 10.0) -> DepartureOption:
    dep = T0 + timedelta(minutes=depart_min)
    return DepartureOption(
        depart_at=dep,
        arrive_at=dep + timedelta(minutes=dur_min),
        duration_s=dur_min * 60,
        duration_p90_s=(dur_min + p90_extra) * 60,
        confidence=0.9,
        saving_vs_now_s=0.0,
        data_state="estimated",
    )


def test_returns_latest_departure_that_meets_deadline():
    """منحنى يغطي الموعد: يعيد آخر خروج يصل في الوقت بـp90.

    الحساب (p90 فارق 10 دقائق، مدة 60):
        +0  → يصل p90 عند T0+70   ✓
        +30 → يصل p90 عند T0+100  ✓
        +60 → يصل p90 عند T0+130  ✗ (بعد الموعد T0+120)
        +90 → يصل p90 عند T0+160  ✗
    فالجواب +30، لا +60: p90 يعني هامشاً أكبر من p50.
    """
    curve = [_opt(0, 60), _opt(30, 60), _opt(60, 60), _opt(90, 60)]
    deadline = T0 + timedelta(hours=2)
    got = latest_departure_for_deadline(curve, deadline)
    assert got is not None
    assert got.depart_at == T0 + timedelta(minutes=30)
    # النقطة التالية تتجاوز الموعد بـp90
    assert curve[2].arrive_at + timedelta(minutes=10) > deadline


def test_returns_none_when_curve_does_not_reach_deadline():
    """**العطل الأصلي:** موعد بعيد جداً والمنحنى يقف قبل موعد بكثير.

    كان يعيد آخر نقطة في المنحنى («اخرج 14:56» لموعد في اليوم التالي).
    الصادق: لا نعرف — لا رقم من حافة البيانات.
    """
    curve = [_opt(0, 60), _opt(60, 60), _opt(120, 60)]
    # المنحنى ينتهي عند T0+180 دقيقة؛ الموعد بعد 15 ساعة
    deadline = T0 + timedelta(hours=15)
    assert latest_departure_for_deadline(curve, deadline) is None


def test_slack_allows_step_sized_gap():
    """فجوة بحجم خطوة زمنية طبيعية لا تُبطل الجواب."""
    curve = [_opt(0, 60), _opt(30, 60)]
    # المنحنى ينتهي عند T0+90+10(p90) = T0+100
    # الموعد T0+140 فالفجوة 40 دقيقة < 45 => مقبول
    deadline = T0 + timedelta(minutes=140)
    assert COVERAGE_SLACK_MIN == 45
    got = latest_departure_for_deadline(curve, deadline)
    assert got is not None
    assert got.depart_at == T0 + timedelta(minutes=30)


def test_gap_beyond_slack_is_refused():
    """فجوة أكبر من 45 دقيقة تعني أن المنحنى لا يغطي الموعد."""
    curve = [_opt(0, 60), _opt(30, 60)]
    deadline = T0 + timedelta(minutes=100 + 46)  # 46 > 45
    assert latest_departure_for_deadline(curve, deadline) is None


def test_returns_none_when_deadline_already_missed():
    """لا خروج يصل في الوقت — لا نقترح خروجاً متأخراً أصلاً."""
    curve = [_opt(0, 120)]
    deadline = T0 + timedelta(minutes=30)
    assert latest_departure_for_deadline(curve, deadline) is None


def test_uses_p90_not_p50():
    """الوعد بـp90: نصف الرحلات تصل متأخرة لو وعدنا بـp50.

    نقطة تصل بـp50 قبل الموعد وبـp90 بعده يجب أن **تُرفض** — المستخدم
    يفضّل الوصول مبكراً على التأخر.
    """
    dep = T0 + timedelta(minutes=60)
    tight = DepartureOption(
        depart_at=dep,
        arrive_at=dep + timedelta(minutes=60),
        duration_s=60 * 60,
        duration_p90_s=(60 + 25) * 60,  # p90 أوسع بكثير
        confidence=0.9,
        saving_vs_now_s=0.0,
        data_state="estimated",
    )
    # p50 arrival = T0+120؛ p90 arrival = T0+145
    deadline = T0 + timedelta(minutes=130)
    assert latest_departure_for_deadline([tight], deadline) is None, (
        "اعتمد على p50 — وعد كاذب بنصف الثقة"
    )


def test_empty_curve_returns_none():
    assert latest_departure_for_deadline([], T0) is None

# ------------------ «لا» واحدة بمعنيين — السبب يُرسَل معها ------------------

def test_two_kinds_of_no_are_distinguished():
    """`too_late` و`beyond_curve` كلاهما `None`، ونصيحتهما متضادتان.

    العطل: موعد 09:00 ومنحنى يمتد خمس ساعات وأقرب وصول 09:20. الحالة
    `too_late` — لا انتظار ينفع. الجملة القديمة «المنحنى لا يمتد إلى ذلك
    الموعد — وسّع الأفق» كانت تدعوه إلى توسيع أفق يغطي الموعد أصلاً،
    وتوحي بأن تأخير الخروج قد يحلّ المشكلة. كلاهما خطأ.
    """
    from zahma.predict.engine import (
        DEADLINE_BEYOND_CURVE,
        DEADLINE_TOO_LATE,
        latest_departure_explained,
    )

    # كل النقاط تصل بعد الموعد: حتى الفوري يصل T0+70 والموعد T0+20
    got, why = latest_departure_explained(
        [_opt(0, 60), _opt(30, 60)], T0 + timedelta(minutes=20)
    )
    assert got is None
    assert why == DEADLINE_TOO_LATE, f"السبب {why} — يجب أن يكون too_late"

    # منحنى قصير وموعد بعيد: لا تغطية، وقد يوجد خروج لاحق أفضل
    got2, why2 = latest_departure_explained(
        [_opt(0, 60), _opt(30, 60)], T0 + timedelta(hours=6)
    )
    assert got2 is None
    assert why2 == DEADLINE_BEYOND_CURVE

    assert why != why2, "سببان مختلفان بالرسالة نفسها — وهذا هو العطل"


def test_found_reason_when_answer_exists():
    from zahma.predict.engine import DEADLINE_FOUND, latest_departure_explained

    got, why = latest_departure_explained(
        [_opt(0, 60), _opt(30, 60), _opt(60, 60)], T0 + timedelta(hours=2)
    )
    assert got is not None
    assert why == DEADLINE_FOUND


def test_empty_curve_has_its_own_reason():
    """منحنى فارغ ليس «لا خروج يصل» — لا وجود لنقاط أصلاً."""
    from zahma.predict.engine import DEADLINE_NO_CURVE, latest_departure_explained

    got, why = latest_departure_explained([], T0)
    assert got is None
    assert why == DEADLINE_NO_CURVE
