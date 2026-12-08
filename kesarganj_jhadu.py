"""
55.82s Folklore Horror Story Animation synced to dellooaoao.mp3 ("आधी रात की झाड़ू — केसरगंज").
Built with growkaz-cutout-tales (Folklore Horror Reference Master Edition, 1920x1080 @ 30fps).
"""
import glob
import math
import os
import sys
import cairo
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "scripts"))

import engine as E
from engine import (
    CAST, EXPR, FPS, H, LINE, MOODS, POSES, W,
    cam_transform, character, clamp, darker, dust, ease, flash, fog,
    fs, glow, god_rays, hexc, hindi_text, lerp, poly, pop, rrect, shade,
    shake_offset, stars, stroke, sun, vignette,
)
from indian_sets import draw_arch, draw_diya, draw_marigold_garland, set_haveli

DUR = 55.82
TOTAL_FRAMES = 1675  # ceil(55.82 * 30)


def _configure_fonts():
    """Ensure engine.py uses real installed Devanagari & Latin fonts on Ubuntu or Android."""
    deva_candidates = (
        glob.glob("/usr/share/fonts/**/NotoSansDevanagari*Bold*.ttf", recursive=True)
        + glob.glob("/usr/share/fonts/**/NotoSansDevanagari*.ttf", recursive=True)
        + ["/system/fonts/NotoSansDevanagari-VF.ttf"]
    )
    serif_candidates = (
        glob.glob("/usr/share/fonts/**/NotoSerifDevanagari*Bold*.ttf", recursive=True)
        + glob.glob("/usr/share/fonts/**/NotoSerifDevanagari*.ttf", recursive=True)
        + deva_candidates
    )
    latin_candidates = (
        [p for p in glob.glob("/usr/share/fonts/**/NotoSans*-Bold.ttf", recursive=True) if "Devanagari" not in p]
        + glob.glob("/usr/share/fonts/**/DejaVuSans-Bold.ttf", recursive=True)
        + ["/system/fonts/Roboto-Regular.ttf"]
    )
    for p in deva_candidates:
        if os.path.isfile(p):
            E.DEVA_FONT = p
            break
    for p in serif_candidates:
        if os.path.isfile(p):
            E.DEVA_SERIF = p
            break
    for p in latin_candidates:
        if os.path.isfile(p):
            E.LATIN_FONT = p
            break


_configure_fonts()

# Override kit characters & add custom Nikhil / Dad / Family roles cleanly in muted folklore palette
CAST["nikhil"] = dict(
    skin="b",
    hair="layered",
    face_style="illustrated",
    hair_col=hexc("171923"),
    shirt=hexc("a89b89"),
    jacket=hexc("232c3d"),
    pants=hexc("1e222b"),
    shoes=hexc("181414"),
    stubble=False,
)
CAST["dad_k"] = dict(
    skin="b",
    hair="short",
    face_style="illustrated",
    hair_col=hexc("24262e"),
    shirt=hexc("8f7a64"),
    nehru=hexc("2e3a38"),
    pants=hexc("342d26"),
    shoes=hexc("241b16"),
    mustache=True,
    stubble=True,
)
CAST["maa_k"] = dict(
    skin="a",
    hair="bun",
    face_style="illustrated",
    hair_col=hexc("181519"),
    shirt=hexc("8c5434"),
    saree=hexc("7a2932"),
    gold=hexc("b58c3c"),
    pants=hexc("7a2932"),
    shoes=hexc("38241d"),
    female=True,
    bindi=hexc("8c242b"),
    sindoor=True,
    jhumka=True,
    necklace=True,
    bangles=True,
    mole=True,
)
CAST["sis_k"] = dict(
    skin="a",
    hair="long",
    face_style="illustrated",
    hair_col=hexc("161822"),
    shirt=hexc("7d4842"),
    saree=hexc("354759"),
    gold=hexc("aa873b"),
    pants=hexc("354759"),
    shoes=hexc("2e201a"),
    female=True,
    bindi=hexc("7a222a"),
)

POSES["hold_broom"] = dict(ba1=-0.22, ba2=-1.55, fa1=0.20, fa2=1.45, both_front=True)
POSES["sweep_l"] = dict(ba1=-0.35, ba2=-1.15, fa1=0.35, fa2=0.85, both_front=True)
POSES["sweep_r"] = dict(ba1=-0.10, ba2=-1.45, fa1=0.10, fa2=1.25, both_front=True)

_BG_CACHE = {}
_MULT_SURF = None


def _get_blurred_bg(key, draw_fn, radius=15.5, scale_down=2):
    """Cache Gaussian-blurred static backgrounds per shot so 1080p renders 10x faster."""
    if key in _BG_CACHE:
        return _BG_CACHE[key]
    sw, sh = max(1, W // scale_down), max(1, H // scale_down)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, sw, sh)
    ctx = cairo.Context(surf)
    ctx.scale(1.0 / scale_down, 1.0 / scale_down)
    draw_fn(ctx)
    surf.flush()
    im = Image.frombuffer("RGBA", (sw, sh), bytes(surf.get_data()), "raw", "BGRA", 0, 1)
    if radius > 0:
        im = im.filter(ImageFilter.GaussianBlur(radius / scale_down))
    if scale_down != 1:
        im = im.resize((W, H), Image.BILINEAR)
    out = cairo.ImageSurface.create_for_data(bytearray(im.tobytes("raw", "BGRA")), cairo.FORMAT_ARGB32, W, H)
    if len(_BG_CACHE) > 24:
        _BG_CACHE.clear()
    _BG_CACHE[key] = out
    return out


def _draw_char_blended(c, draw_char_fn, tint_hex, tint_alpha):
    """
    MANDATORY Folklore Anti-Sticker Lighting Blend (Z-Index 95):
    Draws character group onto offscreen surface and applies Multiply tint masked to char alpha.
    """
    cs = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cc = cairo.Context(cs)
    draw_char_fn(cc)
    cs.flush()

    ms = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    mc = cairo.Context(ms)
    mc.set_source_surface(cs, 0, 0)
    mc.paint()
    mc.set_operator(cairo.OPERATOR_MULTIPLY)
    tr, tg, tb, _ = hexc(tint_hex)
    mc.set_source_rgba(tr, tg, tb, 1.0)
    mc.mask_surface(cs, 0, 0)

    cc.set_operator(cairo.OPERATOR_OVER)
    cc.set_source_surface(ms, 0, 0)
    cc.paint_with_alpha(tint_alpha)

    c.save()
    c.set_source_surface(cs, 0, 0)
    c.paint()
    c.restore()


def _blink_at(t, marks):
    return any(m <= t < m + 0.16 for m in marks)


def _wall_texture_and_cracks(c, y_max=780, seed=7):
    """Mottled plaster patches + fine 1.2px wall cracks per Folklore Spec Section 4."""
    import random
    rng = random.Random(seed)
    c.save()
    for _ in range(28):
        px = rng.uniform(40, W - 40)
        py = rng.uniform(30, y_max - 30)
        pr = rng.uniform(45, 130)
        g = cairo.RadialGradient(px, py, 6, px, py, pr)
        g.add_color_stop_rgba(0, 0.04, 0.02, 0.02, 0.11)
        g.add_color_stop_rgba(1, 0.04, 0.02, 0.02, 0.0)
        c.set_source(g)
        c.arc(px, py, pr, 0, 6.3)
        c.fill()
    for _ in range(7):
        x, y = rng.uniform(80, W - 80), rng.uniform(80, y_max - 60)
        c.move_to(x, y)
        for _ in range(4):
            x += rng.uniform(-32, 32)
            y += rng.uniform(14, 48)
            c.line_to(x, y)
        stroke(c, 1.2, hexc("2a1f18", 0.62))
    # Wall-to-floor ambient occlusion gradient
    ao = cairo.LinearGradient(0, y_max - 42, 0, y_max)
    ao.add_color_stop_rgba(0, 0, 0, 0, 0.0)
    ao.add_color_stop_rgba(1, 0, 0, 0, 0.36)
    c.rectangle(-80, y_max - 42, W + 160, 42)
    c.set_source(ao)
    c.fill()
    c.restore()


def _draw_jhadu(c, x, y, angle=0.0, scale=1.0, red_thread=False):
    """Rustic Indian coconut-bristle broom (झाड़ू) with optional sacred red kalava thread."""
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    c.scale(scale, scale)
    # Bristle flare fanning downward
    poly(c, [(-14, -35), (14, -35), (38, 125), (-38, 125)])
    fs(c, hexc("6c5438"), 2.8)
    for bx in (-22, -11, 0, 11, 22):
        c.move_to(bx * 0.45, -30)
        c.line_to(bx * 1.3, 122)
        stroke(c, 1.6, hexc("3b2b1a", 0.72))
    # Top grip bundle
    rrect(c, -15, -145, 30, 118, 9)
    fs(c, hexc("59422b"), 2.8)
    if red_thread:
        # 4 tight sacred crimson kalava wraps + hanging thread tail
        for wy in (-42, -32, -22, -12):
            rrect(c, -18, wy, 36, 7, 3)
            fs(c, hexc("982c34"), 2.0)
        c.move_to(16, -24)
        c.curve_to(40, -10, 44, 18, 32, 42)
        stroke(c, 3.2, hexc("982c34"))
        c.move_to(16, -18)
        c.curve_to(34, 4, 24, 32, 18, 52)
        stroke(c, 2.8, hexc("7d2028"))
    else:
        for wy in (-36, -24):
            rrect(c, -17, wy, 34, 6, 3)
            fs(c, hexc("2c221b"), 1.8)
    c.restore()


def _draw_tulsi(c, x, y, sway=0.0, lit_diya=True, t=0.0):
    """Traditional terracotta/brick Tulsi Vrindavan planter (तुलसी चौरा) with leaves & diya."""
    c.save()
    c.translate(x, y)
    # Ground contact shadow
    c.save()
    c.translate(0, 6)
    c.scale(1.0, 0.20)
    c.arc(0, 0, 74, 0, 6.3)
    c.set_source_rgba(*hexc("0b0908", 0.55))
    c.fill()
    c.restore()

    # Base pedestal & planter body
    rrect(c, -56, -22, 112, 24, 4)
    fs(c, hexc("633829"), 2.8)
    poly(c, [(-44, -22), (44, -22), (38, -110), (-38, -110)])
    fs(c, hexc("7d4632"), 3.0)
    rrect(c, -48, -126, 96, 18, 4)
    fs(c, hexc("8f513b"), 2.8)
    # Om/sacred niche accent
    rrect(c, -16, -86, 32, 40, 12)
    fs(c, hexc("4a271c"), 2.2)

    # Swaying green Tulsi foliage
    c.save()
    c.translate(0, -126)
    c.rotate(sway * 0.04)
    for ox, oy, rot, lsc in (
        (-28, -28, -0.5, 0.85),
        (-10, -48, -0.2, 1.0),
        (12, -52, 0.15, 1.05),
        (30, -30, 0.5, 0.85),
        (0, -68, 0.0, 0.92),
    ):
        c.save()
        c.translate(ox, oy)
        c.rotate(rot + sway * 0.08)
        c.scale(0.55 * lsc, 1.0 * lsc)
        c.arc(0, 0, 22, 0, 6.3)
        fs(c, hexc("2e4a31"), 2.2)
        c.restore()
    c.restore()
    c.restore()

    if lit_diya:
        draw_diya(c, x, y - 34, t, sc=0.68)


def _folklore_tag(c, t, t0, t1, x, y, title, sub=None):
    """Muted parchment-and-crimson folklore title card matching Section 2/4 bans."""
    if t < t0 or t > t1:
        return
    a = min(ease((t - t0) / 0.38), ease((t1 - t) / 0.35))
    sc = lerp(0.96, 1.00, ease((t - t0) / 0.42))
    c.save()
    c.translate(x, y)
    c.scale(sc, sc)
    w, h = 440, (108 if sub else 70)
    rrect(c, -w / 2, -h / 2, w, h, 8)
    c.set_source_rgba(*hexc("120c10", 0.86 * a))
    c.fill_preserve()
    stroke(c, 2.4, hexc("984149", 0.85 * a))
    hindi_text(c, title, 0, (-12 if sub else 14), 34, (*hexc("edddd5")[:3], a), True, shadow=True)
    if sub:
        hindi_text(c, sub, 0, 32, 24, (*hexc("d99b58")[:3], a), False, shadow=True)
    c.restore()


def _folklore_rule_banner(c, t, t0, t1, label, txt, y=148):
    """Folklore Horror Niyam banner with muted #984149 crimson & #EDDDD5 text."""
    if t < t0 or t > t1:
        return
    a = min(ease((t - t0) / 0.40), ease((t1 - t) / 0.35))
    c.save()
    c.translate(W / 2, y)
    bw, bh = 1040, 118
    rrect(c, -bw / 2, -bh / 2, bw, bh, 10)
    c.set_source_rgba(*hexc("110a0d", 0.90 * a))
    c.fill_preserve()
    stroke(c, 2.8, hexc("984149", 0.90 * a))
    rrect(c, -bw / 2 + 22, -24, 170, 48, 6)
    c.set_source_rgba(*hexc("984149", 0.92 * a))
    c.fill()
    hindi_text(c, label, -bw / 2 + 107, 13, 28, (*hexc("edddd5")[:3], a), True, shadow=False)
    hindi_text(c, txt, 85, 16, 38, (*hexc("edddd5")[:3], a), True, shadow=True)
    c.restore()


def _folklore_big_question(c, t, t0, t1, txt, y=940):
    """Low-key atmospheric Hindi title emphasis (`#EDDDD5` + `#984149` subtle glow)."""
    if t < t0 or t > t1:
        return
    a = min(ease((t - t0) / 0.45), ease((t1 - t) / 0.35))
    sc = lerp(0.96, 1.00, ease((t - t0) / 0.45))
    c.save()
    c.translate(W / 2, y)
    c.scale(sc, sc)
    rrect(c, -470, -46, 940, 82, 8)
    c.set_source_rgba(*hexc("0a0608", 0.72 * a))
    c.fill()
    hindi_text(c, txt, 2, 16, 54, (*hexc("984149")[:3], a * 0.55), True, shadow=False)
    hindi_text(c, txt, 0, 14, 54, (*hexc("edddd5")[:3], a), True, shadow=True)
    c.restore()


# ---------------- Static Background Drawers (for Cached DoF Blur) ----------------

def _bg_night_courtyard_far(c):
    """Night Exterior mood (#090E1A / #151E33) Kesarganj haveli courtyard."""
    m = MOODS["horror"]
    sg = cairo.LinearGradient(0, 0, 0, 740)
    sg.add_color_stop_rgba(0, *hexc("090e1a"))
    sg.add_color_stop_rgba(1, *hexc("151e33"))
    c.rectangle(-80, -80, W + 160, 820)
    c.set_source(sg)
    c.fill()
    stars(c, 0.55)
    # Pale silver-blue moon (#5B7399)
    glow(c, 1520, 190, 75, hexc("5b7399")[:3], 0.35, 3.6)
    c.arc(1520, 190, 48, 0, 6.3)
    c.set_source_rgba(*hexc("c2ccd9"))
    c.fill()

    # Distant ancestral verandah & pillars
    c.rectangle(160, 290, 1600, 490)
    c.set_source_rgba(*hexc("131826"))
    c.fill()
    for ax in (320, 760, 1200):
        draw_arch(c, ax, 360, 260, 415, hexc("0a0d16"), 2.6)
    for px in (250, 685, 1125, 1560):
        rrect(c, px, 290, 48, 490, 4)
        fs(c, hexc("1b2234"), 2.4)
    _wall_texture_and_cracks(c, 775, seed=19)
    # Stone courtyard floor
    fg = cairo.LinearGradient(0, 775, 0, H)
    fg.add_color_stop_rgba(0, *hexc("182032"))
    fg.add_color_stop_rgba(1, *hexc("0b0f1a"))
    c.rectangle(-100, 775, W + 200, H - 775)
    c.set_source(fg)
    c.fill()
    for sx in range(0, W + 200, 190):
        c.move_to(sx, 775)
        c.line_to(sx + (sx - W / 2) * 0.45, H)
        stroke(c, 2.0, hexc("090d16", 0.55))


def _bg_night_room(c):
    """Night Indoor mood (#0E1624 / #060A12) locked wooden door + barred arched window."""
    wg = cairo.LinearGradient(0, 0, 0, 810)
    wg.add_color_stop_rgba(0, *hexc("0e1624"))
    wg.add_color_stop_rgba(1, *hexc("172136"))
    c.rectangle(-80, -80, W + 160, 890)
    c.set_source(wg)
    c.fill()
    _wall_texture_and_cracks(c, 810, seed=42)

    # Moonlit barred window on left
    wx, wy, ww, wh = 165, 165, 250, 340
    rrect(c, wx - 14, wy - 14, ww + 28, wh + 28, 10)
    fs(c, hexc("0a0f1a"), 3.0)
    c.rectangle(wx, wy, ww, wh)
    c.set_source_rgba(*hexc("23304d"))
    c.fill()
    for bx in (wx + 62, wx + 125, wx + 188):
        c.move_to(bx, wy)
        c.line_to(bx, wy + wh)
        stroke(c, 5.5, hexc("090d16"))
    for by in (wy + 115, wy + 225):
        c.move_to(wx, by)
        c.line_to(wx + ww, by)
        stroke(c, 4.0, hexc("090d16"))

    # Heavy latched wooden door on right
    dx, dy, dw, dh = 1430, 190, 290, 620
    rrect(c, dx - 16, dy - 16, dw + 32, dh + 16, 8)
    fs(c, hexc("140e0d"), 3.2)
    rrect(c, dx, dy, dw, dh, 4)
    fs(c, hexc("2a1a16"), 3.0)
    rrect(c, dx + 34, dy + 42, dw - 68, 200, 4)
    fs(c, hexc("1e120f"), 2.2)
    rrect(c, dx + 34, dy + 280, dw - 68, 250, 4)
    fs(c, hexc("1e120f"), 2.2)
    # Iron bolt latch
    rrect(c, dx + 18, dy + 310, 64, 16, 4)
    fs(c, hexc("3b424d"), 2.2)

    # Dark floor
    fg = cairo.LinearGradient(0, 810, 0, H)
    fg.add_color_stop_rgba(0, *hexc("0a0e18"))
    fg.add_color_stop_rgba(1, *hexc("060a12"))
    c.rectangle(-100, 810, W + 200, H - 810)
    c.set_source(fg)
    c.fill()
    # Faint moonlight shaft from window
    god_rays(c, x=280, y=180, spread=0.35, col=hexc("5a7099")[:3], a=0.20, n=3)


def _bg_dusk_verandah(c):
    """Evening/Dusk mood (#3C2D25 / #302F3B) Kesarganj verandah with sunset sky."""
    sg = cairo.LinearGradient(0, 0, 0, 760)
    sg.add_color_stop_rgba(0, *hexc("302f3b"))
    sg.add_color_stop_rgba(0.6, *hexc("4a2e2c"))
    sg.add_color_stop_rgba(1, *hexc("3c2d25"))
    c.rectangle(-80, -80, W + 160, 840)
    c.set_source(sg)
    c.fill()
    # Distant sunset archway opening
    draw_arch(c, 160, 120, 440, 640, hexc("8c543a"), 3.2)
    glow(c, 380, 430, 140, hexc("d99b58")[:3], 0.42, 2.5)
    # Verandah back plaster wall
    c.rectangle(660, 0, W - 600, 770)
    c.set_source_rgba(*hexc("3c2d25"))
    c.fill()
    _wall_texture_and_cracks(c, 770, seed=71)
    # Stone floor
    fg = cairo.LinearGradient(0, 770, 0, H)
    fg.add_color_stop_rgba(0, *hexc("302724"))
    fg.add_color_stop_rgba(1, *hexc("1c1614"))
    c.rectangle(-100, 770, W + 200, H - 770)
    c.set_source(fg)
    c.fill()


# ---------------- Shot Renderers ----------------

def render_shot_1_courtyard_310am(c, t, lt, dur):
    """0.0s - 4.4s: 'रात के 3 बजकर 10 मिनट पर, हमारे आंगन में कोई झाड़ू लगा रहा था।'"""
    zoom = (1.02, 1.12)
    focus = (980.0, 560.0)
    c.save()
    cam_transform(c, lt, dur, depth=0.70, zoom=zoom, focus=focus, drift=32.0)
    _bg_night_courtyard_far(c)
    _draw_tulsi(c, 1520, 840, sway=math.sin(t * 2.1), lit_diya=False, t=t)
    c.restore()

    # Creeping shadow silhouette with broom far across courtyard
    c.save()
    cam_transform(c, lt, dur, depth=1.0, zoom=zoom, focus=focus, drift=38.0)
    sx = 820 + math.sin(t * 1.4) * 35
    c.save()
    c.translate(sx, 775)
    c.scale(1.1, 1.1)
    poly(c, [(-28, -280), (28, -280), (54, 0), (-54, 0)])
    c.set_source_rgba(*hexc("060810", 0.72))
    c.fill()
    c.arc(0, -315, 34, 0, 6.3)
    c.fill()
    _draw_jhadu(c, 48, -95, angle=0.35 + math.sin(t * 5.0) * 0.16, scale=0.85, red_thread=False)
    c.restore()
    fog(c, t, y=820, col=hexc("4e628a")[:3], a=0.22)
    c.restore()

    E.fg_silhouette(c, kind="branch", blur_r=5.0, col=hexc("04070e", 0.90))
    dust(c, t, hexc("dcd7ce", 0.60)[:3])
    vignette(c, 0.72)
    _folklore_tag(c, t, 0.25, 4.1, 330, 155, "रात 03:10", "केसरगंज — आँगन")


def render_shot_2_broom_sweeping_ecu(c, t, lt, dur):
    """4.4s - 8.2s: Audio 'सर्र... सर्र... सर्र...' (3 rhythmic physical broom sweeps)."""
    zoom = (1.15, 1.24)
    focus = (960.0, 690.0)
    c.save()
    cam_transform(c, lt, dur, depth=0.6, zoom=zoom, focus=focus, drift=-10.0)
    bg_surf = _get_blurred_bg("night_courtyard_16", _bg_night_courtyard_far, radius=16.0)
    c.set_source_surface(bg_surf, 0, 0)
    c.paint()
    c.restore()

    # 3 distinct sweep pulses aligned to 'सर्र... सर्र... सर्र...'
    c.save()
    cam_transform(c, lt, dur, depth=1.0, zoom=zoom, focus=focus, drift=-12.0)
    sw = math.sin((t - 4.4) * 5.4)
    bx = 940 + sw * 145
    by = 620
    # Creepy dark shadow hand/robe above broom
    poly(c, [(bx - 60, 120), (bx + 45, 120), (bx + 85, 580), (bx - 90, 580)])
    c.set_source_rgba(*hexc("04060c", 0.84))
    c.fill()
    # Ground contact shadow
    c.save()
    c.translate(bx + 20, 815)
    c.scale(1.0, 0.22)
    c.arc(0, 0, 105, 0, 6.3)
    c.set_source_rgba(*hexc("04060c", 0.68))
    c.fill()
    c.restore()
    # Broom angled dynamically with sweep
    _draw_jhadu(c, bx, by, angle=-0.22 + sw * 0.26, scale=1.95, red_thread=False)

    # Dust puffs kicked up on each sweep
    for k in range(5):
        px = bx - sw * (40 + k * 24) + math.sin(t * 8 + k) * 14
        py = 805 - abs(sw) * (15 + k * 8) - k * 4
        c.arc(px, py, 9 + k * 3, 0, 6.3)
        c.set_source_rgba(*hexc("dcd7ce", 0.28))
        c.fill()
    c.restore()

    E.fg_silhouette(c, kind="pillar", blur_r=5.5, col=hexc("04070e", 0.90))
    vignette(c, 0.72)


def render_shot_3_family_in_room(c, t, lt, dur):
    """8.2s - 15.2s: 'दिक्कत ये थी कि उस वक्त हम पाँचों, पूरा परिवार, एक ही कमरे में बैठे थे।'"""
    zoom = (1.00, 1.07)
    focus = (910.0, 470.0)
    c.save()
    cam_transform(c, lt, dur, depth=0.65, zoom=zoom, focus=focus, drift=8.0)
    bg_surf = _get_blurred_bg("night_room_8", _bg_night_room, radius=8.0)
    c.set_source_surface(bg_surf, 0, 0)
    c.paint()
    c.restore()

    c.save()
    cam_transform(c, lt, dur, depth=1.0, zoom=zoom, focus=focus, drift=12.0)

    def _draw_all_five(cc):
        # Back row: Dad (center-left), Mom (center-right), Dadi (right) — full headroom
        for nm, cx, cy, sc, pose, ex, flp, sd, bl in (
            ("dad_k", 585, 920, 1.46, "guard", "fear", False, 1, (9.4, 13.8)),
            ("maa_k", 845, 928, 1.42, "hold", "worried", False, 2, (10.1, 14.3)),
            ("dadi", 1110, 936, 1.38, "sad", "dread", True, 3, (11.2,)),
            ("sis_k", 415, 980, 1.20, "guard", "fear", False, 4, (9.8, 13.4)),
            ("nikhil", 725, 1005, 1.22, "hold_broom", "fear", False, 5, (10.6,)),
        ):
            cc.save()
            cc.translate(cx, cy)
            cc.scale(sc, sc)
            character(
                cc, nm, t, pose=pose, expr=ex, blink=_blink_at(t, bl),
                flip=flp, seed=sd, rim=hexc("5b7399", 0.82), rim_side=1, ground_shadow=True,
            )
            cc.restore()

    # Apply exact Night Indoor Anti-Sticker Multiply Tint (#0D1930 at 56%)
    _draw_char_blended(c, _draw_all_five, "0d1930", 0.56)

    # Small glowing earthen diya on wooden stool on the right warming the room
    rrect(c, 1250, 770, 110, 105, 6)
    fs(c, hexc("2a1a14"), 2.6)
    draw_diya(c, 1305, 765, t, sc=0.95)
    c.restore()

    dust(c, t, hexc("dcd7ce", 0.55)[:3])
    vignette(c, 0.68)


def render_shot_4_nikhil_red_thread_broom(c, t, lt, dur):
    """15.2s - 20.5s: 'और घर की इकलौती झाड़ू लाल धागे से बंधी हुई मेरे हाथ में थी।'"""
    zoom = (1.46, 1.60)
    focus = (860.0, 445.0)
    c.save()
    cam_transform(c, lt, dur, depth=0.60, zoom=zoom, focus=focus, drift=-6.0)
    bg_surf = _get_blurred_bg("night_room_16", _bg_night_room, radius=16.0)
    c.set_source_surface(bg_surf, 0, 0)
    c.paint()
    c.restore()

    c.save()
    cam_transform(c, lt, dur, depth=1.0, zoom=zoom, focus=focus, drift=-6.0)

    def _draw_nikhil_with_broom(cc):
        cc.save()
        cc.translate(860, 1100)
        cc.scale(1.56, 1.56)
        character(
            cc, "nikhil", t, pose="hold_broom", expr="fear",
            blink=_blink_at(t, (16.8, 19.6)), flip=False, seed=5,
            rim=hexc("5b7399", 0.85), rim_side=-1, ground_shadow=False,
        )
        cc.restore()
        # Prominent sacred red-thread-tied broom clutched cleanly across his hands
        _draw_jhadu(cc, 910, 680, angle=-0.16, scale=1.38, red_thread=True)

    _draw_char_blended(c, _draw_nikhil_with_broom, "0d1930", 0.54)
    c.restore()

    E.fg_silhouette(c, kind="doorframe", blur_r=5.0, col=hexc("04070e", 0.88))
    dust(c, t, hexc("dcd7ce", 0.55)[:3])
    vignette(c, 0.68)
    _folklore_tag(c, t, 15.8, 20.2, 1430, 220, "इकलौती झाड़ू", "लाल धागे से बंधी हुई")


def render_shot_5_who_is_outside_door(c, t, lt, dur):
    """20.5s - 27.5s: 'तो फिर बाहर झाड़ू कौन लगा रहा था?' + heavy bass hit at 25.0s."""
    shk = shake_offset(t, amp=6.5, freq=18.0, decay=4.2, t0=25.0)
    zoom = (1.28, 1.40)
    focus = (1240.0, 425.0)

    c.save()
    cam_transform(c, lt, dur, depth=0.65, zoom=zoom, focus=focus, drift=8.0, shake=shk)
    bg_surf = _get_blurred_bg("night_room_15", _bg_night_room, radius=15.0)
    c.set_source_surface(bg_surf, 0, 0)
    c.paint()
    c.restore()

    c.save()
    cam_transform(c, lt, dur, depth=1.0, zoom=zoom, focus=focus, drift=10.0, shake=shk)
    # Sharp locked door + eerie broom shadow creeping across the bottom door crack
    dx, dy, dw, dh = 1280, 220, 280, 590
    rrect(c, dx - 16, dy - 16, dw + 32, dh + 16, 8)
    fs(c, hexc("120b0a"), 3.2)
    rrect(c, dx, dy, dw, dh, 4)
    fs(c, hexc("2a1a16"), 3.0)
    rrect(c, dx + 22, dy + 280, 74, 18, 4)
    fs(c, hexc("4a5360"), 2.4)
    # Pale moonlight & moving shadow creeping beneath the door gap
    c.rectangle(dx, dy + dh - 6, dw, 10)
    c.set_source_rgba(*hexc("5b7399", 0.55))
    c.fill()
    sh_x = dx + 120 + math.sin(t * 4.5) * 65
    c.arc(sh_x, dy + dh + 18, 42, 0, 6.3)
    c.set_source_rgba(*hexc("04060c", 0.85))
    c.fill()

    # Over-shoulder foreground Nikhil on left staring at the door in dread
    def _draw_nikhil_dread(cc):
        cc.save()
        cc.translate(790, 1135)
        cc.scale(1.66, 1.66)
        character(
            cc, "nikhil", t, pose="hold", expr=("shock" if t >= 24.8 else "dread"),
            blink=_blink_at(t, (22.4,)), flip=False, seed=5,
            rim=hexc("d9822b", 0.85), rim_side=1, ground_shadow=False,
        )
        cc.restore()

    _draw_char_blended(c, _draw_nikhil_dread, "0d1930", 0.55)
    c.restore()

    flash(c, t, 25.0, dur=0.22, col=(0.35, 0.45, 0.65))
    vignette(c, 0.70)
    _folklore_big_question(c, t, 21.0, 27.1, "बाहर झाड़ू कौन लगा रहा था?")


def render_shot_6_nikhil_intro(c, t, lt, dur):
    """27.5s - 34.4s: 'मेरा नाम निखिल है, और ये सब शुरू हुआ था मेरी एक छोटी सी गलती से।'"""
    zoom = (1.42, 1.54)
    focus = (960.0, 480.0)
    c.save()
    cam_transform(c, lt, dur, depth=0.60, zoom=zoom, focus=focus, drift=-6.0)
    bg_surf = _get_blurred_bg("dusk_verandah_16", _bg_dusk_verandah, radius=16.0)
    c.set_source_surface(bg_surf, 0, 0)
    c.paint()
    c.restore()

    c.save()
    cam_transform(c, lt, dur, depth=1.0, zoom=zoom, focus=focus, drift=-6.0)

    def _draw_nikhil_sad(cc):
        cc.save()
        cc.translate(960, 1070)
        cc.scale(1.66, 1.66)
        character(
            cc, "nikhil", t, pose="sad", pose2="think",
            k=ease(clamp((t - 30.2) / 1.2)),
            expr=("think" if t >= 30.5 else "sad"),
            blink=_blink_at(t, (29.1, 32.8)), flip=False, seed=5,
            rim=hexc("e6a96c", 0.85), rim_side=-1, ground_shadow=False,
        )
        cc.restore()

    _draw_char_blended(c, _draw_nikhil_sad, "3c2218", 0.32)
    c.restore()

    E.fg_silhouette(c, kind="pillar", blur_r=4.5, col=hexc("120b09", 0.78))
    dust(c, t, hexc("dcd7ce", 0.55)[:3])
    vignette(c, 0.50)
    _folklore_tag(c, t, 28.0, 33.8, 1370, 240, "निखिल", "मेरी एक छोटी सी गलती")


def render_shot_7_dadi_rule_banner(c, t, lt, dur):
    """34.4s - 40.2s: 'दादी के घर में बस एक नियम था — सूरज ढलने के बाद झाड़ू मत लगाना।'"""
    zoom = (1.36, 1.46)
    focus = (760.0, 520.0)
    c.save()
    cam_transform(c, lt, dur, depth=0.60, zoom=zoom, focus=focus, drift=6.0)
    bg_surf = _get_blurred_bg("dusk_verandah_16", _bg_dusk_verandah, radius=16.5)
    c.set_source_surface(bg_surf, 0, 0)
    c.paint()
    c.restore()

    c.save()
    cam_transform(c, lt, dur, depth=1.0, zoom=zoom, focus=focus, drift=6.0)

    def _draw_dadi(cc):
        cc.save()
        cc.translate(650, 1140)
        cc.scale(1.60, 1.60)
        character(
            cc, "dadi", t, pose="point", expr="intense",
            blink=_blink_at(t, (36.2, 39.1)), flip=False, seed=3,
            rim=hexc("e6a96c", 0.85), rim_side=-1, ground_shadow=False,
        )
        cc.restore()

    _draw_char_blended(c, _draw_dadi, "3c2218", 0.32)
    c.restore()

    dust(c, t, hexc("dcd7ce", 0.55)[:3])
    vignette(c, 0.52)
    _folklore_rule_banner(c, t, 35.1, 40.0, "नियम #1", "सूरज ढलने के बाद झाड़ू मत लगाना", y=108)


def render_shot_8_broke_the_rule(c, t, lt, dur):
    """40.2s - 46.0s: 'मैंने लगा दी।' + sunset sweeping action & sudden dark chill."""
    shk = shake_offset(t, amp=5.5, freq=16.0, decay=3.8, t0=41.8)
    zoom = (1.16, 1.28)
    focus = (960.0, 580.0)
    chill = ease(clamp((t - 41.4) / 1.0))

    c.save()
    cam_transform(c, lt, dur, depth=0.65, zoom=zoom, focus=focus, drift=-12.0, shake=shk)
    _bg_dusk_verandah(c)
    if chill > 0.01:
        c.set_source_rgba(*hexc("090e1a", 0.62 * chill))
        c.paint()
    c.restore()

    c.save()
    cam_transform(c, lt, dur, depth=1.0, zoom=zoom, focus=focus, drift=-12.0, shake=shk)
    sw = math.sin((t - 40.2) * 5.2)

    def _draw_sweeping_nikhil(cc):
        cc.save()
        cc.translate(920 + sw * 28, 945)
        cc.scale(1.48, 1.48)
        character(
            cc, "nikhil", t, pose="sweep_l", pose2="sweep_r", k=0.5 + 0.5 * sw,
            expr=("worried" if chill > 0.4 else "neutral"),
            blink=_blink_at(t, (43.5,)), flip=False, seed=5,
            rim=hexc("5b7399" if chill > 0.5 else "e6a96c", 0.85), rim_side=-1, ground_shadow=True,
        )
        cc.restore()
        _draw_jhadu(cc, 965 + sw * 78, 675, angle=-0.24 + sw * 0.28, scale=1.35, red_thread=True)

    _draw_char_blended(c, _draw_sweeping_nikhil, "0d1930" if chill > 0.5 else "3c2218", lerp(0.32, 0.56, chill))

    # Ominous dark shadow creeping up from behind after t=41.5s
    if chill > 0.05:
        c.save()
        poly(c, [(1320 - chill * 120, 780), (1560, 420), (1680, 420), (1490 - chill * 80, 780)])
        c.set_source_rgba(*hexc("04070e", 0.68 * chill))
        c.fill()
        c.restore()
    c.restore()

    vignette(c, lerp(0.48, 0.70, chill))
    _folklore_big_question(c, t, 40.6, 44.5, "मैंने झाड़ू लगा दी...")


def render_shot_9_kesarganj_arrival(c, t, lt, dur):
    """46.0s - 51.2s: 'दादाजी के जाने के बाद, हम सब केसरगंज में दादी के पास रहने आ गए।'"""
    zoom = (1.14, 1.24)
    focus = (960.0, 540.0)
    c.save()
    cam_transform(c, lt, dur, depth=0.65, zoom=zoom, focus=focus, drift=8.0)
    _bg_dusk_verandah(c)
    # Framed portrait of Dadaji with marigold garland on the plaster wall
    fx, fy, fw, fh = 840, 175, 220, 260
    rrect(c, fx - 12, fy - 12, fw + 24, fh + 24, 8)
    fs(c, hexc("2c1b14"), 3.0)
    rrect(c, fx, fy, fw, fh, 4)
    fs(c, hexc("8c7d6b"), 2.4)
    # Sepia portrait silhouette inside frame
    c.arc(fx + fw / 2, fy + 95, 36, 0, 6.3)
    c.set_source_rgba(*hexc("3d322a"))
    c.fill()
    poly(c, [(fx + 52, fy + fh - 10), (fx + fw - 52, fy + fh - 10), (fx + fw - 70, fy + 145), (fx + 70, fy + 145)])
    c.fill()
    draw_marigold_garland(c, fx + 10, fy + 12, fx + fw - 10, fy + 12, sag=44, n=10)
    draw_diya(c, fx + fw / 2, fy + fh + 42, t, sc=0.85)
    c.restore()

    c.save()
    cam_transform(c, lt, dur, depth=1.0, zoom=zoom, focus=focus, drift=10.0)

    def _draw_arrival_pair(cc):
        for nm, cx, cy, sc, flp, sd in (
            ("maa_k", 1190, 910, 1.48, True, 2),
            ("nikhil", 680, 955, 1.28, False, 5),
        ):
            cc.save()
            cc.translate(cx, cy)
            cc.scale(sc, sc)
            character(
                cc, nm, t, pose="sad", expr="sad",
                blink=_blink_at(t, (47.8, 50.1)), flip=flp, seed=sd,
                rim=hexc("e6a96c", 0.80), rim_side=-1, ground_shadow=True,
            )
            cc.restore()

    _draw_char_blended(c, _draw_arrival_pair, "3c2218", 0.34)
    # Vintage suitcase by their feet
    rrect(c, 480, 795, 130, 88, 8)
    fs(c, hexc("4a2e1f"), 2.8)
    c.restore()

    dust(c, t, hexc("dcd7ce", 0.50)[:3])
    vignette(c, 0.50)
    _folklore_tag(c, t, 46.5, 50.8, 360, 165, "केसरगंज", "दादी का पुराना घर")


def render_shot_10_old_house_tulsi_end(c, t, lt, dur):
    """51.2s - 55.82s: 'पुराना घर, बीच में बड़ा सा आँगन, कोने में तुलसी।'"""
    zoom = (1.02, 1.13)
    focus = (1040.0, 590.0)
    c.save()
    cam_transform(c, lt, dur, depth=0.70, zoom=zoom, focus=focus, drift=14.0)
    set_haveli(c, t, mood="haveli_dusk", festive=False, diyas=True)
    # Darken slightly to match low-key folklore dusk mood + wall cracks
    c.set_source_rgba(*hexc("120a10", 0.28))
    c.paint()
    _wall_texture_and_cracks(c, 825, seed=99)
    c.restore()

    c.save()
    cam_transform(c, lt, dur, depth=1.0, zoom=zoom, focus=focus, drift=18.0)
    # Prominent sacred Tulsi pot glowing warmly in the courtyard corner
    sw = math.sin(t * 2.4)
    _draw_tulsi(c, 1380, 910, sway=sw, lit_diya=True, t=t)
    c.restore()

    dust(c, t, hexc("dcd7ce", 0.60)[:3])
    vignette(c, 0.52)
    _folklore_tag(c, t, 51.6, 55.4, 380, 155, "पुराना घर", "बड़ा सा आँगन, कोने में तुलसी")


SHOTS = [
    (0.00, 4.40, render_shot_1_courtyard_310am),
    (4.40, 8.20, render_shot_2_broom_sweeping_ecu),
    (8.20, 15.20, render_shot_3_family_in_room),
    (15.20, 20.50, render_shot_4_nikhil_red_thread_broom),
    (20.50, 27.50, render_shot_5_who_is_outside_door),
    (27.50, 34.40, render_shot_6_nikhil_intro),
    (34.40, 40.20, render_shot_7_dadi_rule_banner),
    (40.20, 46.00, render_shot_8_broke_the_rule),
    (46.00, 51.20, render_shot_9_kesarganj_arrival),
    (51.20, DUR + 0.05, render_shot_10_old_house_tulsi_end),
]


def render_frame(t):
    """Render one 1920x1080 frame at timestamp t."""
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(surf)

    t0, t1, fn = next((s for s in SHOTS if s[0] <= t < s[1]), SHOTS[-1])
    fn(c, t, t - t0, t1 - t0)

    # Subtle dip-to-black at flashback switch (27.5s) and clean open/close fades
    fade = max(1.0 - ease(t / 0.25), ease((t - (DUR - 0.35)) / 0.35))
    if 27.25 <= t <= 27.75:
        fade = max(fade, 1.0 - abs(t - 27.50) / 0.25)
    if fade > 0.001:
        c.set_source_rgba(0.02, 0.015, 0.02, clamp(fade))
        c.paint()

    surf.flush()
    return surf


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "qc"
    if mode == "qc":
        out_dir = sys.argv[2] if len(sys.argv) > 2 else "."
        os.makedirs(out_dir, exist_ok=True)
        # 6-panel (3x2) QC contact sheet covering all major scenes + Hindi Devanagari overlays
        ts = [2.0, 5.8, 11.5, 17.8, 37.2, 53.5]
        cols, rows = 3, 2
        tw, th = 640, 360
        sheet = Image.new("RGB", (cols * tw, rows * th), (10, 10, 14))
        draw = ImageDraw.Draw(sheet)
        for i, t in enumerate(ts):
            surf = render_frame(t)
            tmp_png = os.path.join(out_dir, f"_qc_{i}.png")
            surf.write_to_png(tmp_png)
            im = Image.open(tmp_png).convert("RGB").resize((tw, th), Image.LANCZOS)
            os.remove(tmp_png)
            x, y = (i % cols) * tw, (i // cols) * th
            sheet.paste(im, (x, y))
            draw.rectangle([x + tw - 200, y + th - 42, x + tw - 10, y + th - 10], fill=(0, 0, 0))
            draw.text((x + tw - 190, y + th - 33), f"t = {t:.2f}s (f{int(t * FPS)})", fill=(237, 221, 213))
        out_path = os.path.join(out_dir, "qc_contact_sheet.jpg")
        sheet.save(out_path, quality=92)
        print("Saved QC sheet:", out_path)
    elif mode == "frames":
        s_fr = int(sys.argv[2])
        e_fr = int(sys.argv[3])
        out_dir = sys.argv[4]
        os.makedirs(out_dir, exist_ok=True)
        for fr in range(s_fr, e_fr + 1):
            t = min(DUR - 0.001, fr / FPS)
            surf = render_frame(t)
            surf.write_to_png(os.path.join(out_dir, f"f_{fr:04d}.png"))
        print(f"Rendered frames {s_fr}..{e_fr} to {out_dir}")
    else:
        raise SystemExit(f"Unknown mode: {mode}")


if __name__ == "__main__":
    main()
