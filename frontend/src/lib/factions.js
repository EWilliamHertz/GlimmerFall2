export const CARDBACK = "/frames/cardback.webp";
export const FALLBACK_CARDBACK =
  "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/static/baked_cardback-8Bh4M95RMoY2TSNhQzGI5YH3XZOsb0.png";

export const SOLARI_SLEEVE_SVG = `data:image/svg+xml;utf8,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 336">
    <defs>
      <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#2b1708"/>
        <stop offset="50%" stop-color="#451a03"/>
        <stop offset="100%" stop-color="#1c0f06"/>
      </linearGradient>
      <radialGradient id="sun" cx="50%" cy="50%" r="48%">
        <stop offset="0%" stop-color="#fef08a"/>
        <stop offset="55%" stop-color="#f59e0b"/>
        <stop offset="100%" stop-color="#b45309" stop-opacity="0"/>
      </radialGradient>
    </defs>
    <rect width="240" height="336" rx="18" fill="url(#bg)"/>
    <rect x="10" y="10" width="220" height="316" rx="13" fill="none" stroke="#facc15" stroke-width="3"/>
    <rect x="18" y="18" width="204" height="300" rx="9" fill="none" stroke="#fde68a" stroke-opacity="0.45" stroke-width="1.5"/>
    <circle cx="120" cy="168" r="78" fill="url(#sun)"/>
    <polygon points="120,76 134,144 202,168 134,192 120,260 106,192 38,168 106,144" fill="#fef08a" stroke="#b45309" stroke-width="2"/>
    <circle cx="120" cy="168" r="26" fill="#f59e0b" stroke="#fef9c3" stroke-width="3"/>
    <text x="120" y="302" text-anchor="middle" fill="#fde68a" font-family="serif" font-weight="bold" font-size="13" letter-spacing="3">SOLARI DAWN</text>
  </svg>`
)}`;

export const CARD_SLEEVES = {
  default: {
    id: "default",
    name: "Classic GlimmerFall",
    image: CARDBACK,
    description: "Standard tournament card back.",
  },
  solari_sunburst: {
    id: "solari_sunburst",
    name: "Solari Card Sleeve",
    image: SOLARI_SLEEVE_SVG,
    description: "Unlocked via Glimmer Pass: Read Manga Chapter 1 on www.manga.glimmerfall.online.",
  },
};

export function getCardBackForSleeve(sleeveId) {
  return CARD_SLEEVES[sleeveId]?.image || CARDBACK;
}

export const LOGO = "/glimmerfall-logo-256.png";
export const LOGO_FULL = "/glimmerfall-logo.png";

export const FACTION_FRAMES = {
  Solari: {
    key: "solari",
    header: "/frames/solari_header.webp",
    footer: "/frames/solari_footer.webp",
    costOrb: "/frames/solari_cost_orb.webp",
    statPill: "/frames/solari_stat_pill.webp",
    symbol: "/solari_nobg.png",
  },
  Umbri: {
    key: "umbri",
    header: "/frames/umbri_header.webp",
    footer: "/frames/umbri_footer.webp",
    costOrb: "/frames/umbri_cost_orb.webp",
    statPill: "/frames/umbri_stat_pill.webp",
    symbol: "/umbri_nobg.png",
  },
  Terra: {
    key: "terra",
    header: "/frames/terra_header.webp",
    footer: "/frames/terra_footer.webp",
    costOrb: "/frames/terra_cost_orb.webp",
    statPill: "/frames/terra_stat_pill.webp",
    symbol: "/terra_nobg.png",
  },
  Aether: {
    key: "aether",
    header: "/frames/aether_header.webp",
    footer: "/frames/aether_footer.webp",
    costOrb: "/frames/aether_cost_orb.webp",
    statPill: "/frames/aether_stat_pill.webp",
    symbol: "/aether_nobg.png",
  },
};

export const AWK_BLOB_BASE =
  "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall";
export const AWK_CARDS_BLOB_DIR = `${AWK_BLOB_BASE}/awk-cards`;
export const AWK_ART_BLOB_DIR = `${AWK_BLOB_BASE}/awk-art`;

export const getReadyCardBlobUrl = (card) => {
  if (!card) return null;
  if (typeof card === "object") {
    if (typeof card.image_url === "string" && card.image_url.includes("/awk-cards/")) {
      return card.image_url;
    }
    const cn = Number(card.collector_number);
    if (Number.isFinite(cn) && cn >= 1 && cn <= 322) {
      return `${AWK_CARDS_BLOB_DIR}/AWK_${String(cn).padStart(3, "0")}_trim.webp`;
    }
  }
  return null;
};

export const getDesignerCardUrl = (cardOrName) => getReadyCardBlobUrl(cardOrName);

export const FACTIONS = {
  Solari: {
    name: "Solari",
    tag: "Light · Aggro",
    color: "#F2A900",
    soft: "#FFD700",
    glow: "rgba(242,169,0,0.55)",
    grad: "linear-gradient(135deg,#4A3500 0%,#F2A900 100%)",
    text: "text-[#F2A900]",
    bgSoft: "bg-[#F2A900]/12",
    border: "border-[#F2A900]/50",
    frames: FACTION_FRAMES.Solari,
  },
  Umbri: {
    name: "Umbri",
    tag: "Void · Control",
    color: "#9B30FF",
    soft: "#C77DFF",
    glow: "rgba(155,48,255,0.55)",
    grad: "linear-gradient(135deg,#1A0033 0%,#9B30FF 100%)",
    text: "text-[#C77DFF]",
    bgSoft: "bg-[#9B30FF]/12",
    border: "border-[#9B30FF]/50",
    frames: FACTION_FRAMES.Umbri,
  },
  Terra: {
    name: "Terra",
    tag: "Growth · Protection",
    color: "#22E07B",
    soft: "#6BFFB0",
    glow: "rgba(34,224,123,0.5)",
    grad: "linear-gradient(135deg,#012A16 0%,#22E07B 100%)",
    text: "text-[#39E58C]",
    bgSoft: "bg-[#22E07B]/12",
    border: "border-[#22E07B]/50",
    frames: FACTION_FRAMES.Terra,
  },
  Aether: {
    name: "Aether",
    tag: "Spells · Tempo",
    color: "#00BFFF",
    soft: "#7FDBFF",
    glow: "rgba(0,191,255,0.55)",
    grad: "linear-gradient(135deg,#001133 0%,#00BFFF 100%)",
    text: "text-[#38CCff]",
    bgSoft: "bg-[#00BFFF]/12",
    border: "border-[#00BFFF]/50",
    frames: FACTION_FRAMES.Aether,
  },
};

export const RARITY = {
  Common: { color: "#B0BEC5", glow: "0 0 8px rgba(176,190,197,0.4)" },
  Uncommon: { color: "#2196F3", glow: "0 0 12px rgba(33,150,243,0.55)" },
  Rare: { color: "#FFD700", glow: "0 0 16px rgba(255,215,0,0.7)" },
  Epic: { color: "#9B30FF", glow: "0 0 22px rgba(155,48,255,0.9)" },
  "Founders Foil": { color: "#E040FB", glow: "0 0 26px rgba(224,64,251,0.85)" },
  Hyper: {
    color: "#FFE066",
    glow: "0 0 28px rgba(255,224,102,0.95), 0 0 14px rgba(244,114,182,0.75)",
  },
};

export const RARITY_ICONS = {
  Common: "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/static/rarity_common-tuHj85Rai6aSc8qW2RyEqhNeTxXptX.svg",
  Uncommon: "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/static/rarity_uncommon-g7mzZv9t48OCGMfoDjfNqwFn1BGpxt.svg",
  Rare: "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/static/rarity_mythic-QL9iyt009yFcmawQR0K0YaHbCyvCH1.svg",
  Epic: "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/static/rarity_rare-4bDZ8wMiRhs2soTjHbD2aBJsMnMddj.svg",
  "Founders Foil": "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/static/rarity_rare-4bDZ8wMiRhs2soTjHbD2aBJsMnMddj.svg",
  Hyper: "https://wqnuijtdmorxprhl.public.blob.vercel-storage.com/glimmerfall/static/rarity_rare-4bDZ8wMiRhs2soTjHbD2aBJsMnMddj.svg",
};

export const rarityIcon = (r) => RARITY_ICONS[r] || RARITY_ICONS.Common;

export const CARD_TYPES = ["Entity", "Rite", "Flash", "Relic"];

export const KEYWORDS = {
  Guard: "Enemies must attack a Guard entity before the Nexus or other entities.",
  Evasive: "Bypasses Guard and can attack the Nexus directly.",
  Stealth: "Cannot be attacked while Stealthed. Attacking breaks Stealth.",
  Echo: "When cast, return a copy of this spell to your hand. It costs 1 more.",
  Overwhelm: "Excess damage dealt to a Guard spills over to the enemy Nexus.",
  Lethal: "Any damage dealt to an Entity destroys it.",
};

export const factionCfg = (f) => FACTIONS[f] || FACTIONS.Aether;
