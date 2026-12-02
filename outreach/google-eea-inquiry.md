# رسالة إلى Google Maps Platform — استفسار تعاقدي قبل فتح مفتاح

**الغرض:** حسم السؤال الذي لم تجب عليه الوثائق: هل يجوز استخدام رقم
`duration` من Routes Pro في قرار توجيهي على خريطة OSM؟
**القناة:** https://cloud.google.com/contact (Sales) أو Google Maps Platform Support
**الحالة:** أُرسلت 2026-12-01 — انظر قسم «سجل الإرسال» آخر الملف.

---

## النسخة الإنجليزية (للإرسال)

**Subject:** Pre-sales clarification — EEA Terms, Routes Pro `duration`, and third-party map

Hello Google Maps Platform Team,

I am developing **Zahma**, a pre-launch traffic-decision app for Algeria. It
answers one question: *"when should I leave, and which road should I take?"*
The user interface is Arabic-first. My own map is generated from OpenStreetMap
with PostGIS; I do not render a Google basemap.

I have read the EEA Terms of Service and EEA Service Specific Terms carefully.
I understand that, for customers whose billing account address is in the EEA,
the provisions "No Re-Creating Google Products or Features",
"No Use with Non-Google Maps", and "No Use in Embedded Vehicle Systems" were
removed effective 8 July 2025.

Before I create any billing account or enable any API, I need three points
clarified in writing. I do not want to build on an assumption and then discover
a breach after launch.

1. **The `duration` field on a non-Google map.** EEA Service Specific Terms
   §4.1 (Directions), §5.1 (Distance Matrix), and §20.1 (Routes) prohibit
   *summaries, addresses, steps*, or *description* "With any Map". They do not
   mention the numeric `duration` / `durationInTraffic` value. May I request
   `TRAFFIC_AWARE` routing from the Routes API and display **only the numeric
   travel time** (e.g. "31 min") alongside my own non-Google map, without
   displaying any Google-provided polyline, summary, address, or step?

2. **Derived decision under §3.3.2(c).** EEA ToS §3.3.2(c) prohibits creating
   content based on Google Maps Content. If I compare two live `duration`
   values for two candidate routes and then show the user a decision —
   "leave now, take the A1" — is that a prohibited "creation of content from
   Google Maps Content"? I am not reselling the data, displaying it on a map,
   or retraining a model on it. I am asking whether a derived recommendation
   is permitted. This is the decisive question for my product.

3. **EEA billing eligibility for a non-resident.** What evidence do you accept
   for a billing account address in the EEA when the applicant is not an EEA
   resident and has no registered company there? Can an EEA-established
   authorised reseller place the order so that the EEA Terms apply, while I
   remain the Customer using the Services? If not, I will not attempt to
   create a billing account with an address I cannot legitimately substantiate.

To be straightforward about my situation, since it affects what you can quote me:
I am an individual developer, pre-launch, self-funded, with no registered
company in Algeria or elsewhere yet. If an answer to these questions requires a
registered entity or an annual commitment, please say so plainly — that is
useful information, not a problem. I would rather know now than after building.

I am happy to sign an NDA and share architecture details. I do not have a
Google Cloud billing account yet precisely because I want this answered first.
A short written answer to the three points above would let me decide whether to
proceed with a 30-day measurement trial (5,000 free Pro calls plus the $300
new-customer credit) or to build the live layer from my own users instead.

Thank you for your time.

Kind regards,
Toufik Benali
dbdz200@gmail.com
Zahma — traffic decisions for Algeria

---

## النسخة العربية (للمراجعة فقط — لا تُرسل)

**الموضوع:** استفسار قبل البيع — شروط EEA، رقم duration من Routes Pro، والخريطة غير Google

مرحباً فريق Google Maps Platform،

أبني **زحمة**، تطبيق قرار مروري قبل الإطلاق للجزائر، يجيب سؤالاً واحداً:
«متى أخرج، وبأي طريق؟». الواجهة عربية أولاً. خريطتي من OpenStreetMap
بـPostGIS، ولا أعرض خريطة Google أساسية.

قرأت شروط EEA بعناية. أفهم أنه بالنسبة لعميل عنوان فوترته داخل EEA،
حُذفت البنود الثلاثة اعتباراً من 8 يوليو 2025: إعادة إنتاج منتجات Google،
الاستخدام مع خريطة غير Google، والاستخدام في المركبات.

قبل أن أنشئ أي حساب فوترة أو أفعّل أي API، أحتاج ثلاث نقاط جواباً كتابياً:

1. **حقل `duration` على خريطة غير Google.** البنود §4.1 و§5.1 و§20.1
   تمنع `summaries/addresses/steps/description` مع أي خريطة، **ولا تذكر**
   قيمة الزمن الرقمية `duration`. هل يجوز أن أطلب `TRAFFIC_AWARE` من
   Routes API وأعرض **الرقم فقط** («31 دقيقة») بجانب خريطتي، دون عرض
   polyline أو ملخص أو عنوان أو خطوة من Google؟

2. **القرار المشتق بموجب §3.3.2(c).** البند يمنع إنشاء محتوى مبني على محتوى
   Google. إذا قارنت رقمي `duration` حيّين لطريقين ثم قلت للمستخدم «اخرج
   الآن، خذ A1» — هل هذا «إنشاء محتوى» ممنوع؟ لا أعيد بيع البيانات ولا
   أعرضها على خريطة ولا أدرّب نموذجاً عليها. هذا هو السؤال الحاسم.

3. **أهلية الفوترة في EEA لغير المقيم.** ما الإثبات الذي تقبلونه لعنوان
   فوترة داخل EEA إذا كان مقدم الطلب غير مقيم ولا شركة مسجلة هناك؟ وهل
   يستطيع موزّع معتمد في EEA تقديم الطلب فتسري شروط EEA وأنا أظل
   العميل المستفيد من الخدمة؟ إن لم يكن ذلك ممكناً، فلن أحاول بعنوان
   لا أستطيع إثباته قانونياً.

مستعد لتوقيع اتفاقية سرية. لا أملك حساب فوترة Google Cloud **لهذا السبب
بالضبط** — أريد الجواب أولاً.

شكراً لوقتكم.

---

## لماذا هذه الرسالة قبل أي رسالة أخرى

- خطأ واحد في §3.3.2(c) قد يُبطل المنتج كله بعد شهور من البناء.
- الرسالة لا تطلب خصماً ولا تجربة — تطلب تفسيراً تعاقدياً فقط.
- الجواب «لا» يوفّر شهوراً، تماماً كالسؤال الثالث لرسالة Mapbox.
- لا نفتح مفتاح Google بعنوان جزائري قبل الجواب: سيدخل تحت الشروط القديمة.
