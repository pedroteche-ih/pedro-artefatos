#!/usr/bin/env python3
"""Converte um artefato HTML feito à mão para o estilo Quadriculado.

Pressupõe o vocabulário de tokens que os artefatos da cozinha usam
(--bg --panel --line --ink --dim --teal --teal-bg --warn --serif --sans).
Renomeia esses tokens para --c-* (para não colidir com assets/estilo.css),
mapeia cada um para a variável do sistema com fallback e acrescenta um bloco
de ajustes no fim do <style>. Idempotente: não roda duas vezes no mesmo arquivo.

Uso: python3 quadricular.py ARQUIVO.html [--rotulo "Cozinha · 31/12/2026"]
"""
import argparse
import re
import shutil
from pathlib import Path

MARCA = "/* quadriculado */"
META = '<meta name="estilo" content="quadriculado">'
TOKENS = ["teal-bg", "teal", "bg", "panel", "line", "ink", "dim", "warn", "serif", "sans"]
MONO = '"Departure Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace'

ROOT = (
    ":root{--c-bg:var(--bg,#1a1a1a);--c-panel:var(--panel,#141414);"
    "--c-line:var(--line,rgba(227,227,227,.42));--c-ink:var(--fg,#e3e3e3);"
    "--c-ink2:var(--fg-2,rgba(227,227,227,.78));--c-dim:var(--fg-3,rgba(227,227,227,.58));"
    "--c-teal:var(--sky-ink,#B5DAFE);--c-teal-bg:color-mix(in srgb,var(--c-teal) 8%,transparent);"
    f"--c-warn:var(--orange-ink,#FFAB70);--c-serif:{MONO};--c-sans:{MONO}}}"
)

AJUSTES = MARCA + """
html{background-color:var(--c-bg)}
body{margin:0 auto;background:transparent;color:var(--c-ink2);font-size:15px;line-height:1.6}
body:has(.ha-nav) .wrap{padding-left:0;padding-right:0}
*,*::before,*::after{border-radius:0!important}
h1{font:400 clamp(30px,7vw,56px)/1.05 var(--c-serif);text-transform:uppercase;letter-spacing:.01em;color:var(--c-ink);margin:8px 0 14px;text-wrap:balance}
h2{font-family:var(--c-serif);font-weight:400;color:var(--c-ink);text-wrap:balance}
h3{font:400 11px/1.4 var(--c-sans);letter-spacing:.2em;text-transform:uppercase;color:var(--c-dim)}
b,strong{font-weight:400!important;color:var(--c-ink)}
.item .opt:has(input:checked){background:none}
a{text-underline-offset:3px}
.rotulo{display:inline-block;font-size:12px;letter-spacing:.28em;text-transform:uppercase;color:var(--c-dim);margin-top:32px}
.rotulo::before{content:"["}.rotulo::after{content:"]"}
button{border-style:dashed;letter-spacing:.04em;justify-content:center}
button:hover{border-style:solid;border-color:var(--c-ink)}
button[aria-pressed=true]{border-style:solid}
.tabs{top:var(--ha-nav-h,0px)}
.tabs button{border-bottom-style:solid;text-transform:uppercase;letter-spacing:.1em;font-size:13px}
.tabs button:hover{color:var(--c-ink)}
@media (max-width:640px){.tabs button{font-size:12px;letter-spacing:.02em;padding-left:4px;padding-right:4px;flex:1 1 auto}}
input[type=search],textarea{border-style:solid}
"""


def usa_tokens_cozinha(s: str) -> bool:
    """O conversor só sabe lidar com o vocabulário de tokens dos artefatos da cozinha."""
    return all(re.search(r"--" + t + r"\s*:", s) for t in ("bg", "ink", "dim", "line"))


def converter(caminho: Path, rotulo: str | None = None) -> None:
    s = caminho.read_text(encoding="utf-8")
    if MARCA in s:
        # reaplica só o bloco de ajustes e o mapeamento (permite evoluir o estilo)
        s = re.sub(re.escape(MARCA) + r".*?(?=</style>)", lambda m: AJUSTES, s, count=1, flags=re.S)
        s = re.sub(r":root\{--c-bg:[^}]*\}", lambda m: ROOT, s, count=1)
        if META not in s:
            s = re.sub(r"(<meta[^>]+charset[^>]*>)", lambda m: m.group(1) + META, s, count=1, flags=re.I)
        caminho.write_text(s, encoding="utf-8")
        print(f"atualizado: {caminho.name}")
        return
    shutil.copy2(caminho, caminho.with_suffix(caminho.suffix + ".bak-quadriculado"))
    padrao = re.compile(r"--(" + "|".join(TOKENS) + r")(?![\w-])")
    s = padrao.sub(lambda m: "--c-" + m.group(1), s)
    # troca o primeiro :root{...} (a definição de tokens) pelo mapeamento
    s = re.sub(r":root\s*\{[^}]*\}", lambda m: ROOT, s, count=1)
    # html{background:...} (shorthand) apagaria o quadriculado
    s = re.sub(r"html\s*\{\s*background\s*:", "html{background-color:", s, count=1)
    # override antigo da barra do site, de quando o artefato foi publicado com base.css
    s = re.sub(r"\.ha-nav\{[^}]*\}\s*", "", s)
    s = s.replace("</style>", AJUSTES + "</style>", 1)
    s = re.sub(r"(<meta[^>]+charset[^>]*>)", lambda m: m.group(1) + META, s, count=1, flags=re.I)
    if rotulo:
        s = re.sub(r"(<header>\s*)(<h1>)", lambda m: f'{m.group(1)}<div class="rotulo">{rotulo}</div>\n{m.group(2)}', s, count=1)
    caminho.write_text(s, encoding="utf-8")
    print(f"convertido: {caminho.name}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("arquivo")
    ap.add_argument("--rotulo")
    a = ap.parse_args()
    converter(Path(a.arquivo).expanduser(), a.rotulo)