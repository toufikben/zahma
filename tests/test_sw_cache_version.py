"""قشرة التطبيق المخزّنة يجب أن تُبطَل عند تغيّر الواجهة.

العطل الذي منع هذا الملف:

`sw.js` يخدم القشرة بـcache-first، وبقي `zahma-shell-v1` ثابتاً بينما
تغيّرت `index.html` مراراً. فالمستخدم العائد كان يرى نسخة قديمة إلى
الأبد — بلا خطأ يظهر. كل إصلاحات الصدق في التسمية كانت تصل إلى المطوّر
ولا تصل إلى المستخدم.

لا يمكن لأي اختبار أن يعرف «هل تغيّرت الواجهة فعلاً»، لكن يمكنه أن
يمنع الحالة الأسوأ: إصدارٌ قديم مع بصمةٍ لا تطابقه. لذلك نخزّن بصمة
الملفات مع الإصدار، ونطالب بأن تتغيّر البصمة كلما تغيّر الإصدار —
والعكس صحيح.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "src" / "zahma" / "api" / "static"
SW = STATIC / "sw.js"
STAMP = STATIC / ".shell-stamp"


def _cache_version() -> str:
    m = re.search(r"const CACHE = '([^']+)'", SW.read_text(encoding="utf-8"))
    assert m, "لا يوجد إعلان CACHE في sw.js"
    return m.group(1)


def _shell_digest() -> str:
    """بصمة محتوى القشرة: كل ما يُخزَّن ويُعرَض.

    **تطبيع فواصل الأسطر إلزامي:** Git يخزّن LF في المستودع، وWindows
    يحوّلها CRLF في نسخة العمل. البصمة على البايتات الخام تختلف بين
    الجهازين — فيفشل الاختبار في CI (Linux، LF) بعد أن نجح محلياً
    (Windows، CRLF) من غير أن يتغيّر أي ملف فعلياً. لذا نحوّل CRLF
    إلى LF قبل التجزئة فتتطابق البصمة في كل البيئات.
    """
    h = hashlib.sha256()
    for name in sorted(["index.html", "icon.svg", "icon-maskable.svg", "manifest.webmanifest"]):
        p = STATIC / name
        if p.exists():
            h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:16]


def test_shell_stamp_matches_current_files():
    """البصمة المخزّنة تطابق الملفات الحالية.

    إن فشل هذا: الواجهة تغيّرت ولم يُرفع إصدار الكاش. ارفع الرقم في
    `sw.js` ثم حدّث البصمة بالأمر المذكور في الرسالة.
    """
    current = _shell_digest()
    assert STAMP.exists(), (
        f"لا ملف بصمة. أنشئه بالمحتوى: {current}"
    )
    stored = STAMP.read_text(encoding="utf-8").strip()
    assert stored == current, (
        "الواجهة تغيّرت ولم يُرفع إصدار الكاش في sw.js.\n"
        f"  الإصدار الحالي: {_cache_version()}\n"
        f"  البصمة المخزّنة: {stored}\n"
        f"  البصمة الحالية: {current}\n"
        "ارفع CACHE إلى v(n+1) ثم اكتب البصمة الجديدة في "
        f"{STAMP.name}."
    )


def test_cache_version_is_versioned_name():
    v = _cache_version()
    assert re.fullmatch(r"zahma-shell-v\d+", v), f"اسم كاش غير مُصدَّر: {v}"


def test_api_is_never_cached():
    """القاعدة المقدّسة: تقدير مخزّن = كذب على المستخدم."""
    src = SW.read_text(encoding="utf-8")
    assert "url.pathname.startsWith('/api/')" in src, (
        "sw.js قد يعود لتخزين الـAPI — استجابة تقدير قديمة تُعرَض كأنها الآن"
    )
