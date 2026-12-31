#!/usr/bin/env python3
"""Gera a seção /receitas/ do site a partir do acervo em ~/Documents/Cozinha/receitas.

Publica as receitas FAVORITAS:
  - seções `## ...` de `Receitas recorrentes.md` com `**Status:** favorita` (ou "favorita" no título);
  - todo arquivo .md em `receitas/favoritas/`.

Layout: inspirado em lemonandolives.com (herói texto | imagem, números da receita, ficha lateral
fixa com ingredientes e porções ajustáveis, coluna principal com preparo e notas) no estilo Quadriculado. Chamado por `publicar.py`; também roda sozinho:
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
/* Layout inspirado em lemonandolives.com: herói dividido (texto | imagem), números da receita,
   ficha lateral fixa (ingredientes) + coluna principal (preparo e notas). Estilo Quadriculado. */
.heroi{display:grid;grid-template-columns:1.45fr 1fr;margin:28px 0 0;padding:1px 0 0 1px}
.heroi > *{border:1px solid var(--line);margin:-1px 0 0 -1px;background:var(--panel)}
.heroi .txt{padding:40px 40px 32px;display:flex;flex-direction:column;gap:22px}
.heroi .topo{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.heroi .topo .rotulo{margin:0;color:var(--mint-ink)}
.heroi h1{margin:0;font-size:clamp(32px,4.6vw,60px)}
.heroi h1.longo{font-size:clamp(28px,3.4vw,44px)}
.heroi .lead{font-size:17px;color:var(--fg-2);max-width:56ch}
.heroi .lead p{margin:0 0 8px}
.numeros{display:flex;gap:0;padding:1px 0 0 1px;flex-wrap:wrap}
.numeros div{flex:0 1 auto;min-width:120px;border:1px solid var(--line);margin:-1px 0 0 -1px;padding:10px 14px}\n@media (max-width:820px){.numeros div{flex:1 1 0}}
.numeros b{display:block;font-size:26px;line-height:1.1;color:var(--fg);white-space:nowrap}
.numeros span{font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:var(--fg-3)}
.tags{display:flex;gap:8px;flex-wrap:wrap}
.img{position:relative;min-height:360px;overflow:hidden}
.img img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.img.vazia{background:
  repeating-linear-gradient(45deg,color-mix(in srgb,var(--mint) 14%,transparent) 0 2px,transparent 2px 14px),var(--panel);
  display:flex;flex-direction:column;justify-content:space-between;padding:28px}
.img.vazia .nro{font-size:clamp(80px,12vw,160px);line-height:.9;color:var(--mint-ink)}
.img.vazia ul{list-style:none;margin:0;padding:0;font-size:12px;letter-spacing:.18em;text-transform:uppercase;color:var(--fg-2)}
.img.vazia li::before{content:"■ ";color:var(--mint-ink)}
.img.vazia .leg{font-size:11px;color:var(--fg-3);letter-spacing:.12em;text-transform:uppercase}
@media (max-width:820px){.heroi{grid-template-columns:1fr}.heroi .txt{padding:24px 20px}.img{min-height:240px;order:-1}}

.corpo[hidden]{display:none}
.corpo.guia{grid-template-columns:2fr minmax(260px,1fr)}
.corpo.guia .outras{margin-top:0}
.corpo{display:grid;grid-template-columns:minmax(340px,1fr) 1.9fr;gap:28px;margin-top:28px;align-items:start}
@media (max-width:820px){.corpo{grid-template-columns:1fr}.corpo aside{display:contents}.ficha{order:1}.artigo{order:2}.outras{order:3;margin-top:0}}
.ficha{position:sticky;top:calc(var(--ha-nav-h,0px) + 16px);background:var(--panel);border:1px solid var(--line);border-top:3px solid var(--mint)}
@media (max-width:820px){.ficha{position:static}}
.ficha .cab{display:flex;justify-content:space-between;align-items:center;padding:12px 18px;border-bottom:1px solid var(--line)}
.ficha .cab .rotulo{margin:0;color:var(--fg)}
.ficha .cab button{min-height:34px;padding:4px 10px;font-size:11px}
.ficha .sec{padding:14px 18px;border-bottom:1px solid var(--line-2)}
.porcoes{display:flex;align-items:center;gap:8px}
.porcoes .lbl{font-size:11px;letter-spacing:.2em;text-transform:uppercase;color:var(--fg-3);flex:1}
.porcoes button{width:44px;min-height:44px;padding:0;font-size:20px}
.porcoes output{min-width:40px;text-align:center;font-size:24px;color:var(--fg);font-variant-numeric:tabular-nums}
.porcoes .volta{width:auto;padding:0 10px;font-size:11px;min-height:34px}
.porcoes .volta[hidden]{display:none}
.ing h3{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--mint-ink);margin:16px 0 2px}
.ing h3:first-child{margin-top:0}
.ing ul{list-style:none;margin:0;padding:0}
.ing li{display:flex;justify-content:space-between;gap:14px;padding:8px 0;border-bottom:1px solid var(--line-2)}
.ing li:last-child{border-bottom:0}
.ing li .q{flex:0 0 auto;max-width:46%;text-align:right;color:var(--accent);font-variant-numeric:tabular-nums}
.ing li .s{display:block;font-size:13px;color:var(--fg-3)}
.escalado .ing li .s.num{display:none}
.ficha .tags{padding:14px 18px}
.outras{margin-top:28px;border:1px solid var(--line);background:var(--panel)}
.outras .rotulo{display:block;margin:0;padding:12px 18px;border-bottom:1px solid var(--line)}
.outras a{display:block;padding:12px 18px;border-bottom:1px solid var(--line-2);color:inherit;text-decoration:none}
.outras a:last-child{border-bottom:0}
.outras a:hover{background:var(--surface-2)}
.outras a small{display:block;font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:var(--mint-ink)}
.outras a span{color:var(--fg)}

.artigo{background:var(--panel);border:1px solid var(--line);padding:32px 40px}
@media (max-width:820px){.artigo{padding:22px 20px}}
.artigo h2{font-size:clamp(22px,3vw,30px);text-transform:uppercase;margin:0 0 18px}
.artigo h2:not(:first-child){margin-top:44px}
.passos ol{list-style:none;margin:0;padding:0;counter-reset:p}
.passos li{counter-increment:p;display:grid;grid-template-columns:52px 1fr;gap:4px;padding:16px 0;border-top:1px solid var(--line-2);font-size:16px;line-height:1.65;color:var(--fg)}
.passos li::before{content:counter(p,decimal-leading-zero);font-size:22px;line-height:1.2;color:var(--mint-ink)}
.notas section{padding:16px 0;border-top:1px solid var(--line-2)}
.notas h3{font-size:12px;letter-spacing:.2em;text-transform:uppercase;color:var(--fg-3);margin:0 0 8px}
.notas p{margin:0 0 8px}.notas ul,.notas ol{margin:0;padding-left:18px}
.fonte-full{font-size:13px;color:var(--fg-3);margin-top:28px;padding-top:14px;border-top:1px dashed var(--line)}
.fotos{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-top:18px}
.fotos img{width:100%;border:1px solid var(--line);display:block}
@media print{
  :root{--bg:#fff;--panel:#fff;--fg:#000;--fg-2:#222;--fg-3:#555;--line:#999;--line-2:#ccc;--mint-ink:#16803f;--accent:#0b63c4}
  html{background:#fff!important}.ha-nav,.img,.outras,.porcoes button,#ir,.ficha .cab button{display:none!important}
  .heroi,.corpo{display:block}.ficha{position:static;margin:16px 0}
}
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


def _txt(h: str) -> str:
    return re.sub(r"<[^>]+>", "", h)


def livro_curto(r: dict) -> str:
    f = _txt(r["fonte"]).strip()
    return re.split(r"\s*[(—|]", f, 1)[0].strip() if f else ""


def tipo(r: dict) -> str:
    t = (dict(r["meta"]).get("Tipo", "") + " " + r["fonte"]).lower()
    if "adapta" in t:
        return "Adaptação"
    if "própria" in t or "propria" in t or "invenção" in t:
        return "Da casa"
    return "Do livro" if r["fonte"] else "Da casa"


def placa(r: dict, n: int) -> str:
    """Imagem do herói: foto própria (-pronto) se houver; senão uma placa tipográfica."""
    if r["fotos"]:
        return f'<div class="img"><img src="{html.escape(r["fotos"][0])}" alt="{html.escape(r["titulo"])}"></div>'
    principais = [_txt(i["nome"]).split(",")[0].split("(")[0].strip() for g in r["grupos"] for i in g["itens"] if i["qtd"]][:5]
    itens = "".join(f"<li>{html.escape(x)}</li>" for x in principais)
    return (f'<div class="img vazia" aria-hidden="true"><div class="nro">{n:02d}</div>'
            f'<ul>{itens}</ul><div class="leg">Sem foto ainda</div></div>')


def resumo(r: dict) -> str:
    n_ing = sum(len(g["itens"]) for g in r["grupos"])
    if not n_ing and not r["passos"]:
        return f'Guia · {len(r["notas"])} seções'
    return f'{n_ing} ingredientes · {len(r["passos"])} passos'


def guia_html(r: dict, lista_outras: str) -> str:
    """Receita-guia (princípios, variantes): sem ficha de ingredientes, só o texto em seções."""
    sec = "".join(f"<h2>{t or 'Nota'}</h2><div class=\"notas\"><section>{c}</section></div>" for t, c in r["notas"])
    fonte = f"<p><strong>Fonte:</strong> {r['fonte']}</p>" if r["fonte"] else ""
    meta = "".join(f"<p><strong>{html.escape(k)}:</strong> {v}</p>" for k, v in r["meta"] if k != "Tipo")
    return (f'<div class="corpo guia"><article class="artigo" id="preparo">{sec}'
            f'<div class="fonte-full">{fonte}{meta}<p>Do acervo de receitas favoritas do Pedro.</p></div></article>'
            f'<aside>{f"<nav class=\"outras\"><span class=\"rotulo\">Outras favoritas</span>{lista_outras}</nav>" if lista_outras else ""}</aside></div>')


def pagina_receita(r: dict, n: int, outras: list, tema_js: str, botao_tema: str) -> str:
    e = html.escape
    n_ing = sum(len(g["itens"]) for g in r["grupos"])
    guia = not n_ing and not r["passos"]
    numeros = (f'<div><b>{n_ing}</b><span>ingredientes</span></div><div><b>{len(r["passos"])}</b><span>passos</span></div>'
               + (f'<div><b>{r["base"]}</b><span>{e(r["unidade"])}</span></div>' if r["base"] else ""))
    if guia:
        numeros = f'<div><b>{len(r["notas"])}</b><span>seções</span></div>'

    tempo = [v for k, v in r["meta"] if re.search(r"preparo|cozimento|tempo|matura", k, re.I)]
    if tempo and len(tempo) == 1:
        numeros += f'<div><b>{tempo[0]}</b><span>tempo</span></div>'
    tags = "".join(f'<span class="chip">{e(t)}</span>' for t in [livro_curto(r)] if t)
    meta_txt = "".join(f"<p><strong>{e(k)}:</strong> {v}</p>" for k, v in r["meta"] if k != "Tipo")
    porcoes = ""
    if r["base"]:
        porcoes = (f'<div class="sec porcoes"><span class="lbl">{e(r["unidade"].capitalize())}</span>'
                   '<button id="menos" aria-label="Menos">−</button><output id="n">'
                   f'{r["base"]}</output><button id="mais" aria-label="Mais">+</button>'
                   f'<button id="volta" class="volta" hidden>Voltar</button></div>')
    grupos = ""
    for g in r["grupos"]:
        itens = "".join(
            f'<li><span>{i["nome"]}'
            + (f'<span class="s{" num" if re.search(r"[0-9" + FRAC + "]", i["sub"]) else ""}">{i["sub"]}</span>' if i["sub"] else "")
            + f'</span><span class="q" data-q="{e(i["qtd"])}">{e(i["qtd"])}</span></li>'
            for i in g["itens"])
        grupos += (f"<h3>{g['rotulo']}</h3>" if g["rotulo"] else "") + f"<ul>{itens}</ul>"
    passos = "".join(f"<li><span>{p}</span></li>" for p in r["passos"])
    notas = "".join(f"<section><h3>{t or 'Nota'}</h3>{c}</section>" for t, c in r["notas"])
    fotos = "".join(f'<img src="{e(f)}" alt="{e(r["titulo"])}" loading="lazy">' for f in r["fotos"][1:])
    lista_outras = "".join(
        f'<a href="../{o["slug"]}/"><small>{e(tipo(o))}</small><span>{e(o["titulo"])}</span></a>' for o in outras[:4])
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

<header class="heroi">
 <div class="txt">
  <div class="topo"><span class="rotulo">Receita favorita</span><span class="chip">{e(tipo(r))}</span></div>
  <h1{' class="longo"' if len(r["titulo"]) > 28 else ""}>{e(r["titulo"])}</h1>
  {f'<div class="lead">{r["intro"]}</div>' if r["intro"] else ""}
  <div><a class="botao" id="ir" href="#preparo">Ir para a receita ↘</a></div>
  <div class="numeros">{numeros}</div>
  {f'<div class="tags">{tags}</div>' if tags else ""}
 </div>
 {placa(r, n)}
</header>

{guia_html(r, lista_outras) if guia else ""}
<div class="corpo"{' hidden' if guia else ''}>
 <aside>
  <div class="ficha">
   <div class="cab"><span class="rotulo">Ficha da receita</span><button onclick="print()">Imprimir</button></div>
   {porcoes}
   <div class="sec ing">{grupos}</div>
  </div>
  {f'<nav class="outras"><span class="rotulo">Outras favoritas</span>{lista_outras}</nav>' if lista_outras else ""}
 </aside>
 <article class="artigo" id="preparo">
  <h2>Modo de preparo</h2>
  <div class="passos"><ol>{passos}</ol></div>
  {f'<h2>Notas</h2><div class="notas">{notas}</div>' if notas else ""}
  {f'<div class="fotos">{fotos}</div>' if fotos else ""}
  <div class="fonte-full">{f"<p><strong>Fonte:</strong> {r['fonte']}</p>" if r["fonte"] else ""}{meta_txt}
  <p>Do acervo de receitas favoritas do Pedro. Receitas de livro aparecem com crédito à obra original.</p></div>
 </article>
</div>
<script>{JS}</script>
</body></html>
"""


def pagina_indice(rs: list[dict], tema_js: str, botao_tema: str) -> str:
    e = html.escape
    def capa(r, n):
        if r["fotos"]:
            return f'<div class="capa"><img src="{e(r["slug"])}/{e(r["fotos"][0])}" alt="" loading="lazy"></div>'
        return f'<div class="capa vazia"><span>{n:02d}</span></div>'
    cards = "".join(
        f'<a class="card" href="{r["slug"]}/" data-busca="{e((r["titulo"] + " " + _txt(r["fonte"])).lower())}">'
        f'{capa(r, n)}<div class="info"><span class="rotulo">{e(tipo(r))}</span>'
        f'<h3>{e(r["titulo"])}</h3><p>{e(livro_curto(r)) or "Receita da casa"}</p>'
        f'<div class="card-pe"><span>{resumo(r)}</span><span class="abrir">→</span></div></div></a>'
        for n, r in enumerate(rs, 1))
    return f"""<!doctype html>
<html lang="pt-br"><head><meta charset="utf-8">{ESTILO}
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Receitas</title>
<link rel="preload" href="../assets/fontes/DepartureMono-Regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="../assets/estilo.css">{tema_js}
<style>
.heroi{{padding:72px 0 40px}}.heroi h1{{margin:0 0 16px}}.heroi .sub{{margin:0}}
.heroi .rotulo{{color:var(--mint-ink)}}
.barra{{display:flex;justify-content:space-between;align-items:end;gap:12px;flex-wrap:wrap;border-bottom:1px solid var(--line);padding-bottom:12px;margin-bottom:20px}}
.barra input{{font:inherit;font-size:15px;color:var(--fg);background:var(--panel);border:1px solid var(--line);padding:10px 12px;min-height:44px;width:min(360px,100%)}}
.contagem{{font-size:12px;letter-spacing:.16em;text-transform:uppercase;color:var(--fg-3)}}
.grade{{display:grid;grid-template-columns:1fr;gap:16px}}
@media (min-width:640px){{.grade{{grid-template-columns:repeat(2,1fr)}}}}
@media (min-width:980px){{.grade{{grid-template-columns:repeat(3,1fr)}}}}
.card{{display:flex;flex-direction:column;border:1px solid var(--line);background:var(--panel);color:inherit;text-decoration:none;transition:border-color .15s var(--ease)}}
.card:hover{{border-color:var(--fg)}}.card:hover .abrir{{color:var(--accent)}}
.capa{{aspect-ratio:4/3;border-bottom:1px solid var(--line);overflow:hidden}}
.capa img{{width:100%;height:100%;object-fit:cover;display:block}}
.capa.vazia{{display:flex;align-items:flex-end;padding:16px 18px;
  background:repeating-linear-gradient(45deg,color-mix(in srgb,var(--mint) 14%,transparent) 0 2px,transparent 2px 14px)}}
.capa.vazia span{{font-size:64px;line-height:.9;color:var(--mint-ink)}}
.info{{padding:16px 18px;display:flex;flex-direction:column;flex:1}}
.info .rotulo{{margin:0;color:var(--mint-ink)}}
.info h3{{font-size:19px;line-height:1.25;margin:10px 0 6px}}
.info p{{font-size:14px;color:var(--fg-3);margin:0 0 16px;flex:1}}
.card-pe{{display:flex;justify-content:space-between;font-size:12px;color:var(--fg-3);letter-spacing:.06em;text-transform:uppercase}}
.card[hidden]{{display:none}}
</style></head>
<body>
<nav class="ha-nav"><div class="ha-lado"><a class="botao" href="../">← Início</a></div>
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


def _orientacao(dados: bytes) -> int:
    """Lê a tag Orientation (0x0112) do EXIF de um JPEG; 1 se não houver."""
    i = 2
    while i + 4 <= len(dados) and dados[i] == 0xFF:
        marca, tam = dados[i + 1], int.from_bytes(dados[i + 2:i + 4], "big")
        if marca == 0xE1 and dados[i + 4:i + 10] == b"Exif\0\0":
            t = dados[i + 10:i + 2 + tam]
            o = "little" if t[:2] == b"II" else "big"
            ifd = int.from_bytes(t[4:8], o)
            for k in range(int.from_bytes(t[ifd:ifd + 2], o)):
                e = ifd + 2 + 12 * k
                if int.from_bytes(t[e:e + 2], o) == 0x0112:
                    return int.from_bytes(t[e + 8:e + 10], o)
        if marca == 0xDA:
            break
        i += 2 + tam
    return 1


def _sem_metadados(dados: bytes) -> bytes:
    """Remove segmentos APP1 (EXIF/XMP, onde fica o GPS) e APP13 (IPTC) de um JPEG."""
    out, i = bytearray(dados[:2]), 2
    while i + 4 <= len(dados) and dados[i] == 0xFF:
        marca, tam = dados[i + 1], int.from_bytes(dados[i + 2:i + 4], "big")
        if marca == 0xDA:
            out += dados[i:]
            return bytes(out)
        if marca not in (0xE1, 0xED):
            out += dados[i:i + 2 + tam]
        i += 2 + tam
    return bytes(out + dados[i:])


def copiar_foto(nome: str, destino: Path) -> bool:
    """Copia foto própria para o site: endireita, reduz para 1400px (sips do macOS) e tira EXIF/GPS.
    Sem dependência de Pillow (o Python do Hermes nem sempre tem um Pillow que funcione)."""
    import subprocess
    origem = ACERVO / "fotos" / nome
    if not origem.exists():
        print(f"[receitas] foto não encontrada: {nome}")
        return False
    alvo = destino / nome
    rot = {3: "180", 6: "90", 8: "270"}.get(_orientacao(origem.read_bytes()))
    cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", "82", "-Z", "1400"] + (["-r", rot] if rot else [])
    r = subprocess.run(cmd + [str(origem), "--out", str(alvo)], capture_output=True)
    if r.returncode != 0 or not alvo.exists():
        print(f"[receitas] sips falhou em {nome}: foto não publicada")
        return False
    limpo = _sem_metadados(alvo.read_bytes())
    alvo.write_bytes(limpo)
    if b"Exif" in limpo[:65536] or b"GPS" in limpo[:65536]:
        alvo.unlink()
        print(f"[receitas] não consegui limpar o EXIF de {nome}: foto não publicada")
        return False
    return True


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
    for n, r in enumerate(rs, 1):
        outras = [o for o in rs if o is not r]
        (SAIDA / r["slug"] / "index.html").write_text(pagina_receita(r, n, outras, tema_js, botao_tema), encoding="utf-8")
    (SAIDA / "index.html").write_text(pagina_indice(rs, tema_js, botao_tema), encoding="utf-8")
    (SAIDA / "receitas.json").write_text(json.dumps(
        [{"slug": r["slug"], "titulo": r["titulo"], "origem": r["origem"]} for r in rs],
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[receitas] {len(rs)} receita(s) favorita(s) em {SAIDA}")
    return rs


if __name__ == "__main__":
    sys.path.insert(0, str(RAIZ))
    from publicar import TEMA_JS, BOTAO_TEMA
    construir(TEMA_JS, BOTAO_TEMA)