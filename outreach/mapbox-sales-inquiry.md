# رسالة إلى مبيعات Mapbox — استفسار تعاقدي عن بيانات المرور في الجزائر

**الغرض:** سؤال واحد محدد يحسم مساراً كاملاً. ليس طلب عرض عام.
**القناة:** https://www.mapbox.com/contact/sales (تحقق من النموذج قبل الإرسال)
**الحالة:** **أُرسلت 2026-11-30** عبر `mapbox.com/contact` — الظهور:
«Thank you, we'll be in touch soon.» الرد المنتظر على dbdz200@gmail.com.

---

## النسخة الإنجليزية (للإرسال)

**Subject:** Traffic Data license for Algeria — coverage, pricing, and permitted use

Hello Mapbox Sales,

I am building **Zahma**, a traffic-decision app for Algeria. It answers one
question honestly: *"when should I leave, and which road should I take?"*
The product is Arabic-first, pre-launch, and the pilot corridor is
Khemis Miliana (Aïn Defla) ↔ Algiers on the A1 motorway.

I have a specific, technical question rather than a general enquiry. I would
appreciate a direct answer on six points.

### What I have already verified

During internal technical evaluation, I sampled the `mapbox.mapbox-traffic-v1`
tileset over Algiers and observed the `congestion` attribute changing several
times within a single 15-minute window — including a `heavy` segment
disappearing and reappearing two minutes later. That behaviour is not
consistent with a typical-week table, so I understand the tileset carries
observed conditions for Algeria.

I also confirmed with the Directions API that `driving` and `driving-traffic`
return identical durations for Algerian routes, which is why the tileset —
not Directions — is the relevant product for me.

### My four questions

1. **Coverage.** Is `mapbox.mapbox-traffic-v1` officially supported and
   contractually covered for Algeria? If coverage is partial, which road
   classes and which cities are included? Specifically, is the A1 corridor
   between Khemis Miliana and Algiers covered, and at what segment density?

2. **Order and pricing.** Product Terms §2.12.2 limits Traffic Data to
   internal evaluation absent an active Order. What Order covers Algeria,
   what is the annual price, and is there a tier for a pre-revenue
   single-country product? I would rather know the real number now than
   discover it after building.

3. **Permitted use — the decisive question.** My map is my own: I generate
   tiles from OpenStreetMap data with PostGIS, and I do not render a Mapbox
   basemap. Two things follow, and I need both answered explicitly:
   - May I **display** Mapbox Traffic Data as an overlay on my own
     non-Mapbox map?
   - May I **derive routing costs** from it — i.e. compute a travel-time
     estimate and offer an alternative route — or is that "deriving or
     extracting" under §1.6 and therefore excluded?

4. **Vehicle usage.** §1.2.2 requires an additional license for applications
   related to vehicle usage. Zahma is a driving decision app used before and
   during a trip. Does that trigger the additional license, and what does it
   cost?

### Two further questions on data provenance and accuracy

5. **Provenance.** Is Mapbox Traffic Data sourced from Google in any way, or
   is it independently collected? I want to be certain there is no
   dependency on, or derivation from, Google Maps content — both for
   licensing clarity and because I cannot use Google-derived data in this
   product.

6. **Accuracy relative to Google.** For Algeria specifically, how does
   Mapbox Traffic Data compare with Google's live traffic in terms of
   detection latency, segment coverage, and the ability to identify a
   sudden incident rather than a recurring pattern? I am not assuming parity
   — I am asking whether you have measured it, and if so, whether you can
   share the comparison. If you cannot share it, an honest "we do not
   publish a comparison" is more useful to me than a marketing claim,
   because my product's promise is that every number it shows is measured.

To be transparent about my own position: I have **no** measurement of
Google's accuracy in Algeria, because Google's terms prohibit me from using
their data in this product. So I am not asking you to beat a benchmark I
can verify — I am asking what you can substantiate.

### What I am not asking for

I am not asking for a free tier, a trial extension, or a discount before
understanding the real price. I am asking whether the product can be licensed
at all for this use, because if it cannot, I will build the live layer from my
own users' measurements instead — and I would rather make that decision with
your answer in hand than guess.

I am also happy to sign an NDA or provide more detail on architecture if that
helps. A 20-minute call would resolve all six points faster than email.

Thank you for your time.

Kind regards,
Toufik Benali
dbdz200@gmail.com · +213 000 000 0000
Zahma — traffic decisions for Algeria

---

## النسخة العربية (للمراجعة فقط — لا تُرسل)

**الموضوع:** ترخيص بيانات المرور للجزائر — التغطية والسعر والاستخدام المسموح

مرحباً فريق مبيعات Mapbox،

أبني **زحمة**، تطبيق قرار مروري للجزائر، يجيب سؤالاً واحداً بصدق:
«متى أخرج، وبأي طريق؟». المنتج عربي أولاً، قبل الإطلاق، ومحور التجربة
خميس مليانة (عين الدفلى) ↔ الجزائر على الطريق السيار A1.

سؤالي تقني محدد لا استفسار عام، وأحتاج جواباً مباشراً على أربع نقاط.

**ما تحققت منه بنفسي:** أثناء تقييم تقني داخلي، أخذت عيّنات من بلاطات
`mapbox.mapbox-traffic-v1` فوق الجزائر، ورأيت حقل `congestion` يتغيّر
عدة مرات داخل نافذة 15 دقيقة واحدة — منها مقطع `heavy` اختفى ثم عاد
بعد دقيقتين. هذا السلوك لا يتوافق مع جدول أسبوعي نموذجي، ففهمت أن
البلاطات تحمل حالة مرصودة للجزائر. وتحققت أيضاً أن `driving` و
`driving-traffic` يعطيان مدداً متطابقة للمسارات الجزائرية، ولهذا فالبلاطات
هي المنتج المعني لي، لا Directions.

**أسئلتي الأربعة:**

1. **التغطية:** هل البلاطات مدعومة ومغطاة تعاقدياً للجزائر؟ وإن كانت
   جزئية، فما أصناف الطرق والمدن المشمولة؟ وتحديداً: هل محور A1 بين
   خميس مليانة والجزائر مغطى، وبأي كثافة مقاطع؟

2. **الطلب والسعر:** بند 2.12.2 يحصر بيانات المرور بالتقييم الداخلي بلا
   Order ساري. أي Order يغطي الجزائر، وما سعره السنوي، وهل توجد فئة
   لمنتج ببلد واحد قبل الإيرادات؟ أفضّل معرفة الرقم الحقيقي الآن.

3. **الاستخدام المسموح — السؤال الحاسم:** خريطتي خريطتي: أولّد البلاطات
   من OpenStreetMap بـPostGIS، ولا أعرض خريطة Mapbox أساسية. يترتب على
   ذلك سؤالان أحتاج جواباً صريحاً عليهما:
   - هل يجوز **عرض** بيانات المرور كطبقة فوق خريطتي غير Mapbox؟
   - هل يجوز **اشتقاق تكاليف توجيه** منها — أي حساب زمن رحلة واقتراح
     طريق بديل — أم أن هذا «اشتقاق واستخراج» بموجب 1.6 وممنوع؟

4. **استخدام المركبة:** بند 1.2.2 يفرض رخصة إضافية للتطبيقات المتعلقة
   بالمركبات. زحمة تطبيق قرار قيادة يُستخدم قبل الرحلة وأثناءها. هل
   يستدعي الرخصة الإضافية، وما تكلفتها؟

**سؤالان إضافيان عن المصدر والدقة:**

5. **المصدر:** هل بيانات المرور عند Mapbox مأخوذة من Google بأي شكل، أم
   مجموعة بشكل مستقل؟ أريد التأكد أنه لا يوجد اعتماد على محتوى Google
   ولا اشتقاق منه — للوضوح التعاقدي، ولأنني لا أستطيع استخدام بيانات
   مشتقة من Google في هذا المنتج.

6. **الدقة مقابل Google:** للجزائر تحديداً، كيف تقارن بيانات Mapbox
   بمرور Google الحي من حيث زمن اكتشاف الحادث، وتغطية المقاطع، والقدرة
   على تمييز حادث مفاجئ من نمط متكرر؟ لا أفترض التكافؤ — أسأل: هل قِستم
   ذلك، وهل تستطيعون مشاركة المقارنة؟ وإن لم تستطيعوا، فجواب صادق
   «لا ننشر مقارنة» أنفع لي من ادعاء تسويقي، لأن وعد منتجي أن كل رقم
   فيه مقاس.

وللشفافية عن موقفي: **لا أملك** أي قياس لدقة Google في الجزائر، لأن
شروط Google تمنعني من استخدام بياناتها في هذا المنتج. فأنا لا أطلب منكم
التفوق على مرجع أستطيع التحقق منه — أسأل عمّا تستطيعون إثباته.

**ما لا أطلبه:** لا أطلب فئة مجانية ولا تمديد تجربة ولا خصماً قبل فهم
السعر الحقيقي. أسأل: هل يمكن ترخيص المنتج لهذا الاستخدام أصلاً؟ لأنني
إن لم أستطع، سأبني الطبقة الحية من قياسات مستخدميّ — وأفضّل اتخاذ هذا
القرار وجوابكم في يدي.

مستعد لتوقيع اتفاقية سرية أو تقديم تفاصيل معمارية. مكالمة 20 دقيقة تحسم
النقاط الأربع أسرع من البريد.

شكراً لوقتكم.

توفيق بن علي · dbdz200@gmail.com · +213 000 000 0000

---

## ملاحظات قبل الإرسال

1. **املأت البيانات:** dbdz200@gmail.com، واسم توفيق بن علي، ورقم مؤقت
   `+213 000 000 0000` — استبدله برقمك الحقيقي متى أردت.
2. **اذكر أنك قبل الإيرادات بصراحة** — يفتح باب فئة Starter، ولا يضرّ.
4. **السؤال الثالث هو المهم.** إن جاء جوابه «لا» فالمسار ينتهي بجملة
   واحدة، وتوفّر شهوراً.
4.١ **لا تطلب «تفوّقاً» صريحاً.** السؤال 6 مصمّم ليسأل عمّا يستطيعون
   إثباته، لا أن يعلنوا تفوقهم. لو صاغ أحدهم رداً تسويقياً بلا رقم،
   فذلك في ذاته جواب: لا مقارنة منشورة.
5. **اطلب الجواب كتابةً** — الرد الشفهي لا يصلح كسند عند المراجعة.
6. **احفظ نسخة** من الرسالة والرد في هذا الملف.
