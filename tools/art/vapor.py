#!/usr/bin/env python3
"""ECHOSCAPE vapor skins - glitchy, vaporwave-inspired touch screens for the 7 MPC plugins.

Usage:  python3 vapor.py <sdk root> [plugin name ...]
Writes plugins/<Name>/skins/ (TUI.json, Q-Links.json, PNGs) and plugins/<Name>/gui_preview*.png.
All artwork is drawn here from code (original designs). Needs Pillow.
"""
import json
import math
import os
import random
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import pixfont

S = 2                      # supersampling factor
W, H = 1280, 628           # tab content area
FONTS = "/usr/share/fonts/truetype/google-fonts/ofl"
F_ANTON = os.path.join(FONTS, "anton", "Anton-Regular.ttf")
F_ARCHIVO = os.path.join(FONTS, "archivoblack", "ArchivoBlack-Regular.ttf")
F_MONT = os.path.join(FONTS, "montserrat", "Montserrat[wght].ttf")
F_CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
FRAMES = 61                # knob film-strip frames (0..100 % in 1.67 % steps)


# =====================================================================================================
# palettes / plugin definitions
# =====================================================================================================
def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def argb(h, a=255):
    return "%02x%s" % (a, h.lstrip("#").lower())


PAL = {
    "Aesthetica":   dict(top="#120634", bot="#ff6ec7", sun=("#fffb96", "#ff71ce"), grid="#01cdfe", a1="#ff71ce", a2="#01cdfe",
                         a3="#b967ff", text="#ffffff", win="#2a1458", winbar=("#000080", "#ff71ce"), dark="#0d0326", floor="#1c0840"),
    "Mixtape 95":   dict(top="#007b7b", bot="#00a3a3", sun=("#ffd166", "#ef476f"), grid="#9fffe0", a1="#ff8c42", a2="#ff4fa3",
                         a3="#3ad6ff", text="#000000", win="#c0c0c0", winbar=("#000080", "#1084d0"), dark="#004c4c", floor="#006060"),
    "Fatal Error":  dict(top="#050004", bot="#3a0008", sun=("#ff1744", "#4a0010"), grid="#ff1744", a1="#ff1744", a2="#00e5ff",
                         a3="#ffffff", text="#ffffff", win="#160006", winbar=("#7a0010", "#ff1744"), dark="#080003", floor="#140004"),
    "Mall Verb":    dict(top="#c9b6ff", bot="#9ff0e8", sun=("#fff3b0", "#ffafcc"), grid="#ffffff", a1="#ff7eb6", a2="#3ec1d3",
                         a3="#8a6cff", text="#2b1d4f", win="#f4efff", winbar=("#8a6cff", "#3ec1d3"), dark="#5a4a8a", floor="#ffc8dd", light=True),
    "Ghost Echoes": dict(top="#020008", bot="#22004a", sun=("#39ff14", "#0f5f2a"), grid="#39ff14", a1="#39ff14", a2="#bf00ff",
                         a3="#00ffd0", text="#d9ffd0", win="#0b0618", winbar=("#1f0040", "#39ff14"), dark="#050010", floor="#0a0020"),
    "Vox 2000":     dict(top="#04102c", bot="#3fa9ff", sun=("#e8f7ff", "#7fd6ff"), grid="#9fe8ff", a1="#00f0ff", a2="#ff4fd8",
                         a3="#c8f3ff", text="#ffffff", win="#0e2350", winbar=("#2a5cff", "#00f0ff"), dark="#071433", floor="#0a2a5e"),
    "Infinite Warp": dict(top="#0d0026", bot="#ff2a6d", sun=("#f9c80e", "#ff2a6d"), grid="#05d9e8", a1="#ff2a6d", a2="#05d9e8",
                          a3="#f9c80e", text="#ffffff", win="#1a0638", winbar=("#2b0a5e", "#ff2a6d"), dark="#0a001c", floor="#1a0033"),
}
KANA = {"Aesthetica": "エステティカ", "Mixtape 95": "ミックステープ95", "Fatal Error": "フェイタル・エラー",
        "Mall Verb": "モール・リバーブ", "Ghost Echoes": "ゴースト・エコー", "Vox 2000": "ヴォックス2000", "Infinite Warp": "インフィニット・ワープ"}
TAGLINE = {"Aesthetica": "ONE-KNOB CREATIVE FX", "Mixtape 95": "ONE-KNOB MIX HELPERS", "Fatal Error": "ONE-KNOB DISTORTION",
           "Mall Verb": "ONE-KNOB REVERBS", "Ghost Echoes": "TEMPO-SYNCED DELAYS", "Vox 2000": "VOCAL CHAIN", "Infinite Warp": "ENDLESS TRANSITIONS"}
EXE = {"Aesthetica": "AESTHETICA.EXE", "Mixtape 95": "MIXTAPE95.EXE", "Fatal Error": "FATAL_ERR.EXE", "Mall Verb": "MALLVERB.EXE",
       "Ghost Echoes": "GHOST.EXE", "Vox 2000": "VOX2000.EXE", "Infinite Warp": "WARP.EXE"}
EFFECTS = {
    "Aesthetica": ["Mallsoft", "Bad Signal", "Dream", "Cassette", "VHS", "Chopped", "Degrade", "Underwater",
                   "Radio", "Wide Space", "Octaver", "Glitch", "Phaser", "Jet Flange", "Warped Vinyl", "Reverser"],
    "Mixtape 95": ["Widen", "Narrow", "Doubler", "Air", "De-Mud", "De-Harsh", "Presence", "Warmth",
                   "Low End", "Bass Space", "Glue", "Punch", "OTT", "Pump", "Maximize", "Mix Check"],
    "Fatal Error": ["Soft Clip", "Hard Clip", "Tube", "Tape", "Fuzz", "Fold", "Rectify", "Bitcrush",
                    "Downsample", "808 Purr", "Crunch", "Destroy", "Demon Vox", "Stutter Drive", "Radio Fry", "Blown Speaker"],
    "Mall Verb": ["Room", "Hall", "Plate", "Cathedral", "Slap", "Throw", "Reverse", "Shimmer",
                  "Dark", "Sparkle", "Gated", "Pump", "Mallsoft", "Stutter", "Freeze", "Spring"],
    "Ghost Echoes": ["Clean", "Ping Pong", "Tape", "Lofi", "Dark", "Filter Sweep", "Pitch Up", "Pitch Down",
                     "Reverse", "Distort", "Rota", "Vibrato", "Split", "Ducked", "Glitch", "Ghost"],
}
GRID = list(EFFECTS.keys())


# =====================================================================================================
# drawing primitives
# =====================================================================================================
def mixc(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def font(path, size, weight=None, index=0):
    f = ImageFont.truetype(path, max(1, int(size * S)), index=index)
    if weight is not None:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def down(img):
    return img.resize((max(1, img.width // S), max(1, img.height // S)), Image.LANCZOS)


def vgrad(w, h, stops):
    """stops: list of (t, rgb)."""
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        for i in range(len(stops) - 1):
            if stops[i][0] <= t <= stops[i + 1][0]:
                u = (t - stops[i][0]) / max(1e-6, stops[i + 1][0] - stops[i][0])
                c = mixc(stops[i][1], stops[i + 1][1], u)
                break
        d.line([(0, y), (w, y)], fill=c + (255,))
    return img


def glow(layer, radius, strength=1.0):
    g = layer.filter(ImageFilter.GaussianBlur(radius))
    if strength != 1.0:
        a = g.split()[3].point(lambda v: min(255, int(v * strength)))
        g.putalpha(a)
    return g


def scanlines(img, alpha=22, step=3):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(0, img.height, step * S):
        d.rectangle([0, y, img.width, y + S - 1], fill=(0, 0, 0, alpha))
    img.alpha_composite(ov)


def glitch_bands(img, rnd, n=6, maxshift=24, hmin=3, hmax=14, region=None):
    """Horizontal slices shifted sideways with a red/cyan split (applied in place)."""
    x0, y0, x1, y1 = region or (0, 0, img.width, img.height)
    for _ in range(n):
        h = int(rnd.uniform(hmin, hmax) * S)
        y = int(rnd.uniform(y0, max(y0 + 1, y1 - h)))
        sh = int(rnd.uniform(-maxshift, maxshift) * S)
        band = img.crop((x0, y, x1, y + h))
        r, g, b, a = band.split()
        red = Image.merge("RGBA", (r, Image.new("L", band.size, 0), Image.new("L", band.size, 0), a))
        cyan = Image.merge("RGBA", (Image.new("L", band.size, 0), g, b, a))
        out = Image.new("RGBA", band.size, (0, 0, 0, 0))
        out.alpha_composite(band, (0, 0))
        tmp = Image.new("RGBA", band.size, (0, 0, 0, 0))
        tmp.paste(red, (sh + 3 * S, 0))
        out = ImageChops.add(out, tmp.point(lambda v: v // 3))
        tmp2 = Image.new("RGBA", band.size, (0, 0, 0, 0))
        tmp2.paste(cyan, (sh - 3 * S, 0))
        out = ImageChops.add(out, tmp2.point(lambda v: v // 3))
        img.paste(out, (x0 + sh // 2, y))


def sun(img, cx, cy, r, c_top, c_bot, stripes=7):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    g = vgrad(int(2 * r), int(2 * r), [(0, rgb(c_top)), (1, rgb(c_bot))])
    mask = Image.new("L", g.size, 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([0, 0, 2 * r - 1, 2 * r - 1], fill=255)
    # stripe gaps in the lower half, getting thicker towards the horizon
    for i in range(stripes):
        t = i / stripes
        y = r + r * (0.08 + 0.92 * t)
        hgt = (2 + 7 * t) * S
        md.rectangle([0, y, 2 * r, y + hgt], fill=0)
    lay.paste(g, (int(cx - r), int(cy - r)), mask)
    img.alpha_composite(glow(lay, 22 * S, 0.8))
    img.alpha_composite(lay)


def grid_floor(img, horizon, col, alpha=150, vx=None, rows=12, cols=26, fade_col=None):
    w, h = img.size
    vx = w / 2 if vx is None else vx
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    c = rgb(col)
    for i in range(-cols, cols + 1):
        x = vx + i * (w / cols) * 2.2
        d.line([(vx + i * 6 * S, horizon), (x, h)], fill=c + (alpha,), width=max(1, int(1.6 * S)))
    for j in range(1, rows + 1):
        t = (j / rows) ** 2.1
        y = horizon + (h - horizon) * t
        d.line([(0, y), (w, y)], fill=c + (int(alpha * (0.3 + 0.7 * t)),), width=max(1, int((1 + 1.4 * t) * S)))
    img.alpha_composite(glow(lay, 4 * S, 1.3))
    img.alpha_composite(lay)


def bevel_box(d, box, face, light, dark, width=2, inset=False):
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=face)
    lt, dk = (dark, light) if inset else (light, dark)
    for k in range(width * S):
        d.line([(x0 + k, y1 - k), (x0 + k, y0 + k), (x1 - k, y0 + k)], fill=lt)
        d.line([(x0 + k, y1 - k), (x1 - k, y1 - k), (x1 - k, y0 + k)], fill=dk)


def win95_window(img, box, title, pal, alpha=235, rnd=None):
    """Draws a Win95-style window (supersampled coords)."""
    x0, y0, x1, y1 = box
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    face = rgb(pal["win"]) + (alpha,)
    light = mixc(rgb(pal["win"]), (255, 255, 255), 0.55) + (255,)
    dark = mixc(rgb(pal["win"]), (0, 0, 0), 0.6) + (255,)
    # drop shadow
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([x0 + 8 * S, y0 + 10 * S, x1 + 8 * S, y1 + 10 * S], fill=(0, 0, 0, 90))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6 * S)))
    bevel_box(d, box, face, light, dark, 2)
    # title bar
    tb = (x0 + 4 * S, y0 + 4 * S, x1 - 4 * S, y0 + 30 * S)
    bar = Image.new("RGBA", (tb[2] - tb[0], tb[3] - tb[1]))
    bd = ImageDraw.Draw(bar)
    c0, c1 = rgb(pal["winbar"][0]), rgb(pal["winbar"][1])
    for x in range(bar.width):
        bd.line([(x, 0), (x, bar.height)], fill=mixc(c0, c1, x / max(1, bar.width - 1)) + (255,))
    lay.alpha_composite(bar, (tb[0], tb[1]))
    pixfont.draw_text(d, tb[0] + 8 * S, tb[1] + 6 * S, title, 2 * S, (255, 255, 255, 255))
    # _ [] x buttons
    for k, sym in enumerate(["X", "[]", "_"]):
        bx1 = tb[2] - 4 * S - k * 26 * S
        bb = (bx1 - 22 * S, tb[1] + 3 * S, bx1, tb[3] - 3 * S)
        bevel_box(d, bb, (192, 192, 192, 255), (255, 255, 255, 255), (64, 64, 64, 255), 1)
        tw = pixfont.text_width(sym if sym != "[]" else "O", 1.6 * S)
        pixfont.draw_text(d, (bb[0] + bb[2] - tw) / 2, bb[1] + 4 * S, sym if sym != "[]" else "O", 1.6 * S, (0, 0, 0, 255))
    img.alpha_composite(lay)
    return (x0 + 6 * S, y0 + 34 * S, x1 - 6 * S, y1 - 6 * S)   # client area


def pix_text_fx(img, x, y, txt, scale, col, split=True, glow_r=0, shadow=None):
    """Pixel text with optional RGB split and glow (supersampled coords)."""
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if shadow:
        pixfont.draw_text(d, x + scale * 0.6, y + scale * 0.6, txt, scale, shadow)
    if split:
        pixfont.draw_text(d, x - scale * 0.45, y, txt, scale, (255, 40, 90, 170))
        pixfont.draw_text(d, x + scale * 0.45, y, txt, scale, (40, 230, 255, 170))
    pixfont.draw_text(d, x, y, txt, scale, col)
    if glow_r:
        img.alpha_composite(glow(lay, glow_r, 1.2))
    img.alpha_composite(lay)


def chrome_title(img, x, y, txt, size, pal, skew=0.18):
    """Chrome-gradient condensed title with RGB split, outline, glow, slight italic."""
    f = font(F_ANTON, size)
    tmp = Image.new("L", (1, 1))
    l, t, r, b = ImageDraw.Draw(tmp).textbbox((0, 0), txt, font=f)
    tw, th = r - l + 40 * S, b - t + 20 * S
    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).text((10 * S - l, 6 * S - t), txt, font=f, fill=255)
    # italic shear
    mask = mask.transform((tw + int(th * skew), th), Image.AFFINE, (1, skew, -th * skew, 0, 1, 0), resample=Image.BICUBIC)
    tw = mask.width
    chrome = vgrad(tw, th, [(0, (255, 255, 255)), (0.45, mixc(rgb(pal["a2"]), (255, 255, 255), 0.35)),
                            (0.5, mixc(rgb(pal["dark"]), (40, 10, 80), 0.3)), (0.56, rgb(pal["a1"])), (1, (255, 240, 250))])
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    outline = mask.filter(ImageFilter.MaxFilter(5))
    ol = Image.new("RGBA", (tw, th), rgb(pal["dark"]) + (255,))
    for dx, colr in [(-4 * S, (255, 40, 120)), (4 * S, (30, 230, 255))]:
        c = Image.new("RGBA", (tw, th), colr + (255,))
        lay.paste(c, (x + dx, y), outline.point(lambda v: v * 0.55))
    lay.paste(ol, (x, y), outline)
    lay.paste(chrome, (x, y), mask)
    gl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gl.paste(Image.new("RGBA", (tw, th), rgb(pal["a1"]) + (255,)), (x, y), outline)
    img.alpha_composite(glow(gl, 14 * S, 0.9))
    img.alpha_composite(lay)
    return tw


def kana(img, x, y, txt, size, col, alpha=255):
    f = font(F_CJK, size, index=0)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).text((x, y), txt, font=f, fill=rgb(col) + (alpha,))
    img.alpha_composite(lay)


def badge(img, xr, y, pal):
    d = ImageDraw.Draw(img)
    txt = "ECHOSCAPE"
    tw = pixfont.text_width(txt, 2.4 * S)
    box = (xr - tw - 28 * S, y, xr, y + 34 * S)
    bevel_box(d, box, (192, 192, 192, 255), (255, 255, 255, 255), (60, 60, 60, 255), 2)
    pixfont.draw_text(d, box[0] + 14 * S, y + 9 * S, txt, 2.4 * S, (0, 0, 0, 255))


# ---- knob film strip ---------------------------------------------------------------------------------
def knob_strip(size, pal, path, frames=FRAMES, bipolar=False, style="neon"):
    a1, a2 = rgb(pal["a1"]), rgb(pal["a2"])
    N = size * S
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    c = N / 2
    R = N / 2 - 6 * S
    # static parts drawn once
    base = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(base)
    d.ellipse([c - R, c - R, c + R, c + R], fill=(10, 6, 24, 235), outline=mixc(a2, (0, 0, 0), 0.5) + (255,), width=2 * S)
    # tick marks
    for k in range(11):
        ang = math.radians(-225 + 270 * k / 10)
        r0, r1 = R - 3 * S, R - (9 if k % 5 == 0 else 6) * S
        d.line([(c + r0 * math.cos(ang), c + r0 * math.sin(ang)), (c + r1 * math.cos(ang), c + r1 * math.sin(ang))],
               fill=(255, 255, 255, 120), width=max(1, int(1.5 * S)))
    track_r = R - 14 * S
    tw = max(4, int(N * 0.075))
    d.arc([c - track_r, c - track_r, c + track_r, c + track_r], 135, 405, fill=(255, 255, 255, 38), width=tw)
    # chrome cap
    cap_r = R * 0.52
    cap = vgrad(int(2 * cap_r), int(2 * cap_r), [(0, (250, 250, 255)), (0.48, (150, 150, 180)), (0.52, (70, 60, 100)), (1, (210, 210, 235))])
    cm = Image.new("L", cap.size, 0)
    ImageDraw.Draw(cm).ellipse([0, 0, cap.width - 1, cap.height - 1], fill=255)
    base.paste(cap, (int(c - cap_r), int(c - cap_r)), cm)
    d.ellipse([c - cap_r, c - cap_r, c + cap_r, c + cap_r], outline=(255, 255, 255, 200), width=max(1, int(1.5 * S)))
    for f in range(frames):
        v = f / (frames - 1)
        img = base.copy()
        arc = Image.new("RGBA", (N, N), (0, 0, 0, 0))
        ad = ImageDraw.Draw(arc)
        start, end = (135, 135 + 270 * v) if not bipolar else ((270, 270 + 135 * (2 * v - 1)) if v >= 0.5 else (270 + 135 * (2 * v - 1), 270))
        if end - start > 0.5:
            # gradient arc: draw in segments a1 -> a2
            segs = max(2, int((end - start) / 4))
            for s_ in range(segs):
                t0 = start + (end - start) * s_ / segs
                t1 = start + (end - start) * (s_ + 1) / segs + 0.6
                colr = mixc(a1, a2, (t0 - 135) / 270)
                ad.arc([c - track_r, c - track_r, c + track_r, c + track_r], t0, t1, fill=colr + (255,), width=tw)
        img.alpha_composite(glow(arc, 5 * S, 1.4))
        img.alpha_composite(arc)
        # pointer
        ang = math.radians(135 + 270 * v)
        pd = ImageDraw.Draw(img)
        p0, p1 = cap_r * 0.25, cap_r * 0.92
        pd.line([(c + p0 * math.cos(ang), c + p0 * math.sin(ang)), (c + p1 * math.cos(ang), c + p1 * math.sin(ang))],
                fill=(20, 10, 40, 255), width=max(2, int(N * 0.035)))
        dot_r = 3.2 * S
        dx, dy = c + (track_r) * math.cos(ang), c + (track_r) * math.sin(ang)
        pd.ellipse([dx - dot_r, dy - dot_r, dx + dot_r, dy + dot_r], fill=(255, 255, 255, 255))
        strip.paste(down(img), (0, f * size))
    strip.save(path, optimize=True)


# ---- buttons / tiles ---------------------------------------------------------------------------------
def fit_scale(txt, max_w, max_scale, min_scale=1.5):
    s = max_scale
    while s > min_scale and pixfont.text_width(txt, s) > max_w:
        s -= 0.25
    return s


def tile(w, h, pal, label, on, number=None, style="vapor", lines=None, size_hint=3.0):
    """A selectable tile. Returns a PIL image (final resolution)."""
    W2, H2 = w * S, h * S
    img = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    a1, a2, a3 = rgb(pal["a1"]), rgb(pal["a2"]), rgb(pal["a3"])
    pad = 4 * S
    box = (pad, pad, W2 - pad - 1, H2 - pad - 1)
    if style == "win95":
        d = ImageDraw.Draw(img)
        face = (0, 0, 128, 255) if on else (192, 192, 192, 255)
        bevel_box(d, box, face, (255, 255, 255, 255), (64, 64, 64, 255), 2, inset=on)
        # coloured stripe
        stripe = mixc(a1, a2, (number or 0) / 16.0)
        d.rectangle([box[0] + 6 * S, box[3] - 12 * S, box[2] - 6 * S, box[3] - 7 * S], fill=stripe + (255,))
        txtc = (255, 255, 255, 255) if on else (0, 0, 0, 255)
    else:
        lay = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        if on:
            g = Image.new("RGBA", (W2 - 2 * pad, H2 - 2 * pad))
            gd = ImageDraw.Draw(g)
            for x in range(g.width):
                gd.line([(x, 0), (x, g.height)], fill=mixc(a1, a2, x / max(1, g.width - 1)) + (255,))
            m = Image.new("L", g.size, 0)
            ImageDraw.Draw(m).rectangle([0, 0, g.width - 1, g.height - 1], fill=255)
            lay.paste(g, (pad, pad), m)
            # scanlines on the lit tile
            for y in range(pad, H2 - pad, 3 * S):
                d.line([(pad, y), (W2 - pad, y)], fill=(255, 255, 255, 34), width=S)
            d.rectangle(box, outline=(255, 255, 255, 255), width=2 * S)
            img.alpha_composite(glow(lay, 6 * S, 0.9))
            txtc = (255, 255, 255, 255)
        elif pal.get("light"):
            d.rectangle(box, fill=(255, 255, 255, 190), outline=a3 + (255,), width=2 * S)
            d.line([(box[0] + 3 * S, box[3] - 3 * S), (box[2] - 3 * S, box[3] - 3 * S)], fill=a1 + (120,), width=2 * S)
            txtc = rgb(pal["text"]) + (255,)
        else:
            face = mixc(rgb(pal["dark"]), (0, 0, 0), 0.2) + (200,)
            d.rectangle(box, fill=face, outline=mixc(a2, rgb(pal["dark"]), 0.35) + (255,), width=2 * S)
            # inner bevel line
            d.line([(box[0] + 3 * S, box[1] + 3 * S), (box[2] - 3 * S, box[1] + 3 * S)], fill=(255, 255, 255, 40), width=S)
            txtc = mixc(rgb(pal["text"]), a2, 0.15) + (255,)
        img.alpha_composite(lay)
    d = ImageDraw.Draw(img)
    # number + LED
    if number is not None:
        numc = (txtc[0], txtc[1], txtc[2], 170)
        pixfont.draw_text(d, box[0] + 8 * S, box[1] + 8 * S, "%02d" % number, 1.6 * S, numc)
        led = (box[2] - 18 * S, box[1] + 8 * S, box[2] - 8 * S, box[1] + 15 * S)
        ledc = (rgb(pal["a3"]) + (255,)) if on else (60, 60, 70, 255)
        d.rectangle(led, fill=ledc)
    # label (one or two lines of pixel text)
    words = label.upper()
    max_w = W2 - 2 * pad - 20 * S
    s1 = fit_scale(words, max_w, size_hint * S)
    lines_ = [words]
    if pixfont.text_width(words, s1) > max_w or (s1 < 2.5 * S and " " in words):
        parts = words.split(" ")
        if len(parts) > 1:
            best = None
            for k in range(1, len(parts)):
                a, b = " ".join(parts[:k]), " ".join(parts[k:])
                sc = min(fit_scale(a, max_w, size_hint * S), fit_scale(b, max_w, size_hint * S))
                if best is None or sc > best[0]:
                    best = (sc, [a, b])
            if best[0] > s1:
                s1, lines_ = best
    lh = 7 * s1
    total = len(lines_) * lh + (len(lines_) - 1) * 3 * S
    ty = (H2 - total) / 2 + (6 * S if number is not None else 0)
    for ln in lines_:
        tw = pixfont.text_width(ln, s1)
        tx = (W2 - tw) / 2
        if on and style != "win95":
            pixfont.draw_text(d, tx - 1.2 * S, ty, ln, s1, (255, 30, 90, 200))
            pixfont.draw_text(d, tx + 1.2 * S, ty, ln, s1, (30, 240, 255, 200))
        pixfont.draw_text(d, tx, ty, ln, s1, txtc)
        ty += lh + 3 * S
    return down(img)


def pill(w, h, pal, label, on, style="vapor"):
    return tile(w, h, pal, label, on, None, style=style, size_hint=2.6)


# =====================================================================================================
# backgrounds
# =====================================================================================================
def base_bg(name, pal, seed, horizon=None, sun_pos=None, header=True):
    w, h = W * S, H * S
    img = vgrad(w, h, [(0, rgb(pal["top"])), (0.62, mixc(rgb(pal["top"]), rgb(pal["bot"]), 0.75)), (1, rgb(pal["floor"]))])
    rnd = random.Random(seed)
    horizon = (horizon or 430) * S
    if name == "Mixtape 95":
        # Win95 desktop: flat teal with a subtle dither, a few desktop icons
        d = ImageDraw.Draw(img)
        img.paste(Image.new("RGBA", (w, h), rgb(pal["top"]) + (255,)), (0, 0))
        for y in range(0, h, 4 * S):
            for x in range((y // (4 * S)) % 2 * 2 * S, w, 4 * S):
                d.point((x, y), fill=mixc(rgb(pal["top"]), (0, 0, 0), 0.12) + (255,))
    else:
        if sun_pos is not False:
            sx, sy, sr = sun_pos or (640, 410, 170)
            sun(img, sx * S, sy * S, sr * S, pal["sun"][0], pal["sun"][1])
        # floor
        floor = vgrad(w, h - horizon, [(0, mixc(rgb(pal["floor"]), (0, 0, 0), 0.2)), (1, rgb(pal["floor"]))])
        img.alpha_composite(floor, (0, horizon))
        if name == "Mall Verb":
            # checkerboard mall floor in perspective (pastel)
            lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            rows, cols = 9, 18
            for j in range(rows):
                t0, t1 = (j / rows) ** 2, ((j + 1) / rows) ** 2
                y0, y1 = horizon + (h - horizon) * t0, horizon + (h - horizon) * t1
                for i in range(-cols, cols):
                    def X(t, ii):
                        return w / 2 + (ii * (w / cols) * 1.6) * (0.08 + 0.92 * t)
                    if (i + j) % 2 == 0:
                        d.polygon([(X(t0, i), y0), (X(t0, i + 1), y0), (X(t1, i + 1), y1), (X(t1, i), y1)], fill=(255, 255, 255, 70))
            img.alpha_composite(lay)
            # palm silhouettes + columns
            pd = ImageDraw.Draw(img)
            for (px, ph) in [(70, 300), (1215, 330)]:
                bx, by = px * S, horizon
                pd.line([(bx, by), (bx + 18 * S, by - ph * S)], fill=(120, 90, 170, 160), width=10 * S)
                for k in range(7):
                    ang = -math.pi * (0.1 + 0.8 * k / 6)
                    ex, ey = bx + 18 * S + 90 * S * math.cos(ang), by - ph * S - 40 * S * math.sin(-ang) * 0.4 + 30 * S
                    pd.line([(bx + 18 * S, by - ph * S), (ex, ey)], fill=(120, 90, 170, 160), width=7 * S)
        else:
            grid_floor(img, horizon, pal["grid"], alpha=120 if name != "Fatal Error" else 90)
        # stars
        d = ImageDraw.Draw(img)
        for _ in range(90):
            x, y = rnd.uniform(0, w), rnd.uniform(0, horizon * 0.8)
            a = int(rnd.uniform(60, 200))
            d.point((x, y), fill=(255, 255, 255, a))
    if header:
        draw_header(img, name, pal)
    return img


def draw_header(img, name, pal):
    tw = chrome_title(img, 16 * S, 4 * S, name.upper(), 38, pal)
    txt_col = pal["text"] if name not in ("Mixtape 95",) else "#ffffff"
    kx = 18 * S + tw + 10 * S
    kana(img, kx, 8 * S, KANA[name], 20, txt_col if name != "Mall Verb" else "#5a3fa0", 230)
    pix_text_fx(img, kx, 42 * S, TAGLINE[name], 2 * S, rgb(txt_col if name != "Mall Verb" else "#2b1d4f") + (255,), split=False)
    badge(img, (W - 16) * S, 18 * S, pal)


# =====================================================================================================
# TUI JSON helpers
# =====================================================================================================
def bounds(rect, hw="No", when="Always", invalid="Show", extra=None):
    b = {"version": 1, "acceptsHWFocus": hw, "showWhenDataModelInvalid": invalid, "whenVisible": when,
         "boundsType": "Absolute", "bounds": " ".join(str(int(round(v))) for v in rect)}
    if extra:
        b["version"] = 2
        b["additionalInvalidatingHandles"] = extra
    return b


def entry(name, typ, data, rect, remap=None, hw="No", when="Always", invalid="Show", extra=None):
    return {"version": 2, "componentData": {"version": 1, "name": name, "type": typ, "data": data},
            "handle remapping": {"version": 1, "map": remap or []},
            "bounds": bounds(rect, hw, when, invalid, extra)}


def tstyle(height, colour, just="horizontallyCentred verticallyCentred", fname="Nexa", style="Bold", case="Upper Case"):
    return {"version": 1, "font": {"version": 1, "name": fname, "style": style, "height": float(height)},
            "colour": colour, "justification": just, "case": case}


def label(height, colour, just="horizontallyCentred verticallyCentred", typ="Value", handle="Data", text=None, fname="Nexa", style="Bold"):
    d = {"version": 1, "textStyle": tstyle(height, colour, just, fname, style), "type": typ, "handleName": handle}
    if text is not None:
        d["text"] = text
    return d


def focus(rect, colour):
    return entry("focus", "Focus", {"version": 1, "backgroundColour": "20ffffff", "outlineColour": colour,
                                    "backgroundInset": 2.0, "outlineThickness": 3.0}, rect, when="WhenFocussed")


def comp(actions, children):
    return {"version": 2, "actions": actions,
            "backgroundData": {"version": 1, "focussed": {"version": 1, "colour": "00000000", "image": ""},
                               "unfocussed": {"version": 1, "colour": "00000000", "image": ""}},
            "ignoreMousePresses": False, "disableCoarseDataWheel": False, "componentsData": children}


def act(on, handler, extra=""):
    return {"version": 1, "onAction": on, "handler": handler, "handleName": "Data", "additionalData": extra}


KNOB_ACTS = [act("Mouse Down", "Q-Link"), act("Double Click", "Show Overlay", "knob overlay"), act("Enter Pressed", "Show Overlay", "knob overlay")]
MENU_ACTS = [act("Mouse Down", "Q-Link"), act("Enter Pressed", "Show Overlay", "menu overlay")]


def image_entry(name, img, rect, extra=None):
    return entry(name, "Image", {"version": 2, "imageType": "Regular", "colour": "0", "image": img}, rect, extra=extra)


def strip_knob(img, size, frames=FRAMES):
    return {"version": 2, "knobType": "FilmStrip", "filmStrip": img, "numFrames": frames, "invert": False, "handleName": "Data"}


def knob_comp(strip, size, w, value_h, value_col, focus_col, value_size=24, name_label=None):
    """Knob centred in a w-wide cell with the value underneath."""
    kx = (w - size) / 2
    kids = [focus((0, 0, w, size + value_h + 6), focus_col),
            entry("knob", "Knob", strip_knob(strip, size), (kx, 0, size, size)),
            entry("value", "Label", label(value_size, value_col), (0, size + 2, w, value_h))]
    return comp(KNOB_ACTS, kids)


def radio_comp(prefix, n, bw, bh, gap, focus_col, vertical=False, ids=None):
    kids = []
    tw = (bw + gap) * n - gap if not vertical else bw
    th = bh if not vertical else (bh + gap) * n - gap
    kids.append(focus((0, 0, tw, th), focus_col))
    for i in range(n):
        x, y = (i * (bw + gap), 0) if not vertical else (0, i * (bh + gap))
        bid = ids[i] if ids else i
        kids.append(entry(f"{prefix} {i}", "Button", {"version": 2, "onImage": f"{prefix}{i}_on.png", "offImage": f"{prefix}{i}_off.png",
                                                     "buttonId": bid, "numButtonsInGroup": n, "handleName": "Data", "gestureBehaviour": "Instant"},
                          (x, y, bw, bh)))
    return comp(MENU_ACTS, kids), (tw, th)


def place(name, typ, param, rect, extra=None):
    return entry(name, typ, {"version": 1, "handleName": "Data"}, rect,
                 remap=[{"key": "Data", "value": f"Parameter {param}"}], hw="Yes", invalid="Hide", extra=extra)


def tab_def(name, idx, bg, children, qbounds):
    return {"version": 1, "tabName": name, "fnKeyIndex": idx, "fnKeySubIndex": 0,
            "componentDefinition": {"version": 2, "actions": [],
                                    "backgroundData": {"version": 1, "focussed": {"version": 1, "colour": "ff000000", "image": bg},
                                                       "unfocussed": {"version": 1, "colour": "ff000000", "image": bg}},
                                    "ignoreMousePresses": False, "disableCoarseDataWheel": False, "componentsData": children},
            "qlinkBoundsData": [" ".join(str(int(round(v))) for v in r) for r in qbounds]}


def bbox_of(entries, margin=6):
    xs0, ys0, xs1, ys1 = [], [], [], []
    for e in entries:
        x, y, w, h = [float(v) for v in e["bounds"]["bounds"].split()]
        if e["bounds"]["acceptsHWFocus"] != "Yes":
            continue
        xs0.append(x); ys0.append(y); xs1.append(x + w); ys1.append(y + h)
    return (min(xs0) - margin, min(ys0) - margin, max(xs1) - min(xs0) + 2 * margin, max(ys1) - min(ys0) + 2 * margin)


def qlinks_map(tab_maps, program):
    """tab_maps: list of {qlink: param} dicts (one per tab)."""
    m = []
    for t, qm in enumerate(tab_maps):
        m.append({"Tab": t + 1, "SubTab": 1, "Bank Direction": "RowTopDown",
                  "Q-Links": {f"Q-Link {q}": qm.get(q, -1) for q in range(1, 17)}})
    return {"version": 4, "info": {"version": 1, "type": "CompleteDescription"},
            "Screen Mode Q-Links": {"version": 4, "map": m},
            "Program Mode Q-Links": {f"Q-Link {q}": program.get(q, -1) for q in range(1, 17)}}


def base_tui(sdk, plug):
    """Runs the SDK's generator once to get the standard overlays and the replacement strings."""
    pj = os.path.join(sdk, "plugins", plug, "build", "params.json")
    out = tempfile.mkdtemp()
    subprocess.run([sys.executable, os.path.join(sdk, "tools", "gen_ui.py"), "--params", pj, "--out", out, "--quiet"], check=True)
    return json.load(open(os.path.join(out, "TUI.json")))["pageData"]


# =====================================================================================================
# animated decoration (film strip played with "animated": true)
# =====================================================================================================
def anim_scope(w, h, pal, path, frames=12, kind="scope"):
    strip = Image.new("RGBA", (w, h * frames), (0, 0, 0, 0))
    a1, a2 = rgb(pal["a1"]), rgb(pal["a2"])
    for f in range(frames):
        img = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, w * S - 1, h * S - 1], fill=(4, 2, 12, 230), outline=mixc(a2, (0, 0, 0), 0.3) + (255,), width=2 * S)
        for gx in range(1, 8):
            d.line([(gx * w * S / 8, 0), (gx * w * S / 8, h * S)], fill=(255, 255, 255, 18), width=S)
        for gy in range(1, 4):
            d.line([(0, gy * h * S / 4), (w * S, gy * h * S / 4)], fill=(255, 255, 255, 18), width=S)
        if kind == "cassette":
            # two spinning reels in a tape window
            for cx in (w * S * 0.3, w * S * 0.7):
                cy, r = h * S * 0.5, h * S * 0.3
                d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=a1 + (255,), width=3 * S)
                for k in range(6):
                    ang = 2 * math.pi * (k / 6 + f / frames / 3)
                    d.line([(cx + r * 0.25 * math.cos(ang), cy + r * 0.25 * math.sin(ang)),
                            (cx + r * 0.85 * math.cos(ang), cy + r * 0.85 * math.sin(ang))], fill=a2 + (255,), width=3 * S)
            d.line([(w * S * 0.3, h * S * 0.8), (w * S * 0.7, h * S * 0.8)], fill=(255, 255, 255, 120), width=2 * S)
        else:
            lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            pts = []
            for x in range(0, w * S, S):
                t = x / (w * S)
                ph = 2 * math.pi * f / frames
                y = h * S * 0.5 + h * S * 0.32 * (math.sin(2 * math.pi * 3 * t + ph) * 0.6 + math.sin(2 * math.pi * 7.3 * t - 2 * ph) * 0.25 +
                                                  (0.15 if (int(t * 40 + f) % 9 == 0) else 0.0))
                pts.append((x, y))
            ld.line(pts, fill=a1 + (255,), width=2 * S)
            img.alpha_composite(glow(lay, 3 * S, 1.5))
            img.alpha_composite(lay)
        strip.paste(down(img), (0, f * h))
    strip.save(path, optimize=True)
    return frames


# =====================================================================================================
# GRID plugins (Aesthetica, Mixtape 95, Fatal Error, Mall Verb, Ghost Echoes)
# =====================================================================================================
TW, TH, TG = 184, 116, 8
LWIN = (14, 78, 806, 618)
RWIN = (822, 78, 1266, 618)
GX, GY = 30, 114
BIGK = 196
SMALLK = 92
CW, CH, CG = 302, 134, 8
CX0, CY0 = 24, 52
CHAIN_K = 92


def build_grid(sdk, plug):
    pal = PAL[plug]
    names = EFFECTS[plug]
    out = os.path.join(sdk, "plugins", plug, "skins")
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        os.remove(os.path.join(out, f))
    style = "win95" if plug == "Mixtape 95" else "vapor"
    delays = plug == "Ghost Echoes"
    focus_col = argb(pal["a2"])
    val_col = argb(pal["text"]) if plug not in ("Mixtape 95",) else "ff000000"
    if plug == "Mall Verb":
        val_col = argb("#2b1d4f")
    rnd = random.Random(hash(plug) & 0xffff)

    # ---------- images ----------
    for i, n in enumerate(names):
        tile(TW, TH, pal, n, False, i + 1, style).save(os.path.join(out, f"fx{i:02d}_off.png"))
        tile(TW, TH, pal, n, True, i + 1, style).save(os.path.join(out, f"fx{i:02d}_on.png"))
    for i, n in enumerate(["Single", "Link"]):
        pill(204, 50, pal, n, False, style).save(os.path.join(out, f"mode{i}_off.png"))
        pill(204, 50, pal, n, True, style).save(os.path.join(out, f"mode{i}_on.png"))
        pill(118, 34, pal, n, False, style).save(os.path.join(out, f"cmode{i}_off.png"))
        pill(118, 34, pal, n, True, style).save(os.path.join(out, f"cmode{i}_on.png"))
    knob_strip(BIGK, pal, os.path.join(out, "knob_big.png"))
    knob_strip(SMALLK, pal, os.path.join(out, "knob_small.png"))
    # linked badge (shown on PICK tiles in Link mode when that effect's amount > 0)
    bimg = Image.new("RGBA", (54 * S, 18 * S), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bimg)
    bd.rectangle([0, 0, 54 * S - 1, 18 * S - 1], fill=rgb(pal["a3"]) + (255,), outline=(0, 0, 0, 255), width=S)
    pixfont.draw_text(bd, 6 * S, 3 * S, "LINK", 1.6 * S, (0, 0, 0, 255))
    down(bimg).save(os.path.join(out, "linked.png"))
    anim_frames = anim_scope(272, 104, pal, os.path.join(out, "deco_anim.png"), 12, "cassette" if plug == "Mixtape 95" else "scope")

    # CHAIN tiles (with name baked in) and lit overlays
    for i, n in enumerate(names):
        for on in (False, True):
            t = Image.new("RGBA", (CW * S, CH * S), (0, 0, 0, 0))
            d = ImageDraw.Draw(t)
            a1, a2 = rgb(pal["a1"]), rgb(pal["a2"])
            if style == "win95":
                bevel_box(d, (2 * S, 2 * S, CW * S - 3 * S, CH * S - 3 * S), (192, 192, 192, 255) if not on else (210, 225, 255, 255),
                          (255, 255, 255, 255), (64, 64, 64, 255), 2)
                txtc = (0, 0, 0, 255)
                if on:
                    d.rectangle([8 * S, CH * S - 16 * S, CW * S - 120 * S, CH * S - 10 * S], fill=mixc(a1, a2, i / 16) + (255,))
            else:
                if on:
                    lay = Image.new("RGBA", t.size, (0, 0, 0, 0))
                    ld = ImageDraw.Draw(lay)
                    litc = mixc(a1, (255, 255, 255), 0.3) if pal.get("light") else mixc(a1, rgb(pal["dark"]), 0.45)
                    ld.rectangle([3 * S, 3 * S, CW * S - 4 * S, CH * S - 4 * S], fill=litc + (235,),
                                 outline=(255, 255, 255, 255), width=2 * S)
                    t.alpha_composite(glow(lay, 6 * S, 0.9))
                    t.alpha_composite(lay)
                    for y in range(4 * S, CH * S - 4 * S, 3 * S):
                        d.line([(4 * S, y), (CW * S - 4 * S, y)], fill=(255, 255, 255, 22), width=S)
                    txtc = rgb(pal["text"]) + (255,) if pal.get("light") else (255, 255, 255, 255)
                elif pal.get("light"):
                    d.rectangle([3 * S, 3 * S, CW * S - 4 * S, CH * S - 4 * S], fill=(255, 255, 255, 195), outline=rgb(pal["a3"]) + (255,), width=2 * S)
                    txtc = rgb(pal["text"]) + (255,)
                else:
                    d.rectangle([3 * S, 3 * S, CW * S - 4 * S, CH * S - 4 * S], fill=mixc(rgb(pal["dark"]), (0, 0, 0), 0.25) + (205,),
                                outline=mixc(a2, rgb(pal["dark"]), 0.4) + (255,), width=2 * S)
                    txtc = mixc(rgb(pal["text"]), a2, 0.2) + (255,)
            pixfont.draw_text(d, 14 * S, 12 * S, "%02d" % (i + 1), 1.8 * S, txtc[:3] + (150,))
            sc = fit_scale(n.upper(), (CW - 140) * S, 3.0 * S)
            if on and style != "win95":
                pixfont.draw_text(d, 14 * S - 1.2 * S, 34 * S, n.upper(), sc, (255, 30, 90, 200))
                pixfont.draw_text(d, 14 * S + 1.2 * S, 34 * S, n.upper(), sc, (30, 240, 255, 200))
            pixfont.draw_text(d, 14 * S, 34 * S, n.upper(), sc, txtc)
            down(t).save(os.path.join(out, f"chain{i:02d}_{'on' if on else 'off'}.png"))

    # ---------- backgrounds ----------
    bg = base_bg(plug, pal, 11, horizon=440, sun_pos=(1040, 300, 150) if plug != "Mixtape 95" else None, header=False)
    glitch_bands(bg, rnd, n=7, maxshift=26, region=(0, 0, W * S, 76 * S))
    draw_header(bg, plug, pal)
    glitch_bands(bg, rnd, n=2, maxshift=5, hmin=2, hmax=5, region=(0, 0, 640 * S, 60 * S))
    lc = win95_window(bg, tuple(v * S for v in LWIN), EXE[plug] + " - EFFECTS", pal, alpha=215)
    rc = win95_window(bg, tuple(v * S for v in RWIN), "MIX.EXE", pal, alpha=215)
    d = ImageDraw.Draw(bg)
    capc = rgb(pal["text"]) + (255,) if plug not in ("Mixtape 95", "Mall Verb") else rgb("#000000" if plug == "Mixtape 95" else "#2b1d4f") + (255,)
    # captions in the right window
    slots = [(836, "SPEED"), (976, "FEEDBACK"), (1116, "OUTPUT")] if delays else [(1116, "OUTPUT")]
    for (sx, cap) in slots:
        tw = pixfont.text_width(cap, 2 * S)
        pixfont.draw_text(d, sx * S + (136 * S - tw) / 2, 466 * S, cap, 2 * S, capc)
    if not delays:
        pixfont.draw_text(d, 840 * S, 466 * S, "SIGNAL", 2 * S, capc)
    scanlines(bg, 16)
    down(bg).convert("RGB").save(os.path.join(out, "bg_pick.png"), optimize=True)

    bg2 = base_bg(plug, pal, 12, horizon=470, sun_pos=(640, 470, 210) if plug != "Mixtape 95" else None, header=False)
    # small header for the chain page
    pix_text_fx(bg2, 24 * S, 12 * S, plug.upper() + " // CHAIN", 3 * S, rgb(pal["text"] if plug != "Mall Verb" else "#2b1d4f") + (255,), split=True, glow_r=4 * S)
    hint = "EVERY EFFECT ABOVE 0% RUNS, IN ORDER 01-16"
    pixfont.draw_text(ImageDraw.Draw(bg2), 470 * S, 20 * S, hint, 1.6 * S, rgb(pal["text"] if plug != "Mall Verb" else "#2b1d4f") + (200,))
    scanlines(bg2, 16)
    down(bg2).convert("RGB").save(os.path.join(out, "bg_chain.png"), optimize=True)

    # ---------- components ----------
    gw, gh = 4 * TW + 3 * TG, 4 * TH + 3 * TG
    gkids = [focus((0, 0, gw, gh), focus_col)]
    for i in range(16):
        r, c = divmod(i, 4)
        x, y = c * (TW + TG), r * (TH + TG)
        gkids.append(entry(f"fx {i + 1}", "Button", {"version": 2, "onImage": f"fx{i:02d}_on.png", "offImage": f"fx{i:02d}_off.png",
                                                    "buttonId": i, "numButtonsInGroup": 16, "handleName": "Data", "gestureBehaviour": "Instant"},
                           (x, y, TW, TH)))
        gkids.append(image_entry(f"linked {i + 1}", "linked.png", (x + TW - 66, y + TH - 28, 54, 18),
                                 extra=["IndexedEnabling/1/2/Parameter 2", f"NonZero/Parameter {4 + i}"]))
    grid_comp = comp(MENU_ACTS, gkids)
    big = knob_comp("knob_big.png", BIGK, 300, 40, val_col, focus_col, value_size=32)
    small = knob_comp("knob_small.png", SMALLK, 136, 30, val_col, focus_col, value_size=22)
    name_lbl = comp([act("Mouse Down", "Q-Link"), act("Enter Pressed", "Show Overlay", "menu overlay")],
                    [entry("name", "Label", label(30, argb(pal["a1"]) if plug not in ("Mixtape 95",) else "ff000080"), (0, 0, 420, 36))])
    mode_comp, (mw, mh) = radio_comp("mode", 2, 204, 50, 8, focus_col)
    cmode_comp, (cmw, cmh) = radio_comp("cmode", 2, 118, 34, 6, focus_col)
    anim = comp([], [entry("anim", "Image", {"version": 2, "imageType": "FilmStrip", "colour": "0", "image": "deco_anim.png",
                                             "numFrames": anim_frames, "handleName": "Parameter 0", "animated": True}, (0, 0, 272, 104))])

    def chain_tile(i):
        kids = [focus((0, 0, CW, CH), focus_col),
                image_entry("off", f"chain{i:02d}_off.png", (0, 0, CW, CH)),
                image_entry("lit", f"chain{i:02d}_on.png", (0, 0, CW, CH), extra=["NonZero/Data"]),
                entry("knob", "Knob", strip_knob("knob_small.png", CHAIN_K), (CW - CHAIN_K - 16, (CH - CHAIN_K) / 2, CHAIN_K, CHAIN_K)),
                entry("value", "Label", label(26, val_col if plug != "Mall Verb" else argb("#2b1d4f"), "left verticallyCentred"), (16, 82, 150, 34))]
        return comp(KNOB_ACTS, kids)

    base = base_tui(sdk, plug)
    overlays = [c for c in base["componentDefinitions"]["localComponentDefinitions"] if c["key"] in ("knob overlay", "knob overlay bipolar", "menu overlay")]
    local = [{"key": "fxGrid", "value": grid_comp}, {"key": "bigKnob", "value": big}, {"key": "smallKnob", "value": small},
             {"key": "fxName", "value": name_lbl}, {"key": "modeButtons", "value": mode_comp}, {"key": "chainMode", "value": cmode_comp},
             {"key": "deco", "value": anim}]
    for i in range(16):
        local.append({"key": f"chain{i}", "value": chain_tile(i)})
    local += overlays

    BKX, BKY = RWIN[0] + (RWIN[2] - RWIN[0] - 300) / 2, 154
    pick = [place("Effect", "fxGrid", 1, (GX, GY, gw, gh)),
            place("Effect Name", "fxName", 1, (RWIN[0] + 12, 116, 420, 36)),
            place("Mix", "bigKnob", 3, (BKX, BKY, 300, BIGK + 46), extra=["IndexedEnabling/0/2/Parameter 2"])]
    for i in range(16):
        pick.append(place(f"Amount {i + 1}", "bigKnob", 4 + i, (BKX, BKY, 300, BIGK + 46),
                          extra=["IndexedEnabling/1/2/Parameter 2", f"IndexedEnabling/{i}/16/Parameter 1"]))
    pick.append(place("Mode", "modeButtons", 2, (RWIN[0] + 14, 404, mw, mh)))
    if delays:
        pick.append(place("Speed", "smallKnob", 20, (836, 488, 136, SMALLK + 36)))
        pick.append(place("Feedback", "smallKnob", 21, (976, 488, 136, SMALLK + 36)))
    else:
        pick.append(entry("Deco", "deco", {"version": 1, "handleName": "Data"}, (840, 490, 272, 104)))
    pick.append(place("Output", "smallKnob", 0, (1116, 488, 136, SMALLK + 36)))
    pick_q = [bbox_of(pick)]   # one group: every control on this page sits under a top-two-row Q-Link

    chain = [place("Mode", "chainMode", 2, (W - cmw - 20, 8, cmw, cmh))]
    for i in range(16):
        r, c = divmod(i, 4)
        chain.append(place(names[i], f"chain{i}", 4 + i, (CX0 + c * (CW + CG), CY0 + r * (CH + CG), CW, CH)))
    chain_q = [(CX0 - 4, CY0 + r * (CH + CG) - 3, 4 * CW + 3 * CG + 8, CH + 6) for r in range(4)]

    tabs = [tab_def("PICK", 0, "bg_pick.png", pick, pick_q), tab_def("CHAIN", 1, "bg_chain.png", chain, chain_q)]
    tui = {"pageData": {"version": 1, "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": local},
                        "replacementStrings": base["replacementStrings"], "info": {"version": 1, "type": "CompleteDescription"}, "tabs": tabs}}
    json.dump(tui, open(os.path.join(out, "TUI.json"), "w"), indent=1)

    pick_ql = {13: 1, 14: 3, 15: 2, 16: 0}
    if delays:
        pick_ql.update({9: 20, 10: 21})
    chain_ql = {}
    for i in range(16):
        r, c = divmod(i, 4)
        chain_ql[13 + c - 4 * r] = 4 + i
    prog = {1: 1, 2: 3, 3: 2, 4: 0}
    if delays:
        prog.update({5: 20, 6: 21})
    json.dump(qlinks_map([pick_ql, chain_ql], prog), open(os.path.join(out, "Q-Links.json"), "w"), indent=1)

    # ---------- previews ----------
    sel = {"Aesthetica": 2, "Mixtape 95": 12, "Fatal Error": 9, "Mall Verb": 7, "Ghost Echoes": 1}[plug]
    prev = Image.open(os.path.join(out, "bg_pick.png")).convert("RGBA")
    for i in range(16):
        r, c = divmod(i, 4)
        prev.alpha_composite(Image.open(os.path.join(out, f"fx{i:02d}_{'on' if i == sel else 'off'}.png")), (GX + c * (TW + TG), GY + r * (TH + TG)))
    def strip_frame(path, size, v):
        st = Image.open(path).convert("RGBA")
        f = int(round(v * (FRAMES - 1)))
        return st.crop((0, f * size, size, (f + 1) * size))
    prev.alpha_composite(strip_frame(os.path.join(out, "knob_big.png"), BIGK, 0.62), (int(BKX + (300 - BIGK) / 2), BKY))
    pd = ImageDraw.Draw(prev)
    def ptxt(txt, box, size, col):
        f = ImageFont.truetype(F_MONT, size); f.set_variation_by_axes([800])
        l, t, r, b = pd.textbbox((0, 0), txt, font=f)
        pd.text(((box[0] + box[2] - (r - l)) / 2 - l, (box[1] + box[3] - (b - t)) / 2 - t), txt, font=f, fill=col)
    vcol = rgb(val_col[2:]) if True else None
    ptxt(names[sel].upper(), (RWIN[0] + 12, 116, RWIN[0] + 432, 152), 26, rgb(pal["a1"]) if plug != "Mixtape 95" else (0, 0, 128))
    ptxt("62%", (BKX, BKY + BIGK + 2, BKX + 300, BKY + BIGK + 42), 28, vcol)
    for i in range(2):
        prev.alpha_composite(Image.open(os.path.join(out, f"mode{i}_{'on' if i == 0 else 'off'}.png")), (RWIN[0] + 14 + i * 212, 404))
    if delays:
        for sx, v, txt in [(836, 7 / 11, "1/8D"), (976, 0.45, "45%")]:
            prev.alpha_composite(strip_frame(os.path.join(out, "knob_small.png"), SMALLK, v), (sx + 22, 488))
            ptxt(txt, (sx, 488 + SMALLK + 2, sx + 136, 488 + SMALLK + 32), 20, vcol)
    else:
        st = Image.open(os.path.join(out, "deco_anim.png")).convert("RGBA")
        prev.alpha_composite(st.crop((0, 0, 272, 104)), (840, 490))
    prev.alpha_composite(strip_frame(os.path.join(out, "knob_small.png"), SMALLK, 24 / 36), (1116 + 22, 488))
    ptxt("0.0 DB", (1116, 488 + SMALLK + 2, 1252, 488 + SMALLK + 32), 20, vcol)
    prev.save(os.path.join(sdk, "plugins", plug, "gui_preview.png"))

    prev2 = Image.open(os.path.join(out, "bg_chain.png")).convert("RGBA")
    amounts = [0] * 16
    for k, v in {0: 0.4, 3: 0.7, 6: 0.25, 9: 0.55, sel: 0.8}.items():
        amounts[k] = v
    for i in range(16):
        r, c = divmod(i, 4)
        x, y = CX0 + c * (CW + CG), CY0 + r * (CH + CG)
        prev2.alpha_composite(Image.open(os.path.join(out, f"chain{i:02d}_{'on' if amounts[i] > 0 else 'off'}.png")), (x, y))
        prev2.alpha_composite(strip_frame(os.path.join(out, "knob_small.png"), CHAIN_K, amounts[i]), (x + CW - CHAIN_K - 16, y + (CH - CHAIN_K) // 2))
        pd2 = ImageDraw.Draw(prev2)
        f = ImageFont.truetype(F_MONT, 22); f.set_variation_by_axes([800])
        pd2.text((x + 16, y + 88), "%d%%" % round(amounts[i] * 100), font=f, fill=rgb(val_col[2:]) if plug != "Mall Verb" else rgb("#2b1d4f"))
    for i in range(2):
        prev2.alpha_composite(Image.open(os.path.join(out, f"cmode{i}_{'on' if i == 1 else 'off'}.png")), (W - cmw - 20 + i * 124, 8))
    prev2.save(os.path.join(sdk, "plugins", plug, "gui_preview_chain.png"))
    print("skin:", plug)


# =====================================================================================================
# VOX 2000
# =====================================================================================================
def build_vox(sdk):
    plug = "Vox 2000"
    pal = PAL[plug]
    out = os.path.join(sdk, "plugins", plug, "skins")
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        os.remove(os.path.join(out, f))
    focus_col = argb(pal["a1"])
    # 4 x 3 cells that line up with the Q-Link knobs
    cells = [[(1, "COMP", "EVENS OUT LEVEL"), (2, "ENHANCE", "DETAIL + BODY"), (3, "BRIGHTEN", "AIR + SPARKLE"), (4, "DE-ESS", "TAMES ESSES")],
             [(5, "PUSH", "UP FRONT"), (6, "REVERB", "SPACE"), (7, "DELAY SPEED", "NOTE VALUE"), (8, "DELAY AMOUNT", "ECHO LEVEL")],
             [(9, "DUCKING", "FX DUCK UNDER VOX"), (10, "MIC GATE", "CUTS ROOM NOISE"), (None, "", ""), (0, "OUTPUT", "LEVEL")]]
    X0, Y0, CWv, CHv, Gx, Gy = 30, 116, 300, 160, 6, 6
    KS = 112
    knob_strip(KS, pal, os.path.join(out, "knob.png"))
    anim_frames = anim_scope(280, 120, pal, os.path.join(out, "deco_anim.png"), 12, "scope")
    bg = base_bg(plug, pal, 21, horizon=470, sun_pos=(640, 470, 230), header=False)
    glitch_bands(bg, random.Random(5), n=6, maxshift=22, region=(0, 0, W * S, 76 * S))
    draw_header(bg, plug, pal)
    win95_window(bg, (14 * S, 78 * S, 1266 * S, 618 * S), "VOX2000.EXE - CHANNEL STRIP", pal, alpha=210)
    d = ImageDraw.Draw(bg)
    for r, row in enumerate(cells):
        for c, (p, cap, sub) in enumerate(row):
            x, y = X0 + c * (CWv + Gx), Y0 + r * (CHv + Gy)
            # cell panel
            lay = Image.new("RGBA", bg.size, (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            ld.rounded_rectangle([x * S, y * S, (x + CWv) * S, (y + CHv) * S], 14 * S, fill=(6, 14, 40, 170), outline=rgb(pal["a1"]) + (110,), width=2 * S)
            bg.alpha_composite(lay)
            if p is None:
                continue
            pixfont.draw_text(d, (x + 140) * S, (y + 28) * S, cap, 2.6 * S if len(cap) < 10 else 2.1 * S, (255, 255, 255, 255))
            pixfont.draw_text(d, (x + 140) * S, (y + 56) * S, sub, 1.5 * S, rgb(pal["a1"]) + (220,))
            # signal-flow arrow
            if c < 3 and row[c + 1][0] is not None:
                ax, ay = (x + CWv + 1) * S, (y + CHv / 2) * S
                d.polygon([(ax - 2 * S, ay - 7 * S), (ax + 5 * S, ay), (ax - 2 * S, ay + 7 * S)], fill=rgb(pal["a2"]) + (255,))
    scanlines(bg, 14)
    down(bg).convert("RGB").save(os.path.join(out, "bg.png"), optimize=True)

    kn = comp(KNOB_ACTS, [focus((0, 0, CWv, CHv), focus_col),
                          entry("knob", "Knob", strip_knob("knob.png", KS), (16, (CHv - KS) / 2, KS, KS)),
                          entry("value", "Label", label(30, "ffffffff", "left verticallyCentred"), (140, 84, 150, 44))])
    menu_kn = comp(MENU_ACTS + [act("Double Click", "Show Overlay", "menu overlay")], kn["componentsData"])
    anim = comp([], [entry("anim", "Image", {"version": 2, "imageType": "FilmStrip", "colour": "0", "image": "deco_anim.png",
                                             "numFrames": anim_frames, "handleName": "Parameter 0", "animated": True}, (0, 0, 280, 120))])
    base = base_tui(sdk, plug)
    overlays = [c for c in base["componentDefinitions"]["localComponentDefinitions"] if c["key"] in ("knob overlay", "knob overlay bipolar", "menu overlay")]
    local = [{"key": "voxKnob", "value": kn}, {"key": "voxMenuKnob", "value": menu_kn}, {"key": "deco", "value": anim}] + overlays
    kids, qm, qb = [], {}, []
    for r, row in enumerate(cells):
        for c, (p, cap, sub) in enumerate(row):
            x, y = X0 + c * (CWv + Gx), Y0 + r * (CHv + Gy)
            if p is None:
                kids.append(entry("Deco", "deco", {"version": 1, "handleName": "Data"}, (x + 10, y + 20, 280, 120)))
                continue
            kids.append(place(cap.title(), "voxMenuKnob" if p == 7 else "voxKnob", p, (x, y, CWv, CHv)))
            qm[13 + c - 4 * r] = p
        qb.append((X0 - 4, Y0 + r * (CHv + Gy) - 3, 4 * CWv + 3 * Gx + 8, CHv + 6))
    tabs = [tab_def("VOX", 0, "bg.png", kids, qb)]
    tui = {"pageData": {"version": 1, "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": local},
                        "replacementStrings": base["replacementStrings"], "info": {"version": 1, "type": "CompleteDescription"}, "tabs": tabs}}
    json.dump(tui, open(os.path.join(out, "TUI.json"), "w"), indent=1)
    json.dump(qlinks_map([qm], {q: q - 1 for q in range(1, 12)}), open(os.path.join(out, "Q-Links.json"), "w"), indent=1)

    # preview (Init preset values)
    vals = {1: (0.5, "50%"), 2: (0.4, "40%"), 3: (0.4, "40%"), 4: (0.4, "40%"), 5: (0.3, "30%"), 6: (0.25, "25%"), 7: (3 / 6, "1/8D"),
            8: (0.15, "15%"), 9: (0.5, "50%"), 10: (0.0, "0%"), 0: (24 / 36, "0.0 DB")}
    prev = Image.open(os.path.join(out, "bg.png")).convert("RGBA")
    st = Image.open(os.path.join(out, "knob.png")).convert("RGBA")
    pd = ImageDraw.Draw(prev)
    f = ImageFont.truetype(F_MONT, 28); f.set_variation_by_axes([800])
    for r, row in enumerate(cells):
        for c, (p, cap, sub) in enumerate(row):
            x, y = X0 + c * (CWv + Gx), Y0 + r * (CHv + Gy)
            if p is None:
                prev.alpha_composite(Image.open(os.path.join(out, "deco_anim.png")).convert("RGBA").crop((0, 0, 280, 120)), (x + 10, y + 20))
                continue
            v, txt = vals[p]
            fr = int(round(v * (FRAMES - 1)))
            prev.alpha_composite(st.crop((0, fr * KS, KS, (fr + 1) * KS)), (x + 16, y + (CHv - KS) // 2))
            pd.text((x + 140, y + 92), txt, font=f, fill=(255, 255, 255))
    prev.save(os.path.join(sdk, "plugins", plug, "gui_preview.png"))
    print("skin:", plug)


# =====================================================================================================
# INFINITE WARP
# =====================================================================================================
def warp_button(w, h, pal, on):
    W2, H2 = w * S, h * S
    img = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    a1, a2, a3 = rgb(pal["a1"]), rgb(pal["a2"]), rgb(pal["a3"])
    # tunnel of nested rectangles toward a vanishing point
    lay = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rectangle([4 * S, 4 * S, W2 - 5 * S, H2 - 5 * S], fill=(8, 0, 22, 240))
    cx, cy = W2 / 2, H2 * 0.44
    n = 14
    for k in range(n):
        t = (k / n) ** 1.7
        rw, rh = (W2 / 2 - 12 * S) * (1 - t * 0.96), (cy - 12 * S) * (1 - t * 0.96)
        col = mixc(a2, a1, k / n) if on else mixc((70, 50, 110), (40, 20, 70), k / n)
        d.rectangle([cx - rw, cy - rh, cx + rw, cy + rh], outline=col + (255 if on else 200,), width=max(1, int((2.4 - 1.6 * t) * S)))
    for corner in [(8 * S, 8 * S), (W2 - 8 * S, 8 * S), (8 * S, H2 - 8 * S), (W2 - 8 * S, H2 - 8 * S)]:
        d.line([corner, (cx, cy)], fill=(a2 if on else (70, 50, 110)) + (160,), width=S)
    if on:
        img.alpha_composite(glow(lay, 10 * S, 1.2))
    img.alpha_composite(lay)
    d = ImageDraw.Draw(img)
    txt = "WARP"
    sc = 10 * S
    tw = pixfont.text_width(txt, sc)
    tx, ty = (W2 - tw) / 2, H2 * 0.46 - 7 * sc / 2
    pixfont.draw_text(d, tx - 3 * S, ty, txt, sc, (255, 30, 90, 220) if on else (120, 40, 80, 160))
    pixfont.draw_text(d, tx + 3 * S, ty, txt, sc, (30, 240, 255, 220) if on else (40, 120, 140, 160))
    pixfont.draw_text(d, tx, ty, txt, sc, (255, 255, 255, 255) if on else (200, 190, 220, 255))
    sub = "WARPING..." if on else "TAP TO START"
    sw = pixfont.text_width(sub, 2.4 * S)
    pixfont.draw_text(d, (W2 - sw) / 2, H2 - 40 * S, sub, 2.4 * S, (a3 if on else (200, 190, 220)) + (255,))
    d.rectangle([4 * S, 4 * S, W2 - 5 * S, H2 - 5 * S], outline=(255, 255, 255, 255) if on else mixc(a2, (0, 0, 0), 0.4) + (255,), width=3 * S)
    return down(img)


def build_warp(sdk):
    plug = "Infinite Warp"
    pal = PAL[plug]
    out = os.path.join(sdk, "plugins", plug, "skins")
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        os.remove(os.path.join(out, f))
    focus_col = argb(pal["a2"])
    WB = (34, 116, 466, 330)
    DB = (34, 456, 466, 84)
    warp_button(WB[2], WB[3], pal, True).save(os.path.join(out, "warp1_on.png"))
    warp_button(WB[2], WB[3], pal, False).save(os.path.join(out, "warp1_off.png"))
    tile(DB[2], DB[3], pal, "Drop - back to dry", True).save(os.path.join(out, "warp0_on.png"))
    tile(DB[2], DB[3], pal, "Drop - back to dry", False).save(os.path.join(out, "warp0_off.png"))
    shapes, lengths, quants = ["Build Up", "Wind Down", "Swell"], ["1/2", "1", "2", "4", "8"], ["Now", "Beat", "Bar"]
    for i, s in enumerate(shapes):
        pill(224, 52, pal, s, True).save(os.path.join(out, f"shape{i}_on.png")); pill(224, 52, pal, s, False).save(os.path.join(out, f"shape{i}_off.png"))
    for i, s in enumerate(lengths):
        pill(132, 48, pal, s, True).save(os.path.join(out, f"len{i}_on.png")); pill(132, 48, pal, s, False).save(os.path.join(out, f"len{i}_off.png"))
    for i, s in enumerate(quants):
        pill(84, 48, pal, s, True).save(os.path.join(out, f"q{i}_on.png")); pill(84, 48, pal, s, False).save(os.path.join(out, f"q{i}_off.png"))
    KS = 100
    knob_strip(KS, pal, os.path.join(out, "knob.png"))

    bg = base_bg(plug, pal, 31, horizon=460, sun_pos=(900, 460, 240), header=False)
    glitch_bands(bg, random.Random(9), n=6, maxshift=22, region=(0, 0, W * S, 76 * S))
    draw_header(bg, plug, pal)
    win95_window(bg, (14 * S, 78 * S, 520 * S, 618 * S), "WARP.EXE", pal, alpha=215)
    win95_window(bg, (532 * S, 78 * S, 1266 * S, 618 * S), "RECIPE.EXE", pal, alpha=215)
    d = ImageDraw.Draw(bg)
    capc = (255, 255, 255, 255)
    # LCD panel for the recipe
    lay = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.rectangle([552 * S, 116 * S, 1246 * S, 224 * S], fill=(4, 20, 24, 255), outline=rgb(pal["a2"]) + (255,), width=2 * S)
    for y in range(118 * S, 224 * S, 3 * S):
        ld.line([(554 * S, y), (1244 * S, y)], fill=(5, 217, 232, 18), width=S)
    bg.alpha_composite(lay)
    pixfont.draw_text(d, 566 * S, 126 * S, "RECIPE #  (TURN TO BROWSE 999 TRANSITIONS)", 1.6 * S, rgb(pal["a2"]) + (220,))
    for (x, y, t) in [(552, 240, "SHAPE"), (552, 330, "LENGTH (BARS)"), (552, 426, "MIX"), (690, 426, "INTENSITY"), (828, 426, "OUTPUT"), (990, 426, "START ON")]:
        pixfont.draw_text(d, x * S, y * S, t, 2 * S, capc)
    pixfont.draw_text(d, 40 * S, 556 * S, "WARP = START   DROP = BACK TO DRY", 1.6 * S, (255, 255, 255, 200))
    pixfont.draw_text(d, 40 * S, 576 * S, "TAILS RING OUT. SWELL RETURNS BY ITSELF.", 1.6 * S, (255, 255, 255, 160))
    scanlines(bg, 14)
    down(bg).convert("RGB").save(os.path.join(out, "bg.png"), optimize=True)

    warp_kids = [focus((0, 0, WB[2], DB[1] + DB[3] - WB[1]), focus_col),
                 entry("warp", "Button", {"version": 2, "onImage": "warp1_on.png", "offImage": "warp1_off.png", "buttonId": 1,
                                          "numButtonsInGroup": 2, "handleName": "Data", "gestureBehaviour": "Instant"}, (0, 0, WB[2], WB[3])),
                 entry("drop", "Button", {"version": 2, "onImage": "warp0_on.png", "offImage": "warp0_off.png", "buttonId": 0,
                                          "numButtonsInGroup": 2, "handleName": "Data", "gestureBehaviour": "Instant"}, (0, DB[1] - WB[1], DB[2], DB[3]))]
    warp_comp = comp(MENU_ACTS, warp_kids)
    recipe = comp([act("Mouse Down", "Q-Link"), act("Double Click", "Show Overlay", "knob overlay"), act("Enter Pressed", "Show Overlay", "knob overlay")],
                  [focus((0, 0, 666, 74), focus_col),
                   entry("recipe", "Knob", {"version": 4, "knobType": "ValueSlider",
                                            "textStyle": tstyle(44, argb(pal["a2"]), "left verticallyCentred"),
                                            "dragOrientation": "Vertical", "handleName": "Data"}, (6, 0, 660, 74))])
    shape_c, (sw_, sh_) = radio_comp("shape", 3, 224, 52, 11, focus_col)
    len_c, (lw_, lh_) = radio_comp("len", 5, 132, 48, 8, focus_col)
    q_c, (qw_, qh_) = radio_comp("q", 3, 84, 48, 6, focus_col)
    kn = knob_comp("knob.png", KS, 130, 30, "ffffffff", focus_col, value_size=22)
    base = base_tui(sdk, plug)
    overlays = [c for c in base["componentDefinitions"]["localComponentDefinitions"] if c["key"] in ("knob overlay", "knob overlay bipolar", "menu overlay")]
    local = [{"key": "warpButtons", "value": warp_comp}, {"key": "recipe", "value": recipe}, {"key": "shapes", "value": shape_c},
             {"key": "lengths", "value": len_c}, {"key": "quant", "value": q_c}, {"key": "knob", "value": kn}] + overlays
    kids = [place("Warp", "warpButtons", 1, (WB[0], WB[1], WB[2], DB[1] + DB[3] - WB[1])),
            place("Recipe", "recipe", 2, (566, 146, 666, 74)),
            place("Shape", "shapes", 4, (552, 262, sw_, sh_)),
            place("Length", "lengths", 3, (552, 352, lw_, lh_)),
            place("Mix", "knob", 5, (552, 448, 130, KS + 36)),
            place("Intensity", "knob", 7, (690, 448, 130, KS + 36)),
            place("Output", "knob", 0, (828, 448, 130, KS + 36)),
            place("Quantize", "quant", 6, (990, 470, qw_, qh_))]
    qb = [bbox_of(kids)]
    tabs = [tab_def("WARP", 0, "bg.png", kids, qb)]
    tui = {"pageData": {"version": 1, "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": local},
                        "replacementStrings": base["replacementStrings"], "info": {"version": 1, "type": "CompleteDescription"}, "tabs": tabs}}
    json.dump(tui, open(os.path.join(out, "TUI.json"), "w"), indent=1)
    json.dump(qlinks_map([{13: 2, 14: 4, 15: 3, 16: 1, 9: 5, 10: 7, 11: 6, 12: 0}], {1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 0}),
              open(os.path.join(out, "Q-Links.json"), "w"), indent=1)

    prev = Image.open(os.path.join(out, "bg.png")).convert("RGBA")
    prev.alpha_composite(Image.open(os.path.join(out, "warp1_on.png")), (WB[0], WB[1]))
    prev.alpha_composite(Image.open(os.path.join(out, "warp0_off.png")), (DB[0], DB[1]))
    pd = ImageDraw.Draw(prev)
    f = ImageFont.truetype(F_MONT, 40); f.set_variation_by_axes([800])
    pd.text((572, 158), "042 Wash+Phase+Rise+HP", font=f, fill=rgb(pal["a2"]))
    for i in range(3):
        prev.alpha_composite(Image.open(os.path.join(out, f"shape{i}_{'on' if i == 0 else 'off'}.png")), (552 + i * 235, 262))
    for i in range(5):
        prev.alpha_composite(Image.open(os.path.join(out, f"len{i}_{'on' if i == 2 else 'off'}.png")), (552 + i * 140, 352))
    for i in range(3):
        prev.alpha_composite(Image.open(os.path.join(out, f"q{i}_{'on' if i == 2 else 'off'}.png")), (990 + i * 90, 470))
    st = Image.open(os.path.join(out, "knob.png")).convert("RGBA")
    f2 = ImageFont.truetype(F_MONT, 22); f2.set_variation_by_axes([800])
    for x, v, t in [(552, 1.0, "100%"), (690, 0.75, "75%"), (828, 24 / 36, "0.0 DB")]:
        fr = int(round(v * (FRAMES - 1)))
        prev.alpha_composite(st.crop((0, fr * KS, KS, (fr + 1) * KS)), (x + 15, 448))
        l, tt, r, b = pd.textbbox((0, 0), t, font=f2)
        pd.text((x + (130 - (r - l)) / 2, 448 + KS + 4), t, font=f2, fill=(255, 255, 255))
    prev.save(os.path.join(sdk, "plugins", plug, "gui_preview.png"))
    print("skin:", plug)


if __name__ == "__main__":
    sdk = sys.argv[1]
    which = sys.argv[2:] or GRID + ["Vox 2000", "Infinite Warp"]
    for p in which:
        if p in GRID:
            build_grid(sdk, p)
        elif p == "Vox 2000":
            build_vox(sdk)
        elif p == "Infinite Warp":
            build_warp(sdk)
