"""كاش الاستخراج يجب أن يرتبط بالنطاق.

العطل الذي منع هذا الملف:
`extract()` كان يعيد المخرجات المخزّنة إذا وُجد الملفان، بلا ذكر للنطاق.
غيّرت الحدّ الغربي لـ`PILOT_BBOX` ليدخل العطاف، فأعاد البناء الشبكة
**القديمة** وأعلن النجاح. البناء استغرق 20 دقيقة ليُنتج نفس الأرقام.

الخطأ الأخطر ليس الرقم الخاطئ، بل رقم يبدو صحيحاً لأن العملية "نجحت".
"""

from __future__ import annotations

from zahma.graph import extract as ex


def test_bbox_changes_fingerprint(monkeypatch):
    """أي تغيّر في أي حدّ من النطاق يجب أن يغيّر البصمة."""
    base = ex._bbox_fingerprint()

    for i in range(4):
        changed = list(ex.BBOX)
        changed[i] += 0.01
        monkeypatch.setattr(ex, "BBOX", changed)
        assert ex._bbox_fingerprint() != base, f"تغيير الحدّ {i} لم يغيّر البصمة"
        monkeypatch.undo()


def test_fingerprint_is_stable():
    """نفس النطاق => نفس البصمة، دائماً."""
    assert ex._bbox_fingerprint() == ex._bbox_fingerprint()


def test_fingerprint_covers_all_four_edges():
    """البصمة تحتوي الحدود الأربعة، لا اثنين فقط."""
    parts = ex._bbox_fingerprint().split(",")
    assert len(parts) == 4, f"البصمة لا تغطي الحدود الأربعة: {parts}"
    for p in parts:
        float(p)  # صيغة رقمية صالحة


def test_bbox_is_wsen_order_sane():
    """BBOX يُبنى من PILOT_BBOX بترتيب (west, south, east, north) صحيح."""
    from zahma.config import PILOT_BBOX

    west, south, east, north = ex.BBOX
    assert west < east, "الحدّ الغربي ليس غربياً"
    assert south < north, "الحدّ الجنوبي ليس جنوبياً"
    assert (south, west, north, east) == PILOT_BBOX
