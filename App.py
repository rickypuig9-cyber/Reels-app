import asyncio
import base64
import io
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
import requests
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
}

ART_STYLES = {
    "Ilustración 2D Plana (Distinto y Genial)": "flat 2D vector illustration, warm moody dark lighting, minimalist editorial animation background, fully clothed characters, no text, no letters, no watermark",
    "Estilo Pixar / 3D Suave": "stylized 3D animated film still, soft studio lighting, warm atmosphere, fully clothed, no text, no watermark",
    "Cómic / Novela Gráfica 2D": "clean 2D comic book illustration, vibrant flat colors, soft shadows, fully clothed, no text, no speech bubbles",
    "Anime Cinematográfico": "2D anime background art, atmospheric lighting, Makoto Shinkai style, fully clothed modest attire, no text, no watermark",
    "Pizarra / Sketch Minimalista": "minimalist hand-drawn ink sketch on dark warm slate background, glowing accents, fully clothed, no text",
}

EFFECTS = ["ninguno", "burbuja", "ondas", "rayos", "corazon", "contador", "idea", "duda", "alerta", "estrellas"]
EXPRESSIONS = ["neutro", "sorprendido", "enojado", "feliz", "triste", "pensativo"]
MOTIONS = ["zoom_in", "zoom_out", "pan_izq", "pan_der"]
VISUAL_MODES = ["personajes", "hibrido", "ia_flux", "archivo_propio"]

CHARACTERS: Dict[str, Dict] = {
    "mujer_morena": {"label": "Mujer joven morena", "skin": (214, 162, 128), "shadow": (182, 130, 98), "hair": (28, 22, 22), "shirt": (132, 42, 72), "shirt2": (162, 62, 95), "hs": "long", "sc": 1.0},
    "hombre_moreno": {"label": "Hombre joven moreno", "skin": (208, 155, 120), "shadow": (176, 124, 92), "hair": (26, 22, 22), "shirt": (38, 92, 140), "shirt2": (65, 124, 175), "hs": "short", "beard": "stubble", "sc": 1.0},
    "mujer_negra": {"label": "Mujer negra (afro)", "skin": (122, 78, 54), "shadow": (94, 58, 38), "hair": (20, 16, 16), "shirt": (196, 132, 34), "shirt2": (224, 164, 62), "hs": "afro", "sc": 1.0},
    "hombre_negro": {"label": "Hombre negro (hoodie)", "skin": (112, 70, 48), "shadow": (84, 50, 32), "hair": (20, 16, 16), "shirt": (40, 118, 86), "shirt2": (64, 148, 112), "hs": "short", "beard": "full", "sc": 1.0},
    "mujer_blanca_rubia": {"label": "Mujer blanca rubia", "skin": (244, 208, 188), "shadow": (216, 176, 155), "hair": (218, 180, 96), "shirt": (110, 74, 148), "shirt2": (142, 102, 182), "hs": "bob", "sc": 1.0},
    "hombre_blanco_lentes": {"label": "Hombre blanco con lentes", "skin": (240, 202, 182), "shadow": (212, 170, 148), "hair": (115, 76, 48), "shirt": (76, 82, 94), "shirt2": (106, 114, 128), "hs": "short", "glasses": True, "beard": "full", "sc": 1.0},
    "mujer_asiatica": {"label": "Mujer asiática / china", "skin": (238, 204, 176), "shadow": (208, 172, 144), "hair": (22, 22, 28), "shirt": (196, 78, 88), "shirt2": (224, 108, 118), "hs": "bangs", "sc": 1.0},
    "hombre_asiatico_lentes": {"label": "Hombre asiático con lentes", "skin": (234, 198, 170), "shadow": (204, 166, 138), "hair": (22, 22, 28), "shirt": (46, 68, 112), "shirt2": (76, 102, 150), "hs": "short", "glasses": True, "sc": 1.0},
    "joven_gorra_hoodie": {"label": "Joven con gorra y hoodie", "skin": (228, 184, 154), "shadow": (196, 150, 120), "hair": (46, 34, 28), "shirt": (172, 46, 52), "shirt2": (205, 74, 80), "hs": "cap", "sc": 0.96},
    "anciana": {"label": "Anciana con lentes", "skin": (235, 196, 176), "shadow": (204, 164, 144), "hair": (222, 224, 232), "shirt": (118, 66, 112), "shirt2": (148, 94, 142), "hs": "bun", "glasses": True, "sc": 0.98},
    "anciano": {"label": "Anciano con bigote", "skin": (228, 188, 166), "shadow": (196, 156, 134), "hair": (220, 222, 230), "shirt": (108, 76, 54), "shirt2": (138, 104, 78), "hs": "bald", "glasses": True, "beard": "mustache", "sc": 0.98},
    "nina": {"label": "Niña", "skin": (232, 188, 160), "shadow": (200, 156, 128), "hair": (44, 30, 26), "shirt": (214, 96, 142), "shirt2": (238, 128, 170), "hs": "pigtails", "sc": 0.80},
    "nino": {"label": "Niño", "skin": (230, 186, 158), "shadow": (198, 154, 126), "hair": (58, 38, 26), "shirt": (56, 144, 96), "shirt2": (86, 174, 126), "hs": "spiky", "sc": 0.80},
    "bebe": {"label": "Bebé", "skin": (244, 204, 184), "shadow": (218, 176, 156), "hair": (142, 98, 60), "shirt": (118, 184, 230), "shirt2": (156, 208, 244), "hs": "curl", "pacifier": True, "sc": 0.68},
    "robot": {"label": "Robot", "skin": (150, 166, 186), "shadow": (106, 122, 142), "hair": (80, 220, 255), "shirt": (82, 98, 120), "shirt2": (118, 138, 164), "hs": "robot", "robot": True, "sc": 1.0},
}

DEFAULT_SCENES = [
    {"texto": "¿Sabías que tu cerebro tarda tres segundos en calmar una discusión?", "visual_mode": "personajes", "prompt_imagen": "Warm cozy cafe table background, moody bokeh lights, empty scene without people", "movimiento": "zoom_in", "efecto": "burbuja", "badge": "", "numero": 3, "disposicion": "dos", "personaje1": "mujer_morena", "expr1": "sorprendido", "personaje2": "hombre_asiatico_lentes", "expr2": "pensativo", "habla": "uno"},
    {"texto": "Cuando respondemos desde el enojo sin respirar primero,", "visual_mode": "personajes", "prompt_imagen": "Dark moody living room background with warm lamp light", "movimiento": "pan_izq", "efecto": "alerta", "badge": "✕ Reaccionar sin pensar", "numero": 3, "disposicion": "uno", "personaje1": "joven_gorra_hoodie", "expr1": "enojado", "personaje2": "hombre_moreno", "expr2": "neutro", "habla": "uno"},
    {"texto": "Haz una pausa de tres segundos y escucha con calma.", "visual_mode": "personajes", "prompt_imagen": "Warm sunset sky through window background, peaceful lighting", "movimiento": "zoom_in", "efecto": "contador", "badge": "✓ Escuchar primero", "numero": 3, "disposicion": "dos", "personaje1": "mujer_morena", "expr1": "feliz", "personaje2": "hombre_moreno", "expr2": "feliz", "habla": "ambos"},
]


def get_secret(name: str) -> str:
    try:
        if name in st.secrets:
            return str(st.secrets[name]).strip()
    except Exception:
        pass
    return os.environ.get(name, "").strip()


def find_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    paths = (["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if bold else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"])
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


# =============================================================================
# GROQ + CLOUDFLARE
# =============================================================================
def groq_chat_json(groq_key: str, sys_p: str, user_p: str) -> dict:
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"}
    err = ""
    for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
        r = requests.post(url, headers=headers, json={"model": model, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_p}], "temperature": 0.7, "response_format": {"type": "json_object"}}, timeout=60)
        if r.status_code == 200:
            raw = r.json()["choices"][0]["message"]["content"].strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            return json.loads(raw.strip())
        err = f"{model} ({r.status_code}): {r.text[:220]}"
    raise RuntimeError(f"Error Groq: {err}")


def groq_generate_storyboard(groq_key: str, topic: str, style_name: str, n_sc: int, vm: str) -> List[Dict]:
    char_keys = list(CHARACTERS.keys())
    bg_hint = "empty scenic environment/background without people (because 2D characters will be placed in front)" if vm == "hibrido" else "complete scene with characters wearing full clothes/robes"
    sys_p = (
        "Eres director de Reels 2D en español. Devuelve SIEMPRE JSON {'scenes': [...]}. "
        "REGLA ESTRICTA: En 'prompt_imagen' usa personajes SIEMPRE vestidos (túnicas, ropa modesta) y NUNCA uses naked, nude, bare, blood, gore, kill, weapon, ni texto dentro de la imagen.\n"
        "Campos por escena:\n"
        "- 'texto': frase natural hablada (6 a 14 palabras).\n"
        f"- 'visual_mode': '{vm}'.\n"
        f"- 'prompt_imagen': descripción en INGLÉS ({bg_hint}).\n"
        f"- 'disposicion': 'uno' o 'dos'. 'personaje1' y 'personaje2' de: {char_keys}.\n"
        f"- 'expr1' y 'expr2' de: {EXPRESSIONS}. 'habla': 'uno', 'dos' o 'ambos'.\n"
        f"- 'efecto' de: {EFFECTS} (usa 'ninguno' en la mayoría). 'badge': etiqueta corta ('✓ ...', '✕ ...', '★ ...') solo en 1-2 escenas, si no ''.\n"
        f"- 'numero': 3. 'movimiento' de: {MOTIONS}."
    )
    data = groq_chat_json(groq_key, sys_p, f"Tema: {topic}\nEstilo: {style_name}\nExactamente {n_sc} escenas dinámicas.")
    sc = data.get("scenes", [])
    if not isinstance(sc, list) or not sc:
        raise RuntimeError("La IA no devolvió escenas.")
    return sc


def groq_transcribe_audio(groq_key: str, audio_bytes: bytes, fname: str) -> dict:
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory() as tmp:
        rp, mp = os.path.join(tmp, f"in_{fname}"), os.path.join(tmp, "a.mp3")
        with open(rp, "wb") as f:
            f.write(audio_bytes)
        subprocess.run([ffmpeg_exe, "-y", "-i", rp, "-ar", "16000", "-ac", "1", "-b:a", "48k", mp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        with open(mp, "rb") as af:
            r = requests.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {groq_key}"},
                files={"file": ("audio.mp3", af, "audio/mpeg")},
                data=[("model", "whisper-large-v3-turbo"), ("response_format", "verbose_json"), ("language", "es"), ("timestamp_granularities[]", "word"), ("timestamp_granularities[]", "segment")],
                timeout=90,
            )
        if r.status_code != 200:
            raise RuntimeError(f"Error Whisper {r.status_code}: {r.text[:220]}")
        return r.json()


def groq_enrich_segments(groq_key: str, segs: List[dict], style_name: str, vm: str) -> List[Dict]:
    txt = "\n".join([f"{i+1}. [{s['start']:.2f}-{s['end']:.2f}]: {s['text'].strip()}" for i, s in enumerate(segs)])
    sys_p = (
        f"Convierte estos segmentos en JSON {{'scenes': [...]}} con {len(segs)} elementos. "
        "En 'prompt_imagen' describe escenas seguras (personajes vestidos, sin violencia/desnudez/texto). "
        f"Campos: 'texto', 'visual_mode':'{vm}', 'prompt_imagen', 'disposicion'('uno'|'dos'), 'personaje1', 'personaje2' ({list(CHARACTERS.keys())}), "
        f"'expr1', 'expr2' ({EXPRESSIONS}), 'habla'('uno'|'dos'|'ambos'), 'efecto'({EFFECTS}), 'badge', 'numero':3, 'movimiento'({MOTIONS})."
    )
    out = groq_chat_json(groq_key, sys_p, f"Estilo: {style_name}\n{txt}").get("scenes", [])
    res = []
    for i, s in enumerate(segs):
        it = out[i] if i < len(out) else {}
        it["texto"], it["start_sec"], it["end_sec"] = s["text"].strip(), float(s["start"]), float(s["end"])
        res.append(it)
    return res


def sanitize_prompt(p: str) -> str:
    for b in ("naked", "nude", "nudity", "bare", "unclothed", "blood", "gore", "kill", "murder", "weapon"):
        p = p.replace(b, "clothed").replace(b.capitalize(), "Clothed")
    return p


def cf_generate_image(cf_acc: str, cf_tok: str, prompt: str, style_suf: str, steps: int = 3) -> Image.Image:
    url = f"https://api.cloudflare.com/client/v4/accounts/{cf_acc}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    headers = {"Authorization": f"Bearer {cf_tok}", "Content-Type": "application/json"}
    clean_p = sanitize_prompt(prompt.strip())
    r = requests.post(url, headers=headers, json={"prompt": f"{clean_p}, {style_suf}"[:1900], "steps": steps}, timeout=90)
    if r.status_code != 200:
        r2 = requests.post(url, headers=headers, json={"prompt": f"Peaceful illustration with modest robes, {clean_p}, {style_suf}"[:1900], "steps": steps}, timeout=90)
        if r2.status_code != 200:
            raise RuntimeError(f"Cloudflare {r2.status_code}: {r2.text[:220]}")
        r = r2
    b64 = r.json().get("result", {}).get("image")
    if not b64:
        raise RuntimeError("Cloudflare no devolvió imagen.")
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGBA")


# =============================================================================
# AUDIO TTS + SFX
# =============================================================================
async def _tts_async(text: str, voice: str, rate: str, mp3_p: str) -> List[Tuple[float, float, str]]:
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words = []
    with open(mp3_p, "wb") as f:
        async for ch in comm.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                st_t = ch["offset"] / 10_000_000.0
                words.append((st_t, st_t + ch["duration"] / 10_000_000.0, ch["text"]))
    return words


def run_tts(text: str, voice: str, rate: str, mp3_p: str) -> List[Tuple[float, float, str]]:
    try:
        return asyncio.run(_tts_async(text, voice, rate, mp3_p))
    except RuntimeError:
        loop = asyncio.new_event_loop(); asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(_tts_async(text, voice, rate, mp3_p))
        finally:
            loop.close()


def to_wav(ffmpeg_exe: str, inp: str, wavp: str) -> float:
    subprocess.run([ffmpeg_exe, "-y", "-i", inp, "-ar", "44100", "-ac", "1", wavp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    with wave.open(wavp, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def sfx_pop(sr: int = 44100) -> np.ndarray:
    t = np.linspace(0, 0.09, int(sr * 0.09), endpoint=False)
    return np.sin(2 * np.pi * np.cumsum(np.linspace(480, 960, len(t))) / sr) * np.exp(-t * 36.0) * 0.28


def sfx_tick(sr: int = 44100) -> np.ndarray:
    t = np.linspace(0, 0.045, int(sr * 0.045), endpoint=False)
    return (np.sin(2 * np.pi * 1250 * t) * 0.6 + np.sin(2 * np.pi * 2400 * t) * 0.4) * np.exp(-t * 80.0) * 0.22


# =============================================================================
# MOTOR VISUAL DINÁMICO (LIP-SYNC + PARPADEO + REBOTE + GLOW + SUBTÍTULOS)
# =============================================================================
def build_default_bg(w: int, h: int) -> Image.Image:
    sf = w / float(BASE_W)
    y, x = np.linspace(0, 1, h)[:, None], np.linspace(0, 1, w)[None, :]
    r = (16 + 40 * np.exp(-((x - 0.5) ** 2 + (y - 0.50) ** 2) * 3.8)).clip(0, 255)
    g = (14 + 26 * np.exp(-((x - 0.5) ** 2 + (y - 0.50) ** 2) * 4.2)).clip(0, 255)
    b = (26 + 46 * np.exp(-((x - 0.65) ** 2 + (y - 0.45) ** 2) * 3.0)).clip(0, 255)
    bg = Image.fromarray(np.stack([r, g, b], axis=-1).astype(np.uint8), mode="RGB").convert("RGBA")
    desk = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dd = ImageDraw.Draw(desk)
    dd.rectangle([0, int(1445 * sf), w, int(1465 * sf)], fill=(125, 80, 48, 255))
    dd.rectangle([0, int(1465 * sf), w, h], fill=(82, 48, 26, 255))
    for mx in (185, 815):
        x0 = int(mx * sf)
        dd.rounded_rectangle([x0 + int(52 * sf), int(1406 * sf), x0 + int(78 * sf), int(1442 * sf)], radius=max(2, int(10 * sf)), outline=(215, 215, 215, 255), width=max(2, int(7 * sf)))
        dd.rounded_rectangle([x0, int(1388 * sf), x0 + int(62 * sf), int(1456 * sf)], radius=max(2, int(12 * sf)), fill=(225, 225, 225, 255))
    return Image.alpha_composite(bg, desk)


def draw_char(draw: ImageDraw.ImageDraw, cx: int, desk_y: int, sf: float, cid: str, expr: str, scale_mul: float, mouth: int, blink: bool) -> None:
    cfg = CHARACTERS.get(cid, CHARACTERS["mujer_morena"])
    sc = cfg.get("sc", 1.0) * scale_mul * sf
    skin, shad, hair = cfg["skin"] + (255,), cfg["shadow"] + (255,), cfg["hair"] + (255,)
    shirt, shirt2, hs = cfg["shirt"] + (255,), cfg["shirt2"] + (255,), cfg["hs"]
    cy = int(desk_y - (260 if cfg.get("sc", 1.0) < 0.85 else 315) * sc)

    if hs in ("long", "bangs"):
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

    draw.pieslice([cx - int(205 * sc), cy + int(50 * sc), cx + int(205 * sc), cy + int(510 * sc)], 180, 360, fill=shirt)
    draw.arc([cx - int(78 * sc), cy + int(70 * sc), cx + int(78 * sc), cy + int(160 * sc)], 0, 180, fill=shirt2, width=max(2, int(6 * sc)))
    draw.rounded_rectangle([cx - int(30 * sc), cy - int(10 * sc), cx + int(30 * sc), cy + int(95 * sc)], radius=int(16 * sc), fill=shad)

    if cfg.get("robot"):
        draw.line([cx, cy - int(200 * sc), cx, cy - int(250 * sc)], fill=shad, width=max(2, int(8 * sc)))
        draw.ellipse([cx - int(16 * sc), cy - int(268 * sc), cx + int(16 * sc), cy - int(236 * sc)], fill=hair)
        draw.rounded_rectangle([cx - int(105 * sc), cy - int(205 * sc), cx + int(105 * sc), cy + int(5 * sc)], radius=int(42 * sc), fill=skin, outline=shad, width=max(2, int(6 * sc)))
        draw.rounded_rectangle([cx - int(80 * sc), cy - int(165 * sc), cx + int(80 * sc), cy - int(35 * sc)], radius=int(24 * sc), fill=(22, 32, 46, 255))
        ec = (255, 90, 100, 255) if expr == "enojado" else ((110, 255, 165, 255) if expr == "feliz" else (80, 225, 255, 255))
        for ex in (cx - int(36 * sc), cx + int(36 * sc)):
            if blink:
                draw.line([ex - int(14 * sc), cy - int(120 * sc), ex + int(14 * sc), cy - int(120 * sc)], fill=ec, width=max(2, int(5 * sc)))
            else:
                draw.ellipse([ex - int(14 * sc), cy - int(135 * sc), ex + int(14 * sc), cy - int(105 * sc)], fill=ec)
        if mouth == 2:
            draw.rounded_rectangle([cx - int(26 * sc), cy - int(78 * sc), cx + int(26 * sc), cy - int(48 * sc)], radius=int(10 * sc), fill=ec)
        elif mouth == 1:
            draw.rounded_rectangle([cx - int(24 * sc), cy - int(72 * sc), cx + int(24 * sc), cy - int(56 * sc)], radius=int(6 * sc), fill=ec)
        else:
            draw.line([cx - int(26 * sc), cy - int(64 * sc), cx + int(26 * sc), cy - int(64 * sc)], fill=ec, width=max(2, int(6 * sc)))
        return

    draw.ellipse([cx - int(106 * sc), cy - int(115 * sc), cx - int(70 * sc), cy - int(60 * sc)], fill=shad)
    draw.ellipse([cx + int(70 * sc), cy - int(115 * sc), cx + int(106 * sc), cy - int(60 * sc)], fill=shad)
    draw.ellipse([cx - int(92 * sc), cy - int(205 * sc), cx + int(92 * sc), cy + int(5 * sc)], fill=skin)
    if cfg.get("beard") == "full":
        draw.pieslice([cx - int(88 * sc), cy - int(90 * sc), cx + int(88 * sc), cy + int(6 * sc)], 0, 180, fill=hair)
    if hs in ("long", "short", "bob", "bun"):
        draw.pieslice([cx - int(95 * sc), cy - int(212 * sc), cx + int(95 * sc), cy - int(75 * sc)], 180, 360, fill=hair)
    elif hs == "bangs":
        draw.pieslice([cx - int(95 * sc), cy - int(212 * sc), cx + int(95 * sc), cy - int(85 * sc)], 180, 360, fill=hair)
        draw.rectangle([cx - int(78 * sc), cy - int(152 * sc), cx + int(78 * sc), cy - int(128 * sc)], fill=hair)
    elif hs == "spiky":
        draw.pieslice([cx - int(94 * sc), cy - int(214 * sc), cx + int(94 * sc), cy - int(95 * sc)], 180, 360, fill=hair)
    elif hs == "bald":
        draw.ellipse([cx - int(102 * sc), cy - int(155 * sc), cx - int(68 * sc), cy - int(95 * sc)], fill=hair)
        draw.ellipse([cx + int(68 * sc), cy - int(155 * sc), cx + int(102 * sc), cy - int(95 * sc)], fill=hair)
    elif hs == "curl":
        draw.arc([cx - int(22 * sc), cy - int(232 * sc), cx + int(22 * sc), cy - int(188 * sc)], 0, 300, fill=hair, width=max(2, int(8 * sc)))
    elif hs == "cap":
        draw.pieslice([cx - int(96 * sc), cy - int(218 * sc), cx + int(96 * sc), cy - int(95 * sc)], 180, 360, fill=(32, 36, 46, 255))
        draw.rounded_rectangle([cx - int(40 * sc), cy - int(162 * sc), cx + int(125 * sc), cy - int(136 * sc)], radius=int(10 * sc), fill=(22, 26, 34, 255))

    for ex in (cx - int(36 * sc), cx + int(36 * sc)):
        if blink:
            draw.arc([ex - int(12 * sc), cy - int(112 * sc), ex + int(12 * sc), cy - int(98 * sc)], 10, 170, fill=(26, 24, 26, 255), width=max(2, int(5 * sc)))
        else:
            draw.ellipse([ex - int(11 * sc), cy - int(122 * sc), ex + int(11 * sc), cy - int(96 * sc)], fill=(26, 24, 26, 255))
            draw.ellipse([ex - int(6 * sc), cy - int(118 * sc), ex, cy - int(112 * sc)], fill=(255, 255, 255, 230))
    if cfg.get("glasses"):
        for ex in (cx - int(38 * sc), cx + int(38 * sc)):
            draw.ellipse([ex - int(28 * sc), cy - int(134 * sc), ex + int(28 * sc), cy - int(82 * sc)], outline=(38, 40, 48, 245), width=max(2, int(5 * sc)))
        draw.line([cx - int(10 * sc), cy - int(110 * sc), cx + int(10 * sc), cy - int(110 * sc)], fill=(38, 40, 48, 245), width=max(2, int(5 * sc)))
    if expr == "enojado":
        draw.line([cx - int(56 * sc), cy - int(146 * sc), cx - int(18 * sc), cy - int(128 * sc)], fill=hair, width=max(2, int(7 * sc)))
        draw.line([cx + int(56 * sc), cy - int(146 * sc), cx + int(18 * sc), cy - int(128 * sc)], fill=hair, width=max(2, int(7 * sc)))
    else:
        draw.arc([cx - int(55 * sc), cy - int(146 * sc), cx - int(17 * sc), cy - int(128 * sc)], 190, 350, fill=hair, width=max(2, int(6 * sc)))
        draw.arc([cx + int(17 * sc), cy - int(146 * sc), cx + int(55 * sc), cy - int(128 * sc)], 190, 350, fill=hair, width=max(2, int(6 * sc)))

    if cfg.get("beard") == "mustache":
        draw.arc([cx - int(32 * sc), cy - int(54 * sc), cx + int(32 * sc), cy - int(28 * sc)], 185, 355, fill=hair, width=max(3, int(10 * sc)))
    if cfg.get("pacifier") and mouth == 0 and expr == "neutro":
        draw.ellipse([cx - int(18 * sc), cy - int(48 * sc), cx + int(18 * sc), cy - int(14 * sc)], fill=(120, 210, 245, 255))
        return

    mc = (88, 32, 36, 255)
    if mouth == 2:
        draw.ellipse([cx - int(20 * sc), cy - int(50 * sc), cx + int(20 * sc), cy - int(14 * sc)], fill=mc)
        draw.ellipse([cx - int(11 * sc), cy - int(32 * sc), cx + int(11 * sc), cy - int(18 * sc)], fill=(215, 105, 115, 255))
    elif mouth == 1:
        draw.ellipse([cx - int(15 * sc), cy - int(44 * sc), cx + int(15 * sc), cy - int(22 * sc)], fill=mc)
    elif expr == "sorprendido":
        draw.ellipse([cx - int(14 * sc), cy - int(46 * sc), cx + int(14 * sc), cy - int(18 * sc)], fill=mc)
    elif expr in ("enojado", "triste"):
        draw.arc([cx - int(26 * sc), cy - int(38 * sc), cx + int(26 * sc), cy - int(12 * sc)], 195, 345, fill=mc, width=max(2, int(6 * sc)))
    elif expr == "feliz":
        draw.arc([cx - int(28 * sc), cy - int(52 * sc), cx + int(28 * sc), cy - int(18 * sc)], 15, 165, fill=mc, width=max(2, int(6 * sc)))
    else:
        draw.arc([cx - int(22 * sc), cy - int(42 * sc), cx + int(22 * sc), cy - int(22 * sc)], 15, 165, fill=(135, 80, 75, 255), width=max(2, int(5 * sc)))


def prepare_ai_bg(img: Image.Image, w: int, h: int, framing: str, dark_for_chars: bool = False) -> Tuple[Image.Image, Image.Image]:
    sf = w / float(BASE_W)
    if framing == "Pantalla completa" or dark_for_chars:
        ts = int(max(w, h) * 1.14)
        return Image.new("RGBA", (w, h), (12, 12, 20, 255)), img.resize((ts, ts), Image.Resampling.LANCZOS)
    bg_b = img.resize((w // 4, h // 4), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(14)).resize((w, h), Image.Resampling.BILINEAR)
    bg = Image.alpha_composite(bg_b, Image.new("RGBA", (w, h), (10, 10, 18, 175)))
    cs = int(960 * sf)
    return bg, img.resize((int(cs * 1.12), int(cs * 1.12)), Image.Resampling.LANCZOS)


def composite_ai(bg: Image.Image, fg: Image.Image, w: int, h: int, framing: str, motion: str, prog: float, dark_for_chars: bool = False) -> Image.Image:
    sf = w / float(BASE_W)
    frame = bg.copy()
    fw, fh = fg.size
    if motion == "zoom_in": z, dx, dy = 1.0 + 0.08 * prog, 0.5, 0.5
    elif motion == "zoom_out": z, dx, dy = 1.08 - 0.08 * prog, 0.5, 0.5
    elif motion == "pan_izq": z, dx, dy = 1.05, 0.65 - 0.30 * prog, 0.5
    else: z, dx, dy = 1.05, 0.35 + 0.30 * prog, 0.5

    if framing == "Pantalla completa" or dark_for_chars:
        vw, vh = int(w / z), int(h / z)
        cx, cy = int((fw - vw) * dx), int((fh - vh) * dy)
        crop = fg.crop((max(0, cx), max(0, cy), min(fw, cx + vw), min(fh, cy + vh))).resize((w, h), Image.Resampling.BILINEAR)
        frame = Image.alpha_composite(frame, crop)
        if dark_for_chars:
            frame = Image.alpha_composite(frame, Image.new("RGBA", (w, h), (10, 10, 18, 110)))
            dd = ImageDraw.Draw(frame)
            dd.rectangle([0, int(1445 * sf), w, int(1465 * sf)], fill=(125, 80, 48, 255))
            dd.rectangle([0, int(1465 * sf), w, h], fill=(82, 48, 26, 255))
        grad = Image.new("RGBA", (w, int(500 * sf)), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        for yy in range(grad.height):
            gd.line([0, yy, w, yy], fill=(10, 10, 18, int(195 * (1.0 - yy / max(1, grad.height)))))
        frame.alpha_composite(grad, (0, 0))
    else:
        cs = int(930 * sf)
        vw, vh = int(cs / z), int(cs / z)
        cx, cy = int((fw - vw) * dx), int((fh - vh) * dy)
        crop = fg.crop((max(0, cx), max(0, cy), min(fw, cx + vw), min(fh, cy + vh))).resize((cs, cs), Image.Resampling.BILINEAR)
        mask = Image.new("L", (cs, cs), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, cs, cs], radius=int(42 * sf), fill=255)
        card = Image.new("RGBA", (cs, cs), (0, 0, 0, 0)); card.paste(crop, (0, 0), mask)
        px, py = (w - cs) // 2, int(510 * sf)
        frame.alpha_composite(card, (px, py))
        ImageDraw.Draw(frame).rounded_rectangle([px, py, px + cs, py + cs], radius=int(42 * sf), outline=(255, 255, 255, 70), width=max(2, int(4 * sf)))
    return frame


def draw_effect(canvas: Image.Image, w: int, h: int, efecto: str, prog: float, t_g: float, badge: str, numero: int, fb, fn, fs) -> None:
    sf = w / float(BASE_W)
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w // 2, h // 2), (0, 0, 0, 0))
    d, gd, hs = ImageDraw.Draw(ov), ImageDraw.Draw(glow), sf * 0.5

    for pi in range(9):
        px = int(((130 + pi * 105 + 22 * math.sin(t_g * 0.8 + pi)) % BASE_W) * sf)
        py = int((500 + ((pi * 92 - t_g * 26) % 900)) * sf)
        pr = max(2, int((3 + (pi % 3) * 2) * sf))
        d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(255, 240, 210, 55))

    if efecto == "burbuja":
        bx, by, r = int((540 + 48 * math.sin(prog * math.pi * 2)) * sf), int((820 - 25 * math.cos(prog * math.pi * 2)) * sf), int(110 * sf)
        gd.ellipse([bx // 2 - r // 2, by // 2 - r // 2, bx // 2 + r // 2, by // 2 + r // 2], outline=(190, 225, 255, 190), width=max(2, int(14 * hs)))
        d.ellipse([bx - r, by - r, bx + r, by + r], fill=(180, 225, 255, 38), outline=(235, 205, 255, 195), width=max(2, int(5 * sf)))
    elif efecto == "ondas":
        p1 = [(int((300 + k * 9) * sf), int((1040 + 18 * math.sin(k * 0.45 + prog * 9)) * sf)) for k in range(34)]
        p2 = [(int((580 + k * 9) * sf), int((1090 + 16 * math.cos(k * 0.45 + prog * 9)) * sf)) for k in range(32)]
        gd.line([(x // 2, y // 2) for x, y in p1], fill=(120, 240, 255, 210), width=max(2, int(16 * hs)))
        gd.line([(x // 2, y // 2) for x, y in p2], fill=(255, 100, 175, 210), width=max(2, int(16 * hs)))
        d.line(p1, fill=(200, 250, 255, 245), width=max(2, int(7 * sf)))
        d.line(p2, fill=(255, 155, 195, 245), width=max(2, int(7 * sf)))
    elif efecto == "rayos":
        cx, cy = int(540 * sf), int(1000 * sf)
        for i in range(24):
            ang = i * (2 * math.pi / 24) + prog * 0.7
            r1, r2 = (160 + (i % 3) * 40) * sf, (520 + (i % 2) * 140) * sf
            d.line([cx + math.cos(ang) * r1, cy + math.sin(ang) * r1, cx + math.cos(ang) * r2, cy + math.sin(ang) * r2], fill=(255, 235, 160, 155), width=max(2, int(5 * sf)))
    elif efecto == "corazon":
        cx, cy = int(540 * sf), int(1240 * sf)
        sc = (1.0 + 0.09 * math.sin(prog * math.pi * 6)) * sf
        r = int(56 * sc)
        gd.ellipse([(cx - r - int(30 * sc)) // 2, (cy - r) // 2, (cx + r + int(30 * sc)) // 2, (cy + int(110 * sc)) // 2], fill=(255, 50, 95, 160))
        d.ellipse([cx - r - int(32 * sc), cy - r, cx + int(8 * sc), cy + int(22 * sc)], fill=(245, 45, 85, 245))
        d.ellipse([cx - int(8 * sc), cy - r, cx + r + int(32 * sc), cy + int(22 * sc)], fill=(245, 45, 85, 245))
        d.polygon([(cx - r - int(28 * sc), cy - int(6 * sc)), (cx + r + int(28 * sc), cy - int(6 * sc)), (cx, cy + int(115 * sc))], fill=(245, 45, 85, 245))
    elif efecto == "contador":
        cx, cy, r = int(540 * sf), int(860 * sf), int(150 * sf)
        ed = -90 + int(360 * (1.0 - prog))
        gd.arc([cx // 2 - r // 2 - 6, cy // 2 - r // 2 - 6, cx // 2 + r // 2 + 6, cy // 2 + r // 2 + 6], -90, ed, fill=(255, 105, 130, 220), width=max(3, int(20 * hs)))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(38, 34, 54, 175), outline=(120, 215, 240, 220), width=max(2, int(9 * sf)))
        d.arc([cx - r - int(12 * sf), cy - r - int(12 * sf), cx + r + int(12 * sf), cy + r + int(12 * sf)], -90, ed, fill=(255, 110, 130, 250), width=max(3, int(13 * sf)))
        txt = str(max(1, int(math.ceil(numero * (1.0 - prog * 0.99)))))
        bb = d.textbbox((0, 0), txt, font=fn)
        d.text((cx - (bb[2] - bb[0]) // 2, cy - (bb[3] - bb[1]) // 2 - int(12 * sf)), txt, font=fn, fill=(255, 255, 255, 255))
    elif efecto == "idea":
        cx, cy, r = int(540 * sf), int((760 - 15 * math.sin(prog * math.pi * 2)) * sf), int(72 * sf)
        gd.ellipse([cx // 2 - r, cy // 2 - r, cx // 2 + r, cy // 2 + r], fill=(255, 220, 90, 175))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 224, 95, 245), outline=(255, 248, 200, 255), width=max(2, int(5 * sf)))
    elif efecto == "duda":
        for idx, (ox, oy, col) in enumerate([(-130, 740, (140, 225, 255, 245)), (0, 690, (255, 215, 120, 250)), (135, 755, (205, 170, 255, 240))]):
            px, py = int((540 + ox) * sf), int((oy - 22 * math.sin(prog * math.pi * 2 + idx)) * sf)
            gd.text((px // 2 - int(22 * hs), py // 2 - int(45 * hs)), "?", font=fs, fill=col)
            d.text((px - int(22 * sf), py - int(45 * sf)), "?", font=fs, fill=col)
    elif efecto == "alerta":
        cx, cy, r = int(540 * sf), int(810 * sf), int((105 + 10 * math.sin(prog * math.pi * 6)) * sf)
        pts = [(cx, cy - r), (cx - r, cy + int(r * 0.82)), (cx + r, cy + int(r * 0.82))]
        gd.polygon([(x // 2, y // 2) for x, y in pts], fill=(255, 65, 80, 175))
        d.polygon(pts, fill=(45, 18, 26, 220), outline=(255, 85, 95, 250), width=max(3, int(8 * sf)))
        bb = d.textbbox((0, 0), "!", font=fn)
        d.text((cx - (bb[2] - bb[0]) // 2, cy - int(48 * sf)), "!", font=fn, fill=(255, 120, 125, 255))
    elif efecto == "estrellas":
        for i in range(9):
            ang = i * (2 * math.pi / 9) + prog * 0.8
            dist = (150 + (i % 3) * 70 + 35 * prog) * sf
            sx, sy, sr = int(540 * sf + math.cos(ang) * dist), int(850 * sf + math.sin(ang) * dist * 0.75), int((14 + (i % 3) * 6) * sf)
            col = (255, 225, 105, 245) if i % 2 == 0 else (130, 235, 255, 245)
            pts = [(sx, sy - sr), (sx + sr // 3, sy - sr // 3), (sx + sr, sy), (sx + sr // 3, sy + sr // 3), (sx, sy + sr), (sx - sr // 3, sy + sr // 3), (sx - sr, sy), (sx - sr // 3, sy - sr // 3)]
            gd.polygon([(x // 2, y // 2) for x, y in pts], fill=col)
            d.polygon(pts, fill=col)

    if badge.strip():
        pop = min(1.0, prog / 0.14) if prog < 0.14 else 1.0
        txt_b = badge.strip()
        bb = d.textbbox((0, 0), txt_b, font=fb)
        bw, bh = int(((bb[2] - bb[0]) + int(72 * sf)) * (0.85 + 0.15 * pop)), (bb[3] - bb[1]) + int(38 * sf)
        bx, by = w // 2 - bw // 2, int((1490 - 15 * (1.0 - pop)) * sf)
        is_ok, is_gold = txt_b.startswith("✓"), txt_b.startswith("★")
        bcol = (95, 235, 165, 240) if is_ok else ((255, 215, 100, 240) if is_gold else (255, 115, 125, 240))
        tcol = (145, 250, 195, 255) if is_ok else ((255, 230, 140, 255) if is_gold else (255, 155, 160, 255))
        gd.rounded_rectangle([bx // 2, by // 2, (bx + bw) // 2, (by + bh) // 2], radius=max(4, bh // 4), outline=bcol, width=max(2, int(8 * hs)))
        d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh // 2, fill=(20, 16, 28, 230), outline=bcol, width=max(2, int(4 * sf)))
        d.text((w // 2 - (bb[2] - bb[0]) // 2, by + int(15 * sf)), txt_b, font=fb, fill=tcol)

    glow = glow.filter(ImageFilter.GaussianBlur(max(2, int(10 * sf)))).resize((w, h), Image.Resampling.BILINEAR)
    canvas.alpha_composite(glow)
    canvas.alpha_composite(ov)


def draw_subtitles(canvas: Image.Image, w: int, h: int, chunks: List[List[Tuple[float, float, str]]], t_g: float, fr, fb) -> None:
    sf = w / float(BASE_W)
    ch = next((c for c in chunks if c[0][0] - 0.08 <= t_g <= c[-1][1] + 0.18), None)
    if ch is None:
        return
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    lines: List[List[Tuple[float, float, str, bool]]] = [[]]
    cw, sp, mw = 0, int(18 * sf), int(890 * sf)
    for ws, we, wt in ch:
        act = ws <= t_g <= we + 0.06
        ww = d.textbbox((0, 0), wt, font=(fb if act else fr))[2]
        if lines[-1] and cw + sp + ww > mw:
            lines.append([]); cw = 0
        lines[-1].append((ws, we, wt, act))
        cw += (sp if len(lines[-1]) > 1 else 0) + ww

    y = int(285 * sf)
    for ln in lines:
        widths = [d.textbbox((0, 0), wt, font=(fb if act else fr))[2] for _, _, wt, act in ln]
        x = (w - (sum(widths) + sp * max(0, len(ln) - 1))) // 2
        for idx, (_, _, wt, act) in enumerate(ln):
            f, off = (fb if act else fr), max(1, int(2 * sf))
            d.text((x + off, y + off), wt, font=f, fill=(0, 0, 0, 185))
            d.text((x, y - (int(5 * sf) if act else 0)), wt, font=f, fill=(255, 255, 255, 255) if act else (175, 180, 198, 225))
            x += widths[idx] + sp
        y += int(80 * sf)
    canvas.alpha_composite(ov)


def align_words(txt: str, wb: List[Tuple[float, float, str]], dur: float, off: float) -> List[Tuple[float, float, str]]:
    toks = txt.strip().split()
    if not toks:
        return []
    if len(wb) == len(toks):
        return [(off + s, off + e, t) for (s, e, _), t in zip(wb, toks)]
    if wb:
        return [(off + wb[min(len(wb) - 1, int(i * len(wb) / len(toks)))][0], off + max(wb[min(len(wb) - 1, int(i * len(wb) / len(toks)))][1], wb[min(len(wb) - 1, int(i * len(wb) / len(toks)))][0] + 0.12), t) for i, t in enumerate(toks)]
    step = dur / len(toks)
    return [(off + i * step, off + (i + 1) * step, t) for i, t in enumerate(toks)]


def normalize_scene(sc: Dict, valid_chars: List[str]) -> Dict:
    vm = sc.get("visual_mode", "personajes")
    if vm not in VISUAL_MODES: vm = "personajes"
    disp = sc.get("disposicion", "dos")
    if disp not in ("dos", "uno"): disp = "dos"
    p1, p2 = sc.get("personaje1", valid_chars[0]), sc.get("personaje2", valid_chars[min(1, len(valid_chars) - 1)])
    if p1 not in valid_chars: p1 = valid_chars[0]
    if p2 not in valid_chars: p2 = valid_chars[min(1, len(valid_chars) - 1)]
    e1, e2 = sc.get("expr1", "neutro"), sc.get("expr2", "neutro")
    if e1 not in EXPRESSIONS: e1 = "neutro"
    if e2 not in EXPRESSIONS: e2 = "neutro"
    ef = sc.get("efecto", "ninguno")
    if ef not in EFFECTS: ef = "ninguno"
    mv = sc.get("movimiento", "zoom_in")
    if mv not in MOTIONS: mv = "zoom_in"
    habla = sc.get("habla", "uno")
    if habla not in ("uno", "dos", "ambos"): habla = "uno"
    out = {"texto": str(sc.get("texto", "")), "visual_mode": vm, "prompt_imagen": str(sc.get("prompt_imagen", "Warm cozy room background, flat 2D vector style, no text")), "movimiento": mv, "efecto": ef, "badge": str(sc.get("badge", "")), "numero": max(1, min(10, int(sc.get("numero", 3)))), "disposicion": disp, "personaje1": p1, "expr1": e1, "personaje2": p2, "expr2": e2, "habla": habla}
    if "start_sec" in sc and "end_sec" in sc:
        out["start_sec"], out["end_sec"] = float(sc["start_sec"]), float(sc["end_sec"])
    return out


def render_chars_over_bg(bg_img: Image.Image, sc: Dict, w: int, h: int, prog: float, t_g: float, mouth: int, blink: bool, custom_pngs: Dict[str, Image.Image], char_cache: Dict, fb, fn, fs) -> Image.Image:
    sf = w / float(BASE_W)
    frame = bg_img.copy()
    hb = sc.get("habla", "uno")
    m1 = mouth if hb in ("uno", "ambos") else 0
    m2 = mouth if hb in ("dos", "ambos") else 0
    slide = min(1.0, prog / 0.14) if prog < 0.14 else 1.0
    slide_ease = 1.0 - (1.0 - slide) ** 3

    key = (sc["disposicion"], sc["personaje1"], sc["expr1"], m1, sc["personaje2"], sc["expr2"], m2, blink, hb)
    if key not in char_cache:
        cl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(cl)
        desk_y = int(1445 * sf)
        if sc["disposicion"] == "dos":
            for pid, ex, ml, cx, active_s in ((sc["personaje1"], sc["expr1"], m1, int(310 * sf), hb in ("uno", "ambos")), (sc["personaje2"], sc["expr2"], m2, int(770 * sf), hb in ("dos", "ambos"))):
                smul = 1.04 if active_s else 0.96
                if pid in custom_pngs:
                    im = custom_pngs[pid]
                    rat = min(int(410 * sf * smul) / im.width, int(540 * sf * smul) / im.height)
                    rs = im.resize((max(1, int(im.width * rat)), max(1, int(im.height * rat))), Image.Resampling.LANCZOS)
                    cl.alpha_composite(rs, (cx - rs.width // 2, desk_y - rs.height + int(12 * sf) - int(ml * 5 * sf)))
                else:
                    draw_char(d, cx, desk_y, sf, pid, ex, smul, ml, blink)
        else:
            pid = sc["personaje1"]
            if pid in custom_pngs:
                im = custom_pngs[pid]
                rat = min(int(560 * sf) / im.width, int(690 * sf) / im.height)
                rs = im.resize((max(1, int(im.width * rat)), max(1, int(im.height * rat))), Image.Resampling.LANCZOS)
                cl.alpha_composite(rs, (w // 2 - rs.width // 2, desk_y - rs.height + int(12 * sf) - int(m1 * 5 * sf)))
            else:
                draw_char(d, w // 2, desk_y, sf, pid, sc["expr1"], 1.14, m1, blink)
        char_cache[key] = cl

    cimg = char_cache[key]
    bob_y = int(math.sin(t_g * 5.0) * 4 * sf) if mouth > 0 else 0
    enter_y = int((1.0 - slide_ease) * 45 * sf)
    shake_x = int(math.sin(t_g * 45) * 8 * sf) if sc["efecto"] in ("alerta", "rayos") and prog < 0.25 else 0
    frame.alpha_composite(cimg, (shake_x, enter_y + bob_y))
    draw_effect(frame, w, h, sc["efecto"], prog, t_g, sc.get("badge", ""), int(sc.get("numero", 3)), fb, fn, fs)
    return frame


def generate_video(
    scenes: List[Dict], scene_audios: List[Optional[Tuple[str, bytes]]],
    full_audio: Optional[Tuple[str, bytes, List[dict]]],
    scene_imgs: List[Optional[Image.Image]], scene_vids: List[Optional[Tuple[str, bytes]]],
    custom_pngs: Dict[str, Image.Image], framing: str, voice_id: str, rate_str: str,
    w: int, h: int, fps: int, sfx_on: bool, music_bytes: Optional[bytes], music_ext: str,
    music_vol: float, out_path: str, progress_cb
) -> None:
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    sf = w / float(BASE_W)
    f_reg, f_bold = find_font(int(58 * sf), False), find_font(int(60 * sf), True)
    f_badge, f_num, f_sym = find_font(int(40 * sf), True), find_font(int(120 * sf), True), find_font(int(110 * sf), True)

    with tempfile.TemporaryDirectory() as tmp:
        nar_wav = os.path.join(tmp, "nar.wav")
        sr = 44100
        pop_a, tick_a = sfx_pop(sr), sfx_tick(sr)
        scene_meta, all_words = [], []

        if full_audio is not None:
            fn, fbytes, w_words = full_audio
            rp = os.path.join(tmp, f"full_{fn}")
            with open(rp, "wb") as f:
                f.write(fbytes)
            tdur = to_wav(ffmpeg_exe, rp, nar_wav)
            with wave.open(nar_wav, "rb") as wf:
                full_pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            for idx, sc in enumerate(scenes):
                scene_meta.append((float(sc.get("start_sec", idx * tdur / len(scenes))), float(sc.get("end_sec", (idx + 1) * tdur / len(scenes))), sc, scene_imgs[idx], scene_vids[idx]))
            for wd in w_words:
                all_words.append((float(wd["start"]), float(wd["end"]), str(wd["word"]).strip()))
            if not all_words:
                for ss, es, sc, _, _ in scene_meta:
                    all_words.extend(align_words(sc["texto"], [], es - ss, ss))
            cur_t = tdur
        else:
            pad_len = int(0.18 * sr)
            cur_t, pcm_parts = 0.0, []
            for i, sc in enumerate(scenes):
                progress_cb(0.05 + 0.22 * (i / max(1, len(scenes))), f"Audio escena {i + 1}/{len(scenes)}...")
                wp = os.path.join(tmp, f"s_{i}.wav")
                if scene_audios[i] is not None:
                    an, ab = scene_audios[i]
                    rp = os.path.join(tmp, f"ext_{i}_{an}")
                    with open(rp, "wb") as ef:
                        ef.write(ab)
                    dur, wb = to_wav(ffmpeg_exe, rp, wp), []
                else:
                    mp = os.path.join(tmp, f"tts_{i}.mp3")
                    wb = run_tts(sc["texto"], voice_id, rate_str, mp)
                    dur = to_wav(ffmpeg_exe, mp, wp)
                with wave.open(wp, "rb") as wf:
                    arr = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
                arr_p = np.concatenate([arr, np.zeros(pad_len, dtype=np.float32)])
                if sfx_on:
                    if sc.get("badge", "").strip() and len(arr_p) > len(pop_a) + 2200:
                        arr_p[2200 : 2200 + len(pop_a)] += pop_a
                    if sc.get("efecto") == "contador":
                        nc = max(1, int(sc.get("numero", 3)))
                        for k in range(nc):
                            pos = int(k * (dur / nc) * sr)
                            if pos + len(tick_a) < len(arr_p):
                                arr_p[pos : pos + len(tick_a)] += tick_a
                pcm_parts.append(arr_p)
                sd = len(arr_p) / float(sr)
                all_words.extend(align_words(sc["texto"], wb, dur, cur_t))
                scene_meta.append((cur_t, cur_t + sd, sc, scene_imgs[i], scene_vids[i]))
                cur_t += sd
            full_pcm = np.concatenate(pcm_parts)
            with wave.open(nar_wav, "wb") as ow:
                ow.setnchannels(1); ow.setsampwidth(2); ow.setframerate(sr)
                ow.writeframes(np.clip(full_pcm * 32767.0, -32768, 32767).astype(np.int16).tobytes())

        sub_chunks = [all_words[i : i + 4] for i in range(0, len(all_words), 4)]
        bg_vec = build_default_bg(w, h)
        char_cache, ai_prep, clip_paths = {}, {}, {}

        for idx, (_, _, sc, im, vid) in enumerate(scene_meta):
            if im is not None and sc["visual_mode"] in ("ia_flux", "hibrido", "archivo_propio"):
                ai_prep[idx] = prepare_ai_bg(im, w, h, framing, dark_for_chars=(sc["visual_mode"] == "hibrido"))
            elif vid is not None and sc["visual_mode"] == "archivo_propio":
                vn, vb = vid
                vp = os.path.join(tmp, f"clip_{idx}_{vn}")
                with open(vp, "wb") as vf:
                    vf.write(vb)
                clip_paths[idx] = vp

        music_p = None
        if music_bytes:
            music_p = os.path.join(tmp, f"bg.{music_ext}")
            with open(music_p, "wb") as mf:
                mf.write(music_bytes)

        cmd = [ffmpeg_exe, "-y", "-f", "rawvideo", "-vcodec", "rawvideo", "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(fps), "-i", "-", "-i", nar_wav]
        if music_p:
            cmd += ["-stream_loop", "-1", "-i", music_p, "-filter_complex", f"[1:a]volume=1.0[v];[2:a]volume={music_vol:.2f}[m];[v][m]amix=inputs=2:duration=first:dropout_transition=2[aout]", "-map", "0:v:0", "-map", "[aout]"]
        else:
            cmd += ["-map", "0:v:0", "-map", "1:a:0"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "19", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out_path]

        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        total_f = max(1, int(math.ceil(cur_t * fps)))
        prev_f, last_idx, xf, vdec, last_cf = None, -1, 0, None, None

        try:
            for fi in range(total_f):
                tg = fi / float(fps)
                if fi % 12 == 0:
                    progress_cb(0.30 + 0.68 * (fi / total_f), f"Renderizando ({int(100 * fi / total_f)}%)...")
                si = next((im_i for im_i, (s0, s1, _, _, _) in enumerate(scene_meta) if s0 <= tg < s1), len(scene_meta) - 1)
                ss, es, sc, _, _ = scene_meta[si]
                if si != last_idx:
                    if vdec is not None:
                        vdec.terminate(); vdec.wait(); vdec = None
                    last_cf = None
                    if si in clip_paths:
                        vdec = subprocess.Popen([ffmpeg_exe, "-stream_loop", "-1", "-i", clip_paths[si], "-t", f"{max(0.2, es - ss):.3f}", "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                    if last_idx != -1:
                        xf = 6
                    last_idx = si

                prog = min(1.0, max(0.0, (tg - ss) / max(0.01, es - ss)))
                a0, a1 = int(tg * sr), min(len(full_pcm), int((tg + 1.0 / fps) * sr))
                rms = float(np.sqrt(np.mean(full_pcm[a0:a1] ** 2))) if a1 > a0 else 0.0
                mouth = 2 if rms >= 0.06 else (1 if rms >= 0.018 else 0)
                blink = (fi % 90) in (0, 1, 2)

                if vdec is not None and vdec.stdout is not None:
                    raw_f = vdec.stdout.read(w * h * 3)
                    frame = Image.frombytes("RGB", (w, h), raw_f).convert("RGBA") if len(raw_f) == w * h * 3 else (last_cf.copy() if last_cf else bg_vec.copy())
                    last_cf = frame
                    draw_effect(frame, w, h, sc["efecto"], prog, tg, sc.get("badge", ""), int(sc.get("numero", 3)), f_badge, f_num, f_sym)
                elif si in ai_prep and sc["visual_mode"] == "hibrido":
                    bg_a, fg_a = ai_prep[si]
                    bg_dyn = composite_ai(bg_a, fg_a, w, h, framing, sc["movimiento"], prog, dark_for_chars=True)
                    frame = render_chars_over_bg(bg_dyn, sc, w, h, prog, tg, mouth, blink, custom_pngs, char_cache, f_badge, f_num, f_sym)
                elif si in ai_prep:
                    bg_a, fg_a = ai_prep[si]
                    frame = composite_ai(bg_a, fg_a, w, h, framing, sc["movimiento"], prog, dark_for_chars=False)
                    draw_effect(frame, w, h, sc["efecto"], prog, tg, sc.get("badge", ""), int(sc.get("numero", 3)), f_badge, f_num, f_sym)
                else:
                    frame = render_chars_over_bg(bg_vec, sc, w, h, prog, tg, mouth, blink, custom_pngs, char_cache, f_badge, f_num, f_sym)

                if xf > 0 and prev_f is not None:
                    frame = Image.blend(prev_f, frame, 1.0 - (xf / 6.0))
                    xf -= 1
                prev_f = frame.copy()
                draw_subtitles(frame, w, h, sub_chunks, tg, f_reg, f_bold)
                proc.stdin.write(frame.convert("RGB").tobytes())
        finally:
            if vdec is not None:
                vdec.terminate(); vdec.wait()
            if proc.stdin:
                proc.stdin.close()
            proc.wait()

    progress_cb(1.0, "¡Video listo!")


# =============================================================================
# INTERFAZ STREAMLIT
# =============================================================================
st.set_page_config(page_title="Estudio Reels 2D con IA", layout="wide")
st.title("Estudio de Reels 2D con Prompts e IA (100% Gratis)")
st.caption("Personajes con Lip-Sync y parpadeo · Fondos e ilustraciones IA · Audio largo Whisper · Subtítulos karaoke.")

if "scenes" not in st.session_state: st.session_state.scenes = [dict(s) for s in DEFAULT_SCENES]
if "scene_ver" not in st.session_state: st.session_state.scene_ver = 0
if "expand_all" not in st.session_state: st.session_state.expand_all = False
if "ai_images" not in st.session_state: st.session_state.ai_images = {}
if "full_audio_data" not in st.session_state: st.session_state.full_audio_data = None

with st.sidebar:
    st.header("Claves API Gratis")
    with st.expander("Configurar Groq + Cloudflare", expanded=not bool(get_secret("GROQ_API_KEY"))):
        groq_key = st.text_input("Groq API Key (gsk_...)", value=get_secret("GROQ_API_KEY"), type="password")
        cf_acc = st.text_input("Cloudflare Account ID", value=get_secret("CF_ACCOUNT_ID"))
        cf_tok = st.text_input("Cloudflare API Token", value=get_secret("CF_API_TOKEN"), type="password")

    st.divider()
    st.header("Video y Estilo")
    art_style_name = st.selectbox("Estilo visual IA", list(ART_STYLES.keys()), index=0)
    framing = st.selectbox("Encuadre ilustraciones IA", ["Tarjeta flotante 2D", "Pantalla completa"], index=0)
    flux_steps = st.selectbox("Pasos FLUX (3 = ~74 imgs/día, 4 = máx detalle)", [3, 4], index=0)
    res_opt = st.selectbox("Calidad", ["720×1280 (Rápido)", "1080×1920 (Full HD)"], index=0)
    out_w, out_h = (720, 1280) if res_opt.startswith("720") else (1080, 1920)
    fps = st.selectbox("FPS", [24, 30], index=0)
    voice_label = st.selectbox("Voz automática", list(VOICES.keys()), index=0)
    rate_val = st.slider("Velocidad voz (%)", -15, 30, 8)
    sfx_on = st.checkbox("Efectos de sonido (pop / tick)", value=True)
    music_file = st.file_uploader("Música de fondo opcional", type=["mp3", "wav", "m4a", "ogg"])
    music_vol = st.slider("Volumen música", 0.04, 0.35, 0.12)

    st.divider()
    st.subheader("Personajes PNG propios")
    up_pngs = st.file_uploader("Sube PNGs sin fondo", type=["png"], accept_multiple_files=True)
    custom_pngs = {f"PNG:{u.name}": Image.open(u).convert("RGBA") for u in up_pngs} if up_pngs else {}

    st.divider()
    st.subheader("Guion JSON")
    json_in = st.text_area("Pega un JSON aquí", height=85)
    cj1, cj2 = st.columns(2)
    with cj1:
        if st.button("Cargar JSON", use_container_width=True) and json_in.strip():
            try:
                ld = json.loads(json_in)
                if isinstance(ld, dict) and "scenes" in ld: ld = ld["scenes"]
                if isinstance(ld, list) and ld:
                    vids = list(CHARACTERS.keys()) + list(custom_pngs.keys())
                    st.session_state.scenes = [normalize_scene(x, vids) for x in ld]
                    st.session_state.full_audio_data = None
                    st.session_state.scene_ver += 1
                    st.rerun()
            except Exception as e:
                st.error(f"JSON inválido: {e}")
    with cj2:
        st.download_button("Exportar JSON", json.dumps(st.session_state.scenes, ensure_ascii=False, indent=2), "guion_reel.json", "application/json", use_container_width=True)

tab_prompt, tab_audio = st.tabs(["✨ Crear todo desde 1 Prompt (IA)", "🎙️ Subir 1 Audio Completo (Whisper)"])

with tab_prompt:
    cp1, cp2 = st.columns([3, 1])
    with cp1:
        topic_prompt = st.text_area("Describe el video que quieres hacer:", placeholder="Ej: La historia de Adán y Eva con túnicas sencillas, o 3 hábitos para dormir mejor.", height=75)
    with cp2:
        num_sc = st.number_input("Nº de escenas", 3, 12, 5)
        auto_mode = st.selectbox("Estilo de escenas:", [
            "Personajes 2D animados (Lip-Sync, sin límite)",
            "Híbrido (Fondo IA + Personajes Lip-Sync)",
            "Ilustraciones IA completas (FLUX)",
        ])
    if st.button("🪄 CREAR TODO AUTOMÁTICO", type="primary", use_container_width=True):
        if not groq_key:
            st.error("Falta tu **Groq API Key** en el menú izquierdo.")
        elif not topic_prompt.strip():
            st.error("Escribe tu idea arriba.")
        else:
            vm_target = "personajes" if auto_mode.startswith("Personajes") else ("hibrido" if auto_mode.startswith("Híbrido") else "ia_flux")
            try:
                with st.spinner("Creando guion, expresiones y prompts con Groq..."):
                    raw_sc = groq_generate_storyboard(groq_key, topic_prompt, art_style_name, int(num_sc), vm_target)
                    vids = list(CHARACTERS.keys()) + list(custom_pngs.keys())
                    st.session_state.scenes = [normalize_scene(x, vids) for x in raw_sc]
                    st.session_state.full_audio_data = None
                    st.session_state.ai_images = {}
                    st.session_state.scene_ver += 1
                if vm_target in ("ia_flux", "hibrido"):
                    if cf_acc and cf_tok:
                        pb = st.progress(0.0, text="Generando imágenes IA...")
                        fails = []
                        for i, sc in enumerate(st.session_state.scenes):
                            pb.progress((i + 0.5) / len(st.session_state.scenes), text=f"Imagen {i+1}/{len(st.session_state.scenes)}...")
                            try:
                                st.session_state.ai_images[sc["prompt_imagen"]] = cf_generate_image(cf_acc, cf_tok, sc["prompt_imagen"], ART_STYLES[art_style_name], int(flux_steps))
                            except Exception as e_cf:
                                fails.append(f"Escena {i+1}: {e_cf}")
                                sc["visual_mode"] = "personajes"
                        if fails:
                            st.warning("Algunas escenas pasaron a Personajes 2D animados porque Cloudflare falló:\n" + "\n".join(fails))
                    else:
                        st.warning("Guion listo. Para imágenes IA falta Cloudflare Account ID y Token a la izquierda.")
                st.rerun()
            except Exception as e:
                st.error(f"No se pudo generar el guion: {e}")

with tab_audio:
    full_aud = st.file_uploader("Audio completo (mp3 / m4a / wav / ogg)", type=["mp3", "wav", "m4a", "ogg", "aac"])
    aud_vm = st.selectbox("Modo visual para el audio:", ["personajes", "hibrido", "ia_flux"])
    if st.button("🎙️ TRANSCRIBIR Y CREAR ESCENAS", use_container_width=True):
        if not groq_key or not full_aud:
            st.error("Necesitas tu Groq API Key y subir un audio.")
        else:
            try:
                with st.spinner("Transcribiendo con Whisper..."):
                    ab = full_aud.read()
                    tr = groq_transcribe_audio(groq_key, ab, full_aud.name)
                    segs, words = tr.get("segments", []), tr.get("words", [])
                    if segs:
                        enr = groq_enrich_segments(groq_key, segs, art_style_name, aud_vm)
                        vids = list(CHARACTERS.keys()) + list(custom_pngs.keys())
                        st.session_state.scenes = [normalize_scene(x, vids) for x in enr]
                        st.session_state.full_audio_data = (full_aud.name, ab, words)
                        st.session_state.scene_ver += 1
                        if aud_vm in ("ia_flux", "hibrido") and cf_acc and cf_tok:
                            pb = st.progress(0.0, text="Generando imágenes IA...")
                            for i, sc in enumerate(st.session_state.scenes):
                                pb.progress((i + 0.5) / len(st.session_state.scenes), text=f"Imagen {i+1}/{len(st.session_state.scenes)}...")
                                try:
                                    st.session_state.ai_images[sc["prompt_imagen"]] = cf_generate_image(cf_acc, cf_tok, sc["prompt_imagen"], ART_STYLES[art_style_name], int(flux_steps))
                                except Exception:
                                    sc["visual_mode"] = "personajes"
                        st.rerun()
                    else:
                        st.error("No se detectaron frases claras.")
            except Exception as e:
                st.error(f"Error al transcribir: {e}")

if st.session_state.full_audio_data is not None:
    st.info(f"🎙️ Usando audio completo (`{st.session_state.full_audio_data[0]}`).")
    if st.button("Volver a voz por escena"):
        st.session_state.full_audio_data = None; st.rerun()

st.divider()
ct1, ct2 = st.columns(2)
with ct1:
    if st.button("Expandir todas", use_container_width=True): st.session_state.expand_all = True; st.rerun()
with ct2:
    if st.button("Contraer todas", use_container_width=True): st.session_state.expand_all = False; st.rerun()

ver = st.session_state.scene_ver
all_chars = list(CHARACTERS.keys()) + list(custom_pngs.keys())
upd_scenes, sc_audios, sc_imgs, sc_vids, del_idx = [], [], [], [], None

def clabel(cid: str) -> str:
    return CHARACTERS[cid]["label"] if cid in CHARACTERS else cid

for idx, sc in enumerate(st.session_state.scenes):
    sn = normalize_scene(sc, all_chars)
    ico = "👤" if sn["visual_mode"] == "personajes" else ("🖼️" if sn["prompt_imagen"] in st.session_state.ai_images else "✨")
    with st.expander(f"Escena {idx + 1} {ico}: {sn['texto'][:42]}...", expanded=st.session_state.expand_all):
        texto = st.text_area("Texto / Subtítulos", sn["texto"], key=f"t_{ver}_{idx}", height=68)
        c1, c2 = st.columns([2, 1])
        with c1:
            vm = st.selectbox("Modo visual", VISUAL_MODES, index=VISUAL_MODES.index(sn["visual_mode"]), key=f"vm_{ver}_{idx}")
            badge = st.text_input("Etiqueta (✓ verde | ★ dorado | ✕ rojo)", sn["badge"], key=f"bg_{ver}_{idx}")
        with c2:
            ef = st.selectbox("Efecto neón", EFFECTS, index=EFFECTS.index(sn["efecto"]), key=f"ef_{ver}_{idx}")
            mv = st.selectbox("Movimiento", MOTIONS, index=MOTIONS.index(sn["movimiento"]), key=f"mv_{ver}_{idx}")
            num = st.number_input("Número", 1, 10, sn["numero"], key=f"nm_{ver}_{idx}") if ef == "contador" else sn["numero"]

        im_obj, vid_obj = None, None
        prm = sn["prompt_imagen"]
        disp, p1, e1, p2, e2, hb = sn["disposicion"], sn["personaje1"], sn["expr1"], sn["personaje2"], sn["expr2"], sn["habla"]

        if vm in ("ia_flux", "hibrido"):
            prm = st.text_area("Prompt de imagen/fondo (en inglés)", sn["prompt_imagen"], key=f"pr_{ver}_{idx}", height=65)
            im_obj = st.session_state.ai_images.get(prm)
            cg1, cg2 = st.columns(2)
            with cg1:
                if st.button("🎨 Generar / Regenerar imagen", key=f"gi_{ver}_{idx}", use_container_width=True):
                    if not (cf_acc and cf_tok): st.error("Pon tus credenciales de Cloudflare a la izquierda.")
                    else:
                        try:
                            with st.spinner("Dibujando..."):
                                st.session_state.ai_images[prm] = cf_generate_image(cf_acc, cf_tok, prm, ART_STYLES[art_style_name], int(flux_steps))
                            st.rerun()
                        except Exception as err:
                            st.error(f"Error: {err}")
            with cg2:
                if im_obj is not None: st.image(im_obj, width=140)

        if vm in ("personajes", "hibrido"):
            ca, cb = st.columns(2)
            with ca:
                disp = st.selectbox("Disposición", ["dos", "uno"], index=["dos", "uno"].index(sn["disposicion"]), key=f"ds_{ver}_{idx}")
                p1 = st.selectbox("Personaje 1", all_chars, index=all_chars.index(sn["personaje1"]), format_func=clabel, key=f"p1_{ver}_{idx}")
                e1 = st.selectbox("Expresión 1", EXPRESSIONS, index=EXPRESSIONS.index(sn["expr1"]), key=f"e1_{ver}_{idx}")
            with cb:
                hb = st.selectbox("Quién habla (Lip-Sync)", ["uno", "dos", "ambos"], index=["uno", "dos", "ambos"].index(sn["habla"]), key=f"hb_{ver}_{idx}")
                if disp == "dos":
                    p2 = st.selectbox("Personaje 2", all_chars, index=all_chars.index(sn["personaje2"]), format_func=clabel, key=f"p2_{ver}_{idx}")
                    e2 = st.selectbox("Expresión 2", EXPRESSIONS, index=EXPRESSIONS.index(sn["expr2"]), key=f"e2_{ver}_{idx}")

        if vm == "archivo_propio":
            upf = st.file_uploader("Sube imagen o clip MP4 (opcional, ej. de Google Flow o tu galería)", type=["png", "jpg", "jpeg", "webp", "mp4", "mov"], key=f"upf_{ver}_{idx}")
            if upf:
                if upf.name.lower().endswith(("mp4", "mov")):
                    vid_obj = (upf.name, upf.read())
                else:
                    im_obj = Image.open(upf).convert("RGBA"); st.image(im_obj, width=140)

        if st.session_state.full_audio_data is None:
            ea = st.file_uploader("Audio propio opcional para esta escena", type=["mp3", "wav", "m4a", "ogg", "aac"], key=f"au_{ver}_{idx}")
            sc_audios.append((ea.name, ea.read()) if ea else None)
        else:
            sc_audios.append(None)

        cur = {"texto": texto, "visual_mode": vm, "prompt_imagen": prm, "movimiento": mv, "efecto": ef, "badge": badge, "numero": int(num), "disposicion": disp, "personaje1": p1, "expr1": e1, "personaje2": p2, "expr2": e2, "habla": hb}
        if "start_sec" in sn: cur["start_sec"], cur["end_sec"] = sn["start_sec"], sn["end_sec"]
        upd_scenes.append(cur); sc_imgs.append(im_obj); sc_vids.append(vid_obj)

        cp, cd = st.columns([2, 1])
        with cp:
            if st.button("👁️ Vista previa", key=f"pv_{ver}_{idx}", use_container_width=True):
                bgv = build_default_bg(540, 960)
                fb, fn, fs = find_font(20, True), find_font(60, True), find_font(55, True)
                if im_obj is not None and vm == "hibrido":
                    ba, fa = prepare_ai_bg(im_obj, 540, 960, framing, True)
                    fr = render_chars_over_bg(composite_ai(ba, fa, 540, 960, framing, mv, 0.35, True), cur, 540, 960, 0.35, 1.0, 2, False, custom_pngs, {}, fb, fn, fs)
                elif im_obj is not None:
                    ba, fa = prepare_ai_bg(im_obj, 540, 960, framing, False)
                    fr = composite_ai(ba, fa, 540, 960, framing, mv, 0.35, False)
                    draw_effect(fr, 540, 960, ef, 0.35, 1.0, badge, int(num), fb, fn, fs)
                else:
                    fr = render_chars_over_bg(bgv, cur, 540, 960, 0.35, 1.0, 2, False, custom_pngs, {}, fb, fn, fs)
                draw_subtitles(fr, 540, 960, [align_words(texto, [], 2.0, 0.0)[:4]], 0.3, find_font(29, False), find_font(30, True))
                st.image(fr.convert("RGB"), width=240)
        with cd:
            if len(st.session_state.scenes) > 1 and st.button("🗑️ Borrar", key=f"dl_{ver}_{idx}", use_container_width=True):
                del_idx = idx

st.session_state.scenes = upd_scenes
if del_idx is not None:
    st.session_state.scenes.pop(del_idx); st.session_state.scene_ver += 1; st.rerun()

if st.button("➕ Agregar otra escena aquí abajo", use_container_width=True):
    st.session_state.scenes.append({"texto": "Nueva escena aquí.", "visual_mode": "personajes", "prompt_imagen": "Warm cozy cafe room background, no text", "movimiento": "zoom_in", "efecto": "ninguno", "badge": "", "numero": 3, "disposicion": "dos", "personaje1": "mujer_morena", "expr1": "neutro", "personaje2": "hombre_moreno", "expr2": "neutro", "habla": "uno"})
    st.session_state.scene_ver += 1; st.rerun()

st.divider()
if st.button("🎬 GENERAR VIDEO MP4", type="primary", use_container_width=True):
    vidx = [i for i, s in enumerate(st.session_state.scenes) if s["texto"].strip()]
    if not vidx:
        st.error("Escribe texto al menos en una escena.")
    else:
        vs = [st.session_state.scenes[i] for i in vidx]
        va = [sc_audios[i] for i in vidx]
        vi = [sc_imgs[i] for i in vidx]
        vv = [sc_vids[i] for i in vidx]
        miss = [i for i, s in enumerate(vs) if s["visual_mode"] in ("ia_flux", "hibrido") and vi[i] is None]
        if miss and cf_acc and cf_tok:
            pbi = st.progress(0.0, text="Completando imágenes IA...")
            for k, im_i in enumerate(miss):
                pbi.progress((k + 0.5) / len(miss), text=f"Imagen {k+1}/{len(miss)}...")
                try:
                    im = cf_generate_image(cf_acc, cf_tok, vs[im_i]["prompt_imagen"], ART_STYLES[art_style_name], int(flux_steps))
                    st.session_state.ai_images[vs[im_i]["prompt_imagen"]] = im
                    vi[im_i] = im
                except Exception:
                    vs[im_i]["visual_mode"] = "personajes"

        pbar = st.progress(0.0, text="Iniciando...")
        out_mp4 = os.path.abspath("reel_final.mp4")
        mb = music_file.read() if music_file else None
        me = music_file.name.split(".")[-1].lower() if music_file else "mp3"
        generate_video(vs, va, st.session_state.full_audio_data, vi, vv, custom_pngs, framing, VOICES[voice_label], f"{rate_val:+d}%", out_w, out_h, fps, sfx_on, mb, me, music_vol, out_mp4, lambda p, m: pbar.progress(min(1.0, p), text=m))
        st.success("¡Video creado!")
        st.video(out_mp4)
        with open(out_mp4, "rb") as vf:
            st.download_button("⬇️ Descargar Reel MP4", vf, file_name="reel_animado.mp4", mime="video/mp4", use_container_width=True)
