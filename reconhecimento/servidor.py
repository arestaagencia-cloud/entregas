"""Busca por selfie (Cloud Run, São Paulo). Não guarda nada: recebe a foto, calcula a assinatura,
pergunta ao Supabase quais vídeos do baile têm um rosto parecido e devolve só os números.
POST /buscar  {"evento": "tardezinha", "imagem": "<jpeg em base64>"}"""
import base64, json, os, re, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2, numpy as np
from rosto import Rosto

SUPA = "https://jlogxdjttufiiikiezfe.supabase.co"
CHAVE = "sb_publishable_ilWt8PPFiHuOBCmiCcsZ3A_CTmqyjmR"  # chave pública (a mesma das galerias)
ORIGENS = {"https://entregas.arestagencia.com.br", "https://bailes.arestagencia.com.br"}
LIM_FORTE, LIM_TALVEZ, JANELA = 0.40, 0.36, 0.25  # talvez: 0,30 -> 0,36 em 16/12/2026 (pedido da Aresta)
R = Rosto(threads=2)


def buscar(evento, emb):
    vet = "[" + ",".join(f"{x:.5f}" for x in emb) + "]"
    if evento == "*":  # hub público: todos os bailes
        fn, corpo = "buscar_rostos_todos", json.dumps({"p_emb": vet}).encode()
    else:
        fn, corpo = "buscar_rostos", json.dumps({"p_evento": evento, "p_emb": vet}).encode()
    req = urllib.request.Request(f"{SUPA}/rest/v1/rpc/{fn}", data=corpo, method="POST", headers={
        "apikey": CHAVE, "Authorization": f"Bearer {CHAVE}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


def classificar(res):
    if not res:
        return [], []
    melhor = res[0]["sim"]
    corte = max(LIM_FORTE, melhor - JANELA)
    seus = [x for x in res if x["sim"] >= corte]
    talvez = [x for x in res if LIM_TALVEZ <= x["sim"] < corte][:8]
    return seus, talvez


class H(BaseHTTPRequestHandler):
    def cors(self):
        o = self.headers.get("Origin", "")
        if o in ORIGENS or o.startswith("http://localhost"):
            self.send_header("Access-Control-Allow-Origin", o)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "content-type")

    def resp(self, cod, d):
        b = json.dumps(d).encode()
        self.send_response(cod); self.cors()
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_OPTIONS(self):
        self.send_response(204); self.cors(); self.end_headers()

    def do_GET(self):
        self.resp(200, {"ok": True})

    def do_POST(self):
        if self.path.rstrip("/") != "/buscar":
            return self.resp(404, {"erro": "não encontrado"})
        t0 = time.time()
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 12_000_000:
                return self.resp(413, {"erro": "Foto grande demais."})
            b = json.loads(self.rfile.read(n))
            evento = str(b.get("evento", ""))
            if evento != "*" and not re.fullmatch(r"[a-z0-9-]{2,60}", evento):
                return self.resp(400, {"erro": "Baile inválido."})
            raw = base64.b64decode(str(b.get("imagem", "")).split(",")[-1])
            img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
            del raw
            if img is None:
                return self.resp(400, {"erro": "Não consegui abrir a foto."})
            emb = R.selfie(img)
            del img  # a foto não é guardada em lugar nenhum
            if emb is None:
                return self.resp(200, {"rosto": False, "seus": [], "talvez": []})
            seus, talvez = classificar(buscar(evento, emb))
            return self.resp(200, {"rosto": True, "seus": seus, "talvez": talvez, "ms": int((time.time() - t0) * 1000)})
        except Exception as e:  # noqa: BLE001
            print("erro", repr(e), flush=True)
            return self.resp(500, {"erro": "Não foi possível buscar agora. Tente de novo."})

    def log_message(self, *a):  # sem log de acesso (não registra IP nem foto)
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", 8080))), H).serve_forever()
