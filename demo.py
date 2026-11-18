"""Demostración por consola del escenario del Tema 9 (servicio de notificaciones caído)."""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from impulsolocal.notifier import FakeNotifier  # noqa: E402
from impulsolocal.seed import seed  # noqa: E402
from impulsolocal.services import ImpulsoLocal  # noqa: E402
from impulsolocal.worker import process_outbox  # noqa: E402


def show(title, svc):
    print(f"\n--- {title}")
    for m in svc.outbox_list():
        print(f"   aviso #{m['id']} -> usuario {m['recipient_id']} [{m['kind']}] "
              f"estado={m['status']} intentos={m['attempts']} error={m['last_error']}")


tmp = tempfile.mkdtemp()
svc = ImpulsoLocal(os.path.join(tmp, "demo.db"), os.path.join(tmp, "ev"))
ids = seed(svc)
org, (luis, ana, pedro), (r1, r2, r3) = ids["organizador"], ids["voluntarios"], ids["retos"]
notifier = FakeNotifier(available=False)
print("== ESCENARIO 1: confirmar con el servicio de notificaciones APAGADO (RNF-2)")
a_luis = svc.apply(luis, r1)["application_id"]
print("Luis se postula -> postulado")
print("Organizador confirma:", svc.confirm(org, a_luis))
show("Outbox tras confirmar (aviso pendiente, confirmación NO se perdió)", svc)
print("Worker (notificador caído):", process_outbox(svc, notifier))
show("Outbox tras primer intento (reintento programado)", svc)
notifier.available = True
later = datetime.now(timezone.utc) + timedelta(seconds=60)
print("Notificador encendido. Worker:", process_outbox(svc, notifier, now=later))
show("Outbox tras reintento exitoso", svc)

print("\n== ESCENARIO 2: cancelar reto con 5 confirmados y notificador caído (interacción)")
r4 = svc.publish_challenge(org, "Limpieza de parque", ["organizacion"], "2026-11-22T08:00",
                           "2026-11-22T10:00", 5)
for i in range(5):
    v = svc.create_user(f"Voluntario ficticio {i + 1}", "voluntario", ["organizacion"])
    svc.confirm(org, svc.apply(v, r4)["application_id"])
notifier.available = False
before = len(svc.outbox_list())
print("Cancelación:", svc.cancel_challenge(org, r4))
nuevos = svc.outbox_list()[before:]
print(f"Mensajes nuevos en outbox: {len(nuevos)} (ninguno inscrito automáticamente)")
print("Ejemplo de mensaje:", nuevos[0]["payload"])
print("Panel del reto:", svc.dashboard(r4))
