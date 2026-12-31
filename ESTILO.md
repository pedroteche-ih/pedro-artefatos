# Estilo Quadriculado

Regra do site: **todo artefato publicado segue este estilo.** `publicar.py` recusa
(ou converte, quando possível) qualquer HTML que não declare
`<meta name="estilo" content="quadriculado">` no `<head>`.

Referência visual: honcho.dev. Fonte da verdade: `assets/estilo.css`.

## Princípios

- **Fonte única:** Departure Mono (pixel, monoespaçada, um peso só). Nada de negrito:
  ênfase = cor `--fg` sobre o corpo em `--fg-2`, ou tamanho.
- **Escuro por padrão** (o Pedro tem enxaqueca fotofóbica). O tema claro existe
  (`data-tema="claro"`), mas o artefato precisa ficar bom nos dois.
- **Fundo quadriculado** de 25px, painéis sólidos por cima.
- **Cantos retos.** Nenhum `border-radius`.
- **Linhas finas** de 1px (`--line`, `--line-2`). Botões com borda tracejada que fica
  sólida no hover ou quando ativos.
- **Rótulos** pequenos, maiúsculos e espaçados, entre colchetes: `[COZINHA]`.
- **Títulos** grandes e maiúsculos.
- **Sem emoji como sinal visual:** use quadradinhos coloridos.

## Cores (com papel fixo)

| Variável | Papel |
|---|---|
| `--mint` / `--mint-ink` | bom, safra, barato, pronto |
| `--pink` / `--pink-ink` | caro, ruim, risco |
| `--orange` / `--orange-ink` | calor, alerta, prazo |
| `--sky` / `--sky-ink` (= `--accent`) | acento, seleção, links, frio |
| `--slate` | neutro |

Em texto, use as versões `-ink` (escurecem no tema claro). Texto sobre preenchimento
pastel usa `--on-fill`.

## Componentes prontos (`assets/estilo.css`)

`.rotulo`, `h1`/`.titulo`, `.sub`, `.mut`, `.painel` (+ `.cab`), `.abas`, `.chip`,
`.ponto`, `.botao`/`.botao.primario`, `table`, `.rolagem`.
Cabeçalhos sticky usam `top: var(--ha-nav-h, 0px)`.

## Como fazer um artefato novo

1. Declare o estilo e use as variáveis **com fallback**, para o arquivo funcionar sozinho
   e no preview do Hermes (onde `estilo.css` não está carregado):

```html
<!doctype html><html lang="pt-br"><head><meta charset="utf-8">
<meta name="estilo" content="quadriculado">
<title>Título</title>
<style>
body{font-family:var(--mono,ui-monospace,Menlo,monospace);color:var(--fg-2,rgba(227,227,227,.78));background:var(--bg,#1a1a1a)}
.painel{background:var(--panel,#141414);border:1px solid var(--line,rgba(227,227,227,.42));padding:16px 18px}
.bom{color:var(--mint-ink,#6DDB8F)} .caro{color:var(--pink-ink,#F87683)}
</style></head>
<body><header><div class="rotulo">Cozinha</div><h1>Título</h1></header>…</body></html>
```

2. Escolha o tipo de tela antes de desenhar (explorar com filtros, consultar, planejar,
   comparar). Composição primeiro, decoração depois.
3. Celular primeiro: 390px sem rolagem horizontal, alvos de toque de 44px ou mais.
4. Publique: `python3 publicar.py add ARQ.html --titulo "…" --descricao "…" --categoria Fermentação --push` (categorias em `homepage.CATEGORIAS`: Receitas, Fermentação, Cardápios, Técnicas, Casa, Estúdio). O item vira um artigo interativo na homepage, com capa tirada automaticamente.

Artefatos antigos com os tokens da cozinha (`--bg --ink --dim --line --teal …`) são
convertidos por `quadricular.py` (o `publicar.py` chama sozinho).
