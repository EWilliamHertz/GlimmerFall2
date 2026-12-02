"""
Glimmer Pass — Cross-Domain SSO Handoff & Reward Sync for www.glimmerfalltcg.com.
Communicates server-to-server with www.glimmerfall.online/api/pass/* using
HMAC-SHA256 signatures (GLIMMERFALL_SSO_SECRET).
"""

import hashlib
import hmac
import json
import logging
import os
import threading
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional

logger = logging.getLogger("glimmerfall.pass")

GLIMMER_PASS_API_BASE = os.environ.get(
    "GLIMMER_PASS_API_BASE", "https://www.glimmerfall.online"
).rstrip("/")

VALID_SLEEVES = {"default", "solari_sunburst"}


def get_sso_secret() -> str:
    secret = os.environ.get("GLIMMERFALL_SSO_SECRET") or os.environ.get("SUPABASE_JWT_SECRET")
    if secret:
        return secret
    db_url = os.environ.get("DATABASE_URL")
    if db_url:
        return hashlib.sha256(f"glimmerfall-id-secret:{db_url}".encode("utf-8")).hexdigest()
    return "glimmerfall-fallback-dev-secret-2026"


def sign_payload(canonical_dict: Dict[str, Any]) -> str:
    # Match JS JSON.stringify (no spaces after separators)
    canonical = json.dumps(canonical_dict, separators=(",", ":"))
    return hmac.new(
        get_sso_secret().encode("utf-8"),
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _http_json(
    method: str,
    path: str,
    body: Optional[Dict[str, Any]] = None,
    signature: Optional[str] = None,
    timeout: float = 5.0,
) -> Dict[str, Any]:
    url = f"{GLIMMER_PASS_API_BASE}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if signature:
        headers["X-GlimmerFall-Signature"] = signature
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err_body = json.loads(e.read().decode("utf-8"))
        except Exception:
            err_body = {"ok": False, "error": str(e)}
        err_body["_status"] = e.code
        return err_body
    except Exception as e:
        logger.warning("Glimmer Pass request %s %s failed: %s", method, path, e)
        return {"ok": False, "error": str(e), "_status": 502}


def verify_handoff_code(
    code: str,
    tcg_user_id: Optional[int],
    tcg_nickname: str,
    tcg_total_wins: int = 0,
) -> Dict[str, Any]:
    sig = sign_payload(
        {
            "code": code or "",
            "tcgUserId": tcg_user_id,
            "tcgNickname": tcg_nickname or "",
        }
    )
    return _http_json(
        "POST",
        "/api/pass/handoff/verify",
        body={
            "code": code,
            "tcgUserId": tcg_user_id,
            "tcgNickname": tcg_nickname,
            "tcgTotalWins": int(tcg_total_wins or 0),
        },
        signature=sig,
    )


def fetch_server_profile(account_id: str) -> Dict[str, Any]:
    sig = sign_payload({"accountId": account_id})
    qs = urllib.parse.urlencode({"accountId": account_id})
    return _http_json("GET", f"/api/pass/server-profile?{qs}", signature=sig)


def notify_arena_win_sync(glimmer_pass_id: str, match_id: int) -> Dict[str, Any]:
    sig = sign_payload(
        {
            "accountId": str(glimmer_pass_id),
            "questId": "tcg_arena_win",
            "sourceWorld": "tcg",
        }
    )
    return _http_json(
        "POST",
        "/api/pass/milestones/complete",
        body={
            "accountId": str(glimmer_pass_id),
            "questId": "tcg_arena_win",
            "sourceWorld": "tcg",
            "proof": {"matchId": match_id},
        },
        signature=sig,
    )


def notify_arena_win_async(glimmer_pass_id: Optional[str], match_id: int) -> None:
    if not glimmer_pass_id:
        return

    def _run():
        try:
            notify_arena_win_sync(str(glimmer_pass_id), match_id)
        except Exception as exc:
            logger.warning("Async Glimmer Pass Arena win sync failed: %s", exc)

    t = threading.Thread(target=_run, daemon=True)
    t.start()
