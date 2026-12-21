#!/usr/bin/env python3
"""Gera o painel administrativo (hub.arestagencia.com.br).

Lê paineis/*.json (nomes, tipos e contagens) e docs/m/_qualidade.json (miniaturas boas para o mosaico)
e escreve o HTML a partir de admin_template.html.

A raiz (<raiz>/index.html) mostra os cards das áreas; cada área é uma subpágina: /operacao/, /financeiro/,
/administrativo/, /projetos/. Fonte dos cards: August Bold (assets/august-bold.woff2 → <raiz>/fonts/).
Quem vê o quê é decidido pela função "acesso" do Supabase arestagencia-gestao (tabela acessos); nada sensível vai no HTML.

Uso:
    python3 gerar_admin.py                  # escreve no repositório hub (../hub) → hub.arestagencia.com.br
    (a antiga prévia em entregas/docs/admin/ virou redirecionamento para o hub)
"""
import argparse, glob, json, os, random, shutil

RAIZ = os.path.dirname(os.path.abspath(__file__))
SITE = "https://entregas.arestagencia.com.br"
ACESSO = "https://oevzlxtyjdqrlvhuysgf.supabase.co/functions/v1/acesso"
CAPA = "a7408585_1"  # foto da equipe usada como capa do Hub (assets/equipe/, copiada para <raiz>/fotos/equipe/)
TAR = "https://oevzlxtyjdqrlvhuysgf.supabase.co/functions/v1/tarefas"
FIN = "https://oevzlxtyjdqrlvhuysgf.supabase.co/functions/v1/financeiro"
AREAS = ["inicio", "tarefas", "financeiro", "administrativo", "projetos"]  # inicio = raiz; /operacao/ é o HUB de entregas (gerar_hub.py)


def ler(p):
    with open(os.path.join(RAIZ, p), encoding="utf-8") as f:
        return json.load(f)


def itens_planos(cfg):
    for it in cfg.get("itens", []):
        yield it


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raiz", default=os.path.join(os.path.dirname(RAIZ), "hub"))
    ap.add_argument("--base", default="/")
    a = ap.parse_args()

    hub = ler("hub.json")
    qual = ler("docs/m/_qualidade.json") if os.path.exists(os.path.join(RAIZ, "docs/m/_qualidade.json")) else {}
    tem_mini = {os.path.splitext(f)[0] for f in os.listdir(os.path.join(RAIZ, "docs", "m")) if f.endswith(".jpg")}

    def boa(i):
        q = qual.get(i)
        return i in tem_mini and q and q.get("ok")

    paineis, mosaico, total = [], [], 0
    rnd = random.Random(7)
    for p in sorted(glob.glob(os.path.join(RAIZ, "paineis", "*.json"))):
        cfg = json.load(open(p, encoding="utf-8"))
        itens = list(itens_planos(cfg))
        total += len(itens)
        ids = [it.get("id") for it in itens if it.get("id") and it.get("tipo") != "carrossel"]
        verticais = [i for i in ids if boa(i) and next((it.get("fmt") for it in itens if it.get("id") == i), "v") != "h"]
        rosto = [i for i in verticais if qual[i].get("rosto")]
        resto = [i for i in verticais if not qual[i].get("rosto")]
        # mosaico: até 6 por painel, rostos primeiro (painéis grandes não dominam)
        escolha = (rosto[:4] + resto[:2])[:6] if rosto or resto else []
        mosaico += escolha
        paineis.append({
            "slug": cfg["slug"],
            "nome": cfg.get("marca") or cfg["slug"],
            "tipo": cfg.get("tipo_cliente", "recorrente"),
            "itens": len(itens),
            "capa": (rosto or resto or [None])[0],
        })
    rnd.shuffle(mosaico)
    paineis.sort(key=lambda x: (-x["itens"]))

    data = {
        "google": hub.get("google_client_id", ""),
        "chave": hub.get("chave_drive", ""),
        "entregas": SITE,
        "base": a.base,
        "acesso": ACESSO,
        "fin": FIN,
        "tar": TAR,
        "img": SITE,
        "paineis": paineis,
        "total": total,
        "mosaico": mosaico,
        "hub_capas": mosaico[:8],
    }
    with open(os.path.join(RAIZ, "assets", "logo-mark.b64"), encoding="utf-8") as f:
        logo = f.read().strip()
    with open(os.path.join(RAIZ, "admin_template.html"), encoding="utf-8") as f:
        html = f.read()
    html = (html.replace("{{LOGO}}", logo).replace("{{BASE}}", a.base).replace("{{CAPA}}", CAPA)
            .replace("{{DATA}}", json.dumps(data, ensure_ascii=False)))
    for area in AREAS:
        destino = os.path.join(a.raiz, "" if area == "inicio" else area, "index.html")
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "w", encoding="utf-8") as f:
            f.write(html.replace("{{AREA}}", area))
    # fotos da equipe (originais reduzidos em assets/equipe/): copiadas para o site
    eq = os.path.join(a.raiz, "fotos", "equipe"); os.makedirs(eq, exist_ok=True)
    for f in os.listdir(os.path.join(RAIZ, "assets", "equipe")):
        if f.endswith(".jpg"):
            shutil.copyfile(os.path.join(RAIZ, "assets", "equipe", f), os.path.join(eq, f))
    os.makedirs(os.path.join(a.raiz, "fonts"), exist_ok=True)
    shutil.copyfile(os.path.join(RAIZ, "assets", "august-bold.woff2"), os.path.join(a.raiz, "fonts", "august-bold.woff2"))
    print(f"{a.raiz}: início + 4 áreas, {len(paineis)} painéis, {total} conteúdos, {len(mosaico)} capas no mosaico")


if __name__ == "__main__":
    main()
