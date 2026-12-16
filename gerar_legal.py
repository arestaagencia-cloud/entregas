#!/usr/bin/env python3
"""Páginas legais dos sites públicos (galerias dos bailes, página dos bailes e painéis dos clientes):
docs/legal/privacidade/, docs/legal/termos/, docs/legal/reembolso/ e o aviso de privacidade (docs/legal/aviso.js).
Pedido da Aresta em 15/12/2026. Rodar: python3 gerar_legal.py (e commit/push)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
DOCS = RAIZ / "docs" / "legal"
ATUALIZADO = "16 de dezembro de 2026"

EMPRESA = {
    "razao": "ARESTAGENCIA MARKETING E COMUNICACAO LTDA",
    "fantasia": "ArestAgência",
    "cnpj": "58.972.898/0001-40",
    "endereco": "QN 122, Conjunto 5, Lote 4, Apto 101, Samambaia, Brasília/DF, CEP 72.304-105",
    "email": "contato@arestagencia.com.br",
    "whats": "(61) 99128-3546",
    "whats_link": "https://wa.me/5561991283546",
}
SITE = "https://entregas.arestagencia.com.br"
E = EMPRESA

ID_EMPRESA = (f"<p><b>{E['razao']}</b> ({E['fantasia']}), CNPJ {E['cnpj']}, com sede em {E['endereco']}. "
              f"Contato: <a href=\"mailto:{E['email']}\">{E['email']}</a> ou WhatsApp "
              f"<a href=\"{E['whats_link']}\">{E['whats']}</a>.</p>")

PRIVACIDADE = f"""
<p class="lead">Esta política explica quais dados pessoais a ArestAgência trata quando você usa as galerias de vídeos
dos bailes, a página dos bailes e os painéis de entrega dos nossos clientes, para que servem, com quem são compartilhados
e como você exerce os seus direitos. Ela segue a Lei Geral de Proteção de Dados (Lei 13.709/2018, a LGPD).</p>

<h2 id="quem">1. Quem é o responsável pelos seus dados</h2>
{ID_EMPRESA}
<p>Somos o <b>controlador</b> dos dados tratados nestes sites. Como microempresa, somos agente de tratamento de pequeno
porte (Resolução CD/ANPD nº 2/2022) e não somos obrigados a indicar um encarregado, mas mantemos um canal direto para
qualquer assunto de privacidade: <a href="mailto:{E['email']}">{E['email']}</a>.</p>

<h2 id="onde">2. Onde esta política vale</h2>
<ul>
<li>Página dos bailes (<a href="https://bailes.arestagencia.com.br">bailes.arestagencia.com.br</a> e {SITE}/bailes/);</li>
<li>Galerias de cada baile ({SITE}/bailes/&lt;nome do baile&gt;/), incluindo compra, resgate de código e "Me avise";</li>
<li>Painéis e páginas de entrega dos nossos clientes ({SITE}/&lt;cliente&gt;/).</li>
</ul>

<h2 id="dados">3. Quais dados tratamos, para quê e com qual base legal</h2>
<p>Coletamos só o necessário para cada finalidade. Nenhum dado é usado para propaganda de terceiros e nenhum dado é vendido.</p>
<div class="tabela"><table>
<thead><tr><th>Situação</th><th>Dados</th><th>Para quê</th><th>Base legal (LGPD)</th></tr></thead>
<tbody>
<tr><td>Compra de vídeo ou de promoção na galeria</td><td>Nome, e-mail, vídeo escolhido, valor, forma e situação do pagamento, número da transação no Mercado Pago</td><td>Entregar o vídeo por e-mail e na tela, dar suporte, tratar reembolsos e estornos</td><td>Execução de contrato (art. 7º, V) e obrigações legais e fiscais (art. 7º, II)</td></tr>
<tr><td>Resgate de código</td><td>Código, nome, e-mail, vídeo escolhido</td><td>Trocar o código pelo vídeo e enviar o link</td><td>Execução de contrato (art. 7º, V)</td></tr>
<tr><td>Compra de código no baile</td><td>Nome e WhatsApp ou e-mail (opcionais), forma de pagamento</td><td>Enviar o código e o link da galeria</td><td>Execução de contrato (art. 7º, V)</td></tr>
<tr><td>"Me avise" (quando os vídeos ainda não chegaram)</td><td>Nome, WhatsApp e/ou e-mail, número do vídeo que estava no telão (se você veio pelo QR do telão)</td><td>Avisar uma vez que os vídeos do baile foram publicados</td><td>Consentimento (art. 7º, I), que você pode retirar quando quiser</td></tr>
<tr><td>Sua imagem nos vídeos do baile</td><td>Imagem e voz captadas durante o evento</td><td>Produzir, mostrar a prévia na galeria e no telão do evento e vender o vídeo de cada dança</td><td>Legítimo interesse (art. 7º, IX), com aviso no local do evento e direito de pedir a retirada a qualquer momento</td></tr>
<tr><td>Busca por selfie ("Encontrar com selfie" na galeria, na página dos bailes ou no iPad ao lado do telão, durante o evento)</td><td>A foto que você envia e as características do rosto calculadas a partir dela (dado biométrico, sensível)</td><td>Encontrar os vídeos do baile em que você aparece. A foto e as características dela são usadas só durante a busca e apagadas em seguida: não guardamos a sua selfie</td><td>Seu consentimento específico, dado ao marcar a autorização antes da busca (art. 11, I)</td></tr>
<tr><td>Rostos que aparecem nos vídeos (para a busca por selfie)</td><td>Características dos rostos de quem dança nos vídeos do baile, calculadas a partir de quadros dos vídeos (sem guardar imagens). Não guardamos nome nem qualquer outro dado junto delas</td><td>Permitir que cada pessoa encontre os próprios vídeos com uma selfie</td><td>Tratamento informado por aviso no local do evento, com apagamento automático em 12 meses e direito de pedir a exclusão a qualquer momento (veja "Seus direitos")</td></tr>
<tr><td>Proteção contra abuso</td><td>Endereço IP</td><td>Limitar tentativas de código e cadastros repetidos</td><td>Legítimo interesse (art. 7º, IX). Apagado em até 2 dias</td></tr>
<tr><td>Registros de acesso</td><td>IP, data e hora de acesso guardados pelos nossos provedores</td><td>Segurança e cumprimento do Marco Civil da Internet (Lei 12.965/2014, art. 15)</td><td>Obrigação legal (art. 7º, II)</td></tr>
</tbody></table></div>
<p><b>Dados de cartão e de Pix</b> são digitados e processados diretamente pelo Mercado Pago. A ArestAgência não recebe nem
guarda número de cartão, CPF ou dados bancários.</p>
<p><b>Painéis dos clientes:</b> não pedimos nenhum dado de quem visita. O conteúdo exibido pertence ao cliente que contratou a produção.</p>

<h2 id="compartilhamento">4. Com quem compartilhamos</h2>
<p>Usamos fornecedores que tratam dados em nosso nome (operadores), só para as finalidades acima:</p>
<ul>
<li><b>Mercado Pago</b> (pagamentos por Pix e cartão);</li>
<li><b>Supabase</b> (banco de dados e funções do site; servidores nos Estados Unidos);</li>
<li><b>Resend</b> (envio dos e-mails com o link do vídeo e o aviso; Estados Unidos);</li>
<li><b>Google</b> (armazenamento dos vídeos no Google Drive e o player das prévias);</li>
<li><b>Google Cloud</b> (servidor da busca por selfie, em São Paulo, Brasil; recebe a foto só durante a busca e não a guarda);</li>
<li><b>GitHub</b> (hospedagem das páginas; Estados Unidos).</li>
</ul>
<p>Quando você toca em um botão do WhatsApp, a conversa acontece no WhatsApp, com as regras de privacidade dele.
Também podemos compartilhar dados quando a lei ou uma ordem judicial exigir.</p>

<h2 id="internacional">5. Transferência internacional</h2>
<p>Alguns fornecedores guardam dados fora do Brasil, principalmente nos Estados Unidos. Essas transferências são feitas para
cumprir o contrato com você e com fornecedores que adotam cláusulas contratuais e medidas de segurança compatíveis com a LGPD
(art. 33).</p>

<h2 id="cookies">6. Cookies e armazenamento no seu navegador</h2>
<p>Os nossos sites <b>não usam cookies de propaganda nem ferramentas de rastreamento ou de estatística</b> (como Google Analytics
ou pixel do Facebook). As fontes do site são servidas por nós mesmos. Usamos só o armazenamento essencial para o site funcionar:</p>
<div class="tabela"><table>
<thead><tr><th>Nome</th><th>Tipo</th><th>Para quê</th><th>Duração</th></tr></thead>
<tbody>
<tr><td>pix-&lt;pedido&gt;</td><td>Armazenamento da sessão</td><td>Mostrar de novo o mesmo Pix se a página recarregar durante o pagamento</td><td>Até fechar a aba</td></tr>
<tr><td>pacote-&lt;baile&gt;</td><td>Armazenamento local</td><td>Guardar os códigos de uma promoção comprada, para você escolher os vídeos</td><td>Até você limpar os dados do navegador</td></tr>
<tr><td>comprador</td><td>Armazenamento local</td><td>Lembrar seu nome e e-mail neste aparelho, só se você marcar essa opção</td><td>Até você desmarcar ou limpar os dados do navegador</td></tr>
<tr><td>avise-&lt;baile&gt;</td><td>Armazenamento local</td><td>Lembrar que você já pediu o aviso deste baile (guarda só o seu primeiro nome)</td><td>Até você limpar os dados do navegador</td></tr>
<tr><td>aviso-privacidade</td><td>Armazenamento local</td><td>Lembrar que você já viu o aviso de privacidade</td><td>Até você limpar os dados do navegador</td></tr>
</tbody></table></div>
<p>Serviços de terceiros podem usar cookies próprios quando você interage com eles: o <b>player do Google Drive</b>, ao assistir
uma prévia ou o vídeo comprado, e o <b>Mercado Pago</b>, ao pagar com cartão. Você pode bloquear ou apagar cookies nas
configurações do seu navegador; as prévias podem deixar de tocar.</p>

<h2 id="retencao">7. Por quanto tempo guardamos</h2>
<ul>
<li><b>Compras e resgates:</b> 5 anos após a compra, pelos prazos do Código de Defesa do Consumidor e das obrigações fiscais;</li>
<li><b>Link de download:</b> vale por 30 dias após a compra (depois disso, peça um novo link pelo nosso contato);</li>
<li><b>"Me avise":</b> até o aviso ser enviado e, no máximo, 12 meses após o baile, ou antes, se você pedir;</li>
<li><b>Selfie da busca:</b> não é guardada; é descartada assim que a busca termina;</li>
<li><b>Busca no iPad do evento:</b> a selfie é processada só no computador do telão, sem ir para a internet, e apagada logo depois da busca; as características dos rostos dos vídeos usadas ali ficam só nesse computador e são apagadas em até 15 dias;</li>
<li><b>Características dos rostos dos vídeos:</b> apagadas automaticamente 12 meses após o baile, ou antes, se você pedir;</li>
<li><b>Endereço IP</b> usado contra abuso: até 2 dias;</li>
<li><b>Registros de acesso:</b> pelo menos 6 meses, como exige o Marco Civil da Internet;</li>
<li><b>Vídeos e prévias:</b> enquanto a galeria do baile estiver no ar, ou até você pedir a retirada.</li>
</ul>

<h2 id="direitos">8. Seus direitos</h2>
<p>Pela LGPD (art. 18), você pode pedir a qualquer momento:</p>
<ul>
<li>confirmação de que tratamos seus dados e acesso a eles;</li>
<li>correção de dados incompletos ou errados;</li>
<li>anonimização, bloqueio ou eliminação de dados desnecessários ou tratados em desacordo com a lei;</li>
<li>portabilidade;</li>
<li>eliminação dos dados tratados com o seu consentimento e retirada desse consentimento;</li>
<li>informação sobre com quem compartilhamos;</li>
<li><b>retirada do seu vídeo e da sua imagem da galeria</b>;</li>
<li><b>exclusão do seu rosto da busca por selfie</b>: basta enviar uma foto sua pelo nosso contato e apagamos as características do seu rosto daquele baile.</li>
</ul>
<p>Para exercer qualquer direito, escreva para <a href="mailto:{E['email']}">{E['email']}</a> ou chame no
<a href="{E['whats_link']}">WhatsApp {E['whats']}</a>. Respondemos em até 15 dias. Podemos pedir uma confirmação simples de
identidade (por exemplo, o e-mail usado na compra) para proteger você. Se não ficar satisfeito, você pode reclamar à
Autoridade Nacional de Proteção de Dados (ANPD), em <a href="https://www.gov.br/anpd">gov.br/anpd</a>.</p>

<h2 id="seguranca">9. Segurança</h2>
<p>Usamos conexão criptografada (HTTPS), acesso restrito ao banco de dados, links de download individuais e com validade,
e limite de tentativas nos códigos. Nenhum sistema é totalmente imune a incidentes; se acontecer algum que possa causar
risco ou dano relevante, avisaremos você e a ANPD, como manda a lei.</p>

<h2 id="menores">10. Crianças e adolescentes</h2>
<p>A compra nas galerias é destinada a maiores de 18 anos. Bailes podem ter a presença de menores de idade: se o vídeo mostra
uma criança ou um adolescente, os pais ou responsáveis podem pedir a retirada a qualquer momento, e atendemos com prioridade.</p>

<h2 id="mudancas">11. Mudanças nesta política</h2>
<p>Podemos atualizar esta política. A data da última versão fica no topo da página; mudanças importantes serão avisadas nos sites.</p>
"""

TERMOS = f"""
<p class="lead">Estes termos regem o uso das galerias de vídeos dos bailes, da página dos bailes e dos painéis de entrega da
ArestAgência, e a compra de vídeos e códigos. Ao comprar ou resgatar um vídeo, você declara que leu e concorda com estes
termos, com a <a href="../privacidade/">Política de Privacidade</a> e com a <a href="../reembolso/">Política de Reembolso</a>.</p>

<h2 id="quem">1. Quem somos</h2>
{ID_EMPRESA}

<h2 id="servico">2. O serviço</h2>
<p>A ArestAgência filma bailes de dança e publica uma galeria por baile, com a prévia de cada vídeo (em qualidade reduzida e
com marca d'água). Você pode comprar o vídeo completo, em alta qualidade e sem marca d'água, pela galeria, ou trocar por ele
um código comprado no baile ou em uma promoção.</p>

<h2 id="compra">3. Compra e pagamento</h2>
<ul>
<li>Os preços aparecem na galeria de cada baile, em reais, antes do pagamento;</li>
<li>O pagamento é feito por Pix ou cartão, pelo Mercado Pago. A compra só é concluída quando o pagamento é aprovado;</li>
<li>Informe um e-mail correto: é para ele que enviamos o link do vídeo. Não nos responsabilizamos por envio a e-mail digitado errado, mas reenviamos o link quando você nos procurar;</li>
<li>Para comprar, você precisa ter 18 anos ou mais.</li>
</ul>

<h2 id="entrega">4. Entrega</h2>
<p>Depois do pagamento aprovado, o vídeo fica disponível na tela e chega por e-mail, com um link pessoal para assistir e
baixar. O link vale por 30 dias; baixe o arquivo e guarde-o. Depois desse prazo, peça um novo link pelo nosso contato.</p>

<h2 id="codigos">5. Códigos de resgate e promoções</h2>
<ul>
<li>Cada código vale <b>um vídeo</b> do baile para o qual foi vendido, escolhido por você na galeria;</li>
<li>Códigos são de uso único. Depois de resgatado, o código não pode ser usado de novo nem trocado por outro vídeo;</li>
<li>Guarde seu código como dinheiro: quem tiver o código pode resgatá-lo;</li>
<li>Links de promoção podem ter limite de uso, prazo ou ser pessoais; nesses casos, a condição aparece na própria oferta.</li>
</ul>

<h2 id="licenca">6. Direitos sobre os vídeos e uso permitido</h2>
<p>Os vídeos são obras audiovisuais da ArestAgência, protegidas pela Lei de Direitos Autorais (Lei 9.610/1998). Ao comprar,
você recebe uma <b>licença pessoal e não exclusiva</b> para assistir, guardar e compartilhar o seu vídeo nas suas redes sociais
e com amigos e família, sem fins comerciais. Não é permitido revender, usar em propaganda, retirar a marca ou editar para fins
comerciais sem autorização por escrito. Agradecemos se marcar @arestagencia ao postar.</p>
<p>A música que toca no baile pertence aos seus autores. Se uma rede social silenciar ou bloquear o áudio do vídeo por direitos
autorais, isso é uma regra da plataforma e não um defeito do vídeo.</p>

<h2 id="imagem">7. Sua imagem</h2>
<p>Os bailes são filmados e isso é avisado no evento. Se você não quer que o seu vídeo apareça na galeria ou no telão, fale com a
gente pelo <a href="{E['whats_link']}">WhatsApp</a> ou por <a href="mailto:{E['email']}">{E['email']}</a> e retiramos.
Pedidos de pais ou responsáveis sobre menores de idade têm prioridade.</p>

<h2 id="conduta">8. Uso adequado</h2>
<p>É proibido tentar adivinhar ou testar códigos, burlar pagamentos, baixar os vídeos de forma automática ou usar o site de
modo que prejudique o serviço ou outras pessoas. Podemos bloquear acessos e cancelar códigos usados dessa forma.</p>

<h2 id="disponibilidade">9. Disponibilidade</h2>
<p>Trabalhamos para manter as galerias no ar, mas elas dependem de serviços de terceiros (como Google Drive, Mercado Pago e a
internet) e podem ficar fora do ar por alguns períodos. Vídeos já comprados que deixarem de abrir por um problema nosso são
reenviados sem custo.</p>

<h2 id="consumidor">10. Seus direitos como consumidor</h2>
<p>Nada nestes termos limita os direitos que o Código de Defesa do Consumidor garante a você. Reembolsos seguem a
<a href="../reembolso/">Política de Reembolso</a>.</p>

<h2 id="foro">11. Lei e foro</h2>
<p>Estes termos seguem a lei brasileira. Dúvidas e problemas podem ser resolvidos pelo nosso contato; se for preciso ir à
Justiça, vale o foro do seu domicílio, como garante o Código de Defesa do Consumidor.</p>
"""

REEMBOLSO = f"""
<p class="lead">Os vídeos são produtos digitais, entregues logo após o pagamento. Por isso, o reembolso funciona de um jeito
diferente para códigos ainda não usados e para vídeos já entregues.</p>

<h2 id="codigos">1. Códigos não resgatados: reembolso integral em até 7 dias</h2>
<p>Se você comprou um código (no baile, pela galeria ou em uma promoção) e <b>ainda não trocou por um vídeo</b>, pode pedir o
reembolso integral em até <b>7 dias corridos</b> após a compra.</p>
<ul>
<li><b>Promoções com mais de um código:</b> se parte dos códigos já foi usada, devolvemos o valor proporcional dos códigos
ainda não resgatados (o valor pago dividido pela quantidade de códigos);</li>
<li>Depois do reembolso, os códigos devolvidos são cancelados e deixam de valer.</li>
</ul>

<h2 id="videos">2. Vídeos já entregues</h2>
<p>Quando o vídeo é comprado ou um código é resgatado, o arquivo completo é liberado na hora para assistir e baixar. Como o
conteúdo já foi entregue e não pode ser "devolvido", não há reembolso por desistência depois da entrega.</p>
<p>Mas você tem direito a solução, sem custo, se houver algum problema:</p>
<ul>
<li>o vídeo entregue não é o que você escolheu;</li>
<li>o arquivo não abre, está corrompido ou incompleto;</li>
<li>o link não chegou ou deixou de funcionar.</li>
</ul>
<p>Nesses casos, corrigimos o envio ou trocamos o vídeo. Se não for possível resolver, devolvemos o valor pago.</p>

<h2 id="como">3. Como pedir</h2>
<p>Fale com a gente pelo <a href="{E['whats_link']}">WhatsApp {E['whats']}</a> ou por
<a href="mailto:{E['email']}">{E['email']}</a>, informando o código ou o e-mail usado na compra e o nome do baile.</p>

<h2 id="prazos">4. Como e quando o dinheiro volta</h2>
<ul>
<li><b>Pix:</b> devolvido para a mesma conta, em até 5 dias úteis após a aprovação do pedido;</li>
<li><b>Cartão:</b> estornado pelo Mercado Pago; o crédito aparece na fatura conforme o prazo da operadora do cartão (normalmente na fatura seguinte);</li>
<li><b>Dinheiro (compra no baile):</b> por Pix, na conta que você indicar.</li>
</ul>

<h2 id="cdc">5. Seus direitos</h2>
<p>Esta política não limita os direitos garantidos pelo Código de Defesa do Consumidor. Em caso de dúvida, fale com a gente
antes de abrir uma contestação no cartão: resolvemos mais rápido pelo nosso contato.</p>
"""

PAGINAS = {
    "privacidade": ("Política de Privacidade", PRIVACIDADE),
    "termos": ("Termos de Uso", TERMOS),
    "reembolso": ("Política de Reembolso", REEMBOLSO),
}

MODELO = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>{titulo} | ArestAgência</title>
<meta name="description" content="{titulo} da ArestAgência para as galerias de vídeos dos bailes e os painéis de entrega.">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="https://entregas.arestagencia.com.br/fonts/fontes.css">
<style>
  :root{{--bg:#040404;--card:#111;--line:#262626;--ink:#f5f1ee;--ink-2:#c9c2be;--muted:#a39c98;--gold:#F6AD03}}
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{background:var(--bg);color:var(--ink);font-family:"Inter Tight",system-ui,sans-serif;line-height:1.65;-webkit-font-smoothing:antialiased}}
  a{{color:var(--gold);text-underline-offset:3px}}
  a:focus-visible{{outline:2px solid var(--gold);outline-offset:3px;border-radius:4px}}
  header{{border-bottom:1px solid var(--line)}}
  .topo{{max-width:820px;margin:0 auto;padding:18px 22px;display:flex;align-items:center;gap:12px}}
  .topo img{{height:26px;width:auto}}
  .topo span{{font-weight:700;letter-spacing:.2em;font-size:13px}}
  main{{max-width:820px;margin:0 auto;padding:40px 22px 80px}}
  .k{{font-size:11px;letter-spacing:.32em;text-transform:uppercase;color:var(--muted)}}
  h1{{font-size:clamp(30px,5vw,44px);font-weight:700;letter-spacing:-.01em;margin:8px 0 6px;line-height:1.1}}
  .data{{color:var(--muted);font-size:14px}}
  nav.outras{{display:flex;flex-wrap:wrap;gap:8px;margin:22px 0 8px}}
  nav.outras a{{border:1px solid var(--line);border-radius:999px;padding:7px 14px;font-size:14px;color:var(--ink-2);text-decoration:none}}
  nav.outras a[aria-current]{{border-color:var(--gold);color:var(--ink)}}
  .lead{{font-size:18px;color:var(--ink-2);margin:26px 0 8px}}
  h2{{font-size:20px;font-weight:600;margin:38px 0 10px;scroll-margin-top:20px}}
  p,li{{color:var(--ink-2);font-size:16px}}
  p+p{{margin-top:10px}}
  ul{{padding-left:20px;margin:10px 0}} li{{margin:5px 0}}
  b{{color:var(--ink);font-weight:600}}
  .tabela{{overflow-x:auto;margin:14px 0;border:1px solid var(--line);border-radius:12px}}
  table{{border-collapse:collapse;width:100%;min-width:640px;font-size:14px}}
  th,td{{text-align:left;vertical-align:top;padding:10px 12px;border-bottom:1px solid var(--line);color:var(--ink-2)}}
  th{{color:var(--ink);font-weight:600;background:var(--card)}}
  tr:last-child td{{border-bottom:0}}
  footer{{border-top:1px solid var(--line);text-align:center;color:var(--muted);font-size:13px;padding:28px 20px 40px;line-height:1.7}}
  footer a{{color:var(--ink-2)}}
</style>
</head>
<body>
<header><div class="topo"><img src="/bailes/logo-mark.png" alt=""><span>ARESTAGÊNCIA</span></div></header>
<main>
  <div class="k">Documentos</div>
  <h1>{titulo}</h1>
  <p class="data">Última atualização: {atualizado}</p>
  <nav class="outras" aria-label="Documentos">{nav}</nav>
  {corpo}
</main>
<footer>
  {rodape}
</footer>
</body>
</html>
"""


def rodape_html():
    return (f'<p>{E["razao"]} · CNPJ {E["cnpj"]}</p>'
            f'<p><a href="{SITE}/legal/privacidade/">Privacidade</a> · <a href="{SITE}/legal/termos/">Termos de Uso</a> · '
            f'<a href="{SITE}/legal/reembolso/">Reembolso</a> · <a href="mailto:{E["email"]}">{E["email"]}</a></p>')


AVISO_JS = """// Aviso de privacidade dos sites públicos da ArestAgência (gerado por gerar_legal.py).
// Os sites não usam cookies de propaganda nem rastreamento; o aviso informa o armazenamento essencial e os serviços de
// terceiros (player do Google Drive, Mercado Pago). Fica escondido depois de "Entendi" (localStorage aviso-privacidade).
(function () {
  var CHAVE = "aviso-privacidade", VERSAO = "2026-12-16";
  try { if (localStorage.getItem(CHAVE) === VERSAO) return; } catch (e) {}
  function mostrar() {
    var d = document.createElement("div");
    d.className = "aviso-priv"; d.setAttribute("role", "region"); d.setAttribute("aria-label", "Aviso de privacidade");
    d.innerHTML = '<p>Este site usa só o armazenamento essencial para funcionar, sem propaganda e sem rastreamento. ' +
      'As prévias tocam pelo player do Google Drive, que pode usar cookies próprios. ' +
      '<a href="https://entregas.arestagencia.com.br/legal/privacidade/#cookies">Saiba mais</a></p>' +
      '<button type="button">Entendi</button>';
    var s = document.createElement("style");
    s.textContent = ".aviso-priv{position:fixed;left:12px;right:12px;bottom:12px;z-index:9999;max-width:720px;margin:0 auto;" +
      "display:flex;gap:14px;align-items:center;background:#141414;color:#e9e3df;border:1px solid #2e2e2e;border-radius:14px;" +
      "padding:12px 14px;box-shadow:0 10px 30px rgba(0,0,0,.5);font:14px/1.5 'Inter Tight',system-ui,sans-serif}" +
      ".aviso-priv p{margin:0;flex:1}.aviso-priv a{color:#F6AD03;text-underline-offset:3px}" +
      ".aviso-priv button{flex:none;background:#F6AD03;color:#040404;border:0;border-radius:999px;padding:10px 18px;" +
      "font:600 14px 'Inter Tight',system-ui,sans-serif;cursor:pointer;min-height:44px}" +
      ".aviso-priv button:focus-visible,.aviso-priv a:focus-visible{outline:2px solid #F6AD03;outline-offset:3px}" +
      "@media(max-width:560px){.aviso-priv{flex-direction:column;align-items:stretch;text-align:left}}";
    document.head.appendChild(s); document.body.appendChild(d);
    d.querySelector("button").addEventListener("click", function () {
      try { localStorage.setItem(CHAVE, VERSAO); } catch (e) {}
      d.remove();
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mostrar); else mostrar();
})();
"""


def main():
    for slug, (titulo, corpo) in PAGINAS.items():
        atual = ' aria-current="page"'
        nav = "".join(f'<a href="../{s}/"{atual if s == slug else ""}>{t}</a>' for s, (t, _) in PAGINAS.items())
        html = MODELO.format(titulo=titulo, atualizado=ATUALIZADO, nav=nav, corpo=corpo.strip(), rodape=rodape_html())
        d = DOCS / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(html, encoding="utf-8")
        print("ok", d / "index.html")
    (DOCS / "aviso.js").write_text(AVISO_JS, encoding="utf-8")
    (DOCS / "index.html").write_text(
        '<!DOCTYPE html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=privacidade/">'
        '<link rel="canonical" href="privacidade/"><title>Documentos | ArestAgência</title>', encoding="utf-8")
    print("ok aviso.js")


if __name__ == "__main__":
    main()
