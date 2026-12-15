"""Monta o banco de rostos de um baile: lê os Finais no Drive (pasta pública), tira um quadro a cada 1,5 s,
acha os rostos, descarta os de baixa qualidade e grava as assinaturas no Supabase (função rostos-gravar).
Uso (no GitHub Actions): ID_TOKEN=<token Google> python indexar.py <slug-do-baile>"""
import json, os, re, subprocess, sys, tempfile, time, urllib.request
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from atualizar_painel import listar_publico  # noqa: E402
from rosto import Rosto  # noqa: E402

SUPA = "https://jlogxdjttufiiikiezfe.supabase.co"
CHAVE = "sb_publishable_ilWt8PPFiHuOBCmiCcsZ3A_CTmqyjmR"
PASSO, MARGEM, MIN_LADO = 1.5, 2.5, 36


def rest(caminho):
    req = urllib.request.Request(f"{SUPA}/rest/v1/{caminho}", headers={"apikey": CHAVE, "Authorization": f"Bearer {CHAVE}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def baixar(fid, dest):
    """Baixa o Final. Se o Google devolver uma página (limite de downloads etc.), registra o aviso e espera mais a cada tentativa."""
    url = f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"
    for i, espera in enumerate([0, 20, 60]):
        time.sleep(espera)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 ArestAgencia-rostos"})
            with urllib.request.urlopen(req, timeout=300) as r, open(dest, "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
            if os.path.getsize(dest) > 200_000:
                return True
            txt = open(dest, "rb").read(4000).decode("utf-8", "replace")
            t = re.search(r"<title>(.*?)</title>", txt, re.S)
            corpo = re.sub(r"<[^>]+>", " ", txt)
            aviso = re.search(r"(Too many users[^.]*\.|quota[^.]*\.|exceeded[^.]*\.|Muitos usuários[^.]*\.)", corpo, re.I)
            print(f"  tentativa {i + 1}: o Drive devolveu uma página ({os.path.getsize(dest)} bytes): "
                  f"{(t.group(1).strip() if t else '')[:80]} | {(aviso.group(1) if aviso else corpo.strip()[:160])}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  tentativa {i + 1} falhou: {e}", flush=True)
    return False


def quadros(arq):
    info = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=width,height:format=duration", "-of", "json", arq])
    d = json.loads(info)
    w, h = d["streams"][0]["width"], d["streams"][0]["height"]
    dur = float(d["format"]["duration"])
    W, H = (720, 1280) if h >= w else (1280, 720)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(MARGEM), "-t", str(max(1, dur - 2 * MARGEM)), "-i", arq,
                          "-vf", f"fps=1/{PASSO},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         stdout=subprocess.PIPE)
    while True:
        buf = p.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            break
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    p.stdout.close()
    p.wait()


def gravar(evento, itens, substituir, processados=None):
    d = {"evento": evento, "substituir": substituir, "itens": itens}
    if processados is not None:
        d["processados"] = processados
    corpo = json.dumps(d).encode()
    req = urllib.request.Request(f"{SUPA}/functions/v1/rostos-gravar", data=corpo, method="POST", headers={
        "Authorization": f"Bearer {os.environ['ID_TOKEN']}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def precisam():
    """Bailes cujo banco está desatualizado (vídeos novos ou tirados), parados há pelo menos 1 h."""
    req = urllib.request.Request(f"{SUPA}/rest/v1/rpc/rostos_situacao", data=b"{}", method="POST",
                                 headers={"apikey": CHAVE, "Authorization": f"Bearer {CHAVE}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        sit = json.loads(r.read())
    agora = time.time()
    out = []
    for s in sit:
        print(f"{s['evento']}: {s['videos_no_banco']}/{s['videos_ativos']} vídeos no banco", flush=True)
        ult = s.get("ultimo_video")
        parado = not ult or agora - time.mktime(time.strptime(ult[:19], "%Y-%m-%dT%H:%M:%S")) + time.timezone > 3600
        if s["videos_ativos"] and s["videos_no_banco"] != s["videos_ativos"] and parado:
            out.append(s["evento"])
    return out


def main(evento):
    ev = rest(f"eventos?slug=eq.{evento}&select=id,drive_finais")
    if not ev or not ev[0].get("drive_finais"):
        sys.exit(f"Baile {evento} sem pasta de Finais cadastrada")
    ativos = {int(v["codigo"]): v["codigo"] for v in rest(f"videos?evento_id=eq.{ev[0]['id']}&ativo=eq.true&select=codigo")
              if str(v["codigo"]).isdigit()}
    arqs = {}
    for f in listar_publico(ev[0]["drive_finais"]):
        m = re.search(r"(\d+)\s*\.(mp4|mov|m4v)$", f["nome"], re.I)
        if not f["pasta"] and f["nome"].upper().startswith("F") and m and int(m.group(1)) in ativos:
            arqs[ativos[int(m.group(1))]] = f["id"]
    print(f"{evento}: {len(arqs)} vídeos à venda com Final no Drive", flush=True)
    r = Rosto()
    E, C, ok, seguidas = [], [], [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for cod in sorted(arqs, key=int):
            t0 = time.time()
            dest = os.path.join(tmp, "v.mp4")
            if not baixar(arqs[cod], dest):
                print(f"  {cod}: não consegui baixar, pulando", flush=True)
                seguidas += 1
                if seguidas >= 3:
                    # o Drive está recusando este robô (limite de downloads): para já e tenta na próxima rodada
                    print(f"ATENÇÃO: o Drive recusou 3 downloads seguidos; o banco de {evento} NÃO foi alterado.", flush=True)
                    return
                continue
            seguidas = 0
            ok.append(cod)
            time.sleep(2)
            crops = []
            for img in quadros(dest):
                crops += [r.alinhar(img, f) for f in r.detectar(img) if f[2] >= MIN_LADO]
            os.remove(dest)
            v = r.vetores(crops)
            E.append(v); C += [cod] * len(v)
            print(f"  {cod}: {len(v)} rostos ({time.time() - t0:.0f} s)", flush=True)
    falhas = len(arqs) - len(ok)
    if falhas > max(1, 0.10 * len(arqs)):
        # não troca o banco que já existe por um incompleto
        print(f"ATENÇÃO: {falhas} de {len(arqs)} vídeos não baixaram; o banco de {evento} NÃO foi alterado.", flush=True)
        return
    if not C:
        json.dump({"processados": sorted(ok, key=int), "itens": []}, open(f"rostos-{evento}.json", "w"))
        print("Nenhum rosto encontrado", flush=True)
        return
    E = np.concatenate(E); C = np.array(C)
    # rostos "coringa" (perfil, cabelo na frente, desfocados) batem FRACO (0,30 a 0,45) com muitos vídeos: saem do banco.
    # Quem dança várias músicas bate FORTE com os próprios vídeos e fica (a regra antiga descartava essas pessoas).
    S = E @ E.T
    vids = sorted(set(C.tolist()), key=int)
    melhor = np.stack([np.where(C == v, -1.0, S[:, C == v].max(axis=1)) for v in vids], axis=1)
    fracos = ((melhor >= 0.30) & (melhor < 0.45)).sum(axis=1)
    lim = max(8, round(0.18 * len(arqs)))
    coringa = fracos >= lim
    E, C = E[~coringa], C[~coringa]
    print(f"rostos: {len(C)} mantidos, {int(coringa.sum())} descartados (limite {lim} vídeos)", flush=True)
    itens = [{"codigo": str(c), "e": [round(float(x), 5) for x in e]} for c, e in zip(C, E)]
    json.dump({"processados": sorted(ok, key=int), "itens": itens}, open(f"rostos-{evento}.json", "w"))
    sem = sorted(set(arqs) - set(C.tolist()), key=int)
    print("vídeos sem nenhum rosto aproveitável:", sem or "nenhum")


def enviar(evento):
    d = json.load(open(f"rostos-{evento}.json"))
    itens = d["itens"]
    print(gravar(evento, itens[:250], True, d["processados"]), flush=True)
    for i in range(250, len(itens), 250):
        print(gravar(evento, itens[i:i + 250], False), flush=True)
    os.remove(f"rostos-{evento}.json")


if __name__ == "__main__":
    import glob
    if sys.argv[1] == "--auto":  # monta o banco de todos os bailes desatualizados
        for ev in precisam():
            try:
                main(ev)
            except SystemExit as e:
                print("pulando", ev, e, flush=True)
    elif sys.argv[1] == "--gravar-tudo":
        for f in sorted(glob.glob("rostos-*.json")):
            enviar(f[len("rostos-"):-len(".json")])
    elif "--gravar" in sys.argv:
        enviar(sys.argv[1])
    else:
        main(sys.argv[1])
