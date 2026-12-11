#!/usr/bin/env python3
"""Sugar Rush - draws the candy GUI and writes the hand-made MPC skin.

Run from the SDK root:  python3 "plugins/Sugar Rush/skin_src/make_skin.py"
Writes "plugins/Sugar Rush/skins/" (TUI.json, Q-Links.json, PNGs). build.py copies that folder
into "Plugin Skins/" verbatim. All artwork is drawn here from code (original design).
"""
import json
import math
import os
import random
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "skins")
FONTS = "/usr/share/fonts/truetype/google-fonts/ofl"
F_DISPLAY = os.path.join(FONTS, "archivoblack", "ArchivoBlack-Regular.ttf")
F_BOLD = os.path.join(FONTS, "montserrat", "Montserrat[wght].ttf")
S = 2  # supersampling

W, H = 1280, 628  # tab content area

EFFECTS = ["Tape Stop", "Rise", "Fall", "Yo-Yo", "Stutter", "Slow Stutter", "Stutter Verb", "Verb Swell",
           "Low Sweep", "High Sweep", "Opener", "Crusher", "Delay Rise", "Ping Pong", "Rewind", "Whoosh"]
# one candy colour per button (row by row): strawberry, bubblegum, raspberry, cherry / grape, plum,
# lilac, lavender / lime, mint, apple, lemon / tangerine, peach, blueberry, sky
CANDY = ["#ff5c8a", "#ff7ec8", "#ff4f6d", "#ff8a65",
         "#a47cff", "#c06cf0", "#8f8cff", "#b59cff",
         "#56d878", "#3fd9b8", "#9be15d", "#ffd23f",
         "#ff9f43", "#ffb27a", "#4da3ff", "#62c8ff"]
INK = (58, 31, 77)          # dark plum text
WHITE = (255, 255, 255)

# ---- layout (tab coordinates) -----------------------------------------------------------------
GRID_X, GRID_Y = 24, 96
BTN_W, BTN_H, GAP = 176, 104, 10
OFF_Y = GRID_Y + 4 * BTN_H + 3 * GAP + 12          # wide "OFF" candy bar under the grid
OFF_W, OFF_H = 4 * BTN_W + 3 * GAP, 52
WHEEL = 250
WHEEL_X, WHEEL_Y = 897, 104
KNOB = 100
MIX_X, MIX_Y = 806, 456
OUT_X, OUT_Y = 1138, 456
PW2, PW3, PH = 88, 58, 40
MODE_X, MODE_Y = 925, 452
QUANT_X, QUANT_Y = 923, 518


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def font(path, size, weight=None):
    f = ImageFont.truetype(path, int(size * S))
    if weight is not None:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def down(img):
    return img.resize((img.width // S, img.height // S), Image.LANCZOS)


def rounded_gradient(w, h, r, top, bottom):
    """RGBA rounded rect with a vertical gradient (supersampled coords)."""
    grad = Image.new("RGBA", (w, h))
    gd = ImageDraw.Draw(grad)
    for y in range(h):
        c = mix(top, bottom, y / max(1, h - 1))
        gd.line([(0, y), (w, y)], fill=c + (255,))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], r, fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    return out, mask


def text_center(draw, box, txt, f, fill, stroke=0, stroke_fill=None):
    x0, y0, x1, y1 = box
    l, t, r, b = draw.textbbox((0, 0), txt, font=f, stroke_width=stroke)
    tw, th = r - l, b - t
    draw.text(((x0 + x1 - tw) / 2 - l, (y0 + y1 - th) / 2 - t), txt, font=f, fill=fill,
              stroke_width=stroke, stroke_fill=stroke_fill)


def fit_font(draw, txt, path, size, max_w, weight=None):
    s = size
    while s > 12:
        f = font(path, s, weight)
        l, t, r, b = draw.textbbox((0, 0), txt, font=f)
        if r - l <= max_w:
            return f
        s -= 1
    return font(path, s, weight)


# ---- candy button ------------------------------------------------------------------------------
def candy_button(w, h, colour, label, on, radius=30, size=27):
    W2, H2 = w * S, h * S
    base = hexrgb(colour)
    img = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    pad = 6 * S
    bw, bh = W2 - 2 * pad, H2 - 2 * pad
    if on:
        top, bot = mix(base, WHITE, 0.25), mix(base, (0, 0, 0), 0.12)
        edge = mix(base, (0, 0, 0), 0.35)
    else:
        top, bot = mix(base, WHITE, 0.62), mix(base, WHITE, 0.40)
        edge = mix(base, WHITE, 0.15)
    # glow (on) / soft drop shadow (off)
    sh = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle([pad, pad + 4 * S, pad + bw, pad + bh + 3 * S], radius * S, fill=(90, 40, 110, 90 if on else 60))
    sh = sh.filter(ImageFilter.GaussianBlur(2 * S))
    img.alpha_composite(sh)
    body, mask = rounded_gradient(bw, bh, radius * S, top, bot)
    img.alpha_composite(body, (pad, pad))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([pad, pad, pad + bw - 1, pad + bh - 1], radius * S, outline=edge + (255,), width=(5 if on else 4) * S)
    if on:   # bright candy ring just inside the edge marks the active effect
        d.rounded_rectangle([pad + 6 * S, pad + 6 * S, pad + bw - 7 * S, pad + bh - 7 * S], radius * S - 6 * S,
                            outline=(255, 255, 255, 235), width=3 * S)
    # glossy highlight
    gl = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle([pad + 14 * S, pad + 8 * S, pad + bw - 14 * S, pad + bh * 0.42],
                                         radius * S * 0.7, fill=(255, 255, 255, 120 if on else 90))
    img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(1.5 * S)))
    # sprinkles on lit buttons
    if on:
        rnd = random.Random(hash(label) & 0xffff)
        for _ in range(7):
            x = rnd.uniform(pad + 18 * S, pad + bw - 18 * S)
            y = rnd.uniform(pad + bh * 0.62, pad + bh - 14 * S)
            a = rnd.uniform(0, math.pi)
            L = 6 * S
            d.line([(x - math.cos(a) * L, y - math.sin(a) * L), (x + math.cos(a) * L, y + math.sin(a) * L)],
                   fill=(255, 255, 255, 170), width=3 * S)
    # label
    f = fit_font(d, label.upper(), F_DISPLAY, size, bw - 24 * S)
    if on:
        text_center(d, (pad, pad, pad + bw, pad + bh), label.upper(), f, WHITE, stroke=3 * S, stroke_fill=edge)
    else:
        text_center(d, (pad, pad, pad + bw, pad + bh), label.upper(), f, INK)
    return down(img)


# ---- wheel ---------------------------------------------------------------------------------------
def wheel(size):
    N = size * S
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = N / 2
    R = N / 2 - 6 * S
    cols = ["#ff5c8a", "#ffd23f", "#4da3ff", "#56d878", "#a47cff", "#ff9f43",
            "#ff7ec8", "#3fd9b8", "#ffb27a", "#62c8ff", "#9be15d", "#c06cf0"]
    seg = 360 / len(cols)
    for i, col in enumerate(cols):
        d.pieslice([c - R, c - R, c + R, c + R], i * seg - 90, (i + 1) * seg - 90, fill=hexrgb(col) + (255,))
        # lighter inner band on every segment (candy look)
        d.pieslice([c - R * 0.72, c - R * 0.72, c + R * 0.72, c + R * 0.72], i * seg - 90, (i + 1) * seg - 90,
                   fill=mix(hexrgb(col), WHITE, 0.35) + (255,))
    for i in range(len(cols)):   # white dividers
        a = math.radians(i * seg - 90)
        d.line([(c, c), (c + R * math.cos(a), c + R * math.sin(a))], fill=(255, 255, 255, 255), width=4 * S)
    # a candy on every segment
    for i in range(len(cols)):
        a = math.radians((i + 0.5) * seg - 90)
        x, y = c + R * 0.84 * math.cos(a), c + R * 0.84 * math.sin(a)
        d.ellipse([x - 7 * S, y - 7 * S, x + 7 * S, y + 7 * S], fill=(255, 255, 255, 255))
    # rim + inner ring
    d.ellipse([c - R, c - R, c + R, c + R], outline=(255, 255, 255, 255), width=10 * S)
    d.ellipse([c - R + 5 * S, c - R + 5 * S, c + R - 5 * S, c + R - 5 * S], outline=hexrgb("#ff7ec8") + (255,), width=4 * S)
    # rim studs
    for k in range(24):
        a = 2 * math.pi * k / 24
        x, y = c + (R - 1 * S) * math.cos(a), c + (R - 1 * S) * math.sin(a)
        d.ellipse([x - 4 * S, y - 4 * S, x + 4 * S, y + 4 * S], fill=(255, 241, 120, 255))
    # hub
    hub = 44 * S
    d.ellipse([c - hub, c - hub, c + hub, c + hub], fill=(255, 255, 255, 255), outline=hexrgb("#ff5c8a") + (255,), width=6 * S)
    d.ellipse([c - hub * 0.55, c - hub * 0.55, c + hub * 0.55, c + hub * 0.55], fill=hexrgb("#ff7ec8") + (255,))
    # gloss
    gl = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse([c - R * 0.8, c - R * 0.95, c + R * 0.6, c - R * 0.15], fill=(255, 255, 255, 60))
    img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(8 * S)))
    return down(img)


def wheel_plate(size):
    """Static image behind the wheel: soft shadow (same size as the wheel)."""
    N = size * S
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = N / 2
    R = N / 2 - 4 * S
    d.ellipse([c - R, c - R + 6 * S, c + R, c + R + 6 * S], fill=(90, 40, 110, 90))
    return down(img.filter(ImageFilter.GaussianBlur(5 * S)))


# ---- lollipop knob -----------------------------------------------------------------------------
def lolly(size, a, b):
    N = size * S
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = N / 2
    R = N / 2 - 8 * S
    d.ellipse([c - R, c - R, c + R, c + R], fill=hexrgb(a) + (255,))
    # spiral stripe
    pts = []
    for k in range(400):
        t = k / 399
        r = R * t
        ang = 4.2 * math.pi * t
        pts.append((c + r * math.cos(ang), c + r * math.sin(ang)))
    d.line(pts, fill=hexrgb(b) + (255,), width=int(R * 0.22), joint="curve")
    d.ellipse([c - R, c - R, c + R, c + R], outline=(255, 255, 255, 255), width=5 * S)
    # pointer: a white candy dot near the rim at the top (rotates with the value)
    pr = 9 * S
    d.ellipse([c - pr, c - R + 10 * S, c + pr, c - R + 10 * S + 2 * pr], fill=(255, 255, 255, 255),
              outline=INK + (255,), width=3 * S)
    gl = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse([c - R * 0.7, c - R * 0.9, c + R * 0.3, c - R * 0.2], fill=(255, 255, 255, 70))
    img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(5 * S)))
    return down(img)


def lolly_plate(size):
    N = size * S
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = N / 2
    R = N / 2 - 6 * S
    d.ellipse([c - R, c - R + 5 * S, c + R, c + R + 5 * S], fill=(90, 40, 110, 80))
    return down(img.filter(ImageFilter.GaussianBlur(4 * S)))


# ---- background ----------------------------------------------------------------------------------
def background():
    w, h = W * S, H * S
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    top, bot = hexrgb("#ffd1ea"), hexrgb("#d9c8ff")
    for y in range(h):
        d.line([(0, y), (w, y)], fill=mix(top, bot, y / h) + (255,))
    # soft blobs
    blobs = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blobs)
    for (x, y, r, col) in [(1150, 120, 180, "#fff3a8"), (90, 600, 220, "#bff3e6"), (700, 40, 140, "#ffc2dc"),
                           (1240, 560, 200, "#c8e0ff")]:
        bd.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=hexrgb(col) + (150,))
    img.alpha_composite(blobs.filter(ImageFilter.GaussianBlur(40 * S)))
    # sprinkles
    rnd = random.Random(7)
    sp = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sp)
    for _ in range(170):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        a = rnd.uniform(0, math.pi)
        L = rnd.uniform(5, 9) * S
        col = hexrgb(rnd.choice(CANDY))
        sd.line([(x - math.cos(a) * L, y - math.sin(a) * L), (x + math.cos(a) * L, y + math.sin(a) * L)],
                fill=col + (150,), width=int(3.2 * S))
    img.alpha_composite(sp)
    d = ImageDraw.Draw(img)
    # title
    title_f = font(F_DISPLAY, 50)
    x, y = 30 * S, 16 * S
    for dx, dy in [(4, 5)]:
        d.text((x + dx * S, y + dy * S), "SUGAR RUSH", font=title_f, fill=(120, 50, 140, 110))
    d.text((x, y), "SUGAR RUSH", font=title_f, fill=hexrgb("#ff4f9a"), stroke_width=5 * S, stroke_fill=WHITE)
    sub_f = font(F_BOLD, 15, 800)
    d.text((452 * S, 40 * S), "ONE-CLICK EAR CANDY", font=sub_f, fill=INK)
    brand_f = font(F_BOLD, 15, 800)
    l, t, r, b = d.textbbox((0, 0), "ECHOSCAPE", font=brand_f)
    d.rounded_rectangle([(1252 - (r - l) / S - 28) * S, 28 * S, 1252 * S, 62 * S], 17 * S, fill=INK + (255,))
    d.text(((1252 - 14) * S - (r - l), 36 * S), "ECHOSCAPE", font=brand_f, fill=WHITE)
    # panel behind the right-hand controls
    panel = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(panel)
    pd.rounded_rectangle([786 * S, 84 * S, 1258 * S, (OFF_Y + OFF_H) * S], 34 * S, fill=(255, 255, 255, 120),
                         outline=(255, 255, 255, 220), width=3 * S)
    img.alpha_composite(panel)
    d = ImageDraw.Draw(img)
    # wheel pointer (static, above the wheel)
    cx = (WHEEL_X + WHEEL / 2) * S
    py = (WHEEL_Y - 2) * S
    d.polygon([(cx - 18 * S, py - 4 * S), (cx + 18 * S, py - 4 * S), (cx, py + 30 * S)], fill=hexrgb("#ff4f6d") + (255,),
              outline=WHITE + (255,), width=4 * S)
    d.ellipse([cx - 9 * S, py - 14 * S, cx + 9 * S, py + 4 * S], fill=WHITE + (255,), outline=hexrgb("#ff4f6d") + (255,), width=3 * S)
    # captions
    cap_f = font(F_DISPLAY, 18)
    text_center(d, ((WHEEL_X - 40) * S, (WHEEL_Y + WHEEL + 4) * S, (WHEEL_X + WHEEL + 40) * S, (WHEEL_Y + WHEEL + 28) * S),
                "SPIN FOR SPEED", cap_f, INK)
    for (kx, ky, txt) in [(MIX_X, MIX_Y, "MIX"), (OUT_X, OUT_Y, "OUTPUT")]:
        text_center(d, ((kx - 30) * S, (ky - 26) * S, (kx + KNOB + 30) * S, (ky - 4) * S), txt, cap_f, INK)
    return down(img)


# ---- skin JSON helpers --------------------------------------------------------------------------
def bounds(rect, hw="No", when="Always", invalid="Show"):
    return {"version": 1, "acceptsHWFocus": hw, "showWhenDataModelInvalid": invalid, "whenVisible": when,
            "boundsType": "Absolute", "bounds": " ".join(str(int(v)) for v in rect)}


def entry(name, typ, data, rect, remap=None, hw="No", when="Always", invalid="Show"):
    return {"version": 2,
            "componentData": {"version": 1, "name": name, "type": typ, "data": data},
            "handle remapping": {"version": 1, "map": remap or []},
            "bounds": bounds(rect, hw, when, invalid)}


def label(textstyle_font, height, colour, just, typ="Value", text=None, style="Bold", case="Original"):
    d = {"version": 1,
         "textStyle": {"version": 1, "font": {"version": 1, "name": textstyle_font, "style": style, "height": float(height)},
                       "colour": colour, "justification": just, "case": case},
         "type": typ, "handleName": "Data"}
    if text is not None:
        d["text"] = text
    return d


def focus(rect):
    return entry("focus", "Focus", {"version": 1, "backgroundColour": "26ffffff", "outlineColour": "ffff4f9a",
                                    "backgroundInset": 2.0, "outlineThickness": 3.0}, rect, when="WhenFocussed")


def comp(actions, children):
    return {"version": 2, "actions": actions,
            "backgroundData": {"version": 1, "focussed": {"version": 1, "colour": "00000000", "image": ""},
                               "unfocussed": {"version": 1, "colour": "00000000", "image": ""}},
            "ignoreMousePresses": False, "disableCoarseDataWheel": False, "componentsData": children}


def act(on, handler, extra=""):
    return {"version": 1, "onAction": on, "handler": handler, "handleName": "Data", "additionalData": extra}


def main():
    os.makedirs(OUT, exist_ok=True)
    img_dir = OUT

    # images ---------------------------------------------------------------------------------
    background().save(os.path.join(img_dir, "bg.png"))
    for i, name in enumerate(EFFECTS):
        candy_button(BTN_W, BTN_H, CANDY[i], name, False).save(os.path.join(img_dir, f"fx{i + 1:02d}_off.png"))
        candy_button(BTN_W, BTN_H, CANDY[i], name, True).save(os.path.join(img_dir, f"fx{i + 1:02d}_on.png"))
    candy_button(OFF_W, OFF_H, "#7a5a8c", "Off  /  Dry", False, radius=24, size=24).save(os.path.join(img_dir, "fx00_off.png"))
    candy_button(OFF_W, OFF_H, "#7a5a8c", "Off  /  Dry", True, radius=24, size=24).save(os.path.join(img_dir, "fx00_on.png"))
    wheel(WHEEL).save(os.path.join(img_dir, "wheel.png"))
    wheel_plate(WHEEL).save(os.path.join(img_dir, "wheel_plate.png"))
    lolly(KNOB, "#ff7ec8", "#ffffff").save(os.path.join(img_dir, "lolly_mix.png"))
    lolly(KNOB, "#62c8ff", "#ffffff").save(os.path.join(img_dir, "lolly_out.png"))
    lolly_plate(KNOB).save(os.path.join(img_dir, "lolly_plate.png"))
    for i, t in enumerate(["One-Shot", "Loop"]):
        candy_button(PW2, PH + 8, "#ff9f43", t, False, radius=18, size=15).save(os.path.join(img_dir, f"mode{i}_off.png"))
        candy_button(PW2, PH + 8, "#ff9f43", t, True, radius=18, size=15).save(os.path.join(img_dir, f"mode{i}_on.png"))
    for i, t in enumerate(["Now", "Beat", "Bar"]):
        candy_button(PW3, PH + 8, "#3fd9b8", t, False, radius=18, size=17).save(os.path.join(img_dir, f"quant{i}_off.png"))
        candy_button(PW3, PH + 8, "#3fd9b8", t, True, radius=18, size=17).save(os.path.join(img_dir, f"quant{i}_on.png"))

    # components ------------------------------------------------------------------------------
    grid_w, grid_h = OFF_W, OFF_Y + OFF_H - GRID_Y
    grid_children = [focus((0, 0, grid_w, grid_h))]
    for i in range(16):
        r, c = divmod(i, 4)
        x, y = c * (BTN_W + GAP), r * (BTN_H + GAP)
        grid_children.append(entry(f"fx {i + 1}", "Button",
                                   {"version": 2, "onImage": f"fx{i + 1:02d}_on.png", "offImage": f"fx{i + 1:02d}_off.png",
                                    "buttonId": i + 1, "numButtonsInGroup": 17, "handleName": "Data", "gestureBehaviour": "Instant"},
                                   (x, y, BTN_W, BTN_H)))
    grid_children.append(entry("fx off", "Button",
                               {"version": 2, "onImage": "fx00_on.png", "offImage": "fx00_off.png", "buttonId": 0,
                                "numButtonsInGroup": 17, "handleName": "Data", "gestureBehaviour": "Instant"},
                               (0, OFF_Y - GRID_Y, OFF_W, OFF_H)))
    candyGrid = comp([act("Mouse Down", "Q-Link"), act("Enter Pressed", "Show Overlay", "menu overlay")], grid_children)

    wheelComp = comp([act("Mouse Down", "Q-Link"), act("Double Click", "Show Overlay", "menu overlay"),
                      act("Enter Pressed", "Show Overlay", "menu overlay")], [
        focus((0, 0, WHEEL + 80, WHEEL + 92)),
        entry("wheel", "Knob", {"version": 4, "knobType": "RotatingImage", "foregroundImage": "wheel.png",
                                "backgroundImage": "wheel_plate.png", "imageScale": 1.0, "dragOrientation": "Vertical",
                                "handleName": "Data"}, (40, 0, WHEEL, WHEEL)),
        entry("value", "Label", label("Titillium Web", 30, "ff3a1f4d", "horizontallyCentred verticallyCentred"),
              (0, WHEEL + 34, WHEEL + 80, 40)),
    ])

    def lollyComp(img):
        return comp([act("Mouse Down", "Q-Link"), act("Double Click", "Show Overlay", "knob overlay"),
                     act("Enter Pressed", "Show Overlay", "knob overlay")], [
            focus((0, 0, KNOB + 20, KNOB + 40)),
            entry("knob", "Knob", {"version": 4, "knobType": "RotatingImage", "foregroundImage": img,
                                   "backgroundImage": "lolly_plate.png", "imageScale": 1.0, "dragOrientation": "Vertical",
                                   "handleName": "Data"}, (10, 0, KNOB, KNOB)),
            entry("value", "Label", label("Titillium Web", 24, "ff3a1f4d", "horizontallyCentred verticallyCentred"),
                  (0, KNOB + 6, KNOB + 20, 30)),
        ])

    def pills(prefix, n, pw):
        kids = [focus((0, 0, n * (pw + 6) + 6, 56))]
        for i in range(n):
            kids.append(entry(f"{prefix} {i}", "Button",
                              {"version": 2, "onImage": f"{prefix}{i}_on.png", "offImage": f"{prefix}{i}_off.png",
                               "buttonId": i, "numButtonsInGroup": n, "handleName": "Data", "gestureBehaviour": "Instant"},
                              (6 + i * (pw + 6), 4, pw, PH + 8)))
        return comp([act("Mouse Down", "Q-Link"), act("Enter Pressed", "Show Overlay", "knob overlay")], kids)

    base = json.load(open(os.path.join(HERE, "base_TUI.json")))["pageData"]
    overlays = [c for c in base["componentDefinitions"]["localComponentDefinitions"]
                if c["key"] in ("knob overlay", "knob overlay bipolar", "menu overlay")]
    local = [{"key": "candyGrid", "value": candyGrid}, {"key": "candyWheel", "value": wheelComp},
             {"key": "lollyMix", "value": lollyComp("lolly_mix.png")}, {"key": "lollyOut", "value": lollyComp("lolly_out.png")},
             {"key": "modePills", "value": pills("mode", 2, PW2)}, {"key": "quantPills", "value": pills("quant", 3, PW3)}] + overlays

    def place(name, typ, param, rect):
        return entry(name, typ, {"version": 1, "handleName": "Data"}, rect,
                     remap=[{"key": "Data", "value": f"Parameter {param}"}], hw="Yes", invalid="Hide")

    mode_w = 2 * (PW2 + 6) + 6
    quant_w = 3 * (PW3 + 6) + 6
    tab_children = [
        place("Effect", "candyGrid", 1, (GRID_X, GRID_Y, grid_w, grid_h)),
        place("Speed", "candyWheel", 3, (WHEEL_X - 40, WHEEL_Y, WHEEL + 80, WHEEL + 92)),
        place("Mix", "lollyMix", 2, (MIX_X - 10, MIX_Y, KNOB + 20, KNOB + 40)),
        place("Output", "lollyOut", 0, (OUT_X - 10, OUT_Y, KNOB + 20, KNOB + 40)),
        place("Mode", "modePills", 4, (MODE_X, MODE_Y, mode_w, 56)),
        place("Quantize", "quantPills", 5, (QUANT_X, QUANT_Y, quant_w, 56)),
    ]
    tab = {"version": 1, "tabName": "SUGAR", "fnKeyIndex": 0, "fnKeySubIndex": 0,
           "componentDefinition": {"version": 2, "actions": [],
                                   "backgroundData": {"version": 1,
                                                      "focussed": {"version": 1, "colour": "ffffd1ea", "image": "bg.png"},
                                                      "unfocussed": {"version": 1, "colour": "ffffd1ea", "image": "bg.png"}},
                                   "ignoreMousePresses": False, "disableCoarseDataWheel": False,
                                   "componentsData": tab_children},
           # Q-Link row 1 (Effect, Speed, Mix, Output) = the whole play area; row 2 (Mode, Quantize) = the pills
           "qlinkBoundsData": [f"{GRID_X - 10} {GRID_Y - 10} {1258 - GRID_X + 20} {OFF_Y + OFF_H - GRID_Y + 20}",
                               f"{QUANT_X - 4} {MODE_Y - 4} {quant_w + 8} {QUANT_Y + 56 - MODE_Y + 8}"]}
    tui = {"pageData": {"version": 1,
                        "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": local},
                        "replacementStrings": base["replacementStrings"],
                        "info": {"version": 1, "type": "CompleteDescription"},
                        "tabs": [tab]}}
    json.dump(tui, open(os.path.join(OUT, "TUI.json"), "w"), indent=1)

    # Q-Links: top row = Effect, Speed, Mix, Output; second row = Mode, Quantize (rows, top-down)
    ql = json.load(open(os.path.join(HERE, "base_Q-Links.json")))
    json.dump(ql, open(os.path.join(OUT, "Q-Links.json"), "w"), indent=1)

    # preview (what the tab looks like with "Stutter" selected, Mode One-Shot, Quantize Beat)
    prev = Image.open(os.path.join(img_dir, "bg.png")).convert("RGBA")
    for i in range(16):
        r, c = divmod(i, 4)
        im = Image.open(os.path.join(img_dir, f"fx{i + 1:02d}_{'on' if i == 4 else 'off'}.png"))
        prev.alpha_composite(im, (GRID_X + c * (BTN_W + GAP), GRID_Y + r * (BTN_H + GAP)))
    prev.alpha_composite(Image.open(os.path.join(img_dir, "fx00_off.png")), (GRID_X, OFF_Y))
    wp = Image.open(os.path.join(img_dir, "wheel_plate.png")); wh = Image.open(os.path.join(img_dir, "wheel.png")).rotate(-35, resample=Image.BICUBIC)
    prev.alpha_composite(wp, (WHEEL_X, WHEEL_Y)); prev.alpha_composite(wh, (WHEEL_X, WHEEL_Y))
    for img, (kx, ky), ang in [("lolly_mix.png", (MIX_X, MIX_Y), -120), ("lolly_out.png", (OUT_X, OUT_Y), 0)]:
        prev.alpha_composite(Image.open(os.path.join(img_dir, "lolly_plate.png")), (kx, ky))
        prev.alpha_composite(Image.open(os.path.join(img_dir, img)).rotate(ang, resample=Image.BICUBIC), (kx, ky))
    d = ImageDraw.Draw(prev)
    vf = ImageFont.truetype(F_BOLD, 28); vf.set_variation_by_axes([700])
    sf = ImageFont.truetype(F_BOLD, 22); sf.set_variation_by_axes([700])
    for txt, box, f in [("2 Bars", (WHEEL_X - 40, WHEEL_Y + WHEEL + 34, WHEEL_X + WHEEL + 40, WHEEL_Y + WHEEL + 74), vf),
                        ("100%", (MIX_X - 20, MIX_Y + KNOB + 6, MIX_X + KNOB + 20, MIX_Y + KNOB + 36), sf),
                        ("0.0 dB", (OUT_X - 20, OUT_Y + KNOB + 6, OUT_X + KNOB + 20, OUT_Y + KNOB + 36), sf)]:
        l, t, r, b = d.textbbox((0, 0), txt, font=f)
        d.text(((box[0] + box[2] - (r - l)) / 2 - l, (box[1] + box[3] - (b - t)) / 2 - t), txt, font=f, fill=INK)
    for i in range(2):
        prev.alpha_composite(Image.open(os.path.join(img_dir, f"mode{i}_{'on' if i == 0 else 'off'}.png")), (MODE_X + 6 + i * (PW2 + 6), MODE_Y + 4))
    for i in range(3):
        prev.alpha_composite(Image.open(os.path.join(img_dir, f"quant{i}_{'on' if i == 1 else 'off'}.png")), (QUANT_X + 6 + i * (PW3 + 6), QUANT_Y + 4))
    prev.save(os.path.join(HERE, "..", "gui_preview.png"))
    print("skin written to", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
