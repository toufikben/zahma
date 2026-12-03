/* عامل الخدمة — تخزين القشرة فقط، لا البيانات.

**قاعدة صريحة:** لا نخزّن أي نتيجة تقدير. المدة تُحسب من الحالة الحالية
للنمط؛ تخزينها ثم عرضها بعد ساعات يجعل التطبيق يقدّم رقماً قديماً
كأنه اليوم. نخدم الواجهة وهي تعمل بلا اتصال (رسالة صريحة)، لا أكثر.

**النسخة تُرفع يدوياً** عند تغيير أي ملف في `static/`. لا بناء تلقائي.
*/
// **الإصدار يُرفع يدوياً مع كل تغيير في الواجهة.**
//
// العطل الذي يحرسه هذا التعليق: بقي `zahma-shell-v1` ثابتاً بينما
// تغيّرت `index.html` مراراً. و`sw.js` يخدم القشرة من الكاش أولاً
// (cache-first)، فالمستخدم العائد كان يرى نسخة قديمة إلى الأبد —
// بلا أي خطأ يظهر. إصلاحات الصدق في التسمية لم تكن تصل إليه أصلاً.
//
// القاعدة: أي تعديل على `index.html` أو أيقونة يستوجب رفع الرقم هنا.
const CACHE = 'zahma-shell-v10';

const SHELL = [
  '/',
  '/manifest.webmanifest',
  '/static/icon.svg',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  // **لا نتدخّل في الـAPI إطلاقاً.** استجابة تقدير قديمة = كذب.
  // الـAPI يمرّ إلى الشبكة دائماً؛ وإن فشلت، تفشل بصراحة.
  if (url.pathname.startsWith('/api/')) {
    return;
  }

  if (event.request.method !== 'GET') {
    return;
  }

  event.respondWith(
    caches.match(event.request).then((hit) => {
      if (hit) return hit;
      return fetch(event.request).then((res) => {
        // لا نخزّن إلا ما هو من أصلنا ونجح.
        if (res.ok && url.origin === self.location.origin) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(event.request, copy));
        }
        return res;
      });
    })
  );
});
