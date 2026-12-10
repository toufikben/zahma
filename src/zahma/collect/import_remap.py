"""استيراد قياسات CI وإعادة ربطها بمقاطعنا بالمركز الهندسي.

**لماذا الربط بالمركز لا بـseg_id:** `seg_id` يُسند ترتيبياً عند
البناء (`np.arange`)، وأي بناء جديد من OSM أحدث يزاحمه. قياسات
GitHub Actions تحمل معرّفات بناء CI — لا معرّفات قاعدتنا المحلية.
المركز الهندسي للمقطع نفسه ثابت فيزيائياً عبر البناءات (نفس
العقد)، فهو مفتاح الربط: أقرب مقطع محلي مركزه ضمن 30 متراً
وطوله ضمن ±25% يُعتمد، وما عداه يُرفض ويُعدّ — لا تخمين صامت.

الاستيراد idempotent: UNIQUE(segment_id, source, ts_bucket) في
samples يجعل الإعادة آمنة (ON CONFLICT DO NOTHING).

الاستعمال:
    python -m zahma.collect.import_remap samples_centroid.csv.gz
"""

from __future__ import annotations

import csv
import gzip
import sys
from pathlib import Path

from sqlalchemy import text

from zahma.db import session_scope

_STAGE_DDL = """
CREATE TEMP TABLE stage_samples (
    ts_utc        timestamptz,
    ts_bucket     timestamptz,
    speed_kmh     double precision,
    freeflow_kmh  double precision,
    travel_time_s double precision,
    confidence    double precision,
    ratio         double precision,
    raw_ref       text,
    clon          double precision,
    clat          double precision,
    length_m      double precision
) ON COMMIT DROP
"""

_MATCH_SQL = """
INSERT INTO samples
  (segment_id, source, ts_utc, ts_bucket, speed_kmh, freeflow_kmh,
   travel_time_s, confidence, ratio, raw_ref)
SELECT m.seg_id, 'mapbox', st.ts_utc, st.ts_bucket, st.speed_kmh,
       st.freeflow_kmh, st.travel_time_s, st.confidence, st.ratio, st.raw_ref
FROM stage_samples st
JOIN LATERAL (
    SELECT seg_id FROM segments
    WHERE abs(length_m - st.length_m) <= 0.25 * st.length_m
    ORDER BY geom <#> ST_SetSRID(ST_MakePoint(st.clon, st.clat), 4326)
    LIMIT 1
) cand ON true
JOIN LATERAL (
    SELECT seg_id,
           ST_Distance(ST_Centroid(geom)::geography,
                       ST_SetSRID(ST_MakePoint(st.clon, st.clat), 4326)::geography) AS d_m
    FROM segments WHERE seg_id = cand.seg_id
) m ON m.d_m <= 30
ON CONFLICT (segment_id, source, ts_bucket) DO NOTHING
"""


def _open_csv(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", newline="")
    return path.open("r", encoding="utf-8", newline="")


def _float_or_none(v: str | None) -> float | None:
    if v is None or v == "":
        return None
    return float(v)


def import_remap(path: str | Path, batch: int = 20000) -> dict:
    """يستورد CSV القياسات ويعيد {read, inserted, unmatched_estimate}."""
    path = Path(path)
    total_read = 0
    total_inserted = 0

    with _open_csv(path) as fh:
        reader = csv.DictReader(fh)
        while True:
            rows = []
            for _ in range(batch):
                try:
                    r = next(reader)
                except StopIteration:
                    break
                rows.append(
                    {
                        "ts_utc": r["ts_utc"],
                        "ts_bucket": r["ts_bucket"],
                        "speed_kmh": _float_or_none(r.get("speed_kmh")),
                        "freeflow_kmh": _float_or_none(r.get("freeflow_kmh")),
                        "travel_time_s": _float_or_none(r.get("travel_time_s")),
                        "confidence": _float_or_none(r.get("confidence")),
                        "ratio": _float_or_none(r.get("ratio")),
                        "raw_ref": r.get("raw_ref") or None,
                        "clon": float(r["clon"]),
                        "clat": float(r["clat"]),
                        "length_m": float(r["length_m"]),
                    }
                )
            if not rows:
                break
            total_read += len(rows)
            with session_scope() as s:
                s.execute(text(_STAGE_DDL))
                s.execute(
                    text(
                        """
                        INSERT INTO stage_samples
                          (ts_utc, ts_bucket, speed_kmh, freeflow_kmh,
                           travel_time_s, confidence, ratio, raw_ref,
                           clon, clat, length_m)
                        VALUES (:ts_utc, :ts_bucket, :speed_kmh, :freeflow_kmh,
                                :travel_time_s, :confidence, :ratio, :raw_ref,
                                :clon, :clat, :length_m)
                        """
                    ),
                    rows,
                )
                before = s.execute(text("SELECT count(*) FROM samples")).scalar_one()
                s.execute(text(_MATCH_SQL))
                after = s.execute(text("SELECT count(*) FROM samples")).scalar_one()
            total_inserted += int(after) - int(before)
            print(f"  read={total_read} inserted={total_inserted}", flush=True)

    return {
        "read": total_read,
        "inserted": total_inserted,
        "unmatched_or_duplicate": total_read - total_inserted,
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m zahma.collect.import_remap <samples.csv[.gz]>")
    result = import_remap(sys.argv[1])
    print(result)
    # تحقق القراءة: كم صار عندنا من mapbox؟
    with session_scope() as s:
        n = s.execute(
            text("SELECT count(*) FROM samples WHERE source::text = 'mapbox'")
        ).scalar_one()
    print(f"mapbox samples now: {n}")
