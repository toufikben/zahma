"""إعدادات التطبيق — تُقرأ من متغيرات البيئة وملف .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"

# ============================================================
# حدود التغطية — نطاقان صريحان لا نطاق واحد غامض
# ============================================================
#
# **لماذا ثابتان:** المشروع بدأ بولاية الجزائر وحدها، ثم صار الهدف
# التجريبي (Pilot) محور عين الدفلى ↔ الجزائر. تعديل ثابت واحد كان
# سيغيّر نطاق البناء كله بصمت — بما فيه ما هو أخضر ومقيس. فنفصل:
# النواة تبقى، والمحور يُضاف.
#
# **مصدر الأرقام:** إحداثيات OSM/Nominatim محفوظة في
# `evidence/pilot_bbox.json` مع الاستعلام نفسه وردّه. لا نضع درجة هنا
# بلا مرجع يمكن التحقق منه.
#
# ملاحظة على الترتيب: (جنوب، غرب، شمال، شرق) — أي (lat_min, lon_min,
# lat_max, lon_max). كل الكود يفكّها بهذا الترتيب.

# النواة: ولاية الجزائر — أساس كل الأرقام المقاسة اليوم.
# مقيس من قاعدة البيانات: 294,346 مقطعاً، 8,809 كم، ممتد 36.598–36.820.
CORE_BBOX = (36.60, 2.65, 36.85, 3.35)

# المحور التجريبي: خميس مليانة/عين الدفلى ← الجزائر (A1).
# مشتق من إحداثيات محقّقة: جنوباً 36.10 يغطي خميس مليانة (36.256) ولا
# يهبط إلى قصر البخاري (35.886)؛ غرباً 1.60 يغطي العطاف (1.6725).
#
# **لماذا 1.60 لا 1.85:** كان التعليق يقول إن 1.85 يغطي العطاف، وهذا
# خطأ حسابي — 1.85 > 1.6725، أي أن الحدّ الغربي يقع **شرق** العطاف.
# النتيجة المقاسة: 31 من 200 زوج O-D فشلت، كلها إلى العطاف، لأن نقطة
# الالتقاط خارج الشبكة المبنية. `tests/test_hubs_in_bbox.py` يمنع تكراره.
PILOT_BBOX = (36.10, 1.60, 36.88, 3.45)

# اسم قديم يُحفظ للتوافق: كل ما كان يقرأ ALGIERS_BBOX يرى النواة.
ALGIERS_BBOX = CORE_BBOX

# مركز العاصمة — للاستخدام في طلبات النطاق
ALGIERS_CENTER = (36.7763, 3.0582)

# نقاط المحور التجريبي (lat, lon, label) — تُستخدم لأزواج O-D وللبحث.
#
# **كل نقطة هنا محقّقة من Nominatim، لا مقدَّرة.** ثلاث نقاط كانت خاطئة
# قبل التصحيح: خميس مليانة (خطأ 0.7 كم)، «عين الدفلى» كانت في الواقع
# خميس مليانة مرة أخرى (خطأ 13 كم)، ونقطة «جسر قصر البخاري» كانت
# إحداثياً في بلدة أخرى تماماً وقصر البخاري نفسه خارج النطاق. الدليل في
# `evidence/pilot_bbox.json`.
PILOT_PLACES = (
    (36.2560, 2.2206, "خميس مليانة"),
    (36.1587, 2.0843, "عين الدفلى"),
    (36.2656357, 2.1617628, "سيدي لخضر"),   # Nominatim 2026-12-10، التقاط 0.009 كم
    (36.3700317, 2.4732963, "بومدفع"),       # Nominatim 2026-12-10، التقاط 0.008 كم
    (36.4706, 2.8275, "البليدة — على A1"),
    (36.7763, 3.0582, "الجزائر العاصمة"),
)


def in_bbox(lat: float, lon: float, bbox: tuple[float, float, float, float]) -> bool:
    """هل النقطة داخل النطاق؟ الدالة الوحيدة للحقيقة."""
    s, w, n, e = bbox
    return s <= lat <= n and w <= lon <= e


def coverage_of(lat: float, lon: float) -> str:
    """أين تقع النقطة: core | pilot | outside.

    **مهمّ لا مزيّن:** التغطية تُحدَّد بحدود المستطيل. *ون* لا، لأن
    المستطيلَين متداخلان والأرقام لا تفرّق بين «داخل المحور» و«داخل
    العاصمة». المستخدم يسأل عن رحلته، لا عن شكل الخريطة. لذا النواة
    تُفحص أولاً: أي نقطة داخل العاصمة تُقال لها الحقيقة كاملة.
    """
    if in_bbox(lat, lon, CORE_BBOX):
        return "core"
    if in_bbox(lat, lon, PILOT_BBOX):
        return "pilot"
    return "outside"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    database_url: str = "postgresql+psycopg://zahma:zahma@localhost:5432/zahma"

    mapbox_token: str = ""
    tomtom_key: str = ""

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    scan_interval_peak_min: int = 30
    scan_interval_offpeak_min: int = 120
    # الليل مسحٌ (64–68 كم/س، مدة 4.2). جمعٌ كل 3 ساعات يكفي لأنه لا
    # ازدحام يُقاس، والقيود على الأداة ليست الخطر الأكبر هنا.
    scan_interval_night_min: int = 180
    deep_interval_peak_min: int = 5
    quota_soft_limit: float = 0.90
    tz_name: str = "Africa/Algiers"
    weather_enabled: bool = True

    # ============================================================
    # المصادر الحيّة — مقفلة بالبناء حتى تُرخّص
    # ============================================================
    #
    # **لماذا قفلان لا واحد:** مفتاح التشغيل وحده يُنسى مفتوحاً، ثم
    # يُنشر منتج يستعمل مصدراً بلا ترخيص. الفصل بين «أشغِله» و«أقرّ
    # بأن لي حق استعماله» يجعل الغلطة تحتاج قرارين لا قراراً واحداً.
    #
    # لا مصدر حيّ مرخّص اليوم. القيم تبقى False حتى:
    #   - Google: موافقة كتابية على الاستعمال خارج EEA (ToS 3.2.3(d/e)).
    #   - Mapbox: اشتراك سنوي + ترخيص مركبات (§1.2.2) — مرفوض تجارياً.
    #   - بيانات المستخدمين: إعلان ANPDP أولاً (قانون 18-07).
    live_source_enabled: bool = False
    live_source_license_ack: bool = False

    # ============================================================
    # غوغل العابر (Routes API عند الطلب) — مقفل بالبناء أيضاً
    # ============================================================
    #
    # **مسار مختلف عن المصادر الحية أعلاه:** هذا ليس جامع مقاطع، بل
    # استعلام رحلة كاملة عند لمسة مستخدم صريحة («حيّ الآن»)، نتيجته
    # تُعرض كنص في لوحة قرار **بلا خريطة ظاهرة** ثم تُرمى — لا تُخزَّن
    # ولا تُلتقط على مقاطعنا ولا تُرسم على خريطتنا.
    #
    # يبقى False حتى يصل جواب غوغل الكتابي على سؤالي الاشتقاق
    # والاقتران (§3.2.3c/e، SST §20.2) — انظر
    # docs/11-hybrid-decision-panel-ar.md وتقرير
    # reports/دمج بيانات غوغل بخريطتنا.md.
    # القفلان كالعادة: تشغيل + إقرار ترخيص + مفتاح. أي نقصان يعني
    # أن المزود يرفض قبل أي اتصال شبكة.
    google_ephemeral_enabled: bool = False
    google_ephemeral_license_ack: bool = False
    google_api_key: str = ""
    # سقف أوقات المغادرة المرشحة في الاستعلام الواحد — حارس كلفة:
    # كل وقت = استعلام مدفوع. التجاوز خطأ صريح، لا كتم صامت.
    google_ephemeral_max_departures: int = 4

    # ============================================================
    # بلاغات المستخدمين عن الحوادث — بياناتنا نحن، بموافقة صريحة
    # ============================================================
    #
    # نقطة يختارها المستخدم بالنقر على خريطتنا + نوع الحدث. لا هوية،
    # لا تتبع مستمر. تُخزَّن كمصدر `probe` بعقوبة سقف منخفضة (1.10)
    # حتى تتعدد البلاغات — بلاغ واحد لا يغلق طريقاً على الجميع.
    # القفلان كالعادة: تشغيل + إقرار (تصريح ANPDP عند الإطلاق العام).
    user_reports_enabled: bool = False
    user_reports_license_ack: bool = False

    @property
    def has_mapbox(self) -> bool:
        return bool(self.mapbox_token.strip())

    @property
    def has_tomtom(self) -> bool:
        return bool(self.tomtom_key.strip())

    @property
    def live_source_allowed(self) -> bool:
        """هل يُسمح لمصدر حيّ بالعمل؟ يحتاج القفلين معاً.

        **لا يُستخدم هذا للتهرّب:** حتى لو عاد True، المصدر نفسه يبقى
        مسؤولاً عن احترام شروطه. هذا حارس ضد التشغيل العَرَضي، لا رخصة.
        """
        return self.live_source_enabled and self.live_source_license_ack

    @property
    def has_google_key(self) -> bool:
        return bool(self.google_api_key.strip())

    @property
    def google_ephemeral_allowed(self) -> bool:
        """هل يُسمح باستعلام غوغل العابر؟ القفلان + المفتاح معاً.

        كـ`live_source_allowed`: حارس ضد التشغيل العَرَضي، لا رخصة.
        الترخيص للعرض على خريطتنا يبقى مسألة نصية لم تُحسم بعد.
        """
        return (
            self.google_ephemeral_enabled
            and self.google_ephemeral_license_ack
            and self.has_google_key
        )

    @property
    def user_reports_allowed(self) -> bool:
        """استقبال بلاغات المستخدمين — القفلان معاً كالعادة."""
        return self.user_reports_enabled and self.user_reports_license_ack


@lru_cache
def get_settings() -> Settings:
    return Settings()
