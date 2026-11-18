"""Control de horarios: advertir al postular, bloquear al confirmar."""
from impulsolocal.services import Conflict, ValidationError

from .helpers import BaseCase


class HorariosTest(BaseCase):
    def test_horario_incompatible_se_advierte_y_se_bloquea_al_confirmar(self):
        v = self.vol()
        r1 = self.challenge(title="Reto 1", start="2026-11-20T09:00", end="2026-11-20T12:00")
        r2 = self.challenge(title="Reto 2", start="2026-11-20T11:00", end="2026-11-20T13:00")
        self.svc.confirm(self.org, self.postulate(v, r1))
        res = self.svc.apply(v, r2)
        self.assertTrue(res["warnings"])
        with self.assertRaisesRegex(Conflict, "horario incompatible"):
            self.svc.confirm(self.org, res["application_id"])

    def test_retos_consecutivos_no_chocan(self):
        v = self.vol()
        r1 = self.challenge(title="A", start="2026-11-20T09:00", end="2026-11-20T11:00")
        r2 = self.challenge(title="B", start="2026-11-20T11:00", end="2026-11-20T13:00")
        self.svc.confirm(self.org, self.postulate(v, r1))
        self.svc.confirm(self.org, self.postulate(v, r2))

    def test_validaciones_de_publicacion(self):
        with self.assertRaises(ValidationError):
            self.svc.publish_challenge(self.org, "X", [], "2026-11-20T12:00", "2026-11-20T09:00", 1)
        with self.assertRaises(ValidationError):
            self.svc.publish_challenge(self.org, "X", [], "2026-11-20T09:00", "2026-11-20T12:00", 0)
