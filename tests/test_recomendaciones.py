"""RNF-3: explicabilidad. Una coincidencia nunca inscribe automáticamente."""
from .helpers import BaseCase


class RecomendacionesTest(BaseCase):
    def test_recomendacion_explica_las_reglas_y_no_inscribe(self):
        v = self.vol(skills=("organizacion", "comunicacion"), interests=("jardineria",))
        self.challenge(title="Taller", skills=("organizacion", "comunicacion"))
        self.challenge(title="Huerto", skills=("jardineria",))
        recs = self.svc.recommend(v)
        self.assertEqual([r["title"] for r in recs], ["Taller", "Huerto"])  # mayor puntaje primero
        self.assertEqual(recs[0]["score"], 4)
        self.assertTrue(any("habilidades" in x for x in recs[0]["reasons"]))
        self.assertTrue(all(r["auto_enrolled"] is False for r in recs))
        with self.svc.db() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0], 0)

    def test_no_recomienda_retos_sin_cupo_ni_sin_coincidencia(self):
        v = self.vol(skills=("organizacion",))
        lleno = self.challenge(cap=1, title="Lleno")
        self.svc.confirm(self.org, self.postulate(self.vol("Otro"), lleno))
        self.challenge(title="Otro tema", skills=("cocina",))
        self.assertEqual(self.svc.recommend(v), [])

    def test_recomendacion_advierte_choque_de_horario(self):
        v = self.vol()
        r1 = self.challenge(title="Uno", start="2026-11-20T09:00", end="2026-11-20T12:00")
        self.challenge(title="Dos", start="2026-11-20T10:00", end="2026-11-20T11:00")
        self.svc.confirm(self.org, self.postulate(v, r1))
        recs = self.svc.recommend(v)
        self.assertEqual(len(recs), 1)
        self.assertTrue(recs[0]["warnings"])
