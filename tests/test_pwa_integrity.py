"""الواجهة لا تُختبر بفتحها في متصفح — تُختبر بمنع أعطالها الصامتة.

**العطل الذي يحرسه هذا الملف:** `index.html` يحمل كل منطق الواجهة في
كتلة `<script>` واحدة. خطأ نحوي واحد فيها يجعل الصفحة تُفتح فارغة بلا
أي رسالة — التطبيق يبدو معطلاً تماماً بينما الخادم سليم وكل الاختبارات
الخلفية تنجح. ولا شيء في `pytest` كان يقرأ هذا الملف إطلاقاً.

هذا ليس اختبار واجهة كاملاً. هو الحدّ الأدنى: الشيفرة تُحلَّل، والعناصر
التي تشير إليها موجودة فعلاً في الـHTML. أغلب أعطال الواجهة الصامتة
هي `$('something')` على معرّف غير موجود.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "src" / "zahma" / "api" / "static"
HTML = STATIC / "index.html"


@pytest.fixture(scope="module")
def html() -> str:
    return HTML.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def script(html: str) -> str:
    m = re.search(r"<script>(.*?)</script>", html, re.S)
    assert m, "لا كتلة <script> في index.html"
    return m.group(1)


def test_javascript_parses(script: str):
    """الشيفرة تُحلَّل بلا أخطاء نحوية.

    يُتخطّى إن لم يوجد node — الفحص قيمة مضافة لا شرط تشغيل.
    """
    node = shutil.which("node")
    if not node:
        pytest.skip("node غير مثبّت — لا يمكن فحص الصياغة")

    with tempfile.NamedTemporaryFile(
        "w", suffix=".js", delete=False, encoding="utf-8"
    ) as f:
        f.write(script)
        path = f.name
    try:
        r = subprocess.run([node, "--check", path], capture_output=True, text=True)
    finally:
        Path(path).unlink(missing_ok=True)

    assert r.returncode == 0, (
        "خطأ نحوي في الواجهة — الصفحة ستُفتح فارغة بلا رسالة:\n"
        + (r.stderr or r.stdout)[:1500]
    )


def test_every_element_id_referenced_exists(html: str, script: str):
    """كل `$('x')` يقابل عنصراً بمعرّف `x` في الصفحة.

    `$('curve-note')` على معرّف غير موجود لا يرمي خطأ عند التحميل — يرمي
    عند أول استخدام، أي عند ضغط المستخدم على الزر. النتيجة: زر لا يفعل
    شيئاً، بلا تفسير.
    """
    used = set(re.findall(r"""\$\(\s*['"]([a-zA-Z0-9_-]+)['"]\s*\)""", script))
    defined = set(re.findall(r"""id=["']([a-zA-Z0-9_-]+)["']""", html))
    missing = sorted(used - defined)
    assert not missing, (
        f"معرّفات يستعملها الكود ولا وجود لها في الصفحة: {missing}"
    )


def test_alternatives_card_is_wired(html: str, script: str):
    """«وبأي طريق؟» — القسم موجود ومربوط، لا مجرد HTML ميت."""
    assert 'id="alts-card"' in html, "بطاقة البدائل غائبة عن الصفحة"
    assert "est.alternatives" in script, "الواجهة لا تقرأ البدائل من الرد"
    assert "alternatives_note" in script, (
        "الواجهة لا تعرض تفسير غياب البديل — الفراغ يُقرأ كعطل"
    )
    assert "$('alts-card')" in script, "البطاقة غير مُدارة في الكود"


def test_alternatives_are_requested_only_when_asked(html: str, script: str):
    """البدائل تُطلب صراحةً — لا تُحمَّل على كل طلب."""
    assert 'id="want-alts"' in html, "لا مربّع اختيار لمقارنة الطرق"
    assert "alternatives: $('want-alts').checked" in script, (
        "الواجهة لا تمرّر اختيار المستخدم إلى الـAPI"
    )


def test_offline_message_does_not_serve_stale_estimate(html: str):
    """بلا اتصال لا نعرض تقديراً قديماً كأنه الآن.

    هذه قاعدة المنتج الأساسية: رقم قديم يُعرَض كحالٍ آنية هو الكذب الذي
    بُني التطبيق لتفاديه.
    """
    assert "لن نخزّن تقديراً قديماً" in html, (
        "رسالة الانقطاع لم تعد تُعلن قاعدة عدم عرض تقدير قديم"
    )


def test_cache_version_was_bumped_for_this_change(html: str):
    """إصدار كاش القشرة يطابق البصمة — وإلا لن يرى المستخدم العائد التغيير."""
    sw = (STATIC / "sw.js").read_text(encoding="utf-8")
    m = re.search(r"const CACHE = 'zahma-shell-v(\d+)'", sw)
    assert m, "لا إصدار كاش في sw.js"
    assert int(m.group(1)) >= 3, (
        "تغيّرت الواجهة (بطاقة البدائل) ولم يُرفع إصدار الكاش — "
        "المستخدم العائد سيرى نسخة بلا البدائل"
    )

# ---------------------------- الموعد: الوصل والصدق ----------------------------

def test_deadline_field_exists_and_is_sent(html: str, script: str):
    """حقل «أصل قبل» موجود، ويُرسَل كـ`deadline` لا كوقت خروج.

    الخلط بينهما كان سيجعل التطبيق يجيب عن سؤال لم يطرحه المستخدم:
    «متى أخرج» بدل «متى آخر لحظة أخرج لأصل قبله».
    """
    assert 'id="deadline"' in html, "لا حقل موعد وصول في الواجهة"
    assert "deadline:" in script, "الموعد لا يُرسَل في جسم /api/departure"
    assert 'id="deadline-box"' in html, "لا مكان لعرض جواب الموعد"


def test_past_deadline_rolls_to_tomorrow(script: str):
    """موعد مضى يعني الغد — لا الماضي.

    كتابة «أصل قبل 08:00» في التاسعة صباحاً تعني غداً. إرسالها كموعد
    قبل ساعة يجعل المنحنى يستنتج «لا خروج يصل في الوقت» — صحيح حرفياً
    وخاطئ كفهم للنية.
    """
    assert "rollToTomorrow" in script, "لا معالجة للموعد الماضي"
    assert "+= 24 * 60 * 60 * 1000" in script, (
        "الموعد الماضي لا يُدحرَج إلى الغد — سيُرسَل في الماضي"
    )
    assert re.search(r"todayAlgiersIso\(dlRaw,\s*true\)", script), (
        "الموعد يُبنى بلا دحرجة"
    )


def test_deadline_box_admits_ignorance(script: str):
    """حين لا يغطي المنحنى الموعد، الواجهة تقول «لا نعرف» لا رقماً.

    هذا هو نصف العطل الثاني: الجواب القديم كان آخر نقطة في المنحنى
    مُقدَّمة كأنها آخر لحظة ممكنة.
    """
    assert "لا نعرف متى تخرج" in script, (
        "الواجهة لا تعترف بالجهل حين لا يغطي المنحنى الموعد"
    )
    assert "latest_departure" in script, "جواب الموعد غير موصول بالواجهة"
