import React, { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { CARD_SLEEVES } from "@/lib/factions";
import { toast } from "sonner";

const PASS_HUB_ORIGIN = "https://www.glimmerfall.online";

const FALLBACK_QUESTS = [
  {
    id: "manga_ch1_read",
    title: "Awakening Reader",
    description: "Read Manga Chapter 1 on www.manga.glimmerfall.online.",
    rewardLabel: "Solari Card Sleeve in TCG",
    sourceUrl: "https://www.manga.glimmerfall.online/reader",
  },
  {
    id: "crypts_floor3_clear",
    title: "Delver of the Third Sanctum",
    description: "Clear Floor 3 in Crypts on www.crypts.glimmerfall.online.",
    rewardLabel: "+500 Glimmer in Idle RPG & 2D MMORPG",
    sourceUrl: "https://www.crypts.glimmerfall.online",
  },
  {
    id: "tcg_arena_win",
    title: "Arena Champion",
    description: "Win 1 TCG Arena match (PvP or AI) on www.glimmerfalltcg.com.",
    rewardLabel: "Emberwing Companion Pet in 2D MMORPG",
    sourceUrl: "https://www.glimmerfalltcg.com/play",
  },
];

export default function GlimmerPassDrawer() {
  const { user, updateUser } = useAuth();
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [passInfo, setPassInfo] = useState(null);

  const loadPass = useCallback(async () => {
    if (!user) {
      setPassInfo(null);
      return;
    }
    setLoading(true);
    try {
      const res = await api.get("/pass/me");
      setPassInfo(res.data);
      if (res.data?.unlocked_sleeves) {
        updateUser({
          glimmer_pass_id: res.data.glimmer_pass_id,
          unlocked_sleeves: res.data.unlocked_sleeves,
          equipped_sleeve: res.data.equipped_sleeve,
        });
      }
    } catch {
      // keep existing UI state
    } finally {
      setLoading(false);
    }
  }, [user, updateUser]);

  useEffect(() => {
    if (open) loadPass();
  }, [open, loadPass]);

  const startLink = () => {
    if (!user) {
      toast.error("Please sign in to your TCG account first to link Glimmer Pass.");
      return;
    }
    const returnTo = `${window.location.origin}/pass-callback`;
    window.location.href = `${PASS_HUB_ORIGIN}/api/pass/handoff/start?returnTo=${encodeURIComponent(returnTo)}`;
  };

  const equipSleeve = async (sleeveId) => {
    try {
      const res = await api.post("/pass/sleeve", { sleeve_id: sleeveId });
      updateUser({
        equipped_sleeve: res.data.equipped_sleeve,
        unlocked_sleeves: res.data.unlocked_sleeves,
      });
      setPassInfo((prev) => (prev ? { ...prev, equipped_sleeve: res.data.equipped_sleeve } : prev));
      toast.success(`Equipped ${CARD_SLEEVES[sleeveId]?.name || sleeveId}!`);
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Could not equip card sleeve.");
    }
  };

  const quests = passInfo?.pass?.quests || FALLBACK_QUESTS;
  const unlockedSleeves = passInfo?.unlocked_sleeves || user?.unlocked_sleeves || ["default"];
  const equippedSleeve = passInfo?.equipped_sleeve || user?.equipped_sleeve || "default";

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="fixed right-4 bottom-20 md:bottom-5 z-[75] flex items-center gap-1.5 rounded-full border border-amber-400/50 bg-[#120e24]/95 px-3.5 py-2 text-xs font-bold text-amber-200 shadow-lg hover:border-amber-300 transition"
      >
        <span>✦</span>
        <span>Glimmer Pass</span>
      </button>

      {open && (
        <div
          className="fixed inset-0 z-[140] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4"
          onClick={() => setOpen(false)}
        >
          <div
            className="w-full max-w-md max-h-[88vh] overflow-y-auto rounded-2xl border border-amber-400/35 bg-[#0f1222] p-5 text-slate-100 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-lg font-extrabold text-amber-400">✦ Glimmer Pass</h2>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="text-slate-400 hover:text-white text-xl leading-none"
              >
                &times;
              </button>
            </div>

            {!user ? (
              <div className="rounded-xl bg-slate-900/80 border border-slate-700/60 p-3 text-xs text-slate-300 mb-4">
                Sign in to your <strong>www.glimmerfalltcg.com</strong> account to link Glimmer Pass and sync cross-world quests.
              </div>
            ) : passInfo?.linked || user.glimmer_pass_id ? (
              <div className="rounded-xl bg-emerald-950/40 border border-emerald-500/35 p-3 mb-4 flex items-center justify-between">
                <div>
                  <div className="text-xs font-bold text-emerald-300">Glimmer Pass Connected</div>
                  <div className="text-[11px] text-slate-300">
                    {passInfo?.pass?.displayName || user.nickname} • {passInfo?.pass?.completedCount ?? 0}/3 Quests
                  </div>
                </div>
                <button
                  type="button"
                  onClick={loadPass}
                  disabled={loading}
                  className="px-2.5 py-1 rounded-md bg-slate-800 text-[11px] font-semibold text-slate-200 border border-slate-600/50"
                >
                  {loading ? "Syncing..." : "Refresh"}
                </button>
              </div>
            ) : (
              <div className="rounded-xl bg-slate-900/80 border border-amber-400/30 p-3 mb-4">
                <div className="text-xs text-slate-300 mb-2">
                  Link your unified Glimmer Pass ID to unlock the <strong>Solari Card Sleeve</strong> and earn <strong>Emberwing</strong> in the 2D MMORPG.
                </div>
                <button
                  type="button"
                  onClick={startLink}
                  className="w-full py-2 rounded-lg bg-gradient-to-r from-amber-500 to-yellow-400 text-slate-950 font-bold text-xs"
                >
                  Connect Glimmer Pass (SSO Handoff)
                </button>
              </div>
            )}

            <div className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Cross-World Milestone Quests</div>
            <div className="space-y-2 mb-4">
              {quests.map((q) => (
                <div
                  key={q.id}
                  className={`rounded-xl border p-3 ${
                    q.completed ? "border-emerald-500/40 bg-emerald-950/20" : "border-slate-700/60 bg-slate-900/70"
                  }`}
                >
                  <div className="flex items-center justify-between text-xs font-bold">
                    <span>{q.completed ? "✅" : "✦"} {q.title}</span>
                    <span className={q.completed ? "text-emerald-400" : "text-slate-400"}>
                      {q.completed ? "Completed" : "In Progress"}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-300 mt-1">{q.description}</div>
                  <div className="flex items-center justify-between mt-1.5 text-[11px]">
                    <span className="text-amber-300">Reward: {q.rewardLabel}</span>
                    <a
                      href={q.sourceUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-sky-300 hover:underline font-semibold"
                    >
                      Open &rarr;
                    </a>
                  </div>
                </div>
              ))}
            </div>

            {user && (
              <>
                <div className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Card Sleeves</div>
                <div className="grid grid-cols-2 gap-2.5">
                  {Object.values(CARD_SLEEVES).map((s) => {
                    const isUnlocked = s.id === "default" || unlockedSleeves.includes(s.id);
                    const isEquipped = equippedSleeve === s.id;
                    return (
                      <div
                        key={s.id}
                        className={`rounded-xl border p-2.5 flex flex-col items-center text-center ${
                          isEquipped ? "border-amber-400 bg-amber-500/10" : "border-slate-700/60 bg-slate-900/60"
                        }`}
                      >
                        <img
                          src={s.image}
                          alt={s.name}
                          className={`w-16 h-22 object-cover rounded-lg mb-2 ${isUnlocked ? "" : "opacity-40 grayscale"}`}
                        />
                        <div className="text-xs font-bold text-slate-100">{s.name}</div>
                        <button
                          type="button"
                          disabled={!isUnlocked || isEquipped}
                          onClick={() => equipSleeve(s.id)}
                          className={`mt-2 w-full py-1 rounded-md text-[11px] font-bold ${
                            isEquipped
                              ? "bg-emerald-600/30 text-emerald-300"
                              : isUnlocked
                              ? "bg-amber-400 text-slate-950"
                              : "bg-slate-800 text-slate-500 cursor-not-allowed"
                          }`}
                        >
                          {isEquipped ? "Equipped" : isUnlocked ? "Equip" : "Locked"}
                        </button>
                      </div>
                    );
                  })}
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </>
  );
}
