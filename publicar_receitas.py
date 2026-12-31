#!/usr/bin/env python3
"""Gera a seção /receitas/ do site a partir do acervo em ~/Documents/Cozinha/receitas.

Publica as receitas FAVORITAS:
  - seções `## ...` de `Receitas recorrentes.md` com `**Status:** favorita` (ou "favorita" no título);
  - todo arquivo .md em `receitas/favoritas/`.

Layout: o da aba Receitas da Ceia (ingredientes com quantidade à direita | passos numerados,
porções ajustáveis) no estilo Quadriculado. Chamado por `publicar.py`; também roda sozinho:
  python3 publicar_receitas.py          # só gera
"""
import html
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ACERVO = Path("~/Documents/Cozinha/receitas").expanduser()
SAIDA = RAIZ / "receitas"
ESTILO = '<meta name="estilo" content="quadriculado">'

# Site é público: estes nomes não podem aparecer (o primeiro nome "Pedro" é aceito).
PRIVADO = re.compile(r"\b(Gabi|Gabriela|Cab[êe]|Chico|M[áa]rcia|[ÉE]merson)\b|\+55|@\w+\.\w+", re.I)
# Fotos de página de livro não vão para o site (direito autoral); só fotos próprias.
FOTO_LIVRO = re.compile(r"-(livro|pagina)", re.I)
EMOJI = re.compile(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")

FRAC = "¼½¾⅓⅔⅛⅜⅝⅞"
NUM = rf"(?:\d+(?:[.,]\d+)?\s?[{FRAC}]?|[{FRAC}])"
UNID = (r"(?:kg|g|mg|ml|l|L|cm|colher(?:es)? de (?:sopa|chá|café)(?: cheias?| rasas?)?|xícaras?|copos?"
        r"|dentes?|pitadas?|maços?|latas?|pedaços?|ramos?|folhas?|filés?|postas?|unidades?|fatias?)")
QTD = re.compile(rf"^({NUM}(?:\s*[–-]\s*{NUM})?\s*{UNID}?)(?=[\s(,]|$)\s*(?:\(([^)]*)\))?\s*(?:de\s+)?(.*)$")


# ----------------------------------------------------------------- leitura

def slugify(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def limpar_titulo(t: str) -> str:
    t = EMOJI.sub("", t)
    t = re.sub(r"\s*—\s*fotos?:.*$", "", t)
    t = re.sub(r"\s*\((?:[^)]*favorit[^)]*)\)", "", t, flags=re.I)
    return re.sub(r"\s{2,}", " ", t).strip()


def tirar_fotos(t: str) -> str:
    """Remove menções a arquivos de foto (`fotos/x.jpg`) do texto exibido."""
    t = re.sub(r"[|—,;]?\s*(?:fotos?(?: d[oa] [\w ]+| de referência)?:?\s*)?`?fotos/[\w.-]+`?"
               r"(?:\s*\([^)]*\))?(?:\s*,\s*`?fotos/[\w.-]+`?(?:\s*\([^)]*\))?)*", "", t, flags=re.I)
    t = re.sub(r"\s*[—|]\s*$", "", t.strip())
    return re.sub(r"\s{2,}", " ", t).strip(" .") + ("." if t.strip().endswith(".") else "")


def inline(t: str) -> str:
    t = html.escape(tirar_fotos(t), quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"`([^`]+)`", r"\1", t)
    return t


def blocos_md(linhas: list[str]) -> str:
    """Markdown mínimo → HTML (parágrafos, listas)."""
    out, lista = [], None
    for ln in linhas + [""]:
        m_ul, m_ol = re.match(r"^\s*[-*]\s+(.*)", ln), re.match(r"^\s*\d+\.\s+(.*)", ln)
        tipo = "ul" if m_ul else "ol" if m_ol else None
        if lista and tipo != lista:
            out.append(f"</{lista}>"); lista = None
        if tipo:
            if not lista:
                out.append(f"<{tipo}>"); lista = tipo
            out.append(f"<li>{inline((m_ul or m_ol).group(1))}</li>")
        elif ln.strip() and ln.strip() != "---":
            out.append(f"<p>{inline(ln.strip())}</p>")
    return "".join(out)


def ingrediente(t: str) -> dict:
    t = t.strip()
    sub = ""
    for m in re.finditer(" — ", t):  # separa a observação final, mas não dentro de parênteses
        if t[:m.start()].count("(") == t[:m.start()].count(")"):
            t, sub = t[:m.start()], t[m.end():]
            break
    m = QTD.match(t)
    if m and m.group(3):
        qtd, par, nome = m.group(1).strip(), m.group(2), m.group(3)
        if par:
            sub = (par + ("; " + sub if sub else ""))
    else:
        qtd, nome = "", t
    nome = nome[:1].upper() + nome[1:]
    return {"nome": inline(nome), "qtd": qtd, "sub": inline(sub) if sub else ""}


def ler_meta(linha: str, meta: dict) -> bool:
    pares = re.findall(r"\*\*([^*:]+):\*\*\s*([^|]*)", linha)
    if not pares or not linha.lstrip().startswith("**"):
        return False
    for k, v in pares:
        meta[k.strip()] = v.strip()
    return True


def porcoes_base(meta: dict, titulo_cru: str, cabecalhos: list[str]) -> tuple[int | None, str]:
    for k in ("Rende", "Serve", "Porções"):
        v = meta.get(k, "")
        m = re.match(r"\s*(\d+)\s*(?:[–-]\s*\d+\s*)?(porç(?:ão|ões)|pessoas?)?", v)
        if m and not re.search(r"\d\s*(g|kg|ml|l|xícara)", v, re.I):
            return int(m.group(1)), "porções"
    for t in [titulo_cru] + cabecalhos:
        m = re.search(r"\((\d+)\s+([a-zçãéê]+)\)", t)
        if m:
            return int(m.group(1)), m.group(2)
    return None, ""


def ler_receita(titulo_cru: str, corpo: list[str], origem: str) -> dict:
    meta, intro, grupos, passos, notas = {}, [], [], [], []
    secao, buf, cabecalhos, viu_preparo = None, [], [], False

    def fechar():
        nonlocal buf
        if secao is None:
            intro.extend(buf)
        else:
            nome = secao
            bul = [l for l in buf if re.match(r"^\s*[-*]\s+", l)]
            num = [l for l in buf if re.match(r"^\s*\d+\.\s+", l)]
            resto = [l for l in buf if l.strip() and l.strip() != "---" and l not in bul and l not in num]
            if re.search(r"modo de preparo|preparo$|^passos", nome, re.I):
                passos.extend(re.sub(r"^\s*\d+\.\s+", "", l) for l in num)
                for l in bul:  # sub-itens viram continuação do passo anterior
                    if passos:
                        passos[-1] += " " + re.sub(r"^\s*[-*]\s+", "", l)
                if resto:
                    notas.append(("", resto))
            elif not viu_preparo and (re.search(r"ingrediente|^para ", nome, re.I)) and bul:
                rotulo = "" if re.search(r"ingrediente", nome, re.I) else nome
                grupos.append({"rotulo": inline(rotulo), "itens": [ingrediente(re.sub(r"^\s*[-*]\s+", "", l)) for l in bul]})
                if resto:
                    notas.append(("", resto))
            else:
                notas.append((nome, [l for l in buf if l.strip()]))
        buf = []

    for ln in corpo:
        h = re.match(r"^#{2,4}\s+(.*)", ln)
        if h:
            fechar()
            secao = h.group(1).strip()
            cabecalhos.append(secao)
            if re.search(r"modo de preparo", secao, re.I):
                viu_preparo = True
            continue
        if secao is None and ler_meta(ln, meta):
            continue
        buf.append(ln)
    fechar()

    texto = "\n".join([titulo_cru] + corpo)
    fotos = [f for f in dict.fromkeys(re.findall(r"fotos/([\w.-]+\.jpe?g)", texto)) if not FOTO_LIVRO.search(f)]
    base, unidade = porcoes_base(meta, titulo_cru, cabecalhos)
    titulo = limpar_titulo(re.sub(r"\s*\(\d+\s+[a-zçãéê]+\)", "", titulo_cru))
    return {
        "slug": slugify(titulo)[:60].strip("-"),
        "titulo": titulo,
        "fonte": inline(meta.pop("Fonte", meta.pop("Autoria", ""))),
        "meta": [(k, inline(v)) for k, v in meta.items() if k not in ("Status", "Foto", "Fotos") and v],
        "intro": blocos_md([l for l in intro if l.strip()]),
        "grupos": grupos,
        "passos": [inline(p) for p in passos],
        "notas": [(inline(t), blocos_md(c)) for t, c in notas if any(x.strip() for x in c)],
        "fotos": fotos,
        "base": base,
        "unidade": unidade,
        "origem": origem,
        "_texto": texto,
    }


def favoritas() -> list[dict]:
    out = []
    rec = ACERVO / "Receitas recorrentes.md"
    if rec.exists():
        partes = re.split(r"(?m)^## (.+)$", rec.read_text(encoding="utf-8"))
        for i in range(1, len(partes), 2):
            titulo, corpo = partes[i], partes[i + 1]
            status = re.search(r"\*\*Status:\*\*\s*([^\n|]*)", corpo)
            if re.search(r"favorit", titulo, re.I) or (status and re.search(r"favorit", status.group(1), re.I)):
                out.append(ler_receita(titulo, corpo.splitlines(), f"{rec.name} › {titulo.strip()}"))
    for arq in sorted((ACERVO / "favoritas").glob("*.md")):
        linhas = arq.read_text(encoding="utf-8").splitlines()
        i = next((n for n, l in enumerate(linhas) if l.startswith("# ")), None)
        titulo = linhas[i][2:] if i is not None else arq.stem
        out.append(ler_receita(titulo, linhas[(i or -1) + 1:], f"favoritas/{arq.name}"))
    # mesma receita nos dois lugares: o arquivo em favoritas/ (mais específico) vence
    vistos = {}
    for r in out:
        vistos[r["slug"]] = r
    return list(vistos.values())


# ----------------------------------------------------------------- saída

CSS = """
.heroi{padding:48px 0 8px}
.heroi h1{margin:0 0 14px}
.heroi .sub p{margin:0 0 8px}
.ficha{display:flex;flex-wrap:wrap;padding:1px 0 0 1px;margin:20px 0 0}
.ficha div{flex:1 1 170px;border:1px solid var(--line);margin:-1px 0 0 -1px;padding:10px 14px;background:var(--panel)}
.ficha dt{font-size:11px;letter-spacing:.2em;text-transform:uppercase;color:var(--fg-3)}
.ficha dd{margin:2px 0 0;color:var(--fg)}
.ficha .larga{flex-basis:100%}
.porcoes{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:28px 0 0;padding:14px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.porcoes .rotulo{margin:0 8px 0 0}
.porcoes button{width:44px;min-height:44px;padding:0;font-size:20px}
.porcoes output{min-width:44px;text-align:center;font-size:26px;color:var(--fg);font-variant-numeric:tabular-nums}
.porcoes .volta{width:auto;padding:0 14px;font-size:12px;margin-left:auto}
.porcoes .volta[hidden]{display:none}
.cols{display:grid;grid-template-columns:minmax(240px,2fr) 3fr;gap:40px;margin-top:28px}
@media (max-width:720px){.cols{grid-template-columns:1fr;gap:28px}}
.cols h2{font-size:12px;letter-spacing:.24em;text-transform:uppercase;color:var(--fg-3);margin:0 0 10px}
.cols h2::before{content:"["}.cols h2::after{content:"]"}
.ing h3{font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:var(--accent);margin:22px 0 4px}
.ing ul{list-style:none;margin:0;padding:0}
.ing li{display:flex;justify-content:space-between;gap:14px;padding:7px 0;border-bottom:1px solid var(--line-2)}
.ing li .q{text-align:right;white-space:nowrap;color:var(--accent);font-variant-numeric:tabular-nums}
.ing li .s{display:block;font-size:13px;color:var(--fg-3)}
.escalado .ing li .s.num{display:none}
.passos ol{list-style:none;margin:0;padding:0;counter-reset:p}
.passos li{counter-increment:p;display:grid;grid-template-columns:44px 1fr;gap:6px;padding:0 0 18px}
.passos li::before{content:counter(p,decimal-leading-zero);color:var(--accent);font-size:13px;padding-top:2px}
.notas{margin-top:40px;display:grid;gap:0;padding:1px 0 0 1px}
.notas section{border:1px solid var(--line);margin:-1px 0 0 -1px;background:var(--panel);padding:16px 18px}
.notas h3{font-size:11px;letter-spacing:.2em;text-transform:uppercase;color:var(--fg-3);margin:0 0 8px}
.notas p{margin:0 0 8px}.notas ul,.notas ol{margin:0;padding-left:18px}
.fotos{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px;margin-top:40px}
.fotos img{width:100%;border:1px solid var(--line);display:block}
.rodape{margin-top:48px;font-size:12px;color:var(--fg-3)}
"""

JS = r"""
const F="¼½¾⅓⅔⅛⅜⅝⅞",FV=[.25,.5,.75,1/3,2/3,.125,.375,.625,.875];
const NUM=new RegExp(`(\\d+(?:[.,]\\d+)?)\\s?([${F}])?|([${F}])`,"g");
function val(a,b,c){let v=a?parseFloat(a.replace(",",".")):0;const fr=b||c;if(fr)v+=FV[F.indexOf(fr)];return v}
function fmt(v,u){
  if(/^(g|ml|mg)$/i.test(u)&&v>=20)return String(Math.round(v/5)*5);
  if(/^(kg|l)$/i.test(u))return (Math.round(v*10)/10).toString().replace(".",",");
  const w=Math.floor(v+1e-9),r=v-w,opts=[[0,""],[.25,"¼"],[1/3,"⅓"],[.5,"½"],[2/3,"⅔"],[.75,"¾"],[1,""]];
  let best=opts[0];for(const o of opts)if(Math.abs(o[0]-r)<Math.abs(best[0]-r))best=o;
  const W=best[0]===1?w+1:w;return (W?String(W):"")+best[1]||"0";
}
function escala(q,f){const u=(q.match(/[a-zA-Zçá]+/)||[""])[0];return q.replace(NUM,(m,a,b,c)=>fmt(val(a,b,c)*f,u)+(a&&!b&&/\s$/.test(m)?" ":""))}
const base=+document.body.dataset.base;let n=base;
function aplica(){
  const f=n/base;document.getElementById("n").textContent=n;
  document.body.classList.toggle("escalado",f!==1);
  document.getElementById("volta").hidden=f===1;
  document.querySelectorAll(".q[data-q]").forEach(e=>e.textContent=f===1?e.dataset.q:escala(e.dataset.q,f));
}
if(base){
  document.getElementById("menos").onclick=()=>{if(n>1){n--;aplica()}};
  document.getElementById("mais").onclick=()=>{if(n<48){n++;aplica()}};
  document.getElementById("volta").onclick=()=>{n=base;aplica()};
}
"""


def pagina_receita(r: dict, tema_js: str, botao_tema: str) -> str:
    e = html.escape
    ficha = "".join(f"<div><dt>{e(k)}</dt><dd>{v}</dd></div>" for k, v in r["meta"])
    if r["fonte"]:
        ficha = f'<div class="larga"><dt>Fonte</dt><dd>{r["fonte"]}</dd></div>' + ficha
    porcoes = ""
    if r["base"]:
        porcoes = (f'<div class="porcoes"><span class="rotulo">{e(r["unidade"].capitalize())}</span>'
                   '<button id="menos" aria-label="Menos">−</button><output id="n">'
                   f'{r["base"]}</output><button id="mais" aria-label="Mais">+</button>'
                   f'<button id="volta" class="volta" hidden>Voltar a {r["base"]}</button></div>')
    grupos = ""
    for g in r["grupos"]:
        itens = "".join(
            f'<li><span>{i["nome"]}'
            + (f'<span class="s{" num" if re.search(r"[0-9" + FRAC + "]", i["sub"]) else ""}">{i["sub"]}</span>' if i["sub"] else "")
            + f'</span><span class="q" data-q="{e(i["qtd"])}">{e(i["qtd"])}</span></li>'
            for i in g["itens"])
        grupos += (f"<h3>{g['rotulo']}</h3>" if g["rotulo"] else "") + f"<ul>{itens}</ul>"
    passos = "".join(f"<li><span>{p}</span></li>" for p in r["passos"])
    notas = "".join(f"<section>{f'<h3>{t}</h3>' if t else '<h3>Nota</h3>'}{c}</section>" for t, c in r["notas"])
    fotos = "".join(f'<img src="{e(f)}" alt="{e(r["titulo"])}" loading="lazy">' for f in r["fotos"])
    return f"""<!doctype html>
<html lang="pt-br"><head><meta charset="utf-8">{ESTILO}
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(r["titulo"])} · Receitas</title>
<link rel="preload" href="../../assets/fontes/DepartureMono-Regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="../../assets/estilo.css">{tema_js}
<style>{CSS}</style></head>
<body data-base="{r["base"] or 0}">
<nav class="ha-nav"><div class="ha-lado"><a class="botao" href="../">← Receitas</a></div>
<div class="ha-titulo">{e(r["titulo"])}</div><div class="ha-lado">{botao_tema}</div></nav>
<header class="heroi"><div class="rotulo">Receita · Favorita</div><h1>{e(r["titulo"])}</h1>
<div class="sub">{r["intro"]}</div><dl class="ficha">{ficha}</dl></header>
{porcoes}
<main class="cols">
<div class="ing"><h2>Ingredientes</h2>{grupos}</div>
<div class="passos"><h2>Modo de preparo</h2><ol>{passos}</ol></div>
</main>
{f'<div class="notas">{notas}</div>' if notas else ""}
{f'<div class="fotos">{fotos}</div>' if fotos else ""}
<p class="rodape">Do acervo de receitas favoritas do Pedro. Receitas de livro aparecem com crédito à obra original.</p>
<script>{JS}</script>
</body></html>
"""


def pagina_indice(rs: list[dict], tema_js: str, botao_tema: str) -> str:
    e = html.escape
    cards = "".join(
        f'<a class="card" href="{r["slug"]}/" data-busca="{e((r["titulo"] + " " + re.sub("<[^>]+>", "", r["fonte"])).lower())}">'
        f'<div class="card-topo"><span class="rotulo">Favorita</span><span class="num">{n:02d}</span></div>'
        f'<h3>{e(r["titulo"])}</h3><p>{re.sub("<[^>]+>", "", r["fonte"]) or "Receita da casa"}</p>'
        f'<div class="card-pe"><span>{len(r["passos"])} passos</span><span class="abrir">Abrir →</span></div></a>'
        for n, r in enumerate(rs, 1))
    return f"""<!doctype html>
<html lang="pt-br"><head><meta charset="utf-8">{ESTILO}
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Receitas</title>
<link rel="preload" href="../assets/fontes/DepartureMono-Regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="../assets/estilo.css">{tema_js}
<style>
.heroi{{padding:72px 0 40px}}.heroi h1{{margin:0 0 16px}}.heroi .sub{{margin:0}}
.barra{{display:flex;justify-content:space-between;align-items:end;gap:12px;flex-wrap:wrap;border-bottom:1px solid var(--line);padding-bottom:12px;margin-bottom:20px}}
.barra input{{font:inherit;font-size:15px;color:var(--fg);background:var(--panel);border:1px solid var(--line);padding:10px 12px;min-height:44px;width:min(360px,100%)}}
.contagem{{font-size:12px;letter-spacing:.16em;text-transform:uppercase;color:var(--fg-3)}}
.grade{{display:grid;grid-template-columns:1fr;padding:1px 0 0 1px}}
@media (min-width:640px){{.grade{{grid-template-columns:repeat(2,1fr)}}}}
@media (min-width:980px){{.grade{{grid-template-columns:repeat(3,1fr)}}}}
.card{{display:flex;flex-direction:column;min-height:200px;padding:18px 20px;border:1px solid var(--line);margin:-1px 0 0 -1px;background:var(--panel);color:inherit;text-decoration:none;transition:background .15s var(--ease)}}
.card:hover{{background:var(--surface-2)}}.card:hover .abrir{{color:var(--accent)}}
.card-topo{{display:flex;justify-content:space-between;align-items:baseline}}
.card .rotulo{{margin:0;color:var(--mint-ink)}}.card .num{{font-size:12px;color:var(--fg-3)}}
.card h3{{font-size:20px;line-height:1.25;margin:22px 0 8px}}
.card p{{font-size:14px;color:var(--fg-3);margin:0 0 18px;flex:1}}
.card-pe{{display:flex;justify-content:space-between;font-size:12px;color:var(--fg-3);letter-spacing:.08em;text-transform:uppercase}}
.card[hidden]{{display:none}}
</style></head>
<body>
<nav class="ha-nav"><div class="ha-lado"><a class="botao" href="../">← Artefatos</a></div>
<div class="ha-titulo">Receitas</div><div class="ha-lado">{botao_tema}</div></nav>
<header class="heroi"><div class="rotulo">Cozinha</div><h1>Receitas</h1>
<p class="sub">As favoritas da casa: de livros da estante e adaptações próprias, com porções ajustáveis.</p></header>
<div class="barra"><input id="busca" type="search" placeholder="Buscar receita ou livro" aria-label="Buscar">
<span class="contagem" id="contagem">{len(rs):02d} receitas</span></div>
<main class="grade">{cards}</main>
<script>
document.getElementById('busca').oninput=ev=>{{const q=ev.target.value.toLowerCase().trim();let n=0;
document.querySelectorAll('.card').forEach(c=>{{const v=!q||c.dataset.busca.includes(q);c.hidden=!v;n+=v}});
document.getElementById('contagem').textContent=String(n).padStart(2,'0')+' receitas';}};
</script>
</body></html>
"""


def copiar_foto(nome: str, destino: Path) -> bool:
    origem = ACERVO / "fotos" / nome
    if not origem.exists():
        print(f"[receitas] foto não encontrada: {nome}")
        return False
    try:
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(origem))
        im.thumbnail((1400, 1400))
        im.convert("RGB").save(destino / nome, "JPEG", quality=82)  # sem EXIF: tira GPS da casa
        return True
    except ImportError:
        print(f"[receitas] sem Pillow: foto {nome} não publicada (não dá para limpar o GPS)")
        return False


def construir(tema_js: str, botao_tema: str) -> list[dict]:
    rs = favoritas()
    bloqueadas = []
    for r in rs:
        m = PRIVADO.search(r["_texto"])
        if m:
            bloqueadas.append(r)
            print(f"[receitas] NÃO publicada (dado pessoal: {m.group(0)!r}): {r['origem']}")
    rs = [r for r in rs if r not in bloqueadas]
    if SAIDA.exists():
        shutil.rmtree(SAIDA)
    SAIDA.mkdir()
    for r in rs:
        d = SAIDA / r["slug"]
        d.mkdir()
        r["fotos"] = [f for f in r["fotos"] if copiar_foto(f, d)]
        (d / "index.html").write_text(pagina_receita(r, tema_js, botao_tema), encoding="utf-8")
    (SAIDA / "index.html").write_text(pagina_indice(rs, tema_js, botao_tema), encoding="utf-8")
    (SAIDA / "receitas.json").write_text(json.dumps(
        [{"slug": r["slug"], "titulo": r["titulo"], "origem": r["origem"]} for r in rs],
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[receitas] {len(rs)} receita(s) favorita(s) em {SAIDA}")
    return rs


if __name__ == "__main__":
    sys.path.insert(0, str(RAIZ))
    from publicar import TEMA_JS, BOTAO_TEMA
    construir(TEMA_JS.replace("../", ""), BOTAO_TEMA)
