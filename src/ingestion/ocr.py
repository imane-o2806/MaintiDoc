"""OCR local des pages scannées. Deux moteurs comparés (benchmark obligatoire) :
- Tesseract 5 (pytesseract, langue « fra ») ;
- EasyOCR (réseau de neurones, CPU).
Le moteur est choisi par MAINTIDOC_OCR (tesseract par défaut, cf. benchmark_outils.csv).
"""
from __future__ import annotations

from PIL import Image


class OcrTesseract:
    nom = "tesseract"

    def __init__(self, langue: str = "fra", tesseract_cmd: str = "", psm: int = 3):
        import pytesseract

        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        self._pt = pytesseract
        self.langue = langue
        self.config = f"--psm {psm}"

    def lire(self, image: Image.Image) -> str:
        return self._pt.image_to_string(image.convert("L"), lang=self.langue, config=self.config)

    @property
    def version(self) -> str:
        return str(self._pt.get_tesseract_version())


class OcrEasyOCR:
    nom = "easyocr"

    def __init__(self, langues=("fr",), gpu: bool = False):
        import easyocr

        self._reader = easyocr.Reader(list(langues), gpu=gpu, verbose=False)
        self.version = getattr(easyocr, "__version__", "?")

    def lire(self, image: Image.Image) -> str:
        import numpy as np

        lignes = self._reader.readtext(np.array(image.convert("RGB")), detail=0, paragraph=True)
        return "\n".join(lignes)


def creer_ocr(moteur: str, tesseract_cmd: str = ""):
    moteur = moteur.lower()
    if moteur == "tesseract":
        return OcrTesseract(tesseract_cmd=tesseract_cmd)
    if moteur == "easyocr":
        return OcrEasyOCR()
    raise ValueError(f"Moteur OCR inconnu : {moteur} (tesseract | easyocr)")
