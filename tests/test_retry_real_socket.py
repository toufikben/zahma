"""إثبات حقيقي لـ retry: مقبس يقطع الاتصال فعلاً، لا محاكاة.

الاختبارات في `test_network_resilience.py` تستخدم `MockTransport` — وهي
تثبت المنطق لكنها لا تلمس الشبكة. هنا نقيم مقبساً على 127.0.0.1 يغلق
الاتصال بلا رد (وهو ما يفعله مزوّد يسقط أو جدار ناري يقطع)، ونتأكد أن
`RetryingClient` يتعافى فعلاً.

**لماذا هذا مهم:** `MockTransport` يستدعي المعالج مباشرة، فلا يمر عبر
`httpx` الحقيقي ولا يُنتج `ConnectError`/`ReadError` حقيقياً. لو كان
الغلاف يلتقط نوع استثناء خاطئاً، لمرّ الاختبار الوهمي ونجح، وفشل
الإنتاج. هذا الاختبار يغلق تلك الفجوة.
"""

from __future__ import annotations

import socket
import threading
import time

from zahma.collect.http import RetryingClient


def _serve_once_then_close(port_holder: dict, hits: dict) -> None:
    """يخدم اتصالاً واحداً: يقطعه بلا رد ثم يخدم نجاحاً."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(5)
    # **التسليم بعد `listen` لا بعد `bind`.**
    #
    # العطل الذي أصلحه هذا: كان `port_holder["port"]` يُضبط بعد `bind`
    # مباشرة، فيراه الاختبار ويبدأ الاتصال بينما الخيط لم يصل إلى
    # `listen` بعد — أو لم يُمَد له وقت معالج أصلاً على جهاز مشغول.
    # النتيجة: `ConnectError` حقيقي، والاختبار يفشل بالضبط في الحالة
    # التي يختبرها (الانقطاع). ظهر مرة واحدة في 463 اختباراً، ونجح 5/5
    # منفرداً — أي أنه كان يعتمد على جدولة الخيط، لا على صحة الكود.
    #
    # الآن: لا يُسلَّم المنفذ قبل أن يكون المقبس مستمعاً فعلاً. و`srv`
    # يُثبَّت قبل التسليم كي لا يُغلق بتنظيف الكائن.
    # **مهلة السكون 30 ثانية لا 10.**
    #
    # ظهر الفشل مرة واحدة في تشغيل كامل (499 اختباراً، 32 دقيقة): الخيط
    # لم يُجدَّل بما يكفي على جهاز مشغول، فانتهت مهلة `accept` قبل وصول
    # أي اتصال، فأُغلق المقبس، فصار الاتصال «مرفوضاً» (`ConnectError`)
    # — والاختبار يفشل بالضبط في الحالة التي يختبرها (انقطاع)، لا في
    # الكود الذي يحرسه. نجح 5/5 منفرداً قبل ذلك وبعده.
    #
    # المهلة هنا ليست جزءاً من السلوك المُختبَر: المقصود منها منع تعليق
    # الخيط، لا قياس سرعة. 30 ثانية تكفي لجهاز محمَّل ولا تُطيل الاختبار
    # لأن الخروج من الحلقة يحدث عند `hits["n"] == 2`.
    srv.settimeout(30)
    port_holder["port"] = srv.getsockname()[1]
    port_holder["ready"] = True

    while hits["n"] < 2:
        try:
            c, _ = srv.accept()
        except TimeoutError:
            break
        hits["n"] += 1
        if hits["n"] == 1:
            # انقطاع حقيقي: نغلق بلا أي بايت رد.
            c.close()
            continue
        c.recv(4096)
        body = b'{"ok":true}'
        c.sendall(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            b"Content-Length: " + str(len(body)).encode() + b"\r\n"
            b"Connection: close\r\n\r\n" + body
        )
        c.close()
    srv.close()


class TestRealSocketRecovery:
    """التعافي من انقطاع حقيقي، لا من محاكاة."""

    def test_recovers_from_a_real_dropped_connection(self):
        """أول اتصال يُقطع، الثاني ينجح، والمحاولات = 2.

        هذا هو سيناريو «الشبكة قطعت لحظة» بالضبط. قبل الإصلاح كان أول
        فشل يُسقط الزوج كاملاً.
        """
        holder: dict = {}
        hits = {"n": 0}
        t = threading.Thread(
            target=_serve_once_then_close, args=(holder, hits), daemon=True
        )
        t.start()

        # ننتظر حتى يُفتح المقبس فعلاً ويبدأ الاستماع.
        for _ in range(250):  # 5 ثوانٍ كحد أقصى — لا 1 ثانية
            if holder.get("ready"):
                break
            time.sleep(0.02)
        assert holder.get("ready"), "الخيط لم يفتح المقبس — الاختبار لا معنى له"

        with RetryingClient(
            timeout=5.0, backoff=(0.1, 0.2, 0.3)
        ) as client:
            r = client.get(f"http://127.0.0.1:{holder['port']}/x")
            attempts = client.last_attempts

        t.join(timeout=5)

        assert r.status_code == 200
        assert r.json() == {"ok": True}
        assert attempts == 2, (
            f"{attempts} محاولة — الانقطاع الحقيقي لم يُعَد كما ينبغي"
        )
        assert hits["n"] == 2

    def test_a_dead_port_raises_after_retries_not_hangs(self):
        """منفذ مغلق تماماً: يرفع بعد المحاولات، لا يعلّق للأبد."""
        import httpx
        import pytest

        # منفذ مُستخدَم سابقاً ومُغلق الآن ⇒ رفض اتصال فوري.
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()

        start = time.monotonic()
        with RetryingClient(timeout=2.0, backoff=(0.05, 0.05, 0.05)) as client:
            with pytest.raises(httpx.TransportError):
                client.get(f"http://127.0.0.1:{port}/x")
            attempts = client.last_attempts
        elapsed = time.monotonic() - start

        assert attempts == 4, f"{attempts} محاولة بدل 4"
        assert elapsed < 15, f"استغرق {elapsed:.1f} ث — retry يعلّق"
