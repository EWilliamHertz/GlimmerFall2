"""
Unified Telemetry API for GlimmerFall TCG (strictly English-only).

Exposes GET /api/admin/telemetry/unified via register(api, deps) with:
- Admin JWT enforcement (401 unauthenticated, 403 non-admin)
- Schema-safe PostgreSQL introspection (to_regclass / information_schema.columns)
  so minimal or test schemas never fail with UndefinedTable / UndefinedColumn
- Regex-guarded JSONB winner casts and tutorial exclusion for competitive balance
- All 7 telemetry sections: overview, game_balance, acquisition_and_community,
  waitlist_and_redemption, economy_and_store, tournaments, meta_simulator_snapshot
"""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request

from redemption import PRINT_RUN_GOAL_BOXES, PRODUCT_TIERS

logger = logging.getLogger("glimmerfall.telemetry")

WAITLIST_TIER_LABELS: Dict[str, str] = {
    "founder_box": "Founder Collector Box",
    "starter_bundle": "Starter Deck Bundle",
    "booster_pack": "Awakening Booster Pack",
}

PAID_ORDER_STATUSES = ("PAID", "SHIPPED", "DELIVERED")


def _table_exists(cur: Any, table_name: str) -> bool:
    cur.execute("SELECT to_regclass(%s) IS NOT NULL AS exists", (f"public.{table_name}",))
    row = cur.fetchone()
    return bool(row and row.get("exists"))


def _column_exists(cur: Any, table_name: str, column_name: str) -> bool:
    cur.execute(
        """
        SELECT EXISTS (
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = %s
              AND column_name = %s
        ) AS exists
        """,
        (table_name, column_name),
    )
    row = cur.fetchone()
    return bool(row and row.get("exists"))


def _match_mode_sql(has_mode: bool, has_is_ranked: bool) -> str:
    ranked_branch = (
        "WHEN COALESCE(is_ranked, FALSE) THEN 'ranked'"
        if has_is_ranked
        else ""
    )
    derived_case = f"""
        CASE
            {ranked_branch}
            WHEN LOWER(COALESCE(state->>'isTutorial', '')) = 'true' THEN 'tutorial'
            WHEN LOWER(COALESCE(state->>'isAI', '')) = 'true' THEN 'bot'
            ELSE 'casual'
        END
    """
    if has_mode:
        return f"COALESCE(NULLIF(mode, ''), {derived_case})"
    return derived_case


def _winner_int_sql() -> str:
    return "CASE WHEN COALESCE(state->>'winner', '') ~ '^[0-9]+$' THEN (state->>'winner')::int ELSE NULL END"


def _load_meta_simulator_snapshot(sim_summary_path: Path) -> Dict[str, Any]:
    if not sim_summary_path.exists():
        return {"available": False}
    try:
        with sim_summary_path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)
        if not isinstance(raw, dict):
            return {"available": False}
        meta = raw.get("meta") if isinstance(raw.get("meta"), dict) else {}
        return {
            "available": True,
            "generated_at": meta.get("generated_at"),
            "total_matches": int(meta.get("total_matches") or 0),
            "decided_matches": int(meta.get("decided_matches") or 0),
            "draws": int(meta.get("draws") or 0),
            "cards_loaded": int(meta.get("cards_loaded") or 0),
            "cards_exercised": int(meta.get("cards_exercised") or 0),
            "avg_turns": float(meta.get("avg_turns") or 0.0),
            "first_vs_second": raw.get("first_vs_second") or {},
            "starter_decks": raw.get("starter_decks") or [],
            "archetypes": raw.get("archetypes") or [],
        }
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        logger.warning("Failed to read simulator summary at %s: %s", sim_summary_path, exc)
        return {"available": False}


def collect_unified_telemetry(
    cur: Any,
    sim_summary_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Collect all 7 unified telemetry sections from PostgreSQL using defensive queries."""
    if sim_summary_path is None:
        sim_summary_path = (
            Path(__file__).resolve().parent.parent
            / "card_engine"
            / "sim_reports"
            / "latest_summary.json"
        )

    # Presence checks for core & optional tables/columns
    has_users = _table_exists(cur, "users")
    has_matches = _table_exists(cur, "matches")
    has_waitlist = _table_exists(cur, "collector_waitlist")
    has_redemption_batches = _table_exists(cur, "redemption_batches")
    has_redemption_codes = _table_exists(cur, "redemption_codes")
    has_shop_orders = _table_exists(cur, "shop_orders")
    has_glimmer_tx = _table_exists(cur, "glimmer_transactions")
    has_referrals = _table_exists(cur, "referrals")
    has_decks = _table_exists(cur, "decks")
    has_deck_likes = _table_exists(cur, "deck_likes")
    has_page_views = _table_exists(cur, "page_views")
    has_tournaments = _table_exists(cur, "tournaments")
    has_tournament_participants = _table_exists(cur, "tournament_participants")
    has_tournament_matches = _table_exists(cur, "tournament_matches")

    # ---------------- 1 & 3. Users, Acquisition & Faction Distribution ----------------
    total_users = 0
    verified_users = 0
    circulating_glimmer = 0
    referral_sources: List[Dict[str, Any]] = []
    faction_distribution: List[Dict[str, Any]] = []

    if has_users:
        has_is_verified = _column_exists(cur, "users", "is_verified")
        has_glimmer_balance = _column_exists(cur, "users", "glimmer_balance")
        has_referral_source = _column_exists(cur, "users", "referral_source")
        has_faction = _column_exists(cur, "users", "faction")

        verified_expr = (
            "COALESCE(SUM(CASE WHEN is_verified THEN 1 ELSE 0 END), 0)::int"
            if has_is_verified
            else "0::int"
        )
        glimmer_expr = (
            "COALESCE(SUM(glimmer_balance), 0)::bigint"
            if has_glimmer_balance
            else "0::bigint"
        )
        cur.execute(
            f"""
            SELECT
                COUNT(*)::int AS total_users,
                {verified_expr} AS verified_users,
                {glimmer_expr} AS circulating_balance
            FROM users
            """
        )
        urow = cur.fetchone() or {}
        total_users = int(urow.get("total_users") or 0)
        verified_users = int(urow.get("verified_users") or 0)
        circulating_glimmer = int(urow.get("circulating_balance") or 0)

        if has_referral_source:
            cur.execute(
                """
                SELECT
                    COALESCE(NULLIF(TRIM(referral_source), ''), 'Direct / Organic') AS source,
                    COUNT(*)::int AS count
                FROM users
                GROUP BY 1
                ORDER BY count DESC, source ASC
                """
            )
            referral_sources = [
                {"source": str(r["source"]), "count": int(r["count"] or 0)}
                for r in (cur.fetchall() or [])
            ]
        elif total_users > 0:
            referral_sources = [{"source": "Direct / Organic", "count": total_users}]

        if has_faction:
            cur.execute(
                """
                SELECT
                    COALESCE(NULLIF(TRIM(faction), ''), 'Unassigned') AS faction,
                    COUNT(*)::int AS count
                FROM users
                GROUP BY 1
                ORDER BY count DESC, faction ASC
                """
            )
            faction_distribution = [
                {"faction": str(r["faction"]), "count": int(r["count"] or 0)}
                for r in (cur.fetchall() or [])
            ]

    top_referrers: List[Dict[str, Any]] = []
    if has_referrals and has_users:
        cur.execute(
            """
            SELECT u.nickname AS referrer, COUNT(r.id)::int AS count
            FROM referrals r
            JOIN users u ON r.referrer_id = u.id
            GROUP BY u.nickname
            ORDER BY count DESC, u.nickname ASC
            LIMIT 25
            """
        )
        top_referrers = [
            {"referrer": str(r["referrer"]), "count": int(r["count"] or 0)}
            for r in (cur.fetchall() or [])
        ]

    decks_summary = {
        "total_decks": 0,
        "public_decks": 0,
        "preconstructed_decks": 0,
        "total_likes": 0,
    }
    if has_decks:
        has_is_public = _column_exists(cur, "decks", "is_public")
        has_is_precon = _column_exists(cur, "decks", "is_preconstructed")
        pub_expr = (
            "COALESCE(SUM(CASE WHEN COALESCE(is_public, TRUE) THEN 1 ELSE 0 END), 0)::int"
            if has_is_public
            else "0::int"
        )
        precon_expr = (
            "COALESCE(SUM(CASE WHEN COALESCE(is_preconstructed, FALSE) THEN 1 ELSE 0 END), 0)::int"
            if has_is_precon
            else "0::int"
        )
        cur.execute(
            f"""
            SELECT
                COUNT(*)::int AS total_decks,
                {pub_expr} AS public_decks,
                {precon_expr} AS preconstructed_decks
            FROM decks
            """
        )
        drow = cur.fetchone() or {}
        decks_summary["total_decks"] = int(drow.get("total_decks") or 0)
        decks_summary["public_decks"] = int(drow.get("public_decks") or 0)
        decks_summary["preconstructed_decks"] = int(drow.get("preconstructed_decks") or 0)

    if has_deck_likes:
        cur.execute("SELECT COUNT(*)::int AS c FROM deck_likes")
        lrow = cur.fetchone() or {}
        decks_summary["total_likes"] = int(lrow.get("c") or 0)

    page_views_total = 0
    if has_page_views:
        cur.execute("SELECT COUNT(*)::int AS c FROM page_views")
        prow = cur.fetchone() or {}
        page_views_total = int(prow.get("c") or 0)

    # ---------------- 2. Game Balance & Match Telemetry ----------------
    active_matches = 0
    completed_matches = 0
    competitive_ended_matches = 0
    tutorial_matches = 0
    draws = 0
    matches_by_mode: List[Dict[str, Any]] = []
    deck_win_rates: List[Dict[str, Any]] = []
    daily_matches: List[Dict[str, Any]] = []
    first_vs_second: Dict[str, Any] = {
        "first": 50.0,
        "second": 50.0,
        "p1_wins": 0,
        "p2_wins": 0,
        "draws": 0,
        "decided_matches": 0,
        "first_mover_wr": None,
        "second_mover_wr": None,
        "first_mover_wins": 0,
        "second_mover_wins": 0,
        "sample_size": 0,
    }

    if has_matches:
        has_mode = _column_exists(cur, "matches", "mode")
        has_is_ranked = _column_exists(cur, "matches", "is_ranked")
        has_p1_deck = _column_exists(cur, "matches", "player1_deck")
        has_p2_deck = _column_exists(cur, "matches", "player2_deck")
        has_created_at = _column_exists(cur, "matches", "created_at")

        mode_expr = _match_mode_sql(has_mode, has_is_ranked)
        winner_expr = _winner_int_sql()

        cur.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN status IN ('PLAYING', 'DICE_ROLL') THEN 1 ELSE 0 END), 0)::int AS active_matches,
                COALESCE(SUM(CASE WHEN status = 'ENDED' THEN 1 ELSE 0 END), 0)::int AS completed_matches
            FROM matches
            """
        )
        mrow = cur.fetchone() or {}
        active_matches = int(mrow.get("active_matches") or 0)
        completed_matches = int(mrow.get("completed_matches") or 0)

        cur.execute(
            f"""
            SELECT
                {mode_expr} AS mode_name,
                COUNT(*)::int AS total,
                COALESCE(SUM(CASE WHEN status = 'ENDED' THEN 1 ELSE 0 END), 0)::int AS completed
            FROM matches
            GROUP BY 1
            ORDER BY total DESC, mode_name ASC
            """
        )
        for r in (cur.fetchall() or []):
            mname = str(r["mode_name"])
            tot = int(r["total"] or 0)
            comp = int(r["completed"] or 0)
            matches_by_mode.append({"mode": mname, "total": tot, "completed": comp})
            if mname == "tutorial":
                tutorial_matches += comp
            else:
                competitive_ended_matches += comp

        # Competitive First-vs-Second (slot 1 vs slot 2) + true dice-roll first-mover WR
        cur.execute(
            f"""
            WITH comp AS (
                SELECT
                    {winner_expr} AS winner_int,
                    CASE
                        WHEN COALESCE(state->'diceRolls'->>'1', '') ~ '^[0-9]+$'
                         AND COALESCE(state->'diceRolls'->>'2', '') ~ '^[0-9]+$'
                         AND (state->'diceRolls'->>'1')::int <> (state->'diceRolls'->>'2')::int
                        THEN CASE
                            WHEN (state->'diceRolls'->>'1')::int > (state->'diceRolls'->>'2')::int THEN 1
                            ELSE 2
                        END
                        ELSE NULL
                    END AS first_mover_slot
                FROM matches
                WHERE status = 'ENDED'
                  AND ({mode_expr}) <> 'tutorial'
            )
            SELECT
                COALESCE(SUM(CASE WHEN winner_int = 1 THEN 1 ELSE 0 END), 0)::int AS p1_wins,
                COALESCE(SUM(CASE WHEN winner_int = 2 THEN 1 ELSE 0 END), 0)::int AS p2_wins,
                COALESCE(SUM(CASE WHEN winner_int = 0 THEN 1 ELSE 0 END), 0)::int AS draws,
                COALESCE(SUM(CASE WHEN winner_int IN (1, 2) AND first_mover_slot IS NOT NULL AND winner_int = first_mover_slot THEN 1 ELSE 0 END), 0)::int AS first_mover_wins,
                COALESCE(SUM(CASE WHEN winner_int IN (1, 2) AND first_mover_slot IS NOT NULL AND winner_int <> first_mover_slot THEN 1 ELSE 0 END), 0)::int AS second_mover_wins
            FROM comp
            """
        )
        frow = cur.fetchone() or {}
        p1_wins = int(frow.get("p1_wins") or 0)
        p2_wins = int(frow.get("p2_wins") or 0)
        draws = int(frow.get("draws") or 0)
        decided = p1_wins + p2_wins
        fm_wins = int(frow.get("first_mover_wins") or 0)
        sm_wins = int(frow.get("second_mover_wins") or 0)
        dice_sample = fm_wins + sm_wins

        first_vs_second = {
            "first": round((p1_wins / decided) * 100, 1) if decided > 0 else 50.0,
            "second": round((p2_wins / decided) * 100, 1) if decided > 0 else 50.0,
            "p1_wins": p1_wins,
            "p2_wins": p2_wins,
            "draws": draws,
            "decided_matches": decided,
            "first_mover_wr": round((fm_wins / dice_sample) * 100, 1) if dice_sample > 0 else None,
            "second_mover_wr": round((sm_wins / dice_sample) * 100, 1) if dice_sample > 0 else None,
            "first_mover_wins": fm_wins,
            "second_mover_wins": sm_wins,
            "sample_size": dice_sample,
        }

        # Competitive Deck Win Rates (tutorials excluded)
        if has_p1_deck and has_p2_deck:
            cur.execute(
                f"""
                WITH comp AS (
                    SELECT
                        player1_deck,
                        player2_deck,
                        {winner_expr} AS winner_int
                    FROM matches
                    WHERE status = 'ENDED'
                      AND ({mode_expr}) <> 'tutorial'
                ),
                slots AS (
                    SELECT
                        player1_deck AS deck_name,
                        CASE WHEN winner_int = 1 THEN 1 ELSE 0 END AS win_flag
                    FROM comp
                    WHERE player1_deck IS NOT NULL AND TRIM(player1_deck) <> ''
                    UNION ALL
                    SELECT
                        player2_deck AS deck_name,
                        CASE WHEN winner_int = 2 THEN 1 ELSE 0 END AS win_flag
                    FROM comp
                    WHERE player2_deck IS NOT NULL AND TRIM(player2_deck) <> ''
                )
                SELECT
                    deck_name AS deck,
                    SUM(win_flag)::int AS wins,
                    COUNT(*)::int AS total_games
                FROM slots
                GROUP BY deck_name
                ORDER BY total_games DESC, wins DESC, deck_name ASC
                """
            )
            for r in (cur.fetchall() or []):
                tot_g = int(r["total_games"] or 0)
                w = int(r["wins"] or 0)
                deck_win_rates.append(
                    {
                        "deck": str(r["deck"]),
                        "wins": w,
                        "totalGames": tot_g,
                        "winRate": round((w / tot_g) * 100, 1) if tot_g > 0 else 0.0,
                    }
                )

        # Daily match velocity (last 30 days)
        if has_created_at:
            cur.execute(
                """
                SELECT
                    TO_CHAR(DATE(created_at), 'YYYY-MM-DD') AS day,
                    COUNT(*)::int AS matches,
                    COALESCE(SUM(CASE WHEN status = 'ENDED' THEN 1 ELSE 0 END), 0)::int AS completed
                FROM matches
                WHERE created_at >= NOW() - INTERVAL '30 days'
                GROUP BY DATE(created_at)
                ORDER BY DATE(created_at) ASC
                """
            )
            daily_matches = [
                {
                    "date": str(r["day"]),
                    "matches": int(r["matches"] or 0),
                    "completed": int(r["completed"] or 0),
                }
                for r in (cur.fetchall() or [])
            ]

    # ---------------- 4. Collector Waitlist & Physical-to-Digital Redemption ----------------
    waitlist_signups = 0
    waitlist_reserved_boxes = 0
    waitlist_by_tier: List[Dict[str, Any]] = []
    waitlist_by_source: List[Dict[str, Any]] = []

    if has_waitlist:
        cur.execute(
            """
            SELECT
                COUNT(*)::int AS signups,
                COALESCE(SUM(CASE WHEN interest_tier = 'founder_box' THEN quantity ELSE 1 END), 0)::int AS reserved_boxes
            FROM collector_waitlist
            """
        )
        wrow = cur.fetchone() or {}
        waitlist_signups = int(wrow.get("signups") or 0)
        waitlist_reserved_boxes = int(wrow.get("reserved_boxes") or 0)

        cur.execute(
            """
            SELECT
                interest_tier,
                COUNT(*)::int AS signups,
                COALESCE(SUM(CASE WHEN interest_tier = 'founder_box' THEN quantity ELSE 1 END), 0)::int AS units
            FROM collector_waitlist
            GROUP BY interest_tier
            ORDER BY units DESC, interest_tier ASC
            """
        )
        for r in (cur.fetchall() or []):
            tier_key = str(r["interest_tier"])
            waitlist_by_tier.append(
                {
                    "tier": tier_key,
                    "label": WAITLIST_TIER_LABELS.get(tier_key, tier_key.replace("_", " ").title()),
                    "signups": int(r["signups"] or 0),
                    "units": int(r["units"] or 0),
                }
            )

        cur.execute(
            """
            SELECT
                COALESCE(NULLIF(TRIM(source), ''), 'shop') AS source,
                COUNT(*)::int AS count
            FROM collector_waitlist
            GROUP BY 1
            ORDER BY count DESC, source ASC
            """
        )
        waitlist_by_source = [
            {"source": str(r["source"]), "count": int(r["count"] or 0)}
            for r in (cur.fetchall() or [])
        ]

    total_batches = 0
    total_codes_issued = 0
    total_codes_redeemed = 0
    redemption_by_product: List[Dict[str, Any]] = []

    if has_redemption_batches:
        cur.execute("SELECT COUNT(*)::int AS c FROM redemption_batches")
        brow = cur.fetchone() or {}
        total_batches = int(brow.get("c") or 0)

    if has_redemption_codes:
        cur.execute(
            """
            SELECT
                product_type,
                COUNT(*)::int AS issued,
                COALESCE(SUM(CASE WHEN redeemed_at IS NOT NULL THEN 1 ELSE 0 END), 0)::int AS redeemed
            FROM redemption_codes
            GROUP BY product_type
            ORDER BY issued DESC, product_type ASC
            """
        )
        for r in (cur.fetchall() or []):
            ptype = str(r["product_type"])
            issued = int(r["issued"] or 0)
            redeemed = int(r["redeemed"] or 0)
            total_codes_issued += issued
            total_codes_redeemed += redeemed
            tier_meta = PRODUCT_TIERS.get(ptype) or {}
            redemption_by_product.append(
                {
                    "product_type": ptype,
                    "label": tier_meta.get("label") or ptype.replace("_", " ").title(),
                    "issued": issued,
                    "redeemed": redeemed,
                    "rate_pct": round((redeemed / issued) * 100, 1) if issued > 0 else 0.0,
                }
            )

    redemption_rate_pct = (
        round((total_codes_redeemed / total_codes_issued) * 100, 1)
        if total_codes_issued > 0
        else 0.0
    )
    waitlist_fill_pct = (
        round(min(100.0, (waitlist_reserved_boxes / PRINT_RUN_GOAL_BOXES) * 100), 1)
        if PRINT_RUN_GOAL_BOXES > 0
        else 0.0
    )

    # ---------------- 5. Economy & Store ----------------
    glimmer_earned = 0
    glimmer_spent = 0
    glimmer_by_source: List[Dict[str, Any]] = []

    if has_glimmer_tx:
        cur.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN amount > 0 THEN amount ELSE 0 END), 0)::bigint AS earned,
                COALESCE(SUM(CASE WHEN amount < 0 THEN ABS(amount) ELSE 0 END), 0)::bigint AS spent
            FROM glimmer_transactions
            """
        )
        grow = cur.fetchone() or {}
        glimmer_earned = int(grow.get("earned") or 0)
        glimmer_spent = int(grow.get("spent") or 0)

        cur.execute(
            """
            SELECT
                COALESCE(NULLIF(TRIM(source), ''), 'other') AS source,
                COALESCE(SUM(amount), 0)::bigint AS net_amount,
                COUNT(*)::int AS tx_count
            FROM glimmer_transactions
            GROUP BY 1
            ORDER BY tx_count DESC, source ASC
            """
        )
        glimmer_by_source = [
            {
                "source": str(r["source"]),
                "net_amount": int(r["net_amount"] or 0),
                "tx_count": int(r["tx_count"] or 0),
            }
            for r in (cur.fetchall() or [])
        ]

    paid_orders = 0
    pending_orders = 0
    total_orders = 0
    total_checkout_amount = 0.0
    total_cogs = 0.0
    total_shipping = 0.0
    orders_by_status: List[Dict[str, Any]] = []
    orders_by_country: List[Dict[str, Any]] = []

    if has_shop_orders:
        has_cogs = _column_exists(cur, "shop_orders", "total_cogs")
        has_shipping = _column_exists(cur, "shop_orders", "shipping_cost")
        has_country = _column_exists(cur, "shop_orders", "country")

        cogs_expr = "COALESCE(total_cogs, 0)" if has_cogs else "0"
        ship_expr = "COALESCE(shipping_cost, 0)" if has_shipping else "0"

        cur.execute(
            f"""
            SELECT
                UPPER(COALESCE(NULLIF(TRIM(status), ''), 'PENDING')) AS status_norm,
                COUNT(*)::int AS count,
                COALESCE(SUM(COALESCE(total_amount, 0)), 0)::float AS amount,
                COALESCE(SUM({cogs_expr}), 0)::float AS cogs,
                COALESCE(SUM({ship_expr}), 0)::float AS shipping
            FROM shop_orders
            GROUP BY 1
            ORDER BY count DESC, status_norm ASC
            """
        )
        for r in (cur.fetchall() or []):
            st = str(r["status_norm"])
            cnt = int(r["count"] or 0)
            amt = round(float(r["amount"] or 0.0), 2)
            cogs_val = float(r["cogs"] or 0.0)
            ship_val = float(r["shipping"] or 0.0)

            total_orders += cnt
            orders_by_status.append({"status": st, "count": cnt, "amount": amt})

            if st in PAID_ORDER_STATUSES:
                paid_orders += cnt
                total_checkout_amount += amt
                total_cogs += cogs_val
                total_shipping += ship_val
            elif st == "PENDING":
                pending_orders += cnt

        if has_country:
            cur.execute(
                """
                SELECT
                    COALESCE(NULLIF(TRIM(country), ''), 'Unknown') AS country,
                    COUNT(*)::int AS count,
                    COALESCE(SUM(COALESCE(total_amount, 0)), 0)::float AS amount
                FROM shop_orders
                WHERE UPPER(COALESCE(status, '')) IN ('PAID', 'SHIPPED', 'DELIVERED')
                GROUP BY 1
                ORDER BY count DESC, country ASC
                LIMIT 25
                """
            )
            orders_by_country = [
                {
                    "country": str(r["country"]),
                    "count": int(r["count"] or 0),
                    "amount": round(float(r["amount"] or 0.0), 2),
                }
                for r in (cur.fetchall() or [])
            ]

    # ---------------- 6. Tournaments Hub Activity ----------------
    total_tournaments = 0
    tournaments_by_status = {"open": 0, "active": 0, "completed": 0}
    total_tournament_participants = 0
    total_tournament_matches = 0
    completed_tournament_matches = 0
    top_tournament_decks: List[Dict[str, Any]] = []

    if has_tournaments:
        cur.execute(
            """
            SELECT
                LOWER(COALESCE(NULLIF(TRIM(status), ''), 'open')) AS status_norm,
                COUNT(*)::int AS count
            FROM tournaments
            GROUP BY 1
            """
        )
        for r in (cur.fetchall() or []):
            st = str(r["status_norm"])
            cnt = int(r["count"] or 0)
            total_tournaments += cnt
            if st in tournaments_by_status:
                tournaments_by_status[st] += cnt
            else:
                tournaments_by_status[st] = cnt

    if has_tournament_participants:
        cur.execute("SELECT COUNT(*)::int AS c FROM tournament_participants")
        prow = cur.fetchone() or {}
        total_tournament_participants = int(prow.get("c") or 0)

        cur.execute(
            """
            SELECT
                COALESCE(NULLIF(TRIM(deck_name), ''), 'Unnamed Deck') AS deck_name,
                MAX(deck_code) AS deck_code,
                COUNT(*)::int AS entries,
                COALESCE(SUM(COALESCE(wins, 0)), 0)::int AS wins
            FROM tournament_participants
            GROUP BY 1
            ORDER BY entries DESC, wins DESC, deck_name ASC
            LIMIT 15
            """
        )
        top_tournament_decks = [
            {
                "deck_name": str(r["deck_name"]),
                "deck_code": r.get("deck_code"),
                "entries": int(r["entries"] or 0),
                "wins": int(r["wins"] or 0),
            }
            for r in (cur.fetchall() or [])
        ]

    if has_tournament_matches:
        cur.execute(
            """
            SELECT
                COUNT(*)::int AS total_matches,
                COALESCE(SUM(CASE WHEN LOWER(COALESCE(status, '')) = 'completed' THEN 1 ELSE 0 END), 0)::int AS completed_matches
            FROM tournament_matches
            """
        )
        tmrow = cur.fetchone() or {}
        total_tournament_matches = int(tmrow.get("total_matches") or 0)
        completed_tournament_matches = int(tmrow.get("completed_matches") or 0)

    # ---------------- 7. Meta Simulator Snapshot ----------------
    meta_simulator_snapshot = _load_meta_simulator_snapshot(sim_summary_path)

    return {
        "overview": {
            "total_users": total_users,
            "verified_users": verified_users,
            "active_matches": active_matches,
            "completed_matches": completed_matches,
            "waitlist_signups": waitlist_signups,
            "waitlist_reserved_boxes": waitlist_reserved_boxes,
            "waitlist_goal_boxes": PRINT_RUN_GOAL_BOXES,
            "codes_issued": total_codes_issued,
            "codes_redeemed": total_codes_redeemed,
            "paid_orders": paid_orders,
            "total_tournaments": total_tournaments,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        },
        "game_balance": {
            "total_ended_matches": completed_matches,
            "competitive_ended_matches": competitive_ended_matches,
            "tutorial_matches": tutorial_matches,
            "draws": draws,
            "matches_by_mode": matches_by_mode,
            "first_vs_second": first_vs_second,
            "deck_win_rates": deck_win_rates,
            "daily_matches": daily_matches,
        },
        "acquisition_and_community": {
            "referral_sources": referral_sources,
            "top_referrers": top_referrers,
            "faction_distribution": faction_distribution,
            "decks_summary": decks_summary,
            "page_views_total": page_views_total,
        },
        "waitlist_and_redemption": {
            "waitlist": {
                "signups": waitlist_signups,
                "reserved_boxes": waitlist_reserved_boxes,
                "goal_boxes": PRINT_RUN_GOAL_BOXES,
                "fill_pct": waitlist_fill_pct,
                "by_tier": waitlist_by_tier,
                "by_source": waitlist_by_source,
            },
            "redemption": {
                "total_batches": total_batches,
                "total_codes_issued": total_codes_issued,
                "total_codes_redeemed": total_codes_redeemed,
                "redemption_rate_pct": redemption_rate_pct,
                "by_product_type": redemption_by_product,
            },
        },
        "economy_and_store": {
            "glimmer": {
                "circulating_balance": circulating_glimmer,
                "total_earned": glimmer_earned,
                "total_spent": glimmer_spent,
                "by_source": glimmer_by_source,
            },
            "orders": {
                "paid_orders": paid_orders,
                "pending_orders": pending_orders,
                "total_orders": total_orders,
                "total_checkout_amount": round(total_checkout_amount, 2),
                "total_cogs": round(total_cogs, 2),
                "total_shipping": round(total_shipping, 2),
                "currency_note": "Checkout Total (Mixed Checkout Currency)",
                "by_status": orders_by_status,
                "by_country": orders_by_country,
            },
        },
        "tournaments": {
            "total_tournaments": total_tournaments,
            "by_status": tournaments_by_status,
            "total_participants": total_tournament_participants,
            "total_matches": total_tournament_matches,
            "completed_matches": completed_tournament_matches,
            "top_decks": top_tournament_decks,
        },
        "meta_simulator_snapshot": meta_simulator_snapshot,
    }


def register(api: APIRouter, deps: Dict[str, Any]) -> None:
    """Register unified telemetry endpoints onto the FastAPI /api router."""
    db_ctx: Callable[[], Any] = deps["DB"]
    get_user_from_request: Callable[[Request], Optional[Dict[str, Any]]] = deps["get_user_from_request"]
    sim_summary_path: Optional[Path] = deps.get("sim_summary_path")

    @api.get("/admin/telemetry/unified")
    def get_unified_telemetry(request: Request):
        user = get_user_from_request(request)
        if not user:
            raise HTTPException(status_code=401, detail="Authentication required")
        if not user.get("is_admin"):
            raise HTTPException(status_code=403, detail="Admin access required")

        with db_ctx() as cur:
            return collect_unified_telemetry(cur, sim_summary_path=sim_summary_path)
