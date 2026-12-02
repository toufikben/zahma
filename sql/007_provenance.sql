-- مصدر ملفات التعريف: مقيس أم اصطناعي؟
--
-- السبب: `mock-fill` يولّد منحنى رياضياً اصطناعياً. بدون هذا الوسم تبدو
-- الملفات المبنية منه كأنها مشتقة من قياس حقيقي، فيقول التطبيق
-- «تقدير مبني على النمط الأسبوعي» وهو مبني على شيء لم يحدث قط.
-- هذا بالضبط نوع الرقم الصادق المظهر والكاذب المضمون.

CREATE TABLE IF NOT EXISTS data_provenance (
    key        text PRIMARY KEY,
    value      text NOT NULL,
    updated_at timestamptz DEFAULT now()
);
