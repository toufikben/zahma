"""يقارن لقطتين من بلاطات المرور ويقول إن كانت تغيّرت فعلاً.

يقرأ كل ملفات `.json` في evidence/traffic_tiles/، يجمّعها حسب
(المكان، z/x/y)، ويقارن md5 والأصناف عبر الزمن. الفرق = دليل بث حي.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent.parent / "evidence" / "traffic_tiles"


def main() -> int:
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for p in sorted(ROOT.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        label = d.get("label") or p.name.rsplit("_z", 1)[0]
        zxy = d.get("zxy") or f"{d.get('z')}/{d.get('x')}/{d.get('y')}"
        fingerprint = d.get("md5") or hashlib.md5(
            json.dumps(d["features"], sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()[:10]
        groups[(label, zxy)].append(
            {"utc": d["utc"], "md5": fingerprint, "count": len(d["features"]),
             "url": d["url"], "file": p.name,
             "cong": sorted({f.get("congestion", "?") for f in d["features"]})}
        )
    if not groups:
        print("لا لقطات محفوظة.")
        return 1
    out = [
        "# مقارنة لقطات بلاطات المرور — هل تغيّرت؟",
        "",
        "| المكان / zxy | UTC | md5 | ميزات | الأصناف |",
        "|---|---|---|---|---|",
    ]
    for key, snaps in sorted(groups.items()):
        for s in snaps:
            out.append(
                f"| {' / '.join(key)} | {s['utc']} | {s['md5']} | {s['count']} | "
                f"{' '.join(s['cong'])} |"
            )
        uniq = len({s["md5"] for s in snaps})
        verdict = "تغيّرت ⇒ بث حي" if uniq > 1 else "ثابتة ⇒ لا تحدّث في هذه الفترة"
        out.append(f"| **الحكم** | | **{uniq}/{len(snaps)} بصمات** | | **{verdict}** |")
        out.append("")
        out.append(f"رابط إعادة الفحص: `{snaps[-1]['url']}`")
        out.append("")
    report = ROOT.parent / "traffic_diff.md"
    report.write_text("\n".join(out), encoding="utf-8")
    print(f" كُتبت: {report}")
    for key, snaps in sorted(groups.items()):
        uniq = len({s["md5"] for s in snaps})
        print(f"  {' / '.join(key):28s} {uniq}/{len(snaps)} بصمات — "
              f"{'حيّة' if uniq > 1 else 'ثابتة'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
