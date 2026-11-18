"""Prueba de extremo a extremo por HTTP: web/API -> base de datos -> outbox -> worker -> notificador."""
import json
import threading
import urllib.error
import urllib.request

from impulsolocal.api import make_server

from .helpers import BaseCase


class ApiTest(BaseCase):
    def setUp(self):
        super().setUp()
        self.server = make_server(self.svc, self.notifier, port=0)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, method, path, user=None, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json",
                                              **({"X-User-Id": str(user)} if user else {})})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_flujo_completo_con_notificador_caido_y_recuperado(self):
        vol = self.vol("Luis")
        code, res = self.call("POST", "/api/challenges", self.org,
                              {"title": "Taller", "skills": ["organizacion"],
                               "starts_at": "2026-11-20T09:00", "ends_at": "2026-11-20T12:00",
                               "capacity": 1})
        self.assertEqual(code, 201)
        ch = res["challenge_id"]
        self.assertEqual(self.call("GET", "/api/recommendations", vol)[1][0]["challenge_id"], ch)
        code, app = self.call("POST", f"/api/challenges/{ch}/apply", vol)
        self.assertEqual(code, 200)
        aid = app["application_id"]
        self.assertEqual(self.call("POST", f"/api/applications/{aid}/confirm", vol)[0], 403)
        self.call("POST", "/api/demo/notifier", body={"available": False})
        self.assertEqual(self.call("POST", f"/api/applications/{aid}/confirm", self.org)[0], 200)
        self.assertEqual(self.call("POST", "/api/worker/run")[1]["reintentos"], 1)
        self.assertEqual(self.call("GET", "/api/outbox?status=pendiente")[1][0]["attempts"], 1)
        self.assertEqual(self.call("GET", f"/api/challenges/{ch}/dashboard")[1]["confirmados"], 1)

    def test_codigos_de_error(self):
        self.assertEqual(self.call("GET", "/api/recommendations")[0], 403)   # sin identidad
        self.assertEqual(self.call("POST", "/api/challenges/999/apply", self.vol())[0], 404)
        self.assertEqual(self.call("POST", "/api/challenges", self.org, {"title": ""})[0], 400)
        self.assertEqual(self.call("GET", "/api/nada")[0], 404)
