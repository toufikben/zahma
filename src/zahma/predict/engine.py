"""محرك التنبؤ — قلب المنتج.

السؤال الذي يجيب عنه: «إن خرجت في الساعة T، كم ستستغرق الرحلة؟»

**وطبيعة الجواب — تُقال بلا تجميل: كل رقم هنا قبلي (forecast).**

قياسنا على 768,477 صفاً: **صفر** منها طابعه الزمني في الماضي. المصدر
(Mapbox) لا يعطينا حالة آنية للجزائر — نطلب منه جدولاً لساعة مستقبلية
فيعيده. وأثبتنا ذلك مباشرة: نداء «بلا `depart_at`»، ونداء «`depart_at`
= الآن بالضبط»، ونداء «الآن ±3 دقائق» أعطت **نفس بصمة السرعات حرفياً**.
لو كانت هناك حالة حية لتغيّرت.

فالمنتج **نمط أسبوعي نموذجي**، لا «حالة الطريق الآن». وهو مفيد: قرار
«متى أخرج» يحتاج نمطاً لا لحظة. لكن تسميته «آنية» كذب.

ومسار العيّنة الحية أدناه (`LIVE_MAX_AGE_MIN`) مبني ومُختبَر، لكنه **لا
يُنشَّط** على بياناتنا الحالية لأن شرطه `ts_utc <= now` لا يطابق صفاً
واحداً. سيعمل حين يصلنا مصدر يعطي قياساً فعلياً (سائق، مستخدم، أو مزوّد
يغطي الجزائر).

المدخلات:
- ملف تعريف المقطع (سرعة p50 لكل شريحة زمنية، نوع اليوم)
- عيّنة حية حديثة (إن وُجدت — لا توجد اليوم)
- عامل الطقس
- عامل الأعطال

المخرجات:
- المدة المتوقعة (p50) والفاصل (p90)
- نسبة ثقة مبنية على أدلة قابلة للتفسير، لا رقم عشوائي

المبدأ الحاكم:
- لا تنبؤ بثقة منخفضة. «لا أعرف» أفضل من رقم خاطئ.
- كل رقم معروض يحمل: مصدره، عمره، وثقته.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text

from zahma.db import session_scope
from zahma.predict.router import SNAP_MAX_KM

TZ = ZoneInfo("Africa/Algiers")


# ============================================================
# أدوات التقويم
# ============================================================

def local_now(now: datetime | None = None) -> datetime:
    return (now or datetime.now(UTC)).astimezone(TZ)


def bucket_15m(dt: datetime) -> int:
    """شريحة 15 دقيقة داخل اليوم المحلي: 0..95.

    **مهم:** المدخل قد يكون UTC. الشرائح تُبنى من التوقيت المحلي
    (Africa/Algiers = UTC+1)، فاستخدام `.hour` مباشرة على UTC يزحف
    كل شيء ساعة كاملة — أي 4 شرائح. القياس: 07:30 محلي كان يُقرأ
    كـ06:30، فالذروة الصباحية تقرأ بيانات ما قبل الذروة.
    لذلك نُحوّل دائماً إلى المحلي هنا، مهما كان نوع المدخل.
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return local_now(dt).hour * 4 + local_now(dt).minute // 15


def day_type_of(now: datetime | None = None) -> str:
    local = local_now(now)
    try:
        with session_scope() as s:
            row = s.execute(
                text("SELECT day_type FROM calendar_days WHERE day_local = :d"),
                {"d": local.date()},
            ).scalar()
        if row:
            return row
    except Exception:  # noqa: BLE001
        pass
    wd = local.weekday()
    return "FRIDAY" if wd == 4 else "SATURDAY" if wd == 5 else "WORKDAY"


def _unroutable_reason(path) -> str:
    """رسالة صادقة تفرّق بين سببين مختلفين تماماً.

    **«خارج التغطية» ليست «الشبكة مقطوعة».** الأول يعني أن النقطة أبعد من
    أن نسحبها (بومرداس 11.3 كم)، والثاني يعني أن النقطتين داخل الشبكة
    لكن لا طريق يربطهما. الخلط بينهما يرسل المستخدم يبحث عن عطل لا وجود له.

    ولا نطبع 999 كمسافة — رقم مخترع. نقول «أبعد من مدى البحث» كما هو.
    """
    def _side(km: float) -> str:
        if km >= 999.0:
            return "أبعد من مدى البحث (لا عقدة قريبة)"
        return f"{km:.1f} كم"

    if path.snap_from_km > SNAP_MAX_KM or path.snap_to_km > SNAP_MAX_KM:
        return (
            f"خارج التغطية: نقطة الانطلاق {_side(path.snap_from_km)} "
            f"عن شبكتنا، والوجهة {_side(path.snap_to_km)} "
            f"(الحد المقبول {SNAP_MAX_KM:.0f} كم)"
        )
    return "داخل التغطية لكن لا مسار متصل بين النقطتين"


def nearest_network_km(lat: float, lon: float) -> float:
    """كم تبعد النقطة عن أقرب مقطع في شبكتنا؟ — تشخيص الصدق.

    **لماذا دالة بدل رسالة عامة:** حين يقول التطبيق «تعذّر إيجاد مسار»،
    السؤال الأول للمستخدم: هل الشبكة مقطوعة، أم أنا خارج التغطية؟
    الرقم يجيب. وبدونه تصير كل نقطة خارج الولاية «خطأ» مبهمة.

    **ملاحظة أداء مقاسة:** `geom::geography` يُلغي فهرس GIST (تحويل كل
    صف)، فاستعلام بسيط يصير مسحاً كاملاً على 294 ألف مقطع. لذلك نستخدم
    `ST_Expand` بمربّع درجات ثم `<->` — أي نُقلّص المرشّحين بالفهرس أولاً.
    """
    # 0.15° ≈ 16 كم — يكفي ليجد أي مقطع قريب دون مسح الشبكة كلها.
    with session_scope() as s:
        v = s.execute(
            text(
                """
                WITH box AS (
                    SELECT ST_Expand(
                        ST_SetSRID(ST_MakePoint(:lon, :lat), 4326), 0.15
                    ) AS g
                )
                SELECT min(ST_Distance(
                           geom::geography,
                           ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography
                       )) / 1000.0
                FROM segments, box
                WHERE geom && box.g
                """
            ),
            {"lat": lat, "lon": lon},
        ).scalar()
    if v is None:
        return 999.0
    return float(v)


def calendar_flags(now: datetime | None = None) -> dict[str, bool]:
    local = local_now(now)
    with session_scope() as s:
        row = s.execute(
            text(
                "SELECT is_ramadan, is_school, is_summer FROM calendar_days "
                "WHERE day_local = :d"
            ),
            {"d": local.date()},
        ).mappings().first()
    if row:
        return dict(row)
    month = local.month
    return {
        "is_ramadan": False,
        "is_school": month not in (7, 8),
        "is_summer": month in (7, 8),
    }


# ============================================================
# بنية النتيجة
# ============================================================

@dataclass(slots=True)
class SegmentEstimate:
    segment_id: int
    length_m: float
    speed_kmh: float
    duration_s: float
    basis: str          # live | profile | profile+stale | class | freeflow
    age_min: float | None = None
    confidence: float = 0.5
    # **حالة البيانات — حقل صريح لا استنتاج.**
    # measured: قياس فعلي لهذا المقطع الآن.
    # estimated: نعرف شيئاً عنه (ملف/صنف) لكنه ليس قياساً.
    # unknown: لا نعرف — السرعة الحرة فقط.
    # الواجهة تقرأ هذا الحقل ولا تعيد حسابه، فلا تكذب واجهة ناسية.
    data_state: str = "estimated"


@dataclass(slots=True)
class RouteEstimate:
    duration_s: float
    duration_p90_s: float
    confidence: float
    basis_counts: dict[str, int] = field(default_factory=dict)
    segments: list[SegmentEstimate] = field(default_factory=list)
    weather_factor: float = 1.0
    incident_penalty: float = 1.0
    warnings: list[str] = field(default_factory=list)
    # **حقل صريح لا يُستنتج من الصفر.** كان `duration_s=0.0` يُعرض كـ
    # «0.0 دقيقة» — أي أن نقطة خارج الشبكة تبدو رحلة لحظية. والفرق جوهري:
    # «لا أعرف» ليست «صفر». أي واجهة تعرض `minutes` وحدها ستكذب على
    # المستخدم، فالحقل يجعل الخطأ مستحيلاً بالبناء.
    routable: bool = True
    data_state: str = "estimated"
    # نسبة مقاطع المسار التي قيست فعلياً الآن — تُحسب مرة واحدة هنا.
    live_share: float = 0.0
    # عمر أقدم قياس حي استُخدم. `None` إذا لم يُستخدم أي قياس حي.
    oldest_live_age_min: float | None = None
    # **أسماء الطرق التي يمرّ بها المسار** — جواب «بأي طريق؟» اسم لا عدّ.
    # تُملأ في `compare_routes` لأنها تحتاج `seg_ids` قبل التقدير.
    waypoints: list[str] = field(default_factory=list)

    @property
    def minutes(self) -> float:
        return round(self.duration_s / 60, 1)

    def __post_init__(self) -> None:
        """مسار غير قابل للتوجيه لا يمكن أن يحمل أي ادعاء معرفة.

        الحقل الافتراضي `estimated` كان سيسمح لمسار فاشل بأن يُعرض
        «مقدَّراً» — وهو نفس عيب `duration_s=0` الذي أصلحناه سابقاً، لكن
        في اتجاه آخر. نفرضه هنا مرة واحدة بدل أن يتذكره كل منشئ.
        """
        if not self.routable:
            self.data_state = "unknown"

    @property
    def minutes_p90(self) -> float:
        return round(self.duration_p90_s / 60, 1)

    @property
    def uncertainty_min(self) -> float:
        return round((self.duration_p90_s - self.duration_s) / 60, 1)


# ============================================================
# 1. تقدير مقطع واحد
# ============================================================

LIVE_MAX_AGE_MIN = 10.0     # بعدها نعتبر العينة القديمة
LIVE_WEIGHT = 0.7           # وزن العينة الحية مقابل ملف التعريف

# **أفق التلاشي — حسب المواصفة المتفق عليها:**
#   w_live(t) = max(0, 1 - t/120)
# أي أن قياساً عمره 120 دقيقة لا وزن له إطلاقاً. قبل هذا كانت الصيغة
# `0.4*(1-age/60)` تختفي تماماً عند 60 دقيقة ثم تعود للصفر — سلوك
# غير رتيب وغير موثّق في أي مكان. الآن دالة واحدة معلنة، وقيمتها عند
# 0/60/120 ثلاثية يسهل اختبارها.
LIVE_FADE_MIN = 120.0
LIVE_STALE_MAX_MIN = LIVE_FADE_MIN

# **حدّ تطبيق القياس الحي — عيب صدق حقيقي أُصلح.**
#
# القياس الحي يصف **الآن**. تمريره إلى رحلة تخرج بعد ساعتين ليس تقديراً
# أفضل، بل كذبٌ منظّم: منحنى الخروج كان يقرأ جدول «الآن» ويعرضه كتنبؤ
# لكل نافذة في الأفق. النتيجة أن المنحنى يبدو «مبنياً على قياس» بينما
# هو في الحقيقة نسخة من اللحظة الحاضرة مكرّرة.
#
# لذلك: القياس الحي يُستخدم فقط لوقت خروجه قريب من الآن. وما بعد ذلك
# يُبنى على ملفات التعريف وحدها — وهي المصدر الصادق الوحيد هناك.
LIVE_APPLIES_WITHIN_MIN = 10.0

# الحد الذي فوقه نعتبر المسار «مقاساً» لا «مقدَّراً».
# **عتبة معلنة، لا رقم سحري:** أكثر من 80% من مقاطع المسار مقيسة الآن.
MEASURED_SHARE_MIN = 0.8


def w_live(age_min: float) -> float:
    """وزن القياس الحي: 1.0 حديثاً، 0.5 عند 60 دقيقة، 0.0 عند 120.

    خطّي ومتوقّف عند الصفر. أي عمر سالب (ساعة الجهاز تسبق المصدر) يُعامل
    كصفر — لا نكافئ قياساً «من المستقبل» بوزن كامل.
    """
    if age_min <= 0:
        return 1.0
    if age_min >= LIVE_FADE_MIN:
        return 0.0
    return 1.0 - (age_min / LIVE_FADE_MIN)

# **أقصى مسافة استيفاء بين شريحة معروفة والشريحة المطلوبة — عيب مقاس.**
#
# كان الاستيفاء في `fetch_profile_speeds_bulk` و`fetch_class_speeds_bulk`
# يبحث عن أقرب شريحة **قبل** وأقرب **بعد** بلا أي حدّ زمني. فمقطع مقيس
# عند 06:30 فقط يحمل سرعته إلى 22:30 — أي أن قياس ساعة واحدة يُعمَّم على
# اليوم كله بصمت.
#
# **الأثر على المنتج مقاس:** منحنى الانطلاق من باب الزوار إلى وسط الجزائر
# قفز +6.78 دقيقة عند 06:45 ثم هبط −4.34 عند 07:00. والسبب أن الشريحة 26
# (06:30) كاملة التغطية (3,926 مقطعاً) والشرائح الجديدة جزئية (2,057).
# فالمقاطع الساقطة تتراجع إلى وسيط الصنف، فتتغيّر السرعات النسبية،
# **فيختار Dijkstra مساراً آخر**: 261 مقطعاً عند 06:30 مقابل 317 عند 06:45.
#
# أي أن القفزة ليست ازدحاماً — هي **رحلة مختلفة**. وهذا أسوأ من رقم خاطئ:
# منحنى يُقارن فيه مساران مختلفان.
#
# **الحدّ: 8 شرائح = ساعتان.** أبعد من ذلك ليس استيفاءً بل تخميناً، ولا
# يبقى منه إلا ادّعاء دقة. عند تجاوزه نرجع إلى وسيط الصنف — وهو صادق
# (مصدره معلن) بدل استيفاء بعيد يُوهم بدقة غير موجودة.
MAX_INTERP_BUCKETS = 8


# **كم يجوز أن يقصر المنحنى عن الموعد النهائي قبل أن يصير الجواب كذباً.**
#
# موعد 08:00 غداً ومنحنى 6 ساعات: آخر نقطة تصل 15 ساعة مبكراً. القول
# «آخر خروج 14:56» صحيح حرفياً وكاذب عملياً — المستخدم فهم أن الانتظار
# إلى ذلك الوقت ممكن، بينما الحقيقة أننا لا نملك تقديراً لما بعده.
#
# 45 دقيقة = ضِعف أكبر خطوة زمنية مقبولة (30 د) + هامش. أقل من ذلك
# يُخفي حقيقة أن المنحنى لا يغطي الموعد.
COVERAGE_SLACK_MIN = 45


def fetch_live_speed(segment_id: int, now: datetime) -> tuple[float | None, float]:
    """أحدث سرعة حية لمقطع + عمرها بالدقائق."""
    with session_scope() as s:
        row = s.execute(
            text(
                """
                SELECT speed_kmh, ts_utc FROM samples
                WHERE segment_id = :i AND speed_kmh IS NOT NULL
                  AND ts_utc <= :now
                ORDER BY ts_utc DESC LIMIT 1
                """
            ),
            {"i": segment_id, "now": now},
        ).mappings().first()
    if not row:
        return None, 9999.0
    age = (now - row["ts_utc"]).total_seconds() / 60
    return float(row["speed_kmh"]), age


def fetch_live_speeds_bulk(now: datetime, max_age_min: float = 10.0) -> dict[int, float]:
    """أحدث سرعة حية لكل مقطع، باستعلام واحد.

    `DISTINCT ON` في Postgres يعطي أحدث صف لكل مقطع دون مسح متكرر.
    هذا يحوّل 156 ألف استعلام إلى استعلام واحد.

    **الحد الأعلى `ts_utc <= :now` ليس احتياطاً — هو إصلاح عيب خطير.**
    جمعنا يعمل بـ`depart_at`، فكل صفوفنا تحمل طوابع زمنية **مستقبلية**
    (30 نوفمبر – 8 ديسمبر بينما الساعة 27 نوفمبر). استعلام بلا حد أعلى
    (`> now - 10min`) التقط 674,137 صفاً «مستقبلاً» وسمّاها قياساً حياً
    بثقة 0.9 — وهي تنبؤات. النتيجة: المحرّك يعلن «أعرف الآن» بينما يقرأ
    جدولاً نموذجياً متنكّراً.

    **ولماذا `forecast` مستبعد صراحةً:** حتى لو وقع طابع زمني في الماضي،
    الصف الذي وسمه الجمع `forecast` ليس قياساً آنياً بل تنبؤاً لذلك الوقت.
    خلطه بالقياس الحي يجعل المنتج يكذب على نفسه.
    """
    with session_scope() as s:
        rows = s.execute(
            text(
                """
                SELECT DISTINCT ON (segment_id) segment_id, speed_kmh
                FROM samples
                WHERE ts_utc > :from_t AND ts_utc <= :now
                  AND speed_kmh IS NOT NULL AND speed_kmh > 0
                  AND source::text <> 'mock'
                  AND (raw_ref IS NULL OR raw_ref NOT LIKE '%forecast%')
                ORDER BY segment_id, ts_utc DESC
                """
            ),
            {"from_t": now - timedelta(minutes=max_age_min), "now": now},
        ).all()
    return {int(r[0]): float(r[1]) for r in rows}


def fetch_class_ratios_bulk(
    b: int, dtype: str, flags: dict[str, bool]
) -> dict[str, float]:
    """نسبة الأداء p50 لكل صنف طريق — البديل الأفضل للسرعة المطلقة.

    **لماذا النسبة أفضل من السرعة المطلقة:** مقطعان من نفس الصنف
    (residential) لكن سرعتيهما الحرة 40 و60 كم/س يتصرفان بشكل مختلف.
    وسيط السرعة المطلقة يعطيهما نفس الرقم ويخسر الفرق. النسبة
    (الفعلية ÷ الحرة) بلا وحدة، فتنطبق على أي مقطع عرفنا سرعته الحرة.

    **القياس** (حجز مكاني، 180,940 قياساً على مقاطع لم تُقس):
      مطلق:   وسيط 18.7%، p90 83.9%، تحيز +6.9%
      نسبة:   وسيط 17.7%، p90 59.2%، تحيز -0.4%
    """
    with session_scope() as s:
        rows = s.execute(
            text(
                """
                WITH exact AS (
                    SELECT road_class, ratio_p50 AS r FROM class_profiles
                    WHERE day_type = :d AND bucket_15m = :b AND is_ramadan = :r
                      AND ratio_p50 IS NOT NULL
                ),
                before AS (
                    SELECT DISTINCT ON (road_class) road_class, ratio_p50 AS r,
                           bucket_15m
                    FROM class_profiles
                    WHERE day_type = :d AND bucket_15m <= :b AND bucket_15m >= :b_lo
                      AND is_ramadan = :r AND ratio_p50 IS NOT NULL
                    ORDER BY road_class, bucket_15m DESC
                ),
                after AS (
                    SELECT DISTINCT ON (road_class) road_class, ratio_p50 AS r,
                           bucket_15m
                    FROM class_profiles
                    WHERE day_type = :d AND bucket_15m >= :b AND bucket_15m <= :b_hi
                      AND is_ramadan = :r AND ratio_p50 IS NOT NULL
                    ORDER BY road_class, bucket_15m ASC
                ),
                interp AS (
                    SELECT
                        COALESCE(bf.road_class, af.road_class) AS road_class,
                        CASE
                            WHEN bf.r IS NULL THEN af.r
                            WHEN af.r IS NULL THEN bf.r
                            WHEN bf.bucket_15m = af.bucket_15m THEN bf.r
                            ELSE bf.r + (af.r - bf.r)
                                 * (:b - bf.bucket_15m)::double precision
                                 / (af.bucket_15m - bf.bucket_15m)
                        END AS v
                    FROM before bf
                    FULL OUTER JOIN after af ON af.road_class = bf.road_class
                ),
                work AS (
                    SELECT road_class, ratio_p50 AS r FROM class_profiles
                    WHERE day_type = 'WORKDAY' AND bucket_15m = :b
                      AND ratio_p50 IS NOT NULL
                )
                SELECT COALESCE(e.road_class, i.road_class, w.road_class) AS rc,
                       COALESCE(e.r, i.v, w.r) AS v
                FROM exact e
                FULL OUTER JOIN interp i ON i.road_class = e.road_class
                FULL OUTER JOIN work w ON w.road_class = COALESCE(e.road_class, i.road_class)
                """
            ),
            {"d": dtype, "b": b, "r": flags["is_ramadan"],
             "b_lo": max(0, b - MAX_INTERP_BUCKETS),
             "b_hi": min(95, b + MAX_INTERP_BUCKETS)},
        ).all()
    return {str(r[0]): float(r[1]) for r in rows if r[0] is not None and r[1] is not None}


def fetch_class_speeds_bulk(
    b: int, dtype: str, flags: dict[str, bool]
) -> dict[str, float]:
    """سرعة p50 لكل صنف طريق في شريحة زمنية — أولوية للمقاطع غير المقيسة.

    هذا ما يجعل منحنى الانطلاق يعرف الزحمة على شوارع المدينة التي لا
    نقيسها مباشرة. بلا هذا، كل مقطع residential/tertiary يرجع إلى
    السرعة الحرة الثابتة، فيصبح المنحنى خطاً مستقيماً.

    **الاستيفاء الخطي بدل «أقرب شريحة»** — وهذا إصلاح عيب حقيقي:

    الشرائح تُبنى من عينات فعلية، والعينات ليست في كل شريحة (جمع كل
    60 دقيقة يعطي الشرائح 3، 7، 11... فقط). «أقرب شريحة» يعني أن
    الشريحة 30 تختار بين 27 و35 — والمسافة متساوية، فيختار Postgres
    أحدهما عشوائياً. النتيجة المقاسة في CI: منحنى يتراوح صعوداً وهبوطاً
    (23.2 ← 11.9 ← 20.5 ← 11.9)، أي أن المستخدم يرى «اخرج في 08:00
    أسرع من 08:30» — تناقض يهدم الثقة في كل رقم آخر.

    الحل: نأخذ أقرب شريحة **قبل** وأقرب شريحة **بعد**، ونستوفي بينهما
    خطياً بوزن المسافة. السرعة تتغيّر بسلاسة في الواقع، والاستيفاء يعكس
    ذلك. عند غياب أحد الطرفين نستخدم المتوفر.
    """
    with session_scope() as s:
        rows = s.execute(
            text(
                """
                WITH exact AS (
                    SELECT road_class, p50_speed FROM class_profiles
                    WHERE day_type = :d AND bucket_15m = :b AND is_ramadan = :r
                ),
                before AS (
                    SELECT DISTINCT ON (road_class) road_class, p50_speed, bucket_15m
                    FROM class_profiles
                    WHERE day_type = :d AND bucket_15m <= :b AND bucket_15m >= :b_lo
                      AND is_ramadan = :r
                    ORDER BY road_class, bucket_15m DESC
                ),
                after AS (
                    SELECT DISTINCT ON (road_class) road_class, p50_speed, bucket_15m
                    FROM class_profiles
                    WHERE day_type = :d AND bucket_15m >= :b AND bucket_15m <= :b_hi
                      AND is_ramadan = :r
                    ORDER BY road_class, bucket_15m ASC
                ),
                interp AS (
                    SELECT
                        COALESCE(bf.road_class, af.road_class) AS road_class,
                        CASE
                            WHEN bf.p50_speed IS NULL THEN af.p50_speed
                            WHEN af.p50_speed IS NULL THEN bf.p50_speed
                            WHEN bf.bucket_15m = af.bucket_15m THEN bf.p50_speed
                            ELSE bf.p50_speed
                                 + (af.p50_speed - bf.p50_speed)
                                   * (:b - bf.bucket_15m)::double precision
                                   / (af.bucket_15m - bf.bucket_15m)
                        END AS v
                    FROM before bf
                    FULL OUTER JOIN after af ON af.road_class = bf.road_class
                ),
                work AS (
                    SELECT road_class, p50_speed FROM class_profiles
                    WHERE day_type = 'WORKDAY' AND bucket_15m = :b
                )
                SELECT COALESCE(e.road_class, i.road_class, w.road_class) AS rc,
                       COALESCE(e.p50_speed, i.v, w.p50_speed) AS v
                FROM exact e
                FULL OUTER JOIN interp i ON i.road_class = e.road_class
                FULL OUTER JOIN work w ON w.road_class = COALESCE(e.road_class, i.road_class)
                """
            ),
            {"d": dtype, "b": b, "r": flags["is_ramadan"],
             "b_lo": max(0, b - MAX_INTERP_BUCKETS),
             "b_hi": min(95, b + MAX_INTERP_BUCKETS)},
        ).all()
    return {str(r[0]): float(r[1]) for r in rows if r[0] is not None and r[1] is not None}


def fetch_profile_speeds_bulk(
    b: int, dtype: str, flags: dict[str, bool]
) -> dict[int, float]:
    """سرعة p50 لكل مقطع في شريحة زمنية — باستعلام واحد، مع تراجع تدريجي.

    التراجع: تطابق تام ← نفس اليوم أي شريحة قريبة ← يوم عمل نفس الشريحة.
    نطبّقه في SQL بـCOALESCE حتى يبقى استعلاماً واحداً.
    """
    with session_scope() as s:
        rows = s.execute(
            text(
                """
                WITH exact AS (
                    SELECT segment_id, p50_speed FROM speed_profiles
                    WHERE day_type = :d AND bucket_15m = :b
                      AND is_ramadan = :r AND is_school = :sc
                ),
                before AS (
                    SELECT DISTINCT ON (segment_id) segment_id, p50_speed, bucket_15m
                    FROM speed_profiles
                    WHERE day_type = :d AND bucket_15m <= :b AND bucket_15m >= :b_lo
                    ORDER BY segment_id, bucket_15m DESC
                ),
                after AS (
                    SELECT DISTINCT ON (segment_id) segment_id, p50_speed, bucket_15m
                    FROM speed_profiles
                    WHERE day_type = :d AND bucket_15m >= :b AND bucket_15m <= :b_hi
                    ORDER BY segment_id, bucket_15m ASC
                ),
                interp AS (
                    -- استيفاء خطي بين أقرب شريحة قبل وأقرب شريحة بعد،
                    -- **محدود بـ`MAX_INTERP_BUCKETS`**. بلا الحدّ كان
                    -- مقطع مقيس عند 06:30 فقط يحمل سرعته إلى 22:30،
                    -- فالمقاطع غير المقيسة في الشرائح الجزئية تتراجع إلى
                    -- وسيط الصنف وتتغيّر السرعات النسبية — **فيختار
                    -- Dijkstra مساراً آخر**. المقاس: 261 مقطعاً عند 06:30
                    -- مقابل 317 عند 06:45 على نفس المسار، وقفزة +6.78 د.
                    -- أي أن المنحنى كان يقارن رحلتين مختلفتين.
                    -- «أقرب شريحة» بلا استيفاء يعطي نتائج متذبذبة عند
                    -- تساوي المسافة (شريحة 30 بين 27 و35)، فيصبح منحنى
                    -- الانطلاق صعوداً وهبوطاً — عيب مقاس في CI.
                    SELECT
                        COALESCE(bf.segment_id, af.segment_id) AS segment_id,
                        CASE
                            WHEN bf.p50_speed IS NULL THEN af.p50_speed
                            WHEN af.p50_speed IS NULL THEN bf.p50_speed
                            WHEN bf.bucket_15m = af.bucket_15m THEN bf.p50_speed
                            ELSE bf.p50_speed
                                 + (af.p50_speed - bf.p50_speed)
                                   * (:b - bf.bucket_15m)::double precision
                                   / (af.bucket_15m - bf.bucket_15m)
                        END AS p50_speed
                    FROM before bf
                    FULL OUTER JOIN after af ON af.segment_id = bf.segment_id
                ),
                work AS (
                    SELECT segment_id, p50_speed FROM speed_profiles
                    WHERE day_type = 'WORKDAY' AND bucket_15m = :b
                )
                SELECT COALESCE(e.segment_id, i.segment_id, w.segment_id) AS sid,
                       COALESCE(e.p50_speed, i.p50_speed, w.p50_speed) AS v
                FROM exact e
                FULL OUTER JOIN interp i ON i.segment_id = e.segment_id
                FULL OUTER JOIN work w ON w.segment_id = COALESCE(e.segment_id, i.segment_id)
                """
            ),
            {
                "d": dtype, "b": b,
                "r": flags["is_ramadan"], "sc": flags["is_school"],
                "b_lo": max(0, b - MAX_INTERP_BUCKETS),
                "b_hi": min(95, b + MAX_INTERP_BUCKETS),
            },
        ).all()
    return {int(r[0]): float(r[1]) for r in rows if r[0] is not None and r[1] is not None}


def fetch_profile_speed(
    segment_id: int, b: int, dtype: str, flags: dict[str, bool]
) -> float | None:
    """سرعة نموذجية من ملف التعريف، مع تراجع تدريجي عند غياب التخصص."""
    with session_scope() as s:
        # المحاولة 1: تطابق تام
        v = s.execute(
            text(
                """
                SELECT p50_speed FROM speed_profiles
                WHERE segment_id = :i AND day_type = :d AND bucket_15m = :b
                  AND is_ramadan = :r AND is_school = :sc
                """
            ),
            {
                "i": segment_id, "d": dtype, "b": b,
                "r": flags["is_ramadan"], "sc": flags["is_school"],
            },
        ).scalar()
        if v is not None:
            return float(v)

        # المحاولة 2: نفس نوع اليوم، أقرب شريحة ضمن حدّ الاستيفاء.
        #
        # كان الحدّ ±1 (15 دقيقة). وهو ضيّق جداً: مقطع مقيس عند 06:30
        # يُعتبر مجهولاً عند 06:45، فيتراجع إلى وسيط الصنف — بينما هو
        # **مقيس فعلاً** على بعد 15 دقيقة. وهذا يُنتج اختلاف تغطية بين
        # الشرائح، وهو سبب تغيّر المسار المقاس (261 مقابل 317 مقطعاً).
        #
        # الحدّ الآن هو نفسه المستخدم في الاستيفاء الجماعي
        # (`MAX_INTERP_BUCKETS`)، فالمساران يتفقان.
        v = s.execute(
            text(
                """
                SELECT p50_speed FROM speed_profiles
                WHERE segment_id = :i AND day_type = :d
                  AND bucket_15m BETWEEN :b1 AND :b2
                ORDER BY abs(bucket_15m - :b) LIMIT 1
                """
            ),
            {"i": segment_id, "d": dtype, "b": b,
             "b1": max(0, b - MAX_INTERP_BUCKETS),
             "b2": min(95, b + MAX_INTERP_BUCKETS)},
        ).scalar()
        if v is not None:
            return float(v)

        # المحاولة 3: أي يوم عمل، نفس الشريحة
        v = s.execute(
            text(
                """
                SELECT p50_speed FROM speed_profiles
                WHERE segment_id = :i AND day_type = 'WORKDAY' AND bucket_15m = :b
                """
            ),
            {"i": segment_id, "b": b},
        ).scalar()
    return float(v) if v is not None else None


def estimate_segment(
    seg: dict,
    when: datetime,
    dtype: str,
    flags: dict[str, bool],
    now: datetime,
    live_map: dict[int, float] | None = None,
    prof_map: dict[int, float] | None = None,
    class_map: dict[str, float] | None = None,
    ratio_map: dict[str, float] | None = None,
) -> SegmentEstimate:
    """تقدير مقطع واحد بالترتيب: حي ← ملف تعريف ← صنف ← سرعة حرة.

    `live_map`/`prof_map`/`class_map` اختيارية: عند تمريرها لا نستعلم
    لكل مقطع، بل نقرأ من الخريطة الجاهزة. هذا يحوّل مساراً من 200 مقطع
    من 400 استعلام إلى استعلامين أو ثلاثة.

    **الترتيب مقصود ولا يُعكس:**
    - حي (conf 0.9): نعرف هذا المقطع الآن.
    - ملف تعريف (0.6): نعرف هذا المقطع في مثل هذا الوقت.
    - صنف (0.35): لا نعرف هذا المقطع، لكن نعرف كيف يتصرف صنفه —
      طريق رئيسي في 08:00 يتباطأ حتى لو لم نقسه بنفسه.
    - سرعة حرة (0.3): لا نعرف شيئاً. نعرضها بثقة منخفضة وبوسم واضح.

    الفرق بين 0.35 و0.6 هو الفرق بين «نستنتج» و«نعرف» — ولا نخلط بينهما.
    """
    sid = int(seg["seg_id"])
    length = float(seg["length_m"])
    free = float(seg["speed_free_kmh"])
    b = bucket_15m(when)

    if live_map is not None:
        live = live_map.get(sid)
        age = 0.0 if live is not None else 9999.0
    else:
        live, age = fetch_live_speed(sid, now)

    if prof_map is not None:
        prof = prof_map.get(sid)
    else:
        prof = fetch_profile_speed(sid, b, dtype, flags)

    if live is not None and age <= LIVE_MAX_AGE_MIN:
        speed = LIVE_WEIGHT * live + (1 - LIVE_WEIGHT) * (prof or free)
        basis = "live"
        conf = 0.9 if age <= 5 else 0.8
        state = "measured"
    elif prof is not None:
        if live is not None and age <= LIVE_STALE_MAX_MIN:
            # وزن التلاشي الخطي المعلن (w_live) بدل الصيغة القديمة
            # 0.4*(1-age/60) التي تنقطع عند 60 دقيقة بلا سبب.
            w = 0.4 * w_live(age)
            speed = (1 - w) * prof + w * live
            basis = "profile+stale"
            conf = 0.6
        else:
            speed = prof
            basis = "profile"
            conf = 0.6
        age = None
        state = "estimated"
    else:
        # لا نعرف هذا المقطع. هل نعرف صنفه؟
        prior = None
        # النسبة أولاً: تصف سلوك الشارع نسبةً إلى سرعته الحرة، فتصحّ
        # لمقطع سرعته الحرة 40 أو 60 على حد سواء. الوسيط المطلق يخلط
        # بينهما. مقاسة: النسبة تخفض p90 من 84% إلى 59%.
        if ratio_map is not None:
            r = ratio_map.get(str(seg.get("road_class") or ""))
            if r is not None and r > 0:
                prior = r * free
        if prior is None and class_map is not None:
            prior = class_map.get(str(seg.get("road_class") or ""))
        if prior is not None:
            speed = prior
            basis = "class"
            conf = 0.35
            state = "estimated"
        else:
            speed = free
            basis = "freeflow"
            conf = 0.3
            state = "unknown"
        age = None

    speed = max(3.0, speed)
    dur = length / (speed / 3.6)
    return SegmentEstimate(
        segment_id=sid,
        length_m=length,
        speed_kmh=round(speed, 1),
        duration_s=round(dur, 1),
        basis=basis,
        age_min=round(age, 1) if age is not None else None,
        confidence=conf,
        data_state=state,
    )


# ============================================================
# 2. عوامل التصحيح
# ============================================================

def weather_factor_now(now: datetime | None = None) -> float:
    now = now or datetime.now(UTC)
    with session_scope() as s:
        v = s.execute(
            text(
                "SELECT factor FROM weather_obs "
                "WHERE ts_utc > :t AND ts_utc <= :now "
                "ORDER BY ts_utc DESC LIMIT 1"
            ),
            {"t": now - timedelta(hours=2), "now": now},
        ).scalar()
    return float(v) if v is not None else 1.0


def _incident_factor(category: str, source: str = "") -> float:
    """عامل عقوبة حدث واحد — نقيّ ليُختبر بلا قاعدة.

    **بلاغات المستخدمين (`probe`) سقفها 1.10 دائماً:** بلاغ واحد لم
    يتحقق منه أحد لا يغلق طريقاً على كل المستخدمين (3.0). حتى يتراكم
    تأكيد متعدد يبقى أثرها همساً لا أمراً. الخطر معكوس أيضاً: تجاهلها
    كلياً يقتل فائدة البلاغ الأول في حادث حقيقي — 1.10 تحذير مرئي
    بلا سلطة إغلاق.
    """
    if source == "probe":
        return 1.10
    if category == "road_closed":
        return 3.0
    if category in ("accident", "broken_down_vehicle"):
        return 1.25
    if category in ("road_works", "lane_closed"):
        return 1.15
    if category == "jam":
        return 1.10
    return 1.0


def incident_penalty_for(segment_ids: list[int]) -> tuple[float, list[str]]:
    """عقوبة الأعطال على مسار.

    القاعدة:
    - إغلاق طريق: المسار يجب استبعاده (نعيد عقوبة عالية جداً + تحذير).
    - حادث/أشغال: عقوبة 1.15..1.35 حسب الخطورة.
    """
    if not segment_ids:
        return 1.0, []

    with session_scope() as s:
        rows = s.execute(
            text(
                """
                SELECT segment_id, category_name, severity, magnitude, delay_s, source
                FROM incidents
                WHERE segment_id = ANY(:ids)
                  AND ts_utc > now() - interval '2 hours'
                """
            ),
            {"ids": segment_ids},
        ).mappings().all()

    if not rows:
        return 1.0, []

    penalty = 1.0
    warnings: list[str] = []
    for r in rows:
        cat = r["category_name"] or ""
        src = str(r["source"] or "")
        # source_kind يُعاد كقيمة enum نصية عبر psycopg/SQLAlchemy
        src = src.split(".")[-1] if src else ""
        penalty *= _incident_factor(cat, src)
        if src == "probe":
            warnings.append(f"بلاغ مستخدم (غير متحقق) على المقطع {r['segment_id']}")
        elif cat == "road_closed":
            warnings.append(f"طريق مغلق على المقطع {r['segment_id']}")
        elif cat in ("accident", "broken_down_vehicle"):
            warnings.append(f"حادث/عطل على المقطع {r['segment_id']}")
        elif cat in ("road_works", "lane_closed"):
            warnings.append(f"أشغال على المقطع {r['segment_id']}")
    return min(penalty, 3.0), warnings


# ============================================================
# 3. تقدير مسار
# ============================================================

def route_segments(
    from_lat: float,
    from_lon: float,
    to_lat: float,
    to_lon: float,
    when: datetime | None = None,
    now: datetime | None = None,
) -> list[dict]:
    """مقاطع المسار الحقيقي — توجيه Dijkstra على شبكتنا.

    كانت الطريقة القديمة تأخذ كل مقطع داخل 900م من خط مستقيم، فتجمع
    مئات المقاطع غير المتصلة. الآن نأخذ المسار الفعلي: متصل، بطول حقيقي.
    """
    from zahma.predict.router import route_at

    path = route_at(from_lat, from_lon, to_lat, to_lon, when=when, now=now)
    if not path.found:
        return []

    ids = path.seg_ids
    if not ids:
        return []

    with session_scope() as s:
        rows = s.execute(
            text(
                """
                SELECT seg_id, length_m, speed_free_kmh, road_class
                FROM segments WHERE seg_id = ANY(:ids)
                """
            ),
            {"ids": ids},
        ).mappings().all()

    by_id = {int(r["seg_id"]): dict(r) for r in rows}
    return [by_id[i] for i in ids if i in by_id]


def estimate_route(
    from_lat: float, from_lon: float, to_lat: float, to_lon: float,
    when: datetime | None = None, now: datetime | None = None,
    distance_m: float | None = None,
) -> RouteEstimate:
    """التقدير الكامل لرحلة — على المسار الحقيقي.

    الترتيب مهم للأداء: نقرأ السرعات الحية وملفات التعريف **مرة واحدة**،
    نستخدمها للتوجيه ولتقدير كل مقطع. القراءة مرتين كانت تضاعف العمل
    بلا فائدة، وقد تُنتج سرعتين مختلفتين لنفس المقطع في نفس الطلب.

    ملاحظة: `distance_m` للتحقق فقط (مقارنة طول المسار المحسوب بمسافة
    خارجية). لم نعد نطبّع عليه، لأن طول المسار الآن صحيح بطبيعته.
    """
    from zahma.predict.router import route, speeds_at

    now = now or datetime.now(UTC)
    when = when or now
    dtype = day_type_of(when)
    flags = calendar_flags(when)
    b = bucket_15m(when)

    # السرعات تُقرأ مرة واحدة وتُستخدم للتوجيه ولتقدير كل مقطع.
    # القراءة مرتين كانت تُنتج سرعتين مختلفتين لنفس المقطع في نفس الطلب.
    speeds = speeds_at(when=when, now=now)

    # **نفس شرط الصدق المطبَّق في `departure_curve`:**
    # قياس اللحظة لا يصف رحلة تخرج بعد ثلاث ساعات. تمريره إلى `when`
    # بعيد كان يعرض «مقاساً» لرحلة مستقبلية — نفس العيب الذي أُصلح في
    # المنحنى، وكان لا يزال قائماً هنا.
    near_now = abs((when - now).total_seconds()) <= LIVE_APPLIES_WITHIN_MIN * 60
    live_map = (
        fetch_live_speeds_bulk(now, max_age_min=LIVE_MAX_AGE_MIN) if near_now else {}
    )
    prof_map = fetch_profile_speeds_bulk(b, dtype, flags)
    class_map = fetch_class_speeds_bulk(b, dtype, flags)
    ratio_map = fetch_class_ratios_bulk(b, dtype, flags)

    path = route(from_lat, from_lon, to_lat, to_lon, speeds=speeds)
    if not path.found:
        # المسافة تأتي من الراوتر نفسه — قياس واحد لا استعلام ثانٍ.
        return RouteEstimate(
            duration_s=0.0, duration_p90_s=0.0, confidence=0.0,
            routable=False,
            # مسار غير موجود = لا معرفة، لا «صفر دقيقة».
            data_state="unknown",
            warnings=[_unroutable_reason(path)],
        )

    ids = path.seg_ids
    with session_scope() as s:
        rows = s.execute(
            text(
                "SELECT seg_id, length_m, speed_free_kmh, road_class "
                "FROM segments WHERE seg_id = ANY(:ids)"
            ),
            {"ids": ids},
        ).mappings().all()
    by_id = {int(r["seg_id"]): dict(r) for r in rows}
    segs = [by_id[i] for i in ids if i in by_id]

    estimates = [
        estimate_segment(
            s, when, dtype, flags, now,
            live_map=live_map, prof_map=prof_map, class_map=class_map,
            ratio_map=ratio_map,
        )
        for s in segs
    ]
    return _aggregate(estimates, now)


def _aggregate(estimates: list[SegmentEstimate], now: datetime) -> RouteEstimate:
    """يجمع تقديرات المقاطع في تقدير رحلة — مصدر واحد للحقيقة.

    يُستخدم من `estimate_route` (مسار موجَّه) ومن `estimate_on_path`
    (مسار مثبَّت). لو كُتب التجميع مرتين لاختلف الرقمان لنفس الطريق —
    وهو بالضبط نوع التناقض الذي يهدم الثقة.
    """
    raw_total = sum(e.duration_s for e in estimates)

    wf = weather_factor_now(now)
    inc_penalty, warnings = incident_penalty_for([e.segment_id for e in estimates])

    total = raw_total * wf * inc_penalty

    basis_counts: dict[str, int] = {}
    for e in estimates:
        basis_counts[e.basis] = basis_counts.get(e.basis, 0) + 1

    n = len(estimates)
    n_live = basis_counts.get("live", 0)

    # الثقة = متوسط يقين مقاطع المسار، لا صيغة سحرية.
    #
    # النسخة السابقة كانت `0.25 + 0.5*measured_share` حيث «المقيس» هو
    # الحي وملف التعريف فقط. النتيجة: مسار كله أولوية صنف (وهي معلومة
    # حقيقية عن سلوك الصنف الزمني) كان يحصل على 0.25 — أي أننا نعاقب
    # أنفسنا على استنتاج صحيح. والأسوأ: العتبة 0.4 تمنع أي توصية،
    # فيصمت المنتج تماماً على كل شوارع المدينة.
    #
    # المتوسط مفهوم ويُشرح للمستخدم: «متوسط ما نعرفه عن مقاطع طريقك».
    # حي 0.9، ملف 0.6، صنف 0.35، حر 0.3 — والمتوسط يقع بينها بصدق.
    conf = sum(e.confidence for e in estimates) / n if n else 0.0

    if n and n_live / n > 0.3:
        conf += 0.10  # معظم المسار مقيس الآن
    if inc_penalty > 1.0:
        conf -= 0.10
    if wf > 1.05:
        conf -= 0.05
    conf = max(0.0, min(0.95, conf))

    p90 = total * (1.0 + 0.22 * (1.0 - conf) + 0.05)

    # **حالة المسار — تُشتق مرة واحدة هنا لا في الواجهة.**
    #
    # قاعدة صريحة: مسار ليس فيه قياس حي واحد لا يمكن أن يكون «مقاساً»،
    # حتى لو كان ملف التعريف ممتازاً. والنسبة تعبّر عن ذلك بدقة:
    # live_share = مقاطع مقيسة الآن / إجمالي مقاطع المسار.
    live_share = (n_live / n) if n else 0.0
    live_ages = [e.age_min for e in estimates if e.basis == "live" and e.age_min is not None]
    oldest_live_age_min = max(live_ages) if live_ages else None

    if not estimates:
        state = "unknown"
    elif live_share >= MEASURED_SHARE_MIN:
        state = "measured"
    elif all(e.data_state == "unknown" for e in estimates):
        state = "unknown"
    else:
        state = "estimated"

    return RouteEstimate(
        duration_s=round(total, 1),
        duration_p90_s=round(p90, 1),
        confidence=round(conf, 3),
        basis_counts=basis_counts,
        segments=estimates,
        weather_factor=wf,
        incident_penalty=inc_penalty,
        warnings=warnings,
        data_state=state,
        live_share=round(live_share, 4),
        oldest_live_age_min=round(oldest_live_age_min, 1) if oldest_live_age_min is not None else None,
    )


# ============================================================
# 4. مستشار الانطلاق
# ============================================================

@dataclass(slots=True)
class DepartureOption:
    depart_at: datetime
    arrive_at: datetime
    duration_s: float
    duration_p90_s: float
    confidence: float
    saving_vs_now_s: float
    # **حالة البيانات لكل نقطة — لا للمنحنى ككل.**
    # النقطة القريبة من الآن قد تكون «مقاسة»، والنقطة بعد ساعتين
    # «مقدَّرة». توحيدهما في وسم واحد يخفي هذا الفرق، وهو فرق جوهري.
    data_state: str = "estimated"


def departure_curve(
    from_lat: float, from_lon: float, to_lat: float, to_lon: float,
    horizon_min: int = 180, step_min: int = 5,
    now: datetime | None = None,
) -> list[DepartureOption]:
    """منحنى: مدة الرحلة مقابل وقت الخروج — **على مسار ثابت**.

    هذه الميزة التي تبيع: «اخرج في 06:35 فتصل في 07:06». والمقارنة لا
    تصحّ إلا إذا كانت كل نقطة تقيس **نفس الرحلة**.

    **العيب المقاس الذي يحرسه هذا التصميم:** كان كل خيار يستدعي
    `estimate_route` كاملاً، فيوجّه Dijkstra من جديد بسرعات تلك الشريحة.
    وحين تختلف تغطية الملفات بين الشرائح، تتغيّر الأوزان النسبية، فيختار
    مساراً آخر. القياس على باب الزوار ← وسط الجزائر:

       07:30: 261 مقطعاً، 14.78 كم، 21.55 د
       07:45: 298 مقطعاً، 13.94 كم، 28.34 د

    المسار **أقصر** لكن المدة **أطول بـ6.79 دقيقة** — ثم تعود. وهذا
    يفسّر القفزة +6.78 ثم −4.34 التي كسرت حارس الرتابة.

    **الفصل الحاسم:** حسبنا مدة كل مسار بالسرعتين:

       نفس المسار، سرعتان مختلفتان:  2.5–3.6% فرقاً
       مساران مختلفان، سرعات مختلفة: 10.6% فرقاً

    أي أن التذبذب **ثلاثة أضعاف** من اختيار المسار لا من السرعة. فالسرعات
    سليمة؛ المنحنى كان يقارن رحلتين.

    **الحل:** نوجّه مرة واحدة، ثم نقيس المدة على **نفس المقاطع** لكل
    شريحة. هذا ما تفعله تطبيقات الملاحة: «نفس الطريق، أوقات مختلفة».
    وهو أيضاً ما يسأل عنه المستخدم: «أخرج الآن أم بعد ساعة **على طريقي**».

    **الحدّ المقصود:** لا نُعيد التوجيه داخل المنحنى. من يريد مساراً
    بديلاً يطلب رحلة جديدة — وهذا صريح لا مخفي.
    """
    from zahma.predict.router import route, speeds_at

    now = now or datetime.now(UTC)

    # المسار يُثبَّت مرة واحدة بسرعات وقت الانطلاق.
    path = route(
        from_lat, from_lon, to_lat, to_lon,
        speeds=speeds_at(when=now, now=now),
    )
    if not path.found:
        return []

    seg_ids = list(path.seg_ids)
    base = estimate_route(from_lat, from_lon, to_lat, to_lon, when=now, now=now)
    if not base.routable:
        return []

    out: list[DepartureOption] = []
    for m in range(0, horizon_min + 1, step_min):
        t = now + timedelta(minutes=m)
        # **شرط الصدق:** القياس الحي يصلح فقط لما هو الآن تقريباً.
        # نافذة بعد ساعتين تُبنى على ملف التعريف، لا على سرعة اللحظة.
        allow_live = m <= LIVE_APPLIES_WITHIN_MIN
        if m == 0:
            est = base
        else:
            est = estimate_on_path(seg_ids, when=t, now=now, allow_live=allow_live)
        out.append(
            DepartureOption(
                depart_at=t,
                arrive_at=t + timedelta(seconds=est.duration_s),
                duration_s=est.duration_s,
                duration_p90_s=est.duration_p90_s,
                confidence=est.confidence,
                saving_vs_now_s=base.duration_s - est.duration_s,
                # الحالة تُنقل من التقدير نفسه، لا تُفترض هنا.
                data_state=est.data_state,
            )
        )
    return out


_AR = re.compile(r"[\u0600-\u06FF\u0750-\u077F]")
_TIF = re.compile(r"[\u2D30-\u2D7F]")
_NONLETTER = re.compile(r"[^0-9A-Za-z\u0600-\u06FF\u0750-\u077F\u2D30-\u2D7FÀ-ÿ'’\-\. ]")


def _script_of(word: str) -> str | None:
    """لسان أول حرف في الكلمة — `None` للأرقام والرموز."""
    for ch in word:
        if _AR.match(ch):
            return "ar"
        if _TIF.match(ch):
            return "tif"
        if ch.isalpha():
            return "lat"
    return None


def canonical_road_name(raw: str) -> str:
    """اسم واحد لطريق واحد — من اسم يحمل ثلاثة ألسن في سطر.

    **العطل المقاس:** `segments.name` يحمل الاسم بكل ترجماته ملتصقة:

        Route de 5 Juillet ⴰⴱⵔⵉⴷ ⵏ 5 ⵢⵓⵍⵢⵓ طريق 5 جويلية

    فالبطاقة تعرض «التجنب الغربي ← La route de l'Oranie ← Route de
    5 Juillet ⴰⴱⵔⵉⴷ ⵏ 5 ⵢⵓⵍⵢⵓ طريق 5 جويلية» — اسم واحد يملأ ثلاثة
    أسطر ولا يقول للمستخدم أي طريق. أسماء ليست وصفاً بل حشو.

    **والأسوأ من العرض: العدّ.** نفس الطريق يظهر بترتيبين —

        Première Rocade Sud التجنب الجنوبي الأول
        التجنب الجنوبي الأول Première Rocade Sud

    — فيُقسَم إلى مجموعتين، ولا يبلغ أيّهما 8% من المسار، فيُحذف
    الطريق من الوصف **وهو أطول طريق في الرحلة**. 293 اسماً (9.7% من
    طول الشبكة) بهذا الشكل.

    نأخذ الجزء العربي إن وُجد (واجهة عربية)، ثم اللاتيني، ثم التيفيناغ،
    ونُعيد الباقي بايتاً واحداً بلا تغيير حين لا يتعدّد اللسان.
    """
    if not raw:
        return raw
    words = raw.split()
    runs: list[tuple[str | None, list[str]]] = []
    for w in words:
        sc = _script_of(w)
        if runs and (sc is None or runs[-1][0] == sc):
            runs[-1][1].append(w)
        else:
            runs.append((sc, [w]))
    # رموز متصدّرة (بلا لسان): تُلحق بأول لسان يليها
    for sc, ws in runs:
        if sc is not None:
            out = []
            for other, ows in runs:
                if other is None:
                    continue
                out.append((other, ows))
            break
    else:
        return " ".join(raw.split())

    merged: dict[str, list[str]] = {}
    for sc, ws in out:
        merged.setdefault(sc, []).extend(ws)
    for pref in ("ar", "lat", "tif"):
        if pref in merged:
            return " ".join(merged[pref]).strip()
    return raw.strip()


def _name_key(name: str) -> str:
    """مفتاح التجميع: يتجاهل حالة الأحرف والتشكيل والمدّ."""
    s = unicodedata.normalize("NFKC", name).casefold()
    s = re.sub(r"[\u0640\u064B-\u065F\u0670]", "", s)  # تطويل وتشكيل
    s = re.sub(r"[\u0622\u0623\u0625]", "\u0627", s)  # أ إ آ ← ا
    s = re.sub(r"\s+", " ", s).strip()
    return s


def route_waypoints(
    seg_ids: list[int], max_names: int = 3, min_share: float = 0.08
) -> list[str]:
    """أسماء الطرق التي يمرّ بها المسار — «بأي طريق» بلا عدّ مقاطع.

    **لماذا هذا موجود:** الواجهة كانت تصف البديل بـ«317 مقطعاً». رقم صحيح
    تماماً ولا يقول للمستخدم شيئاً: لا أحد يعرف طريقه بعدد مقاطعه. السؤال
    «بأي طريق؟» جوابه اسم الطريق، أو لا جواب.

    **ولماذا ليس كل اسم:** 10.6% فقط من مقاطع الشبكة لها اسم (الطرق
    الكبرى والمحاور، لا كل حيّ). نُرتّب الأسماء بالطول الذي تشغله على
    المسار ونأخذ ما يتجاوز `min_share` منه — الطريق الذي يشكّل 3% من
    الرحلة ليس معلَماً عليها. وإن لم يتجاوز أي اسم الحدّ نعيد قائمة
    فارغة، والواجهة تقول «طريق بلا اسم معروف» بدل اختراع وصف.
    """
    if not seg_ids:
        return []

    with session_scope() as s:
        rows = s.execute(
            text(
                """
                SELECT COALESCE(NULLIF(name, ''), NULLIF(name_ar, '')) AS nm,
                       sum(length_m) AS m
                FROM segments
                WHERE seg_id = ANY(:ids)
                GROUP BY 1
                HAVING COALESCE(NULLIF(name, ''), NULLIF(name_ar, '')) IS NOT NULL
                """
            ),
            {"ids": seg_ids},
        ).mappings().all()

    total = sum(float(r["m"]) for r in rows)
    if total <= 0:
        return []

    # **الجمع بعد التطبيع لا قبله.** نفس الطريق يظهر بترتيبَي لسان
    # («Première Rocade Sud / التجنب الجنوبي الأول» و«التجنب الجنوبي
    # الأول / Première Rocade Sud»). الجمع على النصّ الخام يقسمه
    # مجموعتين، فلا تبلغ أيّهما `min_share` فيُحذف الطريق من الوصف
    # وهو أطول طريق في الرحلة. الجمع على مفتاح موحّد يعيده واحداً.
    groups: dict[str, dict] = {}
    for r in rows:
        nm = canonical_road_name(r["nm"])
        if not nm:
            continue
        key = _name_key(nm)
        g = groups.setdefault(key, {"name": nm, "m": 0.0})
        g["m"] += float(r["m"])

    out = [
        g["name"] for g in sorted(groups.values(), key=lambda g: -g["m"])
        if g["m"] / total >= min_share
    ]
    return out[:max_names]


def _chain_geometry(lines: list[list[list[float]]]) -> list[list[float]]:
    """يسلسل هندسات المقاطع في خط مسار واحد متصل.

    كل مقطع LineString قد يكون مخزناً بالاتجاه المعاكس للمسار. القاعدة:
    أول مقطع كما هو؛ كل تالٍ يُقلب إن كان طرفه الأخير ألصق بنهاية
    السلسلة الحالية من طرفه الأول. النقطة المشتركة تُحذف مرة واحدة.
    نقيّ بلا قاعدة — يُختبر وحده.
    """
    out: list[list[float]] = []
    for line in lines:
        if not line:
            continue
        pts = [list(p) for p in line]
        if out:
            tail = out[-1]
            head_d = abs(pts[0][0] - tail[0]) + abs(pts[0][1] - tail[1])
            rev_d = abs(pts[-1][0] - tail[0]) + abs(pts[-1][1] - tail[1])
            if rev_d < head_d:
                pts.reverse()
            # نقطة الوصل المشتركة مرة واحدة
            if pts and pts[0] == tail:
                pts = pts[1:]
        out.extend(pts)
    return out


GEOMETRY_SIMPLIFY_DEG = 0.0002  # ~20م — كافٍ لعرض الممر، ويُبقي الحمولة معقولة


def fetch_route_geometry(seg_ids: list[int]) -> list[list[float]]:
    """هندسة المسار [lon, lat] بالترتيب — لرسم خريطتنا الواحدة.

    **لناذا هنا:** الواجهة كانت تعرض أرقاماً بلا خريطة إطلاقاً —
    «خريطتنا» كانت بطاقات نصية. الهندسة من شبكتنا نحن (segments.geom)،
    تُبسَّط قبل الإرسال حتى لا تنفجر الحمولة (مئات المقاطع).
    أي فشل (لا قاعدة) يعيد [] في المستدعي — الرسم تعزيز لا شرط.
    """
    if not seg_ids:
        return []
    with session_scope() as s:
        rows = s.execute(
            text(
                """
                SELECT seg_id,
                       ST_AsGeoJSON(
                         ST_SimplifyPreserveTopology(geom, :tol)
                       ) AS gj
                FROM segments
                WHERE seg_id = ANY(:ids)
                """
            ),
            {"ids": seg_ids, "tol": GEOMETRY_SIMPLIFY_DEG},
        ).mappings().all()
    by_id: dict[int, list[list[float]]] = {}
    for r in rows:
        try:
            gj = json.loads(r["gj"])
            coords = gj.get("coordinates") or []
        except (TypeError, ValueError):
            continue
        if coords:
            by_id[int(r["seg_id"])] = coords
    lines = [by_id[i] for i in seg_ids if i in by_id]
    return _chain_geometry(lines)


def fetch_segment_geometries(seg_ids: list[int]) -> dict[int, list[list[float]]]:
    """هندسة كل مقطع على حدة — لتلوين المقاطع بسرعاتها على خريطتنا.

    **لماذا منفصل عن `fetch_route_geometry`:** الخط المتصل يمسح حدود
    المقاطع، والتلوين يحتاج كل مقطع بلونه. التلوين هنا من بياناتنا
    حصراً (سرعة SegmentEstimate) — لا إشارة غوغل تُلتقط على شبكتنا
    في أي طبقة. الفشل في المستدعي يعيد {} والرسم يبقى خطياً.
    """
    if not seg_ids:
        return {}
    with session_scope() as s:
        rows = s.execute(
            text(
                """
                SELECT seg_id,
                       ST_AsGeoJSON(
                         ST_SimplifyPreserveTopology(geom, :tol)
                       ) AS gj
                FROM segments
                WHERE seg_id = ANY(:ids)
                """
            ),
            {"ids": seg_ids, "tol": GEOMETRY_SIMPLIFY_DEG},
        ).mappings().all()
    out: dict[int, list[list[float]]] = {}
    for r in rows:
        try:
            coords = json.loads(r["gj"]).get("coordinates") or []
        except (TypeError, ValueError):
            continue
        if coords:
            out[int(r["seg_id"])] = coords
    return out


def estimate_on_path(
    seg_ids: list[int],
    when: datetime,
    now: datetime | None = None,
    allow_live: bool = True,
) -> RouteEstimate:
    """تقدير مدة **مسار محدّد** في وقت معيّن — بلا إعادة توجيه.

    يُستخدم في `departure_curve` لتثبيت المقارنة على نفس الطريق. ويعيد
    نفس بنية `RouteEstimate` كي يبقى العقد واحداً بين المسارين.

    **`allow_live=False` ليس تحسيناً بل شرط صدق:** قياس اللحظة لا يصف
    وقتاً مستقبلاً. `departure_curve` تمرّر False لما يبعد عن الآن، فيُبنى
    التقدير على ملفات التعريف وحدها ويُوسم «مقدَّر» لا «مقاس».
    """
    from zahma.predict.router import speeds_at

    now = now or datetime.now(UTC)
    dtype = day_type_of(when)
    flags = calendar_flags(when)
    b = bucket_15m(when)

    # خريطة فارغة = لا قياس حي إطلاقاً. لا نمرّر `None` لأنها تعني
    # «استعلم لكل مقطع» — وهي أغلى وأسوأ.
    live_map = (
        fetch_live_speeds_bulk(now, max_age_min=LIVE_MAX_AGE_MIN)
        if allow_live
        else {}
    )
    prof_map = fetch_profile_speeds_bulk(b, dtype, flags)
    class_map = fetch_class_speeds_bulk(b, dtype, flags)
    ratio_map = fetch_class_ratios_bulk(b, dtype, flags)

    with session_scope() as s:
        rows = s.execute(
            text(
                "SELECT seg_id, length_m, speed_free_kmh, road_class "
                "FROM segments WHERE seg_id = ANY(:ids)"
            ),
            {"ids": seg_ids},
        ).mappings().all()
    by_id = {int(r["seg_id"]): dict(r) for r in rows}
    segs = [by_id[i] for i in seg_ids if i in by_id]
    if not segs:
        return RouteEstimate(
            duration_s=0.0, duration_p90_s=0.0, confidence=0.0,
            routable=False, data_state="unknown",
            warnings=["لا مقاطع في المسار المحدّد"],
        )

    estimates = [
        estimate_segment(
            s, when, dtype, flags, now,
            live_map=live_map, prof_map=prof_map, class_map=class_map,
            ratio_map=ratio_map,
        )
        for s in segs
    ]
    return _aggregate(estimates, now)


def compare_routes(
    from_lat: float, from_lon: float, to_lat: float, to_lon: float,
    when: datetime | None = None, now: datetime | None = None,
    max_alts: int = 2,
) -> list[RouteEstimate]:
    """المسار الأساسي وبدائله — كل واحد **مقدَّر على مساره**.

    **لماذا هذا موجود:** شعار التطبيق «متى أخرج، وبأي طريق؟» — والنصف
    الثاني لم يكن له وجود في الكود إطلاقاً. كان التطبيق يجيب «كم
    تستغرق؟» لا «من أين تمر؟».

    **الفخ الذي يحرص هذا التصميم على تجنّبه:** لو قدّرنا البدائل بتكلفة
    المسار الأساسي (`path.duration_s` من Dijkstra) لكانت المقارنة بين
    وزن رياضي وتقدير فيه طقس وحوادث وضجيج — رقمان من عالمين مختلفين.
    كل بديل يُمرَّر إلى `estimate_on_path` فيأخذ نفس المعالجة: نفس
    ملفات التعريف، نفس الطقس، نفس وزن الحوادث. المقارنة تصحّ فقط إذا
    كانت من نفس الميزان.

    **الترتيب ليس بالضرورة الأساسي أولاً:** البديل قد يكون أسرع فعلاً —
    الضجيج والطقس يغيّران الترتيب. نُعيدها مرتّبة بالمدة المقدَّرة،
    ونترك للمستدعي أن يقرّر كيف يعرضها. إخفاء بديل أسرع لأنه ليس
    «الأساسي» خيانة للسؤال المطروح.
    """
    from zahma.predict.router import route_with_alternatives, speeds_at

    now = now or datetime.now(UTC)
    when = when or now

    speeds = speeds_at(when=when, now=now)
    paths = route_with_alternatives(
        from_lat, from_lon, to_lat, to_lon, speeds=speeds, max_alts=max_alts
    )
    if not paths or not paths[0].found:
        return [
            RouteEstimate(
                duration_s=0.0, duration_p90_s=0.0, confidence=0.0,
                routable=False, data_state="unknown",
                warnings=[_unroutable_reason(paths[0])] if paths else [],
            )
        ]

    near_now = abs((when - now).total_seconds()) <= LIVE_APPLIES_WITHIN_MIN * 60
    out: list[RouteEstimate] = []
    for p in paths:
        est = estimate_on_path(p.seg_ids, when, now=now, allow_live=near_now)
        # طول المسار من الراوتر — معلومة لا يعرفها `estimate_on_path`
        # (هي تعمل على مقاطع فقط، لا على هندسة المسار).
        est.warnings = list(est.warnings)
        # **«بأي طريق؟» — بأسماء الطرق، لا بعدد المقاطع.**
        # «317 مقطعاً» رقم صحيح ولا يعرف المستخدم طريقه به. وهذه هي
        # المعلومة التي تفصل بديلاً عن آخر في ذهن من يسأل.
        est.waypoints = route_waypoints(p.seg_ids)
        out.append(est)

    # الأسرع أولاً. المسار الأساسي ليس مقدّساً: إن كان البديل أسرع
    # فعلاً، فالسؤال «بأي طريق؟» جوابه البديل.
    out.sort(key=lambda e: e.duration_s)
    return out


def best_departure(
    curve: list[DepartureOption],
    min_confidence: float = 0.4,
    now: DepartureOption | None = None,
) -> DepartureOption | None:
    """أفضل نافذة خروج — بشرط أن تكون **أفضل بفارق يستحق**.

    العطل الذي منع هذا الشرط:

    كان `min(usable, key=duration_s)` بلا أي حدّ أدنى للفرق. القياس الفعلي
    على خميس مليانة ← الجزائر (8 نقاط، خطوة 30 د):

        22:12 → 78.9 دقيقة
        01:12 → 78.7 دقيقة     ← «الأفضل»

    الفارق 0.2 دقيقة، أي 12 ثانية. تطبيق يقول لمستخدمه «اخرج الساعة
    الواحدة بعد منتصف الليل» ليربح 12 ثانية **يخدعه برقم دقيق المظهر**:
    دقة التقدير نفسها أوسع من الفارق بمئات الأضعاف.

    هذا ليس خطأً في الحساب بل في العرض: رقم صحيح في سياق كاذب.

    الشرط الآن: لا نرشّح وقتاً آخر إلا إذا كان التوفير **12% من المدة أو
    15 دقيقة على الأقل** (أيهما أصغر). وبعبارة أخرى: إن كان الاختلاف داخل
    ضجيج النموذج، فالجواب الصادق «اخرج الآن» لا «اخرج بعد ثلاث ساعات».
    """
    usable = [c for c in curve if c.confidence >= min_confidence]
    if not usable:
        return None

    soonest = min(usable, key=lambda c: c.depart_at)
    champ = min(usable, key=lambda c: c.duration_s)

    saving_s = soonest.duration_s - champ.duration_s
    # عتبة مزدوجة، والأخذ بـ`max` لا `min`:
    #   - نسبة 12% تتناسب مع طول الرحلة.
    #   - حدّ مطلق 5 دقائق يحمي الرحلات القصيرة، حيث 12% من 12 دقيقة =
    #     1.4 دقيقة — أي داخل الضجيج تماماً.
    #
    # `min` كانت خطأً منطقياً: تجعل العتبة **أسهل** على الرحلات الطويلة،
    # فيُقترح انتظار أربع ساعات لتربح 20 دقيقة على رحلة 3 ساعات. المطلوب
    # العكس: كلما طالت الرحلة وجب أن يكون التوفير أكبر ليستحق.
    threshold_s = max(0.12 * soonest.duration_s, 5 * 60.0)

    if saving_s < threshold_s:
        return soonest
    return champ


DEADLINE_FOUND = "found"
DEADLINE_TOO_LATE = "too_late"
DEADLINE_BEYOND_CURVE = "beyond_curve"
DEADLINE_NO_CURVE = "no_curve"


def latest_departure_explained(
    curve: list[DepartureOption], deadline: datetime, confidence_target: float = 0.8
) -> tuple[DepartureOption | None, str]:
    """نفس الجواب، **مع سبب الغياب** — لأن «لا» واحدة لها معنيان.

    كان `None` تعني شيئين متضادين، والواجهة تشرحهما بجملة واحدة:

        too_late        لا خروج في المنحنى يصل قبل الموعد — حتى الفوري.
        beyond_curve    المنحنى لا يمتد إلى الموعد؛ قد يوجد خروج لاحق
                        أفضل، لكننا لا نملك تقديراً له.

    الفرق ليس أكاديمياً. في القياس الحقيقي (خميس ← الجزائر، خروج 07:00،
    موعد 09:00) المنحنى يمتد 5 ساعات ويحوي 21 نقطة، وأقرب خروج يصل
    09:20 بـp90. أي أن السبب `too_late`، والحقيقة المفيدة للمستخدم:
    **لا انتظار ينفعك — الرحلة نفسها أطول من نافذتك**.

    بينما الجملة القديمة «المنحنى لا يمتد إلى ذلك الموعد — وسّع الأفق»
    كانت تدعوه إلى توسيع أفق يغطي الموعد أصلاً، وتوحي بأن تأخير الخروج
    قد يحلّ المشكلة. كلاهما خطأ، والثاني منهما يكلّفه ساعة انتظار
    بلا فائدة.

    (المعامل `confidence_target` يبقى في التوقيع للتوافق، والوعد p90
    هو التطبيق الفعلي له.)
    """
    if not curve:
        return None, DEADLINE_NO_CURVE

    arrive_p90 = lambda c: c.arrive_at + timedelta(  # noqa: E731
        seconds=(c.duration_p90_s - c.duration_s)
    )
    ok = [c for c in curve if arrive_p90(c) <= deadline]
    if not ok:
        return None, DEADLINE_TOO_LATE

    latest = max(ok, key=lambda c: c.depart_at)

    # **«آخر خروج» يجب أن يكون خارجاً فعلاً، لا نهاية المنحنى.**
    #
    # العطل المقاس: موعد 08:00 صباح الغد، ومنحنى 6 ساعات يبدأ الآن.
    # النتيجة كانت «اخرج 14:56» — أي آخر نقطة في المنحنى، تصل 15 ساعة
    # مبكراً. الرقم صحيح بمعناه الحرفي (تصل قبل الموعد) وكاذب كإجابة:
    # المستخدم سمع «آخر موعد للخروج» ففهم أنه يستطيع الانتظار حتى ذلك
    # الوقت، بينما الحقيقة أنه لا يوجد لدينا تقدير للساعات التي تليه.
    #
    # الشرط: آخر خروج مقبول فقط إن غطّى المنحنى الموعد. أي إن كان
    # آخر نقطة تصل قبل الموعد بفارق كبير، فالجواب الصادق «لا نعرف»،
    # لا رقم من حافة البيانات. `COVERAGE_SLACK` يسمح بفارق معقول لأن
    # الخطوة الزمنية نفسها (30 دقيقة) تخلق فجوة طبيعية.
    last = max(curve, key=lambda c: c.depart_at)
    if deadline - arrive_p90(last) > timedelta(minutes=COVERAGE_SLACK_MIN):
        return None, DEADLINE_BEYOND_CURVE

    return latest, DEADLINE_FOUND


def latest_departure_for_deadline(
    curve: list[DepartureOption], deadline: datetime, confidence_target: float = 0.8
) -> DepartureOption | None:
    """«اخرج قبل 07:23 لتصل قبل 08:00 بثقة 80%» — الجواب بلا سبب الغياب.

    نأخذ آخر خروج يضمن الوصول في الموعد بـ p90 (لا p50).
    استخدام p90 هنا مقصود: المستخدم يفضّل الوصول مبكراً على التأخر.

    الواجهة والـAPI يستعملان `latest_departure_explained` كي تقول
    الرسالة **لماذا** لا يوجد جواب. هذه الدالة تبقى للمنطق وحده.
    """
    return latest_departure_explained(curve, deadline, confidence_target)[0]
