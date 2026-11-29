"""يبني صفحة تحقق مستقلة لبلاطات Mapbox Traffic الحية.

لا تُستخدم في المنتج — أداة تحقق فقط. تعرض:
- خريطة OSM + طبقة المرور المتجهية نفسها التي قسناها
- عدّاد مباشر لأصناف congestion عبر queryRenderedFeatures
- زر إعادة تحميل يسحب بلاطات جديدة (cache-buster)
- الجداول المقاسة + روابط المصدر المباشرة
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

OUT = Path(__file__).resolve().parent.parent.parent / "05-mapbox-traffic-evidence.html"


def main() -> int:
    from zahma.config import get_settings

    token = get_settings().mapbox_token
    if not token:
        print("لا مفتاح Mapbox.")
        return 1

    html = """<!doctype html>
<html lang="ar" dir="rtl">
<meta charset="utf-8">
<title>زحمة — تحقق من بث Mapbox الحي</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css">
<script src="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js"></script>
<style>
 body{font-family:Tahoma,Arial;margin:0;background:#f2f5f7;color:#15212b}
 header{padding:14px 18px;background:#10243a;color:#fff}
 header h1{margin:0;font-size:19px}
 header p{margin:5px 0 0;font-size:13px;opacity:.85}
 #map{height:60vh;width:100%}
 .panel{max-width:1100px;margin:14px auto;background:#fff;padding:16px;border-radius:10px;
        box-shadow:0 1px 6px #0002;line-height:1.8}
 .row{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}
 button{padding:8px 14px;border:1px solid #356;border-radius:6px;background:#eef;cursor:pointer}
 button:hover{background:#dde}
 table{border-collapse:collapse;width:100%;font-size:13px}
 th,td{border:1px solid #dde;padding:6px 8px;text-align:center}
 th{background:#edf2f7}
 .warn{background:#fff6e0;padding:10px;border-radius:6px;margin-top:12px;font-size:13px}
 code{font-size:12px;word-break:break-all}
 .legend span{display:inline-block;width:14px;height:4px;margin:0 4px 0 10px;vertical-align:middle}
</style>
<header>
 <h1>زحمة — تحقق مباشر من بلاطات المرور الحية</h1>
 <p>الطبقة: <code>mapbox.mapbox-traffic-v1</code> · الخريطة الأساسية OpenStreetMap · أداة تحقق محلية، ليست جزءاً من التطبيق</p>
</header>
<div id="map"></div>
<div class="panel">
 <div class="row">
  <button onclick="go(36.7538,3.0588,12)">الجزائر</button>
  <button onclick="go(36.2636,2.2217,13)">خميس مليانة</button>
  <button onclick="go(36.4620,2.3380,13)">عين الدفلى</button>
  <button onclick="reload()">إعادة تحميل البلاطات الآن</button>
 </div>
 <div class="legend">
  <b>الألوان:</b>
  <span style="background:#2ca25f"></span>low
  <span style="background:#fdae6b"></span>moderate
  <span style="background:#e6550d"></span>heavy
  <span style="background:#a50f15"></span>severe
  <span style="background:#999"></span>unknown
 </div>
 <p id="live">جارٍ قراءة البلاطات…</p>
 <h3>القياس المسجّل (4 لقطات، 10 د فاصل، z12)</h3>
 <table>
  <tr><th>الوقت</th><th>الجزائر</th><th>باريس (مرجع)</th><th>خميس مليانة</th></tr>
  <tr><td>12:13</td><td>low×17</td><td>heavy2 low15 mod7 severe1</td><td>low×13</td></tr>
  <tr><td>12:23</td><td>heavy1 low17 mod2</td><td>heavy3 low15 mod11 severe1</td><td>low×13</td></tr>
  <tr><td>12:33</td><td>heavy1 low17 mod2</td><td>heavy5 low15 mod8 severe4</td><td>low×13</td></tr>
  <tr><td>12:43</td><td>heavy1 low17 mod2</td><td>heavy8 low15 mod12 severe2</td><td>low×13</td></tr>
 </table>
 <div class="warn">
  <b>ما الذي تثبته الصفحة؟</b> أن البلاطات موجودة وتتغير في الجزائر. لا تثبت أننا نملك حقاً تجارياً باستخدامها:
  شروط Mapbox (2.12.2) تحصرها ب«التقييم الداخلي» بلا Order مدفوع. لهذا لم تُدمج في المنتج.
 </div>
 <h3>مصادر مباشرة تراها بنفسك</h3>
 <table>
  <tr><th>الغرض</th><th>الرابط</th></tr>
  <tr><td>TileJSON (يُثبت وجود البلاطة)</td><td><code id="tj"></code></td></tr>
  <tr><td>بلاطة الجزائر الخام z12/2082/1597</td><td><code id="pbf"></code></td></tr>
  <tr><td>وثيقة البلاطة الرسمية</td><td><code>https://docs.mapbox.com/data/tilesets/reference/mapbox-traffic-v1/</code></td></tr>
  <tr><td>وثيقة البيانات (Live = آخر 15 د)</td><td><code>https://docs.mapbox.com/data/traffic/guides/data</code></td></tr>
  <tr><td>شروط المنتج PDF (2.12 / 1.6 / 1.9 / 1.2.2)</td><td><code>https://www.mapbox.com/legal/product-terms</code></td></tr>
  <tr><td>Yandex — حركة الجزائر</td><td><code>https://yandex.com/maps/20828/algiers/traffic/</code></td></tr>
 </table>
</div>
<script>
const TOKEN = "__TOKEN__";
const BASE = "https://api.mapbox.com/v4/mapbox.mapbox-traffic-v1";
document.getElementById('tj').textContent = BASE + ".json?access_token=" + TOKEN;
document.getElementById('pbf').textContent = BASE + "/12/2082/1597.vector.pbf?access_token=" + TOKEN;

const map = new maplibregl.Map({
 container:'map', style:{version:8,
  sources:{
   osm:{type:'raster',tiles:['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],tileSize:256,
        attribution:'© OpenStreetMap contributors'}
  },
  layers:[{id:'osm',type:'raster',source:'osm'}]
 }, center:[3.0588,36.7538], zoom:12
});
map.addControl(new maplibregl.NavigationControl());

function addTraffic(){
  const stamp = Date.now();
  map.addSource('traffic',{type:'vector',tiles:[BASE+'/{z}/{x}/{y}.vector.pbf?access_token='+TOKEN+'&_='+stamp],
    minzoom:6,maxzoom:16,attribution:'© Mapbox'});
  map.addLayer({id:'traffic',type:'line',source:'traffic','source-layer':'traffic',
    paint:{'line-width':5,'line-opacity':0.9,'line-color':['match',['get','congestion'],
      'low','#2ca25f','moderate','#fdae6b','heavy','#e6550d','severe','#a50f15','#999']}});
}
map.on('style.load',()=>{
  addTraffic();
  map.on('data',e=>{if(e.dataType==='source' && e.sourceId==='traffic') count();});
  map.on('idle',count);
  setTimeout(count,4000);  // لا ننتظر idle — قد تعلّق بلاطات OSM
});
function reload(){
  if(map.getLayer('traffic')) map.removeLayer('traffic');
  if(map.getSource('traffic')) map.removeSource('traffic');
  document.getElementById('live').textContent='جارٍ سحب بلاطات جديدة…';
  addTraffic(); map.once('idle',count);
}
function go(lat,lon,z){map.flyTo({center:[lon,lat],zoom:z});map.once('idle',count);}
function count(){
  const c={}; let n=0;
  try{
    for(const f of map.queryRenderedFeatures({layers:['traffic']})){
      const k=f.properties.congestion||'?'; c[k]=(c[k]||0)+1; n++;
    }
  }catch(e){document.getElementById('live').textContent='الطبقة لم تُحمّل بعد: '+e.message;return;}
  const parts=Object.entries(c).sort().map(([k,v])=>k+':'+v).join('  ·  ');
  document.getElementById('live').textContent=
    'المنظر الحالي — '+n+' مقطعاً مغطى ⇒ '+parts+'  |  التحديث التالي: '+new Date().toLocaleTimeString('ar-DZ');
}
</script>
</html>
""".replace("__TOKEN__", token)
    OUT.write_text(html, encoding="utf-8")
    print(f" كُتبت: {OUT}")
    print(f" طول الصفحة: {len(html)} حرف — المفتاح: {token[:3]}…{token[-4:]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
