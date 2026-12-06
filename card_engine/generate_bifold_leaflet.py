#!/usr/bin/env python3
"""
GlimmerFall TCG & 6-World Franchise — Ultra-HD Bifold Leaflet Builder (1,000-Unit Bizay Print Run)

Exact Bizay Bifold Specification (matching IMG_7088.png & BROCHURE_BIFOLD_148X210_Real_Size_*_H.psd):
  - Unfolded Trim Size: 210.0 x 148.0 mm (A5 flat -> folds to 105.0 x 148.0 mm A6 portrait)
  - Bleed Sheet Size:   214.0 x 152.0 mm (2.0 mm bleed on all 4 sides)
  - Master HD DPI:      450 DPI (3791 x 2693 px — ultra-crisp vector-sharp print master!)
  - Safety Margin:      6.0 mm inside bleed edge (106 px) and 6.0 mm clear on each side of center fold

Exports to `/home/ewilliamhe/GlimmerFall_Bifold_Leaflet_Print_Kit/`:
  1. Bizay_Front_Side_Outside_HD_450DPI.png       (3791x2693 RGB PNG — upload to Bizay "Front Side")
  2. Bizay_Back_Side_Inside_HD_450DPI.png         (3791x2693 RGB PNG — upload to Bizay "Back side")
  3. Bizay_Front_Side_Outside_HD_CMYK.psd         (3791x2693 450 DPI CMYK Photoshop .psd)
  4. Bizay_Back_Side_Inside_HD_CMYK.psd           (3791x2693 450 DPI CMYK Photoshop .psd)
  5. BROCHURE_BIFOLD_148X210_Front_H_CMYK.psd     (1267x900 150 DPI CMYK .psd matching Bizay template px)
  6. BROCHURE_BIFOLD_148X210_Back_H_CMYK.psd      (1267x900 150 DPI CMYK .psd matching Bizay template px)
  7. Bizay_Front_Side_Outside_PressReady_CMYK.pdf (214x152mm 450 DPI CMYK PDF — single page)
  8. Bizay_Back_Side_Inside_PressReady_CMYK.pdf   (214x152mm 450 DPI CMYK PDF — single page)
  9. GlimmerFall_Bifold_Combined_2Page_CMYK.pdf   (214x152mm 450 DPI CMYK 2-page PDF)
 10. PROOF_ONLY_DoNotPrint_CutFoldSafety.jpg      (Visual QA proof showing cut, fold & safety lines)
"""

import io
import math
import os
import struct
import sys
from pathlib import Path
from typing import List, Tuple

sys.path.insert(0, "/tmp/leaflet_work/pylibs")
import qrcode
from PIL import Image, ImageCms, ImageDraw, ImageEnhance, ImageFilter, ImageFont
import pymupdf

PROJECT_ROOT = Path("/home/ewilliamhe/GlimmerFall2")
FONT_DIR = PROJECT_ROOT / "card_engine" / "fonts"
ICC_DIR = PROJECT_ROOT / "card_engine" / "icc"
PUB_DIR = PROJECT_ROOT / "frontend" / "public"
WORK_ASSETS = Path("/tmp/leaflet_work/assets")
OUT_DIR = Path("/home/ewilliamhe/GlimmerFall_Bifold_Leaflet_Print_Kit")
HYPER_SET_DIR = OUT_DIR / "Hyper_Cards_8_Set"

# Geometry at 450 DPI (214.0mm x 152.0mm)
DPI = 450
MM = DPI / 25.4
W_MM, H_MM = 214.0, 152.0
BLEED_MM = 2.0
SAFE_MM = 6.5  # 4.5mm inside trim = 6.5mm from bleed edge

W = int(round(W_MM * MM))  # 3791 px
H = int(round(H_MM * MM))  # 2693 px
FOLD_X = W // 2            # 1895 px (107.0 mm)

# Brand Palette
BG_VOID = (8, 10, 18)
BG_DEEP = (13, 17, 30)
BG_CARD = (18, 24, 42, 232)
BG_CARD_DARK = (12, 15, 27, 238)
GOLD = (242, 169, 0)
GOLD_BRIGHT = (255, 224, 102)
GOLD_SOFT = (253, 232, 170)
CYAN = (0, 191, 255)
CYAN_SOFT = (145, 228, 255)
SOLARI = (242, 169, 0)
UMBRI = (168, 75, 255)
TERRA = (34, 224, 123)
AETHER = (0, 191, 255)
RED_ENT = (255, 92, 92)
WHITE = (248, 250, 252)
SLATE = (182, 194, 214)
MUTED = (138, 152, 176)


def fnt(filename: str, size_px: float, weight: int = None) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(FONT_DIR / filename), max(10, int(round(size_px))))
    if weight is not None:
        try:
            font.set_variation_by_axes([weight])
        except Exception:
            pass
    return font


def draw_star4(draw: ImageDraw.ImageDraw, cx: float, cy: float, rl: float, rs: float, fill):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4.0
        r = rl if i % 2 == 0 else rs
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    draw.polygon(pts, fill=fill)


def make_qr(url: str, box_px: int, fg=(10, 12, 20), bg=(255, 255, 255)) -> Image.Image:
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    im = qr.make_image(fill_color=fg, back_color=bg).convert("RGBA")
    return im.resize((box_px, box_px), Image.Resampling.NEAREST)


def paste_with_shadow(base: Image.Image, fg: Image.Image, x: int, y: int, glow_rgb=(0, 0, 0), blur_px=24, alpha=185):
    pad = blur_px * 2
    sh = Image.new("RGBA", (fg.width + pad * 2, fg.height + pad * 2), (0, 0, 0, 0))
    a_mask = fg.split()[3].point(lambda p: int(p * (alpha / 255.0)))
    solid = Image.new("RGBA", fg.size, (*glow_rgb, 255))
    sh.paste(solid, (pad, pad), a_mask)
    sh = sh.filter(ImageFilter.GaussianBlur(radius=blur_px))
    base.alpha_composite(sh, (x - pad, y - pad + int(blur_px * 0.28)))
    base.alpha_composite(fg, (x, y))


def wrap_lines(text: str, font: ImageFont.FreeTypeFont, max_w: float) -> List[str]:
    words = text.split()
    lines: List[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        b = font.getbbox(cand)
        if (b[2] - b[0]) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_wrapped(draw: ImageDraw.ImageDraw, text: str, x: float, y: float, max_w: float, font, fill, line_h: float) -> float:
    cy = y
    for ln in wrap_lines(text, font, max_w):
        draw.text((x, cy), ln, font=font, fill=fill)
        cy += line_h
    return cy


def draw_centered(draw: ImageDraw.ImageDraw, text: str, cx: float, y: float, font, fill):
    b = font.getbbox(text)
    tw = b[2] - b[0]
    draw.text((cx - tw / 2.0 - b[0], y), text, font=font, fill=fill)


def make_cosmic_backdrop(w: int, h: int, hero_art_path: Path = None, hero_box: Tuple[int, int, int, int] = None) -> Image.Image:
    base = Image.new("RGBA", (w, h), (*BG_VOID, 255))
    # Subtle vertical midnight gradient
    grad = Image.new("RGBA", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(10 + 8 * math.sin(t * math.pi))
        g = int(13 + 10 * math.sin(t * math.pi))
        b = int(24 + 18 * math.sin(t * math.pi))
        grad.putpixel((0, y), (r, g, b, 255))
    base.alpha_composite(grad.resize((w, h), Image.Resampling.BILINEAR))

    if hero_art_path and hero_art_path.exists() and hero_box:
        hx0, hy0, hx1, hy1 = hero_box
        hw, hh = hx1 - hx0, hy1 - hy0
        art = Image.open(hero_art_path).convert("RGB")
        # Cover crop
        scale = max(hw / art.width, hh / art.height)
        nw, nh = int(art.width * scale), int(art.height * scale)
        art = art.resize((nw, nh), Image.Resampling.LANCZOS)
        art = art.crop(((nw - hw) // 2, (nh - hh) // 2, (nw - hw) // 2 + hw, (nh - hh) // 2 + hh))
        art = ImageEnhance.Brightness(art).enhance(0.42).convert("RGBA")
        # Radial/edge fade mask so it blends seamlessly into dark obsidian
        mask = Image.new("L", (hw, hh), 0)
        md = ImageDraw.Draw(mask)
        md.rectangle((0, 0, hw, hh), fill=185)
        mask = mask.filter(ImageFilter.GaussianBlur(radius=int(8 * MM)))
        # Extra fade on top & bottom
        for y in range(hh):
            fy = min(1.0, y / (18 * MM), (hh - y) / (28 * MM))
            if fy < 1.0:
                row = Image.new("L", (hw, 1), int(185 * max(0.0, fy)))
                mask.paste(row, (0, y))
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        layer.paste(art, (hx0, hy0), mask)
        base.alpha_composite(layer)

    # Ambient golden & cyan nebula glows + crisp starlight motes
    neb = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    nd = ImageDraw.Draw(neb)
    nd.ellipse((int(w * 0.56), int(-h * 0.12), int(w * 0.98), int(h * 0.45)), fill=(242, 169, 0, 34))
    nd.ellipse((int(w * 0.04), int(h * 0.05), int(w * 0.44), int(h * 0.50)), fill=(0, 191, 255, 26))
    nd.ellipse((int(w * 0.58), int(h * 0.52), int(w * 0.96), int(h * 0.95)), fill=(155, 48, 255, 28))
    neb = neb.filter(ImageFilter.GaussianBlur(radius=int(14 * MM)))
    base.alpha_composite(neb)

    sd = ImageDraw.Draw(base)
    for i in range(65):
        sx = int(((i * 197 + 43) % 997) / 997.0 * w)
        sy = int(((i * 311 + 71) % 991) / 991.0 * h)
        col = (255, 232, 150, 120) if i % 2 == 0 else (130, 225, 255, 110)
        r = 2 if i % 4 != 0 else 4
        sd.ellipse((sx - r, sy - r, sx + r, sy + r), fill=col)

    return base


def round_crop_image(im: Image.Image, target_w: int, target_h: int, radius: int, border_rgb=GOLD, border_w: int = 4) -> Image.Image:
    im = im.convert("RGB")
    scale = max(target_w / im.width, target_h / im.height)
    nw, nh = int(im.width * scale), int(im.height * scale)
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    im = im.crop(((nw - target_w) // 2, (nh - target_h) // 2, (nw - target_w) // 2 + target_w, (nh - target_h) // 2 + target_h)).convert("RGBA")

    mask = Image.new("L", (target_w, target_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, target_w - 1, target_h - 1), radius=radius, fill=255)
    out = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    if border_w > 0:
        ImageDraw.Draw(out).rounded_rectangle((1, 1, target_w - 2, target_h - 2), radius=radius, outline=(*border_rgb, 235), width=border_w)
    return out


# ==============================================================================
# SIDE 1: OUTSIDE SPREAD (LEFT = BACK COVER, RIGHT = FRONT COVER)
# ==============================================================================
def build_outside_spread() -> Image.Image:
    canvas = make_cosmic_backdrop(W, H, WORK_ASSETS / "awk_011_art.webp", (FOLD_X, 0, W, int(H * 0.68)))
    d = ImageDraw.Draw(canvas)

    safe = int(round(SAFE_MM * MM))  # ~115 px

    # --------------------------------------------------------------------------
    # LEFT PANEL (x: safe .. FOLD_X - safe): BACK COVER — MANGA & 6 WORLDS
    # --------------------------------------------------------------------------
    lx0 = safe
    lx1 = FOLD_X - safe
    lw = lx1 - lx0

    # Outer decorative panel frame (well inside safety margin)
    d.rounded_rectangle((lx0, safe, lx1, H - safe), radius=int(3.2 * MM), fill=(11, 15, 26, 218), outline=(56, 189, 248, 110), width=4)

    px = lx0 + int(4.2 * MM)
    pw = lw - int(8.4 * MM)
    cy = safe + int(3.8 * MM)

    # 1. OFFICIAL MANGA SPOTLIGHT CARD
    manga_h = int(51.2 * MM)
    d.rounded_rectangle((px, cy, px + pw, cy + manga_h), radius=int(2.6 * MM), fill=(18, 23, 40, 245), outline=(*GOLD, 215), width=4)

    # Place real Manga Chapter 1 Pages (manga_p1.jpg & manga_p2.jpg) on left of Manga box!
    mp1 = round_crop_image(Image.open(WORK_ASSETS / "manga_p1.jpg"), int(21.5 * MM), int(32.5 * MM), int(1.4 * MM), CYAN, 3)
    mp2 = round_crop_image(Image.open(WORK_ASSETS / "manga_p2.jpg"), int(22.5 * MM), int(34.0 * MM), int(1.4 * MM), GOLD_BRIGHT, 4)
    mp1_rot = mp1.rotate(6, expand=True, resample=Image.Resampling.BICUBIC)
    mp2_rot = mp2.rotate(-4, expand=True, resample=Image.Resampling.BICUBIC)
    paste_with_shadow(canvas, mp1_rot, px + int(1.8 * MM), cy + int(8.2 * MM), (0, 191, 255), blur_px=14, alpha=150)
    paste_with_shadow(canvas, mp2_rot, px + int(12.2 * MM), cy + int(7.2 * MM), (242, 169, 0), blur_px=16, alpha=180)
    d = ImageDraw.Draw(canvas)

    mx = px + int(38.4 * MM)
    mw = (px + pw) - mx - int(2.8 * MM)

    draw_star4(d, mx + int(1.2 * MM), cy + int(4.1 * MM), int(1.3 * MM), int(0.4 * MM), (*GOLD_BRIGHT, 255))
    d.text((mx + int(3.2 * MM), cy + int(2.6 * MM)), "READ THE OFFICIAL MANGA SERIES", font=fnt("Outfit-Variable.ttf", 1.85 * MM, 800), fill=GOLD_BRIGHT)
    d.text((mx, cy + int(6.2 * MM)), "GLIMMERFALL MANGA", font=fnt("Cinzel-Variable.ttf", 3.12 * MM, 850), fill=WHITE)
    d.text((mx, cy + int(10.8 * MM)), "CHAPTERS 1–23  •  FREE DIGITAL READER", font=fnt("Rajdhani-Bold.ttf", 2.25 * MM), fill=CYAN_SOFT)

    qr_manga_sz = int(18.4 * MM)
    qr_m = make_qr("https://www.manga.glimmerfall.online/reader", qr_manga_sz)
    qr_mx = px + pw - qr_manga_sz - int(3.0 * MM)
    qr_my = cy + int(16.4 * MM)
    d.rounded_rectangle((qr_mx - 8, qr_my - 8, qr_mx + qr_manga_sz + 8, qr_my + qr_manga_sz + 8), radius=12, fill=(255, 255, 255, 255))
    canvas.alpha_composite(qr_m, (qr_mx, qr_my))
    d = ImageDraw.Draw(canvas)
    draw_centered(d, "SCAN CH. 1", qr_mx + qr_manga_sz / 2, qr_my + qr_manga_sz + int(1.2 * MM), fnt("Outfit-Variable.ttf", 1.52 * MM, 800), GOLD_BRIGHT)

    desc_w = qr_mx - mx - int(2.6 * MM)
    end_my = draw_wrapped(
        d,
        "Follow Emberwing Courier, Solari Vanguard & Gaia across 23 epic chapters!",
        mx,
        cy + int(15.6 * MM),
        desc_w,
        fnt("Outfit-Variable.ttf", 1.85 * MM, 500),
        SLATE,
        int(2.45 * MM),
    )
    draw_wrapped(
        d,
        "BONUS: Read Ch. 1 to unlock the Solari Card Sleeve in the TCG!",
        mx,
        end_my + int(1.3 * MM),
        desc_w,
        fnt("Outfit-Variable.ttf", 1.82 * MM, 750),
        GOLD_SOFT,
        int(2.40 * MM),
    )
    d.text((mx, cy + manga_h - int(4.8 * MM)), "www.manga.glimmerfall.online", font=fnt("Outfit-Variable.ttf", 2.08 * MM, 800), fill=CYAN)

    # 2. SIX CONNECTED WORLDS (GLIMMER PASS)
    cy += manga_h + int(2.6 * MM)
    d.text((px, cy), "ONE FREE GLIMMER PASS  •  SIX CONNECTED WORLDS", font=fnt("Cinzel-Variable.ttf", 2.65 * MM, 800), fill=WHITE)
    d.text((px, cy + int(3.7 * MM)), "Sign in once — earn cross-world pets, sleeves, Glimmer & global rankings:", font=fnt("Outfit-Variable.ttf", 1.85 * MM, 500), fill=MUTED)

    cy += int(7.5 * MM)
    worlds = [
        ("GLIMMERFALL TCG", "www.glimmerfalltcg.com", "322 Cards, Ranked Elo Arena & Deck Hub", SOLARI),
        ("OFFICIAL MANGA", "www.manga.glimmerfall.online", "Read Ch. 1–23 Free -> Solari Card Sleeve", CYAN),
        ("2D MMORPG", "www.glimmerfall.online", "Co-op Raids, Sieges & Emberwing Pet", GOLD_BRIGHT),
        ("IDLE RPG", "www.idle.glimmerfall.online", "Train 7 Skills (1–99) & Convergences", TERRA),
        ("CRYPTS ROGUELIKE", "www.crypts.glimmerfall.online", "Clear Floor 3 -> +500 Glimmer Bonus", UMBRI),
        ("CHRONICLES JRPG", "www.jrpg.glimmerfall.online", "Turn-Based Story Party Campaign", AETHER),
    ]
    col_gap = int(2.4 * MM)
    row_gap = int(2.2 * MM)
    cw = (pw - col_gap) // 2
    ch = int(15.2 * MM)
    for idx, (wtitle, wurl, wdesc, wcol) in enumerate(worlds):
        wx = px + (idx % 2) * (cw + col_gap)
        wy = cy + (idx // 2) * (ch + row_gap)
        d.rounded_rectangle((wx, wy, wx + cw, wy + ch), radius=int(1.8 * MM), fill=BG_CARD_DARK, outline=(*wcol, 165), width=3)
        d.rounded_rectangle((wx, wy, wx + int(1.1 * MM), wy + ch), radius=int(0.6 * MM), fill=(*wcol, 255))
        d.text((wx + int(2.4 * MM), wy + int(1.5 * MM)), wtitle, font=fnt("Rajdhani-Bold.ttf", 2.35 * MM), fill=wcol)
        d.text((wx + int(2.4 * MM), wy + int(5.2 * MM)), wurl, font=fnt("Outfit-Variable.ttf", 1.65 * MM, 750), fill=WHITE)
        d.text((wx + int(2.4 * MM), wy + int(9.2 * MM)), wdesc, font=fnt("Outfit-Variable.ttf", 1.55 * MM, 500), fill=SLATE)

    # 3. BOTTOM CTA BAR WITH INTERACTIVE TUTORIAL QR CODE
    bot_h = int(20.5 * MM)
    by0 = H - safe - int(3.6 * MM) - bot_h
    d.rounded_rectangle((px, by0, px + pw, by0 + bot_h), radius=int(2.4 * MM), fill=(26, 20, 10, 248), outline=(*GOLD_BRIGHT, 235), width=4)

    qr_tcg_sz = int(15.2 * MM)
    qr_t = make_qr("https://www.glimmerfalltcg.com/learn", qr_tcg_sz)
    qtx = px + int(2.8 * MM)
    qty = by0 + (bot_h - qr_tcg_sz) // 2
    d.rounded_rectangle((qtx - 6, qty - 6, qtx + qr_tcg_sz + 6, qty + qr_tcg_sz + 6), radius=10, fill=(255, 255, 255, 255))
    canvas.alpha_composite(qr_t, (qtx, qty))
    d = ImageDraw.Draw(canvas)

    tx = qtx + qr_tcg_sz + int(3.4 * MM)
    d.text((tx, by0 + int(2.4 * MM)), "PLAY THE 2-MINUTE INTERACTIVE TUTORIAL", font=fnt("Rajdhani-Bold.ttf", 2.75 * MM), fill=GOLD_BRIGHT)
    d.text((tx, by0 + int(6.8 * MM)), "Practice free in browser, open packs & redeem QR box codes:", font=fnt("Outfit-Variable.ttf", 1.80 * MM, 500), fill=WHITE)
    d.text((tx, by0 + int(11.3 * MM)), "www.glimmerfalltcg.com/learn   •   /play   •   /redeem", font=fnt("Outfit-Variable.ttf", 2.00 * MM, 800), fill=CYAN_SOFT)

    # --------------------------------------------------------------------------
    # RIGHT PANEL (x: FOLD_X + safe .. W - safe): FRONT COVER — HERO + 4 HYPER RARES
    # --------------------------------------------------------------------------
    rx0 = FOLD_X + safe
    rx1 = W - safe
    rw = rx1 - rx0
    rcx = rx0 + rw / 2.0

    # Double 24K Gold Royal Frame
    d.rounded_rectangle((rx0, safe, rx1, H - safe), radius=int(3.2 * MM), fill=None, outline=(*GOLD, 230), width=5)
    d.rounded_rectangle((rx0 + int(1.2 * MM), safe + int(1.2 * MM), rx1 - int(1.2 * MM), H - safe - int(1.2 * MM)), radius=int(2.6 * MM), fill=None, outline=(*GOLD_BRIGHT, 115), width=2)

    # Crown-Star Crest + Title Lockup
    crest = Image.open(PUB_DIR / "glimmerfall-logo.png").convert("RGBA")
    crest_sz = int(17.5 * MM)
    crest_r = crest.resize((crest_sz, crest_sz), Image.Resampling.LANCZOS)
    paste_with_shadow(canvas, crest_r, int(rcx - crest_sz / 2), safe + int(2.6 * MM), (242, 169, 0), blur_px=20, alpha=190)
    d = ImageDraw.Draw(canvas)

    ty = safe + int(20.2 * MM)
    draw_centered(d, "FIRST EDITION  •  THE AWAKENING  •  322 CARDS", rcx, ty, fnt("Outfit-Variable.ttf", 1.85 * MM, 800), GOLD_BRIGHT)

    # Two-tone giant GLIMMERFALL wordmark
    ty += int(3.2 * MM)
    f_hero = fnt("Cinzel-Variable.ttf", 7.8 * MM, 900)
    w_g = f_hero.getbbox("GLIMMER")[2] - f_hero.getbbox("GLIMMER")[0]
    w_f = f_hero.getbbox("FALL")[2] - f_hero.getbbox("FALL")[0]
    gx = rcx - (w_g + w_f) / 2.0
    d.text((gx + 5, ty + 6), "GLIMMERFALL", font=f_hero, fill=(0, 0, 0, 220))
    d.text((gx, ty), "GLIMMER", font=f_hero, fill=WHITE)
    d.text((gx + w_g, ty), "FALL", font=f_hero, fill=GOLD)

    ty += int(9.2 * MM)
    draw_centered(d, "TACTICAL TRADING CARD GAME OF LIGHT & VOID", rcx, ty, fnt("Rajdhani-Bold.ttf", 2.65 * MM), CYAN_SOFT)

    # CENTERPIECE SHOWCASE BOX: 1 HYPER RARE CHASE CARD FROM EACH FACTION!
    ty += int(4.6 * MM)
    box_x0 = rx0 + int(3.6 * MM)
    box_x1 = rx1 - int(3.6 * MM)
    box_h = int(68.5 * MM)
    d.rounded_rectangle((box_x0, ty, box_x1, ty + box_h), radius=int(2.8 * MM), fill=(13, 16, 29, 226), outline=(*GOLD_BRIGHT, 215), width=4)

    # Header ribbon inside showcase box
    rib_w = int(78 * MM)
    rib_h = int(6.2 * MM)
    rib_x0 = int(rcx - rib_w / 2)
    rib_y0 = ty + int(2.2 * MM)
    d.rounded_rectangle((rib_x0, rib_y0, rib_x0 + rib_w, rib_y0 + rib_h), radius=int(1.6 * MM), fill=(36, 24, 8, 248), outline=(*GOLD_BRIGHT, 245), width=3)
    draw_star4(d, rib_x0 + int(3.0 * MM), rib_y0 + rib_h / 2, int(1.4 * MM), int(0.45 * MM), (*GOLD_BRIGHT, 255))
    draw_star4(d, rib_x0 + rib_w - int(3.0 * MM), rib_y0 + rib_h / 2, int(1.4 * MM), int(0.45 * MM), (*GOLD_BRIGHT, 255))
    draw_centered(d, "HYPER RARE CHASE CARDS IN THIS SET (1:72 PACKS)", rcx, rib_y0 + int(1.2 * MM), fnt("Outfit-Variable.ttf", 1.85 * MM, 850), GOLD_BRIGHT)

    # Render the 4 Faction Hyper Rare Chase Cards in a crisp, dynamic royal arc!
    hyper_4 = [
        ("AWK_H01_Citadel_Seraph_HYPER_400DPI.png", "SOLARI", SOLARI, -8, int(2.2 * MM)),
        ("AWK_H03_The_Nightfall_King_HYPER_400DPI.png", "UMBRI", UMBRI, -2.6, 0),
        ("AWK_H05_Gaia__The_World_Soul_HYPER_400DPI.png", "TERRA", TERRA, 2.6, 0),
        ("AWK_H07_Singularity_Engine_HYPER_400DPI.png", "AETHER", AETHER, 8, int(2.2 * MM)),
    ]
    card_w = int(24.5 * MM)
    card_h = int(round(card_w * (88.0 / 63.0)))  # ~34.2 mm -> Wait: we have 52mm vertical room, let's make them EVEN BIGGER (28.5mm x 39.8mm)!
    card_w = int(27.0 * MM)
    card_h = int(round(card_w * (88.0 / 63.0)))  # 37.7 mm -> ~668 px tall! Super legible!
    step_x = int(19.6 * MM)
    fan_start_x = int(rcx - (3 * step_x + card_w) / 2)
    fan_base_y = ty + int(10.8 * MM)

    for idx, (fname, flab, fcol, ang, y_off) in enumerate(hyper_4):
        c_im = Image.open(HYPER_SET_DIR / fname).convert("RGBA")
        c_im = c_im.resize((card_w, card_h), Image.Resampling.LANCZOS)
        c_rot = c_im.rotate(-ang, expand=True, resample=Image.Resampling.BICUBIC)
        cx_pos = fan_start_x + idx * step_x - (c_rot.width - card_w) // 2
        cy_pos = fan_base_y + y_off - (c_rot.height - card_h) // 2
        paste_with_shadow(canvas, c_rot, cx_pos, cy_pos, fcol, blur_px=18, alpha=175)

    d = ImageDraw.Draw(canvas)
    draw_centered(
        d,
        "8 Alternate-Art 24K Gold & Prismatic Holofoil Hyper Rares (2 per Faction  •  1.39% Pull Rate)",
        rcx,
        ty + box_h - int(9.2 * MM),
        fnt("Outfit-Variable.ttf", 1.75 * MM, 750),
        GOLD_SOFT,
    )
    draw_centered(
        d,
        "Citadel Seraph  •  The Nightfall King  •  Gaia, The World-Soul  •  Singularity Engine  +  4 More!",
        rcx,
        ty + box_h - int(4.8 * MM),
        fnt("Outfit-Variable.ttf", 1.58 * MM, 600),
        SLATE,
    )

    # 4 OFFICIAL FACTION EMBLEMS STRIP
    fy = ty + box_h + int(3.2 * MM)
    facs = [
        ("SOLARI", "Light · Aggro", "solari_nobg.png", SOLARI),
        ("UMBRI", "Void · Control", "umbri_nobg.png", UMBRI),
        ("TERRA", "Growth · Guard", "terra_nobg.png", TERRA),
        ("AETHER", "Spells · Tempo", "aether_nobg.png", AETHER),
    ]
    fw_item = (box_x1 - box_x0 - 3 * int(2.0 * MM)) // 4
    fh_item = int(14.5 * MM)
    for i, (fn, ftag, flogo, fcol) in enumerate(facs):
        fx_i = box_x0 + i * (fw_item + int(2.0 * MM))
        d.rounded_rectangle((fx_i, fy, fx_i + fw_item, fy + fh_item), radius=int(1.8 * MM), fill=BG_CARD_DARK, outline=(*fcol, 195), width=3)
        em = Image.open(PUB_DIR / flogo).convert("RGBA")
        em_sz = int(9.2 * MM)
        em = em.resize((em_sz, em_sz), Image.Resampling.LANCZOS)
        canvas.alpha_composite(em, (fx_i + int(1.2 * MM), fy + (fh_item - em_sz) // 2))
        d = ImageDraw.Draw(canvas)
        d.text((fx_i + int(10.8 * MM), fy + int(2.5 * MM)), fn, font=fnt("Rajdhani-Bold.ttf", 2.25 * MM), fill=fcol)
        d.text((fx_i + int(10.8 * MM), fy + int(7.2 * MM)), ftag, font=fnt("Outfit-Variable.ttf", 1.32 * MM, 600), fill=SLATE)

    # BOTTOM FRONT COVER BANNER
    b_bar_h = int(12.2 * MM)
    b_bar_y = H - safe - int(3.2 * MM) - b_bar_h
    d.rounded_rectangle((box_x0, b_bar_y, box_x1, b_bar_y + b_bar_h), radius=int(2.2 * MM), fill=(*GOLD, 255))
    draw_centered(d, "LEARN IN 3 MIN  •  2 PLAYERS  •  15–25 MIN  •  AGES 14+", rcx, b_bar_y + int(1.6 * MM), fnt("Outfit-Variable.ttf", 1.78 * MM, 850), BG_VOID)
    draw_centered(d, "PLAY FREE & COLLECT AT  WWW.GLIMMERFALLTCG.COM", rcx, b_bar_y + int(5.9 * MM), fnt("Rajdhani-Bold.ttf", 2.85 * MM), BG_VOID)

    return canvas.convert("RGB")


# ==============================================================================
# SIDE 2: INSIDE SPREAD (LEFT = HOW TO PLAY, RIGHT = KEYWORDS, FACTIONS & HYPER LIST)
# ==============================================================================
def build_inside_spread() -> Image.Image:
    canvas = make_cosmic_backdrop(W, H, WORK_ASSETS / "awk_001_art.webp", (0, 0, FOLD_X, int(H * 0.45)))
    d = ImageDraw.Draw(canvas)
    safe = int(round(SAFE_MM * MM))

    # --------------------------------------------------------------------------
    # INSIDE LEFT (x: safe .. FOLD_X - safe): OFFICIAL HOW-TO-PLAY GUIDE
    # --------------------------------------------------------------------------
    lx0 = safe
    lx1 = FOLD_X - safe
    lw = lx1 - lx0
    d.rounded_rectangle((lx0, safe, lx1, H - safe), radius=int(3.2 * MM), fill=(11, 15, 26, 228), outline=(*GOLD, 165), width=4)

    px = lx0 + int(4.2 * MM)
    pw = lw - int(8.4 * MM)
    cy = safe + int(3.6 * MM)

    d.text((px, cy), "OFFICIAL 3-MINUTE QUICKSTART GUIDE", font=fnt("Outfit-Variable.ttf", 1.85 * MM, 800), fill=GOLD_BRIGHT)
    cy += int(3.2 * MM)
    d.text((px, cy), "HOW TO PLAY GLIMMERFALL", font=fnt("Cinzel-Variable.ttf", 4.15 * MM, 850), fill=WHITE)

    # 3 Core Stat Callout Pills (30 HP Nexus, 1 Node/Turn, Instant Action)
    cy += int(6.6 * MM)
    pillars = [
        ("30 NEXUS HP", "5-Card Start  •  40-Card Deck", TERRA),
        ("1 NODE / TURN", "Any Card -> +1 Max Energy", CYAN),
        ("INSTANT ACTION", "No Summoning Sickness!", GOLD_BRIGHT),
    ]
    pgap = int(2.0 * MM)
    pw_item = (pw - 2 * pgap) // 3
    ph_item = int(13.2 * MM)
    for i, (pbig, psub, pcol) in enumerate(pillars):
        bx = px + i * (pw_item + pgap)
        d.rounded_rectangle((bx, cy, bx + pw_item, cy + ph_item), radius=int(1.8 * MM), fill=BG_CARD_DARK, outline=(*pcol, 200), width=3)
        draw_centered(d, pbig, bx + pw_item / 2, cy + int(1.9 * MM), fnt("Rajdhani-Bold.ttf", 2.65 * MM), pcol)
        draw_centered(d, psub, bx + pw_item / 2, cy + int(7.6 * MM), fnt("Outfit-Variable.ttf", 1.48 * MM, 650), WHITE)

    # STEP 1: GLIMMER NODES & RESONANCE ROW
    cy += ph_item + int(3.0 * MM)
    s1_h = int(31.5 * MM)
    d.rounded_rectangle((px, cy, px + pw, cy + s1_h), radius=int(2.2 * MM), fill=BG_CARD, outline=(*CYAN, 190), width=3)
    d.text((px + int(3.2 * MM), cy + int(2.2 * MM)), "1. GLIMMER NODES & RESONANCE (ZERO MANA SCREW!)", font=fnt("Rajdhani-Bold.ttf", 2.55 * MM), fill=CYAN)
    draw_wrapped(
        d,
        "GlimmerFall has no dead 'land' cards. Every card in your hand has TWO uses: spend Energy to play it for its effect, OR place any 1 card per turn face-down into your Resonance Row as a Glimmer Node to gain +1 permanent Max Energy (up to 12) AND +1 usable Energy immediately!",
        px + int(3.2 * MM),
        cy + int(7.2 * MM),
        pw - int(6.4 * MM),
        fnt("Outfit-Variable.ttf", 1.82 * MM, 500),
        WHITE,
        int(2.65 * MM),
    )
    d.text(
        (px + int(3.2 * MM), cy + s1_h - int(4.8 * MM)),
        "PRO TIP: Turn 1–2, charge a costly 5–7 Energy card as a Node so your 1–2 Cost Entities deploy right away!",
        font=fnt("Outfit-Variable.ttf", 1.62 * MM, 750),
        fill=GOLD_SOFT,
    )

    # STEP 2: ANATOMY OF A TURN (3 PHASES)
    cy += s1_h + int(2.8 * MM)
    s2_h = int(38.0 * MM)
    d.rounded_rectangle((px, cy, px + pw, cy + s2_h), radius=int(2.2 * MM), fill=BG_CARD, outline=(*GOLD, 190), width=3)
    d.text((px + int(3.2 * MM), cy + int(2.2 * MM)), "2. ANATOMY OF A TURN (FREE-ORDER MAIN PHASE!)", font=fnt("Rajdhani-Bold.ttf", 2.55 * MM), fill=GOLD_BRIGHT)

    phases = [
        ("START:", "Refill your Energy to current Max Energy & ready all exhausted Entities.", TERRA),
        ("MAIN (ANY ORDER):", "Draw 1 card (1/turn), charge 1 Glimmer Node (1/turn), deploy Entities/Relics, cast Rites/Flashes, and strike enemy units or the Enemy Nexus immediately!", GOLD_BRIGHT),
        ("END & FLASH HOLD:", "End your turn. Any unspent Energy stays open to cast FLASH spells during your opponent's turn!", CYAN_SOFT),
    ]
    py_cur = cy + int(7.4 * MM)
    for plab, ptxt, pcol in phases:
        f_b = fnt("Outfit-Variable.ttf", 1.78 * MM, 800)
        d.text((px + int(3.2 * MM), py_cur), plab, font=f_b, fill=pcol)
        lw_lab = f_b.getbbox(plab)[2] - f_b.getbbox(plab)[0]
        py_cur = draw_wrapped(
            d,
            ptxt,
            px + int(3.2 * MM) + lw_lab + int(1.6 * MM),
            py_cur,
            pw - int(6.4 * MM) - lw_lab - int(1.6 * MM),
            fnt("Outfit-Variable.ttf", 1.75 * MM, 500),
            WHITE,
            int(2.50 * MM),
        ) + int(1.5 * MM)

    # STEP 3: THE FOUR CARD TYPES (2x2 GRID)
    cy += s2_h + int(2.8 * MM)
    d.text((px, cy), "3. THE FOUR CARD TYPES & VICTORY", font=fnt("Rajdhani-Bold.ttf", 2.50 * MM), fill=WHITE)
    cy += int(4.4 * MM)
    ctypes = [
        ("ENTITY", "Your Turn · Board Unit", "Power & Health. Enters ready to attack! Clashing Entities deal mutual Power damage.", RED_ENT),
        ("RITE (SPELL)", "Your Turn · One-Shot", "High-impact sorceries: board wipes, multi-draw, token armies & Void revival.", CYAN),
        ("FLASH (SPELL)", "ANY Turn! · Instant", "Cast on your turn OR mid-combat on your rival's turn using open Energy!", GOLD_BRIGHT),
        ("RELIC", "Your Turn · Artifact", "Standalone passive engines or gear attachments granting permanent stats & keywords.", TERRA),
    ]
    ct_w = (pw - int(2.2 * MM)) // 2
    ct_h = int(15.2 * MM)
    for idx, (ctn, ctsub, ctdesc, ctcol) in enumerate(ctypes):
        cx_i = px + (idx % 2) * (ct_w + int(2.2 * MM))
        cy_i = cy + (idx // 2) * (ct_h + int(2.0 * MM))
        d.rounded_rectangle((cx_i, cy_i, cx_i + ct_w, cy_i + ct_h), radius=int(1.8 * MM), fill=BG_CARD_DARK, outline=(*ctcol, 185), width=3)
        d.text((cx_i + int(2.4 * MM), cy_i + int(1.4 * MM)), ctn, font=fnt("Rajdhani-Bold.ttf", 2.20 * MM), fill=ctcol)
        sb = fnt("Outfit-Variable.ttf", 1.38 * MM, 700)
        sw = sb.getbbox(ctsub)[2] - sb.getbbox(ctsub)[0]
        d.text((cx_i + ct_w - sw - int(2.2 * MM), cy_i + int(1.9 * MM)), ctsub, font=sb, fill=MUTED)
        draw_wrapped(d, ctdesc, cx_i + int(2.4 * MM), cy_i + int(5.4 * MM), ct_w - int(4.8 * MM), fnt("Outfit-Variable.ttf", 1.50 * MM, 500), SLATE, int(2.15 * MM))

    # --------------------------------------------------------------------------
    # INSIDE RIGHT (x: FOLD_X + safe .. W - safe): KEYWORDS, 4 FACTIONS & 8 HYPER RARES
    # --------------------------------------------------------------------------
    rx0 = FOLD_X + safe
    rx1 = W - safe
    rw = rx1 - rx0
    d.rounded_rectangle((rx0, safe, rx1, H - safe), radius=int(3.2 * MM), fill=(11, 15, 26, 228), outline=(*CYAN, 145), width=4)

    qx = rx0 + int(4.2 * MM)
    qw = rw - int(8.4 * MM)
    ry = safe + int(3.6 * MM)

    # 1. COMBAT KEYWORDS (2x3 CRISP BADGE GRID)
    d.text((qx, ry), "COMBAT KEYWORDS & TACTICAL MASTERY", font=fnt("Outfit-Variable.ttf", 1.85 * MM, 800), fill=CYAN)
    ry += int(3.2 * MM)
    d.text((qx, ry), "MASTER THE BATTLEFIELD", font=fnt("Cinzel-Variable.ttf", 4.05 * MM, 850), fill=WHITE)

    ry += int(6.4 * MM)
    keywords = [
        ("GUARD", "Rivals must attack a Guard unit before hitting your Nexus or allies.", CYAN),
        ("EVASIVE", "Flies past enemy Guards to strike the Nexus or backline directly.", AETHER),
        ("STEALTH", "Cannot be attacked or targeted until it strikes first.", UMBRI),
        ("LETHAL", "Any combat damage (>0) dealt to an Entity destroys it outright.", TERRA),
        ("OVERWHELM", "Excess attack damage beyond a blocker's HP hits the Enemy Nexus.", GOLD_BRIGHT),
        ("ECHO & SCRY", "Copy spells, stack your top deck & fuel Void graveyard synergies.", (232, 121, 249)),
    ]
    kw_w = (qw - int(2.2 * MM)) // 2
    kw_h = int(11.1 * MM)
    for idx, (kname, kdesc, kcol) in enumerate(keywords):
        kx = qx + (idx % 2) * (kw_w + int(2.2 * MM))
        ky = ry + (idx // 2) * (kw_h + int(1.45 * MM))
        d.rounded_rectangle((kx, ky, kx + kw_w, ky + kw_h), radius=int(1.6 * MM), fill=BG_CARD_DARK, outline=(*kcol, 175), width=2)
        d.text((kx + int(2.2 * MM), ky + int(1.0 * MM)), kname, font=fnt("Rajdhani-Bold.ttf", 2.05 * MM), fill=kcol)
        draw_wrapped(d, kdesc, kx + int(2.2 * MM), ky + int(4.4 * MM), kw_w - int(4.2 * MM), fnt("Outfit-Variable.ttf", 1.42 * MM, 500), WHITE, int(1.95 * MM))

    # 2. THE FOUR FACTIONS & OFFICIAL 40-CARD STARTER DECKS
    ry += 3 * (kw_h + int(1.45 * MM)) + int(1.5 * MM)
    d.text((qx, ry), "4. CHOOSE YOUR FACTION & 40-CARD STARTER DECK", font=fnt("Rajdhani-Bold.ttf", 2.45 * MM), fill=GOLD_BRIGHT)
    ry += int(3.9 * MM)

    fac_rows = [
        ("SOLARI", "Starter: Solar Singularity", "Radiant Light vanguard — Nexus healing, Guard bastions & Relic armor.", "solari_nobg.png", SOLARI),
        ("UMBRI", "Starter: The Graveglass Veil", "Void & Shadow control — Stealth, Lethal, discard & reviving the fallen.", "umbri_nobg.png", UMBRI),
        ("TERRA", "Starter: Gaia's Loop", "Primal titans — ramp extra Glimmer Nodes & trample with Overwhelm.", "terra_nobg.png", TERRA),
        ("AETHER", "Starter: Fractured Continuum", "Chrono spellweavers — Flash instants, Scry manipulation & spell burn.", "aether_nobg.png", AETHER),
    ]
    fr_h = int(10.5 * MM)
    for fn, fstart, fdesc, flogo, fcol in fac_rows:
        d.rounded_rectangle((qx, ry, qx + qw, ry + fr_h), radius=int(1.6 * MM), fill=BG_CARD, outline=(*fcol, 185), width=2)
        em = Image.open(PUB_DIR / flogo).convert("RGBA").resize((int(8.2 * MM), int(8.2 * MM)), Image.Resampling.LANCZOS)
        canvas.alpha_composite(em, (qx + int(1.4 * MM), ry + (fr_h - int(8.2 * MM)) // 2))
        d = ImageDraw.Draw(canvas)
        d.text((qx + int(11.0 * MM), ry + int(1.0 * MM)), fn, font=fnt("Rajdhani-Bold.ttf", 2.20 * MM), fill=fcol)
        fs_f = fnt("Outfit-Variable.ttf", 1.50 * MM, 750)
        fsw = fs_f.getbbox(fstart)[2] - fs_f.getbbox(fstart)[0]
        d.text((qx + qw - fsw - int(2.6 * MM), ry + int(1.5 * MM)), fstart, font=fs_f, fill=GOLD_SOFT)
        d.text((qx + int(11.0 * MM), ry + int(5.2 * MM)), fdesc, font=fnt("Outfit-Variable.ttf", 1.46 * MM, 500), fill=WHITE)
        ry += fr_h + int(1.3 * MM)

    # 3. COLLECTOR CHASE CHECKLIST: ALL 8 HYPER RARE CARDS + PACK REDEMPTION
    ry += int(1.2 * MM)
    ch_h = (H - safe - int(3.4 * MM)) - ry
    d.rounded_rectangle((qx, ry, qx + qw, ry + ch_h), radius=int(2.2 * MM), fill=(24, 18, 34, 245), outline=(*GOLD_BRIGHT, 235), width=4)

    # Crop real Booster Pack front wrapper on the right side of the collector box!
    pack_raw = Image.open(WORK_ASSETS / "IMG Booster Pack 72x125 - Reality Fracture Preview.webp").convert("RGBA")
    pw_r, ph_r = pack_raw.size
    pack_front = pack_raw.crop((int(pw_r * 0.311), int(ph_r * 0.136), int(pw_r * 0.585), int(ph_r * 0.753)))
    pk_h = ch_h - int(5.4 * MM)
    pk_w = int(round(pk_h * (pack_front.width / pack_front.height)))
    pack_front = round_crop_image(pack_front, pk_w, pk_h, int(1.2 * MM), GOLD_BRIGHT, 3)
    paste_with_shadow(canvas, pack_front, qx + qw - pk_w - int(2.8 * MM), ry + int(2.7 * MM), (0, 191, 255), blur_px=14, alpha=170)
    d = ImageDraw.Draw(canvas)

    cw_txt = qw - pk_w - int(7.5 * MM)
    draw_star4(d, qx + int(3.8 * MM), ry + int(4.2 * MM), int(1.4 * MM), int(0.45 * MM), (*GOLD_BRIGHT, 255))
    d.text((qx + int(6.0 * MM), ry + int(2.2 * MM)), "8 HYPER RARE CHASE CARDS  •  1 IN 72 PACKS", font=fnt("Rajdhani-Bold.ttf", 2.45 * MM), fill=GOLD_BRIGHT)
    d.text((qx + int(3.2 * MM), ry + int(6.9 * MM)), "Look for Gold-Prismatic Alt-Art Hyper Rares (over 12x rarer than Epics):", font=fnt("Outfit-Variable.ttf", 1.52 * MM, 600), fill=WHITE)

    hyper_list = [
        ("AWK-H01 Citadel Seraph", "AWK-H02 Solar Flare", SOLARI),
        ("AWK-H03 The Nightfall King", "AWK-H04 Void Leviathan", UMBRI),
        ("AWK-H05 Gaia, World-Soul", "AWK-H06 Primeval Hydra", TERRA),
        ("AWK-H07 Singularity Engine", "AWK-H08 Reality Fracture", AETHER),
    ]
    hy = ry + int(10.6 * MM)
    for left_h, right_h, hcol in hyper_list:
        d.text((qx + int(3.2 * MM), hy), left_h, font=fnt("Outfit-Variable.ttf", 1.48 * MM, 750), fill=hcol)
        d.text((qx + int(3.2 * MM) + cw_txt // 2, hy), right_h, font=fnt("Outfit-Variable.ttf", 1.48 * MM, 750), fill=hcol)
        hy += int(2.65 * MM)

    d.text(
        (qx + int(3.2 * MM), ry + ch_h - int(4.4 * MM)),
        "Every physical pack includes a QR code redeemable at www.glimmerfalltcg.com/redeem!",
        font=fnt("Outfit-Variable.ttf", 1.44 * MM, 750),
        fill=CYAN_SOFT,
    )

    return canvas.convert("RGB")


# ==============================================================================
# PHOTOSHOP .PSD WRITER (CMYK 8-BIT + RESOLUTION INFO + ICC PROFILE)
# ==============================================================================
def save_cmyk_psd(cmyk_img: Image.Image, out_path: Path, dpi: float, icc_bytes: bytes = None):
    """Writes a valid, uncompressed 4-channel 8-bit CMYK Adobe Photoshop (.psd) file."""
    assert cmyk_img.mode == "CMYK", "Expected CMYK image"
    w, h = cmyk_img.size

    # Image Resources Block: ResolutionInfo (ID 1005) + optional ICC Profile (ID 1039)
    res_blocks = bytearray()

    # 1005 ResolutionInfo (16 bytes): hRes (Fixed 16.16), hResUnit(1=ppi), widthUnit(2=cm), vRes, vResUnit, heightUnit
    dpi_fixed = int(round(dpi * 65536))
    res_data = struct.pack(">ihhihh", dpi_fixed, 1, 2, dpi_fixed, 1, 2)
    res_blocks += struct.pack(">4sHBBi", b"8BIM", 1005, 0, 0, len(res_data)) + res_data

    if icc_bytes:
        pad_icc = icc_bytes + (b"\x00" if len(icc_bytes) % 2 == 1 else b"")
        res_blocks += struct.pack(">4sHBBi", b"8BIM", 1039, 0, 0, len(icc_bytes)) + pad_icc

    header = struct.pack(
        ">4sH6xHIIHH",
        b"8BPS",
        1,       # Version 1 PSD
        4,       # 4 channels (C, M, Y, K)
        h,
        w,
        8,       # 8 bits per channel
        4,       # Color mode 4 = CMYK
    )
    color_mode_section = struct.pack(">I", 0)
    image_resources_section = struct.pack(">I", len(res_blocks)) + bytes(res_blocks)
    layer_mask_section = struct.pack(">I", 0)

    # Note: In Photoshop CMYK PSD raw channel data, 0 = 100% ink and 255 = 0% ink (inverted relative to PIL CMYK)!
    c_ch, m_ch, y_ch, k_ch = cmyk_img.split()
    inv_channels = [ch.point(lambda p: 255 - p).tobytes() for ch in (c_ch, m_ch, y_ch, k_ch)]
    image_data_section = struct.pack(">H", 0) + b"".join(inv_channels)  # compression 0 = Raw

    with open(out_path, "wb") as f:
        f.write(header)
        f.write(color_mode_section)
        f.write(image_resources_section)
        f.write(layer_mask_section)
        f.write(image_data_section)


def save_cmyk_pdf(cmyk_images: List[Image.Image], out_path: Path):
    """Writes a 214.0 x 152.0 mm CMYK press-ready PDF with TrimBox (210x148mm) and BleedBox (214x152mm)."""
    pt_per_mm = 72.0 / 25.4
    pw_pt = round(W_MM * pt_per_mm, 3)
    ph_pt = round(H_MM * pt_per_mm, 3)
    bleed_pt = round(BLEED_MM * pt_per_mm, 3)

    doc = pymupdf.open()
    for cmyk_im in cmyk_images:
        page = doc.new_page(width=pw_pt, height=ph_pt)
        trim_rect = pymupdf.Rect(bleed_pt, bleed_pt, pw_pt - bleed_pt, ph_pt - bleed_pt)
        page.set_bleedbox(page.mediabox)
        page.set_trimbox(trim_rect)
        buf = io.BytesIO()
        cmyk_im.save(buf, format="JPEG", quality=96, subsampling=0)
        page.insert_image(page.mediabox, stream=buf.getvalue())
    doc.save(str(out_path), deflate=True)
    doc.close()


def make_qa_proof(outside_rgb: Image.Image, inside_rgb: Image.Image, out_path: Path):
    """Generates a visual QA proof showing Bizay Cut Line (210x148mm), Safety Line, and Center Fold."""
    scale = 0.48
    pw, ph = int(W * scale), int(H * scale)
    bleed_px = int(round(BLEED_MM * MM * scale))
    safe_px = int(round(SAFE_MM * MM * scale))
    fold_px = pw // 2

    proof = Image.new("RGB", (pw, ph * 2 + 60), (24, 26, 34))
    pd = ImageDraw.Draw(proof)

    for idx, (src, label) in enumerate([(outside_rgb, "FRONT SIDE (OUTSIDE SPREAD: LEFT = BACK COVER  |  RIGHT = FRONT COVER)"), (inside_rgb, "BACK SIDE (INSIDE SPREAD: LEFT = HOW TO PLAY  |  RIGHT = KEYWORDS, FACTIONS & HYPER CHASE)")]):
        y0 = idx * (ph + 30) + 28
        pd.text((16, y0 - 22), label, fill=(255, 224, 102))
        thumb = src.resize((pw, ph), Image.Resampling.LANCZOS)
        td = ImageDraw.Draw(thumb)
        # Black/White Cut Line (2mm in)
        td.rectangle((bleed_px, bleed_px, pw - bleed_px, ph - bleed_px), outline=(255, 255, 255), width=2)
        # Magenta Safety Line (6.5mm in)
        td.rectangle((safe_px, safe_px, pw - safe_px, ph - safe_px), outline=(255, 40, 220), width=2)
        # Yellow Center Fold Line + Safe Gutter
        for yy in range(bleed_px, ph - bleed_px, 18):
            td.line([(fold_px, yy), (fold_px, min(ph - bleed_px, yy + 10))], fill=(255, 220, 0), width=3)
        td.line([(fold_px - safe_px, bleed_px), (fold_px - safe_px, ph - bleed_px)], fill=(255, 40, 220), width=1)
        td.line([(fold_px + safe_px, bleed_px), (fold_px + safe_px, ph - bleed_px)], fill=(255, 40, 220), width=1)
        proof.paste(thumb, (0, y0))

    proof.save(out_path, quality=92)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Clean out old A4-mismatched files from previous run if present
    for old_f in [
        "GlimmerFall_Bifold_148x210_PressReady.pdf",
        "GlimmerFall_Bifold_Outside_300DPI.png",
        "GlimmerFall_Bifold_Inside_300DPI.png",
        "Template_Match_Front_H_1267x900.png",
        "Template_Match_Back_H_1267x900.png",
    ]:
        p = OUT_DIR / old_f
        if p.exists():
            p.unlink()

    print("1. Rendering Outside Spread at 450 DPI (3791 x 2693 px)...")
    outside_rgb = build_outside_spread()
    print("2. Rendering Inside Spread at 450 DPI (3791 x 2693 px)...")
    inside_rgb = build_inside_spread()

    # Save 450 DPI HD RGB PNGs (clean — zero guide lines!)
    p_out_png = OUT_DIR / "Bizay_Front_Side_Outside_HD_450DPI.png"
    p_in_png = OUT_DIR / "Bizay_Back_Side_Inside_HD_450DPI.png"
    outside_rgb.save(p_out_png, dpi=(DPI, DPI))
    inside_rgb.save(p_in_png, dpi=(DPI, DPI))

    # ICC CMYK Conversion
    srgb_p = ImageCms.getOpenProfile(str(ICC_DIR / "srgb.icc"))
    cmyk_p = ImageCms.getOpenProfile(str(ICC_DIR / "default_cmyk.icc"))
    xform = ImageCms.buildTransformFromOpenProfiles(srgb_p, cmyk_p, "RGB", "CMYK", renderingIntent=ImageCms.Intent.PERCEPTUAL)
    icc_bytes = (ICC_DIR / "default_cmyk.icc").read_bytes()

    print("3. Converting to ICC-profiled CMYK & writing .psd + .pdf files...")
    outside_cmyk = ImageCms.applyTransform(outside_rgb, xform)
    inside_cmyk = ImageCms.applyTransform(inside_rgb, xform)

    # Full 450 DPI HD CMYK .psd files
    psd_out_hd = OUT_DIR / "Bizay_Front_Side_Outside_HD_CMYK.psd"
    psd_in_hd = OUT_DIR / "Bizay_Back_Side_Inside_HD_CMYK.psd"
    save_cmyk_psd(outside_cmyk, psd_out_hd, DPI, icc_bytes)
    save_cmyk_psd(inside_cmyk, psd_in_hd, DPI, icc_bytes)

    # Exact Bizay 1267x900 150 DPI CMYK .psd files
    out_1267 = ImageCms.applyTransform(outside_rgb.resize((1267, 900), Image.Resampling.LANCZOS), xform)
    in_1267 = ImageCms.applyTransform(inside_rgb.resize((1267, 900), Image.Resampling.LANCZOS), xform)
    psd_out_tpl = OUT_DIR / "BROCHURE_BIFOLD_148X210_Front_H_CMYK.psd"
    psd_in_tpl = OUT_DIR / "BROCHURE_BIFOLD_148X210_Back_H_CMYK.psd"
    save_cmyk_psd(out_1267, psd_out_tpl, 150.0, icc_bytes)
    save_cmyk_psd(in_1267, psd_in_tpl, 150.0, icc_bytes)

    # Verify PSD files open cleanly via Pillow!
    for test_psd in (psd_out_hd, psd_in_hd, psd_out_tpl, psd_in_tpl):
        im_chk = Image.open(test_psd)
        print(f"   ✓ Verified PSD: {test_psd.name} -> {im_chk.mode} {im_chk.size}")

    # Save CMYK Press-Ready PDFs (Front, Back, and Combined 2-Page)
    save_cmyk_pdf([outside_cmyk], OUT_DIR / "Bizay_Front_Side_Outside_PressReady_CMYK.pdf")
    save_cmyk_pdf([inside_cmyk], OUT_DIR / "Bizay_Back_Side_Inside_PressReady_CMYK.pdf")
    save_cmyk_pdf([outside_cmyk, inside_cmyk], OUT_DIR / "GlimmerFall_Bifold_Combined_2Page_CMYK.pdf")

    # Save Visual QA Proof with Cut/Fold/Safety overlays into /tmp for inspection!
    make_qa_proof(outside_rgb, inside_rgb, Path("/tmp/leaflet_work/qa_proof.jpg"))
    outside_rgb.resize((1800, 1278), Image.Resampling.LANCZOS).save("/tmp/leaflet_work/preview_outside.jpg", quality=93)
    inside_rgb.resize((1800, 1278), Image.Resampling.LANCZOS).save("/tmp/leaflet_work/preview_inside.jpg", quality=93)
    print("4. Done! All HD Bifold Leaflet files generated.")


if __name__ == "__main__":
    main()
