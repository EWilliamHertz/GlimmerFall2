import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Sparkles, CheckCircle2, Package, Mail } from "lucide-react";
import { toast } from "sonner";

export default function CollectorWaitlistBanner({ source = "shop", compact = false }) {
  const [email, setEmail] = useState("");
  const [tier, setTier] = useState("founder_box");
  const [submitting, setSubmitting] = useState(false);
  const [joined, setJoined] = useState(false);
  const [stats, setStats] = useState({ signups: 0, reserved_boxes: 0, goal_boxes: 300 });

  useEffect(() => {
    let mounted = true;
    api
      .get("/waitlist/stats")
      .then((res) => {
        if (mounted && res.data?.ok) {
          setStats({
            signups: res.data.signups || 0,
            reserved_boxes: res.data.reserved_boxes || 0,
            goal_boxes: res.data.goal_boxes || 300,
          });
        }
      })
      .catch(() => {});
    return () => {
      mounted = false;
    };
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!email.trim() || !email.includes("@")) {
      toast.error("Please enter a valid email address.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await api.post("/waitlist", {
        email: email.trim(),
        interest_tier: tier,
        quantity: 1,
        source,
      });
      if (res.data?.ok) {
        setJoined(true);
        setStats({
          signups: res.data.signups || stats.signups + 1,
          reserved_boxes: res.data.reserved_boxes || stats.reserved_boxes + 1,
          goal_boxes: res.data.goal_boxes || 300,
        });
        toast.success("Reserved! You're on the First Edition 300-Box Collector Waitlist.");
      }
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Could not join waitlist. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const pct = Math.min(100, Math.max(4, Math.round((stats.reserved_boxes / Math.max(1, stats.goal_boxes)) * 100)));

  if (compact) {
    return (
      <div className="mt-4 w-full max-w-[740px] mx-auto rounded-xl border border-amber-400/35 bg-gradient-to-r from-[#1a132b]/90 via-[#141022]/95 to-[#1f160d]/90 px-4 py-3 text-left shadow-xl">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider text-amber-300">
              <Sparkles className="w-3.5 h-3.5 shrink-0" />
              <span>First Edition 300-Box Pre-Order Waitlist</span>
            </div>
            <p className="text-[11px] text-slate-300 mt-0.5">
              Reserve your Awakening Collector Box &amp; lock in physical-to-digital Founder perks ({stats.reserved_boxes}/{stats.goal_boxes} boxes reserved).
            </p>
          </div>
          {joined ? (
            <div className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/15 border border-emerald-400/40 px-3 py-1.5 text-xs font-bold text-emerald-300 shrink-0">
              <CheckCircle2 className="w-4 h-4" />
              <span>Spot Reserved</span>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="flex items-center gap-1.5 shrink-0 w-full sm:w-auto">
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="collector@email.com"
                className="flex-1 sm:w-48 rounded-lg border border-white/15 bg-black/50 px-2.5 py-1.5 text-xs text-white placeholder:text-slate-500 focus:outline-none focus:border-amber-400"
              />
              <button
                type="submit"
                disabled={submitting}
                className="rounded-lg bg-gradient-to-r from-amber-500 to-yellow-400 px-3 py-1.5 text-xs font-extrabold text-slate-950 hover:brightness-110 transition shrink-0"
              >
                {submitting ? "..." : "Reserve"}
              </button>
            </form>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="mb-8 rounded-2xl border border-amber-400/40 bg-gradient-to-br from-[#191229] via-[#10121f] to-[#24180a] p-5 sm:p-6 shadow-2xl">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5">
        <div className="space-y-2 max-w-xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-amber-400/40 bg-amber-500/10 px-3 py-1 text-[11px] font-extrabold uppercase tracking-widest text-amber-300">
            <Package className="w-3.5 h-3.5" />
            <span>First Edition Print Run · 300 Collector Boxes</span>
          </div>
          <h2 className="text-xl sm:text-2xl font-display font-bold text-white">
            Reserve Your <span className="text-[#F2A900]">Awakening Collector Box</span> Pre-Order
          </h2>
          <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
            Every physical Booster Pack, Starter Deck, and Collector Box includes a single-use QR redemption card for digital packs, the exclusive <strong>First Edition Founder</strong> badge, and cross-world cosmetics. Join the waitlist before we lock the 300-box print order.
          </p>
          <div className="pt-1">
            <div className="flex items-center justify-between text-[11px] font-semibold text-amber-200 mb-1">
              <span>Print Run Demand Tracker</span>
              <span>
                {stats.reserved_boxes} / {stats.goal_boxes} Boxes Reserved
              </span>
            </div>
            <div className="h-2 w-full rounded-full bg-black/50 overflow-hidden border border-white/10">
              <div
                className="h-full rounded-full bg-gradient-to-r from-amber-500 via-yellow-400 to-amber-300 transition-all duration-500"
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        </div>

        <div className="w-full lg:w-[380px] shrink-0">
          {joined ? (
            <div className="rounded-xl border border-emerald-400/40 bg-emerald-950/30 p-4 text-center">
              <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2" />
              <div className="text-sm font-bold text-emerald-200">You&apos;re on the Collector Waitlist!</div>
              <p className="text-xs text-slate-300 mt-1">
                We&apos;ll notify <strong>{email}</strong> first when the 300-box First Edition allocation opens.
              </p>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="rounded-xl border border-white/10 bg-black/40 p-4 space-y-2.5">
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Enter your email for early access"
                  className="w-full rounded-lg border border-white/15 bg-slate-950/90 pl-9 pr-3 py-2 text-xs text-white placeholder:text-slate-500 focus:outline-none focus:border-amber-400"
                />
              </div>
              <select
                value={tier}
                onChange={(e) => setTier(e.target.value)}
                className="w-full rounded-lg border border-white/15 bg-slate-950/90 px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-amber-400"
              >
                <option value="founder_box">Founder Collector Box (30 Packs + 15 Digital Packs)</option>
                <option value="starter_bundle">4-Faction Starter Deck Bundle</option>
                <option value="booster_pack">Awakening Booster Packs</option>
              </select>
              <button
                type="submit"
                disabled={submitting}
                className="w-full py-2.5 rounded-lg bg-gradient-to-r from-amber-500 to-yellow-400 text-slate-950 font-extrabold text-xs uppercase tracking-wider hover:brightness-110 transition"
              >
                {submitting ? "Reserving..." : "Join 300-Box Pre-Order Waitlist"}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
