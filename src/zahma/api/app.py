"""واجهة HTTP — العقد بين المحرك والواجهة.

**المبدأ الحاكم هنا: الـAPI لا يعيد رقماً بلا تصنيف.**
كل استجابة تحمل `data_state` (measured/estimated/unknown) و`live_share`،
فالواجهة لا تحتاج أن تخمّن، ولا تستطيع أن تكذب بلا أن تكذب صراحةً على
حقل مُسمّى. هذا هو نفس مبدأ `routable` في المحرك، مرفوعاً طبقةً واحدة.

**ما لا يفعله هذا الملف:**
- لا يخزّن أي موقع مستخدم. لا `devices` ولا `places` ولا سجل طلبات
  يحمل إحداثيات. الطلب يُعالج ويُنسى.
- لا يرسم خريطة. لا بلاطات Mapbox/Google. لا شيء يُوهم بأن لدينا
  خريطة جاهزة.
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import text

from zahma.config import CORE_BBOX, PILOT_BBOX, PILOT_PLACES, coverage_of, get_settings
from zahma.db import session_scope

log = logging.getLogger("zahma.api")

STATIC_DIR = Path(__file__).parent / "static"

# حدود الطلب — أرقام معلنة لا مخفية.
MAX_HORIZON_MIN = 360
MAX_STEP_MIN = 60
MIN_STEP_MIN = 5
MIN_QUERY_LEN = 2

app = FastAPI(
    title="زحمة — API",
    description="قرار الخروج المبني على نمط أسبوعي مقيس. لا يعيد حالة حيّة.",
    version="0.1.0",
)


# ============================================================
# نماذج الطلب/الرد
# ============================================================

class Point(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)


class EstimateRequest(BaseModel):
    origin: Point
    destination: Point
    # وقت الخروج المحلي (Africa/Algiers). إن غاب: الآن.
    at: datetime | None = None
    # **«وبأي طريق؟»** — طلب البدائل صريح لا افتراضي.
    # المقارنة تكلّف توجيهاً ثانياً وثالثاً (~1 ثانية لكل منهما)، فلا
    # نحمّلها على كل طلب. من سأل «كم تستغرق؟» لا يحتاج دفع ثمن سؤال آخر.
    alternatives: bool = False


class DepartureRequest(EstimateRequest):
    horizon_min: int = Field(180, ge=0, le=MAX_HORIZON_MIN)
    step_min: int = Field(15, ge=MIN_STEP_MIN, le=MAX_STEP_MIN)
    # **الموعد النهائي للوصول** — «وصلني قبل 08:00، متى أخرج؟»
    # إن غاب لا نحسب آخر موعد خروج: السؤال نفسه بلا معنى بلا موعد.
    deadline: datetime | None = None


class DecisionRequest(EstimateRequest):
    """لوحة القرار الهجينة — أزمنة × طرق، وغوغل خلف موافقة صريحة.

    `want_google` وحده لا يكفي: `consent` يجب أن يكون True أيضاً،
    وإلا لا يُرسل أي إحداثي لأي طرف ثالث. هذا عقد الـAPI لا نصيحة UI.
    """

    want_google: bool = False
    consent: bool = False
    deadline: datetime | None = None


class ReportRequest(BaseModel):
    """بلاغ مستخدم عن حدث على الطريق — نقطة اختارها بنقرة + نوع."""

    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    kind: str = Field(..., pattern="^(accident|broken_down_vehicle|road_works|jam|road_closed)$")


@lru_cache(maxsize=1)
def _profiles_are_synthetic() -> bool:
    """هل ملفات التعريف مبنية على `mock` بدل قياس حقيقي؟

    لماذا نقرأ هذا من القاعدة بدل افتراضه: رأينا فعلياً ملفات مبنية على
    منحنى اصطناعي تُعرَض بعبارة «نمط أسبوعي **مقيس**». التسمية كانت
    تكذب بينما الرقم نفسه سليم. الوسم يجعل الواجهة تقول الحقيقة.
    """
    try:
        with session_scope() as s:
            v = s.execute(
                text("SELECT value FROM data_provenance WHERE key = 'profiles_source'")
            ).scalar()
        return v is not None and "mock" in v
    except Exception:  # noqa: BLE001
        # بلا جدول الوسم: نفترض الأسوأ لا الأحسن، فلا ندّعي قياساً.
        return True


def _state_payload(state: str) -> dict[str, str]:
    """شرح الحالة بالعربية — يُرسَل مع كل رد بدل أن تخترعه الواجهة."""
    if state == "estimated" and _profiles_are_synthetic():
        return "مقدَّر من نمط اصطناعي (بيانات تطوير) — لا يمثل واقع الطريق"
    return {
        "measured": "مقاس الآن من مصدر مسجّل",
        "estimated": "مقدَّر من نمط أسبوعي مقيس — ليس حالة آنية",
        "unknown": "مجهول — لا نملك قياساً لهذا المسار",
    }[state]


def _route_geometry(r) -> list[list[float]]:
    """هندسة المسار لخريطتنا — تعزيز، لا شرط.

    فشل الجلب (لا قاعدة/مقاطع وهمية) يعيد []: التقدير يجب أن ينجح
    حتى لو تعذّر الرسم، والواجهة تقول «تعذّر رسم المسار» بدل أن
    تنكسر الشاشة. الهندسة من شبكتنا حصراً — لا خط أي مزود خارجي.
    """
    try:
        from zahma.predict.engine import fetch_route_geometry

        ids = [e.segment_id for e in r.segments]
        return fetch_route_geometry(ids) if ids else []
    except Exception:  # noqa: BLE001 — الرسم اختياري
        return []


def _segment_geometries(r) -> list[dict[str, Any]]:
    """هندسة كل مقطع مع سرعته وحالته — لتلوين خريطتنا من بياناتنا.

    الفشل يعيد [] (الرسم يعود لخط واحد). الألوان في الواجهة من
    `speed_kmh` عندنا حصراً؛ لا إشارة خارجية تُلتقط هنا أبداً.
    """
    try:
        from zahma.predict.engine import fetch_segment_geometries

        ids = [e.segment_id for e in r.segments]
        if not ids:
            return []
        geoms = fetch_segment_geometries(ids)
        return [
            {
                "segment_id": e.segment_id,
                "speed_kmh": round(float(e.speed_kmh), 1),
                "basis": e.basis,
                "data_state": e.data_state,
                "coords": geoms.get(e.segment_id, []),
            }
            for e in r.segments
            if geoms.get(e.segment_id)
        ]
    except Exception:  # noqa: BLE001 — التلوين اختياري
        return []


def _route_to_dict(r) -> dict[str, Any]:
    return {
        "routable": bool(r.routable),
        "data_state": r.data_state,
        "data_state_label": _state_payload(r.data_state),
        "live_share": round(float(r.live_share), 4),
        "oldest_live_age_min": r.oldest_live_age_min,
        "duration_min": r.minutes,
        "duration_p90_min": r.minutes_p90,
        "uncertainty_min": r.uncertainty_min,
        "confidence": float(r.confidence),
        "basis_counts": dict(r.basis_counts),
        "weather_factor": float(r.weather_factor),
        "incident_penalty": float(r.incident_penalty),
        "warnings": list(r.warnings),
        "segments_n": len(r.segments),
        # **«بأي طريق؟» — أسماء الطرق لا عدد المقاطع.**
        # قائمة فارغة تعني «لا اسم معروف لهذا الممر»، لا «عطل»: 10.6% فقط
        # من مقاطع الشبكة مسمّاة. الواجهة تقول ذلك صراحةً.
        "waypoints": list(r.waypoints),
        # **هندسة المسار [lon,lat] لخريطتنا الواحدة** — قبل هذا كانت
        # الواجهة بطاقات نصية بلا خريطة إطلاقاً. [] تعني «تعذّر الرسم»
        # لا «لا مسار»؛ التقدير نفسه يبقى صالحاً وموثوقاً.
        "geometry": _route_geometry(r),
        # مقاطع ملونة بسرعاتنا: الواجهة تلوّن كل مقطع بـspeed_kmh
        # المقدّرة عندنا (نمط/قياس ذاتي) — لا لون غوغل على شبكتنا.
        "segment_geometries": _segment_geometries(r),
    }


ALGIERS = ZoneInfo("Africa/Algiers")


def _algiers_iso(dt: datetime) -> str:
    """الوقت كما يقرأه المستخدم على ساعته — بتوقيت الجزائر دائماً.

    **العطل الذي منع هذا:** الواجهة ترسل `at` بصيغة `...Z` (من
    `Date.toISOString()`)، والخادم يعيد `depart_at` بنفس المنطقة
    (`+00:00`). والواجهة تقتطع النص: `depart_at.slice(11, 16)`.

        أُدخل 07:30  →  أُرسل 06:30Z  →  أُعيد «06:30+00:00»  →  عُرض 06:30

    كل ساعة في التطبيق كانت **متأخرة ساعة كاملة** عن ساعة المستخدم:
    المنحنى يبدأ 06:30 لمن كتب 07:30، و«الأفضل: اخرج 10:45» تعني
    11:45. تطبيق يعطي مواعيد بتوقيت آخر أسوأ من تطبيق لا يعطي مواعيد.

    التوحيد في الخادم لا في الواجهة: العرض يجب أن يكون بتوقيت واحد
    مهما أرسل العميل — والعميل ليس مصدر الحقيقة للتوقيت.
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(ALGIERS).isoformat(timespec="minutes")


# ============================================================
# نقاط النهاية
# ============================================================

@app.get("/api/health")
def health() -> dict[str, Any]:
    """صحة الخدمة + هل قاعدة البيانات متاحة فعلاً.

    **لماذا نفحص القاعدة هنا:** خدمة تردّ 200 بينما لا تستطيع الحساب
    تكذب على المراقبة. `db.ok=False` يمنع ذلك.
    """
    from zahma.db import ping

    db: dict[str, Any]
    try:
        db = {"ok": True, **ping()}
    except Exception as exc:  # noqa: BLE001
        db = {"ok": False, "error": str(exc)[:200]}

    return {
        "service": "zahma",
        "version": app.version,
        "utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "db": db,
        # التغطية معلنة في الصحة أيضاً: من يقرأ الـAPI يعرف النطاق.
        "coverage": {
            "core_bbox": list(CORE_BBOX),
            "pilot_bbox": list(PILOT_BBOX),
        },
        # من يقرأ الصحة يعرف فوراً أن الأرقام اصطناعية، لا يسأل لاحقاً.
        "profiles_synthetic": _profiles_are_synthetic(),
    }


@app.get("/api/coverage")
def coverage(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
) -> dict[str, Any]:
    """أين تقع النقطة: core / pilot / outside — بسبب صريح.

    الواجهة تحتاج هذا قبل أي طلب تقدير: «خارج التغطية» رسالة مختلفة
    تماماً عن «لا مسار بين النقطتين».

    **الحدود مفروضة هنا لا في المحرك:** خطأ 999 درجة كان يمرّ ويعود
    «خارج التغطية» — جواب صحيح ظاهرياً لسؤال غير صالح. رفض الطلب
    الفاسد عند الحدّ يمنع هذا اللبس.
    """
    area = coverage_of(lat, lon)
    messages = {
        "core": "داخل نطاق العاصمة — الشبكة مبنية بالكامل",
        "pilot": "داخل نطاق المحور التجريبي (خميس مليانة/عين الدفلى)",
        "outside": "خارج نطاق التغطية الحالي — لا ندّعي معرفة هنا",
    }
    return {"area": area, "message": messages[area]}


@app.get("/api/places")
def places() -> dict[str, Any]:
    """نقاط الاختيار السريع في الواجهة — المحور + محاور العاصمة.

    **العطل الذي أصلحه هذا:** كان يعيد `PILOT_PLACES` فقط، أي أربع
    بلدات. فمن يفتح التطبيق في العاصمة يرى أربعة خيارات لا أحد منها
    مدينته، ويظن أن التطبيق لا يعرفها. بينما القاعدة تعرف 30 محوراً
    نواتيّاً محقّقاً من Nominatim.

    الترتيب: المحور التجريبي أولاً (هو أول سوق)، ثم العاصمة.
    """
    from zahma.graph.corridors import HUBS_CORE

    out: list[dict[str, Any]] = [
        {"label": label, "lat": lat, "lon": lon, "kind": "pilot"}
        for lat, lon, label in PILOT_PLACES
    ]
    seen = {(round(lat, 4), round(lon, 4)) for lat, lon, _l in PILOT_PLACES}
    for name, lat, lon, _w in HUBS_CORE:
        key = (round(lat, 4), round(lon, 4))
        if key in seen:
            continue
        seen.add(key)
        out.append({"label": name, "lat": lat, "lon": lon, "kind": "core"})
    return {"places": out}


@app.get("/api/search")
def search(
    q: str = Query(..., min_length=MIN_QUERY_LEN, max_length=80),
    limit: int = Query(8, ge=1, le=20),
) -> dict[str, Any]:
    """ابحث عن مكان بالاسم داخل شبكتنا — بلا خدمة خارجية.

    **ما لا يفعله هذا:** لا يرسل `q` إلى Nominatim أو Mapbox أو Google.
    البحث يجري في جدول `segments` عندنا. لا شيء يخرج.

    **وما يعيده بصدق:** إن لم نجد، نعيد قائمة فارغة مع تفسير — لا
    نقترح مكاناً من مصدر آخر لا نغطيه.
    """
    from zahma.api.search import search_places

    hits = search_places(q, limit=limit)
    return {
        "query": q,
        "count": len(hits),
        "places": [
            {
                "label": h.label,
                "lat": round(h.lat, 6),
                "lon": round(h.lon, 6),
                "road_class": h.road_class,
                "seg_count": h.seg_count,
                "area": coverage_of(h.lat, h.lon),
            }
            for h in hits
        ],
        "note": None if hits else "لا نتائج في شبكتنا — لا نقترح أماكن خارجها.",
    }


@app.post("/api/estimate")
def estimate(req: EstimateRequest) -> JSONResponse:
    """تقدير رحلة واحدة — على المسار الحقيقي، بلا ادعاء حيّ.

    **الفشل ليس خطأً في الخدمة.** نقطة خارج الشبكة تعيد 200 مع
    `routable=false` وسبب صريح — لأن 4xx يوحي بأن العميل أخطأ،
    وهو لم يخطئ: هو فقط في مكان لا نعرفه. الواجهة تعرض السبب.
    """
    from zahma.predict.engine import compare_routes, estimate_route

    when = req.at
    try:
        if req.alternatives:
            # **مسار واحد يعطي «كم تستغرق»، ومسارات متعددة تعطي «بأي
            # طريق».** هذا الفرق هو نصف وعد التطبيق، وكان غائباً.
            cmp_ = compare_routes(
                req.origin.lat, req.origin.lon,
                req.destination.lat, req.destination.lon,
                when=when,
            )
            first = cmp_[0]
            payload = _route_to_dict(first)
            payload["origin_area"] = coverage_of(req.origin.lat, req.origin.lon)
            payload["destination_area"] = coverage_of(
                req.destination.lat, req.destination.lon
            )
            payload["alternatives"] = [
                {
                    **_route_to_dict(e),
                    # التسمية هنا ليست زخرفة: بديل أبطأ بـ30% يجب أن
                    # يقول ذلك صراحةً، لا أن يُعرض كخيار مكافئ.
                    "is_primary": i == 0,
                }
                for i, e in enumerate(cmp_)
            ]
            payload["alternatives_n"] = len(cmp_)
            if len(cmp_) == 1:
                payload["alternatives_note"] = (
                    "لا يوجد طريق بديل مختلف فعلاً بين هاتين النقطتين — "
                    "أي ممر آخر يشارك هذا الطريق في معظم طوله."
                )
            return JSONResponse(payload)

        r = estimate_route(
            req.origin.lat, req.origin.lon,
            req.destination.lat, req.destination.lon,
            when=when,
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("estimate failed")
        raise HTTPException(
            status_code=503,
            detail={
                "error": "engine_unavailable",
                "message": "المحرّك غير متاح الآن — تحقّق من قاعدة البيانات والشبكة",
                "detail": str(exc)[:300],
            },
        ) from exc

    payload = _route_to_dict(r)
    payload["origin_area"] = coverage_of(req.origin.lat, req.origin.lon)
    payload["destination_area"] = coverage_of(req.destination.lat, req.destination.lon)
    return JSONResponse(payload)


@app.post("/api/departure")
def departure(req: DepartureRequest) -> JSONResponse:
    """منحنى الخروج — على مسار مثبَّت واحد.

    **سبب تثبيت المسار:** لو أعدنا التوجيه لكل نقطة لقارنّا رحلات
    مختلفة وأسمّيناها «أوقات مختلفة». القياس على 261 مقابل 317 مقطعاً
    أثبت أن 78% من التذبذب كان من تغيّر المسار لا من تغيّر السرعة.
    """
    from zahma.predict.engine import best_departure, departure_curve

    try:
        curve = departure_curve(
            req.origin.lat, req.origin.lon,
            req.destination.lat, req.destination.lon,
            horizon_min=req.horizon_min, step_min=req.step_min,
            now=req.at,
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("departure failed")
        raise HTTPException(
            status_code=503,
            detail={
                "error": "engine_unavailable",
                "message": "المحرّك غير متاح الآن",
                "detail": str(exc)[:300],
            },
        ) from exc

    if not curve:
        return JSONResponse(
            {
                "routable": False,
                "data_state": "unknown",
                "data_state_label": _state_payload("unknown"),
                "warnings": ["تعذّر إيجاد مسار متصل بين النقطتين"],
                "options": [],
                "best": None,
            }
        )

    opts = [
        {
            "depart_at": _algiers_iso(o.depart_at),
            "arrive_at": _algiers_iso(o.arrive_at),
            "duration_min": round(o.duration_s / 60, 1),
            "duration_p90_min": round(o.duration_p90_s / 60, 1),
            "confidence": round(float(o.confidence), 3),
            "saving_vs_now_min": round(o.saving_vs_now_s / 60, 1),
            "data_state": o.data_state,
            "data_state_label": _state_payload(o.data_state),
        }
        for o in curve
    ]

    best = best_departure(curve, min_confidence=0.3)

    # «وصلني قبل 08:00 — متى أخرج؟» تُحسب من نفس المنحنى، لا بمنحنى ثانٍ.
    # حسابها بمنحنى منفصل كان يُنتج رقمين مختلفين لنفس السؤال.
    late = None
    late_reason = None
    if req.deadline is not None:
        from zahma.predict.engine import latest_departure_explained

        late, late_reason = latest_departure_explained(
            curve, req.deadline, confidence_target=0.8
        )

    # **حالة المنحنى = أسوأ حالة بين نقاطه، لا أفضل.**
    # منحنى فيه نقطة واحدة «مقاسة» وتسعة «مقدَّرة» هو منحنى مقدَّر.
    # أخذ الأفضل يجمّل الصورة على حساب الحقيقة.
    states = {o.data_state for o in curve}
    if "unknown" in states and len(states) == 1:
        curve_state = "unknown"
    elif states == {"measured"}:
        curve_state = "measured"
    else:
        curve_state = "estimated"

    return JSONResponse(
        {
            "routable": True,
            # **المنحنى مبني على نمط أسبوعي، حتى لو كانت نقطة الصفر «الآن».**
            # `departure_curve` لا يقرأ مصدراً حياً إلا للنافذة القريبة،
            # وبقية النقاط ملفات تعريف. الوسم العام يبقى «مقدَّر».
            "data_state": curve_state,
            "data_state_label": _state_payload(curve_state),
            "options": opts,
            "best": (
                {
                    "depart_at": _algiers_iso(best.depart_at),
                    "duration_min": round(best.duration_s / 60, 1),
                    "saving_vs_now_min": round(
                        (curve[0].duration_s - best.duration_s) / 60, 1
                    ),
                    "data_state": best.data_state,
                    "data_state_label": _state_payload(best.data_state),
                    # هل التوصية هي «الآن» لأن الانتظار لا يستحق؟
                    # الواجهة تحتاج هذا الفرق: «اخرج الآن» ليست توصية
                    # ضعيفة، بل نتيجة أن كل الأوقات الأخرى داخل الضجيج.
                    "is_now": best.depart_at == curve[0].depart_at,
                }
                if best
                else None
            ),
            # **«وصلني قبل 08:00 — متى أخرج؟»** — السؤال الذي يسأله
            # المستخدم فعلاً. `latest_departure_for_deadline` كانت مكتوبة
            # ومُختبَرة لكنها غير موصولة بأي شيء: الكود موجود والمنتج
            # لا يعرضها. نصف ميزة أسوأ من غيابها لأنها تُوهم بأنها موجودة.
            #
            # تُحسب فقط إن أرسل المستخدم موعداً. بلا موعد لا معنى لسؤال
            # «آخر موعد خروج».
            "latest_departure": (
                {
                    "depart_at": _algiers_iso(late.depart_at),
                    "arrive_at": _algiers_iso(late.arrive_at),
                    "duration_min": round(late.duration_s / 60, 1),
                    "duration_p90_min": round(late.duration_p90_s / 60, 1),
                    "confidence": round(float(late.confidence), 3),
                    "data_state": late.data_state,
                    "data_state_label": _state_payload(late.data_state),
                    "deadline": _algiers_iso(req.deadline)
                    if req.deadline
                    else None,
                    # **p90 لا p50 — وهذا اختيار مقصود.** المستخدم يفضّل
                    # الوصول مبكراً على التأخر؛ الوعد بـp50 يعني أن نصف
                    # الرحلات تصل متأخرة. الوعد بـp90 صادق.
                    "basis": "p90",
                }
                if late
                else None
            ),
            # **سبب غياب الجواب** — «لا» واحدة لها معنيان، فلا تُرسَل واحدة.
            #   too_late      لا خروج في المنحنى يصل في الوقت؛ الانتظار لا ينفع.
            #   beyond_curve  المنحنى لا يمتد إلى الموعد؛ لا نملك تقديراً له.
            # الواجهة تحتاج الفرق لتقول الحقيقة بدل نصيحة خاطئة.
            "latest_departure_reason": late_reason,
        }
    )


# ============================================================
# لوحة القرار الهجينة + بلاغات المستخدمين
# ============================================================

def _google_panel_status(want: bool, consent: bool, allowed: bool) -> str:
    """حالة غوغل في اللوحة — قرار نقيّ يُختبر بلا شبكة ولا قاعدة.

    الترتيب مقصود: «لم يُطلب» قبل «بلا موافقة» قبل «مقفل».
    الموافقة شرط عقد API لا أخلاق واجهة: غيابها يمنع أي إرسال
    إحداثيات لطرف ثالث حتى لو كان المزود مفعّلاً من الإعدادات.
    """
    if not want:
        return "not_wanted"
    if not consent:
        return "consent_required"
    if not allowed:
        return "disabled"
    return "ready"


_PANEL_OFFSETS_MIN = (0, 30, 60, 120)


@app.post("/api/decision")
def decision(req: DecisionRequest) -> JSONResponse:
    """لوحة القرار: أزمنة خروج × أزرار طرق، وغوغل نصاً فقط في اللوحة.

    الأرقام «عندنا» من منحنى الخروج على المسار المثبت ومن مقارنة
    الطرق على شبكتنا — تعمل كلياً بلا غوغل. أرقام غوغل (إن فُعّلت
    وبإذن كتابي لاحقاً) تُرفق لكل زمن كنص في هذه اللوحة وحدها؛
    لا تدخل حقل خريطة ولا تُلتقط على مقطع ولا تُخزَّن.
    """
    from zahma.predict.engine import (
        compare_routes,
        departure_curve,
        latest_departure_explained,
    )

    when = req.at or datetime.now(UTC)
    settings = get_settings()
    g_status = _google_panel_status(
        req.want_google, req.consent, settings.google_ephemeral_allowed
    )

    try:
        curve = departure_curve(
            req.origin.lat, req.origin.lon,
            req.destination.lat, req.destination.lon,
            horizon_min=120, step_min=30, now=when,
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("decision curve failed")
        raise HTTPException(
            status_code=503,
            detail={
                "error": "engine_unavailable",
                "message": "المحرّك غير متاح الآن",
                "detail": str(exc)[:300],
            },
        ) from exc

    if not curve:
        return JSONResponse(
            {
                "routable": False,
                "warnings": ["تعذّر إيجاد مسار متصل بين النقطتين"],
                "times": [],
                "routes": [],
                "deadline": None,
                "google": {"status": g_status, "times": {}},
            }
        )

    # أزرار الطرق من شبكتنا — مقارنة كاملة عند وقت الطلب
    try:
        routes = compare_routes(
            req.origin.lat, req.origin.lon,
            req.destination.lat, req.destination.lon,
            when=when, now=when,
        )
        route_dicts = [_route_to_dict(r) for r in routes]
    except Exception:  # noqa: BLE001 — الأزمنة تبقى صالحة بلا طرق
        route_dicts = []

    # غوغل العابر: فقط بعد موافقة صريحة وبوابات الإعدادات، وبسقف الكلفة.
    google_by_depart: dict[str, dict[str, Any]] = {}
    if g_status == "ready":
        from zahma.sources.google_ephemeral import GoogleEphemeralProvider

        deps = [when + timedelta(minutes=m) for m in _PANEL_OFFSETS_MIN]
        deps = deps[: settings.google_ephemeral_max_departures]
        try:
            opts = GoogleEphemeralProvider(settings).fetch_durations(
                (req.origin.lat, req.origin.lon),
                (req.destination.lat, req.destination.lon),
                deps,
            )
            for o in opts:
                google_by_depart[_algiers_iso(o.depart_at)] = {
                    "duration_min": round(o.duration_s / 60, 1),
                    "static_min": (
                        round(o.static_duration_s / 60, 1) if o.static_duration_s else None
                    ),
                    "distance_m": o.distance_m,
                }
            g_status = "ok" if google_by_depart else "unavailable"
        except Exception as exc:  # noqa: BLE001 — اللوحة تبقى بنمطنا
            log.warning("google ephemeral unavailable: %s", exc)
            g_status = "unavailable"

    times = []
    for o in curve:
        mins = int((o.depart_at - when).total_seconds() // 60)
        if mins not in _PANEL_OFFSETS_MIN:
            continue
        key = _algiers_iso(o.depart_at)
        times.append(
            {
                "depart_at": key,
                "ours": {
                    "duration_min": round(o.duration_s / 60, 1),
                    "duration_p90_min": round(o.duration_p90_s / 60, 1),
                    "confidence": round(float(o.confidence), 3),
                    "data_state": o.data_state,
                    "data_state_label": _state_payload(o.data_state),
                },
                "google": google_by_depart.get(key),
            }
        )

    deadline_payload = None
    if req.deadline:
        late, reason = latest_departure_explained(
            curve, req.deadline, confidence_target=0.8
        )
        deadline_payload = {
            "latest": (
                {
                    "depart_at": _algiers_iso(late.depart_at),
                    "arrive_at": _algiers_iso(late.arrive_at),
                    "duration_p90_min": round(late.duration_p90_s / 60, 1),
                }
                if late
                else None
            ),
            "reason": reason,
        }

    return JSONResponse(
        {
            "routable": True,
            "times": times,
            "routes": route_dicts,
            "deadline": deadline_payload,
            "google": {
                "status": g_status,
                "attribution": (
                    "المصدر: Google Maps Platform — أرقام كما أعيدت، بلا تخزين."
                    if g_status == "ok"
                    else None
                ),
            },
        }
    )


_report_last_by_ip: dict[str, datetime] = {}
_REPORT_MIN_INTERVAL_S = 60


@app.post("/api/report")
def report(req: ReportRequest, request: Request) -> JSONResponse:
    """بلاغ مستخدم عن حادث/بطء عند نقطة نقرها على خريطتنا.

    **حدود صادقة:** المصدر `probe` بعقوبة سقفها 1.10 في المحرك —
    بلاغ واحد لا يغلق طريقاً على الجميع. نقطة بلا مقطع قريب (<2كم)
    تُحفظ بلا ربط مقطع ولا تؤثر في أي تقدير. معدل: بلاغ واحد/دقيقة
    للعنوان (حارس إساءة بسيط داخل العملية — ليس توزيعياً).
    """
    settings = get_settings()
    if not settings.user_reports_allowed:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "user_reports_disabled",
                "message": "استقبال البلاغات غير مفعّل بعد — نعمل على التصريح اللازم.",
            },
        )

    ip = request.client.host if request.client else "unknown"
    now = datetime.now(UTC)
    last = _report_last_by_ip.get(ip)
    if last and (now - last).total_seconds() < _REPORT_MIN_INTERVAL_S:
        raise HTTPException(
            status_code=429,
            detail={
                "error": "rate_limited",
                "message": "بلاغ واحد في الدقيقة — انتظر قليلاً ثم حاول مجدداً.",
            },
        )

    try:
        with session_scope() as s:
            row = s.execute(
                text(
                    """
                    SELECT seg_id,
                           ST_Distance(
                             geom::geography,
                             ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography
                           ) AS dist_m
                    FROM segments
                    ORDER BY geom <#> ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)
                    LIMIT 1
                    """
                ),
                {"lat": req.lat, "lon": req.lon},
            ).mappings().first()
            seg_id = None
            snapped = False
            if row and float(row["dist_m"]) <= 2000:
                seg_id = int(row["seg_id"])
                snapped = True
            s.execute(
                text(
                    """
                    INSERT INTO incidents
                      (source, external_id, ts_utc, category_name, severity,
                       description, geom, segment_id)
                    VALUES ('probe', :ext, :ts, :kind, 2,
                            'بلاغ مستخدم عبر الواجهة',
                            ST_SetSRID(ST_MakePoint(:lon, :lat), 4326), :seg)
                    """
                ),
                {
                    "ext": uuid.uuid4().hex,
                    "ts": now,
                    "kind": req.kind,
                    "lon": req.lon,
                    "lat": req.lat,
                    "seg": seg_id,
                },
            )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        log.exception("report failed")
        raise HTTPException(
            status_code=503,
            detail={
                "error": "engine_unavailable",
                "message": "تعذّر حفظ البلاغ الآن",
                "detail": str(exc)[:300],
            },
        ) from exc

    _report_last_by_ip[ip] = now
    return JSONResponse(
        {
            "ok": True,
            "segment_id": seg_id,
            "snapped": snapped,
            "unverified": True,
            "message": (
                "استلمنا بلاغك — يظهر كتحذير غير متحقق منه حتى تتعدد البلاغات."
                if snapped
                else "استلمنا بلاغك — النقطة بعيدة عن شبكتنا فحُفظت بلا ربط بطريق."
            ),
        }
    )


# ============================================================
# الواجهة (PWA)
# ============================================================

@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/manifest.webmanifest")
def manifest() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "manifest.webmanifest",
        media_type="application/manifest+json",
    )


if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
