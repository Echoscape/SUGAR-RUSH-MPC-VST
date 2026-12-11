#!/usr/bin/env python3
"""ECHOSCAPE touch screens for Lift Off and Sugar Rush (MPC standalone), plus their store art.

Usage:  python3 echoscape_skins.py <sdk root> "Lift Off" | "Sugar Rush"
Writes plugins/<Name>/skins/ (TUI.json, Q-Links.json, PNGs, browser_images/soundsmode.png) and
plugins/<Name>/art/ (gui_preview.png 1280x628, tile.png 270x110, banner.png, social-preview.png).
All artwork is drawn here from code (original designs). Needs Pillow. Reuses the drawing and TUI helpers
of vapor.py (the ECHOSCAPE Vapor pack skins).
"""
import json
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pixfont  # noqa: E402
import vapor as V  # noqa: E402

S, W, H = V.S, V.W, V.H
rgb, argb, mixc, down, glow, font = V.rgb, V.argb, V.mixc, V.down, V.glow, V.font
F_ARCHIVO, F_MONT, F_ANTON = V.F_ARCHIVO, V.F_MONT, V.F_ANTON


def mont(size, weight=800):
    f = ImageFont.truetype(F_MONT, int(size))
    f.set_variation_by_axes([weight])
    return f


def text_center(d, box, txt, f, fill, stroke=0, stroke_fill=None):
    l, t, r, b = d.textbbox((0, 0), txt, font=f, stroke_width=stroke)
    x = box[0] + (box[2] - box[0] - (r - l)) / 2 - l
    y = box[1] + (box[3] - box[1] - (b - t)) / 2 - t
    d.text((x, y), txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)


def strip_frame(path, size_w, size_h, frame):
    st = Image.open(path).convert("RGBA")
    return st.crop((0, frame * size_h, size_w, (frame + 1) * size_h))


def rounded_panel(img, box, r, fill, outline=None, width=2, shadow=True):
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([box[0] + 4 * S, box[1] + 8 * S, box[2] + 4 * S, box[3] + 8 * S], r, fill=(0, 0, 0, 70))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8 * S)))
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).rounded_rectangle(box, r, fill=fill, outline=outline, width=width * S if outline else 0)
    img.alpha_composite(lay)


def write_tui(out, sdk, plug, local_extra, kids, qb):
    base = V.base_tui(sdk, plug)
    overlays = [c for c in base["componentDefinitions"]["localComponentDefinitions"] if c["key"] in ("knob overlay", "knob overlay bipolar", "menu overlay")]
    tui = {"pageData": {"version": 1, "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": local_extra + overlays},
                        "replacementStrings": base["replacementStrings"], "info": {"version": 1, "type": "CompleteDescription"},
                        "tabs": [V.tab_def("MAIN", 0, "bg.png", kids, qb)]}}
    json.dump(tui, open(os.path.join(out, "TUI.json"), "w"), indent=1)


def pill_img(w, h, label, on, pal, light=False, fsize=None):
    """Rounded pill button (final resolution)."""
    W2, H2 = w * S, h * S
    img = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    a1, a2 = rgb(pal["a1"]), rgb(pal["a2"])
    pad = 3 * S
    box = (pad, pad, W2 - pad - 1, H2 - pad - 1)
    lay = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    rad = (H2 - 2 * pad) // 2
    if on:
        g = Image.new("RGBA", (W2, H2))
        gd = ImageDraw.Draw(g)
        for x in range(W2):
            gd.line([(x, 0), (x, H2)], fill=mixc(a1, a2, x / max(1, W2 - 1)) + (255,))
        m = Image.new("L", (W2, H2), 0)
        ImageDraw.Draw(m).rounded_rectangle(box, rad, fill=255)
        lay.paste(g, (0, 0), m)
        # gloss
        gl = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
        ImageDraw.Draw(gl).rounded_rectangle([box[0] + 6 * S, box[1] + 3 * S, box[2] - 6 * S, box[1] + (box[3] - box[1]) * 0.45], rad, fill=(255, 255, 255, 70))
        lay.alpha_composite(gl)
        d.rounded_rectangle(box, rad, outline=(255, 255, 255, 255), width=2 * S)
        img.alpha_composite(glow(lay, 5 * S, 0.9))
        txt = (255, 255, 255, 255)
    else:
        if light:
            d.rounded_rectangle(box, rad, fill=(255, 255, 255, 200), outline=a1 + (150,), width=2 * S)
            txt = rgb(pal["ink"]) + (255,)
        else:
            d.rounded_rectangle(box, rad, fill=(10, 6, 30, 200), outline=mixc(a2, (0, 0, 0), 0.35) + (255,), width=2 * S)
            txt = (225, 225, 255, 255)
    img.alpha_composite(lay)
    d = ImageDraw.Draw(img)
    f = mont((fsize or min(20, h * 0.42)) * S, 800)
    text_center(d, box, label, f, txt, stroke=(2 * S if on else 0), stroke_fill=(30, 0, 50, 140) if on else None)
    return down(img)


def knob_cell_kids(strip, ks, w, focus_col, value_col, value_size):
    kx = (w - ks) / 2
    return [V.focus((0, 0, w, ks + 40), focus_col),
            V.entry("knob", "Knob", V.strip_knob(strip, ks), (kx, 0, ks, ks)),
            V.entry("value", "Label", V.label(value_size, value_col), (0, ks + 4, w, 32))]


def paste_knob(prev, strip_path, ks, x, y, w, v, txt, colr, fsz=22):
    fr = int(round(v * (V.FRAMES - 1)))
    prev.alpha_composite(strip_frame(strip_path, ks, ks, fr), (int(x + (w - ks) / 2), int(y)))
    d = ImageDraw.Draw(prev)
    text_center(d, (x, y + ks + 4, x + w, y + ks + 36), txt, mont(fsz), colr)


# =====================================================================================================
# LIFT OFF
# =====================================================================================================
LO_PAL = dict(top="#05021c", bot="#ff3ea5", sun=("#ffe14d", "#ff3ea5"), grid="#3df2ff", a1="#ff3ea5", a2="#3df2ff",
              a3="#ffe14d", text="#ffffff", win="#140a3a", winbar=("#2a0a6b", "#ff3ea5"), dark="#07031c", floor="#12052e")
LO_KANA = "リフトオフ"
METER = (30, 92, 290, 520)            # x, y, w, h of the launch meter (strip frames are w x h)
METER_FRAMES = 17                     # 0..16 lit segments


def rocket(d, cx, cy, sc, flame=1.0, pal=LO_PAL):
    """A small original rocket drawn with polygons, nose up, centred on (cx, cy)."""
    a1, a2 = rgb(pal["a1"]), rgb(pal["a2"])
    w, h = 26 * sc, 70 * sc
    # flame
    if flame > 0:
        fl = [(cx - w * 0.38, cy + h * 0.32), (cx, cy + h * (0.32 + 0.55 * flame)), (cx + w * 0.38, cy + h * 0.32)]
        d.polygon(fl, fill=(255, 210, 60, 230))
        fl2 = [(cx - w * 0.2, cy + h * 0.32), (cx, cy + h * (0.32 + 0.32 * flame)), (cx + w * 0.2, cy + h * 0.32)]
        d.polygon(fl2, fill=(255, 255, 230, 255))
    # fins
    d.polygon([(cx - w * 0.5, cy + h * 0.05), (cx - w * 0.95, cy + h * 0.36), (cx - w * 0.5, cy + h * 0.3)], fill=a1 + (255,))
    d.polygon([(cx + w * 0.5, cy + h * 0.05), (cx + w * 0.95, cy + h * 0.36), (cx + w * 0.5, cy + h * 0.3)], fill=a1 + (255,))
    # body
    d.rounded_rectangle([cx - w * 0.5, cy - h * 0.25, cx + w * 0.5, cy + h * 0.33], 6 * sc, fill=(245, 245, 255, 255))
    d.polygon([(cx - w * 0.5, cy - h * 0.22), (cx, cy - h * 0.62), (cx + w * 0.5, cy - h * 0.22)], fill=a1 + (255,))
    # window
    d.ellipse([cx - w * 0.24, cy - h * 0.14, cx + w * 0.24, cy - h * 0.14 + w * 0.48], fill=a2 + (255,), outline=(40, 20, 80, 255), width=max(1, int(2 * sc)))
    d.rectangle([cx - w * 0.5, cy + h * 0.14, cx + w * 0.5, cy + h * 0.2], fill=a1 + (255,))


def lo_meter_strip(path):
    mw, mh = METER[2], METER[3]
    strip = Image.new("RGBA", (mw, mh * METER_FRAMES), (0, 0, 0, 0))
    a1, a2, a3 = rgb(LO_PAL["a1"]), rgb(LO_PAL["a2"]), rgb(LO_PAL["a3"])
    tube = (78 * S, 26 * S, 158 * S, (mh - 28) * S)     # x0, y0, x1, y1 of the segment tube
    nseg = 16
    seg_h = (tube[3] - tube[1]) / nseg
    for f in range(METER_FRAMES):
        img = Image.new("RGBA", (mw * S, mh * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        # tube body
        d.rounded_rectangle([tube[0] - 10 * S, tube[1] - 12 * S, tube[2] + 10 * S, tube[3] + 12 * S], 22 * S, fill=(6, 3, 22, 235),
                            outline=mixc(a2, (0, 0, 0), 0.25) + (255,), width=3 * S)
        lit = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lit)
        for k in range(nseg):
            y1 = tube[3] - k * seg_h
            y0 = y1 - seg_h + 4 * S
            t = k / (nseg - 1)
            col = mixc(a2, a1, min(1, t * 1.4)) if t < 0.72 else mixc(a1, a3, (t - 0.72) / 0.28)
            if k < f:
                ld.rounded_rectangle([tube[0], y0, tube[2], y1], 6 * S, fill=col + (255,))
                ld.rectangle([tube[0] + 6 * S, y0 + 3 * S, tube[0] + 16 * S, y1 - 3 * S], fill=(255, 255, 255, 90))
            else:
                d.rounded_rectangle([tube[0], y0, tube[2], y1], 6 * S, fill=mixc(col, (0, 0, 0), 0.82) + (255,))
        img.alpha_composite(glow(lit, 9 * S, 1.3))
        img.alpha_composite(lit)
        # scale ticks + numbers on the right
        for k in range(0, nseg + 1, 4):
            y = tube[3] - k * seg_h
            d.line([(tube[2] + 14 * S, y), (tube[2] + 30 * S, y)], fill=(255, 255, 255, 170), width=2 * S)
            pixfont.draw_text(d, tube[2] + 36 * S, y - 7 * S, "%d" % (k * 100 // nseg), 2 * S, (255, 255, 255, 200))
        # rocket rides the top of the fill
        ry = tube[3] - f * seg_h - 40 * S
        ry = max(tube[1] + 18 * S, ry)
        rl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        rocket(ImageDraw.Draw(rl), (tube[0] + tube[2]) / 2, ry, 1.05 * S, flame=0.25 + 0.75 * f / nseg)
        if f > 0:
            img.alpha_composite(glow(rl, 6 * S, 0.9))
        img.alpha_composite(rl)
        strip.paste(down(img), (0, f * mh))
    strip.save(path, optimize=True)


def lo_backdrop(w, h, horizon, seed=3, sun=None, header=True):
    img = V.vgrad(w, h, [(0, rgb(LO_PAL["top"])), (0.55, rgb("#2a0a5e")), (0.8, mixc(rgb("#2a0a5e"), rgb(LO_PAL["bot"]), 0.6)), (1, rgb(LO_PAL["bot"]))]).convert("RGBA")
    rnd = random.Random(seed)
    d = ImageDraw.Draw(img)
    for _ in range(int(w * h / (S * S) / 900)):
        x, y = rnd.uniform(0, w), rnd.uniform(0, horizon)
        a = int(rnd.uniform(70, 230))
        r = rnd.choice([1, 1, 1, 2]) * S * 0.6
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))
    if sun:
        V.sun(img, sun[0], sun[1], sun[2], LO_PAL["sun"][0], LO_PAL["sun"][1], stripes=8)
    floor = V.vgrad(w, h - horizon, [(0, rgb("#2a0638")), (1, rgb(LO_PAL["floor"]))])
    img.alpha_composite(floor, (0, horizon))
    V.grid_floor(img, horizon, LO_PAL["grid"], alpha=110)
    # vapor trails rising off the horizon
    tr = Image.new("RGBA", img.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(tr)
    for k in range(3):
        x0 = w * (0.62 + 0.12 * k)
        pts = [(x0 + math.sin(t * 3 + k) * 20 * S, horizon - t * horizon * 0.95) for t in [i / 40 for i in range(41)]]
        td.line(pts, fill=(255, 255, 255, 60), width=int((10 - 2 * k) * S))
    img.alpha_composite(tr.filter(ImageFilter.GaussianBlur(6 * S)))
    return img


def lo_header(img):
    pal = LO_PAL
    tw = V.chrome_title(img, 16 * S, 4 * S, "LIFT OFF", 38, pal)
    kx = 18 * S + tw + 10 * S
    V.kana(img, kx, 8 * S, LO_KANA, 20, pal["text"], 230)
    V.pix_text_fx(img, kx, 42 * S, "ONE-MACRO TRANSITION FX", 2 * S, (255, 255, 255, 255), split=False)
    V.badge(img, (W - 16) * S, 18 * S, pal)


def build_liftoff(sdk):
    plug, pal = "Lift Off", LO_PAL
    out = os.path.join(sdk, "plugins", plug, "skins")
    art = os.path.join(sdk, "plugins", plug, "art")
    os.makedirs(out, exist_ok=True); os.makedirs(art, exist_ok=True)
    for f in os.listdir(out):
        p = os.path.join(out, f)
        if os.path.isfile(p):
            os.remove(p)
    focus_col = argb(pal["a3"])
    # ---- widgets
    lo_meter_strip(os.path.join(out, "meter.png"))
    KS = 96
    V.knob_strip(KS, pal, os.path.join(out, "knob.png"))
    rides = ["MANUAL", "1 BAR", "2 BARS", "4 BARS", "8 BARS", "16 BARS"]
    curves = ["LINEAR", "SLOW", "FAST", "STEPS"]
    drops = ["CUT", "TAIL"]
    RW, RH, CWp, DWp = 138, 46, 140, 110
    for i, s in enumerate(rides):
        pill_img(RW, RH, s, True, pal).save(os.path.join(out, f"ride{i}_on.png")); pill_img(RW, RH, s, False, pal).save(os.path.join(out, f"ride{i}_off.png"))
    for i, s in enumerate(curves):
        pill_img(CWp, RH, s, True, pal).save(os.path.join(out, f"curve{i}_on.png")); pill_img(CWp, RH, s, False, pal).save(os.path.join(out, f"curve{i}_off.png"))
    for i, s in enumerate(drops):
        pill_img(DWp, RH, s, True, pal).save(os.path.join(out, f"drop{i}_on.png")); pill_img(DWp, RH, s, False, pal).save(os.path.join(out, f"drop{i}_off.png"))

    # ---- layout
    RX = 344                                   # right side x
    ROW_RIDE, ROW_CURVE = 112, 196
    CELL_W, CELL_H, CG = 176, 172, 8
    KY0 = 268
    knobs_a = [(6, "FILTER", "HIGH-PASS SWEEP"), (7, "GATE", "TEMPO CHOP"), (8, "REVERB", "WASH"), (9, "DELAY", "DOTTED 1/8"), (4, "MIX", "DRY / WET")]
    knobs_b = [(10, "NOISE", "WHITE-NOISE RISER"), (11, "PITCH", "UP TO +12"), (12, "WIDTH", "STEREO SPREAD"), (13, "CRUSH", "BITS + RATE"), (0, "OUTPUT", "LEVEL")]

    # ---- background
    bg = lo_backdrop(W * S, H * S, 470 * S, seed=11, sun=(1010 * S, 470 * S, 200 * S), header=False)
    V.glitch_bands(bg, random.Random(4), n=5, maxshift=18, region=(0, 0, W * S, 76 * S))
    lo_header(bg)
    d = ImageDraw.Draw(bg)
    # launch pad panel (left)
    rounded_panel(bg, (14 * S, 82 * S, 328 * S, 618 * S), 20 * S, (8, 4, 30, 205), outline=rgb(pal["a2"]) + (160,))
    pixfont.draw_text(d, 34 * S, 94 * S, "LIFT", 3.2 * S, rgb(pal["a3"]) + (255,))
    pixfont.draw_text(d, 34 * S, 122 * S, "DRAG UP TO BUILD", 1.5 * S, (255, 255, 255, 190))
    # right panels
    rounded_panel(bg, (RX - 6 * S if False else (RX - 6) * S, 82 * S, 1266 * S, 254 * S), 20 * S, (8, 4, 30, 195), outline=rgb(pal["a1"]) + (150,))
    pixfont.draw_text(d, (RX + 10) * S, (ROW_RIDE - 22) * S, "AUTO RIDE  (BUILDS IN TIME WITH THE SONG)", 1.7 * S, (255, 255, 255, 230))
    pixfont.draw_text(d, (RX + 10) * S, (ROW_CURVE - 22) * S, "CURVE", 1.7 * S, (255, 255, 255, 230))
    pixfont.draw_text(d, (RX + 10 + 4 * (CWp + 8) + 26) * S, (ROW_CURVE - 22) * S, "DROP", 1.7 * S, (255, 255, 255, 230))
    for row, ky in ((knobs_a, KY0), (knobs_b, KY0 + CELL_H + 4)):
        for c, (p, cap, sub) in enumerate(row):
            x = RX + c * (CELL_W + CG)
            accent = pal["a3"] if p in (4, 0) else (pal["a2"] if row is knobs_a else pal["a1"])
            rounded_panel(bg, (x * S, ky * S, (x + CELL_W) * S, (ky + CELL_H - 4) * S), 16 * S, (8, 4, 30, 200), outline=rgb(accent) + (170,), shadow=False)
            tw = pixfont.text_width(cap, 2.3 * S)
            pixfont.draw_text(d, x * S + (CELL_W * S - tw) / 2, (ky + 10) * S, cap, 2.3 * S, rgb(accent) + (255,))
            sw = pixfont.text_width(sub, 1.2 * S)
            pixfont.draw_text(d, x * S + (CELL_W * S - sw) / 2, (ky + 30) * S, sub, 1.2 * S, (255, 255, 255, 150))
    V.scanlines(bg, 12)
    down(bg).convert("RGB").save(os.path.join(out, "bg.png"), optimize=True)

    # ---- TUI
    mx, my, mw, mh = METER
    meter = V.comp(V.KNOB_ACTS, [V.focus((0, 0, mw, mh + 60), focus_col),
                                 V.entry("meter", "Knob", {"version": 3, "knobType": "FilmStrip", "filmStrip": "meter.png", "numFrames": METER_FRAMES,
                                                           "invert": False, "dragOrientation": "Vertical", "handleName": "Data"}, (0, 0, mw, mh)),
                                 V.entry("value", "Label", V.label(40, argb(pal["a3"])), (0, mh - 4, mw, 56))])
    kn = V.comp(V.KNOB_ACTS, knob_cell_kids("knob.png", KS, CELL_W, focus_col, "ffffffff", 22))
    ride_c, (rw_, rh_) = V.radio_comp("ride", 6, RW, RH, 7, focus_col)
    curve_c, (cw_, ch_) = V.radio_comp("curve", 4, CWp, RH, 8, focus_col)
    drop_c, (dw_, dh_) = V.radio_comp("drop", 2, DWp, RH, 8, focus_col)
    local = [{"key": "meter", "value": meter}, {"key": "knob", "value": kn}, {"key": "rides", "value": ride_c},
             {"key": "curves", "value": curve_c}, {"key": "drops", "value": drop_c}]
    kids = [V.place("Lift", "meter", 1, (mx, my + 50, mw, mh + 56)),
            V.place("Auto Ride", "rides", 2, (RX + 8, ROW_RIDE, rw_, rh_)),
            V.place("Curve", "curves", 3, (RX + 8, ROW_CURVE, cw_, ch_)),
            V.place("Drop", "drops", 5, (RX + 8 + 4 * (CWp + 8) + 24, ROW_CURVE, dw_, dh_))]
    for row, ky in ((knobs_a, KY0), (knobs_b, KY0 + CELL_H + 4)):
        for c, (p, cap, sub) in enumerate(row):
            kids.append(V.place(cap.title(), "knob", p, (RX + c * (CELL_W + CG), ky + 46, CELL_W, KS + 40)))
    qb = [(RX - 2, KY0 - 2, 4 * CELL_W + 3 * CG + 4, CELL_H),
          (RX - 2, KY0 + CELL_H + 2, 4 * CELL_W + 3 * CG + 4, CELL_H),
          (RX + 2, ROW_RIDE - 6, 900, ROW_CURVE + RH - ROW_RIDE + 12)]
    write_tui(out, sdk, plug, local, kids, qb)
    qm = {13: 1, 14: 2, 15: 3, 16: 5, 9: 6, 10: 7, 11: 8, 12: 9, 5: 10, 6: 11, 7: 12, 8: 13, 1: 4, 2: 0}
    json.dump(V.qlinks_map([qm], {1: 1, 2: 6, 3: 7, 4: 8, 5: 9, 6: 10, 7: 11, 8: 12, 9: 13, 10: 4, 11: 2, 12: 3, 13: 5, 14: 0}),
              open(os.path.join(out, "Q-Links.json"), "w"), indent=1)

    # ---- preview: the "Classic Build" preset with LIFT at 75 %
    prev = Image.open(os.path.join(out, "bg.png")).convert("RGBA")
    prev.alpha_composite(strip_frame(os.path.join(out, "meter.png"), mw, mh, 12), (mx, my + 50))
    pd = ImageDraw.Draw(prev)
    text_center(pd, (mx, my + 50 + mh - 4, mx + mw, my + 50 + mh + 52), "75%", mont(40), rgb(pal["a3"]))
    for i in range(6):
        prev.alpha_composite(Image.open(os.path.join(out, f"ride{i}_{'on' if i == 0 else 'off'}.png")), (RX + 8 + i * (RW + 7), ROW_RIDE))
    for i in range(4):
        prev.alpha_composite(Image.open(os.path.join(out, f"curve{i}_{'on' if i == 0 else 'off'}.png")), (RX + 8 + i * (CWp + 8), ROW_CURVE))
    for i in range(2):
        prev.alpha_composite(Image.open(os.path.join(out, f"drop{i}_{'on' if i == 0 else 'off'}.png")), (RX + 8 + 4 * (CWp + 8) + 24 + i * (DWp + 8), ROW_CURVE))
    vals = {6: 70, 7: 60, 8: 50, 9: 40, 4: 100, 10: 30, 11: 0, 12: 50, 13: 0}
    for row, ky in ((knobs_a, KY0), (knobs_b, KY0 + CELL_H + 4)):
        for c, (p, cap, sub) in enumerate(row):
            x = RX + c * (CELL_W + CG)
            if p == 0:
                paste_knob(prev, os.path.join(out, "knob.png"), KS, x, ky + 46, CELL_W, 24 / 36, "0.0 dB", (255, 255, 255))
            else:
                paste_knob(prev, os.path.join(out, "knob.png"), KS, x, ky + 46, CELL_W, vals[p] / 100, "%d%%" % vals[p], (255, 255, 255))
    prev.convert("RGB").save(os.path.join(art, "gui_preview.png"))
    lo_store_art(art, os.path.join(out, "browser_images"))
    print("skin:", plug)


def lo_title(img, cx, y, size, max_w):
    while True:
        tmp = Image.new("RGBA", (4000 * S, 400 * S))
        w = V.chrome_title(tmp, 0, 0, "LIFT OFF", size, LO_PAL)
        if w <= max_w or size <= 10:
            break
        size -= 2
    V.chrome_title(img, int(cx - w / 2), y, "LIFT OFF", size, LO_PAL)


def lo_store_art(art, browser_dir):
    gui = Image.open(os.path.join(art, "gui_preview.png")).convert("RGBA")
    os.makedirs(browser_dir, exist_ok=True)
    # tile 270 x 110 (MPC Instruments browser)
    w, h = 270 * S, 110 * S
    img = lo_backdrop(w, h, 92 * S, seed=5, sun=(int(w * 0.78), 92 * S, 40 * S))
    rl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    rocket(ImageDraw.Draw(rl), 40 * S, 58 * S, 0.75 * S, flame=1.0)
    img.alpha_composite(glow(rl, 5 * S, 1.0)); img.alpha_composite(rl)
    lo_title(img, w // 2 + 22 * S, 6 * S, 40, 200 * S)
    tag = "ECHOSCAPE"
    V.pix_text_fx(img, int(w / 2 + 22 * S - pixfont.text_width(tag, 1.6 * S) / 2), 84 * S, tag, 1.6 * S, (255, 255, 255, 255))
    V.scanlines(img, 14)
    t = down(img).convert("RGB")
    t.save(os.path.join(art, "tile.png")); t.save(os.path.join(browser_dir, "soundsmode.png"))
    # banner 1280 x 320
    w, h = 1280 * S, 320 * S
    img = lo_backdrop(w, h, 262 * S, seed=8, sun=(w // 2, 262 * S, 120 * S))
    lo_title(img, w // 2, 14 * S, 120, 1000 * S)
    sub = "ONE-MACRO TRANSITION FX FOR MPC, WINDOWS + LINUX"
    V.pix_text_fx(img, int((w - pixfont.text_width(sub, 3 * S)) / 2), 214 * S, sub, 3 * S, (255, 255, 255, 255))
    for x in (120, 1160):
        rl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        rocket(ImageDraw.Draw(rl), x * S, 150 * S, 1.6 * S, flame=1.0)
        img.alpha_composite(glow(rl, 8 * S, 1.0)); img.alpha_composite(rl)
    V.scanlines(img, 14)
    down(img).convert("RGB").save(os.path.join(art, "banner.png"))
    # social preview 1280 x 640 with the GUI inset
    social(art, gui, lo_backdrop(1280 * S, 640 * S, 470 * S, seed=9, sun=(640 * S, 470 * S, 230 * S)),
           lambda img: lo_title(img, 640 * S, 8 * S, 110, 1000 * S), LO_PAL["a2"], "ECHOSCAPE  -  FOR MPC STANDALONE, WINDOWS VST3 + LINUX CLAP")


def social(art, gui, img, title_fn, frame_col, tag, light=False):
    w, h = img.size
    title_fn(img)
    gh = 380 * S
    g = gui.resize((int(gh * 1280 / 628), gh), Image.LANCZOS)
    gx, gy = (w - g.width) // 2, 196 * S
    frame = Image.new("RGBA", (g.width + 10 * S, g.height + 10 * S), rgb(frame_col) + (255,))
    gl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gl.paste(frame, (gx - 5 * S, gy - 5 * S))
    img.alpha_composite(glow(gl, 20 * S, 1.0))
    img.alpha_composite(frame, (gx - 5 * S, gy - 5 * S))
    img.alpha_composite(g, (gx, gy))
    col = (60, 20, 90, 255) if light else (245, 240, 255, 255)
    V.pix_text_fx(img, int((w - pixfont.text_width(tag, 2.2 * S)) / 2), h - 34 * S, tag, 2.2 * S, col, split=not light)
    down(img).convert("RGB").save(os.path.join(art, "social-preview.png"))


# =====================================================================================================
# SUGAR RUSH
# =====================================================================================================
SR_PAL = dict(top="#ffd6f0", bot="#b8fff0", a1="#ff4fb4", a2="#7a5cff", a3="#ffd23f", ink="#3a1650", text="#3a1650",
              dark="#3a1650", sun=("#fff6b0", "#ff9ad5"), grid="#ffffff", win="#ffffff", winbar=("#ff4fb4", "#7a5cff"), floor="#ffc4ec", light=True)
SR_KANA = "シュガーラッシュ"
CANDIES = ["Tape Stop", "Tape Start", "Stutter Roll", "Glitch Scatter", "Reverse Swell", "Filter Dive", "Filter Rise", "Echo Throw",
           "Reverb Wash", "Pitch Dive", "Pitch Rise", "Bit Melt", "Gate Chop", "Pan Spin", "Phone Call", "Wobble"]
CANDY_COLS = ["#ff5fa8", "#ff8a3d", "#ffc93c", "#9be15d", "#2ed8b6", "#3db7ff", "#7a7dff", "#b76bff",
              "#ff6ad5", "#ff5f6d", "#ffb347", "#c6f432", "#30e3ca", "#5aa9ff", "#9d7bff", "#ff7eb9"]


def candy_icon(d, kind, cx, cy, r, col):
    """Tiny original glyphs, one per move."""
    c = col
    lw = max(2, int(r * 0.16))
    if kind == 0:   # tape stop: reel slowing (spiral)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=c, width=lw); d.ellipse([cx - r * 0.3, cy - r * 0.3, cx + r * 0.3, cy + r * 0.3], fill=c)
        d.line([(cx, cy), (cx + r * 0.9, cy - r * 0.2)], fill=c, width=lw)
    elif kind == 1:  # tape start: play arrow
        d.polygon([(cx - r * 0.6, cy - r * 0.8), (cx + r * 0.8, cy), (cx - r * 0.6, cy + r * 0.8)], fill=c)
    elif kind == 2:  # roll: bars getting thinner
        for k in range(5):
            x = cx - r + k * r * 0.45
            d.rectangle([x, cy - r * 0.8, x + r * 0.28 * (1 - k * 0.15), cy + r * 0.8], fill=c)
    elif kind == 3:  # scatter: squares
        for (dx, dy, s) in [(-0.7, -0.6, 0.5), (0.2, -0.8, 0.4), (-0.2, 0.1, 0.6), (0.6, 0.3, 0.45), (-0.8, 0.5, 0.3)]:
            d.rectangle([cx + dx * r, cy + dy * r, cx + (dx + s) * r, cy + (dy + s) * r], fill=c)
    elif kind == 4:  # reverse: arrow back
        d.polygon([(cx + r * 0.6, cy - r * 0.8), (cx - r * 0.8, cy), (cx + r * 0.6, cy + r * 0.8)], fill=c)
    elif kind in (5, 6):  # filter dive / rise: curve
        pts = [(cx - r + i * r / 10, cy + (r * 0.7 * (math.tanh((i - 10) / 3)) if kind == 5 else -r * 0.7 * math.tanh((i - 10) / 3))) for i in range(21)]
        d.line(pts, fill=c, width=lw)
    elif kind == 7:  # echo: decaying dots
        for k in range(4):
            rr = r * (0.42 - k * 0.08)
            x = cx - r + k * r * 0.62
            d.ellipse([x - rr, cy - rr, x + rr, cy + rr], fill=c)
    elif kind == 8:  # wash: cloud
        for (dx, dy, rr) in [(-0.45, 0.1, 0.45), (0.0, -0.2, 0.55), (0.45, 0.1, 0.45)]:
            d.ellipse([cx + (dx - rr) * r, cy + (dy - rr) * r, cx + (dx + rr) * r, cy + (dy + rr) * r], fill=c)
    elif kind in (9, 10):  # pitch: arrow down / up
        s = 1 if kind == 9 else -1
        d.line([(cx, cy - s * r), (cx, cy + s * r * 0.4)], fill=c, width=lw * 2)
        d.polygon([(cx - r * 0.6, cy + s * r * 0.2), (cx, cy + s * r), (cx + r * 0.6, cy + s * r * 0.2)], fill=c)
    elif kind == 11:  # bit melt: stairs
        pts = [(cx - r, cy + r * 0.8)]
        for k in range(5):
            x0 = cx - r + k * r * 0.4
            y = cy + r * 0.8 - k * r * 0.38
            pts += [(x0, y), (x0 + r * 0.4, y)]
        d.line(pts, fill=c, width=lw)
    elif kind == 12:  # gate: pattern blocks
        for k, on in enumerate([1, 0, 1, 1, 0, 1]):
            if on:
                x = cx - r + k * r * 0.34
                d.rectangle([x, cy - r * 0.6, x + r * 0.26, cy + r * 0.6], fill=c)
    elif kind == 13:  # pan spin: circle arrows
        d.arc([cx - r, cy - r, cx + r, cy + r], 20, 160, fill=c, width=lw); d.arc([cx - r, cy - r, cx + r, cy + r], 200, 340, fill=c, width=lw)
        d.polygon([(cx - r * 1.05, cy - r * 0.05), (cx - r * 0.65, cy - r * 0.05), (cx - r * 0.85, cy + r * 0.35)], fill=c)
        d.polygon([(cx + r * 1.05, cy + r * 0.05), (cx + r * 0.65, cy + r * 0.05), (cx + r * 0.85, cy - r * 0.35)], fill=c)
    elif kind == 14:  # phone: handset-ish
        d.rounded_rectangle([cx - r * 0.9, cy - r * 0.35, cx + r * 0.9, cy + r * 0.05], r * 0.2, fill=c)
        d.rounded_rectangle([cx - r * 0.95, cy - r * 0.2, cx - r * 0.45, cy + r * 0.55], r * 0.2, fill=c)
        d.rounded_rectangle([cx + r * 0.45, cy - r * 0.2, cx + r * 0.95, cy + r * 0.55], r * 0.2, fill=c)
    elif kind == 15:  # wobble: sine
        pts = [(cx - r + i * r / 12, cy + math.sin(i / 24 * 4 * math.pi) * r * 0.6) for i in range(25)]
        d.line(pts, fill=c, width=lw)


def candy_tile(w, h, idx, on):
    W2, H2 = w * S, h * S
    img = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    col = rgb(CANDY_COLS[idx])
    pad = 5 * S
    box = (pad, pad, W2 - pad, H2 - pad)
    rad = 26 * S
    lay = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if on:
        face = V.vgrad(W2, H2, [(0, mixc(col, (255, 255, 255), 0.35)), (0.55, col), (1, mixc(col, (40, 0, 60), 0.25))])
        m = Image.new("L", (W2, H2), 0)
        ImageDraw.Draw(m).rounded_rectangle(box, rad, fill=255)
        lay.paste(face, (0, 0), m)
        # candy stripes
        st = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
        sd = ImageDraw.Draw(st)
        for k in range(-10, 30):
            x = k * 22 * S
            sd.polygon([(x, H2), (x + 10 * S, H2), (x + 10 * S + H2 * 0.6, 0), (x + H2 * 0.6, 0)], fill=(255, 255, 255, 38))
        st2 = Image.new("RGBA", (W2, H2), (0, 0, 0, 0)); st2.paste(st, (0, 0), m)
        lay.alpha_composite(st2)
        # gloss
        ImageDraw.Draw(lay).rounded_rectangle([box[0] + 10 * S, box[1] + 5 * S, box[2] - 10 * S, box[1] + (box[3] - box[1]) * 0.38], rad * 0.7, fill=(255, 255, 255, 90))
        ImageDraw.Draw(lay).rounded_rectangle(box, rad, outline=(255, 255, 255, 255), width=4 * S)
        img.alpha_composite(glow(lay, 9 * S, 1.1))
        img.alpha_composite(lay)
        ink = (255, 255, 255, 255)
        icol = (255, 255, 255, 255)
        # sparkles
        sd = ImageDraw.Draw(img)
        for (sx, sy, ss) in [(0.88, 0.2, 7), (0.12, 0.78, 5)]:
            x, y, s = sx * W2, sy * H2, ss * S
            sd.polygon([(x, y - s * 2), (x + s * 0.5, y - s * 0.5), (x + s * 2, y), (x + s * 0.5, y + s * 0.5), (x, y + s * 2), (x - s * 0.5, y + s * 0.5), (x - s * 2, y), (x - s * 0.5, y - s * 0.5)], fill=(255, 255, 255, 230))
    else:
        d.rounded_rectangle(box, rad, fill=mixc(col, (255, 255, 255), 0.72) + (235,), outline=mixc(col, (255, 255, 255), 0.2) + (255,), width=3 * S)
        img.alpha_composite(lay)
        ink = rgb(SR_PAL["ink"]) + (255,)
        icol = col + (255,)
    d = ImageDraw.Draw(img)
    candy_icon(d, idx, box[0] + 34 * S, (box[1] + box[3]) / 2, 17 * S, icol)
    # label (1 or 2 lines)
    words = CANDIES[idx].upper().split(" ")
    f = mont(17 * S, 900)
    tx0 = box[0] + 62 * S
    if len(words) == 1:
        lines = words
    else:
        lines = [words[0], " ".join(words[1:])]
    lh = 20 * S
    y0 = (box[1] + box[3]) / 2 - lh * len(lines) / 2
    for k, ln in enumerate(lines):
        d.text((tx0, y0 + k * lh - 2 * S), ln, font=f, fill=ink, stroke_width=(2 * S if on else 0), stroke_fill=(70, 0, 80, 120) if on else None)
    # number
    d.text((box[2] - 30 * S, box[1] + 8 * S), "%02d" % (idx + 1), font=mont(11 * S, 800), fill=(ink[0], ink[1], ink[2], 150))
    return down(img)


def gumball(size, on):
    N = size * S
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    c = N / 2
    R = N / 2 - 16 * S
    a1, a2, a3 = rgb(SR_PAL["a1"]), rgb(SR_PAL["a2"]), rgb(SR_PAL["a3"])
    # shadow
    sh = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - R + 8 * S, c - R + 14 * S, c + R + 8 * S, c + R + 14 * S], fill=(80, 0, 90, 90))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10 * S)))
    body = V.vgrad(N, N, [(0, mixc(a1, (255, 255, 255), 0.45 if on else 0.25)), (0.5, a1 if on else mixc(a1, (200, 160, 210), 0.45)), (1, mixc(a1, a2, 0.55))])
    m = Image.new("L", (N, N), 0)
    ImageDraw.Draw(m).ellipse([c - R, c - R, c + R, c + R], fill=255)
    lay = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    lay.paste(body, (0, 0), m)
    # swirl
    sw = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sw)
    for k in range(6):
        ang0 = k * 60
        sd.pieslice([c - R, c - R, c + R, c + R], ang0, ang0 + 26, fill=(255, 255, 255, 70 if on else 45))
    sw2 = Image.new("RGBA", (N, N), (0, 0, 0, 0)); sw2.paste(sw, (0, 0), m)
    lay.alpha_composite(sw2)
    ld = ImageDraw.Draw(lay)
    ld.ellipse([c - R * 0.62, c - R * 0.82, c + R * 0.2, c - R * 0.38], fill=(255, 255, 255, 120))   # gloss
    ld.ellipse([c - R, c - R, c + R, c + R], outline=(255, 255, 255, 255), width=6 * S)
    if on:
        img.alpha_composite(glow(lay, 22 * S, 1.2))
    img.alpha_composite(lay)
    d = ImageDraw.Draw(img)
    text_center(d, (0, c - 46 * S, N, c + 22 * S), "FIRE!", mont(60 * S, 900), (255, 255, 255, 255), stroke=5 * S, stroke_fill=mixc(a2, (40, 0, 60), 0.4) + (255,))
    text_center(d, (0, c + 26 * S, N, c + 56 * S), "PLAYING!" if on else "TAP TO PLAY", mont(17 * S, 900), (255, 255, 255, 255) if on else (255, 245, 255, 235),
                stroke=3 * S, stroke_fill=mixc(a2, (40, 0, 60), 0.4) + (255,))
    return down(img)


def sr_backdrop(w, h, seed=2):
    img = V.vgrad(w, h, [(0, rgb("#ffc2e8")), (0.45, rgb("#e3c8ff")), (1, rgb("#b8fff0"))]).convert("RGBA")
    rnd = random.Random(seed)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    # polka dots
    step = 46 * S
    for y in range(0, h + step, step):
        for x in range(((y // step) % 2) * step // 2, w + step, step):
            d.ellipse([x - 5 * S, y - 5 * S, x + 5 * S, y + 5 * S], fill=(255, 255, 255, 70))
    # sprinkles
    cols = [rgb(c) for c in CANDY_COLS]
    for _ in range(int(w * h / (S * S) / 2600)):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        ang = rnd.uniform(0, math.pi)
        L = rnd.uniform(9, 16) * S
        d.line([(x, y), (x + L * math.cos(ang), y + L * math.sin(ang))], fill=rnd.choice(cols) + (200,), width=int(4.5 * S))
    img.alpha_composite(lay)
    return img


def lollipop(img, cx, cy, r, colA, colB):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle([cx - 5 * S, cy, cx + 5 * S, cy + r * 2.4], 4 * S, fill=(255, 255, 255, 255))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rgb(colA) + (255,))
    for k in range(5):
        rr = r * (1 - k * 0.19)
        d.arc([cx - rr, cy - rr, cx + rr, cy + rr], 0 + k * 40, 200 + k * 40, fill=rgb(colB) + (255,), width=int(r * 0.12))
    d.ellipse([cx - r * 0.6, cy - r * 0.75, cx - r * 0.05, cy - r * 0.35], fill=(255, 255, 255, 120))
    img.alpha_composite(lay)


def sr_title(img, cx, y, size, max_w=None, left=None):
    """Bubbly candy title: white fill, pink + violet outlines, a drop shadow."""
    f = font(F_ARCHIVO, size)
    txt = "SUGAR RUSH"
    tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
    while max_w:
        l, t, r, b = tmp.textbbox((0, 0), txt, font=f)
        if r - l <= max_w or size < 10:
            break
        size -= 2
        f = font(F_ARCHIVO, size)
    l, t, r, b = tmp.textbbox((0, 0), txt, font=f)
    tw = r - l
    x = left if left is not None else cx - tw / 2
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    o = max(2, int(size * S * 0.09))
    d.text((x - l + o * 0.8, y - t + o * 1.4), txt, font=f, fill=(90, 20, 110, 150), stroke_width=o * 2, stroke_fill=(90, 20, 110, 150))
    d.text((x - l, y - t), txt, font=f, fill=rgb(SR_PAL["a2"]) + (255,), stroke_width=o * 2, stroke_fill=rgb(SR_PAL["a2"]) + (255,))
    d.text((x - l, y - t), txt, font=f, fill=rgb(SR_PAL["a1"]) + (255,), stroke_width=o, stroke_fill=rgb(SR_PAL["a1"]) + (255,))
    # white fill with a soft pink bottom
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).text((x - l, y - t), txt, font=f, fill=255)
    grad = V.vgrad(img.width, img.height, [(0, (255, 255, 255)), (max(0.01, (y + (b - t) * 0.55) / img.height), (255, 255, 255)),
                                           (min(0.99, (y + (b - t)) / img.height), (255, 214, 240)), (1, (255, 214, 240))])
    lay.paste(grad, (0, 0), m)
    img.alpha_composite(glow(lay, 6 * S, 0.5))
    img.alpha_composite(lay)
    return tw


def build_sugarrush(sdk):
    plug, pal = "Sugar Rush", SR_PAL
    out = os.path.join(sdk, "plugins", plug, "skins")
    art = os.path.join(sdk, "plugins", plug, "art")
    os.makedirs(out, exist_ok=True); os.makedirs(art, exist_ok=True)
    for f in os.listdir(out):
        p = os.path.join(out, f)
        if os.path.isfile(p):
            os.remove(p)
    focus_col = argb(pal["a2"])
    TW_, TH_, TG_ = 152, 104, 8
    GX0, GY0 = 24, 96
    for i in range(16):
        candy_tile(TW_, TH_, i, True).save(os.path.join(out, f"candy{i}_on.png"))
        candy_tile(TW_, TH_, i, False).save(os.path.join(out, f"candy{i}_off.png"))
    FB = 236
    gumball(FB, True).save(os.path.join(out, "fire_on.png")); gumball(FB, False).save(os.path.join(out, "fire_off.png"))
    KS = 84
    kpal = dict(a1=pal["a1"], a2=pal["a2"], a3=pal["a3"], dark="#3a1650")
    V.knob_strip(KS, kpal, os.path.join(out, "knob.png"))
    lens, autos, quants = ["1/4", "1/2", "1 BAR", "2 BARS", "4 BARS"], ["OFF", "1 BAR", "2 BARS", "4 BARS", "8 BARS"], ["NOW", "BEAT", "BAR"]
    PW, PH = 108, 44
    for i, s in enumerate(lens):
        pill_img(PW, PH, s, True, pal, True).save(os.path.join(out, f"len{i}_on.png")); pill_img(PW, PH, s, False, pal, True).save(os.path.join(out, f"len{i}_off.png"))
    for i, s in enumerate(autos):
        pill_img(PW, PH, s, True, pal, True).save(os.path.join(out, f"auto{i}_on.png")); pill_img(PW, PH, s, False, pal, True).save(os.path.join(out, f"auto{i}_off.png"))
    for i, s in enumerate(quants):
        pill_img(PW, PH, s, True, pal, True).save(os.path.join(out, f"q{i}_on.png")); pill_img(PW, PH, s, False, pal, True).save(os.path.join(out, f"q{i}_off.png"))
    pill_img(156, PH, "SHUFFLE ON", True, pal, True).save(os.path.join(out, "shuf_on.png"))
    pill_img(156, PH, "SHUFFLE OFF", False, pal, True).save(os.path.join(out, "shuf_off.png"))

    RX = 680
    FX, FY = RX, 86
    KX = RX + FB + 14
    CW_ = 108
    ROWS = [(380, "LENGTH", "len", 5), (464, "AUTO  (ENDS ON THE BAR LINE)", "auto", 5), (548, "QUANTIZE", "q", 3)]

    # ---- background
    bg = sr_backdrop(W * S, H * S, 6)
    tw = sr_title(bg, 0, 8 * S, 44, left=18 * S)
    V.kana(bg, 24 * S + tw + 10 * S, 10 * S, SR_KANA, 19, pal["a2"], 235)
    d = ImageDraw.Draw(bg)
    d.text((24 * S + tw + 10 * S, 44 * S), "ONE-TAP EAR CANDY", font=mont(15 * S, 900), fill=rgb(pal["ink"]) + (255,))
    V.badge(bg, (W - 16) * S, 18 * S, dict(pal))
    lollipop(bg, 1190 * S, 70 * S, 12 * S, "#ffd23f", "#ff4fb4")
    lollipop(bg, 1100 * S, 68 * S, 10 * S, "#7ff7d8", "#7a5cff")
    # candy jar panel
    rounded_panel(bg, (12 * S, 82 * S, (GX0 + 4 * TW_ + 3 * TG_ + 12) * S, 618 * S), 28 * S, (255, 255, 255, 120), outline=(255, 255, 255, 255))
    d.text((GX0 * S + 6 * S, (GY0 + 4 * TH_ + 3 * TG_ + 14) * S), "PICK A CANDY TO PLAY IT.  TAP FIRE TO PLAY IT AGAIN.", font=mont(14 * S, 800), fill=rgb(pal["ink"]) + (220,))
    d.text((GX0 * S + 6 * S, (GY0 + 4 * TH_ + 3 * TG_ + 36) * S), "IT RUNS FOR ONE LENGTH, IN TIME, THEN SNAPS BACK.", font=mont(14 * S, 800), fill=rgb(pal["ink"]) + (170,))
    # right panels
    rounded_panel(bg, ((RX - 8) * S, 82 * S, 1266 * S, 344 * S), 28 * S, (255, 255, 255, 120), outline=(255, 255, 255, 255))
    rounded_panel(bg, ((RX - 8) * S, 352 * S, 1266 * S, 618 * S), 28 * S, (255, 255, 255, 120), outline=(255, 255, 255, 255))
    for (cx, cy, cap) in [(KX, 94, "INTENSITY"), (KX + CW_ + 8, 94, "MIX"), (KX + 2 * (CW_ + 8), 94, "OUTPUT")]:
        text_center(d, (cx * S, cy * S, (cx + CW_) * S, (cy + 22) * S), cap, mont(16 * S, 900), rgb(pal["ink"]) + (255,))
    text_center(d, (KX * S, 318 * S, (KX + 3 * CW_ + 16) * S, 340 * S), "AUTO PICKS", mont(12 * S, 800), rgb(pal["ink"]) + (170,))
    for (ry, cap, _, _) in ROWS:
        d.text(((RX + 6) * S, (ry - 24) * S), cap, font=mont(15 * S, 900), fill=rgb(pal["ink"]) + (255,))
    down(bg).convert("RGB").save(os.path.join(out, "bg.png"), optimize=True)

    # ---- TUI
    grid_kids = [V.focus((0, 0, 4 * TW_ + 3 * TG_, 4 * TH_ + 3 * TG_), focus_col)]
    for i in range(16):
        r_, c_ = divmod(i, 4)
        grid_kids.append(V.entry(f"candy {i}", "Button", {"version": 2, "onImage": f"candy{i}_on.png", "offImage": f"candy{i}_off.png", "buttonId": i,
                                                         "numButtonsInGroup": 16, "handleName": "Data", "gestureBehaviour": "Instant"},
                                 (c_ * (TW_ + TG_), r_ * (TH_ + TG_), TW_, TH_)))
    grid = V.comp(V.MENU_ACTS, grid_kids)
    fire = V.comp([V.act("Mouse Down", "Q-Link")],
                  [V.focus((0, 0, FB, FB), focus_col),
                   V.entry("fire", "Button", {"version": 2, "onImage": "fire_on.png", "offImage": "fire_off.png", "buttonId": 1, "numButtonsInGroup": 1,
                                              "handleName": "Data", "gestureBehaviour": "Hold"}, (0, 0, FB, FB))])
    kn = V.comp(V.KNOB_ACTS, knob_cell_kids("knob.png", KS, CW_, focus_col, argb(pal["ink"]), 22))
    shuf = V.comp(V.MENU_ACTS, [V.focus((0, 0, 156, PH), focus_col),
                                V.entry("shuffle", "Button", {"version": 2, "onImage": "shuf_on.png", "offImage": "shuf_off.png", "buttonId": 1,
                                                              "numButtonsInGroup": 1, "handleName": "Data", "gestureBehaviour": "Instant"}, (0, 0, 156, PH))])
    radios = {}
    for (_, _, pre, n) in ROWS:
        radios[pre] = V.radio_comp(pre, n, PW, PH, 6, focus_col)
    local = [{"key": "candies", "value": grid}, {"key": "fire", "value": fire}, {"key": "knob", "value": kn}, {"key": "shuffle", "value": shuf}] + \
            [{"key": pre, "value": radios[pre][0]} for pre in radios]
    kids = [V.place("Candy", "candies", 1, (GX0, GY0, 4 * TW_ + 3 * TG_, 4 * TH_ + 3 * TG_))]
    # the FIRE button springs back when the finger lifts (momentary)
    fe = V.place("Fire", "fire", 2, (FX, FY, FB, FB))
    fe["handle remapping"]["map"] = [{"key": "Data", "value": "ResetOnGestureEnd/Parameter 2"}]
    kids.append(fe)
    kids += [V.place("Intensity", "knob", 6, (KX, 118, CW_, KS + 40)),
             V.place("Mix", "knob", 5, (KX + CW_ + 8, 118, CW_, KS + 40)),
             V.place("Output", "knob", 0, (KX + 2 * (CW_ + 8), 118, CW_, KS + 40)),
             V.place("Shuffle", "shuffle", 8, (KX + (3 * CW_ + 16 - 156) / 2, 272, 156, PH))]
    pmap = {"len": 3, "auto": 4, "q": 7}
    for (ry, cap, pre, n) in ROWS:
        tw_, th_ = radios[pre][1]
        kids.append(V.place(cap.split(" ")[0].title(), pre, pmap[pre], (RX + 6, ry, tw_, th_)))
    qb = [(GX0 - 4, GY0 - 4, 4 * TW_ + 3 * TG_ + 8, 4 * TH_ + 3 * TG_ + 8), (RX - 4, 84, 1266 - RX, 258), (RX - 4, 354, 1266 - RX, 262)]
    write_tui(out, sdk, plug, local, kids, qb)
    qm = {13: 1, 14: 6, 15: 5, 16: 0, 9: 3, 10: 4, 11: 7, 12: 8, 5: 2}
    json.dump(V.qlinks_map([qm], {1: 1, 2: 6, 3: 5, 4: 3, 5: 4, 6: 7, 7: 8, 8: 0}), open(os.path.join(out, "Q-Links.json"), "w"), indent=1)

    # ---- preview: Stutter Roll picked and playing, 1 bar, Auto off, Quantize beat
    prev = Image.open(os.path.join(out, "bg.png")).convert("RGBA")
    for i in range(16):
        r_, c_ = divmod(i, 4)
        prev.alpha_composite(Image.open(os.path.join(out, f"candy{i}_{'on' if i == 2 else 'off'}.png")), (GX0 + c_ * (TW_ + TG_), GY0 + r_ * (TH_ + TG_)))
    prev.alpha_composite(Image.open(os.path.join(out, "fire_on.png")), (FX, FY))
    ink = rgb(pal["ink"])
    paste_knob(prev, os.path.join(out, "knob.png"), KS, KX, 118, CW_, 0.75, "75%", ink)
    paste_knob(prev, os.path.join(out, "knob.png"), KS, KX + CW_ + 8, 118, CW_, 1.0, "100%", ink)
    paste_knob(prev, os.path.join(out, "knob.png"), KS, KX + 2 * (CW_ + 8), 118, CW_, 24 / 36, "0.0 dB", ink)
    prev.alpha_composite(Image.open(os.path.join(out, "shuf_off.png")), (int(KX + (3 * CW_ + 16 - 156) / 2), 272))
    sel = {"len": 2, "auto": 0, "q": 1}
    for (ry, cap, pre, n) in ROWS:
        for i in range(n):
            prev.alpha_composite(Image.open(os.path.join(out, f"{pre}{i}_{'on' if i == sel[pre] else 'off'}.png")), (RX + 6 + i * (PW + 6), ry))
    prev.convert("RGB").save(os.path.join(art, "gui_preview.png"))
    sr_store_art(art, os.path.join(out, "browser_images"))
    print("skin:", plug)


def sr_store_art(art, browser_dir):
    gui = Image.open(os.path.join(art, "gui_preview.png")).convert("RGBA")
    os.makedirs(browser_dir, exist_ok=True)
    w, h = 270 * S, 110 * S
    img = sr_backdrop(w, h, 4)
    lollipop(img, 30 * S, 44 * S, 20 * S, "#ffd23f", "#ff4fb4")
    lollipop(img, 242 * S, 46 * S, 18 * S, "#7ff7d8", "#7a5cff")
    sr_title(img, w // 2, 16 * S, 34, max_w=170 * S)
    dd = ImageDraw.Draw(img)
    text_center(dd, (0, 78 * S, w, 100 * S), "ECHOSCAPE", mont(13 * S, 900), rgb(SR_PAL["a2"]) + (255,))
    t = down(img).convert("RGB")
    t.save(os.path.join(art, "tile.png")); t.save(os.path.join(browser_dir, "soundsmode.png"))
    w, h = 1280 * S, 320 * S
    img = sr_backdrop(w, h, 9)
    for (x, y, r, a, b) in [(110, 120, 56, "#ffd23f", "#ff4fb4"), (210, 160, 36, "#7ff7d8", "#7a5cff"), (1170, 120, 56, "#ff9ad5", "#7a5cff"), (1070, 160, 36, "#c6f432", "#ff4fb4")]:
        lollipop(img, x * S, y * S, r * S, a, b)
    sr_title(img, w // 2, 30 * S, 120, max_w=820 * S)
    dd = ImageDraw.Draw(img)
    text_center(dd, (0, 228 * S, w, 270 * S), "ONE-TAP EAR CANDY FOR MPC, WINDOWS + LINUX", mont(30 * S, 900), rgb(SR_PAL["ink"]) + (255,))
    down(img).convert("RGB").save(os.path.join(art, "banner.png"))
    social(art, gui, sr_backdrop(1280 * S, 640 * S, 12), lambda img: sr_title(img, 640 * S, 34 * S, 120, max_w=900 * S), SR_PAL["a1"],
           "ECHOSCAPE  -  FOR MPC STANDALONE, WINDOWS VST3 + LINUX CLAP", light=True)


if __name__ == "__main__":
    sdk = sys.argv[1]
    for p in sys.argv[2:] or ["Lift Off", "Sugar Rush"]:
        {"Lift Off": build_liftoff, "Sugar Rush": build_sugarrush}[p](sdk)
