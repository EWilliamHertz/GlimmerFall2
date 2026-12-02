import { TextEncoder, TextDecoder } from "util";
Object.assign(global, { TextEncoder, TextDecoder });

import React, { act } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider } from "./lib/auth";
import { api } from "./lib/api";
import UnifiedTelemetry from "./components/UnifiedTelemetry";
import Telemetry from "./pages/Telemetry";
import Dashboard from "./pages/Dashboard";
import Navbar from "./components/Navbar";

globalThis.IS_REACT_ACT_ENVIRONMENT = true;
window.scrollTo = jest.fn();

// Mock ResizeObserver for Recharts ResponsiveContainer in JSDOM
class MockResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
global.ResizeObserver = MockResizeObserver;

const MOCK_UNIFIED_TELEMETRY = {
  overview: {
    total_users: 420,
    verified_users: 315,
    active_matches: 7,
    completed_matches: 1280,
    waitlist_signups: 148,
    waitlist_reserved_boxes: 214,
    waitlist_goal_boxes: 300,
    codes_issued: 600,
    codes_redeemed: 275,
    paid_orders: 38,
    total_tournaments: 6,
    generated_at: "2026-12-02T17:00:00+00:00",
  },
  game_balance: {
    total_ended_matches: 1280,
    competitive_ended_matches: 1120,
    tutorial_matches: 160,
    draws: 12,
    matches_by_mode: [
      { mode: "ranked", total: 640, completed: 635 },
      { mode: "casual", total: 320, completed: 315 },
      { mode: "bot", total: 170, completed: 170 },
      { mode: "tutorial", total: 160, completed: 160 },
    ],
    first_vs_second: {
      first: 51.8,
      second: 48.2,
      p1_wins: 574,
      p2_wins: 534,
      draws: 12,
      decided_matches: 1108,
      first_mover_wr: 52.4,
      second_mover_wr: 47.6,
      first_mover_wins: 480,
      second_mover_wins: 436,
      sample_size: 916,
    },
    deck_win_rates: [
      { deck: "Solar Singularity", wins: 290, totalGames: 540, winRate: 53.7 },
      { deck: "The Graveglass Veil", wins: 265, totalGames: 510, winRate: 52.0 },
      { deck: "Gaia's Loop", wins: 240, totalGames: 500, winRate: 48.0 },
    ],
    daily_matches: [
      { date: "2026-12-01", matches: 42, completed: 40 },
      { date: "2026-12-02", matches: 58, completed: 55 },
    ],
  },
  acquisition_and_community: {
    referral_sources: [
      { source: "Discord", count: 180 },
      { source: "TikTok", count: 140 },
      { source: "Direct / Organic", count: 100 },
    ],
    top_referrers: [{ referrer: "AetherKing", count: 14 }],
    faction_distribution: [
      { faction: "Solari", count: 140 },
      { faction: "Umbri", count: 110 },
      { faction: "Terra", count: 90 },
      { faction: "Aether", count: 80 },
    ],
    decks_summary: {
      total_decks: 95,
      public_decks: 62,
      preconstructed_decks: 4,
      total_likes: 310,
    },
    page_views_total: 4200,
  },
  waitlist_and_redemption: {
    waitlist: {
      signups: 148,
      reserved_boxes: 214,
      goal_boxes: 300,
      fill_pct: 71.3,
      by_tier: [
        { tier: "founder_box", label: "Founder Collector Box", signups: 98, units: 164 },
        { tier: "starter_bundle", label: "Starter Deck Bundle", signups: 50, units: 50 },
      ],
      by_source: [
        { source: "shop", count: 110 },
        { source: "redeem", count: 38 },
      ],
    },
    redemption: {
      total_batches: 4,
      total_codes_issued: 600,
      total_codes_redeemed: 275,
      redemption_rate_pct: 45.8,
      by_product_type: [
        { product_type: "founder_box", label: "Founder Collector Box (30-Pack)", issued: 200, redeemed: 110, rate_pct: 55.0 },
        { product_type: "awakening_booster", label: "Awakening Booster Pack", issued: 400, redeemed: 165, rate_pct: 41.3 },
      ],
    },
  },
  economy_and_store: {
    glimmer: {
      circulating_balance: 185000,
      total_earned: 240000,
      total_spent: 55000,
      by_source: [
        { source: "redemption", net_amount: 150000, tx_count: 275 },
        { source: "quest", net_amount: 90000, tx_count: 820 },
      ],
    },
    orders: {
      paid_orders: 38,
      pending_orders: 4,
      total_orders: 42,
      total_checkout_amount: 4820.5,
      total_cogs: 1620.0,
      total_shipping: 390.0,
      currency_note: "Checkout Total (Mixed Checkout Currency)",
      by_status: [
        { status: "PAID", count: 20, amount: 2600.0 },
        { status: "SHIPPED", count: 18, amount: 2220.5 },
      ],
      by_country: [
        { country: "Sweden", count: 22, amount: 2800.0 },
        { country: "United States", count: 16, amount: 2020.5 },
      ],
    },
  },
  tournaments: {
    total_tournaments: 6,
    by_status: { open: 2, active: 1, completed: 3 },
    total_participants: 64,
    total_matches: 92,
    completed_matches: 80,
    top_decks: [
      { deck_name: "Solar Singularity", deck_code: "GF1:abc123", entries: 18, wins: 34 },
    ],
  },
  meta_simulator_snapshot: {
    available: true,
    generated_at: "2026-12-02T17:14:29+00:00",
    total_matches: 6000,
    decided_matches: 5999,
    draws: 1,
    cards_loaded: 322,
    cards_exercised: 322,
    avg_turns: 13.68,
    first_vs_second: {
      first_player_win_rate: 62.34,
      second_player_win_rate: 37.66,
    },
    starter_decks: [
      { name: "Solar Singularity", deck_key: "solar_singularity", faction: "Solari", matches: 1200, win_rate: 57.75, outlier_flag: null },
    ],
  },
};

function mount(ui, initialEntries = ["/"]) {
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

async function flush() {
  await act(async () => {
    await new Promise((r) => setTimeout(r, 0));
  });
}

beforeEach(() => {
  localStorage.clear();
  jest.restoreAllMocks();
});

test("UnifiedTelemetry renders strictly English KPI and section panels from /admin/telemetry/unified", async () => {
  const spy = jest.spyOn(api, "get").mockResolvedValue({ data: MOCK_UNIFIED_TELEMETRY });

  const { container, unmount } = mount(<UnifiedTelemetry />);
  await flush();

  expect(spy).toHaveBeenCalledWith("/admin/telemetry/unified");
  expect(container.querySelector('[data-testid="unified-telemetry"]')).not.toBeNull();
  expect(container.textContent).toContain("GlimmerFall Launch & Balance Command");
  expect(container.textContent).toContain("214 / 300");
  expect(container.textContent).toContain("71.3% Funded");
  expect(container.textContent).toContain("Checkout Total (Mixed Checkout Currency)");
  expect(container.textContent).toContain("Solar Singularity");
  expect(container.textContent).toContain("322-Card Meta Simulator Snapshot");
  expect(container.textContent).toContain("6,000");

  unmount();
});

test("Telemetry page gates non-admin users with English Access Restricted message and renders UnifiedTelemetry for admins", async () => {
  // 1. Guest / non-admin view
  const { container: guestContainer, unmount: unmountGuest } = mount(<Telemetry />, ["/telemetry"]);
  await flush();
  expect(guestContainer.querySelector('[data-testid="telemetry-page"]')).not.toBeNull();
  expect(guestContainer.textContent).toContain("Access Restricted");
  expect(guestContainer.textContent).toContain("Admin Sign In");
  unmountGuest();

  // 2. Admin view
  localStorage.setItem(
    "glimmerfall_user",
    JSON.stringify({ id: 1, nickname: "FounderAdmin", email: "admin@glimmerfalltcg.com", isAdmin: true, isVerified: true })
  );
  jest.spyOn(api, "get").mockResolvedValue({ data: MOCK_UNIFIED_TELEMETRY });

  const { container: adminContainer, unmount: unmountAdmin } = mount(<Telemetry />, ["/telemetry"]);
  await flush();
  expect(adminContainer.textContent).toContain("Unified Telemetry");
  expect(adminContainer.textContent).toContain("www.glimmerfalltcg.com");
  expect(adminContainer.querySelector('[data-testid="unified-telemetry"]')).not.toBeNull();
  unmountAdmin();
});

test("Dashboard?tab=telemetry opens AdminPanel telemetry tab and renders UnifiedTelemetry", async () => {
  localStorage.setItem(
    "glimmerfall_user",
    JSON.stringify({ id: 1, nickname: "FounderAdmin", email: "admin@glimmerfalltcg.com", isAdmin: true, isVerified: true })
  );
  const spy = jest.spyOn(api, "get").mockResolvedValue({ data: MOCK_UNIFIED_TELEMETRY });

  const { container, unmount } = mount(<Dashboard />, ["/dashboard?tab=telemetry"]);
  await flush();

  expect(spy).toHaveBeenCalledWith("/admin/telemetry/unified");
  expect(container.querySelector('[data-testid="unified-telemetry"]')).not.toBeNull();
  expect(container.textContent).toContain("Physical-to-Digital /redeem Funnel");
  expect(container.textContent).toContain("Tournament Hub Activity");

  unmount();
});

test("Navbar shows Telemetry link only for admin users", async () => {
  // Non-admin user
  localStorage.setItem(
    "glimmerfall_user",
    JSON.stringify({ id: 2, nickname: "RegularDuelist", email: "player@glimmerfalltcg.com", isAdmin: false })
  );
  const { container: playerNav, unmount: unmountPlayer } = mount(<Navbar />, ["/"]);
  await flush();
  expect(playerNav.querySelector('[data-testid="nav-telemetry"]')).toBeNull();
  unmountPlayer();

  // Admin user
  localStorage.setItem(
    "glimmerfall_user",
    JSON.stringify({ id: 1, nickname: "FounderAdmin", email: "admin@glimmerfalltcg.com", isAdmin: true })
  );
  const { container: adminNav, unmount: unmountAdmin } = mount(<Navbar />, ["/"]);
  await flush();
  const link = adminNav.querySelector('[data-testid="nav-telemetry"]');
  expect(link).not.toBeNull();
  expect(link.getAttribute("href")).toBe("/telemetry");
  unmountAdmin();
});
