"""Permisos: solo un organizador valida el cierre y confirma sus propios retos."""
from impulsolocal.services import Conflict, PermissionDenied

from .helpers import BaseCase


class PermisosTest(BaseCase):
    def test_voluntario_no_puede_confirmar_ni_cerrar(self):
        v = self.vol()
        ch = self.challenge()
        a = self.postulate(v, ch)
        with self.assertRaises(PermissionDenied):
            self.svc.confirm(v, a)
        with self.assertRaises(PermissionDenied):
            self.svc.validate_closing(v, ch)

    def test_otro_organizador_no_puede_operar_el_reto(self):
        ch = self.challenge()
        a = self.postulate(self.vol(), ch)
        with self.assertRaises(PermissionDenied):
            self.svc.confirm(self.org2, a)
        with self.assertRaises(PermissionDenied):
            self.svc.cancel_challenge(self.org2, ch)

    def test_organizador_no_puede_postularse(self):
        ch = self.challenge()
        with self.assertRaises(PermissionDenied):
            self.svc.apply(self.org, ch)

    def test_evidencia_solo_de_postulacion_confirmada_y_propia(self):
        v, otro = self.vol("A"), self.vol("B")
        ch = self.challenge()
        a = self.postulate(v, ch)
        with self.assertRaises(Conflict):
            self.svc.submit_evidence(v, a, "foto.png", "x")  # aún no confirmada
        self.svc.confirm(self.org, a)
        with self.assertRaises(PermissionDenied):
            self.svc.submit_evidence(otro, a, "foto.png", "x")
        self.svc.submit_evidence(v, a, "../../etc/passwd", "x")  # nombre saneado
