export const DECK_MIN = 30;
export const DECK_MAX = 40;
export const COPY_MAX = 3;
export const PUBLIC_SITE_ORIGIN = "https://www.glimmerfalltcg.com";

function toBase64(str) {
  if (typeof btoa === "function") {
    const bytes = new TextEncoder().encode(str);
    let bin = "";
    bytes.forEach((b) => {
      bin += String.fromCharCode(b);
    });
    return btoa(bin);
  }
  return Buffer.from(str, "utf-8").toString("base64");
}

function fromBase64(b64) {
  const cleaned = String(b64 || "")
    .trim()
    .replace(/-/g, "+")
    .replace(/_/g, "/");
  const pad = cleaned.length % 4;
  const padded = pad ? cleaned + "=".repeat(4 - pad) : cleaned;
  if (typeof atob === "function") {
    const bin = atob(padded);
    const bytes = Uint8Array.from(bin, (ch) => ch.charCodeAt(0));
    return new TextDecoder().decode(bytes);
  }
  return Buffer.from(padded, "base64").toString("utf-8");
}

/**
 * Normalize various entry shapes:
 * - { card, count }
 * - { [cardId]: { card, count } }
 * - { id, card_id, card_name, name, collector_number, count }
 */
function normalizeEntryList(entries) {
  if (!entries) return [];
  const rawList = Array.isArray(entries) ? entries : Object.values(entries);
  return rawList.filter(Boolean).map((item) => {
    const card = item.card && typeof item.card === "object" ? item.card : item;
    return {
      card,
      count: Math.max(0, Number(item.count) || 1),
    };
  });
}

/**
 * Encode deck entries into a deterministic deck code.
 * - portable=true (default): "GF1:<base64>" using collector_number (falling back to id/name)
 * - portable=false: legacy DeckEditor format btoa("id:count,...")
 */
export function encodeDeckCode(entries, { portable = true } = {}) {
  const list = normalizeEntryList(entries);
  if (list.length === 0) return "";

  const aggregated = new Map();
  list.forEach(({ card, count }) => {
    if (!card || count <= 0) return;
    const ref = portable
      ? card.collector_number ?? card.id ?? card.card_id ?? card.name ?? card.card_name
      : card.id ?? card.card_id ?? card.collector_number ?? card.name ?? card.card_name;
    if (ref === null || ref === undefined || String(ref).trim() === "") return;
    const key = String(ref).trim();
    const prev = aggregated.get(key) || 0;
    aggregated.set(key, Math.min(COPY_MAX, prev + count));
  });

  if (aggregated.size === 0) return "";

  const sorted = Array.from(aggregated.entries()).sort(([a], [b]) => {
    const na = /^\d+$/.test(a) ? Number(a) : Number.MAX_SAFE_INTEGER;
    const nb = /^\d+$/.test(b) ? Number(b) : Number.MAX_SAFE_INTEGER;
    if (na !== nb) return na - nb;
    return a.localeCompare(b);
  });

  const payload = sorted.map(([ref, cnt]) => `${ref}:${cnt}`).join(",");
  const encoded = toBase64(payload);
  return portable ? `GF1:${encoded}` : encoded;
}

/**
 * Resolve starter, community, or personal deck objects against catalogCards.
 */
export function resolveDeckEntries(deckOrCards, catalogCards = []) {
  const rawList = Array.isArray(deckOrCards)
    ? deckOrCards
    : deckOrCards?.cards || deckOrCards?.deck_cards || [];

  const byId = new Map();
  const byCollector = new Map();
  const byName = new Map();

  catalogCards.forEach((c) => {
    if (!c) return;
    if (c.id !== null && c.id !== undefined) byId.set(String(c.id).trim(), c);
    if (c.collector_number !== null && c.collector_number !== undefined && String(c.collector_number).trim() !== "") {
      byCollector.set(String(c.collector_number).trim(), c);
    }
    if (c.name) byName.set(String(c.name).trim().toLowerCase(), c);
  });

  const merged = new Map();
  rawList.forEach((entry) => {
    if (!entry) return;
    const ref =
      typeof entry === "string"
        ? entry
        : entry.id ?? entry.card_id ?? entry.collector_number ?? entry.card_name ?? entry.name;
    if (ref === null || ref === undefined) return;
    const refStr = String(ref).trim();
    const card =
      byId.get(refStr) ||
      byCollector.get(refStr) ||
      byName.get(refStr.toLowerCase()) ||
      (entry.name ? byName.get(String(entry.name).trim().toLowerCase()) : null) ||
      (entry.card_name ? byName.get(String(entry.card_name).trim().toLowerCase()) : null);
    if (!card) return;
    const cid = String(card.id ?? card.name);
    const prev = merged.get(cid)?.count || 0;
    const addCount = typeof entry === "string" ? 1 : Number(entry.count) || 1;
    merged.set(cid, { card, count: Math.min(COPY_MAX, prev + addCount) });
  });

  return Array.from(merged.values());
}

export function extractDeckCodeFromSearch(search = "") {
  try {
    const params = new URLSearchParams(search || "");
    return (params.get("code") || "").trim();
  } catch {
    return "";
  }
}

export function buildDeckShareUrl(code, basePath = "/decks") {
  const cleanCode = String(code || "").trim();
  const origin =
    typeof window !== "undefined" && window.location?.origin
      ? window.location.origin
      : PUBLIC_SITE_ORIGIN;
  const path = basePath.startsWith("/") ? basePath : `/${basePath}`;
  return `${origin}${path}?code=${encodeURIComponent(cleanCode)}`;
}

/**
 * Decode either portable "GF1:<base64>" or legacy raw Base64 ("id:count,...") or a "?code=..." URL.
 * Resolves cards by id, collector_number, or case-insensitive name, clamping at COPY_MAX=3 & DECK_MAX=40.
 */
export function decodeDeckCode(rawInput, catalogCards = []) {
  const errors = [];
  let raw = String(rawInput || "").trim();
  if (!raw) {
    return {
      cards: [],
      totalCards: 0,
      factionBreakdown: {},
      primaryFaction: null,
      normalizedCode: "",
      legacyCode: "",
      errors: ["Deck code is empty."],
      valid: false,
    };
  }

  // Extract ?code= if a full share URL was pasted
  if (raw.includes("code=")) {
    const idx = raw.indexOf("?");
    if (idx !== -1) {
      const extracted = extractDeckCodeFromSearch(raw.slice(idx));
      if (extracted) raw = extracted;
    } else {
      const extracted = extractDeckCodeFromSearch(raw);
      if (extracted) raw = extracted;
    }
  }

  const body = raw.toUpperCase().startsWith("GF1:") ? raw.slice(4).trim() : raw;

  let decodedPayload = "";
  try {
    decodedPayload = fromBase64(body);
  } catch {
    return {
      cards: [],
      totalCards: 0,
      factionBreakdown: {},
      primaryFaction: null,
      normalizedCode: "",
      legacyCode: "",
      errors: ["Invalid deck code format."],
      valid: false,
    };
  }

  const byId = new Map();
  const byCollector = new Map();
  const byName = new Map();
  catalogCards.forEach((c) => {
    if (!c) return;
    if (c.id !== null && c.id !== undefined) byId.set(String(c.id).trim(), c);
    if (c.collector_number !== null && c.collector_number !== undefined && String(c.collector_number).trim() !== "") {
      byCollector.set(String(c.collector_number).trim(), c);
    }
    if (c.name) byName.set(String(c.name).trim().toLowerCase(), c);
  });

  const merged = new Map();
  let totalCards = 0;

  const parts = decodedPayload
    .split(",")
    .map((p) => p.trim())
    .filter(Boolean);

  if (parts.length === 0) {
    return {
      cards: [],
      totalCards: 0,
      factionBreakdown: {},
      primaryFaction: null,
      normalizedCode: "",
      legacyCode: "",
      errors: ["Deck code contains no cards."],
      valid: false,
    };
  }

  parts.forEach((part) => {
    const colonIdx = part.lastIndexOf(":");
    if (colonIdx === -1) {
      errors.push(`Malformed entry "${part}".`);
      return;
    }
    const ref = part.slice(0, colonIdx).trim();
    const parsedCount = Number(part.slice(colonIdx + 1).trim());
    if (!Number.isFinite(parsedCount) || parsedCount <= 0) {
      errors.push(`Invalid copy count for "${ref}".`);
      return;
    }

    const card = byId.get(ref) || byCollector.get(ref) || byName.get(ref.toLowerCase());
    if (!card) {
      errors.push(`Card "${ref}" was not found in the catalog.`);
      return;
    }

    const cid = String(card.id ?? card.name);
    const existing = merged.get(cid)?.count || 0;
    const requested = existing + Math.floor(parsedCount);
    let finalCount = requested;
    if (requested > COPY_MAX) {
      errors.push(`${card.name} exceeds ${COPY_MAX} copies (clamped to ${COPY_MAX}).`);
      finalCount = COPY_MAX;
    }

    const added = finalCount - existing;
    if (totalCards + added > DECK_MAX) {
      const remaining = Math.max(0, DECK_MAX - totalCards);
      errors.push(`Deck exceeds ${DECK_MAX} cards (capped at ${DECK_MAX}).`);
      if (remaining > 0) {
        merged.set(cid, { card, count: existing + remaining });
        totalCards += remaining;
      }
      return;
    }

    merged.set(cid, { card, count: finalCount });
    totalCards += added;
  });

  const cards = Array.from(merged.values());
  const factionBreakdown = {};
  cards.forEach(({ card, count }) => {
    const fac = card.faction || "Neutral";
    factionBreakdown[fac] = (factionBreakdown[fac] || 0) + count;
  });

  let primaryFaction = null;
  let maxFactionCount = 0;
  Object.entries(factionBreakdown).forEach(([fac, cnt]) => {
    if (cnt > maxFactionCount) {
      maxFactionCount = cnt;
      primaryFaction = fac;
    }
  });

  return {
    cards,
    totalCards,
    factionBreakdown,
    primaryFaction,
    normalizedCode: cards.length ? encodeDeckCode(cards, { portable: true }) : "",
    legacyCode: cards.length ? encodeDeckCode(cards, { portable: false }) : "",
    errors,
    valid: errors.length === 0 && totalCards >= DECK_MIN && totalCards <= DECK_MAX,
  };
}

export function entriesToDeckMap(entries = []) {
  const map = {};
  entries.forEach(({ card, count }) => {
    if (card && card.id !== undefined) {
      map[card.id] = { card, count };
    }
  });
  return map;
}

export async function copyTextToClipboard(text) {
  const value = String(text || "");
  if (!value) return false;
  try {
    if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(value);
      return true;
    }
  } catch {
    // Fallback below
  }
  try {
    if (typeof document !== "undefined") {
      const ta = document.createElement("textarea");
      ta.value = value;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return Boolean(ok);
    }
  } catch {
    return false;
  }
  return false;
}
