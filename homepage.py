"""Homepage do site: cara de revista, organizada por categorias.

Cada item publicado é tratado como um "artigo interativo" dentro de uma categoria.
Não há a palavra "artefatos" em lugar nenhum visível. O destaque (herói) é o item com
"destaque": true no manifesto, ou o mais recente. Capas = screenshots gerados por
capas.py (assets/capas/<slug>.jpg); sem capa, entra uma placa hachurada.
"""
import html
import re
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

# Ordem = ordem no menu e na página. Categoria sem conteúdo não aparece.
CATEGORIAS = [
    ("Receitas", "As favoritas da casa: de livros da estante e adaptações próprias, com porções ajustáveis."),
    ("Fermentação", "O que fermentar, quando e por quê, com preço e safra da semana."),
    ("Cardápios", "Menus para ocasiões, com convidados, compras e plano do dia."),
    ("Técnicas", "Por que cada técnica funciona e que trocas dão certo."),
    ("Casa", "Rotinas e ferramentas da casa."),
    ("Clima", "Como o tempo mudou por aqui, mês a mês."),
    ("Estúdio", "Patches, módulos e processo no estúdio."),
]
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()


def slug(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def data(iso: str) -> str:
    try:
        a, m, d = iso.split("-")
        return f"{int(d)} {MESES[int(m) - 1]} {a}"
    except Exception:
        return iso


def capa(slug_: str, n: int, prefixo: str = "") -> str:
    arq = RAIZ / "assets" / "capas" / f"{slug_}.jpg"
    if arq.exists():
        return f'<div class="capa"><img src="{prefixo}assets/capas/{slug_}.jpg" alt="" loading="lazy"></div>'
    return f'<div class="capa vazia"><span>{n:02d}</span></div>'


def card(href, rotulo, titulo, desc, pe, capa_html, extra=""):
    e = html.escape
    return (f'<a class="card{extra}" href="{href}">{capa_html}<div class="info">'
            f'<span class="rotulo">{e(rotulo)}</span><h3>{e(titulo)}</h3><p>{e(desc)}</p>'
            f'<div class="card-pe"><span>{pe}</span><span class="abrir">Abrir →</span></div></div></a>')


CSS = """
body{max-width:1240px}
.ha-links{display:none;align-items:stretch}
.ha-links a{display:flex;align-items:center;padding:0 16px;color:var(--fg-2);text-decoration:none;font-size:13px;
  letter-spacing:.14em;text-transform:uppercase;border-left:1px solid var(--line)}
.ha-links a:last-child{border-right:1px solid var(--line)}
.ha-links a:hover{color:var(--fg);background:var(--surface)}
@media (min-width:860px){.ha-links{display:flex}.ha-nav .ha-titulo{display:none}}
.cats{display:flex;gap:8px;overflow-x:auto;padding:12px 0;margin:0;border-bottom:1px solid var(--line);scrollbar-width:none}
.cats::-webkit-scrollbar{display:none}
.cats a{flex:none}
@media (min-width:860px){.cats{display:none}}

.destaque{display:grid;grid-template-columns:1fr 1.25fr;margin:40px 0 0;padding:1px 0 0 1px}
.destaque > *{border:1px solid var(--line);margin:-1px 0 0 -1px;background:var(--panel)}
.destaque .txt{padding:36px 36px 30px;display:flex;flex-direction:column;gap:18px}
.destaque .rotulo{margin:0;color:var(--accent)}
.destaque h1{margin:0;font-size:clamp(30px,3.5vw,48px);text-wrap:balance}
.destaque p{margin:0;font-size:17px;color:var(--fg-2);max-width:48ch}
.destaque .meta{display:flex;gap:0;padding:1px 0 0 1px;flex-wrap:wrap;margin-top:auto}
.destaque .meta span{border:1px solid var(--line);margin:-1px 0 0 -1px;padding:8px 12px;font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:var(--fg-3)}
.destaque .acoes{display:flex;gap:10px;flex-wrap:wrap}
.destaque a.fig{display:block;position:relative;min-height:340px;overflow:hidden}
.destaque a.fig img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:top left;transition:transform .4s var(--ease)}
.destaque a.fig:hover img{transform:scale(1.02)}
@media (max-width:860px){.destaque{grid-template-columns:1fr;margin-top:20px}.destaque .txt{padding:22px 20px}.destaque a.fig{min-height:220px;order:-1}}

.cat{margin-top:72px;scroll-margin-top:calc(var(--ha-nav-h,0px) + 16px)}
.cat-cab{display:flex;justify-content:space-between;align-items:end;gap:16px;flex-wrap:wrap;
  padding-bottom:14px;margin-bottom:20px;border-bottom:1px solid var(--line)}
.cat-cab .rotulo{margin:0}
.cat-cab h2{margin:6px 0 6px;font-size:clamp(26px,3.6vw,40px);text-transform:uppercase}
.cat-cab p{margin:0;color:var(--fg-3);max-width:60ch}
.grade{display:grid;grid-template-columns:1fr;gap:16px}
@media (min-width:640px){.grade{grid-template-columns:repeat(2,1fr)}}
@media (min-width:980px){.grade{grid-template-columns:repeat(3,1fr)}}
.card{display:flex;flex-direction:column;border:1px solid var(--line);background:var(--panel);color:inherit;text-decoration:none;transition:border-color .15s var(--ease)}
.card:hover{border-color:var(--fg)}.card:hover .abrir{color:var(--accent)}
.capa{aspect-ratio:16/10;border-bottom:1px solid var(--line);overflow:hidden;background:var(--bg)}
.capa img{width:100%;height:100%;object-fit:cover;object-position:top left;display:block}
.capa.vazia{display:flex;align-items:flex-end;padding:16px 18px;
  background:repeating-linear-gradient(45deg,color-mix(in srgb,var(--mint) 14%,transparent) 0 2px,transparent 2px 14px)}
.capa.vazia span{font-size:64px;line-height:.9;color:var(--mint-ink)}
.info{padding:16px 18px;display:flex;flex-direction:column;flex:1}
.info .rotulo{margin:0;color:var(--accent)}
.receitas .info .rotulo{color:var(--mint-ink)}
.info h3{font-size:19px;line-height:1.25;margin:10px 0 6px}
.info p{font-size:14px;color:var(--fg-3);margin:0 0 16px;flex:1}
.card-pe{display:flex;justify-content:space-between;gap:10px;font-size:12px;color:var(--fg-3);letter-spacing:.06em;text-transform:uppercase}
/* categoria com um artigo só: cartão horizontal largo */
@media (min-width:760px){
  .grade.um{grid-template-columns:1fr}
  .grade.um .card{display:grid;grid-template-columns:1.3fr 1fr}
  .grade.um .capa{aspect-ratio:auto;min-height:280px;border-bottom:0;border-right:1px solid var(--line)}
  .grade.um .info{padding:28px 30px}.grade.um h3{font-size:26px;margin-top:16px}.grade.um p{font-size:15px}
}
.rodape{margin-top:96px;padding:28px 0;border-top:1px solid var(--line);display:flex;justify-content:space-between;gap:20px;flex-wrap:wrap;font-size:12px;color:var(--fg-3)}
.rodape nav{display:flex;gap:16px;flex-wrap:wrap}
.rodape a{color:var(--fg-2);text-decoration:none;text-transform:uppercase;letter-spacing:.12em}
.rodape a:hover{color:var(--fg)}
"""


def construir(itens: list, receitas: list, tema_js: str, botao_tema: str) -> None:
    e = html.escape
    por_cat = {}
    for i in itens:
        por_cat.setdefault(i.get("categoria", "Outros"), []).append(i)
    conhecidas = [c for c, _ in CATEGORIAS]
    for c in por_cat:
        if c not in conhecidas:
            print(f"[home] categoria desconhecida '{c}': adicione em homepage.CATEGORIAS")
    descr = dict(CATEGORIAS)
    ordem = conhecidas + [c for c in por_cat if c not in conhecidas]

    destaque = next((i for i in itens if i.get("destaque")), None) or max(itens, key=lambda x: x.get("atualizado", ""), default=None)
    ativas = [c for c in ordem if (c == "Receitas" and receitas) or por_cat.get(c)]

    def href_cat(c):
        if c == "Receitas":
            return "receitas/"
        resto = [i for i in por_cat.get(c, []) if i is not destaque]
        return f"#{slug(c)}" if resto else "#destaque"

    links = "".join(f'<a href="{href_cat(c)}">{e(c)}</a>' for c in ativas)
    chips = "".join(f'<a class="botao" href="{href_cat(c)}">{e(c)}</a>' for c in ativas)

    heroi = ""
    if destaque:
        c = destaque.get("categoria", "")
        figura = (f'<a class="fig" href="{destaque["slug"]}/" aria-hidden="true" tabindex="-1">'
                  f'<img src="assets/capas/{destaque["slug"]}.jpg" alt=""></a>'
                  if (RAIZ / "assets" / "capas" / f'{destaque["slug"]}.jpg').exists() else
                  f'<a class="fig capa vazia" href="{destaque["slug"]}/"><span>01</span></a>')
        heroi = (f'<header class="destaque" id="destaque"><div class="txt">'
                 f'<span class="rotulo">Destaque · {e(c)}</span><h1>{e(destaque["titulo"])}</h1>'
                 f'<p>{e(destaque.get("descricao", ""))}</p>'
                 f'<div class="acoes"><a class="botao primario" href="{destaque["slug"]}/">Abrir →</a></div>'
                 f'<div class="meta"><span>Artigo interativo</span><span>{data(destaque.get("atualizado", ""))}</span></div>'
                 f'</div>{figura}</header>')

    secoes = []
    n = 1
    for c in ativas:
        if c == "Receitas":
            cards = "".join(
                card(f'receitas/{r["slug"]}/', "Receita favorita", r["titulo"],
                     re.split(r"\s*[(—|]", re.sub("<[^>]+>", "", r["fonte"]), 1)[0].strip() or "Receita da casa",
                     __import__("publicar_receitas").resumo(r),
                     (f'<div class="capa"><img src="receitas/{r["slug"]}/{e(r["fotos"][0])}" alt="" loading="lazy"></div>'
                      if r["fotos"] else f'<div class="capa vazia"><span>{k:02d}</span></div>'))
                for k, r in enumerate(receitas[:6], 1))
            botao = f'<a class="botao" href="receitas/">Todas as {len(receitas)} receitas →</a>'
            classe = " receitas"
        else:
            arts = [i for i in por_cat[c] if i is not destaque]
            if not arts:
                continue
            arts.sort(key=lambda x: x.get("atualizado", ""), reverse=True)
            cards = "".join(card(f'{i["slug"]}/', "Artigo interativo", i["titulo"], i.get("descricao", ""),
                                 data(i.get("atualizado", "")), capa(i["slug"], n + k)) for k, i in enumerate(arts))
            n += len(arts)
            botao, classe = "", ""
        um = " um" if len(re.findall(r'<a class="card[ "]', cards)) == 1 else ""
        secoes.append(
            f'<section class="cat{classe}" id="{slug(c)}"><div class="cat-cab"><div>'
            f'<span class="rotulo">Categoria</span><h2>{e(c)}</h2><p>{e(descr.get(c, ""))}</p></div>{botao}</div>'
            f'<div class="grade{um}">{cards}</div></section>')

    pagina = f"""<!doctype html>
<html lang="pt-br"><head><meta charset="utf-8">
<meta name="estilo" content="quadriculado">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pedro · cozinha, casa e estúdio</title>
<meta name="description" content="Receitas, fermentação, cardápios e técnicas, em artigos interativos.">
<link rel="preload" href="assets/fontes/DepartureMono-Regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/estilo.css">
{tema_js}
<style>{CSS}</style></head>
<body>
<nav class="ha-nav"><div class="ha-lado"><a class="ha-logo" href="./"><i></i>Pedro</a></div>
<div class="ha-links">{links}</div><div class="ha-lado">{botao_tema}</div></nav>
<div class="cats">{chips}</div>
{heroi}
{''.join(secoes)}
<footer class="rodape"><nav>{links}</nav>
<span>Artigos interativos feitos com o Hermes · fonte Departure Mono (OFL)</span></footer>
</body></html>
"""
    (RAIZ / "index.html").write_text(pagina, encoding="utf-8")
