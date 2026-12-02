import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { toast } from "sonner";

export default function PassCallback() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { user, updateUser } = useAuth();
  const [status, setStatus] = useState("Connecting your Glimmer Pass...");

  useEffect(() => {
    const code = params.get("code");
    if (!code) {
      setStatus("Missing Glimmer Pass handoff code.");
      return;
    }
    if (!user) {
      setStatus("Please sign in to your TCG account first, then retry Connect Glimmer Pass.");
      return;
    }

    let cancelled = false;
    api
      .post("/pass/exchange", { code })
      .then((res) => {
        if (cancelled) return;
        const data = res.data || {};
        updateUser({
          glimmer_pass_id: data.glimmer_pass_id,
          unlocked_sleeves: data.unlocked_sleeves || ["default"],
          equipped_sleeve: data.equipped_sleeve || "default",
        });
        toast.success("Glimmer Pass linked! Cross-world rewards are now synced.");
        navigate("/", { replace: true });
      })
      .catch((err) => {
        if (cancelled) return;
        const msg = err?.response?.data?.detail || "Could not verify Glimmer Pass code.";
        setStatus(msg);
        toast.error(msg);
      });

    return () => {
      cancelled = true;
    };
  }, [params, user, updateUser, navigate]);

  return (
    <div className="min-h-[60vh] flex items-center justify-center px-4">
      <div className="max-w-md w-full rounded-2xl border border-amber-400/30 bg-[#0f1222] p-6 text-center shadow-2xl">
        <div className="text-2xl font-extrabold text-amber-400 mb-2">✦ Glimmer Pass</div>
        <p className="text-sm text-slate-300 mb-4">{status}</p>
        <button
          type="button"
          onClick={() => navigate("/")}
          className="px-4 py-2 rounded-lg bg-amber-400 text-slate-950 font-bold text-sm"
        >
          Return to TCG
        </button>
      </div>
    </div>
  );
}
