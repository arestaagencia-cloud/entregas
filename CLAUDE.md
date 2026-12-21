# Procedimento: ArestAgência · dashboards e relatórios mensais

> **Fluxo atual (nov/2026):** cada cliente tem um **dashboard** fixo atualizado pelo robô (seção "Dashboards")
> e, no fim do mês, recebe um **PDF** gerado manualmente no chat (seção "Relatórios mensais em PDF").
> As páginas mensais de entrega (seções seguintes) são o fluxo antigo: as já publicadas continuam no ar,
> mas não se criam novas, e o painel de pedidos/tarefa agendada não são mais usados.

Este repositório publica as páginas de entrega de vídeos e fotos dos clientes em
`https://entregas.arestagencia.com.br/<slug>/` (GitHub Pages, pasta `docs/`, branch `main`).

## Onde as coisas ficam

| O quê | Onde |
|---|---|
| Painel de pedidos (fila) | Artifact `205ea829-f10d-4dc7-ae2a-ebba998d5c2f`, coleção `pedidos` (ferramentas db_query / db_get / db_write) |
| Entregas no Notion | Database "Serviços", data source `collection://2f074a51-c09f-807d-8047-000b2020bb69` |
| Campos do Notion | `Entrega` (status: Não iniciada → Pronta para Entrega → **Página no Ar**) e `Link da Entrega` (url) |
| Arquivos | Google Drive da agência (conector Google Drive) |
| Código | `template.html` (layout único), `gerar.py` (gera `docs/<slug>/index.html`), `clientes/<slug>.json` (dados) |

## Como um pedido chega

1. **Pelo painel:** documento em `pedidos` com `status: "na_fila"`. Campos: `tipo` (`nova` | `atualizacao`),
   `notion_nome`, `notion_url`, `drive`, `obs`, `link` (em atualizações), `criado_em`.
2. **Pelo chat:** "Finalizamos a entrega de <mês> do cliente X, link Y". Nesse caso, crie você mesmo o
   documento em `pedidos` (para aparecer no painel) e siga o mesmo procedimento.

## Progresso no painel

Atualize o pedido com `db_write` (op `merge`, sempre com `ifVersion` da última leitura) a cada etapa:

| status | progresso | quando |
|---|---|---|
| `lendo_drive` | 25 | ao começar a ler a pasta |
| `gerando` | 50 | ao montar o JSON e rodar o gerador |
| `publicando` | 75 | ao fazer commit e push |
| `concluido` | 100 | página no ar e Notion atualizado; preencher `link`, `slug`, `mensagem` (resumo) |
| `atencao` | mantém | algo impede seguir; preencher `etapa` (onde parou) e `mensagem` (o que a equipe deve fazer) |

Sempre atualize `atualizado_em` (ISO, UTC).

## Passo a passo: nova entrega

1. **Ler a pasta do Drive** (`search_files` com `parentId = '<id da pasta>'`, paginando até o fim).
   - Vídeos: arquivos de vídeo soltos na pasta do cliente.
   - Fotos: arquivos de imagem dentro da subpasta `Fotos`.
   - Zip: arquivo `.zip` na pasta do cliente vira o botão "Baixar tudo" (`"zip": {"id", "bytes"}`).
   - Pasta sem vídeos e sem fotos → `atencao`: "A pasta está vazia. Confira se os arquivos estão na pasta certa."
   - Arquivos precisam estar como "Qualquer pessoa com o link" (`get_file_permissions` em um arquivo).
     Se não estiverem → `atencao` explicando como compartilhar.
2. **Mês de referência = nome das pastas no Drive**, nunca a data de criação dos arquivos.
   Ex.: arquivos dentro de `01. Universa - Janeiro.26` são da entrega de Janeiro/2026, mesmo que criados em maio.
   Estrutura do Drive (espelho do Notion, desde nov/2026):
   `1. Clientes Ativos / NN. Cliente / 01. Entregas / MM. Cliente - Mês.AA`
   (eventos do Sarau: `MM. Sarau Convida - Detalhe - Mês.AA`, ou subpastas de evento dentro do mês).
   O nome da pasta do mês, sem o prefixo `MM. `, é exatamente o nome da página no Notion.
   Pastas antigas no formato `01. Janeiro` ainda valem: leia o mês do nome e o ano da pasta-mãe/contexto.
3. **Achar a página no Notion.** Use `notion_url` do pedido. Se vier vazio (pedido pelo chat), procure na
   data source pelo nome no padrão **`Cliente - Mês.AA`** (mês por extenso, ano com 2 dígitos), ex.:
   "Universa Digital - Janeiro.26", "Niso Engenharia - Novembro.26". Eventos com detalhe seguem
   `Cliente - Detalhe - Mês.AA` (ex.: "Sarau Convida - Magrão - Junho.26").
   "Universa" e "Universa Digital" são páginas diferentes. Mais de uma candidata ou nenhuma → `atencao`
   listando as opções. Nunca chute.
4. **Montar `clientes/<slug>.json`.** Slug = nome do cliente em minúsculas, sem acento, com hífens,
   + `-` + 4 caracteres aleatórios `[a-z0-9]` (ex.: `universa-n3p0`). Campos:
   `slug, cliente, projeto ("Entrega de <Mês>"), data ("<Mês> de <Ano>"), mes_referencia ("AAAA-MM"),
   pasta (link da pasta), capa (id da primeira foto, se houver), zip (ou null), videos[{id, arquivo, bytes}],
   fotos[{id, arquivo, bytes}]`. Fotos ordenadas pelo nome; vídeos na ordem do nome.
   O nome do cliente na página é o nome comercial curto (ex.: "Universa"), sem "Digital - Janeiro.2026".
5. **Gerar:** `python3 gerar.py clientes/<slug>.json`. Confira a lista de títulos que ele imprime.
6. **Publicar:** commit com mensagem curta em português e push para `main`
   (`git -c user.name="ArestAgência" -c user.email="aresta.agencia@gmail.com" commit ...`).
   Confirme o deploy: `gh api "repos/arestaagencia-cloud/entregas/actions/runs?per_page=1"` até
   `conclusion: success`.
7. **Notion:** `Entrega` = "Página no Ar" e `Link da Entrega` = `https://entregas.arestagencia.com.br/<slug>/`.
8. **Painel:** `concluido`, 100, `link`, `slug`, `mensagem` (ex.: "4 vídeos, 12 fotos e .zip de 1,6 GB").
9. **Responder** com o link pronto para enviar ao cliente.

## Passo a passo: atualização

1. Descubra o slug pelo `link` do pedido (ou pelo `Link da Entrega` no Notion). O slug **não muda**.
2. Releia a pasta (a de `drive`, se veio preenchida; senão a `pasta` do JSON existente).
3. Reescreva `videos`, `fotos`, `capa` e `zip` no mesmo `clientes/<slug>.json`, mantendo `slug`, `cliente`,
   `projeto`, `data` e `mes_referencia`.
4. Gere, publique e marque o pedido como `concluido`. O Notion já está com o link; só garanta "Página no Ar".

## Regras de layout (já no template, não mexer sem pedido)

- Favicon da ArestAgência (logo branca em quadrado escuro) em todas as páginas: arquivos `docs/favicon.ico`, `docs/favicon-32.png` e `docs/apple-touch-icon.png`, já referenciados no `<head>` de `template.html`, `painel_template.html` e `hub_template.html`. Página nova = usar esses templates (ou copiar as 3 tags `<link rel="icon">`).

- Tema escuro, logo no topo, mosaico de fotos + capas de vídeo na capa.
- Detecta sozinho: misto, só vídeos ou só fotos.
- "Fale com a gente" abre o WhatsApp (61) 99128-3546 com a mensagem pronta.
- Vídeos tocam pelo player do Drive (1080p) e baixam o original.

## LGPD e documentos legais (15/12/2026, pedido da Aresta)
Escopo: galerias e página dos bailes (entregas e bailes.arestagencia.com.br) e painéis dos clientes. Controlador:
ARESTAGENCIA MARKETING E COMUNICACAO LTDA, CNPJ 58.972.898/0001-40 (endereço do cartão CNPJ); canal de privacidade
contato@arestagencia.com.br (agente de pequeno porte, sem encarregado obrigatório). `gerar_legal.py` gera
`docs/legal/privacidade|termos|reembolso/` e `docs/legal/aviso.js` (aviso de privacidade no rodapé da tela, "Entendi",
localStorage `aviso-privacidade` com versão; NÃO há cookies de propaganda nem analytics em nenhum site; se um dia entrar
analytics, o aviso precisa virar consentimento opt-in antes de carregar o script). Mudou um dado/uso? Atualize o texto e
`ATUALIZADO` em gerar_legal.py e a `VERSAO` do aviso. Rodapé de galeria, página dos bailes, painéis e páginas de entrega
antigas: links Privacidade/Termos/Reembolso + razão social e CNPJ (Decreto 7.962/2013). Fontes servidas pelo site
(`docs/fonts/fontes.css`, Inter Tight + Instrument Serif, OFL; sem Google Fonts; só o telão reserva ainda usa Google Fonts).
Formulários: compra/promo/resgate com aviso de uso dos dados + links; "Lembrar meu nome e e-mail neste aparelho" é opt-in
(`guardarComprador()`; desmarcado apaga `comprador`); "Me avise" exige checkbox de autorização e manda `consentimento: true`
(função `avise-me` recusa sem ele e grava `avisos.consentimento_em`). IP de `avisos` e `tentativas_codigo` some em 2 dias
(pg_cron `lgpd-limpar-ips`). Reembolso: código não resgatado em até 7 dias (proporcional em pacote); vídeo entregue só por
defeito. Retenção declarada: compras 5 anos, "Me avise" até 12 meses após o baile (limpeza MANUAL, decisão da Aresta).
E-mails de entrega e de códigos (`_shared/pagamento.ts`, publicado em mp-webhook, status-pedido e resgatar-codigo) têm rodapé com razão social, CNPJ e links Privacidade/Termos/Reembolso (`RODAPE_HTML`/`RODAPE_TEXTO`). Mudou o arquivo: publique de novo as três funções.

## Nunca

- Apagar páginas publicadas ou arquivos do Drive.
- Mudar o slug de uma entrega já publicada (o cliente já tem o link).
- Marcar "Página no Ar" sem confirmar que o deploy terminou com sucesso.

## Dashboards

**Rodapé e WhatsApp:** rodapé de todas as páginas (HUB, painéis, páginas de entrega antigas) = "ArestAgência - Produção de Conteúdo". Exceção: página dos bailes e galerias SEM essa linha (16/12/2026, pedido da Aresta); lá o rodapé começa por "Não quer que o seu vídeo apareça…?" + quebra de linha + "Fale com a gente e retiramos.", depois os links legais e a razão social. Painéis e páginas de entrega têm botão flutuante do WhatsApp (canto inferior direito, wa.me/5561991283546 com mensagem pronta); o HUB interno não tem.

**Abertura dos painéis:** sempre 80% da altura da tela (`height:80svh`), mosaico ou foto (foto em `object-fit:cover` com degradê para o texto). Título e números se ajustam à altura. No lightbox aparecem só o título e o nome do arquivo (a linha cliente · mês fica escondida).

**Revisão de design dos painéis (nov/2026):** miniaturas da grade e do mosaico vêm do próprio site (`/m/<id>.jpg`, 360px, geradas por `miniaturas()` em gerar_hub.py para TODOS os conteúdos dos painéis; até 600 downloads do Drive por rodada, `MINI_LIMITE`); se faltar, a página cai no thumbnail do Drive. No celular a barra fixa mostra só busca + botão "Filtros" (com contador); os filtros abrem por cima ao tocar. Título do card sem repetir categoria/pessoa da linha de baixo (`tituloCurto()`); selo só para Foto e Carrossel. No celular a abertura mostra só conteúdos, vídeos e meses. Meses, números e títulos na fonte sem serifa (a serifada só na frase "Tudo o que já criamos juntos"). Foco visível, lightbox prende o Tab e devolve o foco ao card, destaque abre pelo teclado.

**Exceções por painel (JSON):** `"layout": "tipo"` troca a separação por mês por colunas por tipo (vídeos à esquerda, fotos à direita; carrosséis numa terceira se houver), mais recentes primeiro, mês como filtro e na linha de baixo do card; escolher Vídeos ou Fotos mostra uma coluna só. `"hero": {"altura": 90, "compacto": true}` muda a altura da abertura (% da tela) e diminui o texto. `"edicoes": {"rotulo": "Edição", "anos": ["2025","2026"]}` adiciona filtro por ano (edição) com os anos listados + qualquer ano que apareça nos meses (2027 entra sozinho). `"capa_pos": "center 100%"` = object-position da foto de capa. Usado no Samba ao Quadrado (no Drive só há conteúdo de 2026; 2025 aparece com 0).

**Player no celular (painel_template.html):** o iframe do Drive é desenhado em 540x960 (vertical) ou 960x540 (horizontal) e reduzido para caber. Botão grande "Tela cheia" (só no celular, vídeo e foto): usa a tela cheia do navegador (Android, gira para paisagem em vídeo horizontal); no iPhone, que não tem tela cheia para isso, a caixa ocupa a tela inteira e o vídeo horizontal com o celular em pé gira 90°. Botão de sair no canto e o X também sai da tela cheia antes de fechar. de clientes (atualização automática)

Cada cliente tem um dashboard fixo em `https://entregas.arestagencia.com.br/<cliente>/` com todos os vídeos e
fotos do Drive, filtros por Cliente, Mês e tipo. Config em `paineis/<cliente>.json`:
`slug` (ex.: `universa`), `titulo`, `marca` (nome grande da capa), `drive_raiz` (id da pasta raiz no Drive),
`cliente_unico` (opcional: use quando a raiz já contém as pastas de mês, sem subpastas de marca),
`clientes` (ordem dos filtros), `capa` (opcional: id de foto do Drive ou caminho no site, ex. `/capas/raul-paola-capa.jpg`; substitui o mosaico,
mostrada inteira, sem corte, com o nome logo abaixo; **sempre horizontal**, nunca foto vertical, porque fica ruim no notebook), `destaque` (opcional: lista de ids de vídeos 16:9 mostrados grandes, com player, acima da grade e fora
dela) com `destaque_titulo` opcional (sem ele, só o vídeo) e
`itens` (preenchido pelo robô). `agrupar_por: "edicao"` (Sarau): agrupa pela pasta da edição em vez do mês e troca o filtro de cliente
pelo de linha (`linhas`, rótulo em `rotulo_clientes`), tirando a linha do começo do nome da pasta
("After Secreto - Tonhão - Janeiro.24"). Painel com um mês só (freelancer) esconde sozinho o período, o filtro e o título de mês.

Estrutura esperada no Drive: `raiz / [NN. ]Marca / N. Marca - Mês.AA / arquivos` (subpastas como `Fotos`
são lidas). **Carrosséis:** uma subpasta cujo nome começa com "Carrossel" vira UM item `tipo: "carrossel"` com
`slides` (fotos e/ou vídeos) na ordem natural do nome dos arquivos (1, 2, … 10). No dashboard abre um player
deslizante (arrastar/setas, baixar slide atual) e há o filtro "Carrosséis"; no PDF ganha seção própria. Pastas de mês fora do padrão são ignoradas e aparecem como AVISO no log.

**Robô:** `.github/workflows/atualizar-paineis.yml` roda de hora em hora (minuto 17) e também sob demanda
(REST: `gh api -X POST repos/arestaagencia-cloud/entregas/actions/workflows/atualizar-paineis.yml/dispatches -f ref=main -f 'inputs[forcar]=true'`). Ele executa `atualizar_painel.py` para cada `paineis/*.json` e só
faz commit se o Drive mudou. Lê o Drive pela API oficial se o segredo `GDRIVE_API_KEY` existir no repositório;
sem ele, usa a listagem pública das pastas (precisam estar como "qualquer pessoa com o link").

**Novo cliente:** criar `paineis/<cliente>.json` com slug, titulo, marca e drive_raiz, rodar
`python3 atualizar_painel.py paineis/<cliente>.json --forcar` (ou o workflow com "forcar"), conferir e publicar.

Dashboards no ar: `universa` (9 marcas, raiz = pasta Universa) `niso` (Niso Engenharia), `faber` (Clínica Faber), `equipe-prime`, `sarau` (Sarau Secreto) `raul-paola` (freelancer, pedido de noivado), `raul-paola-almoco` (freelancer, Almoço de Noivado, criado vazio em 13/12/2026: pasta "Raul & Paola - Almoço de Noivado" em Clientes Freelancers com "01. Raul & Paola - Almoço de Noivado - Dezembro.26"; só fotos, layout "galeria" (mosaico por nome do arquivo); `capa` a definir pela Aresta). Painel sem arquivos não quebra mais: some o período e aparece "Os conteúdos aparecem aqui assim que forem publicados." e `hive` (freelancer, criado vazio em 04/12/2026, pasta "HIVE" em Clientes Freelancers com "01. HIVE - Dezembro.26"; layout "galeria" desde 07/12/2026: vídeos primeiro lado a lado na mesma altura, depois mosaico de fotos com verticais e horizontais misturadas em linhas de altura igual, fotos por nome do arquivo, 60 e "Ver todas"), todos com
`cliente_unico` e raiz = pasta do cliente. Ao criar um novo, atualize também `relatorios/clientes.json` (campo `painel`).

**Painel interno (HUB de entregas)**, desde 02/12/2026 em `https://hub.arestagencia.com.br/operacao/` (repo `hub`).
**Regra de endereços:** em `entregas.arestagencia.com.br` fica SÓ o que o cliente vê (painéis `/<cliente>/`, páginas
de entrega antigas, `/bailes/` público e galerias, PDFs, miniaturas `/m/`, capas). Tudo que é interno da equipe fica
em `hub.arestagencia.com.br`. Endereços internos antigos em entregas viraram redirecionamento: raiz `/` →
hub/operacao/, `/admin/*` → hub, `/bailes/painel/` → hub/operacao/bailes/ (páginas estáticas, ninguém regera).
Exceção por enquanto: o telão `/bailes/telao/` continua em entregas (ajustes e numeração ficam guardados no navegador
daquele endereço, e o template é reaproveitado pelo app do Mac, que funciona sem internet).
Como funciona: a página (`hub_template.html`) não leva dados. O robô (`gerar_hub.py`, segredo `HUB_SENHA`) publica
os dados cifrados (AES-GCM/PBKDF2) em `entregas/docs/hub-dados.json` (`{"cifra", "atualizado"}`); a página busca esse
arquivo (GitHub Pages libera CORS) e decifra com a chave. Links e imagens dos painéis são absolutos para entregas
(`SITE` em gerar_hub.py e no template). A página só precisa ser regerada quando o template muda:
`python3 gerar_hub.py --pagina ../hub` e commit/push no repo `hub`. Login único: a Operação aproveita o token de quem
já entrou no Hub na mesma aba (sessionStorage `aresta-admin-s`), e o Hub aproveita o da Operação (`aresta-hub-s`);
o painel de bailes aproveita os dois. Sair em qualquer um sai dos dois.
Novo dashboard aparece sozinho no painel interno. Nunca publique o painel interno sem senha.

Layout: `painel_template.html` + `gerar_painel.py`. Endereço antigo `/painel-universa-k7q2/` redireciona para `/universa/`.

## Relatórios mensais em PDF

> Os PDFs são feitos em chats próprios, com a skill "relatorio-mensal-pdf". O chat de gestão da plataforma
> (painéis, robô, painel interno, Notion) não gera PDFs. Mudanças no fluxo do PDF: atualize esta seção E a skill.

Fluxo **manual**, feito no chat no fim de cada mês (sem robô nem fila). A equipe pede no chat, por exemplo:
"gera o PDF da Vitrinni de outubro, 2 diárias: 03/10 das 8h às 12h30 no Lago Sul, 17/10 das 14h às 17h45.
Obs: …". Se faltar cliente, mês ou as diárias, pergunte antes de gerar.

Vale para **todos os clientes da pasta "Clientes Ativos"** do Drive (`1Xr_yQthvOFYcNoVwMxeBOHLC5VrKoZH2`,
com "1. Clientes Recorrentes" e "2. Clientes Freelancers"). A lista com as pastas de cada um fica em
`relatorios/clientes.json`; se o cliente pedido não estiver lá, procure-o em Clientes Ativos e adicione.

1. Ache o cliente em `relatorios/clientes.json`:
   - com `painel` (ex.: clientes da Universa): o pedido leva `painel` e `mes`;
   - sem painel: ache no Drive (search_files com parentId) a pasta do mês dentro de `entregas`
     (padrão "N. Cliente - Mês.AA") e passe o ID em `pastas: [...]`. Clientes por projeto (sem meses, ex.:
     Tuiuti "Segunda Leva de Conteúdos"): passe a pasta do projeto em `pastas` e o nome em `periodo`
     (`mes` pode faltar). Se não ficar claro qual pasta usar, pergunte.
2. Escreva `relatorios/pedidos/<cliente-slug>-<AAAA-MM ou projeto>.json` com `id, cliente, mes/periodo,
   painel ou pastas, diarias[{data, entrada, saida, local}]` e `obs`. Commit + push.
3. O push dispara `.github/workflows/gerar-pdf.yml`: atualiza o painel com o Drive, baixa as capas e imprime
   o PDF (`gerar_pdf.py` + `relatorio_template.html`) em `docs/relatorios/<cliente>-<mes>-<4 hex>.pdf`.
   Acompanhe: `gh api "repos/arestaagencia-cloud/entregas/actions/workflows/gerar-pdf.yml/runs?per_page=1"`
   (API REST; GraphQL não funciona). No log, "PDF: …" = ok; "FALHOU" = mês sem conteúdo ou erro.
4. `git pull` e leia o pedido: agora tem `link_pdf`, `pdf` e `resumo`. Envie o arquivo no chat (SendUserFile)
   e o link `link_pdf`.

O PDF: capa (mosaico + cliente + mês), resumo (números, diárias, observações), vídeos (15 por página),
fotos (até 20, "+N no seu painel"), página final com QR code para o dashboard (ou, sem dashboard, para a pasta da entrega no Drive). Cada miniatura é um link
invisível que abre o arquivo no player do Drive (`/file/d/<id>/view`).

## Notion · sincronização de Conteúdos com o Drive

Integração "Robô ArestAgência" (segredo `NOTION_TOKEN`) com acesso às databases Conteúdos, Serviços e Clientes.
Script `notion/sync_conteudos.py`, workflow "Notion · sincronizar conteúdos" (`notion-sync.yml`, input `aplicar`):
sem `aplicar` só gera a prévia no log (entre `=====RELATORIO=====` e `=====FIM=====`); com `aplicar` cria/corrige.
Regras: vídeos e carrosséis dos painéis (fotos não); casa pelo ID do Drive no Link e depois pelo nome; não renomeia
páginas existentes; ajusta Link, Clientes, Serviços ("Cliente - Mês.AA", marcas da Universa também "Universa - Mês.AA"),
SubCategorias Universa, Tipo de Conteúdo (Reels | Vídeo Horizontal pela proporção da capa | Carrossel) e Status
("Entregue e Aprovado" se vazio/em produção). Duplicatas pelo nome: fica a mais antiga, as outras vão para a lixeira.
Nunca mexe em Formato, Data de Publicação e Desenvolveu. Rode sempre a prévia antes de aplicar.
**Automático:** o robô dos painéis roda `sync_conteudos.py --auto` toda vez que o Drive muda (de hora em hora):
cria/corrige páginas sozinho, mas nunca manda duplicatas para a lixeira e não aplica nada se houver mais de 60
mudanças de uma vez (fica um aviso no log; aí rode a prévia à mão).
Primeira sincronização (12/11/2026): 154 criadas, 169 corrigidas, 8 duplicatas na lixeira; 392/392 corretos.

**Capas e lista do que falta no Drive:** `notion/capas.py` (workflow "Notion · capas dos conteúdos", `notion-capas.yml`)
põe como capa de cada página de Conteúdos a miniatura do arquivo do Link (pasta/carrossel: 1º arquivo; imagem com
o mesmo nome do vídeo na pasta tem prioridade), publicada em `docs/capas/<id do Drive>.jpg`. Troca só capas
genéricas (vazia, placeholder "Novo_Conteúdo" do modelo, galeria do Notion); capas enviadas à mão ficam.
Páginas cujo arquivo não abre no Drive vão para a lista "sem Drive" (CSV no log, entre `=====CSV=====`).
O robô roda `capas.py --auto` junto com a sincronização. 12/11/2026: 174 capas; 274 páginas fora do Drive.

## Botão "Baixar tudo" (zip)
Se a pasta do mês tiver UM arquivo .zip (direto na pasta, não em subpasta), o robô grava `"zip": {"id","nome"}` no JSON do painel e o painel mostra o botão "Baixar tudo" no topo (link direto de download do Drive). `bytes` é opcional (mostra o tamanho) e é preservado enquanto o id for o mesmo. Zips nunca entram na grade. Mais de um zip = aviso, sem botão.

## Formato de cada conteúdo (vertical x horizontal)
O robô mede a miniatura de cada vídeo/foto no Drive e grava `"fmt": "h"` ou `"v"` no item (só mede arquivos novos; reaproveita o resto). Sem miniatura ainda, usa "horizontal"/"vertical" no nome como pista, senão tenta na próxima rodada. No painel, dentro de cada mês/edição os verticais aparecem primeiro e depois os horizontais numa grade própria em 16:9 (padrão de todo o sistema: vertical antes de horizontal); o player do lightbox abre em 16:9 para os horizontais. Carrosséis ficam sempre na grade vertical.

## Filtro por categoria (ex.: Equipe Prime por empreendimento)
`"categorias": {"rotulo","lista","apelidos","geral","geral_apelidos"}` no JSON do painel. A categoria vem do 1º trecho do título (antes do " - "), sem acento; "Geral" vai para `geral` ("Gerais"). Se o nome aparecer no meio do título (ex.: "Cada Detalhe - Rubi - Fábio"), classifica mesmo assim; sem nenhum nome, vai para Gerais. Só muda a exibição (DATA); o JSON, o Notion e os PDFs continuam com o cliente original. Para listar os fora do padrão: `categoria(titulo, cfg["categorias"])` em gerar_painel.py retorna (categoria, "inicio"|"meio"|"nenhum").

## Filtro por corretor (Equipe Prime)
`"corretores": {"rotulo","lista","apelidos"}` no JSON. Procura cada nome/apelido (sem acento, palavra inteira) em qualquer parte do título; um vídeo pode ter mais de um corretor ("Raquel e Escobar") e aparece nos dois. Item ganha `cor: [...]` no DATA; o card mostra "Empreendimento · Corretor". Corretor novo = acrescentar na `lista` (apelido curto, ex.: "Poli", em `apelidos`). Funções: `corretores(titulo, cfg["corretores"])` em gerar_painel.py.
Com `categorias.regioes` ({"Sudoeste":[...], ...}) o filtro vira dois níveis: linha "Região" (Todos, regiões com conteúdo, Gerais) e, ao escolher uma região, a linha "Empreendimento" só com os dela. Região sem conteúdo não aparece (ex.: Águas Claras até sair vídeo do Montana). Empreendimento novo = colocar na `lista` e na região certa.

## Clínica Faber: Tópico + Quem grava
Mesmo mecanismo (`categorias` com rotulo "Tópico" e `corretores` com rotulo "Quem grava"). Faber tem também `categorias.palavras`: {tópico: [palavras-chave]} em ordem de prioridade, usado quando o 1º trecho do nome não é um tópico (ex.: "Ranger dos dentes" → Bruxismo). Sem nada → Gerais.

## HUB (painel interno) · layout "Sala de Projeção" (18/11/2026)
Duas áreas, com menu fixo (Upload, Painéis): **Upload** no topo ("Produção da casa" com KPIs e mix logo abaixo do título, e os números sobem na hora a cada arquivo enviado pelo Hub; upload à esquerda com cliente e mês pesquisáveis por texto; calendário de uploads à direita com a foto de quem enviou, lida do dono do arquivo no Drive via login Google, por pasta de mês conhecida em `pastas.meses`; sem login aparece "Mostrar quem enviou") e depois **Painéis** ( os gráficos por mês/cliente e a lista de últimos uploads foram removidos a pedido). Antes eram quatro: **Painéis** (cards Recorrentes x Freelancers, sem sigla, sem selo e sem prévia de filtros; recorrentes usam o mosaico da capa do painel, freelancers a foto horizontal da capa; "Último mês", Abrir em nova aba), **Upload**, **Métricas** e **Calendário**. Tudo vem do JSON cifrado gerado por `gerar_hub.py` (`{"paineis", "metricas", "gh", "gerado"}`).
- **Acesso (login Google):** o HUB abre com "Entrar com Google". A página lê o documento "Chave do Hub" (id em `hub.json` → `chave_drive`, pasta 1p6SaxjeKDNJZRnDT1E2InNCWBz7IFsLx, dono aresta.agencia@gmail.com) pela API do Drive com a conta da pessoa; o texto do documento é a senha que decifra os dados (igual ao segredo HUB_SENHA). Quem entra = quem tem o documento compartilhado (e está nos usuários de teste do Google Cloud). O mesmo login libera o Upload. A senha continua valendo como "senha de emergência" (link no login; sessão de 1 h, sem upload). Sessão sempre com Google: nada fica salvo no aparelho (só sessionStorage da aba, para sobreviver ao recarregar); quando o token do Google vence (1 h) ou dá 401, o HUB fecha e volta para o login (espera terminar um envio em andamento). Foto da conta no canto superior direito com menu Trocar de conta / Sair (Sair revoga o token). Para tirar alguém: remover o compartilhamento do documento E trocar a senha (novo texto no documento + novo segredo HUB_SENHA + rodar o robô com forcar), porque a pessoa pode ter guardado a chave no navegador. `client_id` e `chave_drive` ficam visíveis na página (não são segredo).
- **Pasta Indefinido (padrão do upload):** `1. Clientes Ativos / 0. Cliente Indefinido / 00. Mês Indefinido` (id em `hub.json` → `pasta_indefinido`). O upload começa com "Cliente indefinido" e "Mês indefinido": sem cliente, o arquivo vai com o nome original; com cliente e sem mês, vai com o nome no padrão do cliente. Nada lá entra nos painéis (o robô não lê essa pasta), não sobe os números nem dispara o Atualizar. O Hub mostra quantos arquivos aguardam organização. Organizar = mover para a pasta certa (hoje à mão no Drive).
- **Abertura:** seção "Hub de entregas" no topo, com mosaico animado das capas (`capas`) de todos os painéis intercaladas e as métricas (conteúdos entregues, painéis ativos e barra com quantidades de fotos/vídeos/carrosséis). O card "Produção da casa" saiu da seção de upload. Ao escolher um cliente no upload, o mês já vem no mês atual (existente ou "+ criar pasta"); Indefinido só é padrão para "Cliente indefinido".
- **Criar cliente e mês pelo upload:** digitar um cliente que não existe oferece "+ Criar cliente em Recorrentes/Freelancers" (`hub.json` → `pastas_tipo`); a pasta "Cliente" é criada no envio (se já existir com o mesmo nome, usa a existente). O mês lista do mês passado até 2 à frente como "criar pasta" e aceita digitar qualquer mês ("fev 27"). Com login, o Hub lê as pastas de mês direto do Drive (pega as criadas depois da última atualização) e lista clientes que existem no Drive sem painel ("sem painel"). Cliente novo só aparece nos Painéis depois de criar o `paineis/<slug>.json`.
- **Nova versão de um vídeo (upload):** o Hub lê os arquivos da pasta de destino e compara pelo nome sem versão (`semVersao()`: tira só a ÚLTIMA marca "V.N" do fim ou antes de " - Pessoa", o "F." e as palavras do nome do cliente; "Apresentações V.10 Manda" e "V.11" continuam diferentes). Se o vídeo já existe, sugere a próxima versão e mostra "Nova versão de X"; depois de enviar, manda a anterior para a LIXEIRA do Drive (recuperável por 30 dias), a não ser que marquem "Manter a versão anterior também". Nova versão não soma nos números. A busca de versões olha também as subpastas do mês (até 3 níveis, ex.: Apresentações/Magrão Verticais) e a nova versão é enviada para a mesma subpasta da anterior. A versão escrita no arquivo original ("… - V.3") é mantida. Sem `categorias`, se o título já começa pela 1ª palavra do cliente ("Sarau Junho…", "Niso - …"), o nome não repete o cliente. Abertura voltou para ~80% da altura (pedido da Aresta). No Notion, `sync_conteudos.py` tem uma 3ª passada: vídeo novo sem página casa com a página cujo Link aponta para um arquivo que saiu do Drive e tem o mesmo nome sem versão (só se for única) e troca o Link, sem criar página nova (o Nome da página não muda).
- **Duas abas de upload (02/12/2026, substitui a detecção automática de versão):** no topo do card, "Novo conteúdo" |
  "Nova versão" (`MODO`). **Novo conteúdo** nunca substitui nem manda nada para a lixeira; se já existe na pasta do mês
  um conteúdo com o mesmo título (`semVersao()`), bloqueia e pede para mudar o título ou usar a outra aba (`x.parecido`).
  **Nova versão** esconde o mês. Desde 03/12/2026 lê TODA a árvore do cliente (`arvoreCli()`, até 5 níveis, ex.:
  Tuiuti > Contrato 3 > "05. Tuiuti - Contrato 3 - Primeira Leva - Setembro.26"; o mês vem da pasta "Mês.AA" mais
  próxima), sem limite de meses (antes eram 3 meses e só pastas de mês no 1º nível, por isso a Tuiuti ficava sem nada).
  Acha o original sozinho (`sugerirOrig()`): nome igual sem versão e cliente, ou palavras em comum (`parecenca()`,
  Jaccard ≥ 0,5 e 0,15 à frente do 2º); mostra "Encontrado automaticamente · Trocar". Se não tem certeza (ex.:
  "Egressos" com Vertical e Horizontal), mostra uma busca própria (`opcoesOrig()`, lista de botões; a datalist do
  navegador saiu porque não filtrava no Safari/celular). Nome = o do original com a versão seguinte (`nomeVersao()`;
  a versão escrita no arquivo novo não conta, só a do campo Versão), enviado para a mesma pasta do original; as
  versões anteriores daquele conteúdo vão para a lixeira por padrão ("Manter a versão anterior também" desliga).
  Versão não soma nos números (`enviarVersoes()`). A página mora no repo `hub`: depois de mudar `hub_template.html`,
  `python3 gerar_hub.py --pagina ../hub` e commit/push lá.
- **Sistema visual (revisão de design, nov/2026):** dourado só para a ação principal (Escolher arquivos/Enviar), o que está ativo (menu, dia de hoje) e avisos; "Atualizar sistema" é botão discreto (fica dourado só rodando). Títulos só na sans (a serifada saiu). Abertura com ~56% da altura e mosaico pausado fora da tela ou com o mouse em cima. Upload e calendário em cards iguais. Calendário: cada cliente tem cor e sigla (`sigla()` em gerar_hub.py; uma palavra = 3 letras, "UNI"), legenda embaixo e clique no dia abre a lista completa. Acessibilidade: foco visível dourado, aviso com aria-live, menu da conta com Esc/aria-expanded, campos de cliente/mês como combobox ARIA, `color-scheme: dark`, alvos de 44px no celular.
- **Topo:** uma linha só e fixa: Atualizar sistema (+ "Atualizado em") · logo ARESTAGÊNCIA · menu Início/Upload/Painéis · foto da conta. Mosaico da abertura usa `mosaico` (até 24 capas por painel), 14 colunas no desktop. **Miniaturas do HUB são servidas pelo próprio site** (`docs/m/<id>.jpg` 240px; `docs/m/c/<id>.jpg` 640px para capa de card de freelancer), geradas por `miniaturas()` em gerar_hub.py (reaproveita `docs/capas/` ou baixa do Drive devagar, até 400 por rodada; apaga as que não são mais usadas; precisa de Pillow no workflow). O Drive bloqueia (429) quando a página pede centenas de miniaturas de uma vez; sem miniatura local o HUB cai no thumbnail do Drive. `qualidade()` avalia cada miniatura (cache `docs/m/_qualidade.json`): evita quase lisas, pretas, estouradas/brancas (desvio < 20, média fora de 24–205, >45% quase branco ou >85% quase preto) e marca rosto (OpenCV haarcascade, `opencv-python-headless<5` no workflow). Card usa as 8 boas mais recentes; mosaico usa só as boas, com rostos primeiro. Rodapé: só "ArestAgência · Brasília".
- **Upload:** envio direto ao Drive pelo navegador (Google Identity Services, escopo `drive`, ID do cliente OAuth em `hub.json` → `google_client_id`; app no Google Cloud em modo Teste, só usuários de teste entram; projeto "Hub Entregas" da conta aresta.agencia@gmail.com, origem autorizada https://entregas.arestagencia.com.br). Escolhe cliente e mês; se o mês não tem pasta, cria "NN. Cliente - Mês.AA" (numeração igual às existentes; antes procura uma pasta do mesmo mês para não duplicar). Renomeia no ato: com `categorias` → `F. Categoria - Título - Pessoa - V.N` (região sozinha = "Sudoeste · Geral"); sem → `F. Cliente - Título - V.N`; fotos com o mesmo título ganham número (`Título 1`, `Título 2`); .zip e outros mantêm o nome. Bloqueia nome repetido na lista ou já existente na pasta. Envio retomável em pedaços de 16 MB. Ao terminar sem erro, dispara o "Atualizar sistema". Opções de nome vêm de `nomes` (gerado por `nomes_upload()` em gerar_hub.py). Carrosséis continuam pelo Drive. O robô grava `pastas` ({clientes:[{nome,id}], meses:[{cliente,mes,id,nome}]}) em cada `paineis/*.json`.
- **Métricas:** totais, mix de formatos, conteúdos por mês da pasta de entrega (últimos 12) e por cliente.
- **Calendário:** dias de upload. Cada item tem `up` (AAAA-MM-DD): o robô grava a data do dia em que o arquivo apareceu no Drive (arquivos novos); itens criados desde 01/08/2026 foram preenchidos com o `createdTime` do Drive. Antes disso não há data. Em 17/11 aparece o pico da reorganização de Faber e Equipe Prime (arquivos reenviados).
- **Atualizar sistema:** mostra "Sincronizado há X" pela API pública do GitHub (repo público). Com o segredo `HUB_GH_TOKEN` (token fine-grained só deste repo, permissão Actions: read and write), o botão dispara `atualizar-paineis.yml`, acompanha e recarrega a página; sem o segredo, abre a página do workflow no GitHub para clicar em "Run workflow". O token vai dentro dos dados cifrados (só abre com a senha).

## Painel interno: subcategorias
`gerar_hub.grupos(cfg)` usa `gerar_painel.montar(cfg)` (o mesmo DATA do painel) e mostra no card de cada cliente as subcategorias com link já filtrado: Marcas (Universa), Tipo de Sarau, Região/Empreendimento/Corretor (Equipe Prime), Tópico/Quem grava (Faber). Qualquer filtro novo num painel aparece aqui sozinho.
Painel interno dividido em duas áreas: "Clientes Recorrentes" e "Clientes Freelancers". Padrão = recorrente; para freelancer, `"tipo_cliente": "freelancer"` no JSON do painel (ex.: raul-paola). Busca e ordenação valem para as duas áreas.

## Universidade Tuiuti
Drive: "Contrato N" (pasta-contêiner, o robô entra nela) > "NN. Tuiuti - Contrato N - Primeira Leva - Mês.AA" > (Verticais/Horizontais opcionais). Painel `tuiuti`: `filtro_pasta` {"rotulo":"Contrato","regex":"contrato\\s*\\d+"} lê o contrato do nome da pasta; `remover_titulo` tira "Tuiuti 2.2 - " do título. No Notion o cliente é "Universidade Tuiuti" e cada leva é um Serviço com o nome da pasta.
Equipe Prime: nome começando pela região ("Sudoeste - ...") vira "Sudoeste · Geral" (aparece dentro da região); "Geral" em qualquer trecho do nome = Gerais. Faber ganhou o tópico Periodontia.
Freelancers (`tipo_cliente: freelancer`): capa do painel com uma imagem só (`capa`; sem ela, usa a miniatura do vídeo horizontal mais recente) e o card no painel interno mostra essa mesma imagem em vez do mosaico.

## Sistema visual e acessibilidade (DESIGN.md, 01/12/2026)
Cores, fontes, cantos e regras de componentes estão em `DESIGN.md` (fonte da verdade; os templates são autocontidos, então copie os valores de lá). Revisão de 01/12/2026 (audit Impeccable): chips e Tudo/Vídeos/Fotos com `aria-pressed`, linhas de chips como grupo nomeado, lightbox nomeado pelo título e com foco no Fechar também no carrossel, contador com `aria-live`, card com nome completo (título, tipo, cliente, mês), chip sem resultado legível (cor `muted`, sem opacidade), busca com 16px no celular (painéis, galeria e página pública dos bailes), setas dos filtros 36px e limpar busca 32px, ícones em SVG no lugar de ‹ › ✕, cinzas soltos viraram `--line-2`/`--line-3`, mosaico com menos imagens no celular e pausado fora da tela, rótulos de 10px dos bailes subiram para 11px. Para conferir à mão: abra um painel no celular e navegue com Tab/Esc no computador. Segunda rodada (01/12/2026): número do chip ativo com contraste ok; cinzas e vermelho de erro dos bailes/galeria viraram `--line-2`/`--line-3`/`--erro`; no celular o WhatsApp do painel só aparece depois da abertura (resolvia a sobreposição com "Filtros" no Samba ao Quadrado); fontes do Google sem bloquear (painel, galeria, /bailes/); HUB com h2 em "Enviar nova entrega" e "Uploads" (entra no ar na próxima vez que o robô regerar o HUB). **HTML do painel enxuto:** `enxugar()` em gerar_painel.py tira `pasta`, arredonda `r` e omite `titulo` quando é o nome do arquivo sem extensão (a página reconstrói); só a página muda, `montar()` (HUB, PDF) continua igual. Sarau: 691 KB → 522 KB.

## Padrão de fontes (01/12/2026)
Igual ao painel `/bailes/painel/`: **Inter Tight em tudo** (títulos 700 em caixa alta com letter-spacing .03em, eyebrow .42em, números 600 com `font-variant-numeric: tabular-nums`) e **Instrument Serif só na frase de destaque** abaixo do título (regular, cor `--ink-2`). Nada de JetBrains Mono (saiu do HUB). Vale para HUB, painéis e páginas novas.

**Bailes nas métricas do HUB (01/12/2026):** `videos_bailes()` em gerar_hub.py lê pela chave pública do Supabase (a de `bailes_template.html`) os vídeos ativos de bailes abertos e soma em conteúdos/vídeos da abertura do HUB (+1 em painéis ativos) e no calendário (dia de `criado_em`, cliente "Bailes", link `/bailes/painel/`). Sem acesso, segue sem eles. O mosaico da abertura do HUB não pausa mais com o mouse (só fora da tela).

## Hub de Bailes (desde 24/11/2026)
Duas páginas, geradas por `python3 gerar_bailes.py`:
- **Pública `/bailes/`** (`bailes_publico_template.html`): mosaico, TODOS os bailes já cobertos (desde 14/12/2026, pela
  função SQL `bailes_publicos()`, security definer, ignora slugs com "teste"; encerrados aparecem com selo "Vendas encerradas"
  e o card abre o WhatsApp com mensagem pronta) do mais
  recente ao mais antigo, separados por ano; cada card abre a galeria do baile (`eventos.url_galeria`), com o logo do
  parceiro (de `bailes.json`). Campo de código escondido desde 14/12/2026 (pedido da Aresta): só aparece com `?codigo=` (QR do cartão), que confere o código e leva à
  galeria do baile para o qual ele foi vendido. **Sem nenhuma métrica.**
- **Interna `hub.arestagencia.com.br/operacao/bailes/`** (desde 02/12/2026; antes `/bailes/painel/`, que agora redireciona)
  (`bailes_template.html`, login Google igual ao HUB; `gerar_bailes.py --hub ../hub` escreve no repo `hub`; logos dos
  parceiros e o qrcode.min.js vêm de entregas; as funções `painel-bailes` e `codigos-admin` aceitam a origem do hub): métricas e códigos. Aparece no HUB
  como card na coluna **Freelancers**, vindo de `hub.json` → `extras` (url `/bailes/painel/`; `gerar_hub.py` leva a
  lista para os dados cifrados e `cardExtra()` em `hub_template.html` desenha o card). Capa do card: `docs/bailes/capa.jpg`.
- **Organização do painel interno (30/11/2026):** abertura com mosaico das capas de TODOS os bailes (vídeos lidos pela
  chave pública, intercalados por baile; baile novo entra sozinho; sem vídeos, fica sem mosaico), depois números,
  Desempenho por baile, Coberturas e, por último, Códigos de resgate. Card do baile mostra o logo do parceiro (de
  `bailes.json`, injetado como `LOGOS` por `gerar_bailes.py`) e a linha "Vendidos" com todos os números vendidos em ordem
  (Nº 03 · Nº 12), sem a quantidade (`mais_vendidos` da função agora vem sem limite).
  Lista "Vendas (N)" no card (01/12/2026): todas as vendas (até 300), com nome completo e e-mail inteiro (painel só da
  equipe), tabela que rola/arrasta para o lado (`.rolar`; mouse arrasta, celular rola com o dedo) e o "Nº NN" é link
  para o vídeo FINAL comprado no Drive (`ultimas[].final` = `videos_finais.final_drive_id`).
- **Ajustes de 15/12/2026 (pedido da Aresta):** card "Bailes" na página inicial do Hub (`renderInicio()` em admin_template.html,
  para quem tem a Operação) → `/operacao/bailes/`; o card "Bailes" da Operação (`hub.json` → `extras`) abre a página
  pública `https://bailes.arestagencia.com.br`. No card de cada baile: "Vendas (N)" sem cortesias e lista à parte
  "Cortesias (N) · não contam como venda" (`tabelaVendas()`); os números em "Vendidos" abrem o FINAL no Drive
  (`linkVideo()`, id vindo de `ultimas[].final`). Janelas "Códigos de resgate" e "Interessados" viraram pop-up
  (`.cod` com fundo escurecido e a página visível atrás; clicar fora, Esc ou × fecha).
- **Ajustes de 15/12/2026, 2ª rodada (pedido da Aresta):** painel interno de bailes só para **aresta.amon@gmail.com**
  (`LIBERADOS` em `painel-bailes` e `codigos-admin`; além da Chave do Hub). O card "Bailes" do início do Hub depende da
  área `bailes` na tabela `acessos` (projeto gestão; a função `acesso` agora aceita `bailes`). Para liberar outra pessoa:
  e-mail em `LIBERADOS` nas duas funções + linha `acessos (email,'bailes','editar')`. Lista "Cortesias (N)". Pop-up
  Interessados: logo do parceiro no topo e "Avisar que os vídeos chegaram" depois da lista. "Desempenho por baile" foi
  para depois de "Coberturas", em duas colunas: Comparativo (barras) e **Ritmo das vendas** (`ritmo()`: vendas acumuladas
  por dia depois do baile, uma linha por baile, até 6 bailes, eixo de 7 a 30 dias, cores categóricas validadas no dataviz
  para fundo #0f0f0f, rótulo no fim da linha e dica ao passar o mouse). **Observações** em cada card (`blocoObs()`):
  texto livre salvo na tabela privada `eventos_obs` (evento_id, texto, atualizado_em/por; RLS sem políticas) pela ação
  `obs` da `codigos-admin`; `painel-bailes` devolve `obs` por baile. Nada disso vai para a página pública.
- **Coberturas resumidas (15/12/2026, pedido da Aresta):** cada card de baile tem a MESMA capa do hub público (mosaico 3x2
  das capas dos vídeos, de `bailes_publicos()`, + logo do parceiro no centro; `carregarCapas()`/`capaMos()`). Chave
  "Dados detalhados" no título da seção (`#tglDados`, guardada no navegador em `bailes-detalhes`; padrão DESLIGADA = resumo):
  resumo mostra capa, data · local, nome, os 4 números e Abrir galeria / Copiar link / Interessados; ligada mostra também
  os detalhes, Vendas, Cortesias e Observações. O selo "Galeria aberta" saiu do topo do card e virou a linha "Galeria" nos detalhes.
- **Números ao vivo:** função `painel-bailes` do Supabase (projeto `arestagencia-bailes`, id `jlogxdjttufiiikiezfe`).
  A página manda o token Google no cabeçalho `x-google-token`; a função só responde se essa conta abre a
  "Chave do Hub" no Drive (mesmo controle de acesso do HUB). Devolve totais e, por baile: vídeos publicados,
  vendas, vídeos vendidos, arrecadado (bruto), Pix x cartão x dinheiro, vendas por dia, checkouts, downloads,
  estornos, mais vendidos, últimas vendas, códigos vendidos/a resgatar e alerta de venda paga sem e-mail enviado.
- **Galerias públicas de cada baile:** `https://entregas.arestagencia.com.br/bailes/<pasta>/` (ex.: `/bailes/idalhesamba/`),
  geradas a partir de `galeria_template.html` e da lista `bailes.json`
  (`pasta`, `evento` = slug no Supabase, `parceiro` opcional com `nome` e `logo`, arquivo em `docs/bailes/<pasta>/`;
  o logo aparece ao lado da marca, "ARESTAGÊNCIA × logo"; **sempre a versão toda branca do logo, PNG com fundo
  transparente, sem quadro nem fundo** (pedido da Aresta, 24/11/2026). Se o cliente só tiver o logo colorido, peça a versão branca). A galeria lê eventos/vídeos pela chave pública, abre a
  compra (função `criar-checkout`), mostra a confirmação (`?pedido=`) e o download (`?baixar=`). O Supabase guarda o
  endereço em `eventos.url_galeria`: é para lá que o Mercado Pago devolve o cliente e para onde aponta o link do e-mail.
  O endereço antigo `videos.arestagencia.com.br` (repo `arestaagencia-cloud/videos`) só redireciona para cá.
- **Códigos de resgate (genéricos desde 24/11/2026):** vendidos no baile, mais baratos, trocados depois por UM vídeo.
  **Valem para qualquer baile:** o código nasce sem baile (`codigos.evento_id` nulo) e o baile é escolhido NA VENDA;
  valor e métricas somam para esse baile e o resgate só vale para vídeos dele. Cartão que sobra serve no próximo baile.
  Tabela `codigos` (8 caracteres sem 0/O/1/I/L, exibidos `XXXX-XXXX`; status disponivel → vendido → resgatado;
  "Desfazer" volta para o estoque e limpa o baile). Painel interno, seção **Códigos de resgate** → "Vender e gerenciar":
  baile da venda (padrão: o mais recente aberto), código do cartão, valor (preço do baile em
  `eventos.preco_codigo_centavos`), Pix/Cartão/Dinheiro/Cortesia, nome e contato opcionais, mensagem pronta para
  WhatsApp (link direto da galeria do baile); preço por baile; gerar lote; **imprimir cartões** (A4, 10 por folha,
  "VALE 1 VÍDEO", QR para `https://entregas.arestagencia.com.br/bailes/?codigo=XXXXXXXX`, lib `docs/bailes/qrcode.min.js`);
  copiar lista; filtro por situação e por baile. Caixa **Estoque de cartões**: gerar mais, "Quais cartões" (todos ou um lote,
  lote = códigos criados no mesmo minuto; depois de gerar já seleciona o lote novo) para imprimir/copiar só aquele lote, e
  remover (lote inteiro ou "Remover" na linha); só remove código em estoque, nunca vendido/resgatado (ação `remover`). 50 códigos desde 25/11/2026. Função `codigos-admin` (mesmo acesso Google). **Código não marcado como
  vendido não resgata.** Galeria: `?codigo=` mostra o aviso (ou redireciona para a galeria do baile certo); na janela do
  vídeo, "Tenho um código" troca a compra pelo resgate (função pública `resgatar-codigo`, até 8 erros por IP a cada
  15 min, resgate atômico na função SQL `resgatar_codigo`). O resgate cria um pedido `origem: codigo`, valor 0, pago, e
  manda o e-mail de sempre. Métricas: vendas e arrecadado somam códigos vendidos (pelo valor da venda), sem contar o resgate.
  **Cortesia não é venda (30/11/2026):** códigos com `metodo: cortesia` ficam fora de vendas, arrecadado, compradores,
  vídeos vendidos e mais vendidos (e seus resgates também); aparecem à parte como "Cortesias" no painel (`codigos.cortesias`,
  `totais.codigos_cortesia`). Continuam contando em "a resgatar", porque ainda viram vídeo.
  Primeiro lote: 25 códigos (24/11/2026), preço no I Dá-lhe Samba R$ 35.
- **Pix dentro da galeria (26/11/2026):** a janela do vídeo tem "Pagar com Pix" (principal) e "Pagar com cartão".
  Pix: `criar-checkout` com `metodo: "pix"` cria o pagamento direto em `/v1/payments` (vence em 30 min,
  `external_reference` = pedido, mesmo `notification_url`) e devolve `copia_cola` + `qr_base64`; a galeria mostra
  "Copiar código Pix" (celular) ou o QR (computador), contagem regressiva, e confere `status-pedido` a cada 4 s
  (que agora consulta o Mercado Pago pelo `mp_pagamento_id` guardado no pedido, sem depender do webhook). Pago =
  mesma tela de confirmação de sempre; expirado = "Gerar um novo Pix". Recarregar a página no meio do Pix mostra o
  mesmo código (sessionStorage `pix-<pedido>`). Assim a pessoa não sai da página nem cai no app do Mercado Pago.
  Cartão continua pelo Checkout Pro (pode abrir o app do Mercado Pago no celular). Próximo passo combinado: cartão
  embutido (Card Payment Brick) com a Public Key de produção `APP_USR-572f6dc5-7b04-4f8a-aa0b-cad349ad0b0b`
  (não é segredo).
- **Página de entrega do vídeo (26/11/2026):** o link do e-mail e da confirmação (`<galeria>/?baixar=<token>`) abre uma
  página da própria galeria (não mais a página do Google Drive): player do Drive embutido (iframe `/file/d/<id>/preview`;
  o player próprio com `<video>` deu erro no celular e foi descartado a pedido da Aresta; iframe desenhado em 540x960 e
  reduzido para caber, senão os ícones do Drive ficam enormes no celular), botões **Baixar vídeo** e **Tela cheia**,
  validade do link e "Ver outros vídeos". Dados vêm de `download?t=<token>&formato=json` (sem `formato`, links antigos
  continuam redirecionando para o Drive); conta `downloads` a cada abertura. O download usa
  `drive.usercontent.google.com/download?id=<id>&export=download&confirm=t` (aceita Range e CORS; testado com 132 MB).
  Tela cheia: a do navegador no Android/computador; no iPhone a caixa do player ocupa a tela, com botão × para sair. Baixar: Android/computador = download
  direto (pasta Downloads); iPhone = carrega com barra de % e o 2º toque abre o compartilhar → "Salvar vídeo" (vai
  para o app Fotos); se falhar, cai no download direto. Link discreto "Abrir em outra aba" como reserva.
- **Atenção:** a checagem de vídeos novos da galeria (a cada 20 s) só roda na galeria; nas telas de estado
  (entrega, Pix, confirmação: `#estado` visível) ela recarregava a página sozinha (corrigido em 26/11/2026).
- **"Me avise" (desde 24/11/2026):** na galeria, enquanto não há vídeos, aparece o formulário "Quer saber quando o seu
  vídeo chegar?" (nome + WhatsApp e/ou e-mail); `?avise=1` (QR do telão) rola até ele. Função pública `avise-me`
  (até 60 cadastros por IP/hora; mesmo baile + mesmo e-mail/WhatsApp atualiza em vez de duplicar) grava na tabela
  `avisos` (sem acesso público). Painel interno: linha "Pediram aviso" e botão **Interessados** em cada baile:
  lista, "Enviar e-mail a quem falta" (só funciona com vídeos publicados; marca `email_avisado_em`), botão "Enviar"
  por pessoa no WhatsApp (mensagem pronta; marca `whatsapp_avisado_em`) e copiar lista. Ações `avisos`,
  `avisar_email`, `whats_avisado` na função `codigos-admin`.
- **Vídeo visto no telão (15/12/2026, pedido da Aresta):** o QR "Em edição" do telão (site e app) leva o número do vídeo
  que está na tela (`/avise/?de=telao&v=NN`); a galeria manda `v` para `avise-me`, que acumula em `avisos.videos_telao`
  (text[], sem repetir; a mesma pessoa escaneando outro vídeo soma o número). É SÓ registro: a mensagem e o e-mail de aviso
  continuam levando para a galeria completa (a pessoa pode ter vários vídeos). A ação `avisos` da `codigos-admin` devolve
  também `comprou` (números comprados neste baile: pedidos pagos pelo e-mail, e códigos vendidos no baile pelo WhatsApp do
  comprador). Pop-up Interessados: colunas "Viu no telão" e "Comprou" (dourado com ✓ = mesmo vídeo) e os números
  "Compraram" e "Compraram o que viram" (X de Y, só entre quem tem número do telão e comprou). Cadastros antigos não têm número.
- **Telão `/bailes/telao/`** (`bailes_telao_template.html`, sem login): no MacBook, escolhe o baile, adiciona a pasta
  do cartão (ou arquivos, ou arrasta) e toca cada vídeo N segundos (padrão 20, a partir do meio do vídeo), em loop.
  Os arquivos não saem do computador; novas levas entram no fim da fila e a numeração continua (números guardados por
  baile no navegador, editáveis na lista; o campo "Número do próximo vídeo" manda na contagem; "Recomeçar do 01"
  renumera a fila e "Esvaziar fila" também volta a contagem para o 01). **Número pequeno no canto superior esquerdo do vídeo** ("Nº 07"; a edição usa
  os mesmos números, P. 07 / F. 07). **Três escolhas independentes** na configuração (salvas no navegador):
  1) **TV deitada ou em pé**: em pé, o Mac e a TV ficam sem nenhum ajuste; a página desenha a imagem girada 90°
  (`.quadro`, container `quadro`, unidades `cq*`) e a TV é colocada em pé no suporte; 2) **lado do giro**
  (esquerda/direita, ou tecla R); 3) **com ou sem oferta** (tecla O). Com oferta: painel com a logo completa da Aresta
  (`docs/bailes/logo-aresta-completa.png`) × parceiro, "Se viu aqui? Garanta o seu vídeo completo", oferta do código
  com o preço do baile e QR para `<url_galeria>/?avise=1`; na TV deitada é uma coluna à direita, na TV em pé vira uma
  faixa embaixo do vídeo (`@container quadro (orientation: portrait)`). Sem oferta: vídeo em tela cheia com a mesma
  dupla de logos como marca d'água na parte de baixo (a marca d'água aparece também COM oferta, desde 25/11/2026; some só quando o vídeo já tem as logos, fonte "prontos"). Teclas: espaço pausa, ← → anterior/próximo, F tela cheia,
  R inverte o giro, O liga/desliga a oferta, S configuração.
  **Sem oferta (27/11/2026):** QR no canto superior direito do vídeo (`.qr-canto`, só o QR, sem texto, tamanho segue
  `--k-qr`) só quando o vídeo já está à venda; em edição não aparece QR. É o modo que a Aresta usa (TV em pé, só vídeo).
- **Editor de Bailes (Mac, desde 24/11/2026):** `ferramentas/editor-bailes/` (a Aresta usa a cópia baixada no Mac).
  Estrutura por baile em `~/Movies/Bailes/<AAAA-MM-DD Nome>/`: `1. Brutos` (cartão da A7IV, só .MP4, sem subpastas;
  o telão e o editor leem daqui), `2. Prévias`, `3. Finais`, `numeracao.csv` (nº ↔ bruto, estável). `Editar baile.command`
  roda `editar.sh` (FFmpeg via Homebrew; h264_videotoolbox se houver): F. NN = 1080x1920 com `recursos/logos-baixo.png`
  (Aresta × parceiro, 34% da largura, 85%, embaixo); P. NN = 720x1280 + `recursos/previa.png` a 35% com fade de 1,5 s
  a partir de 5 s. Só faz o que falta. Vídeo deitado é girado (`GIRAR_HORIZONTAIS` no config.txt). Opcional
  `.destino-drive` na pasta do baile: copia P/F para Prévias/Finais da pasta do baile no Google Drive para computador.
  Parceiro novo = refazer `recursos/logos-baixo.png` com o logo branco dele.
  Testado em 24/11/2026 com bruto real da A7IV (XAVC HS 4K HEVC 4:2:0 10 bit 59,94p, `rotate=90`: vertical marcado,
  o FFmpeg e o navegador já giram sozinhos). No Mac usa `-hwaccel videotoolbox` + `h264_videotoolbox`.
- **App "Editor de Bailes" (Mac, desde 25/11/2026, substitui os .command):** `ferramentas/editor-bailes-app/`
  (`Editor de Bailes.app`: launcher bash em `Contents/MacOS` liga `Resources/servidor.py` (Python 3.9, só stdlib,
  127.0.0.1:8765) e abre `index.html` (janela do Chrome `--app` ou navegador padrão). Abas Vídeos (brutos com nº,
  miniatura, Final/Prévia prontos, selecionar e Editar) e Aparência (exemplo ao vivo de um quadro, logos montadas no
  navegador Aresta × parceiro ou PNG pronto, PNG da prévia, sliders, giro, cópia para o Drive). Fila à direita com
  etapa, %, tempo restante e cancelar; uma leitura do 4K gera final e prévia juntos (split), VideoToolbox com
  fallback sem `-hwaccel`. Ajustes e PNGs por baile em `<baile>/Recursos do editor/`; pasta dos bailes padrão
  `~/Documents/Bailes` (config em `~/Library/Application Support/Editor de Bailes/`). POST exige cabeçalho `X-Editor: 1`.
  O servidor é o próprio processo do app (`exec ... --app`, `LSUIElement`): em segundo plano o macOS o encerrava segundos depois de abrir e negava acesso a ~/Documents. Fecha sozinho 2 min após a janela fechar (sem fila). Registro em ~/Library/Logs/Editor de Bailes.log. Testado no Linux com Python 3.9 e bruto real da A7IV.
- **Editor em 3 etapas (15/12/2026, pedido da Aresta; maquete aprovada no canvas "Editor de Bailes · novo layout"):**
  `index.html` refeito. Topo com as etapas (Baile → Aparência → Operação), pílula do upload (clica e liga/desliga) e do disco.
  **1. Baile:** tela mínima com a logo, "Novo baile" (nome, data e, com upload ligado, já pede a pasta do Drive) e
  "continuar <último baile>" + "Abrir outro baile"; "Onde salvar os vídeos" (Neste Mac = Documentos/Bailes | SSD externo,
  com espaço livre e os avisos de SSD/espaço); **Upload em tempo real** liga/desliga GERAL (`config.json` →
  `upload_ativo`, `/api/upload-ativo`): desligado, `processar()` não copia para o Drive (baile sem internet); a pasta do Drive
  de cada baile continua em `ajustes.destino_drive`. Na Operação, "Enviar para o Drive os prontos" manda depois.
  **2. Aparência:** à esquerda o palco (Quadro | Antes e depois | Amostra 10 s) com o **vídeo de teste**, escolhido no Mac
  (`/api/teste/escolher`, osascript "choose file") e COPIADO para `Recursos do editor/Teste/` (fora de 1. Brutos: não ganha
  número, não vai para Drive nem telão; um por baile). "Gerar amostra real (10 s)" (`gerar_amostra_teste()`, fora da fila)
  edita os 10 primeiros segundos como final e prévia com a aparência atual (`Amostra final.mp4`/`Amostra prévia.mp4`, tocam
  no palco) e mostra quanto um vídeo vai levar (tempo guardado em `Teste/amostra.json`). Os quadros de exemplo e as
  miniaturas de filtro saem do mesmo quadro 1080x1920 decodificado uma vez (`quadro_base()`, cache por segundo, com trava);
  trocar ajuste leva ~0,3 s. À direita, acordeões com TODOS os ajustes de antes: Logos, Cor e filtro, Marca da prévia,
  Qualidade do Final, Nome dos arquivos (sigla + "Incluir a data", `ajustes.nome_data`; F./P. e o número no fim são fixos
  por causa da galeria), Vídeo deitado, Drive e galeria (pasta + `url_galeria`). "Aprovar aparência e operar" grava
  `ajustes.aparencia_aprovada`. **PNG pronto = quadro 9:16** (`ajustes.logos_modo = "quadro"`): vai por cima do vídeo
  inteiro sem mudar escala nem posição (se não for 9:16, inteiro e centralizado); montar com o parceiro volta para
  `"faixa"` (reduzida e embaixo, com Largura e Distância).
  **3. Operação:** números (brutos, na fila, subindo, à venda/prontos, atenção), filtros por situação e grade de miniaturas
  (Nº, situação, barra de progresso; clica para selecionar; Final/Prévia/Refazer prontos + "Editar N selecionados"),
  lateral com a fila, falhas com "Tentar de novo"/"Editar de novo", upload liga/desliga, disco e atalho para a Aparência.
  "À venda" vem da galeria (chave pública, `videos` ativos do evento do `url_galeria`, a cada 30 s); sem link ou sem
  internet aparece "Pronto". Testado no Linux com vídeo 4K HEVC 10 bits vertical sintético (sem bruto real disponível).
- **Ajustes do editor (15/12/2026, pedido da Aresta):** topo com a logo HORIZONTAL (`recursos/logo-horizontal.png`, montada
  do ícone + letreiro de `aresta.png`); tela inicial com o ÍCONE bem grande (`recursos/icone.png`), "EDITOR DE BAILES" e o
  botão Novo baile (+ continuar/abrir outro); "Onde salvar" e "Google Drive" ficam abaixo, rolando ("Onde salvar e upload").
  **Operação: arrastar do cartão** direto na área dos vídeos (arquivos ou a pasta do cartão, com subpastas; também
  "Escolher arquivos"/"Escolher a pasta do cartão"; "Abrir 1. Brutos" saiu do topo e foi para essa área). Só .MP4/.MOV/.M4V
  (XML e afins do cartão são ignorados), em ordem de nome (a numeração segue o cartão), um de cada vez, com %, MB/s e tempo
  restante. `POST /api/brutos/receber?baile&nome&mtime` grava em pedaços como `.parte` e renomeia no fim (telão e numeração
  não veem arquivo pela metade), mantém o horário da gravação (mtime do arquivo; o iPad mostra esse horário), pula
  mesmo nome + mesmo tamanho e dá " (2)" a mesmo nome com outro tamanho (outro cartão). Recusa sem espaço (`SEM_ESPACO`).
- **"Editor Dançante" (15/12/2026, pedido da Aresta):** novo nome do app (Info.plist CFBundleName/DisplayName +
  `LSHasLocalizedDisplayName` com `Resources/*.lproj/InfoPlist.strings`, versão 2.0; o pacote continua
  "Editor de Bailes.app" e as pastas internas, o log e "Application Support/Editor de Bailes" NÃO mudaram, para não perder
  ajustes). Ícone = só o símbolo da ArestAgência no quadrado escuro (sem o play e sem a borda laranja;
  `ferramentas/editor-bailes-app/icone-editor-dancante.png`, `AppIcon.icns` gerado com Pillow). Topo só com a logo horizontal.
  **Tela 1 em dois modos:** ao abrir o app = boas-vindas (ícone grande, "EDITOR DANÇANTE", Novo baile, continuar/abrir
  outro); o pop-up **Novo baile** traz nome, data, **onde salvar** (Mac | SSD externo; SSD sem pasta abre o seletor do Mac)
  e **upload em tempo real** (+ escolher a pasta do Drive). Depois de criar/continuar/abrir um baile (`E.sessao`), a etapa 1
  vira o **painel do baile** (nome, data, nº de vídeos, Trocar de baile, Novo baile, onde ficam os bailes, Google Drive e
  "Ir para a Aparência/Operação"). Trocar a pasta dos bailes volta para as boas-vindas (o baile atual fica na pasta antiga).
  **Nomes (15/12/2026, pedido da Aresta):** "Editor Dançante" só no ícone/nome do app (Info.plist) e nos avisos de "abra o app";
  dentro do app (título da janela e boas-vindas) continua "EDITOR DE BAILES".
  **Atenção ao instalar no Mac pelo device_commit_files:** o arquivo gravado perde o modo executável; rode
  `chmod 755 "…/Contents/MacOS/EditorDeBailes"` depois, senão o app não abre.
- **Telão como etapa 4 do Editor Dançante (15/12/2026, pedido da Aresta: ao abrir o telão na tela principal, o público via
  a saída da tela cheia):** o telão do app não tem mais tela de configuração própria. `Resources/telao.html` agora é SÓ a
  projeção (visual da TV igual ao de antes) e é a fonte direta (o `gerar_telao.py` e as peças `telao_*` foram apagados; o
  telão do site `bailes_telao_template.html` continua separado, como reserva). Etapa **4. Telão** no `index.html`:
  mapa das telas do Mac (`/api/telas`: JXA `NSScreen` → nome, resolução, posição convertida para coordenadas de janela;
  selos "Editor aqui" pela posição da janela e "Telão no ar"), "Abrir telão nesta tela" (`/api/telao/abrir`: roda o
  Chrome direto (`achar_chrome()`), perfil próprio `Application Support/Editor de Bailes/Telao`, `--window-position/
  --window-size` da tela + `--kiosk` + `--app=/telao?modo=tela&baile=`; `caffeinate -dims -w <pid>` enquanto estiver
  aberto; "Mover" = fecha e abre na outra), "Encerrar" (`/api/telao/fechar`, também manda o comando `fechar`).
  A janela do telão faz `POST /api/telao/ping` a cada 0,6 s: manda o status (Nº, arquivo, pausado, tempo restante,
  posição da janela) e recebe ajustes, comandos (`/api/telao/cmd`: pausar, anterior, proximo, tocar Nº, recarregar,
  fechar; só conta comando novo depois de abrir) e o pedido do iPad (substitui `/api/controle/pedido` para o telão).
  Ajustes: globais em `config.json` → `telao` (formato, lado, oferta, seg, frase, escalas, última tela; os antigos do
  navegador foram migrados uma vez, `migrado`) e do baile em `ajustes.json` (url_galeria, preços, telao_fonte,
  `telao_fora`). Painel ao vivo: miniatura do vídeo, Nº, Já disponível/Em edição, barra, pausar/anterior/próximo,
  "Passar agora o Nº", oferta e giro; pílula "Telão no ar · <tela>" no topo de todas as etapas. A pré-visualização
  (iframe `?previa=1`, recebe os ajustes por `receber()`) só carrega com o telão desligado. Na TV a pausa não escreve
  nada na tela; sem vídeos mostra só a logo. Sem Chrome: "Abrir numa janela" (modo avulso, um clique para tela cheia).
  Avisos: só uma tela, tela do editor escolhida, telão sem responder, janela aberta na tela errada (8 s depois).
  Testado no Linux com telas simuladas (`EDITOR_TELAS_TESTE`, `EDITOR_CHROME`); a leitura das telas e o `--kiosk`
  na TV só dá para conferir no Mac com a TV ligada.
  **Aviso do Mac na 1ª tentativa (15/12/2026):** rodar o binário do Chrome direto pelo servidor fazia o Mac mostrar um
  aviso e o telão não abria. Agora abre pelo `open -n -a "Google Chrome" --args ...` (como a janela do editor) com
  `--use-mock-keychain` (perfil novo sem pedir as Chaves); o PID vem de `pid_chrome()` (ps, perfil Telao, sem Helper) e
  `ProcPid` faz o papel do Popen. Mensagens do Chrome em `~/Library/Logs/Editor de Bailes - telão.log`. Fechar/abrir
  também mata Chrome do telão que ficou aberto de tentativa anterior.
  **Etapa 4 = "Visualização" (15/12/2026, pedido da Aresta):** telão + iPad no mesmo lugar; os botões "Telão" e "Tela do
  iPad" saíram da Operação e o diálogo do iPad virou o acordeão "Tela do iPad" (QR, endereço, `nome_local()` = nome
  Bonjour do Mac, passos, e "Conectado" quando o iPad pediu a lista nos últimos 20 s: `CONTROLE["ipad_visto"]`).
  **iPad em tela cheia:** `ipad.html` tem `/ipad.webmanifest` (display fullscreen, livre na rede), apple-touch-icon
  (`recursos/ipad-icone-180.png`, logo no quadrado escuro), status bar black-translucent e título "Seu vídeo". Pelo Safari:
  Compartilhar > Adicionar à Tela de Início e abrir pelo ícone = sem a barra do Safari. Aberta pelo Safari, a página mostra
  uma dica dispensável (guardada em `dica-tela-cheia`). Prender o iPad: Acesso Guiado. Se o IP do Mac mudar, o ícone
  precisa ser recriado pelo QR. Ícone do app agora em `ferramentas/editor-bailes-app/icone-editor-dancante.png` (estava
  dentro do pacote por engano).
- **Efeito de entrada e saída (15/12/2026, pedido da Aresta):** Aparência > "Efeito de entrada e saída" (Film Burn / Light
  Leak). Banco GLOBAL em `~/Library/Application Support/Editor de Bailes/Efeitos/` (vídeos com a luz sobre fundo preto;
  "Adicionar efeitos" = osascript com seleção múltipla, copia para a pasta; miniatura `/api/efeito-mini`). Ajustes do baile:
  `efeito_ativo`, `efeito_dur` (s na entrada e na saída, padrão 1,5), `efeito_intensidade` (%, padrão 85). Cada vídeo ganha
  um efeito sorteado pelo número (`efeito_do_video()`, md5 de baile+número: refazer mantém o mesmo); a amostra de 10 s
  sorteia a cada vez e mostra qual saiu. Vale para Final e Prévia. Filtro (`filtro_efeito()`): o efeito entra 2 vezes
  (`-t d -i efeito`), é cortado para cobrir 9:16, vira RGBA com alfa = brilho (alphamerge do próprio cinza: o preto some),
  multiplica pela intensidade, fade curto e entra por `overlay eof_action=pass` no início e com `setpts` em T-d no fim,
  logo depois da cor e ANTES das logos/prévia. `info_video()` agora devolve `fps`. Custo medido: ~4% a mais no tempo.
  **Estilo branco + som (15/12/2026, pedido da Aresta, com os 4 Film Burns dela: 9:16, 0,5 a 0,87 s, com som):**
  `plano_efeito()` monta a linha do tempo: ENTRADA = branco puro parado (`h`) que some junto com a 1ª passada do burn
  (inteiro; os com menos de 0,8 s ficam a 0,8 s) + a mesma passada de novo 2,2x mais rápida; `efeito_dur` (1 a 3 s, padrão
  2) é a duração total desejada da entrada e ajusta `h` (0,15 a 1 s). SAÍDA = o burn passa no fim e o branco cresce até
  ficar total nos últimos 0,2 s (loop com o próximo vídeo do player). Os burns entram antes das logos (logo nítida por cima),
  mas os brancos (`brancos()`, no fim de `cadeia()`) cobrem TUDO, logos e marca da prévia: 1º e último quadro brancos.
  Brilho do burn vira transparência com corte do fundo escuro (`lut=(val-38)*1.25`). SOM: `filtro_som_efeito()` põe o som
  do burn nas 3 passadas (atempo) e mistura com o áudio do baile (`amix normalize=0` + `alimiter`; sem áudio no bruto,
  usa silêncio), Final e Prévia; volume `efeito_som` (%, padrão 150, até 300: o som do burn é baixo perto da música).
  `info_video()` agora diz se há `audio`. Banco: botão × em cada efeito move para `Efeitos/Removidos` (não apaga;
  `/api/efeitos/remover`). Aviso amarelo quando o vídeo de teste já é um F./P. (as logos antigas estão gravadas nele).
  **Baile novo já nasce com o efeito ligado** (15/12/2026, pedido da Aresta) se o banco tiver efeitos (`criar_baile()`).
  Banco de efeitos e LUTs da equipe são do programa todo (Application Support), não de cada baile; NUNCA embutir efeitos
  ou LUTs da empresa no app (repositório público, e packs comprados não podem ser redistribuídos).
- **Nome dos arquivos editados (26/11/2026):** `F. <SIGLA> <AAAA-MM-DD> - NN.mp4` e `P. <SIGLA> <AAAA-MM-DD> - NN.mp4`
  (ex.: `F. IDLS 2026-11-28 - 01.mp4`, `P. BTADSP 2026-11-25 - 01.mp4`). Sigla = inicial de TODAS as palavras do nome do
  baile, sem acento, hífen separa (`sigla_auto()`; "I Dá-lhe Samba" = IDLS, "Baile Teste - Aula de Samba Planet" = BTADSP),
  editável em Aparência > Outros ajustes > "Sigla do baile" (`ajustes.sigla`). Data = do nome da pasta "AAAA-MM-DD Nome"
  (ano-mês-dia para ordenar certo; sem data na pasta, fica sem data). Número sempre no fim: `sincronizar-drive` lê o
  último número do nome, então nomes antigos (`F. 07.mp4`) e novos convivem. `saida()` reaproveita um arquivo já
  existente do mesmo número com outro nome (não duplica nem reedita).
- **Cor e filtro (26/11/2026):** aba Aparência > "Cor e filtro": galeria de LUTs .cube (Rec709, como a A7IV grava) com
  miniaturas do mesmo quadro do exemplo, "Sem filtro" (padrão), intensidade, brilho, contraste, saturação e temperatura
  (esquerda esfria/tira o amarelo do salão), "Ver sem cor" (antes/depois no exemplo), "Adicionar filtro (.cube)" e
  "Abrir pasta de filtros". Vale por baile, para final e prévia (`ajustes.lut`, `lut_intensidade`, `cor_*`).
  **Exposição e Sombras (15/12/2026, pedido da Aresta):** `cor_exposicao` (-100..100 = -1,5 a +1,5 EV, em luz linear,
  aplicada antes de tudo) e `cor_sombras` (-100..100, curva v + k·v·(1-v)², mexe nos escuros sem mover preto e branco),
  assadas no mesmo .cube de `lut_combinado()`. Ordem: exposição, sombras, temperatura, brilho, contraste, saturação, LUT. LUTs do
  editor em `Resources/luts/` (8 looks gerados por `ferramentas/editor-bailes-app/gerar_luts.py`: Natural+, Quente
  dourado, Corrige luz amarela, Cinema suave, Noite elegante, Vintage, Vibrante, Preto e branco); os da equipe em
  `~/Library/Application Support/Editor de Bailes/LUTs/`. Desempenho: o 4K é reduzido para 1080x1920 UMA vez, a cor é
  aplicada ali e só então divide em final/prévia; correções + LUT + intensidade são "assados" num único .cube de 65 pontos
  (`lut_combinado()`, Python puro, cache em /tmp/editor-bailes-luts) lido com `lut3d interp=nearest` em rgb24 (metade do
  custo do trilinear; ~46 dB de PSNR, diferença imperceptível). Medido no servidor de testes (2 núcleos, 4K HEVC 10 bits,
  15 s): 85 s sem filtro, ~101-104 s com filtro (+20%). No Mac a proporção pode ser maior (a decodificação é por hardware).
- **Qualidade do Final (12/12/2026, pedido da Aresta: Finais muito piores que os brutos):** Aparência > Outros ajustes >
  "Qualidade do Final" (`ajustes.qualidade`, padrão `alta`; bailes já existentes também passam a usar Alta).
  `rapido` = antigo (VideoToolbox 16 Mbps, escala bicúbica, cor em 8 bits sem interpolação); `alta` = x264 `-preset medium
  -crf 16 aq-mode=3`, 1080x1920, escala lanczos e LUT em `rgb48le` com interpolação tetraédrica; `maxima` = igual, mas
  Final em 2160x3840 e `-preset slow`. Sem libx264 no FFmpeg, cai no VideoToolbox a 40/80 Mbps. A Prévia não muda.
  Medido no servidor de testes (4K HEVC 10 bits sintético com ruído, 4 s): rápido 13 s, alta 21 s (29 s com filtro),
  máxima 88 s. No Mac o "rápido" usa o chip de vídeo, então a diferença para Alta é maior (estimado 2 a 3x).
  Refazer vídeos já prontos = selecionar + "Refazer os que já estão prontos"; a cópia substitui o arquivo no Drive.
- **Pasta dos bailes no SSD externo (14/12/2026, pedido da Aresta: o disco do Mac enchia em todo baile):** a pasta dos bailes
  continua em "Pasta dos bailes: Trocar" (`config.json` → `pasta_bailes`), mas agora o editor sabe quando ela está num disco
  externo (`/Volumes/<nome>`, `volume()`). Se o SSD não estiver conectado: NÃO volta sozinho para o disco do Mac e NÃO cria
  pasta (antes o `makedirs` criava uma "/Volumes/<SSD>" falsa no disco interno); `pasta_bailes()` lança `PastaDesconectada`,
  `/api/inicio` devolve `pasta.desconectado` e a tela mostra a faixa vermelha "O SSD ... não está conectado" com "Escolher
  outra pasta". Ao lado do caminho aparece o espaço livre (`/api/espaco`, a cada 20 s, percebe SSD tirado/recolocado);
  faixa amarela com menos de 30 GB livres (`POUCO_ESPACO`), com os bailes no disco do Mac, ou com o disco do Mac abaixo
  de 30 GB (o Google Drive para computador usa esse disco); com menos de 6 GB (`SEM_ESPACO`) a edição não começa.
  Recomendado: no Google Drive para computador, Preferências > engrenagem > "Diretório de arquivos armazenados em cache
  local" apontando para o SSD. Em 14/12/2026 o Mac estava com 96% do disco ocupado (17 GB livres), 45 arquivos do
  Tardezinha não tinham sido copiados para a pasta do Drive e 3 chegaram vazios na nuvem (P36, F59, F60).
- **Arquivo vazio não vai à venda (14/12/2026):** `sincronizar-drive` v5 confere o tamanho real no Drive (pede 1 byte em
  `drive.usercontent.google.com/download?...&confirm=t` com `Range: bytes=0-0`; 206 traz o total em Content-Range, 416 =
  arquivo vazio) de todo número que ainda não está à venda com os mesmos arquivos. Menos de 200 KB = vazio: não publica e
  some do `no_drive` (o Editor reenvia sozinho). Sem resposta = `sem_confirmar`, tenta na próxima rodada. Vídeo com
  `ativo = false` nunca é reativado pela função (bloqueios manuais como Tardezinha 31 a 34 continuam valendo).
- **Tela do iPad (27/11/2026):** iPad ao lado do telão para a pessoa achar o próprio vídeo. Página `Resources/ipad.html`
  servida pelo editor em `http://<ip do Mac>:8765/ipad` (servidor agora escuta em 0.0.0.0; rede local, ex.: hotspot do
  iPhone com Mac e iPad conectados, sem precisar de internet). Botão "Tela do iPad" no editor mostra o endereço + QR
  (`/api/controle/endereco`). Grade com miniatura (`/api/miniatura`, 480 px, cache em disco; no iPad com zoom de 135% centrado um pouco acima do meio, para os rostos), "Nº NN" e horário da gravação
  (mtime do bruto), mais recentes primeiro, busca por número; volta ao topo e limpa a busca após 1 min parado. Toque =
  `POST /api/controle/tocar {num}` (trava 2,5 s entre toques); o telão do app consulta `/api/controle/pedido?baile=`
  a cada 0,5 s (desde 15/12/2026 vem junto no `/api/telao/ping`) e TROCA NA HORA para aquele vídeo, sem fila (cada
  toque substitui o anterior), sem etiqueta na tela (tirada a pedido em 27/11/2026); ao terminar volta para o vídeo que foi interrompido e
  segue a sequência. Pela rede só respondem `/ipad`, `/api/controle/lista`, `/api/miniatura`, `/recursos/*` e
  `POST /api/controle/tocar` (resto do editor: 403, só no próprio Mac). O iPad mostra "telão desligado" quando o telão
  não está consultando. Testado ponta a ponta no Linux (telão + iPad simulado por outro IP).
- **Telão dentro do app (25/11/2026; desde 15/12/2026 é a etapa 4, ver acima):** `/telao` (`Resources/telao.html`,
  antes gerado de `bailes_telao_template.html`; agora editado direto).
  Sem internet: lê `1. Brutos` pelo servidor local (`/api/video` com Range) a cada 5 s, numeração = `numeracao.csv`
  (mesma da edição). Fonte "brutos" (assim que chegam) ou "prontos" (toca o F. NN, sem marca d'água por cima).
  Link da galeria, preço do código e fonte ficam nos ajustes do baile; logo do parceiro = `Recursos do editor/parceiro.png`.
  Galerias conhecidas embutidas + lista do Supabase quando há internet (guardada no navegador). O telão online continua como reserva.
  Configuração tem "Tamanhos" (logos do painel, textos, QR, largura da oferta, logos sobre o vídeo, número; variáveis CSS
  `--k-*`, guardadas no navegador; padrão da Aresta: logos 65%, textos 85%, QR 100%, oferta 116%, logos sobre o vídeo 75%, número 180%) com pré-visualização ao vivo (iframe `/telao?previa=1`, girado na TV em pé). Peças em
  (peças antigas, apagadas em 15/12/2026: os ajustes estão na etapa 4 do editor).
- **Publicação automática na galeria (25/11/2026):** função `sincronizar-drive` (verify_jwt off). Quem chama: o Editor de Bailes,
  logo depois de copiar P/F para o Drive (repete em 20 s, 1, 2, 3.5, 5.5, 8.5, 13.5, 18.5 e 28.5 min até o número aparecer em
  `publicados`, e mostra "À venda na galeria" na fila); reserva: pg_cron `sincronizar-drive-bailes` a cada 10 min (pg_net). Para cada evento `aberto` com `drive_previas`/`drive_finais`
  (e opcional `drive_capas`) lê as pastas pela listagem pública (embeddedfolderview; pastas como "qualquer pessoa com o
  link") e, para cada número com prévia E final (`P. 07.mp4` + `F. 07.mp4`), cria/atualiza o vídeo `07`
  (`videos` + `videos_finais`). Nunca apaga nem desativa. Cada baile no máximo a cada 30 s (`drive_sincronizado_em`).
  Conferir o que ela enxerga: POST `{"listar":"<id da pasta>"}` (só leitura). A galeria confere vídeos novos a cada
  minuto e sai sozinha do "Em breve". Caminho completo: editor no Mac → cópia para a pasta do baile no Google Drive
  para computador → Drive sobe → função publica. I Dá-lhe Samba: Prévias `1rOm3nSo8OyqYL3vuYv2AOjiUMZFFkt4k`,
  Finais `1c--33ya_Ny2UiJnnzUUjQuS5juR6SItf`, Capas `1NOfTnRGjWKAstHP01O-JXZ9QaLyN23bf`.
  Novo baile: preencher as três colunas no evento.
  **Upload que falha no Drive (25/11/2026):** a função devolve também `no_drive` {previas, finais} (números que ela enxerga).
  O editor guarda os arquivos copiados (`drive_arqs`) e, a cada rodada, confere o estado do upload no Drive do Mac
  (JXA `estado_drive()`: NSURLUbiquitousItemIsUploaded/IsUploading/UploadingError) e o `no_drive`: se o Drive acusa
  erro ("Não foi possível comunicar com um aplicativo auxiliar") ou o arquivo não aparece no site depois de
  4 min + 1 min a cada ~90 MB, copia DE NOVO só aquele arquivo (até 4 vezes, `MAX_TENTATIVAS`). Depois disso a fila
  mostra "Não chegou à galeria" + botão **Tentar de novo** (`POST /api/fila/reenviar`), que também aparece em
  "subindo"/"demorando". O telão do app lê o site a cada 10 s e também a fila do editor (vídeo publicado vira
  "Já disponível" na hora). Vídeo que não tocou no telão (ainda sendo copiado do cartão ou com erro) volta a ser tentado quando o tamanho
  do arquivo muda ou a cada 20 s (antes ficava pulado até reabrir o telão).
- **Baile de teste "planet-teste":** usado em 25/11/2026 para testar tudo antes do I Dá-lhe Samba e **apagado em
  30/11/2026** a pedido da Aresta (evento, vídeos, pedidos de teste e "Me avise" no Supabase; galeria do site; entrada
  no telão do app). A pasta dele no Google Drive não foi apagada (regra: nunca apagar arquivos do Drive). O telão continua
  mostrando "de R$ X" riscado quando há preço cheio (`preco_cheio_centavos`).
- **Situação por vídeo no telão + "Me avise" separado (25/11/2026):** cada baile tem `/bailes/<pasta>/avise/` (mesmo
  `galeria_template.html` com `{{MODO}}=avise`: só o formulário, sempre genérico, sem número de vídeo; `?de=telao` grava `origem: telao`).
  A galeria não mostra mais o formulário: no "Em breve" há o botão "Quero ser avisado" (→ `/avise/`); `?avise=1` antigo
  redireciona. `?v=07` abre direto o vídeo do casal (se ainda não publicado, avisa e abre sozinho; a galeria confere a
  cada 20 s). Telão (site e app): lê a cada 30 s os `videos` ativos do baile no Supabase (chave pública; app acha o
  evento pelo `url_galeria`, site pelo slug) e mostra junto ao número "Já disponível" (verde; QR → `<galeria>/?v=NN`)
  ou "Em edição" (dourado; QR → `<galeria>/avise/?de=telao`); sem internet = "Em edição". Título e frase do QR acompanham.
  **Copiar link do vídeo (15/12/2026, pedido da Aresta):** na janela do vídeo da galeria, ícone de link (só o desenho,
  sem texto) ao lado do ×: copia `<galeria>/?v=NN` (`raizGaleria()`), que abre aquele vídeo direto. Vira ✓ dourado com
  "Link copiado" por 2 s; sem acesso à área de transferência, mostra o link para copiar. Vale para todas as galerias
  (todas usam `galeria_template.html`).
  No app, a pré-visualização é descarregada enquanto o telão roda. Galeria: nome longo quebra em linhas (`h1.longo`)
  e logo largo do parceiro tem largura máxima no topo.
- **Tardezinha (cadastrado em 11/12/2026):** baile em 13/12/2026, 16h às 20h, no Lá na Dança. Evento `tardezinha`,
  galeria `/bailes/tardezinha/`, vídeo e código a R$ 30 (teste de preço). Drive: "Bailes Dança de Salão / Tardezinha -
  13/12/26" com Prévias `1Pbd5KUTtS_rGx0wueGfLeD88xKpgyPjb`, Finais `1piH7eBBFudljME3v_qNZLYYYRRs0gtj3`, Capas
  `1ZMslrDxBA9DN4vhlXJymn5GOv5i6kUvV`. Logo do parceiro ainda não chegou (entrar em `bailes.json` → `parceiro` quando vier).
  Logo do parceiro: Lá na Dança (o local), branca, desde 14/12/2026.
  O repo `arestaagencia-cloud/videos` (redirecionamento de videos.arestagencia.com.br) foi apagado em dez/2026; nada
  dependia dele. Falta tirar o CNAME `videos` do DNS no registro.br.
- **Dance.com (cadastrado em 12/12/2026, no próprio dia):** evento `dancecom`, galeria `/bailes/dancecom/`, R$ 30 (vídeo e
  código, igual ao Tardezinha), sem local cadastrado. Logo branco feito do JPG colorido que a Aresta mandou
  (`docs/bailes/dancecom/logo-cliente.png`). Drive "Bailes Dança de Salão / Dance.com - 12/12/26": Prévias
  `1fSeHIba6oT6Bz19EKz4zPNfV20CHv5dk`, Finais `1qUR7blSD5ZVk56xefnM9JM26G25t3UBC`, Capas `1pzoy7KqjIBVExDwFXEU07Q46iJBLdR7a`.
- **bailes.arestagencia.com.br (pedido em 14/12/2026):** mesma página pública, gerada por `gerar_bailes.py` em `../bailes-site`
  (repo `arestaagencia-cloud/bailes`, GitHub Pages na raiz, CNAME) com `<base href="https://entregas.arestagencia.com.br/bailes/">`;
  galerias, logos e QR dos cartões continuam em entregas. DNS: CNAME `bailes` → `arestaagencia-cloud.github.io` no registro.br.
- **Promoção "N vídeos por R$ X" (14/12/2026, primeiro no Tardezinha: 2 por R$ 50):** liga por baile em `eventos.promo_qtd`
  + `eventos.promo_preco_centavos` (SQL; nulos = sem promoção). A galeria mostra a faixa "Promoção" (`#promo`, `mostrarPromo()`)
  e "Quero a promoção" abre o formulário (`abrirPromo()`; link direto `<galeria>/?promo=1`). `criar-checkout` com `pacote: true,
  evento` cria pedido `origem: pacote` (sem vídeo, `qtd_codigos`), Pix na página ou cartão. Pago → `gerar_codigos_pacote(pedido)`
  (SQL, idempotente) cria N códigos NOVOS (não usa o estoque de cartões) já `vendido`, `pacote_id` = pedido, valor dividido
  (R$ 25 cada), método pix/cartão, `vendido_por: site (promoção)`; e-mail "Seus N códigos" com link `?codigo=` de cada um.
  A tela de confirmação mostra os códigos e guarda a lista no navegador (`pacote-<slug>`): a galeria entra em modo resgate com
  o 1º e, depois de cada resgate, oferece "Escolher o próximo vídeo". Métricas: o pedido do pacote fica fora (`painel-bailes`
  ignora `origem = pacote`) e a venda conta pelos códigos. Estorno do pacote cancela os códigos ainda não usados.
  Desligar: `update eventos set promo_qtd = null, promo_preco_centavos = null where slug = '...'`.
  **Links privados (14/12/2026, pedido da Aresta: a faixa pública saiu do ar no mesmo dia; promoção só para quem pede):**
  tabela `promocoes` (evento_id, token, qtd, preco_centavos, ativo; RLS sem políticas). Link = `<galeria>/?promo=<token>`:
  a galeria pergunta à função SQL pública `promocao_por_link(evento, token)` (só devolve qtd e preço de UM token, não lista) e
  abre direto o formulário; `criar-checkout` recebe `promo` e grava `pedidos.promocao_id`. Token errado ou desativado =
  aviso "Esta promoção não está mais disponível". Sem token, só vale `eventos.promo_*` (hoje nulo em todos).
  Tardezinha: 2 por R$ 50 e 3 por R$ 70 (R$ 23,34 + 23,33 + 23,33). Tokens só no Supabase (`select token, qtd, preco_centavos from promocoes`), nunca neste repositório (é público).
  Nova oferta: `insert into promocoes (evento_id, token, qtd, preco_centavos) select id, substr(md5(random()::text),1,10), 3, 7000 from eventos where slug='...'`;
  desligar um link: `update promocoes set ativo = false where token = '...'`.
- **Link de uso único com nome (15/12/2026, pedido da Aresta: 1 código por R$ 20 para uma pessoa):** `promocoes` ganhou
  `uso_unico`, `nome`, `usado_em`, `usado_pedido`; `qtd` agora aceita 1 (antes 2 a 10). Gatilho `trg_promo_uso_unico` em
  `pedidos`: quando um pedido com `promocao_id` vira `pago`, a promoção de uso único fica `ativo = false` sozinha (Pix ou cartão).
  `promocao_por_link` devolve também `nome`: a galeria mostra "Oferta para <nome>", já preenche o nome e, com qtd 1, fala no
  singular (galeria, Pix, confirmação, e-mail "Seu código chegou" e título no Mercado Pago). Criar:
  `insert into promocoes (evento_id, token, qtd, preco_centavos, uso_unico, nome) select id, 'nome-' || substr(md5(random()::text),1,6), 1, 2000, true, 'Nome' from eventos where slug='...'`.
  Conferir se já foi usado: `select nome, ativo, usado_em from promocoes where uso_unico`. Tokens nunca no repositório.
- **Promoções pelo painel (15/12/2026, pedido da Aresta):** pop-up de códigos com abas **Códigos | Promoções** (botão
  "Links de promoção" na seção Códigos de resgate abre direto nela). Nova promoção: baile, para quem (opcional), nº de
  códigos (1 a 10), preço total e usos do link (Uso único | Limitado N | Sem limite). Gera o token `<nome>-<7 hex>` (ou
  `promo-…`), mostra o link e a mensagem pronta para WhatsApp; lista com filtros (Ativas/Encerradas/Todas, baile), usos
  ("0 de 5" / "2 compras · sem limite"), Copiar link, Mensagem, Desativar/Reativar. `promocoes` ganhou `max_usos`
  (nulo = sem limite), `usos` e `criado_por`; o gatilho `trg_promo_uso_unico` (função `desativar_promo_uso_unico`) soma
  `usos` a cada pedido pago e desliga o link ao chegar em `max_usos`. Ações `promos`, `promo_criar`, `promo_ativo` na
  `codigos-admin`. Os tokens só passam pela função (página com login); nada no repositório.
- **Busca por selfie / reconhecimento facial (15/12/2026, pedido da Aresta; LIBERADA para todos no mesmo dia):** na galeria,
  botão "Selfie"/"Encontrar com selfie" na barra (`CONFIG.rostoLiberado`; false = só com `?rosto=1`). No **hub público**
  (`/bailes/` e bailes.arestagencia.com.br) a caixa "Encontre seus vídeos com uma selfie" busca em TODOS os bailes de uma vez
  (servidor com `evento: "*"` → SQL `buscar_rostos_todos(vetor)`, devolve evento, nome, data, url_galeria, video_id, codigo,
  sim; resultado agrupado por baile, card leva a `<galeria>/?v=NN`; baile encerrado leva ao WhatsApp com o número). Consentimento
  obrigatório na janela; a foto é reduzida no celular (900 px) e vai para o servidor **busca-rostos** (Cloud Run, projeto
  Google `hub-entregas`, região São Paulo, `https://busca-rostos-jrvxuqqfga-rj.a.run.app/buscar`), que acha o rosto (YuNet,
  MIT), calcula a assinatura (AuraFace v1 `glintr100.onnx`, Apache 2.0, ArcFace R100) e chama a função SQL pública
  `buscar_rostos(evento, vetor)` (devolve só número do vídeo + semelhança, só vídeos `ativo`). Nada é guardado: sem log de
  acesso, a foto é descartada. Classificação (`servidor.py`): "Encontramos você" = nota ≥ max(0,40; melhor − 0,25);
  "Pode ser você também" = 0,36 até o corte (era 0,30 até 16/12/2026; tirou as sobras sem perder vídeos certos), até 8 vídeos. Código em `reconhecimento/` (rosto.py, servidor.py, indexar.py, Dockerfile).
  **Banco:** tabela `rostos` (evento_id, codigo, emb vector(512); RLS sem políticas), apagada pelo pg_cron
  `lgpd-apagar-rostos` 12 meses após `eventos.data`. **Montar o banco de um baile:** workflow "Reconhecimento · montar
  banco de rostos de um baile" (`reconhecimento-indexar.yml`, input `evento`): baixa os Finais à venda (pasta pública
  `drive_finais`), 1 quadro a cada 1,5 s sem os 2,5 s do branco do efeito, rostos com ≥ 36 px, descarta "coringas"
  (rostos cuja melhor semelhança fica entre 0,30 e 0,45 em ≥ max(8, 18% dos vídeos); a regra antiga, "≥ 0,3 em muitos
  vídeos", jogava fora quem dança muitas músicas: no I Dá-lhe Samba descartou metade e zerou o vídeo 17) e grava pela
  função `rostos-gravar` (substitui o baile inteiro e grava em `rostos_bailes.videos` a lista de vídeos analisados, com ou
  sem rosto; é essa lista que o robô automático compara com os vídeos à venda). Sem senha:
  o GitHub entra no Google por Workload Identity (pool/provedor `github`, só o repo entregas) como
  `publicar-reconhecimento@hub-entregas.iam.gserviceaccount.com`, e a `rostos-gravar` só aceita o ID token dessa conta
  (aud `rostos-arestagencia`). A organização Google bloqueia chaves de conta de serviço (não tente criar). O servidor é
  publicado pelo workflow `reconhecimento-servidor.yml` (push em `reconhecimento/`); `--no-invoker-iam-check` deixa público.
  **Automático:** workflow "Reconhecimento · atualizar bancos de rostos" (`reconhecimento-atualizar.yml`, a cada 6 h, minuto 23)
  chama a SQL pública `rostos_situacao()` (só contagens: vídeos ativos x vídeos no banco, por baile dos últimos 12 meses) e
  refaz o banco de todo baile desatualizado cujo último vídeo foi publicado há mais de 1 h (`indexar.py --auto` e
  `--gravar-tudo`). Baile novo entra sozinho (precisa de `drive_finais`); vídeos novos entram em até ~6 h.
  **Botão no Editor Dançante (16/12/2026, pedido da Aresta; o cron do GitHub às vezes atrasa ou pula rodadas):** painel
  "Busca por selfie" na lateral da Operação ("55 de 62 vídeos", situação, botão "Atualizar busca por selfie"). A página chama
  direto a função `rostos-pedir` (verify_jwt off, CORS aberto) com o `url_galeria` do baile: sem `iniciar` devolve só
  contagens/estado (em_dia | pendente | rodando | falhou | fila | sem_videos | erro); com `iniciar` dispara
  `reconhecimento-indexar.yml` para o slug (rodadas se chamam "Rostos · <slug>", `run-name`) e grava `rostos_pedidos`
  (evento_id, pedido_em; RLS sem políticas). Não dispara se o banco já está em dia, se já há rodada daquele baile ou se outra
  rodada está NA FILA (uma 2ª na fila do mesmo grupo cancelaria a 1ª). Token do GitHub: segredo `GH_ACTIONS_TOKEN` do
  Supabase bailes (fine-grained, só o repo entregas, Actions: read and write); sem ele o painel mostra a situação e esconde o botão.
  **Cuidado com o Drive (15/12/2026):** três montagens em paralelo (~30 GB em 1 h) fizeram o Drive recusar os downloads
  dos servidores do GitHub (devolve uma página no lugar do vídeo; do Supabase os mesmos arquivos baixam normalmente, então
  clientes não são afetados). Por isso: montagens sempre em fila (grupo `reconhecimento-banco`), 2 s entre downloads, 3
  recusas seguidas = para na hora, mais de 10% de falhas = não mexe no banco existente, e só entram em
  `rostos_bailes.videos` os vídeos realmente baixados. Nunca dispare vários bailes ao mesmo tempo.
  Tardezinha: 1.961 rostos de 55 vídeos. Teste real com 3 selfies (gabarito da Aresta): todos os vídeos certos em
  "Encontramos você", nenhum errado ali. Atenção: selfie que ocupa a foto toda só é achada porque a foto é reduzida a
  640 px antes do YuNet (`Rosto.selfie`). O SFace (OpenCV) foi testado e descartado (errou a selfie de boné).
  Protótipo antigo e as selfies de teste ficam só no Mac em `~/Movies/Bailes/_Reconhecimento` (nunca no Drive/GitHub).
  Pedido de "tire meu rosto": calcular a assinatura da foto da pessoa e apagar as linhas do baile com semelhança ≥ 0,45.
  **Layout (16/12/2026, pedido da Aresta):** botão da galeria sempre dourado (`btn ouro`), no celular "Rec. Facial"
  (computador: "Encontrar com selfie"). Resultado no hub público SEM grupos por baile: "Encontramos você" e "Pode ser você
  também" com os vídeos lado a lado na ordem de semelhança (`gradeVideos()`), e o card diz o baile e a data (`dataCurta()`).
- **Selfie no iPad do telão (16/12/2026, pedido da Aresta):** no iPad ao lado do telão, botão dourado "Encontrar com selfie"
  (só aparece quando a busca está ligada, instalada e há brutos analisados: `lista.selfie`). Aviso de privacidade + "Concordo,
  tirar a selfie" (consentimento), câmera frontal (`<input capture=user>`, funciona em http), foto reduzida a 900 px e enviada
  ao Mac (`POST /api/controle/selfie`, livre na rede local). Pop-up com "Encontramos você" (+ "Pode ser você também"): o 1º
  encontrado já vai para o telão pelo MESMO pedido do toque no iPad (troca na hora, toca o tempo padrão de 20 s e volta para a
  fila), selo "No telão agora"; tocar em outro troca; o pop-up fecha sozinho 20 s depois do último toque. Só "talvez" = não
  toca sozinho. Tudo NO MAC, sem internet: `Resources/rostos_local.py` roda com um Python próprio
  (`Application Support/Editor de Bailes/Reconhecimento/venv`, só numpy + opencv-python-headless: o reconhecimento usa
  `cv2.dnn`, idêntico ao onnxruntime do site até a 5ª casa, e funciona com o Python 3.14 do Homebrew) e os modelos em
  `Reconhecimento/modelos` (YuNet do GitHub; glintr100 copiado de `~/Movies/Bailes/_Reconhecimento` ou baixado do Hugging Face).
  Instalação UMA vez pelo botão em Visualização > "Busca por selfie no iPad" (precisa de internet; `pronto.txt` marca ok), que
  também liga/desliga (`config.json` → `selfie_ipad`) e mostra "N de M vídeos analisados". `motor_rostos()` mantém o
  `indexar` ligado para o baile do telão (ou o último aberto): analisa cada bruto que parou de crescer (1 quadro a cada 1,5 s,
  720x1280, `-hwaccel videotoolbox`, `nice 10`, 2 threads), grava um `.npy` (float16) por bruto + `indice.json` em
  `Application Support/Editor de Bailes/Rostos/<baile>`; o `buscar` fica aberto e responde por linha (filtro de coringas e
  limites iguais aos do site: forte ≥ max(0,40; melhor − 0,25), talvez 0,36, até 8). Bancos parados há 15 dias são apagados
  (`rf_limpar_antigos`). A selfie vai para um arquivo temporário e é apagada logo depois. Registro do analisador em
  `~/Library/Logs/Editor de Bailes - rostos.log`. Testado no Linux com clipes do Tardezinha: 8 clipes de 22 s analisados em
  45 s enquanto chegavam; busca em ~1 s; rosto da pessoa 2 achou 23 e 18, rosto da pessoa 3 achou 12 (gabarito da Aresta).
  Política de privacidade atualizada (selfie no iPad, banco local apagado em 15 dias).
- **Novo baile** = criar o evento no Supabase (tabela `eventos`, com `url_galeria`, `aberto` e o preço do código),
  acrescentar em `bailes.json`, rodar `gerar_bailes.py` e cadastrar os vídeos; ele aparece sozinho na página pública
  (se `aberto`), no painel interno e na lista de bailes da venda de códigos.

## Agenda da Operação Logística (desde 02/12/2026; substitui o "Calendário Geral" do Notion; título da página: "Operação" desde 02/12)
Seção **Agenda** em hub.arestagencia.com.br/operacao/ (menu Início · Agenda · Upload · Painéis; a página se chama
"Operação Logística", antes "HUB de entregas"). Código no `hub_template.html` (prefixo `ag-`/`agenda`).
Dados no Supabase `arestagencia-gestao`: tabela `agenda` (titulo, tipo captacao|evento_interno|reuniao_online|
locacao_estudio|outro, status pre_reserva|confirmada|realizada|cancelada_com_cobranca|cancelada_sem_cobranca, clientes[],
data_inicio/data_fim, hora_inicio/hora_fim, periodo[], local, equipe[], uniforme, objetivo, relatorio, entrada_real/saida_real
(horários reais: base futura das "diárias" do PDF mensal), deslocamento, distancia, prazo_entrega, notion_id, autor/datas,
apagado_em) e `pessoas` (lista do campo Equipe: nome, email, ativo). Função `agenda` (listar | salvar | apagar | restaurar),
mesmo login do Hub (token Google do app + Chave do Hub). **Toda a equipe cria e edita.** Excluir só esconde
(`apagado_em`); restaurar: `update agenda set apagado_em = null where id = ...`.
Tela: calendário do mês (cor por tipo; tracejado = pré-reserva; riscado = cancelada; "Prazo ·" no dia do prazo de entrega),
filtro Tudo/Captações/Internos/Reuniões/Estúdio, lateral "Próximos dias" (14 dias) ou o dia clicado, janela de agendamento
(obrigatório só nome e data; "Mais detalhes" e "Depois da captação" recolhidos). Cliente sugere os clientes dos painéis +
os já usados na agenda. Senha de emergência não abre a agenda (precisa do token Google).
**Importação do Notion:** workflow "Agenda · importar do Notion" (`agenda-importar.yml`) manda o NOTION_TOKEN para a função
`agenda-importar-notion`, que lê a database (id 73b868ef-ff50-4531-93ca-9a72faf760ee; o Robô ArestAgência precisa estar
conectado a ela) e grava tudo; rodar de novo não altera o que já foi importado. Conversões: Reserva→confirmada,
Concluído→realizada, Cancelada +→com cobrança, Cancelada −→sem cobrança; sem tipo → evento_interno se o nome tem
férias/folga/aniversário/recesso, senão captação; horário do Notion convertido para Brasília; sem horário, tenta ler do nome
("Valen 9h"). Pessoas que saíram do Notion foram identificadas pelos registros de férias (Amon 70c16dfb, Kayky de7df25b,
Júlia a61fdafb, Jefferson 2fbd872b, Maria Cecília e0cdbec7) e pela Aresta (Vitória 2564, Camilly 4073, Maria Cecília 7081;
1b19 ficou "Não identificado"). Importado em 02/12/2026: 873 lidos, 871 gravados (2 sem data no Notion).
Trocar um nome em todos os registros: `update agenda set equipe = array_replace(equipe, 'Antigo', 'Novo')`.
Vitória, Camilly e Maria Cecília estão em `pessoas` como inativas (não aparecem para escalar; `ativo = true` para voltar).
O conteúdo interno das páginas do Notion não foi copiado; cada registro importado tem o link "ver a página antiga no Notion".
**Abertura da Operação Logística:** o número "captações realizadas" (entre conteúdos entregues e painéis ativos) vem da
agenda: tipo captação, data até hoje, sem canceladas (`agCapFeitas()`); aparece depois do login Google (633 em 02/12/2026).
**Tipos deduzidos (02/12/2026):** coluna `tipo_inferido` = o Notion não tinha tipo (382 registros). Entre eles, nomes com
reunião/follow up viraram `reuniao_online` (rótulo na tela: "Reunião", serve para presencial também) e nomes de rotina
interna (pagamento, terapia, feriado, entrega, mensagem, curso, edição...) viraram `evento_interno`, sem nunca mexer em nome
com "captação". Os 366 marcados como Captação pela equipe no Notion não foram tocados.

**Sem "Interno" (02/12/2026, pedido da Aresta):** o tipo `evento_interno` saiu da agenda (filtro, legenda, janela e função).
Dos 180 registros que estavam nele: 9 com cara de captação viraram `captacao`, 7 reuniões viraram `reuniao_online` e os
164 restantes (terapia, pagamentos, feriados, férias, folgas, recesso, edição, entregas, relatórios...) foram excluídos
(`apagado_em`, recuperáveis). Na dúvida entre interno e captação, a regra da Aresta é: considerar captação.

**Prazo de entrega automático (02/12/2026):** captação ganha prazo = 5 dias úteis depois do último dia (`data_fim` ou
`data_inicio`), pulando sábado, domingo e feriados nacionais (fixos + Carnaval, Sexta-feira Santa e Corpus Christi).
Na janela o campo "Prazo de entrega" fica ao lado do Status, preenchido sozinho e recalculado ao mudar a data; se alguém
mudar à mão, vale o que foi escrito. A função `agenda` faz a mesma conta quando o prazo chega vazio (`prazoPadrao()`;
página: `agPrazo()`, `AG_PRAZO_DIAS`). Recesso de fim de ano NÃO é descontado. Captações em amarelo (#F2C94C).
**Prazos no rodapé do dia (02/12/2026):** na grade da agenda os prazos ficam embaixo, separados por linha tracejada
(`.ag-prazos`, até 2 + "+N prazos"); os agendamentos ficam em cima. **Fotos da equipe:** na lateral (dia clicado e
próximos dias) cada pessoa da equipe aparece com foto e nome (`agAvatar()`). A foto vem de `pessoas.foto`, que a função
`agenda` grava quando a pessoa entra no Hub (`guardarFoto()`; se o e-mail ainda não está em `pessoas`, liga pelo
primeiro nome quando há uma só pessoa ativa sem e-mail com esse nome). Sem foto, aparece a inicial.
**Calendário de uploads:** ao clicar num dia aparecem, por cliente, os nomes dos conteúdos enviados (com link para o
arquivo no Drive). Vem de `metricas.uploads[].t` = [[nome, id, v|f|c]] (`nome_conteudo()` em gerar_hub.py).

## Financeiro (hub.arestagencia.com.br/financeiro/, desde 02/12/2026; substitui o "DashBoard Financeiro" do Notion)
Só quem tem `area = 'financeiro'` na tabela `acessos` (hoje só aresta.amon@gmail.com, editar). Dados no Supabase
`arestagencia-gestao`, tabelas `fin_lancamentos` (tipo entrada|saida, descricao, valor, data, competencia AAAA-MM = mês
do financeiro, status pago|aguardando|futuro, categoria_id, banco_id, obs, apagado_em), `fin_categorias` (nome+tipo),
`fin_bancos`, `fin_reservas` + `fin_reserva_mov` (aplicacao|resgate), `fin_fixas` + `fin_fixas_mes` (contas fixas do mês:
a lista de checagem das páginas de mês do Notion). RLS ligada sem políticas; só a função `financeiro` lê/grava
(listar | salvar_lanc | apagar_lanc | restaurar_lanc | salvar_mov | apagar_mov | salvar_categoria | salvar_fixa |
marcar_fixa), depois de conferir token Google do Hub + Chave do Hub + acessos (nivel ver só lê). **Nada do financeiro
vai no HTML nem nos repositórios** (públicos); o log da importação só traz contagens.
Página: área `financeiro` do `admin_template.html` (prefixo `fin`/`F`, gerada por `gerar_admin.py`, `DATA.fin` = URL
da função). Seções: Visão geral (mês escolhido; entradas, saídas, resultado, saldo em conta no fim do mês; gráfico de
barras dos últimos 12 meses (6 no celular) com cores validadas no dataviz, entradas #43B38F e saídas #E07A5F; saídas
por categoria, entradas por cliente; contas fixas com marcar pago e "Editar lista"), Lançamentos (filtros tipo,
categoria, situação, busca, todos os meses; janela de novo/editar; "+ Nova categoria" dentro da janela), A pagar e a
receber (status aguardando/futuro), Reservas (saldo por reserva e movimentações). Abre no mês atual ou, se ele não tem
lançamentos, no último que tem. Saldo em conta = entradas pagas − saídas pagas − aplicações + resgates, por competência.
**Painel igual ao Notion (02/12/2026):** seções Painel · Histórico mensal · Mês · Lançamentos · A pagar e a receber · Reservas.
Painel = as visualizações do "DashBoard Financeiro" do Notion: período (mês, ano, 12 meses, tudo; no lugar da caixa "Calcular"),
Faturamento e Gastos lado a lado (total, rosca por categoria com as 5 maiores + Outras, linha por mês), Fluxo mensal
(entradas, saídas e resultado tracejado, cores validadas no dataviz: #43B38F, #E07A5F, #9580F0) e Saldo em conta ao longo
do tempo (#F6AD03). Histórico mensal = a galeria de meses do Notion (Entradas, Saídas, Saldo do mês, Saldo em conta; clicar
abre o mês). Reservas ganharam a linha do saldo guardado. **Saldo inicial:** o lançamento "Saldo de Margem Inicial"
(página "0. Saldo Inicial" do Notion, R$ em jul/2023) tem `saldo_inicial = true`: entra no saldo em conta, mas não conta
como faturamento mês a mês nem no histórico, mas ENTRA no total de Faturamento do painel e na rosca de entradas
(fatia "Saldo inicial") quando o período inclui jul/2023, igual ao "Faturamento Total" do Notion (pedido da Aresta).
**Cores:** entradas em VERDE #43B38F (pedido da Aresta, 02/12/2026; validado no dataviz com o coral #E07A5F das saídas e o
violeta do resultado; verde mais puro falha para daltonismo vermelho-verde). O painel abre em "Tudo". **Saldo em conta = regra do Notion ("Saldo Acumulado Real"):**
saldo inicial + entradas − saídas pagas até o mês; as reservas NÃO são descontadas.
**Ajustes de 02/12/2026 (pedido da Aresta):** filtros do painel = Tudo · <ano> · Este mês (saiu "12 meses"); a seção
"A pagar e a receber" saiu (os status Aguardando/Futuro continuam nos lançamentos); **o Saldo em conta saiu de tudo**
(abertura, mês, histórico e gráfico; a abertura mostra Faturamento do ano, Resultado do mês e Nas reservas). Motivo: o
saldo histórico está errado por falta de organização no começo. **Saldo em conta (de volta desde 02/12/2026):** parte do saldo REAL da
conta no fim de um mês, guardado na tabela privada `fin_config` (chave `saldo_abertura` = {competencia, valor}; hoje fim de
nov/2026). `saldoConta(ym)` = esse valor + entradas − saídas pagas + resgates − aplicações dos meses SEGUINTES. Antes da
competência de abertura não há saldo (abertura, card do mês e histórico só mostram dali em diante). Para reconferir com o
banco: atualizar `fin_config` com o novo saldo real e mês. Reservas foram acertadas com o valor real no mesmo dia
(movimentações "Ajuste de conferência", dentro do mês de abertura, então não mexem no saldo).
**Abertura e janela do mês (02/12/2026, pedido da Aresta):** a abertura do Financeiro mostra só "Painel administrativo"
+ FINANCEIRO (sem frase e sem números). A seção "Mês" saiu da página: tocar num mês do Histórico abre uma janela
(`abrirMes()`, conteúdo em `mesHTML()`) com Entradas, Saídas, Saldo do mês, Saldo em conta, barras por categoria e contas
fixas, setas para o mês anterior/seguinte e "+ Novo lançamento"; Esc ou × fecha. Tocar numa categoria fecha a janela e
filtra a lista de lançamentos da própria janela. A barra de meses do topo continua (manda no "Este mês").
**Lançamentos só dentro do mês (02/12/2026, pedido da Aresta):** a seção "Entradas e saídas" (lista de lançamentos) saiu da
página; a lista, com filtros de tipo, categoria, situação e busca, fica no fim da janela do mês ("Lançamentos do mês").
Clicar numa categoria do Painel abre a janela do mês escolhido já filtrada. Reservas: kicker "Dinheiro guardado", título
"Reservas"; "Movimentações" é um `<details>` fechado por padrão (seta para abrir).
**Saldos coloridos (02/12/2026):** no Mês a mês e na janela do mês, saldo negativo em vermelho (`.neg`, #ff9b85) e
positivo em verde (`.pos`, #6fd0ad, versão clara do verde das entradas para leitura no fundo escuro); zero fica branco.
**Mês atual sempre no histórico (02/12/2026):** o card do mês atual aparece no Mês a mês mesmo sem lançamentos (e o
ano atual nos filtros), para usar o checklist de contas fixas desde o dia 1.
**Sem lançamento manual (02/12/2026, pedido da Aresta):** o botão "+ Novo lançamento" saiu; lançamentos entram só pelo
extrato/CSV do banco. Lançamentos existentes continuam editáveis (ex.: trocar categoria).
**Caixinhas em tudo (02/12/2026, pedido da Aresta):** resgate das caixinhas = ENTRADA e aplicação = SAÍDA em todas
as visões do mês (`caixaMeses()` + `somaMes()` devolve e/s já com elas, mais `cr`/`ca`): cards do painel (agora "Entradas"
e "Saídas", não mais Faturamento/Gastos), rosca e barras por categoria (fatia/barra "Caixinhas" em ciano claro #7FD6E6 desde 02/12/2026, antes violeta igual ao resultado; chave
`__cx`), gráficos por mês, fluxo mensal, histórico (linha "Caixinhas" com + resgate · − aplicação), cards do mês e
abertura ("Entradas <ano>"). Cada lugar diz quanto veio/foi das caixinhas ("inclui R$ X resgatados das caixinhas").
Média por mês do painel não conta caixinhas nem saldo inicial. Movimentação com `ajuste = true` (acerto de conferência)
não conta em nada disso nem no saldo em conta, só no saldo da reserva.
**Importar extrato pela página (02/12/2026):** botão "Importar extrato" no menu do Financeiro, só para quem tem
`area = 'financeiro_importar'` (nivel editar) em `acessos` (hoje só aresta.amon@gmail.com). O CSV do Nubank é lido no
navegador (`lerCSV()`, `abrirImport()` no admin_template.html) e vai para a função `financeiro`: `importar_previa`
classifica (regras da tabela privada `fin_regras` → histórico do mesmo pagador/recebedor → "Em Dúvida"; RDB vira
movimentação de caixinha com a reserva da última movimentação do mesmo tipo) e marca o que já existe por `ref_banco`;
a prévia deixa trocar categoria, reserva e informar o rendimento de um resgate; `importar` recalcula tudo no servidor e
grava (ignora o que já existe). Depois abre a janela do mês para conferir o saldo com o app do banco. Regra nova de
categoria = linha em `fin_regras` (padrão em regex na descrição do banco, tipo, categoria, ordem), pelo SQL, nunca em
arquivo. Lançamento manual e "+ Movimentação" saíram (a função também recusa lançamento novo fora do extrato).
Categoria "Vendas de Bailes" (entrada) criada em 02/12/2026.
**Extrato mensal do banco (desde nov/2026, antes do botão):** a Aresta mandava no chat o CSV do extrato (Data, Valor, Identificador,
Descrição). Cada linha vira lançamento com `ref_banco = '<banco>:<Identificador>'` (índice único: reimportar não duplica),
competência = mês do extrato, status pago. Aplicação/resgate de RDB = movimentação de reserva (não é entrada/saída);
rendimento do RDB = entrada em "Rendimentos". Categoria: consultar no Supabase como o mesmo pagador/recebedor foi
classificado antes de ago/2026 (depois disso quase tudo ficou em "Reembolso Positivo"/"Em Dúvida"); sem pista = "Em Dúvida".
Gravar pelo SQL direto no Supabase. **Nunca** colocar valores, nomes de pagadores ou o mapa pagador→categoria em arquivo
deste repositório (é público).
**Conferência com o Notion (02/12/2026):** workflow "Financeiro · conferir com o Notion" (`financeiro-conferir.yml`) →
função `financeiro-conferir-notion` grava os resultados das fórmulas do Notion na tabela privada `fin_notion_conferencia`
(base meses/categorias/reservas). Resultado: 357 entradas e 1.722 saídas, todos os meses iguais centavo por centavo;
saldo igual de jan/2025 a out/2026 (em 2023–2024 o Notion não somava o saldo inicial por falha da relação "Meses Anteriores").
**Importação do Notion:** workflow "Financeiro · importar do Notion" (`financeiro-importar.yml`) → função
`financeiro-importar-notion` (o Robô ArestAgência está conectado a "Nova Organização Financeira"). 02/12/2026: 357
entradas + 1.722 saídas (jul/2023 a out/2026; totais conferidos com o Notion), 35 categorias, 2 bancos, 3 reservas,
11 movimentações. Rodar de novo não altera o que já foi importado. Contas fixas iniciais = lista de out/2026 (R$ 14.850).

## Barra superior única do Hub (21/12/2026, pedido da Aresta)
Todas as páginas internas do hub.arestagencia.com.br usam a MESMA barra do Hub principal: marca (volta ao início), áreas
no meio (Tarefas · Operação · Bailes · Financeiro · Administrativo · Projetos, só as liberadas) e conta à direita.
Hub principal/Tarefas/Financeiro: `ABAS` em admin_template.html. Operação e Bailes: `topo_hub.py` (`ABAS`, CSS e JS
injetados por `{{TOPO_CSS}}`/`{{TOPO_JS}}` em hub_template.html e bailes_template.html, via gerar_hub.py e gerar_bailes.py).
Mudou uma área? Mude nos DOIS lugares. As áreas liberadas vêm da função `acesso` e ficam na sessão `aresta-admin-s`
(`hbConferir()`), então o login vale para todas as áreas. Na Operação, "Atualizar sistema" e as seções (Abertura, Agenda,
Upload, Painéis) ficam numa segunda faixa logo abaixo (fixa no computador). Nos Bailes: "Atualizar" + foto da conta com Sair.

## Tarefas (hub.arestagencia.com.br/tarefas/, desde 21/12/2026, pedido da Aresta)
Lista de afazeres PRIVADA (só a dona vê as próprias tarefas). Acesso: linha `acessos (email,'tarefas','editar')`
(hoje só aresta.amon@gmail.com). Dados no Supabase `arestagencia-gestao`, tabela `tarefas` (dono = e-mail, titulo, notas,
prazo, prioridade alta|media|baixa, cliente, area, subtarefas jsonb [{t,f}], repetir jsonb {freq dia|semana|mes|ano, a_cada,
dia}, serie, feita_em, apagado_em; RLS sem políticas). Função `tarefas` (listar | salvar | concluir | apagar | restaurar),
mesma checagem do Hub e filtro por `dono`; nada de tarefa vai no HTML nem nos repositórios.
Repetição: ao concluir, a função cria a próxima (`proxima()`, mantém o dia do mês, ajusta para meses curtos, pula datas
passadas); desmarcar apaga a próxima se ninguém mexeu nela. `listar` traz as abertas + concluídas dos últimos 60 dias.
Página: área `tarefas` do admin_template.html (prefixo `tar`/`T`, `DATA.tar`): adicionar rápido (Enter, prazo e
prioridade), grupos Atrasadas · Hoje · Amanhã · Próximos 7 dias · Mais adiante · Sem prazo, Concluídas recolhidas, filtro
por cliente/área e busca, janela de edição (subtarefas, notas, repetir, excluir). Início do Hub: bloco "Para hoje"
(atrasadas + hoje) para quem tem a área. Excluir só esconde: `update tarefas set apagado_em = null where id = ...`.

## Painel administrativo (hub.arestagencia.com.br, desde 02/12/2026)
Site central da empresa, repositório `arestaagencia-cloud/hub` (GitHub Pages, branch main, raiz). A raiz `/` mostra
os cards das áreas (pequenos, os 4 numa linha no computador e 2x2 no celular; fundo escuro texturizado com o nome da área na fonte
**August Bold**, de Ellen Luff, em `assets/august-bold.woff2` → `<raiz>/fonts/`; a August só nesses cards). Só aparecem
os cards das áreas liberadas para a pessoa. Cada área é uma subpágina: `/operacao/` (o HUB de entregas: upload, painéis dos
clientes, calendário; o painel de bailes em `/operacao/bailes/`), `/financeiro/`,
`/administrativo/`, `/projetos/` (as três "Em breve").
**Fotos da equipe (02/12/2026):** a Aresta quer FOTOGRAFIAS no lugar dos mosaicos nas páginas do Hub (mosaico é só para as
entregas dos clientes). 20 fotos da equipe (ensaio "Creator") em `assets/equipe/<nome>.jpg` (2400px) e `<nome>-1200.jpg`;
`gerar_admin.py` copia todas para `<raiz>/fotos/equipe/`. Capa do Hub principal = `CAPA` em gerar_admin.py (`a7408585_1`,
grupo sorrindo com fundo escuro): abertura do início com 80% da altura (`.hero.com-foto`; no celular a foto fica em cima,
150% da largura, e o texto embaixo) e tela de login (foto a 60%). As outras áreas ainda usam o mosaico; trocar por foto
área por área quando a Aresta pedir (há fotos sem uso: versões com fundo do estúdio, desfocadas e trio).
Gerado por `gerar_admin.py` a partir de `admin_template.html` + `paineis/*.json` + `docs/m/_qualidade.json`:
- `python3 gerar_admin.py` escreve a raiz e /financeiro/, /administrativo/, /projetos/ no repo `hub` (../hub);
  `/operacao/` é o HUB de entregas (`gerar_hub.py --pagina ../hub`), e `/operacao/bailes/` o painel de bailes (`gerar_bailes.py`).
- a antiga prévia `entregas/docs/admin/` virou redirecionamento para o hub.
**Acessos por área (Supabase `arestagencia-gestao`, id `oevzlxtyjdqrlvhuysgf`):** depois do login Google, a página
chama a função `acesso` (verify_jwt off, header `x-google-token`). A função confere que o token é do app do Hub
(azp = client id), pega o e-mail pela API do Drive, exige acesso à "Chave do Hub" e devolve as áreas: `operacao` para
toda a equipe + as linhas da tabela `acessos` (email, area, nivel ver|editar; RLS ligada sem políticas, só a função lê).
O menu mostra só as áreas liberadas; abrir a subpágina de uma área sem permissão mostra "Sem acesso". Tirar uma linha
da tabela vale na hora (a página reconfere a cada carregamento). Hoje: aresta.amon@gmail.com com tudo (editar).
Dar acesso: `insert into acessos (email, area, nivel) values ('x@y.com','financeiro','ver');`
**Regra:** dados de Financeiro/Administrativo/Projetos NUNCA no HTML nem nos repositórios (são públicos): cada área
pede os dados a uma função do Supabase que repete a checagem (`quemE()` da função `acesso`) antes de responder.
Código do Supabase (migrações e funções) no repositório `arestaagencia-cloud/administrativo`.
Conta nova precisa estar nos "Usuários de teste" do app Google (projeto "Hub Entregas"), além da Chave do Hub.

- **"primeiro" no JSON do painel** (07/12/2026): lista de termos do nome do arquivo que sobem para o topo do mês, num bloco próprio (verticais e horizontais) separado por uma linha do resto. Universa usa `["Dezembro Finais"]` para a Valen Beauty. Os títulos agora seguem ordem natural (2 antes de 13).

- **Versão anterior sai da pasta (10/12/2026):** no Drive comum só o DONO pode mandar para a lixeira; quando aresta.amon/kayky/jefferson enviam versão de um arquivo de aresta.agencia, a lixeira não acontecia (o Hub dizia que sim). Agora `aposentar()` lê `capabilities`, manda para a lixeira e confere `trashed`; sem permissão, move para `_Versões substituídas` dentro da pasta do cliente (`pastaAntigas()`); se nem isso, mostra em vermelho com link. Hub (`arvoreCli`) e robô ignoram pastas que começam com "_" (o robô só lê pastas com mês no nome).

- **Envio retomado sem duplicar (13/12/2026):** na aba Novo conteúdo, arquivo da lista com o MESMO nome e o MESMO tamanho de um que já está na pasta é pulado ("Já estava no Drive"), em vez de travar o envio inteiro; nome igual com tamanho diferente continua bloqueando. Upload interrompido no meio não deixa arquivo pela metade no Drive (envio retomável só cria o arquivo no fim).
