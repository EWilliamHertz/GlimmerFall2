import React, { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import CollectorWaitlistBanner from "@/components/CollectorWaitlistBanner";
import {
  QrCode,
  Sparkles,
  Gift,
  Award,
  CheckCircle2,
  Camera,
  X,
  Package,
  ShieldCheck,
} from "lucide-react";
import { toast } from "sonner";

const TIERS_INFO = [
  {
    id: "awakening_booster",
    title: "Awakening Booster Pack",
    prefix: "GF-AWK-XXXX-XXXX",
    perks: ["+1 Digital Awakening Booster Pack", "+100 Glimmer", "First Edition Founder Badge"],
    accent: "border-sky-400/35 bg-sky-950/20",
  },
  {
    id: "starter_deck",
    title: "Awakening Starter Deck",
    prefix: "GF-STR-XXXX-XXXX",
    perks: ["+3 Digital Awakening Booster Packs", "+300 Glimmer", "Solari Card Sleeve + Founder Aura"],
    accent: "border-purple-400/35 bg-purple-950/20",
  },
  {
    id: "founder_box",
    title: "Founder Collector Box (30-Pack)",
    prefix: "GF-FND-XXXX-XXXX",
    perks: ["+15 Digital Awakening Booster Packs", "+1,500 Glimmer", "Box Founder Badge + Cross-World Crest"],
    accent: "border-amber-400/45 bg-amber-950/25",
  },
];

function formatCodeInput(raw) {
  const clean = (raw || "").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 13);
  if (clean.length <= 2) return clean;
  if (clean.length <= 5) return `${clean.slice(0, 2)}-${clean.slice(2)}`;
  if (clean.length <= 9) return `${clean.slice(0, 2)}-${clean.slice(2, 5)}-${clean.slice(5)}`;
  return `${clean.slice(0, 2)}-${clean.slice(2, 5)}-${clean.slice(5, 9)}-${clean.slice(9, 13)}`;
}

export default function Redeem() {
  const [params] = useSearchParams();
  const { user, updateUser } = useAuth();
  const [code, setCode] = useState(() => formatCodeInput(params.get("code") || ""));
  const [loading, setLoading] = useState(false);
  const [reward, setReward] = useState(null);
  const [historyData, setHistoryData] = useState(null);
  const [scannerOpen, setScannerOpen] = useState(false);
  const [scannerMsg, setScannerMsg] = useState("");
  const videoRef = useRef(null);
  const streamRef = useRef(null);

  const loadHistory = useCallback(async () => {
    if (!user) return;
    try {
      const res = await api.get("/redeem/history");
      if (res.data?.ok) setHistoryData(res.data);
    } catch {
      // ignore
    }
  }, [user]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const stopScanner = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setScannerOpen(false);
  }, []);

  useEffect(() => () => stopScanner(), [stopScanner]);

  const startQrScanner = async () => {
    setScannerMsg("");
    if (!navigator.mediaDevices?.getUserMedia) {
      toast.error("Camera access is not available on this device. Please type your code manually.");
      return;
    }
    if (typeof window.BarcodeDetector === "undefined") {
      toast.info("Live QR scanning isn't supported in this browser — enter your printed code directly.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
      });
      streamRef.current = stream;
      setScannerOpen(true);
      setScannerMsg("Point your camera at the QR code on your GlimmerFall insert card...");
      setTimeout(async () => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play().catch(() => {});
        }
        const detector = new window.BarcodeDetector({ formats: ["qr_code"] });
        const scanTick = async () => {
          if (!streamRef.current || !videoRef.current) return;
          try {
            const barcodes = await detector.detect(videoRef.current);
            if (barcodes.length > 0 && barcodes[0].rawValue) {
              const rawVal = barcodes[0].rawValue;
              const match = rawVal.match(/[?&]code=([A-Za-z0-9-]+)/i);
              const extracted = match ? match[1] : rawVal;
              setCode(formatCodeInput(extracted));
              stopScanner();
              toast.success("QR code scanned! Tap Claim Rewards to redeem.");
              return;
            }
          } catch {
            // continue scanning
          }
          if (streamRef.current) requestAnimationFrame(scanTick);
        };
        requestAnimationFrame(scanTick);
      }, 150);
    } catch {
      toast.error("Camera permission denied. Enter your redemption code manually.");
    }
  };

  const handleRedeem = async (e) => {
    e.preventDefault();
    if (!user) {
      window.dispatchEvent(new CustomEvent("gf-open-auth", { detail: { mode: "login" } }));
      toast.info("Please sign in to claim physical-to-digital rewards.");
      return;
    }
    if (!code.trim()) {
      toast.error("Enter a valid redemption code first.");
      return;
    }
    setLoading(true);
    try {
      const res = await api.post("/redeem", { code: code.trim() });
      if (res.data?.ok) {
        setReward(res.data);
        setCode("");
        if (res.data.totals) {
          updateUser({
            digital_packs: res.data.totals.digital_packs,
            glimmer_balance: res.data.totals.glimmer_balance,
            badges: res.data.totals.badges,
            unlocked_sleeves: res.data.totals.unlocked_sleeves,
            unlocked_cosmetics: res.data.totals.unlocked_cosmetics,
          });
        }
        toast.success(`Redeemed ${res.data.product_label}!`);
        loadHistory();
      }
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Redemption failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-10">
      <div className="text-center mb-8">
        <div className="inline-flex items-center gap-2 rounded-full border border-amber-400/40 bg-amber-500/10 px-3.5 py-1 text-xs font-extrabold uppercase tracking-widest text-amber-300 mb-3">
          <Sparkles className="w-3.5 h-3.5" />
          <span>Physical-to-Digital Bridge</span>
        </div>
        <h1 className="text-3xl sm:text-4xl font-display font-bold text-white">
          Redeem Your <span className="text-[#F2A900]">Awakening</span> Code
        </h1>
        <p className="text-sm text-slate-300 max-w-2xl mx-auto mt-2">
          Enter or scan the single-use QR code inside any physical GlimmerFall Booster Pack, Starter Deck, or Founder Collector Box to unlock digital packs, your <strong>First Edition Founder</strong> badge, and cross-world cosmetics.
        </p>
      </div>

      {/* Main Redemption Card */}
      <div className="rounded-2xl border border-amber-400/35 bg-[#0f1222]/95 p-6 shadow-2xl mb-8">
        <form onSubmit={handleRedeem} className="space-y-4">
          <label className="block text-xs font-bold uppercase tracking-wider text-slate-400">
            Single-Use Redemption Code
          </label>
          <div className="flex flex-col sm:flex-row gap-3">
            <input
              value={code}
              onChange={(e) => setCode(formatCodeInput(e.target.value))}
              placeholder="GF-AWK-XXXX-XXXX"
              autoComplete="off"
              spellCheck={false}
              className="flex-1 rounded-xl border border-white/15 bg-black/60 px-4 py-3.5 font-mono text-base sm:text-lg tracking-widest text-amber-200 placeholder:text-slate-600 focus:outline-none focus:border-amber-400"
            />
            <button
              type="button"
              onClick={startQrScanner}
              className="inline-flex items-center justify-center gap-2 rounded-xl border border-white/15 bg-slate-900 px-4 py-3 text-xs font-bold text-slate-200 hover:border-amber-400/50 transition"
            >
              <Camera className="w-4 h-4 text-amber-300" />
              <span>Scan QR</span>
            </button>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-yellow-400 px-6 py-3 text-sm font-extrabold text-slate-950 hover:brightness-110 transition"
            >
              <Gift className="w-4 h-4" />
              <span>{loading ? "Verifying..." : "Claim Rewards"}</span>
            </button>
          </div>
          <div className="flex items-center gap-2 text-[11px] text-slate-400">
            <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
            <span>Codes are cryptographically hashed and single-use. Rewards sync automatically with your Glimmer Pass.</span>
          </div>
        </form>

        {scannerOpen && (
          <div className="mt-5 rounded-xl border border-amber-400/40 bg-black/80 p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold text-amber-300 flex items-center gap-1.5">
                <QrCode className="w-4 h-4" /> {scannerMsg}
              </span>
              <button type="button" onClick={stopScanner} className="text-slate-400 hover:text-white">
                <X className="w-4 h-4" />
              </button>
            </div>
            <video ref={videoRef} playsInline muted className="w-full max-h-64 rounded-lg object-cover bg-black" />
          </div>
        )}

        {reward && (
          <div className="mt-6 rounded-xl border border-emerald-400/45 bg-emerald-950/30 p-5">
            <div className="flex items-center gap-2 text-emerald-300 font-extrabold text-base mb-2">
              <CheckCircle2 className="w-5 h-5" />
              <span>{reward.product_label} Redeemed!</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
              <div className="rounded-lg bg-black/40 border border-white/10 p-3">
                <div className="text-slate-400">Digital Booster Packs</div>
                <div className="text-lg font-extrabold text-amber-300">+{reward.granted.digital_packs} Packs</div>
              </div>
              <div className="rounded-lg bg-black/40 border border-white/10 p-3">
                <div className="text-slate-400">Bonus Glimmer</div>
                <div className="text-lg font-extrabold text-sky-300">+{reward.granted.glimmer} Glimmer</div>
              </div>
              <div className="rounded-lg bg-black/40 border border-white/10 p-3">
                <div className="text-slate-400">Badges &amp; Cosmetics</div>
                <div className="text-xs font-bold text-emerald-200 mt-1">
                  {[...(reward.granted.badges || []), ...(reward.granted.cosmetics || [])].join(" • ")}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Reward Tiers */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        {TIERS_INFO.map((t) => (
          <div key={t.id} className={`rounded-2xl border p-4 ${t.accent}`}>
            <div className="flex items-center justify-between mb-1">
              <h3 className="font-display font-bold text-white text-sm">{t.title}</h3>
              <Package className="w-4 h-4 text-amber-300" />
            </div>
            <div className="font-mono text-[11px] text-slate-400 mb-3">{t.prefix}</div>
            <ul className="space-y-1.5 text-xs text-slate-200">
              {t.perks.map((p) => (
                <li key={p} className="flex items-center gap-1.5">
                  <Award className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                  <span>{p}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      {/* User Redemption History */}
      {user && historyData && (
        <div className="rounded-2xl border border-white/10 bg-[#0d101d]/90 p-5 mb-8">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-300">Your Founder Vault</h2>
            <div className="text-xs text-amber-300 font-bold">
              Digital Packs: {historyData.digital_packs} • Badges: {(historyData.badges || []).length}
            </div>
          </div>
          {historyData.history.length === 0 ? (
            <p className="text-xs text-slate-400">No physical codes redeemed yet. Enter your first code above!</p>
          ) : (
            <div className="space-y-2">
              {historyData.history.map((item, idx) => (
                <div
                  key={`${item.batch_id}-${idx}`}
                  className="flex items-center justify-between rounded-lg border border-white/10 bg-black/35 px-3 py-2 text-xs"
                >
                  <div>
                    <span className="font-bold text-white">{item.product_label}</span>
                    <span className="ml-2 font-mono text-[11px] text-slate-400">{item.code_prefix}-****-****</span>
                  </div>
                  <span className="text-emerald-300 font-semibold">
                    +{item.rewards?.digital_packs ?? 1} Packs
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Collector Waitlist Banner */}
      <CollectorWaitlistBanner source="redeem" />
    </div>
  );
}
