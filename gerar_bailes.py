"""Gera as páginas dos bailes.

Uso: python3 gerar_bailes.py
- docs/bailes/index.html          ← bailes_publico_template.html (Hub PÚBLICO dos bailes: lista as galerias, campo de código)
  e a mesma página em <bailes>/index.html (repositório bailes = bailes.arestagencia.com.br; --site, padrão ../bailes-site)
- <hub>/operacao/bailes/index.html ← bailes_template.html  (Hub de Bailes INTERNO: métricas e códigos, login Google)
  mora no repositório hub (hub.arestagencia.com.br/operacao/bailes/); <hub> = --hub (padrão ../hub).
  docs/bailes/painel/ fica só como redirecionamento para lá.
- docs/bailes/telao/index.html    ← bailes_telao_template.html (telão do baile: vídeos locais em loop + oferta + QR do Me avise)
- docs/bailes/<pasta>/index.html   ← galeria_template.html (galeria pública de cada baile, uma por item de bailes.json)

Nenhuma página leva dados: tudo vem ao vivo do Supabase (projeto arestagencia-bailes).
Galeria nova: acrescente {"pasta", "evento" (slug no Supabase), "parceiro": {"nome","logo"} opcional} em bailes.json,
ponha o logo do cliente em docs/bailes/<pasta>/ e grave a url em eventos.url_galeria no Supabase.
"""
import html, json, sys
from pathlib import Path

RAIZ = Path(__file__).parent
DOCS = RAIZ / "docs" / "bailes"
logo = (RAIZ / "assets/logo-mark.b64").read_text().strip()

galerias = json.loads((RAIZ / "bailes.json").read_text())["galerias"]

SITE = "https://entregas.arestagencia.com.br"
HUB = Path(sys.argv[sys.argv.index("--hub") + 1]) if "--hub" in sys.argv else RAIZ.parent / "hub"
logos = {g["evento"]: f'{SITE}/bailes/{g["pasta"]}/{g["parceiro"]["logo"]}' for g in galerias if (g.get("parceiro") or {}).get("logo")}
hub = (RAIZ / "bailes_template.html").read_text().replace("{{LOGO}}", logo).replace(
    "{{LOGOS}}", json.dumps(logos, ensure_ascii=False).replace("</", "<\\/"))
import topo_hub
hub = topo_hub.aplicar(hub, "bailes")
if HUB.is_dir():
    (HUB / "operacao" / "bailes").mkdir(parents=True, exist_ok=True)
    (HUB / "operacao" / "bailes" / "index.html").write_text(hub)
    print(HUB / "operacao" / "bailes" / "index.html", "(repositório hub)")
else:
    print(f"AVISO: repositório hub não encontrado em {HUB}; painel interno dos bailes não foi gerado (use --hub <pasta>)")

mapa = {g["evento"]: {"pasta": g["pasta"], "nome": (g.get("parceiro") or {}).get("nome"),
                      "logo": f'/bailes/{g["pasta"]}/{g["parceiro"]["logo"]}' if (g.get("parceiro") or {}).get("logo") else None}
        for g in galerias}
publico = (RAIZ / "bailes_publico_template.html").read_text().replace(
    "{{GALERIAS}}", json.dumps(mapa, ensure_ascii=False).replace("</", "<\\/"))
(DOCS / "index.html").write_text(publico)
print(DOCS / "index.html")

# bailes.arestagencia.com.br: a mesma página pública, no repositório "bailes" (padrão ../bailes; --site <pasta>).
# O <base> faz logos, galerias e imagens continuarem vindo de entregas.arestagencia.com.br/bailes/.
SITE_BAILES = Path(sys.argv[sys.argv.index("--site") + 1]) if "--site" in sys.argv else RAIZ.parent / "bailes-site"
if SITE_BAILES.is_dir():
    (SITE_BAILES / "index.html").write_text(publico.replace("<head>", f'<head>\n<base href="{SITE}/bailes/">', 1))
    (SITE_BAILES / "CNAME").write_text("bailes.arestagencia.com.br\n")
    print(SITE_BAILES / "index.html", "(bailes.arestagencia.com.br)")

telao = (RAIZ / "bailes_telao_template.html").read_text().replace(
    "{{GALERIAS}}", json.dumps(mapa, ensure_ascii=False).replace("</", "<\\/"))
(DOCS / "telao").mkdir(parents=True, exist_ok=True)
(DOCS / "telao" / "index.html").write_text(telao)
print(DOCS / "telao" / "index.html")

modelo = (RAIZ / "galeria_template.html").read_text()
for g in galerias:
    p = g.get("parceiro") or {}
    parceiro = ""
    if p.get("logo"):
        parceiro = (f'<span class="x" aria-hidden="true">×</span>'
                    f'<img class="parceiro" src="{html.escape(p["logo"])}" alt="{html.escape(p.get("nome", ""))}">')
    destino = DOCS / g["pasta"] / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(modelo.replace("{{EVENTO}}", g["evento"]).replace("{{PARCEIRO}}", parceiro).replace("{{MODO}}", "galeria"))
    print(destino, "→ evento", g["evento"])
    # página só do "Me avise" (QR do telão para vídeos ainda em edição)
    avise = DOCS / g["pasta"] / "avise" / "index.html"
    avise.parent.mkdir(parents=True, exist_ok=True)
    parc_avise = parceiro.replace('src="', 'src="../') if p.get("logo") and "://" not in p["logo"] and not p["logo"].startswith("/") else parceiro
    avise.write_text(modelo.replace("{{EVENTO}}", g["evento"]).replace("{{PARCEIRO}}", parc_avise).replace("{{MODO}}", "avise"))
    print(avise)
