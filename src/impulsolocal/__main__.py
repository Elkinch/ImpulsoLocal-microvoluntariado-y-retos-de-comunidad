import argparse
import os
import threading
import time

from .api import make_server
from .notifier import FakeNotifier
from .seed import seed
from .services import ImpulsoLocal
from .worker import process_outbox


def main():
    ap = argparse.ArgumentParser(description="ImpulsoLocal (prototipo)")
    ap.add_argument("--db", default="impulsolocal.db")
    ap.add_argument("--evidence-dir", default="evidencias_subidas")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--worker-interval", type=int, default=0,
                    help="segundos entre ejecuciones del worker en un hilo (0 = manual desde el panel)")
    a = ap.parse_args()
    fresh = not os.path.exists(a.db)
    svc, notifier = ImpulsoLocal(a.db, a.evidence_dir), FakeNotifier()
    if fresh:
        ids = seed(svc)
        print("Datos ficticios creados:", ids)
    if a.worker_interval:
        def loop():
            while True:
                process_outbox(svc, notifier)
                time.sleep(a.worker_interval)
        threading.Thread(target=loop, daemon=True).start()
    srv = make_server(svc, notifier, port=a.port)
    print(f"ImpulsoLocal en http://127.0.0.1:{a.port}  (Ctrl+C para salir)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


main()
