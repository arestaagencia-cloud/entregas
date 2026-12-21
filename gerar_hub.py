"""Gera o painel interno com todos os dashboards de clientes.

Uso: python3 gerar_hub.py
Lê paineis/*.json e escreve docs/<caminho>/index.html (caminho em hub.json; vazio = raiz do site).
Roda sozinho no robô depois de atualizar os dashboards.

Os dados vão criptografados (AES-GCM, chave derivada da senha com PBKDF2-SHA256): sem a senha, nem o
código da página mostra quem são os clientes. Senha na variável de ambiente HUB_SENHA (segredo no GitHub).
Sem senha, o painel não é gerado (para nunca publicar a lista aberta por engano).
"""
import base64, io, json, os, re, secrets, time, urllib.error, urllib.request
from urllib.parse import quote
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).parent


def capa_unica(cfg):
    """Freelancers: uma imagem só no card (a mesma capa do painel)."""
    if cfg.get("tipo_cliente") != "freelancer":
        return None
    import gerar_painel
    return gerar_painel.montar(json.loads(json.dumps(cfg))).get("capa")


def grupos(cfg):
    """Subcategorias do painel, com link que já abre filtrado: marcas, tipos de Sarau, regiões, tópicos, corretores."""
    import gerar_painel
    d = gerar_painel.montar(json.loads(json.dumps(cfg)))
    it = d["itens"]
    conta = lambda f: sum(1 for x in it if f(x))
    lk = lambda **kw: "#" + "&".join(f"{k}={quote(v)}" for k, v in kw.items())
    out = []
    if len(d["clientes"]) > 1:
        rot = {"edicao": d.get("rotulo_clientes", "Tipo"), "categoria": d.get("rotulo_clientes", "Categoria")}.get(d.get("modo"), "Marcas")
        if d.get("regioes"):
            out.append({"rotulo": "Região", "itens": [{"nome": r["nome"], "total": conta(lambda x, r=r: x.get("reg") == r["nome"]),
                                                       "link": lk(regiao=r["nome"])} for r in d["regioes"]]})
            out.append({"rotulo": rot, "itens": [{"nome": e, "total": conta(lambda x, e=e: x["cliente"] == e),
                                                  "link": lk(regiao=r["nome"], cliente=e)}
                                                 for r in d["regioes"] for e in r["emps"]]})
        else:
            out.append({"rotulo": rot, "itens": [{"nome": c, "total": conta(lambda x, c=c: x["cliente"] == c),
                                                  "link": lk(cliente=c)} for c in d["clientes"]]})
    if d.get("corretores"):
        out.append({"rotulo": d.get("rotulo_corretores", "Corretor"),
                    "itens": [{"nome": c, "total": conta(lambda x, c=c: c in x.get("cor", [])), "link": lk(corretor=c)}
                              for c in d["corretores"]]})
    if cfg.get("hub_grupos"):  # quais grupos aparecem no card do hub (ex.: só "Empreendimento")
        out = [g for g in out if g["rotulo"] in cfg["hub_grupos"]]
    for g in out:
        g["itens"] = [i for i in g["itens"] if i["total"]]
    return [g for g in out if g["itens"]]


def resumo(cfg):
    itens = cfg.get("itens", [])
    if not itens:
        return None
    meses = sorted({i["mes"] for i in itens})
    # capas: conteúdos mais recentes, vídeos primeiro
    rec = sorted(itens, key=lambda i: (i["mes"], i["tipo"] == "video"), reverse=True)
    capas = []
    for i in rec:
        cid = i["slides"][0]["id"] if i["tipo"] == "carrossel" else i["id"]
        if cid not in capas:
            capas.append(cid)
        if len(capas) == 36:  # candidatas: as boas vão para o card (8) e para o mosaico da abertura
            break
    conta = lambda t: sum(1 for i in itens if i["tipo"] == t)
    marcas = [{"nome": c, "total": sum(1 for i in itens if i["cliente"] == c)} for c in cfg["clientes"]]
    nome = cfg.get("nome_hub") or (cfg["marca"] if len(cfg["clientes"]) > 1 else cfg["clientes"][0])
    cu = capa_unica(cfg)
    hz = next((i for i in rec if i.get("fmt") == "h" and i["tipo"] != "carrossel"), None)  # capa do card: horizontal
    return {
        "sigla": sigla(nome), "img": cu or (hz["id"] if hz else (capas[0] if capas else None)), "raiz": cfg.get("drive_raiz"),
        "pastas": cfg.get("pastas") or {"clientes": [{"nome": cfg["clientes"][0], "id": cfg.get("drive_raiz")}], "meses": []},
        "nome": cfg.get("nome_hub") or (cfg["marca"] if len(cfg["clientes"]) > 1 else cfg["clientes"][0]),
        "url": f"{SITE}/{cfg['slug']}/", "total": len(itens), "videos": conta("video"), "fotos": conta("foto"),
        "carrosseis": conta("carrossel"), "primeiro": meses[0], "ultimo": meses[-1], "meses": len(meses),
        "capas": capas[:8], "mosaico": capas, "marcas": [m for m in marcas if m["total"]], "grupos": grupos(cfg),
        "capa": capa_unica(cfg), "nomes": nomes_upload(cfg),
        "tipo": "freelancer" if cfg.get("tipo_cliente") == "freelancer" else "recorrente",
    }


def nomes_upload(cfg):
    """Opções do upload para montar o nome do arquivo: 'F. Tópico - Título - Pessoa - V.1'."""
    out = {}
    cat = cfg.get("categorias")
    if cat and cat.get("lista"):
        ops = [{"r": c, "v": c} for c in cat["lista"]]
        ops += [{"r": f"{r} · Geral", "v": r} for r in cat.get("regioes", {})]  # "F. Sudoeste - ..." = geral da região
        ops.append({"r": "Geral", "v": "Geral"})
        out["cat"] = {"rotulo": cat.get("rotulo", "Tópico"), "ops": ops}
    pes = cfg.get("corretores")
    if pes and pes.get("lista"):
        out["pes"] = {"rotulo": pes.get("rotulo", "Pessoa"), "lista": pes["lista"]}
    return out


def sigla(nome):
    """'Clínica Faber' -> 'CF', 'Raul & Paola' -> 'R&P', 'Universa' -> 'U'."""
    if nome.lower().startswith("universidade tuiuti"):
        return "UTP"
    ps = [p for p in nome.replace("&", " & ").split() if p == "&" or (len(p) > 2 and p.lower() not in ("das", "dos", "ao"))]
    if len(ps) == 1:  # uma palavra só: as 3 primeiras letras ("Universa" -> "UNI")
        return ps[0][:3].upper()
    return "".join("&" if p == "&" else p[0].upper() for p in ps)[:3] or nome[:2].upper()


def videos_bailes():
    """Vídeos entregues no Hub de Bailes (Supabase, chave pública: a mesma que as galerias usam).
    Sem rede ou sem acesso, volta vazio e o HUB segue só com os painéis."""
    import re
    try:
        t = (RAIZ / "bailes_template.html").read_text()
        url = re.search(r'SUPA = \{ url: "([^"]+)", chave: "([^"]+)"', t)
        base, chave = url.group(1), url.group(2)
        def get(caminho):
            req = urllib.request.Request(f"{base}/rest/v1/{caminho}", headers={"apikey": chave, "Authorization": f"Bearer {chave}"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        vids = get("videos?select=id,evento_id,criado_em,ativo")
        return [v for v in vids if v.get("ativo") is not False]
    except Exception as e:  # noqa: BLE001
        print(f"Bailes: não consegui ler os vídeos ({e}); seguem fora das métricas.")
        return []


def nome_conteudo(i):
    """Nome legível do conteúdo: título, ou o nome do arquivo sem extensão e sem o "F. " da frente."""
    n = (i.get("titulo") or i.get("nome") or "").strip()
    n = re.sub(r"\.(mov|mp4|m4v|avi|mkv|jpe?g|png|heic|webp|tiff?|gif)$", "", n, flags=re.I)
    return re.sub(r"^F\.\s*", "", n)


def metricas(cfgs, paineis, extras=None):
    """Números da casa para a área de Métricas e o calendário de uploads."""
    hoje = datetime.now(timezone(timedelta(hours=-3)))
    tudo = [(c, i) for c, p in zip(cfgs, paineis) for i in c.get("itens", [])]
    conta = lambda t: sum(1 for _, i in tudo if i["tipo"] == t)
    ult = []
    a, m = hoje.year, hoje.month
    for _ in range(12):
        ult.insert(0, f"{a}-{m:02d}")
        a, m = (a, m - 1) if m > 1 else (a - 1, 12)
    por_mes = [{"ym": ym, "n": sum(1 for _, i in tudo if i["mes"] == ym)} for ym in ult]
    por_cli = sorted([{"nome": p["nome"], "n": p["total"], "tipo": p["tipo"]} for p in paineis], key=lambda x: -x["n"])
    ups = {}
    for c, p in zip(cfgs, paineis):
        for i in c.get("itens", []):
            if not i.get("up"):
                continue
            u = ups.setdefault((i["up"], p["nome"], i["cliente"]), {"d": i["up"], "p": p["nome"], "c": i["cliente"],
                                                                   "url": p["url"], "video": 0, "foto": 0, "carrossel": 0, "t": []})
            u[i["tipo"]] += 1
            u["t"].append([nome_conteudo(i), i["id"], i["tipo"][0]])  # nome que aparece ao clicar no dia
    nb = 0
    bailes = next((e for e in (extras or []) if "bailes" in e.get("url", "")), None)
    if bailes:  # vídeos entregues nos bailes entram na contagem geral e no calendário (dia em que foram publicados)
        vb = videos_bailes()
        nb = len(vb)
        for v in vb:
            if not v.get("criado_em"):
                continue
            d = datetime.fromisoformat(v["criado_em"].replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=-3))).strftime("%Y-%m-%d")
            u = ups.setdefault((d, bailes["nome"], bailes["nome"]), {"d": d, "p": bailes["nome"], "c": bailes["nome"],
                                                                    "url": bailes["url"], "video": 0, "foto": 0, "carrossel": 0})
            u["video"] += 1
            ym = d[:7]
            for pm in por_mes:
                if pm["ym"] == ym:
                    pm["n"] += 1
        if nb:
            print(f"Bailes: {nb} vídeos entram nas métricas do HUB.")
    return {"total": len(tudo) + nb, "videos": conta("video") + nb, "fotos": conta("foto"), "carrosseis": conta("carrossel"),
            "paineis": len(paineis) + (1 if nb else 0), "bailes": nb, "meses": por_mes, "clientes": por_cli,
            "uploads": sorted(ups.values(), key=lambda u: u["d"], reverse=True)}


ITER = 210000


def cifrar(dados, senha):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes
    sal, iv = secrets.token_bytes(16), secrets.token_bytes(12)
    chave = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=sal, iterations=ITER).derive(senha.encode())
    ct = AESGCM(chave).encrypt(iv, json.dumps(dados, ensure_ascii=False).encode(), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"sal": b(sal), "iv": b(iv), "it": ITER, "ct": b(ct)}


MINI = RAIZ / "docs" / "m"   # miniaturas do HUB servidas pelo próprio site (o Drive bloqueia muitas de uma vez)
LARG = {"m": 360, "c": 640}  # m: mosaicos e grade dos painéis; c: capa de card de freelancer


def _thumb_drive(fid, w):
    for tent in range(3):
        try:
            req = urllib.request.Request(f"https://drive.google.com/thumbnail?id={fid}&sz=w{w}", headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=40) as r:
                d, t = r.read(), r.headers.get_content_type()
            return d if t.startswith("image/") and len(d) > 800 else None
        except urllib.error.HTTPError as e:
            if e.code != 429:
                return None
            time.sleep(5 * (tent + 1))
        except Exception:  # noqa: BLE001
            return None
    return None


def miniaturas(paineis, extras=(), limite=1200):
    """Garante docs/m/<id>.jpg (240px, mosaicos) e docs/m/c/<id>.jpg (640px, capa do card de freelancer).
    Usa a capa já baixada em docs/capas quando existe; senão baixa do Drive, devagar. Apaga as que não são mais usadas."""
    try:
        from PIL import Image
    except ImportError:
        print("Pillow ausente: miniaturas do HUB não geradas (o HUB usa o Drive direto).")
        return set()
    quer = {}
    for p in paineis:
        for fid in p.get("mosaico") or p.get("capas") or []:
            quer[("m", fid)] = 1
        if p.get("img") and "/" not in p["img"]:
            quer[("c", p["img"])] = 1
    for fid in extras:  # todos os conteúdos dos painéis (grade e mosaico de cada painel)
        quer[("m", fid)] = 1
    feitos, novos = set(), 0
    for (tam, fid) in quer:
        dest = MINI / (f"c/{fid}.jpg" if tam == "c" else f"{fid}.jpg")
        if dest.exists():
            try:  # miniatura antiga, menor que o tamanho atual: refaz
                with Image.open(dest) as velho_im:
                    pequena = velho_im.width < LARG[tam] * 0.8 and velho_im.height < LARG[tam] * 1.7
            except Exception:  # noqa: BLE001
                pequena = True
            if not pequena or (novos >= limite and not (RAIZ / "docs" / "capas" / f"{fid}.jpg").exists()):
                feitos.add((tam, fid)); continue
        local = RAIZ / "docs" / "capas" / f"{fid}.jpg"
        dado = local.read_bytes() if local.exists() else None
        if dado is None and novos >= limite:
            continue
        if dado is None:
            dado = _thumb_drive(fid, LARG[tam]); novos += 1; time.sleep(0.3)
        if not dado:
            continue
        try:
            im = Image.open(io.BytesIO(dado)).convert("RGB")
            w = LARG[tam]
            if im.width > w:
                im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
            dest.parent.mkdir(parents=True, exist_ok=True)
            im.save(dest, "JPEG", quality=72, optimize=True, progressive=True)
            feitos.add((tam, fid))
        except Exception:  # noqa: BLE001
            pass
    usados = {MINI / (f"c/{f}.jpg" if t == "c" else f"{f}.jpg") for (t, f) in quer}
    for velho in MINI.rglob("*.jpg") if MINI.exists() else []:
        if velho not in usados:
            velho.unlink()
    print(f"Miniaturas do HUB: {len(feitos)} de {len(quer)} prontas ({novos} baixadas do Drive agora).")
    return feitos


def qualidade(ids):
    """Avalia cada miniatura (cache em docs/m/_qualidade.json): ok = não é quase lisa, preta ou branca;
    rosto = tem rosto de frente (OpenCV, se instalado)."""
    arq = MINI / "_qualidade.json"
    cache = json.loads(arq.read_text()) if arq.exists() else {}
    try:
        from PIL import Image, ImageStat
    except ImportError:
        return cache
    try:
        import cv2
        det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        if det.empty():
            det = None
    except Exception:  # noqa: BLE001
        cv2 = det = None
    for fid in ids:
        f = MINI / f"{fid}.jpg"
        if not f.exists() or (fid in cache and cache[fid].get("v") == 2 and (cache[fid].get("rosto") is not None or det is None)):
            continue
        g = Image.open(f).convert("L")
        st = ImageStat.Stat(g.resize((64, 64)))
        media, desvio = st.mean[0], st.stddev[0]
        hist = g.histogram(); tot = sum(hist)
        pretos, brancos = sum(hist[:22]) / tot, sum(hist[226:]) / tot  # pixels quase pretos / quase brancos
        ok = desvio >= 20 and 24 <= media <= 205 and brancos < 0.45 and pretos < 0.85
        rosto = None
        if det is not None:
            img = cv2.imread(str(f), cv2.IMREAD_GRAYSCALE)
            rosto = int(len(det.detectMultiScale(img, 1.1, 5, minSize=(24, 24))) > 0) if img is not None else 0
        cache[fid] = {"ok": ok, "rosto": rosto, "v": 2}
    cache = {k: v for k, v in cache.items() if k in set(ids)}
    MINI.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(cache, sort_keys=True))
    ruins = sum(1 for v in cache.values() if not v["ok"]); rostos = sum(1 for v in cache.values() if v.get("rosto"))
    print(f"Qualidade das miniaturas: {ruins} evitadas (lisas/pretas/brancas), {rostos} com rosto.")
    return cache


SITE = "https://entregas.arestagencia.com.br"          # entregas dos clientes (painéis, miniaturas, capas)
DADOS_URL = SITE + "/hub-dados.json"                    # dados do HUB, cifrados, publicados pelo robô


def pagina(destino):
    """Página do HUB (hub.arestagencia.com.br/operacao/). Não leva dados: busca DADOS_URL e decifra com a chave.
    Só precisa ser regerada quando hub_template.html muda: python3 gerar_hub.py --pagina ../hub"""
    hub = json.loads((RAIZ / "hub.json").read_text())
    html = (RAIZ / "hub_template.html").read_text()
    logo = (RAIZ / "assets/logo-mark.b64").read_text().strip()
    html = (html.replace("{{LOGO}}", logo).replace("{{DADOS}}", DADOS_URL).replace("{{SITE}}", SITE)
                .replace("/*__PUB__*/null", json.dumps({"google": hub.get("google_client_id"), "chave": hub.get("chave_drive")})))
    destino = Path(destino) / "operacao" / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    import topo_hub
    html = topo_hub.aplicar(html, "operacao")
    destino.write_text(html)
    print(f"{destino}: página do HUB (dados em {DADOS_URL})")


def main():
    import sys
    if "--pagina" in sys.argv:
        return pagina(sys.argv[sys.argv.index("--pagina") + 1])
    senha = os.environ.get("HUB_SENHA", "").strip()
    if not senha:
        print("HUB_SENHA não definida: painel interno não foi gerado.")
        return
    hub = json.loads((RAIZ / "hub.json").read_text())
    cfgs, paineis = [], []
    for p in sorted((RAIZ / "paineis").glob("*.json")):
        c = json.loads(p.read_text())
        if (r := resumo(c)):
            cfgs.append(c)
            paineis.append(r)
    import gerar_painel
    extras = []
    for c in cfgs:  # capa de cada conteúdo, como o painel mostra (carrossel = 1º slide)
        for it in gerar_painel.montar(json.loads(json.dumps(c)))["itens"]:
            extras.append(it.get("capa") or it["id"])
    prontas = miniaturas(paineis, extras, limite=int(os.environ.get("MINI_LIMITE", "600")))
    q = qualidade([f for p in paineis for f in (p.get("mosaico") or [])])
    boa = lambda f: q.get(f, {}).get("ok", True)
    for p in paineis:  # o HUB sabe quais miniaturas já existem no site; evita as lisas e põe rostos primeiro
        cand = p.get("mosaico") or []
        boas = [f for f in cand if boa(f)]
        p["capas"] = (boas + [f for f in cand if not boa(f)])[:8]
        mini = [f for f in boas if ("m", f) in prontas]
        p["mini"] = sorted(mini, key=lambda f: -(q.get(f, {}).get("rosto") or 0))
        p["mosaico"] = boas
        p["imgLocal"] = bool(p.get("img") and ("c", p["img"]) in prontas)
    dados = {"paineis": paineis, "metricas": metricas(cfgs, paineis, hub.get("extras")),
             "gh": {"repo": "arestaagencia-cloud/entregas", "workflow": "atualizar-paineis.yml",
                    "token": os.environ.get("HUB_GH_TOKEN", "").strip() or None},
             "extras": hub.get("extras", []),  # painéis especiais sem Drive (ex.: Hub de Bailes)
             "google": hub.get("google_client_id"), "indefinido": hub.get("pasta_indefinido"), "tipos": hub.get("pastas_tipo"),
             "gerado": datetime.now(timezone(timedelta(hours=-3))).isoformat(timespec="minutes")}
    agora = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y às %H:%M")
    # só os dados (cifrados) ficam em entregas; a página mora em hub.arestagencia.com.br/operacao/
    destino = RAIZ / "docs" / "hub-dados.json"
    destino.write_text(json.dumps({"cifra": cifrar(dados, senha), "atualizado": agora}, separators=(",", ":")))
    print(f"{destino} — {len(paineis)} painéis: " + ", ".join(f"{p['nome']} ({p['total']})" for p in paineis))


if __name__ == "__main__":
    main()
