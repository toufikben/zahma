"""الصدق في وسم مصدر التقدير.

عطل حقيقي رُصد: ملفات التعريف بُنيت من `mock` (منحنى اصطناعي)، والـAPI
كان يعرض «مقدَّر من نمط أسبوعي **مقيس**». الرقم سليم والتسمية كاذبة.
هذه الاختبارات تربط التسمية بوسم المصدر في `data_provenance`.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from zahma.api.app import _profiles_are_synthetic, _state_payload
from zahma.db import session_scope


def _db_available() -> bool:
    try:
        with session_scope() as s:
            s.execute(text("SELECT 1 FROM data_provenance LIMIT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


needs_db = pytest.mark.skipif(not _db_available(), reason="قاعدة البيانات غير متاحة")


@needs_db
def test_synthetic_profiles_are_never_called_measured():
    """عندما يكون المصدر mock، لا يجوز أن تقول التسمية «مقيس»."""
    with session_scope() as s:
        old = s.execute(
            text("SELECT value FROM data_provenance WHERE key = 'profiles_source'")
        ).scalar()
        s.execute(
            text(
                "INSERT INTO data_provenance (key, value) VALUES ('profiles_source', 'mock')"
                " ON CONFLICT (key) DO UPDATE SET value = 'mock'"
            )
        )

    _profiles_are_synthetic.cache_clear()
    try:
        assert _profiles_are_synthetic() is True
        label = _state_payload("estimated")
        assert "مقيس" not in label, f"تسمية كاذبة لمصدر اصطناعي: {label}"
        assert "اصطناعي" in label
    finally:
        with session_scope() as s:
            if old is None:
                s.execute(text("DELETE FROM data_provenance WHERE key = 'profiles_source'"))
            else:
                s.execute(
                    text("UPDATE data_provenance SET value = :v WHERE key = 'profiles_source'"),
                    {"v": old},
                )
        _profiles_are_synthetic.cache_clear()


@needs_db
def test_real_profiles_say_measured_pattern():
    """وعندما تكون الملفات من قياس حقيقي، تعود التسمية الطبيعية."""
    with session_scope() as s:
        old = s.execute(
            text("SELECT value FROM data_provenance WHERE key = 'profiles_source'")
        ).scalar()
        s.execute(
            text(
                "INSERT INTO data_provenance (key, value) VALUES ('profiles_source', 'mapbox')"
                " ON CONFLICT (key) DO UPDATE SET value = 'mapbox'"
            )
        )

    _profiles_are_synthetic.cache_clear()
    try:
        assert _profiles_are_synthetic() is False
        label = _state_payload("estimated")
        assert "اصطناعي" not in label
    finally:
        with session_scope() as s:
            if old is None:
                s.execute(text("DELETE FROM data_provenance WHERE key = 'profiles_source'"))
            else:
                s.execute(
                    text("UPDATE data_provenance SET value = :v WHERE key = 'profiles_source'"),
                    {"v": old},
                )
        _profiles_are_synthetic.cache_clear()


def test_measured_state_never_mentions_synthetic():
    """`measured` لا تُلوَّن بمصدر الملفات إطلاقاً."""
    assert "اصطناعي" not in _state_payload("measured")


def test_unknown_state_is_honest():
    assert "مجهول" in _state_payload("unknown")
