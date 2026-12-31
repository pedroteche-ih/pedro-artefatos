"""Capas da homepage: screenshot de cada artigo publicado (assets/capas/<slug>.jpg).

Usa um Chromium instalado (Brave/Chrome) em modo headless, servindo o repo num servidor
local temporário. Só refaz a capa quando o HTML do artigo mudou (hash em capas.json).
Sem navegador disponível, a homepage usa a placa hachurada.
"""
import functools
import hashlib
import http.server
import json
import subprocess
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PASTA = RAIZ / "assets" / "capas"
NAVEGADORES = [
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]


class _Quieto(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def gerar(itens: list) -> None:
    nav = next((n for n in NAVEGADORES if Path(n).exists()), None)
    if not nav:
        print("[capas] nenhum Chromium encontrado: homepage usa placas no lugar das capas")
        return
    PASTA.mkdir(parents=True, exist_ok=True)
    reg_arq = PASTA / "capas.json"
    reg = json.loads(reg_arq.read_text()) if reg_arq.exists() else {}
    pendentes = []
    for i in itens:
        pag = RAIZ / i["slug"] / "index.html"
        if not pag.exists():
            continue
        h = hashlib.sha1(pag.read_bytes() + (RAIZ / "assets/estilo.css").read_bytes()).hexdigest()[:12]
        if reg.get(i["slug"]) != h or not (PASTA / f'{i["slug"]}.jpg').exists():
            pendentes.append((i["slug"], h))
    if not pendentes:
        return
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quieto, directory=str(RAIZ)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    porta = srv.server_address[1]
    try:
        from PIL import Image
    except ImportError:
        Image = None
    try:
        for s, h in pendentes:
            png = PASTA / f"{s}.png"
            subprocess.run([nav, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1200,750",
                            "--virtual-time-budget=3000", f"--screenshot={png}",
                            f"http://127.0.0.1:{porta}/{s}/#capa"], capture_output=True, timeout=60)
            if not png.exists():
                print(f"[capas] falhou: {s}")
                continue
            if Image:
                Image.open(png).convert("RGB").save(PASTA / f"{s}.jpg", "JPEG", quality=80, optimize=True)
                png.unlink()
            else:
                png.rename(PASTA / f"{s}.jpg")
            reg[s] = h
            print(f"[capas] capa nova: {s}")
    finally:
        srv.shutdown()
    reg_arq.write_text(json.dumps(reg, indent=2) + "\n")
