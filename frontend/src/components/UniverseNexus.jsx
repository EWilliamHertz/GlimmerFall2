import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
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
    accent: "#F2A900",
    url: "https://www.glimmerfalltcg.com",
    description:
      "Tactical digital Battle Arena, 322-card First Edition Oracle, Deck Builder, and physical Collector Store.",
    equipmentDesc: "Mouse & Keyboard drag-and-drop Arena board, hover card zoom, and wide Deck Builder.",
    touchDesc: "Touch-first Arena card controls and mobile thumb navigation bar.",
  },
  {
    id: "mmorpg",
    label: "GlimmerFall Online",
    tag: "2D MMORPG",
    accent: "#38BDF8",
    url: "https://www.glimmerfall.online",
    description:
      "Explore 24 World Atlas zones, conquer Mythic Keystone Crypts, and battle in 3v3 Outpost Sieges.",
    equipmentDesc: "Mouse & Keyboard hotbars. Hides all on-screen Touch D-Pads.",
    touchDesc: "On-screen Touch D-Pad thumbstick with mobile Sprint, Target & Harvest buttons.",
  },
  {
    id: "manga",
    label: "GlimmerFall Manga",
    tag: "SEASON 1 MANGA",
    accent: "#C084FC",
    url: "https://www.manga.glimmerfall.online",
    description:
      "Read the canonical 10-chapter Season 1 story arc with synchronized official soundtrack.",
    equipmentDesc: "Keyboard Left/Right arrow navigation & desktop wide-page reader view.",
    touchDesc: "Touch-friendly swipe & vertical scroll optimized for tablets and phones.",
  },
  {
    id: "idle",
    label: "GlimmerFall Idle",
    tag: "IDLE RPG",
    accent: "#22E07B",
    url: "https://www.idle.glimmerfall.online",
    description:
      "Command 4-faction squads, level 7 canonical skills to 99, and harvest Glimmer across the Fractured Nexus.",
    equipmentDesc: "Mouse & Keyboard hotkeys. Hides mobile touch chrome for a clean desktop HUD.",
    touchDesc: "Touchscreen tap controls optimized for iPad and mobile play.",
  },
  {
    id: "crypts",
    label: "GlimmerFall: Crypts",
    tag: "ROGUELIKE",
    accent: "#F59E0B",
    url: "https://www.crypts.glimmerfall.online",
    description:
      "A twin-stick roguelike dungeon crawler featuring procedural exploration, diverse champions, and fast-paced combat.",
    equipmentDesc: "Mouse & Keyboard (WASD + Arrows/Mouse). Completely hides on-screen Touch D-Pads.",
    touchDesc: "On-screen Dual Virtual Sticks with thumb Rite, Flash & Bomb buttons.",
  },
  {
    id: "jrpg",
    label: "GlimmerFall Chronicles",
    tag: "FF-STYLE JRPG",
    accent: "#06B6D4",
    url: "https://www.jrpg.glimmerfall.online",
    description:
      "Classic turn-based CTB combat, 10 canonical chapters, faction combo chains, and 322 collectible card sockets.",
    equipmentDesc: "Keyboard movement & mouse-driven menus. Hides on-screen Touch D-Pad.",
    touchDesc: "On-screen Touch D-Pad & tap-to-target tactical menus.",
  },
];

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
          6 Worlds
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
                      One Fractured Nexus · Six Worlds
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

              {/* Global Equipment vs Touchscreen Selector */}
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

              {/* 6-World Grid */}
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
                      className={`group rounded-xl border p-4 flex flex-col justify-between transition ${
                        isCurrent
                          ? "border-[#F2A900]/70 bg-[#F2A900]/[0.08] shadow-[0_0_25px_rgba(242,169,0,0.12)]"
                          : "border-white/10 bg-white/[0.025] hover:border-[#F2A900]/50 hover:bg-white/[0.05]"
                      }`}
                    >
                      <div>
                        <div className="flex items-center justify-between gap-2 mb-2">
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
      <div className="glass rounded-3xl p-6 sm:p-8 border border-[#F2A900]/25 relative overflow-hidden">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(242,169,0,0.10),transparent_60%)]" />
        <div className="relative z-10 flex flex-col md:flex-row md:items-end justify-between gap-4 mb-6">
          <div>
            <div className="inline-flex items-center gap-2 text-xs font-head uppercase tracking-[0.25em] text-[#F2A900] mb-2">
              <Sparkles className="w-3.5 h-3.5" /> One Fractured Nexus · Six Worlds
            </div>
            <h2 className="font-display text-2xl sm:text-3xl font-black text-white">
              Explore the GlimmerFall Universe
            </h2>
            <p className="text-white/65 font-head text-sm mt-1 max-w-2xl">
              Every GlimmerFall card, champion, faction, and relic spans six interconnected digital and physical experiences. Choose your play mode and step into any realm.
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
                className={`rounded-2xl p-5 border transition-all flex flex-col justify-between group hover:-translate-y-0.5 ${
                  isCurrent
                    ? "bg-[#F2A900]/[0.08] border-[#F2A900]/50"
                    : "bg-black/45 border-white/10 hover:border-[#F2A900]/45"
                }`}
              >
                <div>
                  <div className="flex items-center justify-between gap-2 mb-2.5">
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
      className="relative min-h-[100dvh] w-full overflow-hidden bg-[#07080D] text-slate-100 select-none flex flex-col items-center justify-center px-4 py-8"
    >
      <div
        className="pointer-events-none absolute inset-0 bg-cover bg-center opacity-30 scale-105"
        style={{ backgroundImage: `url(${UNIVERSE_ASSETS.backdrop})` }}
      />
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-b from-[#07080D]/80 via-[#07080D]/60 to-[#07080D]" />
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(242,169,0,0.10)_0%,transparent_60%)]" />

      <AnimatePresence mode="wait">
        {step === "screen1" ? (
          <motion.div
            key="screen-1"
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -16, scale: 0.98 }}
            transition={{ duration: 0.35, ease: "easeOut" }}
            className="relative z-10 flex w-full max-w-3xl flex-col items-center text-center"
          >
            <div className="mb-4 flex items-center gap-5">
              {UNIVERSE_ASSETS.factions.map((f) => (
                <img key={f.name} src={f.src} alt={f.name} className="h-8 w-8 object-contain opacity-85" />
              ))}
            </div>

            <img
              src={UNIVERSE_ASSETS.logo}
              onError={(e) => {
                e.currentTarget.onerror = null;
                e.currentTarget.src = UNIVERSE_ASSETS.logoFallback;
              }}
              alt="GlimmerFall"
              className="mb-3 w-28 h-28 sm:w-36 sm:h-36 object-contain drop-shadow-[0_0_28px_rgba(242,169,0,0.38)]"
            />

            <h1 className="font-display text-3xl sm:text-5xl font-black tracking-[0.14em] text-white mb-2">
              GLIMMER<span className="text-[#F2A900]">FALL</span>
            </h1>

            <p className="mb-7 text-xs sm:text-sm uppercase tracking-[0.28em] text-[#F2A900]/90 font-medium">
              One Fractured Nexus · Six Worlds
            </p>

            <motion.button
              whileHover={{ scale: 1.03 }}
              whileTap={{ scale: 0.97 }}
              onClick={() => setStep("screen2")}
              data-testid="splash-enter-nexus"
              className="group inline-flex items-center gap-3 rounded-xl border border-[#F2A900]/60 bg-gradient-to-b from-[#F2A900]/25 to-[#F2A900]/10 px-9 py-4 text-sm sm:text-base font-semibold tracking-[0.18em] uppercase text-[#FCE39D] shadow-[0_0_35px_rgba(242,169,0,0.22)] backdrop-blur-md transition hover:border-[#F2A900] hover:bg-[#F2A900]/25 cursor-pointer"
            >
              <Sparkles className="h-4 w-4 text-[#F2A900]" />
              <span>Enter the Nexus</span>
              <ChevronRight className="h-4 w-4 text-[#F2A900] transition-transform group-hover:translate-x-1" />
            </motion.button>

            <div className="mt-9 w-full border-t border-white/10 pt-5">
              <p className="mb-3 text-[11px] uppercase tracking-[0.2em] text-slate-400">
                GlimmerFall Universe Network
              </p>
              <div className="flex flex-wrap items-center justify-center gap-2">
                {UNIVERSE_SITES.map((site) => (
                  <a
                    key={site.id}
                    href={site.id === "tcg" ? "#enter" : buildUniverseHref(site.url, controlMode)}
                    onClick={(e) => {
                      if (site.id === "tcg") {
                        e.preventDefault();
                        setStep("screen2");
                      }
                    }}
                    className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs backdrop-blur-sm transition ${
                      site.id === "tcg"
                        ? "border-[#F2A900]/60 bg-[#F2A900]/15 text-[#FCE39D]"
                        : "border-white/10 bg-white/[0.03] text-slate-300 hover:border-[#F2A900]/50 hover:text-[#F2A900]"
                    }`}
                  >
                    <span>{site.tag}</span>
                    <ExternalLink className="h-3 w-3 opacity-60" />
                  </a>
                ))}
              </div>
            </div>
          </motion.div>
        ) : (
          <motion.div
            key="screen-2"
            initial={{ opacity: 0, y: 20, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -20 }}
            transition={{ duration: 0.3, ease: "easeOut" }}
            className="relative z-10 w-full max-w-xl rounded-2xl border border-[#F2A900]/30 bg-[#0D1019]/90 p-6 sm:p-8 shadow-[0_0_50px_rgba(0,0,0,0.75)] backdrop-blur-xl"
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
  );
}

export default NexusSwitcherButton;
