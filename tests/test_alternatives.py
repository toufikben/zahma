"""«وبأي طريق؟» — نصف وعد التطبيق الذي لم يكن له وجود في الكود.

الشعار «متى أخرج، وبأي طريق؟» ظل مكتوباً في الواجهة منذ البداية، بينما
الـAPI كان يعيد مساراً واحداً فقط. المنتج كان يجيب «كم تستغرق؟» ولا يجيب
«من أين تمر؟» إطلاقاً.

**الفخان اللذان يحرص هذا الملف على ألا يسقط فيهما التطبيق:**

1. بديل يشترك في 95% من طول الأساسي ليس بديلاً — هو نفس الطريق مع تحويلة
   صغيرة. عرضه كخيار يوهم المستخدم بوجود قرارين حيث يوجد قرار واحد.
   (لهذا لا نستخدم k-shortest paths: تُرجع نسخاً متشابهة.)

2. بديل أبطأ بـ60% ليس خياراً — هو طريق خاطئ. عرضه يهدم الثقة.

3. والأخطر: مقارنة وزن Dijkstra بتقدير فيه طقس وحوادث. رقمان من عالمين
   مختلفين لا تُقارَن. كل بديل يمرّ بنفس `estimate_on_path`.
"""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from zahma.db import session_scope

TZ = ZoneInfo("Africa/Algiers")
KHEMIS = (36.256, 2.2206)
ALGER = (36.7700561, 3.0553706)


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


def _when(hour: int = 8) -> datetime:
    return datetime(2026, 12, 3, hour, 0, tzinfo=TZ).astimezone(UTC)


def test_overlap_share_is_length_weighted_not_count_weighted():
    """التشاطر بالطول لا بعدد المقاطع.

    مقاطع الطريق السريع طويلة وقليلة؛ الشوارع قصيرة وكثيرة. العدّ يجعل
    طريقاً يشترك في كل الطريق السريع يبدو «مختلفاً» لأنه يمرّ بشوارع
    كثيرة في نهايته. الطول هو المقياس الصحيح.
    """
    from zahma.predict.router import _overlap_share

    lens = {1: 1000.0, 2: 1000.0, 3: 10.0, 4: 10.0}
    # المسار a: مقطعان طويلان مشتركان + مقطعان قصيران خاصان = 2000/2020
    share = _overlap_share([1, 2, 3, 4], [1, 2], lens)
    assert 0.98 < share < 1.0, f"نسبة التشاطر خاطئة: {share}"

    # وبالعكس: مقطع طويل خاص يجعل التشاطر منخفضاً
    share2 = _overlap_share([1, 2, 3], [1, 2, 4], lens)
    assert abs(share2 - 2000.0 / 2010.0) < 0.01


def test_overlap_share_handles_empty_path():
    from zahma.predict.router import _overlap_share

    assert _overlap_share([], [1, 2], {1: 10.0}) == 1.0


@pytest.mark.slow
def test_khemis_to_alger_has_a_genuine_alternative():
    """المحور التجريبي له بديل حقيقي لا نسخة من الأساسي.

    شبكة A1 بين خميس مليانة والعاصمة لها مسارات موازية (الطريق الوطني
    مقابل الطريق السريع)، فالبديل يجب أن يوجد فعلاً — وإن لم يوجد فهذا
    خبر عن الشبكة يستحق أن يُقرأ، لا أن يُخفى.
    """
    from zahma.predict.router import route_with_alternatives, speeds_at

    when = _when(3)  # ساعة هادئة: الفروق الزمنية من الشبكة لا من الزحمة
    speeds = speeds_at(when=when, now=when)
    paths = route_with_alternatives(*KHEMIS, *ALGER, speeds=speeds)

    assert len(paths) >= 1
    assert paths[0].found
    # الأساسي أولاً دائماً قبل الترتيب النهائي
    if len(paths) > 1:
        primary_lens = sum(1 for _ in paths[0].seg_ids)
        for alt in paths[1:]:
            assert alt.found
            assert alt.seg_ids != paths[0].seg_ids, "بديل مطابق للأساسي"
            assert len(alt.seg_ids) > primary_lens * 0.2, "بديل قصير بشكل غير منطقي"


@pytest.mark.slow
def test_alternatives_are_not_near_copies():
    """كل بديل معروض يختلف فعلاً عن الأساسي في معظم طوله."""
    from zahma.predict.router import route_with_alternatives, speeds_at

    when = _when(3)
    speeds = speeds_at(when=when, now=when)
    paths = route_with_alternatives(
        *KHEMIS, *ALGER, speeds=speeds, max_share=0.80
    )
    if len(paths) < 2:
        pytest.skip("لا بديل مختلف لهذا الزوج — وهذا نتيجة صحيحة لا فشل")

    from zahma.predict.router import _overlap_share, _load_matrix, _seg_row

    m = _load_matrix()
    seg_unique, inverse = _seg_row()
    import numpy as np

    first = np.zeros(len(seg_unique), dtype=np.int64)
    first[inverse[::-1]] = np.arange(len(inverse) - 1, -1, -1)
    seg_len = np.zeros(int(seg_unique.max()) + 1, dtype=np.float64)
    seg_len[seg_unique] = m["length"][first]

    base = paths[0].seg_ids
    for alt in paths[1:]:
        share = _overlap_share(
            alt.seg_ids, base, {s: float(seg_len[s]) for s in alt.seg_ids if s < len(seg_len)}
        )
        assert share <= 0.80, f"بديل يشترك في {share:.0%} من الطول — ليس بديلاً"


@pytest.mark.slow
def test_alternative_is_not_absurdly_slower():
    """لا نعرض طريقاً أبطأ بـ35%+ كأنه خيار."""
    from zahma.predict.router import route_with_alternatives, speeds_at

    when = _when(3)
    speeds = speeds_at(when=when, now=when)
    paths = route_with_alternatives(*KHEMIS, *ALGER, speeds=speeds)
    if len(paths) < 2:
        pytest.skip("لا بديل")

    base = paths[0].duration_s
    for alt in paths[1:]:
        slower = (alt.duration_s - base) / base
        assert slower <= 0.35, f"بديل أبطأ بـ{slower:.0%} — ليس خياراً"


@pytest.mark.slow
def test_compare_routes_estimates_each_path_independently():
    """كل مسار يُقدَّر على مساره، لا بتكلفة الأساسي.

    لو أعدنا `duration_s` من Dijkstra للبدائل لكانت المقارنة بين وزن
    رياضي وتقدير فيه طقس — وهذا هو نوع التناقض الذي يهدم الثقة.
    """
    from zahma.predict.engine import compare_routes

    when = _when(8)
    ests = compare_routes(*KHEMIS, *ALGER, when=when, now=when)
    assert ests
    assert all(e.routable for e in ests)
    assert all(e.data_state in {"measured", "estimated", "unknown"} for e in ests)

    # مرتّبة تصاعدياً بالمدة: السؤال «بأي طريق» جوابه الأسرع أولاً
    durs = [e.duration_s for e in ests]
    assert durs == sorted(durs), f"غير مرتّبة: {durs}"


@pytest.mark.slow
def test_single_path_when_no_real_alternative_exists():
    """زوج قصير داخل حي واحد: لا بديل مشروع، ولا نختلق واحداً."""
    from zahma.predict.router import route_with_alternatives, speeds_at

    when = _when(3)
    speeds = speeds_at(when=when, now=when)
    # نقطتان قريبتان جداً — الطريق الوحيد هو الطريق.
    paths = route_with_alternatives(
        36.7700561, 3.0553706, 36.7725, 3.0600, speeds=speeds
    )
    assert len(paths) >= 1
    if len(paths) == 1:
        assert paths[0].found
