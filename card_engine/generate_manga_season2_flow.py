#!/usr/bin/env python3
"""
GlimmerFall Manga Season 2 (Chapters 11–23) — Google Flow Prompt Exporter &
Official Google Imagen 3 / Gemini API Batch Generator + Vercel Blob Uploader.

Usage:
  1. Export clean Google Flow (labs.google/flow) copy-paste prompt sheets:
       python3 card_engine/generate_manga_season2_flow.py --export-flow-prompts

  2. Generate upright 9:16 manga pages directly via Google's Imagen 3 API
     (same underlying image engine as Google Flow) and optionally upload to Vercel Blob:
       export GEMINI_API_KEY="AIza..."
       python3 card_engine/generate_manga_season2_flow.py --generate-api --chapter 11 --pages 4
       python3 card_engine/generate_manga_season2_flow.py --generate-api --chapter 11 --pages 4 --upload
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

STYLE_LOCK = (
    "high-fantasy aether-punk Japanese seinen manga illustration, crisp inked linework, "
    "dramatic cel-shading with volumetric lighting, rich obsidian shadows with sun-gold, "
    "violet, emerald, and cyan rim highlights, cinematic upright composition, "
    "no text, no speech bubbles, no letters, no logos, no watermarks"
)

SEASON_2_CHAPTERS = [
    {
        "number": 11,
        "id": "ch-11",
        "title": "Ashes of the Convergence",
        "subtitle": "Season 2 Premiere • Beneath the Four Plates",
        "factionFocus": "solari",
        "builtInOstId": "ost-solari-dawn",
        "featuredCards": ["Emberwing Courier", "Sunspire Armory", "Solari Vanguard", "Luminous Guide", "Dawnblade Templar"],
        "scenes": [
            "Wide establishing manga splash of Haloed Bastion's golden sky-bridges trembling as a molten crimson chasm splits open beneath the floating island",
            "Emberwing Courier diving on an ember-feathered gryphon into rising furnace smoke and glowing brass gears",
            "Solari Vanguard gripping a radiant halberd on the edge of the burning sky-dock watching ash fall over the banners",
            "Colossal molten brass blacksmith giant Ignis emerging from subterranean magma lifting a runic sun-anvil hammer",
        ],
        "flow_video_prompt": "Slow dramatic camera push-in through rising golden embers and forge smoke as a colossal molten brass blacksmith giant Ignis lifts a glowing runic anvil-hammer, dark-fantasy anime cinema, 24fps",
    },
    {
        "number": 12,
        "id": "ch-12",
        "title": "The Sunken Sunforge",
        "subtitle": "Act I • Hammer of the First Dawn",
        "factionFocus": "solari",
        "builtInOstId": "ost-warzone",
        "featuredCards": ["Sunfire Colossus", "Radiant Shield", "Emberwing Courier", "Zenith Inquisitor", "Solar Flare"],
        "scenes": [
            "Solari Vanguard and Dawnblade Templar descending suspended iron catwalks inside a colossal subterranean magma cathedral",
            "Solar Lancers charging across a molten bridge with blazing spears while sparks shower the dark steel",
            "Emberwing Courier executing a supersonic diagonal dive deflecting a towering wave of furnace fire",
            "Graveglass Oracle stepping through a hovering violet mirror-tear in the smoke with glowing pale eyes",
        ],
        "flow_video_prompt": "High-speed anime tracking shot following a winged golden courier diving between swinging brass pendulums inside a subterranean magma cathedral, bursts of ember particles",
    },
    {
        "number": 13,
        "id": "ch-13",
        "title": "The Forgemaster's Bargain",
        "subtitle": "Act II • Steel Tempered in Truth",
        "factionFocus": "terra",
        "builtInOstId": "ost-sanctuary",
        "featuredCards": ["Gaia, The World-Soul", "Granite Behemoth", "Rootbound Mystic", "Forest Warden", "Wildshape Surge"],
        "scenes": [
            "Forest Warden slamming an emerald staff into molten stone as glowing verdant roots erupt to cool the forge",
            "Steam billowing around Ignis's giant brass anvil wrapped in luminous golden-green vines",
            "Holographic runic diagram hovering between Ignis and Graveglass Oracle showing three ancient cosmic locks",
            "Distant towering violet eclipse beam piercing the clouds above the obsidian Umbri continent",
        ],
        "flow_video_prompt": "Lush glowing emerald roots erupting from dark stone floor, cooling red-hot magma into obsidian steam, camera tilting upward to reveal a distant violet eclipse pillar piercing the clouds",
    },
    {
        "number": 14,
        "id": "ch-14",
        "title": "Shattered Court of the Ossuary",
        "subtitle": "Act III • Whispers in the Mirror-Crypt",
        "factionFocus": "umbri",
        "builtInOstId": "ost-umbri-graveglass",
        "featuredCards": ["Graveglass Oracle", "The Nightfall King", "Umbral Assassin", "Borrowed Face", "Void Gate"],
        "scenes": [
            "Floating gothic cathedral of giant obsidian mirrors suspended over a purple mist abyss",
            "Graveglass Oracle and Umbral Assassin standing back-to-back surrounded by glowing mirror-clones",
            "Lady Vespera, regal shadow matriarch in obsidian lace, stepping smoothly out of a fractured mirror pane",
            "Umbral Assassin shattering a giant mirror to reveal The Nightfall King bound in violet glass chains",
        ],
        "flow_video_prompt": "Eerie slow orbital camera inside a hall of shattered floating black mirrors, violet mist swirling on the floor as a regal shadow matriarch steps out of a mirror pane",
    },
    {
        "number": 15,
        "id": "ch-15",
        "title": "The Crownless King",
        "subtitle": "Act IV • Enemy of My Enemy",
        "factionFocus": "umbri",
        "builtInOstId": "ost-ch09-abyss",
        "featuredCards": ["The Nightfall King", "Eclipse Ritual", "Duskblade Fiend", "Shadow Cloak", "Unmake"],
        "scenes": [
            "Close-up of The Nightfall King's glowing violet eyes igniting as Graveglass Oracle unlocks his obsidian shackles",
            "Solari golden flame from Emberwing Courier spiraling together with The Nightfall King's dark eclipse slash",
            "Lady Vespera's mirror-throne exploding into thousands of glittering amethyst glass shards",
            "A single glowing violet rune cracking open in the Ossuary floor as Lock Two shatters",
        ],
        "flow_video_prompt": "Dramatic anime action shot of obsidian chains exploding into glowing purple glass dust as golden fire and dark shadow spiral together into a massive shockwave",
    },
    {
        "number": 16,
        "id": "ch-16",
        "title": "The Astral Rift Vault",
        "subtitle": "Act V • Where Time Flows Backwards",
        "factionFocus": "aether",
        "builtInOstId": "ost-aether-singularity",
        "featuredCards": ["Reality Fracture", "Nexus Weaver", "Chronomancer Sage", "Phasewing Drake", "Mirrorgate"],
        "scenes": [
            "Phasewing Drakes soaring past inverted floating crystal spires where luminous waterfalls flow upward into space",
            "Archon Kaelen, silver-robed Rift-Binder, standing before a colossal rotating cyan astrolabe gate",
            "Chronomancer Sage frozen mid-spell inside a crystalline time-bubble as Aether lightning crackles",
            "The Astral Vault splitting along four glowing glass-like fault lines into parallel realities",
        ],
        "flow_video_prompt": "Cinematic slow-motion shot of glowing cyan crystal rings rotating in deep space while upward-falling luminous water droplets freeze mid-air as a Reality Fracture cracks across the screen",
    },
    {
        "number": 17,
        "id": "ch-17",
        "title": "Four Fractured Futures",
        "subtitle": "Act VI • What Could Have Been",
        "factionFocus": "nexus",
        "builtInOstId": "ost-nexus-overture",
        "featuredCards": ["Refracted Fate", "Astral Cartographer", "Voltage Savant", "Prism Courier", "Flowbook"],
        "scenes": [
            "Four-quadrant split vision of contrasting faction realms—blazing gold empire, silent violet ruins, primal emerald titan, cyan clockwork void",
            "Astral Cartographer opening the glowing Flowbook as golden constellation lines map hidden seams in reality",
            "Prism Courier streaking at light speed through shimmering glass walls between timelines",
            "All four heroes shattering their timeline illusions simultaneously in a blinding sunburst",
        ],
        "flow_video_prompt": "Kaleidoscopic glass-shatter transition through four distinct color palettes (gold, violet, emerald, cyan) collapsing into a single blinding white-gold flash of unity",
    },
    {
        "number": 18,
        "id": "ch-18",
        "title": "Duel of the Rift-Binders",
        "subtitle": "Act VII • The Third Lock Breaks",
        "factionFocus": "aether",
        "builtInOstId": "ost-duel",
        "featuredCards": ["Counter Pulse", "Aether Sphinx", "Nexus Weaver", "Singularity Engine", "Starlight Sovereign"],
        "scenes": [
            "Nexus Weaver and Archon Kaelen suspended on shattered crystal slabs hurling intersecting cyan and indigo laser beams",
            "Aether Sphinx manifesting behind Nexus Weaver to reflect a rotating cross-beam with Counter Pulse",
            "Archon Kaelen dissolving into starlight to trigger the glowing astrolabe fail-safe",
            "A colossal obsidian-and-gold crowned silhouette rising from a roaring black-and-gold vortex",
        ],
        "flow_video_prompt": "Epic anime magic clash as twin cyan and violet energy beams collide in mid-air, shattering floating runes while a massive golden-obsidian crown rises from a vortex below",
    },
    {
        "number": 19,
        "id": "ch-19",
        "title": "Awakening of the Nexus Sovereign",
        "subtitle": "Act VIII • The Architect of the Fracture",
        "factionFocus": "nexus",
        "builtInOstId": "ost-finale",
        "featuredCards": ["Reality Fracture", "Astral Convergence", "Tectonic Colossus", "Sunfire Colossus", "Void Leviathan"],
        "scenes": [
            "Towering four-winged obsidian-and-gold deity hovering dead-center above four floating fantasy continents",
            "Islands and ruins lifting through storm clouds into a spiraling celestial Convergence Citadel",
            "Gaia, The World-Soul rising in colossal emerald-and-gold majesty beside Ignis and The Nightfall King",
            "All four faction banners illuminated in the storm as heroes look up at the sky-citadel",
        ],
        "flow_video_prompt": "Sweeping aerial camera pulling back from a colossal floating golden-obsidian Sovereign with four glowing faction halos (gold, violet, emerald, cyan) as islands lift through storm clouds",
    },
    {
        "number": 20,
        "id": "ch-20",
        "title": "March on the Convergence Citadel",
        "subtitle": "Act IX • Four Banners, One Sky",
        "factionFocus": "terra",
        "builtInOstId": "ost-colossus",
        "featuredCards": ["Tectonic Colossus", "Gaia, The World-Soul", "Aurora Marshal", "Haloed Bastion", "Stampede"],
        "scenes": [
            "Solari golden sky-galleons, Terra stone colossi, Umbri shadow-skiffs, and Aether drakes charging along a sky-bridge of light",
            "Dawnblade Templar and Forest Warden cleaving through Obsidian Juggernauts at the citadel outer gate",
            "Emberwing Courier diving ahead of the fleet leaving a blazing arc of sun-gold sparks",
            "Four core heroes breaching the towering golden-obsidian Sanctum doors",
        ],
        "flow_video_prompt": "Dynamic sweeping battle shot of four-faction airships and ember-winged riders charging through golden clouds toward a colossal glowing sky-fortress",
    },
    {
        "number": 21,
        "id": "ch-21",
        "title": "Fourfold Resonance",
        "subtitle": "Act X • Prism, Blight, Molten, Void",
        "factionFocus": "nexus",
        "builtInOstId": "ost-warzone",
        "featuredCards": ["Solar Flare", "Voidling", "Primeval Direwolf", "Phasewing Drake", "Zenith Inquisitor"],
        "scenes": [
            "The Nexus Sovereign floating in the Sanctum surrounded by four rotating elemental shield rings",
            "Emberwing Courier and Nexus Weaver combining Solari flame and Aether light into a blinding Prism Nova",
            "Graveglass Oracle and Forest Warden unleashing Blight Bloom vines and shadow-mist",
            "All four elemental streams colliding into the Sovereign as its ornate obsidian-gold mask cracks in half",
        ],
        "flow_video_prompt": "Four distinct streams of elemental light (gold, cyan, emerald, violet) spiraling together into a blinding supernova impact that cracks an ornate obsidian-gold mask in slow motion",
    },
    {
        "number": 22,
        "id": "ch-22",
        "title": "Heart of the First Awakening",
        "subtitle": "Act XI • Memory of the Broken Sky",
        "factionFocus": "solari",
        "builtInOstId": "ost-sanctuary",
        "featuredCards": ["Luminous Guide", "Emberwing Courier", "Gaia, The World-Soul", "Graveglass Oracle", "Nexus Weaver"],
        "scenes": [
            "Floating golden memory-shards revealing an ancient united continent beneath an approaching cosmic shadow",
            "Weary celestial guardian standing amidst crumbling starlight holding back the outer void alone",
            "Emberwing Courier and Luminous Guide extending glowing hands to share the radiant burden",
            "Beyond the starry horizon, a distant silver-and-crimson ring of uncharted floating islands pulsing in space",
        ],
        "flow_video_prompt": "Gentle emotional slow-motion scene as floating golden memory shards swirl around two outstretched hands, obsidian armor dissolving into warm starlight that drifts toward the cosmos",
    },
    {
        "number": 23,
        "id": "ch-23",
        "title": "Beyond the Fractured Horizon",
        "subtitle": "Season 2 Finale • Dawn of the Second Age",
        "factionFocus": "nexus",
        "builtInOstId": "ost-finale",
        "featuredCards": ["Astral Convergence", "Emberwing Courier", "Nexus Weaver", "The Nightfall King", "Reality Fracture"],
        "scenes": [
            "Four healed floating continents orbiting a radiant golden Grand Nexus Spire under a clear sunrise sky",
            "Ignis hammering bright starlight steel at the restored Sunforge while Gaia's golden blossoms cover the canyons",
            "Nexus Weaver unveiling the Grand Tournament Colosseum glowing with all four faction banners",
            "Emberwing Courier soaring past the outer cloud-wall toward a vast uncharted silver-and-crimson horizon",
        ],
        "flow_video_prompt": "Breathtaking sunrise anime finale shot pulling back as Emberwing Courier flies out of the golden Nexus clouds into a vast uncharted cosmic horizon filled with mysterious shimmering sky-islands",
    },
]


def export_flow_prompts(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "season2_flow_manifest.json"
    manifest_path.write_text(json.dumps(SEASON_2_CHAPTERS, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# Google Flow Prompt Pack — GlimmerFall Manga Season 2 (Chapters 11–23)",
        "",
        "Paste these prompts directly into **Google Flow** (`labs.google/flow`) using **Imagen 3** (9:16 still manga pages) and **Veo** (16:9 animated motion panels).",
        "",
    ]
    for ch in SEASON_2_CHAPTERS:
        md_lines.append(f"## Chapter {ch['number']}: {ch['title']} (`{ch['id']}`)")
        md_lines.append(f"*{ch['subtitle']}* — Faction Focus: `{ch['factionFocus']}`")
        md_lines.append("")
        md_lines.append("### Still Manga Pages (9:16)")
        for idx, scene in enumerate(ch["scenes"], start=1):
            md_lines.append(f"- **Page {idx:03d}:** `{scene}, {STYLE_LOCK}`")
        md_lines.append("")
        md_lines.append("### Google Flow Veo Motion Clip (16:9, 8s)")
        md_lines.append(f"- **Veo Prompt:** `{ch['flow_video_prompt']}`")
        md_lines.append("")

    pack_path = out_dir / "GOOGLE_FLOW_PROMPTS_CH11_23.md"
    pack_path.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Exported Google Flow manifest -> {manifest_path}")
    print(f"Exported Google Flow prompt pack -> {pack_path}")


def generate_imagen_page(api_key: str, prompt: str, aspect_ratio: str = "9:16") -> bytes:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict?key={api_key}"
    payload = {
        "instances": [{"prompt": prompt}],
        "parameters": {"sampleCount": 1, "aspectRatio": aspect_ratio, "outputMimeType": "image/jpeg"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    b64 = data["predictions"][0]["bytesBase64Encoded"]
    return base64.b64decode(b64)


def upload_to_blob(blob_token: str, pathname: str, img_bytes: bytes) -> str:
    url = f"https://blob.vercel-storage.com/{pathname}"
    req = urllib.request.Request(
        url,
        data=img_bytes,
        headers={
            "Authorization": f"Bearer {blob_token}",
            "x-api-version": "7",
            "x-add-random-suffix": "0",
            "x-content-type": "image/jpeg",
            "User-Agent": "vercel-blob-sdk/0.27.1",
        },
        method="PUT",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    return res["url"]


def main() -> int:
    parser = argparse.ArgumentParser(description="GlimmerFall Manga Season 2 Google Flow & Imagen 3 Generator")
    parser.add_argument("--export-flow-prompts", action="store_true", help="Export Google Flow prompt sheets & JSON manifest")
    parser.add_argument("--generate-api", action="store_true", help="Generate still manga pages via Google Imagen 3 API")
    parser.add_argument("--chapter", type=int, help="Chapter number (11–23) to generate")
    parser.add_argument("--pages", type=int, default=4, help="Number of pages per chapter to generate (default: 4)")
    parser.add_argument("--upload", action="store_true", help="Upload generated pages to Vercel Blob (requires BLOB_READ_WRITE_TOKEN)")
    parser.add_argument("--out-dir", type=Path, default=Path("/tmp/glimmerfall_manga_s2"), help="Output directory (defaults to /tmp)")
    args = parser.parse_args()

    if args.export_flow_prompts or not args.generate_api:
        export_flow_prompts(Path("launch_kit/manga_season2_flow"))

    if args.generate_api:
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            print("ERROR: Set GEMINI_API_KEY (from Google AI Studio) before running --generate-api.", file=sys.stderr)
            return 1
        blob_token = os.environ.get("BLOB_READ_WRITE_TOKEN", "").strip()
        if args.upload and not blob_token:
            print("ERROR: Set BLOB_READ_WRITE_TOKEN to upload pages to Vercel Blob.", file=sys.stderr)
            return 1

        targets = [c for c in SEASON_2_CHAPTERS if args.chapter is None or c["number"] == args.chapter]
        if not targets:
            print(f"ERROR: Chapter {args.chapter} not found (valid: 11–23).", file=sys.stderr)
            return 1

        for ch in targets:
            ch_dir = args.out_dir / ch["id"]
            ch_dir.mkdir(parents=True, exist_ok=True)
            scenes = ch["scenes"][: args.pages]
            for idx, scene in enumerate(scenes, start=1):
                prompt = f"{scene}, {STYLE_LOCK}"
                print(f"[{ch['id']}] Generating page {idx:03d}/{len(scenes):03d} via Imagen 3...")
                try:
                    jpg_bytes = generate_imagen_page(api_key, prompt)
                except urllib.error.HTTPError as exc:
                    print(f"  HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')}", file=sys.stderr)
                    return 1
                out_file = ch_dir / f"{idx:03d}.jpg"
                out_file.write_bytes(jpg_bytes)
                print(f"  Saved {out_file} ({len(jpg_bytes):,} bytes)")
                if args.upload:
                    blob_url = upload_to_blob(blob_token, f"manga/{ch['id']}/{idx:03d}.jpg", jpg_bytes)
                    print(f"  Uploaded -> {blob_url}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
