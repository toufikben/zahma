"""كل زوج ممكن من نقاط الواجهة يجب أن يعطي مساراً.

هذا أقرب اختبار إلى وعد المنتج: ما يمكن للمستخدم أن يختاره في الشاشة
يجب أن يعمل. ليس «200 زوج مُولَّد» — بل كل توليفة من النقاط المعروضة
فعلاً (`/api/places`).

**لماذا 1122 زوجاً:** 34 نقطة × 33 اتجاه = 1122. حين كانت القائمة
أربع بلدات، كان العدد 12 زوجاً فقط، فمرّ العطل: قائمة صغيرة تخفي
فشلاً في أي نقطة أضيفت لاحقاً.

الاختبار بطيء (دقائق) لأنه توجيه حقيقي على 779,931 مقطعاً — ولذلك
يُوسم `slow` ويُشغَّل في التكامل لا في كل تعديل.
"""

from __future__ import annotations

from itertools import permutations

import pytest
from sqlalchemy import text

from zahma.api.app import places
from zahma.db import session_scope
from zahma.predict.router import route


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


@pytest.mark.slow
def test_every_selectable_pair_is_routable():
    """كل نقطة في الشاشة تصل إلى كل نقطة أخرى."""
    pts = places()["places"]
    assert len(pts) >= 30, f"قائمة النقاط فقيرة: {len(pts)}"

    fails: list[tuple[str, str, float, float]] = []
    total = 0
    for a, b in permutations(pts, 2):
        total += 1
        r = route(a["lat"], a["lon"], b["lat"], b["lon"])
        if not r.found:
            fails.append(
                (a["label"], b["label"], r.snap_from_km, r.snap_to_km)
            )

    assert not fails, (
        f"{len(fails)} من {total} زوجاً لا يعطي مساراً. "
        f"أولها: {fails[:5]}"
    )
