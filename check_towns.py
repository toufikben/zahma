import json
import urllib.parse
import urllib.request

from zahma.predict.engine import nearest_network_km, SNAP_MAX_KM
from zahma.config import PILOT_BBOX, in_bbox

TOWNS = [
    "Boufarik, Blida, Algeria",
    "Aïn Tâgourait, Tipaza, Algeria",
    "Bou Ismaïl, Tipaza, Algeria",
    "Zéralda, Algiers, Algeria",
    "Larbatache, Boumerdès, Algeria",
]

for q in TOWNS:
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "json", "limit": 2})
    req = urllib.request.Request(url, headers={"User-Agent": "zahma-dev-check/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.loads(r.read().decode())
    except Exception as e:
        print(q, "ERR", e)
        continue
    for x in res:
        lat, lon = float(x["lat"]), float(x["lon"])
        print(f"{q[:30]:30s} -> {x.get('display_name','')[:55]:55s} {lat:.7f},{lon:.7f} in_pilot={in_bbox(lat,lon,PILOT_BBOX)} snap_km={nearest_network_km(lat,lon):.3f} (max {SNAP_MAX_KM})")
