import React, { useState } from "react";
import { useFirebaseAuth } from "@/lib/firebase";

export default function FirebaseAuthModal() {
  const {
    firebaseUser,
    profile,
    quests,
    achievements,
    needsVerification,
    authModalOpen,
    setAuthModalOpen,
    signInWithGoogle,
    registerWithEmail,
    signInWithEmail,
    resendVerificationEmail,
    refreshVerificationStatus,
    signOutFirebase,
  } = useFirebaseAuth();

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
        setStatusMsg("Signed in to GlimmerFall.");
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
      setStatusMsg("Verification email resent! Check your inbox or spam folder.");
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
      setStatusMsg(ok ? "Email verified! Cross-world quests & achievements unlocked." : "Not verified yet — click the link in your email first.");
    } catch (err) {
      setErrorMsg(err?.message || "Could not refresh status.");
    } finally {
      setBusy(false);
    }
  };

  const questList = Object.values(quests || {});
  const achievementList = Object.values(achievements || {});

  return (
    <>
      {needsVerification && (
        <div className="fixed bottom-16 right-4 z-[90] max-w-sm rounded-xl border border-amber-400/60 bg-[#120e20]/95 p-3.5 text-xs text-amber-100 shadow-2xl backdrop-blur-md">
          <div className="font-bold text-amber-300 mb-1">Verify Your GlimmerFall Email</div>
          <p className="text-slate-300 mb-2">
            Verify <strong>{firebaseUser?.email}</strong> to sync quests and achievements across all 6 worlds.
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={handleResend}
              className="rounded-lg bg-amber-400 px-2.5 py-1 text-[11px] font-bold text-slate-950 hover:bg-amber-300 disabled:opacity-50"
            >
              Resend Verification Email
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={handleRefresh}
              className="rounded-lg border border-amber-400/50 px-2.5 py-1 text-[11px] font-semibold text-amber-200 hover:bg-amber-400/10 disabled:opacity-50"
            >
              Refresh Status
            </button>
          </div>
          {statusMsg && <div className="mt-1.5 text-[11px] text-emerald-300">{statusMsg}</div>}
          {errorMsg && <div className="mt-1.5 text-[11px] text-rose-300">{errorMsg}</div>}
        </div>
      )}

      <button
        type="button"
        onClick={() => setAuthModalOpen(true)}
        className="fixed left-4 bottom-4 z-[80] flex items-center gap-1.5 rounded-full border border-[#F2A900]/55 bg-[#0D1019]/95 px-3.5 py-2 text-xs font-bold text-[#FCE39D] shadow-lg hover:border-[#F2A900] transition"
      >
        <span>✦</span>
        <span>
          {firebaseUser
            ? `${profile?.displayName || firebaseUser.displayName || "Account"} · Lv.${profile?.globalLevel || 1}`
            : "GlimmerFall ID"}
        </span>
      </button>

      {authModalOpen && (
        <div
          className="fixed inset-0 z-[120] flex items-center justify-center bg-black/80 backdrop-blur-sm p-4"
          onClick={() => setAuthModalOpen(false)}
        >
          <div
            className="w-full max-w-md max-h-[88vh] overflow-y-auto rounded-2xl border border-[#F2A900]/40 bg-[#0D1019] p-5 text-slate-100 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-4">
              <div>
                <div className="text-[10px] uppercase tracking-[0.22em] text-[#F2A900] font-bold">
                  Unified 6-World Account
                </div>
                <h2 className="text-lg font-extrabold text-white">GlimmerFall ID</h2>
              </div>
              <button
                type="button"
                onClick={() => setAuthModalOpen(false)}
                className="text-slate-400 hover:text-white text-xl leading-none"
              >
                &times;
              </button>
            </div>

            {firebaseUser ? (
              <div className="space-y-4">
                <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3.5 flex items-center justify-between gap-3">
                  <div>
                    <div className="font-bold text-sm text-white">
                      {profile?.displayName || firebaseUser.displayName || firebaseUser.email}
                    </div>
                    <div className="text-xs text-slate-400">{firebaseUser.email}</div>
                    <div className="mt-1 flex items-center gap-2 text-[11px]">
                      <span
                        className={
                          firebaseUser.emailVerified
                            ? "text-emerald-300 font-semibold"
                            : "text-amber-300 font-semibold"
                        }
                      >
                        {firebaseUser.emailVerified ? "✓ Verified" : "⚠ Email Unverified"}
                      </span>
                      <span className="text-slate-400">
                        · {profile?.totalXP || 0} XP · {achievementList.length} Achievements · {questList.length} Quests
                      </span>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={signOutFirebase}
                    className="rounded-lg border border-rose-500/40 px-2.5 py-1 text-xs font-semibold text-rose-300 hover:bg-rose-500/10"
                  >
                    Sign Out
                  </button>
                </div>

                {needsVerification && (
                  <div className="rounded-xl border border-amber-400/50 bg-amber-400/10 p-3 text-xs">
                    <div className="font-bold text-amber-200 mb-1">Email Verification Required</div>
                    <p className="text-slate-300 mb-2">
                      Verify your email to unlock persistent Firestore quests &amp; achievements across all 6 worlds.
                    </p>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={handleResend}
                        className="rounded-lg bg-amber-400 px-3 py-1.5 font-bold text-slate-950"
                      >
                        Resend Verification Email
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={handleRefresh}
                        className="rounded-lg border border-amber-400/50 px-3 py-1.5 font-semibold text-amber-200"
                      >
                        Refresh Status
                      </button>
                    </div>
                  </div>
                )}

                <div>
                  <div className="text-[11px] uppercase tracking-wider text-slate-400 font-bold mb-1.5">
                    Synced Achievements ({achievementList.length})
                  </div>
                  {achievementList.length === 0 ? (
                    <p className="text-xs text-slate-500">
                      Play across any of the 6 GlimmerFall realms to unlock persistent achievements.
                    </p>
                  ) : (
                    <div className="space-y-1.5">
                      {achievementList.map((a, idx) => (
                        <div
                          key={a.achievementId || idx}
                          className="rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 flex items-center justify-between text-xs"
                        >
                          <span className="font-semibold text-amber-200">✦ {a.title}</span>
                          <span className="text-[10px] uppercase text-slate-400">
                            {a.worldId} · +{a.points || 25} XP
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleGoogle}
                  className="w-full rounded-xl border border-white/20 bg-white text-slate-900 py-2.5 px-4 text-sm font-bold flex items-center justify-center gap-2 hover:bg-slate-100 disabled:opacity-50"
                >
                  <span>Continue with Google</span>
                </button>

                <div className="flex items-center gap-2 text-[11px] text-slate-500">
                  <span className="flex-1 h-px bg-white/10" />
                  <span>OR EMAIL &amp; PASSWORD</span>
                  <span className="flex-1 h-px bg-white/10" />
                </div>

                <form onSubmit={handleSubmit} className="space-y-2.5">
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
                    className="w-full rounded-xl bg-gradient-to-r from-[#F2A900] to-[#D97706] py-2.5 text-xs font-extrabold uppercase tracking-wider text-slate-950 disabled:opacity-50"
                  >
                    {mode === "register" ? "Create Account & Send Verification" : "Sign In"}
                  </button>
                </form>

                <button
                  type="button"
                  onClick={() => setMode((m) => (m === "login" ? "register" : "login"))}
                  className="w-full text-center text-xs text-amber-300 hover:underline"
                >
                  {mode === "login"
                    ? "Need a GlimmerFall ID? Create an account"
                    : "Already have a GlimmerFall ID? Sign in"}
                </button>
              </div>
            )}

            {statusMsg && <div className="mt-3 text-xs text-emerald-300">{statusMsg}</div>}
            {errorMsg && <div className="mt-3 text-xs text-rose-300">{errorMsg}</div>}
          </div>
        </div>
      )}
    </>
  );
}
