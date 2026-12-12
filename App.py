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
    "Ilustración 2D Plana (tipo Distinto y Genial)": "flat 2D vector illustration, clean rounded characters, warm moody dark background, soft lighting, minimalist modern editorial animation style, no text, no letters, no watermark",
    "Estilo Pixar / 3D Suave": "charming stylized 3D animated film still, soft studio lighting, expressive characters, warm atmosphere, no text, no watermark",
    "Cómic / Novela Gráfica 2D": "clean 2D comic book illustration, expressive line art, vibrant flat colors with soft shadows, no text, no speech bubbles, no watermark",
    "Anime Cinematográfico": "high quality 2D anime illustration, atmospheric lighting, expressive characters, Makoto Shinkai style background, no text, no watermark",
    "Pizarra / Sketch Minimalista": "clean minimalist hand-drawn ink sketch illustration on warm dark slate background, glowing accent highlights, no text, no letters",
}

EFFECTS = ["ninguno", "burbuja", "ondas", "rayos", "corazon", "contador", "idea", "duda", "alerta", "estrellas"]
EXPRESSIONS = ["neutro", "sorprendido", "enojado", "feliz", "triste", "pensativo"]
MOTIONS = ["zoom_in", "zoom_out", "pan_izq", "pan_der"]

CHARACTERS: Dict[str, Dict] = {
    "mujer_morena": {"label": "Mujer joven morena", "skin": (214, 162, 128), "shadow": (182, 130, 98), "hair": (28, 22, 22), "shirt": (132, 42, 72), "shirt2": (162, 62, 95), "hair_style": "long", "scale": 1.0},
    "hombre_moreno": {"label": "Hombre joven moreno", "skin": (208, 155, 120), "shadow": (176, 124, 92), "hair": (26, 22, 22), "shirt": (38, 92, 140), "shirt2": (65, 124, 175), "hair_style": "short", "beard": "stubble", "scale": 1.0},
    "mujer_negra": {"label": "Mujer negra (afro)", "skin": (122, 78, 54), "shadow": (94, 58, 38), "hair": (20, 16, 16), "shirt": (196, 132, 34), "shirt2": (224, 164, 62), "hair_style": "afro", "scale": 1.0},
    "hombre_negro": {"label": "Hombre negro (hoodie)", "skin": (112, 70, 48), "shadow": (84, 50, 32), "hair": (20, 16, 16), "shirt": (40, 118, 86), "shirt2": (64, 148, 112), "hair_style": "short", "beard": "full", "hoodie": True, "scale": 1.0},
    "mujer_blanca_rubia": {"label": "Mujer blanca rubia", "skin": (244, 208, 188), "shadow": (216, 176, 155), "hair": (218, 180, 96), "shirt": (110, 74, 148), "shirt2": (142, 102, 182), "hair_style": "bob", "scale": 1.0},
    "hombre_blanco_lentes": {"label": "Hombre blanco con lentes", "skin": (240, 202, 182), "shadow": (212, 170, 148), "hair": (115, 76, 48), "shirt": (76, 82, 94), "shirt2": (106, 114, 128), "hair_style": "short", "glasses": True, "beard": "full", "hoodie": True, "scale": 1.0},
    "mujer_asiatica": {"label": "Mujer asiática / china", "skin": (238, 204, 176), "shadow": (208, 172, 144), "hair": (22, 22, 28), "shirt": (196, 78, 88), "shirt2": (224, 108, 118), "hair_style": "bangs_long", "scale": 1.0},
    "hombre_asiatico_lentes": {"label": "Hombre asiático con lentes", "skin": (234, 198, 170), "shadow": (204, 166, 138), "hair": (22, 22, 28), "shirt": (46, 68, 112), "shirt2": (76, 102, 150), "hair_style": "short", "glasses": True, "scale": 1.0},
    "joven_gorra_hoodie": {"label": "Joven con gorra y hoodie", "skin": (228, 184, 154), "shadow": (196, 150, 120), "hair": (46, 34, 28), "shirt": (172, 46, 52), "shirt2": (205, 74, 80), "hair_style": "cap", "hoodie": True, "scale": 0.96},
    "anciana": {"label": "Anciana con lentes", "skin": (235, 196, 176), "shadow": (204, 164, 144), "hair": (222, 224, 232), "shirt": (118, 66, 112), "shirt2": (148, 94, 142), "hair_style": "bun", "glasses": True, "age": True, "scale": 0.98},
    "anciano": {"label": "Anciano con bigote", "skin": (228, 188, 166), "shadow": (196, 156, 134), "hair": (220, 222, 230), "shirt": (108, 76, 54), "shirt2": (138, 104, 78), "hair_style": "bald_sides", "glasses": True, "beard": "mustache", "age": True, "scale": 0.98},
    "nina": {"label": "Niña", "skin": (232, 188, 160), "shadow": (200, 156, 128), "hair": (44, 30, 26), "shirt": (214, 96, 142), "shirt2": (238, 128, 170), "hair_style": "pigtails", "scale": 0.80},
    "nino": {"label": "Niño", "skin": (230, 186, 158), "shadow": (198, 154, 126), "hair": (58, 38, 26), "shirt": (56, 144, 96), "shirt2": (86, 174, 126), "hair_style": "spiky", "scale": 0.80},
    "bebe": {"label": "Bebé", "skin": (244, 204, 184), "shadow": (218, 176, 156), "hair": (142, 98, 60), "shirt": (118, 184, 230), "shirt2": (156, 208, 244), "hair_style": "baby_curl", "pacifier": True, "scale": 0.68},
    "robot": {"label": "Robot", "skin": (150, 166, 186), "shadow": (106, 122, 142), "hair": (80, 220, 255), "shirt": (82, 98, 120), "shirt2": (118, 138, 164), "hair_style": "robot", "is_robot": True, "scale": 1.0},
}

DEFAULT_SCENES = [
    {
        "texto": "¿Sabías que tu cerebro tarda tres segundos en calmar una discusión?",
        "visual_mode": "ia_flux",
        "prompt_imagen": "Two young people sitting at a warm wooden cafe table having a tense conversation, glowing translucent floating bubble between them, expressive cartoon faces",
        "movimiento": "zoom_in",
        "efecto": "duda",
        "badge": "",
        "numero": 3,
        "disposicion": "dos",
        "personaje1": "mujer_morena",
        "expr1": "sorprendido",
        "personaje2": "hombre_asiatico_lentes",
        "expr2": "pensativo",
    },
    {
        "texto": "Cuando respondemos desde el enojo sin respirar primero,",
        "visual_mode": "ia_flux",
        "prompt_imagen": "Frustrated cartoon character with glowing red energy sparks around their head in a dark moody room, dramatic lighting",
        "movimiento": "pan_izq",
        "efecto": "alerta",
        "badge": "✕ Reaccionar sin pensar",
        "numero": 3,
        "disposicion": "uno",
        "personaje1": "joven_gorra_hoodie",
        "expr1": "enojado",
        "personaje2": "hombre_moreno",
        "expr2": "neutro",
    },
    {
        "texto": "una simple diferencia se vuelve una tormenta innecesaria.",
        "visual_mode": "ia_flux",
        "prompt_imagen": "Glowing neon pink and cyan sound waves separating two sad characters at a cafe table, moody dark purple atmospheric glow",
        "movimiento": "zoom_out",
        "efecto": "ondas",
        "badge": "",
        "numero": 3,
        "disposicion": "dos",
        "personaje1": "mujer_negra",
        "expr1": "triste",
        "personaje2": "hombre_blanco_lentes",
        "expr2": "triste",
    },
    {
        "texto": "Haz una pausa de tres segundos y escucha con el corazón.",
        "visual_mode": "ia_flux",
        "prompt_imagen": "Two happy cartoon characters smiling warmly together with a glowing soft heart light between them, cozy warm atmosphere",
        "movimiento": "zoom_in",
        "efecto": "contador",
        "badge": "✓ Escuchar primero",
        "numero": 3,
        "disposicion": "dos",
        "personaje1": "mujer_morena",
        "expr1": "feliz",
        "personaje2": "hombre_moreno",
        "expr2": "feliz",
    },
]


def get_secret(name: str, fallback: str = "") -> str:
    try:
        if name in st.secrets:
            return str(st.secrets[name]).strip()
    except Exception:
        pass
    return os.environ.get(name, fallback).strip()


def find_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    paths = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold else
        ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


# =============================================================================
# APIs GRATUITAS: GROQ (CHAT + WHISPER) Y CLOUDFLARE (FLUX.1 SCHNELL)
# =============================================================================
def groq_chat_json(groq_key: str, system_prompt: str, user_prompt: str) -> dict:
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"}
    last_err = ""
    for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
        payload = {
            "model": model,
            "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            "temperature": 0.7,
            "response_format": {"type": "json_object"},
        }
        r = requests.post(url, headers=headers, json=payload, timeout=60)
        if r.status_code == 200:
            raw = r.json()["choices"][0]["message"]["content"].strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            return json.loads(raw.strip())
        last_err = f"{model} -> {r.status_code}: {r.text[:240]}"
    raise RuntimeError(f"Error Groq Chat: {last_err}")


def groq_generate_storyboard(groq_key: str, topic_prompt: str, art_style_name: str, num_scenes: int) -> List[Dict]:
    sys_p = (
        "Eres director creativo de Reels virales en español. Devuelve SIEMPRE un JSON válido con clave 'scenes' "
        "(una lista de objetos). Cada objeto representa una escena corta de 3 a 7 segundos y debe tener:\n"
        "- 'texto': frase natural en español hablada (6 a 14 palabras, con signos de puntuación claros).\n"
        "- 'prompt_imagen': descripción visual detallada en INGLÉS para generar una escena 2D sin texto dentro de la imagen.\n"
        f"- 'efecto': uno de {EFFECTS}. Usa 'ninguno' en la mayoría y pon un efecto llamativo solo cuando aporte.\n"
        "- 'badge': etiqueta muy corta opcional (ej. '✕ Error común', '✓ Solución', '★ Clave') solo en 1 o 2 escenas, si no usa ''.\n"
        "- 'numero': entero entre 3 y 5.\n"
        f"- 'movimiento': uno de {MOTIONS}.\n"
        "- 'visual_mode': 'ia_flux'."
    )
    user_p = (
        f"Tema/Prompt del usuario: {topic_prompt}\n"
        f"Estilo artístico: {art_style_name}\n"
        f"Cantidad exacta de escenas: {num_scenes}.\n"
        "Asegúrate de que el gancho de la escena 1 sea muy atractivo."
    )
    data = groq_chat_json(groq_key, sys_p, user_p)
    scenes = data.get("scenes", [])
    if not isinstance(scenes, list) or not scenes:
        raise RuntimeError("La IA no devolvió escenas válidas.")
    return scenes


def groq_transcribe_full_audio(groq_key: str, audio_bytes: bytes, filename: str, lang: str = "es") -> dict:
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory() as tmp:
        raw_p = os.path.join(tmp, f"in_{filename}")
        mp3_p = os.path.join(tmp, "compressed.mp3")
        with open(raw_p, "wb") as f:
            f.write(audio_bytes)
        subprocess.run(
            [ffmpeg_exe, "-y", "-i", raw_p, "-ar", "16000", "-ac", "1", "-b:a", "48k", mp3_p],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
        url = "https://api.groq.com/openai/v1/audio/transcriptions"
        headers = {"Authorization": f"Bearer {groq_key}"}
        with open(mp3_p, "rb") as af:
            r = requests.post(
                url,
                headers=headers,
                files={"file": ("audio.mp3", af, "audio/mpeg")},
                data=[
                    ("model", "whisper-large-v3-turbo"),
                    ("response_format", "verbose_json"),
                    ("language", lang),
                    ("timestamp_granularities[]", "word"),
                    ("timestamp_granularities[]", "segment"),
                ],
                timeout=90,
            )
        if r.status_code != 200:
            raise RuntimeError(f"Error Groq Whisper {r.status_code}: {r.text[:240]}")
        return r.json()


def groq_enrich_transcribed_segments(groq_key: str, segments: List[dict], art_style_name: str) -> List[Dict]:
    seg_txt = "\n".join([f"{i+1}. [{s['start']:.2f}s - {s['end']:.2f}s]: {s['text'].strip()}" for i, s in enumerate(segments)])
    sys_p = (
        "Convierte estos segmentos ya cronometrados de un audio en un JSON {'scenes': [...]}. "
        f"Debes devolver exactamente {len(segments)} objetos en el mismo orden. Cada objeto tendrá:\n"
        "- 'texto': el mismo texto en español corregido levemente si hace falta.\n"
        "- 'prompt_imagen': descripción visual en INGLÉS para esa frase (sin texto ni letras dentro de la imagen).\n"
        f"- 'efecto': uno de {EFFECTS}.\n"
        "- 'badge': etiqueta corta opcional (ej. '✕ ...', '✓ ...', '★ ...') o ''.\n"
        "- 'numero': 3.\n"
        f"- 'movimiento': uno de {MOTIONS}.\n"
        "- 'visual_mode': 'ia_flux'."
    )
    data = groq_chat_json(groq_key, sys_p, f"Estilo: {art_style_name}\nSegmentos:\n{seg_txt}")
    out = data.get("scenes", [])
    res = []
    for i, seg in enumerate(segments):
        item = out[i] if i < len(out) else {}
        item["texto"] = seg["text"].strip()
        item["start_sec"] = float(seg["start"])
        item["end_sec"] = float(seg["end"])
        res.append(item)
    return res


def cloudflare_generate_image(cf_account_id: str, cf_token: str, prompt: str, style_suffix: str) -> Image.Image:
    url = f"https://api.cloudflare.com/client/v4/accounts/{cf_account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    headers = {"Authorization": f"Bearer {cf_token}", "Content-Type": "application/json"}
    full_prompt = f"{prompt.strip()}, {style_suffix}"[:1900]
    r = requests.post(url, headers=headers, json={"prompt": full_prompt, "steps": 4}, timeout=90)
    if r.status_code != 200:
        raise RuntimeError(f"Error Cloudflare FLUX ({r.status_code}): {r.text[:240]}")
    js = r.json()
    b64 = js.get("result", {}).get("image")
    if not b64:
        raise RuntimeError(f"Respuesta inesperada de Cloudflare: {str(js)[:240]}")
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGBA")


# =============================================================================
# AUDIO TTS + SFX
# =============================================================================
async def _tts_async(text: str, voice: str, rate: str, mp3_path: str) -> List[Tuple[float, float, str]]:
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words: List[Tuple[float, float, str]] = []
    with open(mp3_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                st_t = chunk["offset"] / 10_000_000.0
                dur = chunk["duration"] / 10_000_000.0
                words.append((st_t, st_t + dur, chunk["text"]))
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
    subprocess.run([ffmpeg_exe, "-y", "-i", in_path, "-ar", "44100", "-ac", "1", wav_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    with wave.open(wav_path, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def make_sfx_pop(sr: int = 44100) -> np.ndarray:
    t = np.linspace(0, 0.09, int(sr * 0.09), endpoint=False)
    return np.sin(2 * np.pi * np.cumsum(np.linspace(480, 960, len(t))) / sr) * np.exp(-t * 36.0) * 0.28


def make_sfx_tick(sr: int = 44100) -> np.ndarray:
    t = np.linspace(0, 0.045, int(sr * 0.045), endpoint=False)
    return (np.sin(2 * np.pi * 1250 * t) * 0.6 + np.sin(2 * np.pi * 2400 * t) * 0.4) * np.exp(-t * 80.0) * 0.22


# =============================================================================
# MOTOR VISUAL (ILUSTRACIONES IA + PERSONAJES 2D + EFECTOS GLOW + SUBTÍTULOS)
# =============================================================================
def build_default_bg(w: int, h: int) -> Image.Image:
    sf = w / float(BASE_W)
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None, :]
    r = (16 + 40 * np.exp(-((x - 0.5) ** 2 + (y - 0.50) ** 2) * 3.8)).clip(0, 255)
    g = (14 + 26 * np.exp(-((x - 0.5) ** 2 + (y - 0.50) ** 2) * 4.2)).clip(0, 255)
    b = (26 + 46 * np.exp(-((x - 0.65) ** 2 + (y - 0.45) ** 2) * 3.0)).clip(0, 255)
    bg = Image.fromarray(np.stack([r, g, b], axis=-1).astype(np.uint8), mode="RGB").convert("RGBA")

    desk = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dd = ImageDraw.Draw(desk)
    dd.rectangle([0, int(1445 * sf), w, int(1465 * sf)], fill=(125, 80, 48, 255))
    dd.rectangle([0, int(1465 * sf), w, h], fill=(82, 48, 26, 255))
    return Image.alpha_composite(bg, desk)


def draw_vector_char(draw: ImageDraw.ImageDraw, cx: int, desk_y: int, sf: float, cid: str, expr: str, solo: bool) -> None:
    cfg = CHARACTERS.get(cid, CHARACTERS["mujer_morena"])
    sc = cfg.get("scale", 1.0) * (1.14 if solo else 1.0) * sf
    skin, shad, hair = cfg["skin"] + (255,), cfg["shadow"] + (255,), cfg["hair"] + (255,)
    shirt, shirt2, hs = cfg["shirt"] + (255,), cfg["shirt2"] + (255,), cfg["hair_style"]
    cy = int(desk_y - (260 if sc < 0.85 * sf else 315) * sc)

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

    draw.pieslice([cx - int(205 * sc), cy + int(50 * sc), cx + int(205 * sc), cy + int(510 * sc)], 180, 360, fill=shirt)
    draw.arc([cx - int(78 * sc), cy + int(70 * sc), cx + int(78 * sc), cy + int(160 * sc)], 0, 180, fill=shirt2, width=max(2, int(6 * sc)))
    draw.rounded_rectangle([cx - int(30 * sc), cy - int(10 * sc), cx + int(30 * sc), cy + int(95 * sc)], radius=int(16 * sc), fill=shad)

    if cfg.get("is_robot"):
        draw.line([cx, cy - int(200 * sc), cx, cy - int(250 * sc)], fill=shad, width=max(2, int(8 * sc)))
        draw.ellipse([cx - int(16 * sc), cy - int(268 * sc), cx + int(16 * sc), cy - int(236 * sc)], fill=hair)
        draw.rounded_rectangle([cx - int(105 * sc), cy - int(205 * sc), cx + int(105 * sc), cy + int(5 * sc)], radius=int(42 * sc), fill=skin, outline=shad, width=max(2, int(6 * sc)))
        draw.rounded_rectangle([cx - int(80 * sc), cy - int(165 * sc), cx + int(80 * sc), cy - int(35 * sc)], radius=int(24 * sc), fill=(22, 32, 46, 255))
        ec = (255, 90, 100, 255) if expr == "enojado" else ((110, 255, 165, 255) if expr == "feliz" else (80, 225, 255, 255))
        for ex in (cx - int(36 * sc), cx + int(36 * sc)):
            draw.ellipse([ex - int(14 * sc), cy - int(135 * sc), ex + int(14 * sc), cy - int(105 * sc)], fill=ec)
        draw.arc([cx - int(30 * sc), cy - int(85 * sc), cx + int(30 * sc), cy - int(52 * sc)], 10, 170, fill=ec, width=max(2, int(6 * sc)))
        return

    draw.ellipse([cx - int(106 * sc), cy - int(115 * sc), cx - int(70 * sc), cy - int(60 * sc)], fill=shad)
    draw.ellipse([cx + int(70 * sc), cy - int(115 * sc), cx + int(106 * sc), cy - int(60 * sc)], fill=shad)
    draw.ellipse([cx - int(92 * sc), cy - int(205 * sc), cx + int(92 * sc), cy + int(5 * sc)], fill=skin)

    if cfg.get("beard") == "full":
        draw.pieslice([cx - int(88 * sc), cy - int(90 * sc), cx + int(88 * sc), cy + int(6 * sc)], 0, 180, fill=hair)
    if hs in ("long", "short", "bob", "bun"):
        draw.pieslice([cx - int(95 * sc), cy - int(212 * sc), cx + int(95 * sc), cy - int(75 * sc)], 180, 360, fill=hair)
    elif hs == "bangs_long":
        draw.pieslice([cx - int(95 * sc), cy - int(212 * sc), cx + int(95 * sc), cy - int(85 * sc)], 180, 360, fill=hair)
        draw.rectangle([cx - int(78 * sc), cy - int(152 * sc), cx + int(78 * sc), cy - int(128 * sc)], fill=hair)
    elif hs == "spiky":
        draw.pieslice([cx - int(94 * sc), cy - int(214 * sc), cx + int(94 * sc), cy - int(95 * sc)], 180, 360, fill=hair)
    elif hs == "bald_sides":
        draw.ellipse([cx - int(102 * sc), cy - int(155 * sc), cx - int(68 * sc), cy - int(95 * sc)], fill=hair)
        draw.ellipse([cx + int(68 * sc), cy - int(155 * sc), cx + int(102 * sc), cy - int(95 * sc)], fill=hair)
    elif hs == "baby_curl":
        draw.arc([cx - int(22 * sc), cy - int(232 * sc), cx + int(22 * sc), cy - int(188 * sc)], 0, 300, fill=hair, width=max(2, int(8 * sc)))
    elif hs == "cap":
        draw.pieslice([cx - int(96 * sc), cy - int(218 * sc), cx + int(96 * sc), cy - int(95 * sc)], 180, 360, fill=(32, 36, 46, 255))
        draw.rounded_rectangle([cx - int(40 * sc), cy - int(162 * sc), cx + int(125 * sc), cy - int(136 * sc)], radius=int(10 * sc), fill=(22, 26, 34, 255))

    for ex in (cx - int(36 * sc), cx + int(36 * sc)):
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
    if cfg.get("pacifier") and expr == "neutro":
        draw.ellipse([cx - int(18 * sc), cy - int(48 * sc), cx + int(18 * sc), cy - int(14 * sc)], fill=(120, 210, 245, 255))
        return
    mc = (95, 42, 42, 255)
    if expr == "sorprendido":
        draw.ellipse([cx - int(14 * sc), cy - int(46 * sc), cx + int(14 * sc), cy - int(18 * sc)], fill=mc)
    elif expr in ("enojado", "triste"):
        draw.arc([cx - int(26 * sc), cy - int(38 * sc), cx + int(26 * sc), cy - int(12 * sc)], 195, 345, fill=mc, width=max(2, int(6 * sc)))
    elif expr == "feliz":
        draw.arc([cx - int(28 * sc), cy - int(52 * sc), cx + int(28 * sc), cy - int(18 * sc)], 15, 165, fill=mc, width=max(2, int(6 * sc)))
    else:
        draw.arc([cx - int(22 * sc), cy - int(42 * sc), cx + int(22 * sc), cy - int(22 * sc)], 15, 165, fill=(135, 80, 75, 255), width=max(2, int(5 * sc)))


def prepare_ai_scene_assets(img: Image.Image, w: int, h: int, framing: str) -> Tuple[Image.Image, Image.Image]:
    # Prepara el fondo atmosférico difuminado + la ilustración lista para animar con zoom/paneo
    sf = w / float(BASE_W)
    if framing == "Pantalla completa":
        # Escala a 1.15x para poder hacer zoom/paneo sin bordes negros
        target_s = int(max(w, h) * 1.14)
        scaled = img.resize((target_s, target_s), Image.Resampling.LANCZOS)
        bg = Image.new("RGBA", (w, h), (12, 12, 20, 255))
        return bg, scaled
    else:
        # Tarjeta flotante 2D con fondo difuminado oscuro arriba y abajo para subtítulos limpios
        bg_blur = img.resize((w // 4, h // 4), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(14)).resize((w, h), Image.Resampling.BILINEAR)
        dark = Image.new("RGBA", (w, h), (10, 10, 18, 175))
        bg = Image.alpha_composite(bg_blur, dark)
        card_s = int(960 * sf)
        scaled = img.resize((int(card_s * 1.12), int(card_s * 1.12)), Image.Resampling.LANCZOS)
        return bg, scaled


def composite_ai_frame(bg: Image.Image, fg_scaled: Image.Image, w: int, h: int, framing: str, motion: str, prog: float) -> Image.Image:
    sf = w / float(BASE_W)
    frame = bg.copy()
    fw, fh = fg_scaled.size

    if motion == "zoom_in":
        z = 1.0 + 0.08 * prog
        dx, dy = 0.5, 0.5
    elif motion == "zoom_out":
        z = 1.08 - 0.08 * prog
        dx, dy = 0.5, 0.5
    elif motion == "pan_izq":
        z = 1.05
        dx, dy = 0.65 - 0.30 * prog, 0.5
    else:
        z = 1.05
        dx, dy = 0.35 + 0.30 * prog, 0.5

    if framing == "Pantalla completa":
        vw, vh = int(w / z), int(h / z)
        cx = int((fw - vw) * dx)
        cy = int((fh - vh) * dy)
        crop = fg_scaled.crop((max(0, cx), max(0, cy), min(fw, cx + vw), min(fh, cy + vh))).resize((w, h), Image.Resampling.BILINEAR)
        frame = Image.alpha_composite(frame, crop)
        # Gradiente oscuro arriba para legibilidad de subtítulos
        grad = Image.new("RGBA", (w, int(520 * sf)), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        for yy in range(grad.height):
            a = int(195 * (1.0 - yy / max(1, grad.height)))
            gd.line([0, yy, w, yy], fill=(10, 10, 18, a))
        frame.alpha_composite(grad, (0, 0))
    else:
        card_s = int(930 * sf)
        vw, vh = int(card_s / z), int(card_s / z)
        cx = int((fw - vw) * dx)
        cy = int((fh - vh) * dy)
        crop = fg_scaled.crop((max(0, cx), max(0, cy), min(fw, cx + vw), min(fh, cy + vh))).resize((card_s, card_s), Image.Resampling.BILINEAR)
        mask = Image.new("L", (card_s, card_s), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, card_s, card_s], radius=int(42 * sf), fill=255)
        card_rgba = Image.new("RGBA", (card_s, card_s), (0, 0, 0, 0))
        card_rgba.paste(crop, (0, 0), mask)
        px, py = (w - card_s) // 2, int(510 * sf)
        frame.alpha_composite(card_rgba, (px, py))
        d = ImageDraw.Draw(frame)
        d.rounded_rectangle([px, py, px + card_s, py + card_s], radius=int(42 * sf), outline=(255, 255, 255, 70), width=max(2, int(4 * sf)))
    return frame


def draw_effect(
    canvas: Image.Image, w: int, h: int, efecto: str, prog: float, t_g: float, badge: str, numero: int,
    f_badge: ImageFont.FreeTypeFont, f_num: ImageFont.FreeTypeFont, f_sym: ImageFont.FreeTypeFont
) -> None:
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
        pts1 = [(int((300 + k * 9) * sf), int((1040 + 18 * math.sin(k * 0.45 + prog * 9)) * sf)) for k in range(34)]
        pts2 = [(int((580 + k * 9) * sf), int((1090 + 16 * math.cos(k * 0.45 + prog * 9)) * sf)) for k in range(32)]
        gd.line([(x // 2, y // 2) for x, y in pts1], fill=(120, 240, 255, 210), width=max(2, int(16 * hs)))
        gd.line([(x // 2, y // 2) for x, y in pts2], fill=(255, 100, 175, 210), width=max(2, int(16 * hs)))
        d.line(pts1, fill=(200, 250, 255, 245), width=max(2, int(7 * sf)))
        d.line(pts2, fill=(255, 155, 195, 245), width=max(2, int(7 * sf)))
    elif efecto == "rayos":
        cx, cy = int(540 * sf), int(1000 * sf)
        for i in range(24):
            ang = (i * (2 * math.pi / 24)) + prog * 0.7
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
        bb = d.textbbox((0, 0), txt, font=f_num)
        d.text((cx - (bb[2] - bb[0]) // 2, cy - (bb[3] - bb[1]) // 2 - int(12 * sf)), txt, font=f_num, fill=(255, 255, 255, 255))
    elif efecto == "idea":
        cx, cy, r = int(540 * sf), int((760 - 15 * math.sin(prog * math.pi * 2)) * sf), int(72 * sf)
        gd.ellipse([cx // 2 - r, cy // 2 - r, cx // 2 + r, cy // 2 + r], fill=(255, 220, 90, 175))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 224, 95, 245), outline=(255, 248, 200, 255), width=max(2, int(5 * sf)))
    elif efecto == "duda":
        for idx, (ox, oy, col) in enumerate([(-130, 740, (140, 225, 255, 245)), (0, 690, (255, 215, 120, 250)), (135, 755, (205, 170, 255, 240))]):
            px, py = int((540 + ox) * sf), int((oy - 22 * math.sin(prog * math.pi * 2 + idx)) * sf)
            gd.text((px // 2 - int(22 * hs), py // 2 - int(45 * hs)), "?", font=f_sym, fill=col)
            d.text((px - int(22 * sf), py - int(45 * sf)), "?", font=f_sym, fill=col)
    elif efecto == "alerta":
        cx, cy, r = int(540 * sf), int(810 * sf), int((105 + 10 * math.sin(prog * math.pi * 6)) * sf)
        pts = [(cx, cy - r), (cx - r, cy + int(r * 0.82)), (cx + r, cy + int(r * 0.82))]
        gd.polygon([(x // 2, y // 2) for x, y in pts], fill=(255, 65, 80, 175))
        d.polygon(pts, fill=(45, 18, 26, 220), outline=(255, 85, 95, 250), width=max(3, int(8 * sf)))
        bb = d.textbbox((0, 0), "!", font=f_num)
        d.text((cx - (bb[2] - bb[0]) // 2, cy - int(48 * sf)), "!", font=f_num, fill=(255, 120, 125, 255))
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
        txt_b = badge.strip()
        bb = d.textbbox((0, 0), txt_b, font=f_badge)
        bw, bh = (bb[2] - bb[0]) + int(72 * sf), (bb[3] - bb[1]) + int(38 * sf)
        bx, by = w // 2 - bw // 2, int(1490 * sf)
        is_ok, is_gold = txt_b.startswith("✓"), txt_b.startswith("★")
        bcol = (95, 235, 165, 240) if is_ok else ((255, 215, 100, 240) if is_gold else (255, 115, 125, 240))
        tcol = (145, 250, 195, 255) if is_ok else ((255, 230, 140, 255) if is_gold else (255, 155, 160, 255))
        gd.rounded_rectangle([bx // 2, by // 2, (bx + bw) // 2, (by + bh) // 2], radius=max(4, bh // 4), outline=bcol, width=max(2, int(8 * hs)))
        d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh // 2, fill=(20, 16, 28, 230), outline=bcol, width=max(2, int(4 * sf)))
        d.text((bx + int(36 * sf), by + int(15 * sf)), txt_b, font=f_badge, fill=tcol)

    glow = glow.filter(ImageFilter.GaussianBlur(max(2, int(10 * sf)))).resize((w, h), Image.Resampling.BILINEAR)
    canvas.alpha_composite(glow)
    canvas.alpha_composite(ov)


def draw_subtitles(canvas: Image.Image, w: int, h: int, chunks: List[List[Tuple[float, float, str]]], t_g: float, f_reg: ImageFont.FreeTypeFont, f_bold: ImageFont.FreeTypeFont) -> None:
    sf = w / float(BASE_W)
    ch = next((c for c in chunks if c[0][0] - 0.08 <= t_g <= c[-1][1] + 0.18), None)
    if ch is None:
        return
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    lines: List[List[Tuple[float, float, str, bool]]] = [[]]
    cur_w, sp, max_w = 0, int(18 * sf), int(890 * sf)
    for ws, we, wt in ch:
        act = ws <= t_g <= we + 0.06
        ww = d.textbbox((0, 0), wt, font=(f_bold if act else f_reg))[2]
        if lines[-1] and cur_w + sp + ww > max_w:
            lines.append([]); cur_w = 0
        lines[-1].append((ws, we, wt, act))
        cur_w += (sp if len(lines[-1]) > 1 else 0) + ww

    y = int(285 * sf)
    for ln in lines:
        widths = [d.textbbox((0, 0), wt, font=(f_bold if act else f_reg))[2] for _, _, wt, act in ln]
        x = (w - (sum(widths) + sp * max(0, len(ln) - 1))) // 2
        for idx, (_, _, wt, act) in enumerate(ln):
            f = f_bold if act else f_reg
            off = max(1, int(2 * sf))
            d.text((x + off, y + off), wt, font=f, fill=(0, 0, 0, 185))
            d.text((x, y), wt, font=f, fill=(255, 255, 255, 255) if act else (175, 180, 198, 225))
            x += widths[idx] + sp
        y += int(80 * sf)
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
    vm = sc.get("visual_mode", "ia_flux")
    if vm not in ("ia_flux", "personajes", "imagen_subida"):
        vm = "ia_flux"
    disp = sc.get("disposicion", "dos")
    if disp not in ("dos", "uno"):
        disp = "dos"
    p1 = sc.get("personaje1", valid_chars[0])
    p2 = sc.get("personaje2", valid_chars[min(1, len(valid_chars) - 1)])
    if p1 not in valid_chars: p1 = valid_chars[0]
    if p2 not in valid_chars: p2 = valid_chars[min(1, len(valid_chars) - 1)]
    e1 = sc.get("expr1", "neutro")
    e2 = sc.get("expr2", "neutro")
    if e1 not in EXPRESSIONS: e1 = "neutro"
    if e2 not in EXPRESSIONS: e2 = "neutro"
    ef = sc.get("efecto", "ninguno")
    if ef not in EFFECTS: ef = "ninguno"
    mv = sc.get("movimiento", "zoom_in")
    if mv not in MOTIONS: mv = "zoom_in"
    out = {
        "texto": str(sc.get("texto", "")),
        "visual_mode": vm,
        "prompt_imagen": str(sc.get("prompt_imagen", "Flat 2D vector illustration of two people talking in a cozy cafe")),
        "movimiento": mv,
        "efecto": ef,
        "badge": str(sc.get("badge", "")),
        "numero": max(1, min(10, int(sc.get("numero", 3)))),
        "disposicion": disp,
        "personaje1": p1, "expr1": e1, "personaje2": p2, "expr2": e2,
    }
    if "start_sec" in sc and "end_sec" in sc:
        out["start_sec"], out["end_sec"] = float(sc["start_sec"]), float(sc["end_sec"])
    return out


def render_scene_frame(
    sc: Dict, w: int, h: int, prog: float, t_g: float, framing: str,
    ai_img: Optional[Image.Image], custom_pngs: Dict[str, Image.Image],
    bg_vec: Image.Image, f_badge, f_num, f_sym
) -> Image.Image:
    sf = w / float(BASE_W)
    if sc["visual_mode"] in ("ia_flux", "imagen_subida") and ai_img is not None:
        bg_ai, fg_ai = prepare_ai_scene_assets(ai_img, w, h, framing)
        frame = composite_ai_frame(bg_ai, fg_ai, w, h, framing, sc["movimiento"], prog)
    else:
        frame = bg_vec.copy()
        char_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(char_layer)
        desk_y = int(1445 * sf)
        if sc["disposicion"] == "dos":
            for pid, ex, cx in ((sc["personaje1"], sc["expr1"], int(310 * sf)), (sc["personaje2"], sc["expr2"], int(770 * sf))):
                if pid in custom_pngs:
                    im = custom_pngs[pid]
                    rat = min(int(410 * sf) / im.width, int(540 * sf) / im.height)
                    rs = im.resize((max(1, int(im.width * rat)), max(1, int(im.height * rat))), Image.Resampling.LANCZOS)
                    char_layer.alpha_composite(rs, (cx - rs.width // 2, desk_y - rs.height + int(12 * sf)))
                else:
                    draw_vector_char(d, cx, desk_y, sf, pid, ex, False)
        else:
            pid = sc["personaje1"]
            if pid in custom_pngs:
                im = custom_pngs[pid]
                rat = min(int(560 * sf) / im.width, int(690 * sf) / im.height)
                rs = im.resize((max(1, int(im.width * rat)), max(1, int(im.height * rat))), Image.Resampling.LANCZOS)
                char_layer.alpha_composite(rs, (w // 2 - rs.width // 2, desk_y - rs.height + int(12 * sf)))
            else:
                draw_vector_char(d, w // 2, desk_y, sf, pid, sc["expr1"], True)
        sc_z = 1.0 + 0.05 * prog
        nw, nh = int(w * sc_z), int(h * sc_z)
        crop_c = char_layer.resize((nw, nh), Image.Resampling.BILINEAR).crop(((nw - w) // 2, (nh - h) // 2, (nw - w) // 2 + w, (nh - h) // 2 + h))
        frame = Image.alpha_composite(frame, crop_c)

    draw_effect(frame, w, h, sc["efecto"], prog, t_g, sc.get("badge", ""), int(sc.get("numero", 3)), f_badge, f_num, f_sym)
    return frame


def generate_video(
    scenes: List[Dict], scene_audios: List[Optional[Tuple[str, bytes]]],
    full_audio: Optional[Tuple[str, bytes, List[dict]]],
    scene_imgs: List[Optional[Image.Image]], custom_pngs: Dict[str, Image.Image],
    framing: str, voice_id: str, rate_str: str, w: int, h: int, fps: int,
    sfx_on: bool, music_bytes: Optional[bytes], music_ext: str, music_vol: float,
    out_path: str, progress_cb
) -> None:
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    sf = w / float(BASE_W)
    f_reg = find_font(int(58 * sf), bold=False)
    f_bold = find_font(int(60 * sf), bold=True)
    f_badge = find_font(int(40 * sf), bold=True)
    f_num = find_font(int(120 * sf), bold=True)
    f_sym = find_font(int(110 * sf), bold=True)

    with tempfile.TemporaryDirectory() as tmp:
        narration_wav = os.path.join(tmp, "narration.wav")
        sr = 44100
        sfx_pop, sfx_tick = make_sfx_pop(sr), make_sfx_tick(sr)
        scene_meta = []
        all_words: List[Tuple[float, float, str]] = []

        if full_audio is not None:
            fn, fbytes, w_words = full_audio
            raw_p = os.path.join(tmp, f"full_{fn}")
            with open(raw_p, "wb") as f:
                f.write(fbytes)
            total_dur = audio_to_wav_and_dur(ffmpeg_exe, raw_p, narration_wav)
            for idx, sc in enumerate(scenes):
                st_s = float(sc.get("start_sec", idx * (total_dur / len(scenes))))
                en_s = float(sc.get("end_sec", (idx + 1) * (total_dur / len(scenes))))
                scene_meta.append((st_s, en_s, sc, scene_imgs[idx]))
            for wd in w_words:
                all_words.append((float(wd["start"]), float(wd["end"]), str(wd["word"]).strip()))
            if not all_words:
                for st_s, en_s, sc, _ in scene_meta:
                    all_words.extend(align_words(sc["texto"], [], en_s - st_s, st_s))
            cur_t = total_dur
        else:
            pad_len = int(0.18 * sr)
            cur_t = 0.0
            pcm_arrays = []
            for i, sc in enumerate(scenes):
                progress_cb(0.05 + 0.22 * (i / max(1, len(scenes))), f"Procesando audio escena {i + 1}/{len(scenes)}...")
                wav_p = os.path.join(tmp, f"s_{i}.wav")
                if scene_audios[i] is not None:
                    aname, abytes = scene_audios[i]
                    rp = os.path.join(tmp, f"ext_{i}_{aname}")
                    with open(rp, "wb") as ef:
                        ef.write(abytes)
                    dur = audio_to_wav_and_dur(ffmpeg_exe, rp, wav_p)
                    wb = []
                else:
                    mp3_p = os.path.join(tmp, f"tts_{i}.mp3")
                    wb = run_tts(sc["texto"], voice_id, rate_str, mp3_p)
                    dur = audio_to_wav_and_dur(ffmpeg_exe, mp3_p, wav_p)

                with wave.open(wav_p, "rb") as wf:
                    arr = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
                arr_p = np.concatenate([arr, np.zeros(pad_len, dtype=np.float32)])
                if sfx_on:
                    if sc.get("badge", "").strip() and len(arr_p) > len(sfx_pop) + 2200:
                        arr_p[2200 : 2200 + len(sfx_pop)] += sfx_pop
                    if sc.get("efecto") == "contador":
                        nc = max(1, int(sc.get("numero", 3)))
                        for k in range(nc):
                            pos = int(k * (dur / nc) * sr)
                            if pos + len(sfx_tick) < len(arr_p):
                                arr_p[pos : pos + len(sfx_tick)] += sfx_tick
                pcm_arrays.append(np.clip(arr_p * 32767.0, -32768, 32767).astype(np.int16))
                sdur = len(arr_p) / float(sr)
                all_words.extend(align_words(sc["texto"], wb, dur, cur_t))
                scene_meta.append((cur_t, cur_t + sdur, sc, scene_imgs[i]))
                cur_t += sdur

            with wave.open(narration_wav, "wb") as ow:
                ow.setnchannels(1); ow.setsampwidth(2); ow.setframerate(sr)
                ow.writeframes(np.concatenate(pcm_arrays).tobytes())

        sub_chunks = [all_words[i : i + 4] for i in range(0, len(all_words), 4)]
        bg_vec = build_default_bg(w, h)

        # Preparar assets IA en memoria una sola vez
        ai_prepared: Dict[int, Tuple[Image.Image, Image.Image]] = {}
        for idx, (_, _, sc, im) in enumerate(scene_meta):
            if sc["visual_mode"] in ("ia_flux", "imagen_subida") and im is not None:
                ai_prepared[idx] = prepare_ai_scene_assets(im, w, h, framing)

        music_path = None
        if music_bytes:
            music_path = os.path.join(tmp, f"bg.{music_ext}")
            with open(music_path, "wb") as mf:
                mf.write(music_bytes)

        cmd = [ffmpeg_exe, "-y", "-f", "rawvideo", "-vcodec", "rawvideo", "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(fps), "-i", "-", "-i", narration_wav]
        if music_path:
            cmd += ["-stream_loop", "-1", "-i", music_path, "-filter_complex", f"[1:a]volume=1.0[v];[2:a]volume={music_vol:.2f}[m];[v][m]amix=inputs=2:duration=first:dropout_transition=2[aout]", "-map", "0:v:0", "-map", "[aout]"]
        else:
            cmd += ["-map", "0:v:0", "-map", "1:a:0"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "19", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out_path]

        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        total_frames = max(1, int(math.ceil(cur_t * fps)))
        prev_frame: Optional[Image.Image] = None
        last_sc_idx = -1
        xfade_left = 0

        try:
            for f_idx in range(total_frames):
                t_g = f_idx / float(fps)
                if f_idx % 12 == 0:
                    progress_cb(0.30 + 0.68 * (f_idx / total_frames), f"Renderizando video ({int(100 * f_idx / total_frames)}%)...")

                sc_idx = len(scene_meta) - 1
                for i_m, (st_t, en_t, _, _) in enumerate(scene_meta):
                    if st_t <= t_g < en_t:
                        sc_idx = i_m
                        break

                s_start, s_end, sc, im = scene_meta[sc_idx]
                if sc_idx != last_sc_idx and last_sc_idx != -1:
                    xfade_left = 6
                last_sc_idx = sc_idx

                prog = min(1.0, max(0.0, (t_g - s_start) / max(0.01, s_end - s_start)))
                if sc_idx in ai_prepared:
                    bg_ai, fg_ai = ai_prepared[sc_idx]
                    frame = composite_ai_frame(bg_ai, fg_ai, w, h, framing, sc["movimiento"], prog)
                    draw_effect(frame, w, h, sc["efecto"], prog, t_g, sc.get("badge", ""), int(sc.get("numero", 3)), f_badge, f_num, f_sym)
                else:
                    frame = render_scene_frame(sc, w, h, prog, t_g, framing, im, custom_pngs, bg_vec, f_badge, f_num, f_sym)

                if xfade_left > 0 and prev_frame is not None:
                    alpha = 1.0 - (xfade_left / 6.0)
                    frame = Image.blend(prev_frame, frame, alpha)
                    xfade_left -= 1

                prev_frame = frame.copy()
                draw_subtitles(frame, w, h, sub_chunks, t_g, f_reg, f_bold)
                proc.stdin.write(frame.convert("RGB").tobytes())
        finally:
            if proc.stdin:
                proc.stdin.close()
            proc.wait()

    progress_cb(1.0, "¡Video listo!")


# =============================================================================
# INTERFAZ STREAMLIT (CON IA POR PROMPTS + AUDIO COMPLETO WHISPER)
# =============================================================================
st.set_page_config(page_title="Estudio Reels 2D con IA", layout="wide")
st.title("Estudio de Reels 2D con Prompts e IA (100% Gratis)")
st.caption("Crea guiones e ilustraciones 2D desde 1 prompt · Transcribe audios largos · Personajes 2D y PNG · Subtítulos karaoke.")

if "scenes" not in st.session_state:
    st.session_state.scenes = [dict(s) for s in DEFAULT_SCENES]
if "scene_ver" not in st.session_state:
    st.session_state.scene_ver = 0
if "expand_all" not in st.session_state:
    st.session_state.expand_all = False
if "ai_images" not in st.session_state:
    st.session_state.ai_images = {}
if "full_audio_data" not in st.session_state:
    st.session_state.full_audio_data = None

with st.sidebar:
    st.header("Claves API Gratis")
    with st.expander("Configurar Groq + Cloudflare", expanded=not bool(get_secret("GROQ_API_KEY"))):
        groq_key = st.text_input("Groq API Key (gsk_...)", value=get_secret("GROQ_API_KEY"), type="password")
        cf_acc = st.text_input("Cloudflare Account ID", value=get_secret("CF_ACCOUNT_ID"))
        cf_tok = st.text_input("Cloudflare API Token", value=get_secret("CF_API_TOKEN"), type="password")

    st.divider()
    st.header("Estilo y Video")
    art_style_name = st.selectbox("Estilo de ilustración IA", list(ART_STYLES.keys()), index=0)
    framing = st.selectbox("Encuadre de imágenes", ["Tarjeta flotante 2D", "Pantalla completa"], index=0)
    res_opt = st.selectbox("Calidad", ["720×1280 (Rápido)", "1080×1920 (Full HD)"], index=0)
    out_w, out_h = (720, 1280) if res_opt.startswith("720") else (1080, 1920)
    fps = st.selectbox("FPS", [24, 30], index=0)
    voice_label = st.selectbox("Voz automática", list(VOICES.keys()), index=0)
    rate_val = st.slider("Velocidad de voz (%)", -15, 30, 8)
    rate_str = f"{rate_val:+d}%"
    sfx_on = st.checkbox("Efectos de sonido (pop / tick)", value=True)
    music_file = st.file_uploader("Música de fondo opcional", type=["mp3", "wav", "m4a", "ogg"])
    music_vol = st.slider("Volumen música", 0.04, 0.35, 0.12)

    st.divider()
    st.subheader("Personajes PNG propios")
    uploaded_pngs = st.file_uploader("Sube PNGs transparentes", type=["png"], accept_multiple_files=True)
    custom_pngs: Dict[str, Image.Image] = {}
    if uploaded_pngs:
        for uf in uploaded_pngs:
            try:
                custom_pngs[f"PNG:{uf.name}"] = Image.open(uf).convert("RGBA")
            except Exception:
                pass

    st.divider()
    st.subheader("Guion JSON")
    json_in = st.text_area("Pega un JSON aquí", height=95)
    c_j1, c_j2 = st.columns(2)
    with c_j1:
        if st.button("Cargar JSON", use_container_width=True) and json_in.strip():
            try:
                loaded = json.loads(json_in)
                if isinstance(loaded, dict) and "scenes" in loaded:
                    loaded = loaded["scenes"]
                if isinstance(loaded, list) and loaded:
                    valid_ids = list(CHARACTERS.keys()) + list(custom_pngs.keys())
                    st.session_state.scenes = [normalize_scene(x, valid_ids) for x in loaded]
                    st.session_state.full_audio_data = None
                    st.session_state.scene_ver += 1
                    st.rerun()
            except Exception as e:
                st.error(f"JSON inválido: {e}")
    with c_j2:
        st.download_button("Exportar JSON", json.dumps(st.session_state.scenes, ensure_ascii=False, indent=2), "guion_reel.json", "application/json", use_container_width=True)

# =============================================================================
# CREADOR AUTOMÁTICO CON 1 PROMPT O AUDIO COMPLETO
# =============================================================================
tab_prompt, tab_audio = st.tabs(["✨ Crear todo desde 1 Prompt (IA)", "🎙️ Subir 1 Audio Completo (Whisper IA)"])

with tab_prompt:
    c_p1, c_p2 = st.columns([3, 1])
    with c_p1:
        topic_prompt = st.text_area("Describe el video que quieres hacer:", placeholder="Ej: Un Reel explicando por qué sobrepensamos de noche y cómo dormir mejor en 3 pasos, estilo emotivo y dinámico.", height=75)
    with c_p2:
        num_sc = st.number_input("Nº de escenas", 3, 12, 5)
        gen_imgs_auto = st.checkbox("Generar imágenes IA de una vez", value=True)
    if st.button("🪄 GENERAR GUION + ESCENAS CON IA", type="primary", use_container_width=True):
        if not groq_key:
            st.error("Primero pega tu **Groq API Key** en el menú izquierdo.")
        elif not topic_prompt.strip():
            st.error("Escribe de qué trata tu video.")
        else:
            with st.spinner("Creando guion y prompts con Groq..."):
                raw_scenes = groq_generate_storyboard(groq_key, topic_prompt, art_style_name, int(num_sc))
                valid_ids = list(CHARACTERS.keys()) + list(custom_pngs.keys())
                st.session_state.scenes = [normalize_scene(x, valid_ids) for x in raw_scenes]
                st.session_state.full_audio_data = None
                st.session_state.ai_images = {}
                st.session_state.scene_ver += 1
            if gen_imgs_auto and cf_acc and cf_tok:
                pb = st.progress(0.0, text="Dibujando ilustraciones 2D con FLUX...")
                for i, sc in enumerate(st.session_state.scenes):
                    pb.progress((i + 0.5) / len(st.session_state.scenes), text=f"Ilustración {i+1}/{len(st.session_state.scenes)}...")
                    im = cloudflare_generate_image(cf_acc, cf_tok, sc["prompt_imagen"], ART_STYLES[art_style_name])
                    st.session_state.ai_images[sc["prompt_imagen"]] = im
                pb.progress(1.0, text="¡Ilustraciones listas!")
            elif gen_imgs_auto:
                st.warning("Guion creado. Para generar imágenes automáticas falta poner **Cloudflare Account ID y Token** a la izquierda.")
            st.rerun()

with tab_audio:
    st.caption("Graba tu voz completa en el teléfono, súbela aquí y Groq Whisper la transcribe y arma las escenas con tiempos exactos.")
    full_aud_file = st.file_uploader("Audio completo (mp3 / m4a / wav / ogg)", type=["mp3", "wav", "m4a", "ogg", "aac"])
    if st.button("🎙️ TRANSCRIBIR Y CREAR ESCENAS", use_container_width=True):
        if not groq_key:
            st.error("Falta tu **Groq API Key** en el menú izquierdo.")
        elif not full_aud_file:
            st.error("Sube primero un archivo de audio.")
        else:
            with st.spinner("Transcribiendo con Whisper y armando escenas..."):
                ab = full_aud_file.read()
                tr = groq_transcribe_full_audio(groq_key, ab, full_aud_file.name, "es")
                segs = tr.get("segments", [])
                words = tr.get("words", [])
                if not segs:
                    st.error("No se detectaron frases claras en el audio.")
                else:
                    enriched = groq_enrich_transcribed_segments(groq_key, segs, art_style_name)
                    valid_ids = list(CHARACTERS.keys()) + list(custom_pngs.keys())
                    st.session_state.scenes = [normalize_scene(x, valid_ids) for x in enriched]
                    st.session_state.full_audio_data = (full_aud_file.name, ab, words)
                    st.session_state.scene_ver += 1
                    st.success(f"¡Audio transcrito en {len(st.session_state.scenes)} escenas sincronizadas!")
                    if cf_acc and cf_tok:
                        pb = st.progress(0.0, text="Generando ilustraciones 2D...")
                        for i, sc in enumerate(st.session_state.scenes):
                            pb.progress((i + 0.5) / len(st.session_state.scenes), text=f"Ilustración {i+1}/{len(st.session_state.scenes)}...")
                            st.session_state.ai_images[sc["prompt_imagen"]] = cloudflare_generate_image(cf_acc, cf_tok, sc["prompt_imagen"], ART_STYLES[art_style_name])
                    st.rerun()

if st.session_state.full_audio_data is not None:
    st.info(f"🎙️ Modo audio completo activo (`{st.session_state.full_audio_data[0]}`).")
    if st.button("Volver a voz por escena (quitar audio completo)"):
        st.session_state.full_audio_data = None
        st.rerun()

st.divider()
c_t1, c_t2, c_t3 = st.columns(3)
with c_t1:
    if st.button("Expandir todas", use_container_width=True):
        st.session_state.expand_all = True; st.rerun()
with c_t2:
    if st.button("Contraer todas", use_container_width=True):
        st.session_state.expand_all = False; st.rerun()
with c_t3:
    if st.button("Generar imágenes faltantes", use_container_width=True):
        if not (cf_acc and cf_tok):
            st.error("Falta Cloudflare Account ID y Token en el menú izquierdo.")
        else:
            pb = st.progress(0.0, text="Generando imágenes con FLUX...")
            for i, sc in enumerate(st.session_state.scenes):
                if sc.get("visual_mode") == "ia_flux" and sc["prompt_imagen"] not in st.session_state.ai_images:
                    pb.progress((i + 0.5) / len(st.session_state.scenes), text=f"Ilustración {i+1}/{len(st.session_state.scenes)}...")
                    st.session_state.ai_images[sc["prompt_imagen"]] = cloudflare_generate_image(cf_acc, cf_tok, sc["prompt_imagen"], ART_STYLES[art_style_name])
            st.rerun()

ver = st.session_state.scene_ver
all_char_ids = list(CHARACTERS.keys()) + list(custom_pngs.keys())
updated_scenes: List[Dict] = []
scene_audios: List[Optional[Tuple[str, bytes]]] = []
scene_imgs: List[Optional[Image.Image]] = []
delete_idx: Optional[int] = None

def char_label(cid: str) -> str:
    return CHARACTERS[cid]["label"] if cid in CHARACTERS else cid

for idx, sc in enumerate(st.session_state.scenes):
    sc_n = normalize_scene(sc, all_char_ids)
    has_img = (sc_n["visual_mode"] == "ia_flux" and sc_n["prompt_imagen"] in st.session_state.ai_images)
    badge_st = "🖼️" if has_img else ("👤" if sc_n["visual_mode"] == "personajes" else "⏳")
    with st.expander(f"Escena {idx + 1} {badge_st}: {sc_n['texto'][:42]}...", expanded=st.session_state.expand_all):
        texto = st.text_area("Texto / Subtítulos", sc_n["texto"], key=f"txt_{ver}_{idx}", height=68)
        c1, c2 = st.columns([2, 1])
        with c1:
            vm = st.selectbox("Modo visual", ["ia_flux", "personajes", "imagen_subida"], index=["ia_flux", "personajes", "imagen_subida"].index(sc_n["visual_mode"]), key=f"vm_{ver}_{idx}")
            badge = st.text_input("Etiqueta (✓ verde | ★ dorado | ✕ rojo)", sc_n["badge"], key=f"bdg_{ver}_{idx}")
        with c2:
            efecto = st.selectbox("Efecto neón", EFFECTS, index=EFFECTS.index(sc_n["efecto"]), key=f"ef_{ver}_{idx}")
            mv = st.selectbox("Movimiento cámara", MOTIONS, index=MOTIONS.index(sc_n["movimiento"]), key=f"mv_{ver}_{idx}")
            numero = st.number_input("Número", 1, 10, sc_n["numero"], key=f"num_{ver}_{idx}") if efecto == "contador" else sc_n["numero"]

        sc_img_obj: Optional[Image.Image] = None
        prompt_im = sc_n["prompt_imagen"]
        disp, p1, e1, p2, e2 = sc_n["disposicion"], sc_n["personaje1"], sc_n["expr1"], sc_n["personaje2"], sc_n["expr2"]

        if vm == "ia_flux":
            prompt_im = st.text_area("Prompt visual (en inglés para mejor calidad)", sc_n["prompt_imagen"], key=f"prm_{ver}_{idx}", height=68)
            sc_img_obj = st.session_state.ai_images.get(prompt_im)
            cg1, cg2 = st.columns([1, 1])
            with cg1:
                if st.button("🎨 Generar / Regenerar imagen", key=f"genim_{ver}_{idx}", use_container_width=True):
                    if not (cf_acc and cf_tok):
                        st.error("Pon tus credenciales de Cloudflare a la izquierda.")
                    else:
                        with st.spinner("Dibujando con FLUX..."):
                            im = cloudflare_generate_image(cf_acc, cf_tok, prompt_im, ART_STYLES[art_style_name])
                            st.session_state.ai_images[prompt_im] = im
                            st.rerun()
            with cg2:
                if sc_img_obj is not None:
                    st.image(sc_img_obj, width=150)
        elif vm == "imagen_subida":
            up_im = st.file_uploader("Sube imagen para esta escena", type=["png", "jpg", "jpeg", "webp"], key=f"upim_{ver}_{idx}")
            if up_im:
                sc_img_obj = Image.open(up_im).convert("RGBA")
                st.image(sc_img_obj, width=150)
        else:
            ca, cb = st.columns(2)
            with ca:
                disp = st.selectbox("Disposición", ["dos", "uno"], index=["dos", "uno"].index(sc_n["disposicion"]), key=f"dsp_{ver}_{idx}")
                p1 = st.selectbox("Personaje 1", all_char_ids, index=all_char_ids.index(sc_n["personaje1"]), format_func=char_label, key=f"p1_{ver}_{idx}")
                e1 = st.selectbox("Expresión 1", EXPRESSIONS, index=EXPRESSIONS.index(sc_n["expr1"]), key=f"e1_{ver}_{idx}")
            with cb:
                if disp == "dos":
                    p2 = st.selectbox("Personaje 2", all_char_ids, index=all_char_ids.index(sc_n["personaje2"]), format_func=char_label, key=f"p2_{ver}_{idx}")
                    e2 = st.selectbox("Expresión 2", EXPRESSIONS, index=EXPRESSIONS.index(sc_n["expr2"]), key=f"e2_{ver}_{idx}")

        if st.session_state.full_audio_data is None:
            ext_a = st.file_uploader("Audio propio opcional para esta escena", type=["mp3", "wav", "m4a", "ogg", "aac"], key=f"aud_{ver}_{idx}")
            scene_audios.append((ext_a.name, ext_a.read()) if ext_a else None)
        else:
            scene_audios.append(None)

        cur_sc = {
            "texto": texto, "visual_mode": vm, "prompt_imagen": prompt_im, "movimiento": mv,
            "efecto": efecto, "badge": badge, "numero": int(numero),
            "disposicion": disp, "personaje1": p1, "expr1": e1, "personaje2": p2, "expr2": e2,
        }
        if "start_sec" in sc_n:
            cur_sc["start_sec"], cur_sc["end_sec"] = sc_n["start_sec"], sc_n["end_sec"]
        updated_scenes.append(cur_sc)
        scene_imgs.append(sc_img_obj)

        cp, cd = st.columns([2, 1])
        with cp:
            if st.button("👁️ Vista previa", key=f"prev_{ver}_{idx}", use_container_width=True):
                bgv = build_default_bg(540, 960)
                f_b = find_font(20, True); f_n = find_font(60, True); f_s = find_font(55, True)
                fr = render_scene_frame(cur_sc, 540, 960, 0.35, 1.0, framing, sc_img_obj, custom_pngs, bgv, f_b, f_n, f_s)
                draw_subtitles(fr, 540, 960, [align_words(texto, [], 2.0, 0.0)[:4]], 0.3, find_font(29, False), find_font(30, True))
                st.image(fr.convert("RGB"), width=240)
        with cd:
            if len(st.session_state.scenes) > 1 and st.button("🗑️ Borrar", key=f"del_{ver}_{idx}", use_container_width=True):
                delete_idx = idx

st.session_state.scenes = updated_scenes

if delete_idx is not None:
    st.session_state.scenes.pop(delete_idx)
    st.session_state.scene_ver += 1
    st.rerun()

if st.button("➕ Agregar otra escena aquí abajo", use_container_width=True):
    st.session_state.scenes.append({
        "texto": "Nueva escena aquí.", "visual_mode": "ia_flux",
        "prompt_imagen": "Flat 2D vector illustration of a thoughtful character in a warm glowing room",
        "movimiento": "zoom_in", "efecto": "ninguno", "badge": "", "numero": 3,
        "disposicion": "dos", "personaje1": "mujer_morena", "expr1": "neutro", "personaje2": "hombre_moreno", "expr2": "neutro",
    })
    st.session_state.scene_ver += 1
    st.rerun()

st.divider()
if st.button("🎬 GENERAR VIDEO MP4", type="primary", use_container_width=True):
    valid_idx = [i for i, s in enumerate(st.session_state.scenes) if s["texto"].strip()]
    if not valid_idx:
        st.error("Escribe texto al menos en una escena.")
    else:
        v_scenes = [st.session_state.scenes[i] for i in valid_idx]
        v_audios = [scene_audios[i] for i in valid_idx]
        v_imgs = [scene_imgs[i] for i in valid_idx]

        # Generar automáticamente cualquier imagen IA que falte antes de renderizar
        missing = [i for i, s in enumerate(v_scenes) if s["visual_mode"] == "ia_flux" and v_imgs[i] is None]
        if missing and cf_acc and cf_tok:
            pbi = st.progress(0.0, text="Generando ilustraciones faltantes con FLUX...")
            for k, i_m in enumerate(missing):
                pbi.progress((k + 0.5) / len(missing), text=f"Ilustración {k+1}/{len(missing)}...")
                im = cloudflare_generate_image(cf_acc, cf_tok, v_scenes[i_m]["prompt_imagen"], ART_STYLES[art_style_name])
                st.session_state.ai_images[v_scenes[i_m]["prompt_imagen"]] = im
                v_imgs[i_m] = im

        pbar = st.progress(0.0, text="Iniciando...")
        out_mp4 = os.path.abspath("reel_ia_2d.mp4")
        m_bytes = music_file.read() if music_file else None
        m_ext = music_file.name.split(".")[-1].lower() if music_file else "mp3"
        generate_video(
            v_scenes, v_audios, st.session_state.full_audio_data, v_imgs, custom_pngs,
            framing, VOICES[voice_label], rate_str, out_w, out_h, fps,
            sfx_on, m_bytes, m_ext, music_vol, out_mp4,
            lambda p, msg: pbar.progress(min(1.0, p), text=msg),
        )
        st.success("¡Video creado!")
        st.video(out_mp4)
        with open(out_mp4, "rb") as vf:
            st.download_button("⬇️ Descargar Reel MP4", vf, file_name="reel_ia_2d.mp4", mime="video/mp4", use_container_width=True)
