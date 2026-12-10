"""تقييم صارم: ابنِ الملفات بلا يوم الأربعاء 2026-12-16، ثم قارن
توقعاتنا بمدد Mapbox المخزنة لذلك اليوم (route_samples).

المنهج: profiles.rebuild(exclude_days=[2026-12-16]) → لكل زوج
أمامي ولكل شريحة ذروة مخزنة في اليوم المحجوز: estimate_route
عند تلك اللحظة مقابل duration_s المخزن. ثم أعد بناء كامل.

ملاحظة صدق: «الحقيقة» هنا أرقام نموذج المزود نفسه (forecast)،
فالتقييم يقيس اتساق نموذجنا مع المزود عبر يوم لم يُبنَ منه —
لا دقة ضد حساسات أرضية (غير موجودة). يُقال صراحة في النتيجة.
"""

import json
import statistics
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text

from zahma.db import session_scope
from zahma.predict import profiles as profiles_mod
from zahma.predict.engine import estimate_route

HOLDOUT = date(2026, 12, 16)
ALG = ZoneInfo("Africa/Algiers")

print("rebuild excluding", HOLDOUT, flush=True)
res = profiles_mod.rebuild(verbose=False, exclude_days=[HOLDOUT])
print("rebuild done:", {k: res.get(k) for k in ("profiles", "segments") if k in res}, flush=True)

with session_scope() as s:
    rows = s.execute(text("""
        SELECT rs.pair_id, rs.ts_utc, rs.duration_s,
               ST_Y(ST_StartPoint(p.from_pt::geometry)) AS flat,
               ST_X(ST_StartPoint(p.from_pt::geometry)) AS flon,
               ST_Y(ST_StartPoint(p.to_pt::geometry)) AS tlat,
               ST_X(ST_StartPoint(p.to_pt::geometry)) AS tlon
        FROM route_samples rs
        JOIN od_pairs p ON p.pair_id = rs.pair_id
        WHERE rs.source::text='mapbox'
          AND (rs.ts_utc AT TIME ZONE 'Africa/Algiers')::date = CAST(:d AS date)
          AND rs.duration_s > 300
        ORDER BY rs.pair_id, rs.ts_utc
    """), {"d": HOLDOUT.isoformat()}).mappings().all()

print(f"holdout route samples: {len(rows)}", flush=True)

# عينة محسوبة: كل زوج في شريحتي ذروة (الأقرب لـ07:30 و17:30)
def _slot_minutes(ts):
    loc = ts.astimezone(ALG)
    return loc.hour * 60 + loc.minute

picked = {}
for r in rows:
    m = _slot_minutes(r["ts_utc"])
    for target in (450, 1050):  # 07:30 ، 17:30
        key = (r["pair_id"], target)
        if key not in picked or abs(m - target) < abs(_slot_minutes(picked[key]["ts_utc"]) - target):
            picked[key] = r

errs = []
detail = []
for (pid, target), r in sorted(picked.items()):
    when = r["ts_utc"].astimezone(ALG)
    try:
        est = estimate_route(r["flat"], r["flon"], r["tlat"], r["tlon"], when=when, now=when)
    except Exception as e:
        print("pair", pid, "failed", e, flush=True)
        continue
    if not est.routable:
        continue
    actual_min = r["duration_s"] / 60
    err = est.minutes - actual_min
    errs.append(err)
    detail.append({
        "pair": pid, "slot": when.strftime("%H:%M"),
        "pred_min": est.minutes, "actual_min": round(actual_min, 1),
        "err_min": round(err, 1), "err_pct": round(err / actual_min * 100, 1),
    })
    print(detail[-1], flush=True)

def pctile(vals, q):
    if not vals:
        return None
    v = sorted(vals)
    k = min(len(v) - 1, int(q * len(v)))
    return v[k]

abs_errs = [abs(e) for e in errs]
print(json.dumps({
    "n": len(errs),
    "bias_min_median": round(statistics.median(errs), 1) if errs else None,
    "mae_min_median": round(statistics.median(abs_errs), 1) if errs else None,
    "p90_abs_min": round(pctile(abs_errs, 0.9), 1) if errs else None,
    "max_abs_min": round(max(abs_errs), 1) if errs else None,
}, ensure_ascii=False))
print("restore full rebuild...", flush=True)
profiles_mod.rebuild(verbose=False)
print("restored", flush=True)
