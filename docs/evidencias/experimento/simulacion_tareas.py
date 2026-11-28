"""SIMULACIÓN técnica (no son participantes): ejecuta las 3 tareas en el panel ANTES y DESPUÉS
con Playwright y registra si la información que la tarea exige es visible. Genera capturas."""
import json, os, shutil, subprocess, sys, tempfile, time
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(ROOT, "web", "index.html")
AFTER = os.path.join(OUT, "index_despues.html")
BEFORE = os.path.join(OUT, "index_antes.html")
if not os.path.exists(AFTER):
    shutil.copy(WEB, AFTER)

def run(label, html, port):
    shutil.copy(html, WEB)
    tmp = tempfile.mkdtemp()
    srv = subprocess.Popen([sys.executable, "-m", "impulsolocal", "--db", f"{tmp}/d.db",
        "--evidence-dir", f"{tmp}/e", "--port", str(port)], cwd=ROOT,
        env={**os.environ, "PYTHONPATH": os.path.join(ROOT, "src")}, stdout=subprocess.DEVNULL)
    time.sleep(1.5)
    res = {}
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 980, "height": 1100})
        pg.on("dialog", lambda d: d.accept())
        pg.goto(f"http://127.0.0.1:{port}/"); pg.wait_for_timeout(800)
        pg.screenshot(path=f"{OUT}/{label}_inicio.png", full_page=True)
        txt = lambda: pg.inner_text("body")
        # T1: ver por qué se recomienda un reto al voluntario Luis
        res["T1_explicacion_visible"] = ("Regla 1" in txt())
        # T2: postularse; ¿la pantalla aclara que aún no está inscrito?
        pg.get_by_role("button", name="Postular").first.click(); pg.wait_for_timeout(600)
        res["T2_aclara_no_inscrito"] = ("NO inscrito" in txt() or "no inscrito" in txt().lower())
        # T3: apagar notificador, confirmar; ¿distingue confirmado y aviso pendiente?
        pg.get_by_role("button", name="Apagar").click(); pg.wait_for_timeout(500)
        pg.get_by_role("button", name="Confirmar").first.click(); pg.wait_for_timeout(700)
        t = txt().lower()
        res["T3_distingue_confirmado_y_aviso"] = ("aviso" in t and "pendiente de env" in t and "confirmado" in t)
        pg.screenshot(path=f"{OUT}/{label}_tras_tareas.png", full_page=True)
        b.close()
    srv.terminate(); return res

r_antes = run("antes", BEFORE, 8101)
r_despues = run("despues", AFTER, 8102)
shutil.copy(AFTER, WEB)
json.dump({"antes": r_antes, "despues": r_despues}, open(f"{OUT}/resultado_simulacion.json", "w"), indent=1)
print(json.dumps({"antes": r_antes, "despues": r_despues}, indent=1))
