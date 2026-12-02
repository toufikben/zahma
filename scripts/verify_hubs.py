"""التحقق من كل نقطة محور مقابل Nominatim، وتخزين الدليل.

لماذا هذا الملف: 23 من 30 محوراً نواتيّاً كانت إحداثياتها بمنزلتين عشريتين
فقط (36.79, 3.11) — أي دقة ~1 كم. نقطتان منها (`بوروبة`, `سيدي فرج`)
وقعتا حيث لا عقدة قابلة للتوجيه في 10 حلقات بحث، فصار كل زوج O-D يقصد
أحدهما يفشل بلا سبب ظاهر.

التشغيل:
    python scripts/verify_hubs.py            # استعلام + تحديث الدليل
    python scripts/verify_hubs.py --audit    # فحص محلي بلا إنترنت
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from zahma.graph.corridors import HUBS_CORE, HUBS_PILOT  # noqa: E402
from zahma.predict.router import (  # noqa: E402
    SNAP_MAX_KM,
    _nearest_with_distance,
)

EVIDENCE = Path(__file__).resolve().parents[1] / "evidence" / "hub_coordinates.json"
ENDPOINT = "https://nominatim.openstreetmap.org/search"
UA = "zahma-hub-verify/0.1 (coordinate audit)"

# القيم التي كانت في الكود قبل التحقق (23 محوراً بمنزلتين عشريتين).
# نحفظها كي يبقى حجم الخطأ موثّقاً: نقطتان كانتا خارج أي طريق، إحداهما
# في البحر بخطأ 8.5 كم.
PREVIOUS = {
    "وسط العاصمة - ساحة أودان": (36.7705, 3.0589),
    "باب الزوار": (36.7167, 3.1833),
    "الحراش": (36.7200, 3.1400),
    "بئر مراد رايس": (36.7500, 3.0500),
    "حسين داي": (36.7400, 3.1000),
    "باب الوادي": (36.7900, 3.0500),
    "القبة": (36.7900, 3.0700),
    "بوروبة": (36.7900, 3.1100),
    "برج الكيفان": (36.7500, 3.2000),
    "الدار البيضاء": (36.7300, 3.2100),
    "عين النعجة": (36.7700, 3.2000),
    "الرويبة": (36.7300, 3.2800),
    "الرغاية": (36.7300, 3.3400),
    "براقي": (36.7100, 3.1300),
    "سيدي امحمد": (36.7600, 3.0500),
    "الأبيار": (36.7700, 3.0300),
    "بئر خادم": (36.7100, 3.0300),
    "بن عكنون": (36.7800, 3.0100),
    "دالي إبراهيم": (36.7500, 2.9800),
    "زرالدة": (36.7100, 2.8400),
    "سطاوالي": (36.7600, 2.8900),
    "سيدي فرج": (36.7900, 2.8700),
    "الشراقة": (36.7700, 2.9500),
    "عين البنيان": (36.8000, 2.9200),
    "جامعة هواري بومدين (USTHB)": (36.7130, 3.1650),
    "مطار هواري بومدين": (36.6910, 3.2150),
    "ميناء الجزائر": (36.7800, 3.0700),
    "أولاد فايت": (36.7400, 2.9600),
    "بئر توتة": (36.6900, 3.0200),
    "السواقي": (36.7300, 3.1500),
    "بومدفع": (36.3700, 2.4733),
}

QUERIES = {
    "وسط العاصمة - ساحة أودان": "Place Maurice Audin, Alger",
    "باب الزوار": "Bab Ezzouar, Alger, Algeria",
    "الحراش": "El Harrach, Alger, Algeria",
    "بئر مراد رايس": "Bir Mourad Rais, Alger, Algeria",
    "حسين داي": "Hussein Dey, Alger, Algeria",
    "باب الوادي": "Bab El Oued, Alger, Algeria",
    "القبة": "Kouba, Alger, Algeria",
    "بوروبة": "Bourouba, Alger, Algeria",
    "برج الكيفان": "Bordj El Kiffan, Alger, Algeria",
    "الدار البيضاء": "Dar El Beida, Alger, Algeria",
    "عين النعجة": "Ain Naadja, Djasr Kasentina, Algeria",
    "الرويبة": "Rouiba, Alger, Algeria",
    "الرغاية": "Reghaia, Alger, Algeria",
    "براقي": "Baraki, Alger, Algeria",
    "سيدي امحمد": "Sidi M'Hamed, Alger, Algeria",
    "الأبيار": "El Biar, Alger, Algeria",
    "بئر خادم": "Birkhadem, Alger, Algeria",
    "بن عكنون": "Ben Aknoun, Alger, Algeria",
    "دالي إبراهيم": "Dely Ibrahim, Alger, Algeria",
    "زرالدة": "Zeralda, Alger, Algeria",
    "سطاوالي": "Staoueli, Alger, Algeria",
    "سيدي فرج": "Sidi Fredj, Algeria",
    "الشراقة": "Cheraga, Alger, Algeria",
    "عين البنيان": "Ain Benian, Alger, Algeria",
    "جامعة هواري بومدين (USTHB)": "USTHB, Bab Ezzouar, Alger, Algeria",
    "مطار هواري بومدين": "Houari Boumediene Airport, Algeria",
    "ميناء الجزائر": "Port of Algiers, Algeria",
    "أولاد فايت": "Ouled Fayet, Alger, Algeria",
    "بئر توتة": "Birtouta, Alger, Algeria",
    # `السواقي` لم يكن في العاصمة: Nominatim لا يعرف موضعاً بهذا الاسم في
    # الجزائر العاصمة، والاستعلام الوحيد في المدية (60 كم جنوباً). النقطة
    # القديمة (36.73, 3.15) تقع فعلياً في المحمدية — فصار الاسم مطابقاً.
    "المحمدية": "Mohammadia, Alger, Algeria",
    "خميس مليانة": "Khemis Miliana, Ain Defla, Algeria",
    "عين الدفلى": "Ain Defla, Algeria",
    "البليدة": "Blida, Algeria",
    "مليانة": "Miliana, Ain Defla, Algeria",
    "بومدفع": "Boumedfaa, Ain Defla, Algeria",
    "العطاف": "El Attaf, Ain Defla, Algeria",
}


def audit_local() -> int:
    """فحص بلا إنترنت: هل كل محور يجد عقدة قابلة للتوجيه قريبة؟"""
    bad = 0
    hubs = list(HUBS_CORE) + list(HUBS_PILOT)
    for name, lat, lon, _w in hubs:
        pairs = _nearest_with_distance(lon, lat)
        d_km = pairs[0][0] / 1000.0 if pairs else 999.0
        ok = d_km <= SNAP_MAX_KM
        if not ok:
            bad += 1
        print(f"{'OK ' if ok else 'BAD'} {name:35s} snap={d_km:6.2f} km")
    print(f"\n{len(hubs) - bad}/{len(hubs)} محوراً قابلاً للاستخدام")
    return 1 if bad else 0


def verify_remote() -> int:
    """استعلام Nominatim لكل محور وتسجيل النتيجة كدليل."""
    out: dict = {
        "_note": (
            "إحداثيات كل محور كما أعادها Nominatim/OSM. المرجع الوحيد "
            "لأن الإحداثيات اليدوية القديمة كانت بدقة ~1 كم وأوقعت نقطتين "
            "في البحر. `previous` هو الرقم الذي كان في الكود قبل التصحيح، "
            "و`offset_from_previous_km` مقداره — كي يكون الخطأ موثّقاً لا "
            "ممحواً."
        ),
        "_endpoint": ENDPOINT,
        "_user_agent": UA,
        "_verified_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hubs": {},
    }

    with httpx.Client(timeout=30.0, headers={"User-Agent": UA}) as client:
        for name, lat, lon, _w in list(HUBS_CORE) + list(HUBS_PILOT):
            q = QUERIES.get(name)
            entry: dict = {"current": {"lat": lat, "lon": lon}}
            if not q:
                entry["error"] = "لا استعلام معروف لهذا الاسم"
                out["hubs"][name] = entry
                print(f"?? {name:35s} no query")
                continue
            try:
                r = client.get(
                    ENDPOINT, params={"format": "json", "limit": 1, "q": q}
                )
                r.raise_for_status()
                hits = r.json()
            except Exception as exc:  # noqa: BLE001
                entry["error"] = f"{type(exc).__name__}: {exc}"
                out["hubs"][name] = entry
                print(f"!! {name:35s} {entry['error'][:50]}")
                time.sleep(1.1)
                continue

            if not hits:
                entry["error"] = "لا نتيجة"
                print(f"?? {name:35s} no result for {q!r}")
            else:
                h = hits[0]
                vlat, vlon = float(h["lat"]), float(h["lon"])
                d_km = (
                    ((vlon - lon) * 111.32 * 0.801) ** 2
                    + ((vlat - lat) * 111.32) ** 2
                ) ** 0.5
                entry.update(
                    {
                        "query": q,
                        "lat": vlat,
                        "lon": vlon,
                        "display_name": h.get("display_name"),
                        "offset_from_current_km": round(d_km, 3),
                    }
                )
                prev = PREVIOUS.get(name)
                if prev:
                    plat, plon = prev
                    pd_km = (
                        ((vlon - plon) * 111.32 * 0.801) ** 2
                        + ((vlat - plat) * 111.32) ** 2
                    ) ** 0.5
                    entry["previous"] = {"lat": plat, "lon": plon}
                    entry["offset_from_previous_km"] = round(pd_km, 3)
                print(f"{'!!' if d_km > 0.5 else 'OK'} {name:35s} Δ={d_km:6.2f} km")
            out["hubs"][name] = entry
            time.sleep(1.1)  # سياسة Nominatim: طلب واحد/ثانية

    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nwrote {EVIDENCE}")
    return 0


if __name__ == "__main__":
    if "--audit" in sys.argv:
        raise SystemExit(audit_local())
    raise SystemExit(verify_remote())
