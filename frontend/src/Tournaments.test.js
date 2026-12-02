import { TextEncoder, TextDecoder } from "util";
Object.assign(global, { TextEncoder, TextDecoder });

import React, { act } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider } from "./lib/auth";
import Tournaments from "./pages/Tournaments";
import Navbar from "./components/Navbar";
import Footer from "./components/Footer";
import PlayHub from "./arena/PlayHub";
import { api } from "./lib/api";
import {
  encodeDeckCode,
  decodeDeckCode,
  buildDeckShareUrl,
  extractDeckCodeFromSearch,
  COPY_MAX,
  DECK_MAX,
} from "./lib/deckCode";

globalThis.IS_REACT_ACT_ENVIRONMENT = true;
window.scrollTo = jest.fn();

const SAMPLE_CATALOG = Array.from({ length: 20 }, (_, i) => ({
  id: `uuid-card-${i + 1}`,
  name: `Aether Blade ${i + 1}`,
  collector_number: i + 1,
  faction: i % 2 === 0 ? "Solari" : "Aether",
  card_type: "Entity",
  cost: (i % 5) + 1,
  power: 2,
  health: 2,
}));

function mount(ui, initialEntries = ["/tournaments"]) {
  const container = document.createElement("div");
  document.body.appendChild(container);
  const root = createRoot(container);
  act(() => {
    root.render(
      <AuthProvider>
        <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
      </AuthProvider>
    );
  });
  return {
    container,
    unmount: () => {
      act(() => root.unmount());
      container.remove();
    },
  };
}

afterEach(() => {
  jest.restoreAllMocks();
});

test("deckCode encodes/decodes portable GF1 and legacy Base64 codes with validation", () => {
  const entries = [
    ...SAMPLE_CATALOG.slice(0, 13).map((card) => ({ card, count: 3 })),
    { card: SAMPLE_CATALOG[13], count: 1 },
  ];

  // Portable GF1 round-trip
  const gf1 = encodeDeckCode(entries, { portable: true });
  expect(gf1.startsWith("GF1:")).toBe(true);
  const decodedGf1 = decodeDeckCode(gf1, SAMPLE_CATALOG);
  expect(decodedGf1.valid).toBe(true);
  expect(decodedGf1.totalCards).toBe(DECK_MAX);
  expect(decodedGf1.errors).toEqual([]);

  // Legacy raw Base64 format (btoa("id:count,..."))
  const legacy = encodeDeckCode(entries, { portable: false });
  expect(legacy.startsWith("GF1:")).toBe(false);
  const decodedLegacy = decodeDeckCode(legacy, SAMPLE_CATALOG);
  expect(decodedLegacy.valid).toBe(true);
  expect(decodedLegacy.totalCards).toBe(DECK_MAX);
  expect(decodedLegacy.normalizedCode).toBe(gf1);

  // Share URL extraction
  const url = buildDeckShareUrl(gf1, "/decks");
  expect(url).toContain("/decks?code=");
  const extracted = extractDeckCodeFromSearch(url.slice(url.indexOf("?")));
  expect(extracted).toBe(gf1);

  // Case-insensitive name resolution & COPY_MAX clamping
  const overCopyPayload = Buffer.from(`${SAMPLE_CATALOG[0].name.toLowerCase()}:5`, "utf-8").toString("base64");
  const decodedOver = decodeDeckCode(`GF1:${overCopyPayload}`, SAMPLE_CATALOG);
  expect(decodedOver.valid).toBe(false);
  expect(decodedOver.cards[0].count).toBe(COPY_MAX);
  expect(decodedOver.errors.some((e) => e.includes(`exceeds ${COPY_MAX} copies`))).toBe(true);
});

test("renders Tournament Hub lobby and detail view with 1-click deck-code sharing", async () => {
  const sampleCode = encodeDeckCode(
    [
      ...SAMPLE_CATALOG.slice(0, 13).map((card) => ({ card, count: 3 })),
      { card: SAMPLE_CATALOG[13], count: 1 },
    ],
    { portable: true }
  );

  const mockTournamentList = [
    {
      id: 1,
      title: "Awakening Founders Cup",
      format: "swiss",
      status: "active",
      max_players: 16,
      participant_count: 2,
      current_round: 1,
      total_rounds: 1,
      prize_pool_glimmer: 1000,
      organizer_name: "SolariHost",
      description: "Official English launch weekend Swiss cup.",
    },
  ];

  const mockDetail = {
    ...mockTournamentList[0],
    rules_summary: "Standard 40-card constructed (max 3 copies per card)",
    entry_fee_glimmer: 0,
    participants: [
      {
        id: 10,
        seed: 1,
        player_name: "Astra",
        deck_name: "Solar Singularity",
        deck_code: sampleCode,
        primary_faction: "Solari",
        card_count: 40,
        wins: 1,
        losses: 0,
        draws: 0,
        points: 3,
        deck_cards: [{ id: SAMPLE_CATALOG[0].id, name: SAMPLE_CATALOG[0].name, count: 3, cost: 1, card_type: "Entity", faction: "Solari" }],
      },
      {
        id: 11,
        seed: 2,
        player_name: "Kael",
        deck_name: "Fractured Continuum",
        deck_code: sampleCode,
        primary_faction: "Aether",
        card_count: 40,
        wins: 0,
        losses: 1,
        draws: 0,
        points: 0,
        deck_cards: [],
      },
    ],
    matches: [
      {
        id: 101,
        round_number: 1,
        match_index: 1,
        player1_id: 10,
        player2_id: 11,
        player1_name: "Astra",
        player2_name: "Kael",
        winner_id: 10,
        winner_name: "Astra",
        score_text: "2-0",
        status: "completed",
      },
    ],
    standings: [
      { rank: 1, participant_id: 10, player_name: "Astra", deck_name: "Solar Singularity", wins: 1, losses: 0, draws: 0, points: 3, omw_pct: 33.0 },
      { rank: 2, participant_id: 11, player_name: "Kael", deck_name: "Fractured Continuum", wins: 0, losses: 1, draws: 0, points: 0, omw_pct: 100.0 },
    ],
  };

  const writeTextMock = jest.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", {
    value: { writeText: writeTextMock },
    configurable: true,
  });

  jest.spyOn(api, "get").mockImplementation((url) => {
    if (url.startsWith("/tournaments/1")) return Promise.resolve({ data: mockDetail });
    if (url.startsWith("/tournaments")) return Promise.resolve({ data: mockTournamentList });
    if (url === "/cards") return Promise.resolve({ data: SAMPLE_CATALOG });
    if (url === "/starter-decks") return Promise.resolve({ data: [] });
    return Promise.resolve({ data: [] });
  });

  const { container, unmount } = mount(<Tournaments />, ["/tournaments"]);
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });

  expect(container.textContent).toContain("Tournament Hub");
  expect(container.textContent).toContain("Awakening Founders Cup");
  expect(container.querySelector('[data-testid="create-tournament-btn"]')).not.toBeNull();
  expect(container.querySelector('[data-testid="tournament-filter-open"]')).not.toBeNull();

  // Open tournament detail view
  const openBtn = container.querySelector('[data-testid="open-tournament-1"]');
  expect(openBtn).not.toBeNull();
  await act(async () => {
    openBtn.click();
    await Promise.resolve();
    await Promise.resolve();
  });

  expect(container.querySelector('[data-testid="participant-roster"]')).not.toBeNull();
  expect(container.querySelector('[data-testid="pairings-panel"]')).not.toBeNull();
  expect(container.querySelector('[data-testid="standings-table"]')).not.toBeNull();
  expect(container.textContent).toContain("Solar Singularity");

  // 1-click Copy Deck Code
  const copyBtn = container.querySelector('[data-testid="copy-participant-code-10"]');
  expect(copyBtn).not.toBeNull();
  await act(async () => {
    copyBtn.click();
    await Promise.resolve();
  });
  expect(writeTextMock).toHaveBeenCalledWith(sampleCode);

  unmount();
});

test("navigation components expose /tournaments links", () => {
  const nav = mount(<Navbar />, ["/tournaments"]);
  expect(nav.container.querySelector('[data-testid="nav-tournaments"]')).not.toBeNull();
  nav.unmount();

  const footer = mount(<Footer />, ["/"]);
  expect(footer.container.textContent).toContain("Tournaments");
  footer.unmount();

  const playHub = mount(<PlayHub onEnterMatch={() => {}} onEnterLobby={() => {}} />, ["/play"]);
  expect(playHub.container.querySelector('[data-testid="playhub-tournaments-link"]')).not.toBeNull();
  playHub.unmount();
});
