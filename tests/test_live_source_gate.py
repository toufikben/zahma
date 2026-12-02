"""حرّاس قفل الترخيص — الباب المغلق لا يكفي، يجب أن يُختبر أنه مغلق.

**الخطر الحقيقي:** مصدر حيّ يُكتب لاحقاً ويُشغَّل بقفل واحد. الكود
يبدو سليماً، والاختبارات خضراء، والمنتج يستعمل مصدراً بلا حق. هذه
الاختبارات تجعل ذلك مستحيلاً بلا تعديل صريح لاختبار نفسه.
"""

from __future__ import annotations

import pytest

from zahma.config import get_settings
from zahma.sources.base import SourceResult
from zahma.sources.licensed import (
    LicenseTerms,
    LicensedSource,
    SourceNotLicensed,
    assert_no_unlicensed_source,
)


class _Fake(LicensedSource):
    """مصدر وهمي بشروط محدّدة — لا يلمس الشبكة أبداً."""

    name = "fake"

    def __init__(self, terms: LicenseTerms) -> None:
        self.terms = terms
        self.called = False

    def available(self) -> bool:  # pragma: no cover - بسيط
        return True

    def _fetch(self, **kwargs) -> SourceResult:  # noqa: ANN003
        self.called = True
        from datetime import UTC, datetime

        return SourceResult(source=self.name, ok=True, fetched_at=datetime.now(UTC))


FULL = LicenseTerms(
    source="fake",
    allows_derived_commercial=True,
    allows_own_map=True,
    covers_pilot=True,
    gives_measured_speed=True,
    evidence_ref="mail://example/2026-12-01",
)


class TestTermsLogic:
    def test_all_conditions_means_usable(self):
        assert FULL.usable
        assert FULL.why_not() == "مرخّص"

    @pytest.mark.parametrize(
        "field",
        [
            "allows_derived_commercial",
            "allows_own_map",
            "covers_pilot",
            "gives_measured_speed",
        ],
    )
    def test_one_missing_condition_breaks_it(self, field):
        """شرط واحد ناقص = غير صالح. لا «مقبول بشروط»."""
        import dataclasses

        base = {
            "source": "fake",
            "allows_derived_commercial": True,
            "allows_own_map": True,
            "covers_pilot": True,
            "gives_measured_speed": True,
            "evidence_ref": "x",
        }
        base[field] = False
        terms = LicenseTerms(**base)
        assert not terms.usable
        assert terms.why_not() != "مرخّص"

    def test_no_evidence_is_not_licensed(self):
        """«فهمت من صفحة الويب» ليس ترخيصاً."""
        terms = LicenseTerms(
            source="fake",
            allows_derived_commercial=True,
            allows_own_map=True,
            covers_pilot=True,
            gives_measured_speed=True,
            evidence_ref=None,
        )
        assert not terms.usable
        assert "دليل" in terms.why_not()


class TestGuardBlocksBeforeNetwork:
    def test_unlicensed_never_calls_fetch(self):
        """**الجوهر:** لا نداء شبكة قبل إذن."""
        bad = _Fake(LicenseTerms(source="fake"))  # كل شيء False
        with pytest.raises(SourceNotLicensed):
            bad.fetch()
        assert bad.called is False

    def test_licensed_but_flags_closed_is_blocked(self):
        """ترخيص كامل + أقفال مغلقة = ممنوع. القفلان مستقلان."""
        s = get_settings()
        assert s.live_source_allowed is False, "الأقفال يجب أن تبقى مغلقة افتراضياً"
        src = _Fake(FULL)
        with pytest.raises(SourceNotLicensed) as ei:
            src.fetch()
        assert src.called is False
        assert "LIVE_SOURCE" in str(ei.value)

    def test_not_retryable(self):
        """مصدر غير مرخّص لا يُعاد محاولته — لا معنى."""
        with pytest.raises(SourceNotLicensed) as ei:
            _Fake(LicenseTerms(source="fake")).fetch()
        assert ei.value.retryable is False


class TestNoUnlicensedSourcesInRepo:
    def test_repo_has_no_usable_live_source(self):
        """**حارس المستودع:** أي `LicensedSource` هنا يجب أن يكون غير صالح.

        هذا الاختبار سيفشل لحظة إضافة مصدر مرخّص حقيقي — وهذا مقصود:
        من يضيفه يجب أن يحدّث `docs/08` و`docs/10` وجملة الواجهة أيضاً،
        فلا يمرّ التغيير بصمت.
        """
        offenders = assert_no_unlicensed_source()
        assert offenders == [], (
            "مصدر حيّ صار مستعملاً بلا تحديث الوثائق والواجهة: "
            + "; ".join(offenders)
        )

    def test_default_settings_forbid_live(self):
        """الإعداد الافتراضي هو المنع، لا السماح."""
        s = get_settings()
        assert s.live_source_enabled is False
        assert s.live_source_license_ack is False
        assert s.live_source_allowed is False


class TestApiNeverWritesUserLocation:
    """مصدر الموقع الوحيد المسموح = لا شيء. هذا اختبار نصّي على الكود."""

    def test_no_insert_into_location_tables(self):
        """`devices`/`places` موجودة لكن يجب أن تبقى بلا كتابة."""
        import pathlib

        root = pathlib.Path(__file__).resolve().parents[1] / "src" / "zahma"
        forbidden = (
            "INSERT INTO devices",
            "INSERT INTO places",
            "insert into devices",
            "insert into places",
        )
        hits = []
        for py in root.rglob("*.py"):
            text = py.read_text(encoding="utf-8", errors="ignore")
            for needle in forbidden:
                if needle in text:
                    hits.append(f"{py.name}: {needle}")
        assert hits == [], f"كتابة موقع مستخدم بلا موافقة: {hits}"
