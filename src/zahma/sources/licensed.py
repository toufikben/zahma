"""مصادر مقفلة بالترخيص — الباب الذي لا يُفتح بلا مفتاحين.

**لماذا ملف منفصل:** `sources/base.py` يصف *كيف* يُقرأ مصدر. هذا الملف
يصف *هل يُسمح* بتشغيله. الخلط بينهما هو كيف تُشحن منتجات تستعمل مصدراً
بلا حق: الكود يعمل، فيبدو إذناً.

**القاعدة هنا واحدة:** لا `fetch()` يعمل إلا إذا كان المصدر صريحاً
بأنه مرخّص، والتشغيل العام مفتوح. غير ذلك: يرفع `SourceNotLicensed`
قبل أن يلمس الشبكة. الفشل المبكر والصريح أفضل من نجاح ثم مساءلة.

**الحالة اليوم:** لا مصدر حيّ واحد يستعمل هذه الفئة. `GoogleRoutes`
و`MapboxLive` لم يُكتبا لأنهما ليسا مرخّصين. الكتابة كانت ستوحي
بجاهزية غير موجودة.
"""

from __future__ import annotations

from abc import abstractmethod
from dataclasses import dataclass

from zahma.config import get_settings
from zahma.sources.base import SourceError, SourceResult, TrafficSource


class SourceNotLicensed(SourceError):
    """المصدر موجود لكن استعماله غير مسموح — لا خطأ شبكة ولا عطل."""

    def __init__(self, source: str, reason: str) -> None:
        super().__init__(f"{source}: {reason}", retryable=False)
        self.source = source
        self.reason = reason


@dataclass(frozen=True, slots=True)
class LicenseTerms:
    """شروط الترخيص كما نعرفها — لا كما نتمناها.

    كل حقل هنا يقابل بنداً في `docs/10-live-source-requirements-ar.md`.
    الحقول الفارغة ليست نقصاً في التصميم؛ هي تعبير صادق عن أن السؤال
    لم يُجَب.
    """

    source: str
    # هل يسمح باستعمال القيم المشتقة تجارياً؟
    allows_derived_commercial: bool = False
    # هل يسمح بالاستعمال مع خريطتنا لا خريطتهم؟
    allows_own_map: bool = False
    # هل يغطي محور عين الدفلى ↔ الجزائر (لا العاصمة فقط)؟
    covers_pilot: bool = False
    # هل يعطي سرعة مقيسة لا تنبؤاً؟
    gives_measured_speed: bool = False
    # مرجع مكتوب (بريد، عقد، بند) يمكن التحقق منه.
    evidence_ref: str | None = None

    @property
    def usable(self) -> bool:
        """كل الشروط معاً. شرط واحد ناقص = غير صالح."""
        return all(
            (
                self.allows_derived_commercial,
                self.allows_own_map,
                self.covers_pilot,
                self.gives_measured_speed,
                bool(self.evidence_ref),
            )
        )

    def why_not(self) -> str:
        """سبب الرفض بالعربية — يُسجَّل ويُعرض، لا يُخفى."""
        missing = []
        if not self.allows_derived_commercial:
            missing.append("لا يسمح بالاستعمال التجاري للقيم المشتقة")
        if not self.allows_own_map:
            missing.append("لا يسمح بالاستعمال مع خريطة غير خريطته")
        if not self.covers_pilot:
            missing.append("لا يغطي المحور التجريبي")
        if not self.gives_measured_speed:
            missing.append("لا يعطي سرعة مقيسة")
        if not self.evidence_ref:
            missing.append("لا دليل مكتوب على الترخيص")
        return "؛ ".join(missing) if missing else "مرخّص"


class LicensedSource(TrafficSource):
    """مصدر لا يعمل إلا بترخيص موثّق وتشغيل صريح.

    **الترتيب مقصود:** نتحقق من الترخيص **قبل** `available()`، لأن
    `available()` قد يلمس الشبكة (فحص مفتاح، نداء تجريبي). لا نلمس
    شيئاً قبل أن نعرف أن لنا الحق.
    """

    # الشروط المعلنة لهذا المصدر — تُملأ في الفئة الوارثة.
    terms: LicenseTerms

    def license_ok(self) -> bool:
        """هل الشروط مستوفاة + القفلان مفتوحان؟"""
        s = get_settings()
        return bool(self.terms.usable and s.live_source_allowed)

    def guard(self) -> None:
        """يرفع استثناءً صريحاً بدل إرجاع `False` صامت."""
        s = get_settings()
        if not self.terms.usable:
            raise SourceNotLicensed(self.name, self.terms.why_not())
        if not s.live_source_enabled:
            raise SourceNotLicensed(
                self.name, "LIVE_SOURCE_ENABLED غير مفعّل"
            )
        if not s.live_source_license_ack:
            raise SourceNotLicensed(
                self.name, "LIVE_SOURCE_LICENSE_ACK غير موقّع"
            )

    def fetch(self, **kwargs) -> SourceResult:
        """يغلّف `_fetch` بحارس الترخيص — لا يمكن تجاوزه."""
        self.guard()
        return self._fetch(**kwargs)

    @abstractmethod
    def _fetch(self, **kwargs) -> SourceResult:
        """التنفيذ الحقيقي. لا يُنادى إلا بعد `guard()`."""


def assert_no_unlicensed_source() -> list[str]:
    """قائمة المصادر التي تدّعي أنها حيّة بلا ترخيص — للاستخدام في CI.

    **لماذا هذا موجود:** أسهل طريقة لكسر القاعدة ليست كتابة كود سيّئ،
    بل نسيان أن مصدراً صار يُستعمل. هذه الدالة تجعل النسيان مرئياً.

    تفحص وحدات الحزمة نفسها لا ما يُعاد تصديره فقط، حتى لا يختفي
    مصدر جديد من الفحص لأنه لم يُضَف إلى `__all__`.
    """
    import importlib
    import pkgutil

    import zahma.sources as pkg

    offenders: list[str] = []
    seen: set[type] = set()

    def _check(obj: object, where: str) -> None:
        if not (isinstance(obj, type) and issubclass(obj, LicensedSource)):
            return
        if obj is LicensedSource or obj in seen:
            return
        seen.add(obj)
        terms = getattr(obj, "terms", None)
        if terms is None:
            offenders.append(f"{where}: لا شروط ترخيص معلنة إطلاقاً")
        elif not terms.usable:
            offenders.append(f"{where}: {terms.why_not()}")

    for info in pkgutil.iter_modules(pkg.__path__):
        mod = importlib.import_module(f"{pkg.__name__}.{info.name}")
        for name in dir(mod):
            _check(getattr(mod, name), f"{info.name}.{name}")

    return offenders
