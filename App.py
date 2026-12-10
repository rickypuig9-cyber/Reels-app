import asyncio
import json
import math
import os
import subprocess
import tempfile
import wave
from typing import Dict, List, Optional, Tuple

import edge_tts
import imageio_ffmpeg
import numpy as np
import streamlit as st
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE_W, BASE_H = 1080, 1920

VOICES = {
    "Hombre México (Jorge)": "es-MX-JorgeNeural",
    "Mujer México (Dalia)": "es-MX-DaliaNeural",
    "Hombre Colombia (Gonzalo)": "es-CO-GonzaloNeural",
    "Mujer Colombia (Salomé)": "es-CO-SalomeNeural",
    "Hombre España (Álvaro)": "es-ES-AlvaroNeural",
    "Mujer España (Elvira)": "es-ES-ElviraNeural",
    "Hombre Argentina (Tomás)": "es-AR-TomasNeural",
    "Mujer Argentina (Elena)": "es-AR-ElenaNeural",
    "Hombre EE.UU. (Alonso)": "es-US-AlonsoNeural",
    "Mujer EE.UU. (Paloma)": "es-US-PalomaNeural",
}

CHARACTERS: Dict[str, Dict] = {
    "mujer_morena": {
        "label": "Mujer joven morena",
        "skin": (214, 162, 128), "shadow": (182, 130, 98),
        "hair": (28, 22, 22), "shirt": (132, 42, 72), "shirt2": (162, 62, 95),
        "hair_style": "long", "glasses": False, "beard": "none", "scale": 1.0,
    },
    "hombre_moreno": {
        "label": "Hombre joven moreno",
        "skin": (208, 155, 120), "shadow": (176, 124, 92),
        "hair": (26, 22, 22), "shirt": (38, 92, 140), "shirt2": (65, 124, 175),
        "hair_style": "short", "glasses": False, "beard": "stubble", "scale": 1.0,
    },
    "mujer_negra": {
        "label": "Mujer negra (afro)",
        "skin": (122, 78, 54), "shadow": (94, 58, 38),
        "hair": (20, 16, 16), "shirt": (196, 132, 34), "shirt2": (224, 164, 62),
        "hair_style": "afro", "glasses": False, "beard": "none", "scale": 1.0,
    },
    "hombre_negro": {
        "label": "Hombre negro (hoodie)",
        "skin": (112, 70, 48), "shadow": (84, 50, 32),
        "hair": (20, 16, 16), "shirt": (40, 118, 86), "shirt2": (64, 148, 112),
        "hair_style": "fade", "glasses": False, "beard": "full", "scale": 1.0, "hoodie": True,
    },
    "mujer_blanca_rubia": {
        "label": "Mujer blanca rubia",
        "skin": (244, 208, 188), "shadow": (216, 176, 155),
        "hair": (218, 180, 96), "shirt": (110, 74, 148), "shirt2": (142, 102, 182),
        "hair_style": "bob", "glasses": False, "beard": "none", "scale": 1.0,
    },
    "hombre_blanco_lentes": {
        "label": "Hombre blanco con lentes",
        "skin": (240, 202, 182), "shadow": (212, 170, 148),
        "hair": (115, 76, 48), "shirt": (76, 82, 94), "shirt2": (106, 114, 128),
        "hair_style": "short", "glasses": True, "beard": "full", "scale": 1.0, "hoodie": True,
    },
    "mujer_asiatica": {
        "label": "Mujer asiática / china",
        "skin": (238, 204, 176), "shadow": (208, 172, 144),
        "hair": (22, 22, 28), "shirt": (196, 78, 88), "shirt2": (224, 108, 118),
        "hair_style": "bangs_long", "glasses": False, "beard": "none", "scale": 1.0,
    },
    "hombre_asiatico_lentes": {
        "label": "Hombre asiático con lentes",
        "skin": (234, 198, 170), "shadow": (204, 166, 138),
        "hair": (22, 22, 28), "shirt": (46, 68, 112), "shirt2": (76, 102, 150),
        "hair_style": "short", "glasses": True, "beard": "none", "scale": 1.0,
    },
    "joven_gorra_hoodie": {
        "label": "Joven con gorra y hoodie",
        "skin": (228, 184, 154), "shadow": (196, 150, 120),
        "hair": (46, 34, 28), "shirt": (172, 46, 52), "shirt2": (205, 74, 80),
        "hair_style": "cap", "glasses": False, "beard": "none", "scale": 0.96, "hoodie": True,
    },
    "anciana": {
        "label": "Anciana con lentes",
        "skin": (235, 196, 176), "shadow": (204, 164, 144),
        "hair": (222, 224, 232), "shirt": (118, 66, 112), "shirt2": (148, 94, 142),
        "hair_style": "bun", "glasses": True, "beard": "none", "scale": 0.98, "age": True,
    },
    "anciano": {
        "label": "Anciano con bigote y lentes",
        "skin": (228, 188, 166), "shadow": (196, 156, 134),
        "hair": (220, 222, 230), "shirt": (108, 76, 54), "shirt2": (138, 104, 78),
        "hair_style": "bald_sides", "glasses": True, "beard": "mustache", "scale": 0.98, "age": True,
    },
    "nina": {
        "label": "Niña",
        "skin": (232, 188, 160), "shadow": (200, 156, 128),
        "hair": (44, 30, 26), "shirt": (214, 96, 142), "shirt2": (238, 128, 170),
        "hair_style": "pigtails", "glasses": False, "beard": "none", "scale": 0.80,
    },
    "nino": {
        "label": "Niño",
        "skin": (230, 186, 158), "shadow": (198, 154, 126),
        "hair": (58, 38, 26), "shirt": (56, 144, 96), "shirt2": (86, 174, 126),
        "hair_style": "spiky", "glasses": False, "beard": "none", "scale": 0.80,
    },
    "bebe": {
        "label": "Bebé",
        "skin": (244, 204, 184), "shadow": (218, 176, 156),
        "hair": (142, 98, 60), "shirt": (118, 184, 230), "shirt2": (156, 208, 244),
        "hair_style": "baby_curl", "glasses": False, "beard": "none", "scale": 0.68, "pacifier": True,
    },
    "robot": {
        "label": "Robot",
        "skin": (150, 166, 186), "shadow": (106, 122, 142),
        "hair": (80, 220, 255), "shirt": (82, 98, 120), "shirt2": (118, 138, 164),
        "hair_style": "robot", "glasses": False, "beard": "none", "scale": 1.0, "is_robot": True,
    },
    "avatar_misterio": {
        "label": "Avatar misterioso (capucha)",
        "skin": (30, 32, 42), "shadow": (20, 22, 30),
        "hair": (22, 24, 34), "shirt": (40, 42, 56), "shirt2": (72, 78, 102),
        "hair_style": "hood_up", "glasses": False, "beard": "none", "scale": 1.0, "mysterious": True,
    },
}

EXPRESSIONS = ["neutro", "sorprendido", "enojado", "feliz", "triste", "pensativo"]
EFFECTS = ["ninguno", "burbuja", "ondas", "rayos", "corazon", "contador", "idea", "duda", "alerta", "estrellas"]

DEFAULT_SCENES = [
    {
        "texto": "¿Sabías que una pequeña pausa cambia por completo una conversación?",
        "disposicion": "dos",
        "personaje1": "mujer_morena",
        "expr1": "sorprendido",
        "personaje2": "hombre_asiatico_lentes",
        "expr2": "pensativo",
        "efecto": "duda",
        "badge": "",
        "numero": 3,
    },
    {
        "texto": "Cuando respondemos con rabia sin escuchar,",
        "disposicion": "uno",
        "personaje1": "joven_gorra_hoodie",
        "expr1": "enojado",
        "personaje2": "hombre_moreno",
        "expr2": "neutro",
        "efecto": "alerta",
        "badge": "✕ Reaccionar sin pensar",
        "numero": 3,
    },
    {
        "texto": "hasta una buena idea suena como un ataque.",
        "disposicion": "dos",
        "personaje1": "mujer_negra",
        "expr1": "triste",
        "personaje2": "robot",
        "expr2": "sorprendido",
        "efecto": "ondas",
        "badge": "",
        "numero": 3,
    },
    {
        "texto": "Respira tres segundos antes de hablar y verás la diferencia.",
        "disposicion": "dos",
        "personaje1": "anciana",
        "expr1": "feliz",
        "personaje2": "bebe",
        "expr2": "feliz",
        "efecto": "contador",
        "badge": "✓ Escuchar primero",
        "numero": 3,
    },
]


def find_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/Library/Fonts/Arial Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/Library/Fonts/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


async def _tts_async(text: str, voice: str, rate: str, mp3_path: str) -> List[Tuple[float, float, str]]:
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words: List[Tuple[float, float, str]] = []
    with open(mp3_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 10_000_000.0
                dur = chunk["duration"] / 10_000_000.0
                words.append((start, start + dur, chunk["text"]))
    return words


def run_tts(text: str, voice: str, rate: str, mp3_path: str) -> List[Tuple[float, float, str]]:
    try:
        return asyncio.run(_tts_async(text, voice, rate, mp3_path))
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(_tts_async(text, voice, rate, mp3_path))
        finally:
            loop.close()


def audio_to_wav_and_dur(ffmpeg_exe: str, in_path: str, wav_path: str) -> float:
    subprocess.run(
        [ffmpeg_exe, "-y", "-i", in_path, "-ar", "44100", "-ac", "1", wav_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    with wave.open(wav_path, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def make_sfx_pop(sr: int = 44100) -> np.ndarray:
    t = np.linspace(0, 0.09, int(sr * 0.09), endpoint=False)
    freq = np.linspace(480, 960, len(t))
    env = np.exp(-t * 36.0)
    sig = np.sin(2 * np.pi * np.cumsum(freq) / sr) * env * 0.28
    return sig


def make_sfx_tick(sr: int = 44100) -> np.ndarray:
    t = np.linspace(0, 0.045, int(sr * 0.045), endpoint=False)
    env = np.exp(-t * 80.0)
    sig = (np.sin(2 * np.pi * 1250 * t) * 0.6 + np.sin(2 * np.pi * 2400 * t) * 0.4) * env * 0.22
    return sig


def build_background(w: int, h: int) -> Image.Image:
    sf = w / float(BASE_W)
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None, :]

    r = (16 + 40 * np.exp(-((x - 0.5) ** 2 + (y - 0.50) ** 2) * 3.8)).clip(0, 255)
    g = (14 + 26 * np.exp(-((x - 0.5) ** 2 + (y - 0.50) ** 2) * 4.2)).clip(0, 255)
    b = (26 + 46 * np.exp(-((x - 0.65) ** 2 + (y - 0.45) ** 2) * 3.0)).clip(0, 255)
    bg = Image.fromarray(np.stack([r, g, b], axis=-1).astype(np.uint8), mode="RGB").convert("RGBA")

    ov = Image.new("RGBA", (w // 2, h // 2), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    hs = sf * 0.5
    od.rounded_rectangle([int(85 * hs), int(480 * hs), int((BASE_W - 85) * hs), int(1380 * hs)], radius=int(45 * hs), outline=(255, 255, 255, 24), width=max(1, int(4 * hs)))
    for bx, by, br, col in [
        (250, 700, 95, (255, 195, 130, 28)),
        (820, 620, 115, (185, 155, 255, 26)),
        (690, 960, 75, (255, 175, 140, 24)),
        (320, 1050, 70, (130, 210, 255, 22)),
    ]:
        od.ellipse([int((bx - br) * hs), int((by - br) * hs), int((bx + br) * hs), int((by + br) * hs)], fill=col)
    ov = ov.filter(ImageFilter.GaussianBlur(max(2, int(10 * sf)))).resize((w, h), Image.Resampling.BILINEAR)
    bg = Image.alpha_composite(bg, ov)

    desk = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dd = ImageDraw.Draw(desk)
    y1, y2 = int(1445 * sf), int(1465 * sf)
    dd.rectangle([0, y1, w, y2], fill=(125, 80, 48, 255))
    dd.rectangle([0, y2, w, h], fill=(82, 48, 26, 255))
    for ly in range(int(1485 * sf), h, max(8, int(38 * sf))):
        dd.line([0, ly, w, ly], fill=(60, 34, 16, 120), width=max(1, int(3 * sf)))
    for mx in (185, 815):
        x0 = int(mx * sf)
        dd.rounded_rectangle([x0 + int(52 * sf), int(1406 * sf), x0 + int(78 * sf), int(1442 * sf)], radius=max(2, int(10 * sf)), outline=(215, 215, 215, 255), width=max(2, int(7 * sf)))
        dd.rounded_rectangle([x0, int(1388 * sf), x0 + int(62 * sf), int(1456 * sf)], radius=max(2, int(12 * sf)), fill=(225, 225, 225, 255))
        dd.rectangle([x0 + int(40 * sf), int(1388 * sf), x0 + int(62 * sf), int(1456 * sf)], fill=(175, 175, 175, 255))
    return Image.alpha_composite(bg, desk)


def draw_vector_char(draw: ImageDraw.ImageDraw, cx: int, desk_y: int, sf: float, cid: str, expr: str, solo: bool) -> None:
    cfg = CHARACTERS.get(cid, CHARACTERS["mujer_morena"])
    sc = cfg.get("scale", 1.0) * (1.14 if solo else 1.0) * sf

    skin = cfg["skin"] + (255,)
    shad = cfg["shadow"] + (255,)
    hair = cfg["hair"] + (255,)
    shirt = cfg["shirt"] + (255,)
    shirt2 = cfg["shirt2"] + (255,)
    hs = cfg["hair_style"]

    # Anclar la base del torso justo sobre la mesa
    cy = int(desk_y - 315 * sc)
    if sc < 0.85 * sf:
        cy = int(desk_y - 260 * sc)

    if hs in ("long", "bangs_long"):
        draw.rounded_rectangle([cx - int(116 * sc), cy - int(195 * sc), cx + int(116 * sc), cy + int(115 * sc)], radius=int(95 * sc), fill=hair)
    elif hs == "bob":
        draw.rounded_rectangle([cx - int(112 * sc), cy - int(195 * sc), cx + int(112 * sc), cy + int(35 * sc)], radius=int(88 * sc), fill=hair)
    elif hs == "afro":
        draw.ellipse([cx - int(152 * sc), cy - int(252 * sc), cx + int(152 * sc), cy + int(35 * sc)], fill=hair)
    elif hs == "pigtails":
        draw.ellipse([cx - int(145 * sc), cy - int(155 * sc), cx - int(75 * sc), cy - int(45 * sc)], fill=hair)
        draw.ellipse([cx + int(75 * sc), cy - int(155 * sc), cx + int(145 * sc), cy - int(45 * sc)], fill=hair)
    elif hs == "bun":
        draw.ellipse([cx - int(55 * sc), cy - int(260 * sc), cx + int(55 * sc), cy - int(165 * sc)], fill=hair)
    elif hs == "hood_up":
        draw.ellipse([cx - int(132 * sc), cy - int(225 * sc), cx + int(132 * sc), cy + int(45 * sc)], fill=shirt2)

    # Torso / ropa
    draw.pieslice([cx - int(205 * sc), cy + int(50 * sc), cx + int(205 * sc), cy + int(510 * sc)], 180, 360, fill=shirt)
    draw.arc([cx - int(78 * sc), cy + int(70 * sc), cx + int(78 * sc), cy + int(160 * sc)], 0, 180, fill=shirt2, width=max(2, int(6 * sc)))
    if cfg.get("hoodie"):
        draw.line([cx - int(35 * sc), cy + int(115 * sc), cx - int(35 * sc), cy + int(210 * sc)], fill=(230, 230, 235, 220), width=max(2, int(5 * sc)))
        draw.line([cx + int(35 * sc), cy + int(115 * sc), cx + int(35 * sc), cy + int(210 * sc)], fill=(230, 230, 235, 220), width=max(2, int(5 * sc)))

    # Cuello y orejas
    draw.rounded_rectangle([cx - int(30 * sc), cy - int(10 * sc), cx + int(30 * sc), cy + int(95 * sc)], radius=int(16 * sc), fill=shad)

    if cfg.get("is_robot"):
        # Antena y cabeza robot
        draw.line([cx, cy - int(200 * sc), cx, cy - int(250 * sc)], fill=shad, width=max(2, int(8 * sc)))
        draw.ellipse([cx - int(16 * sc), cy - int(268 * sc), cx + int(16 * sc), cy - int(236 * sc)], fill=hair)
        draw.rounded_rectangle([cx - int(105 * sc), cy - int(205 * sc), cx + int(105 * sc), cy + int(5 * sc)], radius=int(42 * sc), fill=skin, outline=shad, width=max(2, int(6 * sc)))
        draw.rounded_rectangle([cx - int(80 * sc), cy - int(165 * sc), cx + int(80 * sc), cy - int(35 * sc)], radius=int(24 * sc), fill=(22, 32, 46, 255))
        eye_c = (255, 90, 100, 255) if expr == "enojado" else ((110, 255, 165, 255) if expr == "feliz" else (80, 225, 255, 255))
        for ex in (cx - int(36 * sc), cx + int(36 * sc)):
            if expr == "feliz":
                draw.arc([ex - int(16 * sc), cy - int(135 * sc), ex + int(16 * sc), cy - int(105 * sc)], 180, 360, fill=eye_c, width=max(2, int(7 * sc)))
            else:
                draw.ellipse([ex - int(14 * sc), cy - int(135 * sc), ex + int(14 * sc), cy - int(105 * sc)], fill=eye_c)
        if expr == "sorprendido":
            draw.ellipse([cx - int(14 * sc), cy - int(82 * sc), cx + int(14 * sc), cy - int(54 * sc)], outline=eye_c, width=max(2, int(5 * sc)))
        elif expr == "enojado":
            draw.line([cx - int(32 * sc), cy - int(60 * sc), cx + int(32 * sc), cy - int(60 * sc)], fill=eye_c, width=max(2, int(6 * sc)))
        else:
            draw.arc([cx - int(30 * sc), cy - int(85 * sc), cx + int(30 * sc), cy - int(52 * sc)], 10, 170, fill=eye_c, width=max(2, int(6 * sc)))
        return

    draw.ellipse([cx - int(106 * sc), cy - int(115 * sc), cx - int(70 * sc), cy - int(60 * sc)], fill=shad)
    draw.ellipse([cx + int(70 * sc), cy - int(115 * sc), cx + int(106 * sc), cy - int(60 * sc)], fill=shad)

    # Cabeza
    draw.ellipse([cx - int(92 * sc), cy - int(205 * sc), cx + int(92 * sc), cy + int(5 * sc)], fill=skin)

    # Barba
    if cfg.get("beard") == "full":
        draw.pieslice([cx - int(88 * sc), cy - int(90 * sc), cx + int(88 * sc), cy + int(6 * sc)], 0, 180, fill=hair)
    elif cfg.get("beard") == "stubble":
        draw.pieslice([cx - int(86 * sc), cy - int(85 * sc), cx + int(86 * sc), cy + int(5 * sc)], 0, 180, fill=(hair[0], hair[1], hair[2], 70))

    # Cabello superior
    if hs in ("long", "short", "bob", "fade", "bun"):
        draw.pieslice([cx - int(95 * sc), cy - int(212 * sc), cx + int(95 * sc), cy - int(75 * sc)], 180, 360, fill=hair)
    elif hs == "bangs_long":
        draw.pieslice([cx - int(95 * sc), cy - int(212 * sc), cx + int(95 * sc), cy - int(85 * sc)], 180, 360, fill=hair)
        draw.rectangle([cx - int(78 * sc), cy - int(152 * sc), cx + int(78 * sc), cy - int(128 * sc)], fill=hair)
    elif hs == "spiky":
        draw.pieslice([cx - int(94 * sc), cy - int(214 * sc), cx + int(94 * sc), cy - int(95 * sc)], 180, 360, fill=hair)
        for sx in (-45, -15, 15, 45):
            draw.polygon([(cx + int((sx - 18) * sc), cy - int(180 * sc)), (cx + int(sx * sc), cy - int(230 * sc)), (cx + int((sx + 18) * sc), cy - int(180 * sc))], fill=hair)
    elif hs == "bald_sides":
        draw.ellipse([cx - int(102 * sc), cy - int(155 * sc), cx - int(68 * sc), cy - int(95 * sc)], fill=hair)
        draw.ellipse([cx + int(68 * sc), cy - int(155 * sc), cx + int(102 * sc), cy - int(95 * sc)], fill=hair)
    elif hs == "baby_curl":
        draw.arc([cx - int(22 * sc), cy - int(232 * sc), cx + int(22 * sc), cy - int(188 * sc)], 0, 300, fill=hair, width=max(2, int(8 * sc)))
    elif hs == "cap":
        draw.pieslice([cx - int(96 * sc), cy - int(218 * sc), cx + int(96 * sc), cy - int(95 * sc)], 180, 360, fill=(32, 36, 46, 255))
        draw.rounded_rectangle([cx - int(40 * sc), cy - int(162 * sc), cx + int(125 * sc), cy - int(136 * sc)], radius=int(10 * sc), fill=(22, 26, 34, 255))
    elif hs == "hood_up":
        draw.pieslice([cx - int(115 * sc), cy - int(218 * sc), cx + int(115 * sc), cy - int(60 * sc)], 180, 360, fill=shirt)

    # Rubor y líneas de edad
    if not cfg.get("mysterious"):
        draw.ellipse([cx - int(68 * sc), cy - int(72 * sc), cx - int(32 * sc), cy - int(48 * sc)], fill=(235, 140, 128, 95))
        draw.ellipse([cx + int(32 * sc), cy - int(72 * sc), cx + int(68 * sc), cy - int(48 * sc)], fill=(235, 140, 128, 95))
        draw.arc([cx - int(8 * sc), cy - int(95 * sc), cx + int(10 * sc), cy - int(58 * sc)], 270, 90, fill=shad, width=max(2, int(4 * sc)))
    if cfg.get("age"):
        draw.arc([cx - int(55 * sc), cy - int(175 * sc), cx + int(55 * sc), cy - int(158 * sc)], 190, 350, fill=shad, width=max(1, int(3 * sc)))

    # Ojos
    eye_col = (130, 235, 255, 255) if cfg.get("mysterious") else (26, 24, 26, 255)
    for ex in (cx - int(36 * sc), cx + int(36 * sc)):
        draw.ellipse([ex - int(11 * sc), cy - int(122 * sc), ex + int(11 * sc), cy - int(96 * sc)], fill=eye_col)
        if not cfg.get("mysterious"):
            draw.ellipse([ex - int(6 * sc), cy - int(118 * sc), ex, cy - int(112 * sc)], fill=(255, 255, 255, 230))

    # Lentes
    if cfg.get("glasses"):
        for ex in (cx - int(38 * sc), cx + int(38 * sc)):
            draw.ellipse([ex - int(28 * sc), cy - int(134 * sc), ex + int(28 * sc), cy - int(82 * sc)], outline=(38, 40, 48, 245), width=max(2, int(5 * sc)))
        draw.line([cx - int(10 * sc), cy - int(110 * sc), cx + int(10 * sc), cy - int(110 * sc)], fill=(38, 40, 48, 245), width=max(2, int(5 * sc)))

    # Cejas
    brow_col = (80, 84, 100, 255) if cfg.get("mysterious") else hair
    if expr == "enojado":
        draw.line([cx - int(56 * sc), cy - int(146 * sc), cx - int(18 * sc), cy - int(128 * sc)], fill=brow_col, width=max(2, int(7 * sc)))
        draw.line([cx + int(56 * sc), cy - int(146 * sc), cx + int(18 * sc), cy - int(128 * sc)], fill=brow_col, width=max(2, int(7 * sc)))
    elif expr == "triste":
        draw.line([cx - int(56 * sc), cy - int(130 * sc), cx - int(18 * sc), cy - int(146 * sc)], fill=brow_col, width=max(2, int(6 * sc)))
        draw.line([cx + int(56 * sc), cy - int(130 * sc), cx + int(18 * sc), cy - int(146 * sc)], fill=brow_col, width=max(2, int(6 * sc)))
    elif expr == "pensativo":
        draw.line([cx - int(55 * sc), cy - int(136 * sc), cx - int(18 * sc), cy - int(136 * sc)], fill=brow_col, width=max(2, int(6 * sc)))
        draw.arc([cx + int(16 * sc), cy - int(156 * sc), cx + int(56 * sc), cy - int(132 * sc)], 190, 350, fill=brow_col, width=max(2, int(6 * sc)))
    elif expr == "sorprendido":
        draw.arc([cx - int(56 * sc), cy - int(156 * sc), cx - int(16 * sc), cy - int(132 * sc)], 190, 350, fill=brow_col, width=max(2, int(6 * sc)))
        draw.arc([cx + int(16 * sc), cy - int(156 * sc), cx + int(56 * sc), cy - int(132 * sc)], 190, 350, fill=brow_col, width=max(2, int(6 * sc)))
    else:
        draw.arc([cx - int(55 * sc), cy - int(146 * sc), cx - int(17 * sc), cy - int(128 * sc)], 190, 350, fill=brow_col, width=max(2, int(6 * sc)))
        draw.arc([cx + int(17 * sc), cy - int(146 * sc), cx + int(55 * sc), cy - int(128 * sc)], 190, 350, fill=brow_col, width=max(2, int(6 * sc)))

    if cfg.get("beard") == "mustache":
        draw.arc([cx - int(32 * sc), cy - int(54 * sc), cx + int(32 * sc), cy - int(28 * sc)], 185, 355, fill=hair, width=max(3, int(10 * sc)))

    # Boca o chupete
    if cfg.get("mysterious"):
        return
    if cfg.get("pacifier") and expr == "neutro":
        draw.ellipse([cx - int(18 * sc), cy - int(48 * sc), cx + int(18 * sc), cy - int(14 * sc)], fill=(120, 210, 245, 255), outline=(255, 255, 255, 220), width=max(1, int(3 * sc)))
        draw.ellipse([cx - int(9 * sc), cy - int(38 * sc), cx + int(9 * sc), cy - int(20 * sc)], fill=(255, 235, 130, 255))
        return

    mouth_col = (95, 42, 42, 255)
    if expr == "sorprendido":
        draw.ellipse([cx - int(14 * sc), cy - int(46 * sc), cx + int(14 * sc), cy - int(18 * sc)], fill=mouth_col)
    elif expr in ("enojado", "triste"):
        draw.arc([cx - int(26 * sc), cy - int(38 * sc), cx + int(26 * sc), cy - int(12 * sc)], 195, 345, fill=mouth_col, width=max(2, int(6 * sc)))
    elif expr == "feliz":
        draw.arc([cx - int(28 * sc), cy - int(52 * sc), cx + int(28 * sc), cy - int(18 * sc)], 15, 165, fill=mouth_col, width=max(2, int(6 * sc)))
    elif expr == "pensativo":
        draw.line([cx - int(18 * sc), cy - int(32 * sc), cx + int(18 * sc), cy - int(36 * sc)], fill=mouth_col, width=max(2, int(5 * sc)))
    else:
        draw.arc([cx - int(22 * sc), cy - int(42 * sc), cx + int(22 * sc), cy - int(22 * sc)], 15, 165, fill=(135, 80, 75, 255), width=max(2, int(5 * sc)))


def paste_custom_png(canvas: Image.Image, png_img: Image.Image, cx: int, desk_y: int, sf: float, solo: bool) -> None:
    max_w = int((560 if solo else 410) * sf)
    max_h = int((690 if solo else 540) * sf)
    pw, ph = png_img.size
    ratio = min(max_w / max(1, pw), max_h / max(1, ph))
    nw, nh = max(1, int(pw * ratio)), max(1, int(ph * ratio))
    resized = png_img.resize((nw, nh), Image.Resampling.LANCZOS)
    px = cx - nw // 2
    py = desk_y - nh + int(12 * sf)
    canvas.alpha_composite(resized, (px, py))


def build_character_layer(
    w: int, h: int, disp: str, p1: str, e1: str, p2: str, e2: str, custom_imgs: Dict[str, Image.Image]
) -> Image.Image:
    sf = w / float(BASE_W)
    desk_y = int(1445 * sf)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    def place(pid: str, expr: str, cx: int, solo: bool) -> None:
        if pid in custom_imgs:
            paste_custom_png(layer, custom_imgs[pid], cx, desk_y, sf, solo)
        else:
            draw_vector_char(d, cx, desk_y, sf, pid, expr, solo)

    if disp == "dos":
        place(p1, e1, int(310 * sf), False)
        place(p2, e2, int(770 * sf), False)
    else:
        place(p1, e1, int(540 * sf), True)
    return layer


def draw_effect(
    canvas: Image.Image,
    w: int, h: int,
    efecto: str,
    progress: float,
    t_global: float,
    badge: str,
    numero: int,
    font_badge: ImageFont.FreeTypeFont,
    font_num: ImageFont.FreeTypeFont,
    font_sym: ImageFont.FreeTypeFont,
) -> None:
    sf = w / float(BASE_W)
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w // 2, h // 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    gd = ImageDraw.Draw(glow)
    hs = sf * 0.5

    # Partículas ambientales suaves en todas las escenas
    for pi in range(10):
        px = int(((140 + pi * 92 + 25 * math.sin(t_global * 0.8 + pi)) % BASE_W) * sf)
        py = int((520 + ((pi * 87 - t_global * 28) % 860)) * sf)
        pr = max(2, int((4 + (pi % 3) * 2) * sf))
        d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(255, 240, 210, 55))

    if efecto == "burbuja":
        bx = int((540 + 48 * math.sin(progress * math.pi * 2)) * sf)
        by = int((770 - 26 * math.cos(progress * math.pi * 2)) * sf)
        r = int(115 * sf)
        gd.ellipse([bx // 2 - r // 2, by // 2 - r // 2, bx // 2 + r // 2, by // 2 + r // 2], outline=(190, 225, 255, 190), width=max(2, int(14 * hs)))
        d.ellipse([bx - r, by - r, bx + r, by + r], fill=(180, 225, 255, 40), outline=(235, 205, 255, 195), width=max(2, int(5 * sf)))
        d.ellipse([bx - int(32 * sf), by - int(32 * sf), bx + int(32 * sf), by + int(32 * sf)], fill=(255, 250, 225, 165))
        d.arc([bx - r + int(18 * sf), by - r + int(18 * sf), bx + r - int(18 * sf), by + r - int(18 * sf)], 200, 270, fill=(255, 255, 255, 220), width=max(2, int(7 * sf)))

    elif efecto == "ondas":
        pts1 = [(int((315 + k * 8) * sf), int((1020 + 18 * math.sin(k * 0.45 + progress * 9)) * sf)) for k in range(34)]
        pts2 = [(int((595 + k * 8) * sf), int((1070 + 16 * math.cos(k * 0.45 + progress * 9)) * sf)) for k in range(32)]
        gd.line([(x // 2, y // 2) for x, y in pts1], fill=(120, 240, 255, 210), width=max(2, int(16 * hs)))
        gd.line([(x // 2, y // 2) for x, y in pts2], fill=(255, 100, 175, 210), width=max(2, int(16 * hs)))
        gd.line([int(595 * hs), int(810 * hs), int(505 * hs), int(1190 * hs)], fill=(255, 110, 175, 220), width=max(2, int(18 * hs)))
        d.line(pts1, fill=(200, 250, 255, 245), width=max(2, int(7 * sf)))
        d.line(pts2, fill=(255, 155, 195, 245), width=max(2, int(7 * sf)))
        d.line([int(595 * sf), int(810 * sf), int(505 * sf), int(1190 * sf)], fill=(255, 160, 200, 250), width=max(2, int(8 * sf)))

    elif efecto == "rayos":
        cx, cy = int(540 * sf), int(1010 * sf)
        for i in range(24):
            ang = (i * (2 * math.pi / 24)) + progress * 0.7
            r1 = (155 + (i % 3) * 40) * sf
            r2 = (520 + (i % 2) * 145) * sf
            col = (255, 235, 160, 165) if i % 2 == 0 else (160, 230, 255, 145)
            d.line([cx + math.cos(ang) * r1, cy + math.sin(ang) * r1, cx + math.cos(ang) * r2, cy + math.sin(ang) * r2], fill=col, width=max(2, int(5 * sf)))

    elif efecto == "corazon":
        cx, cy = int(540 * sf), int(1255 * sf)
        sc = (1.0 + 0.09 * math.sin(progress * math.pi * 6)) * sf
        r = int(58 * sc)
        gd.ellipse([(cx - r - int(30 * sc)) // 2, (cy - r) // 2, (cx + r + int(30 * sc)) // 2, (cy + int(110 * sc)) // 2], fill=(255, 50, 95, 160))
        d.ellipse([cx - r - int(32 * sc), cy - r, cx + int(8 * sc), cy + int(22 * sc)], fill=(245, 45, 85, 245))
        d.ellipse([cx - int(8 * sc), cy - r, cx + r + int(32 * sc), cy + int(22 * sc)], fill=(245, 45, 85, 245))
        d.polygon([(cx - r - int(28 * sc), cy - int(6 * sc)), (cx + r + int(28 * sc), cy - int(6 * sc)), (cx, cy + int(115 * sc))], fill=(245, 45, 85, 245))

    elif efecto == "contador":
        cx, cy, r = int(540 * sf), int(815 * sf), int(155 * sf)
        end_deg = -90 + int(360 * (1.0 - progress))
        gd.arc([cx // 2 - r // 2 - 6, cy // 2 - r // 2 - 6, cx // 2 + r // 2 + 6, cy // 2 + r // 2 + 6], -90, end_deg, fill=(255, 105, 130, 220), width=max(3, int(20 * hs)))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(38, 34, 54, 175), outline=(120, 215, 240, 220), width=max(2, int(9 * sf)))
        d.arc([cx - r - int(12 * sf), cy - r - int(12 * sf), cx + r + int(12 * sf), cy + r + int(12 * sf)], -90, end_deg, fill=(255, 110, 130, 250), width=max(3, int(13 * sf)))
        cur_num = max(1, int(math.ceil(numero * (1.0 - progress * 0.99))))
        txt = str(cur_num)
        bb = d.textbbox((0, 0), txt, font=font_num)
        d.text((cx - (bb[2] - bb[0]) // 2, cy - (bb[3] - bb[1]) // 2 - int(12 * sf)), txt, font=font_num, fill=(255, 255, 255, 255))

    elif efecto == "idea":
        cx, cy = int(540 * sf), int((760 - 15 * math.sin(progress * math.pi * 2)) * sf)
        r = int(75 * sf)
        gd.ellipse([cx // 2 - r, cy // 2 - r, cx // 2 + r, cy // 2 + r], fill=(255, 220, 90, 175))
        for i in range(8):
            ang = i * (math.pi / 4) + progress * 0.4
            d.line([cx + math.cos(ang) * 95 * sf, cy + math.sin(ang) * 95 * sf, cx + math.cos(ang) * 140 * sf, cy + math.sin(ang) * 140 * sf], fill=(255, 235, 125, 235), width=max(2, int(7 * sf)))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 224, 95, 245), outline=(255, 248, 200, 255), width=max(2, int(5 * sf)))
        d.rounded_rectangle([cx - int(32 * sf), cy + int(58 * sf), cx + int(32 * sf), cy + int(105 * sf)], radius=int(10 * sf), fill=(180, 190, 205, 255))

    elif efecto == "duda":
        for idx, (ox, oy, spd, col) in enumerate([(-130, 740, 1.0, (140, 225, 255, 245)), (0, 690, 1.4, (255, 215, 120, 250)), (135, 755, 0.8, (205, 170, 255, 240))]):
            px = int((540 + ox) * sf)
            py = int((oy - 22 * math.sin(progress * math.pi * 2 * spd + idx)) * sf)
            gd.text((px // 2 - int(22 * hs), py // 2 - int(45 * hs)), "?", font=font_sym, fill=col)
            d.text((px - int(22 * sf), py - int(45 * sf)), "?", font=font_sym, fill=col)

    elif efecto == "alerta":
        cx, cy = int(540 * sf), int(790 * sf)
        pulse = 0.5 + 0.5 * math.sin(progress * math.pi * 6)
        r = int((110 + 10 * pulse) * sf)
        pts = [(cx, cy - r), (cx - r, cy + int(r * 0.82)), (cx + r, cy + int(r * 0.82))]
        gd.polygon([(x // 2, y // 2) for x, y in pts], fill=(255, 65, 80, int(130 + 90 * pulse)))
        d.polygon(pts, fill=(45, 18, 26, 220), outline=(255, 85, 95, 250), width=max(3, int(8 * sf)))
        bb = d.textbbox((0, 0), "!", font=font_num)
        d.text((cx - (bb[2] - bb[0]) // 2, cy - int(48 * sf)), "!", font=font_num, fill=(255, 120, 125, 255))

    elif efecto == "estrellas":
        for i in range(9):
            ang = i * (2 * math.pi / 9) + progress * 0.8
            dist = (150 + (i % 3) * 70 + 35 * progress) * sf
            sx = int(540 * sf + math.cos(ang) * dist)
            sy = int(850 * sf + math.sin(ang) * dist * 0.75)
            sr = int((14 + (i % 3) * 6) * sf)
            col = (255, 225, 105, 245) if i % 2 == 0 else (130, 235, 255, 245)
            pts = [(sx, sy - sr), (sx + sr // 3, sy - sr // 3), (sx + sr, sy), (sx + sr // 3, sy + sr // 3), (sx, sy + sr), (sx - sr // 3, sy + sr // 3), (sx - sr, sy), (sx - sr // 3, sy - sr // 3)]
            gd.polygon([(x // 2, y // 2) for x, y in pts], fill=col)
            d.polygon(pts, fill=col)

    if badge.strip():
        txt_b = badge.strip()
        bb = d.textbbox((0, 0), txt_b, font=font_badge)
        bw = (bb[2] - bb[0]) + int(72 * sf)
        bh = (bb[3] - bb[1]) + int(38 * sf)
        bx = w // 2 - bw // 2
        by = int(660 * sf)
        is_ok = txt_b.startswith("✓")
        is_gold = txt_b.startswith("★")
        border_col = (95, 235, 165, 240) if is_ok else ((255, 215, 100, 240) if is_gold else (255, 115, 125, 240))
        txt_col = (145, 250, 195, 255) if is_ok else ((255, 230, 140, 255) if is_gold else (255, 155, 160, 255))
        gd.rounded_rectangle([bx // 2, by // 2, (bx + bw) // 2, (by + bh) // 2], radius=max(4, bh // 4), outline=border_col, width=max(2, int(8 * hs)))
        d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh // 2, fill=(20, 16, 28, 225), outline=border_col, width=max(2, int(4 * sf)))
        d.text((bx + int(36 * sf), by + int(15 * sf)), txt_b, font=font_badge, fill=txt_col)

    glow = glow.filter(ImageFilter.GaussianBlur(max(2, int(10 * sf)))).resize((w, h), Image.Resampling.BILINEAR)
    canvas.alpha_composite(glow)
    canvas.alpha_composite(ov)


def build_subtitle_chunks(word_timings: List[Tuple[float, float, str]], max_words: int = 4) -> List[List[Tuple[float, float, str]]]:
    return [word_timings[i : i + max_words] for i in range(0, len(word_timings), max_words)]


def draw_subtitles(
    canvas: Image.Image, w: int, h: int, chunks: List[List[Tuple[float, float, str]]], t_global: float, font_reg: ImageFont.FreeTypeFont, font_bold: ImageFont.FreeTypeFont
) -> None:
    sf = w / float(BASE_W)
    active_chunk = next((ch for ch in chunks if ch[0][0] - 0.08 <= t_global <= ch[-1][1] + 0.18), None)
    if active_chunk is None:
        return

    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    lines: List[List[Tuple[float, float, str, bool]]] = [[]]
    cur_w, space_w = 0, int(18 * sf)
    max_line_w = int(880 * sf)

    for ws, we, wtxt in active_chunk:
        is_act = ws <= t_global <= we + 0.06
        f = font_bold if is_act else font_reg
        ww = d.textbbox((0, 0), wtxt, font=f)[2]
        if lines[-1] and cur_w + space_w + ww > max_line_w:
            lines.append([])
            cur_w = 0
        lines[-1].append((ws, we, wtxt, is_act))
        cur_w += (space_w if len(lines[-1]) > 1 else 0) + ww

    y = int(330 * sf)
    for line in lines:
        widths = [d.textbbox((0, 0), wtxt, font=(font_bold if is_act else font_reg))[2] for _, _, wtxt, is_act in line]
        total_w = sum(widths) + space_w * max(0, len(line) - 1)
        x = (w - total_w) // 2
        for idx, (_, _, wtxt, is_act) in enumerate(line):
            f = font_bold if is_act else font_reg
            off = max(1, int(2 * sf))
            if is_act:
                d.text((x + off, y + off), wtxt, font=f, fill=(0, 0, 0, 175))
                d.text((x, y), wtxt, font=f, fill=(255, 255, 255, 255))
            else:
                d.text((x + off, y + off), wtxt, font=f, fill=(0, 0, 0, 130))
                d.text((x, y), wtxt, font=f, fill=(165, 170, 188, 225))
            x += widths[idx] + space_w
        y += int(82 * sf)
    canvas.alpha_composite(ov)


def align_words(display_text: str, wb: List[Tuple[float, float, str]], dur: float, offset: float) -> List[Tuple[float, float, str]]:
    tokens = display_text.strip().split()
    if not tokens:
        return []
    if len(wb) == len(tokens):
        return [(offset + s, offset + e, tok) for (s, e, _), tok in zip(wb, tokens)]
    if wb:
        return [(offset + wb[min(len(wb) - 1, int(i * len(wb) / len(tokens)))][0], offset + max(wb[min(len(wb) - 1, int(i * len(wb) / len(tokens)))][1], wb[min(len(wb) - 1, int(i * len(wb) / len(tokens)))][0] + 0.12), tok) for i, tok in enumerate(tokens)]
    step = dur / len(tokens)
    return [(offset + i * step, offset + (i + 1) * step, tok) for i, tok in enumerate(tokens)]


def normalize_scene(sc: Dict, valid_chars: List[str]) -> Dict:
    # Compatible con JSON nuevo y antiguo
    disp = sc.get("disposicion", "dos" if sc.get("enfoque", "pareja") == "pareja" else "uno")
    if disp not in ("dos", "uno"):
        disp = "dos"
    p1 = sc.get("personaje1")
    p2 = sc.get("personaje2")
    if not p1:
        p1 = "hombre_moreno" if sc.get("enfoque") == "hombre" else "mujer_morena"
    if not p2:
        p2 = "hombre_moreno"
    if p1 not in valid_chars:
        p1 = valid_chars[0]
    if p2 not in valid_chars:
        p2 = valid_chars[min(1, len(valid_chars) - 1)]

    e1 = sc.get("expr1", sc.get("expr_mujer" if sc.get("enfoque") != "hombre" else "expr_hombre", "neutro"))
    e2 = sc.get("expr2", sc.get("expr_hombre", "neutro"))
    if e1 not in EXPRESSIONS: e1 = "neutro"
    if e2 not in EXPRESSIONS: e2 = "neutro"
    ef = sc.get("efecto", "ninguno")
    if ef not in EFFECTS: ef = "ninguno"

    return {
        "texto": str(sc.get("texto", "")),
        "disposicion": disp,
        "personaje1": p1,
        "expr1": e1,
        "personaje2": p2,
        "expr2": e2,
        "efecto": ef,
        "badge": str(sc.get("badge", "")),
        "numero": max(1, min(10, int(sc.get("numero", 3)))),
    }


def render_preview_frame(sc: Dict, w: int, h: int, custom_imgs: Dict[str, Image.Image]) -> Image.Image:
    sf = w / float(BASE_W)
    font_reg = find_font(int(60 * sf), bold=False)
    font_bold = find_font(int(62 * sf), bold=True)
    font_badge = find_font(int(40 * sf), bold=True)
    font_num = find_font(int(120 * sf), bold=True)
    font_sym = find_font(int(110 * sf), bold=True)

    frame = build_background(w, h)
    char_layer = build_character_layer(w, h, sc["disposicion"], sc["personaje1"], sc["expr1"], sc["personaje2"], sc["expr2"], custom_imgs)
    frame = Image.alpha_composite(frame, char_layer)
    draw_effect(frame, w, h, sc["efecto"], 0.35, 1.2, sc.get("badge", ""), int(sc.get("numero", 3)), font_badge, font_num, font_sym)
    words = align_words(sc["texto"], [], 2.0, 0.0)
    chunks = build_subtitle_chunks(words, 4)
    draw_subtitles(frame, w, h, chunks, 0.4, font_reg, font_bold)
    return frame.convert("RGB")


def generate_video(
    scenes: List[Dict],
    scene_audios: List[Optional[Tuple[str, bytes]]],
    voice_id: str,
    rate_str: str,
    w: int, h: int, fps: int,
    sfx_on: bool,
    music_bytes: Optional[bytes],
    music_ext: str,
    music_vol: float,
    custom_imgs: Dict[str, Image.Image],
    out_path: str,
    progress_cb,
) -> None:
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    sf = w / float(BASE_W)
    font_reg = find_font(int(60 * sf), bold=False)
    font_bold = find_font(int(62 * sf), bold=True)
    font_badge = find_font(int(40 * sf), bold=True)
    font_num = find_font(int(120 * sf), bold=True)
    font_sym = find_font(int(110 * sf), bold=True)

    with tempfile.TemporaryDirectory() as tmp:
        scene_meta = []
        all_words: List[Tuple[float, float, str]] = []
        narration_wav = os.path.join(tmp, "narration.wav")
        sr = 44100
        pad_len = int(0.18 * sr)
        cur_t = 0.0
        pcm_arrays = []

        sfx_pop = make_sfx_pop(sr)
        sfx_tick = make_sfx_tick(sr)

        for i, sc in enumerate(scenes):
            progress_cb(0.05 + 0.25 * (i / max(1, len(scenes))), f"Procesando audio escena {i + 1}/{len(scenes)}...")
            wav_p = os.path.join(tmp, f"s_{i}.wav")
            ext_audio = scene_audios[i]

            if ext_audio is not None:
                ext_name, ext_bytes = ext_audio
                raw_p = os.path.join(tmp, f"ext_{i}_{ext_name}")
                with open(raw_p, "wb") as ef:
                    ef.write(ext_bytes)
                dur = audio_to_wav_and_dur(ffmpeg_exe, raw_p, wav_p)
                wb = []
            else:
                mp3_p = os.path.join(tmp, f"tts_{i}.mp3")
                wb = run_tts(sc["texto"], voice_id, rate_str, mp3_p)
                dur = audio_to_wav_and_dur(ffmpeg_exe, mp3_p, wav_p)

            with wave.open(wav_p, "rb") as wf:
                arr = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0

            arr_padded = np.concatenate([arr, np.zeros(pad_len, dtype=np.float32)])

            # Efectos de sonido integrados (SFX)
            if sfx_on:
                if sc.get("badge", "").strip() and len(arr_padded) > len(sfx_pop) + 2200:
                    arr_padded[2200 : 2200 + len(sfx_pop)] += sfx_pop
                if sc.get("efecto") == "contador":
                    n_cnt = max(1, int(sc.get("numero", 3)))
                    step_s = dur / n_cnt
                    for k in range(n_cnt):
                        pos = int(k * step_s * sr)
                        if pos + len(sfx_tick) < len(arr_padded):
                            arr_padded[pos : pos + len(sfx_tick)] += sfx_tick

            pcm_arrays.append(np.clip(arr_padded * 32767.0, -32768, 32767).astype(np.int16))
            scene_dur = len(arr_padded) / float(sr)
            all_words.extend(align_words(sc["texto"], wb, dur, cur_t))
            scene_meta.append((cur_t, cur_t + scene_dur, sc))
            cur_t += scene_dur

        full_pcm = np.concatenate(pcm_arrays)
        with wave.open(narration_wav, "wb") as out_w:
            out_w.setnchannels(1)
            out_w.setsampwidth(2)
            out_w.setframerate(sr)
            out_w.writeframes(full_pcm.tobytes())

        sub_chunks = build_subtitle_chunks(all_words, max_words=4)
        bg_base = build_background(w, h)

        char_cache: Dict[Tuple[str, str, str, str, str], Image.Image] = {}
        for _, _, sc in scene_meta:
            key = (sc["disposicion"], sc["personaje1"], sc["expr1"], sc["personaje2"], sc["expr2"])
            if key not in char_cache:
                char_cache[key] = build_character_layer(w, h, *key, custom_imgs)

        music_path = None
        if music_bytes:
            music_path = os.path.join(tmp, f"bg_music.{music_ext}")
            with open(music_path, "wb") as mf:
                mf.write(music_bytes)

        cmd = [ffmpeg_exe, "-y", "-f", "rawvideo", "-vcodec", "rawvideo", "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(fps), "-i", "-", "-i", narration_wav]
        if music_path:
            cmd += [
                "-stream_loop", "-1", "-i", music_path,
                "-filter_complex", f"[1:a]volume=1.0[v];[2:a]volume={music_vol:.2f}[m];[v][m]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "0:v:0", "-map", "[aout]",
            ]
        else:
            cmd += ["-map", "0:v:0", "-map", "1:a:0"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "19", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out_path]

        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        total_frames = max(1, int(math.ceil(cur_t * fps)))

        try:
            for f_idx in range(total_frames):
                t_g = f_idx / float(fps)
                if f_idx % 12 == 0:
                    progress_cb(0.30 + 0.68 * (f_idx / total_frames), f"Renderizando video ({int(100 * f_idx / total_frames)}%)...")

                s_start, s_end, sc = scene_meta[-1]
                for st_t, en_t, item in scene_meta:
                    if st_t <= t_g < en_t:
                        s_start, s_end, sc = st_t, en_t, item
                        break

                dur_s = max(0.01, s_end - s_start)
                prog = min(1.0, max(0.0, (t_g - s_start) / dur_s))

                frame = bg_base.copy()
                char_img = char_cache[(sc["disposicion"], sc["personaje1"], sc["expr1"], sc["personaje2"], sc["expr2"])]

                scale = 1.0 + 0.05 * prog
                nw, nh = int(w * scale), int(h * scale)
                scaled_c = char_img.resize((nw, nh), Image.Resampling.BILINEAR)
                crop_c = scaled_c.crop(((nw - w) // 2, (nh - h) // 2, (nw - w) // 2 + w, (nh - h) // 2 + h))
                frame = Image.alpha_composite(frame, crop_c)

                draw_effect(frame, w, h, sc["efecto"], prog, t_g, sc.get("badge", ""), int(sc.get("numero", 3)), font_badge, font_num, font_sym)
                draw_subtitles(frame, w, h, sub_chunks, t_g, font_reg, font_bold)
                proc.stdin.write(frame.convert("RGB").tobytes())
        finally:
            if proc.stdin:
                proc.stdin.close()
            proc.wait()

    progress_cb(1.0, "¡Video listo!")


# =============================================================================
# INTERFAZ STREAMLIT (OPTIMIZADA PARA TELÉFONO)
# =============================================================================
st.set_page_config(page_title="Estudio de Reels 2D", layout="wide")
st.title("Estudio de Reels 2D (100% Gratis)")
st.caption("Personajes diversos o propios PNG · Audio externo por escena · Efectos neón · JSON al instante.")

if "scenes" not in st.session_state:
    st.session_state.scenes = [dict(s) for s in DEFAULT_SCENES]
if "scene_ver" not in st.session_state:
    st.session_state.scene_ver = 0
if "expand_all" not in st.session_state:
    st.session_state.expand_all = True

with st.sidebar:
    st.header("Configuración general")
    res_opt = st.selectbox("Calidad", ["720×1280 (Rápido para celular)", "1080×1920 (Full HD)"], index=0)
    out_w, out_h = (720, 1280) if res_opt.startswith("720") else (1080, 1920)
    fps = st.selectbox("Fluidez (FPS)", [24, 30], index=0)

    voice_label = st.selectbox("Voz automática (si no subes audio)", list(VOICES.keys()), index=0)
    rate_val = st.slider("Velocidad de voz (%)", -15, 30, 8)
    rate_str = f"{rate_val:+d}%"
    sfx_on = st.checkbox("Efectos de sonido (pop / tick)", value=True)

    music_file = st.file_uploader("Música de fondo opcional", type=["mp3", "wav", "m4a", "ogg"])
    music_vol = st.slider("Volumen música de fondo", 0.04, 0.35, 0.12)

    st.divider()
    st.subheader("Tus personajes PNG")
    uploaded_pngs = st.file_uploader("Sube imágenes PNG (sin fondo)", type=["png"], accept_multiple_files=True)
    custom_imgs: Dict[str, Image.Image] = {}
    if uploaded_pngs:
        for uf in uploaded_pngs:
            try:
                custom_imgs[f"PNG:{uf.name}"] = Image.open(uf).convert("RGBA")
            except Exception:
                pass
        if custom_imgs:
            st.success(f"{len(custom_imgs)} personaje(s) PNG cargados.")

    st.divider()
    st.subheader("Guion JSON")
    json_in = st.text_area("Pega un guion JSON aquí", height=110)
    c_j1, c_j2 = st.columns(2)
    with c_j1:
        if st.button("Cargar JSON", use_container_width=True) and json_in.strip():
            try:
                loaded = json.loads(json_in)
                if isinstance(loaded, list) and len(loaded) > 0:
                    valid_ids = list(CHARACTERS.keys()) + list(custom_imgs.keys())
                    st.session_state.scenes = [normalize_scene(x, valid_ids) for x in loaded]
                    st.session_state.scene_ver += 1
                    st.rerun()
            except Exception as e:
                st.error(f"JSON inválido: {e}")
    with c_j2:
        st.download_button(
            "Exportar JSON",
            data=json.dumps(st.session_state.scenes, ensure_ascii=False, indent=2),
            file_name="guion_reel.json",
            mime="application/json",
            use_container_width=True,
        )

    with st.expander("Ver claves para JSON"):
        st.code(
            "Personajes:\n" + ", ".join(CHARACTERS.keys())
            + "\n\nExpresiones:\n" + ", ".join(EXPRESSIONS)
            + "\n\nEfectos:\n" + ", ".join(EFFECTS)
            + "\n\nDisposición: uno | dos",
            language="text",
        )

all_char_ids = list(CHARACTERS.keys()) + list(custom_imgs.keys())

def char_label(cid: str) -> str:
    return CHARACTERS[cid]["label"] if cid in CHARACTERS else cid

c_top1, c_top2, c_top3 = st.columns([1, 1, 1])
with c_top1:
    if st.button("Expandir todas", use_container_width=True):
        st.session_state.expand_all = True
        st.rerun()
with c_top2:
    if st.button("Contraer todas", use_container_width=True):
        st.session_state.expand_all = False
        st.rerun()
with c_top3:
    if st.button("Restaurar ejemplo", use_container_width=True):
        st.session_state.scenes = [dict(s) for s in DEFAULT_SCENES]
        st.session_state.scene_ver += 1
        st.rerun()

ver = st.session_state.scene_ver
updated_scenes: List[Dict] = []
scene_audios: List[Optional[Tuple[str, bytes]]] = []
delete_idx: Optional[int] = None

for idx, sc in enumerate(st.session_state.scenes):
    sc_n = normalize_scene(sc, all_char_ids)
    title_preview = sc_n["texto"][:40] + ("..." if len(sc_n["texto"]) > 40 else "")
    with st.expander(f"Escena {idx + 1}: {title_preview}", expanded=st.session_state.expand_all):
        texto = st.text_area("Texto / Subtítulos", sc_n["texto"], key=f"txt_{ver}_{idx}", height=68)
        badge = st.text_input("Etiqueta opcional (✓ verde | ★ dorado | ✕ rojo)", sc_n["badge"], key=f"bdg_{ver}_{idx}")

        col_a, col_b = st.columns(2)
        with col_a:
            disp = st.selectbox("Personajes en escena", ["dos", "uno"], index=["dos", "uno"].index(sc_n["disposicion"]), key=f"dsp_{ver}_{idx}")
            p1 = st.selectbox("Personaje 1 (Izq/Centro)", all_char_ids, index=all_char_ids.index(sc_n["personaje1"]), format_func=char_label, key=f"p1_{ver}_{idx}")
            e1 = st.selectbox("Expresión 1", EXPRESSIONS, index=EXPRESSIONS.index(sc_n["expr1"]), key=f"e1_{ver}_{idx}")
        with col_b:
            efecto = st.selectbox("Efecto animado", EFFECTS, index=EFFECTS.index(sc_n["efecto"]), key=f"ef_{ver}_{idx}")
            if disp == "dos":
                p2 = st.selectbox("Personaje 2 (Derecha)", all_char_ids, index=all_char_ids.index(sc_n["personaje2"]), format_func=char_label, key=f"p2_{ver}_{idx}")
                e2 = st.selectbox("Expresión 2", EXPRESSIONS, index=EXPRESSIONS.index(sc_n["expr2"]), key=f"e2_{ver}_{idx}")
            else:
                p2, e2 = sc_n["personaje2"], sc_n["expr2"]
            numero = st.number_input("Número contador", 1, 10, sc_n["numero"], key=f"num_{ver}_{idx}") if efecto == "contador" else sc_n["numero"]

        ext_audio = st.file_uploader("Audio propio opcional para esta escena (mp3/wav/m4a)", type=["mp3", "wav", "m4a", "ogg", "aac"], key=f"aud_{ver}_{idx}")
        scene_audios.append((ext_audio.name, ext_audio.read()) if ext_audio else None)

        cur_sc = {
            "texto": texto, "disposicion": disp,
            "personaje1": p1, "expr1": e1, "personaje2": p2, "expr2": e2,
            "efecto": efecto, "badge": badge, "numero": int(numero),
        }
        updated_scenes.append(cur_sc)

        c_p, c_d = st.columns([2, 1])
        with c_p:
            if st.button("👁️ Vista previa de escena", key=f"prev_{ver}_{idx}", use_container_width=True):
                st.image(render_preview_frame(cur_sc, 540, 960, custom_imgs), width=260)
        with c_d:
            if len(st.session_state.scenes) > 1 and st.button("🗑️ Borrar", key=f"del_{ver}_{idx}", use_container_width=True):
                delete_idx = idx

st.session_state.scenes = updated_scenes

if delete_idx is not None:
    st.session_state.scenes.pop(delete_idx)
    st.session_state.scene_ver += 1
    st.rerun()

# Botón SIEMPRE al final de las escenas para no tener que subir
if st.button("➕ Agregar otra escena aquí abajo", use_container_width=True):
    st.session_state.scenes.append({
        "texto": "Nueva frase aquí.",
        "disposicion": "dos",
        "personaje1": "mujer_morena",
        "expr1": "neutro",
        "personaje2": "hombre_moreno",
        "expr2": "neutro",
        "efecto": "ninguno",
        "badge": "",
        "numero": 3,
    })
    st.session_state.scene_ver += 1
    st.rerun()

st.divider()
if st.button("🎬 GENERAR VIDEO MP4", type="primary", use_container_width=True):
    valid_pairs = [(s, a) for s, a in zip(st.session_state.scenes, scene_audios) if s["texto"].strip()]
    if not valid_pairs:
        st.error("Escribe texto al menos en una escena.")
    else:
        v_scenes, v_audios = zip(*valid_pairs)
        pbar = st.progress(0.0, text="Iniciando...")
        out_mp4 = os.path.abspath("reel_generado.mp4")
        m_bytes = music_file.read() if music_file else None
        m_ext = music_file.name.split(".")[-1].lower() if music_file else "mp3"
        generate_video(
            list(v_scenes), list(v_audios),
            VOICES[voice_label], rate_str, out_w, out_h, fps,
            sfx_on, m_bytes, m_ext, music_vol, custom_imgs, out_mp4,
            lambda p, msg: pbar.progress(min(1.0, p), text=msg),
        )
        st.success("¡Video generado!")
        st.video(out_mp4)
        with open(out_mp4, "rb") as vf:
            st.download_button("⬇️ Descargar Reel MP4", vf, file_name="reel_2d.mp4", mime="video/mp4", use_container_width=True)
