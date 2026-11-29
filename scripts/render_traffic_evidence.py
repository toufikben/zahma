"""أداة تحقق مستقلة: تُنزّل بلاطات المرور وتحفظها كأدلة قابلة للفحص.

تعمل بلا CDN ولا متصفح — تكتب:
- ../evidence/traffic_tiles/<place>_z<z>_<ts>.pbf  (البلاطة الخام كما وصلت)
- ../evidence/traffic_tiles/<place>_z<z>_<ts>.json  (كل الميزات وأصنافها)
- ../evidence/traffic_report.md (جدول زمني + روابط مباشرة للتحقق اليدوي)

الغرض: أن يرى المستخدم البيانات نفسها التي رأيتها، بلا ثقة عمياء.
"""

from __future__ import annotations

import io
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from math import asinh, floor, pi, radians, tan
from pathlib import Path

import httpx
import mapbox_vector_tile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

BASE = "https://api.mapbox.com/v4/mapbox.mapbox-traffic-v1"
ROOT = Path(__file__).resolve().parent.parent.parent / "evidence" / "traffic_tiles"
SPOTS = [
    ("algiers", 36.7538, 3.0588, 12),
    ("khemis_miliana", 36.2636, 2.2217, 12),
    ("ain_defa", 36.4620, 2.3380, 13),
    ("paris_control", 48.8566, 2.3522, 12),
]


def xy(lon: float, lat: float, z: int) -> tuple[int, int]:
    n = 2**z
    return (
        floor((lon + 180) / 360 * n),
        floor((1 - asinh(tan(radians(lat))) / pi) / 2 * n),
    )


def grab(token: str, label: str, lat: float, lon: float, z: int) -> dict:
    x, y = xy(lon, lat, z)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    r = httpx.get(f"{BASE}/{z}/{x}/{y}.vector.pbf", params={"access_token": token}, timeout=40)
    r.raise_for_status()
    decoded = mapbox_vector_tile.decode(r.content)
    feats = []
    for layer_name, layer in decoded.items():
        for f in layer.get("features", []):
            feats.append({"layer": layer_name, **f.get("properties", {})})
    stem = f"{label}_z{z}_{stamp}"
    pbf = ROOT / f"{stem}.pbf"
    js = ROOT / f"{stem}.json"
    pbf.write_bytes(r.content)
    js.write_text(
        json.dumps(
            {
                "url": f"{BASE}/{z}/{x}/{y}.vector.pbf?access_token={token}",
                "z": z, "x": x, "y": y, "utc": stamp,
                "http_status": r.status_code, "bytes": len(r.content),
                "md5": __import__("hashlib").md5(r.content).hexdigest()[:10],
                "features": feats,
            },
            ensure_ascii=False, indent=2,
        ),
        encoding="utf-8",
    )
    return {"label": label, "zxy": f"{z}/{x}/{y}", "pbf": pbf.name, "json": js.name,
            "count": len(feats), "congestion": dict(Counter(f.get("congestion", "?") for f in feats)),
            "md5": __import__("hashlib").md5(r.content).hexdigest()[:10]}


def main() -> int:
    from zahma.config import get_settings

    token = get_settings().mapbox_token
    ROOT.mkdir(parents=True, exist_ok=True)
    snaps = [grab(token, *s) for s in SPOTS]
    rows = [
        "| المكان | z/x/y | ميزات | الأصناف | md5 |",
        "|---|---|---|---|---|",
    ]
    for s in snaps:
        cong = " ".join(f"{k}:{v}" for k, v in s["congestion"].items())
        rows.append(f"| {s['label']} | {s['zxy']} | {s['count']} | {cong} | {s['md5']} |")
    report = "\n".join([
        "# دليل بلاطات المرور — قياس مستقل",
        "",
        f"التاريخ: {datetime.now(timezone.utc).isoformat()}",
        "",
        "هذه نسخة فعلية من البلاطات كما وصلت من Mapbox. افتح أي ملف `.json` لترى",
        "كل ميزة وتصنيفها. رابط التنزيل مكتوب داخل كل ملف — تقدر تعيده بنفسك.",
        "",
        *rows,
        "",
        "## كيف تتحقق يدوياً",
        "",
        "1. افتح أي ملف `.json` في مجلد `evidence/traffic_tiles/`.",
        "2. انسخ قيمة `url` و الصقها في المتصفح — سترى البلاطة الخام.",
        "3. قارن `md5` بقياس سابق: إن اختلف ⇒ البلاطة تغيّرت ⇒ بث حي.",
        "4. الوثيقة الرسمية: https://docs.mapbox.com/data/tilesets/reference/mapbox-traffic-v1/",
        "5. شروط الاستخدام: https://www.mapbox.com/legal/product-terms  (بند 2.12)",
        "",
        "## تحذير قانوني",
        "",
        "هذه أداة **تحقق داخلي** فقط. بلاطات المرور عند Mapbox محصورة بالتقييم",
        "الداخلي ما لم يوجد Order مدفوع (Product Terms 2.12.2). لا تُدمج في المنتج.",
        "",
    ])
    out = ROOT.parent / "traffic_report.md"
    out.write_text(report, encoding="utf-8")
    print(f" كُتب: {out}")
    for s in snaps:
        print(f"  {s['label']:16s} {s['zxy']:10s} {s['count']:3d} ميزة  {s['congestion']}  {s['md5']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
