#!/usr/bin/env python3
# Editor de Bailes · ArestAgência
# Servidor local (só neste Mac, 127.0.0.1) que gerencia a edição dos vídeos brutos dos bailes:
#   F. NN.mp4 (1080x1920, logos embaixo) e P. NN.mp4 (720x1280, logos + PNG "prévia" com fade).
# Compatível com o Python 3.9 que vem com as ferramentas de linha de comando da Apple.

import base64
import hashlib
import tempfile
import json
import traceback
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import unicodedata
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

AQUI = os.path.dirname(os.path.abspath(__file__))
REC_APP = os.path.join(AQUI, "recursos")
HOME = os.path.expanduser("~")
CONF_DIR = os.path.join(HOME, "Library", "Application Support", "Editor de Bailes")
CONF = os.path.join(CONF_DIR, "config.json")
VIDEO_EXT = (".mp4", ".mov", ".m4v")
REC_BAILE = "Recursos do editor"
ESTRUTURA = ("1. Brutos", "2. Prévias", "3. Finais")
EH_MAC = sys.platform == "darwin"

AJUSTES_PADRAO = {
    "logo_largura": 34,       # % da largura do vídeo
    "logo_opacidade": 0.85,
    "logo_margem": 3,         # % da altura, de baixo
    "previa_opacidade": 0.35,
    "previa_inicio": 5.0,     # segundos
    "previa_fade": 1.5,       # segundos
    "girar": "direita",       # vídeo deitado: direita | esquerda | nao
    "qualidade": "alta",      # final: rapido (VideoToolbox 16 Mbps) | alta (x264 CRF 16, 1080p) | maxima (x264 4K)
    "destino_drive": "",
    "parceiro_tamanho": 100,
    "url_galeria": "",        # telão: link da galeria do baile (QR do "Me avise")
    "preco_codigo": 0,        # telão: preço do código em centavos
    "preco_cheio": 0,         # telão: preço "de" riscado (centavos), opcional
    "telao_fonte": "brutos",  # telão: brutos | prontos
    "telao_fora": [],         # telão: brutos tirados da sequência (nomes dos arquivos)
    "sigla": "",              # nome dos arquivos: vazio = iniciais do nome do baile
    "lut": "",                # filtro (.cube) aplicado na final e na prévia; vazio = sem filtro
    "lut_intensidade": 100,   # %
    "cor_brilho": 0,          # -100..100
    "cor_contraste": 0,       # -100..100
    "cor_saturacao": 0,       # -100..100
    "cor_temperatura": 0,     # -100 (mais frio) .. 100 (mais quente)
    "cor_exposicao": 0,       # -100..100 = -1,5 a +1,5 ponto de luz (em luz linear, antes de tudo)
    "cor_sombras": 0,         # -100..100: levanta ou fecha só as partes escuras (o preto e o branco ficam no lugar)
    "logos_modo": "faixa",    # faixa: logos montadas, reduzidas e embaixo | quadro: PNG pronto 9:16 por cima do vídeo inteiro
    "nome_data": True,        # nome dos arquivos com a data do baile (F. SIGLA AAAA-MM-DD - NN)
    "aparencia_aprovada": 0,  # quando a aparência foi aprovada (etapa 2 do editor); 0 = ainda não
    "efeito_ativo": False,    # Film Burn / Light Leak na entrada e na saída de cada vídeo (final e prévia)
    "efeito_dur": 2.0,        # segundos da transição de entrada (branco + burn + burn rápido)
    "efeito_intensidade": 100, # %
    "efeito_som": 150,        # % do volume do som do Film Burn (o som do burn é baixo perto da música)
}

def nfc(s):
    return unicodedata.normalize("NFC", s)


# ---------------------------------------------------------------- cor: LUTs e ajustes rápidos
LUTS_APP = os.path.join(AQUI, "luts")                       # os que vêm com o editor
LUTS_USUARIO = os.path.join(CONF_DIR, "LUTs")               # os que a equipe adiciona


def listar_luts():
    vistos, out = set(), []
    for pasta, origem in ((LUTS_USUARIO, "seu"), (LUTS_APP, "editor")):
        try:
            nomes = sorted(os.listdir(pasta), key=lambda x: x.lower())
        except OSError:
            continue
        for f in nomes:
            if f.lower().endswith(".cube") and not f.startswith(".") and nfc(f) not in vistos:
                vistos.add(nfc(f))
                out.append({"arquivo": nfc(f), "nome": re.sub(r"^\d+\s+", "", f[:-5]), "origem": origem})
    return out


def caminho_lut(nome):
    nome = os.path.basename(nome or "")
    for pasta in (LUTS_USUARIO, LUTS_APP):
        c = os.path.join(pasta, nome)
        if nome and os.path.isfile(c):
            return c
    return None


def ler_cube(caminho):
    """Lê um .cube 3D: (tamanho, [r,g,b...] com o vermelho variando mais rápido, domínio mín/máx)."""
    n, dados, dmin, dmax = 0, [], (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)
    with open(caminho, encoding="utf-8", errors="ignore") as f:
        for linha in f:
            t = linha.strip()
            if not t or t[0] == "#":
                continue
            u = t.upper()
            if u.startswith("LUT_3D_SIZE"):
                n = int(t.split()[1])
            elif u.startswith("DOMAIN_MIN"):
                dmin = tuple(float(x) for x in t.split()[1:4])
            elif u.startswith("DOMAIN_MAX"):
                dmax = tuple(float(x) for x in t.split()[1:4])
            elif t[0] in "-.0123456789":
                p = t.split()
                if len(p) >= 3:
                    dados.append((float(p[0]), float(p[1]), float(p[2])))
    if n < 2 or len(dados) < n ** 3:
        raise ValueError("LUT inválido: %s" % os.path.basename(caminho))
    return n, dados[:n ** 3], dmin, dmax


def amostrar(cube, r, g, b):
    """Interpolação trilinear num LUT 3D."""
    n, d, dmin, dmax = cube
    def idx(v, lo, hi):
        x = (v - lo) / ((hi - lo) or 1) * (n - 1)
        x = 0.0 if x < 0 else (n - 1.0 if x > n - 1 else x)
        i = min(int(x), n - 2)
        return i, x - i
    (ri, rf), (gi, gf), (bi, bf) = idx(r, dmin[0], dmax[0]), idx(g, dmin[1], dmax[1]), idx(b, dmin[2], dmax[2])
    out = [0.0, 0.0, 0.0]
    for db, wb in ((0, 1 - bf), (1, bf)):
        for dg, wg in ((0, 1 - gf), (1, gf)):
            for dr, wr in ((0, 1 - rf), (1, rf)):
                w = wr * wg * wb
                if w:
                    v = d[(ri + dr) + (gi + dg) * n + (bi + db) * n * n]
                    out[0] += v[0] * w; out[1] += v[1] * w; out[2] += v[2] * w
    return out


def lut_combinado(aj, lut, n=65):
    """Um só .cube com tudo junto: brilho, contraste, saturação, temperatura, o filtro escolhido e a intensidade.
    Assim o vídeo passa por um único lut3d (bem mais rápido que vários filtros em sequência).
    Devolve o caminho (sem espaço nem acento, aceito pelo FFmpeg) ou None quando não há nada a aplicar."""
    b, c, sa, te, ex, sb = (float(aj.get(k) or 0) for k in ("cor_brilho", "cor_contraste", "cor_saturacao", "cor_temperatura",
                                                         "cor_exposicao", "cor_sombras"))
    cam = caminho_lut(lut) if lut else None
    k = max(0.0, min(1.0, float(aj.get("lut_intensidade", 100)) / 100)) if cam else 0.0
    if not (b or c or sa or te or ex or sb or k):
        return None
    chave = "%s|%s|%.1f|%.1f|%.1f|%.1f|%.1f|%.1f|%.3f|%d" % (cam, os.path.getmtime(cam) if cam else 0, b, c, sa, te, ex, sb, k, n)
    d = os.path.join(tempfile.gettempdir(), "editor-bailes-luts")
    os.makedirs(d, exist_ok=True)
    alvo = os.path.join(d, hashlib.sha1(chave.encode()).hexdigest()[:16] + ".cube")
    if os.path.isfile(alvo):
        return alvo
    cube = ler_cube(cam) if k else None
    bb, cc, ss, tt = b / 100 * 0.12, 1 + c / 100 * 0.3, 1 + sa / 100 * 0.5, te / 100 * 0.10
    ganho, sh = 2 ** (ex / 100 * 1.5), sb / 100 * 1.4
    linhas = ["LUT_3D_SIZE %d" % n]
    for bi in range(n):
        for gi in range(n):
            for ri in range(n):
                r, g, bl = ri / (n - 1), gi / (n - 1), bi / (n - 1)
                # correções (na ordem: exposição, sombras, temperatura, brilho, contraste, saturação)
                if ex:   # exposição em luz linear (como abrir/fechar o diafragma), depois volta para a curva do vídeo
                    r, g, bl = (min(1.0, (max(0.0, v) ** 2.2) * ganho) ** (1 / 2.2) for v in (r, g, bl))
                if sb:   # sombras: curva que mexe nos tons escuros (pico perto de 1/3) e não move o preto nem o branco
                    r, g, bl = (v + sh * v * (1 - v) ** 2 for v in (r, g, bl))
                r, bl = r + tt, bl - tt
                r, g, bl = r + bb, g + bb, bl + bb
                r, g, bl = (r - .5) * cc + .5, (g - .5) * cc + .5, (bl - .5) * cc + .5
                y = .2126 * r + .7152 * g + .0722 * bl
                r, g, bl = y + (r - y) * ss, y + (g - y) * ss, y + (bl - y) * ss
                r, g, bl = (min(1.0, max(0.0, v)) for v in (r, g, bl))
                if k:
                    lr, lg, lb = amostrar(cube, r, g, bl)
                    r, g, bl = r + (lr - r) * k, g + (lg - g) * k, bl + (lb - bl) * k
                linhas.append("%.5f %.5f %.5f" % (min(1.0, max(0.0, r)), min(1.0, max(0.0, g)), min(1.0, max(0.0, bl))))
    tmp = "%s.%d-%d.tmp" % (alvo, os.getpid(), threading.get_ident())  # nome próprio: dois pedidos ao mesmo tempo não brigam
    with open(tmp, "w") as f:
        f.write("\n".join(linhas) + "\n")
    os.replace(tmp, alvo)
    return alvo


def filtro_cor(aj, entrada, saida, lut=None, rapido=True, fino=False):
    """Cor do vídeo: um único lut3d com correções + filtro + intensidade (ver lut_combinado).
    Roda já em 1080x1920 (depois de reduzir o 4K). No vídeo: LUT de 65 pontos lido sem interpolação, em RGB 8 bits
    (metade do custo do trilinear de 33 pontos, diferença medida de ~46 dB de PSNR, imperceptível).
    Nas miniaturas (rapido=False): 33 pontos com interpolação, que é mais rápido de calcular."""
    cubo = lut_combinado(aj, aj.get("lut") if lut is None else lut, 65 if rapido else 33)
    if not cubo:
        return "[%s]null[%s]" % (entrada, saida)
    if rapido and fino:  # qualidade alta/máxima: 16 bits por cor e interpolação, sem faixas nos degradês escuros
        return "[%s]format=rgb48le,lut3d=file=%s:interp=tetrahedral,format=yuv420p10le[%s]" % (entrada, cubo, saida)
    if rapido:
        return "[%s]format=rgb24,lut3d=file=%s:interp=nearest,format=yuv420p[%s]" % (entrada, cubo, saida)
    return "[%s]format=rgb24,lut3d=file=%s:interp=tetrahedral[%s]" % (entrada, cubo, saida)


# ---------------------------------------------------------------- ferramentas
def achar(nome):
    for d in ("/opt/homebrew/bin", "/usr/local/bin", "/usr/bin"):
        p = os.path.join(d, nome)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return shutil.which(nome)


FFMPEG = achar("ffmpeg")
FFPROBE = achar("ffprobe")


def tem_videotoolbox():
    if not FFMPEG:
        return False
    try:
        out = subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=20).stdout
        return "h264_videotoolbox" in out
    except Exception:
        return False


VT = tem_videotoolbox()


def tem_x264():
    if not FFMPEG:
        return False
    try:
        out = subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=20).stdout
        return "libx264" in out
    except Exception:
        return False


X264 = tem_x264()


def codificador(tipo, qualidade="rapido"):
    """Final em "alta"/"maxima": x264 em qualidade constante (CRF), bem melhor que o VideoToolbox a 16 Mbps em salão
    escuro e com movimento; mais lento. Sem x264 no FFmpeg, cai no VideoToolbox com taxa alta."""
    if tipo == "final" and qualidade in ("alta", "maxima"):
        if X264:
            return ["-c:v", "libx264", "-preset", "slow" if qualidade == "maxima" else "medium", "-crf", "16",
                    "-profile:v", "high", "-pix_fmt", "yuv420p", "-x264-params", "aq-mode=3"]
        if VT:
            return ["-c:v", "h264_videotoolbox", "-profile:v", "high", "-pix_fmt", "yuv420p"] + (
                ["-b:v", "80M", "-maxrate", "100M"] if qualidade == "maxima" else ["-b:v", "40M", "-maxrate", "50M"])
    if VT:
        return ["-c:v", "h264_videotoolbox", "-profile:v", "high"] + (
            ["-b:v", "16M", "-maxrate", "22M"] if tipo == "final" else ["-b:v", "3M", "-maxrate", "4M"])
    return ["-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-crf", "18" if tipo == "final" else "23"]


# ---------------------------------------------------------------- configuração
def ler_json(caminho, padrao):
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao


def gravar_json(caminho, dados):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
    os.replace(tmp, caminho)


def tem_bailes(pasta):
    try:
        return any(os.path.isdir(os.path.join(pasta, n, "1. Brutos")) for n in os.listdir(pasta))
    except OSError:
        return False


def volume(caminho):
    """Nome do disco externo (SSD) se o caminho está em /Volumes/<nome>, senão None (disco do Mac)."""
    partes = os.path.normpath(caminho or "").split(os.sep)
    return partes[2] if len(partes) > 2 and partes[1] == "Volumes" else None


def desconectado(caminho):
    """True se a pasta está num SSD/HD externo que não está conectado agora."""
    v = volume(caminho)
    return bool(v) and not os.path.ismount(os.path.join("/Volumes", v))


def espaco(caminho, total=False):
    """Espaço livre (bytes) no disco onde fica o caminho (ou o tamanho do disco); None se não der para medir."""
    try:
        alvo = caminho
        while alvo and not os.path.exists(alvo):
            alvo = os.path.dirname(alvo)
        u = shutil.disk_usage(alvo or "/")
        return u.total if total else u.free
    except OSError:
        return None


GB = 1024 ** 3
POUCO_ESPACO = 30 * GB      # aviso amarelo
SEM_ESPACO = 6 * GB         # não começa a editar (um final 4K em Alta pode passar de 1 GB com os temporários)


class PastaDesconectada(RuntimeError):
    pass


def situacao_pasta(caminho):
    v = volume(caminho)
    sit = {"caminho": caminho, "volume": v, "externo": bool(v), "desconectado": desconectado(caminho),
           "livre": None, "total": None, "mac_livre": espaco(HOME), "mac_total": espaco(HOME, True)}
    if not sit["desconectado"]:
        sit["livre"], sit["total"] = espaco(caminho), espaco(caminho, True)
    return sit


def config():
    c = ler_json(CONF, {})
    doc = os.path.join(HOME, "Documents", "Bailes")
    # pasta padrão: Documentos/Bailes. Também corrige quem ficou em Filmes/Bailes vazia (versão anterior sem acesso).
    # Pasta num SSD externo NUNCA é trocada sozinha: se o SSD não estiver conectado, o editor avisa e espera.
    if not c.get("pasta_bailes") or (not volume(c["pasta_bailes"]) and not tem_bailes(c["pasta_bailes"])
                                     and c["pasta_bailes"] != doc and tem_bailes(doc)):
        c["pasta_bailes"] = doc if (os.path.isdir(doc) or not os.path.isdir(os.path.join(HOME, "Movies", "Bailes"))) \
            else os.path.join(HOME, "Movies", "Bailes")
    return c


def salvar_config(c):
    gravar_json(CONF, c)


def upload_ativo():
    """Upload em tempo real para o Google Drive (liga/desliga na tela inicial; desligue em baile sem internet)."""
    return config().get("upload_ativo", True) is not False


def pasta_bailes():
    p = config()["pasta_bailes"]
    if desconectado(p):
        # sem isto o makedirs criaria uma pasta falsa "/Volumes/<SSD>" no disco do Mac e encheria o disco interno
        raise PastaDesconectada('O SSD "%s" não está conectado. Conecte o SSD ou troque a pasta dos bailes.' % volume(p))
    os.makedirs(p, exist_ok=True)
    return p


def listar_bailes():
    base = pasta_bailes()
    out = []
    for n in sorted(os.listdir(base), reverse=True):
        p = os.path.join(base, n)
        if os.path.isdir(p) and os.path.isdir(os.path.join(p, "1. Brutos")):
            out.append(nfc(n))
    return out


def caminho_baile(nome):
    if not nome or "/" in nome or nome.startswith("."):
        raise ValueError("Baile inválido")
    base = pasta_bailes()
    for n in os.listdir(base):
        if nfc(n) == nfc(nome) and os.path.isdir(os.path.join(base, n, "1. Brutos")):
            return os.path.join(base, n)
    raise ValueError("Baile não encontrado: " + nome)


def pastas(baile):
    b = caminho_baile(baile)
    return {
        "baile": b,
        "brutos": os.path.join(b, "1. Brutos"),
        "previas": os.path.join(b, "2. Prévias"),
        "finais": os.path.join(b, "3. Finais"),
        "rec": os.path.join(b, REC_BAILE),
    }


def preparar_recursos(baile):
    p = pastas(baile)
    os.makedirs(p["rec"], exist_ok=True)
    os.makedirs(p["previas"], exist_ok=True)
    os.makedirs(p["finais"], exist_ok=True)
    for arq, padrao in (("logos-baixo.png", "logos-aresta.png"), ("previa.png", "previa.png")):
        if not os.path.isfile(os.path.join(p["rec"], arq)):
            shutil.copyfile(os.path.join(REC_APP, padrao), os.path.join(p["rec"], arq))
    return p


def ajustes(baile):
    p = preparar_recursos(baile)
    a = dict(AJUSTES_PADRAO)
    a.update(ler_json(os.path.join(p["rec"], "ajustes.json"), {}))
    return a


def salvar_ajustes(baile, novos):
    p = preparar_recursos(baile)
    a = ajustes(baile)
    lim = {
        "logo_largura": (5, 100), "logo_opacidade": (0, 1), "logo_margem": (0, 30),
        "previa_opacidade": (0, 1), "previa_inicio": (0, 600), "previa_fade": (0, 30), "parceiro_tamanho": (40, 200),
    }
    for k, (lo, hi) in lim.items():
        if k in novos:
            a[k] = max(lo, min(hi, float(novos[k])))
    if novos.get("qualidade") in ("rapido", "alta", "maxima"):
        a["qualidade"] = novos["qualidade"]
    if novos.get("girar") in ("direita", "esquerda", "nao"):
        a["girar"] = novos["girar"]
    if "destino_drive" in novos:
        a["destino_drive"] = str(novos["destino_drive"] or "")
    if "url_galeria" in novos:
        a["url_galeria"] = str(novos["url_galeria"] or "").strip()[:300]
    if "preco_codigo" in novos:
        a["preco_codigo"] = max(0, min(100000, int(novos["preco_codigo"] or 0)))
    if "preco_cheio" in novos:
        a["preco_cheio"] = max(0, min(100000, int(novos["preco_cheio"] or 0)))
    if "lut" in novos:
        a["lut"] = os.path.basename(str(novos["lut"] or "")) if (not novos["lut"] or caminho_lut(novos["lut"])) else a["lut"]
    for k, (lo, hi) in {"lut_intensidade": (0, 100), "cor_brilho": (-100, 100), "cor_contraste": (-100, 100),
                        "cor_saturacao": (-100, 100), "cor_temperatura": (-100, 100),
                        "cor_exposicao": (-100, 100), "cor_sombras": (-100, 100)}.items():
        if k in novos:
            a[k] = max(lo, min(hi, float(novos[k] or 0)))
    if "sigla" in novos:
        a["sigla"] = re.sub(r"[^A-Z0-9]", "", str(novos["sigla"] or "").upper())[:12]
    if novos.get("logos_modo") in ("faixa", "quadro"):
        a["logos_modo"] = novos["logos_modo"]
    if "nome_data" in novos:
        a["nome_data"] = bool(novos["nome_data"])
    if "efeito_ativo" in novos:
        a["efeito_ativo"] = bool(novos["efeito_ativo"])
    if "efeito_dur" in novos:
        a["efeito_dur"] = round(max(1.0, min(3.0, float(novos["efeito_dur"] or 2.0))), 2)
    if "efeito_intensidade" in novos:
        a["efeito_intensidade"] = max(10, min(100, int(float(novos["efeito_intensidade"] or 100))))
    if "efeito_som" in novos:
        a["efeito_som"] = max(0, min(300, int(float(novos["efeito_som"] if novos["efeito_som"] is not None else 150))))
    if "aparencia_aprovada" in novos:
        a["aparencia_aprovada"] = time.time() if novos["aparencia_aprovada"] else 0
    if novos.get("telao_fonte") in ("brutos", "prontos"):
        a["telao_fonte"] = novos["telao_fonte"]
    if isinstance(novos.get("telao_fora"), list):
        a["telao_fora"] = [nfc(str(x))[:200] for x in novos["telao_fora"]][:3000]
    gravar_json(os.path.join(p["rec"], "ajustes.json"), a)
    return a


# ---------------------------------------------------------------- brutos e numeração
def arquivos_brutos(baile):
    d = pastas(baile)["brutos"]
    out = []
    for n in os.listdir(d):
        if n.startswith(".") or n.startswith("._"):
            continue
        if n.lower().endswith(VIDEO_EXT) and os.path.isfile(os.path.join(d, n)):
            out.append(n)
    return sorted(out, key=nfc)


TRAVA_NUM = threading.Lock()


def numeracao(baile):
    """Número estável de cada bruto (mesma regra do telão e do editar.sh): novos entram no fim, em ordem de nome."""
    with TRAVA_NUM:
        csv = os.path.join(pastas(baile)["baile"], "numeracao.csv")
        nums = {}
        maior = 0
        if os.path.isfile(csv):
            with open(csv, "r", encoding="utf-8") as f:
                for linha in f:
                    linha = linha.strip()
                    if ";" not in linha:
                        continue
                    n, nome = linha.split(";", 1)
                    try:
                        n = int(n)
                    except ValueError:
                        continue
                    nums[nfc(nome)] = n
                    maior = max(maior, n)
        novos = [a for a in arquivos_brutos(baile) if nfc(a) not in nums]
        if novos:
            with open(csv, "a", encoding="utf-8") as f:
                for a in novos:
                    maior += 1
                    nums[nfc(a)] = maior
                    f.write("%d;%s\n" % (maior, nfc(a)))
        return nums


CACHE_INFO = {}


def info_video(caminho):
    st = os.stat(caminho)
    chave = (caminho, st.st_size, int(st.st_mtime))
    if chave in CACHE_INFO:
        return CACHE_INFO[chave]
    r = subprocess.run([FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", caminho],
                       capture_output=True, text=True, timeout=60)
    d = json.loads(r.stdout or "{}")
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    w, h = int(v.get("width") or 0), int(v.get("height") or 0)
    rot = 0
    try:
        rot = int(float((v.get("tags") or {}).get("rotate", 0)))
    except ValueError:
        rot = 0
    for sd in v.get("side_data_list") or []:
        if "rotation" in sd:
            try:
                rot = int(float(sd["rotation"]))
            except ValueError:
                pass
    if abs(rot) % 180 == 90:
        w, h = h, w
    try:
        dur = float((d.get("format") or {}).get("duration") or v.get("duration") or 0)
    except ValueError:
        dur = 0.0
    fps = 30.0
    try:
        a_, b_ = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1").split("/")
        fps = float(a_) / float(b_) if float(b_) else 30.0
    except (ValueError, ZeroDivisionError):
        fps = 30.0
    out = {"largura": w, "altura": h, "duracao": dur, "fps": round(fps, 3) if 5 < fps < 241 else 30.0,
           "codec": v.get("codec_name", ""),
           "bits": 10 if "10" in (v.get("pix_fmt") or "") else 8,
           "audio": any(x.get("codec_type") == "audio" for x in d.get("streams", []))}
    CACHE_INFO[chave] = out
    return out


def sigla_auto(nome):
    """Inicial de cada palavra do nome, sem acento (o hífen também separa): "I Dá-lhe Samba" -> IDLS."""
    sem = unicodedata.normalize("NFKD", nome or "").encode("ascii", "ignore").decode()
    return "".join(w[0] for w in re.split(r"[^A-Za-z0-9]+", sem) if w).upper()[:12] or "BAILE"


def identidade(baile):
    """Data (AAAA-MM-DD) e sigla do baile, tiradas do nome da pasta "AAAA-MM-DD Nome" e dos ajustes."""
    m = re.match(r"^(\d{4}-\d{2}-\d{2})\s+(.*)$", baile or "")
    data, nome = (m.group(1), m.group(2)) if m else ("", baile or "")
    auto = sigla_auto(nome)
    aj = ler_json(os.path.join(pastas(baile)["rec"], "ajustes.json"), {})
    manual = re.sub(r"[^A-Z0-9]", "", (aj.get("sigla") or "").upper())[:12]
    com_data = aj.get("nome_data", True) is not False
    return {"data": data if com_data else "", "data_baile": data, "sigla": manual or auto, "sigla_auto": auto}


def numero_arquivo(nome):
    base = nome.rsplit(".", 1)[0]
    m = re.search(r"(\d{1,4})\s*$", base)
    return int(m.group(1)) if m else None


def saida(baile, num, tipo):
    """F. IDLS 2026-11-28 - 01.mp4 / P. IDLS 2026-11-28 - 01.mp4.
    Se já existe um arquivo desse número com outro nome (o antigo "F. 01.mp4" ou outra sigla), usa ele."""
    p = pastas(baile)
    pasta, letra = (p["finais"], "F") if tipo == "final" else (p["previas"], "P")
    idt = identidade(baile)
    nome = "%s. %s %s- %02d.mp4" % (letra, idt["sigla"], (idt["data"] + " ") if idt["data"] else "", num)
    novo = os.path.join(pasta, nome)
    if os.path.isfile(novo):
        return novo
    try:
        for f in os.listdir(pasta):
            if f.startswith(letra + ".") and f.lower().endswith(".mp4") and numero_arquivo(f) == num:
                return os.path.join(pasta, f)
    except OSError:
        pass
    return novo


# ---------------------------------------------------------------- tela do iPad (escolher o vídeo do telão)
# O iPad entra pela rede local (hotspot do iPhone, sem precisar de internet): http://<ip do Mac>:8765/ipad
# Pela rede só valem a página do iPad, a lista, as miniaturas e o pedido "tocar". O resto do editor é só no Mac.
CONTROLE = {"baile": "", "visto": 0.0, "pedido": {"id": 0, "num": None, "baile": "", "quando": 0.0}}
LIVRE_NA_REDE_GET = ("/ipad", "/ipad.webmanifest", "/api/controle/lista", "/api/miniatura", "/favicon.ico")
LIVRE_NA_REDE_POST = ("/api/controle/tocar", "/api/controle/selfie")


def eh_local(ip):
    return ip in ("127.0.0.1", "::1", "::ffff:127.0.0.1")


def enderecos_rede():
    ips = []
    try:
        import socket
        k = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        k.connect(("10.255.255.255", 1))  # não envia nada; só descobre a interface de saída
        ips.append(k.getsockname()[0]); k.close()
    except Exception:
        pass
    if EH_MAC:
        for itf in ("en0", "en1", "en2", "bridge100"):
            try:
                r = subprocess.run(["ipconfig", "getifaddr", itf], capture_output=True, text=True, timeout=3)
                ip = r.stdout.strip()
                if ip and ip not in ips:
                    ips.append(ip)
            except Exception:
                pass
    return [i for i in ips if i and not i.startswith("127.")]


def nome_local():
    """Nome do Mac na rede (Bonjour), ex.: ArestAgencia-M4-Pro.local"""
    if not EH_MAC:
        return ""
    try:
        r = subprocess.run(["scutil", "--get", "LocalHostName"], capture_output=True, text=True, timeout=3)
        n = r.stdout.strip()
        return n + ".local" if n else ""
    except Exception:
        return ""


# app da Tela de Início do iPad: abre em tela cheia, sem a barra do Safari
MANIFESTO_IPAD = {"name": "Encontre o seu vídeo", "short_name": "Seu vídeo", "start_url": "/ipad", "scope": "/",
                  "display": "fullscreen", "orientation": "any", "background_color": "#0b0b0c",
                  "theme_color": "#0b0b0c",
                  "icons": [{"src": "/recursos/ipad-icone.png", "sizes": "512x512", "type": "image/png"}]}


def lista_controle():
    baile = CONTROLE["baile"] if CONTROLE["baile"] and time.time() - CONTROLE["visto"] < 30 else config().get("baile_atual", "")
    if not baile:
        return {"baile": "", "telao": False, "videos": []}
    p = pastas(baile)
    nums = numeracao(baile)
    vids = []
    for a in arquivos_brutos(baile):
        n = nums.get(nfc(a))
        if not n:
            continue
        try:
            hora = time.strftime("%H:%M", time.localtime(os.path.getmtime(os.path.join(p["brutos"], a))))
        except OSError:
            hora = ""
        vids.append({"num": n, "arquivo": nfc(a), "hora": hora})
    vids.sort(key=lambda x: -x["num"])
    return {"baile": baile, "telao": time.time() - CONTROLE["visto"] < 6, "videos": vids,
            "selfie": selfie_disponivel(baile)}


# ---------------------------------------------------------------- busca por selfie no iPad (16/12/2026)
# O reconhecimento roda num Python à parte (numpy + OpenCV num venv em Application Support/Editor de Bailes/
# Reconhecimento), instalado uma vez pelo botão da etapa Visualização (precisa de internet só nessa hora).
# rostos_local.py "indexar" analisa cada bruto que chega; "buscar" responde às selfies do iPad. O mais provável toca
# na hora no telão (mesmo pedido do toque no iPad). Banco = números, nunca fotos, em Application Support/Editor de
# Bailes/Rostos/<baile>, apagado 15 dias depois da última mudança. A selfie é apagada logo depois da busca.
RF_DIR = os.path.join(CONF_DIR, "Reconhecimento")
RF_PY = os.path.join(RF_DIR, "venv", "bin", "python")
RF_MOD = os.path.join(RF_DIR, "modelos")
RF_BANCOS = os.path.join(CONF_DIR, "Rostos")
RF_PRONTO = os.path.join(RF_DIR, "pronto.txt")
RF_MODELOS = {
    "yunet.onnx": ("https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/"
                   "face_detection_yunet_2023mar.onnx", 200000),
    "glintr100.onnx": ("https://huggingface.co/fal/AuraFace-v1/resolve/main/glintr100.onnx", 250000000),
}
RF_PROTOTIPO = os.path.join(HOME, "Movies", "Bailes", "_Reconhecimento", "glintr100.onnx")
RF_DIAS = 15
RF = {"instalando": False, "msg": "", "erro": "", "idx": None, "idx_baile": "", "busca": None, "busca_baile": "",
      "trava": threading.Lock(), "trava_proc": threading.Lock(), "ultima": 0.0, "ultimo_res": None}


def rf_instalado():
    return os.path.isfile(RF_PRONTO) and os.path.isfile(RF_PY) and all(
        os.path.isfile(os.path.join(RF_MOD, m)) for m in RF_MODELOS)


def rf_ativo():
    return config().get("selfie_ipad", True) is not False


def rf_banco(baile):
    return os.path.join(RF_BANCOS, re.sub(r"[^\w.-]+", "_", nfc(baile)))


def rf_contagem(baile):
    try:
        ind = ler_json(os.path.join(rf_banco(baile), "indice.json"), {})
        feitos = ind.get("feitos") or {}
    except Exception:
        feitos = {}
    try:
        brutos = {nfc(a) for a in arquivos_brutos(baile)}
    except Exception:
        brutos = set()
    return {"analisados": len(brutos & set(feitos)), "total": len(brutos),
            "rostos": sum(int(v.get("rostos") or 0) for k, v in feitos.items() if k in brutos)}


def selfie_disponivel(baile):
    return bool(baile and rf_ativo() and rf_instalado() and rf_contagem(baile)["analisados"] > 0)


def rf_instalar():
    """Cria o Python do reconhecimento e baixa os dois modelos (uma vez, com internet)."""
    if RF["instalando"]:
        return
    RF.update(instalando=True, erro="", msg="Preparando…")

    def rodar():
        try:
            os.makedirs(RF_MOD, exist_ok=True)
            if not os.path.isfile(RF_PY):
                RF["msg"] = "Criando o ambiente do reconhecimento…"
                subprocess.run([sys.executable, "-m", "venv", os.path.join(RF_DIR, "venv")], check=True,
                               capture_output=True, timeout=300)
            RF["msg"] = "Instalando os componentes (uns 60 MB)…"
            r = subprocess.run([RF_PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--upgrade",
                                "numpy", "opencv-python-headless"], capture_output=True, text=True, timeout=1200)
            if r.returncode:
                raise RuntimeError("não consegui instalar os componentes: " + (r.stderr or r.stdout)[-300:])
            for nome, (url, minimo) in RF_MODELOS.items():
                dest = os.path.join(RF_MOD, nome)
                if os.path.isfile(dest) and os.path.getsize(dest) >= minimo:
                    continue
                if nome == "glintr100.onnx" and os.path.isfile(RF_PROTOTIPO) and os.path.getsize(RF_PROTOTIPO) >= minimo:
                    RF["msg"] = "Copiando o modelo de reconhecimento…"
                    shutil.copyfile(RF_PROTOTIPO, dest + ".parte")
                else:
                    RF["msg"] = "Baixando o modelo %s (%s)…" % (
                        "de reconhecimento" if nome.startswith("glint") else "de detecção",
                        "260 MB" if nome.startswith("glint") else "0,2 MB")
                    r = subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", dest + ".parte", url],
                                       capture_output=True, text=True, timeout=1800)
                    if r.returncode:
                        raise RuntimeError("não consegui baixar %s (confira a internet)" % nome)
                if os.path.getsize(dest + ".parte") < minimo:
                    raise RuntimeError("o arquivo %s veio incompleto" % nome)
                os.replace(dest + ".parte", dest)
            RF["msg"] = "Testando…"
            r = subprocess.run([RF_PY, "-I", os.path.join(AQUI, "rostos_local.py"), "testar", "--modelos", RF_MOD],
                               capture_output=True, text=True, timeout=300)
            if r.returncode or "ok" not in r.stdout:
                raise RuntimeError("o teste falhou: " + (r.stderr or r.stdout)[-300:])
            with open(RF_PRONTO, "w") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M"))
            RF["msg"] = ""
            registrar("reconhecimento instalado")
        except Exception as e:
            RF["erro"] = str(e)
            registrar("instalação do reconhecimento falhou: %s" % e)
        finally:
            RF["instalando"] = False
    threading.Thread(target=rodar, daemon=True).start()


def rf_parar(qual):
    p = RF.get(qual)
    RF[qual] = None
    if p:
        try:
            p.stdin.close()
        except Exception:
            pass
        try:
            p.terminate()
        except Exception:
            pass


def rf_baile_atual():
    return CONTROLE["baile"] if CONTROLE["baile"] and time.time() - CONTROLE["visto"] < 30 else config().get("baile_atual", "")


def rf_garantir_indexador():
    """Mantém um analisador ligado para o baile em uso (o do telão ou o último aberto no editor)."""
    with RF["trava_proc"]:
        baile = rf_baile_atual() if (rf_ativo() and rf_instalado()) else ""
        p = RF["idx"]
        if p and (p.poll() is not None or RF["idx_baile"] != baile):
            rf_parar("idx")
        if not baile or RF["idx"]:
            return
        try:
            brutos = pastas(baile)["brutos"]
        except Exception:
            return
        log = open(os.path.join(HOME, "Library", "Logs", "Editor de Bailes - rostos.log"), "a") if EH_MAC else subprocess.DEVNULL
        RF["idx"] = subprocess.Popen(
            [RF_PY, "-I", os.path.join(AQUI, "rostos_local.py"), "indexar", "--brutos", brutos, "--banco", rf_banco(baile),
             "--modelos", RF_MOD, "--ffmpeg", FFMPEG or "ffmpeg", "--ffprobe", FFPROBE or "ffprobe"] + (["--hw"] if EH_MAC else []),
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log)
        RF["idx_baile"] = baile


def rf_limpar_antigos():
    """Apaga bancos de rostos parados há mais de 15 dias (dado biométrico: não guarda além do necessário)."""
    try:
        for n in os.listdir(RF_BANCOS):
            d = os.path.join(RF_BANCOS, n)
            ind = os.path.join(d, "indice.json")
            t = os.path.getmtime(ind) if os.path.isfile(ind) else os.path.getmtime(d)
            if time.time() - t > RF_DIAS * 86400:
                shutil.rmtree(d, ignore_errors=True)
                registrar("banco de rostos apagado (mais de %d dias): %s" % (RF_DIAS, n))
    except FileNotFoundError:
        pass
    except Exception as e:
        registrar("limpeza dos bancos de rostos: %s" % e)


def motor_rostos():
    rf_limpar_antigos()
    while True:
        try:
            rf_garantir_indexador()
        except Exception as e:
            registrar("reconhecimento: %s" % e)
        time.sleep(8)


def rf_buscar(baile, jpg):
    """Procura a selfie no banco do baile. Devolve {fortes, talvez} com Nº e horário, ou {sem_rosto}/{erro}."""
    with RF["trava"]:
        p = RF["busca"]
        if p and (p.poll() is not None or RF["busca_baile"] != baile):
            rf_parar("busca")
        if not RF["busca"]:
            p = subprocess.Popen([RF_PY, "-I", os.path.join(AQUI, "rostos_local.py"), "buscar", "--banco", rf_banco(baile),
                                  "--modelos", RF_MOD], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, text=True, bufsize=1)
            if '"pronto"' not in (p.stdout.readline() or ""):
                p.kill()
                raise RuntimeError("o reconhecimento não abriu")
            RF["busca"], RF["busca_baile"] = p, baile
        tmp = os.path.join(tempfile.gettempdir(), "selfie-%s.jpg" % uuid.uuid4().hex)
        try:
            with open(tmp, "wb") as f:
                f.write(jpg)
            RF["busca"].stdin.write(json.dumps({"img": tmp}) + "\n")
            RF["busca"].stdin.flush()
            linha = RF["busca"].stdout.readline()
        finally:
            try:
                os.remove(tmp)   # a selfie não fica guardada
            except OSError:
                pass
        if not linha:
            rf_parar("busca")
            raise RuntimeError("o reconhecimento parou; tente de novo")
        r = json.loads(linha)
    if r.get("erro"):
        raise RuntimeError(r["erro"])
    if r.get("sem_rosto"):
        return {"sem_rosto": True}
    nums = numeracao(baile)
    br = pastas(baile)["brutos"]

    def vid(x):
        n = nums.get(nfc(x["arquivo"]))
        if not n:
            return None
        try:
            hora = time.strftime("%H:%M", time.localtime(os.path.getmtime(os.path.join(br, x["arquivo"]))))
        except OSError:
            hora = ""
        return {"num": n, "arquivo": nfc(x["arquivo"]), "hora": hora, "sim": x["sim"]}
    fortes = [v for v in map(vid, r.get("fortes") or []) if v]
    talvez = [v for v in map(vid, r.get("talvez") or []) if v]
    return {"fortes": fortes, "talvez": talvez}


# ---------------------------------------------------------------- telão numa outra tela (15/12/2026)
# O editor lista as telas do Mac e abre o telão direto em tela cheia na tela escolhida (TV), numa janela própria do
# Chrome (perfil "Telao", --kiosk). Tudo é operado pelo editor: a janela do telão consulta /api/telao/ping a cada
# 0,6 s, recebe ajustes e comandos e devolve o que está passando. Ajustes do telão ficam no config.json (antes
# ficavam no navegador) e, os do baile (link, preços, fonte, tirados), no ajustes.json do baile.
TELAO_PADRAO = {"formato": "horizontal", "lado": "esq", "oferta": True, "seg": 20,
                "frase": "Fale com a nossa equipe e garanta o seu código",
                "escalas": {"logo": 0.65, "texto": 0.85, "qr": 1, "painel": 1.16, "marca": 0.75, "num": 1.8},
                "tela": "", "migrado": False}
LIM_ESCALAS = {"logo": (0.5, 1.8), "texto": (0.6, 1.6), "qr": (0.6, 1.8), "painel": (0.75, 1.35), "marca": (0.5, 2),
               "num": (0.6, 2.2)}
TELAO = {"proc": None, "cafe": None, "tela": None, "baile": "", "status": {}, "visto": 0.0,
         "cmd": {"id": 0, "acao": "", "num": None}, "aberto_em": 0.0}
TRAVA_TELAO = threading.Lock()
CACHE_TELAS = {"t": 0.0, "v": []}
JXA_TELAS = r"""ObjC.import("AppKit");
var s = $.NSScreen.screens, out = [];
for (var i = 0; i < s.count; i++) {
  var sc = s.objectAtIndex(i), f = sc.frame, nome = "", id = i, emb = false;
  try { nome = ObjC.unwrap(sc.localizedName) || ""; } catch (e) {}
  try { id = ObjC.unwrap(sc.deviceDescription.objectForKey("NSScreenNumber")); } catch (e) {}
  try { ObjC.import("CoreGraphics"); emb = !!$.CGDisplayIsBuiltin(id); } catch (e) {}
  out.push({id: id, nome: nome, x: f.origin.x, y: f.origin.y, w: f.size.width, h: f.size.height,
            escala: sc.backingScaleFactor, integrada: emb});
}
JSON.stringify(out);"""


def cfg_telao():
    t = json.loads(json.dumps(TELAO_PADRAO))
    for k, v in (config().get("telao") or {}).items():
        if k == "escalas" and isinstance(v, dict):
            t["escalas"].update(v)
        elif k in t:
            t[k] = v
    return t


def salvar_cfg_telao(novos):
    c = config()
    t = cfg_telao()
    if novos.get("formato") in ("horizontal", "vertical"):
        t["formato"] = novos["formato"]
    if novos.get("lado") in ("esq", "dir"):
        t["lado"] = novos["lado"]
    if "oferta" in novos:
        t["oferta"] = bool(novos["oferta"])
    if "seg" in novos:
        t["seg"] = max(5, min(120, int(float(novos["seg"] or 20))))
    if "frase" in novos:
        t["frase"] = str(novos["frase"] or "")[:80]
    if "tela" in novos:
        t["tela"] = str(novos["tela"] or "")[:120]
    if isinstance(novos.get("escalas"), dict):
        for k, (lo, hi) in LIM_ESCALAS.items():
            if k in novos["escalas"]:
                t["escalas"][k] = round(max(lo, min(hi, float(novos["escalas"][k]))), 3)
    if novos.get("migrado"):
        t["migrado"] = True
    c["telao"] = t
    salvar_config(c)
    return t


def listar_telas(forcar=False):
    """Telas ligadas ao Mac, em coordenadas de janela (origem no canto superior esquerdo da tela principal)."""
    if not forcar and time.time() - CACHE_TELAS["t"] < 1.5:
        return CACHE_TELAS["v"]
    bruto = []
    if os.environ.get("EDITOR_TELAS_TESTE"):
        bruto = json.loads(os.environ["EDITOR_TELAS_TESTE"])
    elif EH_MAC:
        try:
            r = subprocess.run(["osascript", "-l", "JavaScript", "-e", JXA_TELAS], capture_output=True, text=True,
                               timeout=6)
            bruto = json.loads(r.stdout.strip() or "[]")
        except Exception as e:
            registrar("não consegui ler as telas: %s" % e)
    telas = []
    if bruto:
        h0 = bruto[0]["h"]
        for i, t in enumerate(bruto):
            nome = str(t.get("nome") or "").strip()
            integrada = bool(t.get("integrada")) or bool(re.search(r"built-in|integrad|interna", nome, re.I))
            if not nome:
                nome = "Tela do Mac" if integrada else "Tela %d" % (i + 1)
            esc = float(t.get("escala") or 1)
            telas.append({"id": str(t.get("id", i)), "nome": nome, "w": int(t["w"]), "h": int(t["h"]),
                          "px_w": int(round(t["w"] * esc)), "px_h": int(round(t["h"] * esc)),
                          "left": int(t["x"]), "top": int(h0 - (t["y"] + t["h"])), "principal": i == 0,
                          "integrada": integrada})
    CACHE_TELAS.update(t=time.time(), v=telas)
    return telas


def achar_chrome():
    if os.environ.get("EDITOR_CHROME"):
        return os.environ["EDITOR_CHROME"]
    for app, exe in (("Google Chrome", "Google Chrome"), ("Chromium", "Chromium"), ("Microsoft Edge", "Microsoft Edge"),
                     ("Brave Browser", "Brave Browser")):
        for base in ("/Applications", os.path.join(HOME, "Applications")):
            c = os.path.join(base, app + ".app", "Contents", "MacOS", exe)
            if os.path.isfile(c):
                return c
    return ""


class ProcPid:
    """Processo do Chrome aberto pelo "open" do Mac (não é filho do editor): mesmo jeito de usar que o Popen."""
    def __init__(self, pid):
        self.pid = pid

    def poll(self):
        try:
            os.kill(self.pid, 0)
            return None
        except OSError:
            return 0

    def terminate(self):
        try:
            os.kill(self.pid, signal.SIGTERM)
        except OSError:
            pass

    def kill(self):
        try:
            os.kill(self.pid, signal.SIGKILL)
        except OSError:
            pass

    def wait(self, limite=None):
        fim = time.time() + (limite or 30)
        while time.time() < fim:
            if self.poll() is not None:
                return 0
            time.sleep(0.2)
        raise subprocess.TimeoutExpired("chrome", limite)


def pid_chrome(perfil):
    """PID do processo principal do Chrome do telão (o que tem o perfil do telão e não é Helper)."""
    try:
        r = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True, timeout=5)
    except Exception:
        return None
    for linha in r.stdout.splitlines():
        partes = linha.strip().split(None, 1)
        if len(partes) == 2 and ("--user-data-dir=" + perfil) in partes[1] and "Helper" not in partes[1]:
            return int(partes[0])
    return None


def telao_vivo():
    p = TELAO["proc"]
    rodando = p is not None and p.poll() is None
    return rodando or time.time() - TELAO["visto"] < 4


def fechar_telao():
    comando_telao("fechar")   # janela avulsa (aberta sem o Chrome) também fecha
    with TRAVA_TELAO:
        for k in ("proc", "cafe"):
            p = TELAO[k]
            if p is not None and p.poll() is None:
                try:
                    p.terminate()
                    p.wait(4)
                except Exception:
                    try:
                        p.kill()
                    except Exception:
                        pass
            TELAO[k] = None
        # Chrome do telão que ficou aberto de uma tentativa anterior (ex.: preso atrás de um aviso do Mac)
        if EH_MAC:
            for _ in range(10):
                pid = pid_chrome(os.path.join(CONF_DIR, "Telao"))
                if not pid:
                    break
                try:
                    os.kill(pid, signal.SIGTERM)
                except OSError:
                    break
                time.sleep(0.5)
        TELAO.update(tela=None, status={}, visto=0.0, fechado_em=time.time())


def abrir_telao(tela_id, baile):
    t = next((x for x in listar_telas(True) if str(x["id"]) == str(tela_id)), None)
    if not t:
        raise RuntimeError("Essa tela não está mais conectada. Confira o cabo da TV.")
    chrome = achar_chrome()
    if not chrome:
        raise RuntimeError("Para abrir o telão direto na TV é preciso ter o Google Chrome instalado neste Mac.")
    fechar_telao()
    porta = SERVIDOR["s"].server_address[1] if SERVIDOR.get("s") else 8765
    url = "http://127.0.0.1:%d/telao?modo=tela&baile=%s" % (porta, quote(baile))
    perfil = os.path.join(CONF_DIR, "Telao")
    os.makedirs(perfil, exist_ok=True)
    flags = ["--user-data-dir=" + perfil, "--no-first-run", "--no-default-browser-check", "--disable-sync",
             "--use-mock-keychain", "--disable-search-engine-choice-screen", "--disable-default-apps",
             "--autoplay-policy=no-user-gesture-required", "--disable-session-crashed-bubble",
             "--hide-crash-restore-bubble", "--noerrdialogs", "--disable-translate", "--disable-features=Translate",
             "--window-position=%d,%d" % (t["left"], t["top"]), "--window-size=%d,%d" % (t["w"], t["h"]),
             "--kiosk", "--app=" + url]
    app = chrome.split("/Contents/MacOS/")[0] if "/Contents/MacOS/" in chrome else ""
    with TRAVA_TELAO:
        if EH_MAC and app.endswith(".app") and not os.environ.get("EDITOR_CHROME"):
            # abre pelo caminho normal do Mac (LaunchServices), igual à janela do editor: rodar o binário do Chrome
            # direto fazia o Mac mostrar um aviso e o telão não abria (15/12/2026). --use-mock-keychain: o perfil novo
            # não pede acesso às Chaves. As mensagens do Chrome vão para "Editor de Bailes - telão.log".
            logc = os.path.join(HOME, "Library", "Logs", "Editor de Bailes - telão.log")
            with open(logc, "a") as f:
                f.write("--- %s abrindo em %s ---\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), t["nome"]))
            r = subprocess.run(["open", "-n", "-a", app, "--stdout", logc, "--stderr", logc, "--args"] + flags,
                               capture_output=True, text=True, timeout=20)
            if r.returncode != 0:
                registrar("open do telão falhou: %s" % (r.stderr or r.stdout).strip())
                raise RuntimeError("O Mac não deixou abrir o Chrome do telão: %s" % (r.stderr or r.stdout).strip()[:200])
            pid = None
            for _ in range(40):
                pid = pid_chrome(perfil)
                if pid:
                    break
                time.sleep(0.25)
            if not pid:
                registrar("telão: o Chrome não ficou aberto (veja Editor de Bailes - telão.log)")
                raise RuntimeError("O Chrome do telão não ficou aberto. Se apareceu um aviso do Mac, permita e tente de novo.")
            TELAO["proc"] = ProcPid(pid)
        else:
            TELAO["proc"] = subprocess.Popen([chrome] + flags, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                             stderr=subprocess.DEVNULL, start_new_session=True)
        # a tela não apaga nem o Mac dorme enquanto o telão estiver aberto
        if EH_MAC and shutil.which("caffeinate"):
            TELAO["cafe"] = subprocess.Popen(["caffeinate", "-dims", "-w", str(TELAO["proc"].pid)],
                                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                             stderr=subprocess.DEVNULL)
        TELAO.update(tela=t, baile=baile, status={}, visto=0.0, aberto_em=time.time(), fechado_em=0.0)
    salvar_cfg_telao({"tela": t["nome"]})
    registrar("telão aberto em %s (%dx%d em %d,%d) para %s" % (t["nome"], t["w"], t["h"], t["left"], t["top"], baile))
    return estado_vivo()


def estado_telao(baile):
    a = ajustes(baile) if baile else dict(AJUSTES_PADRAO)
    try:
        pv = int(os.path.getmtime(os.path.join(pastas(baile)["rec"], "parceiro.png"))) if baile else 0
    except OSError:
        pv = 0
    aj = {k: a.get(k) for k in ("url_galeria", "preco_codigo", "preco_cheio", "telao_fonte", "telao_fora")}
    aj["parceiro_v"] = pv
    return {"cfg": cfg_telao(), "aj": aj, "cmd": TELAO["cmd"], "pedido": CONTROLE["pedido"]}


def estado_vivo():
    t = TELAO["tela"]
    return {"vivo": telao_vivo(), "tela": t, "baile": TELAO["baile"] if telao_vivo() else "",
            "status": TELAO["status"] if time.time() - TELAO["visto"] < 4 else {},
            "respondendo": time.time() - TELAO["visto"] < 4, "aberto_em": TELAO["aberto_em"],
            "chrome": bool(achar_chrome()), "ipad": time.time() - CONTROLE.get("ipad_visto", 0) < 20}


def comando_telao(acao, num=None):
    if acao not in ("pausar", "proximo", "anterior", "tocar", "recarregar", "fechar"):
        raise RuntimeError("Comando desconhecido")
    c = TELAO["cmd"]
    TELAO["cmd"] = {"id": c["id"] + 1, "acao": acao, "num": int(num) if num not in (None, "") else None,
                    "quando": time.time()}
    return {"ok": True, "respondendo": time.time() - TELAO["visto"] < 4}


def estado_baile(baile):
    p = preparar_recursos(baile)
    nums = numeracao(baile)
    lista = []
    for a in arquivos_brutos(baile):
        cam = os.path.join(p["brutos"], a)
        n = nums.get(nfc(a), 0)
        try:
            inf = info_video(cam)
        except Exception:
            inf = {"duracao": 0, "largura": 0, "altura": 0, "codec": "", "bits": 8}
        f, pv = saida(baile, n, "final"), saida(baile, n, "previa")
        lista.append({
            "arquivo": nfc(a), "num": n, "bytes": os.path.getsize(cam), "duracao": inf["duracao"],
            "deitado": inf["largura"] > inf["altura"], "codec": inf["codec"], "bits": inf["bits"],
            "final": os.path.isfile(f) and os.path.getsize(f) > 0,
            "previa": os.path.isfile(pv) and os.path.getsize(pv) > 0,
        })
    lista.sort(key=lambda x: x["num"])
    idt = identidade(baile)
    idt["exemplo"] = os.path.basename(saida(baile, 999, "final")).replace("999", "01")
    return {"nome": baile, "caminho": p["baile"], "ajustes": ajustes(baile), "brutos": lista, "identidade": idt,
            "versao_recursos": versao_recursos(baile)}


def versao_recursos(baile):
    p = pastas(baile)
    v = 0
    for arq in ("logos-baixo.png", "previa.png"):
        try:
            v += int(os.path.getmtime(os.path.join(p["rec"], arq)))
        except OSError:
            pass
    return v


def resumo_baile(baile):
    """Para a tela inicial: data, nome, se a aparência já foi aprovada e quantos brutos/prontos."""
    try:
        aj = ler_json(os.path.join(pastas(baile)["rec"], "ajustes.json"), {})
        idt = identidade(baile)
        nome = re.sub(r"^\d{4}-\d{2}-\d{2}\s+", "", baile)
        brutos = arquivos_brutos(baile)
        return {"nome": nome, "data": idt["data_baile"], "aprovada": bool(aj.get("aparencia_aprovada")),
                "brutos": len(brutos), "drive": bool(aj.get("destino_drive"))}
    except Exception:
        return {"nome": baile, "data": "", "aprovada": False, "brutos": 0, "drive": False}


def criar_baile(nome, data):
    nome = re.sub(r"[/:]", "-", (nome or "").strip())
    if not nome:
        raise ValueError("Dê um nome ao baile")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", data or ""):
        raise ValueError("Data inválida")
    pasta = "%s %s" % (data, nome)
    b = os.path.join(pasta_bailes(), pasta)
    novo = not os.path.isdir(b)
    for s in ESTRUTURA:
        os.makedirs(os.path.join(b, s), exist_ok=True)
    preparar_recursos(pasta)
    if novo and listar_efeitos():   # baile novo já nasce com o Film Burn ligado (o banco de efeitos é do programa todo)
        salvar_ajustes(pasta, {"efeito_ativo": True})
    return pasta


# ---------------------------------------------------------------- filtros de vídeo
def giro(inf, aj):
    if inf["largura"] > inf["altura"]:
        return {"direita": "transpose=1,", "esquerda": "transpose=2,"}.get(aj["girar"], "")
    return ""


def cadeia(origem, W, H, aj, idx_logo, idx_previa, nome, fade=True, fmt="yuv420p", fino=False, pl=None, fps=30):
    """Filtro para uma saída W x H: logos embaixo e (opcional) PNG da prévia por cima."""
    lw = max(2, int(W * aj["logo_largura"] / 100) // 2 * 2)
    mb = int(H * aj["logo_margem"] / 100)
    sf = ":flags=lanczos" if fino else ""
    f = "[%s]scale=%d:%d:force_original_aspect_ratio=decrease%s,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,setsar=1[v%s];" % (
        origem, W, H, sf, W, H, nome)
    if aj.get("logos_modo") == "quadro":
        # PNG pronto: é o quadro 9:16 inteiro, já com as logos no lugar. Só ajusta ao tamanho do vídeo (sem cortar nem
        # mudar a posição; se não for 9:16, cabe inteiro e centralizado)
        f += ("[%s]format=rgba,scale=%d:%d:force_original_aspect_ratio=decrease%s,pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black@0,"
              "colorchannelmixer=aa=%.3f[l%s];") % (idx_logo, W, H, sf, W, H, aj["logo_opacidade"], nome)
        f += "[v%s][l%s]overlay=0:0[a%s]" % (nome, nome, nome)
    else:
        f += "[%s]scale=%d:-1%s,format=rgba,colorchannelmixer=aa=%.3f[l%s];" % (idx_logo, lw, sf, aj["logo_opacidade"], nome)
        f += "[v%s][l%s]overlay=(W-w)/2:H-h-%d[a%s]" % (nome, nome, mb, nome)
    if idx_previa is not None:
        fd = ",fade=t=in:st=%.3f:d=%.3f:alpha=1" % (aj["previa_inicio"], max(0.01, aj["previa_fade"])) if fade else ""
        f += ";[%s]scale=%d:%d,format=rgba,colorchannelmixer=aa=%.3f%s[p%s]" % (
            idx_previa, W, H, aj["previa_opacidade"], fd, nome)
        f += ";[a%s][p%s]overlay=0:0:shortest=1[q%s]" % (nome, nome, nome)
    else:
        f += ";[a%s]null[q%s]" % (nome, nome)
    if pl:
        f += ";" + brancos("q" + nome, "r" + nome, W, H, fps, pl, nome) + ";[r%s]format=%s[o%s]" % (nome, fmt, nome)
    else:
        f += ";[q%s]format=%s[o%s]" % (nome, fmt, nome)
    return f


TAMANHOS = {"final": (1080, 1920), "previa": (720, 1280)}


def tamanho(tipo, aj):
    if tipo == "final" and aj.get("qualidade") == "maxima":
        return (2160, 3840)
    return TAMANHOS[tipo]


# ---------------------------------------------------------------- efeito de entrada e saída (Film Burn / Light Leak)
# Banco da equipe em Application Support/Editor de Bailes/Efeitos (vídeos com a luz sobre fundo preto). Cada vídeo do
# baile ganha um efeito sorteado pelo número (reeditar o mesmo número dá o mesmo efeito), na entrada e na saída.
# O brilho do próprio efeito vira a transparência: o preto some e só a luz aparece por cima (antes das logos).
EFEITOS_DIR = os.path.join(CONF_DIR, "Efeitos")


def listar_efeitos():
    try:
        return sorted(nfc(n) for n in os.listdir(EFEITOS_DIR)
                      if n.lower().endswith(VIDEO_EXT) and not n.startswith("."))
    except OSError:
        return []


def tem_som(caminho):
    return bool(info_video(caminho).get("audio"))


def caminho_efeito(nome):
    nome = os.path.basename(nfc(nome or ""))
    for n in os.listdir(EFEITOS_DIR) if os.path.isdir(EFEITOS_DIR) else []:
        if nfc(n) == nome:
            return os.path.join(EFEITOS_DIR, n)
    return ""


def efeito_do_video(baile, num, aleatorio=False):
    """Caminho do efeito deste vídeo (ou "" se o efeito está desligado ou o banco está vazio)."""
    aj = ajustes(baile)
    lista = listar_efeitos()
    if not aj.get("efeito_ativo") or not lista:
        return ""
    if aleatorio:
        import random
        return caminho_efeito(random.choice(lista))
    i = int(hashlib.md5(("%s|%s" % (nfc(baile), num)).encode("utf-8")).hexdigest(), 16) % len(lista)
    return caminho_efeito(lista[i])


def mini_efeito(nome):
    """Quadro do meio do efeito (onde a luz costuma estar mais forte), 360 px, com cache."""
    cam = caminho_efeito(nome)
    if not cam:
        raise FileNotFoundError("efeito não encontrado")
    st = os.stat(cam)
    out = os.path.join(tempfile.gettempdir(), "editor-efeito-%s.jpg" % hashlib.md5(
        ("%s|%d|%d" % (cam, st.st_size, int(st.st_mtime))).encode("utf-8")).hexdigest())
    if not os.path.isfile(out):
        dur = info_video(cam)["duracao"] or 2
        r = subprocess.run([FFMPEG, "-nostdin", "-loglevel", "error", "-y", "-ss", "%.2f" % (dur * 0.4), "-i", cam,
                            "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "4", out], capture_output=True, timeout=60)
        if r.returncode != 0 or not os.path.isfile(out):
            raise RuntimeError("não consegui ler o efeito")
    with open(out, "rb") as f:
        return f.read()


def adicionar_efeitos(caminhos):
    os.makedirs(EFEITOS_DIR, exist_ok=True)
    feitos = []
    for c in caminhos:
        c = c.strip()
        if c and os.path.isfile(c) and c.lower().endswith(VIDEO_EXT):
            destino = os.path.join(EFEITOS_DIR, os.path.basename(c))
            if os.path.abspath(c) != os.path.abspath(destino):
                shutil.copy2(c, destino)
            feitos.append(nfc(os.path.basename(c)))
    return feitos


def remover_efeito(nome):
    """Tira o efeito do banco sem apagar: vai para Efeitos/Removidos (dá para voltar arrastando de lá)."""
    cam = caminho_efeito(nome)
    if not cam:
        raise FileNotFoundError("efeito não encontrado")
    d = os.path.join(EFEITOS_DIR, "Removidos")
    os.makedirs(d, exist_ok=True)
    alvo = os.path.join(d, os.path.basename(cam))
    if os.path.exists(alvo):
        b, x = os.path.splitext(os.path.basename(cam))
        alvo = os.path.join(d, "%s (%d)%s" % (b, int(time.time()), x))
    shutil.move(cam, alvo)
    return listar_efeitos()


def escolher_efeitos():
    if not EH_MAC:
        raise RuntimeError("Só funciona no Mac")
    script = ('activate\nset l to choose file with prompt "Escolha os efeitos (Film Burn / Light Leak, luz sobre fundo preto)" '
              'of type {"public.movie"} with multiple selections allowed\nset t to ""\n'
              'repeat with f in l\nset t to t & POSIX path of f & linefeed\nend repeat\nreturn t')
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    return [x for x in r.stdout.splitlines() if x.strip()] if r.returncode == 0 else []


def entradas_efeito(caminho, aj, dur_video):
    """O Film Burn entra uma vez só (vídeo + som); o filtro divide em entrada, entrada rápida e saída."""
    return ["-i", caminho], plano_efeito(caminho, aj, dur_video)


def plano_efeito(caminho, aj, T):
    """Linha do tempo da transição (pedido da Aresta, 15/12/2026):
    entrada = tela toda branca que some junto com o 1º burn (velocidade normal) + o mesmo burn de novo, bem rápido;
    saída = o burn passa no fim e o vídeo termina em branco total (loop com o próximo vídeo do player)."""
    e = float(info_video(caminho).get("duracao") or 0.7)
    e = max(0.2, min(e, 3.0, T / 3.0))
    rap = 2.2                                     # velocidade da 2ª passada (rápida)
    p1 = min(max(e, 0.8), T / 3.0)                # 1ª passada: o burn inteiro; os mais curtos que 0,8 s ficam um pouco mais lentos
    v1 = e / p1
    D = float(aj.get("efeito_dur") or 2.0)        # duração total desejada da entrada
    h = max(0.15, min(1.0, D - p1 - e / rap))     # branco parado no começo
    if h + p1 + e / rap > T / 2:
        h = 0.1
    return {"e": e, "rap": rap, "v1": v1, "d1": p1, "h": h, "p1": h, "p2": h + p1, "saida": max(0.0, T - p1),
            "fim_branco": 0.2, "T": T}


def filtro_efeito(entrada, saida, idx, aj, inf, W, H, pl):
    """Burns por cima de [entrada] (o brilho do burn vira a transparência: o fundo escuro some e a luz fica) e as
    camadas de branco da entrada (some junto com o 1º burn) e da saída (cresce até a tela branca no último quadro)."""
    fps = inf.get("fps") or 30
    a = max(0.1, min(1.0, float(aj.get("efeito_intensidade") or 100) / 100.0))
    e, rap, T = pl["e"], pl["rap"], pl["T"]
    f = "[%d:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1,format=rgb24,split=3[eb0][eb1][eb2];" % (
        idx, W, H, W, H)
    for k, (vel, ini) in enumerate(((pl["v1"], pl["p1"]), (rap, pl["p2"]), (pl["v1"], pl["saida"]))):
        f += ("[eb%d]setpts=(PTS-STARTPTS)/%.3f+%.3f/TB,fps=%s,split[ec%d][em%d];"
              "[em%d]format=gray,lut=y='clip((val-38)*1.25,0,255)'[eg%d];"
              "[ec%d][eg%d]alphamerge,format=rgba,colorchannelmixer=aa=%.3f[ef%d];") % (
            k, vel, ini, fps, k, k, k, k, k, k, a, k)
    ov = "overlay=0:0:eof_action=pass:format=auto"
    f += "[%s][ef0]%s[ex0];[ex0][ef1]%s[ex1];[ex1][ef2]%s,trim=duration=%.3f[%s];" % (entrada, ov, ov, ov, T, saida)
    return f


def brancos(entrada, saida, W, H, fps, pl, nome):
    """Camadas de branco por cima de TUDO (logos e marca da prévia também): o vídeo começa e termina em branco puro."""
    dw = pl["h"] + pl["d1"]
    ds = max(0.1, pl["T"] - pl["saida"])
    ov = "overlay=0:0:eof_action=pass:format=auto"
    return ("color=c=white:s=%dx%d:r=%s:d=%.3f,format=rgba,fade=t=out:st=%.3f:d=%.3f:alpha=1[wa%s];"
            "color=c=white:s=%dx%d:r=%s:d=%.3f,format=rgba,fade=t=in:st=0:d=%.3f:alpha=1,setpts=PTS-STARTPTS+%.3f/TB[wz%s];"
            "[%s][wa%s]%s[wy%s];[wy%s][wz%s]%s,trim=duration=%.3f[%s]") % (
        W, H, fps, dw, pl["h"], pl["d1"], nome,
        W, H, fps, ds + 0.5, max(0.05, ds - pl["fim_branco"]), pl["saida"], nome,
        entrada, nome, ov, nome, nome, nome, ov, pl["T"], saida)


def filtro_som_efeito(idx, aj, inf, pl, n):
    """Som do Film Burn nas mesmas três passadas, misturado ao áudio do baile. Saídas [ax0]..[ax(n-1)]."""
    vol = max(0.0, float(aj.get("efeito_som") if aj.get("efeito_som") is not None else 150) / 100.0)
    T = pl["T"]
    ms = lambda t: int(round(t * 1000))
    f = "[%d:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=%.3f,asplit=3[sa0][sa1][sa2];" % (idx, vol)
    f += "[sa0]atempo=%.3f,adelay=%d:all=1[sb0];" % (max(0.5, pl["v1"]), ms(pl["p1"]))
    f += "[sa1]atempo=%.3f,adelay=%d:all=1[sb1];" % (min(2.0, pl["rap"]), ms(pl["p2"]))
    f += "[sa2]atempo=%.3f,adelay=%d:all=1[sb2];" % (max(0.5, pl["v1"]), ms(pl["saida"]))
    if inf.get("audio", True):
        f += "[0:a]aformat=sample_rates=48000:channel_layouts=stereo[sbase];"
    else:
        f += "anullsrc=r=48000:cl=stereo,atrim=duration=%.3f[sbase];" % T
    f += "[sbase][sb0][sb1][sb2]amix=inputs=4:duration=first:normalize=0,alimiter=limit=0.95:level=0,atrim=duration=%.3f" % T
    f += (",asplit=%d" % n + "".join("[ax%d]" % i for i in range(n))) if n > 1 else "[ax0]"
    return f


def montar_filtro(inf, aj, saidas, fade=True, fmt="yuv420p", efeito=None):
    """Uma leitura do bruto, duas saídas: o vídeo 4K é decodificado uma vez só."""
    g = giro(inf, aj)
    n = len(saidas)
    fino = "final" in saidas and aj.get("qualidade") in ("alta", "maxima")
    BW, BH = tamanho("final", aj) if "final" in saidas else (1080, 1920)
    sf = ":flags=lanczos" if fino else ""
    # reduz o 4K uma vez só (1080x1920, ou 4K na qualidade máxima), aplica a cor ali e então divide em final e prévia
    f = "[0:v]%sscale=%d:%d:force_original_aspect_ratio=decrease%s,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,setsar=1[base];" % (
        g, BW, BH, sf, BW, BH)
    f += filtro_cor(aj, "base", "cor", fino=fino) + ";"
    if efeito:   # {"idx": nº da entrada do efeito, "pl": plano_efeito()}
        f += filtro_efeito("cor", "cor2", efeito["idx"], aj, inf, BW, BH, efeito["pl"])
    f += ("[cor2]" if efeito else "[cor]") + (("split=%d" % n) + "".join("[s%d]" % i for i in range(n)) + ";" if n > 1 else "null[s0];")
    f += "[1:v]" + (("split=%d" % n) + "".join("[lg%d]" % i for i in range(n)) if n > 1 else "null[lg0]") + ";"
    partes = []
    for i, tipo in enumerate(saidas):
        W, H = tamanho(tipo, aj)
        partes.append(cadeia("s%d" % i, W, H, aj, "lg%d" % i, "2:v" if tipo == "previa" else None, str(i), fade, fmt,
                             fino and tipo == "final", efeito["pl"] if efeito else None, inf.get("fps") or 30))
    if efeito and efeito.get("som"):
        partes.append(filtro_som_efeito(efeito["idx"], aj, inf, efeito["pl"], n))
    return f + ";".join(partes)


def mapa_audio(efeito, i):
    """Áudio da saída i: o mix com o som do Film Burn ou o áudio original."""
    return ["-map", "[ax%d]" % i] if efeito and efeito.get("som") else ["-map", "0:a?"]


# ---------------------------------------------------------------- fila
FILA = []
TRAVA = threading.Lock()
EVENTO = threading.Event()
ATUAL = {"proc": None, "job": None}
ULTIMO_ACESSO = [time.time()]


def job_publico(j):
    return {k: j.get(k) for k in ("id", "baile", "arquivo", "num", "saidas", "estado", "etapa", "pct", "eta",
                                  "velocidade", "erro", "criado", "inicio", "fim", "duracao", "galeria", "galeria_info")}


def adicionar(baile, arquivos, saidas, refazer):
    saidas = [s for s in ("final", "previa") if s in saidas]
    if not saidas:
        raise ValueError("Escolha final e/ou prévia")
    nums = numeracao(baile)
    novos = []
    with TRAVA:
        ativos = {(j["baile"], j["arquivo"]) for j in FILA if j["estado"] in ("aguardando", "editando", "preparando", "copiando")}
        for a in arquivos:
            a = nfc(a)
            if "/" in a or (baile, a) in ativos:
                continue
            j = {"id": uuid.uuid4().hex[:10], "baile": baile, "arquivo": a, "num": nums.get(a, 0), "saidas": saidas,
                 "refazer": bool(refazer), "estado": "aguardando", "etapa": "Na fila", "pct": 0.0, "eta": None,
                 "velocidade": None, "erro": "", "criado": time.time(), "inicio": None, "fim": None, "duracao": 0,
                 "cancelar": False}
            FILA.append(j)
            novos.append(j["id"])
    EVENTO.set()
    return novos


def cancelar(jid):
    with TRAVA:
        for j in FILA:
            if j["id"] == jid or jid == "todos":
                if j["estado"] == "aguardando":
                    j["estado"], j["etapa"] = "cancelado", "Cancelado"
                elif j["estado"] in ("preparando", "editando", "copiando"):
                    j["cancelar"] = True
        p = ATUAL["proc"]
        if p and ATUAL["job"] and (jid == "todos" or ATUAL["job"]["id"] == jid):
            try:
                p.terminate()
            except Exception:
                pass


def limpar():
    with TRAVA:
        FILA[:] = [j for j in FILA if j["estado"] in ("aguardando", "preparando", "editando", "copiando")]


def rodar_ffmpeg(j, cmd, dur):
    """Roda o FFmpeg lendo o progresso; devolve (ok, mensagem de erro)."""
    log = os.path.join(CONF_DIR, "ultimo-erro.txt")
    os.makedirs(CONF_DIR, exist_ok=True)
    with open(log, "w") as ferr:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=ferr, stdin=subprocess.DEVNULL, text=True)
        ATUAL["proc"] = p
        t0 = time.time()
        for linha in p.stdout:
            linha = linha.strip()
            if linha.startswith("out_time_us=") or linha.startswith("out_time_ms="):
                try:
                    us = int(linha.split("=", 1)[1])
                except ValueError:
                    continue
                if dur > 0 and us > 0:
                    pct = min(99.5, us / 1e6 / dur * 100)
                    j["pct"] = round(pct, 1)
                    gasto = time.time() - t0
                    if pct > 1:
                        j["eta"] = round(gasto * (100 - pct) / pct)
            elif linha.startswith("speed="):
                v = linha.split("=", 1)[1].strip().rstrip("x")
                try:
                    j["velocidade"] = round(float(v), 2)
                except ValueError:
                    pass
        p.wait()
        ATUAL["proc"] = None
    if p.returncode == 0:
        return True, ""
    try:
        with open(log, "r", errors="replace") as f:
            txt = f.read().strip().splitlines()
        return False, (txt[-1] if txt else "FFmpeg terminou com erro %d" % p.returncode)[:300]
    except Exception:
        return False, "FFmpeg terminou com erro %d" % p.returncode


def processar(j):
    baile = j["baile"]
    p = preparar_recursos(baile)
    aj = ajustes(baile)
    bruto = os.path.join(p["brutos"], j["arquivo"])
    if not os.path.isfile(bruto):
        # o nome pode estar em outra normalização de acentos
        alvo = [a for a in arquivos_brutos(baile) if nfc(a) == j["arquivo"]]
        if not alvo:
            raise RuntimeError("O arquivo não está mais em 1. Brutos")
        bruto = os.path.join(p["brutos"], alvo[0])
    j["estado"], j["etapa"] = "preparando", "Lendo o vídeo"
    inf = info_video(bruto)
    j["duracao"] = inf["duracao"]
    j["num"] = numeracao(baile).get(j["arquivo"], j["num"])
    fazer = [s for s in j["saidas"] if j["refazer"] or not os.path.isfile(saida(baile, j["num"], s))]
    livre = espaco(p["finais"])
    if fazer and livre is not None and livre < SEM_ESPACO:
        raise RuntimeError("Pouco espaço no disco dos bailes (%.1f GB livres). Libere espaço e tente de novo." % (livre / GB))
    if fazer:
        nomes = {"final": "final", "previa": "prévia"}
        j["estado"], j["etapa"], j["pct"] = "editando", "Editando " + " + ".join(nomes[s] for s in fazer), 0.0
        tmps = {s: os.path.join(os.path.dirname(saida(baile, j["num"], s)),
                                ".%s.tmp.mp4" % os.path.basename(saida(baile, j["num"], s))[:-4]) for s in fazer}
        base = [FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-progress", "pipe:1", "-nostats"]
        ent = ["-i", bruto, "-i", os.path.join(p["rec"], "logos-baixo.png")]
        if "previa" in fazer:
            ent += ["-loop", "1", "-framerate", "30", "-i", os.path.join(p["rec"], "previa.png")]
        ef, efeito = efeito_do_video(baile, j["num"]), None
        if ef:
            idx = ent.count("-i")
            mais, pl = entradas_efeito(ef, aj, inf["duracao"])
            ent += mais
            efeito = {"idx": idx, "pl": pl, "som": tem_som(ef)}
            j["efeito"] = os.path.basename(ef)
        filtro = montar_filtro(inf, aj, fazer, efeito=efeito)
        outs = []
        for i, s in enumerate(fazer):
            outs += ["-map", "[o%d]" % i] + mapa_audio(efeito, i) + codificador(s, aj.get("qualidade", "rapido")) + [
                "-c:a", "aac", "-b:a", "192k" if s == "final" else "128k", "-movflags", "+faststart", tmps[s]]
        tentativas = [["-hwaccel", "videotoolbox"], []] if VT else [[]]
        ok, erro = False, ""
        for hw in tentativas:
            ok, erro = rodar_ffmpeg(j, base + hw + ent + ["-filter_complex", filtro] + outs, inf["duracao"])
            if ok or j["cancelar"]:
                break
        if not ok:
            for t in tmps.values():
                try:
                    os.remove(t)
                except OSError:
                    pass
            if j["cancelar"]:
                raise InterruptedError()
            raise RuntimeError(erro or "Erro no FFmpeg")
        for s, t in tmps.items():
            os.replace(t, saida(baile, j["num"], s))
    j["pct"] = 100.0
    destino = (aj.get("destino_drive") or "") if upload_ativo() else ""
    if destino:
        if not os.path.isdir(destino):
            raise RuntimeError("A pasta do Drive não foi encontrada: " + destino)
        j["estado"], j["etapa"], j["eta"] = "copiando", "Copiando para o Drive", None
        j["drive_arqs"] = {}
        for s in j["saidas"]:
            orig = saida(baile, j["num"], s)
            if not os.path.isfile(orig):
                continue
            d = os.path.join(destino, "Finais" if s == "final" else "Prévias")
            os.makedirs(d, exist_ok=True)
            alvo = os.path.join(d, os.path.basename(orig))
            j["drive_arqs"][s] = (orig, alvo)
            if j["refazer"] or not os.path.isfile(alvo) or os.path.getsize(alvo) != os.path.getsize(orig):
                shutil.copyfile(orig, alvo + ".copiando")
                os.replace(alvo + ".copiando", alvo)
    j["estado"] = "concluido"
    j["etapa"] = "Concluído" if fazer else "Já estava pronto"
    if destino and "final" in j["saidas"] and "previa" in j["saidas"]:
        j["galeria"], j["galeria_info"], j["tentativas"] = "subindo", "", 0
        threading.Thread(target=acompanhar_galeria, args=(j, aj.get("url_galeria") or ""), daemon=True).start()


SINCRONIZAR = "https://jlogxdjttufiiikiezfe.supabase.co/functions/v1/sincronizar-drive"


# Estado do upload no Google Drive para computador (macOS, File Provider): enviado, enviando, erro.
JXA_DRIVE = r'''ObjC.import("Foundation");
function run(argv) {
  var ks = {up: "NSURLUbiquitousItemIsUploadedKey", ing: "NSURLUbiquitousItemIsUploadingKey", err: "NSURLUbiquitousItemUploadingErrorKey"};
  return JSON.stringify(argv.map(function (p) {
    var u = $.NSURL.fileURLWithPath(p), r = {};
    for (var k in ks) {
      try { var ref = Ref(); u.getResourceValueForKeyError(ref, $(ks[k]), null); var v = ref[0];
        if (v && !v.isNil()) r[k] = k === "err" ? ObjC.unwrap(v.localizedDescription) : ObjC.unwrap(v); } catch (e) {}
    }
    return r;
  }));
}'''


def estado_drive(caminhos):
    """[{up, ing, err}] por arquivo, ou None se não der para saber (fora do Mac, erro do osascript)."""
    if not EH_MAC or not caminhos:
        return None
    try:
        js = os.path.join(CONF_DIR, "estado-drive.js")
        if not os.path.isfile(js) or open(js, encoding="utf-8").read() != JXA_DRIVE:
            with open(js, "w", encoding="utf-8") as f:
                f.write(JXA_DRIVE)
        r = subprocess.run(["osascript", "-l", "JavaScript", js] + list(caminhos), capture_output=True, text=True, timeout=20)
        out = json.loads(r.stdout or "null")
        return out if isinstance(out, list) and len(out) == len(caminhos) else None
    except Exception:
        return None


def recopiar(orig, alvo):
    """Copia de novo para a pasta do Drive: o Drive vê um arquivo novo e tenta subir outra vez."""
    shutil.copyfile(orig, alvo + ".copiando")
    os.replace(alvo + ".copiando", alvo)


def sincronizar_site():
    r = subprocess.run(["curl", "-fsS", "-m", "40", "-X", "POST", "-H", "Content-Type: application/json",
                        "-d", "{}", SINCRONIZAR], capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout or "{}")


MAX_TENTATIVAS = 4


def acompanhar_galeria(j, url_galeria, reenviar_ja=False):
    """Avisa o site que chegou vídeo no Drive e acompanha até ele aparecer na galeria.
    O Drive do Mac sobe o arquivo em segundo plano. Se um arquivo não chega (erro do Drive, como
    "Não foi possível comunicar com um aplicativo auxiliar", ou parado por tempo demais), copia de novo
    sozinho até MAX_TENTATIVAS vezes; depois disso a fila mostra "Tentar de novo"."""
    meu = uuid.uuid4().hex
    j["acomp"] = meu
    codigo = "%02d" % j["num"]
    alvo_url = url_galeria.rstrip("/").lower()
    arqs = j.get("drive_arqs") or {}
    nomes = {"final": "final (F. %s)" % codigo, "previa": "prévia (P. %s)" % codigo}
    enviado = {t: time.time() for t in arqs}

    def reenviar(t, motivo):
        orig, alvo = arqs[t]
        try:
            recopiar(orig, alvo)
        except Exception as e:
            registrar("reenvio falhou %s: %s" % (alvo, e))
            return
        j["tentativas"] = j.get("tentativas", 0) + 1
        enviado[t] = time.time()
        j["galeria"] = "reenviando"
        j["galeria_info"] = "%s O %s foi enviado de novo (%dª tentativa)." % (motivo, nomes[t], j["tentativas"] + 1)
        registrar("reenviado %s (%s)" % (alvo, motivo))

    esperas = (5, 15, 30, 40, 60, 60, 90, 120, 120, 180, 180, 240, 300, 300, 300, 600, 600)
    if not reenviar_ja:
        esperas = (20,) + esperas[2:]
    for n, espera in enumerate(esperas):
        time.sleep(espera)
        if j.get("acomp") != meu:
            return  # um "Tentar de novo" começou outro acompanhamento
        try:
            d = sincronizar_site()
        except Exception:
            j["galeria"], j["galeria_info"] = "sem_internet", ""
            continue
        ev = next((e for e in d.get("resumo", []) if not alvo_url or (e.get("url_galeria") or "").rstrip("/").lower() == alvo_url), None)
        if not ev:
            continue
        if codigo in (ev.get("publicados") or []):
            j["galeria"], j["galeria_info"] = "publicado", ""
            return
        if j.get("galeria") in ("sem_internet", "falhou"):
            j["galeria"], j["galeria_info"] = "subindo", ""
        no_drive = ev.get("no_drive")  # sem ele (leitura pulada), nesta rodada só vale o estado local
        tipos = list(arqs)
        local = estado_drive([arqs[t][1] for t in tipos]) or [{} for _ in tipos]
        for t, st in zip(tipos, local):
            if no_drive is not None and codigo in (no_drive.get("finais" if t == "final" else "previas") or []):
                continue  # o site já enxerga este arquivo
            if no_drive is None and not st.get("err") and not (reenviar_ja and n == 0):
                continue  # sem a leitura do site, só reenvia quando o Drive do Mac acusa erro
            if reenviar_ja and n == 0:
                if j.get("tentativas", 0) < MAX_TENTATIVAS + 3:
                    reenviar(t, "Pedido de novo envio.")
                continue
            orig = arqs[t][0]
            limite = 240 + (os.path.getsize(orig) if os.path.isfile(orig) else 0) / 1.5e6  # ~1,5 MB/s de upload
            if j.get("tentativas", 0) >= MAX_TENTATIVAS:
                continue
            if st.get("err") and time.time() - enviado[t] > 60:
                reenviar(t, "O Drive deu erro ao subir (%s)." % st["err"])
            elif not st.get("ing") and not st.get("up") and time.time() - enviado[t] > limite:
                reenviar(t, "O Drive não subiu o arquivo a tempo.")
            elif st.get("up") and time.time() - enviado[t] > limite + 300:
                reenviar(t, "O Drive diz que subiu, mas o arquivo não apareceu.")
    if j.get("acomp") == meu and j.get("galeria") != "publicado":
        j["galeria"] = "falhou"
        j["galeria_info"] = "Não chegou à galeria depois de %d tentativas. Confira o Google Drive no Mac (ícone na barra de menus) e toque em \"Tentar de novo\"." % (j.get("tentativas", 0) + 1)


def tentar_de_novo(jid):
    with TRAVA:
        j = next((x for x in FILA if x["id"] == jid), None)
    if not j or not j.get("drive_arqs"):
        raise ValueError("Esse vídeo não foi copiado para o Drive")
    j["galeria"], j["galeria_info"] = "reenviando", "Enviando de novo para o Drive…"
    threading.Thread(target=acompanhar_galeria, args=(j, ajustes(j["baile"]).get("url_galeria") or "", True), daemon=True).start()


def trabalhador():
    cafe = None
    while True:
        EVENTO.wait(2)
        EVENTO.clear()
        while True:
            with TRAVA:
                j = next((x for x in FILA if x["estado"] == "aguardando"), None)
            if not j:
                break
            if EH_MAC and cafe is None:
                try:
                    cafe = subprocess.Popen(["caffeinate", "-i"])  # não deixa o Mac dormir durante a fila
                except Exception:
                    cafe = None
            ATUAL["job"] = j
            j["inicio"] = time.time()
            try:
                processar(j)
            except InterruptedError:
                j["estado"], j["etapa"] = "cancelado", "Cancelado"
            except Exception as e:  # noqa
                j["estado"], j["etapa"], j["erro"] = ("cancelado", "Cancelado", "") if j["cancelar"] else (
                    "erro", "Erro", str(e))
            j["fim"], j["eta"] = time.time(), None
            ATUAL["job"] = None
        if cafe is not None:
            cafe.terminate()
            cafe = None
            if EH_MAC and any(x["estado"] == "concluido" and x["fim"] and time.time() - x["fim"] < 10 for x in FILA):
                avisar("Fila concluída", "Prévias e finais prontos.")


def avisar(titulo, texto):
    try:
        subprocess.Popen(["osascript", "-e", 'display notification "%s" with title "Editor de Bailes" subtitle "%s" sound name "Glass"' % (texto, titulo)])
    except Exception:
        pass


def fila_ocupada():
    return any(j["estado"] in ("aguardando", "preparando", "editando", "copiando") for j in FILA)


# ---------------------------------------------------------------- imagens
TRAVA_IMG = threading.Semaphore(2)


def miniatura(baile, arquivo):
    p = preparar_recursos(baile)
    alvo = [a for a in arquivos_brutos(baile) if nfc(a) == nfc(arquivo)]
    if not alvo:
        raise ValueError("Arquivo não encontrado")
    bruto = os.path.join(p["brutos"], alvo[0])
    st = os.stat(bruto)
    d = os.path.join(p["rec"], ".miniaturas")
    os.makedirs(d, exist_ok=True)
    jpg = os.path.join(d, "%s-%d-480.jpg" % (re.sub(r"[^\w.-]", "_", nfc(arquivo)), int(st.st_mtime)))
    if not os.path.isfile(jpg):
        with TRAVA_IMG:
            inf = info_video(bruto)
            t = min(3.0, max(0.0, inf["duracao"] / 3))
            hw = ["-hwaccel", "videotoolbox"] if VT else []
            subprocess.run([FFMPEG, "-nostdin", "-loglevel", "error", "-y"] + hw + ["-ss", "%.2f" % t, "-i", bruto,
                            "-frames:v", "1", "-vf", giro(inf, ajustes(baile)) + "scale=-2:480", "-q:v", "4", jpg],  # 480: o iPad mostra com zoom no rosto
                           timeout=120)
    with open(jpg, "rb") as f:
        return f.read()


def fonte_video(baile, arquivo):
    """Caminho do vídeo usado nos exemplos: um bruto de 1. Brutos ou, com arquivo "teste", o vídeo de teste."""
    p = preparar_recursos(baile)
    if arquivo == "teste":
        t = video_teste(baile)
        if not t:
            raise ValueError("Escolha um vídeo de teste")
        return t
    alvo = [a for a in arquivos_brutos(baile) if nfc(a) == nfc(arquivo)]
    if not alvo:
        raise ValueError("Arquivo não encontrado")
    return os.path.join(p["brutos"], alvo[0])


def quadro_base(baile, arquivo, t):
    """Um quadro do vídeo em 540x960 (guardado), base das miniaturas da galeria de filtros."""
    bruto = fonte_video(baile, arquivo)
    alvo = [os.path.basename(bruto)]
    st = os.stat(bruto)
    d = os.path.join(CONF_DIR, "quadros")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, hashlib.sha1(("%s|%s|%d|%s|1080" % (baile, alvo[0], st.st_size, t)).encode()).hexdigest()[:16] + ".png")
    if os.path.isfile(out):
        return out
    with TRAVAS_QUADRO.setdefault(out, threading.Lock()):  # vários pedidos do mesmo quadro: decodifica uma vez só
        if os.path.isfile(out):
            return out
        return gerar_quadro(bruto, baile, t, out)


TRAVAS_QUADRO = {}


def gerar_quadro(bruto, baile, t, out):
    inf = info_video(bruto)
    tt = max(0.0, min(float(t), max(0.0, inf["duracao"] - 0.5)))
    # 1080x1920: base das miniaturas de filtro E dos quadros de exemplo (o 4K é lido uma vez só por segundo escolhido)
    vf = "%sscale=1080:1920:force_original_aspect_ratio=decrease:flags=lanczos,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1" % giro(inf, ajustes(baile))
    for hw in ((["-hwaccel", "videotoolbox"], []) if VT else ([],)):
        r = subprocess.run([FFMPEG, "-nostdin", "-loglevel", "error", "-y"] + list(hw) + ["-ss", "%.2f" % tt, "-i", bruto,
                            "-vf", vf, "-frames:v", "1", out + ".tmp.png"], capture_output=True, text=True, timeout=120)
        if r.returncode == 0 and os.path.isfile(out + ".tmp.png"):
            os.replace(out + ".tmp.png", out)
            return out
    raise RuntimeError(((r.stderr or "").strip().splitlines() or ["o FFmpeg não gerou o quadro"])[-1][:300])


def miniatura_lut(baile, arquivo, t, lut):
    """O mesmo quadro com um filtro (e os ajustes de cor atuais), em 270x480."""
    base = quadro_base(baile, arquivo, t)
    aj = ajustes(baile)
    filtro = "[0:v]scale=270:480[m];" + filtro_cor(aj, "m", "c", lut=lut, rapido=False) + ";[c]format=yuvj420p[o]"
    r = subprocess.run([FFMPEG, "-nostdin", "-loglevel", "error", "-y", "-i", base, "-filter_complex", filtro,
                        "-map", "[o]", "-frames:v", "1", "-q:v", "4", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
                       capture_output=True, timeout=60)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError((r.stderr or b"").decode("utf-8", "replace").strip()[-300:] or "falhou")
    return r.stdout


def amostra(baile, arquivo, t, tipo, sem_cor=False):
    """Um quadro do vídeo com as logos (e a prévia já visível), com os ajustes atuais."""
    p = preparar_recursos(baile)
    aj = ajustes(baile)
    if sem_cor:
        aj.update(lut="", cor_brilho=0, cor_contraste=0, cor_saturacao=0, cor_temperatura=0, cor_exposicao=0, cor_sombras=0)
    # parte do quadro já decodificado (1080x1920, já em pé): trocar ajuste ou ver antes/depois não relê o 4K
    base = quadro_base(baile, arquivo, t)
    inf = {"largura": 1080, "altura": 1920, "duracao": 0}
    os.makedirs(CONF_DIR, exist_ok=True)
    out = os.path.join(tempfile.gettempdir(), "editor-amostra-%s.jpg" % uuid.uuid4().hex)  # um por pedido (vários ao mesmo tempo)
    ent = ["-i", base, "-i", os.path.join(p["rec"], "logos-baixo.png")]
    if tipo == "previa":
        ent += ["-loop", "1", "-framerate", "30", "-i", os.path.join(p["rec"], "previa.png")]
    filtro = montar_filtro(inf, aj, [tipo], fade=False, fmt="yuvj420p")
    erro = ""
    with TRAVA_IMG:
        for hw in ([],):  # a entrada é um PNG: não precisa do chip de vídeo
            r = subprocess.run([FFMPEG, "-nostdin", "-loglevel", "error", "-y"] + list(hw) + ent +
                               ["-filter_complex", filtro, "-map", "[o0]", "-frames:v", "1", "-q:v", "3", out],
                               capture_output=True, text=True, timeout=180)
            if r.returncode == 0 and os.path.isfile(out) and os.path.getsize(out) > 0:
                erro = ""
                break
            erro = ((r.stderr or "").strip().splitlines() or ["o FFmpeg não gerou a imagem"])[-1][:300]
    if erro:
        registrar("amostra falhou: " + erro)
        raise RuntimeError(erro)
    try:
        with open(out, "rb") as f:
            return f.read()
    finally:
        try:
            os.remove(out)
        except OSError:
            pass


# ---------------------------------------------------------------- vídeo de teste (etapa Aparência)
# Fica em "Recursos do editor/Teste": nunca entra em 1. Brutos, não ganha número, não vai para o Drive nem para o telão.
TESTE = {}          # baile -> {"estado", "pct", "erro", "inicio", "fim", "segundos", "proc", "ver", "copiando"}
AMOSTRA_S = 10      # segundos da amostra real (cobre o início da marca da prévia)


def pasta_teste(baile):
    d = os.path.join(pastas(baile)["rec"], "Teste")
    os.makedirs(d, exist_ok=True)
    return d


def video_teste(baile):
    try:
        d = os.path.join(pastas(baile)["rec"], "Teste")
        for n in sorted(os.listdir(d)):
            if n.lower().endswith(VIDEO_EXT) and not n.startswith((".", "Amostra ")):
                return os.path.join(d, n)
    except OSError:
        pass
    return None


def amostra_teste(baile, tipo):
    return os.path.join(pasta_teste(baile), "Amostra %s.mp4" % ("final" if tipo == "final" else "prévia"))


def estado_teste(baile):
    cam = video_teste(baile)
    t = TESTE.get(baile, {})
    out = {"arquivo": os.path.basename(cam) if cam else "", "copiando": t.get("copiando", False),
           "erro_copia": t.get("erro_copia", ""), "amostra": None, "info": None}
    if cam:
        try:
            inf = info_video(cam)
            out["info"] = {"duracao": inf["duracao"], "largura": inf["largura"], "altura": inf["altura"],
                           "bytes": os.path.getsize(cam), "codec": inf["codec"], "bits": inf["bits"]}
        except Exception:
            out["info"] = None
    am = {k: t.get(k) for k in ("estado", "pct", "erro", "segundos", "ver", "qualidade", "efeito")}
    if not am.get("estado"):  # o app foi reaberto: o tempo da última amostra fica guardado
        salvo = ler_json(os.path.join(pasta_teste(baile), "amostra.json"), {})
        for k in ("segundos", "ver", "qualidade"):
            am[k] = am.get(k) or salvo.get(k)
    am["final"] = os.path.isfile(amostra_teste(baile, "final"))
    am["previa"] = os.path.isfile(amostra_teste(baile, "previa"))
    if am.get("estado") or am["final"] or am["previa"]:
        out["amostra"] = am
    return out


def trocar_teste(baile, origem):
    """Copia o vídeo escolhido para a pasta de teste do baile (em segundo plano: arquivos 4K são grandes)."""
    if not origem or not os.path.isfile(origem) or not origem.lower().endswith(VIDEO_EXT):
        raise ValueError("Escolha um arquivo de vídeo (.mp4, .mov)")
    d = pasta_teste(baile)
    t = TESTE.setdefault(baile, {})
    if t.get("copiando") or t.get("estado") == "gerando":
        raise RuntimeError("Espere terminar o que está em andamento")
    t.update(copiando=True, erro_copia="")

    def copiar():
        try:
            for n in os.listdir(d):  # só um vídeo de teste por baile (as amostras antigas também saem)
                if n.lower().endswith(VIDEO_EXT):
                    os.remove(os.path.join(d, n))
            alvo = os.path.join(d, nfc(os.path.basename(origem)))
            shutil.copyfile(origem, alvo + ".copiando")
            os.replace(alvo + ".copiando", alvo)
            t.update(estado=None, pct=0, erro="", segundos=None)
        except Exception as e:
            t["erro_copia"] = str(e)[:300]
        finally:
            t["copiando"] = False
    threading.Thread(target=copiar, daemon=True).start()


def gerar_amostra_teste(baile):
    """Edita os primeiros AMOSTRA_S segundos do vídeo de teste como final e prévia, com a aparência atual.
    O tempo gasto mostra quanto cada vídeo vai levar nesta qualidade."""
    cam = video_teste(baile)
    if not cam:
        raise ValueError("Escolha um vídeo de teste")
    t = TESTE.setdefault(baile, {})
    if t.get("estado") == "gerando" or t.get("copiando"):
        raise RuntimeError("Já está gerando")
    p = preparar_recursos(baile)
    aj = ajustes(baile)
    inf = info_video(cam)
    dur = min(float(AMOSTRA_S), inf["duracao"] or AMOSTRA_S)
    saidas = ["final", "previa"]
    ef = efeito_do_video(baile, 0, aleatorio=True)   # a amostra sorteia um efeito a cada vez
    efeito, mais = None, []
    if ef:
        mais, pl = entradas_efeito(ef, aj, dur)
        efeito = {"idx": 3, "pl": pl, "som": tem_som(ef)}
    inf_a = dict(inf, duracao=dur)
    filtro = montar_filtro(inf_a, aj, saidas, efeito=efeito)
    tmps = {s: amostra_teste(baile, s)[:-4] + ".tmp.mp4" for s in saidas}
    base = [FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-progress", "pipe:1", "-nostats"]
    ent = ["-t", "%.2f" % dur, "-i", cam, "-i", os.path.join(p["rec"], "logos-baixo.png"),
           "-loop", "1", "-framerate", "30", "-i", os.path.join(p["rec"], "previa.png")] + mais
    outs = []
    for i, s in enumerate(saidas):
        outs += ["-map", "[o%d]" % i] + mapa_audio(efeito, i) + codificador(s, aj.get("qualidade", "rapido")) + [
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", tmps[s]]
    t.update(estado="gerando", pct=0, erro="", inicio=time.time(), segundos=None, qualidade=aj.get("qualidade", "alta"),
             efeito=os.path.basename(ef) if ef else "")

    def rodar():
        j = {"pct": 0, "eta": None, "velocidade": None}
        ok, erro = False, ""
        for hw in ([["-hwaccel", "videotoolbox"], []] if VT else [[]]):
            ok, erro = rodar_ffmpeg_teste(t, j, base + hw + ent + ["-filter_complex", filtro] + outs, dur)
            if ok or t.get("cancelar"):
                break
        if ok:
            for s, tmp in tmps.items():
                os.replace(tmp, amostra_teste(baile, s))
            t.update(estado="pronto", pct=100, segundos=round(time.time() - t["inicio"], 1), ver=int(time.time()))
            gravar_json(os.path.join(pasta_teste(baile), "amostra.json"),
                        {k: t.get(k) for k in ("segundos", "ver", "qualidade")})
        else:
            for tmp in tmps.values():
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            t.update(estado="erro" if not t.get("cancelar") else None, erro=erro or "Erro no FFmpeg")
        t["cancelar"] = False
    threading.Thread(target=rodar, daemon=True).start()


def rodar_ffmpeg_teste(t, j, cmd, dur):
    """Como rodar_ffmpeg, mas sem ocupar a fila de edição (a amostra pode rodar junto)."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
    t["proc"] = p
    for linha in p.stdout:
        if linha.startswith("out_time_us=") or linha.startswith("out_time_ms="):
            try:
                us = int(linha.strip().split("=", 1)[1])
                t["pct"] = round(min(99.0, us / 1e6 / max(0.1, dur) * 100), 1)
            except ValueError:
                pass
    err = p.stderr.read()
    p.wait()
    t["proc"] = None
    if p.returncode == 0:
        return True, ""
    return False, ((err or "").strip().splitlines() or ["FFmpeg terminou com erro %d" % p.returncode])[-1][:300]


def escolher_arquivo(prompt):
    if not EH_MAC:
        raise RuntimeError("Só funciona no Mac")
    script = 'activate\nPOSIX path of (choose file with prompt "%s" of type {"public.movie"})' % prompt.replace('"', "'")
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if r.returncode != 0:
        return ""
    return r.stdout.strip()


def escolher_pasta(prompt, inicial):
    if not EH_MAC:
        raise RuntimeError("Só funciona no Mac")
    script = 'activate\nPOSIX path of (choose folder with prompt "%s" default location POSIX file "%s")' % (
        prompt.replace('"', "'"), inicial.replace('"', ""))
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if r.returncode != 0:
        return ""
    return r.stdout.strip().rstrip("/")


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "EditorDeBailes/1.0"

    def log_message(self, *a):
        pass

    def responder(self, codigo, corpo, tipo="application/json; charset=utf-8", cache=False):
        if isinstance(corpo, (dict, list)):
            corpo = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        elif isinstance(corpo, str):
            corpo = corpo.encode("utf-8")
        try:
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "max-age=86400" if cache else "no-store")
            self.end_headers()
            self.wfile.write(corpo)
        except (BrokenPipeError, ConnectionResetError):
            pass  # a janela desistiu do pedido (ex.: trocou o exemplo antes de terminar)

    def video(self, q):
        baile = q.get("baile", "")
        if q.get("tipo") in ("amostra-final", "amostra-previa"):
            cam = amostra_teste(baile, q["tipo"][8:])
        elif q.get("tipo") == "teste":
            cam = video_teste(baile) or ""
        elif q.get("tipo") == "final":
            cam = saida(baile, int(q.get("num", "0")), "final")
        else:
            alvo = [a for a in arquivos_brutos(baile) if nfc(a) == nfc(q.get("arquivo", ""))]
            if not alvo:
                return self.erro("vídeo não encontrado", 404)
            cam = os.path.join(pastas(baile)["brutos"], alvo[0])
        if not os.path.isfile(cam):
            return self.erro("vídeo não encontrado", 404)
        total = os.path.getsize(cam)
        ini, fim = 0, total - 1
        faixa = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if faixa:
            if faixa.group(1):
                ini = int(faixa.group(1))
                if faixa.group(2):
                    fim = min(fim, int(faixa.group(2)))
            elif faixa.group(2):
                ini = max(0, total - int(faixa.group(2)))
            if ini > fim:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % total)
                self.end_headers()
                return None
        try:
            self.send_response(206 if faixa else 200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(fim - ini + 1))
            if faixa:
                self.send_header("Content-Range", "bytes %d-%d/%d" % (ini, fim, total))
            self.end_headers()
            with open(cam, "rb") as f:
                f.seek(ini)
                falta = fim - ini + 1
                while falta > 0:
                    bloco = f.read(min(1 << 20, falta))
                    if not bloco:
                        break
                    self.wfile.write(bloco)
                    falta -= len(bloco)
        except (BrokenPipeError, ConnectionResetError):
            pass
        return None

    def erro(self, e, codigo=400):
        self.responder(codigo, {"erro": str(e)})

    def selfie(self, n):
        if n > 8 * 1024 * 1024:
            return self.erro("Foto grande demais")
        try:
            d = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            jpg = base64.b64decode(d.get("imagem", "").split(",")[-1])
        except Exception:
            return self.erro("Foto inválida")
        if len(jpg) < 2000:
            return self.erro("Foto inválida")
        baile = rf_baile_atual()
        if not selfie_disponivel(baile):
            return self.erro("A busca por selfie não está disponível agora", 409)
        if time.time() - RF["ultima"] < 1.5:
            return self.erro("Aguarde um instante e tente de novo", 429)
        RF["ultima"] = time.time()
        t0 = time.time()
        try:
            r = rf_buscar(baile, jpg)
        except Exception as e:
            registrar("selfie: %s" % e)
            return self.erro("Não consegui procurar agora. Tente de novo.", 500)
        r["telao"] = time.time() - CONTROLE["visto"] < 6
        if r.get("fortes"):
            # o mais provável já passa no telão (mesmo caminho do toque no iPad)
            ped = CONTROLE["pedido"]
            CONTROLE["pedido"] = {"id": ped["id"] + 1, "num": r["fortes"][0]["num"], "baile": CONTROLE["baile"],
                                  "quando": time.time()}
            r["tocando"] = r["fortes"][0]["num"]
        registrar("selfie: %d encontrados, %d aproximados (%.1f s)" % (
            len(r.get("fortes") or []), len(r.get("talvez") or []), time.time() - t0))
        return self.responder(200, r)

    def do_GET(self):
        ULTIMO_ACESSO[0] = time.time()
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if not eh_local(self.client_address[0]) and u.path not in LIVRE_NA_REDE_GET and not u.path.startswith("/recursos/"):
            return self.erro("proibido", 403)
        try:
            if u.path == "/ipad":
                with open(os.path.join(AQUI, "ipad.html"), "rb") as f:
                    return self.responder(200, f.read(), "text/html; charset=utf-8")
            if u.path == "/ipad.webmanifest":
                return self.responder(200, json.dumps(MANIFESTO_IPAD, ensure_ascii=False), "application/manifest+json")
            if u.path == "/api/controle/lista":
                if not eh_local(self.client_address[0]):
                    CONTROLE["ipad_visto"] = time.time()   # o iPad pergunta a lista a cada 8 s
                return self.responder(200, lista_controle())
            if u.path == "/api/controle/pedido":
                # o telão pergunta várias vezes por segundo: diz qual baile está tocando e recebe o último pedido
                CONTROLE["baile"], CONTROLE["visto"] = nfc(q.get("baile", "")), time.time()
                return self.responder(200, CONTROLE["pedido"])
            if u.path == "/api/telao/estado":
                return self.responder(200, estado_telao(nfc(q.get("baile", ""))))
            if u.path == "/api/telao/vivo":
                return self.responder(200, estado_vivo())
            if u.path == "/api/telas":
                return self.responder(200, {"telas": listar_telas(q.get("forcar") == "1"), "mac": EH_MAC,
                                            "chrome": bool(achar_chrome())})
            if u.path == "/api/rostos/estado":
                baile = nfc(q.get("baile", "")) or rf_baile_atual()
                c = rf_contagem(baile) if baile else {"analisados": 0, "total": 0, "rostos": 0}
                return self.responder(200, dict(c, baile=baile, instalado=rf_instalado(), instalando=RF["instalando"],
                                                msg=RF["msg"], erro=RF["erro"], ativo=rf_ativo(),
                                                analisando=bool(RF["idx"] and RF["idx"].poll() is None),
                                                disponivel=selfie_disponivel(baile)))
            if u.path == "/api/controle/endereco":
                return self.responder(200, {"ips": enderecos_rede(), "nome": nome_local()})
            if u.path in ("/", "/index.html"):
                with open(os.path.join(AQUI, "index.html"), "rb") as f:
                    return self.responder(200, f.read(), "text/html; charset=utf-8")
            if u.path in ("/telao", "/telao/"):
                with open(os.path.join(AQUI, "telao.html"), "rb") as f:
                    return self.responder(200, f.read(), "text/html; charset=utf-8")
            if u.path.startswith("/recursos/") and re.match(r"^/recursos/[\w.-]+\.(png|svg|js)$", u.path):
                tipo = "application/javascript" if u.path.endswith(".js") else "image/png"
                with open(os.path.join(REC_APP, u.path.split("/")[-1]), "rb") as f:
                    return self.responder(200, f.read(), tipo, cache=True)
            if u.path == "/api/video":
                return self.video(q)
            if u.path == "/api/ping":
                return self.responder(200, {"ok": True})
            if u.path == "/api/inicio":
                c = config()
                sit = situacao_pasta(c["pasta_bailes"])
                bailes = [] if sit["desconectado"] else listar_bailes()
                atual = c.get("baile_atual") if c.get("baile_atual") in bailes else (bailes[0] if bailes else "")
                return self.responder(200, {"pasta_bailes": c["pasta_bailes"], "pasta": sit, "bailes": bailes,
                                            "baile_atual": atual, "ffmpeg": bool(FFMPEG and FFPROBE), "videotoolbox": VT,
                                            "mac": EH_MAC, "pouco": POUCO_ESPACO, "sem": SEM_ESPACO,
                                            "upload_ativo": upload_ativo(),
                                            "padrao_mac": os.path.join(HOME, "Documents", "Bailes"),
                                            "info_bailes": {b: resumo_baile(b) for b in bailes[:30]}})
            if u.path == "/api/teste":
                return self.responder(200, estado_teste(q.get("baile", "")))
            if u.path == "/api/espaco":
                return self.responder(200, situacao_pasta(config()["pasta_bailes"]))
            if u.path == "/api/baile":
                return self.responder(200, estado_baile(q.get("nome", "")))
            if u.path == "/api/fila":
                with TRAVA:
                    return self.responder(200, {"fila": [job_publico(j) for j in FILA], "ocupada": fila_ocupada()})
            if u.path == "/api/imagem":
                arq = {"logos": "logos-baixo.png", "previa": "previa.png", "parceiro": "parceiro.png"}[q.get("tipo")]
                cam = os.path.join(preparar_recursos(q.get("baile", ""))["rec"], arq)
                if not os.path.isfile(cam):
                    return self.erro("sem imagem", 404)
                with open(cam, "rb") as f:
                    return self.responder(200, f.read(), "image/png")
            if u.path == "/api/miniatura":
                return self.responder(200, miniatura(q.get("baile", ""), q.get("arquivo", "")), "image/jpeg", cache=True)
            if u.path == "/api/amostra":
                return self.responder(200, amostra(q.get("baile", ""), q.get("arquivo", ""), q.get("t", "8"),
                                                   "previa" if q.get("tipo") == "previa" else "final",
                                                   q.get("antes") == "1"), "image/jpeg")
            if u.path == "/api/efeitos":
                return self.responder(200, {"efeitos": listar_efeitos(), "pasta": EFEITOS_DIR})
            if u.path == "/api/efeito-mini":
                return self.responder(200, mini_efeito(q.get("nome", "")), "image/jpeg", cache=True)
            if u.path == "/api/luts":
                return self.responder(200, {"luts": listar_luts(), "pasta": LUTS_USUARIO})
            if u.path == "/api/lut-amostra":
                return self.responder(200, miniatura_lut(q.get("baile", ""), q.get("arquivo", ""), q.get("t", "8"),
                                                         q.get("lut", "")), "image/jpeg")
            return self.erro("não encontrado", 404)
        except Exception as e:
            traceback.print_exc()
            return self.erro(e)

    def receber_bruto(self, q, n):
        """Arquivo arrastado do cartão para a Operação: grava direto em 1. Brutos, em pedaços (vídeos 4K são grandes).
        Grava como .parte e só renomeia no fim (o telão e a numeração não veem arquivo pela metade). Mesmo nome e mesmo
        tamanho = já estava lá (pula). Mesmo nome com outro tamanho (outro cartão) = ganha " (2)" no nome."""
        try:
            baile = q.get("baile", "")
            nome = os.path.basename(nfc(q.get("nome", ""))).strip()
            if not nome or nome.startswith(".") or not nome.lower().endswith(VIDEO_EXT):
                self.rfile.read(n)
                return self.erro("Só vídeos (.MP4, .MOV)")
            d = preparar_recursos(baile)["brutos"]
            livre = espaco(d)
            if livre is not None and livre - n < SEM_ESPACO:
                self.rfile.read(n)
                return self.erro("Sem espaço no disco para este vídeo")
            alvo = os.path.join(d, nome)
            if os.path.isfile(alvo):
                if os.path.getsize(alvo) == n:
                    self.rfile.read(n)
                    return self.responder(200, {"ok": True, "nome": nome, "pulado": True})
                base, ext = os.path.splitext(nome)
                i = 2
                while os.path.exists(os.path.join(d, "%s (%d)%s" % (base, i, ext))):
                    i += 1
                nome = "%s (%d)%s" % (base, i, ext)
                alvo = os.path.join(d, nome)
            tmp = alvo + ".parte"
            falta = n
            with open(tmp, "wb") as f:
                while falta > 0:
                    bloco = self.rfile.read(min(8 * 1024 * 1024, falta))
                    if not bloco:
                        break
                    f.write(bloco)
                    falta -= len(bloco)
            if falta:
                os.remove(tmp)
                return self.erro("O envio foi interrompido")
            try:  # mantém o horário da gravação (o iPad mostra esse horário)
                mt = float(q.get("mtime") or 0) / 1000
                if mt > 0:
                    os.utime(tmp, (mt, mt))
            except (ValueError, OSError):
                pass
            os.replace(tmp, alvo)
            numeracao(baile)
            return self.responder(200, {"ok": True, "nome": nome, "pulado": False})
        except Exception as e:
            return self.erro(str(e)[:300], 500)

    def do_POST(self):
        ULTIMO_ACESSO[0] = time.time()
        # bloqueia pedidos de outros sites (o navegador não manda esse cabeçalho sem permissão)
        if self.headers.get("X-Editor") != "1":
            return self.erro("proibido", 403)
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if not eh_local(self.client_address[0]) and u.path not in LIVRE_NA_REDE_POST:
            return self.erro("proibido", 403)
        n = int(self.headers.get("Content-Length") or 0)
        if u.path == "/api/controle/tocar":
            try:
                d = json.loads(self.rfile.read(min(n, 2000)).decode("utf-8") or "{}")
                num = int(d.get("num"))
            except Exception:
                return self.erro("Número inválido")
            ped = CONTROLE["pedido"]
            CONTROLE["pedido"] = {"id": ped["id"] + 1, "num": num, "baile": CONTROLE["baile"], "quando": time.time()}
            return self.responder(200, {"ok": True, "telao": time.time() - CONTROLE["visto"] < 6})
        if u.path == "/api/controle/selfie":
            return self.selfie(n)
        if u.path == "/api/brutos/receber":
            return self.receber_bruto(q, n)
        corpo = self.rfile.read(n) if n else b""
        try:
            if u.path == "/api/upload-json":
                d = json.loads(corpo.decode("utf-8") or "{}")
                q = {"baile": d.get("baile", ""), "tipo": d.get("tipo", "")}
                corpo = base64.b64decode(d.get("dados", ""))
                u = u._replace(path="/api/upload")
            if u.path == "/api/lut-upload":
                nome = os.path.basename(nfc(q.get("nome", "")))
                txt = corpo[:200000].decode("utf-8", "ignore").upper()
                if not nome.lower().endswith(".cube") or "LUT_3D_SIZE" not in txt or len(corpo) > 60_000_000:
                    return self.erro("Envie um arquivo .cube (LUT 3D)")
                os.makedirs(LUTS_USUARIO, exist_ok=True)
                with open(os.path.join(LUTS_USUARIO, nome + ".tmp"), "wb") as f:
                    f.write(corpo)
                os.replace(os.path.join(LUTS_USUARIO, nome + ".tmp"), os.path.join(LUTS_USUARIO, nome))
                return self.responder(200, {"ok": True, "arquivo": nome, "luts": listar_luts()})
            if u.path == "/api/upload":
                tipo = q.get("tipo")
                arq = {"logos": "logos-baixo.png", "previa": "previa.png", "parceiro": "parceiro.png"}.get(tipo)
                if not arq or not corpo.startswith(b"\x89PNG"):
                    return self.erro("Envie um arquivo PNG")
                rec = preparar_recursos(q.get("baile", ""))["rec"]
                with open(os.path.join(rec, arq + ".tmp"), "wb") as f:
                    f.write(corpo)
                os.replace(os.path.join(rec, arq + ".tmp"), os.path.join(rec, arq))
                return self.responder(200, {"ok": True})
            d = json.loads(corpo.decode("utf-8") or "{}") if corpo else {}
            if u.path == "/api/baile-atual":
                c = config()
                c["baile_atual"] = d.get("nome", "")
                salvar_config(c)
                return self.responder(200, {"ok": True})
            if u.path == "/api/criar-baile":
                nome = criar_baile(d.get("nome"), d.get("data"))
                c = config()
                c["baile_atual"] = nome
                salvar_config(c)
                return self.responder(200, {"nome": nome})
            if u.path == "/api/rostos/instalar":
                rf_instalar()
                return self.responder(200, {"ok": True})
            if u.path == "/api/rostos/ativo":
                c = config()
                c["selfie_ipad"] = bool(d.get("ativo"))
                salvar_config(c)
                return self.responder(200, {"ativo": rf_ativo()})
            if u.path == "/api/upload-ativo":
                c = config()
                c["upload_ativo"] = bool(d.get("ativo"))
                salvar_config(c)
                return self.responder(200, {"upload_ativo": upload_ativo()})
            if u.path == "/api/efeitos/remover":
                return self.responder(200, {"efeitos": remover_efeito(d.get("nome", ""))})
            if u.path == "/api/efeitos/adicionar":
                caminhos = d.get("caminhos") if (d.get("caminhos") and not EH_MAC) else escolher_efeitos()
                return self.responder(200, {"adicionados": adicionar_efeitos(caminhos or []), "efeitos": listar_efeitos()})
            if u.path == "/api/teste/escolher":
                baile = d.get("baile", "")
                origem = d.get("caminho") if (d.get("caminho") and not EH_MAC) else escolher_arquivo(
                    "Escolha o vídeo de teste (ele não ganha número e não vai para a galeria)")
                if origem:
                    trocar_teste(baile, origem)
                return self.responder(200, estado_teste(baile))
            if u.path == "/api/teste/amostra":
                gerar_amostra_teste(d.get("baile", ""))
                return self.responder(200, estado_teste(d.get("baile", "")))
            if u.path == "/api/teste/cancelar":
                t = TESTE.get(d.get("baile", ""), {})
                if t.get("proc"):
                    t["cancelar"] = True
                    try:
                        t["proc"].terminate()
                    except Exception:
                        pass
                return self.responder(200, {"ok": True})
            if u.path == "/api/trocar-pasta-bailes":
                c = config()
                if d.get("onde") == "mac":
                    c["pasta_bailes"] = os.path.join(HOME, "Documents", "Bailes")
                    c["baile_atual"] = ""
                    salvar_config(c)
                    return self.responder(200, {"pasta_bailes": c["pasta_bailes"]})
                ini = c["pasta_bailes"] if not desconectado(c["pasta_bailes"]) else "/Volumes"
                if d.get("onde") == "ssd" and not volume(ini):
                    ini = "/Volumes"
                novo = escolher_pasta("Escolha a pasta onde ficam os bailes (no SSD externo, de preferência)", ini)
                if novo:
                    c["pasta_bailes"] = novo
                    c["baile_atual"] = ""
                    salvar_config(c)
                return self.responder(200, {"pasta_bailes": c["pasta_bailes"]})
            if u.path == "/api/ajustes":
                return self.responder(200, salvar_ajustes(d.get("baile", ""), d.get("ajustes", {})))
            if u.path == "/api/escolher-drive":
                baile = d.get("baile", "")
                novo = escolher_pasta("Escolha a pasta deste baile no Google Drive (dentro dela o editor usa Prévias e Finais)",
                                      ajustes(baile).get("destino_drive") or HOME)
                if novo:
                    salvar_ajustes(baile, {"destino_drive": novo})
                return self.responder(200, ajustes(baile))
            if u.path == "/api/fila/adicionar":
                ids = adicionar(d.get("baile", ""), d.get("arquivos", []), d.get("saidas", ["final", "previa"]),
                                d.get("refazer", False))
                return self.responder(200, {"ids": ids})
            if u.path == "/api/fila/reenviar":
                tentar_de_novo(d.get("id", ""))
                return self.responder(200, {"ok": True})
            if u.path == "/api/fila/cancelar":
                cancelar(d.get("id", ""))
                return self.responder(200, {"ok": True})
            if u.path == "/api/fila/limpar":
                limpar()
                return self.responder(200, {"ok": True})
            if u.path == "/api/telao/ping":
                # a janela do telão (na TV) avisa o que está passando e recebe ajustes, comandos e o pedido do iPad
                baile = nfc(d.get("baile", ""))
                if time.time() - TELAO.get("fechado_em", 0) > 6:   # a janela que acabou de ser fechada não conta
                    TELAO["status"], TELAO["visto"] = d.get("status") or {}, time.time()
                if not TELAO["baile"]:
                    TELAO["baile"] = baile
                CONTROLE["baile"], CONTROLE["visto"] = baile, time.time()
                return self.responder(200, estado_telao(baile))
            if u.path == "/api/telao/cfg":
                return self.responder(200, {"cfg": salvar_cfg_telao(d.get("cfg") or {})})
            if u.path == "/api/telao/cmd":
                return self.responder(200, comando_telao(d.get("acao", ""), d.get("num")))
            if u.path == "/api/telao/abrir":
                return self.responder(200, abrir_telao(d.get("tela", ""), nfc(d.get("baile", ""))))
            if u.path == "/api/telao/fechar":
                fechar_telao()
                return self.responder(200, estado_vivo())
            if u.path == "/api/abrir":
                p = pastas(d.get("baile", ""))
                alvo = p.get(d.get("pasta", "baile"))
                if d.get("pasta") == "drive":
                    alvo = ajustes(d.get("baile", "")).get("destino_drive")
                if d.get("pasta") == "efeitos":
                    os.makedirs(EFEITOS_DIR, exist_ok=True)
                    alvo = EFEITOS_DIR
                if d.get("pasta") == "luts":
                    os.makedirs(LUTS_USUARIO, exist_ok=True)
                    alvo = LUTS_USUARIO
                if alvo and os.path.isdir(alvo) and EH_MAC:
                    subprocess.Popen(["open", alvo])
                return self.responder(200, {"ok": True})
            if u.path == "/api/sair":
                cancelar("todos")
                self.responder(200, {"ok": True})
                threading.Thread(target=desligar, daemon=True).start()
                return None
            return self.erro("não encontrado", 404)
        except Exception as e:
            traceback.print_exc()
            return self.erro(e)


SERVIDOR = {}


def registrar(msg):
    print("%s [pid %d] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), os.getpid(), msg), flush=True)


def desligar(motivo="botão Fechar editor"):
    registrar("encerrando: " + motivo)
    for qual in ("idx", "busca"):
        rf_parar(qual)
    try:
        fechar_telao()
    except Exception:
        pass
    time.sleep(0.5)
    SERVIDOR["s"].shutdown()


def vigia(limite):
    # fecha sozinho quando a janela foi fechada (a janela consulta a fila a cada segundo) e não há nada na fila
    while True:
        time.sleep(10)
        if not fila_ocupada() and time.time() - ULTIMO_ACESSO[0] > limite:
            desligar("janela fechada há %d s e fila vazia" % limite)
            return


def limpar_temporarios():
    try:
        for b in listar_bailes():
            p = pastas(b)
            for d in (p["previas"], p["finais"]):
                if os.path.isdir(d):
                    for n in os.listdir(d):
                        if n.startswith(".") and n.endswith(".tmp.mp4"):
                            os.remove(os.path.join(d, n))
    except Exception:
        pass


def separar(log):
    """Sai do grupo de processos do app. Quando o app termina, o macOS (launchd) encerra todos os processos do
    mesmo grupo; sem isto o servidor morria alguns segundos depois de abrir a janela."""
    if os.fork() > 0:
        os._exit(0)
    os.setsid()
    if os.fork() > 0:
        os._exit(0)
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    os.makedirs(os.path.dirname(log), exist_ok=True)
    fd = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    nulo = os.open(os.devnull, os.O_RDONLY)
    os.dup2(nulo, 0)
    os.dup2(fd, 1)
    os.dup2(fd, 2)


def main():
    porta = 8765
    if "--porta" in sys.argv:
        porta = int(sys.argv[sys.argv.index("--porta") + 1])
    if "--separar" in sys.argv:
        separar(os.path.join(HOME, "Library", "Logs", "Editor de Bailes.log"))
    limpar_temporarios()
    # 0.0.0.0: o iPad entra pela rede local (só a página do iPad; ver LIVRE_NA_REDE_*)
    s = ThreadingHTTPServer(("0.0.0.0", porta), Handler)
    s.daemon_threads = True
    SERVIDOR["s"] = s
    threading.Thread(target=trabalhador, daemon=True).start()
    threading.Thread(target=motor_rostos, daemon=True).start()
    # --app: o servidor é o próprio app (fica aberto enquanto a janela estiver aberta)
    threading.Thread(target=vigia, args=(120 if "--app" in sys.argv else 20 * 60,), daemon=True).start()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda n, f: threading.Thread(target=desligar, args=("recebi o sinal %d do sistema" % n,),
                                                          daemon=True).start())
    registrar("Editor de Bailes em http://127.0.0.1:%d/ (python %s, ffmpeg: %s, videotoolbox: %s, pasta: %s)" % (
        porta, sys.version.split()[0], FFMPEG, VT, config()["pasta_bailes"]))
    try:
        os.listdir(config()["pasta_bailes"])
    except Exception as e:
        registrar("SEM ACESSO à pasta dos bailes: %s" % e)
    s.serve_forever()
    registrar("encerrado")
    if ATUAL["proc"]:
        try:
            ATUAL["proc"].terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
