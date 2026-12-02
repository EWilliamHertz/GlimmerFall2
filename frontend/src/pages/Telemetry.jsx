import React from "react";
import { Link } from "react-router-dom";
import { Activity, ArrowLeft, ShieldAlert } from "lucide-react";
import { useAuth } from "@/lib/auth";
import UnifiedTelemetry from "@/components/UnifiedTelemetry";

export default function Telemetry() {
  const { user } = useAuth();

  if (!user || !user.isAdmin) {
    return (
      <div data-testid="telemetry-page" className="max-w-3xl mx-auto px-5 py-16">
        <div className="bg-[#111] border border-red-500/30 rounded-2xl p-8 text-center space-y-4">
          <div className="w-12 h-12 rounded-2xl bg-red-500/15 border border-red-500/30 flex items-center justify-center mx-auto">
            <ShieldAlert className="w-6 h-6 text-red-400" />
          </div>
          <h1 className="text-2xl font-display font-black text-white">Access Restricted</h1>
          <p className="text-sm text-white/60 font-head max-w-md mx-auto">
            Unified Telemetry is restricted to GlimmerFall administrators. Sign in with an administrator account to inspect live balance, waitlist, economy, and tournament metrics.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            {!user && (
              <button
                type="button"
                onClick={() => window.dispatchEvent(new CustomEvent("gf-open-auth", { detail: { mode: "login" } }))}
                className="px-5 py-2.5 rounded-xl bg-[#F2A900] text-black font-head font-bold text-sm hover:bg-[#ffc21f] transition-colors"
              >
                Admin Sign In
              </button>
            )}
            <Link
              to="/"
              className="px-5 py-2.5 rounded-xl bg-white/5 border border-white/10 text-white/80 hover:text-white font-head font-semibold text-sm transition-colors"
            >
              Return Home
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div data-testid="telemetry-page" className="max-w-7xl mx-auto px-5 py-10 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#00BFFF]/15 border border-[#00BFFF]/30 flex items-center justify-center">
            <Activity className="w-5 h-5 text-[#00BFFF]" />
          </div>
          <div>
            <h1 className="text-2xl sm:text-3xl font-display font-black text-white">
              Unified Telemetry
            </h1>
            <p className="text-xs text-white/50 font-head">
              Real-time analytics across www.glimmerfalltcg.com
            </p>
          </div>
        </div>
        <Link
          to="/dashboard?tab=telemetry"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-sm font-head text-white/80 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" /> Back to Admin Dashboard
        </Link>
      </div>

      <UnifiedTelemetry />
    </div>
  );
}
