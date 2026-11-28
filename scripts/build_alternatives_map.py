"""يبني صفحة خريطة تعرض مساراً مزدحماً وبديله في خميس مليانة.

البيانات حقيقية من Mapbox driving-traffic مع depart_at = 17:00 محلي.
الصفحة تستخدم Leaflet من CDN بلا مفتاح — تُفتح محلياً في المتصفح.
"""

from __future__ import annotations

import io
import json
import sys
from datetime import datetime
from pathlib import Path

import httpx

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

BASE = "https://api.mapbox.com/directions/v5/mapbox/driving-traffic"

START = (36.3010, 2.2570)  # مدخل A1
END = (36.2790, 2.2310)  # وسط خميس مليانة
WHEN = datetime(2026, 12, 1, 16, 0)  # 17:00 محلي = 16:00Z
OUT = Path(__file__).resolve().parent.parent.parent / "04-alternatives-khemis.html"


def fetch(token: str) -> list[dict]:
    url = f"{BASE}/{START[1]},{START[0]};{END[1]},{END[0]}"
    params = {
        "access_token": token,
        "alternatives": "true",
        "overview": "full",
        "geometries": "geojson",
        "depart_at": WHEN.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    r = httpx.get(url, params=params, timeout=60)
    r.raise_for_status()
    return r.json().get("routes") or []


def main() -> int:
    from zahma.config import get_settings

    token = get_settings().mapbox_token
    if not token:
        print("لا مفتاح Mapbox.")
        return 1
    routes = fetch(token)
    if len(routes) < 2:
        print(f"المصدر أعاد {len(routes)} مساراً فقط — لا بديل لعرضه.")
        return 1

    rows = []
    for i, rt in enumerate(routes[:3]):
        rows.append(
            {
                "index": i,
                "minutes": round(rt["duration"] / 60, 2),
                "km": round(rt["distance"] / 1000, 2),
                "coords": [
                    [c[1], c[0]] for c in rt["geometry"]["coordinates"]  # lat,lon
                ],
            }
        )
    base = rows[0]["minutes"]
    for r in rows:
        r["delta"] = round(r["minutes"] - base, 2)

    data = json.dumps(rows, ensure_ascii=False)
    html = """<!doctype html>
<html lang="ar" dir="rtl">
<meta charset="utf-8">
<title>زحمة — بديل مقاس في خميس مليانة</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
 body{font-family:Tahoma,Arial;margin:0;background:#f4f6f8;color:#17212b}
 header{padding:16px 20px;background:#123;color:#fff}
 header h1{margin:0 0 6px;font-size:20px}
 header p{margin:4px 0;font-size:14px;opacity:.85}
 #map{height:64vh;width:100%}
 .panel{max-width:900px;margin:14px auto;background:#fff;padding:16px;border-radius:10px;
       box-shadow:0 1px 6px #0002;line-height:1.9}
 table{border-collapse:collapse;width:100%}
 th,td{border:1px solid #dde;padding:8px;text-align:center}
 th{background:#eef}
 .good{color:#0a7a3d;font-weight:bold}
 .warn{background:#fff6e0;padding:10px;border-radius:6px;margin-top:12px}
</style>
<header>
 <h1>زحمة — مسار مزدحم وبديله في خميس مليانة</h1>
 <p>مدخل A1 ← وسط خميس مليانة · الثلاثاء 17:00 محلي · بيانات Mapbox driving-traffic مع <code>depart_at</code></p>
</header>
<div id="map"></div>
<div class="panel">
 <table>
  <tr><th>#</th><th>المدة</th><th>المسافة</th><th>الفرق عن الأساس</th><th>الحكم</th></tr>
  <tbody id="rows"></tbody>
 </table>
 <div class="warn">
  <b>مهم — ما الذي تراه هنا؟</b><br>
  هذا <b>نمط أسبوعي نموذجي</b> مقاس من المصدر، <b>ليس حالة الطريق الآن</b>.
  لا يوجد بث حي للجزائر عند أي مزوّد. لذلك يبقى هذا «توقيتاً متوقعاً»،
  ولا يُقال إن البديل «أسرع الآن». حين يُدمج قياس المستخدمين (بعد إقرار ANPDP)
  ترتقي التسمية إلى «حي — من مستخدمين».
 </div>
</div>
<script>
const DATA = __DATA__;
const start = [36.3010, 2.2570], end = [36.2790, 2.2310];
const map = L.map('map').setView([36.296, 2.244], 14);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
 {attribution:'© OpenStreetMap contributors',maxZoom:19}).addTo(map);
const colors = ['#d62728','#1a9850','#1f77b4'];
const names  = ['المسار الأساس (الأكثر بطئاً في هذه الساعة)','البديل','بديل ثالث'];
DATA.forEach((r,i)=>{
  L.polyline(r.coords,{color:colors[i],weight:i===0?7:5,opacity:.85}).addTo(map)
   .bindPopup(`${names[i]}<br>${r.minutes} د · ${r.km} كم · ${r.delta>0?'+':''}${r.delta} د`);
  document.getElementById('rows').insertAdjacentHTML('beforeend',
   `<tr><td>${i===0?'أساس':i===1?'بديل':'ثالث'}</td><td>${r.minutes} د</td>
    <td>${r.km} كم</td><td>${r.delta>0?'+':''}${r.delta} د</td>
    <td class="${r.delta<0?'good':''}">${r.delta<0?'توفير '+Math.abs(r.delta)+' د':r.delta===0?'—':'أطول'}</td></tr>`);
});
L.marker(start).addTo(map).bindPopup('الانطلاق — مدخل A1');
L.marker(end).addTo(map).bindPopup('الوصول — وسط خميس مليانة');
map.fitBounds(L.latLngBounds(DATA.flatMap(r=>r.coords)),{padding:[30,30]});
</script>
</html>
""".replace("__DATA__", data)
    OUT.write_text(html, encoding="utf-8")
    print(f" كُتبت: {OUT}")
    for r in rows:
        print(
            f"  [{r['index']}] {r['minutes']:.2f} د  {r['km']:.2f} كم  "
            f"الفرق {r['delta']:+.2f} د"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
