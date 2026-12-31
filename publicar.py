#!/usr/bin/env python3
"""Publica artefatos HTML do Hermes no site pedro-artefatos (GitHub Pages).

Uso:
  python3 publicar.py                      # reconstrói tudo a partir de artefatos.json
  python3 publicar.py --push               # reconstrói, faz commit e push
  python3 publicar.py add ARQUIVO.html --titulo "..." --descricao "..." \
      [--categoria Cozinha] [--slug meu-slug] [--push]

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
    "<script>(function(){var t=localStorage.getItem('tema')||'escuro';"
    "document.documentElement.dataset.tema=t;})();"
    "function haTema(){var r=document.documentElement,t=r.dataset.tema==='claro'?'escuro':'claro';"
    "r.dataset.tema=t;localStorage.setItem('tema',t);}</script>"
)
BOTAO_TEMA = (
    '<button class="ha-tema" onclick="haTema()" aria-label="Alternar tema claro/escuro" title="Tema">'
    '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.25" fill="none" stroke="currentColor" stroke-width="1.5"/>'
    '<path d="M8 1.75a6.25 6.25 0 0 0 0 12.5z" fill="currentColor"/></svg></button>'
)


def injetar(fonte: str, titulo: str) -> str:
    if MARCA in fonte:
        return fonte
    cabeca = (
        f'{MARCA}<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<link rel="preload" href="../assets/fontes/DepartureMono-Regular.woff2" as="font" type="font/woff2" crossorigin>'
        '<link rel="stylesheet" href="../assets/estilo.css">' + TEMA_JS
    )
    nav = (
        '<nav class="ha-nav"><div class="ha-lado"><a class="botao" href="../">← Artefatos</a></div>'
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
    html_ = religar(injetar(origem.read_text(encoding="utf-8"), item["titulo"]), itens)
    destino.write_text(html_, encoding="utf-8")


def construir_indice(itens: list, secoes: list | None = None) -> None:
    secoes = secoes or []
    cats = sorted({i.get("categoria", "Outros") for i in itens + secoes})
    cards = []
    for s_ in secoes:  # seções (ex.: /receitas/) vêm primeiro, com destaque
        cat = html.escape(s_.get("categoria", "Outros"))
        cards.append(
            f'<a class="card secao" href="{s_["slug"]}/" data-cat="{cat}">'
            f'<div class="card-topo"><span class="rotulo">Seção · {cat}</span></div>'
            f'<h3>{html.escape(s_["titulo"])}</h3>'
            f'<p>{html.escape(s_.get("descricao", ""))}</p>'
            f'<div class="card-pe"><span>{s_["n"]} receitas</span><span class="abrir">Abrir →</span></div></a>'
        )
    for n, i in enumerate(sorted(itens, key=lambda x: x.get("atualizado", ""), reverse=True), 1):
        cat = html.escape(i.get("categoria", "Outros"))
        cards.append(
            f'<a class="card" href="{i["slug"]}/" data-cat="{cat}">'
            f'<div class="card-topo"><span class="rotulo">{cat}</span><span class="num">{n:02d}</span></div>'
            f'<h3>{html.escape(i["titulo"])}</h3>'
            f'<p>{html.escape(i.get("descricao", ""))}</p>'
            f'<div class="card-pe"><time>{html.escape(i.get("atualizado", ""))}</time><span class="abrir">Abrir →</span></div></a>'
        )
    filtros = "".join(
        f'<button data-f="{html.escape(c)}">{html.escape(c)}</button>' for c in cats
    )
    pagina = f"""<!doctype html>
<html lang="pt-br"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Artefatos</title>
<link rel="preload" href="assets/fontes/DepartureMono-Regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/estilo.css">
{TEMA_JS}
<style>
.heroi{{padding:72px 0 40px}}
.heroi h1{{margin:0 0 16px}}
.heroi .sub{{margin:0}}
.barra-filtros{{display:flex;justify-content:space-between;align-items:end;gap:12px;flex-wrap:wrap;
  border-bottom:1px solid var(--line);padding-bottom:12px;margin-bottom:20px}}
.filtros{{display:flex;gap:8px;flex-wrap:wrap}}
.contagem{{font-size:12px;letter-spacing:.16em;text-transform:uppercase;color:var(--fg-3)}}
.grade{{display:grid;gap:0;grid-template-columns:1fr;padding:1px 0 0 1px}}
@media (min-width:640px){{.grade{{grid-template-columns:repeat(2,1fr)}}}}
@media (min-width:980px){{.grade{{grid-template-columns:repeat(3,1fr)}}}}
.card{{display:flex;flex-direction:column;min-height:220px;padding:18px 20px;
  border:1px solid var(--line);margin:-1px 0 0 -1px;
  background:var(--panel);color:inherit;text-decoration:none;
  transition:background .15s var(--ease)}}
.card:hover{{background:var(--surface-2)}}
.card:hover .abrir{{color:var(--accent)}}
.card-topo{{display:flex;justify-content:space-between;align-items:baseline}}
.card .rotulo{{margin:0;color:var(--accent)}}
.card .num{{font-size:12px;color:var(--fg-3)}}
.card h3{{font-size:20px;line-height:1.25;margin:22px 0 8px}}
.card p{{font-size:14px;color:var(--fg-3);margin:0 0 18px;flex:1}}
.card-pe{{display:flex;justify-content:space-between;font-size:12px;color:var(--fg-3);letter-spacing:.08em;text-transform:uppercase}}
.card[hidden]{{display:none}}
.card.secao{{background:color-mix(in srgb,var(--mint) 7%,var(--panel))}}
.card.secao .rotulo{{color:var(--mint-ink)}}
footer{{margin-top:48px;font-size:12px;color:var(--fg-3)}}
</style></head>
<body>
<nav class="ha-nav"><div class="ha-lado"><a class="ha-logo" href="./"><i></i>Pedro</a></div>
<div class="ha-titulo">Artefatos</div><div class="ha-lado">{BOTAO_TEMA}</div></nav>
<header class="heroi">
<div class="rotulo">Feito com o Hermes</div>
<h1>Artefatos</h1>
<p class="sub">Calendários, cadernos e ferramentas da cozinha, da casa e do estúdio.</p>
</header>
<div class="barra-filtros">
<div class="filtros"><button class="on" data-f="*">Todos</button>{filtros}</div>
<span class="contagem" id="contagem">{len(itens)+len(secoes):02d} itens</span>
</div>
<main class="grade">
{chr(10).join(cards)}
</main>
<footer>Fonte: Departure Mono (Helena Zhang, OFL). Estilo inspirado em honcho.dev.</footer>
<script>
document.querySelectorAll('.filtros button').forEach(b=>b.onclick=()=>{{
  document.querySelectorAll('.filtros button').forEach(x=>x.classList.toggle('on',x===b));
  let n=0;document.querySelectorAll('.card').forEach(c=>{{const v=b.dataset.f==='*'||c.dataset.cat===b.dataset.f;c.hidden=!v;n+=v}});
  document.getElementById('contagem').textContent=String(n).padStart(2,'0')+' itens';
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
        garantir_estilo(Path(a.arquivo).expanduser(), novo)  # antes de salvar: não suja o manifesto
        salvar(itens)
        msg = f"Publica {a.titulo}"
    for i in itens:
        construir_artefato(i, itens)
    import publicar_receitas
    rs = publicar_receitas.construir(TEMA_JS.replace("../", "../../"), BOTAO_TEMA)
    secoes = [{"slug": "receitas", "titulo": "Receitas", "categoria": "Cozinha", "n": len(rs),
               "descricao": "As favoritas da casa, com porções ajustáveis.", "atualizado": hoje}] if rs else []
    construir_indice(itens, secoes)
    print(f"{len(itens)} artefato(s) construído(s) em {RAIZ}")
    if a.push:
        git_push(msg)


if __name__ == "__main__":
    main()