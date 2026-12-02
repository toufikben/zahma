"""استخراج الشبكة من PBF — يحفظ العقد والحواف بمعرّفات OSM الحقيقية.

لماذا هذا منفصل عن build:
قراءة PBF تستغرق ~3 دقائق. نفصلها مرة واحدة، ونحفظ:
- nodes.parquet : id, lon, lat
- edges.parquet : u, v, geometry, maxspeed, highway, ...

الاعتماد على معرّفات u/v (لا على إحداثيات مقرّبة) هو ما يجعل الشبكة
متصلة. هذا الفرق بين رسم بـ2413 قطعة ورسم واحد.
"""

from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyrosm

from zahma.config import DATA_PROCESSED, DATA_RAW, PILOT_BBOX

PBF = DATA_RAW / "algeria-latest.osm.pbf"
# **النطاق المستخدم في البناء = المحور التجريبي.**
# كان `ALGIERS_BBOX` (الولاية فقط)، فكانت خميس مليانة/عين الدفلى خارج
# الشبكة تماماً: أي طلب منها يردّ «خارج التغطية» — وهو صحيح لكنه يعني
# أن المنتج لا يخدم هدفه المعلن. نوسّع إلى المحور ونقيس الثمن.
BBOX = [PILOT_BBOX[1], PILOT_BBOX[0], PILOT_BBOX[3], PILOT_BBOX[2]]

NODES_OUT = DATA_PROCESSED / "osm_nodes.parquet"
EDGES_OUT = DATA_PROCESSED / "osm_edges.parquet"
BBOX_STAMP = DATA_PROCESSED / "osm_extract.bbox"


def _bbox_fingerprint() -> str:
    """بصمة النطاق — تُخزَّن مع المخرجات ليُكشف تغيّر BBOX.

    العطل الذي أصلحته: كان `extract()` يعيد الكاش إذا وُجد الملفان، بلا
    أي ذكر للنطاق. غيّرت الحدّ الغربي ليدخل العطاف، فأعاد البناء الشبكة
    **القديمة** بصمت وأعلن النجاح. الأسوأ من الخطأ خطأ يبدو كأنه نجاح.
    """
    return ",".join(f"{v:.6f}" for v in BBOX)


def extract(force: bool = False) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    stamp_ok = (
        BBOX_STAMP.exists()
        and BBOX_STAMP.read_text(encoding="utf-8").strip() == _bbox_fingerprint()
    )
    if NODES_OUT.exists() and EDGES_OUT.exists() and stamp_ok and not force:
        print("[extract] using cached nodes/edges")
        return pd.read_parquet(NODES_OUT), gpd.read_parquet(EDGES_OUT)

    if NODES_OUT.exists() and not stamp_ok:
        print(
            "[extract] نطاق الاستخراج تغيّر — إعادة قراءة PBF "
            f"(القديم: {BBOX_STAMP.read_text(encoding='utf-8').strip() if BBOX_STAMP.exists() else 'غير معروف'}، "
            f"الجديد: {_bbox_fingerprint()})",
            flush=True,
        )

    if not PBF.exists():
        raise FileNotFoundError(PBF)

    print(f"[extract] reading {PBF.name} (~3 min) ...", flush=True)
    osm = pyrosm.OSM(str(PBF), bounding_box=BBOX)
    nodes, edges = osm.get_network(network_type="driving", nodes=True)
    if nodes is None or edges is None:
        raise RuntimeError("pyrosm returned no network")

    print(f"[extract] nodes={len(nodes):,} edges={len(edges):,}", flush=True)

    nodes_out = nodes[["id", "lon", "lat"]].copy()
    keep = [
        "u", "v", "highway", "name", "maxspeed", "oneway", "lanes",
        "access", "motor_vehicle", "vehicle", "bridge", "tunnel",
        "geometry", "length",
    ]
    cols = [c for c in keep if c in edges.columns]
    edges_out = edges[cols].copy()

    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    nodes_out.to_parquet(NODES_OUT)
    edges_out.to_parquet(EDGES_OUT)
    BBOX_STAMP.write_text(_bbox_fingerprint(), encoding="utf-8")
    print(f"[extract] wrote {NODES_OUT.name}, {EDGES_OUT.name}", flush=True)
    return nodes_out, edges_out


if __name__ == "__main__":
    extract(force="--force" in sys.argv)
