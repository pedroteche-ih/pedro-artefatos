#!/usr/bin/env python3
"""Publica artefatos HTML do Hermes no site pedro-artefatos (GitHub Pages).

Uso:
  python3 publicar.py                      # reconstrói tudo a partir de artefatos.json
  python3 publicar.py --push               # reconstrói, faz commit e push
  python3 publicar.py add ARQUIVO.html --titulo "..." --descricao "..." \
      [--categoria Cozinha] [--slug meu-slug] [--push]

Cada artefato vira <slug>/index.html: o HTML original recebe viewport,
a base.css compartilhada (variáveis de tema iguais às do frame do Hermes)
e uma barra de navegação de volta ao índice. O arquivo de origem não é alterado.
"""
import argparse
import datetime as dt
import html
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
MANIFESTO = RAIZ / "artefatos.json"
MARCA = "<!-- pedro-artefatos -->"


def slugify(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def carregar() -> list:
    return json.loads(MANIFESTO.read_text(encoding="utf-8")) if MANIFESTO.exists() else []


def salvar(itens: list) -> None:
    MANIFESTO.write_text(json.dumps(itens, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def injetar(fonte: str, titulo: str) -> str:
    if MARCA in fonte:
        return fonte
    cabeca = (
        f'{MARCA}<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<link rel="stylesheet" href="../assets/base.css">'
    )
    nav = (
        '<nav class="ha-nav"><a href="../">← Artefatos</a>'
        f"<span>{html.escape(titulo)}</span></nav>"
    )
    if re.search(r"<head[^>]*>", fonte, re.I):
        fonte = re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + cabeca, fonte, count=1, flags=re.I)
        # viewport duplicado não quebra, mas evita se já existir
        if fonte.lower().count('name="viewport"') > 1:
            fonte = fonte.replace('<meta name="viewport" content="width=device-width,initial-scale=1">', "", 1)
    else:
        fonte = f"<!doctype html><html><head><meta charset='utf-8'>{cabeca}<title>{html.escape(titulo)}</title></head><body>{fonte}</body></html>"
    if re.search(r"<body[^>]*>", fonte, re.I):
        fonte = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + nav, fonte, count=1, flags=re.I)
    return fonte


def construir_artefato(item: dict) -> None:
    origem = Path(item["origem"]).expanduser()
    if not origem.exists():
        sys.exit(f"Origem não encontrada: {origem}")
    destino = RAIZ / item["slug"] / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(injetar(origem.read_text(encoding="utf-8"), item["titulo"]), encoding="utf-8")


def construir_indice(itens: list) -> None:
    cats = sorted({i.get("categoria", "Outros") for i in itens})
    cards = []
    for i in sorted(itens, key=lambda x: x.get("atualizado", ""), reverse=True):
        cards.append(
            f'<a class="card" href="{i["slug"]}/" data-cat="{html.escape(i.get("categoria", "Outros"))}">'
            f'<span class="cat">{html.escape(i.get("categoria", "Outros"))}</span>'
            f'<h2>{html.escape(i["titulo"])}</h2>'
            f'<p>{html.escape(i.get("descricao", ""))}</p>'
            f'<time>{html.escape(i.get("atualizado", ""))}</time></a>'
        )
    filtros = "".join(
        f'<button data-f="{html.escape(c)}">{html.escape(c)}</button>' for c in cats
    )
    pagina = f"""<!doctype html>
<html lang="pt-br"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Artefatos</title>
<link rel="stylesheet" href="assets/base.css">
<style>
header h1{{font-size:24px;margin:8px 0 4px}}
header p{{margin:0 0 16px;color:var(--muted-foreground);font-size:14px}}
.filtros{{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 16px}}
.filtros button{{font:inherit;font-size:13px;padding:6px 12px;border-radius:999px;
  border:1px solid var(--border);background:var(--card);color:var(--foreground);cursor:pointer}}
.filtros button.on{{background:var(--accent);border-color:var(--accent);color:#fff}}
.grade{{display:grid;gap:12px;grid-template-columns:1fr}}
@media (min-width:600px){{.grade{{grid-template-columns:repeat(2,1fr)}}}}
@media (min-width:960px){{.grade{{grid-template-columns:repeat(3,1fr)}}}}
.card{{display:block;padding:16px;border:1px solid var(--border);border-radius:12px;
  background:var(--card);color:inherit;text-decoration:none;transition:border-color .15s,transform .15s}}
.card:hover{{border-color:var(--accent);transform:translateY(-2px)}}
.card .cat{{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--accent);font-weight:600}}
.card h2{{font-size:17px;margin:6px 0}}
.card p{{font-size:14px;margin:0 0 10px;color:var(--muted-foreground);line-height:1.45}}
.card time{{font-size:12px;color:var(--muted-foreground)}}
</style></head>
<body>
<header><h1>Artefatos</h1><p>Coisas feitas com o Hermes: cozinha, casa, música.</p></header>
<div class="filtros"><button class="on" data-f="*">Todos</button>{filtros}</div>
<main class="grade">
{chr(10).join(cards)}
</main>
<script>
document.querySelectorAll('.filtros button').forEach(b=>b.onclick=()=>{{
  document.querySelectorAll('.filtros button').forEach(x=>x.classList.toggle('on',x===b));
  document.querySelectorAll('.card').forEach(c=>c.hidden=!(b.dataset.f==='*'||c.dataset.cat===b.dataset.f));
}});
</script>
</body></html>
"""
    (RAIZ / "index.html").write_text(pagina, encoding="utf-8")


def git_push(msg: str) -> None:
    subprocess.run(["git", "add", "-A"], cwd=RAIZ, check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=RAIZ).returncode == 0:
        print("Nada mudou; sem commit.")
        return
    subprocess.run(["git", "commit", "-m", msg], cwd=RAIZ, check=True)
    subprocess.run(["git", "push"], cwd=RAIZ, check=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    add = sub.add_parser("add")
    add.add_argument("arquivo")
    add.add_argument("--titulo", required=True)
    add.add_argument("--descricao", default="")
    add.add_argument("--categoria", default="Cozinha")
    add.add_argument("--slug")
    add.add_argument("--push", action="store_true")
    ap.add_argument("--push", action="store_true")
    a = ap.parse_args()

    itens = carregar()
    hoje = dt.date.today().isoformat()
    msg = "Reconstrói artefatos"
    if a.cmd == "add":
        slug = a.slug or slugify(a.titulo)
        novo = {
            "slug": slug,
            "titulo": a.titulo,
            "descricao": a.descricao,
            "categoria": a.categoria,
            "origem": a.arquivo,
            "atualizado": hoje,
        }
        itens = [i for i in itens if i["slug"] != slug] + [novo]
        salvar(itens)
        msg = f"Publica {a.titulo}"
    for i in itens:
        construir_artefato(i)
    construir_indice(itens)
    print(f"{len(itens)} artefato(s) construído(s) em {RAIZ}")
    if a.push:
        git_push(msg)


if __name__ == "__main__":
    main()
