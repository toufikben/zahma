"""أساس الفكرة الهجينة: بوابة غوغل العابرة + هندسة خريطتنا.

هذه الاختبارات تحرس قرار البناء لا الشبكة:
  · المزود المقفل يرفض **قبل** أي نقل (لا استعلام صدفة بلا ترخيص).
  · سقف أوقات المغادرة يُفرض قبل أول طلب (حارس كلفة).
  · الرد يُحلَّل إلى أرقام فقط — لا polyline يدخل نموذجنا أصلاً.
  · تسلسل هندسة المقاطع يوحّد الاتجاهات ويحذف نقطة الوصل المكررة.
  · الواجهة ترسم خريطتنا من geometry، بلا بلاطات خارجية.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from zahma.sources.google_ephemeral import (
    EphemeralDisabled,
    EphemeralLimitExceeded,
    GoogleEphemeralProvider,
    build_request,
    parse_routes_response,
)

STATIC = Path(__file__).resolve().parents[1] / "src" / "zahma" / "api" / "static"
NOW = datetime(2026, 12, 3, 7, 30, tzinfo=UTC)


def _settings(**kw):
    base = dict(
        google_ephemeral_enabled=True,
        google_ephemeral_license_ack=True,
        google_api_key="test-key",
        google_ephemeral_max_departures=4,
        has_google_key=True,
    )
    base.update(kw)
    return SimpleNamespace(**base)


def test_disabled_provider_never_touches_network():
    """القفلان ناقصان ⇒ رفض صريح، والنقل لا يُستدعى إطلاقاً."""
    calls = {"n": 0}

    def fake(body):
        calls["n"] += 1
        return {}

    p = GoogleEphemeralProvider(
        _settings(google_ephemeral_license_ack=False), transport=fake
    )
    with pytest.raises(EphemeralDisabled):
        p.fetch_durations((36.25, 2.22), (36.77, 3.05), [NOW])
    assert calls["n"] == 0, "استُدعي النقل رغم قفل الترخيص"


def test_missing_key_blocks_before_network():
    calls = {"n": 0}
    p = GoogleEphemeralProvider(
        _settings(has_google_key=False),
        transport=lambda b: calls.__setitem__("n", calls["n"] + 1) or {},
    )
    with pytest.raises(EphemeralDisabled):
        p.fetch_durations((36.25, 2.22), (36.77, 3.05), [NOW])
    assert calls["n"] == 0


def test_departure_cap_enforced_before_any_call():
    """سقف الكلفة: 5 أوقات > 4 مسموحة ⇒ خطأ قبل أول استعلام."""
    calls = {"n": 0}
    p = GoogleEphemeralProvider(
        _settings(),
        transport=lambda b: calls.__setitem__("n", calls["n"] + 1) or {},
    )
    deps = [NOW] * 5
    with pytest.raises(EphemeralLimitExceeded):
        p.fetch_durations((36.25, 2.22), (36.77, 3.05), deps)
    assert calls["n"] == 0


def test_enabled_provider_returns_numbers_only():
    """مفعّلاً: نأخذ duration/static/distance فقط — والهندسة تُرمى."""
    payload = {
        "routes": [
            {
                "duration": "5400s",
                "staticDuration": "4200s",
                "distanceMeters": 110000,
                "polyline": {"encodedPolyline": "SECRET_SHOULD_NOT_SURVIVE"},
                "legs": [{"steps": [{"x": 1}]}],
            }
        ]
    }
    p = GoogleEphemeralProvider(_settings(), transport=lambda b: payload)
    out = p.fetch_durations((36.25, 2.22), (36.77, 3.05), [NOW])
    assert len(out) == 1
    o = out[0]
    assert o.duration_s == 5400.0
    assert o.static_duration_s == 4200.0
    assert o.distance_m == 110000
    assert o.source == "google_ephemeral"
    # نموذجنا لا يحمل أصلاً أين تختبئ الهندسة/الخطوات لو وصلت
    assert not hasattr(o, "polyline")
    assert not hasattr(o, "steps")


def test_build_request_asks_only_numeric_fields():
    body = build_request((36.25, 2.22), (36.77, 3.05), NOW)
    assert body["routingPreference"] == "TRAFFIC_AWARE_OPTIMAL"
    assert body["departureTime"] == NOW.isoformat()
    # لا نطلب بدائل ولا مساراً مرسوماً: أرقام الرحلة فقط
    assert "alternatives" not in body


def test_parse_routes_response_ignores_extra_fields():
    out = parse_routes_response(
        {"routes": [{"duration": "600s", "polyline": {"encodedPolyline": "zzz"}}]},
        [NOW],
    )
    assert out[0].duration_s == 600.0
    assert parse_routes_response({}, [NOW]) == []


def test_config_gate_requires_both_locks_and_key():
    from zahma.config import Settings

    off = Settings(_env_file=None)
    assert off.google_ephemeral_allowed is False
    on = Settings(
        _env_file=None,
        google_ephemeral_enabled=True,
        google_ephemeral_license_ack=True,
        google_api_key="k",
    )
    assert on.google_ephemeral_allowed is True
    half = Settings(
        _env_file=None,
        google_ephemeral_enabled=True,
        google_ephemeral_license_ack=False,
        google_api_key="k",
    )
    assert half.google_ephemeral_allowed is False


def test_chain_geometry_orients_and_joins():
    """المقاطع مخزنة باتجاهات مختلطة — السلسلة توحّدها وتصلها."""
    from zahma.predict.engine import _chain_geometry

    out = _chain_geometry(
        [
            [[2.0, 36.0], [2.1, 36.1]],
            [[2.2, 36.2], [2.1, 36.1]],   # معكوس: يبدأ من حيث انتهى السابق
            [[2.2, 36.2], [2.3, 36.3]],   # نقطة وصل مشتركة تُحذف مرة
        ]
    )
    assert out[0] == [2.0, 36.0]
    assert out[-1] == [2.3, 36.3]
    # لا تكرار لنقطتي الوصل
    assert out.count([2.1, 36.1]) == 1
    assert out.count([2.2, 36.2]) == 1
    assert _chain_geometry([]) == []
    assert _chain_geometry([[], [[1.0, 1.0]]]) == [[1.0, 1.0]]


def test_frontend_draws_our_map_from_geometry():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'id="route-map"' in html and 'id="map-card"' in html
    assert "function drawRouteMap(" in html
    assert "est.geometry" in html
    # خريطتنا من إحداثياتنا — لا بلاطات خارجية ولا مكتبة خرائط طرف ثالث
    assert "leaflet" not in html.lower()
    assert "tile.openstreetmap" not in html.lower()


def test_google_panel_status_order():
    """الترتيب حماية: بلا طلب ← بلا موافقة ← مقفل ← جاهز."""
    from zahma.api.app import _google_panel_status

    assert _google_panel_status(False, False, False) == "not_wanted"
    assert _google_panel_status(True, False, True) == "consent_required"
    assert _google_panel_status(True, True, False) == "disabled"
    assert _google_panel_status(True, True, True) == "ready"


def test_user_report_penalty_capped():
    """بلاغ واحد لا يغلق طريقاً: سقف probe عند 1.10 مهما كان النوع."""
    from zahma.predict.engine import _incident_factor

    assert _incident_factor("road_closed", "probe") == 1.10
    assert _incident_factor("accident", "probe") == 1.10
    # مصادر موثقة تحتفظ بسلمها الكامل
    assert _incident_factor("road_closed", "tomtom_incidents") == 3.0
    assert _incident_factor("accident", "tomtom_incidents") == 1.25


def test_frontend_hybrid_panel_and_reports():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    # لوحة القرار وبوابة الموافقة الصريحة
    assert 'id="panel-card"' in html
    assert 'id="want-google"' in html
    assert "/api/decision" in html
    # نقر الخريطة للبلاغ — بلا تتبع مستمر
    assert 'id="report-btn"' in html
    assert "/api/report" in html
    # تلوين مقاطعنا من سرعتنا — ومصدر غوغل لا يُرسم على الخريطة أبداً
    assert "segment_geometries" in html
    assert "google" not in html.split("drawRouteMap")[1].split("renderPanel")[0].lower(), (
        "أثر لغوغل داخل رسم الخريطة — بيانات اللوحة لا تنتقل للخريطة"
    )
    # الأساسي مرة واحدة في اللوحة — نفس عيب «طريقان مختلفان» لا يعود
    assert "allRoutes.find(r => r.is_primary)" in html
    # اختيار الطريق من اللوحة يرسمه، ونقر الخريطة يعلّم النقطة والمقطع
    assert "data-route-i" in html
    assert "__zahmaPickedPx" in html
    assert "أقرب مقطع" in html
