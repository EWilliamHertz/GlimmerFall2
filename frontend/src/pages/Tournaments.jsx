import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import {
  Trophy,
  Plus,
  Users,
  Swords,
  Copy,
  Link2,
  CheckCircle2,
  AlertTriangle,
  ArrowLeft,
  Play,
  Sparkles,
  Layers,
  ShieldCheck,
  X,
  Eye,
  Award,
  Clock,
} from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { factionCfg } from "@/lib/factions";
import {
  encodeDeckCode,
  decodeDeckCode,
  resolveDeckEntries,
  buildDeckShareUrl,
  copyTextToClipboard,
  DECK_MIN,
  DECK_MAX,
} from "@/lib/deckCode";

const STATUS_BADGES = {
  open: { label: "Open Registration", color: "#22E07B", bg: "rgba(34,224,123,0.14)" },
  active: { label: "In Progress", color: "#F2A900", bg: "rgba(242,169,0,0.14)" },
  completed: { label: "Completed", color: "#00BFFF", bg: "rgba(0,191,255,0.14)" },
};

const FORMAT_LABELS = {
  swiss: "Swiss Rounds",
  single_elimination: "Single Elimination",
};

export default function Tournaments() {
  const { user } = useAuth();

  const [tournaments, setTournaments] = useState([]);
  const [statusFilter, setStatusFilter] = useState("all");
  const [loadingList, setLoadingList] = useState(true);

  const [selectedId, setSelectedId] = useState(() => {
    if (typeof window === "undefined") return null;
    const raw = new URLSearchParams(window.location.search).get("id");
    return raw ? Number(raw) : null;
  });
  const [detail, setDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const [cards, setCards] = useState([]);
  const [starterDecks, setStarterDecks] = useState([]);
  const [myDecks, setMyDecks] = useState([]);

  // Create tournament modal
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createForm, setCreateForm] = useState({
    title: "",
    format: "swiss",
    max_players: 16,
    organizer_name: "",
    prize_pool_glimmer: 500,
    entry_fee_glimmer: 0,
    description: "",
    rules_summary: "Standard 40-card constructed (max 3 copies per card)",
  });

  // Registration form
  const [regPlayerName, setRegPlayerName] = useState("");
  const [regDeckName, setRegDeckName] = useState("");
  const [regDeckCode, setRegDeckCode] = useState("");
  const [registering, setRegistering] = useState(false);
  const [serverValidation, setServerValidation] = useState(null);
  const [validatingServer, setValidatingServer] = useState(false);

  // Match reporting & deck inspection
  const [matchScores, setMatchScores] = useState({});
  const [reportingMatchId, setReportingMatchId] = useState(null);
  const [startingTournament, setStartingTournament] = useState(false);
  const [inspectParticipant, setInspectParticipant] = useState(null);

  useEffect(() => {
    if (user?.nickname) {
      setRegPlayerName((prev) => prev || user.nickname);
      setCreateForm((prev) => (prev.organizer_name ? prev : { ...prev, organizer_name: user.nickname }));
    }
  }, [user]);

  const fetchTournaments = useCallback(async (filterVal = statusFilter) => {
    setLoadingList(true);
    try {
      const qs = filterVal && filterVal !== "all" ? `?status=${encodeURIComponent(filterVal)}` : "";
      const res = await api.get(`/tournaments${qs}`);
      setTournaments(Array.isArray(res.data) ? res.data : []);
    } catch {
      setTournaments([]);
    } finally {
      setLoadingList(false);
    }
  }, [statusFilter]);

  const fetchTournamentDetail = useCallback(async (tid) => {
    if (!tid) return;
    setLoadingDetail(true);
    try {
      const res = await api.get(`/tournaments/${tid}`);
      setDetail(res.data || null);
    } catch {
      toast.error("Could not load tournament details.");
      setDetail(null);
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    fetchTournaments(statusFilter);
  }, [statusFilter, fetchTournaments]);

  useEffect(() => {
    if (selectedId) {
      fetchTournamentDetail(selectedId);
    } else {
      setDetail(null);
    }
  }, [selectedId, fetchTournamentDetail]);

  useEffect(() => {
    api.get("/cards").then((r) => setCards(Array.isArray(r.data) ? r.data : [])).catch(() => {});
    api.get("/starter-decks").then((r) => setStarterDecks(Array.isArray(r.data) ? r.data : [])).catch(() => {});
  }, []);

  useEffect(() => {
    if (user) {
      api
        .get("/auth/me/decks")
        .then((r) => {
          const list = (r.data || []).map((d) => ({
            id: d.id,
            name: d.deck_name,
            cards: (d.cards || []).map((c) => ({
              id: c.card_id || c.card_name,
              name: c.card_name,
              count: c.count,
            })),
          }));
          setMyDecks(list);
        })
        .catch(() => setMyDecks([]));
    } else {
      try {
        const raw = JSON.parse(localStorage.getItem("glimmerfall_decks") || "[]");
        setMyDecks(Array.isArray(raw) ? raw : []);
      } catch {
        setMyDecks([]);
      }
    }
  }, [user]);

  const localDecodedDeck = useMemo(() => {
    if (!regDeckCode.trim()) return null;
    if (cards.length === 0) return null;
    return decodeDeckCode(regDeckCode, cards);
  }, [regDeckCode, cards]);

  const handleSelectQuickDeck = (deckName, rawCards) => {
    const entries = resolveDeckEntries(rawCards, cards);
    const code = encodeDeckCode(entries, { portable: true });
    if (!code) {
      toast.error("Card catalog is still loading; please try again in a moment.");
      return;
    }
    setRegDeckName(deckName);
    setRegDeckCode(code);
    setServerValidation(null);
    toast.success(`Loaded "${deckName}" deck code!`);
  };

  const handleValidateOnServer = async () => {
    if (!regDeckCode.trim()) return toast.error("Paste a deck code first.");
    setValidatingServer(true);
    try {
      const res = await api.post("/tournaments/validate-deck", { deck_code: regDeckCode.trim() });
      setServerValidation(res.data);
      if (res.data?.valid) {
        toast.success(`Verified ${res.data.total_cards}-card tournament list!`);
      } else {
        toast.error(res.data?.errors?.[0] || "Deck validation failed.");
      }
    } catch (e) {
      toast.error(e.response?.data?.detail || "Could not validate deck on server.");
    } finally {
      setValidatingServer(false);
    }
  };

  const handleCreateTournament = async (e) => {
    e.preventDefault();
    if (!createForm.title.trim()) return toast.error("Tournament title is required.");
    setCreating(true);
    try {
      const payload = {
        ...createForm,
        title: createForm.title.trim(),
        max_players: Number(createForm.max_players) || 16,
        prize_pool_glimmer: Number(createForm.prize_pool_glimmer) || 0,
        entry_fee_glimmer: Number(createForm.entry_fee_glimmer) || 0,
        organizer_name: (createForm.organizer_name || user?.nickname || "Community Organizer").trim(),
      };
      const res = await api.post("/tournaments", payload);
      toast.success(`Created "${res.data.title}"!`);
      setShowCreateModal(false);
      setCreateForm((prev) => ({ ...prev, title: "", description: "" }));
      await fetchTournaments(statusFilter);
      setSelectedId(res.data.id);
      setDetail(res.data);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to create tournament.");
    } finally {
      setCreating(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    if (!detail) return;
    const playerName = (regPlayerName || user?.nickname || "").trim();
    if (!playerName) return toast.error("Enter a player name or sign in first.");
    if (!regDeckCode.trim()) return toast.error("Paste a valid deck code or select a deck.");

    setRegistering(true);
    try {
      const res = await api.post(`/tournaments/${detail.id}/register`, {
        player_name: playerName,
        deck_name: (regDeckName || "Tournament Deck").trim(),
        deck_code: regDeckCode.trim(),
      });
      setDetail(res.data);
      setRegDeckCode("");
      setRegDeckName("");
      setServerValidation(null);
      toast.success(`Registered ${playerName} for ${detail.title}!`);
      fetchTournaments(statusFilter);
    } catch (err) {
      const d = err.response?.data?.detail;
      if (d && typeof d === "object" && Array.isArray(d.errors)) {
        toast.error(d.errors[0] || d.message || "Invalid deck.");
      } else {
        toast.error(typeof d === "string" ? d : "Registration failed.");
      }
    } finally {
      setRegistering(false);
    }
  };

  const handleStartTournament = async () => {
    if (!detail) return;
    setStartingTournament(true);
    try {
      const res = await api.post(`/tournaments/${detail.id}/start`);
      setDetail(res.data);
      toast.success("Tournament started! Round 1 pairings are live.");
      fetchTournaments(statusFilter);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Could not start tournament.");
    } finally {
      setStartingTournament(false);
    }
  };

  const handleReportMatch = async (matchId, winnerId, isDraw = false) => {
    if (!detail) return;
    setReportingMatchId(matchId);
    try {
      const scoreText = (matchScores[matchId] || "").trim() || (isDraw ? "1-1" : "2-0");
      const res = await api.post(`/tournaments/${detail.id}/matches/${matchId}/report`, {
        winner_id: isDraw ? null : winnerId,
        is_draw: isDraw,
        score_text: scoreText,
      });
      setDetail(res.data);
      toast.success(
        res.data?.status === "completed"
          ? "Final match recorded — tournament completed!"
          : "Match result recorded!"
      );
      fetchTournaments(statusFilter);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to report match result.");
    } finally {
      setReportingMatchId(null);
    }
  };

  const handleCopyCode = async (code, label = "Deck") => {
    if (!code) return;
    const ok = await copyTextToClipboard(code);
    if (ok) toast.success(`${label} code copied to clipboard!`);
    else toast.info(code);
  };

  const handleCopyShareLink = async (code, label = "Deck") => {
    if (!code) return;
    const url = buildDeckShareUrl(code, "/decks");
    const ok = await copyTextToClipboard(url);
    if (ok) toast.success(`${label} share link copied!`);
    else toast.info(url);
  };

  const roundsGrouped = useMemo(() => {
    if (!detail?.matches) return [];
    const map = new Map();
    detail.matches.forEach((m) => {
      const r = m.round_number || 1;
      if (!map.has(r)) map.set(r, []);
      map.get(r).push(m);
    });
    return Array.from(map.entries()).sort(([a], [b]) => a - b);
  }, [detail]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-10 pb-24" data-testid="tournaments-page">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-8">
        <div>
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#F2A900]/15 border border-[#F2A900]/35 text-[#F2A900] text-xs font-head font-bold uppercase tracking-widest mb-3">
            <Trophy className="w-3.5 h-3.5" /> Competitive Events &amp; Deck Sharing
          </div>
          <h1 className="font-display text-3xl sm:text-5xl font-black text-transparent bg-clip-text bg-gradient-to-r from-[#F2A900] via-white to-[#00BFFF] uppercase tracking-wider">
            Tournament Hub
          </h1>
          <p className="font-head text-white/65 text-sm sm:text-base mt-1.5 max-w-2xl">
            Host Swiss or Single-Elimination brackets, validate 40-card lists, and copy any competitor's deck code in one click.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to="/decks"
            className="px-4 py-2.5 rounded-xl glass border border-white/15 text-xs sm:text-sm font-head font-semibold text-white/80 hover:text-white inline-flex items-center gap-2"
          >
            <Layers className="w-4 h-4 text-[#00BFFF]" /> Deck Builder
          </Link>
          <button
            type="button"
            onClick={() => setShowCreateModal(true)}
            data-testid="create-tournament-btn"
            className="px-5 py-2.5 rounded-xl bg-[#F2A900] hover:bg-[#ffc21f] text-black font-head font-bold text-xs sm:text-sm inline-flex items-center gap-2 shadow-[0_0_20px_rgba(242,169,0,0.35)]"
          >
            <Plus className="w-4 h-4" /> Create Tournament
          </button>
        </div>
      </div>

      {/* Lobby View vs Detail View */}
      {!selectedId ? (
        <>
          {/* Filter Tabs */}
          <div className="flex flex-wrap items-center gap-2 mb-6 border-b border-white/10 pb-4">
            {[
              { id: "all", label: "All Events" },
              { id: "open", label: "Open" },
              { id: "active", label: "Active" },
              { id: "completed", label: "Completed" },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                data-testid={`tournament-filter-${tab.id}`}
                onClick={() => setStatusFilter(tab.id)}
                className={`px-4 py-2 rounded-full font-head text-xs sm:text-sm font-bold transition-all ${
                  statusFilter === tab.id
                    ? "bg-[#F2A900] text-black shadow-[0_0_16px_rgba(242,169,0,0.4)]"
                    : "glass text-white/65 hover:text-white"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* Tournament Cards Grid */}
          {loadingList ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              {[1, 2, 3].map((n) => (
                <div key={n} className="glass rounded-2xl p-6 h-52 animate-pulse border border-white/10" />
              ))}
            </div>
          ) : tournaments.length === 0 ? (
            <div className="glass rounded-3xl p-10 text-center border border-white/10">
              <Trophy className="w-12 h-12 text-[#F2A900]/60 mx-auto mb-3" />
              <h2 className="font-display text-xl font-bold text-white mb-1">No Tournaments Found</h2>
              <p className="font-head text-sm text-white/55 mb-5">
                Start a community Swiss cup or Single-Elimination bracket and invite summoners to register their deck codes.
              </p>
              <button
                type="button"
                onClick={() => setShowCreateModal(true)}
                className="px-5 py-2.5 rounded-xl bg-[#F2A900] text-black font-head font-bold text-sm inline-flex items-center gap-2"
              >
                <Plus className="w-4 h-4" /> Host First Tournament
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5" data-testid="tournament-list">
              {tournaments.map((t) => {
                const badge = STATUS_BADGES[t.status] || STATUS_BADGES.open;
                return (
                  <div
                    key={t.id}
                    data-testid={`tournament-card-${t.id}`}
                    className="glass-strong rounded-2xl p-5 border border-white/10 hover:border-[#F2A900]/50 transition-all flex flex-col justify-between gap-4"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2 mb-3">
                        <span
                          className="px-2.5 py-1 rounded-full text-[11px] font-head font-bold uppercase tracking-wider"
                          style={{ color: badge.color, background: badge.bg }}
                        >
                          {badge.label}
                        </span>
                        <span className="text-[11px] font-head font-semibold text-[#00BFFF] bg-[#00BFFF]/10 px-2.5 py-1 rounded-full">
                          {FORMAT_LABELS[t.format] || t.format}
                        </span>
                      </div>

                      <h3 className="font-display text-xl font-bold text-white mb-1 line-clamp-1">
                        {t.title}
                      </h3>
                      <p className="text-xs font-head text-white/50 mb-3">
                        Hosted by <span className="text-white/80">{t.organizer_name || "Organizer"}</span>
                      </p>
                      {t.description && (
                        <p className="text-xs font-head text-white/60 line-clamp-2 mb-3">{t.description}</p>
                      )}
                    </div>

                    <div className="space-y-3">
                      <div className="grid grid-cols-3 gap-2 text-center bg-black/35 rounded-xl p-2.5 border border-white/5">
                        <div>
                          <div className="text-[10px] font-head uppercase text-white/40">Players</div>
                          <div className="font-num text-sm font-bold text-white">
                            {t.participant_count ?? 0}/{t.max_players}
                          </div>
                        </div>
                        <div>
                          <div className="text-[10px] font-head uppercase text-white/40">Round</div>
                          <div className="font-num text-sm font-bold text-[#00BFFF]">
                            {t.current_round || 0}/{t.total_rounds || 1}
                          </div>
                        </div>
                        <div>
                          <div className="text-[10px] font-head uppercase text-white/40">Prize</div>
                          <div className="font-num text-sm font-bold text-[#F2A900]">
                            {t.prize_pool_glimmer || 0}G
                          </div>
                        </div>
                      </div>

                      <button
                        type="button"
                        data-testid={`open-tournament-${t.id}`}
                        onClick={() => setSelectedId(t.id)}
                        className="w-full py-2.5 rounded-xl bg-[#00BFFF]/15 hover:bg-[#00BFFF]/25 border border-[#00BFFF]/35 text-[#00BFFF] font-head font-bold text-sm transition-colors"
                      >
                        {t.status === "open" ? "View & Register" : "Open Bracket & Decks"}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </>
      ) : (
        /* Tournament Detail View */
        <div className="space-y-6" data-testid="tournament-detail">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <button
              type="button"
              data-testid="back-to-lobby-btn"
              onClick={() => setSelectedId(null)}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl glass border border-white/15 text-sm font-head text-white/80 hover:text-white"
            >
              <ArrowLeft className="w-4 h-4" /> Back to Tournaments
            </button>

            {detail?.status === "open" && (detail?.participants?.length || 0) >= 2 && (
              <button
                type="button"
                data-testid="start-tournament-btn"
                disabled={startingTournament}
                onClick={handleStartTournament}
                className="px-5 py-2.5 rounded-xl bg-[#22E07B] hover:bg-[#39E58C] text-black font-head font-bold text-sm inline-flex items-center gap-2 shadow-[0_0_20px_rgba(34,224,123,0.35)] disabled:opacity-60"
              >
                <Play className="w-4 h-4" /> {startingTournament ? "Starting…" : "Start Tournament"}
              </button>
            )}
          </div>

          {loadingDetail && !detail ? (
            <div className="glass rounded-3xl p-12 text-center font-head text-white/50">
              Loading tournament details…
            </div>
          ) : detail ? (
            <>
              {/* Overview Card */}
              <div className="glass-strong rounded-3xl p-5 sm:p-6 border border-white/10">
                <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-2">
                      <span
                        className="px-3 py-1 rounded-full text-xs font-head font-bold uppercase tracking-wider"
                        style={{
                          color: (STATUS_BADGES[detail.status] || STATUS_BADGES.open).color,
                          background: (STATUS_BADGES[detail.status] || STATUS_BADGES.open).bg,
                        }}
                      >
                        {(STATUS_BADGES[detail.status] || STATUS_BADGES.open).label}
                      </span>
                      <span className="px-3 py-1 rounded-full text-xs font-head font-bold bg-[#00BFFF]/15 text-[#00BFFF]">
                        {FORMAT_LABELS[detail.format] || detail.format}
                      </span>
                      <span className="px-3 py-1 rounded-full text-xs font-head bg-white/5 text-white/70">
                        Round {detail.current_round || 0} / {detail.total_rounds || 1}
                      </span>
                    </div>
                    <h2 className="font-display text-2xl sm:text-4xl font-black text-white">
                      {detail.title}
                    </h2>
                    <p className="font-head text-xs sm:text-sm text-white/55 mt-1">
                      Hosted by <strong className="text-white/85">{detail.organizer_name}</strong>
                      {detail.rules_summary ? ` · ${detail.rules_summary}` : ""}
                    </p>
                    {detail.description && (
                      <p className="font-head text-sm text-white/70 mt-3 max-w-3xl">{detail.description}</p>
                    )}
                  </div>

                  <div className="grid grid-cols-3 gap-3 bg-black/40 border border-white/10 rounded-2xl p-3.5 shrink-0">
                    <div className="text-center px-2">
                      <div className="text-[10px] font-head uppercase text-white/40">Players</div>
                      <div className="font-num text-xl font-bold text-white">
                        {detail.participants?.length || 0}/{detail.max_players}
                      </div>
                    </div>
                    <div className="text-center px-2 border-l border-white/10">
                      <div className="text-[10px] font-head uppercase text-white/40">Prize Pool</div>
                      <div className="font-num text-xl font-bold text-[#F2A900]">
                        {detail.prize_pool_glimmer || 0}G
                      </div>
                    </div>
                    <div className="text-center px-2 border-l border-white/10">
                      <div className="text-[10px] font-head uppercase text-white/40">Entry</div>
                      <div className="font-num text-xl font-bold text-[#00BFFF]">
                        {detail.entry_fee_glimmer ? `${detail.entry_fee_glimmer}G` : "Free"}
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                {/* Left Column: Registration (if open) + Roster */}
                <div className="lg:col-span-5 space-y-6">
                  {detail.status === "open" && (
                    <form
                      onSubmit={handleRegister}
                      data-testid="tournament-register-form"
                      className="glass rounded-3xl p-5 border border-[#22E07B]/25 space-y-4"
                    >
                      <div className="flex items-center justify-between">
                        <h3 className="font-display text-lg font-bold text-white flex items-center gap-2">
                          <Sparkles className="w-4 h-4 text-[#22E07B]" /> Register with Deck Code
                        </h3>
                        <span className="text-[11px] font-head text-white/45">
                          {DECK_MIN}–{DECK_MAX} Cards
                        </span>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <div>
                          <label className="block text-[11px] font-head uppercase tracking-wider text-white/50 font-bold mb-1">
                            Player Name
                          </label>
                          <input
                            type="text"
                            value={regPlayerName}
                            onChange={(e) => setRegPlayerName(e.target.value)}
                            data-testid="tournament-player-name-input"
                            placeholder="Your handle"
                            className="w-full bg-black/40 border border-white/15 rounded-xl px-3 py-2 text-sm text-white outline-none focus:border-[#22E07B]"
                          />
                        </div>
                        <div>
                          <label className="block text-[11px] font-head uppercase tracking-wider text-white/50 font-bold mb-1">
                            Deck Name
                          </label>
                          <input
                            type="text"
                            value={regDeckName}
                            onChange={(e) => setRegDeckName(e.target.value)}
                            data-testid="tournament-deck-name-input"
                            placeholder="e.g. Solar Singularity"
                            className="w-full bg-black/40 border border-white/15 rounded-xl px-3 py-2 text-sm text-white outline-none focus:border-[#22E07B]"
                          />
                        </div>
                      </div>

                      {/* Quick Select Deck Presets */}
                      {(starterDecks.length > 0 || myDecks.length > 0) && (
                        <div className="space-y-1.5">
                          <div className="text-[11px] font-head uppercase tracking-wider text-white/45 font-bold">
                            1-Click Fill from My Decks or Starters
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {myDecks.slice(0, 4).map((d) => (
                              <button
                                key={`my-${d.id}`}
                                type="button"
                                onClick={() => handleSelectQuickDeck(d.name, d)}
                                className="px-2.5 py-1 rounded-lg bg-[#00BFFF]/15 border border-[#00BFFF]/30 text-[#7FDBFF] text-xs font-head hover:bg-[#00BFFF]/25"
                              >
                                {d.name}
                              </button>
                            ))}
                            {starterDecks.slice(0, 4).map((sd) => (
                              <button
                                key={`sd-${sd.id}`}
                                type="button"
                                onClick={() => handleSelectQuickDeck(sd.deck_name, sd)}
                                className="px-2.5 py-1 rounded-lg bg-[#F2A900]/15 border border-[#F2A900]/30 text-[#F2A900] text-xs font-head hover:bg-[#F2A900]/25"
                              >
                                {sd.deck_name}
                              </button>
                            ))}
                          </div>
                        </div>
                      )}

                      <div>
                        <div className="flex items-center justify-between mb-1">
                          <label className="text-[11px] font-head uppercase tracking-wider text-white/50 font-bold">
                            Deck Code (GF1: or Legacy Base64)
                          </label>
                          <button
                            type="button"
                            onClick={handleValidateOnServer}
                            disabled={validatingServer || !regDeckCode.trim()}
                            className="text-[11px] font-head font-bold text-[#00BFFF] hover:underline disabled:opacity-40"
                          >
                            {validatingServer ? "Checking…" : "Verify with Server"}
                          </button>
                        </div>
                        <textarea
                          rows={3}
                          value={regDeckCode}
                          onChange={(e) => {
                            setRegDeckCode(e.target.value);
                            setServerValidation(null);
                          }}
                          data-testid="tournament-deck-code-input"
                          placeholder="Paste GF1:... deck code or ?code= share URL"
                          className="w-full bg-black/40 border border-white/15 rounded-xl px-3 py-2 text-xs font-mono text-white outline-none focus:border-[#22E07B]"
                        />
                      </div>

                      {/* Live Decoded Deck Feedback */}
                      {(localDecodedDeck || serverValidation) && (
                        <div
                          data-testid="deck-validation-preview"
                          className="rounded-xl p-3 bg-black/45 border border-white/10 space-y-2 text-xs font-head"
                        >
                          {(() => {
                            const info = serverValidation || {
                              valid: localDecodedDeck?.valid,
                              total_cards: localDecodedDeck?.totalCards,
                              faction_breakdown: localDecodedDeck?.factionBreakdown,
                              errors: localDecodedDeck?.errors || [],
                            };
                            return (
                              <>
                                <div className="flex items-center justify-between">
                                  <span className="flex items-center gap-1.5 font-bold">
                                    {info.valid ? (
                                      <>
                                        <CheckCircle2 className="w-4 h-4 text-[#22E07B]" />
                                        <span className="text-[#22E07B]">Tournament Legal</span>
                                      </>
                                    ) : (
                                      <>
                                        <AlertTriangle className="w-4 h-4 text-[#F2A900]" />
                                        <span className="text-[#F2A900]">Needs Attention</span>
                                      </>
                                    )}
                                  </span>
                                  <span className="font-num font-bold text-white">
                                    {info.total_cards || 0} / {DECK_MAX} Cards
                                  </span>
                                </div>
                                {info.faction_breakdown && Object.keys(info.faction_breakdown).length > 0 && (
                                  <div className="flex flex-wrap gap-1.5">
                                    {Object.entries(info.faction_breakdown).map(([fac, cnt]) => {
                                      const f = factionCfg(fac);
                                      return (
                                        <span
                                          key={fac}
                                          className="px-2 py-0.5 rounded-full text-[11px] font-bold"
                                          style={{ background: `${f.color}22`, color: f.color }}
                                        >
                                          {fac}: {cnt}
                                        </span>
                                      );
                                    })}
                                  </div>
                                )}
                                {info.errors && info.errors.length > 0 && (
                                  <ul className="text-[11px] text-red-300 space-y-0.5 list-disc list-inside">
                                    {info.errors.map((err, i) => (
                                      <li key={i}>{err}</li>
                                    ))}
                                  </ul>
                                )}
                              </>
                            );
                          })()}
                        </div>
                      )}

                      <button
                        type="submit"
                        disabled={registering}
                        data-testid="tournament-register-submit"
                        className="w-full py-3 rounded-xl bg-[#22E07B] hover:bg-[#39E58C] text-black font-head font-bold text-sm inline-flex items-center justify-center gap-2 disabled:opacity-50"
                      >
                        <ShieldCheck className="w-4 h-4" />
                        {registering ? "Registering…" : "Register for Tournament"}
                      </button>
                    </form>
                  )}

                  {/* Participant Roster + 1-Click Deck-Code Sharing */}
                  <div className="glass rounded-3xl p-5 border border-white/10 space-y-3" data-testid="participant-roster">
                    <div className="flex items-center justify-between">
                      <h3 className="font-display text-lg font-bold text-white flex items-center gap-2">
                        <Users className="w-4 h-4 text-[#00BFFF]" /> Competitor Decklists ({detail.participants?.length || 0})
                      </h3>
                    </div>

                    {(!detail.participants || detail.participants.length === 0) ? (
                      <p className="text-xs font-head text-white/45 py-4 text-center">
                        No summoners registered yet. Paste a deck code to be the first seed!
                      </p>
                    ) : (
                      <div className="space-y-2.5">
                        {detail.participants.map((p) => {
                          const fac = factionCfg(p.primary_faction);
                          return (
                            <div
                              key={p.id}
                              data-testid={`participant-row-${p.id}`}
                              className="rounded-2xl p-3 bg-black/35 border border-white/10 flex flex-col gap-2"
                            >
                              <div className="flex items-start justify-between gap-2">
                                <div className="min-w-0">
                                  <div className="flex items-center gap-2">
                                    <span className="font-num text-xs font-bold text-white/45">#{p.seed}</span>
                                    <span className="font-head font-bold text-sm text-white truncate">
                                      {p.player_name}
                                    </span>
                                    {p.primary_faction && (
                                      <span
                                        className="px-2 py-0.5 rounded-full text-[10px] font-head font-bold"
                                        style={{ background: `${fac.color}22`, color: fac.color }}
                                      >
                                        {p.primary_faction}
                                      </span>
                                    )}
                                  </div>
                                  <div className="text-xs font-head text-[#F2A900] truncate mt-0.5">
                                    {p.deck_name} · {p.card_count || 40} cards
                                  </div>
                                </div>
                                <span className="font-num text-xs font-bold text-white/75 shrink-0">
                                  {p.wins}W-{p.losses}L-{p.draws}D ({p.points} pts)
                                </span>
                              </div>

                              <div className="flex flex-wrap gap-1.5">
                                <button
                                  type="button"
                                  data-testid={`copy-participant-code-${p.id}`}
                                  onClick={() => handleCopyCode(p.deck_code, p.deck_name)}
                                  className="px-2.5 py-1.5 rounded-lg bg-[#00BFFF]/15 hover:bg-[#00BFFF]/30 text-[#7FDBFF] font-head text-[11px] font-bold inline-flex items-center gap-1"
                                >
                                  <Copy className="w-3 h-3" /> Copy Deck Code
                                </button>
                                <button
                                  type="button"
                                  data-testid={`share-participant-link-${p.id}`}
                                  onClick={() => handleCopyShareLink(p.deck_code, p.deck_name)}
                                  className="px-2.5 py-1.5 rounded-lg bg-[#9B30FF]/15 hover:bg-[#9B30FF]/30 text-[#C77DFF] font-head text-[11px] font-bold inline-flex items-center gap-1"
                                >
                                  <Link2 className="w-3 h-3" /> Copy Share Link
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setInspectParticipant(p)}
                                  className="px-2.5 py-1.5 rounded-lg bg-white/5 hover:bg-white/15 text-white/75 font-head text-[11px] font-bold inline-flex items-center gap-1 ml-auto"
                                >
                                  <Eye className="w-3 h-3" /> Inspect
                                </button>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                </div>

                {/* Right Column: Live Pairings & Standings */}
                <div className="lg:col-span-7 space-y-6">
                  {/* Pairings / Bracket */}
                  <div className="glass rounded-3xl p-5 border border-white/10 space-y-4" data-testid="pairings-panel">
                    <div className="flex items-center justify-between">
                      <h3 className="font-display text-lg font-bold text-white flex items-center gap-2">
                        <Swords className="w-4 h-4 text-[#F2A900]" />
                        {detail.format === "single_elimination" ? "Bracket Pairings" : "Swiss Pairings"}
                      </h3>
                      <span className="text-xs font-head text-white/50 flex items-center gap-1">
                        <Clock className="w-3.5 h-3.5" /> Round {detail.current_round || 0} of {detail.total_rounds || 1}
                      </span>
                    </div>

                    {roundsGrouped.length === 0 ? (
                      <div className="py-8 text-center text-xs sm:text-sm font-head text-white/45 bg-black/25 rounded-2xl border border-white/5">
                        Pairings will appear once at least 2 players register and the tournament starts.
                      </div>
                    ) : (
                      <div className="space-y-5">
                        {roundsGrouped.map(([roundNum, roundMatches]) => (
                          <div key={roundNum} className="space-y-2.5">
                            <div className="text-xs font-head uppercase tracking-widest text-[#00BFFF] font-bold">
                              Round {roundNum}
                            </div>
                            <div className="space-y-2.5">
                              {roundMatches.map((m) => (
                                <div
                                  key={m.id}
                                  data-testid={`match-row-${m.id}`}
                                  className="rounded-2xl p-3.5 bg-black/40 border border-white/10 flex flex-col gap-3"
                                >
                                  <div className="flex flex-wrap items-center justify-between gap-2">
                                    <div className="flex items-center gap-2 text-sm font-head">
                                      <span
                                        className={`font-bold ${
                                          m.winner_id && m.winner_id === m.player1_id
                                            ? "text-[#22E07B]"
                                            : "text-white"
                                        }`}
                                      >
                                        {m.player1_name || `Player #${m.player1_id}`}
                                      </span>
                                      <span className="text-white/35 text-xs">vs</span>
                                      <span
                                        className={`font-bold ${
                                          m.status === "bye"
                                            ? "text-[#F2A900]"
                                            : m.winner_id && m.winner_id === m.player2_id
                                            ? "text-[#22E07B]"
                                            : "text-white"
                                        }`}
                                      >
                                        {m.player2_name || "BYE"}
                                      </span>
                                    </div>

                                    <span
                                      className={`px-2.5 py-0.5 rounded-full text-[11px] font-head font-bold uppercase ${
                                        m.status === "completed"
                                          ? "bg-[#22E07B]/15 text-[#22E07B]"
                                          : m.status === "bye"
                                          ? "bg-[#F2A900]/15 text-[#F2A900]"
                                          : "bg-white/10 text-white/70"
                                      }`}
                                    >
                                      {m.status === "completed"
                                        ? `Winner: ${m.winner_name || "Draw"} (${m.score_text || "2-0"})`
                                        : m.status === "bye"
                                        ? "Automatic Bye (+3 pts)"
                                        : "Pending"}
                                    </span>
                                  </div>

                                  {m.status === "pending" && detail.status === "active" && (
                                    <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-white/5">
                                      <input
                                        type="text"
                                        value={matchScores[m.id] || ""}
                                        onChange={(e) =>
                                          setMatchScores((prev) => ({ ...prev, [m.id]: e.target.value }))
                                        }
                                        placeholder="Score (e.g. 2-1)"
                                        className="w-28 bg-black/50 border border-white/15 rounded-lg px-2.5 py-1.5 text-xs text-white outline-none focus:border-[#F2A900]"
                                      />
                                      <button
                                        type="button"
                                        disabled={reportingMatchId === m.id}
                                        data-testid={`report-p1-${m.id}`}
                                        onClick={() => handleReportMatch(m.id, m.player1_id, false)}
                                        className="px-3 py-1.5 rounded-lg bg-[#22E07B]/20 hover:bg-[#22E07B]/35 text-[#22E07B] font-head font-bold text-xs"
                                      >
                                        {m.player1_name} Wins
                                      </button>
                                      {m.player2_id && (
                                        <button
                                          type="button"
                                          disabled={reportingMatchId === m.id}
                                          data-testid={`report-p2-${m.id}`}
                                          onClick={() => handleReportMatch(m.id, m.player2_id, false)}
                                          className="px-3 py-1.5 rounded-lg bg-[#00BFFF]/20 hover:bg-[#00BFFF]/35 text-[#7FDBFF] font-head font-bold text-xs"
                                        >
                                          {m.player2_name} Wins
                                        </button>
                                      )}
                                      {detail.format === "swiss" && m.player2_id && (
                                        <button
                                          type="button"
                                          disabled={reportingMatchId === m.id}
                                          onClick={() => handleReportMatch(m.id, null, true)}
                                          className="px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-white/80 font-head font-bold text-xs"
                                        >
                                          Draw
                                        </button>
                                      )}
                                    </div>
                                  )}
                                </div>
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Standings Table */}
                  <div className="glass rounded-3xl p-5 border border-white/10 space-y-3" data-testid="standings-table">
                    <h3 className="font-display text-lg font-bold text-white flex items-center gap-2">
                      <Award className="w-4 h-4 text-[#F2A900]" /> Live Standings
                    </h3>

                    {(!detail.standings || detail.standings.length === 0) ? (
                      <p className="text-xs font-head text-white/45 py-4 text-center">
                        Standings update automatically as competitors register and report matches.
                      </p>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-left font-head text-xs sm:text-sm">
                          <thead>
                            <tr className="border-b border-white/10 text-white/45 text-[11px] uppercase tracking-wider">
                              <th className="py-2 pr-3">#</th>
                              <th className="py-2 pr-3">Player</th>
                              <th className="py-2 pr-3">Deck</th>
                              <th className="py-2 pr-3 text-center">W-L-D</th>
                              <th className="py-2 pr-3 text-right">Pts</th>
                              <th className="py-2 text-right">OMW%</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-white/5">
                            {detail.standings.map((row) => (
                              <tr key={row.participant_id} className="hover:bg-white/[0.02]">
                                <td className="py-2.5 pr-3 font-num font-bold text-[#F2A900]">
                                  {row.rank}
                                </td>
                                <td className="py-2.5 pr-3 font-bold text-white">{row.player_name}</td>
                                <td className="py-2.5 pr-3 text-white/75">{row.deck_name}</td>
                                <td className="py-2.5 pr-3 text-center font-num text-white/80">
                                  {row.wins}-{row.losses}-{row.draws}
                                </td>
                                <td className="py-2.5 pr-3 text-right font-num font-bold text-[#22E07B]">
                                  {row.points}
                                </td>
                                <td className="py-2.5 text-right font-num text-white/60">
                                  {row.omw_pct ?? 0}%
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </>
          ) : null}
        </div>
      )}

      {/* Create Tournament Modal */}
      {showCreateModal && (
        <div
          className="fixed inset-0 z-[120] bg-black/80 backdrop-blur-md flex items-center justify-center p-4"
          onClick={() => setShowCreateModal(false)}
        >
          <form
            onClick={(e) => e.stopPropagation()}
            onSubmit={handleCreateTournament}
            data-testid="create-tournament-form"
            className="w-full max-w-lg bg-[#0B0C10] border border-white/15 rounded-3xl p-6 space-y-4 shadow-2xl"
          >
            <div className="flex items-center justify-between pb-2 border-b border-white/10">
              <h2 className="font-display text-xl font-bold text-white flex items-center gap-2">
                <Trophy className="w-5 h-5 text-[#F2A900]" /> Host New Tournament
              </h2>
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="w-8 h-8 rounded-full bg-white/10 flex items-center justify-center text-white/70 hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div>
              <label className="block text-[11px] font-head uppercase tracking-wider text-white/50 font-bold mb-1">
                Tournament Title
              </label>
              <input
                type="text"
                required
                value={createForm.title}
                onChange={(e) => setCreateForm((p) => ({ ...p, title: e.target.value }))}
                data-testid="create-tournament-title"
                placeholder="e.g. Awakening Founders Cup"
                className="w-full bg-black/40 border border-white/15 rounded-xl px-3.5 py-2.5 text-sm text-white outline-none focus:border-[#F2A900]"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-head uppercase tracking-wider text-white/50 font-bold mb-1">
                  Format
                </label>
                <select
                  value={createForm.format}
                  onChange={(e) => setCreateForm((p) => ({ ...p, format: e.target.value }))}
                  className="w-full bg-black/40 border border-white/15 rounded-xl px-3 py-2.5 text-sm text-white outline-none focus:border-[#F2A900]"
                >
                  <option value="swiss">Swiss Rounds</option>
                  <option value="single_elimination">Single Elimination</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-head uppercase tracking-wider text-white/50 font-bold mb-1">
                  Max Players
                </label>
                <input
                  type="number"
                  min={2}
                  max={128}
                  value={createForm.max_players}
                  onChange={(e) => setCreateForm((p) => ({ ...p, max_players: e.target.value }))}
                  className="w-full bg-black/40 border border-white/15 rounded-xl px-3 py-2.5 text-sm text-white outline-none focus:border-[#F2A900]"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-head uppercase tracking-wider text-white/50 font-bold mb-1">
                  Organizer Name
                </label>
                <input
                  type="text"
                  value={createForm.organizer_name}
                  onChange={(e) => setCreateForm((p) => ({ ...p, organizer_name: e.target.value }))}
                  placeholder="Host handle"
                  className="w-full bg-black/40 border border-white/15 rounded-xl px-3 py-2.5 text-sm text-white outline-none focus:border-[#F2A900]"
                />
              </div>
              <div>
                <label className="block text-[11px] font-head uppercase tracking-wider text-white/50 font-bold mb-1">
                  Prize Pool (Glimmer)
                </label>
                <input
                  type="number"
                  min={0}
                  value={createForm.prize_pool_glimmer}
                  onChange={(e) => setCreateForm((p) => ({ ...p, prize_pool_glimmer: e.target.value }))}
                  className="w-full bg-black/40 border border-white/15 rounded-xl px-3 py-2.5 text-sm text-white outline-none focus:border-[#F2A900]"
                />
              </div>
            </div>

            <div>
              <label className="block text-[11px] font-head uppercase tracking-wider text-white/50 font-bold mb-1">
                Description
              </label>
              <textarea
                rows={2}
                value={createForm.description}
                onChange={(e) => setCreateForm((p) => ({ ...p, description: e.target.value }))}
                placeholder="Match schedule, Discord check-in instructions, and prize breakdown…"
                className="w-full bg-black/40 border border-white/15 rounded-xl px-3.5 py-2 text-sm text-white outline-none focus:border-[#F2A900]"
              />
            </div>

            <div className="flex justify-end gap-2.5 pt-2">
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="px-4 py-2.5 rounded-xl glass text-sm font-head text-white/80"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={creating}
                data-testid="create-tournament-submit"
                className="px-5 py-2.5 rounded-xl bg-[#F2A900] text-black font-head font-bold text-sm hover:bg-[#ffc21f] disabled:opacity-60"
              >
                {creating ? "Creating…" : "Create Tournament"}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Inspect Participant Deck Modal */}
      {inspectParticipant && (
        <div
          className="fixed inset-0 z-[120] bg-black/80 backdrop-blur-md flex items-center justify-center p-4"
          onClick={() => setInspectParticipant(null)}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-xl bg-[#0B0C10] border border-white/15 rounded-3xl p-6 space-y-4 shadow-2xl max-h-[85dvh] flex flex-col"
          >
            <div className="flex items-center justify-between pb-2 border-b border-white/10">
              <div>
                <h3 className="font-display text-xl font-bold text-[#F2A900]">
                  {inspectParticipant.deck_name}
                </h3>
                <p className="font-head text-xs text-white/55">
                  Piloted by {inspectParticipant.player_name} · {inspectParticipant.card_count || 40} cards
                </p>
              </div>
              <button
                type="button"
                onClick={() => setInspectParticipant(null)}
                className="w-8 h-8 rounded-full bg-white/10 flex items-center justify-center text-white/70 hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="overflow-y-auto space-y-1.5 pr-1 flex-1">
              {(inspectParticipant.deck_cards || []).map((c, idx) => {
                const fac = factionCfg(c.faction);
                return (
                  <div
                    key={`${c.id || c.name}-${idx}`}
                    className="flex items-center justify-between px-3 py-2 rounded-xl bg-white/5 border border-white/5 text-xs font-head"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <span
                        className="w-6 h-6 rounded flex items-center justify-center font-num font-bold text-black shrink-0"
                        style={{ background: fac.color }}
                      >
                        {c.cost ?? 0}
                      </span>
                      <span className="font-semibold text-white truncate">{c.name}</span>
                      <span className="text-white/40 shrink-0">{c.card_type}</span>
                    </div>
                    <span className="font-num font-bold text-[#F2A900] shrink-0">x{c.count}</span>
                  </div>
                );
              })}
            </div>

            <div className="flex flex-wrap gap-2 pt-2 border-t border-white/10">
              <button
                type="button"
                onClick={() => handleCopyCode(inspectParticipant.deck_code, inspectParticipant.deck_name)}
                className="flex-1 py-2.5 rounded-xl bg-[#00BFFF]/20 text-[#7FDBFF] font-head font-bold text-xs inline-flex items-center justify-center gap-1.5"
              >
                <Copy className="w-3.5 h-3.5" /> Copy Deck Code
              </button>
              <button
                type="button"
                onClick={() => handleCopyShareLink(inspectParticipant.deck_code, inspectParticipant.deck_name)}
                className="flex-1 py-2.5 rounded-xl bg-[#9B30FF]/20 text-[#C77DFF] font-head font-bold text-xs inline-flex items-center justify-center gap-1.5"
              >
                <Link2 className="w-3.5 h-3.5" /> Copy Share Link
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
