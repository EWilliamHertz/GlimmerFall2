import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { initializeApp, getApps, getApp } from "firebase/app";
import {
  getAuth,
  GoogleAuthProvider,
  signInWithPopup,
  signInWithRedirect,
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword,
  sendEmailVerification,
  signInWithCustomToken,
  signOut,
  updateProfile,
  onAuthStateChanged,
} from "firebase/auth";
import {
  getFirestore,
  doc,
  setDoc,
  getDoc,
  collection,
  onSnapshot,
  serverTimestamp,
  increment,
} from "firebase/firestore";

const WORLD_ID = "tcg";
const PASS_SESSION_ENDPOINT = "https://www.glimmerfall.online/api/firebase/session";

export const firebaseConfig = {
  apiKey:
    process.env.REACT_APP_FIREBASE_API_KEY ||
    "AIzaSyAQRVknWk24uptdf2aZb-U5M7O-C3H1Thw",
  authDomain:
    process.env.REACT_APP_FIREBASE_AUTH_DOMAIN ||
    "glimmerfall-shared.firebaseapp.com",
  projectId:
    process.env.REACT_APP_FIREBASE_PROJECT_ID || "glimmerfall-shared",
  storageBucket:
    process.env.REACT_APP_FIREBASE_STORAGE_BUCKET ||
    "glimmerfall-shared.firebasestorage.app",
  messagingSenderId:
    process.env.REACT_APP_FIREBASE_MESSAGING_SENDER_ID || "154285910211",
  appId:
    process.env.REACT_APP_FIREBASE_APP_ID ||
    "1:154285910211:web:a4f90012b5596e138ada76",
};

const app = getApps().length ? getApp() : initializeApp(firebaseConfig);
export const auth = getAuth(app);
export const db = getFirestore(app);
export const googleProvider = new GoogleAuthProvider();
googleProvider.setCustomParameters({ prompt: "select_account" });

function setSharedSessionHint(uid) {
  if (typeof document === "undefined" || typeof window === "undefined") return;
  try {
    const host = window.location.hostname || "";
    const domainAttr = host.endsWith("glimmerfall.online") ? "; domain=.glimmerfall.online" : "";
    const secureAttr = window.location.protocol === "https:" ? "; Secure" : "";
    if (uid) {
      document.cookie = `gf_fb_uid=${encodeURIComponent(uid)}${domainAttr}; path=/; max-age=2592000; SameSite=Lax${secureAttr}`;
    } else {
      document.cookie = `gf_fb_uid=${domainAttr}; path=/; max-age=0; SameSite=Lax${secureAttr}`;
      document.cookie = `gf_fb_session=${domainAttr}; path=/; max-age=0; SameSite=Lax${secureAttr}`;
    }
  } catch {}
}

async function syncBackendSessionCookie(user) {
  try {
    if (user) {
      const idToken = await user.getIdToken();
      await fetch(PASS_SESSION_ENDPOINT, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ idToken }),
      });
    } else {
      await fetch(PASS_SESSION_ENDPOINT, {
        method: "DELETE",
        credentials: "include",
      });
    }
  } catch {
    // Non-blocking: works even if session endpoint is offline or cross-origin blocked
  }
}

export async function ensureUserProfile(user, worldId = WORLD_ID) {
  if (!user) return null;
  const userRef = doc(db, "users", user.uid);
  const snap = await getDoc(userRef);
  const baseFields = {
    displayName: user.displayName || user.email?.split("@")[0] || "Nexus Wanderer",
    email: user.email || "",
    emailVerified: Boolean(user.emailVerified),
    avatar: user.photoURL || "",
    lastSeenWorld: worldId,
    updatedAt: serverTimestamp(),
  };
  if (!snap.exists()) {
    await setDoc(
      userRef,
      {
        ...baseFields,
        globalLevel: 1,
        totalXP: 0,
        currencies: { glimmer: 0, shards: 0 },
        createdAt: serverTimestamp(),
      },
      { merge: true }
    );
  } else {
    await setDoc(userRef, baseFields, { merge: true });
  }
  return userRef;
}

export async function unlockAchievement(uid, achievementId, data) {
  if (!uid || !auth.currentUser?.emailVerified) {
    throw new Error("Please verify your email address before unlocking achievements.");
  }
  const ref = doc(db, "users", uid, "achievements", achievementId);
  await setDoc(
    ref,
    {
      achievementId,
      title: data.title || achievementId,
      worldId: data.worldId || WORLD_ID,
      tier: data.tier || "gold",
      points: Number(data.points || 25),
      unlockedAt: serverTimestamp(),
    },
    { merge: true }
  );
  await setDoc(
    doc(db, "users", uid),
    {
      totalXP: increment(Number(data.points || 25)),
      lastSeenWorld: data.worldId || WORLD_ID,
      updatedAt: serverTimestamp(),
    },
    { merge: true }
  );
}

export async function updateQuestProgress(uid, questId, progress, target = 1, worldId = WORLD_ID) {
  if (!uid || !auth.currentUser?.emailVerified) {
    throw new Error("Please verify your email address before updating quests.");
  }
  const completed = progress >= target;
  const ref = doc(db, "users", uid, "quests", questId);
  await setDoc(
    ref,
    {
      questId,
      worldId,
      progress,
      target,
      status: completed ? "completed" : progress > 0 ? "in_progress" : "available",
      ...(completed ? { completedAt: serverTimestamp() } : {}),
      rewardClaimed: false,
      updatedAt: serverTimestamp(),
    },
    { merge: true }
  );
}

export async function completeQuest(uid, questId, worldId = WORLD_ID, rewardGlimmer = 100) {
  if (!uid || !auth.currentUser?.emailVerified) {
    throw new Error("Please verify your email address before completing quests.");
  }
  const ref = doc(db, "users", uid, "quests", questId);
  await setDoc(
    ref,
    {
      questId,
      worldId,
      status: "completed",
      progress: 1,
      target: 1,
      completedAt: serverTimestamp(),
      rewardClaimed: true,
      updatedAt: serverTimestamp(),
    },
    { merge: true }
  );
  await setDoc(
    doc(db, "users", uid),
    {
      totalXP: increment(50),
      "currencies.glimmer": increment(rewardGlimmer),
      lastSeenWorld: worldId,
      updatedAt: serverTimestamp(),
    },
    { merge: true }
  );
}

export async function updateWorldStats(uid, worldId, stats) {
  if (!uid || !auth.currentUser?.emailVerified) return;
  await setDoc(
    doc(db, "users", uid, "stats", worldId),
    {
      worldId,
      ...stats,
      updatedAt: serverTimestamp(),
    },
    { merge: true }
  );
}

export async function grantInventoryItem(uid, itemId, item) {
  if (!uid || !auth.currentUser?.emailVerified) return;
  await setDoc(
    doc(db, "users", uid, "inventory", itemId),
    {
      itemId,
      category: item.category || "cosmetic",
      name: item.name || itemId,
      worldId: item.worldId || WORLD_ID,
      acquiredAt: serverTimestamp(),
    },
    { merge: true }
  );
}

const FirebaseAuthContext = createContext(null);

export function FirebaseAuthProvider({ children, worldId = WORLD_ID }) {
  const [firebaseUser, setFirebaseUser] = useState(null);
  const [profile, setProfile] = useState(null);
  const [quests, setQuests] = useState({});
  const [achievements, setAchievements] = useState({});
  const [loading, setLoading] = useState(true);
  const [authModalOpen, setAuthModalOpen] = useState(false);

  // Accept optional 1-click SSO custom token handoff (?gf_sso=...)
  useEffect(() => {
    if (typeof window === "undefined") return;
    try {
      const params = new URLSearchParams(window.location.search);
      const ssoToken = params.get("gf_sso");
      if (ssoToken) {
        params.delete("gf_sso");
        const cleanUrl = `${window.location.pathname}${params.toString() ? `?${params.toString()}` : ""}${window.location.hash}`;
        window.history.replaceState({}, "", cleanUrl);
        signInWithCustomToken(auth, ssoToken).catch(() => {});
      }
    } catch {}
  }, []);

  useEffect(() => {
    let unsubProfile = null;
    let unsubQuests = null;
    let unsubAch = null;

    const unsubAuth = onAuthStateChanged(auth, async (user) => {
      if (unsubProfile) unsubProfile();
      if (unsubQuests) unsubQuests();
      if (unsubAch) unsubAch();

      setFirebaseUser(user);
      setLoading(false);

      if (!user) {
        setProfile(null);
        setQuests({});
        setAchievements({});
        setSharedSessionHint(null);
        return;
      }

      setSharedSessionHint(user.uid);
      try {
        await ensureUserProfile(user, worldId);
      } catch {}
      void syncBackendSessionCookie(user);

      unsubProfile = onSnapshot(
        doc(db, "users", user.uid),
        (snap) => setProfile(snap.exists() ? snap.data() : null),
        () => {}
      );
      unsubQuests = onSnapshot(
        collection(db, "users", user.uid, "quests"),
        (snap) => {
          const next = {};
          snap.forEach((d) => {
            next[d.id] = d.data();
          });
          setQuests(next);
        },
        () => {}
      );
      unsubAch = onSnapshot(
        collection(db, "users", user.uid, "achievements"),
        (snap) => {
          const next = {};
          snap.forEach((d) => {
            next[d.id] = d.data();
          });
          setAchievements(next);
        },
        () => {}
      );
    });

    return () => {
      unsubAuth();
      if (unsubProfile) unsubProfile();
      if (unsubQuests) unsubQuests();
      if (unsubAch) unsubAch();
    };
  }, [worldId]);

  const signInWithGoogle = useCallback(async () => {
    try {
      const cred = await signInWithPopup(auth, googleProvider);
      await ensureUserProfile(cred.user, worldId);
      return cred.user;
    } catch (err) {
      if (err?.code === "auth/popup-blocked" || err?.code === "auth/cancelled-popup-request") {
        await signInWithRedirect(auth, googleProvider);
        return null;
      }
      throw err;
    }
  }, [worldId]);

  const registerWithEmail = useCallback(
    async (email, password, displayName) => {
      const cred = await createUserWithEmailAndPassword(auth, email, password);
      if (displayName?.trim()) {
        await updateProfile(cred.user, { displayName: displayName.trim() });
      }
      await sendEmailVerification(cred.user);
      await ensureUserProfile(cred.user, worldId);
      return cred.user;
    },
    [worldId]
  );

  const signInWithEmail = useCallback(
    async (email, password) => {
      const cred = await signInWithEmailAndPassword(auth, email, password);
      await ensureUserProfile(cred.user, worldId);
      return cred.user;
    },
    [worldId]
  );

  const resendVerificationEmail = useCallback(async () => {
    if (!auth.currentUser) throw new Error("Not signed in.");
    await sendEmailVerification(auth.currentUser);
  }, []);

  const refreshVerificationStatus = useCallback(async () => {
    if (!auth.currentUser) return false;
    await auth.currentUser.reload();
    const verified = Boolean(auth.currentUser.emailVerified);
    setFirebaseUser({ ...auth.currentUser });
    if (verified) {
      await ensureUserProfile(auth.currentUser, worldId);
    }
    return verified;
  }, [worldId]);

  const signOutFirebase = useCallback(async () => {
    setSharedSessionHint(null);
    await syncBackendSessionCookie(null);
    await signOut(auth);
  }, []);

  const value = {
    firebaseUser,
    profile,
    quests,
    achievements,
    loading,
    needsVerification: Boolean(firebaseUser && !firebaseUser.emailVerified),
    authModalOpen,
    setAuthModalOpen,
    signInWithGoogle,
    registerWithEmail,
    signInWithEmail,
    resendVerificationEmail,
    refreshVerificationStatus,
    signOutFirebase,
    unlockAchievement: (id, data) => unlockAchievement(firebaseUser?.uid, id, data),
    updateQuestProgress: (id, progress, target, wId = worldId) =>
      updateQuestProgress(firebaseUser?.uid, id, progress, target, wId),
    completeQuest: (id, wId = worldId, reward = 100) =>
      completeQuest(firebaseUser?.uid, id, wId, reward),
    updateWorldStats: (stats, wId = worldId) =>
      updateWorldStats(firebaseUser?.uid, wId, stats),
    grantInventoryItem: (itemId, item) =>
      grantInventoryItem(firebaseUser?.uid, itemId, item),
  };

  return (
    <FirebaseAuthContext.Provider value={value}>
      {children}
    </FirebaseAuthContext.Provider>
  );
}

export function useFirebaseAuth() {
  const ctx = useContext(FirebaseAuthContext);
  if (!ctx) {
    return {
      firebaseUser: null,
      profile: null,
      quests: {},
      achievements: {},
      loading: false,
      needsVerification: false,
      authModalOpen: false,
      setAuthModalOpen: () => {},
      signInWithGoogle: async () => null,
      registerWithEmail: async () => null,
      signInWithEmail: async () => null,
      resendVerificationEmail: async () => {},
      refreshVerificationStatus: async () => false,
      signOutFirebase: async () => {},
      unlockAchievement: async () => {},
      updateQuestProgress: async () => {},
      completeQuest: async () => {},
      updateWorldStats: async () => {},
      grantInventoryItem: async () => {},
    };
  }
  return ctx;
}
