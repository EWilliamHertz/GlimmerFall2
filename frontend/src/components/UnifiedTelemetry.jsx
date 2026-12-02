import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Award,
  BarChart3,
  Coins,
  Cpu,
  Globe,
  Layers,
  Package,
  RefreshCw,
  ShoppingBag,
  Sparkles,
  Swords,
  Ticket,
  Trophy,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";

const PALETTE = ["#F2A900", "#00BFFF", "#22E07B", "#9B30FF", "#FF5252", "#38BDF8"];
const FACTION_COLORS = {
  Solari: "#F2A900",
  Umbri: "#9B30FF",
  Terra: "#22E07B",
  Aether: "#00BFFF",
  Unassigned: "#6B7280",
};

const TOOLTIP_STYLE = {
  backgroundColor: "#0B0C10",
  borderColor: "rgba(255,255,255,0.15)",
  borderRadius: "10px",
  color: "#FFFFFF",
  fontSize: "12px",
  padding: "8px 12px",
};

function KpiCard({ icon: Icon, label, value, subtitle, accent = "#F2A900", testId }) {
  return (
    <div
      data-testid={testId}
      className="bg-[#111] border border-white/10 rounded-xl p-4 sm:p-5 flex flex-col justify-between gap-2 hover:border-white/20 transition-colors"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-white/50 text-xs font-mono uppercase tracking-wider">{label}</span>
        {Icon && <Icon className="w-4 h-4 shrink-0" style={{ color: accent }} />}
      </div>
      <div className="text-2xl sm:text-3xl font-head font-bold text-white tracking-tight font-num">
        {value}
      </div>
      {subtitle && <div className="text-xs text-white/50 font-head">{subtitle}</div>}
    </div>
  );
}

function SectionCard({ title, icon: Icon, accent = "#00BFFF", rightSlot, children, className = "" }) {
  return (
    <section className={`bg-[#111] border border-white/10 rounded-2xl p-5 sm:p-6 ${className}`}>
      <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
        <h2 className="text-sm font-mono text-white/80 uppercase tracking-wider flex items-center gap-2">
          {Icon && <Icon className="w-4 h-4 shrink-0" style={{ color: accent }} />}
          <span>{title}</span>
        </h2>
        {rightSlot}
      </div>
      {children}
    </section>
  );
}

function formatNumber(n) {
  return Number(n || 0).toLocaleString("en-US");
}

export default function UnifiedTelemetry() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);

  const loadTelemetry = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      const res = await api.get("/admin/telemetry/unified");
      setData(res.data);
    } catch (err) {
      const status = err?.response?.status;
      const detail = err?.response?.data?.detail;
      if (status === 401) {
        setError("Authentication required. Please sign in with an administrator account.");
      } else if (status === 403) {
        setError("Admin access required to view unified telemetry.");
      } else {
        setError(detail || err?.message || "Failed to load unified telemetry.");
      }
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadTelemetry(false);
  }, [loadTelemetry]);

  if (loading) {
    return (
      <div
        data-testid="unified-telemetry"
        className="glass rounded-2xl p-8 text-center border border-white/10"
      >
        <div className="inline-flex items-center gap-3 text-white/70 font-head text-sm">
          <RefreshCw className="w-4 h-4 animate-spin text-[#00BFFF]" />
          <span>Loading unified telemetry across match, economy, waitlist, and tournament systems...</span>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div
        data-testid="unified-telemetry"
        className="bg-[#111] border border-red-500/30 rounded-2xl p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4"
      >
        <div className="flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-red-400 shrink-0 mt-0.5" />
          <div>
            <h3 className="font-head font-bold text-white text-base">Telemetry Unavailable</h3>
            <p className="text-sm text-red-300/90 font-head mt-1">{error}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => loadTelemetry(true)}
          data-testid="telemetry-retry-btn"
          className="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/20 text-white font-head text-sm font-semibold flex items-center gap-2 transition-colors"
        >
          <RefreshCw className="w-4 h-4" /> Retry
        </button>
      </div>
    );
  }

  const overview = data?.overview || {};
  const gameBalance = data?.game_balance || {};
  const firstVsSecond = gameBalance.first_vs_second || {};
  const deckWinRates = gameBalance.deck_win_rates || [];
  const dailyMatches = gameBalance.daily_matches || [];
  const matchesByMode = gameBalance.matches_by_mode || [];

  const acquisition = data?.acquisition_and_community || {};
  const referralSources = acquisition.referral_sources || [];
  const topReferrers = acquisition.top_referrers || [];
  const factionDist = acquisition.faction_distribution || [];
  const decksSummary = acquisition.decks_summary || {};

  const waitlistRedeem = data?.waitlist_and_redemption || {};
  const waitlist = waitlistRedeem.waitlist || {};
  const redemption = waitlistRedeem.redemption || {};

  const economy = data?.economy_and_store || {};
  const glimmer = economy.glimmer || {};
  const orders = economy.orders || {};

  const tournaments = data?.tournaments || {};
  const simSnapshot = data?.meta_simulator_snapshot || { available: false };

  const firstSecondPie = [
    { name: "Slot 1 Win %", value: Number(firstVsSecond.first ?? 50), color: "#F2A900" },
    { name: "Slot 2 Win %", value: Number(firstVsSecond.second ?? 50), color: "#00BFFF" },
  ];

  const waitlistPct = Math.min(100, Math.max(0, Number(waitlist.fill_pct || 0)));

  return (
    <div data-testid="unified-telemetry" className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-[#111] border border-white/10 rounded-2xl p-5">
        <div>
          <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-widest text-[#00BFFF]">
            <Activity className="w-3.5 h-3.5" /> Unified Operations Telemetry
          </div>
          <h2 className="text-xl sm:text-2xl font-display font-black text-white mt-1">
            GlimmerFall Launch & Balance Command
          </h2>
          <p className="text-xs text-white/50 font-head mt-0.5">
            Live database metrics across competitive play, 300-box collector waitlist, physical-to-digital redemption, store orders, and tournaments.
          </p>
        </div>
        <div className="flex items-center gap-3 self-start sm:self-center">
          {overview.generated_at && (
            <span className="text-[11px] font-mono text-white/40 hidden md:inline">
              Updated {new Date(overview.generated_at).toLocaleTimeString("en-US")}
            </span>
          )}
          <button
            type="button"
            onClick={() => loadTelemetry(true)}
            disabled={refreshing}
            data-testid="telemetry-refresh-btn"
            className="px-4 py-2 rounded-xl bg-[#00BFFF]/15 hover:bg-[#00BFFF]/25 border border-[#00BFFF]/40 text-[#00BFFF] font-head text-sm font-semibold flex items-center gap-2 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${refreshing ? "animate-spin" : ""}`} />
            {refreshing ? "Refreshing..." : "Refresh"}
          </button>
        </div>
      </div>

      {/* 1. Overview KPI Strip */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        <KpiCard
          testId="kpi-total-users"
          icon={Users}
          label="Total Users"
          value={formatNumber(overview.total_users)}
          subtitle={`${formatNumber(overview.verified_users)} verified`}
          accent="#F2A900"
        />
        <KpiCard
          testId="kpi-matches"
          icon={Swords}
          label="Ended Matches"
          value={formatNumber(overview.completed_matches)}
          subtitle={`${formatNumber(overview.active_matches)} active now`}
          accent="#00BFFF"
        />
        <KpiCard
          testId="kpi-waitlist"
          icon={Package}
          label="Waitlist Boxes"
          value={`${formatNumber(overview.waitlist_reserved_boxes)} / ${formatNumber(overview.waitlist_goal_boxes || 300)}`}
          subtitle={`${formatNumber(overview.waitlist_signups)} signups`}
          accent="#22E07B"
        />
        <KpiCard
          testId="kpi-redemption"
          icon={Ticket}
          label="Codes Redeemed"
          value={formatNumber(overview.codes_redeemed)}
          subtitle={`of ${formatNumber(overview.codes_issued)} issued`}
          accent="#9B30FF"
        />
        <KpiCard
          testId="kpi-paid-orders"
          icon={ShoppingBag}
          label="Paid Orders"
          value={formatNumber(overview.paid_orders)}
          subtitle={`${formatNumber(orders.pending_orders)} pending`}
          accent="#F2A900"
        />
        <KpiCard
          testId="kpi-tournaments"
          icon={Trophy}
          label="Tournaments"
          value={formatNumber(overview.total_tournaments)}
          subtitle={`${formatNumber(tournaments.total_participants)} players`}
          accent="#00BFFF"
        />
      </div>

      {/* 2. Game Balance & Match Velocity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <SectionCard title="First vs Second Player Balance" icon={Swords} accent="#F2A900">
          <div className="h-44 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={firstSecondPie}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={44}
                  outerRadius={68}
                  paddingAngle={4}
                >
                  {firstSecondPie.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip contentStyle={TOOLTIP_STYLE} formatter={(val) => [`${val}%`, "Win Rate"]} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="grid grid-cols-2 gap-3 mt-2 text-center">
            <div className="bg-black/40 border border-white/10 rounded-xl p-3">
              <div className="text-[11px] font-mono uppercase text-white/50">Slot 1 WR</div>
              <div className="text-xl font-head font-bold text-[#F2A900]">
                {firstVsSecond.first ?? 50}%
              </div>
              <div className="text-[11px] text-white/40">{formatNumber(firstVsSecond.p1_wins)} wins</div>
            </div>
            <div className="bg-black/40 border border-white/10 rounded-xl p-3">
              <div className="text-[11px] font-mono uppercase text-white/50">Slot 2 WR</div>
              <div className="text-xl font-head font-bold text-[#00BFFF]">
                {firstVsSecond.second ?? 50}%
              </div>
              <div className="text-[11px] text-white/40">{formatNumber(firstVsSecond.p2_wins)} wins</div>
            </div>
          </div>
          <div className="mt-3 pt-3 border-t border-white/10 flex flex-wrap items-center justify-between gap-2 text-xs text-white/60 font-head">
            <span>
              Dice First-Mover WR:{" "}
              <strong className="text-white">
                {firstVsSecond.first_mover_wr !== null && firstVsSecond.first_mover_wr !== undefined
                  ? `${firstVsSecond.first_mover_wr}% (n=${firstVsSecond.sample_size})`
                  : "No dice sample"}
              </strong>
            </span>
            <span>Tutorials excluded: {formatNumber(gameBalance.tutorial_matches)}</span>
          </div>
        </SectionCard>

        <SectionCard
          title="30-Day Daily Match Velocity"
          icon={BarChart3}
          accent="#00BFFF"
          className="lg:col-span-2"
          rightSlot={
            <div className="flex flex-wrap gap-1.5">
              {matchesByMode.map((m) => (
                <span
                  key={m.mode}
                  className="px-2.5 py-1 rounded-full bg-white/5 border border-white/10 text-[11px] font-mono text-white/70"
                >
                  {m.mode}: {formatNumber(m.total)}
                </span>
              ))}
            </div>
          }
        >
          {dailyMatches.length === 0 ? (
            <div className="h-56 flex items-center justify-center text-white/40 font-head text-sm">
              No matches recorded in the last 30 days yet.
            </div>
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={dailyMatches} margin={{ top: 10, right: 10, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: "rgba(255,255,255,0.5)" }} />
                  <YAxis tick={{ fontSize: 11, fill: "rgba(255,255,255,0.5)" }} allowDecimals={false} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Area
                    type="monotone"
                    dataKey="matches"
                    name="Total Matches"
                    stroke="#00BFFF"
                    fill="rgba(0,191,255,0.2)"
                  />
                  <Area
                    type="monotone"
                    dataKey="completed"
                    name="Completed"
                    stroke="#22E07B"
                    fill="rgba(34,224,123,0.18)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </SectionCard>
      </div>

      {/* Competitive Deck Win Rates */}
      <SectionCard
        title="Competitive Deck Win Rates (Tutorials Excluded)"
        icon={Layers}
        accent="#22E07B"
        rightSlot={
          <span className="text-xs font-mono text-white/50">
            {formatNumber(gameBalance.competitive_ended_matches)} competitive ended · {formatNumber(gameBalance.draws)} draws
          </span>
        }
      >
        {deckWinRates.length === 0 ? (
          <p className="text-white/40 text-sm font-head">No competitive deck matches completed yet.</p>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={deckWinRates.slice(0, 8)} margin={{ top: 10, right: 10, left: -16, bottom: 16 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                  <XAxis
                    dataKey="deck"
                    tick={{ fontSize: 11, fill: "rgba(255,255,255,0.65)" }}
                    interval={0}
                    angle={-15}
                    textAnchor="end"
                    height={50}
                  />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "rgba(255,255,255,0.5)" }} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} formatter={(val) => [`${val}%`, "Win Rate"]} />
                  <Bar dataKey="winRate" name="Win Rate %" fill="#22E07B" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="max-h-64 overflow-y-auto pr-2">
              <table className="w-full text-left">
                <thead className="sticky top-0 bg-[#111] text-white/40 text-xs font-mono uppercase tracking-wider">
                  <tr>
                    <th className="py-2 font-normal">Deck Name</th>
                    <th className="py-2 font-normal text-right">Games</th>
                    <th className="py-2 font-normal text-right">Win Rate</th>
                    <th className="py-2 font-normal w-1/3 pl-4">Performance</th>
                  </tr>
                </thead>
                <tbody className="text-sm font-head">
                  {deckWinRates.map((d) => (
                    <tr key={d.deck} className="border-t border-white/5 hover:bg-white/5 transition-colors">
                      <td className="py-2.5 font-medium text-white/90">{d.deck}</td>
                      <td className="py-2.5 text-white/60 text-right">{formatNumber(d.totalGames)}</td>
                      <td className="py-2.5 text-white/90 text-right">{d.winRate}%</td>
                      <td className="py-2.5 pl-4">
                        <div className="h-2 w-full bg-white/5 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-gradient-to-r from-[#FF5252] via-[#F2A900] to-[#22E07B]"
                            style={{ width: `${Math.min(100, Math.max(0, d.winRate))}%` }}
                          />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </SectionCard>

      {/* 3. Collector Waitlist & Physical-to-Digital Redemption Funnel */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <SectionCard
          title="Collector Waitlist — 300-Box Print Run Goal"
          icon={Package}
          accent="#22E07B"
          rightSlot={
            <span className="text-xs font-mono font-bold text-[#22E07B]">{waitlistPct}% Funded</span>
          }
        >
          <div className="mb-4">
            <div className="flex justify-between text-xs font-head text-white/70 mb-1.5">
              <span>{formatNumber(waitlist.reserved_boxes)} boxes reserved</span>
              <span>Goal: {formatNumber(waitlist.goal_boxes || 300)} boxes</span>
            </div>
            <div className="h-3 w-full bg-white/10 rounded-full overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-[#F2A900] to-[#22E07B] transition-all"
                style={{ width: `${waitlistPct}%` }}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-4">
            <div className="bg-black/40 border border-white/10 rounded-xl p-4">
              <div className="text-xs font-mono uppercase text-white/40 mb-2">Interest by Tier</div>
              {(waitlist.by_tier || []).length === 0 ? (
                <p className="text-xs text-white/40 font-head">No waitlist signups yet.</p>
              ) : (
                <div className="space-y-2 text-sm font-head">
                  {waitlist.by_tier.map((t) => (
                    <div key={t.tier} className="flex items-center justify-between gap-2">
                      <span className="text-white/80">{t.label}</span>
                      <span className="text-white/60 font-mono text-xs">
                        {formatNumber(t.units)} units ({formatNumber(t.signups)})
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="bg-black/40 border border-white/10 rounded-xl p-4">
              <div className="text-xs font-mono uppercase text-white/40 mb-2">Signups by Channel</div>
              {(waitlist.by_source || []).length === 0 ? (
                <p className="text-xs text-white/40 font-head">No source data yet.</p>
              ) : (
                <div className="space-y-2 text-sm font-head">
                  {waitlist.by_source.map((s) => (
                    <div key={s.source} className="flex items-center justify-between gap-2">
                      <span className="text-white/80">{s.source}</span>
                      <span className="text-white/60 font-mono text-xs">{formatNumber(s.count)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </SectionCard>

        <SectionCard
          title="Physical-to-Digital /redeem Funnel"
          icon={Ticket}
          accent="#9B30FF"
          rightSlot={
            <span className="text-xs font-mono font-bold text-[#9B30FF]">
              {redemption.redemption_rate_pct ?? 0}% Claimed
            </span>
          }
        >
          <div className="grid grid-cols-3 gap-3 mb-4">
            <div className="bg-black/40 border border-white/10 rounded-xl p-3 text-center">
              <div className="text-[11px] font-mono uppercase text-white/40">Batches</div>
              <div className="text-lg font-head font-bold text-white">{formatNumber(redemption.total_batches)}</div>
            </div>
            <div className="bg-black/40 border border-white/10 rounded-xl p-3 text-center">
              <div className="text-[11px] font-mono uppercase text-white/40">Issued</div>
              <div className="text-lg font-head font-bold text-[#00BFFF]">
                {formatNumber(redemption.total_codes_issued)}
              </div>
            </div>
            <div className="bg-black/40 border border-white/10 rounded-xl p-3 text-center">
              <div className="text-[11px] font-mono uppercase text-white/40">Redeemed</div>
              <div className="text-lg font-head font-bold text-[#22E07B]">
                {formatNumber(redemption.total_codes_redeemed)}
              </div>
            </div>
          </div>

          {(redemption.by_product_type || []).length === 0 ? (
            <p className="text-xs text-white/40 font-head">No redemption codes issued yet.</p>
          ) : (
            <div className="h-44 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={redemption.by_product_type} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                  <XAxis dataKey="label" tick={{ fontSize: 10, fill: "rgba(255,255,255,0.65)" }} />
                  <YAxis tick={{ fontSize: 11, fill: "rgba(255,255,255,0.5)" }} allowDecimals={false} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Bar dataKey="issued" name="Issued" fill="#00BFFF" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="redeemed" name="Redeemed" fill="#9B30FF" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </SectionCard>
      </div>

      {/* 4. Economy & Store Orders */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <SectionCard title="Glimmer Economy Ledger" icon={Coins} accent="#F2A900">
          <div className="grid grid-cols-3 gap-3 mb-4">
            <div className="bg-black/40 border border-white/10 rounded-xl p-3">
              <div className="text-[11px] font-mono uppercase text-white/40">Circulating</div>
              <div className="text-lg font-head font-bold text-[#F2A900]">
                {formatNumber(glimmer.circulating_balance)}
              </div>
            </div>
            <div className="bg-black/40 border border-white/10 rounded-xl p-3">
              <div className="text-[11px] font-mono uppercase text-white/40">Total Earned</div>
              <div className="text-lg font-head font-bold text-[#22E07B]">
                +{formatNumber(glimmer.total_earned)}
              </div>
            </div>
            <div className="bg-black/40 border border-white/10 rounded-xl p-3">
              <div className="text-[11px] font-mono uppercase text-white/40">Total Spent</div>
              <div className="text-lg font-head font-bold text-[#FF5252]">
                -{formatNumber(glimmer.total_spent)}
              </div>
            </div>
          </div>

          {(glimmer.by_source || []).length === 0 ? (
            <p className="text-xs text-white/40 font-head">No Glimmer ledger transactions recorded yet.</p>
          ) : (
            <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
              {glimmer.by_source.map((src) => (
                <div
                  key={src.source}
                  className="flex items-center justify-between px-3 py-2 rounded-lg bg-black/40 border border-white/5 text-sm font-head"
                >
                  <span className="text-white/80">{src.source}</span>
                  <div className="flex items-center gap-3 font-mono text-xs">
                    <span className="text-white/50">{formatNumber(src.tx_count)} tx</span>
                    <span className={src.net_amount >= 0 ? "text-[#22E07B]" : "text-[#FF5252]"}>
                      {src.net_amount >= 0 ? "+" : ""}
                      {formatNumber(src.net_amount)}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard
          title="Store Orders & Fulfillment"
          icon={ShoppingBag}
          accent="#00BFFF"
          rightSlot={
            <span className="text-[11px] font-mono text-white/50">
              {orders.currency_note || "Checkout Total (Mixed Checkout Currency)"}
            </span>
          }
        >
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
            <div className="bg-black/40 border border-white/10 rounded-xl p-3">
              <div className="text-[10px] font-mono uppercase text-white/40">Paid Orders</div>
              <div className="text-lg font-head font-bold text-[#22E07B]">{formatNumber(orders.paid_orders)}</div>
            </div>
            <div className="bg-black/40 border border-white/10 rounded-xl p-3">
              <div className="text-[10px] font-mono uppercase text-white/40">Checkout Total (Mixed)</div>
              <div className="text-lg font-head font-bold text-white">
                {Number(orders.total_checkout_amount || 0).toLocaleString("en-US", {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </div>
            </div>
            <div className="bg-black/40 border border-white/10 rounded-xl p-3">
              <div className="text-[10px] font-mono uppercase text-white/40">Total COGS</div>
              <div className="text-lg font-head font-bold text-[#F2A900]">
                {Number(orders.total_cogs || 0).toLocaleString("en-US", {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </div>
            </div>
            <div className="bg-black/40 border border-white/10 rounded-xl p-3">
              <div className="text-[10px] font-mono uppercase text-white/40">Shipping</div>
              <div className="text-lg font-head font-bold text-[#00BFFF]">
                {Number(orders.total_shipping || 0).toLocaleString("en-US", {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <div className="text-xs font-mono uppercase text-white/40 mb-2">By Order Status</div>
              {(orders.by_status || []).length === 0 ? (
                <p className="text-xs text-white/40 font-head">No store orders yet.</p>
              ) : (
                <div className="space-y-1.5 text-xs font-head">
                  {orders.by_status.map((st) => (
                    <div key={st.status} className="flex justify-between text-white/80 bg-black/30 px-2.5 py-1.5 rounded-lg">
                      <span>{st.status}</span>
                      <span className="font-mono text-white/60">
                        {formatNumber(st.count)} · {Number(st.amount || 0).toFixed(2)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div>
              <div className="text-xs font-mono uppercase text-white/40 mb-2 flex items-center gap-1.5">
                <Globe className="w-3.5 h-3.5" /> Top Countries (Paid)
              </div>
              {(orders.by_country || []).length === 0 ? (
                <p className="text-xs text-white/40 font-head">No paid country data yet.</p>
              ) : (
                <div className="space-y-1.5 text-xs font-head max-h-36 overflow-y-auto pr-1">
                  {orders.by_country.map((c) => (
                    <div key={c.country} className="flex justify-between text-white/80 bg-black/30 px-2.5 py-1.5 rounded-lg">
                      <span>{c.country}</span>
                      <span className="font-mono text-white/60">{formatNumber(c.count)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </SectionCard>
      </div>

      {/* 5. Tournament Hub & Acquisition / Factions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <SectionCard title="Tournament Hub Activity" icon={Trophy} accent="#F2A900">
          <div className="grid grid-cols-4 gap-2 mb-4 text-center">
            <div className="bg-black/40 border border-white/10 rounded-xl p-2.5">
              <div className="text-[10px] font-mono uppercase text-white/40">Open</div>
              <div className="text-lg font-head font-bold text-[#00BFFF]">
                {formatNumber(tournaments.by_status?.open)}
              </div>
            </div>
            <div className="bg-black/40 border border-white/10 rounded-xl p-2.5">
              <div className="text-[10px] font-mono uppercase text-white/40">Active</div>
              <div className="text-lg font-head font-bold text-[#22E07B]">
                {formatNumber(tournaments.by_status?.active)}
              </div>
            </div>
            <div className="bg-black/40 border border-white/10 rounded-xl p-2.5">
              <div className="text-[10px] font-mono uppercase text-white/40">Completed</div>
              <div className="text-lg font-head font-bold text-[#F2A900]">
                {formatNumber(tournaments.by_status?.completed)}
              </div>
            </div>
            <div className="bg-black/40 border border-white/10 rounded-xl p-2.5">
              <div className="text-[10px] font-mono uppercase text-white/40">Matches</div>
              <div className="text-lg font-head font-bold text-white">
                {formatNumber(tournaments.completed_matches)}/{formatNumber(tournaments.total_matches)}
              </div>
            </div>
          </div>

          <div className="text-xs font-mono uppercase text-white/40 mb-2">Top Tournament Decks</div>
          {(tournaments.top_decks || []).length === 0 ? (
            <p className="text-xs text-white/40 font-head">No tournament deck entries recorded yet.</p>
          ) : (
            <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
              {tournaments.top_decks.map((td, idx) => (
                <div
                  key={`${td.deck_name}-${idx}`}
                  className="flex items-center justify-between gap-3 px-3 py-2 rounded-lg bg-black/40 border border-white/5 text-sm font-head"
                >
                  <div className="min-w-0">
                    <div className="text-white/90 font-medium truncate">{td.deck_name}</div>
                    {td.deck_code && (
                      <div className="text-[10px] font-mono text-white/40 truncate max-w-[220px]">
                        {td.deck_code}
                      </div>
                    )}
                  </div>
                  <div className="text-right shrink-0 font-mono text-xs text-white/70">
                    {formatNumber(td.entries)} entries · {formatNumber(td.wins)} wins
                  </div>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard title="Acquisition, Factions & Community" icon={Sparkles} accent="#9B30FF">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center mb-4">
            <div className="h-44 w-full">
              {factionDist.length === 0 ? (
                <div className="h-full flex items-center justify-center text-xs text-white/40 font-head">
                  No faction data yet.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={factionDist}
                      dataKey="count"
                      nameKey="faction"
                      cx="50%"
                      cy="50%"
                      innerRadius={36}
                      outerRadius={60}
                      paddingAngle={3}
                    >
                      {factionDist.map((entry, idx) => (
                        <Cell
                          key={entry.faction}
                          fill={FACTION_COLORS[entry.faction] || PALETTE[idx % PALETTE.length]}
                        />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>

            <div className="space-y-2">
              {factionDist.map((f, idx) => (
                <div key={f.faction} className="flex items-center justify-between text-xs font-head">
                  <span className="flex items-center gap-2 text-white/80">
                    <span
                      className="w-2.5 h-2.5 rounded-full"
                      style={{ backgroundColor: FACTION_COLORS[f.faction] || PALETTE[idx % PALETTE.length] }}
                    />
                    {f.faction}
                  </span>
                  <span className="font-mono text-white/60">{formatNumber(f.count)}</span>
                </div>
              ))}
              <div className="pt-2 border-t border-white/10 text-xs font-head text-white/60 space-y-1">
                <div className="flex justify-between">
                  <span>Custom Decks (Public)</span>
                  <span className="text-white">
                    {formatNumber(decksSummary.total_decks)} ({formatNumber(decksSummary.public_decks)})
                  </span>
                </div>
                <div className="flex justify-between">
                  <span>Deck Likes / Page Views</span>
                  <span className="text-white">
                    {formatNumber(decksSummary.total_likes)} / {formatNumber(acquisition.page_views_total)}
                  </span>
                </div>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-3 border-t border-white/10">
            <div>
              <div className="text-xs font-mono uppercase text-white/40 mb-2">Referral Channels</div>
              {referralSources.length === 0 ? (
                <p className="text-xs text-white/40 font-head">No channel data.</p>
              ) : (
                <div className="space-y-1.5 text-xs font-head">
                  {referralSources.slice(0, 6).map((r) => (
                    <div key={r.source} className="flex justify-between text-white/80">
                      <span>{r.source}</span>
                      <span className="font-mono text-white/50">{formatNumber(r.count)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div>
              <div className="text-xs font-mono uppercase text-white/40 mb-2 flex items-center gap-1.5">
                <Award className="w-3.5 h-3.5 text-[#F2A900]" /> Top Referrers
              </div>
              {topReferrers.length === 0 ? (
                <p className="text-xs text-white/40 font-head">No user referrals yet.</p>
              ) : (
                <div className="space-y-1.5 text-xs font-head">
                  {topReferrers.slice(0, 6).map((r, i) => (
                    <div key={r.referrer} className="flex justify-between text-white/80">
                      <span>
                        {i + 1}. {r.referrer}
                      </span>
                      <span className="font-mono text-white/50">{formatNumber(r.count)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </SectionCard>
      </div>

      {/* 6. Meta Simulator Snapshot */}
      <SectionCard
        title="322-Card Meta Simulator Snapshot"
        icon={Cpu}
        accent="#22E07B"
        rightSlot={
          simSnapshot.available && simSnapshot.generated_at ? (
            <span className="text-xs font-mono text-white/50">
              Run: {new Date(simSnapshot.generated_at).toLocaleString("en-US")}
            </span>
          ) : null
        }
      >
        {!simSnapshot.available ? (
          <p className="text-sm text-white/50 font-head">
            No meta simulator snapshot found on disk yet. Run the headless 322-card Monte Carlo simulator to populate balance telemetry.
          </p>
        ) : (
          <div className="space-y-5">
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
              <div className="bg-black/40 border border-white/10 rounded-xl p-3">
                <div className="text-[10px] font-mono uppercase text-white/40">Simulated Matches</div>
                <div className="text-lg font-head font-bold text-white">
                  {formatNumber(simSnapshot.total_matches)}
                </div>
              </div>
              <div className="bg-black/40 border border-white/10 rounded-xl p-3">
                <div className="text-[10px] font-mono uppercase text-white/40">Card Pool Coverage</div>
                <div className="text-lg font-head font-bold text-[#22E07B]">
                  {formatNumber(simSnapshot.cards_exercised)} / {formatNumber(simSnapshot.cards_loaded)}
                </div>
              </div>
              <div className="bg-black/40 border border-white/10 rounded-xl p-3">
                <div className="text-[10px] font-mono uppercase text-white/40">Avg Turns</div>
                <div className="text-lg font-head font-bold text-[#00BFFF]">{simSnapshot.avg_turns}</div>
              </div>
              <div className="bg-black/40 border border-white/10 rounded-xl p-3">
                <div className="text-[10px] font-mono uppercase text-white/40">Sim 1st Player WR</div>
                <div className="text-lg font-head font-bold text-[#F2A900]">
                  {simSnapshot.first_vs_second?.first_player_win_rate ?? "-"}%
                </div>
              </div>
              <div className="bg-black/40 border border-white/10 rounded-xl p-3">
                <div className="text-[10px] font-mono uppercase text-white/40">Sim 2nd Player WR</div>
                <div className="text-lg font-head font-bold text-[#9B30FF]">
                  {simSnapshot.first_vs_second?.second_player_win_rate ?? "-"}%
                </div>
              </div>
            </div>

            {(simSnapshot.starter_decks || []).length > 0 && (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {simSnapshot.starter_decks.map((sd) => (
                  <div
                    key={sd.deck_key || sd.name}
                    className="bg-black/40 border border-white/10 rounded-xl p-3.5 flex flex-col gap-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-head font-bold text-sm text-white truncate">{sd.name}</span>
                      {sd.outlier_flag && (
                        <span
                          className={`text-[10px] font-mono px-1.5 py-0.5 rounded ${
                            sd.outlier_flag === "HIGH"
                              ? "bg-[#F2A900]/20 text-[#F2A900]"
                              : "bg-red-500/20 text-red-300"
                          }`}
                        >
                          {sd.outlier_flag}
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-white/50 font-head">
                      {sd.faction} · {formatNumber(sd.matches)} matches
                    </div>
                    <div className="text-lg font-head font-bold text-[#22E07B]">{sd.win_rate}% WR</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </SectionCard>
    </div>
  );
}
