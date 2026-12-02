"""البحث واختيار النقاط يجب أن يعرفا المحاور، لا الشوارع فقط.

العطلان اللذان منعا هذا الملف — كلاهما يُحكم على المنتج في أول ثلاث
ثوانٍ:

1. `/api/places` كان يعيد `PILOT_PLACES` فقط: أربع بلدات. من يفتح
   التطبيق في العاصمة يرى أربعة خيارات لا أحد منها مدينته.

2. البحث كان يقرأ `segments.name` فقط. من يكتب «خميس مليانة» — أهم
   مقصد في المحور التجريبي — كان يحصل على أربعة شوارع اسمها «شارع
   محمد خميستي» ولا يحصل على البلدة نفسها. حكم المستخدم: «لا يعرف
   مدينتي».

الدرس: البيانات المحقّقة موجودة في `HUBS`، لكنها لم تكن موصولة بواجهة
البحث. الصدق في الحساب لا ينفع إن لم يجد المستخدم ما يطلبه.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from zahma.api.app import places
from zahma.api.search import search_places
from zahma.config import PILOT_PLACES
from zahma.db import session_scope
from zahma.graph.corridors import HUBS_CORE


def _db_available() -> bool:
    try:
        with session_scope() as s:
            s.execute(text("SELECT 1 FROM segments LIMIT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


needs_db = pytest.mark.skipif(not _db_available(), reason="قاعدة البيانات غير متاحة")


def test_places_include_core_hubs():
    """الشاشة الأولى تعرض محاور العاصمة، لا أربع بلدات فقط."""
    out = places()["places"]
    assert len(out) >= len(HUBS_CORE) + len(PILOT_PLACES) - 2, (
        f"قائمة النقاط فقيرة: {len(out)} نقطة"
    )
    labels = {p["label"] for p in out}
    for name, _lat, _lon, _w in HUBS_CORE:
        assert name in labels, f"محور نواتيّ غائب عن قائمة الاختيار: {name}"


def test_places_have_no_duplicate_coordinates():
    out = places()["places"]
    keys = [(round(p["lat"], 4), round(p["lon"], 4)) for p in out]
    assert len(keys) == len(set(keys)), "نقاط مكرّرة مكانياً في القائمة"


def test_places_pilot_come_first():
    """المحور هو أول سوق — يبقى في الصدارة."""
    out = places()["places"]
    kinds = [p["kind"] for p in out]
    assert kinds[: len(PILOT_PLACES)] == ["pilot"] * len(PILOT_PLACES)


@needs_db
def test_search_finds_pilot_town_by_partial_name():
    """«خميس» يجب أن يعطي البلدة، لا أربعة شوارع تشترك في الاسم."""
    hits = search_places("خميس", limit=8)
    assert hits, "لا نتائج لاسم أهم مقصد في المحور"
    assert hits[0].label == "خميس مليانة", (
        f"أول نتيجة ليست البلدة: {[h.label for h in hits[:3]]}"
    )
    assert hits[0].road_class == "hub"


@needs_db
@pytest.mark.parametrize("name", [h[0] for h in HUBS_CORE[:8]])
def test_every_core_hub_is_searchable(name: str):
    """كل محور يجب أن يجده المستخدم باسمه الكامل."""
    hits = search_places(name, limit=8)
    assert any(h.label == name for h in hits), (
        f"المحور {name!r} غير موجود في البحث: {[h.label for h in hits[:3]]}"
    )


@needs_db
def test_hubs_outrank_streets_with_the_same_prefix():
    """اسم بلدة يطابق شارعاً جزئياً: البلدة أولاً."""
    hits = search_places("باب الزوار", limit=8)
    assert hits[0].label == "باب الزوار"
    assert hits[0].road_class == "hub"


@needs_db
def test_search_still_finds_streets():
    """إضافة المحاور لم تُلغِ البحث في الشوارع."""
    hits = search_places("ديدوش مراد", limit=8)
    assert hits, "البحث في الشوارع تعطّل"
    assert any(h.road_class != "hub" for h in hits)


def test_short_query_returns_nothing():
    assert search_places("ا", limit=8) == []
