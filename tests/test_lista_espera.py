"""RC-1: lista de espera cuando el cupo está lleno y promoción al retirarse un confirmado."""
from impulsolocal.services import Conflict, PermissionDenied

from .helpers import BaseCase


class ListaEsperaTest(BaseCase):
    def _lleno(self):
        ch = self.challenge(cap=1)
        v1, v2, v3 = self.vol("A"), self.vol("B"), self.vol("C")
        a1, a2, a3 = (self.postulate(v, ch) for v in (v1, v2, v3))
        self.svc.confirm(self.org, a1)
        self.svc.confirm(self.org, a2)  # entra primero a la lista de espera
        self.svc.confirm(self.org, a3)
        return ch, (v1, v2, v3), (a1, a2, a3)

    def test_cupo_lleno_manda_a_lista_de_espera_y_avisa(self):
        ch, (_, v2, _), (_, a2, _) = self._lleno()
        d = self.svc.dashboard(ch)
        self.assertEqual((d["confirmados"], d["en_espera"]), (1, 2))
        avisos = [o for o in self.svc.outbox_list() if o["recipient_id"] == v2]
        self.assertEqual([o["kind"] for o in avisos], ["lista_espera"])

    def test_no_se_confirma_manualmente_una_postulacion_en_espera(self):
        _, _, (_, a2, _) = self._lleno()
        with self.assertRaises(Conflict):
            self.svc.confirm(self.org, a2)

    def test_al_retirarse_un_confirmado_se_promueve_el_mas_antiguo(self):
        ch, (v1, v2, v3), (a1, a2, a3) = self._lleno()
        res = self.svc.withdraw(v1, a1)
        self.assertEqual(res["promovidas"], [a2])
        estados = {a["id"]: a["status"] for a in self.svc.list_applications(ch)}
        self.assertEqual(estados, {a1: "retirada", a2: "confirmado", a3: "en_espera"})
        kinds = [o["kind"] for o in self.svc.outbox_list() if o["recipient_id"] == v2]
        self.assertEqual(kinds, ["lista_espera", "promocion"])
        self.assertEqual(self.svc.dashboard(ch)["confirmados"], 1)

    def test_solo_el_voluntario_puede_retirarse(self):
        _, (_, v2, _), (a1, _, _) = self._lleno()
        with self.assertRaises(PermissionDenied):
            self.svc.withdraw(v2, a1)

    def test_promocion_omite_a_quien_tiene_choque_de_horario(self):
        ch = self.challenge(cap=1, title="Principal")
        otro = self.challenge(cap=1, title="Otro", start="2026-11-20T10:00", end="2026-11-20T11:00")
        v1, v2, v3 = self.vol("A"), self.vol("B"), self.vol("C")
        a1, a2, a3 = (self.postulate(v, ch) for v in (v1, v2, v3))
        self.svc.confirm(self.org, self.postulate(v2, otro))   # v2 ya ocupado a esa hora
        self.svc.confirm(self.org, a1)
        self.svc.confirm(self.org, a2)
        self.svc.confirm(self.org, a3)
        res = self.svc.withdraw(v1, a1)
        self.assertEqual(res["promovidas"], [a3])
