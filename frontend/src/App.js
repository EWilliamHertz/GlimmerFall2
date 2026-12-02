import "@/App.css";
import { BrowserRouter, Routes, Route, useLocation } from "react-router-dom";
import { Toaster } from "sonner";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import Home from "@/pages/Home";
import Cards from "@/pages/Cards";
import Rules from "@/pages/Rules";
import Learn from "@/pages/Learn";
import Booster from "@/pages/Booster";
import DeckBuilder from "@/pages/DeckBuilder";
import Arena from "@/pages/Arena";
import PrintPage from "@/pages/PrintPage";
import Dashboard from "@/pages/Dashboard";
import Stores from "@/pages/Stores";
import Community from "@/pages/Community";
import Leaderboard from "@/pages/Leaderboard";
import UserProfile from "@/pages/UserProfile";
import Codex from "@/pages/Codex";
import Support from "@/pages/Support";
import FlyerGenerator from "@/pages/FlyerGenerator";
import Shop from "@/pages/Shop";
import TutorialSandbox from "@/pages/TutorialSandbox";
import MediaKit from "@/pages/MediaKit";
import UpcomingCards from "@/pages/UpcomingCards";
import DesignerReference from "@/pages/DesignerReference";
import Designer from "@/pages/Designer";
import Results from "@/pages/Results";
import PassCallback from "@/pages/PassCallback";
import Redeem from "@/pages/Redeem";
import Tournaments from "@/pages/Tournaments";
import Telemetry from "@/pages/Telemetry";
import GlimmerPassDrawer from "@/components/GlimmerPassDrawer";
import FirebaseAuthModal from "@/components/FirebaseAuthModal";
import { UniversePortalPage } from "@/components/UniverseNexus";
import { AuthProvider } from "@/lib/auth";
import { FirebaseAuthProvider } from "@/lib/firebase";
import { Analytics } from "@vercel/analytics/react";
import { useEffect, useState } from "react";

function ScrollToTop() {
  const { pathname, hash } = useLocation();

  useEffect(() => {
    if (hash) {
      setTimeout(() => {
        const id = hash.replace("#", "");
        const element = document.getElementById(id);
        if (element) {
          element.scrollIntoView({ behavior: "smooth" });
        }
      }, 100);
      return;
    }
    window.scrollTo(0, 0);
  }, [pathname, hash]);

  return null;
}

function Shell() {
  const { pathname } = useLocation();
  const [inActiveMatch, setInActiveMatch] = useState(false);
  const [showSplash, setShowSplash] = useState(() => {
    if (typeof window === "undefined" || process.env.NODE_ENV === "test") return false;
    try {
      const params = new URLSearchParams(window.location.search);
      if (params.get("autostart") === "1") return false;
      return sessionStorage.getItem("glimmerfall_tcg_portal_entered") !== "1";
    } catch {
      return false;
    }
  });

  useEffect(() => {
    const onMatchMode = (e) => setInActiveMatch(Boolean(e?.detail?.active));
    window.addEventListener("gf-match-mode", onMatchMode);
    return () => window.removeEventListener("gf-match-mode", onMatchMode);
  }, []);

  useEffect(() => {
    if (pathname !== "/play") setInActiveMatch(false);
  }, [pathname]);

  if ((pathname === "/" && showSplash) || pathname === "/nexus") {
    return (
      <div className="dark App min-h-[100dvh] text-foreground bg-[#07080D]">
        <UniversePortalPage onEnterApp={() => setShowSplash(false)} />
        <Toaster theme="dark" position="top-center" richColors />
      </div>
    );
  }

  const isPrint = pathname === "/print" || pathname === "/print-all";
  const hideChrome = isPrint || pathname === "/sandbox" || (pathname === "/play" && inActiveMatch);
  const hideFooter = isPrint || pathname === "/play" || pathname === "/sandbox";

  return (
    <div className={`dark App min-h-[100dvh] text-foreground ${hideChrome ? "" : "mb-nav-safe"}`}>
      <ScrollToTop />
      {!isPrint && pathname !== "/sandbox" && <Navbar inActiveMatch={pathname === "/play" && inActiveMatch} />}
      <main className={hideChrome ? "" : "pt-14 md:pt-16"}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/nexus" element={<UniversePortalPage />} />
          <Route path="/play" element={<Arena />} />
          <Route path="/sandbox" element={<TutorialSandbox />} />
          <Route path="/learn" element={<Learn />} />
          <Route path="/cards" element={<Cards />} />
          <Route path="/shop" element={<Shop />} />
          <Route path="/decks" element={<DeckBuilder />} />
          <Route path="/tournaments" element={<Tournaments />} />
          <Route path="/booster" element={<Booster />} />
          <Route path="/rules" element={<Rules />} />
          <Route path="/codex" element={<Codex />} />
          <Route path="/community" element={<Community />} />
          <Route path="/leaderboard" element={<Leaderboard />} />
          <Route path="/profile/:nickname" element={<UserProfile />} />
          <Route path="/print" element={<PrintPage />} />
          <Route path="/print-all" element={<PrintPage />} />
          <Route path="/playtest" element={<PrintPage isPlaytest />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/telemetry" element={<Telemetry />} />
          <Route path="/stores" element={<Stores />} />
          <Route path="/support" element={<Support />} />
          <Route path="/retailer-flyer" element={<FlyerGenerator />} />
          <Route path="/media-kit" element={<MediaKit />} />
          <Route path="/upcoming-cards" element={<UpcomingCards />} />
          <Route path="/designer-reference" element={<DesignerReference />} />
          <Route path="/designer" element={<Designer />} />
          <Route path="/results" element={<Results />} />
          <Route path="/redeem" element={<Redeem />} />
          <Route path="/pass-callback" element={<PassCallback />} />
        </Routes>
      </main>
      {!isPrint && <GlimmerPassDrawer />}
      {!isPrint && <FirebaseAuthModal />}
      {!hideFooter && <Footer />}
      <Toaster theme="dark" position="top-center" richColors />
    </div>
  );
}

function App() {
  return (
    <FirebaseAuthProvider worldId="tcg">
      <AuthProvider>
        <BrowserRouter>
          <Shell />
        </BrowserRouter>
        <Analytics />
      </AuthProvider>
    </FirebaseAuthProvider>
  );
}

export default App;
