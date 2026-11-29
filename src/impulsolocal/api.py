"""Contenedor C4 "API de aplicación" (HTTP/JSON). Identidad ficticia por cabecera X-User-Id."""
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .services import (Conflict, DomainError, NotFound, PermissionDenied, ValidationError)
from .worker import process_outbox

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "web", "index.html")
CODES = {ValidationError: 400, PermissionDenied: 403, NotFound: 404, Conflict: 409}


def make_server(svc, notifier, host="127.0.0.1", port=8000):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj, ctype="application/json"):
            body = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _uid(self):
            v = self.headers.get("X-User-Id", "")
            if not v.isdigit():
                raise PermissionDenied("falta la cabecera X-User-Id")
            return int(v)

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            try:
                return json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                raise ValidationError("JSON inválido")

        def do_GET(self):
            self._route("GET")

        def do_POST(self):
            self._route("POST")

        def _route(self, method):
            try:
                url = urlparse(self.path)
                p = url.path
                if method == "GET" and p == "/":
                    with open(WEB, "rb") as fh:
                        return self._send(200, fh.read(), "text/html")
                if method == "GET" and p == "/api/challenges":
                    return self._send(200, svc.list_challenges())
                if method == "GET" and p == "/api/recommendations":
                    return self._send(200, svc.recommend(self._uid()))
                if method == "GET" and p == "/api/outbox":
                    st = parse_qs(url.query).get("status", [None])[0]
                    return self._send(200, svc.outbox_list(st))
                if method == "GET" and p == "/api/notifier":
                    return self._send(200, {"available": notifier.available})
                m = re.match(r"^/api/challenges/(\d+)/(dashboard|applications)$", p)
                if method == "GET" and m:
                    cid = int(m.group(1))
                    return self._send(200, svc.dashboard(cid) if m.group(2) == "dashboard"
                                      else svc.list_applications(cid))
                if method == "POST" and p == "/api/challenges":
                    b = self._body()
                    cid = svc.publish_challenge(self._uid(), b.get("title", ""), b.get("skills", []),
                                                b.get("starts_at"), b.get("ends_at"), b.get("capacity"))
                    return self._send(201, {"challenge_id": cid})
                m = re.match(r"^/api/challenges/(\d+)/(apply|cancel|close)$", p)
                if method == "POST" and m:
                    cid, action = int(m.group(1)), m.group(2)
                    fn = {"apply": svc.apply, "cancel": svc.cancel_challenge,
                          "close": svc.validate_closing}[action]
                    return self._send(200, fn(self._uid(), cid))
                m = re.match(r"^/api/applications/(\d+)/(confirm|evidence|withdraw)$", p)
                if method == "POST" and m:
                    aid = int(m.group(1))
                    if m.group(2) == "confirm":
                        return self._send(200, svc.confirm(self._uid(), aid))
                    if m.group(2) == "withdraw":
                        return self._send(200, svc.withdraw(self._uid(), aid))
                    b = self._body()
                    return self._send(201, svc.submit_evidence(
                        self._uid(), aid, b.get("filename", ""), b.get("content", "")))
                # --- endpoints de DEMO (en producción el worker es un proceso aparte)
                if method == "POST" and p == "/api/worker/run":
                    return self._send(200, process_outbox(svc, notifier))
                if method == "POST" and p == "/api/demo/notifier":
                    notifier.available = bool(self._body().get("available", True))
                    return self._send(200, {"available": notifier.available})
                raise NotFound("ruta inexistente")
            except DomainError as exc:
                self._send(CODES.get(type(exc), 400), {"error": str(exc)})
            except Exception as exc:  # pragma: no cover
                self._send(500, {"error": f"error interno: {exc}"})

    return ThreadingHTTPServer((host, port), Handler)
