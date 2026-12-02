import React, { useEffect, useState, useCallback, useMemo } from "react";
import { toast } from "sonner";
import { Search, Plus, Trash2, Heart, Users, BookOpen, Download, ArrowLeft, Zap, Sword, MessageSquare, Send, Award, Clock, TrendingUp, Upload, Activity, Layers, Copy, Link2 } from "lucide-react";
import { api } from "@/lib/api";
import { HoverCard, HoverCardTrigger, HoverCardContent } from "@/components/ui/hover-card";
import DeckEditor from "./DeckEditor";
import CardTemplate from "@/components/CardTemplate";
import { useAuth } from "@/lib/auth";
import DeckAnalytics from "@/components/DeckAnalytics";
import {
  encodeDeckCode,
  decodeDeckCode,
  resolveDeckEntries,
  buildDeckShareUrl,
  extractDeckCodeFromSearch,
  copyTextToClipboard,
} from "@/lib/deckCode";

const LEGACY_STORE_KEY = "glimmerfall_decks"; // for one-time migration

export default function DeckBuilder() {
  const [view, setView] = useState("hub");
  const [activeTab, setActiveTab] = useState("community");
  const [allDecks, setAllDecks] = useState([]);
  const [myDecks, setMyDecks] = useState([]);
  const [cards, setCards] = useState([]);
  const [viewDeck, setViewDeck] = useState(null);
  const [modalTab, setModalTab] = useState("cards"); // cards | analytics
  const [editorInitialDeck, setEditorInitialDeck] = useState(null);
  const [comments, setComments] = useState([]);
  const [newComment, setNewComment] = useState("");
  const [sort, setSort] = useState("upvotes"); // upvotes | newest | trending
  const [importCodeInput, setImportCodeInput] = useState("");
  const [handledUrlCode, setHandledUrlCode] = useState(false);

  const { user } = useAuth();

  const viewDeckEntries = useMemo(() => {
    if (!viewDeck || !viewDeck.cards) return [];
    return viewDeck.cards.map((c) => {
      const card = cards.find((fc) => fc.name === c.card_name || fc.id === c.card_name || fc.id === c.id);
      return { card, count: c.count || 1 };
    }).filter((e) => e.card);
  }, [viewDeck, cards]);

  // Refresh community decks according to sort
  const refreshCommunity = useCallback(() => {
    api
      .get(`/decks/community?sort=${sort}`)
      .then((r) => setAllDecks(r.data))
      .catch(() => {});
  }, [sort]);

  // Refresh caller's server-side personal decks
  const refreshMyDecks = useCallback(async () => {
    if (!user) {
      // Anonymous: fall back to legacy localStorage so print/proxy still works.
      try {
        const raw = localStorage.getItem(LEGACY_STORE_KEY);
        setMyDecks(raw ? JSON.parse(raw) : []);
      } catch {
        setMyDecks([]);
      }
      return;
    }
    try {
      const r = await api.get("/auth/me/decks");
      // Normalize to old shape ({id, name, cards:[{id,name,count}]})
      const decks = (r.data || []).map((d) => ({
        id: d.id,
        name: d.deck_name,
        is_public: d.is_public,
        server: true,
        cards: (d.cards || []).map((c) => ({
          id: c.card_id || c.card_name,
          name: c.card_name,
          count: c.count,
        })),
      }));
      setMyDecks(decks);
    } catch (e) {
      setMyDecks([]);
    }
  }, [user]);

  // One-time migration: if the user just logged in and has localStorage decks,
  // upload them to the server, then wipe localStorage so it never re-syncs.
  const migrateLocalDecks = useCallback(async () => {
    if (!user) return;
    let raw;
    try {
      raw = localStorage.getItem(LEGACY_STORE_KEY);
      if (!raw) return;
      const arr = JSON.parse(raw);
      if (!Array.isArray(arr) || arr.length === 0) {
        localStorage.removeItem(LEGACY_STORE_KEY);
        return;
      }
      toast.info(`Migrating ${arr.length} local deck${arr.length === 1 ? "" : "s"} to your account…`);
      let migrated = 0;
      for (const d of arr) {
        try {
          await api.post("/auth/me/decks", {
            deck_name: d.name || "Untitled",
            deck_cards: (d.cards || []).map((c) => ({
              card_name: c.name || c.id,
              count: c.count,
            })),
          });
          migrated++;
        } catch (e) {}
      }
      if (migrated > 0) {
        toast.success(`Migrated ${migrated} deck${migrated === 1 ? "" : "s"} to your account`);
      }
      localStorage.removeItem(LEGACY_STORE_KEY);
      refreshMyDecks();
    } catch (e) {}
  }, [user, refreshMyDecks]);

  useEffect(() => {
    if (view !== "hub") return;
    api.get("/decks").then((r) => setAllDecks(r.data)).catch(() => {});
    api.get("/cards").then((r) => setCards(r.data)).catch(() => {});
    refreshMyDecks();
    migrateLocalDecks();

    const params = new URLSearchParams(window.location.search);
    if (params.get("tab") === "precon") setActiveTab("precon");
  }, [view, refreshMyDecks, migrateLocalDecks]);

  useEffect(() => {
    if (handledUrlCode || cards.length === 0) return;
    const urlCode = typeof window !== "undefined" ? extractDeckCodeFromSearch(window.location.search) : "";
    if (urlCode) {
      const decoded = decodeDeckCode(urlCode, cards);
      if (decoded.cards.length > 0) {
        setEditorInitialDeck({
          name: "Shared Deck",
          cards: decoded.cards.map(({ card, count }) => ({ id: card.id, name: card.name, count })),
        });
        setView("editor");
        toast.success(`Loaded ${decoded.totalCards} cards from shared deck link!`);
      }
      setHandledUrlCode(true);
    }
  }, [cards, handledUrlCode]);

  useEffect(() => {
    if (view !== "hub") return;
    if (activeTab === "community") refreshCommunity();
  }, [activeTab, sort, view, refreshCommunity]);

  useEffect(() => {
    if (viewDeck?.id) {
      api.get(`/decks/${viewDeck.id}/comments`).then(r => setComments(r.data)).catch(console.error);
    }
  }, [viewDeck]);

  const handleLike = async (deckId) => {
    if (!user) return toast.error("Log in to like decks.");
    try {
      const r = await api.post(`/decks/${deckId}/like`);
      setAllDecks(prev => prev.map(d => d.id === deckId ? { ...d, liked_by_me: r.data.liked, likes_count: r.data.likes_count } : d));
      if (viewDeck?.id === deckId) {
        setViewDeck(prev => ({ ...prev, liked_by_me: r.data.liked, likes_count: r.data.likes_count }));
      }
    } catch (err) {
      toast.error("Failed to toggle like.");
    }
  };

  const handleCommentSubmit = async (e) => {
    e.preventDefault();
    if (!user) return toast.error("Log in to comment.");
    if (!newComment.trim()) return;
    try {
      await api.post(`/decks/${viewDeck.id}/comments`, { content: newComment });
      setNewComment("");
      const r = await api.get(`/decks/${viewDeck.id}/comments`);
      setComments(r.data);
      toast.success("Comment posted!");
    } catch (err) {
      toast.error("Failed to post comment.");
    }
  };

  const importDeck = async (deck) => {
    // Community deck -> clone to caller's private deck list (server-side).
    if (!user) {
      // Anonymous fallback: keep the old localStorage import.
      const resolvedCards = [];
      (deck.cards || []).forEach(c => {
        const found = cards.find(fullCard => fullCard.name === (c.card_name || c.name));
        if (found) {
          resolvedCards.push({ id: found.id, name: found.name, count: c.count });
        } else if (c.id) {
          resolvedCards.push(c);
        }
      });
      const entry = {
        id: Date.now(),
        name: deck.deck_name || deck.name,
        cards: resolvedCards,
      };
      const next = [entry, ...myDecks].slice(0, 20);
      setMyDecks(next);
      localStorage.setItem(LEGACY_STORE_KEY, JSON.stringify(next));
      toast.success(`Imported "${entry.name}" to My Decks (login to sync to your account).`);
      return;
    }
    try {
      await api.post(`/decks/${deck.id}/clone`);
      toast.success(`Cloned "${deck.deck_name || deck.name}" to My Decks!`);
      refreshMyDecks();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to clone deck.");
    }
  };

  const deleteDeck = async (id) => {
    // Server-backed personal decks
    if (user) {
      try {
        await api.delete(`/auth/me/decks/${id}`);
        setMyDecks((prev) => prev.filter((d) => d.id !== id));
        toast.success("Deck deleted.");
      } catch (err) {
        toast.error(err.response?.data?.detail || "Failed to delete deck.");
      }
      return;
    }
    // Anonymous localStorage fallback
    const next = myDecks.filter((d) => d.id !== id);
    setMyDecks(next);
    localStorage.setItem(LEGACY_STORE_KEY, JSON.stringify(next));
    toast.success("Deck deleted.");
  };

  const deleteCommunityDeck = async (id) => {
    if (!window.confirm("Delete this deck permanently?")) return;
    try {
      await api.delete(`/decks/${id}`);
      setAllDecks(prev => prev.filter(d => d.id !== id));
      toast.success("Deck deleted.");
    } catch (e) {
      toast.error(e.response?.data?.detail || "Failed to delete deck");
    }
  };

  const getDeckCodeForDeck = (deckObj) => {
    const entries = resolveDeckEntries(deckObj, cards);
    if (entries.length > 0) return encodeDeckCode(entries, { portable: true });
    return encodeDeckCode(deckObj?.cards || [], { portable: true });
  };

  const handleCopyDeckCode = async (deckObj) => {
    const code = getDeckCodeForDeck(deckObj);
    if (!code) return toast.error("Could not generate deck code (cards not loaded yet).");
    const ok = await copyTextToClipboard(code);
    if (ok) toast.success(`Copied deck code for "${deckObj.deck_name || deckObj.name}"!`);
    else toast.info(code);
  };

  const handleCopyDeckLink = async (deckObj) => {
    const code = getDeckCodeForDeck(deckObj);
    if (!code) return toast.error("Could not generate share link.");
    const url = buildDeckShareUrl(code, "/decks");
    const ok = await copyTextToClipboard(url);
    if (ok) toast.success("Shareable deck link copied!");
    else toast.info(url);
  };

  const handleImportFromCode = (e) => {
    e.preventDefault();
    if (!importCodeInput.trim()) return toast.error("Paste a deck code or share link.");
    const decoded = decodeDeckCode(importCodeInput, cards);
    if (decoded.cards.length === 0) {
      return toast.error(decoded.errors[0] || "Invalid deck code.");
    }
    setEditorInitialDeck({
      name: "Imported Deck",
      cards: decoded.cards.map(({ card, count }) => ({ id: card.id, name: card.name, count })),
    });
    setImportCodeInput("");
    setView("editor");
    toast.success(`Imported ${decoded.totalCards} cards into Deck Editor!`);
  };

  if (view === "editor") {
    return <DeckEditor onExit={() => setView("hub")} initialDeck={editorInitialDeck} />;
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-10" data-testid="deck-hub-page">
      {/* Landing Header */}
      <div className="text-center max-w-4xl mx-auto mb-6 sm:mb-8">
        <h1 className="font-display text-3xl sm:text-5xl md:text-6xl font-black text-transparent bg-clip-text bg-gradient-to-r from-[#00BFFF] to-[#F2A900] drop-shadow-[0_0_20px_rgba(242,169,0,0.4)] mb-3 sm:mb-5 uppercase tracking-wider">
          The Deck Hub
        </h1>
        <p className="font-head text-white/75 text-sm sm:text-lg leading-relaxed">
          Browse official theme decks, study community brews, and forge your own 40-card battle lists.
        </p>
      </div>

      {/* Quick Import by Deck Code */}
      <form
        onSubmit={handleImportFromCode}
        className="max-w-2xl mx-auto mb-6 sm:mb-8 glass rounded-2xl p-2.5 sm:p-3 border border-white/10 flex flex-col sm:flex-row gap-2"
      >
        <input
          type="text"
          value={importCodeInput}
          onChange={(e) => setImportCodeInput(e.target.value)}
          data-testid="hub-import-code-input"
          placeholder="Paste a GF1: deck code or share URL to open in Deck Editor…"
          className="flex-1 min-w-0 bg-black/40 border border-white/10 rounded-xl px-3.5 py-2 text-xs sm:text-sm text-white outline-none focus:border-[#00BFFF]/60 font-head"
        />
        <button
          type="submit"
          data-testid="hub-import-code-btn"
          className="px-4 py-2 rounded-xl bg-[#22E07B]/20 border border-[#22E07B]/40 text-[#22E07B] hover:bg-[#22E07B]/30 font-head font-bold text-xs sm:text-sm inline-flex items-center justify-center gap-1.5 shrink-0"
        >
          <Upload className="w-4 h-4" /> Import Deck Code
        </button>
      </form>

      {/* Mobile-First Segmented Tabs */}
      <div className="grid grid-cols-3 sm:flex sm:justify-center gap-2 sm:gap-4 mb-6 sm:mb-8 border-b border-white/10 pb-4">
        <button 
          onClick={() => setActiveTab("precon")}
          className={`px-3 sm:px-7 py-2.5 sm:py-3 rounded-2xl sm:rounded-full font-display font-bold text-xs sm:text-base transition-all ${activeTab === "precon" ? "bg-[#9B30FF] text-white shadow-[0_0_20px_rgba(155,48,255,0.5)]" : "glass text-white/60 hover:text-white"}`}
        >
          Starter
        </button>
        <button 
          onClick={() => setActiveTab("community")}
          className={`px-3 sm:px-7 py-2.5 sm:py-3 rounded-2xl sm:rounded-full font-display font-bold text-xs sm:text-base transition-all ${activeTab === "community" ? "bg-[#F2A900] text-black shadow-[0_0_20px_rgba(242,169,0,0.5)]" : "glass text-white/60 hover:text-white"}`}
        >
          Community
        </button>
        <button 
          onClick={() => setActiveTab("my-decks")}
          className={`px-3 sm:px-7 py-2.5 sm:py-3 rounded-2xl sm:rounded-full font-display font-bold text-xs sm:text-base transition-all ${activeTab === "my-decks" ? "bg-[#00BFFF] text-black shadow-[0_0_20px_rgba(0,191,255,0.5)]" : "glass text-white/60 hover:text-white"}`}
        >
          My Decks
        </button>
      </div>

      {/* Tab Content */}
      {activeTab === "precon" && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {allDecks.filter(d => d.is_preconstructed).map(deck => {
            const themeColor = deck.deck_name === "Solar Singularity" ? "#F2A900" :
                          deck.deck_name === "Gaia's Loop" ? "#22E07B" :
                          deck.deck_name === "Fractured Continuum" ? "#38CCFF" :
                          deck.deck_name === "The Graveglass Veil" ? "#9B30FF" : "#ffffff";
            return (
            <div key={deck.id} className="glass-strong rounded-2xl p-6 relative group overflow-hidden border transition-colors"
                 style={{ borderColor: `${themeColor}4D` }}
                 onMouseEnter={(e) => e.currentTarget.style.borderColor = themeColor}
                 onMouseLeave={(e) => e.currentTarget.style.borderColor = `${themeColor}4D`}>
              <div className="absolute top-0 right-0 p-4 opacity-5 pointer-events-none"><BookOpen className="w-24 h-24" style={{ color: themeColor }} /></div>
              <div className="flex justify-between items-start mb-4 relative z-10">
                <div>
                  <h3 className="font-display text-xl font-bold" style={{ color: themeColor }}>{deck.deck_name}</h3>
                  <p className="font-head text-sm text-white/50">Official Theme Deck</p>
                </div>
                <button 
                  onClick={() => handleLike(deck.id)}
                  className={`flex items-center gap-1.5 text-xs font-bold transition-colors ${deck.liked_by_me ? "text-[#FF5252] drop-shadow-[0_0_8px_rgba(255,82,82,0.6)]" : "text-white/40 hover:text-[#FF5252]"}`}
                >
                  <Heart className={`w-4 h-4 ${deck.liked_by_me ? "fill-current" : ""}`} /> 
                  {deck.likes_count || 0}
                </button>
              </div>
              <div className="flex gap-2 mt-6 relative z-10">
                <button onClick={() => setViewDeck(deck)} className="flex-1 py-2 rounded-xl bg-white/5 hover:bg-white/10 font-head text-sm transition-colors border border-white/10 hover:border-white/20">
                  View List
                </button>
                <button onClick={() => importDeck(deck)} className="flex-1 py-2 rounded-xl bg-[#00BFFF]/20 text-[#00BFFF] hover:bg-[#00BFFF]/40 font-head text-sm transition-colors flex items-center justify-center gap-2">
                  <Download className="w-4 h-4" /> Import
                </button>
                <button
                  onClick={() => handleCopyDeckCode(deck)}
                  title="Copy Deck Code"
                  className="px-2.5 py-2 rounded-xl bg-white/5 hover:bg-white/15 text-white/80 transition-colors"
                >
                  <Copy className="w-4 h-4" />
                </button>
                <button
                  onClick={() => handleCopyDeckLink(deck)}
                  title="Copy Share Link"
                  className="px-2.5 py-2 rounded-xl bg-[#9B30FF]/20 hover:bg-[#9B30FF]/35 text-[#C77DFF] transition-colors"
                >
                  <Link2 className="w-4 h-4" />
                </button>
              </div>
            </div>
            );
          })}
          {allDecks.filter(d => d.is_preconstructed).length === 0 && (
            <div className="col-span-full py-20 text-center text-white/40 font-head">
              No preconstructed decks available yet.
            </div>
          )}
        </div>
      )}

      {activeTab === "community" && (
        <>
        <div className="flex flex-wrap justify-start sm:justify-end mb-6 gap-2">
          <button
            onClick={() => setSort("upvotes")}
            data-testid="community-sort-upvotes"
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-full font-head text-sm transition-all ${sort === "upvotes" ? "bg-[#F2A900] text-black" : "glass text-white/60 hover:text-white"}`}
          >
            <Award className="w-4 h-4" /> Most Upvoted
          </button>
          <button
            onClick={() => setSort("trending")}
            data-testid="community-sort-trending"
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-full font-head text-sm transition-all ${sort === "trending" ? "bg-[#F2A900] text-black" : "glass text-white/60 hover:text-white"}`}
          >
            <TrendingUp className="w-4 h-4" /> Trending 7d
          </button>
          <button
            onClick={() => setSort("newest")}
            data-testid="community-sort-newest"
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-full font-head text-sm transition-all ${sort === "newest" ? "bg-[#F2A900] text-black" : "glass text-white/60 hover:text-white"}`}
          >
            <Clock className="w-4 h-4" /> Newest
          </button>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {allDecks.filter(d => !d.is_preconstructed).map(deck => (
            <div key={deck.id} className="glass-strong rounded-2xl p-6 relative group overflow-hidden border border-white/10 hover:border-[#F2A900]/50 transition-colors">
              <div className="flex justify-between items-start mb-4">
                <div>
                  <h3 className="font-display text-xl font-bold text-[#F2A900]">{deck.deck_name}</h3>
                  <p className="font-head text-sm text-white/50">By {deck.username}</p>
                </div>
                <button 
                  onClick={() => handleLike(deck.id)}
                  className={`flex items-center gap-1.5 text-xs font-bold transition-colors ${deck.liked_by_me ? "text-[#FF5252] drop-shadow-[0_0_8px_rgba(255,82,82,0.6)]" : "text-white/40 hover:text-[#FF5252]"}`}
                >
                  <Heart className={`w-4 h-4 ${deck.liked_by_me ? "fill-current" : ""}`} /> 
                  {deck.likes_count || 0}
                </button>
              </div>
              
              <div className="flex gap-2 mt-6">
                <button onClick={() => setViewDeck(deck)} className="flex-1 py-2 rounded-xl bg-white/5 hover:bg-white/10 font-head text-sm transition-colors border border-white/10 hover:border-white/20">
                  View List
                </button>
                <button onClick={() => importDeck(deck)} className="flex-1 py-2 rounded-xl bg-[#00BFFF]/20 text-[#00BFFF] hover:bg-[#00BFFF]/40 font-head text-sm transition-colors flex items-center justify-center gap-2">
                  <Download className="w-4 h-4" /> Import
                </button>
                <button
                  onClick={() => handleCopyDeckCode(deck)}
                  title="Copy Deck Code"
                  className="px-2.5 py-2 rounded-xl bg-white/5 hover:bg-white/15 text-white/80 transition-colors"
                >
                  <Copy className="w-4 h-4" />
                </button>
                <button
                  onClick={() => handleCopyDeckLink(deck)}
                  title="Copy Share Link"
                  className="px-2.5 py-2 rounded-xl bg-[#9B30FF]/20 hover:bg-[#9B30FF]/35 text-[#C77DFF] transition-colors"
                >
                  <Link2 className="w-4 h-4" />
                </button>
                {user && user.nickname === deck.username && (
                  <button onClick={() => deleteCommunityDeck(deck.id)} className="px-3 py-2 rounded-xl bg-red-500/20 text-red-500 hover:bg-red-500/40 font-head transition-colors" title="Delete Deck">
                    <Trash2 className="w-4 h-4" />
                  </button>
                )}
              </div>
            </div>
          ))}
          {allDecks.filter(d => !d.is_preconstructed).length === 0 && (
            <div className="col-span-full py-20 text-center text-white/40 font-head">
              No community decks found yet. Be the first to publish one from your arsenal!
            </div>
          )}
        </div>
        </>
      )}

      {activeTab === "my-decks" && (
        <div>
          <div className="flex flex-col sm:flex-row sm:justify-between sm:items-center gap-3 mb-6 border-b border-white/10 pb-4">
            <h2 className="font-display text-2xl font-bold text-white uppercase tracking-widest">Your Arsenal</h2>
            <button 
              onClick={() => { setEditorInitialDeck(null); setView("editor"); }}
              className="w-full sm:w-auto justify-center px-6 py-3 rounded-full bg-gradient-to-r from-purple-500 to-[#00BFFF] text-white font-bold font-head shadow-[0_0_20px_rgba(0,191,255,0.4)] hover:scale-105 transition-transform flex items-center gap-2"
            >
              <Plus className="w-5 h-5" /> Create New Deck
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {myDecks.map(deck => (
              <div key={deck.id} className="glass rounded-2xl p-6 relative group border border-white/5 hover:border-[#00BFFF]/50 transition-colors">
                <div className="flex items-start justify-between gap-2 mb-1">
                  <h3 className="font-display text-xl font-bold text-white truncate" title={deck.name}>{deck.name}</h3>
                  {deck.server && (
                    deck.is_public ? (
                      <span title="Published to Community" className="text-[10px] font-head font-bold uppercase tracking-widest text-[#F2A900] bg-[#F2A900]/15 border border-[#F2A900]/30 px-2 py-0.5 rounded-full shrink-0">Public</span>
                    ) : (
                      <span title="Private (only you)" className="text-[10px] font-head font-bold uppercase tracking-widest text-white/40 bg-white/5 border border-white/10 px-2 py-0.5 rounded-full shrink-0">Private</span>
                    )
                  )}
                </div>
                <p className="font-head text-sm text-white/40 mb-6">{deck.cards.reduce((acc, c) => acc + c.count, 0)} Cards</p>

                <div className="flex gap-2 flex-wrap">
                  <button onClick={() => {
                    const resolved = { ...deck, cards: deck.cards.map(c => ({ card_name: c.name || c.id, count: c.count })) };
                    setViewDeck(resolved);
                  }} className="flex-1 py-2 rounded-xl bg-white/5 hover:bg-white/10 font-head text-sm transition-colors border border-white/10 hover:border-white/20">
                    View
                  </button>
                  <button onClick={() => { setEditorInitialDeck(deck); setView("editor"); }} className="flex-1 py-2 rounded-xl bg-[#F2A900]/20 text-[#F2A900] hover:bg-[#F2A900]/40 font-head text-sm transition-colors flex items-center justify-center gap-2">
                    Edit
                  </button>
                  <button
                    onClick={() => handleCopyDeckCode(deck)}
                    title="Copy Deck Code"
                    className="px-3 py-2 rounded-xl bg-white/5 hover:bg-white/15 text-white/80 font-head text-xs transition-colors"
                  >
                    <Copy className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => handleCopyDeckLink(deck)}
                    title="Copy Share Link"
                    className="px-3 py-2 rounded-xl bg-[#9B30FF]/20 hover:bg-[#9B30FF]/35 text-[#C77DFF] font-head text-xs transition-colors"
                  >
                    <Link2 className="w-4 h-4" />
                  </button>
                  {deck.server && user && (
                    deck.is_public ? (
                      <button
                        onClick={async () => {
                          try {
                            await api.post(`/auth/me/decks/${deck.id}/unpublish`);
                            toast.success("Deck unpublished.");
                            refreshMyDecks();
                          } catch (e) { toast.error("Unpublish failed"); }
                        }}
                        title="Unpublish from Community"
                        className="px-3 py-2 rounded-xl bg-red-500/15 text-red-300 hover:bg-red-500/30 font-head text-xs transition-colors"
                      >
                        <Upload className="w-4 h-4 rotate-180" />
                      </button>
                    ) : (
                      <button
                        onClick={async () => {
                          try {
                            await api.post(`/auth/me/decks/${deck.id}/publish`);
                            toast.success("Deck published to Community!");
                            refreshMyDecks();
                            refreshCommunity();
                          } catch (e) { toast.error("Publish failed"); }
                        }}
                        title="Publish to Community"
                        className="px-3 py-2 rounded-xl bg-[#00BFFF]/20 text-[#00BFFF] hover:bg-[#00BFFF]/40 font-head text-xs transition-colors"
                      >
                        <Upload className="w-4 h-4" />
                      </button>
                    )
                  )}
                  <button onClick={() => deleteDeck(deck.id)} className="w-10 h-10 flex items-center justify-center rounded-xl bg-red-500/10 text-red-400 hover:bg-red-500/20 transition-colors border border-red-500/10">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
            {myDecks.length === 0 && (
              <div className="col-span-full py-20 text-center text-white/40 font-head glass rounded-3xl">
                You haven't built or imported any decks yet! Start forging your first deck.
              </div>
            )}
          </div>
        </div>
      )}

      {/* Deck View Modal */}
      {viewDeck && (
        <div className="fixed inset-0 z-[120] flex items-end sm:items-center justify-center bg-black/85 backdrop-blur-md p-0 sm:p-6">
          <div className="w-full max-w-5xl bg-[#0B0C10] border-t sm:border border-white/15 rounded-t-3xl sm:rounded-3xl shadow-2xl flex flex-col max-h-[92dvh] pb-safe">
            <div className="p-4 sm:p-6 border-b border-white/10 flex flex-col sm:flex-row sm:justify-between sm:items-center gap-3 bg-black/40 rounded-t-3xl shrink-0">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="font-display text-xl sm:text-3xl font-bold text-[#F2A900] uppercase tracking-wide">
                    {viewDeck.deck_name || viewDeck.name}
                  </h2>
                  {viewDeck.username && (
                    <p className="font-head text-white/50 text-xs sm:text-sm mt-0.5">
                      Built by <span className="text-white/80">{viewDeck.username}</span>
                    </p>
                  )}
                </div>
                <button
                  onClick={() => setViewDeck(null)}
                  className="sm:hidden p-2 rounded-full bg-white/10 text-white"
                >
                  <ArrowLeft className="w-5 h-5" />
                </button>
              </div>
              <div className="flex items-center justify-between sm:justify-end gap-2">
                <div className="flex items-center gap-1 bg-white/5 border border-white/10 rounded-xl p-1 w-full sm:w-auto">
                  <button
                    onClick={() => setModalTab("cards")}
                    className={`flex-1 sm:flex-initial px-3 py-1.5 rounded-lg text-xs font-head font-bold flex items-center justify-center gap-1.5 transition-all ${
                      modalTab === "cards" ? "bg-[#F2A900] text-black shadow-md" : "text-white/60 hover:text-white"
                    }`}
                  >
                    <Layers className="w-3.5 h-3.5" /> Cards ({viewDeckEntries.reduce((s, e) => s + (e.count || 0), 0)})
                  </button>
                  <button
                    onClick={() => setModalTab("analytics")}
                    className={`flex-1 sm:flex-initial px-3 py-1.5 rounded-lg text-xs font-head font-bold flex items-center justify-center gap-1.5 transition-all ${
                      modalTab === "analytics" ? "bg-[#00BFFF] text-black shadow-md" : "text-white/60 hover:text-white"
                    }`}
                  >
                    <Activity className="w-3.5 h-3.5" /> Analytics
                  </button>
                  <button
                    onClick={() => setModalTab("comments")}
                    className={`md:hidden flex-1 px-3 py-1.5 rounded-lg text-xs font-head font-bold flex items-center justify-center gap-1 transition-all ${
                      modalTab === "comments" ? "bg-[#9B30FF] text-white shadow-md" : "text-white/60"
                    }`}
                  >
                    <MessageSquare className="w-3.5 h-3.5" /> ({comments.length})
                  </button>
                </div>
                <button
                  onClick={() => setViewDeck(null)}
                  className="hidden sm:flex p-2 rounded-full hover:bg-white/10 transition-colors"
                >
                  <ArrowLeft className="w-6 h-6 text-white" />
                </button>
              </div>
            </div>

            <div className="p-4 sm:p-6 overflow-hidden flex-1 bg-black/20 flex flex-col md:flex-row gap-6 min-h-0">
              <div
                className={`${
                  modalTab === "comments" ? "hidden md:block" : "block"
                } flex-1 overflow-y-auto custom-scrollbar md:pr-4 md:border-r border-white/10`}
              >
                {modalTab === "analytics" ? (
                  <div className="py-2">
                    <DeckAnalytics deckEntries={viewDeckEntries} />
                  </div>
                ) : (
                  <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3 sm:gap-4 justify-items-center">
                    {viewDeck.cards.map((c, i) => {
                      const fullCard = cards.find(
                        (fc) => fc.name === c.card_name || fc.id === c.card_name || fc.id === c.id
                      );
                      if (!fullCard) return null;
                      return (
                        <div key={i} className="relative w-full max-w-[148px]">
                          <CardTemplate card={fullCard} size="sm" width="100%" tilt={false} />
                          <div className="absolute -top-2 -right-2 w-7 h-7 bg-black rounded-full border-2 border-[#F2A900] flex items-center justify-center font-num font-bold text-xs text-[#F2A900] z-10">
                            x{c.count}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              <div
                className={`${
                  modalTab === "comments" ? "flex" : "hidden md:flex"
                } w-full md:w-80 flex-col flex-1 md:flex-initial bg-black/30 rounded-2xl border border-white/5 overflow-hidden min-h-0`}
              >
                <div className="p-3.5 border-b border-white/10 flex justify-between items-center bg-black/40 shrink-0">
                  <h3 className="font-head font-bold text-sm flex items-center gap-2 text-white/80">
                    <MessageSquare className="w-4 h-4" /> Comments
                  </h3>
                  <button
                    onClick={() => handleLike(viewDeck.id)}
                    className={`flex items-center gap-1.5 text-xs font-bold transition-colors ${
                      viewDeck.liked_by_me ? "text-[#FF5252]" : "text-white/40 hover:text-[#FF5252]"
                    }`}
                  >
                    <Heart className={`w-4 h-4 ${viewDeck.liked_by_me ? "fill-current" : ""}`} />
                    {viewDeck.likes_count || 0}
                  </button>
                </div>
                <div className="flex-1 overflow-y-auto p-3.5 space-y-3 custom-scrollbar">
                  {comments.length === 0 ? (
                    <div className="text-white/30 text-sm italic text-center py-8">No comments yet.</div>
                  ) : (
                    comments.map((c) => (
                      <div key={c.id} className="bg-white/5 rounded-xl p-3 border border-white/5">
                        <div className="flex justify-between items-start mb-1">
                          <span className="text-xs font-bold text-[#00BFFF] truncate max-w-[140px]">
                            {c.user_email.split("@")[0]}
                          </span>
                          <span className="text-[10px] text-white/30">
                            {new Date(c.created_at).toLocaleDateString()}
                          </span>
                        </div>
                        <p className="text-xs sm:text-sm text-white/80 leading-relaxed">{c.content}</p>
                      </div>
                    ))
                  )}
                </div>
                <form onSubmit={handleCommentSubmit} className="p-3 border-t border-white/10 bg-black/40 flex gap-2 shrink-0">
                  <input
                    type="text"
                    value={newComment}
                    onChange={(e) => setNewComment(e.target.value)}
                    placeholder="Add a comment…"
                    className="flex-1 min-w-0 bg-white/5 border border-white/10 rounded-xl px-3 py-2 text-sm text-white focus:outline-none focus:border-[#00BFFF]/50"
                  />
                  <button
                    type="submit"
                    disabled={!newComment.trim()}
                    className="bg-[#00BFFF] text-black px-3 py-2 rounded-xl hover:bg-[#20caff] disabled:opacity-50"
                  >
                    <Send className="w-4 h-4" />
                  </button>
                </form>
              </div>
            </div>

            <div className="p-4 sm:p-5 border-t border-white/10 bg-black/40 flex flex-wrap gap-2.5 shrink-0">
              {viewDeck.username && (
                <button
                  onClick={() => {
                    importDeck(viewDeck);
                    setViewDeck(null);
                  }}
                  className="flex-1 sm:flex-initial px-5 py-2.5 rounded-2xl bg-[#00BFFF] text-black font-bold font-head text-sm flex items-center justify-center gap-2"
                >
                  <Download className="w-4 h-4" /> Import Deck
                </button>
              )}
              <button
                onClick={() => handleCopyDeckCode(viewDeck)}
                data-testid="modal-copy-deck-code"
                className="px-4 py-2.5 rounded-2xl bg-[#F2A900]/20 text-[#F2A900] hover:bg-[#F2A900]/30 font-bold font-head text-sm inline-flex items-center gap-2"
              >
                <Copy className="w-4 h-4" /> Copy Deck Code
              </button>
              <button
                onClick={() => handleCopyDeckLink(viewDeck)}
                data-testid="modal-copy-deck-link"
                className="px-4 py-2.5 rounded-2xl bg-[#9B30FF]/20 text-[#C77DFF] hover:bg-[#9B30FF]/30 font-bold font-head text-sm inline-flex items-center gap-2"
              >
                <Link2 className="w-4 h-4" /> Copy Share Link
              </button>
              <button
                onClick={() => setViewDeck(null)}
                className="flex-1 sm:flex-initial sm:ml-auto px-6 py-2.5 rounded-2xl glass text-white font-bold font-head text-sm"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
