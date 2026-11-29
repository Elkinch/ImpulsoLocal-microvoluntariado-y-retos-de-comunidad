"""Contenedor C4 "API de aplicación": reglas de negocio (cupos, horarios, permisos, cierre,
recomendaciones explicadas) y escritura en la outbox."""
import json
import os
import re
from contextlib import contextmanager
from datetime import datetime

from .db import connect, init_db, transaction, utcnow_iso


class DomainError(Exception):
    pass


class ValidationError(DomainError):
    pass


class PermissionDenied(DomainError):
    pass


class NotFound(DomainError):
    pass


class Conflict(DomainError):
    pass


def _norm(items):
    return sorted({str(i).strip().lower() for i in (items or []) if str(i).strip()})


def _parse(ts):
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M")
    except (TypeError, ValueError):
        raise ValidationError("fecha inválida, use AAAA-MM-DDTHH:MM")


class ImpulsoLocal:
    def __init__(self, db_path, evidence_dir):
        self.db_path = db_path
        self.evidence_dir = evidence_dir
        os.makedirs(evidence_dir, exist_ok=True)
        with self.db() as conn:
            init_db(conn)

    @contextmanager
    def db(self):
        conn = connect(self.db_path)
        try:
            yield conn
        finally:
            conn.close()

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _user(conn, user_id, role=None):
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not row:
            raise NotFound("usuario inexistente")
        if role and row["role"] != role:
            raise PermissionDenied(f"se requiere el rol {role}")
        return row

    @staticmethod
    def _challenge(conn, challenge_id):
        row = conn.execute("SELECT * FROM challenges WHERE id=?", (challenge_id,)).fetchone()
        if not row:
            raise NotFound("reto inexistente")
        return row

    def _require_owner(self, conn, organizer_id, ch):
        self._user(conn, organizer_id, "organizador")
        if ch["organizer_id"] != organizer_id:
            raise PermissionDenied("solo el organizador del reto puede hacerlo")

    @staticmethod
    def _confirmed_count(conn, challenge_id):
        return conn.execute(
            "SELECT COUNT(*) FROM applications WHERE challenge_id=? AND status='confirmado'",
            (challenge_id,)).fetchone()[0]

    @staticmethod
    def _clashes(conn, user_id, ch):
        """Títulos de retos ya confirmados del usuario que se cruzan con ch."""
        rows = conn.execute(
            """SELECT c.title FROM applications a JOIN challenges c ON c.id=a.challenge_id
               WHERE a.user_id=? AND a.status='confirmado' AND c.status='abierto'
                 AND c.id<>? AND c.starts_at < ? AND ? < c.ends_at""",
            (user_id, ch["id"], ch["ends_at"], ch["starts_at"])).fetchall()
        return [r["title"] for r in rows]

    @staticmethod
    def _enqueue(conn, challenge_id, recipient_id, kind, payload):
        now = utcnow_iso()
        conn.execute(
            """INSERT INTO outbox(challenge_id,recipient_id,kind,payload,next_attempt_at,created_at)
               VALUES(?,?,?,?,?,?)""",
            (challenge_id, recipient_id, kind, json.dumps(payload, ensure_ascii=False), now, now))

    # ------------------------------------------------------------ usuarios y retos
    def create_user(self, name, role, skills=(), interests=()):
        if role not in ("voluntario", "organizador"):
            raise ValidationError("rol inválido")
        if not str(name).strip():
            raise ValidationError("nombre requerido")
        with self.db() as conn:
            cur = conn.execute(
                "INSERT INTO users(name,role,skills,interests) VALUES(?,?,?,?)",
                (name.strip(), role, json.dumps(_norm(skills)), json.dumps(_norm(interests))))
            return cur.lastrowid

    def publish_challenge(self, organizer_id, title, skills, starts_at, ends_at, capacity,
                          closing_criteria="Evidencia de cada voluntario confirmado"):
        if not str(title).strip():
            raise ValidationError("título requerido")
        if not isinstance(capacity, int) or capacity < 1:
            raise ValidationError("el cupo debe ser un entero mayor que 0")
        if _parse(starts_at) >= _parse(ends_at):
            raise ValidationError("la hora de inicio debe ser anterior a la de fin")
        with self.db() as conn:
            self._user(conn, organizer_id, "organizador")
            cur = conn.execute(
                """INSERT INTO challenges(organizer_id,title,skills,starts_at,ends_at,capacity,
                   closing_criteria) VALUES(?,?,?,?,?,?,?)""",
                (organizer_id, title.strip(), json.dumps(_norm(skills)), starts_at, ends_at,
                 capacity, closing_criteria))
            return cur.lastrowid

    def list_challenges(self):
        with self.db() as conn:
            out = []
            for r in conn.execute("SELECT * FROM challenges ORDER BY starts_at, id"):
                d = dict(r)
                d["skills"] = json.loads(d["skills"])
                d["confirmed"] = self._confirmed_count(conn, r["id"])
                out.append(d)
            return out

    def list_applications(self, challenge_id):
        with self.db() as conn:
            rows = conn.execute(
                """SELECT a.id, a.user_id, u.name, a.status,
                          (SELECT COUNT(*) FROM evidences e WHERE e.application_id=a.id) AS evidences
                   FROM applications a JOIN users u ON u.id=a.user_id
                   WHERE a.challenge_id=? ORDER BY a.id""", (challenge_id,)).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------ recomendaciones (RNF-3)
    def recommend(self, user_id):
        """Reglas transparentes. Nunca inscribe: solo sugiere y explica."""
        with self.db() as conn:
            user = self._user(conn, user_id, "voluntario")
            my_skills = set(json.loads(user["skills"]))
            my_interests = set(json.loads(user["interests"]))
            result = []
            for ch in conn.execute("SELECT * FROM challenges WHERE status='abierto'").fetchall():
                active = conn.execute(
                    """SELECT 1 FROM applications WHERE challenge_id=? AND user_id=?
                       AND status IN ('postulado','confirmado','en_espera')""", (ch["id"], user_id)).fetchone()
                free = ch["capacity"] - self._confirmed_count(conn, ch["id"])
                if active or free <= 0:
                    continue
                needed = set(json.loads(ch["skills"]))
                m_skills = sorted(my_skills & needed)
                m_interests = sorted((my_interests & needed) - set(m_skills))
                if not m_skills and not m_interests:
                    continue
                reasons = []
                if m_skills:
                    reasons.append("Regla 1 (+2 por habilidad): coincide con tus habilidades: "
                                   + ", ".join(m_skills))
                if m_interests:
                    reasons.append("Regla 2 (+1 por interés): coincide con tus intereses: "
                                   + ", ".join(m_interests))
                reasons.append(f"Regla 3 (filtro): quedan {free} cupo(s)")
                warnings = [f"Se cruza con '{t}', que ya tienes confirmado"
                            for t in self._clashes(conn, user_id, ch)]
                result.append({"challenge_id": ch["id"], "title": ch["title"],
                               "score": 2 * len(m_skills) + len(m_interests),
                               "reasons": reasons, "warnings": warnings,
                               "auto_enrolled": False, "_s": ch["starts_at"]})
            result.sort(key=lambda r: (-r["score"], r["_s"]))
            for r in result:
                r.pop("_s")
            return result

    # ------------------------------------------------------------ postulación y confirmación
    def apply(self, user_id, challenge_id):
        with self.db() as conn:
            self._user(conn, user_id, "voluntario")
            ch = self._challenge(conn, challenge_id)
            if ch["status"] != "abierto":
                raise Conflict("el reto no está abierto")
            dup = conn.execute(
                """SELECT 1 FROM applications WHERE challenge_id=? AND user_id=?
                   AND status IN ('postulado','confirmado','en_espera')""", (challenge_id, user_id)).fetchone()
            if dup:
                raise Conflict("ya existe una postulación activa")
            warnings = [f"Horario incompatible con '{t}', que ya tienes confirmado"
                        for t in self._clashes(conn, user_id, ch)]
            cur = conn.execute(
                "INSERT INTO applications(challenge_id,user_id,created_at) VALUES(?,?,?)",
                (challenge_id, user_id, utcnow_iso()))
            return {"application_id": cur.lastrowid, "status": "postulado", "warnings": warnings}

    def confirm(self, organizer_id, application_id):
        """Confirmación humana. Cupo, horario y aviso (outbox) en UNA transacción (RNF-1, RNF-2)."""
        with self.db() as conn:
            with transaction(conn):
                app = conn.execute("SELECT * FROM applications WHERE id=?",
                                   (application_id,)).fetchone()
                if not app:
                    raise NotFound("postulación inexistente")
                ch = self._challenge(conn, app["challenge_id"])
                self._require_owner(conn, organizer_id, ch)
                if ch["status"] != "abierto":
                    raise Conflict("el reto no está abierto")
                if app["status"] != "postulado":
                    raise Conflict("la postulación no está pendiente")
                if self._confirmed_count(conn, ch["id"]) >= ch["capacity"]:
                    # RC-1: cupo lleno ya no es error; la postulación pasa a lista de espera
                    conn.execute(
                        "UPDATE applications SET status='en_espera', waitlisted_at=? WHERE id=?",
                        (utcnow_iso(), application_id))
                    self._enqueue(conn, ch["id"], app["user_id"], "lista_espera",
                                  {"reto": ch["title"]})
                    return {"application_id": application_id, "status": "en_espera",
                            "aviso": "pendiente de envío (outbox)"}
                clashes = self._clashes(conn, app["user_id"], ch)
                if clashes:
                    raise Conflict("horario incompatible con: " + ", ".join(clashes))
                conn.execute("UPDATE applications SET status='confirmado' WHERE id=?",
                             (application_id,))
                self._enqueue(conn, ch["id"], app["user_id"], "confirmacion",
                              {"reto": ch["title"], "inicio": ch["starts_at"]})
        return {"application_id": application_id, "status": "confirmado",
                "aviso": "pendiente de envío (outbox)"}

    def _promote_waitlist(self, conn, challenge_id):
        """RC-1: mientras haya cupo libre, confirma a la postulación en espera más antigua
        cuyo horario no choque, y encola su aviso (misma transacción, RNF-1 y RNF-2)."""
        ch = self._challenge(conn, challenge_id)
        promoted = []
        while self._confirmed_count(conn, challenge_id) < ch["capacity"]:
            waiting = conn.execute(
                """SELECT * FROM applications WHERE challenge_id=? AND status='en_espera'
                   ORDER BY waitlisted_at, id""", (challenge_id,)).fetchall()
            nxt = next((w for w in waiting if not self._clashes(conn, w["user_id"], ch)), None)
            if not nxt:
                break
            conn.execute("UPDATE applications SET status='confirmado' WHERE id=?", (nxt["id"],))
            self._enqueue(conn, challenge_id, nxt["user_id"], "promocion",
                          {"reto": ch["title"], "inicio": ch["starts_at"]})
            promoted.append(nxt["id"])
        return promoted

    def withdraw(self, user_id, application_id):
        """RC-1: el voluntario se retira; si liberó un cupo, se promueve la lista de espera."""
        with self.db() as conn:
            with transaction(conn):
                app = conn.execute("SELECT * FROM applications WHERE id=?",
                                   (application_id,)).fetchone()
                if not app:
                    raise NotFound("postulación inexistente")
                if app["user_id"] != user_id:
                    raise PermissionDenied("solo el voluntario puede retirar su postulación")
                ch = self._challenge(conn, app["challenge_id"])
                if ch["status"] != "abierto":
                    raise Conflict("el reto no está abierto")
                if app["status"] not in ("postulado", "confirmado", "en_espera"):
                    raise Conflict("la postulación no se puede retirar")
                conn.execute("UPDATE applications SET status='retirada' WHERE id=?",
                             (application_id,))
                promoted = self._promote_waitlist(conn, ch["id"])
        return {"application_id": application_id, "status": "retirada",
                "promovidas": promoted}

    # ------------------------------------------------------------ cancelación, evidencias, cierre
    def cancel_challenge(self, organizer_id, challenge_id):
        """Cancela el reto, avisa con alternativas y NO inscribe a nadie automáticamente."""
        with self.db() as conn:
            with transaction(conn):
                ch = self._challenge(conn, challenge_id)
                self._require_owner(conn, organizer_id, ch)
                if ch["status"] != "abierto":
                    raise Conflict("el reto no está abierto")
                conn.execute("UPDATE challenges SET status='cancelado' WHERE id=?", (challenge_id,))
                affected = conn.execute(
                    """SELECT a.id, a.user_id FROM applications a WHERE a.challenge_id=?
                       AND a.status IN ('postulado','confirmado','en_espera')""",
                    (challenge_id,)).fetchall()
                for a in affected:
                    conn.execute("UPDATE applications SET status='cancelada_por_reto' WHERE id=?",
                                 (a["id"],))
                    user = self._user(conn, a["user_id"])
                    my_skills = set(json.loads(user["skills"]))
                    alternatives = []
                    for o in conn.execute(
                            "SELECT * FROM challenges WHERE status='abierto' AND id<>?",
                            (challenge_id,)).fetchall():
                        free = o["capacity"] - self._confirmed_count(conn, o["id"])
                        if free > 0 and my_skills & set(json.loads(o["skills"])):
                            alternatives.append({"id": o["id"], "titulo": o["title"]})
                    self._enqueue(conn, challenge_id, a["user_id"], "cancelacion",
                                  {"reto": ch["title"], "alternativas": alternatives[:3]})
        return {"challenge_id": challenge_id, "status": "cancelado",
                "notificaciones_generadas": len(affected), "inscripciones_automaticas": 0}

    def submit_evidence(self, user_id, application_id, filename, content):
        with self.db() as conn:
            app = conn.execute("SELECT * FROM applications WHERE id=?", (application_id,)).fetchone()
            if not app:
                raise NotFound("postulación inexistente")
            if app["user_id"] != user_id:
                raise PermissionDenied("solo el voluntario puede entregar su evidencia")
            if app["status"] != "confirmado":
                raise Conflict("solo se entregan evidencias de postulaciones confirmadas")
            safe = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(str(filename))) or "evidencia"
            folder = os.path.join(self.evidence_dir, str(application_id))
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, safe)
            data = content.encode("utf-8") if isinstance(content, str) else bytes(content)
            with open(path, "wb") as fh:
                fh.write(data)
            cur = conn.execute(
                "INSERT INTO evidences(application_id,filename,path,created_at) VALUES(?,?,?,?)",
                (application_id, safe, path, utcnow_iso()))
            return {"evidence_id": cur.lastrowid, "filename": safe}

    def validate_closing(self, organizer_id, challenge_id):
        """Solo el organizador valida el cierre; criterio: toda persona confirmada entregó evidencia."""
        with self.db() as conn:
            with transaction(conn):
                ch = self._challenge(conn, challenge_id)
                self._require_owner(conn, organizer_id, ch)
                if ch["status"] != "abierto":
                    raise Conflict("el reto no está abierto")
                confirmed = conn.execute(
                    """SELECT a.id, a.user_id, u.name,
                       (SELECT COUNT(*) FROM evidences e WHERE e.application_id=a.id) AS n
                       FROM applications a JOIN users u ON u.id=a.user_id
                       WHERE a.challenge_id=? AND a.status='confirmado'""",
                    (challenge_id,)).fetchall()
                if not confirmed:
                    raise Conflict("no hay voluntarios confirmados para cerrar")
                missing = [r["name"] for r in confirmed if r["n"] == 0]
                if missing:
                    raise Conflict("falta evidencia de: " + ", ".join(missing))
                conn.execute("UPDATE challenges SET status='cerrado' WHERE id=?", (challenge_id,))
                for r in confirmed:
                    self._enqueue(conn, challenge_id, r["user_id"], "cierre", {"reto": ch["title"]})
        return {"challenge_id": challenge_id, "status": "cerrado"}

    # ------------------------------------------------------------ panel y outbox
    def dashboard(self, challenge_id):
        with self.db() as conn:
            ch = self._challenge(conn, challenge_id)
            confirmed = self._confirmed_count(conn, challenge_id)
            pending = conn.execute(
                "SELECT COUNT(*) FROM applications WHERE challenge_id=? AND status='postulado'",
                (challenge_id,)).fetchone()[0]
            waiting = conn.execute(
                "SELECT COUNT(*) FROM applications WHERE challenge_id=? AND status='en_espera'",
                (challenge_id,)).fetchone()[0]
            ev = conn.execute(
                """SELECT COUNT(*) FROM evidences e JOIN applications a ON a.id=e.application_id
                   WHERE a.challenge_id=?""", (challenge_id,)).fetchone()[0]
            notif = {"pendiente": 0, "enviado": 0, "fallido": 0}
            for r in conn.execute(
                    "SELECT status, COUNT(*) n FROM outbox WHERE challenge_id=? GROUP BY status",
                    (challenge_id,)):
                notif[r["status"]] = r["n"]
            return {"reto": ch["title"], "estado": ch["status"], "cupo": ch["capacity"],
                    "confirmados": confirmed, "cupos_libres": ch["capacity"] - confirmed,
                    "postulados_pendientes": pending, "en_espera": waiting, "evidencias": ev, "notificaciones": notif}

    def outbox_list(self, status=None):
        with self.db() as conn:
            q, p = "SELECT * FROM outbox", ()
            if status:
                q, p = q + " WHERE status=?", (status,)
            rows = conn.execute(q + " ORDER BY id", p).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["payload"] = json.loads(d["payload"])
                out.append(d)
            return out
