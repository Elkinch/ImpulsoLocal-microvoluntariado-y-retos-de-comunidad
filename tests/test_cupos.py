"""RNF-1: integridad de cupos."""
import threading

from impulsolocal.services import Conflict

from .helpers import BaseCase


class CuposTest(BaseCase):
    def test_no_confirma_mas_alla_del_cupo(self):
        ch = self.challenge(cap=1)
        a1, a2 = self.postulate(self.vol("A"), ch), self.postulate(self.vol("B"), ch)
        self.svc.confirm(self.org, a1)
        # RC-1: con cupo lleno ya no hay error; la postulación queda en lista de espera
        self.assertEqual(self.svc.confirm(self.org, a2)["status"], "en_espera")
        self.assertEqual(self.svc.dashboard(ch)["confirmados"], 1)

    def test_confirmaciones_simultaneas_no_exceden_el_cupo(self):
        ch = self.challenge(cap=3)
        apps = [self.postulate(self.vol(f"v{i}"), ch) for i in range(10)]
        results, lock = [], threading.Lock()

        def run(a):
            try:
                r = "ok" if self.svc.confirm(self.org, a)["status"] == "confirmado" else "espera"
            except Conflict:
                r = "conflicto"
            with lock:
                results.append(r)

        threads = [threading.Thread(target=run, args=(a,)) for a in apps]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(results.count("ok"), 3)
        self.assertEqual(results.count("espera"), 7)
        self.assertEqual(self.svc.dashboard(ch)["confirmados"], 3)

    def test_no_se_confirma_dos_veces_la_misma_postulacion(self):
        ch = self.challenge(cap=2)
        a = self.postulate(self.vol(), ch)
        self.svc.confirm(self.org, a)
        with self.assertRaises(Conflict):
            self.svc.confirm(self.org, a)

    def test_no_se_duplica_postulacion_activa(self):
        ch = self.challenge()
        v = self.vol()
        self.postulate(v, ch)
        with self.assertRaises(Conflict):
            self.svc.apply(v, ch)
