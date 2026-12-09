"""مزود غوغل العابر — مدة رحلة كاملة عند الطلب، لا جامع مقاطع.

**لماذا عقد منفصل عن `TrafficSource`:** مصادر المقاطع تجيب «سرعة هذا
المقطع الآن». غوغل Routes يجيب سؤالاً آخر: «رحلة من A إلى B تنطلق
 الساعة T — كم تدوم مع المرور؟». خلط العقدين كان سيجبر أحدهما على
شكل الآخر. هذا العقد يُعيد مدة الرحلة فقط.

**حدود الاستعمال المدمجة في العقد (لا في الانضباط):**
  · نطلب الحقول الرقمية فقط (Field Mask): duration وstaticDuration
    وdistanceMeters — لا polyline، لا خطوات، لا وصف.
  · النتائج تُعاد للمستدعي للعرض العابر في لوحة قرار بلا خريطة،
    ولا تُخزَّن هنا ولا في الـAPI: هذا الملف لا يفتح أي كتابة لقاعدة
    بيانات أصلاً، فغياب التخزين بنيوي لا انضباطي.
  · البوابة (Settings.google_ephemeral_allowed) تُفحص قبل أي نقل —
    مفتاح مفقود أو قفل مفتوح يعني رفضاً صريحاً بلا طلب واحد.

انظر docs/11-hybrid-decision-panel-ar.md لقرار التفعيل الكتابي.
"""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

_ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
_FIELD_MASK = "routes.duration,routes.staticDuration,routes.distanceMeters"


class EphemeralDisabled(Exception):
    """المزود مقفل — يُرفع قبل أي اتصال شبكة."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class EphemeralLimitExceeded(Exception):
    """تجاوز سقف أوقات المغادرة في الطلب الواحد (حارس كلفة)."""


@dataclass(slots=True)
class TripDurationOption:
    """مدة رحلة واحدة لوقت مغادرة واحد — بلا أي هندسة غوغل."""

    depart_at: datetime
    duration_s: float
    static_duration_s: float | None = None
    distance_m: float | None = None
    source: str = "google_ephemeral"


Transport = Callable[[dict], dict]


def _parse_duration_s(value: str | None) -> float | None:
    """'5400s' → 5400.0 — صيغة مدة protobuf النصية."""
    if not value:
        return None
    text = value.strip().rstrip("s")
    try:
        return float(text)
    except ValueError:
        return None


def parse_routes_response(payload: dict, departures: list[datetime]) -> list[TripDurationOption]:
    """يستخرج المدد الرقمية فقط من رد computeRoutes.

    نأخذ أول مسار لكل استعلام ونرمي كل شيء آخر (polyline/steps يُهملان
    عمداً هنا ولو وصلا): ما لا نحتاج عرضه لا يدخل نموذجنا أصلاً.
    """
    routes = payload.get("routes") or []
    if not routes or not departures:
        return []
    first = routes[0]
    return [
        TripDurationOption(
            depart_at=departures[0],
            duration_s=_parse_duration_s(first.get("duration")) or 0.0,
            static_duration_s=_parse_duration_s(first.get("staticDuration")),
            distance_m=first.get("distanceMeters"),
        )
    ]


def build_request(
    origin: tuple[float, float],
    destination: tuple[float, float],
    departure: datetime,
) -> dict:
    """جسم طلب computeRoutes بأضيق حقول واعية بالمرور."""
    return {
        "origin": {"location": {"latLng": {"latitude": origin[0], "longitude": origin[1]}}},
        "destination": {
            "location": {"latLng": {"latitude": destination[0], "longitude": destination[1]}}
        },
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE_OPTIMAL",
        "departureTime": departure.isoformat(),
    }


class GoogleEphemeralProvider:
    """استعلام عابر لمدد رحلات عند أوقات مغادرة متعددة.

    الاستعلامات متوازية مفاهيمياً لكنها تسلسلية هنا عمداً: سقف
    `max_departures` يُفرض قبل أول طلب، والتسلسل يجعل الكلفة مرئية
    في السجل. كل رد يُحلَّل ويُرمى خامُه فوراً.
    """

    name = "google_ephemeral"

    def __init__(self, settings, transport: Transport | None = None):
        self._settings = settings
        self._transport = transport or self._http_transport

    def _http_transport(self, body: dict) -> dict:
        req = urllib.request.Request(
            _ROUTES_URL,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-Goog-Api-Key": self._settings.google_api_key.strip(),
                "X-Goog-FieldMask": _FIELD_MASK,
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
            return json.loads(resp.read().decode("utf-8"))

    def fetch_durations(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float],
        departures: list[datetime],
    ) -> list[TripDurationOption]:
        """مدد الرحلة عند كل وقت مغادرة — أو رفض صريح قبل أي شبكة."""
        s = self._settings
        if not s.google_ephemeral_enabled or not s.google_ephemeral_license_ack:
            raise EphemeralDisabled(
                "مزود غوغل العابر مقفل: يحتاج القفلين (تشغيل + إقرار ترخيص) معاً"
            )
        if not s.has_google_key:
            raise EphemeralDisabled("مزود غوغل العابر مقفل: لا مفتاح Google API")
        if len(departures) > s.google_ephemeral_max_departures:
            raise EphemeralLimitExceeded(
                f"{len(departures)} أوقات > السقف {s.google_ephemeral_max_departures} "
                "— حارس الكلفة يمنع الاستعلام الزائد"
            )
        out: list[TripDurationOption] = []
        for dep in departures:
            body = build_request(origin, destination, dep)
            payload = self._transport(body)
            out.extend(parse_routes_response(payload, [dep]))
        return out
