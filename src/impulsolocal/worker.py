"""Contenedor C4 "Worker de notificaciones": lee la outbox, llama al servicio externo y reintenta."""
import json
from datetime import datetime, timedelta, timezone

from .db import ISO


def process_outbox(svc, notifier, now=None, max_attempts=5, base_delay_s=30, batch=50):
    """Procesa mensajes pendientes. Reintento con espera creciente (30 s, 60 s, 120 s, ...).

    Entrega "al menos una vez": si dos workers corrieran a la vez, un aviso podría duplicarse.
    El prototipo ejecuta un solo worker.
    """
    now = now or datetime.now(timezone.utc)
    now_s = now.strftime(ISO)
    stats = {"enviados": 0, "reintentos": 0, "fallidos": 0}
    with svc.db() as conn:
        rows = conn.execute(
            """SELECT * FROM outbox WHERE status='pendiente' AND next_attempt_at<=?
               ORDER BY id LIMIT ?""", (now_s, batch)).fetchall()
        for r in rows:
            try:
                notifier.send(r["recipient_id"], r["kind"], json.loads(r["payload"]))
            except Exception as exc:  # servicio externo caído o con error
                attempts = r["attempts"] + 1
                if attempts >= max_attempts:
                    conn.execute(
                        "UPDATE outbox SET status='fallido', attempts=?, last_error=? WHERE id=?",
                        (attempts, str(exc), r["id"]))
                    stats["fallidos"] += 1
                else:
                    nxt = (now + timedelta(seconds=base_delay_s * 2 ** (attempts - 1))).strftime(ISO)
                    conn.execute(
                        "UPDATE outbox SET attempts=?, next_attempt_at=?, last_error=? WHERE id=?",
                        (attempts, nxt, str(exc), r["id"]))
                    stats["reintentos"] += 1
            else:
                conn.execute(
                    "UPDATE outbox SET status='enviado', attempts=attempts+1, sent_at=?, "
                    "last_error=NULL WHERE id=?", (now_s, r["id"]))
                stats["enviados"] += 1
    return stats
