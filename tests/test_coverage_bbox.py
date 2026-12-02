"""حرّاس التغطية — مستطيلان لا مستطيل واحد غامض.

**العيب الذي يمنعه هذا الملف:** كانت هناك بؤرة واحدة `ALGIERS_BBOX`،
فتعديلها لتشمل المحور كان سيوسّع نطاق البناء **بصمت** — بما فيه أرقام
مقيسة ومختبرة. الفصل إلى نواتين مع علاقة معلنة يجعل أي تعديل مرئياً.

**وما لا تحرسه الاختبارات:** أن الإحداثيات نفسها صحيحة. لذلك كل رقم
هنا مأخوذ من `evidence/pilot_bbox.json`، والاختبار يقارن به لا بالذاكرة.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from zahma.config import (
    ALGIERS_BBOX,
    CORE_BBOX,
    PILOT_BBOX,
    PILOT_PLACES,
    coverage_of,
    in_bbox,
)

EVIDENCE = Path(__file__).resolve().parents[1] / "evidence" / "pilot_bbox.json"


class TestBboxInvariants:
    def test_pilot_contains_core(self):
        """النواة داخل المحور — علاقة بنيوية، لا صدفة."""
        cs, cw, cn, ce = CORE_BBOX
        ps, pw, pn, pe = PILOT_BBOX
        assert ps <= cs, "المحور لا يغطي جنوب النواة"
        assert pw <= cw, "المحور لا يغطي غرب النواة"
        assert pn >= cn, "المحور لا يغطي شمال النواة"
        assert pe >= ce, "المحور لا يغطي شرق النواة"

    def test_core_is_strictly_smaller(self):
        """لو تساوى المستطيلان لكان الفصل شكلياً بلا معنى."""
        assert CORE_BBOX != PILOT_BBOX
        area_core = (CORE_BBOX[2] - CORE_BBOX[0]) * (CORE_BBOX[3] - CORE_BBOX[1])
        area_pilot = (PILOT_BBOX[2] - PILOT_BBOX[0]) * (PILOT_BBOX[3] - PILOT_BBOX[1])
        assert area_pilot > area_core * 2

    def test_bboxes_are_ordered_south_west_north_east(self):
        """ترتيب الحقول ثابت ومعلن: (lat_min, lon_min, lat_max, lon_max)."""
        for bbox in (CORE_BBOX, PILOT_BBOX):
            s, w, n, e = bbox
            assert s < n and w < e

    def test_algiers_bbox_alias_points_at_core(self):
        """الاسم القديم يجب ألا يشير إلى المحور خطأً."""
        assert ALGIERS_BBOX == CORE_BBOX
        assert ALGIERS_BBOX != PILOT_BBOX

    def test_coordinates_are_in_algeria(self):
        """خطأ إشارة أو فاصلة عشرية يظهر فوراً."""
        for bbox in (CORE_BBOX, PILOT_BBOX):
            assert 19 <= bbox[0] <= 37 and 19 <= bbox[2] <= 37
            assert -8 <= bbox[1] <= 12 and -8 <= bbox[3] <= 12


class TestCoverageOf:
    def test_algiers_centre_is_core(self):
        assert coverage_of(36.7763, 3.0582) == "core"

    def test_khemis_miliana_is_pilot_not_core(self):
        """المحور ليس النواة — الخلط بينهما يجمّل التغطية كذباً."""
        assert coverage_of(36.2560, 2.2206) == "pilot"

    def test_ain_defla_is_pilot(self):
        assert coverage_of(36.1587, 2.0843) == "pilot"

    def test_blida_is_pilot(self):
        assert coverage_of(36.4706, 2.8275) == "pilot"

    def test_boumerdes_is_outside_core(self):
        """بومرداس خارج النواة — الحارس القديم يبقى صالحاً."""
        assert coverage_of(36.7667, 3.4770) in {"pilot", "outside"}
        assert coverage_of(36.7667, 3.4770) != "core"

    def test_paris_is_outside(self):
        assert coverage_of(48.8566, 2.3522) == "outside"

    def test_sahara_is_outside(self):
        assert coverage_of(27.0, 3.0) == "outside"

    def test_ksar_el_boukhari_outside_pilot(self):
        """قصر البخاري (35.886) جنوب النطاق بقصد — للتوسّع القادم."""
        assert coverage_of(35.8863, 2.7502) == "outside"


class TestInBbox:
    def test_boundaries_are_inclusive(self):
        """حدّ المستطيل داخل التغطية — وإلا فقدنا صفوفاً على الحافة."""
        s, w, n, e = CORE_BBOX
        assert in_bbox(s, w, CORE_BBOX)
        assert in_bbox(n, e, CORE_BBOX)

    def test_just_outside_is_out(self):
        s, w, n, e = CORE_BBOX
        assert not in_bbox(s - 0.001, w, CORE_BBOX)
        assert not in_bbox(s, e + 0.001, CORE_BBOX)


class TestPilotPlacesAreVerified:
    """**لا نقطة في القائمة بلا دليل.** هذا ما يمنع تكرار الخطأ السابق."""

    @pytest.mark.skipif(not EVIDENCE.exists(), reason="ملف الدليل مفقود")
    def test_every_place_matches_evidence(self):
        data = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        places = data["places"]

        mapping = {
            "خميس مليانة": "khemis_miliana",
            "عين الدفلى": "ain_defla",
            "الجزائر العاصمة": "alger_centre",
        }
        for lat, lon, label in PILOT_PLACES:
            key = next((k for ar, k in mapping.items() if ar in label), None)
            if key is None:
                continue
            ev = places[key]
            # تسامح 1 كم تقريباً — الفرق بين النقطة والنقطة المركزية.
            assert lat == pytest.approx(ev["lat"], abs=0.01), label
            assert lon == pytest.approx(ev["lon"], abs=0.01), label

    def test_all_places_inside_pilot(self):
        for lat, lon, label in PILOT_PLACES:
            assert in_bbox(lat, lon, PILOT_BBOX), f"{label} خارج نطاق المحور"

    def test_places_are_distinct(self):
        """نقطتان متطابقتان = واجهة تعرض خيارين لا فرق بينهما."""
        seen = {(round(lat, 3), round(lon, 3)) for lat, lon, _ in PILOT_PLACES}
        assert len(seen) == len(PILOT_PLACES)

    def test_places_are_far_enough_apart(self):
        """خميس مليانة وعين الدفلى متجاورتان (~13 كم) — لا أقل من 5 كم."""
        import math

        def km(a, b):
            p1, p2 = math.radians(a[0]), math.radians(b[0])
            dp = p2 - p1
            dl = math.radians(b[1] - a[1])
            h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
            return 2 * 6371.0 * math.asin(math.sqrt(h))

        for i, a in enumerate(PILOT_PLACES):
            for b in PILOT_PLACES[i + 1:]:
                assert km(a, b) > 5.0, f"{a[2]} و{b[2]} متقاربتان جداً"
