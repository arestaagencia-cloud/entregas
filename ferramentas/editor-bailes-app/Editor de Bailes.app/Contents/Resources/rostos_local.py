"""Busca por selfie no iPad (Editor Dançante, 16/12/2026).

Roda com o Python próprio do reconhecimento (Application Support/Editor de Bailes/Reconhecimento/venv: numpy + OpenCV),
separado do editor (que usa só a biblioteca padrão). Dois modos, os dois param sozinhos quando o editor fecha:

  indexar  --brutos <1. Brutos> --banco <pasta do banco>   analisa cada bruto que chega (1 quadro a cada 1,5 s)
  buscar   --banco <pasta do banco>                        recebe {"img": caminho} por linha e responde por linha

Mesmo método da busca do site (YuNet + AuraFace v1, rostos com 36 px ou mais, filtro de "coringas"), só que tudo no
Mac e com os brutos, sem internet. O banco são números (512 por rosto), nunca fotos, e o editor o apaga 15 dias depois.
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time
import unicodedata

import cv2
import numpy as np

REF = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
                [41.5493, 92.3655], [70.7299, 92.2041]], np.float32)
PASSO, MIN_LADO = 1.5, 36
EXT = (".mp4", ".mov", ".m4v")
LIM_FORTE, LIM_TALVEZ, JANELA, MAX_TALVEZ = 0.40, 0.36, 0.25, 8   # iguais aos da busca do site


def nfc(s):
    return unicodedata.normalize("NFC", s)


def morrer_com_o_editor():
    """O editor abre este processo com stdin ligado a ele: quando o editor fecha, o stdin acaba e saímos."""
    def vigiar():
        try:
            while sys.stdin.buffer.read(1024):
                pass
        finally:
            os._exit(0)
    threading.Thread(target=vigiar, daemon=True).start()


class Rosto:
    def __init__(self, modelos, threads=0):
        if threads:
            cv2.setNumThreads(threads)
        self.det = cv2.FaceDetectorYN.create(os.path.join(modelos, "yunet.onnx"), "", (320, 320), 0.6, 0.3, 5000)
        self.net = cv2.dnn.readNetFromONNX(os.path.join(modelos, "glintr100.onnx"))

    def detectar(self, img):
        self.det.setInputSize((img.shape[1], img.shape[0]))
        _, fs = self.det.detect(img)
        return [] if fs is None else list(fs)

    @staticmethod
    def alinhar(img, f):
        m, _ = cv2.estimateAffinePartial2D(f[4:14].reshape(5, 2).astype(np.float32), REF, method=cv2.LMEDS)
        return cv2.warpAffine(img, m, (112, 112), borderValue=0)

    def vetores(self, crops):
        out = []
        for i in range(0, len(crops), 16):
            blob = cv2.dnn.blobFromImages(crops[i:i + 16], 1 / 127.5, (112, 112), (127.5, 127.5, 127.5), swapRB=True)
            self.net.setInput(blob)
            e = self.net.forward()
            out.append(e / np.linalg.norm(e, axis=1, keepdims=True))
        return np.concatenate(out).astype(np.float32) if out else np.zeros((0, 512), np.float32)

    def selfie(self, img):
        """Maior rosto da foto (reduzida a 640 px: o YuNet não acha rosto que ocupa a imagem toda)."""
        h, w = img.shape[:2]
        s = 640 / max(h, w)
        if s < 1:
            img = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
        fs = self.detectar(img)
        if not fs:
            return None
        f = max(fs, key=lambda f: f[2] * f[3])
        return self.vetores([self.alinhar(img, f)])[0]


# ---------------------------------------------------------------- banco: um .npy por bruto + indice.json
def ler_indice(banco):
    try:
        with open(os.path.join(banco, "indice.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"feitos": {}, "erros": {}}


def gravar_indice(banco, ind):
    tmp = os.path.join(banco, "indice.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(ind, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(banco, "indice.json"))


def arquivo_npy(banco, nome):
    return os.path.join(banco, "%s.npy" % "".join(c if c.isalnum() or c in "._-" else "_" for c in nome))


# ---------------------------------------------------------------- indexar
def quadros(arq, ffmpeg, ffprobe, hw):
    d = json.loads(subprocess.check_output([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                                            "stream=width,height:stream_side_data=rotation:stream_tags=rotate",
                                            "-of", "json", arq]))
    s = d["streams"][0]
    w, h = int(s["width"]), int(s["height"])
    rot = 0
    try:
        rot = int(float((s.get("tags") or {}).get("rotate", 0)))
    except ValueError:
        pass
    for sd in s.get("side_data_list") or []:
        if "rotation" in sd:
            rot = int(sd["rotation"])
    if abs(rot) % 180 == 90:
        w, h = h, w
    W, H = (720, 1280) if h >= w else (1280, 720)
    cmd = [ffmpeg, "-v", "error"] + (["-hwaccel", "videotoolbox"] if hw else []) + [
        "-i", arq, "-vf", "fps=1/%s,scale=%d:%d" % (PASSO, W, H), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = 0
    try:
        while True:
            b = p.stdout.read(W * H * 3)
            if len(b) < W * H * 3:
                break
            n += 1
            yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    finally:
        p.stdout.close()
        p.wait()
    if n == 0 and hw:
        # o decodificador do Mac não aceitou o arquivo: tenta sem ele
        yield from quadros(arq, ffmpeg, ffprobe, False)


def indexar(a):
    morrer_com_o_editor()
    try:
        os.nice(10)   # a edição dos vídeos tem prioridade
    except Exception:
        pass
    os.makedirs(a.banco, exist_ok=True)
    r = Rosto(a.modelos, threads=2)
    vistos = {}   # nome -> (tamanho, mtime) da rodada anterior: só analisa arquivo que parou de crescer
    while True:
        ind = ler_indice(a.banco)
        try:
            nomes = sorted(n for n in os.listdir(a.brutos)
                           if not n.startswith(".") and n.lower().endswith(EXT) and os.path.isfile(os.path.join(a.brutos, n)))
        except OSError:
            nomes = []
        for n in nomes:
            p = os.path.join(a.brutos, n)
            try:
                st = os.stat(p)
            except OSError:
                continue
            chave = "%d-%d" % (st.st_size, int(st.st_mtime))
            feito = ind["feitos"].get(nfc(n))
            if (feito and feito.get("chave") == chave) or ind["erros"].get(nfc(n)) == chave:
                continue
            if vistos.get(n) != chave:   # ainda copiando do cartão? espera a próxima rodada
                vistos[n] = chave
                continue
            t0 = time.time()
            try:
                crops = []
                for img in quadros(p, a.ffmpeg, a.ffprobe, a.hw):
                    crops += [r.alinhar(img, f) for f in r.detectar(img) if f[2] >= MIN_LADO]
                v = r.vetores(crops)
                np.save(arquivo_npy(a.banco, nfc(n)), v.astype(np.float16))
                ind = ler_indice(a.banco)
                ind["feitos"][nfc(n)] = {"chave": chave, "rostos": int(len(v)), "seg": round(time.time() - t0, 1)}
                ind["erros"].pop(nfc(n), None)
            except Exception as e:  # noqa: BLE001
                ind = ler_indice(a.banco)
                ind["erros"][nfc(n)] = chave
                print("erro em %s: %s" % (n, e), file=sys.stderr, flush=True)
            gravar_indice(a.banco, ind)
            print("analisado %s: %s rostos em %.1f s" % (n, ind["feitos"].get(nfc(n), {}).get("rostos", "?"),
                                                         time.time() - t0), file=sys.stderr, flush=True)
        time.sleep(4)


# ---------------------------------------------------------------- buscar
class Banco:
    def __init__(self, pasta):
        self.pasta, self.marca, self.E, self.C = pasta, None, None, None

    def carregar(self):
        ind = ler_indice(self.pasta)
        marca = json.dumps(ind["feitos"], sort_keys=True)
        if marca == self.marca:
            return
        E, C = [], []
        for nome in ind["feitos"]:
            try:
                v = np.load(arquivo_npy(self.pasta, nome)).astype(np.float32)
            except Exception:
                continue
            if len(v):
                E.append(v)
                C += [nome] * len(v)
        if C:
            E = np.concatenate(E)
            C = np.array(C)
            # "coringas" (perfil, cabelo na frente, desfocados) batem fraco (0,30 a 0,45) com muitos vídeos: saem
            vids = sorted(set(C.tolist()))
            if len(vids) >= 4:
                S = E @ E.T
                melhor = np.stack([np.where(C == v, -1.0, S[:, C == v].max(axis=1)) for v in vids], axis=1)
                fracos = ((melhor >= 0.30) & (melhor < 0.45)).sum(axis=1)
                manter = fracos < max(8, round(0.18 * len(vids)))
                E, C = E[manter], C[manter]
        else:
            E, C = np.zeros((0, 512), np.float32), np.array([])
        self.E, self.C, self.marca = E, C, marca

    def procurar(self, v):
        self.carregar()
        if not len(self.C):
            return []
        s = self.E @ v
        por = {}
        for nome, x in zip(self.C.tolist(), s.tolist()):
            if x > por.get(nome, -1):
                por[nome] = x
        return sorted(por.items(), key=lambda t: -t[1])


def buscar(a):
    r = Rosto(a.modelos)
    b = Banco(a.banco)
    print(json.dumps({"pronto": True}), flush=True)
    for linha in sys.stdin:   # o editor fecha o stdin ao sair: o laço acaba e o processo também
        try:
            ped = json.loads(linha)
            img = cv2.imread(ped["img"])
            if img is None:
                raise ValueError("foto ilegível")
            v = r.selfie(img)
            if v is None:
                print(json.dumps({"sem_rosto": True}), flush=True)
                continue
            res = b.procurar(v)
            if not res:
                print(json.dumps({"fortes": [], "talvez": [], "vazio": True}), flush=True)
                continue
            corte = max(LIM_FORTE, res[0][1] - JANELA)
            fortes = [{"arquivo": n, "sim": round(x, 3)} for n, x in res if x >= corte]
            talvez = [{"arquivo": n, "sim": round(x, 3)} for n, x in res if LIM_TALVEZ <= x < corte][:MAX_TALVEZ]
            print(json.dumps({"fortes": fortes, "talvez": talvez}, ensure_ascii=False), flush=True)
        except Exception as e:  # noqa: BLE001
            print(json.dumps({"erro": str(e)}, ensure_ascii=False), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=("indexar", "buscar", "testar"))
    ap.add_argument("--brutos")
    ap.add_argument("--banco")
    ap.add_argument("--modelos", required=True)
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--ffprobe", default="ffprobe")
    ap.add_argument("--hw", action="store_true")
    a = ap.parse_args()
    if a.modo == "testar":
        Rosto(a.modelos)
        print("ok")
    elif a.modo == "indexar":
        indexar(a)
    else:
        buscar(a)


if __name__ == "__main__":
    main()
