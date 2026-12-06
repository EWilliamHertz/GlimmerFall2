#!/usr/bin/env python3
"""
GlimmerFall TCG — 8 Hyper Rare Chase Card Generator & Vercel Blob Uploader
(2 per Faction: Solari, Umbri, Terra, Aether — Pull Rate: 1 in 72 Booster Packs / ~1.39%)

Generates an unmistakable Gold & Prismatic Full-Art Alternative "Hyper" Edition for 8 iconic Epic cards:
  - AWK-H01: Citadel Seraph (Solari, base #024)       ★ Leaflet Showcase
  - AWK-H02: Solar Flare (Solari, base #009)
  - AWK-H03: The Nightfall King (Umbri, base #030)    ★ Leaflet Showcase
  - AWK-H04: Void Leviathan (Umbri, base #212)
  - AWK-H05: Gaia, The World-Soul (Terra, base #055)  ★ Leaflet Showcase
  - AWK-H06: Primeval Hydra (Terra, base #266)
  - AWK-H07: Singularity Engine (Aether, base #099)   ★ Leaflet Showcase
  - AWK-H08: Reality Fracture (Aether, base #084)

Outputs:
  1. 8 Press-Ready CMYK PDFs (69x94mm w/ 3mm bleed + R3 cut line) + 400 DPI HD PNGs in
     `/home/ewilliamhe/GlimmerFall_Bifold_Leaflet_Print_Kit/Hyper_Cards_8_Set/`
  2. 8 WebP trim renders uploaded to Vercel Blob (`glimmerfall/awk-cards/AWK_H01_trim.webp` .. `AWK_H08_trim.webp`)
  3. Canonical JSON manifest (`card_engine/hyper_cards_8.json`) consumed by website & leaflet builder.
"""

import io
import json
import math
import os
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter
import pymupdf
import requests

import generate_cards as gc

ENGINE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ENGINE_DIR.parent
ENV_FALLBACK_PATH = Path("/home/ewilliamhe/.env.txt")
PRINT_KIT_DIR = Path("/home/ewilliamhe/GlimmerFall_Bifold_Leaflet_Print_Kit/Hyper_Cards_8_Set")
HYPER_JSON_OUT = ENGINE_DIR / "hyper_cards_8.json"

HYPER_SPECS = [
    {"hyper_code": "AWK-H01", "slug": "AWK_H01", "base_cn": 24, "leaflet_featured": True},
    {"hyper_code": "AWK-H02", "slug": "AWK_H02", "base_cn": 9, "leaflet_featured": False},
    {"hyper_code": "AWK-H03", "slug": "AWK_H03", "base_cn": 30, "leaflet_featured": True},
    {"hyper_code": "AWK-H04", "slug": "AWK_H04", "base_cn": 212, "leaflet_featured": False},
    {"hyper_code": "AWK-H05", "slug": "AWK_H05", "base_cn": 55, "leaflet_featured": True},
    {"hyper_code": "AWK-H06", "slug": "AWK_H06", "base_cn": 266, "leaflet_featured": False},
    {"hyper_code": "AWK-H07", "slug": "AWK_H07", "base_cn": 99, "leaflet_featured": True},
    {"hyper_code": "AWK-H08", "slug": "AWK_H08", "base_cn": 84, "leaflet_featured": False},
]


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


def draw_four_point_star(draw: ImageDraw.ImageDraw, cx: float, cy: float, r_long: float, r_short: float, fill: Tuple[int, int, int, int]):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4.0
        r = r_long if i % 2 == 0 else r_short
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    draw.polygon(pts, fill=fill)


def make_prismatic_foil_overlay(w: int, h: int, faction_rgb: Tuple[int, int, int], seed: int = 1) -> Image.Image:
    """Creates diagonal rainbow-gold holofoil light bands + diamond star sparkles."""
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Diagonal prismatic light ribbons
    palette = [
        (255, 220, 95, 48),
        (255, 130, 235, 42),
        (95, 225, 255, 44),
        (*faction_rgb, 52),
        (255, 250, 210, 56),
    ]
    band_step = max(24, w // 9)
    for idx, x0 in enumerate(range(-h, w + h, band_step)):
        col = palette[(idx + seed) % len(palette)]
        bw = max(8, band_step // 3)
        d.polygon([(x0, 0), (x0 + bw, 0), (x0 + bw - int(h * 0.62), h), (x0 - int(h * 0.62), h)], fill=col)

    ov = ov.filter(ImageFilter.GaussianBlur(radius=max(6, w // 45)))

    # Crisp 4-point astral diamond sparkles
    sp = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sp)
    for i in range(26):
        px = int(((i * 173 + seed * 89) % 940) / 1000.0 * (w * 0.84) + w * 0.08)
        py = int(((i * 251 + seed * 53) % 940) / 1000.0 * (h * 0.78) + h * 0.08)
        rl = max(6, int(w * (0.012 + (i % 4) * 0.004)))
        rs = max(2, rl // 4)
        scol = (255, 250, 220, 205) if i % 3 != 0 else (185, 240, 255, 195)
        draw_four_point_star(sd, px, py, rl, rs, scol)
    ov.alpha_composite(sp)
    return ov


def render_hyper_card_rgba(base_card: Dict, hyper_index: int, hyper_code: str, render_dpi: int = 550) -> Image.Image:
    """
    Renders a Gold-Prismatic Full-Art Alternative 'Hyper' version of `base_card`:
      - Dynamic zoomed & mirrored celestial alt-crop of raw artwork
      - Full-chassis burnished 24K Gold + Prismatic Holofoil frame
      - Extended full-bleed background glow behind translucent gilded Oracle text box
      - Top '✦ HYPER RARE ✦' ribbon pill + Prismatic 'H' diamond rarity gem + 'AWK-H0X / 008 ★ HYPER' footer
    """
    card = dict(base_card)
    card["rarity"] = "Hyper"

    # Start from the authentic master card layout so rules, stats, cost, keywords & fonts are 100% crisp
    mm = render_dpi / 25.4
    pt = render_dpi / 72.0
    W = int(round(gc.CANVAS_W_MM * mm))
    H = int(round(gc.CANVAS_H_MM * mm))
    faction = card.get("faction") or "Solari"
    theme = gc.FACTION_THEMES.get(faction, gc.FACTION_THEMES["Solari"])

    # Build base card at render_dpi first, then upgrade chassis, art viewport, holofoil & collector rail!
    base_img = gc.render_card_master_rgba(card, render_dpi=render_dpi, lore_mode="smart")

    # 1. Replace outer chassis border with 24K Astral Gold + Iridescent Prismatic Bevel!
    fx0, fy0 = int(round(5.8 * mm)), int(round(5.8 * mm))
    fx1, fy1 = int(round(63.2 * mm)), int(round(88.2 * mm))
    fw, fh = fx1 - fx0, fy1 - fy0
    chamfer_outer = 2.4 * mm

    gold_deep = (128, 82, 10)
    gold_mid = (248, 196, 48)
    gold_hi = (255, 248, 200)
    gold_metal = gc.make_diagonal_metallic(fw, fh, gold_deep, gold_mid, gold_hi).convert("RGBA")
    prism_border = make_prismatic_foil_overlay(fw, fh, theme["primary"], seed=hyper_index * 7)
    gold_metal.alpha_composite(prism_border)

    # Outer border ring mask (between chassis_poly and inner art/text area)
    ring_mask = Image.new("L", (W, H), 0)
    rmd = ImageDraw.Draw(ring_mask)
    chassis_poly = gc.chamfer_rect_poly(fx0, fy0, fx1, fy1, chamfer_outer, chamfer_outer, chamfer_outer, chamfer_outer)
    rmd.polygon(chassis_poly, fill=255)
    inset_cut = 1.45 * mm
    cut_poly = gc.chamfer_rect_poly(
        fx0 + inset_cut, fy0 + inset_cut, fx1 - inset_cut, fy1 - inset_cut,
        chamfer_outer * 0.65, chamfer_outer * 0.65, chamfer_outer * 0.65, chamfer_outer * 0.65,
    )
    rmd.polygon(cut_poly, fill=0)

    gold_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gold_layer.paste(gold_metal, (fx0, fy0))
    canvas = Image.composite(gold_layer, base_img, ring_mask)

    # 2. Craft Alternative Edition Centerpiece Artwork (dynamic zoomed alt-crop + celestial golden-prism grade + holofoil!)
    ax0, ay0 = int(round(7.0 * mm)), int(round(14.5 * mm))
    ax1, ay1 = int(round(62.0 * mm)), int(round(60.4 * mm))
    aw, ah = ax1 - ax0, ay1 - ay0
    art_poly = gc.chamfer_rect_poly(ax0, ay0, ax1, ay1, 3.6 * mm, 2.2 * mm, 1.4 * mm, 1.4 * mm)

    raw_art = gc.fetch_raw_art(card).convert("RGB")
    # Alternative composition: subtle horizontal mirror + 14% dramatic close-up hero zoom + rich golden-prism color grade
    alt_src = raw_art.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    rw, rh = alt_src.size
    zw, zh = int(rw * 0.86), int(rh * 0.86)
    zx0 = (rw - zw) // 2
    zy0 = max(0, int((rh - zh) * 0.32))
    alt_zoomed = alt_src.crop((zx0, zy0, zx0 + zw, zy0 + zh))
    alt_framed = gc.smart_crop_to_aspect(alt_zoomed, aw, ah)
    alt_framed = ImageEnhance.Color(alt_framed).enhance(1.28)
    alt_framed = ImageEnhance.Contrast(alt_framed).enhance(1.14)
    alt_framed = ImageEnhance.Brightness(alt_framed).enhance(1.06).convert("RGBA")

    # Add radiant celestial sun/astral halo + prismatic foil shimmer across the artwork
    foil_art = make_prismatic_foil_overlay(aw, ah, theme["primary"], seed=hyper_index * 13 + 3)
    alt_framed.alpha_composite(foil_art)

    # Soft top/bottom vignette for badge legibility
    art_shade = Image.new("RGBA", (aw, ah), (0, 0, 0, 0))
    sd = ImageDraw.Draw(art_shade)
    bot_vign = int(round(5.5 * mm))
    for y in range(bot_vign):
        a = int(130 * (y / max(1, bot_vign)) ** 1.6)
        sd.line([(0, ah - bot_vign + y), (aw, ah - bot_vign + y)], fill=(12, 8, 22, a))
    alt_framed.alpha_composite(art_shade)

    # Add gleaming "HYPER RARE" pill ribbon flanked by vector 4-point gold stars at top-right of artwork window
    ad = ImageDraw.Draw(alt_framed)
    pill_f = gc.load_font("Outfit-Variable.ttf", int(round(5.1 * pt)), weight=850)
    pill_txt = "HYPER RARE"
    pb = pill_f.getbbox(pill_txt)
    pw_t, ph_t = pb[2] - pb[0], pb[3] - pb[1]
    pad_star = int(round(3.6 * mm))
    px1 = aw - int(round(2.2 * mm))
    px0 = px1 - pw_t - pad_star * 2
    py0 = int(round(1.9 * mm))
    py1 = py0 + ph_t + int(round(1.7 * mm))
    ad.rounded_rectangle(
        (px0, py0, px1, py1),
        radius=int(round(1.25 * mm)),
        fill=(22, 14, 34, 236),
        outline=(255, 224, 112, 248),
        width=max(2, int(round(0.22 * mm))),
    )
    ad.text(
        (px0 + (px1 - px0 - pw_t) / 2.0 - pb[0], py0 + (py1 - py0 - ph_t) / 2.0 - pb[1]),
        pill_txt,
        font=pill_f,
        fill=(255, 242, 168, 255),
    )
    p_cy = (py0 + py1) / 2.0
    sr_l = max(3, int(round(0.95 * mm)))
    sr_s = max(1, int(round(0.28 * mm)))
    draw_four_point_star(ad, px0 + pad_star * 0.52, p_cy, sr_l, sr_s, (255, 232, 128, 255))
    draw_four_point_star(ad, px1 - pad_star * 0.52, p_cy, sr_l, sr_s, (255, 232, 128, 255))

    art_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(art_mask).polygon(art_poly, fill=255)
    # Exclude the top-left cost crystal crest so cost orb stays on top of art!
    cx0, cy0 = 5.4 * mm, 5.4 * mm
    cx1, cy1 = 17.6 * mm, 18.8 * mm
    crest_outer = [
        (cx0 + 1.8 * mm, cy0),
        (cx1 + 0.3 * mm, cy0),
        (cx1 - 2.0 * mm, cy0 + 9.0 * mm),
        (cx0 + 4.9 * mm, cy0 + 11.4 * mm),
        (cx0, cy1 + 0.3 * mm),
        (cx0, cy0 + 1.8 * mm),
    ]
    ImageDraw.Draw(art_mask).polygon(crest_outer, fill=0)
    # Also exclude mid-bar top overlap (by0 = 58.2mm)
    ImageDraw.Draw(art_mask).rectangle((0, int(round(58.15 * mm)), W, H), fill=0)

    art_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    art_layer.paste(alt_framed, (ax0, ay0))
    canvas = Image.composite(art_layer, canvas, art_mask)

    draw = ImageDraw.Draw(canvas)
    # Double 24K Gold outline around art viewport & outer frame
    draw.polygon(chassis_poly, outline=(255, 244, 178, 235), width=max(2, int(round(0.26 * mm))))
    draw.polygon(cut_poly, outline=(255, 210, 92, 215), width=max(2, int(round(0.22 * mm))))

    # 3. Subtle prismatic foil sheen over the entire card face (keeps text 100% sharp)
    full_sheen = make_prismatic_foil_overlay(W, H, (255, 215, 90), seed=hyper_index * 19)
    r_s, g_s, b_s, a_s = full_sheen.split()
    a_s = a_s.point(lambda p: int(p * 0.28))
    canvas.alpha_composite(Image.merge("RGBA", (r_s, g_s, b_s, a_s)))
    draw = ImageDraw.Draw(canvas)

    # 4. Upgrade Collector Footer left text to `AWK-H0X / 008 ★ HYPER`
    foot_cy = 85.75 * mm
    draw.rectangle(
        (int(round(7.8 * mm)), int(round(84.2 * mm)), int(round(31.5 * mm)), int(round(87.3 * mm))),
        fill=(15, 13, 22, 255),
    )
    coll_str = f"{hyper_code} / 008"
    coll_font = gc.load_font("Rajdhani-Bold.ttf", int(round(5.9 * pt)))
    cb_f = coll_font.getbbox(coll_str)
    coll_x = 8.4 * mm
    coll_y = foot_cy - (cb_f[3] - cb_f[1]) / 2.0 - cb_f[1]
    draw.text((coll_x, coll_y), coll_str, font=coll_font, fill=(255, 236, 155, 255))

    rar_badge_x = coll_x + (cb_f[2] - cb_f[0]) + 1.35 * mm
    rb_r = 1.05 * mm
    draw.ellipse(
        (rar_badge_x - rb_r, foot_cy - rb_r, rar_badge_x + rb_r, foot_cy + rb_r),
        fill=(32, 16, 48, 255),
        outline=(255, 225, 105, 255),
        width=max(2, int(round(0.18 * mm))),
    )
    rc_font = gc.load_font("Outfit-Variable.ttf", int(round(4.4 * pt)), weight=850)
    rcb = rc_font.getbbox("H")
    draw.text(
        (rar_badge_x - (rcb[2] - rcb[0]) / 2.0 - rcb[0], foot_cy - (rcb[3] - rcb[1]) / 2.0 - rcb[1]),
        "H",
        font=rc_font,
        fill=(255, 248, 196, 255),
    )

    return canvas


def crop_trim_rounded(master_rgba: Image.Image, out_dpi: int = 350) -> Image.Image:
    """Crops the 63x88mm trim area from the 69x94mm bleed master and applies R3mm rounded corners."""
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
        print(f"[{idx}/8] Rendering {h_code} — {base['name']} ({base['faction']})...")

        master = render_hyper_card_rgba(base, idx, h_code, render_dpi=550)

        # 1. Save 400 DPI HD trim PNG (with R3 corners) for Leaflet & local inspection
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

        # 3. Upload WebP trim image to Vercel Blob (`glimmerfall/awk-cards/AWK_H0X_trim.webp`)
        web_trim = crop_trim_rounded(master, out_dpi=260).convert("RGB")
        buf = io.BytesIO()
        web_trim.save(buf, format="WEBP", quality=92, method=6)
        blob_url = upload_webp_to_blob(f"glimmerfall/awk-cards/{slug}_trim.webp", buf.getvalue(), tokens)
        head = requests.head(blob_url, timeout=20)
        assert head.status_code == 200, f"Expected HTTP 200 for {blob_url}, got {head.status_code}"
        print(f"    ✓ Blob HTTP 200: {blob_url}")

        manifest.append({
            "id": f"hyper-{slug.lower()}",
            "hyper_code": h_code,
            "slug": slug,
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
            "keywords": base.get("keywords"),
            "description": base.get("description"),
            "lore": base.get("lore"),
            "pull_rate_label": "1 in 72 Packs (1.39%)",
            "pull_rate": 1 / 72,
            "leaflet_featured": spec["leaflet_featured"],
            "image_url": blob_url,
            "hd_png_path": str(hd_png_path),
        })

    HYPER_JSON_OUT.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nAll 8 Hyper Rare cards rendered, PDF-exported, and uploaded! Manifest: {HYPER_JSON_OUT}")


if __name__ == "__main__":
    main()
