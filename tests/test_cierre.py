"""Entrega de evidencias y validación de cierre."""
import os

from impulsolocal.services import Conflict

from .helpers import BaseCase


class CierreTest(BaseCase):
    def test_cierre_requiere_evidencia_de_todos_los_confirmados(self):
        v1, v2 = self.vol("A"), self.vol("B")
        ch = self.challenge(cap=2)
        a1, a2 = self.postulate(v1, ch), self.postulate(v2, ch)
        self.svc.confirm(self.org, a1)
        self.svc.confirm(self.org, a2)
        self.svc.submit_evidence(v1, a1, "foto1.txt", "ok")
        with self.assertRaisesRegex(Conflict, "falta evidencia de: B"):
            self.svc.validate_closing(self.org, ch)
        res = self.svc.submit_evidence(v2, a2, "foto2.txt", b"ok")
        with self.svc.db() as conn:
            path = conn.execute("SELECT path FROM evidences WHERE id=?",
                                (res["evidence_id"],)).fetchone()["path"]
        self.assertTrue(os.path.exists(path))
        self.assertEqual(self.svc.validate_closing(self.org, ch)["status"], "cerrado")
        self.assertEqual(self.svc.dashboard(ch)["evidencias"], 2)

    def test_no_se_cierra_sin_confirmados_ni_dos_veces(self):
        ch = self.challenge()
        with self.assertRaises(Conflict):
            self.svc.validate_closing(self.org, ch)
