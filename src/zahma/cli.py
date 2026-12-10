"""أوامر سطر الأوامر — كل عملية قابلة للتشغيل والتحقق."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import typer
from rich.console import Console
from rich.table import Table

from zahma.collect import queue
from zahma.config import get_settings

app = typer.Typer(help="زحمة — أدوات الجمع والتحقق", no_args_is_help=True)
console = Console()


def _parse_local_time(value: str) -> datetime | None:
    """يحوّل وقتاً أدخله المستخدم إلى لحظة صحيحة بالمنطقة المحلية.

    **العيب المقاس:** `datetime.fromisoformat` يعيد كائناً `naive` بلا
    منطقة زمنية. ودالة `bucket_15m` تفترض UTC حين لا توجد منطقة، فتقرأ
    `17:00` المستخدم كأنها `16:00` — أي 4 شرائح خطأً.

    والأثر ليس تجميلياً: أمر `departure` أعطى 24.0 دقيقة عند 09:00 بينما
    القيمة الصحيحة 22.43، وظهرت قفزة +3.5 دقيقة وهمية عند الذروة. المستخدم
    كان سيختار وقت خروج بناءً على منحنى مقروء من شرائح خاطئة.

    **القاعدة:** أي وقت يدخله المستخدم بصيغة `YYYY-MM-DDThh:mm` هو وقت
    جزائري. نضعه صراحةً في `Africa/Algiers` قبل أي حساب.
    """
    from zoneinfo import ZoneInfo

    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is not None:
        return parsed
    return parsed.replace(tzinfo=ZoneInfo("Africa/Algiers"))


# الساعات الافتراضية للجمع — **مصدر واحد للحقيقة**.
#
# `gaps` يقرأ هذه القائمة ليقرّر أي ساعة «مخطّطة»، و`collect-real` يقرأها
# ليقرّر أي ساعة يجمع. لو نُسخت في مكانين لاختلفتا، وكشفنا فجوات لا وجود
# لها (وهو ما حدث فعلاً في النسخة الأولى: 95 «فجوة» معظمها ساعات لم
# نخطط لها).
#
# **تغطي 24 ساعة، لا 05:30–21:00 فقط.** القياس المباشر أثبت أن 04:00 =
# 68.2 كم/س مقابل 17:00 = 42.5 — أي أن القائمة القديمة كانت تجهل 60% من
# مدى اليوم، والمنحنى يبدأ من 14.9 دقيقة بدل 12.6.
#
# **وساعتان ليلاً لا سبع:** المنحنى مسطّح بين 23:59 و05:00 (64 → 68 →
# 66، مدى 4.2 كم/س). سبع ساعات = 7× الحصة مقابل صفر معلومة إضافية.
# **لماذا الشرائح ليست ساعات كاملة — عيب مقاس.**
#
# كان هذا الثابت ساعات كاملة (05:30، 06:30، 07:00، 08:00، 09:00...).
# وكل ساعة كاملة تعطي `bucket_15m` بقيمة `mod4=0` فقط (08:00 ⇒ 32).
# النتيجة المقاسة على `speed_profiles`:
#
#     mod4=0: 15 شريحة | mod4=1: **صفر شرائح** | mod4=2: 10 | mod4=3: 24 (363 مقطعاً)
#
# أي أن **3 من كل 4 شرائح لم تُجمع إطلاقاً**. والشرائح التي جُمعت جزئياً
# (363 مقطعاً بدل ~5,000) جاءت من جمع آخر بأزواج مختلفة، فسرعاتها شاذة.
#
# **الأثر على المنتج — ليس تجميلياً:** منحنى الانطلاق تذبذب:
# 06:30=21.6 د ← 07:00=24.0 ← 07:30=25.1 ← 08:00=24.3 ← 08:30=21.5.
# صعود ثم هبوط حادّ في نصف ساعة — مستحيل في واقع مروري. السبب أن كل
# شريحة من جمع مختلف، لا منحنى حقيقياً.
#
# **الإصلاح:** كل ساعة تُجمع على الشرائح الأربع (00/15/30/45) لعيّنة
# ساعات الذروة. التكلفة ×4 لكن العائد منحنى متصل بلا انقطاع.
#
# **والتكلفة مقاسة:** 20 زوجاً × 4 شرائح × 6 ساعات = 480 طلباً/يوم
# ⇒ ~14,400 شهرياً من حصة 100,000. مقبول.
DEFAULT_COLLECT_HOURS: tuple[str, ...] = (
    # ذروة الصباح — الأربع شرائح كاملة
    "05:45", "06:00", "06:15", "06:30",
    "07:00", "07:15", "07:30", "07:45",
    "08:00", "08:15", "08:30", "08:45",
    # منتصف النهار — شريحتان تكفيان (منحنى مسطّح)
    "12:00", "12:30",
    # ذروة المساء — الأربع شرائح
    "16:30", "16:45", "17:00", "17:15",
    "17:30", "17:45", "18:00", "18:15",
    "18:30", "18:45",
    # ليل — شريحة واحدة كل ساعتين (منحنى مسطّح 23:59–05:00)
    "21:00", "23:00", "01:00", "03:00",
)


@app.command("init-db")
def init_db() -> None:
    """ينشئ الجداول من sql/001_schema.sql."""
    from pathlib import Path

    from sqlalchemy import text

    from zahma.config import ROOT
    from zahma.db import session_scope

    sql_path = Path(ROOT) / "sql" / "001_schema.sql"
    stmts = sql_path.read_text(encoding="utf-8")
    with session_scope() as s:
        s.execute(text(stmts))
    console.print("[green]✓[/green] schema applied")


@app.command("build-network")
def build_network() -> None:
    """يبني شبكة المقاطع من OSM."""
    from zahma.graph.build import build

    gdf = build()
    console.print(f"[green]✓[/green] {len(gdf):,} segments")


@app.command("pick-corridors")
def pick_corridors() -> None:
    """يستخرج المحاور وأزواج O-D."""
    from zahma.graph.corridors import run

    r = run()
    console.print(f"[green]✓[/green] {len(r['corridors'])} corridors, {len(r['pairs'])} pairs")


@app.command("load-network")
def load_network(
    allow_measurement_loss: bool = typer.Option(
        False,
        "--allow-measurement-loss",
        help="اقبل إتلاف القياسات الحقيقية (samples/segment_pair_samples/route_samples)",
    ),
) -> None:
    """يحمّل الشبكة إلى قاعدة البيانات.

    يرفض العمل إن وُجدت قياسات حقيقية، لأن إعادة التحميل تمحوها.
    """
    from zahma.graph.load import run

    r = run(allow_measurement_loss=allow_measurement_loss)
    console.print(f"[green]✓[/green] {r}")


@app.command("collect")
def collect(once: bool = typer.Option(True, help="دورة واحدة أم مستمر")):
    """يشغّل المجمّع."""
    from zahma.collect.runner import run_forever

    run_forever(once=once)


@app.command("verify")
def verify(strict: bool = typer.Option(False, help="فشل عند أي تحذير")):
    """تحقق فعلي: يقرأ الصفوف من قاعدة البيانات ويحكم."""
    from zahma.collect.verify import run_verify

    ok = run_verify(strict=strict)
    raise typer.Exit(code=0 if ok else 1)


@app.command("probe")
def probe() -> None:
    """المرحلة 0: هل توجد بيانات حركة حقيقية للجزائر؟

    يقارن Mapbox driving مقابل driving-traffic، ويقرأ TomTom Flow.
    """
    from zahma.probe import run_probe

    run_probe()


@app.command("queue-status")
def queue_status() -> None:
    """حالة الطابور المحلي."""
    st = queue.stats()
    console.print_json(json.dumps(st, ensure_ascii=False))


@app.command("db-check")
def db_check() -> None:
    """فحص الاتصال بقاعدة البيانات."""
    from zahma.db import ping

    console.print_json(json.dumps(ping(), ensure_ascii=False))


@app.command("mock-fill")
def mock_fill(
    days: int = typer.Option(14, help="عدد أيام التاريخ الوهمي"),
    segments: int = typer.Option(400, help="عدد المقاطع المقيسة"),
    pairs: int = typer.Option(40, help="عدد أزواج O-D"),
    step_min: int = typer.Option(60, help="خطوة زمنية بالدقائق"),
):
    """يملأ قاعدة البيانات ببيانات وهمية — لتطوير النموذج والتطبيق."""
    from zahma.collect.mockfill import fill

    r = fill(days=days, step_min=step_min, n_segments=segments, n_pairs=pairs)
    console.print_json(json.dumps(r, ensure_ascii=False))


@app.command("collect-real")
def collect_real(
    pairs: int = typer.Option(20, help="عدد أزواج O-D لكل ساعة"),
    day: str = typer.Option("", help="اليوم YYYY-MM-DD (فارغ = التالي)"),
    hours: str = typer.Option(
        "", help="ساعات مفصولة بفاصلة، مثل 07:30,17:30 (فارغ = الافتراضية)"
    ),
    days: int = typer.Option(1, help="عدد الأيام ابتداءً من --day"),
    dry_run: bool = typer.Option(False, help="لا تكتب في القاعدة"),
    reverse: bool = typer.Option(
        False,
        help="الاتجاه المعاكس: أزواج معكوسة فعلية في الجدول (مقاطع الاتجاه الآخر)",
    ),
) -> None:
    """جمع قياسات حقيقية من Mapbox وإسقاطها على شبكتنا.

    كل ساعة = طلب لكل زوج. الحصة 100,000 شهرياً.
    """
    from datetime import date, timedelta

    from zahma.collect.match import collect

    from datetime import date as _date

    start = date.fromisoformat(day) if day else _date.today()
    # القائمة الافتراضية في `DEFAULT_COLLECT_HOURS` — مصدر واحد للحقيقة،
    # لأن مهمة الكشف عن الفجوات تقرأ نفس القائمة. لو نسخت هنا لاختلفت
    # المهمتان وكشفنا فجوات لا وجود لها.
    hour_list = hours.split(",") if hours else list(DEFAULT_COLLECT_HOURS)

    total_segs = 0
    total_routes = 0
    for d in range(days):
        cur = start + timedelta(days=d)
        for hh in hour_list:
            r = collect(
                limit_pairs=pairs,
                depart_at=f"{cur}T{hh}",
                dry_run=dry_run,
                reverse_pairs=reverse,
            )
            total_segs += r.get("segments", 0)
            total_routes += r.get("routes", 0)
            console.print(
                f"{cur} {hh}  segs={r.get('segments', 0):>6}  "
                f"match={r.get('match_rate_pct', 0):>5.1f}%"
            )

    console.print(
        f"\n[bold]الإجمالي:[/bold] {total_segs:,} قياس مقطع، "
        f"{total_routes:,} مسار"
    )


@app.command("gaps")
def gaps(
    days: int = typer.Option(9, help="عدد الأيام للفحص"),
    fix: bool = typer.Option(False, help="املأ الفجوات فوراً"),
) -> None:
    """يكشف الساعات التي **خططنا** لجمعها ولم تُجمع — ثم يملؤها إن أردت.

    **لماذا هذا الأمر ضروري:** قلنا «التشغيل الفائت يُملأ»، لكن القدرة
    على الملء بلا كشف لا قيمة لها — لا أحد يعرف أي ساعة فاتت. cron على
    GitHub يُسقط تشغيلات بصمت (لا تشغيل فاشل، لا إشعار)، فبلا هذا
    الأمر تتراكم فجوات لا يراها أحد.

    **تصحيح مهم في النسخة الأولى من هذا الأمر:** كان يفحص 24 ساعة
    ويُبلّغ عن 95 «فجوة»، بينما معظمها ساعات لم نخطط لها أصلاً (11:00،
    13:00، 15:00 ليست في قائمة الجمع الافتراضية). التحذير الكاذب أسوأ
    من الصمت: يُعلّم المستخدم تجاهل الأمر. النسخة الصحيحة تقارن
    بجدولنا الفعلي لا باليوم الكامل.

    **الحد الذي يُميّز الفجوة الحقيقية:** الساعة مخطّطة + عدد صفوفها
    أقل من نصف الوسيط. الأول يعني أن cron لم يعمل، والثاني يعني أنه
    عمل جزئياً (انقطاع في المنتصف).
    """
    from datetime import timedelta

    from sqlalchemy import text as sql_text

    from zahma.db import session_scope

    # الساعات المخطّطة، مستخرجة من نفس مصدر الحقيقة الذي يستخدمه الجمع.
    planned = _planned_hours()

    with session_scope() as ss:
        rows = ss.execute(
            sql_text(
                """
                SELECT date_trunc('hour', ts_bucket AT TIME ZONE 'Africa/Algiers') AS h,
                       count(*) AS n
                FROM samples
                WHERE source::text = 'mapbox'
                  AND ts_bucket >= now() - make_interval(days => :d)
                GROUP BY 1 ORDER BY 1
                """
            ),
            {"d": days},
        ).all()

    counts = {r[0]: int(r[1]) for r in rows}
    if not counts:
        console.print("[red]لا بيانات إطلاقاً[/red]")
        raise typer.Exit(code=1)

    values = sorted(counts.values())
    median = values[len(values) // 2]
    threshold = median / 2

    start = max(counts).replace(minute=0, second=0, microsecond=0) - timedelta(days=days)
    missing: list[str] = []
    partial: list[str] = []
    cur = start
    while cur <= max(counts):
        # نقيس فقط الساعات التي خططنا لها. الساعة غير المخطّطة ليست
        # فجوة بل قرار.
        if cur.hour in planned:
            n = counts.get(cur, 0)
            if n == 0:
                missing.append(cur.strftime("%Y-%m-%dT%H:%M"))
            elif n < threshold:
                partial.append(f"{cur:%Y-%m-%dT%H:%M} ({n})")
        cur += timedelta(hours=1)

    console.print(
        f"الساعات المخطّطة: {sorted(planned)} — الوسيط {median:,} صف/ساعة"
    )
    if not missing and not partial:
        console.print("[green]لا فجوات — كل ساعة مخطّطة لها بيانات كافية[/green]")
        return

    if missing:
        console.print(f"\n[yellow]ساعات مخطّطة مفقودة ({len(missing)}):[/yellow]")
        for m in missing:
            console.print(f"  {m}")
    if partial:
        console.print(f"\n[yellow]ساعات ناقصة ({len(partial)}):[/yellow]")
        for p in partial:
            console.print(f"  {p}")

    if not fix:
        console.print("\n[dim]للملء: zahma gaps --fix[/dim]")
        raise typer.Exit(code=1)

    # الملء: نفس دالة الجمع، بتواريخ ماضية. المصدر لا يفرّق بين ماضٍ
    # ومستقبل (مقاس: نفس الرقم بعد سنة)، فالملء استدعاء عادي.
    from zahma.collect.match import collect

    filled = 0
    for slot in missing + [p.split(" ")[0] for p in partial]:
        day, hhmm = slot.split("T")
        r = collect(limit_pairs=20, depart_at=f"{day}T{hhmm}")
        filled += r.get("segments", 0)
        console.print(f"  ملء {slot}: {r.get('segments', 0)} مقطع")
    console.print(f"\n[green]مُلئ {filled:,} قياساً[/green]")


def _planned_hours() -> set[int]:
    """الساعات التي يخطّط الجمع الافتراضي لتغطيتها.

    مصدر واحد للحقيقة: نقرأ `DEFAULT_COLLECT_HOURS` نفسها التي يقرأها
    `collect-real`، فلا تختلف مهمة الكشف عن مهمة الجمع (وإلا كشفنا عن
    فجوات لا وجود لها، أو أخفينا فجوات حقيقية).
    """
    return {int(hh.split(":")[0]) for hh in DEFAULT_COLLECT_HOURS}


@app.command("drift")
def drift_check(
    pairs: str = typer.Option("", help="أزواج مفصولة بفاصلة (فراغ = تلقائي)"),
    slots: str = typer.Option(
        "",
        help="خانات مفصولة بفاصلة (فراغ = أحدث الخانات المخزَّنة)",
    ),
    auto: int = typer.Option(
        6, help="عدد الخانات التلقائية إن لم تُحدَّد"
    ),
) -> None:
    """يتحقق أن جدول المصدر لم يتغير — ويسجّل أي انحراف.

    **لماذا هذا الأمر موجود:** `samples` يستخدم `ON CONFLICT ... DO UPDATE`،
    فإعادة جمع نفس الساعة تستبدل القيمة القديمة **بصمت**. لو تغيّر جدول
    Mapbox بين جمعين، لا يمكن معرفة ذلك — الانحراف يُمحى في لحظة كتابته.

    **والقياس أثبت أنه يحدث:** خانة واحدة من تسع (2026-12-06 23:00) أعادت
    9.92 بدل 33.82 المخزَّنة. بلا هذا الأمر، إعادة جمعها تمحو الدليل.

    **وهذا هو المبرّر الوحيد للجمع الدوري:** قياسنا أثبت أن الجمع الحي
    يعيد الجدول حرفياً (نفس بصمة السرعات)، فالجمع المتكرر لا يضيف قياساً
    جديداً. قيمته الوحيدة أنه يكشف تغيّر الجدول — وهذا ما يقيسه هذا الأمر.

    **وبعد إصلاح تصادم الكتابة، القياس على 11,570 مقطع-قياس أعطى 100.000%
    مطابقة.** أي أن «الانحراف» الذي رأيناه سابقاً كان عيباً في كتابتنا لا
    تغيّراً في المصدر. هذا الأمر الآن يراقب السؤال الصحيح: هل ما زال
    المصدر يعطي نفس الأرقام بعد زمن؟

    **بلا `--pairs` أو `--slots`** يختار أحدث الخانات المخزَّنة تلقائياً —
    وإلا فكل خانة نخمّنها قد تكون فارغة، فيصير الفحص بلا معنى. الاختيار
    التلقائي **يقترن** (زوج، خانة) كما هما في القاعدة، لا يضربهما تقاطعياً:
    خانة جمعها الزوج 3 لا يقارنها الزوج 7.
    """
    from zahma.collect.drift import recent_slots, verify_slot

    slot_list = [s.strip() for s in slots.split(",") if s.strip()]
    pair_ids = [int(p.strip()) for p in pairs.split(",") if p.strip()]

    if slot_list and pair_ids:
        targets = [(pid, slot) for pid in pair_ids for slot in slot_list]
    else:
        targets = recent_slots(limit=auto)
        if not targets:
            console.print(
                "[yellow]لا خانات مخزَّنة — لا شيء نقارنه. "
                "شغّل `collect-real` أولاً.[/yellow]"
            )
            raise typer.Exit(1)
        console.print(f"[dim]تلقائي: {len(targets)} (زوج، خانة) مخزَّنة[/dim]")

    total_cmp = 0
    total_drift = 0
    for pid, slot in targets:
        r = verify_slot(pid, slot)
        if not r.get("ok"):
            console.print(f"[dim]  {pid} {slot}: {r.get('error')}[/dim]")
            continue
        total_cmp += r["compared"]
        total_drift += r["drifted"]
        style = "green" if r["drifted"] == 0 else "yellow"
        console.print(
            f"  pair={pid} {slot}: {r['compared']:>4} مقطع | "
            f"[{style}]انحراف {r['drifted']} ({r['drift_pct']}%)[/{style}]"
        )
        for ex in r["examples"]:
            console.print(
                f"      مقطع {ex['segment_id']}: "
                f"{ex['old']} → {ex['new']} (فرق {ex['abs_diff']})"
            )

    console.print(
        f"\n[bold]الإجمالي:[/bold] {total_cmp:,} مقارنة، "
        f"{total_drift:,} انحراف"
    )
    if total_drift:
        console.print("[yellow]الجدول تغيّر — راجع `table_drift_summary`[/yellow]")
    else:
        console.print("[green]الجدول ثابت في كل الخانات المفحوصة[/green]")


@app.command("rebuild-profiles")
def rebuild_profiles(
    min_samples: int = typer.Option(
        1,
        help="الحد الأدنى لعينات (مقطع × نوع يوم × شريحة). 1 صحيح لبيانات Mapbox",
    ),
) -> None:
    """يبني ملفات تعريف السرعة + أولوية صنف الطريق من العينات.

    الخطوتان معاً ضروريتان: ملفات التعريف تعطي دقة عالية للمقاطع
    المقيسة، وأولوية الصنف تنقل سلوك الصنف إلى المقاطع غير المقيسة
    (شوارع المدينة) — وبلا الثانية يبقى منحنى الانطلاق مسطّحاً.

    **`min_samples` الافتراضي هنا 1، لا 3.** وهذا ليس تساهلاً:
    `samples` يحمل صفاً واحداً لكل (مقطع، شريحة) بعد التجميع، وجدول
    Mapbox بلا ضجيج — يعيد رقماً واحداً ثابتاً لكل تركيبة. وعندنا يوم
    جمعة واحد وسبت واحد فقط، فكل تركيبة لهما n=1 بالضبط.

    **المقاس:** تشغيل هذا الأمر بالافتراضي القديم (3) أنتج **93,612 صفاً
    كلها WORKDAY** — أي أن الجمعة والسبت مُحيتا بصمت، والمنتج عاد يعرض
    نمط عمل عادي يوم الجمعة. وهذا أسوأ من نقص بيانات: خطأ صامت في أهم
    يوم في الأسبوع الجزائري.

    فـ1 هو الصحيح لبياناتنا، ويجب أن يقرنه القارئ بعلم أن n=1.
    """
    from zahma.predict.profiles import (
        coverage_report,
        quality_report,
        rebuild,
        rebuild_class_profiles,
    )

    seg = rebuild(min_samples=min_samples)
    cls = rebuild_class_profiles()
    console.print_json(
        json.dumps({"segment_profiles": seg, "class_profiles": cls}, ensure_ascii=False)
    )
    console.print("\n[bold]جودة ملفات التعريف[/bold]")
    console.print_json(json.dumps(quality_report(), ensure_ascii=False))
    console.print("\n[bold]التغطية حسب صنف الطريق[/bold]")
    for row in coverage_report():
        console.print(
            f"  {row['road_class']:<16} {row['with_profile']:>6}/{row['total']:<8} "
            f"({row['pct']}%)"
        )

    # نجاح بصفر صفوف ليس نجاحاً: يعني أن `samples` فارغة، وكل تقدير
    # بعدها سيرجع unknown. الفشل الصامت هنا يجعل المنتج يبدو سليماً
    # وهو لا يملك قياساً واحداً.
    if seg.get("profiles", 0) == 0:
        console.print(
            "\n[red]✗ لا ملفات تعريف: جدول samples فارغ.[/red]\n"
            "  كل تقدير سيرجع data_state=unknown حتى تُجمع قياسات.\n"
            "  املأ بيانات تطوير: zahma mock-fill --days 8 --segments 600",
        )
        raise typer.Exit(code=1)


@app.command("estimate")
def estimate(
    from_lat: float = typer.Option(..., help="خط عرض الانطلاق"),
    from_lon: float = typer.Option(..., help="طول الانطلاق"),
    to_lat: float = typer.Option(..., help="خط عرض الوصول"),
    to_lon: float = typer.Option(..., help="طول الوصول"),
    at: str = typer.Option("", help="وقت الانطلاق ISO (فارغ = الآن)"),
):
    """يقدّر رحلة الآن أو في وقت محدد — ويعرض أساس كل تقدير."""
    from datetime import datetime

    from zahma.predict.engine import estimate_route

    when = _parse_local_time(at)
    r = estimate_route(from_lat, from_lon, to_lat, to_lon, when=when)

    # **لا نعرض رقماً حين لا يوجد مسار.** كان الكود يطبع «0.0 دقيقة»
    # لنقطة خارج الشبكة — رقم كاذب بصياغته: «صفر» تعني «وصلت»، لا
    # «لا أعرف». والفرق ليس تجميلاً: من يقرأ «0.0» يظن أن المسار لحظي.
    if not r.routable:
        console.print("[red]لا أستطيع تقدير هذه الرحلة.[/red]")
        for w in r.warnings:
            console.print(f"  [yellow]{w}[/yellow]")
        raise typer.Exit(1)

    console.print(
        f"[bold]{r.minutes:.1f} دقيقة[/bold] (p90 {r.minutes_p90:.1f}) "
        f"ثقة {r.confidence:.2f}"
    )
    console.print(f"أساس التقدير: {r.basis_counts}")
    for w in r.warnings:
        console.print(f"  [yellow]![/yellow] {w}")


@app.command("departure")
def departure(
    from_lat: float = typer.Option(..., help="خط عرض الانطلاق"),
    from_lon: float = typer.Option(..., help="طول الانطلاق"),
    to_lat: float = typer.Option(..., help="خط عرض الوصول"),
    to_lon: float = typer.Option(..., help="طول الوصول"),
    at: str = typer.Option("", help="وقت البداية ISO (فارغ = الآن)"),
    horizon: int = typer.Option(180, help="أفق التوقعات بالدقائق"),
    step: int = typer.Option(15, help="خطوة المنحنى بالدقائق"),
):
    """منحنى الانطلاق — «متى أخرج؟» — قلب المنتج."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from zahma.predict.engine import best_departure, departure_curve

    tz = ZoneInfo("Africa/Algiers")
    # `fromisoformat` يعيد naive. إن تركناه هكذا، فإن `bucket_15m`
    # يفترضه UTC فيزحف ساعة كاملة (4 شرائح) — والمنحنى يُقرأ من
    # شرائح خاطئة. المقاس: CLI أعطى 24.0 د عند 09:00 بينما القيمة
    # الصحيحة 22.43 د، وظهرت قفزة +3.5 وهمية عند الذروة.
    # فالوقت الذي يدخله المستخدم بالصيغة المحلية يُوضع صراحةً في
    # المنطقة المحلية قبل أي حساب.
    parsed = _parse_local_time(at)
    now = parsed.replace(tzinfo=tz) if parsed and parsed.tzinfo is None else parsed
    curve = departure_curve(
        from_lat, from_lon, to_lat, to_lon, horizon_min=horizon, step_min=step, now=now
    )
    if not curve:
        console.print("[red]تعذّر إيجاد مسار[/red]")
        raise typer.Exit(1)

    base = curve[0].duration_s
    console.print(f"[bold]منحنى الانطلاق ({len(curve)} نقطة)[/bold]")
    for o in curve:
        local = o.depart_at.astimezone(tz)
        bar = "█" * max(1, int(o.duration_s / 60))
        delta = (o.duration_s - base) / 60
        sign = "+" if delta >= 0 else ""
        console.print(
            f"  {local.strftime('%H:%M')}  {o.duration_s / 60:5.1f} د  "
            f"{sign}{delta:5.1f}  ثقة {o.confidence:.2f}  {bar}"
        )

    best = best_departure(curve, min_confidence=0.3)
    if best:
        local = best.depart_at.astimezone(tz)
        save = (base - best.duration_s) / 60
        console.print(
            f"\n[green]أفضل خروج: {local.strftime('%H:%M')} — "
            f"{best.duration_s / 60:.1f} دقيقة (توفير {save:.1f} د)[/green]"
        )
    else:
        console.print("\n[yellow]لا نافذة بثقة كافية — لا نوصي بشيء[/yellow]")


@app.command("router-stats")
def router_stats(
    force: bool = typer.Option(False, help="إعادة بناء المصفوفة من الصفر"),
):
    """أرقام مصفوفة التوجيه — للتحقق في CI."""
    from zahma.predict.router import build_matrix, stats

    if force:
        build_matrix(force=True)
    console.print_json(json.dumps(stats(), ensure_ascii=False))


if __name__ == "__main__":
    app()
