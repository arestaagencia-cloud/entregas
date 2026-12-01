---
name: ArestAgência · Entregas
description: Painéis de conteúdo, HUB interno e páginas dos bailes em entregas.arestagencia.com.br
colors:
  bg: "#040404"
  ink: "#F8F4F2"
  ink-2: "#d9d2ce"
  muted: "#8f8784"
  line: "#232323"
  line-2: "#3a3a3a"
  line-3: "#5a5a5a"
  card: "#0f0f0f"
  card-2: "#161616"
  accent: "#882725"
  accent-dark: "#3c1e1e"
  gold: "#F6AD03"
  on-light: "#0b0b0b"
  white: "#ffffff"
  whatsapp: "#25D366"
  erro: "#ff8b7b"
typography:
  display:
    fontFamily: "Inter Tight, Helvetica Neue, Helvetica, Arial, sans-serif"
    fontSize: "clamp(44px, min(11vw, 15vh), 150px)"
    fontWeight: 700
    lineHeight: 0.85
    letterSpacing: "0.03em"
  destaque:
    fontFamily: "Instrument Serif, Georgia, serif"
    fontSize: "clamp(22px, 2.8vw, 34px)"
    fontWeight: 400
    lineHeight: 1.1
  titulo:
    fontFamily: "Inter Tight, sans-serif"
    fontSize: "clamp(22px, 2.4vw, 30px)"
    fontWeight: 700
    letterSpacing: "-0.01em"
  numero:
    fontFamily: "Inter Tight, sans-serif"
    fontSize: "clamp(28px, 3.4vw, 42px)"
    fontWeight: 600
    lineHeight: 1
  corpo:
    fontFamily: "Inter Tight, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.45
  lead:
    fontFamily: "Inter Tight, sans-serif"
    fontSize: "18px"
    fontWeight: 400
    lineHeight: 1.45
  campo-celular:
    fontFamily: "Inter Tight, sans-serif"
    fontSize: "16px"
    fontWeight: 400
  marca:
    fontFamily: "Inter Tight, sans-serif"
    fontSize: "15px"
    fontWeight: 700
    letterSpacing: "0.14em"
  legenda:
    fontFamily: "Inter Tight, sans-serif"
    fontSize: "12px"
    fontWeight: 400
  rotulo:
    fontFamily: "Inter Tight, sans-serif"
    fontSize: "11px"
    fontWeight: 500
    letterSpacing: "0.18em"
  eyebrow:
    fontFamily: "Inter Tight, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    letterSpacing: "0.42em"
rounded:
  xs: "4px"
  sm: "6px"
  md: "10px"
  media: "12px"
  lg: "14px"
  xl: "16px"
  pill: "999px"
spacing:
  xs: "6px"
  sm: "8px"
  md: "14px"
  lg: "22px"
  xl: "44px"
components:
  chip:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.pill}"
    padding: "7px 14px"
  chip-ativo:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.on-light}"
    rounded: "{rounded.pill}"
  chip-vazio:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
  botao-principal:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.on-light}"
    rounded: "{rounded.pill}"
    padding: "11px 18px"
  botao-secundario:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "11px 18px"
  card-conteudo:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
  campo:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
  whatsapp-flutuante:
    backgroundColor: "{colors.whatsapp}"
    textColor: "#ffffff"
    size: "56px"
---

# DESIGN.md · ArestAgência Entregas

## Overview

Sala de projeção. O conteúdo do cliente é o protagonista: fundo quase preto, interface que recua e deixa as miniaturas e os vídeos aparecerem. A marca aparece no logo, na palavra grande da abertura, na frase em serifada e no dourado usado com parcimônia.

Superfícies e modo de cada uma:
- **Painéis de clientes** (`painel_template.html`, `/<cliente>/`): Operate com abertura Persuade. O cliente encontra, assiste e baixa.
- **HUB interno** (`hub_template.html`, `/`): Operate. Equipe envia arquivos e acompanha números.
- **Bailes** (`bailes_publico_template.html`, `galeria_template.html`): Persuade. O casal acha e compra o vídeo.
- **Painel e telão dos bailes** (`bailes_template.html`, `bailes_telao_template.html`): Operate, uso em evento, pouca luz.
- **Relatório PDF** (`relatorio_template.html`): Read, impresso.

Cada template é autocontido (CSS e JS inline, sem arquivo compartilhado), porque as páginas são geradas e publicadas como um único HTML. Os tokens abaixo são a fonte da verdade: ao mexer num template, copie os valores daqui.

## Colors

- `bg` #040404 é o fundo de tudo. `card` #0f0f0f e `card-2` #161616 são as superfícies.
- `ink` #F8F4F2 é o texto principal; `ink-2` #d9d2ce o secundário; `muted` #8f8784 rótulos e contadores (5,8:1 sobre o fundo, 5,4:1 sobre card).
- `line` #232323 é a borda padrão; `line-2` #3a3a3a a borda no hover; `line-3` #5a5a5a o hover mais forte. Não use cinzas soltos (#333, #555): use esses três.
- `gold` #F6AD03 é o único destaque: foco do teclado, contador de filtros, palavra em itálico da frase, ação principal no HUB, avisos. Nunca como fundo grande.
- `accent` #882725 e `accent-dark` #3c1e1e são o vinho da marca: fundo das miniaturas enquanto carregam e detalhes.
- `erro` #ff8b7b é a cor de mensagens de erro (9:1 sobre o fundo), em todas as páginas como `var(--erro)`.
- Cores das marcas da Universa e de outros clientes com várias marcas vêm de `CORES` em `gerar_painel.py` (bolinha no chip e no card).
- Exceções conhecidas: o HUB usa `ink-2` #b9b1ad (mais apagado, revisão de nov/2026) e o relatório usa `line` #262626 (impressão). Não espalhe essas variações para outras páginas.

## Typography

- **Inter Tight em tudo.** Títulos 700; a palavra da abertura em caixa alta com tracking .03em; números 600 com `font-variant-numeric: tabular-nums`.
- A palavra da abertura tem variantes fluidas além de `display`: nome longo (`.longo`, até 104px), abertura compacta (`.compacto`, até 88px e 68px) e título do vídeo em destaque (24 a 36px). Todas na mesma família e peso.
- **Instrument Serif só na frase de destaque** abaixo do título ("Tudo o que *já criamos* juntos"), regular, cor `ink-2`, com a palavra em itálico dourada.
- Rótulos em caixa alta: mínimo de **11px** com tracking .16em a .2em. Nada abaixo de 11px.
- Campos de texto: **16px no celular** (abaixo disso o iPhone dá zoom ao tocar); 14px no desktop.
- Sem JetBrains Mono ou outra mono.

## Layout

- Largura máxima 1320px, margem lateral `clamp(16px, 4vw, 48px)`.
- Abertura dos painéis com 80% da altura (`80svh`), mosaico animado ou foto horizontal com degradê para o texto.
- Barra de filtros fixa no topo com fundo translúcido. No celular mostra só busca e botão "Filtros".
- Grade de cards `repeat(auto-fill, minmax(170px, 1fr))`, 2 colunas no celular. Verticais primeiro, horizontais depois numa grade 16:9 própria.
- Seções por mês com 44px de respiro acima do título.
- Quebra principal em 760px.

## Elevation & Depth

Profundidade vem de camadas escuras e degradês, não de sombras. Sombras só em elementos que flutuam sobre a página: botão "Baixar tudo" e WhatsApp flutuante (`0 6px 22px rgba(0,0,0,.45)`). Lightbox sobre fundo `rgba(0,0,0,.92)`. Blur só na barra fixa e nos selos sobre a imagem.

## Shapes

Cantos: 6px nas peças do mosaico, 10px em campos e controles segmentados, 14px nos cards, 16px no player em destaque, pílula (999px) em chips e botões. Ícones desenhados em SVG com traço 2 e pontas arredondadas (setas, fechar, tela cheia); não use caracteres (‹ › ✕) como ícone.

## Components

- **Chip de filtro:** pílula, `aria-pressed` refletindo o estado. Ativo = fundo `ink`, texto escuro. Sem resultado = texto `muted`, fundo transparente (continua clicável e legível; nunca use opacidade baixa). Cada linha de chips é um `role="group"` nomeado pelo rótulo da linha.
- **Seletor Tudo/Vídeos/Fotos/Carrosséis:** botões com `aria-pressed`.
- **Card de conteúdo:** botão inteiro clicável; nome acessível = título, tipo, cliente (se houver mais de um) e mês. Selo só para Foto e Carrossel; vídeo tem o ícone de play.
- **Lightbox:** `role="dialog"`, `aria-modal`, nomeado pelo título (`#lbT`). Ao abrir (inclusive carrossel), foco no Fechar; Tab preso dentro; Esc fecha e devolve o foco ao card.
- **Contador de resultados:** `role="status"` com `aria-live="polite"`.
- **Áreas de toque:** mínimo de 32px em controles pequenos (limpar busca), 36px nas setas dos filtros, 44 a 48px nos botões do lightbox no celular.
- **WhatsApp flutuante:** canto inferior direito em painéis e páginas de entrega; não aparece no HUB. No celular entra (desliza e aparece) só quando a abertura sai da maior parte da tela, para não cobrir a barra de filtros.
- **Número dentro do chip:** opacidade .7 (.78 no chip ativo, 1 no chip sem resultado), sempre acima de 4,5:1.

## Do's and Don'ts

- Faça: foco visível dourado em tudo que é clicável (`:focus-visible`).
- Faça: respeitar `prefers-reduced-motion` (o mosaico para) e pausar animações fora da tela.
- Faça: miniaturas do próprio site (`/m/<id>.jpg`) com fallback para o Drive, e `loading="lazy"` na grade.
- Faça: seleção de texto e cursor de digitação em dourado.
- Faça: carregar as fontes do Google sem bloquear a página (`rel=preload` + `onload`, com `<noscript>` de reserva).
- Não: texto abaixo de 11px, opacidade como forma de "desativar" texto, cinzas fora dos tokens.
- Não: serifada em títulos, números ou meses.
- Não: pedir centenas de miniaturas direto ao Drive (ele bloqueia com 429).
