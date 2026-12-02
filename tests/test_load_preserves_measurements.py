"""حماية القياسات من إعادة تحميل الشبكة.

الخلفية — عطل حقيقي وقع:
`load_segments` كان ينفّذ `TRUNCATE segments CASCADE`. جدولا
`samples` و`segment_pair_samples` يعرّفان `REFERENCES segments(seg_id)
ON DELETE CASCADE`، فمحا الأمر 829,514 قياساً حقيقياً بصمت، ثم أعلن
النجاح. البناء بدا سليماً و`rebuild-profiles` أرجع 0 صفوف بلا فشل.

هذه الاختبارات تمنع تكرار ذلك: طالما وُجد قياس واحد، يجب أن يرفض
التحميل العمل ما لم يُطلب الإتلاف صراحةً.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from zahma.db import session_scope


def _count_measurements() -> int:
    with session_scope() as s:
        return int(
            s.execute(
                text(
                    "SELECT (SELECT count(*) FROM samples)"
                    " + (SELECT count(*) FROM segment_pair_samples)"
                    " + (SELECT count(*) FROM route_samples)"
                )
            ).scalar_one()
        )


def _db_available() -> bool:
    try:
        with session_scope() as s:
            s.execute(text("SELECT 1 FROM segments LIMIT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


needs_db = pytest.mark.skipif(not _db_available(), reason="قاعدة البيانات غير متاحة")


@needs_db
def test_refuses_to_load_when_measurements_exist():
    """الرفض هو السلوك الافتراضي — لا الإتلاف."""
    from zahma.graph import load

    with session_scope() as s:
        seg_id = s.execute(text("SELECT seg_id FROM segments LIMIT 1")).scalar_one()
        new_id = s.execute(
            text(
                "INSERT INTO samples (segment_id, source, ts_utc, ts_bucket, speed_kmh)"
                " VALUES (:sid, 'mapbox', now(), now(), 40.0) RETURNING id"
            ),
            {"sid": seg_id},
        ).scalar_one()

    before = _count_measurements()
    assert before > 0

    try:
        with pytest.raises(RuntimeError, match="قياس"):
            load.run()

        # والأهم: القياس ما زال موجوداً بعد الرفض.
        assert _count_measurements() == before, "الرفض حدث لكن القياس ضاع"
    finally:
        # بالمعرّف لا بشرط على الأعمدة: تنظيف سابق بشرط
        # `ts_bucket = ts_utc` لم يطابق فبقي صفٌّ شارد. صفٌّ واحد
        # من مصدر حقيقي يقلب منطق وسم المصدر كله.
        with session_scope() as s:
            s.execute(text("DELETE FROM samples WHERE id = :i"), {"i": new_id})


@needs_db
def test_loader_has_guard_not_just_verb():
    """الحماية هي الفحص، لا تجنّب TRUNCATE.

    محاولة أولى استبدلت `TRUNCATE ... CASCADE` بـ`DELETE FROM segments`.
    الفكرة كانت خاطئة عملياً: الحذف المتسلسل على 779,931 مقطعاً أخذ
    أكثر من 90 دقيقة ثم انتهى بمهلة — أي أن "الإصلاح" جعل البناء
    مستحيلاً. الصواب: افحص أولاً، ثم استخدم الأداة السريعة.

    فالاختبار يتحقق من وجود الفحص وقابلية تجاوزه صراحةً.
    """
    from pathlib import Path

    import zahma.graph.load as mod

    src = Path(mod.__file__).read_text(encoding="utf-8")
    assert "allow_measurement_loss" in src, "لا مخرج صريح لمَن يقبل فقد القياسات"
    assert "قياساً حقيقياً" in src, "رسالة الرفض لا تشرح ما سيُفقد"
    assert "pg_dump" in src, "لا نصيحة بنسخة احتياطية قبل الإتلاف"
    # القياس الحقيقي فقط هو ما يُحمى؛ mock يُعاد توليده.
    assert "source::text <> 'mock'" in src, "الحماية لا تفرّق mock عن حقيقي"


@needs_db
def test_profiles_report_is_honest_about_empty():
    """صفر ملفات تعريف يجب أن يظهر في التقرير لا أن يُخفى."""
    from zahma.predict.profiles import coverage_report, quality_report

    q = quality_report()
    assert "total" in q

    cov = coverage_report()
    assert isinstance(cov, list)
    for row in cov:
        assert 0.0 <= float(row["pct"]) <= 100.0
        assert row["with_profile"] <= row["total"]
