import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import CollectorWaitlistBanner from "@/components/CollectorWaitlistBanner";
import {
  Sparkles,
  ExternalLink,
  MousePointer2,
  Smartphone,
  Gamepad2,
  X,
  ChevronRight,
  ArrowLeft,
  Volume2,
  VolumeX,
  Compass,
} from "lucide-react";

export const UNIVERSE_ASSETS = {
  logo: "/glimmerfall-logo-256.png",
  logoFallback:
    "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/logos/glimmerfall-logo-256.png",
  backdrop:
    "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/static/hero_bg-LEXvPiF25DW4GwYAIML7yqFaTveuiz.png",
  emberwingCard:
    "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/awk-cards/AWK_011_trim.webp",
  emberwingArt:
    "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/awk-art/AWK_011_art.webp",
  mangaPanels: [
    "https://uviycqegnbsx1wu2.public.blob.vercel-storage.com/manga/ch-01/001.jpg",
    "https://uviycqegnbsx1wu2.public.blob.vercel-storage.com/manga/ch-01/002.jpg",
  ],
  factions: [
    { name: "Solari", src: "/solari_nobg.png" },
    { name: "Umbri", src: "/umbri_nobg.png" },
    { name: "Terra", src: "/terra_nobg.png" },
    { name: "Aether", src: "/aether_nobg.png" },
  ],
};

export const UNIVERSE_SITES = [
  {
    id: "tcg",
    label: "GlimmerFall TCG",
    tag: "TCG & STORE",
    badge: "✦ HOLO FOIL",
    accent: "#F2A900",
    visualType: "foil-card",
    thumb:
      "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/awk-cards/AWK_011_trim.webp",
    thumbBg:
      "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/awk-art/AWK_011_art.webp",
    url: "https://www.glimmerfalltcg.com",
    description:
      "Tactical digital Battle Arena, 322-card First Edition Oracle, Deck Builder, and physical Collector Store.",
    equipmentDesc:
      "Mouse & Keyboard drag-and-drop Arena board, hover card zoom, and wide Deck Builder.",
    touchDesc:
      "Touch-first Arena card controls and mobile thumb navigation bar.",
  },
  {
    id: "mmorpg",
    label: "GlimmerFall Online",
    tag: "2D MMORPG",
    badge: "24 ZONES · PVP",
    accent: "#38BDF8",
    visualType: "art",
    thumb:
      "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/awk-art/AWK_001_art.webp",
    hoverThumb: "/previews/mmorpg.webp",
    url: "https://www.glimmerfall.online",
    description:
      "Explore 24 World Atlas zones, conquer Mythic Keystone Crypts, and battle in 3v3 Outpost Sieges.",
    equipmentDesc:
      "Mouse & Keyboard hotbars. Hides all on-screen Touch D-Pads.",
    touchDesc:
      "On-screen Touch D-Pad thumbstick with mobile Sprint, Target & Harvest buttons.",
  },
  {
    id: "manga",
    label: "GlimmerFall Manga",
    tag: "SEASON 1 MANGA",
    badge: "CH.01–10",
    accent: "#C084FC",
    visualType: "manga",
    thumb:
      "https://uviycqegnbsx1wu2.public.blob.vercel-storage.com/manga/ch-01/001.jpg",
    thumbSecondary:
      "https://uviycqegnbsx1wu2.public.blob.vercel-storage.com/manga/ch-01/002.jpg",
    url: "https://www.manga.glimmerfall.online",
    description:
      "Read the canonical 10-chapter Season 1 story arc with synchronized official soundtrack.",
    equipmentDesc:
      "Keyboard Left/Right arrow navigation & desktop wide-page reader view.",
    touchDesc:
      "Touch-friendly swipe & vertical scroll optimized for tablets and phones.",
  },
  {
    id: "idle",
    label: "GlimmerFall Idle",
    tag: "IDLE RPG",
    badge: "LV.99 SQUADS",
    accent: "#22E07B",
    visualType: "art",
    thumb:
      "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/awk-art/AWK_055_art.webp",
    hoverThumb: "/previews/idle.webp",
    url: "https://www.idle.glimmerfall.online",
    description:
      "Command 4-faction squads, level 7 canonical skills to 99, and harvest Glimmer across the Fractured Nexus.",
    equipmentDesc:
      "Mouse & Keyboard hotkeys. Hides mobile touch chrome for a clean desktop HUD.",
    touchDesc:
      "Touchscreen tap controls optimized for iPad and mobile play.",
  },
  {
    id: "crypts",
    label: "GlimmerFall: Crypts",
    tag: "ROGUELIKE",
    badge: "TWIN-STICK",
    accent: "#F59E0B",
    visualType: "art",
    thumb:
      "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/awk-art/AWK_030_art.webp",
    hoverThumb: "/previews/crypts.webp",
    url: "https://www.crypts.glimmerfall.online",
    description:
      "A twin-stick roguelike dungeon crawler featuring procedural exploration, diverse champions, and fast-paced combat.",
    equipmentDesc:
      "Mouse & Keyboard (WASD + Arrows/Mouse). Completely hides on-screen Touch D-Pads.",
    touchDesc:
      "On-screen Dual Virtual Sticks with thumb Rite, Flash & Bomb buttons.",
  },
  {
    id: "jrpg",
    label: "GlimmerFall Chronicles",
    tag: "FF-STYLE JRPG",
    badge: "CTB · 10 CH.",
    accent: "#06B6D4",
    visualType: "art",
    thumb:
      "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/awk-art/AWK_084_art.webp",
    hoverThumb: "/previews/jrpg.webp",
    url: "https://www.jrpg.glimmerfall.online",
    description:
      "Classic turn-based CTB combat, 10 canonical chapters, faction combo chains, and 322 collectible card sockets.",
    equipmentDesc:
      "Keyboard movement & mouse-driven menus. Hides on-screen Touch D-Pad.",
    touchDesc:
      "On-screen Touch D-Pad & tap-to-target tactical menus.",
  },
  {
    id: "wiki",
    label: "GlimmerFall Wiki",
    tag: "WIKI & CODEX",
    badge: "CODEX · LORE",
    accent: "#F4E3B8",
    visualType: "art",
    thumb: "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/static/codex-plate.jpg",
    url: "https://wiki.glimmerfall.online",
    description:
      "Official universe encyclopedia & Codex: Covenants, 151 Entity dossiers, 322-card Oracle, Manga archive, and Master Realm OST.",
    equipmentDesc:
      "Desktop multi-column Codex layout, instant Ctrl+K search palette, and full Oracle filter tables.",
    touchDesc:
      "Slide-out mobile Codex navigation, tap-to-search palette, and responsive lore dossiers.",
  },
  {
    id: "tactics",
    label: "GlimmerFall: Tactics",
    tag: "AUTO-BATTLER",
    badge: "SIEGE · 8 WORLDS",
    accent: "#EC4899",
    visualType: "art",
    thumb:
      "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/awk-art/AWK_024_art.webp",
    url: "https://glimmerfall-tactics.web.app",
    description:
      "Tactical 6x4 Grid Auto-Battler & Covenant Siege Strategy featuring all 322 canonical cards and 8 Hyper Rare Bosses.",
    equipmentDesc:
      "Drag-and-drop 6x4 tactical grid, hover card inspect, and keyboard hotkeys (D, F, E, Space, 1-3).",
    touchDesc:
      "Tap-to-select & tap-tile deployment with thumb Flash Intervention bar.",
  },
];

// Symmetric 3 - 2 - 3 Twin-Chevron (^ top row, Wiki & Tactics keystones, v bottom row):
// Top ^ : [mmorpg (wing), tcg (peak ^), manga (wing)]
// Mid   : [wiki (left keystone), (Golden Nexus Gem), tactics (right keystone)]
// Bot v : [idle (wing), crypts (valley v), jrpg (wing)]
export const TWIN_CHEVRON_LAYOUT = [
  { id: "mmorpg", slotClass: "gfp-slot-up-wing gfp-r1c1" },
  { id: "tcg", slotClass: "gfp-slot-up-peak gfp-r1c2" },
  { id: "manga", slotClass: "gfp-slot-up-wing gfp-r1c3" },
  { id: "wiki", slotClass: "gfp-slot-center gfp-r2c1" },
  { id: "tactics", slotClass: "gfp-slot-center gfp-r2c3" },
  { id: "idle", slotClass: "gfp-slot-down-wing gfp-r3c1" },
  { id: "crypts", slotClass: "gfp-slot-down-valley gfp-r3c2" },
  { id: "jrpg", slotClass: "gfp-slot-down-wing gfp-r3c3" },
];

export const TWIN_CHEVRON_CSS = `
  @keyframes gfpHoloRainbow {
    0%, 100% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
  }
  @keyframes gfpHoloGlint {
    0% { transform: translateX(-140%) skewX(-18deg); opacity: 0; }
    20% { opacity: 0.9; }
    55% { transform: translateX(220%) skewX(-18deg); opacity: 0; }
    100% { transform: translateX(220%) skewX(-18deg); opacity: 0; }
  }
  .gfp-chevron-stage {
    position: relative;
    width: 100%;
    max-width: 740px;
    margin: 0 auto;
    padding: 14px 2px 16px;
  }
  .gfp-chevron-lines {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 0;
  }
  .gfp-chevron-center-gem {
    position: absolute;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    width: 24px;
    height: 24px;
    border-radius: 999px;
    border: 1px solid rgba(242, 169, 0, 0.55);
    background: radial-gradient(circle, rgba(242, 169, 0, 0.30) 0%, rgba(7, 8, 13, 0.95) 75%);
    color: #F2A900;
    font-size: 11px;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 0 18px rgba(242, 169, 0, 0.45);
    pointer-events: none;
    z-index: 1;
  }
  .gfp-chevron-grid {
    position: relative;
    z-index: 2;
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    column-gap: 12px;
    row-gap: 12px;
    align-items: stretch;
  }
  .gfp-r1c1 { grid-area: 1 / 1; }
  .gfp-r1c2 { grid-area: 1 / 2; }
  .gfp-r1c3 { grid-area: 1 / 3; }
  .gfp-r2c1 { grid-area: 2 / 1; }
  .gfp-r2c2 { grid-area: 2 / 2; }
  .gfp-r2c3 { grid-area: 2 / 3; }
  .gfp-r3c1 { grid-area: 3 / 1; }
  .gfp-r3c2 { grid-area: 3 / 2; }
  .gfp-r3c3 { grid-area: 3 / 3; }
  .gfp-slot-up-peak { transform: translateY(-12px); }
  .gfp-slot-up-wing { transform: translateY(10px); }
  .gfp-slot-center { margin: -8px 0; }
  .gfp-slot-down-wing { transform: translateY(-10px); }
  .gfp-slot-down-valley { transform: translateY(12px); }
  .gfp-world-card.is-wiki {
    border-color: rgba(244, 227, 184, 0.42);
    background: linear-gradient(180deg, rgba(212, 178, 115, 0.12), rgba(11, 14, 23, 0.93));
  }

  .gfp-world-card {
    display: flex;
    flex-direction: column;
    width: 100%;
    height: 100%;
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.13);
    background: rgba(11, 14, 23, 0.88);
    overflow: hidden;
    text-decoration: none;
    color: #f8fafc;
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.55);
    transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
  }
  .gfp-world-card:hover {
    transform: translateY(-3px) scale(1.02);
    border-color: rgba(242, 169, 0, 0.72);
    box-shadow: 0 14px 30px rgba(0, 0, 0, 0.72), 0 0 22px rgba(242, 169, 0, 0.24);
  }
  .gfp-world-card.is-active {
    border-color: rgba(242, 169, 0, 0.85);
    background: linear-gradient(180deg, rgba(242, 169, 0, 0.14), rgba(11, 14, 23, 0.94));
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.65), 0 0 24px rgba(242, 169, 0, 0.28);
  }
  .gfp-art-box {
    position: relative;
    width: 100%;
    height: 88px;
    overflow: hidden;
    background: #070910;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  }
  .gfp-art-img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center 22%;
    display: block;
    transform: rotate(0deg);
    transition: opacity 0.32s ease, transform 0.35s ease;
  }
  .gfp-art-hover {
    position: absolute;
    inset: 0;
    object-position: center center;
    opacity: 0;
    z-index: 1;
    transform: rotate(0deg);
  }
  .gfp-world-card:hover .gfp-art-img,
  .gfp-world-card:focus-visible .gfp-art-img,
  .group:hover .gfp-art-img,
  .gfp-art-box:hover .gfp-art-img {
    transform: scale(1.04) rotate(0deg);
  }
  .gfp-world-card:hover .gfp-art-base,
  .gfp-world-card:focus-visible .gfp-art-base,
  .group:hover .gfp-art-base,
  .gfp-art-box:hover .gfp-art-base {
    opacity: 0;
  }
  .gfp-world-card:hover .gfp-art-hover,
  .gfp-world-card:focus-visible .gfp-art-hover,
  .group:hover .gfp-art-hover,
  .gfp-art-box:hover .gfp-art-hover {
    opacity: 1;
    transform: scale(1.03) rotate(0deg);
  }
  .gfp-art-vignette {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background: linear-gradient(to top, rgba(8, 10, 18, 0.78) 0%, rgba(8, 10, 18, 0.08) 55%, rgba(8, 10, 18, 0.22) 100%);
  }
  .gfp-art-badge {
    position: absolute;
    right: 6px;
    bottom: 5px;
    z-index: 4;
    padding: 1.5px 6px;
    border-radius: 999px;
    background: rgba(7, 8, 13, 0.82);
    border: 1px solid rgba(255, 255, 255, 0.18);
    font-size: 8.5px;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #f8fafc;
    white-space: nowrap;
  }
  /* Upright Scaled Emberwing Hawk Foil Card */
  .gfp-foil-stage {
    position: relative;
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    background: radial-gradient(circle at 50% 45%, rgba(242, 169, 0, 0.34), rgba(8, 10, 18, 0.96) 74%);
  }
  .gfp-foil-backdrop {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center 28%;
    filter: blur(5px) saturate(1.3) brightness(0.48);
    transform: scale(1.15);
  }
  .gfp-holo-card {
    position: relative;
    z-index: 2;
    height: 80px;
    width: 57px;
    border-radius: 5px;
    overflow: hidden;
    border: 1px solid rgba(255, 226, 138, 0.92);
    box-shadow: 0 6px 16px rgba(0, 0, 0, 0.8), 0 0 16px rgba(242, 169, 0, 0.5);
    transform: rotate(0deg);
    flex-shrink: 0;
  }
  .gfp-holo-card img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }
  .gfp-holo-rainbow {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background: linear-gradient(
      125deg,
      rgba(255, 70, 150, 0.0) 10%,
      rgba(255, 90, 170, 0.52) 26%,
      rgba(255, 222, 89, 0.56) 42%,
      rgba(72, 245, 198, 0.52) 58%,
      rgba(96, 165, 255, 0.54) 74%,
      rgba(196, 115, 255, 0.46) 86%,
      rgba(255, 70, 150, 0.0) 96%
    );
    background-size: 240% 240%;
    mix-blend-mode: color-dodge;
     opacity: 0.82;
    animation: gfpHoloRainbow 3.6s ease-in-out infinite;
  }
  .gfp-holo-glint {
    position: absolute;
    top: -15%;
    bottom: -15%;
    width: 52%;
    pointer-events: none;
    background: linear-gradient(
      90deg,
      rgba(255, 255, 255, 0) 0%,
      rgba(255, 250, 220, 0.72) 50%,
      rgba(255, 255, 255, 0) 100%
    );
    mix-blend-mode: overlay;
    animation: gfpHoloGlint 3.6s ease-in-out infinite;
  }
  /* Upright Dual Manga Panels */
  .gfp-manga-spread {
    width: 100%;
    height: 100%;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 3px;
    padding: 4px;
    background: #090b12;
  }
  .gfp-manga-panel {
    position: relative;
    width: 100%;
    height: 100%;
    overflow: hidden;
    border-radius: 3px;
    border: 1.5px solid rgba(248, 250, 252, 0.88);
    background: #111827;
  }
  .gfp-manga-panel img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center 16%;
    display: block;
    filter: contrast(1.06);
  }
  .gfp-card-meta {
    padding: 7px 9px 8px;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    text-align: left;
    gap: 2px;
  }
  .gfp-card-tag-row {
    width: 100%;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 4px;
  }
  .gfp-card-tag {
    font-size: 9.5px;
    font-weight: 800;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .gfp-card-title {
    font-size: 12px;
    font-weight: 700;
    color: #f8fafc;
    line-height: 1.2;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    width: 100%;
  }
  @media (max-width: 639px) {
    .gfp-chevron-stage {
      padding: 10px 0 12px;
    }
    .gfp-chevron-grid {
      column-gap: 7px;
      row-gap: 8px;
    }
    .gfp-slot-up-peak { transform: translateY(-7px); }
    .gfp-slot-up-wing { transform: translateY(5px); }
    .gfp-slot-center { margin: -4px 0; }
    .gfp-slot-down-wing { transform: translateY(-5px); }
    .gfp-slot-down-valley { transform: translateY(7px); }
    .gfp-art-box { height: 64px; }
    .gfp-holo-card { height: 58px; width: 41px; border-radius: 4px; }
    .gfp-art-badge { display: none; }
    .gfp-card-meta { padding: 5px 6px 6px; }
    .gfp-card-tag { font-size: 8px; letter-spacing: 0.04em; }
    .gfp-card-title { font-size: 10px; }
    .gfp-chevron-center-gem { width: 18px; height: 18px; font-size: 9px; }
  }
`;

export function RealmVisualPreview({ site, className = "gfp-art-box" }) {
  if (site.visualType === "foil-card") {
    return (
      <div className={className}>
        <div className="gfp-foil-stage">
          <img
            src={site.thumbBg}
            alt=""
            aria-hidden="true"
            referrerPolicy="no-referrer"
            className="gfp-foil-backdrop"
          />
          <div className="gfp-holo-card">
            <img
              src={site.thumb}
              alt="Emberwing Courier Foil Card"
              referrerPolicy="no-referrer"
            />
            <span className="gfp-holo-rainbow" />
            <span className="gfp-holo-glint" />
          </div>
          <span
            className="gfp-art-badge"
            style={{ borderColor: "rgba(242,169,0,0.55)", color: "#FCE39D" }}
          >
            {site.badge}
          </span>
        </div>
      </div>
    );
  }

  if (site.visualType === "manga") {
    return (
      <div className={className}>
        <div className="gfp-manga-spread">
          <div className="gfp-manga-panel">
            <img
              src={site.thumb}
              alt="GlimmerFall Manga Panel 1"
              referrerPolicy="no-referrer"
            />
          </div>
          <div className="gfp-manga-panel">
            <img
              src={site.thumbSecondary}
              alt="GlimmerFall Manga Panel 2"
              referrerPolicy="no-referrer"
            />
          </div>
        </div>
        <span
          className="gfp-art-badge"
          style={{ borderColor: "rgba(192,132,252,0.55)", color: "#E9D5FF" }}
        >
          {site.badge}
        </span>
      </div>
    );
  }

  return (
    <div className={className}>
      <img
        src={site.thumb}
        alt={site.label}
        referrerPolicy="no-referrer"
        className={site.hoverThumb ? "gfp-art-img gfp-art-base" : "gfp-art-img"}
      />
      {site.hoverThumb && (
        <img
          src={site.hoverThumb}
          alt={`${site.label} live gameplay`}
          className="gfp-art-img gfp-art-hover"
        />
      )}
      <div className="gfp-art-vignette" style={{ zIndex: 2 }} />
      <span className="gfp-art-badge">{site.badge}</span>
    </div>
  );
}

const CONTROL_MODE_KEY = "glimmerfall_control_mode";
const COOKIE_NAME = "gf_controls";

function readCookieMode() {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp("(?:^|; )" + COOKIE_NAME + "=([^;]*)"));
  const val = match ? decodeURIComponent(match[1]) : null;
  return val === "touch" || val === "equipment" ? val : null;
}

export function detectHardwareControlMode() {
  if (typeof window === "undefined") return "equipment";
  const coarse =
    window.matchMedia?.("(pointer: coarse)")?.matches ||
    "ontouchstart" in window ||
    (typeof navigator !== "undefined" && navigator.maxTouchPoints > 0);
  return coarse ? "touch" : "equipment";
}

export function writeUniverseControlMode(mode) {
  const clean = mode === "touch" ? "touch" : "equipment";
  if (typeof window === "undefined") return clean;
  try {
    localStorage.setItem(CONTROL_MODE_KEY, clean);
    localStorage.setItem("glimmerfall_touch_controls", clean === "touch" ? "1" : "0");
  } catch {}
  try {
    const host = window.location.hostname || "";
    const domainAttr = host.endsWith("glimmerfall.online") ? "; domain=.glimmerfall.online" : "";
    const secureAttr = window.location.protocol === "https:" ? "; Secure" : "";
    document.cookie = `${COOKIE_NAME}=${clean}${domainAttr}; path=/; max-age=31536000; SameSite=Lax${secureAttr}`;
    document.body.dataset.controlMode = clean;
    window.dispatchEvent(new CustomEvent("gf-control-mode-change", { detail: { controlMode: clean } }));
  } catch {}
  return clean;
}

export function readUniverseControlMode() {
  if (typeof window === "undefined") return "equipment";
  try {
    const params = new URLSearchParams(window.location.search);
    const fromQuery = params.get("controls");
    if (fromQuery === "touch" || fromQuery === "equipment") {
      return writeUniverseControlMode(fromQuery);
    }
  } catch {}
  const fromCookie = readCookieMode();
  if (fromCookie) return fromCookie;
  try {
    const saved = localStorage.getItem(CONTROL_MODE_KEY);
    if (saved === "touch" || saved === "equipment") return saved;
  } catch {}
  return detectHardwareControlMode();
}

export function buildUniverseHref(baseUrl, controlMode) {
  try {
    const u = new URL(baseUrl);
    u.searchParams.set("controls", controlMode === "touch" ? "touch" : "equipment");
    return u.toString();
  } catch {
    return baseUrl;
  }
}

export function NexusSwitcherButton({ currentSiteId = "tcg", compact = false }) {
  const [open, setOpen] = useState(false);
  const [controlMode, setControlMode] = useState(() => readUniverseControlMode());

  useEffect(() => {
    const sync = () => setControlMode(readUniverseControlMode());
    sync();
    window.addEventListener("gf-control-mode-change", sync);
    return () => window.removeEventListener("gf-control-mode-change", sync);
  }, []);

  const handleModeChange = (mode) => {
    setControlMode(writeUniverseControlMode(mode));
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        data-testid="nexus-switcher-btn"
        className={
          compact
            ? "inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-full bg-[#F2A900]/15 border border-[#F2A900]/45 text-[#FCE39D] font-head text-xs font-bold hover:bg-[#F2A900]/25 transition-colors"
            : "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#F2A900]/15 border border-[#F2A900]/45 text-[#FCE39D] font-head text-xs font-bold hover:bg-[#F2A900]/25 hover:border-[#F2A900] transition-all shadow-[0_0_18px_rgba(242,169,0,0.18)]"
        }
      >
        <Compass className="w-3.5 h-3.5 text-[#F2A900]" />
        <span>Nexus</span>
        <span className="hidden lg:inline text-[10px] px-1.5 py-0.5 rounded-full bg-black/50 text-[#F2A900]">
          8 Worlds
        </span>
      </button>

      {open &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            role="dialog"
            aria-label="GlimmerFall Universe Portal"
            className="fixed inset-0 z-[200] flex items-center justify-center bg-black/80 backdrop-blur-md p-4"
            onClick={() => setOpen(false)}
          >
            <style>{TWIN_CHEVRON_CSS}</style>
            <div
              onClick={(e) => e.stopPropagation()}
              className="relative w-full max-w-4xl max-h-[90dvh] overflow-y-auto rounded-2xl border border-[#F2A900]/35 bg-[#0B0E17]/95 p-5 sm:p-7 text-slate-100 shadow-[0_0_60px_rgba(0,0,0,0.85)]"
            >
              <div className="flex items-start justify-between gap-4 border-b border-white/10 pb-4 mb-5">
                <div className="flex items-center gap-3">
                  <img
                    src={UNIVERSE_ASSETS.logo}
                    alt="GlimmerFall"
                    className="w-10 h-10 object-contain drop-shadow-[0_0_12px_rgba(242,169,0,0.4)]"
                  />
                  <div>
                    <div className="text-[11px] uppercase tracking-[0.24em] text-[#F2A900] font-semibold">
                      One Fractured Nexus · Eight Worlds
                    </div>
                    <h2 className="font-display text-xl sm:text-2xl font-bold text-white">
                      GlimmerFall Universe Network
                    </h2>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  aria-label="Close Nexus Switcher"
                  className="p-2 rounded-lg border border-white/10 bg-white/5 text-slate-300 hover:text-white hover:border-white/25"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div className="mb-5 rounded-xl border border-white/10 bg-white/[0.03] p-3.5 sm:p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <div className="text-xs font-semibold uppercase tracking-widest text-[#F2A900]">
                    Universal Play Mode
                  </div>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Carried automatically across GlimmerFall games when switching realms.
                  </p>
                </div>
                <div className="grid grid-cols-2 gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => handleModeChange("equipment")}
                    className={`inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-lg border text-xs font-semibold transition ${
                      controlMode === "equipment"
                        ? "border-[#F2A900] bg-[#F2A900]/15 text-[#FCE39D]"
                        : "border-white/10 bg-black/40 text-slate-300 hover:border-white/25"
                    }`}
                  >
                    <MousePointer2 className="w-3.5 h-3.5 text-[#F2A900]" />
                    <span>Equipment (M&amp;K)</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleModeChange("touch")}
                    className={`inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-lg border text-xs font-semibold transition ${
                      controlMode === "touch"
                        ? "border-[#06B6D4] bg-[#06B6D4]/15 text-cyan-200"
                        : "border-white/10 bg-black/40 text-slate-300 hover:border-white/25"
                    }`}
                  >
                    <Smartphone className="w-3.5 h-3.5 text-[#06B6D4]" />
                    <span>Touchscreen</span>
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
                {UNIVERSE_SITES.map((site) => {
                  const isCurrent = site.id === currentSiteId;
                  const href = buildUniverseHref(site.url, controlMode);
                  return (
                    <a
                      key={site.id}
                      href={isCurrent ? "#top" : href}
                      onClick={(e) => {
                        if (isCurrent) {
                          e.preventDefault();
                          setOpen(false);
                        }
                      }}
                      data-testid={`nexus-site-${site.id}`}
                      className={`group rounded-xl border overflow-hidden flex flex-col justify-between transition ${
                        isCurrent
                          ? "border-[#F2A900]/70 bg-[#F2A900]/[0.08] shadow-[0_0_25px_rgba(242,169,0,0.12)]"
                          : "border-white/10 bg-white/[0.025] hover:border-[#F2A900]/50 hover:bg-white/[0.05]"
                      } ${
                        site.id === "wiki" && UNIVERSE_SITES.length === 7
                          ? "sm:col-span-2 sm:w-[calc(50%-0.4375rem)] sm:mx-auto lg:col-span-1 lg:w-full lg:mx-0 lg:col-start-2"
                          : ""
                      }`}
                    >
                      <RealmVisualPreview site={site} />
                      <div className="p-3.5 flex-1 flex flex-col justify-between">
                        <div>
                          <div className="flex items-center justify-between gap-2 mb-1.5">
                            <span
                              className="text-[10px] font-bold uppercase tracking-widest px-2 py-0.5 rounded border"
                              style={{
                                color: site.accent,
                                borderColor: `${site.accent}55`,
                                backgroundColor: `${site.accent}18`,
                              }}
                            >
                              {site.tag}
                            </span>
                            {isCurrent ? (
                              <span className="text-[10px] font-bold uppercase tracking-wider text-[#F2A900]">
                                Active Realm
                              </span>
                            ) : (
                              <ExternalLink className="w-3.5 h-3.5 text-slate-400 group-hover:text-[#F2A900] transition-colors" />
                            )}
                          </div>
                          <h3 className="font-display text-base font-bold text-white group-hover:text-[#FCE39D] transition-colors">
                            {site.label}
                          </h3>
                          <p className="text-xs text-slate-400 leading-relaxed mt-1">{site.description}</p>
                        </div>
                        <div className="mt-3 pt-2.5 border-t border-white/5 text-[11px] text-slate-300 flex items-center justify-between">
                          <span className="truncate text-slate-400">
                            {controlMode === "equipment" ? "Mode: Mouse & Keyboard" : "Mode: Touch Controls"}
                          </span>
                          <span className="font-semibold text-[#F2A900] shrink-0 ml-2">
                            {isCurrent ? "Stay Here" : "Enter →"}
                          </span>
                        </div>
                      </div>
                    </a>
                  );
                })}
              </div>
            </div>
          </div>,
          document.body
        )}
    </>
  );
}

export function UniverseShowcaseSection() {
  const [controlMode, setControlMode] = useState(() => readUniverseControlMode());

  useEffect(() => {
    const sync = () => setControlMode(readUniverseControlMode());
    window.addEventListener("gf-control-mode-change", sync);
    return () => window.removeEventListener("gf-control-mode-change", sync);
  }, []);

  return (
    <section className="max-w-7xl mx-auto px-4 sm:px-6 py-8" data-testid="universe-showcase-section">
      <style>{TWIN_CHEVRON_CSS}</style>
      <div className="glass rounded-3xl p-6 sm:p-8 border border-[#F2A900]/25 relative overflow-hidden">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(242,169,0,0.10),transparent_60%)]" />
        <div className="relative z-10 flex flex-col md:flex-row md:items-end justify-between gap-4 mb-6">
          <div>
            <div className="inline-flex items-center gap-2 text-xs font-head uppercase tracking-[0.25em] text-[#F2A900] mb-2">
              <Sparkles className="w-3.5 h-3.5" /> One Fractured Nexus · Eight Worlds
            </div>
            <h2 className="font-display text-2xl sm:text-3xl font-black text-white">
              Explore the GlimmerFall Universe
            </h2>
            <p className="text-white/65 font-head text-sm mt-1 max-w-2xl">
              Every GlimmerFall card, champion, faction, and relic spans seven interconnected digital and physical experiences. Choose your play mode and step into any realm.
            </p>
          </div>
          <div className="flex items-center gap-2 bg-black/50 border border-white/10 rounded-xl p-1 self-start md:self-auto">
            <button
              type="button"
              onClick={() => setControlMode(writeUniverseControlMode("equipment"))}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-head font-bold transition ${
                controlMode === "equipment"
                  ? "bg-[#F2A900] text-black"
                  : "text-white/65 hover:text-white"
              }`}
            >
              <MousePointer2 className="w-3.5 h-3.5" /> Equipment
            </button>
            <button
              type="button"
              onClick={() => setControlMode(writeUniverseControlMode("touch"))}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-head font-bold transition ${
                controlMode === "touch"
                  ? "bg-[#00BFFF] text-black"
                  : "text-white/65 hover:text-white"
              }`}
            >
              <Smartphone className="w-3.5 h-3.5" /> Touchscreen
            </button>
          </div>
        </div>

        <div className="relative z-10 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {UNIVERSE_SITES.map((site) => {
            const isCurrent = site.id === "tcg";
            return (
              <a
                key={site.id}
                href={isCurrent ? "/play" : buildUniverseHref(site.url, controlMode)}
                className={`rounded-2xl overflow-hidden border transition-all flex flex-col justify-between group hover:-translate-y-0.5 ${
                  isCurrent
                    ? "bg-[#F2A900]/[0.08] border-[#F2A900]/50"
                    : "bg-black/45 border-white/10 hover:border-[#F2A900]/45"
                } ${
                  site.id === "wiki" && UNIVERSE_SITES.length === 7
                    ? "sm:col-span-2 sm:w-[calc(50%-0.5rem)] sm:mx-auto lg:col-span-1 lg:w-full lg:mx-0 lg:col-start-2"
                    : ""
                }`}
              >
                <RealmVisualPreview site={site} />
                <div className="p-5 flex-1 flex flex-col justify-between">
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <span
                        className="text-[10px] font-head font-bold uppercase tracking-widest px-2.5 py-0.5 rounded-md border"
                        style={{
                          color: site.accent,
                          borderColor: `${site.accent}55`,
                          backgroundColor: `${site.accent}18`,
                        }}
                      >
                        {site.tag}
                      </span>
                      {isCurrent ? (
                        <span className="text-[10px] font-head font-bold uppercase tracking-wider text-[#F2A900]">
                          Current Site
                        </span>
                      ) : (
                        <ExternalLink className="w-3.5 h-3.5 text-white/40 group-hover:text-[#F2A900]" />
                      )}
                    </div>
                    <h3 className="font-display text-lg font-bold text-white mb-1">{site.label}</h3>
                    <p className="text-white/60 font-head text-xs leading-relaxed">{site.description}</p>
                  </div>
                  <div className="mt-4 pt-3 border-t border-white/10 flex items-center justify-between text-xs font-head">
                    <span className="text-white/45 truncate">
                      {controlMode === "equipment" ? "Mouse & Keyboard" : "Touch Controls"}
                    </span>
                    <span className="font-bold text-[#F2A900] group-hover:translate-x-0.5 transition-transform">
                      {isCurrent ? "Enter Arena →" : "Launch Realm →"}
                    </span>
                  </div>
                </div>
              </a>
            );
          })}
        </div>
      </div>
    </section>
  );
}

export function UniversePortalPage({ onEnterApp } = {}) {
  const navigate = useNavigate();
  const [step, setStep] = useState("screen1");
  const [controlMode, setControlMode] = useState(() => readUniverseControlMode());
  const [audioEnabled, setAudioEnabled] = useState(true);
  const currentSite = UNIVERSE_SITES[0];

  const handleLaunch = () => {
    writeUniverseControlMode(controlMode);
    try {
      localStorage.setItem(
        "glimmerfall_tcg_config",
        JSON.stringify({ siteId: "tcg", controlMode, audioEnabled })
      );
      sessionStorage.setItem("glimmerfall_tcg_portal_entered", "1");
    } catch {}
    if (typeof onEnterApp === "function") {
      onEnterApp({ siteId: "tcg", controlMode, audioEnabled });
    } else {
      navigate("/");
    }
  };

  return (
    <div
      data-testid="tcg-binding-splash"
      className="relative h-[100dvh] w-full overflow-y-auto overflow-x-hidden bg-[#07080D] text-slate-100 select-none"
    >
      <style>{TWIN_CHEVRON_CSS}</style>
      <div
        className="pointer-events-none fixed inset-0 bg-cover bg-center opacity-30 scale-105"
        style={{ backgroundImage: `url(${UNIVERSE_ASSETS.backdrop})` }}
      />
      <div className="pointer-events-none fixed inset-0 bg-gradient-to-b from-[#07080D]/80 via-[#07080D]/60 to-[#07080D]" />
      <div className="pointer-events-none fixed inset-0 bg-[radial-gradient(circle_at_center,rgba(242,169,0,0.10)_0%,transparent_60%)]" />

      <div className="relative z-10 min-h-full w-full flex flex-col items-center justify-center px-3 sm:px-6 py-5">
        <AnimatePresence mode="wait">
          {step === "screen1" ? (
            <motion.div
              key="screen-1"
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -14, scale: 0.98 }}
              transition={{ duration: 0.32, ease: "easeOut" }}
              className="flex w-full max-w-3xl flex-col items-center text-center"
            >
              <div className="mb-2.5 flex items-center gap-4">
                {UNIVERSE_ASSETS.factions.map((f) => (
                  <img key={f.name} src={f.src} alt={f.name} className="h-7 w-7 object-contain opacity-85" />
                ))}
              </div>

              <img
                src={UNIVERSE_ASSETS.logo}
                onError={(e) => {
                  e.currentTarget.onerror = null;
                  e.currentTarget.src = UNIVERSE_ASSETS.logoFallback;
                }}
                alt="GlimmerFall"
                className="mb-2 w-20 h-20 sm:w-24 sm:h-24 object-contain drop-shadow-[0_0_26px_rgba(242,169,0,0.38)]"
              />

              <h1 className="font-display text-3xl sm:text-4xl font-black tracking-[0.14em] text-white mb-1">
                GLIMMER<span className="text-[#F2A900]">FALL</span>
              </h1>

              <p className="mb-4 text-[11px] sm:text-xs uppercase tracking-[0.28em] text-[#F2A900]/90 font-medium">
                One Fractured Nexus · Eight Worlds
              </p>

              <motion.button
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                onClick={() => setStep("screen2")}
                data-testid="splash-enter-nexus"
                className="group inline-flex items-center gap-3 rounded-xl border border-[#F2A900]/60 bg-gradient-to-b from-[#F2A900]/25 to-[#F2A900]/10 px-8 py-3 text-xs sm:text-sm font-semibold tracking-[0.18em] uppercase text-[#FCE39D] shadow-[0_0_32px_rgba(242,169,0,0.22)] backdrop-blur-md transition hover:border-[#F2A900] hover:bg-[#F2A900]/25 cursor-pointer"
              >
                <Sparkles className="h-4 w-4 text-[#F2A900]" />
                <span>Enter the Nexus</span>
                <ChevronRight className="h-4 w-4 text-[#F2A900] transition-transform group-hover:translate-x-1" />
              </motion.button>

              {/* Symmetrical 3 - 1 - 3 Twin-Chevron (^ / v) Visual 7-World Showcase */}
              <div className="mt-5 w-full border-t border-white/10 pt-3.5">
                <p className="mb-2 text-[10px] sm:text-[11px] uppercase tracking-[0.22em] text-slate-400">
                  GlimmerFall Universe Network
                </p>
                <div className="gfp-chevron-stage">
                  <svg
                    className="gfp-chevron-lines"
                    viewBox="0 0 600 520"
                    preserveAspectRatio="none"
                    aria-hidden="true"
                  >
                    <polyline
                      points="95,135 300,80 505,135"
                      fill="none"
                      stroke="rgba(242,169,0,0.34)"
                      strokeWidth="1.5"
                      strokeDasharray="4 4"
                    />
                    <polyline
                      points="95,385 300,440 505,385"
                      fill="none"
                      stroke="rgba(242,169,0,0.34)"
                      strokeWidth="1.5"
                      strokeDasharray="4 4"
                    />
                  </svg>
                  <div className="gfp-chevron-grid">
                    {TWIN_CHEVRON_LAYOUT.map(({ id, slotClass }) => {
                      const site = UNIVERSE_SITES.find((s) => s.id === id);
                      if (!site) return null;
                      const isCurrent = site.id === "tcg";
                      return (
                        <div key={site.id} className={slotClass}>
                          <a
                            href={isCurrent ? "#enter" : buildUniverseHref(site.url, controlMode)}
                            onClick={(e) => {
                              if (isCurrent) {
                                e.preventDefault();
                                setStep("screen2");
                              }
                            }}
                            className={`gfp-world-card ${isCurrent ? "is-active" : ""} ${site.id === "wiki" ? "is-wiki" : ""}`}
                          >
                            <RealmVisualPreview site={site} />
                            <div className="gfp-card-meta">
                              <div className="gfp-card-tag-row">
                                <span className="gfp-card-tag" style={{ color: site.accent }}>
                                  {site.tag}
                                </span>
                                {isCurrent ? (
                                  <span className="text-[9px] font-bold uppercase tracking-wider text-[#FCE39D] shrink-0">
                                    HERE
                                  </span>
                                ) : (
                                  <ExternalLink className="h-2.5 w-2.5 text-slate-400 shrink-0" />
                                )}
                              </div>
                              <div className="gfp-card-title">{site.label}</div>
                            </div>
                          </a>
                        </div>
                      );
                    })}
                  </div>
                </div>
                <CollectorWaitlistBanner source="splash" compact />
              </div>
            </motion.div>
          ) : (
            <motion.div
              key="screen-2"
              initial={{ opacity: 0, y: 20, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -20 }}
              transition={{ duration: 0.3, ease: "easeOut" }}
              className="w-full max-w-xl rounded-2xl border border-[#F2A900]/30 bg-[#0D1019]/90 p-6 sm:p-8 shadow-[0_0_50px_rgba(0,0,0,0.75)] backdrop-blur-xl"
            >
              <div className="mb-6 flex items-start justify-between gap-4">
                <div>
                  <span className="inline-block rounded-md border border-[#F2A900]/40 bg-[#F2A900]/10 px-2.5 py-0.5 text-[11px] font-semibold tracking-widest uppercase text-[#F2A900]">
                    {currentSite.tag}
                  </span>
                  <h2 className="mt-2 text-2xl font-bold tracking-tight text-white">{currentSite.label}</h2>
                  <p className="mt-1 text-sm text-slate-400 leading-relaxed">{currentSite.description}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setStep("screen1")}
                  className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs text-slate-300 hover:border-white/25 hover:text-white cursor-pointer"
                >
                  <ArrowLeft className="h-3.5 w-3.5" />
                  Back
                </button>
              </div>

              <div className="mb-6">
                <p className="mb-3 text-xs font-semibold uppercase tracking-[0.18em] text-[#F2A900]">
                  Choose Control Setup
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <button
                    type="button"
                    onClick={() => setControlMode("equipment")}
                    className={`flex flex-col items-start rounded-xl border p-4 text-left transition cursor-pointer ${
                      controlMode === "equipment"
                        ? "border-[#F2A900] bg-[#F2A900]/12 shadow-[0_0_20px_rgba(242,169,0,0.18)]"
                        : "border-white/10 bg-white/[0.02] hover:border-white/25"
                    }`}
                  >
                    <div className="mb-2 flex items-center gap-2 text-white font-semibold">
                      <MousePointer2 className="h-4 w-4 text-[#F2A900]" />
                      <span>Equipment</span>
                    </div>
                    <span className="text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                      Mouse &amp; Keyboard
                    </span>
                    <p className="text-xs text-slate-300 leading-relaxed">{currentSite.equipmentDesc}</p>
                  </button>

                  <button
                    type="button"
                    onClick={() => setControlMode("touch")}
                    className={`flex flex-col items-start rounded-xl border p-4 text-left transition cursor-pointer ${
                      controlMode === "touch"
                        ? "border-[#06B6D4] bg-[#06B6D4]/12 shadow-[0_0_20px_rgba(6,182,212,0.18)]"
                        : "border-white/10 bg-white/[0.02] hover:border-white/25"
                    }`}
                  >
                    <div className="mb-2 flex items-center gap-2 text-white font-semibold">
                      <Gamepad2 className="h-4 w-4 text-[#06B6D4]" />
                      <span>Touchscreen</span>
                    </div>
                    <span className="text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                      Touch Controls
                    </span>
                    <p className="text-xs text-slate-300 leading-relaxed">{currentSite.touchDesc}</p>
                  </button>
                </div>
              </div>

              <div className="mb-6 flex items-center justify-between rounded-xl border border-white/10 bg-white/[0.02] px-4 py-3">
                <div className="flex items-center gap-2.5 text-sm text-slate-200">
                  {audioEnabled ? (
                    <Volume2 className="h-4 w-4 text-[#F2A900]" />
                  ) : (
                    <VolumeX className="h-4 w-4 text-slate-500" />
                  )}
                  <span>Official Soundtrack &amp; SFX</span>
                </div>
                <button
                  type="button"
                  onClick={() => setAudioEnabled((prev) => !prev)}
                  className={`rounded-lg px-3 py-1 text-xs font-semibold transition cursor-pointer ${
                    audioEnabled
                      ? "bg-[#F2A900]/20 text-[#F2A900] border border-[#F2A900]/50"
                      : "bg-white/5 text-slate-400 border border-white/10"
                  }`}
                >
                  {audioEnabled ? "ON" : "MUTED"}
                </button>
              </div>

              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={handleLaunch}
                className="w-full rounded-xl bg-gradient-to-r from-[#F2A900] to-[#D97706] py-3.5 text-sm font-bold uppercase tracking-[0.16em] text-[#07080D] shadow-[0_0_25px_rgba(242,169,0,0.3)] transition hover:brightness-110 cursor-pointer"
              >
                Launch {currentSite.label}
              </motion.button>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}

export default NexusSwitcherButton;
