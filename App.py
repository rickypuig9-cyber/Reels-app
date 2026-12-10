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

W, H = 1080, 1920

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

DEFAULT_SCENES = [
    {
        "texto": "Si tu pareja con TDAH te interrumpe a mitad de una frase,",
        "enfoque": "pareja",
        "expr_mujer": "sorprendido",
        "expr_hombre": "sorprendido",
        "efecto": "burbuja",
        "badge": "",
        "numero": 5,
    },
    {
        "texto": "no siempre es falta de respeto.",
        "enfoque": "mujer",
        "expr_mujer": "enojado",
        "expr_hombre": "neutro",
        "efecto": "ondas",
        "badge": "✕ Falta de respeto",
        "numero": 5,
    },
    {
        "texto": "Muchas veces siente que esa idea tiene cinco segundos de vida,",
        "enfoque": "pareja",
        "expr_mujer": "neutro",
        "expr_hombre": "sorprendido",
        "efecto": "contador",
        "badge": "",
        "numero": 5,
    },
    {
        "texto": "y la dice rápido porque de verdad le importa lo que dices.",
        "enfoque": "hombre",
        "expr_mujer": "feliz",
        "expr_hombre": "feliz",
        "efecto": "corazon",
        "badge": "",
        "numero": 3,
    },
]


def find_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/calibrib.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/Library/Fonts/Arial Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/calibri.ttf",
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


def mp3_to_wav_and_duration(ffmpeg_exe: str, mp3_path: str, wav_path: str) -> float:
    subprocess.run(
        [ffmpeg_exe, "-y", "-i", mp3_path, "-ar", "44100", "-ac", "1", wav_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    with wave.open(wav_path, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def build_background() -> Image.Image:
    # Gradiente oscuro cálido / violeta + bokeh suave + mesa de madera con tazas
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]

    r = (18 + 38 * np.exp(-((x - 0.5) ** 2 + (y - 0.52) ** 2) * 3.8)).clip(0, 255)
    g = (15 + 24 * np.exp(-((x - 0.5) ** 2 + (y - 0.52) ** 2) * 4.2)).clip(0, 255)
    b = (26 + 44 * np.exp(-((x - 0.65) ** 2 + (y - 0.45) ** 2) * 3.0)).clip(0, 255)

    arr = np.stack([r, g, b], axis=-1).astype(np.uint8)
    bg = Image.fromarray(arr, mode="RGB").convert("RGBA")

    # Marco suave de fondo y luces bokeh
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rounded_rectangle([85, 480, W - 85, 1380], radius=45, outline=(255, 255, 255, 22), width=4)
    for bx, by, br, col in [
        (260, 720, 90, (255, 195, 130, 26)),
        (810, 640, 110, (190, 160, 255, 24)),
        (680, 960, 70, (255, 180, 140, 22)),
        (330, 1060, 65, (140, 210, 255, 20)),
    ]:
        od.ellipse([bx - br, by - br, bx + br, by + br], fill=col)
    overlay = overlay.filter(ImageFilter.GaussianBlur(18))
    bg = Image.alpha_composite(bg, overlay)

    # Mesa inferior estilo madera
    desk = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(desk)
    dd.rectangle([0, 1445, W, 1465], fill=(125, 80, 48, 255))
    dd.rectangle([0, 1465, W, H], fill=(84, 50, 28, 255))
    for ly in range(1485, H, 38):
        dd.line([0, ly, W, ly], fill=(64, 36, 18, 120), width=3)

    # Dos tazas sobre la mesa
    for mx in (190, 810):
        dd.rounded_rectangle([mx + 56, 1405, mx + 82, 1442], radius=10, outline=(215, 215, 215, 255), width=7)
        dd.rounded_rectangle([mx, 1388, mx + 64, 1456], radius=12, fill=(225, 225, 225, 255))
        dd.rectangle([mx + 42, 1388, mx + 64, 1456], fill=(175, 175, 175, 255))
    return Image.alpha_composite(bg, desk)


def draw_person(draw: ImageDraw.ImageDraw, cx: int, cy: int, is_woman: bool, expr: str) -> None:
    skin = (240, 200, 178, 255)
    skin_shadow = (212, 168, 145, 255)
    shirt = (122, 42, 68, 255) if is_woman else (42, 92, 136, 255)
    shirt_light = (150, 62, 90, 255) if is_woman else (68, 122, 168, 255)
    hair = (34, 30, 32, 255)

    # Cabello trasero mujer
    if is_woman:
        draw.rounded_rectangle([cx - 115, cy - 195, cx + 115, cy + 95], radius=95, fill=hair)

    # Hombros / cuerpo
    draw.pieslice([cx - 210, cy + 55, cx + 210, cy + 520], 180, 360, fill=shirt)
    draw.arc([cx - 80, cy + 75, cx + 80, cy + 165], 0, 180, fill=shirt_light, width=6)

    # Cuello
    draw.rounded_rectangle([cx - 32, cy - 10, cx + 32, cy + 95], radius=18, fill=skin_shadow)

    # Orejas
    draw.ellipse([cx - 106, cy - 115, cx - 70, cy - 60], fill=skin_shadow)
    draw.ellipse([cx + 70, cy - 115, cx + 106, cy - 60], fill=skin_shadow)

    # Cabeza
    draw.ellipse([cx - 92, cy - 205, cx + 92, cy + 5], fill=skin)

    # Cabello superior
    draw.pieslice([cx - 95, cy - 212, cx + 95, cy - 75], 180, 360, fill=hair)
    draw.arc([cx - 60, cy - 192, cx + 60, cy - 155], 190, 350, fill=(85, 80, 82, 140), width=7)

    # Rubor mejillas
    draw.ellipse([cx - 68, cy - 72, cx - 32, cy - 48], fill=(235, 148, 136, 110))
    draw.ellipse([cx + 32, cy - 72, cx + 68, cy - 48], fill=(235, 148, 136, 110))

    # Nariz
    draw.arc([cx - 8, cy - 95, cx + 10, cy - 58], 270, 90, fill=(185, 138, 118, 255), width=4)

    # Ojos
    for ex in (cx - 36, cx + 36):
        draw.ellipse([ex - 11, cy - 122, ex + 11, cy - 96], fill=(28, 26, 28, 255))
        draw.ellipse([ex - 6, cy - 118, ex, cy - 112], fill=(255, 255, 255, 230))

    # Cejas según expresión
    if expr == "enojado":
        draw.line([cx - 56, cy - 144, cx - 18, cy - 128], fill=hair, width=7)
        draw.line([cx + 56, cy - 144, cx + 18, cy - 128], fill=hair, width=7)
    elif expr == "sorprendido":
        draw.arc([cx - 56, cy - 154, cx - 16, cy - 130], 190, 350, fill=hair, width=6)
        draw.arc([cx + 16, cy - 154, cx + 56, cy - 130], 190, 350, fill=hair, width=6)
    else:
        draw.arc([cx - 55, cy - 146, cx - 17, cy - 128], 190, 350, fill=hair, width=6)
        draw.arc([cx + 17, cy - 146, cx + 55, cy - 128], 190, 350, fill=hair, width=6)

    # Boca según expresión
    if expr == "sorprendido":
        draw.ellipse([cx - 14, cy - 46, cx + 14, cy - 18], fill=(95, 42, 42, 255))
    elif expr == "enojado":
        draw.arc([cx - 26, cy - 38, cx + 26, cy - 12], 195, 345, fill=(95, 42, 42, 255), width=6)
    elif expr == "feliz":
        draw.arc([cx - 28, cy - 52, cx + 28, cy - 18], 15, 165, fill=(95, 42, 42, 255), width=6)
    else:
        draw.arc([cx - 22, cy - 42, cx + 22, cy - 22], 15, 165, fill=(135, 80, 75, 255), width=5)


def build_character_layer(enfoque: str, expr_m: str, expr_h: str) -> Image.Image:
    # Dibujado 2x para bordes suaves
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if enfoque == "pareja":
        draw_person(d, 315, 1135, True, expr_m)
        draw_person(d, 765, 1135, False, expr_h)
    elif enfoque == "mujer":
        draw_person(d, 540, 1110, True, expr_m)
    else:
        draw_person(d, 540, 1110, False, expr_h)
    return layer


def draw_effect(
    canvas: Image.Image,
    efecto: str,
    progress: float,
    t_scene: float,
    dur_scene: float,
    badge: str,
    numero: int,
    font_badge: ImageFont.FreeTypeFont,
    font_num: ImageFont.FreeTypeFont,
) -> None:
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    if efecto == "burbuja":
        bx = int(540 + 45 * math.sin(progress * math.pi * 2))
        by = int(780 - 25 * math.cos(progress * math.pi * 2))
        r = 115
        d.ellipse([bx - r, by - r, bx + r, by + r], fill=(180, 225, 255, 38), outline=(230, 200, 255, 175), width=6)
        d.ellipse([bx - 35, by - 35, bx + 35, by + 35], fill=(255, 250, 220, 150))
        d.arc([bx - r + 18, by - r + 18, bx + r - 18, by + r - 18], 200, 270, fill=(255, 255, 255, 210), width=8)

    elif efecto == "ondas":
        # Ondas neón + barra diagonal rosa
        pts1 = [(330 + k * 8, int(1025 + 16 * math.sin(k * 0.45 + progress * 8))) for k in range(32)]
        pts2 = [(610 + k * 8, int(1070 + 14 * math.cos(k * 0.45 + progress * 8))) for k in range(30)]
        d.line(pts1, fill=(145, 240, 255, 220), width=8)
        d.line(pts2, fill=(255, 120, 170, 220), width=8)
        d.line([590, 820, 510, 1190], fill=(255, 110, 165, 240), width=10)

    elif efecto == "rayos":
        cx, cy = 540, 1020
        for i in range(22):
            ang = (i * (2 * math.pi / 22)) + progress * 0.6
            r1 = 160 + (i % 3) * 40
            r2 = 520 + (i % 2) * 140
            col = (255, 235, 160, 150) if i % 2 == 0 else (160, 230, 255, 130)
            d.line([cx + math.cos(ang) * r1, cy + math.sin(ang) * r1, cx + math.cos(ang) * r2, cy + math.sin(ang) * r2], fill=col, width=5)

    elif efecto == "corazon":
        cx, cy = 540, 1275
        sc = 1.0 + 0.08 * math.sin(progress * math.pi * 6)
        r = int(58 * sc)
        d.ellipse([cx - r - int(32 * sc), cy - r, cx + int(8 * sc), cy + int(22 * sc)], fill=(245, 45, 85, 240))
        d.ellipse([cx - int(8 * sc), cy - r, cx + r + int(32 * sc), cy + int(22 * sc)], fill=(245, 45, 85, 240))
        d.polygon([(cx - r - int(28 * sc), cy - int(6 * sc)), (cx + r + int(28 * sc), cy - int(6 * sc)), (cx, cy + int(115 * sc))], fill=(245, 45, 85, 240))

    elif efecto == "contador":
        cx, cy, r = 540, 820, 155
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(40, 35, 55, 165), outline=(120, 210, 235, 210), width=10)
        end_deg = -90 + int(360 * (1.0 - progress))
        d.arc([cx - r - 12, cy - r - 12, cx + r + 12, cy + r + 12], -90, end_deg, fill=(255, 105, 120, 245), width=14)
        cur_num = max(1, int(math.ceil(numero * (1.0 - progress * 0.99))))
        txt = str(cur_num)
        bb = d.textbbox((0, 0), txt, font=font_num)
        d.text((cx - (bb[2] - bb[0]) // 2, cy - (bb[3] - bb[1]) // 2 - 12), txt, font=font_num, fill=(255, 255, 255, 255))

    if badge.strip():
        bb = d.textbbox((0, 0), badge.strip(), font=font_badge)
        bw = (bb[2] - bb[0]) + 72
        bh = (bb[3] - bb[1]) + 40
        bx = 540 - bw // 2
        by = 685
        is_ok = badge.strip().startswith("✓")
        border_col = (95, 230, 165, 235) if is_ok else (255, 120, 130, 235)
        txt_col = (140, 245, 190, 255) if is_ok else (255, 155, 155, 255)
        d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh // 2, fill=(20, 16, 26, 215), outline=border_col, width=4)
        d.text((bx + 36, by + 16), badge.strip(), font=font_badge, fill=txt_col)

    canvas.alpha_composite(ov)


def build_subtitle_chunks(
    word_timings: List[Tuple[float, float, str]], max_words: int = 4
) -> List[List[Tuple[float, float, str]]]:
    chunks: List[List[Tuple[float, float, str]]] = []
    for i in range(0, len(word_timings), max_words):
        chunks.append(word_timings[i : i + max_words])
    return chunks


def draw_subtitles(
    canvas: Image.Image,
    chunks: List[List[Tuple[float, float, str]]],
    t_global: float,
    font_reg: ImageFont.FreeTypeFont,
    font_bold: ImageFont.FreeTypeFont,
) -> None:
    active_chunk = None
    for ch in chunks:
        if ch[0][0] - 0.08 <= t_global <= ch[-1][1] + 0.18:
            active_chunk = ch
            break
    if active_chunk is None:
        return

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Medir palabras y hacer salto a máximo 2 líneas si es muy ancho
    lines: List[List[Tuple[float, float, str, bool]]] = [[]]
    cur_w = 0
    space_w = 18
    for ws, we, wtxt in active_chunk:
        is_act = ws <= t_global <= we + 0.06
        f = font_bold if is_act else font_reg
        ww = d.textbbox((0, 0), wtxt, font=f)[2]
        if lines[-1] and cur_w + space_w + ww > 880:
            lines.append([])
            cur_w = 0
        lines[-1].append((ws, we, wtxt, is_act))
        cur_w += (space_w if len(lines[-1]) > 1 else 0) + ww

    y = 335
    for line in lines:
        widths = []
        for _, _, wtxt, is_act in line:
            f = font_bold if is_act else font_reg
            widths.append(d.textbbox((0, 0), wtxt, font=f)[2])
        total_w = sum(widths) + space_w * max(0, len(line) - 1)
        x = (W - total_w) // 2
        for idx, (_, _, wtxt, is_act) in enumerate(line):
            f = font_bold if is_act else font_reg
            if is_act:
                d.text((x + 2, y + 2), wtxt, font=f, fill=(0, 0, 0, 170))
                d.text((x, y), wtxt, font=f, fill=(255, 255, 255, 255))
            else:
                d.text((x + 2, y + 2), wtxt, font=f, fill=(0, 0, 0, 130))
                d.text((x, y), wtxt, font=f, fill=(165, 170, 188, 225))
            x += widths[idx] + space_w
        y += 82

    canvas.alpha_composite(ov)


def align_words(display_text: str, wb: List[Tuple[float, float, str]], dur: float, offset: float) -> List[Tuple[float, float, str]]:
    tokens = display_text.strip().split()
    if not tokens:
        return []
    if len(wb) == len(tokens):
        return [(offset + s, offset + e, tok) for (s, e, _), tok in zip(wb, tokens)]
    if wb:
        out = []
        for i, tok in enumerate(tokens):
            idx = min(len(wb) - 1, int(i * len(wb) / len(tokens)))
            s, e, _ = wb[idx]
            out.append((offset + s, offset + max(e, s + 0.12), tok))
        return out
    step = dur / len(tokens)
    return [(offset + i * step, offset + (i + 1) * step, tok) for i, tok in enumerate(tokens)]


def generate_video(
    scenes: List[Dict],
    voice_id: str,
    rate_str: str,
    fps: int,
    music_bytes: Optional[bytes],
    music_vol: float,
    out_path: str,
    progress_cb,
) -> None:
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    font_reg = find_font(62, bold=False)
    font_bold = find_font(64, bold=True)
    font_badge = find_font(40, bold=True)
    font_num = find_font(120, bold=True)

    with tempfile.TemporaryDirectory() as tmp:
        # 1) Generar voz y medir duración exacta por escena
        scene_meta = []
        all_words: List[Tuple[float, float, str]] = []
        narration_wav = os.path.join(tmp, "narration.wav")
        pad_samples = int(0.18 * 44100)
        silence = b"\x00\x00" * pad_samples

        cur_t = 0.0
        pcm_parts = []
        for i, sc in enumerate(scenes):
            progress_cb(0.05 + 0.25 * (i / max(1, len(scenes))), f"Generando voz escena {i+1}/{len(scenes)}...")
            mp3_p = os.path.join(tmp, f"s_{i}.mp3")
            wav_p = os.path.join(tmp, f"s_{i}.wav")
            wb = run_tts(sc["texto"], voice_id, rate_str, mp3_p)
            dur = mp3_to_wav_and_duration(ffmpeg_exe, mp3_p, wav_p)
            with wave.open(wav_p, "rb") as w:
                pcm_parts.append(w.readframes(w.getnframes()))
            pcm_parts.append(silence)
            scene_dur = dur + 0.18
            all_words.extend(align_words(sc["texto"], wb, dur, cur_t))
            scene_meta.append((cur_t, cur_t + scene_dur, sc))
            cur_t += scene_dur

        with wave.open(narration_wav, "wb") as out_w:
            out_w.setnchannels(1)
            out_w.setsampwidth(2)
            out_w.setframerate(44100)
            out_w.writeframes(b"".join(pcm_parts))

        sub_chunks = build_subtitle_chunks(all_words, max_words=4)
        bg_base = build_background()

        # Cachear personajes por combinación única
        char_cache: Dict[Tuple[str, str, str], Image.Image] = {}
        for _, _, sc in scene_meta:
            key = (sc["enfoque"], sc["expr_mujer"], sc["expr_hombre"])
            if key not in char_cache:
                char_cache[key] = build_character_layer(*key)

        music_path = None
        if music_bytes:
            music_path = os.path.join(tmp, "bg_music.mp3")
            with open(music_path, "wb") as mf:
                mf.write(music_bytes)

        cmd = [
            ffmpeg_exe, "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(fps), "-i", "-",
            "-i", narration_wav,
        ]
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
                if f_idx % 15 == 0:
                    progress_cb(0.30 + 0.68 * (f_idx / total_frames), f"Renderizando video ({int(100 * f_idx / total_frames)}%)...")

                s_start, s_end, sc = scene_meta[-1]
                for st_t, en_t, item in scene_meta:
                    if st_t <= t_g < en_t:
                        s_start, s_end, sc = st_t, en_t, item
                        break

                dur_s = max(0.01, s_end - s_start)
                prog = min(1.0, max(0.0, (t_g - s_start) / dur_s))

                frame = bg_base.copy()
                char_img = char_cache[(sc["enfoque"], sc["expr_mujer"], sc["expr_hombre"])]

                # Zoom suave 1.0 -> 1.05 en cada escena
                scale = 1.0 + 0.05 * prog
                nw, nh = int(W * scale), int(H * scale)
                scaled_c = char_img.resize((nw, nh), Image.Resampling.BILINEAR)
                crop_c = scaled_c.crop(((nw - W) // 2, (nh - H) // 2, (nw - W) // 2 + W, (nh - H) // 2 + H))
                frame = Image.alpha_composite(frame, crop_c)

                draw_effect(frame, sc["efecto"], prog, t_g - s_start, dur_s, sc.get("badge", ""), int(sc.get("numero", 5)), font_badge, font_num)
                draw_subtitles(frame, sub_chunks, t_g, font_reg, font_bold)

                proc.stdin.write(frame.convert("RGB").tobytes())
        finally:
            if proc.stdin:
                proc.stdin.close()
            proc.wait()

    progress_cb(1.0, "¡Video listo!")


# =============================================================================
# INTERFAZ VISUAL (STREAMLIT)
# =============================================================================
st.set_page_config(page_title="Creador de Reels 2D Gratis", layout="wide")
st.title("Creador de Reels 2D Animados (100% Gratis)")
st.caption("Estilo ilustraciones planas con expresiones, efectos neón, voz neural y subtítulos sincronizados.")

if "scenes" not in st.session_state:
    st.session_state.scenes = DEFAULT_SCENES.copy()

with st.sidebar:
    st.header("Configuración del video")
    voice_label = st.selectbox("Voz en español", list(VOICES.keys()), index=0)
    rate_val = st.slider("Velocidad de voz (%)", -15, 30, 8)
    rate_str = f"{rate_val:+d}%"
    fps = st.selectbox("Fluidez (FPS)", [24, 30], index=0)
    music_file = st.file_uploader("Música de fondo opcional (MP3/WAV)", type=["mp3", "wav"])
    music_vol = st.slider("Volumen música de fondo", 0.05, 0.35, 0.14)

    st.divider()
    st.subheader("Importar / Exportar guion JSON")
    json_in = st.text_area("Pega un guion en JSON (opcional)", height=110)
    if st.button("Cargar JSON") and json_in.strip():
        try:
            loaded = json.loads(json_in)
            if isinstance(loaded, list) and len(loaded) > 0:
                st.session_state.scenes = loaded
                st.success("Escenas cargadas.")
        except Exception as e:
            st.error(f"JSON inválido: {e}")

st.subheader("Escenas del Reel")
col_add, col_reset = st.columns([1, 1])
with col_add:
    if st.button("+ Agregar escena"):
        st.session_state.scenes.append({
            "texto": "Nueva frase aquí.",
            "enfoque": "pareja",
            "expr_mujer": "neutro",
            "expr_hombre": "neutro",
            "efecto": "ninguno",
            "badge": "",
            "numero": 3,
        })
with col_reset:
    if st.button("Restaurar ejemplo TDAH"):
        st.session_state.scenes = DEFAULT_SCENES.copy()

updated_scenes = []
for idx, sc in enumerate(st.session_state.scenes):
    with st.expander(f"Escena {idx + 1}: {sc['texto'][:48]}...", expanded=True):
        c1, c2 = st.columns([2, 1])
        with c1:
            texto = st.text_area("Texto que dirá la voz", sc["texto"], key=f"txt_{idx}", height=70)
            badge = st.text_input("Etiqueta opcional (ej: ✕ Falta de respeto | ✓ Empatía)", sc.get("badge", ""), key=f"bdg_{idx}")
        with c2:
            enfoque = st.selectbox("Cámara", ["pareja", "mujer", "hombre"], index=["pareja", "mujer", "hombre"].index(sc.get("enfoque", "pareja")), key=f"enf_{idx}")
            efecto = st.selectbox("Efecto animado", ["ninguno", "burbuja", "ondas", "rayos", "corazon", "contador"], index=["ninguno", "burbuja", "ondas", "rayos", "corazon", "contador"].index(sc.get("efecto", "ninguno")), key=f"ef_{idx}")
            expr_m = st.selectbox("Expresión mujer", ["neutro", "sorprendido", "enojado", "feliz"], index=["neutro", "sorprendido", "enojado", "feliz"].index(sc.get("expr_mujer", "neutro")), key=f"em_{idx}")
            expr_h = st.selectbox("Expresión hombre", ["neutro", "sorprendido", "enojado", "feliz"], index=["neutro", "sorprendido", "enojado", "feliz"].index(sc.get("expr_hombre", "neutro")), key=f"eh_{idx}")
            numero = st.number_input("Número contador (si efecto = contador)", 1, 10, int(sc.get("numero", 5)), key=f"num_{idx}")
        updated_scenes.append({
            "texto": texto,
            "enfoque": enfoque,
            "expr_mujer": expr_m,
            "expr_hombre": expr_h,
            "efecto": efecto,
            "badge": badge,
            "numero": numero,
        })

st.session_state.scenes = updated_scenes

st.divider()
if st.button("GENERAR VIDEO MP4", type="primary", use_container_width=True):
    valid_scenes = [s for s in st.session_state.scenes if s["texto"].strip()]
    if not valid_scenes:
        st.error("Escribe al menos una escena con texto.")
    else:
        pbar = st.progress(0.0, text="Iniciando...")
        out_mp4 = os.path.abspath("reel_generado.mp4")
        music_b = music_file.read() if music_file else None
        generate_video(
            valid_scenes,
            VOICES[voice_label],
            rate_str,
            fps,
            music_b,
            music_vol,
            out_mp4,
            lambda p, msg: pbar.progress(min(1.0, p), text=msg),
        )
        st.success("¡Video creado con éxito!")
        st.video(out_mp4)
        with open(out_mp4, "rb") as vf:
            st.download_button("Descargar Reel MP4", vf, file_name="reel_animado.mp4", mime="video/mp4", use_container_width=True)
