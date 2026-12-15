"""Rosto -> assinatura de 512 números. Detector YuNet (MIT) + reconhecimento AuraFace (Apache 2.0).
Os dois modelos são baixados no build (baixar_modelos.sh), nunca ficam no repositório."""
import os
import cv2
import numpy as np
import onnxruntime as ort

MODELOS = os.environ.get("MODELOS", os.path.join(os.path.dirname(__file__), "modelos"))
REF = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
                [41.5493, 92.3655], [70.7299, 92.2041]], np.float32)


class Rosto:
    def __init__(self, threads=0):
        self.det = cv2.FaceDetectorYN.create(os.path.join(MODELOS, "yunet.onnx"), "", (320, 320), 0.6, 0.3, 5000)
        op = ort.SessionOptions()
        if threads:
            op.intra_op_num_threads = threads
        self.rec = ort.InferenceSession(os.path.join(MODELOS, "glintr100.onnx"), op, providers=["CPUExecutionProvider"])
        self.inp = self.rec.get_inputs()[0].name

    def detectar(self, img):
        self.det.setInputSize((img.shape[1], img.shape[0]))
        _, fs = self.det.detect(img)
        return [] if fs is None else list(fs)

    @staticmethod
    def alinhar(img, f):
        pts = f[4:14].reshape(5, 2).astype(np.float32)
        m, _ = cv2.estimateAffinePartial2D(pts, REF, method=cv2.LMEDS)
        return cv2.warpAffine(img, m, (112, 112), borderValue=0)

    def vetores(self, crops):
        if not crops:
            return np.zeros((0, 512), np.float32)
        out = []
        for i in range(0, len(crops), 16):
            x = np.stack([c[:, :, ::-1] for c in crops[i:i + 16]]).astype(np.float32).transpose(0, 3, 1, 2)
            e = self.rec.run(None, {self.inp: (x - 127.5) / 127.5})[0]
            out.append(e / np.linalg.norm(e, axis=1, keepdims=True))
        return np.concatenate(out)

    def selfie(self, img):
        """Maior rosto da foto. A foto é reduzida para 640 px: o YuNet não acha rosto que ocupa a imagem toda."""
        h, w = img.shape[:2]
        s = 640 / max(h, w)
        if s < 1:
            img = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
        fs = self.detectar(img)
        if not fs:
            return None
        f = max(fs, key=lambda f: f[2] * f[3])
        return self.vetores([self.alinhar(img, f)])[0]
