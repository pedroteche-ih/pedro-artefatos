#!/usr/bin/env python3
"""Publica os artigos interativos do Hermes no site (GitHub Pages).

Uso:
  python3 publicar.py                      # reconstrói tudo a partir de artefatos.json
  python3 publicar.py --push               # reconstrói, faz commit e push
  python3 publicar.py add ARQUIVO.html --titulo "..." --descricao "..." \
      --categoria Fermentação [--slug meu-slug] [--push]

A homepage (homepage.py) organiza tudo por categoria; capas.py tira as capas.

Cada artefato vira <slug>/index.html: o HTML original recebe viewport,
a assets/estilo.css (sistema Quadriculado, com aliases das variáveis do frame do Hermes)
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
from urllib.parse import quote

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
MANIFESTO = RAIZ / "artefatos.json"
MARCA = "<!-- pedro-artefatos -->"
ESTILO = '<meta name="estilo" content="quadriculado">'  # todo artefato publicado precisa declarar


def slugify(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def carregar() -> list:
    return json.loads(MANIFESTO.read_text(encoding="utf-8")) if MANIFESTO.exists() else []


def salvar(itens: list) -> None:
    MANIFESTO.write_text(json.dumps(itens, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


TEMA_JS = (
    "<script>(function(){var t=localStorage.getItem('tema')||'escuro',r=document.documentElement;"
    "r.dataset.tema=t;if(location.hash==='#capa')r.classList.add('modo-capa');})();"
    "function haTema(){var r=document.documentElement,t=r.dataset.tema==='claro'?'escuro':'claro';"
    "r.dataset.tema=t;localStorage.setItem('tema',t);}</script>"
)
BOTAO_TEMA = (
    '<button class="ha-tema" onclick="haTema()" aria-label="Alternar tema claro/escuro" title="Tema">'
    '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.25" fill="none" stroke="currentColor" stroke-width="1.5"/>'
    '<path d="M8 1.75a6.25 6.25 0 0 0 0 12.5z" fill="currentColor"/></svg></button>'
)


def injetar(fonte: str, titulo: str, categoria: str = "") -> str:
    if MARCA in fonte:
        return fonte
    cabeca = (
        f'{MARCA}<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<link rel="preload" href="../assets/fontes/DepartureMono-Regular.woff2" as="font" type="font/woff2" crossorigin>'
        '<link rel="stylesheet" href="../assets/estilo.css">' + TEMA_JS
    )
    nav = (
        f'<nav class="ha-nav"><div class="ha-lado"><a class="botao" href="../{"#" + slugify(categoria) if categoria else ""}">← {html.escape(categoria or "Início")}</a></div>'
        f'<div class="ha-titulo">{html.escape(titulo)}</div>'
        f'<div class="ha-lado">{BOTAO_TEMA}</div></nav>'
    )
    if re.search(r"<head[^>]*>", fonte, re.I):
        # charset precisa vir primeiro: injeta logo depois dele se existir
        m = re.search(r"<meta[^>]+charset[^>]*>", fonte, re.I)
        if m:
            fonte = fonte[: m.end()] + cabeca + fonte[m.end():]
        else:
            fonte = re.sub(r"(<head[^>]*>)", lambda mm: mm.group(1) + cabeca, fonte, count=1, flags=re.I)
        if fonte.lower().count('name="viewport"') > 1:
            fonte = fonte.replace('<meta name="viewport" content="width=device-width,initial-scale=1">', "", 1)
    else:
        fonte = (f"<!doctype html><html><head><meta charset='utf-8'>{cabeca}"
                 f"<title>{html.escape(titulo)}</title></head><body>{fonte}</body></html>")
    if re.search(r"<body[^>]*>", fonte, re.I):
        fonte = re.sub(r"(<body[^>]*>)", lambda mm: mm.group(1) + nav, fonte, count=1, flags=re.I)
    return fonte


def religar(fonte: str, itens: list) -> str:
    """Links entre artefatos apontam para o arquivo local (ex.: "Caderno%20de%20...html").
    No site, cada um vive em ../<slug>/: reescreve os hrefs dos que estão publicados."""
    for outro in itens:
        nome = Path(outro["origem"]).expanduser().name
        for forma in {nome, quote(nome), quote(nome, safe="")}:
            fonte = fonte.replace(f'href="{forma}"', f'href="../{outro["slug"]}/"')
    return fonte


def garantir_estilo(origem: Path, item: dict) -> None:
    """Regra do site: todo artefato publicado segue o estilo Quadriculado.
    Converte automaticamente quando o artefato usa os tokens da cozinha;
    caso contrário recusa a publicação."""
    fonte = origem.read_text(encoding="utf-8")
    if ESTILO in fonte:
        return
    import quadricular
    if quadricular.usa_tokens_cozinha(fonte):
        print(f"[estilo] {origem.name} não estava no Quadriculado: convertendo (backup .bak-quadriculado)")
        quadricular.converter(origem, f'{item.get("categoria", "Artefato")}')
        return
    sys.exit(
        f"[estilo] {origem.name} não segue o estilo Quadriculado e não dá para converter automaticamente.\n"
        "Refaça o artefato seguindo ESTILO.md (use as variáveis de assets/estilo.css e declare "
        f"{ESTILO} no <head>) e publique de novo."
    )


def avisos(fonte: str, nome: str) -> None:
    visivel = re.sub(r"<script.*?</script>", "", fonte, flags=re.S | re.I)  # dados no JS podem ter emoji filtrado
    emoji = set(re.findall(r"[\U0001F300-\U0001FAFF]", visivel))
    if emoji:
        print(f"[aviso] {nome}: emoji usado como sinal visual ({''.join(sorted(emoji))}); prefira quadradinhos coloridos.")
    for m in set(re.findall(r"font-family\s*:\s*([^;}\"]+)", fonte)):
        if "var(" not in m and "Departure" not in m and "mono" not in m.lower():
            print(f"[aviso] {nome}: fonte fora do sistema: {m.strip()[:60]}")


def construir_artefato(item: dict, itens: list) -> None:
    origem = Path(item["origem"]).expanduser()
    if not origem.exists():
        sys.exit(f"Origem não encontrada: {origem}")
    garantir_estilo(origem, item)
    avisos(origem.read_text(encoding="utf-8"), origem.name)
    destino = RAIZ / item["slug"] / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    html_ = religar(injetar(origem.read_text(encoding="utf-8"), item["titulo"], item.get("categoria", "")), itens)
    destino.write_text(html_, encoding="utf-8")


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
    add.add_argument("--categoria", required=True, help="uma de homepage.CATEGORIAS (ex.: Fermentação, Cardápios, Técnicas, Casa, Estúdio)")
    add.add_argument("--slug")
    add.add_argument("--push", action="store_true")
    ap.add_argument("--push", action="store_true")
    a = ap.parse_args()

    itens = carregar()
    hoje = dt.date.today().isoformat()
    msg = "Reconstrói o site"
    if a.cmd == "add":
        import homepage
        if a.categoria not in [c for c, _ in homepage.CATEGORIAS]:
            sys.exit(f"Categoria '{a.categoria}' não existe. Use uma de: {', '.join(c for c, _ in homepage.CATEGORIAS)}")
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
        garantir_estilo(Path(a.arquivo).expanduser(), novo)  # antes de salvar: não suja o manifesto
        salvar(itens)
        msg = f"Publica {a.titulo}"
    for i in itens:
        construir_artefato(i, itens)
    import publicar_receitas, capas, homepage
    rs = publicar_receitas.construir(TEMA_JS, BOTAO_TEMA)
    capas.gerar(itens)
    homepage.construir(itens, rs, TEMA_JS, BOTAO_TEMA)
    print(f"{len(itens)} artefato(s) construído(s) em {RAIZ}")
    if a.push:
        git_push(msg)


if __name__ == "__main__":
    main()