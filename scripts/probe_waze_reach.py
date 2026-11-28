"""هل نصل إلى بث Waze الحي؟ اختبار مباشر عبر مسارات متعددة.

**لماذا هذا مهم:** إن نجح Waze، صار عندنا مصدر حي حقيقي للجزائر:
حوادث، إغلاقات، شرطة، زحمة — كل دقيقتين. وإن فشل، وجب إغلاق هذا
الباب بشكل نهائي وعدم إعادته.

**المقاس السابق:** كل نطاقات `*.waze.com` تُقطع بـ WinError 10054
(connection forcibly closed) بينما TCP 443 مفتوح وDNS يعمل. هذا
نمط حجب SNI أو حظر جغرافي — لا انقطاع شبكة عادي.
"""

from __future__ import annotations

import io
import sys

import httpx

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

BBOX = "top=36.85&bottom=36.55&left=2.60&right=3.55"
HDR = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
}

TARGET = f"https://www.waze.com/live-map/api/georss?{BBOX}&env=row&types=alerts,traffic"
ENCODED = TARGET.replace(":", "%3A").replace("/", "%2F").replace("?", "%3F").replace(
    "&", "%26"
).replace("=", "%3D")

CASES = [
    ("waze مباشر", TARGET),
    ("na-georss", f"https://na-georss.waze.com/rtserver/web/TGeoRSS?{BBOX}&env=row"),
    ("r.jina.ai", f"https://r.jina.ai/{TARGET}"),
    ("allorigins", f"https://api.allorigins.win/raw?url={ENCODED}"),
    ("codetabs", f"https://api.codetabs.com/v1/proxy?quest={ENCODED}"),
    ("thingproxy", f"https://thingproxy.freeboard.io/fetch/{TARGET}"),
]


def main() -> int:
    ok = 0
    for name, url in CASES:
        try:
            r = httpx.get(url, headers=HDR, timeout=40, follow_redirects=True)
            body = r.text[:120].replace("\n", " ")
            print(f"{name:14s} {r.status_code:>4}  {len(r.content):>8}  {body}")
            if r.status_code == 200 and len(r.content) > 500:
                ok += 1
        except Exception as e:  # noqa: BLE001
            print(f"{name:14s}  ERR  {type(e).__name__}: {str(e)[:70]}")
    print()
    print(f"نجح: {ok} من {len(CASES)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
