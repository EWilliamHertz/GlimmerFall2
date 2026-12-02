#!/usr/bin/env python3
"""
Generates 3 publication-grade, pure-OOXML (.docx) Launch & Business Kits in `/kits/`:
  1. kits/GlimmerFall_Press_Kit_OnePager.docx
  2. kits/GlimmerFall_LGS_Wholesale_Pitch_Kit.docx
  3. kits/GlimmerFall_Kickstarter_Campaign_Blueprint.docx

Reuses `DocxBuilder` (via `LaunchKitDocxBuilder` subclass) and typography/Pillow helpers
from `card_engine/generate_inquiry_docx.py` without modifying that module.
All copy is strictly English-only and references only approved public domains.
"""

import json
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageDraw

ENGINE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ENGINE_DIR.parent
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from generate_inquiry_docx import (  # noqa: E402
    CREST_PATH,
    DocxBuilder,
    load_font,
    make_grad,
)

KITS_DIR = PROJECT_ROOT / "kits"
PUBLIC_DIR = PROJECT_ROOT / "frontend" / "public"
CARDS_JSON_PATH = ENGINE_DIR / "designer_cards_322.json"
TMP_ASSETS_DIR = Path("/tmp/glimmerfall_launch_kits_assets")

PUBLIC_DOMAINS = [
    ("TCG Arena, Oracle, Store & Tournaments", "https://www.glimmerfalltcg.com"),
    ("2D MMORPG & Glimmer Pass SSO Hub", "https://www.glimmerfall.online"),
    ("Season 1 Manga (Ch. 01–10 + OST)", "https://www.manga.glimmerfall.online"),
    ("Idle RPG (4-Faction Squads)", "https://www.idle.glimmerfall.online"),
    ("Twin-Stick Roguelike (Crypts)", "https://www.crypts.glimmerfall.online"),
    ("CTB JRPG (GlimmerFall Chronicles)", "https://www.jrpg.glimmerfall.online"),
]

FACTION_COLORS = {
    "Solari": (242, 169, 0),
    "Umbri": (155, 48, 255),
    "Terra": (34, 224, 123),
    "Aether": (0, 191, 255),
}


class LaunchKitDocxBuilder(DocxBuilder):
    """Subclass of DocxBuilder supporting per-document headers/footers and auto-mkdir."""

    def save(
        self,
        out_docx: Path,
        header_text: str = "GLIMMERFALL TCG — FIRST EDITION (AWK)  •  OFFICIAL LAUNCH KIT",
        footer_text: str = "https://www.glimmerfalltcg.com  •  https://www.glimmerfall.online  •  First Edition: The Awakening (AWK)",
    ):
        out_docx.parent.mkdir(parents=True, exist_ok=True)

        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="png" ContentType="image/png"/>'
            '<Default Extension="gif" ContentType="image/gif"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
            '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>'
            '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
            "</Types>"
        )

        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            "</Relationships>"
        )

        media_rels_xml = "".join(
            f'<Relationship Id="{r_id}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{m_name}"/>'
            for r_id, _, m_name in self.media_files
        )
        doc_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '<Relationship Id="rIdHdr1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>'
            '<Relationship Id="rIdFtr1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
            f"{media_rels_xml}"
            "</Relationships>"
        )

        styles_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:docDefaults><w:rPrDefault><w:rPr>"
            '<w:rFonts w:ascii="Outfit" w:hAnsi="Outfit" w:cs="Outfit"/>'
            '<w:sz w:val="21"/><w:szCs w:val="21"/><w:color w:val="1E2433"/>'
            "</w:rPr></w:rPrDefault></w:docDefaults>"
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
            "</w:styles>"
        )

        header_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:p><w:pPr><w:jc w:val="right"/>'
            '<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="4" w:color="E6A817"/></w:pBdr>'
            "</w:pPr>"
            f'{self._run_xml(header_text, "Outfit", 8.5, "6A748A", True, False)}'
            "</w:p></w:hdr>"
        )

        footer_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:p><w:pPr><w:jc w:val="center"/>'
            '<w:pBdr><w:top w:val="single" w:sz="6" w:space="4" w:color="D0D7E5"/></w:pBdr>'
            "</w:pPr>"
            f'{self._run_xml(footer_text, "Outfit", 8.5, "6A748A", False, False)}'
            "</w:p></w:ftr>"
        )

        sect_pr = (
            "<w:sectPr>"
            '<w:headerReference w:type="default" r:id="rIdHdr1"/>'
            '<w:footerReference w:type="default" r:id="rIdFtr1"/>'
            '<w:pgSz w:w="12240" w:h="15840"/>'
            '<w:pgMar w:top="1080" w:right="1260" w:bottom="1080" w:left="1260" w:header="540" w:footer="540" w:gutter="0"/>'
            "</w:sectPr>"
        )

        document_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document '
            'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
            f"<w:body>{''.join(self.body_parts)}{sect_pr}</w:body></w:document>"
        )

        with zipfile.ZipFile(out_docx, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types)
            zf.writestr("_rels/.rels", root_rels)
            zf.writestr("word/_rels/document.xml.rels", doc_rels)
            zf.writestr("word/styles.xml", styles_xml)
            zf.writestr("word/header1.xml", header_xml)
            zf.writestr("word/footer1.xml", footer_xml)
            zf.writestr("word/document.xml", document_xml)
            for _, m_path, m_name in self.media_files:
                zf.write(m_path, f"word/media/{m_name}")

    def add_bullet(self, lead: str, body: str, bullet_color: str = "C98200"):
        self.add_paragraph(
            [
                ("▪  ", "Outfit", 10.0, bullet_color, True, False),
                (lead, "Outfit", 10.0, "0F1626", True, False),
                (f" {body}", "Outfit", 9.8, "2A3347", False, False),
            ],
            space_before_pt=1,
            space_after_pt=4,
            line_mult=1.16,
        )

    def add_body_text(self, text: str, space_after_pt: float = 6):
        self.add_paragraph(
            [(text, "Outfit", 10.0, "2A3347", False, False)],
            space_before_pt=0,
            space_after_pt=space_after_pt,
            line_mult=1.18,
        )


def compute_card_stats() -> Dict:
    cards = json.loads(CARDS_JSON_PATH.read_text(encoding="utf-8"))
    return {
        "total": len(cards),
        "factions": dict(Counter(c["faction"] for c in cards)),
        "rarities": dict(Counter(c["rarity"] for c in cards)),
        "types": dict(Counter(c.get("card_type") or c.get("type") for c in cards)),
    }


def _load_trimmed_png(path: Path, max_w: int, max_h: int) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    ratio = min(max_w / max(1, im.width), max_h / max(1, im.height))
    nw = max(1, int(round(im.width * ratio)))
    nh = max(1, int(round(im.height * ratio)))
    return im.resize((nw, nh), Image.Resampling.LANCZOS)


def _draw_logo_and_header(
    canvas: Image.Image,
    kicker: str,
    title: str,
    subtitle: str,
    accent: Tuple[int, int, int] = (242, 169, 0),
):
    dr = ImageDraw.Draw(canvas)
    W, _ = canvas.size
    dr.rounded_rectangle([12, 12, W - 12, canvas.height - 12], radius=18, outline=accent + (180,), width=2)

    crest = _load_trimmed_png(CREST_PATH, 108, 108)
    canvas.alpha_composite(crest, (36, 30))

    f_kicker = load_font("Outfit-Variable.ttf", 15, weight=800)
    f_title = load_font("Cinzel-Variable.ttf", 34, weight=800)
    f_sub = load_font("Outfit-Variable.ttf", 16, weight=500)

    dr.text((166, 34), kicker, font=f_kicker, fill=(36, 204, 255, 255))
    dr.text((166, 62), title, font=f_title, fill=(255, 245, 220, 255))
    dr.text((166, 108), subtitle, font=f_sub, fill=(195, 208, 228, 255))
    dr.line([(36, 152), (W - 36, 152)], fill=accent + (110,), width=2)


def build_press_hero_banner(out_png: Path, stats: Dict) -> Tuple[int, int]:
    W, H = 1300, 420
    canvas = make_grad(W, H, (12, 16, 28), (7, 10, 18))
    _draw_logo_and_header(
        canvas,
        "OFFICIAL EXECUTIVE PRESS KIT  •  FIRST EDITION: THE AWAKENING (AWK)",
        "GLIMMERFALL",
        "One 322-Card Physical & Digital TCG Anchoring a Six-World Dark-Fantasy Nexus",
        accent=(242, 169, 0),
    )
    dr = ImageDraw.Draw(canvas)
    f_num = load_font("Rajdhani-Bold.ttf", 38)
    f_lbl = load_font("Outfit-Variable.ttf", 14, weight=700)
    f_sub = load_font("Outfit-Variable.ttf", 12, weight=500)

    kpis = [
        (str(stats["total"]), "UNIQUE AWK CARDS", "4 Factions · 4 Types", (242, 169, 0)),
        ("6", "CONNECTED WORLDS", "Single Glimmer Pass SSO", (36, 204, 255)),
        ("4", "STARTER DECKS", "40 Cards · $19.99 MSRP", (34, 224, 123)),
        ("300", "COLLECTOR WAITLIST", "First Edition Box Cap", (180, 110, 255)),
    ]
    card_w = 292
    gap = 20
    start_x = 36
    y0, y1 = 172, 284
    for i, (val, lbl, sub, col) in enumerate(kpis):
        x0 = start_x + i * (card_w + gap)
        x1 = x0 + card_w
        dr.rounded_rectangle([x0, y0, x1, y1], radius=12, fill=(19, 25, 42, 240), outline=col + (200,), width=2)
        dr.text((x0 + 18, y0 + 12), val, font=f_num, fill=col + (255,))
        dr.text((x0 + 18, y0 + 58), lbl, font=f_lbl, fill=(242, 246, 255, 255))
        dr.text((x0 + 18, y0 + 80), sub, font=f_sub, fill=(165, 180, 205, 255))

    # Faction emblems strip at bottom
    factions = [
        ("Solari", "solari_nobg.png", f"{stats['factions'].get('Solari', 81)} Cards · Light / Aggro"),
        ("Umbri", "umbri_nobg.png", f"{stats['factions'].get('Umbri', 81)} Cards · Void / Control"),
        ("Terra", "terra_nobg.png", f"{stats['factions'].get('Terra', 80)} Cards · Growth / Ramp"),
        ("Aether", "aether_nobg.png", f"{stats['factions'].get('Aether', 80)} Cards · Spells / Tempo"),
    ]
    f_fac = load_font("Cinzel-Variable.ttf", 17, weight=700)
    for i, (name, fn, desc) in enumerate(factions):
        x0 = start_x + i * (card_w + gap)
        x1 = x0 + card_w
        col = FACTION_COLORS[name]
        dr.rounded_rectangle([x0, 302, x1, 386], radius=10, fill=(14, 19, 33, 230), outline=col + (120,), width=1)
        emblem = _load_trimmed_png(PUBLIC_DIR / fn, 58, 58)
        canvas.alpha_composite(emblem, (x0 + 12, 315))
        dr.text((x0 + 80, 318), name.upper(), font=f_fac, fill=col + (255,))
        dr.text((x0 + 80, 344), desc, font=f_sub, fill=(210, 220, 235, 255))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_png, "PNG")
    return (W, H)


def build_set_breakdown_chart(out_png: Path, stats: Dict) -> Tuple[int, int]:
    W, H = 1300, 350
    canvas = make_grad(W, H, (12, 16, 28), (7, 10, 18))
    dr = ImageDraw.Draw(canvas)
    dr.rounded_rectangle([12, 12, W - 12, H - 12], radius=16, outline=(36, 204, 255, 160), width=2)

    f_hdr = load_font("Cinzel-Variable.ttf", 20, weight=700)
    f_lbl = load_font("Outfit-Variable.ttf", 14, weight=700)
    f_val = load_font("Rajdhani-Bold.ttf", 20)
    f_sub = load_font("Outfit-Variable.ttf", 12, weight=500)

    dr.text((34, 26), "EXPANSION 1: THE AWAKENING (AWK) — 322-CARD DISTRIBUTION", font=f_hdr, fill=(242, 169, 0, 255))
    dr.text((34, 54), "Computed directly from canonical catalog designer_cards_322.json (verified 100% print-ready)", font=f_sub, fill=(175, 190, 212, 255))

    panels = [
        (
            34,
            400,
            "BY FACTION (322)",
            [
                ("Solari", stats["factions"].get("Solari", 81), (242, 169, 0)),
                ("Umbri", stats["factions"].get("Umbri", 81), (155, 48, 255)),
                ("Terra", stats["factions"].get("Terra", 80), (34, 224, 123)),
                ("Aether", stats["factions"].get("Aether", 80), (0, 191, 255)),
            ],
            100,
        ),
        (
            452,
            400,
            "BY RARITY (322)",
            [
                ("Common", stats["rarities"].get("Common", 97), (176, 190, 197)),
                ("Uncommon", stats["rarities"].get("Uncommon", 85), (33, 150, 243)),
                ("Rare", stats["rarities"].get("Rare", 89), (255, 215, 0)),
                ("Epic", stats["rarities"].get("Epic", 51), (199, 125, 255)),
            ],
            110,
        ),
        (
            870,
            396,
            "BY CARD TYPE (322)",
            [
                ("Entity", stats["types"].get("Entity", 151), (242, 169, 0)),
                ("Rite", stats["types"].get("Rite", 82), (0, 191, 255)),
                ("Flash", stats["types"].get("Flash", 51), (34, 224, 123)),
                ("Relic", stats["types"].get("Relic", 38), (224, 64, 251)),
            ],
            165,
        ),
    ]

    for px, pw, p_title, items, scale_max in panels:
        dr.rounded_rectangle([px, 90, px + pw, 318], radius=12, fill=(17, 23, 39, 235), outline=(65, 82, 115, 160), width=1)
        dr.text((px + 18, 104), p_title, font=f_lbl, fill=(220, 232, 250, 255))
        bar_max_w = pw - 160
        for idx, (label, count, col) in enumerate(items):
            ry = 142 + idx * 42
            dr.text((px + 18, ry + 2), label, font=f_lbl, fill=(225, 232, 245, 255))
            bx = px + 108
            dr.rounded_rectangle([bx, ry + 4, bx + bar_max_w, ry + 22], radius=6, fill=(28, 36, 58, 255))
            fill_w = max(14, int(round(bar_max_w * (count / max(1, scale_max)))))
            dr.rounded_rectangle([bx, ry + 4, bx + fill_w, ry + 22], radius=6, fill=col + (245,))
            dr.text((bx + bar_max_w + 12, ry), str(count), font=f_val, fill=col + (255,))

    canvas.convert("RGB").save(out_png, "PNG")
    return (W, H)


def build_wholesale_economics_graphic(out_png: Path) -> Tuple[int, int]:
    W, H = 1300, 410
    canvas = make_grad(W, H, (12, 16, 28), (7, 10, 18))
    _draw_logo_and_header(
        canvas,
        "SANCTIONED STORE NETWORK  •  WHOLESALE UNIT ECONOMICS & PRODUCT LINEUP",
        "LGS RETAIL PARTNER KIT",
        "€52 / 520 SEK Wholesale Booster Box  •  6-Box Minimum Case  •  35% Direct Margin + OP Support",
        accent=(0, 191, 255),
    )
    dr = ImageDraw.Draw(canvas)
    f_num = load_font("Rajdhani-Bold.ttf", 34)
    f_lbl = load_font("Outfit-Variable.ttf", 14, weight=700)
    f_sub = load_font("Outfit-Variable.ttf", 12, weight=500)
    f_hdr = load_font("Cinzel-Variable.ttf", 15, weight=700)

    boxes = [
        ("€52 / 520 SEK", "WHOLESALE BOX COST", "GF-AWK-BB01 · 30 Packs / 360 Cards", (0, 191, 255)),
        ("€80 / $80", "DIRECT CUSTOMER PRICE", "35.0% Gross Margin (€28 / Box)", (242, 169, 0)),
        ("€312 / 3,120 SEK", "MIN. INITIAL CASE (6 BOXES)", "Flexible Restock Minimums", (34, 224, 123)),
        ("€18.99 / $19.99", "STARTER DECK MSRP (219 SEK)", "4 Mono-Faction 40-Card Decks", (199, 125, 255)),
    ]
    cw, gap = 292, 20
    for i, (val, lbl, sub, col) in enumerate(boxes):
        x0 = 36 + i * (cw + gap)
        dr.rounded_rectangle([x0, 170, x0 + cw, 278], radius=12, fill=(18, 25, 42, 240), outline=col + (195,), width=2)
        dr.text((x0 + 16, 180), val, font=f_num, fill=col + (255,))
        dr.text((x0 + 16, 222), lbl, font=f_lbl, fill=(242, 246, 255, 255))
        dr.text((x0 + 16, 245), sub, font=f_sub, fill=(170, 185, 210, 255))

    # 12-Card Pack Collation Strip
    dr.rounded_rectangle([36, 294, W - 36, 384], radius=12, fill=(15, 21, 36, 245), outline=(242, 169, 0, 140), width=1)
    dr.text((54, 304), "EVERY 72×125mm FOIL BOOSTER PACK CONTAINS 12 COLLATED CARDS (NO DUPLICATE NON-FOILS):", font=f_hdr, fill=(242, 169, 0, 255))
    slots = [
        ("SLOTS 01–07", "7 Commons (3+ Factions)", (176, 190, 197)),
        ("SLOTS 08–10", "3 Distinct Uncommons", (33, 150, 243)),
        ("SLOT 11 (HIT)", "80% Rare / 20% Epic", (255, 215, 0)),
        ("SLOT 12 (FOIL)", "100% 300gsm Holo Foil", (224, 64, 251)),
    ]
    sw = 285
    for idx, (st, sd, sc) in enumerate(slots):
        sx = 54 + idx * (sw + 14)
        dr.rounded_rectangle([sx, 332, sx + sw, 372], radius=8, fill=(24, 32, 54, 255), outline=sc + (180,), width=1)
        dr.text((sx + 12, 335), st, font=f_lbl, fill=sc + (255,))
        dr.text((sx + 12, 353), sd, font=f_sub, fill=(225, 232, 245, 255))

    canvas.convert("RGB").save(out_png, "PNG")
    return (W, H)


def build_kickstarter_timeline_graphic(out_png: Path) -> Tuple[int, int]:
    W, H = 1300, 420
    canvas = make_grad(W, H, (12, 16, 28), (7, 10, 18))
    _draw_logo_and_header(
        canvas,
        "FIRST EDITION PRINT RUN CAMPAIGN  •  500 DISPLAY BOXES (15,000 PACKS / 180,000 CARDS)",
        "KICKSTARTER BLUEPRINT",
        "Prepress Complete • 300-Box Collector Waitlist Anchor • 30-Day Funnel & Global Fulfillment",
        accent=(242, 169, 0),
    )
    dr = ImageDraw.Draw(canvas)
    f_hdr = load_font("Cinzel-Variable.ttf", 15, weight=700)
    f_lbl = load_font("Outfit-Variable.ttf", 13, weight=700)
    f_sub = load_font("Outfit-Variable.ttf", 12, weight=500)
    f_num = load_font("Rajdhani-Bold.ttf", 24)

    # Top bar: 500-box First Edition allocation bar
    dr.rounded_rectangle([36, 168, W - 36, 250], radius=12, fill=(17, 23, 39, 240), outline=(242, 169, 0, 150), width=1)
    dr.text((52, 178), "MASTER FIRST EDITION PRINT RUN ALLOCATION (500 BOOSTER BOXES TOTAL)", font=f_hdr, fill=(242, 169, 0, 255))
    bar_x0, bar_x1 = 52, W - 52
    bar_w = bar_x1 - bar_x0
    w_waitlist = int(bar_w * 0.60)  # 300 / 500
    w_ks_lgs = int(bar_w * 0.30)    # 150 / 500
    w_op_qa = bar_w - w_waitlist - w_ks_lgs  # 50 / 500
    dr.rounded_rectangle([bar_x0, 208, bar_x0 + w_waitlist - 4, 236], radius=6, fill=(242, 169, 0, 240))
    dr.rounded_rectangle([bar_x0 + w_waitlist, 208, bar_x0 + w_waitlist + w_ks_lgs - 4, 236], radius=6, fill=(0, 191, 255, 235))
    dr.rounded_rectangle([bar_x0 + w_waitlist + w_ks_lgs, 208, bar_x1, 236], radius=6, fill=(155, 48, 255, 235))
    dr.text((bar_x0 + 12, 213), "300 BOXES (60%) — Collector Waitlist & Core Backer Window", font=f_lbl, fill=(12, 16, 28, 255))
    dr.text((bar_x0 + w_waitlist + 10, 213), "150 BOXES (30%) — LGS Bricks & Cases", font=f_lbl, fill=(12, 16, 28, 255))
    dr.text((bar_x0 + w_waitlist + w_ks_lgs + 8, 213), "50 (10%) OP", font=f_lbl, fill=(245, 245, 255, 255))

    # Bottom row: 4 Campaign Phases (30-Day Execution)
    phases = [
        ("PRE-LAUNCH (W1–W2)", "Waitlist + Phase 4 Funnel", "12 Short-Form Scripts\nDiscord Founding Roles", (155, 48, 255)),
        ("LAUNCH SPIKE (DAYS 1–3)", "48-Hr Early Bird Blitz", "Convert 300-Box Waitlist\nLive Arena Showmatches", (242, 169, 0)),
        ("MOMENTUM (DAYS 4–22)", "Faction & Stretch Weeks", "Solari/Umbri/Terra/Aether\nCross-World Quest Drops", (0, 191, 255)),
        ("FINAL SURGE (DAYS 23–30)", "Last-Call & Fulfillment", "LGS Case Push + Scarcity\nShenzhen PO -> DDP Freight", (34, 224, 123)),
    ]
    pw, gap = 292, 20
    for i, (ph, ttl, desc, col) in enumerate(phases):
        x0 = 36 + i * (pw + gap)
        dr.rounded_rectangle([x0, 268, x0 + pw, 390], radius=12, fill=(18, 25, 42, 240), outline=col + (185,), width=2)
        dr.text((x0 + 16, 278), ph, font=f_lbl, fill=col + (255,))
        dr.text((x0 + 16, 300), ttl, font=f_num, fill=(245, 248, 255, 255))
        for li, line in enumerate(desc.splitlines()):
            dr.text((x0 + 16, 336 + li * 20), line, font=f_sub, fill=(190, 205, 225, 255))

    canvas.convert("RGB").save(out_png, "PNG")
    return (W, H)


# ---------------------------------------------------------------------------
# DOCUMENT 1: EXECUTIVE PRESS KIT ONE-PAGER
# ---------------------------------------------------------------------------
def build_press_kit_docx(out_docx: Path, stats: Dict, assets_dir: Path):
    hero_png = assets_dir / "press_hero.png"
    chart_png = assets_dir / "press_chart.png"
    s_hero = build_press_hero_banner(hero_png, stats)
    s_chart = build_set_breakdown_chart(chart_png, stats)

    doc = LaunchKitDocxBuilder()
    doc.add_image(
        hero_png,
        s_hero,
        width_inches=6.75,
        caption="GlimmerFall First Edition: The Awakening (AWK) — 322 Unique Cards Across Four Factions and Six Connected Worlds.",
    )

    doc.add_callout_banner(
        "ELEVATOR PITCH — PHYSICAL CARDS MEET A SIX-WORLD NEXUS",
        [
            ("GlimmerFall is a competitive 322-card physical and digital Trading Card Game anchored at the heart of a six-world dark-fantasy universe.", True),
            ("Every physical booster pack, starter deck, and collector box bridges directly into the live digital Arena, 2D MMORPG, Manga, Idle RPG, Roguelike, and JRPG via single-use QR redemption codes and unified Glimmer Pass Single Sign-On.", False),
        ],
        bg_hex="101626",
        accent_hex="F2A900",
        title_color="F2A900",
        text_color="EBEEF5",
    )

    doc.add_section_heading("01", "FIRST EDITION: THE AWAKENING (AWK) — AT A GLANCE")
    doc.add_body_text(
        f"Expansion 1: The Awakening (AWK) launches with {stats['total']} print-ready cards balanced across four distinct factions—Solari ({stats['factions'].get('Solari', 81)}), Umbri ({stats['factions'].get('Umbri', 81)}), Terra ({stats['factions'].get('Terra', 80)}), and Aether ({stats['factions'].get('Aether', 80)}). Players build 40-card decks (up to 3 copies per card) around a 30-HP Nexus, charging Glimmer Nodes up to 12 Max Energy Resonance with zero summoning sickness on Entities."
    )
    doc.add_image(
        chart_png,
        s_chart,
        width_inches=6.75,
        caption="Programmatic Breakdown of the 322 AWK Cards: Factions, Rarities, and Card Types.",
    )

    doc.add_styled_table(
        headers=["Product / Format", "SKU & Format", "Key Specifications", "MSRP / Reference"],
        rows=[
            [
                "4 Canonical Starter Decks",
                "GF-AWK-TD01 to TD04",
                "40 cards each (39 Regular 300gsm + 1 Holo Foil): Solar Singularity, The Graveglass Veil, Fractured Continuum, Gaia's Loop.",
                "$19.99 / €18.99 / 219 SEK",
            ],
            [
                "Awakening Booster Pack",
                "GF-AWK-BP01 & BP02",
                "12 cards/pack (7 Commons, 3 Uncommons, 1 Rare/Epic Hit, 1 Guaranteed 300gsm Holo Foil); twin foil art wrappers.",
                "30 Packs per Display Box",
            ],
            [
                "Awakening Display Box",
                "GF-AWK-BB01",
                "30 packs (360 cards, 30 Holo Foils), POF shrink-wrapped display with U-Crown header. First Edition run: 500 boxes (300 Waitlist cap).",
                "€80 / $80 Direct  |  $119.99 Tier",
            ],
            [
                "Sanctioned LGS Wholesale",
                "6-Box Minimum Case",
                "Exclusive brick-and-mortar rate + Official Store Locator listing + Tournament OP Promo Kits.",
                "€52 / 520 SEK per Box",
            ],
        ],
        col_pcts=[22, 19, 41, 18],
    )

    doc.add_section_heading("02", "THE SIX-WORLD NEXUS & GLIMMER PASS SSO")
    doc.add_styled_table(
        headers=["World / Experience", "Approved Public Domain", "Cross-World Role & Player Progression"],
        rows=[
            ["GlimmerFall TCG Arena & Store", "https://www.glimmerfalltcg.com", "Play live Arena matches, browse the 322-card Oracle, build decks, enter /tournaments, redeem physical QR codes, and join the 300-box waitlist."],
            ["2D MMORPG & Glimmer Pass", "https://www.glimmerfall.online", "Central Glimmer Pass SSO identity hub; Arena wins unlock the Emberwing Companion Pet and shared Glimmer currency."],
            ["Season 1 Manga & OST", "https://www.manga.glimmerfall.online", "Canonical Chapters 01–10 + original soundtrack; reading Chapter 1 unlocks the Solari Dawn digital card sleeve."],
            ["GlimmerFall Idle RPG", "https://www.idle.glimmerfall.online", "4-Faction squad progression synced to Glimmer Pass rewards and cross-game Glimmer drops."],
            ["GlimmerFall: Crypts", "https://www.crypts.glimmerfall.online", "Twin-stick roguelike dungeon crawler; clearing Floor 3 awards +500 Glimmer across the ecosystem."],
            ["GlimmerFall Chronicles", "https://www.jrpg.glimmerfall.online", "Classic turn-based CTB JRPG expanding AWK lore, faction characters, and world-building."],
        ],
        col_pcts=[26, 30, 44],
    )

    doc.add_section_heading("03", "COLLECTOR WAITLIST, /redeem FLYWHEEL & /tournaments HUB")
    doc.add_bullet("300-Box Collector Waitlist (www.glimmerfalltcg.com/shop):", "Live demand tracker capping the First Edition Collector Box reservation window at 300 Founder Boxes prior to locking mass factory production.")
    doc.add_bullet("Physical-to-Digital /redeem (www.glimmerfalltcg.com/redeem):", "Single-use QR codes inside every Booster Pack (+1 Digital Pack, +100 Glimmer, Founder Badge), Starter Deck (+3 Digital Packs, +300 Glimmer, Solari Sleeve + Aura), and Founder Collector Box (+15 Digital Packs, +1,500 Glimmer, Box Founder Badge + Emberwing Crest).")
    doc.add_bullet("Built-In /tournaments & 1-Click Deck Sharing (www.glimmerfalltcg.com/tournaments):", "Community tournament brackets, Swiss/round tracking, and 1-click Base64 deck-code copy, import, and ?code= sharing across /decks and /tournaments.")

    doc.add_section_heading("04", "MEDIA ASSETS, PARTNER PORTALS & PRESS CONTACT")
    doc.add_styled_table(
        headers=["Resource", "Direct Public URL", "Contents & Purpose"],
        rows=[
            ["Official Media Kit", "https://www.glimmerfalltcg.com/media-kit", "High-resolution borderless AWK card art, faction emblems, rarity icons, card back, and 1-click .docx launch kits hosted on Vercel Blob."],
            ["Sanctioned Retailer Portal", "https://www.glimmerfalltcg.com/stores", "Wholesale pricing (€52 / 520 SEK), store application form, printable flyer/event templates (/retailer-flyer), and LGS Pitch Kit."],
            ["Press & Creator Contact", "https://www.glimmerfalltcg.com/support", "Creator / Lead Contact: ErnstWilliam Hertz  •  Direct Press, Review Sample & Creator Inquiries via /support or official Discord."],
        ],
        col_pcts=[24, 34, 42],
    )

    doc.save(
        out_docx,
        header_text="GLIMMERFALL TCG — EXECUTIVE PRESS KIT ONE-PAGER  •  FIRST EDITION (AWK)",
        footer_text="www.glimmerfalltcg.com  •  www.glimmerfall.online  •  Media Kit: www.glimmerfalltcg.com/media-kit",
    )


# ---------------------------------------------------------------------------
# DOCUMENT 2: LGS WHOLESALE PITCH KIT
# ---------------------------------------------------------------------------
def build_lgs_wholesale_kit_docx(out_docx: Path, assets_dir: Path):
    econ_png = assets_dir / "lgs_wholesale_hero.png"
    s_econ = build_wholesale_economics_graphic(econ_png)

    doc = LaunchKitDocxBuilder()
    doc.add_image(
        econ_png,
        s_econ,
        width_inches=6.75,
        caption="GlimmerFall Sanctioned Store Program: Wholesale Margin, 6-Box Minimum Case, and 12-Card Pack Collation.",
    )

    doc.add_callout_banner(
        "WHY SANCTIONED LOCAL GAME STORES PARTNER WITH GLIMMERFALL",
        [
            ("Exclusive Sanctioned Wholesale Rate: €52 / 520 SEK per 30-pack Booster Box versus €80 / $80 direct customer pricing (35.0% gross retail margin).", True),
            ("Low-Barrier Initial Commitment: Just 1 Case (6 Booster Boxes = €312 / 3,120 SEK) qualifies your shop, with flexible restock minimums to protect cash flow.", False),
            ("Built-In Foot Traffic Flywheel: Official Store Locator listing, complimentary Organized Play promo cards, and physical QR codes driving repeat player visits.", False),
        ],
        bg_hex="101626",
        accent_hex="00BFFF",
        title_color="5CE1FF",
        text_color="EDF2FA",
    )

    doc.add_section_heading("01", "WHOLESALE PRICING, SKUs & CASE ECONOMICS")
    doc.add_body_text(
        "All First Edition: The Awakening (AWK) SKUs ship shelf-ready with scannable EAN-13 retail barcodes, crystal-clear POF plastic shrink-wrapping, and balanced 12-card booster collation designed to keep pack-cracking exciting for both collectors and competitive drafters."
    )
    doc.add_styled_table(
        headers=["Product / Tier", "SKU & EAN-13", "Pack / Card Contents", "Wholesale Cost", "Direct / MSRP Ref."],
        rows=[
            [
                "Booster Display Box (Single)",
                "GF-AWK-BB01\nEAN 2002026003018",
                "30 Packs × 12 Cards (360 Cards Total; 30 Guaranteed Holo Foils)",
                "€52.00 / 520 SEK",
                "€80.00 / $80.00 Direct",
            ],
            [
                "Sanctioned Initial Case (6 Boxes)",
                "GF-AWK-CASE6\nMin. Opening Order",
                "6 × GF-AWK-BB01 (180 Packs / 2,160 Cards / 180 Holo Foils)",
                "€312.00 / 3,120 SEK",
                "€480.00 Retail Value",
            ],
            [
                "Master Export Carton (12 Boxes)",
                "GF-AWK-CARTON12\nFactory Outer Case",
                "12 × GF-AWK-BB01 (360 Packs / 4,320 Cards / 360 Holo Foils)",
                "€624.00 / 6,240 SEK",
                "€960.00 Retail Value",
            ],
            [
                "Booster Pack (Design A & B)",
                "GF-AWK-BP01 (2002026000116)\nGF-AWK-BP02 (2002026000123)",
                "12 Cards/Pack: 50/50 split of Emberwing Courier & Reality Fracture foil bags",
                "€1.73 / 17.33 SEK (in box)",
                "€2.67–€3.99 Pack MSRP",
            ],
            [
                "4 Canonical Starter Decks",
                "GF-AWK-TD01 to TD04\nEAN 200202600401–404",
                "40-Card Mono-Faction Tuck-In Box (39 Regular + 1 Holo Foil; 0.25 kg)",
                "Volume Tiered w/ Case",
                "$19.99 / €18.99 / 219 SEK",
            ],
        ],
        col_pcts=[22, 21, 27, 15, 15],
        aligns=["left", "left", "left", "right", "right"],
    )

    doc.add_section_heading("02", "4 CANONICAL STARTER DECKS & 12-CARD PACK COLLATION")
    doc.add_body_text(
        "Every new store launch should stock the four 40-card mono-faction Starter Decks alongside Display Boxes. Each deck has been balance-tested across 6,000 simulated matches (48.97%–51.07% win-rate band) so out-of-the-box store demo games are tight and fair."
    )
    doc.add_styled_table(
        headers=["Deck Title", "Faction & Archetype", "SKU & EAN-12", "Guaranteed Holo Foil", "Key Showcase Cards"],
        rows=[
            ["Solar Singularity", "Solari (Light / Aggro)", "GF-AWK-TD01 · 200202600401", "Emberwing Courier", "Emberwing Courier, Dawnblade Templar, Decree of the Sun"],
            ["The Graveglass Veil", "Umbri (Void / Control)", "GF-AWK-TD02 · 200202600402", "Graveglass Oracle", "Shadow Cloak, Graveglass Oracle, The Nightfall King"],
            ["Fractured Continuum", "Aether (Spells / Tempo)", "GF-AWK-TD03 · 200202600403", "Reality Fracture", "Aetheric Blast, Reality Fracture, The Infinite Loop"],
            ["Gaia's Loop", "Terra (Growth / Ramp)", "GF-AWK-TD04 · 200202600404", "Gaia, The World-Soul", "Mossback Forager, Primordial Growth, Gaia, The World-Soul"],
        ],
        col_pcts=[19, 19, 21, 18, 23],
    )
    doc.add_bullet("12-Card Pack Collation Guarantee:", "Slots 01–07 = 7 Commons across at least 3 factions; Slots 08–10 = 3 Uncommons (zero duplicate non-foils in Slots 01–11); Slot 11 = Hit Slot (80% Rare / 20% Epic — exact 24 Rares + 6 Epics per box); Slot 12 = 100% Guaranteed 300gsm Holographic Foil (50% C / 30% U / 13.33% R / 6.67% E).")

    doc.add_section_heading("03", "ORGANIZED PLAY (OP), PROMO SUPPORT & DIGITAL FLYWHEEL")
    doc.add_bullet("Release & Weekly OP Promo Kits:", "Sanctioned Stores hosting release drafts, starter-deck nights, and weekly locals receive exclusive promotional cards to reward attendance and grow local playgroups.")
    doc.add_bullet("Official Store Locator Placement:", "Approved retailers are featured on www.glimmerfalltcg.com/stores, routing regional players directly to your counter for sealed product and sanctioned events.")
    doc.add_bullet("Turnkey Marketing & Tournament Tools:", "Generate co-branded posters and event flyers in seconds via www.glimmerfalltcg.com/retailer-flyer and run automated pairings and 1-click deck-code check-ins on www.glimmerfalltcg.com/tournaments.")
    doc.add_bullet("Physical-to-Digital Player Retention (/redeem):", "Every booster pack and starter deck includes a physical QR insert redeemable at www.glimmerfalltcg.com/redeem for digital packs, Glimmer, and cross-world cosmetics across all six GlimmerFall domains—keeping players engaged between store nights.")

    doc.add_section_heading("04", "EXPORT PACKAGING, PALLETIZATION & CUSTOMS SPECS")
    doc.add_styled_table(
        headers=["Logistics Attribute", "Factory Production & Freight Standard"],
        rows=[
            ["Card & Box Materials", "63×88mm R3 cards on 300gsm Artpaper (non-foil) & 300gsm Holographic Foil; 125×144×67mm 350g C1S + W9 fluted countertop display boxes with pop-up U-crown header; 65×90×15mm tuck-in deck boxes."],
            ["Tamper-Evident Shrink-Wrap", "Every 30-pack Booster Display Box, Starter Deck Tuck-In Box, and Top-Loader Box is individually sealed in crystal-clear, scuff-free POF plastic shrink-wrap."],
            ["Master Export Cartons", "12 Display Boxes per double-wall corrugated export carton with internal waterproof polybag liner and snug EPE foam corner protection."],
            ["Pallet & Customs Spec", "ISPM-15 heat-treated export pallets (1200×800mm EUR / 1200×1000mm), zero overhang, 4 vertical corner boards, waterproof top cap, PET strapping, 5+ overlapping LLDPE stretch-wrap layers. HS Code: 9504904000."],
        ],
        col_pcts=[26, 74],
    )

    doc.add_section_heading("05", "APPLY FOR SANCTIONED STORE STATUS")
    doc.add_callout_banner(
        "READY TO STOCK GLIMMERFALL FIRST EDITION (AWK)?",
        [
            ("1. Submit Your Store Application: Visit https://www.glimmerfalltcg.com/stores and complete the 60-second Store Application form.", True),
            ("2. Reserve Opening Case Allocation: Lock in your 6-box minimum initial case (€312 / 3,120 SEK) from the 500-box First Edition run.", False),
            ("3. Access Retailer Resources & Support: Download print flyers at /retailer-flyer, press assets at /media-kit, or message Retailer Support at /support.", False),
        ],
        bg_hex="0F1626",
        accent_hex="F2A900",
        title_color="F2A900",
        text_color="F0F3FA",
    )

    doc.save(
        out_docx,
        header_text="GLIMMERFALL TCG — LGS WHOLESALE PITCH KIT  •  SANCTIONED STORE PROGRAM",
        footer_text="Apply: www.glimmerfalltcg.com/stores  •  Wholesale: €52 / 520 SEK per Box (Min. 6-Box Case)  •  HS 9504904000",
    )


# ---------------------------------------------------------------------------
# DOCUMENT 3: KICKSTARTER CAMPAIGN BLUEPRINT
# ---------------------------------------------------------------------------
def build_kickstarter_blueprint_docx(out_docx: Path, stats: Dict, assets_dir: Path):
    ks_png = assets_dir / "kickstarter_hero.png"
    s_ks = build_kickstarter_timeline_graphic(ks_png)

    doc = LaunchKitDocxBuilder()
    doc.add_image(
        ks_png,
        s_ks,
        width_inches=6.75,
        caption="First Edition (AWK) 500-Box Allocation & 30-Day Kickstarter Execution Funnel.",
    )

    doc.add_callout_banner(
        "CAMPAIGN POSITIONING — PRINT-READY FIRST EDITION, ZERO VAPORWARE",
        [
            ("Unlike concept-stage tabletop Kickstarters, GlimmerFall enters Day 1 with all 322 AWK cards illustrated, 4 Starter Decks balance-audited, Shenzhen factory dielines & OCG CMYK PDFs complete, and a live 6-world digital ecosystem.", True),
            ("Backer pledges directly fund the 500-box First Edition mass production run (scalable to 1,000 and 2,500 boxes), holographic upgrades, and Season 1 Organized Play.", False),
        ],
        bg_hex="101626",
        accent_hex="F2A900",
        title_color="F2A900",
        text_color="EBEEF5",
    )

    doc.add_section_heading("01", "500-BOX FIRST EDITION RUN ALLOCATION & SCALING MATH")
    doc.add_body_text(
        f"The initial First Edition (AWK) production order is anchored at 500 Booster Display Boxes (15,000 sealed 12-card foil packs = 180,000 total cards: 165,000 non-foil 300gsm Artpaper + 15,000 300gsm Holographic Foil) across all {stats['total']} unique cards. Factory scaling quotes are structured at 500, 1,000, and 2,500 display boxes to absorb overfunding without re-tooling delays."
    )
    doc.add_styled_table(
        headers=["Allocation Bucket", "Box Count", "Pack & Card Volume", "Primary Channel & Strategic Role"],
        rows=[
            [
                "Collector Waitlist & Core Backers",
                "300 Boxes (60%)",
                "9,000 Packs / 108,000 Cards",
                "Anchored by the live 300-box waitlist at www.glimmerfalltcg.com/shop; converts Founding Collectors in the first 48 hours.",
            ],
            [
                "LGS Bricks & Multi-Box Cases",
                "150 Boxes (30%)",
                "4,500 Packs / 54,000 Cards",
                "25 × 6-box Sanctioned Store bricks (€312 / 3,120 SEK wholesale) & Master Collector 6-box case pledges.",
            ],
            [
                "OP Events, Creators & QA Reserve",
                "50 Boxes (10%)",
                "1,500 Packs / 18,000 Cards",
                "Review kits, Season 1 /tournaments prizing, convention demos, and damaged-in-transit replacement stock.",
            ],
            [
                "MASTER FIRST EDITION RUN",
                "500 Boxes (100%)",
                "15,000 Packs / 180,000 Cards",
                "42 Master Export Cartons (12 boxes/carton); scales cleanly to 1,000 / 2,500 boxes upon stretch-goal unlock.",
            ],
        ],
        col_pcts=[24, 15, 22, 39],
        highlight_last_row=True,
    )

    doc.add_section_heading("02", "BACKER PLEDGE TIERS (STARTER DECK TO LGS BRICK)")
    doc.add_styled_table(
        headers=["Pledge Tier", "Price (USD / EUR / SEK)", "Physical & Digital Rewards", "Target Persona"],
        rows=[
            [
                "01 · Nexus Initiate (Digital)",
                "$10 / €9 / 99 SEK",
                "3 Digital AWK Packs + 300 Glimmer + First Edition Founder Badge + Season 1 Manga OST access (www.manga.glimmerfall.online).",
                "Digital TCG & 6-World RPG players",
            ],
            [
                "02 · Awakening Starter Deck",
                "$19 / €18.99 / 219 SEK",
                "1 × 40-Card Tuck-In Starter Deck (choice of GF-AWK-TD01..04) + /redeem code (+3 Digital Packs, +300 Glimmer, Solari Sleeve).",
                "New TCG players & gift buyers",
            ],
            [
                "03 · 4-Faction Starter Bundle",
                "$72 / €68 / 769 SEK",
                "All 4 Canonical Starter Decks (160 cards, 4 Holo Foils) + all 4 /redeem deck codes (+12 Digital Packs, +1,200 Glimmer).",
                "Kitchen-table pods & completionists",
            ],
            [
                "04 · Awakening Booster Box",
                "$80 / €80 Early Bird\n($99 / €95 Standard)",
                "1 × POF Shrink-Wrapped 30-Pack Booster Box (GF-AWK-BB01, 360 cards, 30 Holo Foils) + Founder Box /redeem (+15 Packs, +1,500 Glimmer, Emberwing Crest).",
                "Core TCG collectors & drafters",
            ],
            [
                "05 · Founding Collector Case",
                "$450 / €440 / 4,799 SEK",
                "1 Sealed 6-Box Case (180 packs / 2,160 cards / 180 Holo Foils) + Full 4-Starter Bundle + Founding Collector Discord role.",
                "Whale collectors & speculators",
            ],
            [
                "06 · Sanctioned LGS Retail Brick",
                "€312 / 3,120 SEK\n(Verified Retailers)",
                "6-Box Sanctioned Store Case (€52 / 520 SEK per box) + Official Store Locator listing + Release Tournament OP Promo Kit.",
                "Brick-and-mortar game stores",
            ],
        ],
        col_pcts=[22, 18, 41, 19],
    )

    doc.add_section_heading("03", "STRETCH GOALS — 322-CARD HOLOS, OP & TOURNAMENTS")
    doc.add_styled_table(
        headers=["Funding Milestone", "Stretch Goal Unlock", "Ecosystem & Backer Impact"],
        rows=[
            ["100% Base Goal (€25,000)", "500-Box AWK Print Run Locked", "Immediate greenlight for Shenzhen plating on all 322 cards, twin 72×125mm foil bags, and 4 Starter Decks."],
            ["€40,000", "Prismatic Foil Varnish Upgrade", "Upgraded high-refraction holographic stock + gloss spot accents on all 51 Epic cards across Slot 12 pulls."],
            ["€60,000", "Season 1 /tournaments Championship Pool", "Funds official prize support, seasonal leaderboards, and exclusive promo rewards on www.glimmerfalltcg.com/tournaments."],
            ["€85,000", "Founding Collector Playmat & Top-Loader", "Adds custom stitched Solari/Umbri playmat + POF-wrapped Collector Top-Loader Box add-on for Box and Case backers."],
            ["€120,000+", "Wave 2 Print Expansion (1,000+ Boxes) & LGS Kits", "Activates 1,000-box factory tier + complimentary Store Demo Kits for every Sanctioned LGS Retail Brick backer."],
        ],
        col_pcts=[22, 30, 48],
    )

    doc.add_section_heading("04", "30-DAY CAMPAIGN TIMELINE & PHASE 4 MARKETING FUNNEL")
    doc.add_bullet("Pre-Launch (Phase 4 Weeks 1–2):", "Deploy the 28-day Phase 4 content engine across TikTok, YouTube Shorts, and X using 12 timecoded 15–30s scripts. Funnel traffic to the 300-box Collector Waitlist (www.glimmerfalltcg.com/shop) and onboard members into Discord Founding Collector roles via /redeem and waitlist verification.")
    doc.add_bullet("Days 1–3 — Launch Spike:", "Email the 300-box waitlist at T+0 with 48-hour Early Bird Booster Box access (€80 / $80), trigger Discord webhook announcements, and host live Arena showmatches on www.glimmerfalltcg.com/play with 1-click deck-code sharing.")
    doc.add_bullet("Days 4–22 — Faction & Cross-World Momentum:", "Run four themed Faction Showcase intervals (Solari, Umbri, Terra, Aether) paired with cross-world Glimmer Pass quests across www.glimmerfall.online, www.manga.glimmerfall.online, www.idle.glimmerfall.online, www.crypts.glimmerfall.online, and www.jrpg.glimmerfall.online.")
    doc.add_bullet("Days 23–30 — Final 72-Hour Scarcity Push:", "Highlight remaining First Edition box allocation, publish live 322-card balance simulator win-rate snapshots, and close Sanctioned LGS Retail Brick commitments via www.glimmerfalltcg.com/stores.")

    doc.add_section_heading("05", "FULFILLMENT & SHENZHEN / EU-US LOGISTICS")
    doc.add_styled_table(
        headers=["Fulfillment Stage", "Target Window", "Operational & Quality Control Details"],
        rows=[
            ["Prepress Sign-Off & Proofs", "Campaign Close + 2 Weeks", "Toggle OCG dielines OFF on robot-verified 300 DPI CMYK PDFs; approve DHL air-express physical sample kit in Sweden."],
            ["Mass Production (Shenzhen)", "Weeks 3–7 Post-Close", "Print 165k regular + 15k holo cards (or scaled 1,000/2,500-box tier), 12-card anti-duplicate collation, POF shrink-wrap all boxes."],
            ["Export Palletization", "Week 8", "12 boxes/carton (42 cartons per 500 boxes), ISPM-15 pallets, corner boards, PET straps, 5+ LLDPE stretch-wrap layers, HS 9504904000."],
            ["DDP Freight & Backer Delivery", "Weeks 9–12", "DDP ocean/air freight to Sweden/EU hub + US/UK fulfillment depots; tracked parcel dispatch + instant digital /redeem code activation."],
        ],
        col_pcts=[25, 22, 53],
    )

    doc.save(
        out_docx,
        header_text="GLIMMERFALL TCG — KICKSTARTER CAMPAIGN BLUEPRINT  •  FIRST EDITION (AWK)",
        footer_text="www.glimmerfalltcg.com  •  500-Box First Edition Run  •  www.glimmerfall.online  •  HS 9504904000",
    )


def validate_docx(docx_path: Path) -> Dict:
    if not docx_path.exists() or docx_path.stat().st_size == 0:
        raise RuntimeError(f"Missing or empty .docx file: {docx_path}")
    if not zipfile.is_zipfile(docx_path):
        raise RuntimeError(f"Not a valid ZIP/OOXML container: {docx_path}")

    required_parts = {
        "[Content_Types].xml",
        "_rels/.rels",
        "word/_rels/document.xml.rels",
        "word/styles.xml",
        "word/header1.xml",
        "word/footer1.xml",
        "word/document.xml",
    }
    with zipfile.ZipFile(docx_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"Corrupt zip member {bad} in {docx_path}")
        names = set(zf.namelist())
        missing = required_parts - names
        if missing:
            raise RuntimeError(f"Missing OOXML parts in {docx_path}: {sorted(missing)}")
        media = [n for n in names if n.startswith("word/media/")]
        if not media:
            raise RuntimeError(f"No embedded media images in {docx_path}")

        for xml_part in ["[Content_Types].xml", "word/document.xml", "word/header1.xml", "word/footer1.xml"]:
            ET.fromstring(zf.read(xml_part))

        doc_root = ET.fromstring(zf.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        text_chunks = [el.text for el in doc_root.findall(".//w:t", ns) if el.text]
        extracted = " ".join(text_chunks).strip()
        if len(extracted) < 500:
            raise RuntimeError(f"Extracted text too short ({len(extracted)} chars) in {docx_path}")
        if "github.com" in extracted.lower():
            raise RuntimeError(f"Privacy violation: GitHub URL detected in {docx_path}")

    return {
        "file": str(docx_path),
        "size_bytes": docx_path.stat().st_size,
        "media_count": len(media),
        "extracted_chars": len(extracted),
    }


def main():
    stats = compute_card_stats()
    TMP_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    KITS_DIR.mkdir(parents=True, exist_ok=True)

    outputs = [
        (KITS_DIR / "GlimmerFall_Press_Kit_OnePager.docx", lambda p: build_press_kit_docx(p, stats, TMP_ASSETS_DIR)),
        (KITS_DIR / "GlimmerFall_LGS_Wholesale_Pitch_Kit.docx", lambda p: build_lgs_wholesale_kit_docx(p, TMP_ASSETS_DIR)),
        (KITS_DIR / "GlimmerFall_Kickstarter_Campaign_Blueprint.docx", lambda p: build_kickstarter_blueprint_docx(p, stats, TMP_ASSETS_DIR)),
    ]

    try:
        for out_path, builder_fn in outputs:
            builder_fn(out_path)
            report = validate_docx(out_path)
            print(
                f"[DOCX OK] {out_path.name}: {report['size_bytes']:,} bytes, "
                f"{report['media_count']} PNGs, {report['extracted_chars']:,} extracted chars"
            )
    finally:
        shutil.rmtree(TMP_ASSETS_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
