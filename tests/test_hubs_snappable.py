"""كل محور يجب أن يجد عقدة قابلة للتوجيه قريبة — وإلا فهو محور وهمي.

العطل الذي منع هذا الملف:

`HUBS_CORE` كانت 23 من 30 نقطة بمنزلتين عشريتين فقط (36.79, 3.11) — دقة
~1 كم. نقطتان وقعتا حيث لا عقدة قابلة للتوجيه في عشر حلقات بحث:

    بوروبة    36.79, 3.11   ← الصحيح 36.7138, 3.1126  (خطأ 8.5 كم)
    سيدي فرج  36.79, 2.87   ← الصحيح 36.7611, 2.8443  (خطأ 3.95 كم)

الأولى في البحر. النتيجة المقاسة: 186/200 زوج O-D قابل للتوجيه (93%)،
وكل فشل يخص أحد هذين المحورين.

الدرس: `in_bbox` وحدها لا تكفي. النقطة داخل النطاق لا تعني أنها على طريق.
الفحص الحقيقي هو ما يفعله المنتج نفسه: هل يجد المسار عقدة يبدأ منها؟
"""

from __future__ import annotations

import pytest

from zahma.graph.corridors import HUBS_CORE, HUBS_PILOT
from zahma.predict.router import SNAP_MAX_KM, _nearest_with_distance

ALL_HUBS = list(HUBS_CORE) + list(HUBS_PILOT)


def _snap_km(lat: float, lon: float) -> float:
    pairs = _nearest_with_distance(lon, lat)
    return pairs[0][0] / 1000.0 if pairs else 999.0


@pytest.mark.parametrize("name,lat,lon,_w", ALL_HUBS)
def test_every_hub_snaps_to_a_routable_node(name: str, lat: float, lon: float, _w: float):
    """محور لا يجد عقدة داخل SNAP_MAX_KM = محور لا يمكن السفر منه."""
    d = _snap_km(lat, lon)
    assert d <= SNAP_MAX_KM, (
        f"المحور {name!r} على ({lat}, {lon}) لا يجد عقدة قابلة للتوجيه "
        f"داخل {SNAP_MAX_KM} كم (أقرب: {d:.2f} كم). "
        "كل زوج O-D يقصده سيفشل بلا سبب ظاهر."
    )


def test_no_hub_uses_coarse_coordinates():
    """إحداثيات بمنزلتين عشريتين دقتها ~1 كم — لا تُقبل لمحور.

    هذا الفحص النوعي هو الذي كشف المشكلة أصلاً: 23 محوراً بدقة منزلتين
    مقابل المحاور التجريبية المحقّقة بأربع منازل. اختلاف الشكل كان الدليل.
    """
    coarse = [
        (name, lat, lon)
        for name, lat, lon, _w in ALL_HUBS
        if len(f"{lat}".split(".")[-1]) <= 2 or len(f"{lon}".split(".")[-1]) <= 2
    ]
    assert not coarse, (
        "محاور بإحداثيات خشنة (~1 كم)، يجب التحقق منها من Nominatim: "
        f"{coarse}"
    )


def test_no_duplicate_hub_names():
    names = [h[0] for h in ALL_HUBS]
    dupes = {n for n in names if names.count(n) > 1}
    assert not dupes, f"أسماء محاور مكرّرة: {dupes}"
