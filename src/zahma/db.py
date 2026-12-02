"""محرّك قاعدة البيانات والجلسات."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from zahma.config import get_settings

_engine = None
_Session = None


def get_engine():
    global _engine
    if _engine is None:
        s = get_settings()
        # timezone: نثبّت منطقة الجلسة على الجزائر بدل منطقة الخادم.
        # الخادم المحلي كان مضبوطاً على Europe/Berlin، والفرق صفر شتاءً
        # لكنه ساعة كاملة صيفاً (برلين UTC+2، الجزائر تبقى UTC+1).
        # كل مسارات القياس تثبّت `AT TIME ZONE` صراحةً، لكن `date_trunc`
        # في حساب حصة المصدر يعتمد على الجلسة — فلا نتركه للصدفة.
        s = get_settings()
        _engine = create_engine(
            s.database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            connect_args={
                "connect_timeout": 3,
                "options": "-c timezone=Africa/Algiers",
            },
            future=True,
        )
    return _engine


def get_sessionmaker():
    global _Session
    if _Session is None:
        _Session = sessionmaker(bind=get_engine(), expire_on_commit=False, future=True)
    return _Session


@contextmanager
def session_scope() -> Iterator[Session]:
    """جلسة معاملة آمنة: commit عند النجاح، rollback عند الفشل."""
    s = get_sessionmaker()()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def ping() -> dict:
    """فحص الاتصال وإصدار Postgres وتوفر PostGIS."""
    with get_engine().connect() as c:
        ver = c.execute(text("select version()")).scalar_one()
        try:
            postgis = c.execute(text("select postgis_version()")).scalar_one()
        except Exception:
            postgis = None
        tz = c.execute(text("show timezone")).scalar_one()
    return {"version": ver.split(" on ")[0], "postgis": postgis, "timezone": tz}
