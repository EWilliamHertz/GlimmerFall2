#!/usr/bin/env python3
"""
GlimmerFall TCG — Bespoke Full-Art 24K Gold & Prismatic "HYPER RARE" Collector Generator
(8 Cards · 2 per Faction · Pull Rate: 1 in 72 Booster Packs / 1.39%)

Completely distinct Collector Showcase architecture from standard cards:
  1. True Full-Bleed Edge-to-Edge Extended Artwork (stretching across the entire 69x94mm canvas)
  2. Intricate Art-Deco 24K Liquid-Gold & Rainbow-Prism Filigree Frame with Stepped Imperial Corners,
     8-Point Corner Sunburst Rosettes, and Sacred Astrolabe Halo Geometry
  3. Bespoke Regal Typography:
       - `CinzelDecorative-Bold.ttf` / `CinzelDecorative-Black.ttf` with real 24K Metallic Gold Gradient fill
       - `CormorantGaramond` SemiBold & Bold-Italic for engraved gilded rules & exclusive Mythic Collector Verse
  4. Exclusive Collector Epithet Subtitle & Mythic Hyper Lore Verse on all 8 cards
  5. 8-Faceted Octagonal Starburst Cost Jewel, Translucent Smoked-Crystal Filigree Rules Plaque,
     Sculpted Gold-Winged Stat Crests, and `HYPER RARE • AWK-H0X / 008 • 1:72 CHASE` Collector Plinth.
"""

import io
import json
import math
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageCms, ImageDraw, ImageEnhance, ImageFilter, ImageFont
import pymupdf
import requests

import generate_cards as gc

ENGINE_DIR = Path(__file__).resolve().parent
FONT_DIR = ENGINE_DIR / "fonts"
ENV_FALLBACK_PATH = Path("/home/ewilliamhe/.env.txt")
PRINT_KIT_DIR = Path("/home/ewilliamhe/GlimmerFall_Bifold_Leaflet_Print_Kit/Hyper_Cards_8_Set")
HYPER_JSON_OUT = ENGINE_DIR / "hyper_cards_8.json"

HYPER_SPECS = [
    {
        "hyper_code": "AWK-H01",
        "slug": "AWK_H01",
        "base_cn": 24,
        "leaflet_featured": True,
        "epithet": "SOVEREIGN SERAPH OF THE SUNSPIRE",
        "hyper_lore": "Six wings of molten dawn unfurl above the Citadel—where her aureole blazes, no shadow dares cross.",
    },
    {
        "hyper_code": "AWK-H02",
        "slug": "AWK_H02",
        "base_cn": 9,
        "leaflet_featured": False,
        "epithet": "CATACLYSM OF FIRST LIGHT",
        "hyper_lore": "A thousand years of stored solar prayer unleashed in one horizon-shattering heartbeat.",
    },
    {
        "hyper_code": "AWK-H03",
        "slug": "AWK_H03",
        "base_cn": 30,
        "leaflet_featured": True,
        "epithet": "MONARCH OF THE ETERNAL ECLIPSE",
        "hyper_lore": "Crowned in graveglass and crowned again in silence—even death kneels when he calls a name.",
    },
    {
        "hyper_code": "AWK-H04",
        "slug": "AWK_H04",
        "base_cn": 212,
        "leaflet_featured": False,
        "epithet": "TITAN OF THE ABYSSAL THRONE",
        "hyper_lore": "Beneath the fractured plates it waits; one tribute is demanded for every breath the living take.",
    },
    {
        "hyper_code": "AWK-H05",
        "slug": "AWK_H05",
        "base_cn": 55,
        "leaflet_featured": True,
        "epithet": "PRIMORDIAL HEART OF AETHELGARD",
        "hyper_lore": "Every mountain ridge is her shoulder; every leyline river is the emerald pulse beneath her bark.",
    },
    {
        "hyper_code": "AWK-H06",
        "slug": "AWK_H06",
        "base_cn": 266,
        "leaflet_featured": False,
        "epithet": "APEX WYRM OF LIVING EMERALD",
        "hyper_lore": "Rend its canopy-plated scales with steel or spell, and the ancient wild answers with twice the fangs.",
    },
    {
        "hyper_code": "AWK-H07",
        "slug": "AWK_H07",
        "base_cn": 99,
        "leaflet_featured": True,
        "epithet": "ASTRAL CORE OF THE CONCLAVE",
        "hyper_lore": "A captive star suspended in chronal brass—turning pure incantation into reality-rending thunder.",
    },
    {
        "hyper_code": "AWK-H08",
        "slug": "AWK_H08",
        "base_cn": 84,
        "leaflet_featured": False,
        "epithet": "SHATTERER OF THE CONTINUUM",
        "hyper_lore": "When the mirror-sky cracks, whole legions are rewound into echoes of a war not yet fought.",
    },
]


def hfont(filename: str, size_px: float, weight: Optional[int] = None) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT_DIR / filename), max(8, int(round(size_px))))
    if weight is not None:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def _load_env_tokens() -> List[str]:
    env: Dict[str, str] = {}
    if ENV_FALLBACK_PATH.exists():
        for raw_line in ENV_FALLBACK_PATH.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    tokens = []
    for k in ("TCG_BLOB_READ_WRITE_TOKEN", "BLOB_READ_WRITE_TOKEN"):
        val = (os.environ.get(k) or env.get(k) or "").strip()
        if val and val not in tokens:
            tokens.append(val)
    return tokens


def upload_webp_to_blob(pathname: str, data: bytes, tokens: List[str]) -> str:
    last_err = None
    for tok in tokens:
        try:
            resp = requests.put(
                f"https://blob.vercel-storage.com/{pathname}",
                headers={
                    "Authorization": f"Bearer {tok}",
                    "x-api-version": "7",
                    "content-type": "image/webp",
                    "x-add-random-suffix": "0",
                    "x-allow-overwrite": "1",
                },
                data=data,
                timeout=45,
            )
            if resp.status_code in (200, 201):
                url = resp.json()["url"]
                if "wqnuijtdmorxprhl.public.blob.vercel-storage.com" in url:
                    return url
                last_err = url
        except Exception as e:
            last_err = str(e)
    if isinstance(last_err, str) and last_err.startswith("http"):
        return last_err
    raise RuntimeError(f"Blob upload failed for {pathname}: {last_err}")


def draw_star_n(draw: ImageDraw.ImageDraw, cx: float, cy: float, points: int, r_outer: float, r_inner: float, fill, outline=None, width: int = 1):
    pts = []
    for i in range(points * 2):
        ang = -math.pi / 2.0 + i * math.pi / points
        r = r_outer if i % 2 == 0 else r_inner
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    draw.polygon(pts, fill=fill, outline=outline, width=width)


def reg_polygon(cx: float, cy: float, r: float, sides: int, rot_deg: float = 0.0) -> List[Tuple[float, float]]:
    rot = math.radians(rot_deg)
    return [(cx + math.cos(rot + 2 * math.pi * i / sides) * r, cy + math.sin(rot + 2 * math.pi * i / sides) * r) for i in range(sides)]


def draw_gold_gradient_text(
    canvas: Image.Image,
    x: float,
    y: float,
    text: str,
    font: ImageFont.FreeTypeFont,
    top_rgb=(255, 253, 225),
    mid_rgb=(252, 204, 72),
    bot_rgb=(188, 122, 14),
    stroke_px: int = 4,
):
    """Renders text with a genuine 3-stop 24K liquid-gold vertical metallic gradient + deep obsidian drop stroke."""
    b = font.getbbox(text)
    pad = stroke_px * 3 + 8
    tw = max(4, int(math.ceil(b[2] - b[0])) + pad * 2)
    th = max(4, int(math.ceil(b[3] - b[1])) + pad * 2)
    ox = pad - b[0]
    oy = pad - b[1]

    # Drop shadow + dark crisp stroke
    sh_layer = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh_layer)
    sd.text((ox + stroke_px * 0.6, oy + stroke_px * 0.8), text, font=font, fill=(0, 0, 0, 225), stroke_width=stroke_px, stroke_fill=(0, 0, 0, 225))
    sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=max(1, stroke_px // 2)))
    sd2 = ImageDraw.Draw(sh_layer)
    sd2.text((ox, oy), text, font=font, fill=(14, 10, 20, 255), stroke_width=max(2, int(stroke_px * 0.85)), stroke_fill=(12, 8, 18, 250))

    # Glyph alpha mask
    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).text((ox, oy), text, font=font, fill=255)

    # Metallic 3-stop vertical gradient
    grad = Image.new("RGBA", (1, th))
    y_top = max(0, pad)
    y_bot = max(y_top + 1, th - pad)
    for py in range(th):
        t = max(0.0, min(1.0, (py - y_top) / max(1, y_bot - y_top)))
        if t < 0.48:
            u = t / 0.48
            col = gc.lerp_color(top_rgb, mid_rgb, u)
        else:
            u = (t - 0.48) / 0.52
            col = gc.lerp_color(mid_rgb, bot_rgb, u)
        grad.putpixel((0, py), (*col, 255))
    grad = grad.resize((tw, th), Image.Resampling.BILINEAR)

    glyph_gold = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    glyph_gold.paste(grad, (0, 0), mask)
    sh_layer.alpha_composite(glyph_gold)
    canvas.alpha_composite(sh_layer, (int(round(x - ox)), int(round(y - oy))))


def make_prismatic_holofoil(w: int, h: int, faction_rgb: Tuple[int, int, int], seed: int) -> Image.Image:
    """Rainbow-gold diagonal holofoil beams + sacred astrolabe rings + 4-point diamond starlight."""
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Diagonal iridescent holofoil beams
    cols = [
        (255, 224, 98, 52),
        (255, 118, 232, 42),
        (88, 228, 255, 44),
        (*faction_rgb, 56),
        (255, 250, 215, 58),
    ]
    step = max(28, w // 8)
    for idx, x0 in enumerate(range(-h, w + h, step)):
        col = cols[(idx + seed) % len(cols)]
        bw = max(10, step // 3)
        d.polygon([(x0, 0), (x0 + bw, 0), (x0 + bw - int(h * 0.65), h), (x0 - int(h * 0.65), h)], fill=col)
    ov = ov.filter(ImageFilter.GaussianBlur(radius=max(8, w // 38)))

    # Sacred celestial astrolabe halo behind focal artwork
    geo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(geo)
    acx, acy = w // 2, int(h * 0.36)
    for r_frac, alpha in [(0.34, 62), (0.27, 80), (0.19, 48)]:
        rr = int(w * r_frac)
        gd.ellipse((acx - rr, acy - rr, acx + rr, acy + rr), outline=(255, 234, 155, alpha), width=max(2, w // 380))
    # 8-point thin compass rays on astrolabe
    r_in, r_out = int(w * 0.25), int(w * 0.36)
    for k in range(16):
        ang = k * math.pi / 8.0
        r2 = r_out if k % 2 == 0 else int(w * 0.31)
        gd.line(
            [(acx + math.cos(ang) * r_in, acy + math.sin(ang) * r_in), (acx + math.cos(ang) * r2, acy + math.sin(ang) * r2)],
            fill=(255, 238, 175, 58),
            width=max(1, w // 480),
        )

    # Crisp 4-point diamond stars
    for i in range(30):
        px = int(((i * 193 + seed * 83) % 920) / 1000.0 * (w * 0.84) + w * 0.08)
        py = int(((i * 269 + seed * 47) % 880) / 1000.0 * (h * 0.62) + h * 0.07)
        rl = max(7, int(w * (0.011 + (i % 4) * 0.0045)))
        rs = max(2, rl // 4)
        scol = (255, 250, 215, 215) if i % 3 != 0 else (180, 240, 255, 205)
        draw_star_n(gd, px, py, 4, rl, rs, scol)

    ov.alpha_composite(geo)
    return ov


def stepped_art_deco_poly(x0: float, y0: float, x1: float, y1: float, s: float) -> List[Tuple[float, float]]:
    """Creates an ornate stepped Imperial Art-Deco border polygon (16 vertices)."""
    return [
        (x0 + s * 2.0, y0),
        (x1 - s * 2.0, y0),
        (x1 - s * 2.0, y0 + s),
        (x1 - s, y0 + s),
        (x1 - s, y0 + s * 2.0),
        (x1, y0 + s * 2.0),
        (x1, y1 - s * 2.0),
        (x1 - s, y1 - s * 2.0),
        (x1 - s, y1 - s),
        (x1 - s * 2.0, y1 - s),
        (x1 - s * 2.0, y1),
        (x0 + s * 2.0, y1),
        (x0 + s * 2.0, y1 - s),
        (x0 + s, y1 - s),
        (x0 + s, y1 - s * 2.0),
        (x0, y1 - s * 2.0),
        (x0, y0 + s * 2.0),
        (x0 + s, y0 + s * 2.0),
        (x0 + s, y0 + s),
        (x0 + s * 2.0, y0 + s),
    ]


def wrap_serif(text: str, font: ImageFont.FreeTypeFont, max_w: float) -> List[str]:
    words = text.split()
    out: List[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        b = font.getbbox(cand)
        if (b[2] - b[0]) <= max_w or not cur:
            cur = cand
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    return out


def render_hyper_card_rgba(base_card: Dict, spec: Dict, hyper_index: int, render_dpi: int = 550) -> Image.Image:
    mm = render_dpi / 25.4
    pt = render_dpi / 72.0
    W = int(round(gc.CANVAS_W_MM * mm))
    H = int(round(gc.CANVAS_H_MM * mm))

    faction = base_card.get("faction") or "Solari"
    theme = gc.FACTION_THEMES.get(faction, gc.FACTION_THEMES["Solari"])
    card_type = base_card.get("card_type") or "Entity"
    is_entity = card_type == "Entity"
    hyper_code = spec["hyper_code"]
    epithet = spec["epithet"]
    hyper_lore = spec["hyper_lore"]

    # ==========================================================================
    # 1. FULL-BLEED EDGE-TO-EDGE EXTENDED CELESTIAL ARTWORK
    # ==========================================================================
    base_cn = int(spec["base_cn"])
    custom_hd_art = ENGINE_DIR / "assets" / "awk_h03_nightfall_king_hd.jpg"
    if base_cn == 30 and custom_hd_art.exists():
        # Native high-resolution custom illustration for The Nightfall King (no zoom degradation!)
        king_im = Image.open(custom_hd_art).convert("RGB")
        full_art = gc.smart_crop_to_aspect(king_im, W, H)
    elif base_cn == 55:
        # Gaia, The World-Soul: extend dark storm-sky upward by 23% so her entire face & hair sit cleanly below the top scroll!
        raw_art = gc.fetch_raw_art(base_card).convert("RGB").transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        rw, rh = raw_art.size
        sky_ext_h = int(round(rh * 0.23))
        sky_strip = raw_art.crop((0, 0, rw, max(4, int(rh * 0.14)))).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        sky_strip = sky_strip.resize((rw, sky_ext_h), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(radius=max(6, rw // 90)))
        sky_strip = ImageEnhance.Brightness(sky_strip).enhance(0.82)
        tall_gaia = Image.new("RGB", (rw, rh + sky_ext_h))
        tall_gaia.paste(sky_strip, (0, 0))
        tall_gaia.paste(raw_art, (0, sky_ext_h))
        # Blend the horizon seam smoothly
        seam_band = tall_gaia.crop((0, sky_ext_h - 24, rw, sky_ext_h + 24)).filter(ImageFilter.GaussianBlur(radius=10))
        tall_gaia.paste(seam_band, (0, sky_ext_h - 24))
        target_ratio = W / float(H)
        crop_w = min(rw, int(round((rh + sky_ext_h) * target_ratio)))
        crop_h = min(rh + sky_ext_h, int(round(crop_w / target_ratio)))
        gx0 = (rw - crop_w) // 2
        full_art = tall_gaia.crop((gx0, 0, gx0 + crop_w, crop_h)).resize((W, H), Image.Resampling.LANCZOS)
    else:
        raw_art = gc.fetch_raw_art(base_card).convert("RGB")
        alt_src = raw_art.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        rw, rh = alt_src.size
        zw, zh = int(rw * 0.88), int(rh * 0.88)
        alt_crop = alt_src.crop(((rw - zw) // 2, max(0, int((rh - zh) * 0.25)), (rw - zw) // 2 + zw, max(0, int((rh - zh) * 0.25)) + zh))
        full_art = gc.smart_crop_to_aspect(alt_crop, W, H)

    full_art = ImageEnhance.Color(full_art).enhance(1.30 if base_cn != 30 else 1.18)
    full_art = ImageEnhance.Contrast(full_art).enhance(1.14 if base_cn != 30 else 1.08)
    full_art = ImageEnhance.Brightness(full_art).enhance(1.05).convert("RGBA")

    # Overlay rainbow-gold holofoil rays, sacred astrolabe rings & 4-point diamond sparkles
    full_art.alpha_composite(make_prismatic_holofoil(W, H, theme["primary"], seed=hyper_index * 11 + 5))

    # Rich smoked-obsidian top & lower atmospheric gradient so full-art glows through translucent plaques
    vign = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vign)
    top_h = int(17.0 * mm)
    for y in range(top_h):
        a = int(145 * (1.0 - y / max(1, top_h)) ** 1.5)
        vd.line([(0, y), (W, y)], fill=(10, 8, 18, a))
    bot_start = int(52.0 * mm)
    for y in range(bot_start, H):
        t = (y - bot_start) / max(1, H - bot_start)
        a = int(218 * (t ** 1.15))
        vd.line([(0, y), (W, y)], fill=(9, 7, 16, min(228, a)))
    full_art.alpha_composite(vign)
    canvas = full_art

    # ==========================================================================
    # 2. INTRICATE 24K LIQUID-GOLD & RAINBOW-PRISM ART-DECO FILIGREE BORDER
    # ==========================================================================
    # Outer bleed gilded rim + stepped Art-Deco frame inside trim (3mm bleed -> trim is 3..66 x 3..91)
    fx0, fy0 = 4.8 * mm, 4.8 * mm
    fx1, fy1 = 64.2 * mm, 89.5 * mm
    step_s = 1.55 * mm

    outer_deco = stepped_art_deco_poly(fx0, fy0, fx1, fy1, step_s)
    inner_deco = stepped_art_deco_poly(fx0 + 1.35 * mm, fy0 + 1.35 * mm, fx1 - 1.35 * mm, fy1 - 1.35 * mm, step_s * 0.78)

    # Fill the stepped Art-Deco border band with 24K Liquid Gold + Prismatic Holofoil!
    border_mask = Image.new("L", (W, H), 0)
    bmd = ImageDraw.Draw(border_mask)
    bmd.polygon(outer_deco, fill=255)
    bmd.polygon(inner_deco, fill=0)

    gold_sheet = gc.make_diagonal_metallic(W, H, (132, 82, 8), (250, 198, 52), (255, 250, 210)).convert("RGBA")
    prism_tint = make_prismatic_holofoil(W, H, theme["primary"], seed=hyper_index * 23)
    gold_sheet.alpha_composite(prism_tint)

    # Drop shadow under the sculpted gold frame so it floats in 3D relief over the full-bleed art!
    frame_shad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fsd = ImageDraw.Draw(frame_shad)
    fsd.polygon([(x + 0.35 * mm, y + 0.45 * mm) for x, y in outer_deco], outline=(0, 0, 0, 230), width=int(round(1.6 * mm)))
    frame_shad = frame_shad.filter(ImageFilter.GaussianBlur(radius=int(0.65 * mm)))
    canvas.alpha_composite(frame_shad)

    canvas = Image.composite(gold_sheet, canvas, border_mask)
    draw = ImageDraw.Draw(canvas)

    # Crisp specular diamond-cut bevel lines + delicate inner hairline filigree rail
    draw.polygon(outer_deco, outline=(255, 250, 212, 245), width=max(2, int(round(0.24 * mm))))
    draw.polygon(inner_deco, outline=(40, 24, 6, 235), width=max(2, int(round(0.24 * mm))))

    hair_deco = stepped_art_deco_poly(fx0 + 2.15 * mm, fy0 + 2.15 * mm, fx1 - 2.15 * mm, fy1 - 2.15 * mm, step_s * 0.62)
    draw.polygon(hair_deco, outline=(255, 230, 138, 155), width=max(1, int(round(0.15 * mm))))

    # Side Art-Deco diamond filigree chains along left & right vertical pillars
    for side_x in (fx0 + 0.68 * mm, fx1 - 0.68 * mm):
        for py_mm in range(24, 62, 5):
            py_c = py_mm * mm
            dr = 0.52 * mm
            draw.polygon([(side_x, py_c - dr), (side_x + dr, py_c), (side_x, py_c + dr), (side_x - dr, py_c)], fill=(255, 252, 224, 235), outline=(92, 54, 4, 220))

    # 4 Ornate Corner Sunburst Jewel Rosettes
    for ccx, ccy in [
        (fx0 + 2.1 * mm, fy0 + 2.1 * mm),
        (fx1 - 2.1 * mm, fy0 + 2.1 * mm),
        (fx0 + 2.1 * mm, fy1 - 2.1 * mm),
        (fx1 - 2.1 * mm, fy1 - 2.1 * mm),
    ]:
        draw_star_n(draw, ccx, ccy, 8, 1.55 * mm, 0.68 * mm, (255, 244, 182, 255), (52, 30, 6, 235), max(1, int(0.14 * mm)))
        draw.ellipse((ccx - 0.55 * mm, ccy - 0.55 * mm, ccx + 0.55 * mm, ccy + 0.55 * mm), fill=(*theme["primary"], 255), outline=(255, 255, 255, 230), width=max(1, int(0.12 * mm)))

    # ==========================================================================
    # 3. FLOATING IMPERIAL GOLD SCROLL HEADER + EPITHET RIBBON + OCTAGON COST JEWEL
    # ==========================================================================
    # Pointed Imperial Scroll Nameplate
    nx0, ny0 = 14.2 * mm, 6.5 * mm
    nx1, ny1 = 62.2 * mm, 14.0 * mm
    nym = (ny0 + ny1) / 2.0
    scroll_poly = [
        (nx0 + 2.0 * mm, ny0),
        (nx1 - 2.2 * mm, ny0),
        (nx1, nym),
        (nx1 - 2.2 * mm, ny1),
        (nx0 + 2.0 * mm, ny1),
        (nx0, nym),
    ]

    s_shad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(s_shad).polygon([(x, y + 0.55 * mm) for x, y in scroll_poly], fill=(0, 0, 0, 210))
    s_shad = s_shad.filter(ImageFilter.GaussianBlur(radius=int(0.65 * mm)))
    canvas.alpha_composite(s_shad)

    # Rich royal obsidian-velvet & faction-tinted enamel fill
    s_w, s_h = int(nx1 - nx0 + 4), int(ny1 - ny0 + 4)
    s_grad = gc.make_vertical_gradient(s_w, s_h, gc.lerp_color(theme["deep"], (28, 20, 38), 0.5), (12, 10, 18)).convert("RGBA")
    s_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(s_mask).polygon(scroll_poly, fill=255)
    s_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    s_layer.paste(s_grad, (int(nx0), int(ny0)))
    canvas = Image.composite(s_layer, canvas, s_mask)
    draw = ImageDraw.Draw(canvas)

    # Double 24K Gold border on Imperial Scroll
    draw.polygon(scroll_poly, outline=(252, 208, 82, 250), width=max(3, int(round(0.36 * mm))))
    in_scroll = [
        (nx0 + 2.3 * mm, ny0 + 0.55 * mm),
        (nx1 - 2.5 * mm, ny0 + 0.55 * mm),
        (nx1 - 0.75 * mm, nym),
        (nx1 - 2.5 * mm, ny1 - 0.55 * mm),
        (nx0 + 2.3 * mm, ny1 - 0.55 * mm),
        (nx0 + 0.75 * mm, nym),
    ]
    draw.polygon(in_scroll, outline=(255, 246, 192, 145), width=max(1, int(round(0.14 * mm))))

    # Right Faction Sunburst Medallion
    med_cx, med_cy = int(round(58.0 * mm)), int(round(nym))
    med_r = int(round(2.85 * mm))
    draw_star_n(draw, med_cx, med_cy, 12, med_r + 0.65 * mm, med_r - 0.15 * mm, (252, 206, 74, 245), (28, 18, 6, 220), max(1, int(0.12 * mm)))
    draw.ellipse((med_cx - med_r, med_cy - med_r, med_cx + med_r, med_cy + med_r), fill=(12, 10, 18, 255), outline=(255, 242, 172, 240), width=max(2, int(0.20 * mm)))
    emblem = gc.load_faction_emblem(theme["logo"])
    if emblem is not None:
        em_dim = int(round(med_r * 1.66))
        ew, eh = emblem.size
        sc = min(em_dim / ew, em_dim / eh)
        em_r = emblem.resize((max(1, int(ew * sc)), max(1, int(eh * sc))), Image.Resampling.LANCZOS)
        canvas.alpha_composite(em_r, (med_cx - em_r.width // 2, med_cy - em_r.height // 2))
        draw = ImageDraw.Draw(canvas)

    # BESPOKE `CinzelDecorative-Bold` 24K METALLIC GOLD GRADIENT CARD TITLE!
    card_name = gc.clean_text(base_card.get("name"))
    title_left = 18.8 * mm
    title_right = med_cx - med_r - 1.8 * mm
    avail_tw = title_right - title_left

    chosen_tf = None
    for pt_sz in [11.2, 10.5, 9.8, 9.2, 8.6, 8.0, 7.4, 6.8]:
        cand_f = hfont("CinzelDecorative-Bold.ttf", pt_sz * pt)
        b = cand_f.getbbox(card_name)
        if (b[2] - b[0]) <= avail_tw:
            chosen_tf = cand_f
            break
    if chosen_tf is None:
        chosen_tf = hfont("CinzelDecorative-Bold.ttf", 6.4 * pt)

    tb_box = chosen_tf.getbbox(card_name)
    tx_draw = title_left + (avail_tw - (tb_box[2] - tb_box[0])) / 2.0 - tb_box[0]
    ty_draw = nym - (tb_box[3] - tb_box[1]) / 2.0 - tb_box[1]
    draw_gold_gradient_text(
        canvas,
        tx_draw,
        ty_draw,
        card_name,
        chosen_tf,
        top_rgb=(255, 254, 232),
        mid_rgb=(255, 212, 82),
        bot_rgb=(196, 128, 12),
        stroke_px=max(3, int(round(0.32 * mm))),
    )
    draw = ImageDraw.Draw(canvas)

    # Exclusive Collector Epithet Sub-Banner beneath the Scroll!
    ep_font = hfont("Outfit-Variable.ttf", 4.55 * pt, weight=850)
    ep_txt = epithet
    ep_b = ep_font.getbbox(ep_txt)
    ep_w, ep_h = ep_b[2] - ep_b[0], ep_b[3] - ep_b[1]
    ep_pad_x = 3.2 * mm
    ep_cx = (title_left + title_right) / 2.0
    ep_x0 = ep_cx - ep_w / 2.0 - ep_pad_x
    ep_x1 = ep_cx + ep_w / 2.0 + ep_pad_x
    ep_y0 = ny1 + 0.45 * mm
    ep_y1 = ep_y0 + ep_h + 1.35 * mm
    draw.rounded_rectangle(
        (ep_x0, ep_y0, ep_x1, ep_y1),
        radius=int(round(0.95 * mm)),
        fill=(18, 12, 28, 232),
        outline=(255, 222, 108, 225),
        width=max(2, int(round(0.18 * mm))),
    )
    ep_cy = (ep_y0 + ep_y1) / 2.0
    draw_star_n(draw, ep_x0 + 1.45 * mm, ep_cy, 4, 0.72 * mm, 0.22 * mm, (255, 234, 138, 255))
    draw_star_n(draw, ep_x1 - 1.45 * mm, ep_cy, 4, 0.72 * mm, 0.22 * mm, (255, 234, 138, 255))
    draw.text(
        (ep_cx - ep_w / 2.0 - ep_b[0], ep_cy - ep_h / 2.0 - ep_b[1]),
        ep_txt,
        font=ep_font,
        fill=(255, 238, 168, 255),
    )

    # Top-Left 8-Faceted Octagonal Starburst Cost Jewel (totally distinct from standard cards!)
    ocx, ocy = 11.4 * mm, 10.6 * mm
    or_out = 5.85 * mm
    or_in = 4.65 * mm

    c_glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cgd = ImageDraw.Draw(c_glow)
    cgd.ellipse((ocx - or_out - 1.2 * mm, ocy - or_out - 1.2 * mm, ocx + or_out + 1.2 * mm, ocy + or_out + 1.2 * mm), fill=(0, 0, 0, 215))
    c_glow = c_glow.filter(ImageFilter.GaussianBlur(radius=int(0.8 * mm)))
    canvas.alpha_composite(c_glow)
    draw = ImageDraw.Draw(canvas)

    # 16-point sunburst halo + octagon gold bezel + prismatic faction jewel core
    draw_star_n(draw, ocx, ocy, 16, or_out + 0.55 * mm, or_out - 0.35 * mm, (255, 218, 92, 250), (42, 24, 4, 235), max(1, int(0.15 * mm)))
    oct_outer = reg_polygon(ocx, ocy, or_out - 0.15 * mm, 8, rot_deg=22.5)
    oct_inner = reg_polygon(ocx, ocy, or_in, 8, rot_deg=22.5)
    draw.polygon(oct_outer, fill=(244, 190, 44, 255), outline=(255, 252, 215, 250), width=max(2, int(0.24 * mm)))

    jw_sz = int(round(or_in * 2.2))
    jw_grad = gc.make_vertical_gradient(jw_sz, jw_sz, theme["primary"], theme["deep"]).convert("RGBA")
    jw_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(jw_mask).polygon(oct_inner, fill=255)
    jw_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    jw_layer.paste(jw_grad, (int(ocx - jw_sz // 2), int(ocy - jw_sz // 2)))
    canvas = Image.composite(jw_layer, canvas, jw_mask)
    draw = ImageDraw.Draw(canvas)
    draw.polygon(oct_inner, outline=(255, 246, 195, 225), width=max(2, int(0.20 * mm)))

    cost_str = str(base_card.get("cost") if base_card.get("cost") is not None else 0)
    cost_f = hfont("CinzelDecorative-Black.ttf", 20.5 * pt)
    cb = cost_f.getbbox(cost_str)
    draw_gold_gradient_text(
        canvas,
        ocx - (cb[2] - cb[0]) / 2.0 - cb[0],
        ocy - (cb[3] - cb[1]) / 2.0 - cb[1],
        cost_str,
        cost_f,
        top_rgb=(255, 255, 255),
        mid_rgb=(255, 236, 152),
        bot_rgb=(245, 182, 38),
        stroke_px=max(3, int(round(0.38 * mm))),
    )
    draw = ImageDraw.Draw(canvas)

    # ==========================================================================
    # 4. TRANSLUCENT SMOKED-CRYSTAL & GOLD-FILIGREE FLOATING ORACLE PLAQUE
    # ==========================================================================
    # Type & Hyper Rarity Ribbon Pill floating at y = 57.0..62.0 mm
    bx0, by0 = 7.8 * mm, 57.0 * mm
    bx1, by1 = 61.2 * mm, 62.0 * mm
    bym = (by0 + by1) / 2.0

    # Translucent Rules Chamber below (y = 61.7..82.4 mm) — lets full-bleed art shine softly underneath!
    tx0, ty0 = 7.8 * mm, 61.7 * mm
    tx1, ty1 = 61.2 * mm, 82.4 * mm
    plaque_poly = stepped_art_deco_poly(tx0, ty0, tx1, ty1, 1.15 * mm)

    plaque_glass = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pgd = ImageDraw.Draw(plaque_glass)
    pgd.polygon(plaque_poly, fill=(13, 11, 22, 188))
    # Subtle watermark faction emblem centered inside translucent crystal chamber
    if emblem is not None:
        wm_h = int((ty1 - ty0) * 0.76)
        ew, eh = emblem.size
        wm_w = max(1, int(ew * (wm_h / eh)))
        wm = emblem.resize((wm_w, wm_h), Image.Resampling.LANCZOS)
        r_c, g_c, b_c, a_c = wm.split()
        a_c = a_c.point(lambda p: int(p * 0.11))
        plaque_glass.alpha_composite(
            Image.merge("RGBA", (r_c, g_c, b_c, a_c)),
            (int((tx0 + tx1 - wm_w) / 2), int((ty0 + ty1 - wm_h) / 2)),
        )
    canvas.alpha_composite(plaque_glass)
    draw = ImageDraw.Draw(canvas)

    # Double 24K Gold filigree outline + inner corner flourishes on rules plaque
    draw.polygon(plaque_poly, outline=(250, 204, 72, 235), width=max(2, int(round(0.28 * mm))))
    in_plaque = stepped_art_deco_poly(tx0 + 0.65 * mm, ty0 + 0.65 * mm, tx1 - 0.65 * mm, ty1 - 0.65 * mm, 0.9 * mm)
    draw.polygon(in_plaque, outline=(255, 240, 175, 110), width=max(1, int(round(0.12 * mm))))

    # Gilded Pointed Type & Keyword Banner
    type_poly = [
        (bx0 + 1.8 * mm, by0),
        (bx1 - 1.8 * mm, by0),
        (bx1, bym),
        (bx1 - 1.8 * mm, by1),
        (bx0 + 1.8 * mm, by1),
        (bx0, bym),
    ]
    t_bar = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(t_bar).polygon(type_poly, fill=(22, 16, 34, 242))
    canvas.alpha_composite(t_bar)
    draw = ImageDraw.Draw(canvas)
    draw.polygon(type_poly, outline=(255, 216, 92, 248), width=max(2, int(round(0.28 * mm))))

    # Multi-faceted 8-Point Rainbow-Gold Hyper Star Gem on Type Bar
    gem_cx = bx0 + 3.8 * mm
    draw_star_n(draw, gem_cx, bym, 8, 2.05 * mm, 0.92 * mm, (255, 238, 148, 255), (40, 20, 8, 240), max(1, int(0.14 * mm)))
    draw_star_n(draw, gem_cx, bym, 4, 1.35 * mm, 0.48 * mm, (255, 128, 236, 255))
    draw.ellipse((gem_cx - 0.42 * mm, bym - 0.42 * mm, gem_cx + 0.42 * mm, bym + 0.42 * mm), fill=(255, 255, 255, 255))

    kws = gc.parse_keywords(base_card.get("keywords"))
    type_str = f"{faction.upper()} • {card_type.upper()}" if kws else f"{faction.upper()} • {card_type.upper()} • HYPER"
    tf_bar = hfont("Cinzel-Variable.ttf", (5.8 if kws else 6.2) * pt, weight=820)
    tbb = tf_bar.getbbox(type_str)
    tx_lbl = bx0 + 6.6 * mm
    ty_lbl = bym - (tbb[3] - tbb[1]) / 2.0 - tbb[1]
    draw.text((tx_lbl + int(0.16 * mm), ty_lbl + int(0.18 * mm)), type_str, font=tf_bar, fill=(0, 0, 0, 230))
    draw.text((tx_lbl, ty_lbl), type_str, font=tf_bar, fill=(255, 238, 168, 255))

    # Gilded Keyword Pills on right of Type Bar
    if kws:
        kf = hfont("Outfit-Variable.ttf", 4.9 * pt, weight=820)
        cur_rx = bx1 - 2.1 * mm
        for kw in reversed(kws):
            k_up = kw.upper()
            kb = kf.getbbox(k_up)
            kw_w, kw_h = kb[2] - kb[0], kb[3] - kb[1]
            pw_k = kw_w + 2.4 * mm
            ph_k = kw_h + 1.15 * mm
            kx0_p = cur_rx - pw_k
            ky0_p = bym - ph_k / 2.0
            draw.rounded_rectangle(
                (kx0_p, ky0_p, cur_rx, ky0_p + ph_k),
                radius=int(round(0.8 * mm)),
                fill=(44, 30, 10, 245),
                outline=(255, 224, 108, 235),
                width=max(1, int(round(0.16 * mm))),
            )
            draw.text(
                (kx0_p + (pw_k - kw_w) / 2.0 - kb[0], ky0_p + (ph_k - kw_h) / 2.0 - kb[1]),
                k_up,
                font=kf,
                fill=(255, 244, 188, 255),
            )
            cur_rx = kx0_p - 0.85 * mm

    # ==========================================================================
    # 5. ENGRAVED `CORMORANT GARAMOND` RULES + GILDED MYTHIC HYPER LORE VERSE
    # ==========================================================================
    rules_txt = gc.clean_text(base_card.get("description"))
    lore_txt = f'"{hyper_lore}"'

    pad_x = 3.0 * mm
    stat_reserve_w = 16.8 * mm if is_entity else 0.0
    max_text_w = (tx1 - tx0) - 2 * pad_x
    narrow_w = max_text_w - stat_reserve_w

    # Fit Cormorant Garamond SemiBold rules + Italic mythic verse cleanly
    chosen_layout = None
    for r_pt, l_pt in [(9.0, 7.1), (8.5, 6.7), (8.0, 6.3), (7.5, 5.9), (7.0, 5.5), (6.6, 5.1)]:
        rf = hfont("CormorantGaramond-SemiBold.ttf", r_pt * pt, weight=700)
        lf = hfont("CormorantGaramond-Italic.ttf", l_pt * pt, weight=650)
        r_lh = r_pt * 1.18 * pt
        l_lh = l_pt * 1.16 * pt
        r_lines = wrap_serif(rules_txt, rf, max_text_w)
        # Lore sits in lower half, so wrap to narrow_w if Entity!
        l_lines = wrap_serif(lore_txt, lf, narrow_w if is_entity else max_text_w)
        div_h = 1.70 * mm
        tot_h = len(r_lines) * r_lh + div_h + len(l_lines) * l_lh
        chosen_layout = (rf, lf, r_lh, l_lh, div_h, r_lines, l_lines, tot_h)
        if tot_h <= (ty1 - ty0) - 4.1 * mm:
            break

    rf, lf, r_lh, l_lh, div_h, r_lines, l_lines, tot_h = chosen_layout
    cur_ty = ty0 + max(1.5 * mm, ((ty1 - ty0) - tot_h) * 0.44)
    lx_text = tx0 + pad_x

    for rl in r_lines:
        draw.text((lx_text + int(0.18 * mm), cur_ty + int(0.20 * mm)), rl, font=rf, fill=(0, 0, 0, 235))
        draw.text((lx_text, cur_ty), rl, font=rf, fill=(255, 252, 240, 255))
        cur_ty += r_lh

    # Ornate Gilded Divider Line with Center Star Diamond
    div_y = cur_ty + div_h * 0.48
    div_mid = W / 2.0
    div_half = 9.8 * mm if (is_entity and div_y >= 74.0 * mm) else 15.5 * mm
    div_x0 = div_mid - div_half
    div_x1 = div_mid + div_half
    draw.line([(div_x0, div_y), (div_mid - 1.2 * mm, div_y)], fill=(255, 218, 102, 165), width=max(1, int(0.14 * mm)))
    draw.line([(div_mid + 1.2 * mm, div_y), (div_x1, div_y)], fill=(255, 218, 102, 165), width=max(1, int(0.14 * mm)))
    draw_star_n(draw, div_mid, div_y, 4, 0.75 * mm, 0.24 * mm, (255, 232, 132, 235))
    cur_ty += div_h

    for ll in l_lines:
        draw.text((lx_text + int(0.16 * mm), cur_ty + int(0.18 * mm)), ll, font=lf, fill=(0, 0, 0, 230))
        draw.text((lx_text, cur_ty), ll, font=lf, fill=(255, 224, 128, 255))
        cur_ty += l_lh

    # ==========================================================================
    # 6. SCULPTED 24K GOLD ROYAL WINGED STAT CARTOUCHE (ENTITIES)
    # ==========================================================================
    if is_entity:
        sx0, sy0 = 44.4 * mm, 76.2 * mm
        sx1, sy1 = 61.6 * mm, 84.0 * mm
        sym = (sy0 + sy1) / 2.0
        sxm = (sx0 + sx1) / 2.0
        stat_poly = [
            (sx0 + 1.8 * mm, sy0),
            (sx1 - 1.8 * mm, sy0),
            (sx1, sym),
            (sx1 - 1.8 * mm, sy1),
            (sx0 + 1.8 * mm, sy1),
            (sx0, sym),
        ]
        st_sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(st_sh).polygon([(x, y + 0.4 * mm) for x, y in stat_poly], fill=(0, 0, 0, 220))
        st_sh = st_sh.filter(ImageFilter.GaussianBlur(radius=int(0.5 * mm)))
        canvas.alpha_composite(st_sh)
        draw = ImageDraw.Draw(canvas)

        draw.polygon(stat_poly, fill=(20, 14, 28, 250), outline=(255, 216, 88, 255), width=max(2, int(round(0.32 * mm))))
        # Left ruby-gold tint & right emerald-gold tint
        draw.line([(sxm, sy0 + 0.9 * mm), (sxm, sy1 - 0.9 * mm)], fill=(255, 224, 112, 210), width=max(2, int(0.20 * mm)))
        draw_star_n(draw, sxm, sym, 4, 0.85 * mm, 0.28 * mm, (255, 244, 178, 255))

        pwr_s = str(base_card.get("power") if base_card.get("power") is not None else 0)
        hlt_s = str(base_card.get("health") if base_card.get("health") is not None else 0)
        st_f = hfont("CinzelDecorative-Bold.ttf", 12.6 * pt)

        pb = st_f.getbbox(pwr_s)
        draw_gold_gradient_text(
            canvas,
            (sx0 + sxm) / 2.0 - (pb[2] - pb[0]) / 2.0 - pb[0] + 0.25 * mm,
            sym - (pb[3] - pb[1]) / 2.0 - pb[1],
            pwr_s,
            st_f,
            top_rgb=(255, 245, 225),
            mid_rgb=(255, 162, 108),
            bot_rgb=(215, 68, 42),
            stroke_px=max(2, int(round(0.28 * mm))),
        )
        hb = st_f.getbbox(hlt_s)
        draw_gold_gradient_text(
            canvas,
            (sxm + sx1) / 2.0 - (hb[2] - hb[0]) / 2.0 - hb[0] - 0.25 * mm,
            sym - (hb[3] - hb[1]) / 2.0 - hb[1],
            hlt_s,
            st_f,
            top_rgb=(240, 255, 245),
            mid_rgb=(118, 245, 172),
            bot_rgb=(22, 158, 86),
            stroke_px=max(2, int(round(0.28 * mm))),
        )
        draw = ImageDraw.Draw(canvas)

    # ==========================================================================
    # 7. CENTRALIZED GILDED COLLECTOR AUTHENTICITY PLINTH AT BOTTOM
    #    Exact Format: AWK-HXX / 08 - ✦ HYPER RARE ✦ 1ST ED. GOLD
    # ==========================================================================
    foot_cy = 85.95 * mm
    draw.rounded_rectangle(
        (8.8 * mm, foot_cy - 1.35 * mm, 60.2 * mm, foot_cy + 1.35 * mm),
        radius=int(round(0.85 * mm)),
        fill=(14, 10, 22, 238),
        outline=(255, 218, 98, 185),
        width=max(1, int(round(0.14 * mm))),
    )
    f_foot = hfont("Outfit-Variable.ttf", 4.55 * pt, weight=820)
    short_num = f"{hyper_code} / 08 - "
    mid_lbl = "HYPER RARE"
    end_lbl = " 1ST ED. GOLD"

    b1 = f_foot.getbbox(short_num)
    b2 = f_foot.getbbox(mid_lbl)
    b3 = f_foot.getbbox(end_lbl)
    w1, h1 = b1[2] - b1[0], b1[3] - b1[1]
    w2, h2 = b2[2] - b2[0], b2[3] - b2[1]
    w3, h3 = b3[2] - b3[0], b3[3] - b3[1]
    star_slot = 2.35 * mm
    tot_fw = w1 + star_slot + w2 + star_slot + w3
    fx_cur = W / 2.0 - tot_fw / 2.0

    draw.text((fx_cur - b1[0], foot_cy - h1 / 2.0 - b1[1]), short_num, font=f_foot, fill=(255, 236, 152, 255))
    fx_cur += w1

    draw_star_n(draw, fx_cur + star_slot * 0.48, foot_cy, 4, 0.72 * mm, 0.23 * mm, (255, 236, 138, 255))
    fx_cur += star_slot

    draw.text((fx_cur - b2[0], foot_cy - h2 / 2.0 - b2[1]), mid_lbl, font=f_foot, fill=(255, 250, 210, 255))
    fx_cur += w2

    draw_star_n(draw, fx_cur + star_slot * 0.52, foot_cy, 4, 0.72 * mm, 0.23 * mm, (255, 236, 138, 255))
    fx_cur += star_slot

    draw.text((fx_cur - b3[0], foot_cy - h3 / 2.0 - b3[1]), end_lbl, font=f_foot, fill=(242, 224, 172, 245))

    return canvas


def crop_trim_rounded(master_rgba: Image.Image, out_dpi: int = 350) -> Image.Image:
    W, H = master_rgba.size
    bx = int(round(W * (gc.BLEED_MM / gc.CANVAS_W_MM)))
    by = int(round(H * (gc.BLEED_MM / gc.CANVAS_H_MM)))
    trimmed = master_rgba.crop((bx, by, W - bx, H - by))

    tw = int(round(gc.TRIM_W_MM / 25.4 * out_dpi))
    th = int(round(gc.TRIM_H_MM / 25.4 * out_dpi))
    trimmed = trimmed.resize((tw, th), Image.Resampling.LANCZOS).convert("RGBA")

    r_px = int(round(gc.CORNER_R_MM / 25.4 * out_dpi))
    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, tw - 1, th - 1), radius=r_px, fill=255)
    out = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    out.paste(trimmed, (0, 0), mask)
    return out


def main():
    PRINT_KIT_DIR.mkdir(parents=True, exist_ok=True)
    cards = json.loads((ENGINE_DIR / "designer_cards_322.json").read_text(encoding="utf-8"))
    by_cn = {int(c["collector_number"]): c for c in cards}
    tokens = _load_env_tokens()
    cmyk_conv = gc.CMYKConverter()

    manifest = []
    for idx, spec in enumerate(HYPER_SPECS, start=1):
        base = by_cn[spec["base_cn"]]
        h_code = spec["hyper_code"]
        slug = spec["slug"]
        safe_name = "".join(ch if ch.isalnum() else "_" for ch in base["name"]).strip("_")
        print(f"[{idx}/8] Rendering Bespoke Hyper Rare {h_code} — {base['name']} ({base['faction']})...")

        master = render_hyper_card_rgba(base, spec, idx, render_dpi=550)

        # 1. Save 400 DPI HD trim PNG
        trim_hd = crop_trim_rounded(master, out_dpi=400)
        hd_png_path = PRINT_KIT_DIR / f"{slug}_{safe_name}_HYPER_400DPI.png"
        trim_hd.save(hd_png_path)

        # 2. Save 300 DPI CMYK Press-Ready PDF (69x94mm w/ 3mm bleed + R3 cut line)
        press_w = int(round(gc.CANVAS_W_MM / 25.4 * 300))
        press_h = int(round(gc.CANVAS_H_MM / 25.4 * 300))
        bleed_300 = master.resize((press_w, press_h), Image.Resampling.LANCZOS).convert("RGB")
        bleed_cmyk = cmyk_conv.rgb_to_cmyk(bleed_300)
        pdf_doc = pymupdf.open()
        gc.append_cmyk_card_page(pdf_doc, bleed_cmyk)
        pdf_path = PRINT_KIT_DIR / f"{slug}_{safe_name}_PRINT_CMYK_69x94mm.pdf"
        pdf_doc.save(str(pdf_path), deflate=True)
        pdf_doc.close()

        # 3. Upload WebP trim image to Vercel Blob (with ?v=2 cache-busting query in manifest so browsers show new frame immediately!)
        web_trim = crop_trim_rounded(master, out_dpi=275).convert("RGB")
        buf = io.BytesIO()
        web_trim.save(buf, format="WEBP", quality=93, method=6)
        blob_url = upload_webp_to_blob(f"glimmerfall/awk-cards/{slug}_hyper_v3.webp", buf.getvalue(), tokens)
        # Also overwrite slug_trim.webp and slug_hyper_v2.webp so all paths stay current!
        upload_webp_to_blob(f"glimmerfall/awk-cards/{slug}_hyper_v2.webp", buf.getvalue(), tokens)
        upload_webp_to_blob(f"glimmerfall/awk-cards/{slug}_trim.webp", buf.getvalue(), tokens)
        head = requests.head(blob_url, timeout=20)
        assert head.status_code == 200, f"Expected HTTP 200 for {blob_url}, got {head.status_code}"
        print(f"    ✓ Blob HTTP 200: {blob_url}")

        manifest.append({
            "id": f"hyper-{slug.lower()}",
            "hyper_code": h_code,
            "slug": slug,
            "epithet": spec["epithet"],
            "base_collector_number": spec["base_cn"],
            "collector_number": 900 + idx,
            "set_code": "AWK-H",
            "set_name": "The Awakening · Hyper Chase",
            "name": base["name"],
            "faction": base["faction"],
            "card_type": base["card_type"],
            "rarity": "Hyper",
            "cost": base["cost"],
            "power": base.get("power"),
            "health": base.get("health"),
            "keywords": base["keywords"],
            "description": base["description"],
            "lore": spec["hyper_lore"],
            "pull_rate_label": "1 in 72 Packs (1.39%)",
            "pull_rate": 1 / 72,
            "leaflet_featured": spec["leaflet_featured"],
            "image_url": blob_url,
        })

    HYPER_JSON_OUT.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\nAll 8 Bespoke Full-Art Hyper Rare cards rendered, PDF-exported, and uploaded! Manifest: {HYPER_JSON_OUT}")


if __name__ == "__main__":
    main()
