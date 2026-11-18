"""Sistema externo "Servicio de notificaciones" (simulado para el prototipo)."""


class NotifierUnavailable(Exception):
    pass


class FakeNotifier:
    """Notificador falso: se puede apagar para demostrar RNF-2."""

    def __init__(self, available=True):
        self.available = available
        self.sent = []  # (recipient_id, kind, payload)

    def send(self, recipient_id, kind, payload):
        if not self.available:
            raise NotifierUnavailable("servicio de notificaciones no disponible")
        self.sent.append((recipient_id, kind, payload))
