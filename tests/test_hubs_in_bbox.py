"""كل نقطة محور يجب أن تكون داخل النطاق الذي تُبنى منه الشبكة.

العطل الذي منع هذا الملف:
`PILOT_BBOX` كان `(36.10, 1.85, 36.88, 3.45)` والتعليق يدّعي أن الحدّ
الغربي 1.85 يغطي العطاف (1.6725). لكن 1.85 **أكبر** من 1.6725، أي أن
الحدّ يقع شرق العطاف — فالعطاف خارج الشبكة المبنية أصلاً.

النتيجة المقاسة: 169/200 زوج O-D قابل للتوجيه (84.5%)، و**كل** الفشل
كان إلى العطاف. لم يكن عطلاً في التوجيه بل في الهندسة: نقطة التقاط
خارج الشبكة.

هذه الاختبارات تجعل الخطأ مستحيلاً: أي محور خارج نطاقه يُسقط CI،
بدل أن يظهر كفشل توجيه مبهم بعد ساعات من البناء.
"""

from __future__ import annotations

import pytest

from zahma.config import (
    CORE_BBOX,
    PILOT_BBOX,
    PILOT_PLACES,
    in_bbox,
)
from zahma.graph.corridors import HUBS, HUBS_CORE, HUBS_PILOT


def test_core_hubs_inside_core_bbox():
    outside = [
        (name, lat, lon) for name, lat, lon, _w in HUBS_CORE
        if not in_bbox(lat, lon, CORE_BBOX)
    ]
    assert not outside, f"محاور نواة خارج CORE_BBOX: {outside}"


def test_pilot_hubs_inside_pilot_bbox():
    outside = [
        (name, lat, lon) for name, lat, lon, _w in HUBS_PILOT
        if not in_bbox(lat, lon, PILOT_BBOX)
    ]
    assert not outside, (
        f"محاور خارج PILOT_BBOX — لن تُلتقط أبداً: {outside}"
    )


def test_all_hubs_inside_pilot_bbox():
    """المحور الكامل يُبنى من PILOT_BBOX، فكل محور يجب أن يقع داخله."""
    outside = [
        (name, lat, lon) for name, lat, lon, _w in HUBS
        if not in_bbox(lat, lon, PILOT_BBOX)
    ]
    assert not outside, f"محاور خارج نطاق البناء: {outside}"


def test_pilot_places_inside_pilot_bbox():
    outside = [
        (lat, lon, name) for lat, lon, name in PILOT_PLACES
        if not in_bbox(lat, lon, PILOT_BBOX)
    ]
    assert not outside, f"نقاط المحور خارج النطاق: {outside}"


def test_core_bbox_inside_pilot_bbox():
    """النواة جزء من المحور، لا العكس."""
    s, w, n, e = CORE_BBOX
    assert in_bbox(s, w, PILOT_BBOX), "الزاوية الجنوبية الغربية للنواة خارج المحور"
    assert in_bbox(n, e, PILOT_BBOX), "الزاوية الشمالية الشرقية للنواة خارج المحور"


@pytest.mark.parametrize("lat,lon,label", PILOT_PLACES)
def test_each_pilot_place_is_sane(lat: float, lon: float, label: str):
    """إحداثيات معقولة للجزائر — يحمي من انقلاب lat/lon."""
    assert 35.0 < lat < 38.0, f"{label}: خط عرض غير جزائري ({lat})"
    assert 0.0 < lon < 4.0, f"{label}: خط طول غير جزائري ({lon})"
