#!/usr/bin/env python3
"""Gera assets/print.png e assets/demo.gif (820x460): a mesa de mixagem
com os dados reais da demo; o GIF anima as agulhas dos VU meters."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from mesavoz import core
from PIL import Image, ImageDraw, ImageFont

W, H = 820, 460
FUNDO, MESA, CANAL, CREME, TINTA, VERDE, AMBAR, VERMELHO = (
    (16, 22, 19), (43, 56, 51), (51, 66, 59), (244, 233, 200),
    (232, 226, 208), (46, 125, 107), (232, 179, 75), (176, 58, 46))


def fonte(tamanho, negrito=False):
    for caminho in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if negrito
                    else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(caminho):
            return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default()


def cena(d, fase=0.0):
    im = Image.new("RGB", (W, H), FUNDO)
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([24, 18, W - 24, H - 18], 16, fill=MESA, outline=(10, 14, 12), width=3)
    dr.text((52, 44), "MESA DE VOZ · ARA 802", font=fonte(24, True), fill=CREME)
    dr.text((W - 52, 44), "127.0.0.1:8020", font=fonte(14), fill=(159, 196, 181), anchor="ra")
    # visor LCD com a análise real
    dr.rounded_rectangle([52, 76, W - 52, 138], 6, fill=(13, 31, 22), outline=(0, 0, 0), width=2)
    a, dep = d["antes"], d["depois"]
    dr.text((66, 88), f"“{d['frase']}”  {a['duracao_s']}s · pico {a['pico_dbfs']} dBFS · RMS {a['rms_dbfs']} dBFS",
            font=fonte(15), fill=(127, 230, 168))
    dr.text((66, 112), f"corte -{d['corte_inicio_s']}s/-{d['corte_fim_s']}s · normalizar +{d['ganho_normalizacao_db']} dB → pico {dep['pico_dbfs']} dBFS",
            font=fonte(15), fill=(127, 230, 168))
    # forma de onda real
    env = d["envelope"]
    for i, e in enumerate(env):
        x = 56 + i * (W - 112) / len(env)
        dr.line([x, 178 - e["max"] * 30, x, 178 - e["min"] * 30 + 1], fill=VERDE, width=3)
    # canais com VU e fader
    canais = [("VOZ", 0.65), ("TOM 440", 0.4), ("RUÍDO", 0.3), ("MASTER", 0.8)]
    for i, (nome, nivel) in enumerate(canais):
        x = 62 + i * 182
        dr.rounded_rectangle([x, 222, x + 158, 408], 8, fill=CANAL, outline=(10, 14, 12))
        dr.text((x + 79, 240), nome, font=fonte(14, True), fill=CREME, anchor="mm")
        dr.pieslice([x + 24, 252, x + 134, 322], 180, 360, fill=CREME)
        dr.rectangle([x + 24, 287, x + 134, 322], fill=CREME)
        dr.arc([x + 34, 258, x + 124, 322], 200, 340, fill=VERMELHO, width=3)
        ang = math.radians(-115 + nivel * 50 + 22 * math.sin(fase + i * 1.3))
        cx, cy = x + 79, 312
        dr.line([cx, cy, cx + 44 * math.cos(ang), cy + 44 * math.sin(ang)], fill=(34, 34, 34), width=3)
        dr.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(34, 34, 34))
        # fader vertical
        fx = x + 79
        dr.line([fx, 332, fx, 392], fill=(10, 14, 12), width=5)
        fy = 392 - nivel * 56
        dr.rounded_rectangle([fx - 20, fy - 7, fx + 20, fy + 7], 3, fill=AMBAR, outline=(10, 14, 12))
        dr.line([fx - 20, fy, fx + 20, fy], fill=(120, 84, 20), width=2)
    dr.text((W // 2, 432), "síntese por formantes · análise WAV · sem clonar voz de ninguém",
            font=fonte(13), fill=(159, 196, 181), anchor="mm")
    return im


def main():
    d = core.demo()
    raiz = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    assets = os.path.join(raiz, "assets")
    os.makedirs(assets, exist_ok=True)
    cena(d, fase=0.9).save(os.path.join(assets, "print.png"))
    quadros = [cena(d, fase=i * 0.55) for i in range(12)]
    quadros[0].save(os.path.join(assets, "demo.gif"), save_all=True,
                    append_images=quadros[1:], duration=160, loop=0)
    print("assets gerados: print.png, demo.gif")


if __name__ == "__main__":
    main()
