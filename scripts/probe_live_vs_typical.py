"""الحاسم: هل التغيّر «حيّ» أم جدول نموذجي بدقة 15 دقيقة؟

**المشكلة في قياسنا السابق:** لقطتان بفاصل 10 د (16:43 و16:53) قد تقعان
في «شريحتين» مختلفتين من الجدول النموذجي (كل شريحة 15 د). فالتغيّر لا
يُثبت وحده أنه telemetry — قد يكون جدولاً أدق من جدول Directions.

**الاختبار:** أخذ 10 لقطات كل دقيقتين (~20 د). إذا تغيّرت البلاطة بين
لقطتين داخل **نفس شريحة الـ15 د** ⇒ الجدول النموذجي مستحيل ⇒ بث حيّ
بكلمة واحدة. وإن بقيت متطابقة داخل الشريحة وتغيّرت فقط عند حدودها ⇒
الجواب «غير محسوم».

ملاحظة: تحديث البلاطة كل ~8 د، لذلك نحتاج ≥10 د داخل نفس الشريحة.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import time
from datetime import datetime, timezone
from math import asinh, floor, pi, radians, tan

import httpx
import mapbox_vector_tile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

BASE = "https://api.mapbox.com/v4/mapbox.mapbox-traffic-v1"
SPOTS = [
    ("algiers", 36.7538, 3.0588, 12),
    ("khemis_miliana", 36.2636, 2.2217, 12),
]


def xy(lon: float, lat: float, z: int) -> tuple[int, int]:
    n = 2**z
    return (floor((lon + 180) / 360 * n),
            floor((1 - asinh(tan(radians(lat))) / pi) / 2 * n))


def snap(token: str, label: str, lat: float, lon: float, z: int) -> dict:
    x, y = xy(lon, lat, z)
    now = datetime.now(timezone.utc)
    r = httpx.get(f"{BASE}/{z}/{x}/{y}.vector.pbf",
                  params={"access_token": token, "_": str(int(now.timestamp()))},
                  timeout=40)
    feats = []
    for layer in mapbox_vector_tile.decode(r.content).values():
        for f in layer.get("features", []):
            feats.append(f.get("properties", {}))
    return {
        "label": label,
        "utc": now.strftime("%H:%M:%S"),
        "bucket": f"{now.hour:02d}:{(now.minute // 15) * 15:02d}",
        "md5": hashlib.md5(r.content).hexdigest()[:10],
        "n": len(feats),
        "cong": dict((k, sum(1 for f in feats if f.get("congestion") == k))
                     for k in sorted({f.get("congestion", "?") for f in feats})),
    }


def main() -> int:
    from zahma.config import get_settings

    token = get_settings().mapbox_token
    rows: list[dict] = []
    for i in range(10):
        if i:
            time.sleep(120)
        for s in SPOTS:
            row = snap(token, *s)
            rows.append(row)
            print(f"  {row['utc']} شريحة {row['bucket']} {row['label']:16s} "
                  f"{row['md5']} {row['cong']}", flush=True)

    print()
    print("=" * 80)
    print("الحكم")
    print("=" * 80)
    verdicts = {}
    for label, _, _, _ in SPOTS:
        mine = [r for r in rows if r["label"] == label]
        # مقارنة كل زوج داخل نفس الشريحة
        pairs = [(a, b) for a in mine for b in mine
                 if a["bucket"] == b["bucket"] and a["md5"] != b["md5"]]
        verdicts[label] = pairs
        if pairs:
            a, b = pairs[0]
            print(f"  {label}: تغيّرت داخل نفس الشريحة "
                  f"({a['utc']} ←→ {b['utc']}, شريحة {a['bucket']}) "
                  f"⇒ جدول 15 د مستحيل ⇒ بث حيّ مؤكّد")
        else:
            spans = sorted({r["bucket"] for r in mine})
            print(f"  {label}: لم تتغيّر داخل شريحة واحدة "
                  f"(شرائح: {', '.join(spans)}) ⇒ غير محسوم")

    out = __import__("pathlib").Path(__file__).resolve().parent.parent.parent / \
        "evidence" / "live_vs_typical.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "rows": rows,
        "verdict": {k: bool(v) for k, v in verdicts.items()},
        "method": "عشر لقطات كل دقيقتين؛ تغيّر داخل نفس شريحة 15 د ⇒ بث حي",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n كُتب: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
