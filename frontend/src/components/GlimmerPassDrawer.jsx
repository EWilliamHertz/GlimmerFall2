import React, { useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useFirebaseAuth } from "@/lib/firebase";
import { CARD_SLEEVES } from "@/lib/factions";
import { toast } from "sonner";

const CANONICAL_QUESTS = [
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
  const {
    firebaseUser,
    profile,
    quests: fbQuests,
    achievements: fbAchievements,
    needsVerification,
    signInWithGoogle,
    registerWithEmail,
    signInWithEmail,
    resendVerificationEmail,
    refreshVerificationStatus,
    signOutFirebase,
  } = useFirebaseAuth();

  const [open, setOpen] = useState(false);
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");
    setStatusMsg("");
    setBusy(true);
    try {
      if (mode === "register") {
        await registerWithEmail(email.trim(), password, displayName);
        setStatusMsg("Account created! Verification email sent — check your inbox.");
      } else {
        await signInWithEmail(email.trim(), password);
        setStatusMsg("Signed in to Glimmer Pass.");
      }
      setPassword("");
    } catch (err) {
      setErrorMsg(err?.message || "Authentication failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleGoogle = async () => {
    setErrorMsg("");
    setStatusMsg("");
    setBusy(true);
    try {
      await signInWithGoogle();
      setStatusMsg("Signed in with Google.");
    } catch (err) {
      setErrorMsg(err?.message || "Google Sign-In failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleResend = async () => {
    setErrorMsg("");
    setStatusMsg("");
    setBusy(true);
    try {
      await resendVerificationEmail();
      setStatusMsg("Verification email resent! Check your inbox.");
    } catch (err) {
      setErrorMsg(err?.message || "Could not resend verification email.");
    } finally {
      setBusy(false);
    }
  };

  const handleRefresh = async () => {
    setErrorMsg("");
    setStatusMsg("");
    setBusy(true);
    try {
      const ok = await refreshVerificationStatus();
      setStatusMsg(
        ok
          ? "Email verified! Cross-world quests & achievements are now synced."
          : "Not verified yet — click the link in your email first."
      );
    } catch (err) {
      setErrorMsg(err?.message || "Could not refresh status.");
    } finally {
      setBusy(false);
    }
  };

  const equipSleeve = async (sleeveId) => {
    try {
      const res = await api.post("/pass/sleeve", { sleeve_id: sleeveId });
      updateUser({
        equipped_sleeve: res.data.equipped_sleeve,
        unlocked_sleeves: res.data.unlocked_sleeves,
      });
      toast.success(`Equipped ${CARD_SLEEVES[sleeveId]?.name || sleeveId}!`);
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Could not equip card sleeve.");
    }
  };

  const mergedQuests = CANONICAL_QUESTS.map((q) => {
    const live = fbQuests?.[q.id];
    const completed = live?.status === "completed";
    return { ...q, completed };
  });
  const completedCount = mergedQuests.filter((q) => q.completed).length;
  const achievementList = Object.values(fbAchievements || {});
  const unlockedSleeves = [
    ...(user?.unlocked_sleeves || ["default"]),
    ...(fbQuests?.manga_ch1_read?.status === "completed" ? ["solari"] : []),
  ];
  const equippedSleeve = user?.equipped_sleeve || "default";

  return (
    <>
      {needsVerification && !open && (
        <div className="fixed right-4 bottom-32 md:bottom-16 z-[90] max-w-sm rounded-xl border border-amber-400/60 bg-[#120e24]/95 p-3 text-xs text-amber-100 shadow-2xl backdrop-blur-md">
          <div className="font-bold text-amber-300 mb-1">Verify Your Glimmer Pass Email</div>
          <p className="text-slate-300 mb-2">
            Verify <strong>{firebaseUser?.email}</strong> to sync quests across all 6 worlds.
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={handleResend}
              className="rounded-lg bg-amber-400 px-2.5 py-1 text-[11px] font-bold text-slate-950"
            >
              Resend Email
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={handleRefresh}
              className="rounded-lg border border-amber-400/50 px-2.5 py-1 text-[11px] font-semibold text-amber-200"
            >
              Refresh Status
            </button>
          </div>
        </div>
      )}

      <button
        type="button"
        onClick={() => setOpen(true)}
        className="fixed right-4 bottom-20 md:bottom-5 z-[80] flex items-center gap-1.5 rounded-full border border-amber-400/55 bg-[#120e24]/95 px-3.5 py-2 text-xs font-bold text-amber-200 shadow-lg hover:border-amber-300 transition"
      >
        <span>✦</span>
        <span>
          {firebaseUser
            ? `Glimmer Pass (${completedCount}/${mergedQuests.length})`
            : "Glimmer Pass"}
        </span>
      </button>

      {open && (
        <div
          className="fixed inset-0 z-[140] flex items-center justify-center bg-black/80 backdrop-blur-sm p-4"
          onClick={() => setOpen(false)}
        >
          <div
            className="w-full max-w-md max-h-[88vh] overflow-y-auto rounded-2xl border border-amber-400/35 bg-[#0f1222] p-5 text-slate-100 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-3">
              <div>
                <div className="text-[10px] uppercase tracking-[0.2em] text-amber-400 font-bold">
                  Unified 6-World Firebase Account
                </div>
                <h2 className="text-lg font-extrabold text-white">✦ Glimmer Pass</h2>
              </div>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="text-slate-400 hover:text-white text-xl leading-none"
              >
                &times;
              </button>
            </div>

            {firebaseUser ? (
              <div className="space-y-3 mb-4">
                <div className="rounded-xl bg-emerald-950/35 border border-emerald-500/35 p-3 flex items-center justify-between gap-2">
                  <div>
                    <div className="text-xs font-bold text-amber-200">
                      {profile?.displayName || firebaseUser.displayName || firebaseUser.email}
                    </div>
                    <div className="text-[11px] text-slate-400">{firebaseUser.email}</div>
                    <div className="text-[11px] mt-1">
                      <span className={firebaseUser.emailVerified ? "text-emerald-300 font-semibold" : "text-amber-300 font-semibold"}>
                        {firebaseUser.emailVerified ? "✓ Verified" : "⚠ Unverified"}
                      </span>
                      <span className="text-slate-400">
                        {" "}• Lv.{profile?.globalLevel || 1} • {profile?.totalXP || 0} XP • {achievementList.length} Achievements
                      </span>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={signOutFirebase}
                    className="rounded-lg border border-rose-500/40 px-2.5 py-1 text-[11px] font-semibold text-rose-300 hover:bg-rose-500/10 shrink-0"
                  >
                    Sign Out
                  </button>
                </div>

                {needsVerification && (
                  <div className="rounded-xl border border-amber-400/50 bg-amber-400/10 p-3 text-xs">
                    <div className="font-bold text-amber-200 mb-1">Email Verification Required</div>
                    <p className="text-slate-300 mb-2">
                      Verify your email to save quests and achievements to Firestore across all 6 worlds.
                    </p>
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={handleResend}
                        className="rounded-lg bg-amber-400 px-3 py-1.5 text-[11px] font-bold text-slate-950"
                      >
                        Resend Verification Email
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={handleRefresh}
                        className="rounded-lg border border-amber-400/50 px-3 py-1.5 text-[11px] font-semibold text-amber-200"
                      >
                        Refresh Status
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="space-y-3 mb-4 rounded-xl border border-white/10 bg-white/[0.02] p-3.5">
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleGoogle}
                  className="w-full rounded-xl bg-white text-slate-950 py-2.5 px-4 text-xs font-extrabold flex items-center justify-center gap-2 hover:bg-slate-100 disabled:opacity-50"
                >
                  <span>Continue with Google</span>
                </button>

                <div className="flex items-center gap-2 text-[10px] text-slate-500">
                  <span className="flex-1 h-px bg-white/10" />
                  <span>OR EMAIL &amp; PASSWORD</span>
                  <span className="flex-1 h-px bg-white/10" />
                </div>

                <form onSubmit={handleSubmit} className="space-y-2">
                  {mode === "register" && (
                    <input
                      type="text"
                      value={displayName}
                      onChange={(e) => setDisplayName(e.target.value)}
                      placeholder="Display Name"
                      className="w-full rounded-lg border border-white/15 bg-black/50 px-3 py-2 text-xs text-white"
                    />
                  )}
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="Email address"
                    className="w-full rounded-lg border border-white/15 bg-black/50 px-3 py-2 text-xs text-white"
                  />
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Password (min 6 chars)"
                    className="w-full rounded-lg border border-white/15 bg-black/50 px-3 py-2 text-xs text-white"
                  />
                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full rounded-lg bg-gradient-to-r from-amber-500 to-yellow-400 py-2 text-xs font-extrabold text-slate-950 disabled:opacity-50"
                  >
                    {mode === "register" ? "Create Account & Verify Email" : "Sign In"}
                  </button>
                </form>

                <button
                  type="button"
                  onClick={() => setMode((m) => (m === "login" ? "register" : "login"))}
                  className="w-full text-center text-[11px] text-amber-300 hover:underline"
                >
                  {mode === "login"
                    ? "New to GlimmerFall? Create a Glimmer Pass account"
                    : "Already have a Glimmer Pass? Sign in"}
                </button>
              </div>
            )}

            {statusMsg && <div className="mb-3 text-xs text-emerald-300">{statusMsg}</div>}
            {errorMsg && <div className="mb-3 text-xs text-rose-300">{errorMsg}</div>}

            <div className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">
              Cross-World Milestone Quests
            </div>
            <div className="space-y-2 mb-4">
              {mergedQuests.map((q) => (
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
