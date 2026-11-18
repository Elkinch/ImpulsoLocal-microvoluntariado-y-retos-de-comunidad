"""RNF-2 / ADR-001: con el servicio de notificaciones caído, el sistema sigue funcionando."""
from datetime import datetime, timedelta, timezone

from impulsolocal.worker import process_outbox

from .helpers import BaseCase


def later(seconds):
    return datetime.now(timezone.utc) + timedelta(seconds=seconds)


class OutboxTest(BaseCase):
    def test_confirmar_con_notificador_caido_registra_y_deja_aviso_pendiente(self):
        self.notifier.available = False
        ch = self.challenge()
        a = self.postulate(self.vol(), ch)
        self.svc.confirm(self.org, a)  # NO falla aunque el servicio externo esté caído
        self.assertEqual(self.svc.dashboard(ch)["confirmados"], 1)
        stats = process_outbox(self.svc, self.notifier)
        self.assertEqual(stats, {"enviados": 0, "reintentos": 1, "fallidos": 0})
        msg = self.svc.outbox_list()[0]
        self.assertEqual((msg["status"], msg["attempts"]), ("pendiente", 1))
        self.assertIn("no disponible", msg["last_error"])
        self.assertEqual(self.svc.dashboard(ch)["notificaciones"]["pendiente"], 1)

    def test_reintento_exitoso_cuando_el_servicio_vuelve(self):
        self.notifier.available = False
        ch = self.challenge()
        self.svc.confirm(self.org, self.postulate(self.vol(), ch))
        process_outbox(self.svc, self.notifier)
        self.notifier.available = True
        # antes de la espera no se reintenta (espaciado creciente)
        self.assertEqual(process_outbox(self.svc, self.notifier)["enviados"], 0)
        self.assertEqual(process_outbox(self.svc, self.notifier, now=later(60))["enviados"], 1)
        self.assertEqual(self.svc.outbox_list()[0]["status"], "enviado")
        self.assertEqual(len(self.notifier.sent), 1)

    def test_mensaje_enviado_no_se_envia_dos_veces(self):
        ch = self.challenge()
        self.svc.confirm(self.org, self.postulate(self.vol(), ch))
        process_outbox(self.svc, self.notifier)
        process_outbox(self.svc, self.notifier, now=later(3600))
        self.assertEqual(len(self.notifier.sent), 1)

    def test_tras_agotar_intentos_queda_fallido_y_visible(self):
        self.notifier.available = False
        ch = self.challenge()
        self.svc.confirm(self.org, self.postulate(self.vol(), ch))
        for i in range(5):
            process_outbox(self.svc, self.notifier, now=later(10_000 * (i + 1)))
        msg = self.svc.outbox_list()[0]
        self.assertEqual((msg["status"], msg["attempts"]), ("fallido", 5))
        self.assertEqual(self.svc.dashboard(ch)["notificaciones"]["fallido"], 1)

    def test_cancelar_reto_con_5_confirmados_genera_5_avisos_sin_inscribir_a_nadie(self):
        self.notifier.available = False
        ch = self.challenge(cap=5, title="Limpieza")
        alt = self.challenge(cap=5, title="Alternativa")
        voluntarios = [self.vol(f"v{i}") for i in range(5)]
        for v in voluntarios:
            self.svc.confirm(self.org, self.postulate(v, ch))
        res = self.svc.cancel_challenge(self.org, ch)
        self.assertEqual(res["notificaciones_generadas"], 5)
        avisos = [m for m in self.svc.outbox_list() if m["kind"] == "cancelacion"]
        self.assertEqual(len(avisos), 5)
        self.assertEqual(avisos[0]["payload"]["alternativas"][0]["id"], alt)
        with self.svc.db() as conn:  # nadie quedó inscrito en la alternativa
            n = conn.execute("SELECT COUNT(*) FROM applications WHERE challenge_id=?",
                             (alt,)).fetchone()[0]
        self.assertEqual(n, 0)
        self.assertEqual(self.svc.dashboard(ch)["estado"], "cancelado")
