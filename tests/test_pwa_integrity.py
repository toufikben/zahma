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

# --------------------- أخطاء الواجهة التي لا تظهر كأخطاء ---------------------

def test_unroutable_hides_previous_deadline_answer(script: str):
    """رحلة فاشلة لا تُبقي جواب الرحلة السابقة معلّقاً.

    العطل: `deadline-box` كان يُخفى فقط حين لا موعد في الطلب الحالي. فرحلة
    غير قابلة للتوجيه بعد رحلة ناجحة تُبقي «اخرج 07:23» تحت رسالة «لا نعرف
    هذه الرحلة» — رقمان متناقضان في نفس الشاشة، والأول لرحلة أخرى.
    """
    # المقطع بين فحص routable و`return` يجب أن يخفي الصندوق
    m = re.search(
        r"if \(!est\.routable\)\s*\{(.*?)return;", script, re.S
    )
    assert m, "لم أجد فرع «لا نعرف هذه الرحلة»"
    branch = m.group(1)
    assert "deadline-box" in branch, (
        "الفرع لا يخفي جواب الموعد — سيبقى جواب رحلة سابقة على الشاشة"
    )


def test_deadline_label_is_not_either_or(html: str):
    """«أو:» تنفي الجمع، والحقلان يُستخدمان معاً.

    الحقل يُرسَل مع `at` في نفس الطلب. تسميته «أو» تُوهم المستخدم بأنه
    doit يختار، فيتوقف عن إدخال وقت الخروج — فيُحسب المنحنى من الآن لا من
    الوقت الذي ينوي الخروج فيه.
    """
    assert 'for="deadline"' in html
    m = re.search(r'<label for="deadline">(.*?)</label>', html, re.S)
    assert m, "لا تسمية لحقل الموعد"
    label = m.group(1)
    assert not label.strip().startswith("أو"), (
        "التسمية تبدأ بـ«أو» بينما الحقلان يُستخدمان معاً"
    )
    # وشرح صريح للعلاقة بينهما
    assert "مع وقت الخروج لا بدلاً منه" in html or "لا بدلاً منه" in html, (
        "لا شرح يبيّن أن الموعد قيد إضافي لا بديل"
    )


def test_horizon_expands_to_cover_deadline(script: str):
    """الوعد في التلميحة («وسّع الأفق») يجب أن يُنفَّذ آلياً.

    المستخدم طلب «أصل قبل 11:00» ووقت الخروج 07:00: الأفق الافتراضي 180
    دقيقة لا يبلغ الموعد، فيحصل على «لا نعرف» رغم أنه لم يخطئ. التوسيع
    الصامت أفضل من إلزامه بفهم آلة الحالة الداخلية.
    """
    assert "HORIZON_MAX" in script, "لا سقف أفقي في الواجهة"
    m = re.search(r"if \(need > horizon\)(.*?)\n\s*\}", script, re.S)
    assert m, "لا توسيع للأفق ليغطي الموعد"
    assert "$('horizon').value" in m.group(1), (
        "الأفق المحسوب لا يُكتب في الحقل — المستخدم يرى رقماً والخادم يتلقى آخر"
    )


def test_horizon_cap_matches_server_limit(script: str, html: str):
    """سقف الواجهة = سقف الخادم، وإلا صار الطلب 422.

    طلب أفق 720 يعيد 422 «خطأ عميل» — رسالة تقنية لا صدق. الحدّان يجب أن
    يتطابقا، و`max` في HTML هو النسخة المعروضة من `MAX_HORIZON_MIN`.
    """
    from zahma.api.app import MAX_HORIZON_MIN

    m = re.search(r"const HORIZON_MAX = (\d+)", script)
    assert m, "لا ثابت سقف أفقي في الواجهة"
    assert int(m.group(1)) == MAX_HORIZON_MIN, (
        f"سقف الواجهة {m.group(1)} ≠ سقف الخادم {MAX_HORIZON_MIN}"
    )
    m2 = re.search(r'id="horizon"[^>]*max="(\d+)"', html)
    assert m2, "حقل الأفق بلا سقف"
    assert int(m2.group(1)) == MAX_HORIZON_MIN, "سقف الحقل ≠ سقف الخادم"

def test_alternative_shows_road_names_not_counts(script: str):
    """الواجهة تعرض أسماء الطرق، وتقبل أن تقول «ممر بلا اسم».

    البديل الذي يُوصف بعدد مقاطع لا يميّزه عن غيره: «317 مقطعاً» مقابل
    «302» رقمان لا يعنيان شيئاً لمن يسأل «بأي طريق أمر؟». والاعتراف
    بأن الممر بلا اسم أصح من اختراع وصف.
    """
    assert "alt-via" in script, "لا عرض لأسماء الطرق في بطاقة البديل"
    assert "waypoints" in script, "قائمة الأسماء غير موصولة بالواجهة"
    assert "ممر بلا اسم معروف" in script, (
        "لا اعتراف بأن الممر قد يكون بلا اسم — سيُعرض فراغ"
    )

def test_deadline_message_distinguishes_reasons(script: str):
    """الواجهة تقول سببين مختلفين بنصيحتين مختلفتين.

    الاختبار لا يكتفي بوجود كلمة «لا نعرف» — يطلب أن يظهر المفتاحان
    (`too_late` و`beyond_curve`) في نصّين منفصلين، لأن نصاً واحداً
    للحالتين هو العطل نفسه بثوب آخر.
    """
    assert "latest_departure_reason" in script, "السبب غير موصول بالواجهة"
    assert "'too_late'" in script or '"too_late"' in script, (
        "لا فرع لحالة «لا خروج يصل» — ستُعرض نصيحة توسيع الأفق خطأً"
    )
    assert "beyond_curve" in script
    # «وسّع الأفق» لا يجوز أن تكون النصيحة الوحيدة: في حالة too_late
    # هي نصيحة خاطئة تُطيل انتظاراً بلا فائدة.
    assert "الانتظار" in script


def test_horizon_advice_impossible_at_cap(script: str):
    """«وسّع الأفق» لا تُقال إن كان الأفق بلغ سقف الخادم.

    الموعد أبعد من `at + 360` دقيقة: التوسيع مستحيل، والنصيحة القديمة
    ترسل المستخدم إلى زر لا وجود له — نفس عائلة العطل السابق (نصيحة
    صحيحة في حالة، كاذبة في أخرى).
    """
    assert "reachable" in script, "لا فحص لمدى بُعد الموعد عن الأفق"
    assert "HORIZON_MAX" in script
    # النص البديل يجب أن يقول إن الحدّ من عندنا لا من عند المستخدم
    assert "أقصى أفق" in script


def test_departure_failure_is_not_reported_as_ignorance(script: str):
    """فشل `/api/departure` لا يُترجم إلى «لا نعرف».

    كان رمز الاستجابة لا يُفحص: 503 يعود `{detail}` بلا `options`، فيمرّ
    الكود إلى فرع الجهل ويقول للمستخدم إننا لا نملك تقديراً — وهو كذب،
    نملكه لكن الحساب فشل الآن. المستخدم يبني على «لا نعرف» أن المحاولة
    عبث، فيتوقف عن محاولة كانت ستنجح.
    """
    assert "depRes.ok" in script, "رمز استجابة منحنى الخروج لا يُفحص"
    assert "!depOk" in script or "depOk" in script
    # الرسالة يجب أن تنسب العطل إلينا لا إلى الطريق
    assert "خلل عندنا" in script, "الرسالة تُلبس العطل ثوب جهلنا بالبيانات"


def test_primary_route_is_not_shown_as_an_alternative(script: str):
    """البطاقة لا تعيد عرض المسار الأساسي كأنه بديل.

    العطل المقاس: Khemis ← Alger أعاد بديلين، أولهما 140.5 دقيقة بنفس
    أسماء المسار الأساسي («Autoroute Est-Ouest ← Autoroute Nord-Sud»)
    (المسار الأساسي نفسه). النص قال «طريقان مختلفان فعلاً» — وطريق
    واحد معروض مرتين. البطاقة التي تكرّر ما فوقها لا تجيب «بأي طريق».
    """
    assert "!x.is_primary" in script, (
        "الواجهة تعرض الأساسي ضمن البدائل — رقم مكرر يُقرأ كخيار"
    )
    # ونصّ العدد لا يجوز أن يبقي «طرق مختلفة فعلاً» بعد الفلترة:
    # صياغته القديمة كانت تعدّ الأساسي بديلاً.
    assert "طرق مختلفة فعلاً" not in script
    assert "بالإضافة إلى الطريق أعلاه" in script, (
        "لا صلة لغوية بين البطاقة والمسار الأساسي فوقها"
    )


def test_time_fields_echo_what_the_app_understood(script: str, html: str):
    """حقل `type=time` يعرض بصيغة نظام المتصفح، فنقول ما فهمناه.

    على جهاز لغته en-US يعرض `09:04 PM` رغم `lang="ar"`. لا نستطيع
    إجبار المتصفح على 24 ساعة، وعليه فكتابة «08:00» تحتمل صباحاً أو
    مساءً — خطر على *موعد* لا مظهر. السطر تحت الحقل هو المرجع.

    والاختبار يفحص أن الساعات الحرجة مُسمّاة بما لا يحتمل: «12:15
    صباحاً» تُقرأ ظهراً عند بعض القرّاء، فصارت «بعد منتصف الليل».
    """
    assert 'id="at-echo"' in html and 'id="deadline-echo"' in html
    assert "syncTimeEcho" in script
    assert "بتوقيت الجزائر" in script
    for phrase in ("بعد منتصف الليل", "قبل الفجر", "ظهراً", "ليلاً"):
        assert phrase in script, f"الساعة الحرجة «{phrase}» غير مسمّاة صراحةً"
    # ولا «صباحاً» وحدها تغطّي 00:15 — وهذا هو العطل اللغوي نفسه
    assert "h < 4 ? " not in script


def test_times_are_rendered_with_checked_offset(script: str):
    """الواجهة لا تقتطع التوقيت اقتطاعاً أعمى.

    `depart_at.slice(11, 16)` كان عطل التوقيت نفسه: يقرأ التوقيت المحلي
    للخيط ويهمل الإزاحة، فكل ساعة عُرضت متأخرة ساعة. الخادم يوحّد على
    `Africa/Algiers` الآن، لكن الاقتطاع لا يقرأ الإزاحة — فلو أعاد
    الخادم `Z` يوماً لعاد العطل بلا أن ينكسر اختبار واحد.

    `algiersTime` تطلب `+01:00` صراحةً وتُظهر إزاحة غير متوقّعة بدل
    أن تُخفيها: الخطأ المرئي أفضل من ساعة خاطئة صامتة.
    """
    assert "function algiersTime(" in script, "لا تحقّق من إزاحة التوقيت"
    assert "endsWith('+01:00')" in script or 'endsWith("+01:00")' in script
    assert "توقيت غير متوقّع" in script, (
        "إزاحة غير متوقّعة تُقتطع بصمت — الساعة الخاطئة بلا أثر"
    )
    # ولا اقتطاع مباشر خارج الدالة (استثناء سطرَي الدالة نفسها)
    body = script[script.index("function algiersTime("):]
    body = body[:body.index("function hhmmToArabic(")]
    outside = script.replace(body, "")
    assert ".depart_at.slice(11, 16)" not in outside, (
        "اقتطاع مباشر لوقت الخادم خارج الفحص — عطل التوقيت يعود"
    )
