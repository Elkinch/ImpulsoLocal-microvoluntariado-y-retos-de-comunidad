import os
import tempfile
import unittest

from impulsolocal.notifier import FakeNotifier
from impulsolocal.services import ImpulsoLocal


class BaseCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.svc = ImpulsoLocal(os.path.join(tmp.name, "t.db"), os.path.join(tmp.name, "ev"))
        self.notifier = FakeNotifier()
        self.org = self.svc.create_user("Marta", "organizador")
        self.org2 = self.svc.create_user("Otro organizador", "organizador")

    def vol(self, name="Voluntario", skills=("organizacion",), interests=()):
        return self.svc.create_user(name, "voluntario", skills, interests)

    def challenge(self, cap=2, start="2026-11-20T09:00", end="2026-11-20T12:00",
                  skills=("organizacion",), title="Reto"):
        return self.svc.publish_challenge(self.org, title, skills, start, end, cap)

    def postulate(self, user, challenge):
        return self.svc.apply(user, challenge)["application_id"]
