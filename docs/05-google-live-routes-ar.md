# 05 — كل سيناريوهات الحصول على بث حي من Google (بحث 2026-11-30)

**السؤال:** «ابحث في كل سيناريو ممكن للحصول على بث من Google Maps.»
**النتيجة:** يوجد مخرج حقيقي واحد جديد — **شروط EEA**. لكن عليه أربعة شروط،
واحد منها قد لا يتوفر لنا. الباقي مغلق أو محظور.

النصوص الخام محفوظة في `evidence/google_eea/` (rules، FAQ، SST، pricing،
safety، prohibited territories).

---

## الجدول الكامل

| # | السيناريو | الحكم | الدليل |
|---|---|---|---|
| 1 | Maps JavaScript API + Traffic Layer | **مغلق** | طبقة المرور مرتبطة بـGoogle map؛ خريطتنا OSM. EEA SST: لا عرض محتوى Directions/Routes «With any Map». |
| 2 | Directions API `duration_in_traffic` | **ممكن مشروط** | EEA SST §4: يمنع *summaries/addresses/steps* مع أي خريطة — **لا يذكر الرقم الزمني صراحةً**. |
| 3 | Distance Matrix API | **ممكن مشروط** | EEA SST §5: يمنع *addresses/steps* فقط. رقم الزمن غير مذكور. |
| 4 | Roads API snapToRoads | **لا يفيد** | يعطي هندسة/حدّ سرعة، لا زمن حي. EEA §18 يمنع حدود السرعة مع أي خريطة. |
| 5 | Navigation SDK | **مغلق** | $25/1000 بعد 1000؛ يفرض خريطة Google وملاحة، لا يناسب قرار ما قبل الرحلة. |
| 6 | Maps Static API + طبقة مرور | **مغلق** | صورة Google = محتوى Google؛ لا يركّب على خريطتنا. |
| 7 | Aerial/Street View metadata | **لا يفيد** | لا زمن مرور. |
| 8 | Google Maps iframe / embed | **مغلق** | لا بيانات قابلة للاستهلاك، ولا حق اشتقاق. |
| 9 | Free credits ($300 + 10K/5K) | **مؤقت فقط** | 5K مجانية لـPro ثم $10/1000. لا يحل مشكلة الحق. |
| 10 | Partner / OEM / reseller | **غير متاح** | يتطلب شركة مسجّلة واتفاقية تفاوضية. لا تملك شركة بعد. |
| 11 | Google Maps for Work / Workspace | **لا يفيد** | Workspace billing منفصل، لا يمنح حقوق Maps API. |
| 12 | **EEA ToS** | **المخرج الوحيد** | 8 يوليو 2025: حُذفت `(d) No Re-Creating` و`(e) No Use With Non-Google Maps` و`(f) Embedded`. |
| 13 | Screenshot + OCR من خريطة Google | **مغلق** | EEA ToS §3.3.2(a) No Scraping + (c) No Creating Content. |
| 14 | تطبيق Google Maps نفسه | **لا يفيد** | لا واجهة بيانات. |
| 15 | BigQuery public datasets | **لا يفيد** | لا بيانات مرور حي للجزائر. |
| 16 | Directions URL link | **لا يفيد** | رابط للمستخدم، لا بيانات لنا. |
| 17 | Geolocation API | **لا يفيد** | موقع جهاز، لا مرور. |
| 18 | Mobility Reports | **لا يفيد** | طوابق/تجمّعات أسبوعية قديمة، لا حيّ، توقف 2022. |
| 19 | «internal use only» | **لا يفيد** | ما زال محكوماً بـ(d/e) خارج EEA. |
| 20 | موزّع معتمد | **مؤجل** | نفس عائق الشركة المسجّلة. |

---

## المخرج: شروط EEA بالتفصيل

### ما الذي تغيّر فعلاً (نص Google)

> «This version removes three provisions from the Restrictions Against
> Misusing the Services: 1. No Re-Creating Google Products or Features
> 2. No Use with Non-Google Maps 3. No Use in Embedded Vehicle Systems»

و:

> «EEA customers may … use Google Maps Platform Services … for real-time
> navigation with a third-party map, as long as that real-time navigation
> usage complies with Google's safety requirements.»

هذا **يلغي بالضبط البندين اللذين منعانا** (3.2.3d و3.2.3e). لم يبقَ مانع عام
من «منتج مشابه» ولا من «خريطة غير Google».

### الشروط الأربعة

1. **عنوان فوترة داخل EEA.** النص الحرفي: «If Customer's billing account
   address is in the European Economic Area, these EEA TOS will govern».
   **الاستضافة الأوروبية ليست كافية.** العنوان في حساب الفوترة هو المعيار.
   أنت في الجزائر ولا شركة مسجّلة ⇒ هذا هو العائق الحقيقي.
   لا أزعم أنه مستحيل — أزعم أنه يحتاج عنوان فوترة EEA **حقيقي وقانوني**
   (شركة/كيان/عنوان موثّق)، ولا يجوز تزويره.

2. **قيد «With any Map» ما زال قائماً في خدمات Routes.** EEA SST §§4/5/20:
   - Directions: لا `summaries, addresses, steps` مع أي خريطة.
   - Distance Matrix: لا `addresses, steps` مع أي خريطة.
   - Routes: لا `description or steps` مع أي خريطة.
   **الرقم الزمني (`duration`) ليس في القائمة.** أي نستطيع أخذ رقم الزمن
   وعرضه في واجهة قرار بلا خريطة google، لكن **لا نعرض المسار ولا الخطوات**
   فوق خريطتنا. هذا يطابق تصميم زحمة: نحن نعرض «كم دقيقة» لا خطوط مسار.

3. **No Creating Content From Google Maps Content (§3.3.2c) ما زال سارياً.**
   هذا أخطر بند لم نحسمه: قرار «اخرج الآن / خذ الطريق A» هو **محتوى مشتق**
   من رقم Google. النص يمنع «create content based on Google Maps Content»
   بأمثلة (تتبع طرق، نماذج تضاريس، تدريب ML). الأمثلة لا تحصر، وتفسيرها
   علينا غير محسوم. **لا أستطيع أن أقول إنه مسموح.** يحتاج رأياً قانونياً
   أو سؤالاً كتابياً لـGoogle — وهو ما لم نفعله بعد.

4. **Caching مقيّد جداً.** EEA SST §§4.2/5.2/20.2: يُسمح بتخزين `lat/lng`
   30 يوماً فقط. **لا يُسمح بتخزين `duration`.** أي لا بناء «تاريخ» من
   بيانات Google. يلزم استدعاء حيّ عند كل قرار.

### متطلبات السلامة (إن دخلنا ملاحة لحظية)

`eea-safety-requirements` تفرض:
- §2.2: لا تقديم بيانات قديمة على أنها حيّة — يطابق مبدأ زحمة تماماً.
- §3.2: إن عرضنا polyline من Google على خريطتنا، الانحراف ≤10 م وتحديث
  كل 15 ثانية أثناء الملاحة. **حلّنا: لا نعرض polyline من Google أصلاً.**
  نستخدم هندستنا، ونأخذ الرقم فقط ⇒ نتجنّب §3.2 بالكامل.

### الجزائر ليست محظورة

قائمة Prohibited Territories: China, Crimea, Cuba, Donetsk, Iran, Luhansk,
North Korea, Syria, Vietnam. **الجزائر غير مدرجة.** لا عائق جغرافي.

### السعر (2026)

| SKU | مجاني | ثم |
|---|---|---|
| Compute Routes Essentials | 10,000 | $5/1000 |
| **Compute Routes Pro** (`TRAFFIC_AWARE`) | **5,000** | **$10/1000** |
| Compute Route Matrix Pro | 5,000 elements | $10/1000 element |

محور A1: 20 طريقاً × عدة أوقات ≈ 200 استدعاء/يوم = 6,000/شهر ⇒
**~$10/شهر بعد المجاني**. رخص جداً. لكن السعر ليس المشكلة — الحق هو المشكلة.

---

## الحكم النهائي

| سؤالك | الجواب |
|---|---|
| هل يوجد مخرج عند Google؟ | **نعم، واحد: EEA ToS** — أزال (d) و(e). |
| هل ينفعنا اليوم؟ | **لا — بعد.** يشترط عنوان فوترة EEA حقيقي. |
| هل نستطيع قياس دقته؟ | **نعم** لو فتحنا المفتاح: نطلب Routes Pro مرتين بفاصل 10 د ونقارن بنموذجنا وبلاطات Mapbox. |
| هل نستطيع بناء المنتج عليه؟ | **غير محسوم** بسبب §3.3.2c (No Creating Content). |
| هل يستحق المحاولة؟ | **نعم** — $300 رصيد تجريبي + 5,000 مجانية يسمحان باختبار ٣٠ يوماً قبل أي قرار. |

## الترتيب الصحيح الآن

1. لا نفتح مفتاح Google بعنوان جزائري — سيدخل تحت الشروط القديمة ويُغلق الملف.
2. نسأل Google كتابةً (نفس نموذج contact) ثلاثة أسئلة:
   - هل يحق لعميل بعنوان فوترة EEA استخدام `duration` من Routes Pro
     في قرار توجيهي على خريطة OSM، دون عرض steps؟
   - هل «قرار الخروج» المشتق من الرقم يخالف §3.3.2c؟
   - ما إثبات عنوان الفوترة المقبول لعميل غير مقيم في EEA؟
3. جوابهم يحدد: إمّا نبني طبقة Google حيّة، أو نعود لقياسات المستخدمين على A1.
4. بالتوازي: لا ننتظرهم — نكمل ANPDP وبناء الشبكة على A1.

## أخطاء سابقة صُحّحت في هذا البحث

- كنتُ أكتب «Google محظور تماماً». الصحيح: محظور **خارج EEA**؛ داخل EEA
  البندان سقطا.
- كنتُ أفترض «استضافة EU تكفي». الصحيح: **عنوان الفوترة** هو المعيار.
- كنتُ أفترض «لا يمكن قياس Google». الصحيح: يمكن، لكن今天 لا نملك حقاً.
