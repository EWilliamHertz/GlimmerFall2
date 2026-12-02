#!/usr/bin/env python3
"""
GlimmerFall TCG — Headless 322-Card Monte Carlo Balance & Meta Simulator.

Zero database dependency. Loads `card_engine/designer_cards_322.json` directly,
normalizes Unicode punctuation, validates all 322 cards, and simulates genuine
1v1 matches with symmetric tactical AI (50/50 first/second seat alternation)
across:
  1. All 4 canonical 40-card starter decks
  2. All 8 constructed meta archetypes (mono- and dual-faction)
  3. A deterministic 322-card pool coverage sweep ensuring every card is tested
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

# ---------------------------------------------------------------------------
# Core Game Constants
# ---------------------------------------------------------------------------

NEXUS_HP = 30
HAND_START = 5
DECK_SIZE = 40
COPY_MAX = 3
MAX_ENERGY = 12
MAX_HAND_SIZE = 10
MAX_TURNS = 60
OUTLIER_HIGH = 58.0
OUTLIER_LOW = 42.0

ALL_KEYWORDS: Tuple[str, ...] = (
    "Guard",
    "Evasive",
    "Stealth",
    "Lethal",
    "Overwhelm",
    "Shield",
    "Lifesteal",
    "Echo",
    "Piercing",
    "Spellshield",
    "Charge",
)
GRANTABLE_KEYWORDS: Tuple[str, ...] = tuple(k for k in ALL_KEYWORDS if k != "Echo")
FACTIONS: Tuple[str, ...] = ("Solari", "Umbri", "Terra", "Aether")
CARD_TYPES: Tuple[str, ...] = ("Entity", "Rite", "Flash", "Relic")

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CARDS_PATH = REPO_ROOT / "card_engine" / "designer_cards_322.json"
DEFAULT_OUT_PATH = REPO_ROOT / "card_engine" / "sim_reports" / "latest_summary.json"

WORDNUM = {
    "a": 1,
    "an": 1,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
}


def normalize_text(text: Optional[str]) -> str:
    if not text:
        return ""
    return (
        str(text)
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .strip()
    )


def _num(tok: Optional[str], default: int = 1) -> int:
    if tok is None:
        return default
    t = str(tok).strip().lower()
    if t.isdigit():
        return int(t)
    return WORDNUM.get(t, default)


# ---------------------------------------------------------------------------
# Canonical 4 Starter Decks & 8 Constructed Meta Archetypes
# ---------------------------------------------------------------------------

STARTER_DECK_SPECS: List[Dict[str, Any]] = [
    {
        "name": "Solar Singularity",
        "deck_key": "solar_singularity",
        "faction": "Solari",
        "sku": "GF-AWK-TD01",
        "category": "starter",
        "cards": [
            ("Firstlight Scout", 1),
            ("Sunspire Acolyte", 3),
            ("Emberwing Courier", 3),
            ("Luminous Guide", 2),
            ("Radiant Blessing", 2),
            ("Radiant Shield", 2),
            ("Dawnblade Templar", 3),
            ("Solari Standard Bearer", 2),
            ("Judgement of the Sun", 3),
            ("Haloed Bastion", 2),
            ("Golden Lion", 3),
            ("Zenith Inquisitor", 2),
            ("Decree of the Sun", 2),
            ("Morningstar Knight", 3),
            ("Sunspire Archon", 2),
            ("Divine Verdict", 2),
            ("Sunfire Drake", 2),
            ("Blazing Seraph", 1),
        ],
    },
    {
        "name": "The Graveglass Veil",
        "deck_key": "graveglass_veil",
        "faction": "Umbri",
        "sku": "GF-AWK-TD02",
        "category": "starter",
        "cards": [
            ("Shadow Cloak", 2),
            ("Void Stalker", 3),
            ("Gloom Bat", 3),
            ("Soul Drain", 3),
            ("Graveglass Oracle", 3),
            ("Soul Tithe", 2),
            ("Abyssal Hound", 3),
            ("Nightblade Infiltrator", 3),
            ("Ebon Duelist", 2),
            ("Gloam Reaper", 2),
            ("Unmake", 3),
            ("Abyssal Grasp", 3),
            ("Ravenous Echo", 3),
            ("Sepulcher Warden", 2),
            ("The Nightfall King", 3),
        ],
    },
    {
        "name": "Fractured Continuum",
        "deck_key": "fractured_continuum",
        "faction": "Aether",
        "sku": "GF-AWK-TD03",
        "category": "starter",
        "cards": [
            ("Formula of Sparks", 2),
            ("Riftblade Scout", 2),
            ("Flowbook", 3),
            ("Chrono Shift", 2),
            ("Gravity Warden", 3),
            ("Gravity Well", 3),
            ("Temporal Duelist", 3),
            ("Mind Sculptor", 3),
            ("Aetheric Blast", 3),
            ("Stormweaver", 2),
            ("Astral Drake", 3),
            ("Phasewing Drake", 2),
            ("Aether Golem", 3),
            ("Rift Titan", 3),
            ("Reality Fracture", 2),
            ("The Infinite Loop", 1),
        ],
    },
    {
        "name": "Gaia's Loop",
        "deck_key": "gaias_loop",
        "faction": "Terra",
        "sku": "GF-AWK-TD04",
        "category": "starter",
        "cards": [
            ("Sapling Defender", 1),
            ("Nature's Bounty", 2),
            ("Rootbound Mystic", 2),
            ("Mossback Forager", 3),
            ("Bramble Stag", 3),
            ("Boulderhide Charger", 2),
            ("Canopy Ambush", 2),
            ("Seismic Stomp", 2),
            ("Renewal Spring", 2),
            ("Forest Warden", 3),
            ("Thornweave Matron", 3),
            ("Ironwood Armor", 2),
            ("Landslide Verdict", 2),
            ("Granite Behemoth", 3),
            ("Primordial Growth", 2),
            ("Stonekin Elder", 2),
            ("Avalanche Herd", 1),
            ("Gaia, The World-Soul", 3),
        ],
    },
]

ARCHETYPE_DECK_SPECS: List[Dict[str, Any]] = [
    {
        "name": "Solari Sunfire Aggro",
        "deck_key": "solari_sunfire_aggro",
        "faction": "Solari",
        "category": "archetype",
        "cards": [
            ("Solari Vanguard", 3),
            ("Solar Initiate", 3),
            ("Solari Charger", 3),
            ("Sunspire Acolyte", 3),
            ("Flare Strike", 3),
            ("Radiant Strike", 2),
            ("Flash of Brilliance", 2),
            ("Emberwing Courier", 3),
            ("Lightsworn Archer", 3),
            ("Ashen Penitent", 2),
            ("Consecrated Ground", 2),
            ("Solarion Charioteer", 3),
            ("Solari Standard Bearer", 3),
            ("Judgement of the Sun", 2),
            ("Morningstar Knight", 2),
            ("Sunfire Drake", 1),
        ],
    },
    {
        "name": "Umbri Bloodhex & Drain",
        "deck_key": "umbri_bloodhex_drain",
        "faction": "Umbri",
        "category": "archetype",
        "cards": [
            ("Crypt Leech", 3),
            ("Voidling", 2),
            ("Voidling Swarm", 3),
            ("Blood Offering", 2),
            ("Dark Ritual", 2),
            ("Gloom Bat", 3),
            ("Void Stalker", 2),
            ("Bloodhex Cultist", 2),
            ("Tome of the Bloodhex", 2),
            ("Soul Drain", 3),
            ("Abyssal Hound", 3),
            ("Nightblade Infiltrator", 2),
            ("Unmake", 3),
            ("Soul Harvester", 2),
            ("Crypt Lord Malakor", 2),
            ("Nightfall Plague", 2),
            ("The Nightfall King", 2),
        ],
    },
    {
        "name": "Aether Spell-Storm Tempo",
        "deck_key": "aether_spell_storm_tempo",
        "faction": "Aether",
        "category": "archetype",
        "cards": [
            ("Astral Beacon", 3),
            ("Chrono Novice", 3),
            ("Mana Bolt", 3),
            ("Astral Insight", 3),
            ("Chronocore Prism", 2),
            ("Aether Weaver", 3),
            ("Paradox Adept", 2),
            ("Flowbook", 3),
            ("Chrono Shift", 2),
            ("Aether Mage", 3),
            ("Riftblade Spellweaver", 2),
            ("Mirrorgate", 2),
            ("Aetheric Blast", 2),
            ("Stormweaver", 2),
            ("Aether Golem", 3),
            ("Comet Array", 1),
            ("Singularity Engine", 1),
        ],
    },
    {
        "name": "Terra World-Soul Ramp",
        "deck_key": "terra_world_soul_ramp",
        "faction": "Terra",
        "category": "archetype",
        "cards": [
            ("Nourish the Soil", 3),
            ("Forest Burrower", 2),
            ("Rootbound Mystic", 3),
            ("Mossback Forager", 3),
            ("Terra Druid", 2),
            ("Wild Growth", 3),
            ("Renewal Spring", 3),
            ("Glimmer Orchard", 2),
            ("Forest Warden", 3),
            ("Deepwood Treant", 3),
            ("Primordial Growth", 2),
            ("Granite Behemoth", 2),
            ("Call of the Wild Herd", 2),
            ("Primeval Hydra", 2),
            ("Terra Ancient", 2),
            ("Gaia, The World-Soul", 3),
        ],
    },
    {
        "name": "Solari-Aether Evasive Skies",
        "deck_key": "solari_aether_evasive_skies",
        "faction": "Solari/Aether",
        "category": "archetype",
        "cards": [
            ("Firstlight Scout", 3),
            ("Aether Sprite", 3),
            ("Solari Charger", 3),
            ("Rift Wisp", 2),
            ("Riftblade Scout", 3),
            ("Emberwing Courier", 3),
            ("Spell Pierce", 2),
            ("Counterspell", 2),
            ("Temporal Duelist", 3),
            ("Lightsworn Archer", 2),
            ("Astral Drake", 3),
            ("Gilded Pegasus", 2),
            ("Phasewing Drake", 2),
            ("Solar Eagle", 2),
            ("Sunfire Drake", 3),
            ("Blazing Seraph", 2),
        ],
    },
    {
        "name": "Umbri-Terra Attrition & Recursion",
        "deck_key": "umbri_terra_attrition_recursion",
        "faction": "Umbri/Terra",
        "category": "archetype",
        "cards": [
            ("Moss Sproutling", 3),
            ("Voidling Swarm", 3),
            ("Mossback Forager", 3),
            ("Rootbound Mystic", 2),
            ("Soul Drain", 3),
            ("Sylvan Shaman", 3),
            ("Graveglass Oracle", 3),
            ("Nightblade Infiltrator", 2),
            ("Mycelial Network", 2),
            ("Soul Harvester", 2),
            ("Unmake", 2),
            ("Thornweave Matron", 2),
            ("Crypt Lord Malakor", 2),
            ("Dreadsteed Knight", 2),
            ("Sepulcher Warden", 2),
            ("The Nightfall King", 2),
            ("Umbri Overlord", 2),
        ],
    },
    {
        "name": "Solari-Terra Citadel Guard",
        "deck_key": "solari_terra_citadel_guard",
        "faction": "Solari/Terra",
        "category": "archetype",
        "cards": [
            ("Sunspire Acolyte", 3),
            ("Luminous Guide", 3),
            ("Radiant Shield", 2),
            ("Dawnblade Templar", 3),
            ("Haloed Bastion", 2),
            ("Bramble Armor", 2),
            ("Renewal Spring", 3),
            ("Golden Lion", 3),
            ("Deepwood Treant", 3),
            ("Ancient Canopy", 2),
            ("Grove Sanctuary", 2),
            ("Sunspire Archon", 3),
            ("Granite Behemoth", 2),
            ("Brambleheart Behemoth", 2),
            ("Divine Verdict", 2),
            ("Sunwell Guardian", 3),
        ],
    },
    {
        "name": "Umbri-Aether Void Control",
        "deck_key": "umbri_aether_void_control",
        "faction": "Umbri/Aether",
        "category": "archetype",
        "cards": [
            ("Fading Memory", 2),
            ("Refracted Fate", 3),
            ("Counterspell", 3),
            ("Whispers of the Void", 2),
            ("Flowbook", 3),
            ("Chrono Shift", 2),
            ("Soul Drain", 3),
            ("Gravity Well", 3),
            ("Frost Nova", 2),
            ("Mind Sculptor", 3),
            ("Unmake", 3),
            ("Gloam Reaper", 2),
            ("Nightfall Plague", 2),
            ("Eclipse Edict", 2),
            ("Reality Fracture", 2),
            ("Starlight Sovereign", 2),
            ("The Infinite Loop", 1),
        ],
    },
]


# ---------------------------------------------------------------------------
# Card Catalog Loading, Validation & Mechanic Compilation
# ---------------------------------------------------------------------------

@dataclass
class CardSpec:
    id: str
    collector_number: int
    name: str
    faction: str
    card_type: str
    cost: int
    power: Optional[int]
    health: Optional[int]
    keywords: Tuple[str, ...]
    rarity: str
    description: str
    low_desc: str
    # Pre-compiled behavior metadata
    handled: bool = False
    is_vanilla: bool = False
    is_attachment: bool = False
    attach_buff: Tuple[int, int] = (0, 0)
    attach_keywords: Tuple[str, ...] = ()
    attach_temp_keywords: Tuple[str, ...] = ()
    attach_spell_untargetable: bool = False
    attach_heal_end: bool = False
    attach_sac_on_nexus_dmg: bool = False
    # Entity properties
    enters_exhausted: bool = False
    cannot_attack: bool = False
    cannot_strike: bool = False
    cannot_block: bool = False
    damage_reduce: int = 0
    spell_damage_reduce: int = 0
    double_vs_umbri: bool = False
    double_vs_damaged: bool = False
    prevent_combat_dmg_attacking: bool = False
    opposing_lose_charge: bool = False
    no_spells_while_attacking: bool = False
    dynamic_power: Optional[str] = None
    # Global/Relic/Aura flags
    aura_ally: Optional[Tuple[int, int, Optional[str], bool, bool, bool, Tuple[str, ...]]] = None
    aura_enemy: Optional[Tuple[int, int, Tuple[str, ...]]] = None
    cost_modifier: Optional[str] = None
    spell_damage_bonus: int = 0
    nexus_damage_reduce: int = 0
    nexus_damage_cap: Optional[int] = None
    no_max_hand_size: bool = False
    cancel_first_enemy_spell: bool = False
    # Spell / Target hints
    counter_kind: Optional[str] = None
    is_combat_flash: bool = False
    target_mode: str = "none"  # none|enemy_entity|friendly_entity|any_entity|any_target|exhausted_entity|attacking_entity|enemy_relic|relic_or_entity|entity_or_nexus|two_targets
    needs_sacrifice_ally: bool = False
    # Trigger tags
    has_deploy: bool = False
    has_death: bool = False
    has_awakening: bool = False
    has_end_phase: bool = False
    has_attack_trigger: bool = False
    has_struck_trigger: bool = False
    has_strike_or_struck: bool = False
    has_nexus_dmg_trigger: bool = False
    has_any_dmg_trigger: bool = False
    has_take_dmg_trigger: bool = False
    has_survive_dmg_trigger: bool = False
    has_destroy_entity_trigger: bool = False
    has_spell_watch: Optional[str] = None  # "any"|"rite"|"flash"|"second"|"enemy"
    has_ally_enter_watch: Optional[str] = None  # "any"|"solari"
    has_enemy_deploy_watch: bool = False
    has_other_death_watch: Optional[str] = None  # "any"|"friendly"|"enemy"
    has_relic_enter_watch: bool = False
    has_node_watch: bool = False
    has_draw_watch: bool = False
    has_self_hp_loss_watch: bool = False
    has_discard_watch: Optional[str] = None  # "any"|"enemy"
    has_once_per_turn_activate: bool = False


def _parse_keywords_field(raw_kw: Any) -> Tuple[str, ...]:
    if not raw_kw or raw_kw == "None":
        return ()
    out = []
    for part in str(raw_kw).split(","):
        k = part.strip()
        if k and k in ALL_KEYWORDS and k not in out:
            out.append(k)
    return tuple(out)


def _extract_granted_keywords(text_low: str) -> Tuple[str, ...]:
    found = []
    for kw in GRANTABLE_KEYWORDS:
        if re.search(rf"\b{kw.lower()}\b", text_low):
            found.append(kw)
    return tuple(found)


def _parse_stat_mod(text: str) -> Tuple[int, int]:
    m = re.search(r"([+-]\s*\d+)\s*/\s*([+-]\s*\d+)", text)
    if not m:
        return (0, 0)
    return int(m.group(1).replace(" ", "")), int(m.group(2).replace(" ", ""))


def compile_card_spec(raw: Dict[str, Any]) -> CardSpec:
    desc = normalize_text(raw.get("description") or "")
    low = desc.lower()
    kws = _parse_keywords_field(raw.get("keywords"))
    ct = raw["card_type"]
    pw = int(raw["power"]) if raw.get("power") not in (None, "None") else None
    hp = int(raw["health"]) if raw.get("health") not in (None, "None") else None

    spec = CardSpec(
        id=str(raw["id"]),
        collector_number=int(raw["collector_number"]),
        name=normalize_text(raw["name"]),
        faction=raw["faction"],
        card_type=ct,
        cost=int(raw["cost"]),
        power=pw,
        health=hp,
        keywords=kws,
        rarity=raw.get("rarity") or "Common",
        description=desc,
        low_desc=low,
    )

    if not desc:
        spec.is_vanilla = True
        spec.handled = True
        return spec

    # ---- Attachment Relics ----
    if ct == "Relic" and (
        "attached entity" in low or "sacrifice borrowed face" in low
    ):
        spec.is_attachment = True
        spec.attach_buff = _parse_stat_mod(desc)
        if "until end phase" in low:
            spec.attach_temp_keywords = _extract_granted_keywords(low)
        else:
            spec.attach_keywords = _extract_granted_keywords(low)
        if "cannot be targeted by enemy spells or relics" in low:
            spec.attach_spell_untargetable = True
        if "heals all damage at your end phase" in low:
            spec.attach_heal_end = True
        if "sacrifice borrowed face" in low:
            spec.attach_sac_on_nexus_dmg = True
        spec.handled = True
        return spec

    # ---- Static / Restriction / Cost / Aura Flags ----
    if "enters play exhausted" in low:
        spec.enters_exhausted = True
        spec.handled = True
    if "this cannot strike" in low:
        spec.cannot_strike = True
        spec.handled = True
    if "this entity cannot attack" in low:
        spec.cannot_attack = True
        spec.handled = True
    if "this entity cannot block" in low:
        spec.cannot_block = True
        spec.handled = True
    if "reduce all damage dealt to this entity by 1" in low:
        spec.damage_reduce = 1
        spec.handled = True
    if "reduce all spell damage dealt to this entity by 1" in low:
        spec.spell_damage_reduce = 1
        spec.handled = True
    if "deals double damage to umbri entities" in low:
        spec.double_vs_umbri = True
        spec.handled = True
    if "deals double damage to damaged entities" in low:
        spec.double_vs_damaged = True
        spec.handled = True
    if "prevent all combat damage dealt to this entity while it is attacking" in low:
        spec.prevent_combat_dmg_attacking = True
        spec.handled = True
    if "opposing entities lose charge when deployed" in low:
        spec.opposing_lose_charge = True
        spec.handled = True
    if "spells cannot be cast while this is attacking" in low:
        spec.no_spells_while_attacking = True
        spec.handled = True
    if "while stealthed, this entity cannot be targeted by enemy spells" in low:
        spec.handled = True
    if "gets +1/+0 for each other terra entity you control" in low:
        spec.dynamic_power = "terra_others"
        spec.handled = True
    if "gets +2/+0 if an entity was destroyed this turn" in low:
        spec.dynamic_power = "abyssal_hound"
        spec.handled = True

    # Cost modifiers
    if "costs 1 less for each glimmer node you control" in low:
        spec.cost_modifier = "gaia_nodes"
        spec.handled = True
    elif "costs 1 less for each spell you cast this turn" in low:
        spec.cost_modifier = "aether_golem_spells"
        spec.handled = True
    elif "costs 1 less if your nexus is at full health" in low:
        spec.cost_modifier = "morningstar_full_hp"
        spec.handled = True
    elif "the first spell you cast each turn costs 1 less" in low:
        spec.cost_modifier = "first_spell_1"
        spec.handled = True
    elif "your spells cost 1 less (minimum 1)" in low:
        spec.cost_modifier = "all_spells_1_min1"
        spec.handled = True
    elif "your rites and flashes cost 1 less (minimum 1)" in low:
        spec.cost_modifier = "rite_flash_1_min1"
        spec.handled = True
    elif "your spells cost 1 less" in low:
        spec.cost_modifier = "all_spells_1_min0"
        spec.handled = True

    # Auras
    if "other solari entities you control get +1/+0 during your turn" in low:
        spec.aura_ally = (1, 0, "Solari", True, True, False, ())
        spec.handled = True
    elif "other friendly solari entities get +1/+0" in low:
        spec.aura_ally = (1, 0, "Solari", False, True, False, ())
        spec.handled = True
    elif "other friendly terra entities get +1/+1" in low:
        spec.aura_ally = (1, 1, "Terra", False, True, False, ())
        spec.handled = True
    elif "other friendly entities get +1/+1" in low:
        spec.aura_ally = (1, 1, None, False, True, False, ())
        spec.handled = True
    elif "friendly guard entities get +0/+2" in low:
        spec.aura_ally = (0, 2, None, False, False, True, ())
        spec.handled = True
    elif "friendly entities get +0/+1" in low:
        spec.aura_ally = (0, 1, None, False, False, False, ())
        spec.handled = True
    elif "all entities you control gain guard and +1/+1" in low:
        spec.aura_ally = (1, 1, None, False, False, False, ("Guard",))
        spec.handled = True

    if "opposing entities get -1/-0" in low:
        spec.aura_enemy = (-1, 0, ())
        spec.handled = True
    if "opposing entities lose stealth and evasive" in low:
        spec.aura_enemy = (0, 0, ("Stealth", "Evasive"))
        spec.handled = True

    if "your rites and flashes deal 2 additional damage" in low:
        spec.spell_damage_bonus = 2
        spec.handled = True
    if "your nexus takes 1 less damage from all sources" in low:
        spec.nexus_damage_reduce = 1
        spec.handled = True
    if "your nexus cannot take more than 5 damage from a single source" in low:
        spec.nexus_damage_cap = 5
        spec.handled = True
    if "your nexus cannot take more than 4 damage from a single source" in low:
        spec.nexus_damage_cap = 4
        spec.handled = True
    if "you have no maximum hand size" in low:
        spec.no_max_hand_size = True
        spec.handled = True
    if "cancel the first spell your opponent casts each turn" in low:
        spec.cancel_first_enemy_spell = True
        spec.handled = True
    if "your opponent plays with their hand revealed" in low and not spec.handled:
        spec.handled = True

    # ---- Triggered / Watcher abilities ----
    if "when deployed" in low or "when this entity is deployed" in low:
        spec.has_deploy = True
        spec.handled = True
    if "when destroyed" in low or "when this entity is destroyed" in low:
        spec.has_death = True
        spec.handled = True
    if "at your awakening phase" in low:
        spec.has_awakening = True
        spec.handled = True
    if "at your end phase" in low:
        spec.has_end_phase = True
        spec.handled = True
    if "whenever this entity attacks" in low:
        spec.has_attack_trigger = True
        spec.handled = True
    if "whenever this entity is struck" in low or "whenever a friendly guard entity is struck" in low:
        spec.has_struck_trigger = True
        spec.handled = True
    if "whenever this entity strikes or is struck" in low or "when this entity strikes," in low:
        spec.has_strike_or_struck = True
        spec.handled = True
    if "deals damage to a nexus" in low or "when this entity deals damage to a nexus" in low:
        spec.has_nexus_dmg_trigger = True
        spec.handled = True
    if (
        "when this entity deals damage," in low
        or "whenever this entity deals combat damage to an entity" in low
        or "whenever this entity deals damage to an enemy" in low
    ):
        spec.has_any_dmg_trigger = True
        spec.handled = True
    if "whenever this entity takes damage" in low:
        spec.has_take_dmg_trigger = True
        spec.handled = True
    if "whenever this entity survives damage" in low:
        spec.has_survive_dmg_trigger = True
        spec.handled = True
    if "whenever this entity destroys an entity" in low:
        spec.has_destroy_entity_trigger = True
        spec.handled = True

    # Spell watchers
    if "whenever you cast a rite or flash" in low or "whenever you cast a spell" in low:
        spec.has_spell_watch = "any"
        spec.handled = True
    elif "whenever you cast a rite" in low:
        spec.has_spell_watch = "rite"
        spec.handled = True
    elif "whenever you cast a flash" in low:
        spec.has_spell_watch = "flash"
        spec.handled = True
    elif "when you cast your second spell each turn" in low:
        spec.has_spell_watch = "second"
        spec.handled = True
    elif "whenever your opponent casts a spell" in low:
        spec.has_spell_watch = "enemy"
        spec.handled = True

    # Board / resource watchers
    if "whenever another solari entity enters" in low or "whenever a solari entity you control is deployed" in low:
        spec.has_ally_enter_watch = "solari"
        spec.handled = True
    if "whenever an opposing entity is deployed" in low:
        spec.has_enemy_deploy_watch = True
        spec.handled = True
    if "whenever another entity is destroyed" in low or "when another entity is destroyed" in low:
        spec.has_other_death_watch = "any"
        spec.handled = True
    elif "whenever another friendly entity is destroyed" in low or "whenever an entity you control is destroyed" in low:
        spec.has_other_death_watch = "friendly"
        spec.handled = True
    elif "whenever an opposing entity is destroyed" in low:
        spec.has_other_death_watch = "enemy"
        spec.handled = True
    if "whenever a relic enters under your control" in low:
        spec.has_relic_enter_watch = True
        spec.handled = True
    if "whenever a glimmer node is created" in low:
        spec.has_node_watch = True
        spec.handled = True
    if "whenever you draw a card" in low:
        spec.has_draw_watch = True
        spec.handled = True
    if "whenever your nexus loses health during your turn" in low:
        spec.has_self_hp_loss_watch = True
        spec.handled = True
    if "when an opposing card is discarded" in low:
        spec.has_discard_watch = "enemy"
        spec.handled = True
    elif "whenever a player discards a card" in low:
        spec.has_discard_watch = "any"
        spec.handled = True
    if "once per turn, you may destroy a friendly entity to gain 1 energy" in low:
        spec.has_once_per_turn_activate = True
        spec.handled = True

    # ---- Spells (Rite / Flash) ----
    if ct in ("Rite", "Flash"):
        spec.handled = True
        if "cancel target enemy rite unless its controller pays 2" in low:
            spec.counter_kind = "rite_pay2"
        elif "cancel target spell unless its controller pays 2" in low:
            spec.counter_kind = "any_pay2"
        elif "cancel target enemy flash" in low:
            spec.counter_kind = "flash"
        elif "cancel target enemy spell" in low or "cancel an enemy rite or flash" in low:
            spec.counter_kind = "any"

        # Combat flash detection
        if ct == "Flash" and spec.counter_kind is None:
            if any(
                phrase in low
                for phrase in (
                    "attacking entity",
                    "combat damage",
                    "prevent all damage",
                    "prevent the next",
                    "removed from combat",
                    "remove target friendly entity from combat",
                    "deal ",
                    "gets +",
                    "gets -",
                    "destroy target",
                    "gains lethal",
                    "gains spellshield",
                    "exhaust target",
                    "return target friendly",
                    "return target entity",
                    "lose all keywords",
                    "create a 3/3 beast",
                )
            ):
                spec.is_combat_flash = True

        # Target classification
        if "destroy a friendly entity" in low:
            spec.needs_sacrifice_ally = True
        if "target attacking entity" in low or "an attacking entity" in low:
            spec.target_mode = "attacking_entity"
        elif "target friendly entity" in low:
            spec.target_mode = "friendly_entity"
        elif "target enemy entity" in low or "two target enemy entities" in low or "an enemy entity" in low:
            spec.target_mode = "enemy_entity"
        elif "target exhausted entity" in low:
            spec.target_mode = "exhausted_entity"
        elif "target entity or nexus" in low or "any target" in low or "two different targets" in low:
            spec.target_mode = "any_target"
        elif "target enemy relic" in low:
            spec.target_mode = "enemy_relic"
        elif "target relic or entity" in low:
            spec.target_mode = "relic_or_entity"
        elif "target entity" in low:
            # Determine friendly vs enemy by effect verb
            if any(
                v in low
                for v in (
                    "gets +",
                    "gains lethal",
                    "gains guard",
                    "gains over",
                    "prevent the next",
                    "heal",
                )
            ) and "gets -" not in low and "damage" not in low:
                spec.target_mode = "friendly_entity"
            else:
                spec.target_mode = "enemy_entity"

    return spec


def load_and_validate_cards(cards_path: Path) -> Tuple[List[Dict[str, Any]], Dict[str, CardSpec]]:
    with open(cards_path, "r", encoding="utf-8") as f:
        raw_cards = json.load(f)

    if len(raw_cards) != 322:
        raise ValueError(f"Expected 322 cards in {cards_path}, found {len(raw_cards)}")

    specs_by_name: Dict[str, CardSpec] = {}
    seen_ids: Set[str] = set()
    for raw in raw_cards:
        # Normalize apostrophes in-place for downstream consumers
        raw["name"] = normalize_text(raw.get("name"))
        raw["description"] = normalize_text(raw.get("description"))
        if raw.get("lore"):
            raw["lore"] = normalize_text(raw.get("lore"))
        cid = str(raw["id"])
        if cid in seen_ids:
            raise ValueError(f"Duplicate card id: {cid}")
        seen_ids.add(cid)
        if raw["faction"] not in FACTIONS:
            raise ValueError(f"Invalid faction {raw['faction']} on {raw['name']}")
        if raw["card_type"] not in CARD_TYPES:
            raise ValueError(f"Invalid card_type {raw['card_type']} on {raw['name']}")
        if raw["card_type"] == "Entity":
            if raw.get("power") is None or raw.get("health") is None:
                raise ValueError(f"Entity {raw['name']} missing power/health")
        spec = compile_card_spec(raw)
        if not spec.handled:
            raise ValueError(f"Unhandled card mechanics on {spec.name}: {spec.description}")
        specs_by_name[spec.name] = spec

    if len(specs_by_name) != 322:
        raise ValueError(f"Expected 322 unique card names, got {len(specs_by_name)}")
    return raw_cards, specs_by_name


def validate_deck_entries(
    deck_name: str, entries: Sequence[Tuple[str, int]], specs: Dict[str, CardSpec]
) -> List[CardSpec]:
    total = 0
    expanded: List[CardSpec] = []
    counts: Dict[str, int] = {}
    for card_name, cnt in entries:
        norm = normalize_text(card_name)
        if norm not in specs:
            raise ValueError(f"Deck '{deck_name}' references unknown card '{card_name}'")
        if cnt < 1 or cnt > COPY_MAX:
            raise ValueError(f"Deck '{deck_name}' has invalid copy count {cnt} for '{card_name}'")
        counts[norm] = counts.get(norm, 0) + cnt
        if counts[norm] > COPY_MAX:
            raise ValueError(f"Deck '{deck_name}' exceeds {COPY_MAX} copies of '{card_name}'")
        total += cnt
        spec = specs[norm]
        for _ in range(cnt):
            expanded.append(spec)
    if total != DECK_SIZE:
        raise ValueError(f"Deck '{deck_name}' has {total} cards (expected {DECK_SIZE})")
    return expanded


def build_pool_sweep_decks(
    specs: Dict[str, CardSpec],
    covered_names: Set[str],
    rng: random.Random,
) -> List[Dict[str, Any]]:
    """
    Build deterministic 40-card curve-balanced decks ensuring ALL 322 cards
    appear in constructed play and accumulate drawn/played/win-rate stats.
    """
    uncovered = [s for name, s in sorted(specs.items()) if name not in covered_names]
    by_faction: Dict[str, List[CardSpec]] = {f: [] for f in FACTIONS}
    for s in uncovered:
        by_faction[s.faction].append(s)

    all_by_faction: Dict[str, List[CardSpec]] = {f: [] for f in FACTIONS}
    for s in specs.values():
        all_by_faction[s.faction].append(s)

    pool_decks: List[Dict[str, Any]] = []
    deck_idx = 1

    for fac in FACTIONS:
        fac_uncovered = list(by_faction[fac])
        rng.shuffle(fac_uncovered)
        # Partition uncovered cards of this faction into chunks of ~14 cards (2x each = 28 cards)
        # and fill the remaining 12 slots with low-cost curve Entities/removal from the same faction.
        chunk_size = 14
        for start in range(0, len(fac_uncovered), chunk_size):
            chunk = fac_uncovered[start : start + chunk_size]
            counts: Dict[str, int] = {}
            total = 0
            for s in chunk:
                add = 2 if total + 2 <= DECK_SIZE else 1
                counts[s.name] = add
                total += add

            # Fill to 40 with balanced curve cards from the same faction
            filler_candidates = sorted(
                all_by_faction[fac],
                key=lambda x: (
                    0 if x.card_type == "Entity" else 1,
                    abs(x.cost - 2),
                    x.collector_number,
                ),
            )
            # First ensure enough early plays (cost <= 3) and entities (>= 22)
            entity_count = sum(counts[n] for n in counts if specs[n].card_type == "Entity")
            for cand in filler_candidates:
                if total >= DECK_SIZE:
                    break
                if entity_count < 22 and cand.card_type != "Entity":
                    continue
                cur = counts.get(cand.name, 0)
                if cur >= COPY_MAX:
                    continue
                take = min(COPY_MAX - cur, DECK_SIZE - total, 2)
                if take > 0:
                    counts[cand.name] = cur + take
                    total += take
                    if cand.card_type == "Entity":
                        entity_count += take
            # Second pass if still < 40
            for cand in filler_candidates:
                if total >= DECK_SIZE:
                    break
                cur = counts.get(cand.name, 0)
                if cur >= COPY_MAX:
                    continue
                take = min(COPY_MAX - cur, DECK_SIZE - total)
                counts[cand.name] = cur + take
                total += take

            entries = sorted(counts.items())
            expanded = validate_deck_entries(f"Pool Sweep {fac} #{deck_idx}", entries, specs)
            pool_decks.append(
                {
                    "name": f"Pool Sweep {fac} #{deck_idx}",
                    "deck_key": f"pool_sweep_{fac.lower()}_{deck_idx}",
                    "faction": fac,
                    "category": "pool_sweep",
                    "cards": entries,
                    "expanded": expanded,
                }
            )
            deck_idx += 1

    return pool_decks


# ---------------------------------------------------------------------------
# Fast Headless Match Engine
# ---------------------------------------------------------------------------

class Entity:
    __slots__ = (
        "uid",
        "spec",
        "name",
        "faction",
        "cost",
        "base_power",
        "base_health",
        "perm_power",
        "perm_health",
        "temp_power",
        "temp_health",
        "aura_power",
        "aura_health",
        "cur_health",
        "keywords",
        "temp_keywords_added",
        "temp_keywords_lost",
        "next_turn_keywords_added",
        "next_turn_keywords_lost",
        "aura_keywords",
        "exhausted",
        "stunned",
        "abilities_lost",
        "spell_untargetable_relic",
        "heal_end_phase",
        "sac_on_nexus_dmg",
        "cannot_attack",
        "cannot_strike",
        "cannot_block",
        "is_token",
        "damaged_end_ping",
        "double_dmg_taken_turn",
        "prevent_dmg_turn",
        "prevent_next_2_dmg",
        "attached_names",
    )

    def __init__(
        self,
        uid: int,
        spec: Optional[CardSpec],
        name: str,
        faction: str,
        cost: int,
        power: int,
        health: int,
        keywords: Iterable[str] = (),
        is_token: bool = False,
    ):
        self.uid = uid
        self.spec = spec
        self.name = name
        self.faction = faction
        self.cost = cost
        self.base_power = power
        self.base_health = health
        self.perm_power = power
        self.perm_health = health
        self.temp_power = 0
        self.temp_health = 0
        self.aura_power = 0
        self.aura_health = 0
        self.cur_health = health
        self.keywords: Set[str] = set(keywords)
        self.temp_keywords_added: Set[str] = set()
        self.temp_keywords_lost: Set[str] = set()
        self.next_turn_keywords_added: Set[str] = set()
        self.next_turn_keywords_lost: Set[str] = set()
        self.aura_keywords: Set[str] = set()
        self.exhausted = bool(spec.enters_exhausted) if spec else False
        self.stunned = False
        self.abilities_lost = False
        self.spell_untargetable_relic = False
        self.heal_end_phase = False
        self.sac_on_nexus_dmg = False
        self.cannot_attack = bool(spec.cannot_attack) if spec else False
        self.cannot_strike = bool(spec.cannot_strike) if spec else False
        self.cannot_block = bool(spec.cannot_block) if spec else False
        self.is_token = is_token
        self.damaged_end_ping = 0
        self.double_dmg_taken_turn = False
        self.prevent_dmg_turn = False
        self.prevent_next_2_dmg = False
        self.attached_names: List[str] = []

    @property
    def eff_power(self) -> int:
        return max(0, self.perm_power + self.temp_power + self.aura_power)

    @property
    def eff_max_health(self) -> int:
        return max(1, self.perm_health + self.temp_health + self.aura_health)

    @property
    def effective_keywords(self) -> Set[str]:
        kws = set(self.keywords) | self.aura_keywords | self.temp_keywords_added | self.next_turn_keywords_added
        kws -= self.temp_keywords_lost
        kws -= self.next_turn_keywords_lost
        return kws

    def has_kw(self, kw: str) -> bool:
        if kw in self.temp_keywords_lost or kw in self.next_turn_keywords_lost:
            return False
        return (
            kw in self.keywords
            or kw in self.aura_keywords
            or kw in self.temp_keywords_added
            or kw in self.next_turn_keywords_added
        )

    def add_perm_buff(self, dp: int, dh: int) -> None:
        self.perm_power = max(0, self.perm_power + dp)
        self.perm_health = max(1, self.perm_health + dh)
        if dh > 0:
            self.cur_health += dh
        else:
            self.cur_health = min(self.cur_health, self.eff_max_health)

    def add_temp_buff(self, dp: int, dh: int) -> None:
        self.temp_power += dp
        self.temp_health += dh
        if dh > 0:
            self.cur_health += dh


@dataclass
class Relic:
    uid: int
    spec: CardSpec
    name: str
    exhausted: bool = False
    stunned: bool = False


@dataclass
class HandCard:
    uid: int
    spec: CardSpec
    echo_bump: int = 0


class PlayerState:
    __slots__ = (
        "slot",
        "hp",
        "energy",
        "max_energy",
        "library",
        "hand",
        "battlefield",
        "relics",
        "void",
        "resonance_count",
        "has_resonated",
        "spells_cast_turn",
        "attacked_this_turn",
        "created_node_this_turn",
        "cannot_attack_this_turn",
        "extra_turns",
        "copy_next_spell",
        "prevent_nexus_dmg_turn",
        "prevent_nexus_3_turns",
        "mirror_shield_used_turn",
        "altar_used_turn",
        "crypt_lantern_used_turn",
        "mana_crystal_used_turn",
        "drawn_names",
        "played_names",
        "temp_exiled",
    )

    def __init__(self, slot: int, deck: List[CardSpec], rng: random.Random):
        self.slot = slot
        shuffled = list(deck)
        rng.shuffle(shuffled)
        self.hp = NEXUS_HP
        self.energy = 0
        self.max_energy = 0
        self.library: List[CardSpec] = shuffled[HAND_START:]
        self.hand: List[HandCard] = [HandCard(i + 1 + slot * 100, c) for i, c in enumerate(shuffled[:HAND_START])]
        self.battlefield: List[Entity] = []
        self.relics: List[Relic] = []
        self.void: List[CardSpec] = []
        self.resonance_count = 0
        self.has_resonated = False
        self.spells_cast_turn = 0
        self.attacked_this_turn = False
        self.created_node_this_turn = False
        self.cannot_attack_this_turn = False
        self.extra_turns = 0
        self.copy_next_spell = False
        self.prevent_nexus_dmg_turn = False
        self.prevent_nexus_3_turns = 0
        self.mirror_shield_used_turn = False
        self.altar_used_turn = False
        self.crypt_lantern_used_turn = False
        self.mana_crystal_used_turn = False
        self.drawn_names: Set[str] = {hc.spec.name for hc in self.hand}
        self.played_names: Set[str] = set()
        self.temp_exiled: List[Tuple[Entity, int]] = []  # (entity, owner_slot)


class MatchEngine:
    """Genuine headless GlimmerFall TCG match engine + symmetric tactical AI."""

    def __init__(
        self,
        deck1: List[CardSpec],
        deck2: List[CardSpec],
        first_slot: int,
        rng: random.Random,
        specs_by_name: Dict[str, CardSpec],
    ):
        self.rng = rng
        self.specs = specs_by_name
        self.uid_seq = 1000
        self.players: Tuple[PlayerState, PlayerState] = (
            PlayerState(0, deck1, rng),
            PlayerState(1, deck2, rng),
        )
        self.active_slot = first_slot
        self.first_slot = first_slot
        self.turn = 1
        self.winner: Optional[int] = None  # 0, 1, or -1 (draw)
        self.entity_destroyed_this_turn = False
        self.prevent_all_combat_dmg_turn = False

    def _next_uid(self) -> int:
        self.uid_seq += 1
        return self.uid_seq

    def _opp(self, slot: int) -> int:
        return 1 - slot

    def _check_winner(self) -> bool:
        if self.winner is not None:
            return True
        hp0 = self.players[0].hp
        hp1 = self.players[1].hp
        if hp0 <= 0 and hp1 <= 0:
            self.winner = -1
            return True
        if hp1 <= 0:
            self.winner = 0
            return True
        if hp0 <= 0:
            self.winner = 1
            return True
        return False

    def _has_guard(self, pl: PlayerState) -> bool:
        for e in pl.battlefield:
            if e.cur_health > 0 and e.has_kw("Guard") and not e.has_kw("Stealth") and not e.cannot_block:
                return True
        return False

    def _guard_targets(self, pl: PlayerState) -> List[Entity]:
        return [
            e
            for e in pl.battlefield
            if e.cur_health > 0 and e.has_kw("Guard") and not e.has_kw("Stealth") and not e.cannot_block
        ]

    def _recompute_auras(self) -> None:
        # Reset aura deltas
        for slot in (0, 1):
            for e in self.players[slot].battlefield:
                e.aura_power = 0
                e.aura_health = 0
                e.aura_keywords.clear()

        for slot in (0, 1):
            pl = self.players[slot]
            opp_pl = self.players[self._opp(slot)]
            # Entity auras
            for src in pl.battlefield:
                if src.abilities_lost or src.cur_health <= 0:
                    continue
                sp = src.spec
                if sp is None:
                    continue
                if sp.dynamic_power == "terra_others":
                    cnt = sum(1 for x in pl.battlefield if x is not src and x.faction == "Terra" and x.cur_health > 0)
                    src.aura_power += cnt
                elif sp.dynamic_power == "abyssal_hound" and self.entity_destroyed_this_turn:
                    src.aura_power += 2

                if sp.aura_ally:
                    dp, dh, fac, turn_only, other_only, guard_only, grant_kws = sp.aura_ally
                    if turn_only and self.active_slot != slot:
                        continue
                    for tgt in pl.battlefield:
                        if tgt.cur_health <= 0:
                            continue
                        if other_only and tgt is src:
                            continue
                        if fac and tgt.faction != fac:
                            continue
                        if guard_only and not tgt.has_kw("Guard"):
                            continue
                        tgt.aura_power += dp
                        tgt.aura_health += dh
                        for k in grant_kws:
                            tgt.aura_keywords.add(k)

                if sp.aura_enemy:
                    dp, dh, strip_kws = sp.aura_enemy
                    for et in opp_pl.battlefield:
                        if et.cur_health <= 0:
                            continue
                        et.aura_power += dp
                        et.aura_health += dh
                        for k in strip_kws:
                            et.temp_keywords_lost.add(k)

            # Relic auras
            for r in pl.relics:
                sp = r.spec
                if sp.aura_ally:
                    dp, dh, fac, turn_only, other_only, guard_only, grant_kws = sp.aura_ally
                    for tgt in pl.battlefield:
                        if tgt.cur_health <= 0:
                            continue
                        if fac and tgt.faction != fac:
                            continue
                        if guard_only and not tgt.has_kw("Guard"):
                            continue
                        tgt.aura_power += dp
                        tgt.aura_health += dh
                        for k in grant_kws:
                            tgt.aura_keywords.add(k)
                if sp.aura_enemy:
                    dp, dh, strip_kws = sp.aura_enemy
                    for et in opp_pl.battlefield:
                        if et.cur_health <= 0:
                            continue
                        for k in strip_kws:
                            et.keywords.discard(k)
                            et.temp_keywords_added.discard(k)
                            et.next_turn_keywords_added.discard(k)

        for slot in (0, 1):
            for e in self.players[slot].battlefield:
                if e.cur_health > e.eff_max_health:
                    e.cur_health = e.eff_max_health

    def _effective_cost(self, slot: int, hc: HandCard) -> int:
        pl = self.players[slot]
        sp = hc.spec
        cost = sp.cost + hc.echo_bump

        if sp.cost_modifier == "gaia_nodes":
            cost = max(0, cost - pl.resonance_count)
        elif sp.cost_modifier == "aether_golem_spells":
            cost = max(0, cost - pl.spells_cast_turn)
        elif sp.cost_modifier == "morningstar_full_hp" and pl.hp >= NEXUS_HP:
            cost = max(0, cost - 1)

        if sp.card_type in ("Rite", "Flash"):
            for e in pl.battlefield:
                if e.abilities_lost or not e.spec:
                    continue
                cm = e.spec.cost_modifier
                if cm == "first_spell_1" and pl.spells_cast_turn == 0:
                    cost = max(0, cost - 1)
                elif cm == "all_spells_1_min1":
                    cost = max(1, cost - 1)
                elif cm == "all_spells_1_min0":
                    cost = max(0, cost - 1)
            for r in pl.relics:
                if r.spec.cost_modifier == "rite_flash_1_min1":
                    cost = max(1, cost - 1)
        return max(0, cost)

    def _draw_cards(self, slot: int, n: int) -> None:
        pl = self.players[slot]
        for _ in range(n):
            if self._check_winner():
                return
            if pl.library:
                sp = pl.library.pop(0)
                pl.hand.append(HandCard(self._next_uid(), sp))
                pl.drawn_names.add(sp.name)
                # Draw watchers ("Whenever you draw a card")
                for e in pl.battlefield:
                    if not e.abilities_lost and e.spec and e.spec.has_draw_watch and e.cur_health > 0:
                        e.add_perm_buff(1, 1)
            else:
                self._damage_nexus(slot, 1, source_slot=slot, is_self_loss=True)

    def _discard_card(self, target_slot: int, hc: HandCard) -> None:
        pl = self.players[target_slot]
        if hc not in pl.hand:
            return
        pl.hand.remove(hc)
        pl.void.append(hc.spec)
        # Void Prism: "Whenever a player discards a card, deal 1 damage to their Nexus."
        for s in (0, 1):
            for r in self.players[s].relics:
                if r.spec.has_discard_watch == "any":
                    self._damage_nexus(target_slot, 1, source_slot=s)
        # Crypt Lantern: "Once each turn, when an opposing card is discarded, create a 1/1 Voidling token."
        other = self._opp(target_slot)
        other_pl = self.players[other]
        if not other_pl.crypt_lantern_used_turn:
            for r in other_pl.relics:
                if r.spec.has_discard_watch == "enemy":
                    other_pl.crypt_lantern_used_turn = True
                    self._spawn_token(other, "Voidling", "Umbri", 1, 1, ())
                    break

    def _heal_nexus(self, slot: int, amt: int) -> None:
        if amt <= 0:
            return
        pl = self.players[slot]
        pl.hp = min(NEXUS_HP, pl.hp + amt)

    def _damage_nexus(self, target_slot: int, amt: int, source_slot: Optional[int] = None, is_self_loss: bool = False) -> int:
        if amt <= 0:
            return 0
        pl = self.players[target_slot]
        if is_self_loss:
            pl.hp -= amt
            if self.active_slot == target_slot:
                for r in pl.relics:
                    if r.spec.has_self_hp_loss_watch:
                        self._draw_cards(target_slot, 1)
            return amt

        if pl.prevent_nexus_dmg_turn:
            pl.prevent_nexus_dmg_turn = False
            # Soul Mirror reflects
            if source_slot is not None and source_slot != target_slot:
                self._damage_nexus(source_slot, amt, source_slot=target_slot)
            return 0

        if pl.prevent_nexus_3_turns > 0:
            absorbed = min(3, amt)
            amt -= absorbed
            pl.prevent_nexus_3_turns = 0
            if amt <= 0:
                return 0

        for r in pl.relics:
            if r.spec.nexus_damage_reduce:
                amt = max(0, amt - r.spec.nexus_damage_reduce)
            if r.spec.nexus_damage_cap is not None:
                amt = min(amt, r.spec.nexus_damage_cap)

        if amt > 0:
            pl.hp -= amt
        return amt

    def _damage_entity(
        self,
        owner_slot: int,
        ent: Entity,
        amt: int,
        is_spell: bool = False,
        is_combat: bool = False,
        piercing: bool = False,
        attacker_slot: Optional[int] = None,
        attacker: Optional[Entity] = None,
    ) -> int:
        if amt <= 0 or ent.cur_health <= 0:
            return 0
        if ent.prevent_dmg_turn:
            return 0
        if ent.prevent_next_2_dmg:
            ent.prevent_next_2_dmg = False
            amt = max(0, amt - 2)
            if amt == 0:
                return 0

        if ent.has_kw("Shield") and not piercing:
            ent.keywords.discard("Shield")
            ent.temp_keywords_added.discard("Shield")
            return 0

        if not piercing and not ent.abilities_lost and ent.spec:
            if ent.spec.damage_reduce:
                amt = max(0, amt - ent.spec.damage_reduce)
            if is_spell and ent.spec.spell_damage_reduce:
                amt = max(0, amt - ent.spec.spell_damage_reduce)

        if ent.double_dmg_taken_turn:
            amt *= 2

        if attacker and not attacker.abilities_lost and attacker.spec:
            if attacker.spec.double_vs_umbri and ent.faction == "Umbri":
                amt *= 2
            if attacker.spec.double_vs_damaged and ent.cur_health < ent.eff_max_health:
                amt *= 2

        if amt <= 0:
            return 0

        ent.cur_health -= amt
        if ent.cur_health > 0:
            if not ent.abilities_lost and ent.spec:
                if ent.spec.has_survive_dmg_trigger:  # Primeval Hydra
                    ent.add_perm_buff(2, 2)
                if ent.spec.has_take_dmg_trigger:
                    self._on_entity_take_damage(owner_slot, ent)
        else:
            if not ent.abilities_lost and ent.spec and ent.spec.has_take_dmg_trigger:
                self._on_entity_take_damage(owner_slot, ent)
        return amt

    def _on_entity_take_damage(self, owner_slot: int, ent: Entity) -> None:
        n = ent.name
        if n == "Sunfire Zealot":
            ent.add_perm_buff(2, 0)
        elif n == "Dreadsteed Knight":
            self._spawn_token(owner_slot, "Dusk Imp", "Umbri", 1, 1, ())
        elif n == "Tectonic Colossus":
            opp_s = self._opp(owner_slot)
            for e in list(self.players[opp_s].battlefield):
                self._damage_entity(opp_s, e, 2)

    def _spawn_token(
        self,
        slot: int,
        name: str,
        faction: str,
        power: int,
        health: int,
        keywords: Tuple[str, ...],
        cannot_strike: bool = False,
    ) -> Entity:
        tok = Entity(
            uid=self._next_uid(),
            spec=None,
            name=name,
            faction=faction,
            cost=0,
            power=power,
            health=health,
            keywords=keywords,
            is_token=True,
        )
        tok.cannot_strike = cannot_strike
        self._enter_battlefield(slot, tok)
        return tok

    def _enter_battlefield(self, slot: int, ent: Entity) -> None:
        pl = self.players[slot]
        opp_pl = self.players[self._opp(slot)]
        pl.battlefield.append(ent)

        # Gravity Warden check
        if any(
            not e.abilities_lost and e.spec and e.spec.opposing_lose_charge and e.cur_health > 0
            for e in opp_pl.battlefield
        ):
            if "Charge" in ent.keywords:
                ent.keywords.discard("Charge")
                ent.exhausted = True

        # Ally enter triggers (Luminous Guide / Crest of the Sun)
        if ent.faction == "Solari":
            for ally in pl.battlefield:
                if ally is not ent and not ally.abilities_lost and ally.cur_health > 0 and ally.spec:
                    if ally.spec.has_ally_enter_watch == "solari":
                        self._heal_nexus(slot, 1)
            for r in pl.relics:
                if r.spec.has_ally_enter_watch == "solari":
                    self._heal_nexus(slot, 1)

        # Singularity Sprite ("Whenever an opposing Entity is deployed, deal 1 damage to it.")
        if not ent.is_token:
            for e in list(opp_pl.battlefield):
                if not e.abilities_lost and e.cur_health > 0 and e.spec and e.spec.has_enemy_deploy_watch:
                    self._damage_entity(slot, ent, 1)

    def _grant_glimmer_node(self, slot: int, card_spec: Optional[CardSpec] = None) -> bool:
        pl = self.players[slot]
        if pl.max_energy >= MAX_ENERGY:
            return False
        pl.resonance_count += 1
        pl.max_energy += 1
        pl.energy += 1
        pl.created_node_this_turn = True
        for e in pl.battlefield:
            if not e.abilities_lost and e.cur_health > 0 and e.spec and e.spec.has_node_watch:
                e.add_perm_buff(1, 0)
        return True

    def _cleanup_dead(self) -> None:
        for _ in range(4):  # Bounded cascade loop for chained death triggers
            any_died = False
            for slot in (0, 1):
                pl = self.players[slot]
                alive: List[Entity] = []
                dead: List[Entity] = []
                for e in pl.battlefield:
                    if e.cur_health <= 0:
                        dead.append(e)
                    else:
                        alive.append(e)
                if not dead:
                    continue
                any_died = True
                self.entity_destroyed_this_turn = True
                pl.battlefield = alive
                for d in dead:
                    # Check Mycelial Network ("Whenever an Entity you control is destroyed, you may play it as a Glimmer Node instead.")
                    has_mycelial = any(r.spec.has_other_death_watch == "friendly" and r.name == "Mycelial Network" for r in pl.relics)
                    if has_mycelial and not d.is_token and pl.max_energy < MAX_ENERGY:
                        self._grant_glimmer_node(slot, d.spec)
                    elif not d.is_token and d.spec:
                        pl.void.append(d.spec)
                    self._fire_death_triggers(slot, d)
            if not any_died:
                break
        self._recompute_auras()

    def _fire_death_triggers(self, slot: int, d: Entity) -> None:
        opp_s = self._opp(slot)
        pl = self.players[slot]
        opp_pl = self.players[opp_s]

        # Own death trigger
        if not d.abilities_lost and d.spec and d.spec.has_death:
            n = d.name
            if n == "Ashen Penitent":
                self._damage_nexus(opp_s, 2, source_slot=slot)
            elif n == "Voidling":
                self._damage_nexus(opp_s, 1, source_slot=slot)
            elif n == "Dusk Imp":
                self._damage_nexus(opp_s, 1, source_slot=slot)
                self._draw_cards(slot, 1)
            elif n == "Voidling Swarm":
                self._spawn_token(slot, "Voidling", "Umbri", 1, 1, ())
            elif n == "Shadow Revenant":
                self._spawn_token(slot, "Shadow Wisp", "Umbri", 2, 2, ())
            elif n == "Moss Sproutling":
                self._spawn_token(slot, "Sapling", "Terra", 1, 1, ())
            elif n == "Static Anomaly" or n == "Luminous Wisp":
                self._draw_cards(slot, 1)
            elif n == "Duskblade Fiend":
                if opp_pl.hand:
                    self._discard_card(opp_s, opp_pl.hand[self.rng.randrange(len(opp_pl.hand))])
            elif n == "Pyre Falcon":
                cands = [("nexus", None)] + [("ent", e) for e in opp_pl.battlefield if not e.has_kw("Stealth") and e.cur_health > 0]
                kind, tgt = cands[self.rng.randrange(len(cands))]
                if kind == "nexus":
                    self._damage_nexus(opp_s, 1, source_slot=slot)
                else:
                    self._damage_entity(opp_s, tgt, 1)
            elif n == "Mossback Forager":
                if pl.library and pl.max_energy < MAX_ENERGY:
                    self._grant_glimmer_node(slot, pl.library.pop(0))

        # Global death watchers
        for s in (0, 1):
            spl = self.players[s]
            for e in list(spl.battlefield):
                if e.cur_health <= 0 or e.abilities_lost or not e.spec:
                    continue
                w = e.spec.has_other_death_watch
                if w == "any":
                    if e.name == "Soul Harvester":
                        e.add_perm_buff(1, 1)
                        spl.energy += 1
                elif w == "friendly" and s == slot:
                    if e.name == "Sylvan Shaman":
                        self._draw_cards(s, 1)
            for r in spl.relics:
                if r.spec.has_other_death_watch == "enemy" and s != slot:
                    self._spawn_token(s, "Shade", "Umbri", 2, 2, ())

            # Ravenous Echo in Void: pay 1 to return to hand
            if spl.energy >= 1 and len(spl.hand) < MAX_HAND_SIZE:
                for idx, vsp in enumerate(spl.void):
                    if vsp.name == "Ravenous Echo" and (vsp is not d.spec or s != slot):
                        spl.energy -= 1
                        spl.void.pop(idx)
                        spl.hand.append(HandCard(self._next_uid(), vsp))
                        break

    # ------------------------------------------------------------------
    # Target Selection Helpers (Strict Friendly vs Enemy Discrimination!)
    # ------------------------------------------------------------------

    def _targetable_enemies(self, slot: int, allow_stealth: bool = False) -> List[Entity]:
        opp_pl = self.players[self._opp(slot)]
        out = []
        for e in opp_pl.battlefield:
            if e.cur_health <= 0:
                continue
            if not allow_stealth and e.has_kw("Stealth"):
                continue
            if e.spell_untargetable_relic:
                continue
            out.append(e)
        return out

    def _pick_best_enemy_target(
        self,
        slot: int,
        predicate=None,
        prefer_kill_dmg: Optional[int] = None,
    ) -> Optional[Entity]:
        cands = self._targetable_enemies(slot)
        if predicate:
            cands = [e for e in cands if predicate(e)]
        if not cands:
            return None

        def score(e: Entity) -> Tuple[int, int, int]:
            kill_bonus = 1 if (prefer_kill_dmg is not None and e.cur_health <= prefer_kill_dmg) else 0
            guard_bonus = 1 if e.has_kw("Guard") else 0
            threat = e.eff_power * 3 + e.cur_health + (4 if e.has_kw("Lifesteal") or e.has_kw("Evasive") or e.has_kw("Lethal") else 0)
            return (kill_bonus, guard_bonus, threat)

        return max(cands, key=score)

    def _pick_best_friendly_target(self, slot: int, prefer_damaged: bool = False, exclude: Optional[Entity] = None) -> Optional[Entity]:
        cands = [e for e in self.players[slot].battlefield if e.cur_health > 0 and e is not exclude]
        if not cands:
            return None
        if prefer_damaged:
            damaged = [e for e in cands if e.cur_health < e.eff_max_health]
            if damaged:
                return max(damaged, key=lambda e: (e.eff_max_health - e.cur_health, e.eff_power))
        return max(cands, key=lambda e: (not e.exhausted, e.eff_power + (2 if e.has_kw("Evasive") or e.has_kw("Overwhelm") else 0), e.cur_health))

    def _pick_sacrifice_ally(self, slot: int) -> Optional[Entity]:
        cands = [e for e in self.players[slot].battlefield if e.cur_health > 0]
        if not cands:
            return None

        def keep_score(e: Entity) -> int:
            # Lower score = better sacrifice fodder
            s = e.eff_power * 4 + e.cur_health * 2 + e.cost * 3
            if e.is_token:
                s -= 5
            if e.spec and e.spec.has_death:
                s -= 6
            return s

        return min(cands, key=keep_score)

    def _consume_spellshield(self, ent: Entity) -> bool:
        if ent.has_kw("Spellshield"):
            ent.keywords.discard("Spellshield")
            ent.temp_keywords_added.discard("Spellshield")
            ent.next_turn_keywords_added.discard("Spellshield")
            return True
        return False

    # ------------------------------------------------------------------
    # Deploy & Spell Effect Resolution
    # ------------------------------------------------------------------

    def _resolve_deploy(self, slot: int, ent: Entity) -> None:
        if ent.abilities_lost or not ent.spec or not ent.spec.has_deploy:
            return
        pl = self.players[slot]
        opp_s = self._opp(slot)
        opp_pl = self.players[opp_s]
        n = ent.name

        if n == "Zenith Inquisitor":
            if any(e is not ent and e.faction == "Solari" and e.cur_health > 0 for e in pl.battlefield):
                tgt = self._pick_best_enemy_target(slot, prefer_kill_dmg=2)
                if tgt and opp_pl.hp > 4:
                    if not self._consume_spellshield(tgt):
                        self._damage_entity(opp_s, tgt, 2)
                else:
                    self._damage_nexus(opp_s, 2, source_slot=slot)
        elif n == "Firstlight Scout" or n == "Terra Forager":
            if pl.library:
                top = pl.library[0]
                if top.cost > pl.max_energy + 2:
                    pl.library.append(pl.library.pop(0))
        elif n == "Sunspear Adept":
            tgt = self._pick_best_enemy_target(slot, prefer_kill_dmg=2)
            if tgt:
                dmg = 2 if tgt.cur_health < tgt.eff_max_health else 1
                if not self._consume_spellshield(tgt):
                    self._damage_entity(opp_s, tgt, dmg)
            else:
                dmg = 2 if opp_pl.hp < NEXUS_HP else 1
                self._damage_nexus(opp_s, dmg, source_slot=slot)
        elif n == "Citadel Seraph":
            for e in pl.battlefield:
                if e is not ent and e.cur_health > 0:
                    e.next_turn_keywords_added.add("Guard")
        elif n == "The Nightfall King":
            ents = [v for v in pl.void if v.card_type == "Entity"]
            if ents:
                best = max(ents, key=lambda c: (c.cost, c.power or 0))
                pl.void.remove(best)
                revived = Entity(self._next_uid(), best, best.name, best.faction, best.cost, best.power or 0, best.health or 1, best.keywords)
                self._enter_battlefield(slot, revived)
                self._resolve_deploy(slot, revived)
        elif n == "Hollow Courtier":
            for s in (slot, opp_s):
                h = self.players[s].hand
                if h:
                    dump = max(h, key=lambda c: c.spec.cost if len(h) > 1 else 0)
                    self._discard_card(s, dump)
        elif n == "Sepulcher Warden":
            ents = [v for v in pl.void if v.card_type == "Entity" and v.cost <= 2]
            if ents:
                best = max(ents, key=lambda c: (c.cost, c.power or 0))
                pl.void.remove(best)
                pl.hand.append(HandCard(self._next_uid(), best))
        elif n == "Rootbound Mystic":
            if pl.library and pl.max_energy < MAX_ENERGY:
                self._grant_glimmer_node(slot, pl.library.pop(0))
        elif n == "Stonekin Elder":
            self._spawn_token(slot, "Sapling Defender", "Terra", 0, 4, ("Guard",), cannot_strike=True)
        elif n == "Avalanche Herd":
            tgt = self._pick_best_enemy_target(slot, predicate=lambda e: not e.exhausted)
            if tgt and not self._consume_spellshield(tgt):
                tgt.exhausted = True
        elif n == "Deepstone Miner":
            if pl.library:
                top = pl.library.pop(0)
                if top.card_type == "Relic":
                    pl.hand.append(HandCard(self._next_uid(), top))
                    pl.drawn_names.add(top.name)
                else:
                    pl.library.append(top)
        elif n == "Mind Sculptor":
            if pl.library:
                k = min(3, len(pl.library))
                cards = [pl.library.pop(0) for _ in range(k)]
                best = max(cards, key=lambda c: (c.cost <= pl.max_energy + 1, c.cost, c.power or 0))
                cards.remove(best)
                pl.hand.append(HandCard(self._next_uid(), best))
                pl.drawn_names.add(best.name)
                pl.library.extend(cards)
        elif n == "Prism Courier":
            if pl.relics:
                r = pl.relics.pop(0)
                pl.hand.append(HandCard(self._next_uid(), r.spec))
                self._draw_cards(slot, 1)
        elif n == "Skyrail Saboteur":
            unex = [r for r in opp_pl.relics if not r.exhausted]
            if unex:
                unex[0].exhausted = True
        elif n == "Dawn Scout":
            pass  # Reveals top card (AI already knows deck/info)
        elif n == "Solari Charger":
            self._damage_nexus(opp_s, 1, source_slot=slot)
        elif n == "Sun Cleric of the Dawn":
            tgt = self._pick_best_friendly_target(slot, prefer_damaged=True)
            if tgt:
                tgt.cur_health = min(tgt.eff_max_health, tgt.cur_health + 3)
        elif n == "Dawnblade Sentinel":
            tgt = self._pick_best_friendly_target(slot)
            if tgt:
                tgt.add_temp_buff(1, 0)
        elif n == "Golden Lion":
            sols = [e for e in pl.battlefield if e is not ent and e.faction == "Solari" and e.cur_health > 0]
            if sols:
                tgt = max(sols, key=lambda e: e.eff_power)
                tgt.add_perm_buff(1, 1)
        elif n == "Solar Eagle":
            tgt = self._pick_best_enemy_target(slot, predicate=lambda e: bool(e.effective_keywords))
            if tgt and not self._consume_spellshield(tgt):
                tgt.next_turn_keywords_lost |= set(ALL_KEYWORDS)
        elif n == "High Inquisitor of Sol":
            tgt = self._pick_best_enemy_target(slot, predicate=lambda e: e.cur_health <= 3)
            if tgt and not self._consume_spellshield(tgt):
                tgt.cur_health = 0
        elif n == "Sunfire Drake":
            for e in list(opp_pl.battlefield):
                if not self._consume_spellshield(e):
                    self._damage_entity(opp_s, e, 2)
        elif n == "Blazing Seraph":
            for e in list(opp_pl.battlefield):
                if not self._consume_spellshield(e):
                    self._damage_entity(opp_s, e, 3)
            self._damage_nexus(opp_s, 3, source_slot=slot)
        elif n == "Bloodhex Cultist":
            self._damage_nexus(slot, 2, source_slot=slot, is_self_loss=True)
            self._draw_cards(slot, 2)
        elif n == "Nightblade Infiltrator":
            tgt = self._pick_best_enemy_target(slot, predicate=lambda e: e.eff_power <= 2)
            if tgt and not self._consume_spellshield(tgt):
                tgt.cur_health = 0
        elif n == "Duskveil Shade-Weaver":
            for e in pl.battlefield:
                if e is not ent and e.faction == "Umbri" and e.cur_health > 0:
                    e.next_turn_keywords_added.add("Stealth")
        elif n == "Crypt Lord Malakor":
            for e in list(opp_pl.battlefield):
                if not self._consume_spellshield(e):
                    self._damage_entity(opp_s, e, 2)
            self._heal_nexus(slot, 4)
        elif n == "Umbri Overlord":
            tgt = self._pick_best_enemy_target(slot)
            if tgt and not self._consume_spellshield(tgt):
                tgt.cur_health = 0
        elif n == "Void Leviathan":
            if opp_pl.battlefield:
                sac = self._pick_sacrifice_ally(opp_s)
                if sac:
                    sac.cur_health = 0
        elif n == "Ironbark Scout":
            cnt = sum(1 for e in pl.battlefield if e is not ent and e.faction == "Terra" and e.cur_health > 0)
            if cnt:
                ent.add_perm_buff(0, cnt)
        elif n == "Terra Druid":
            pl.energy += 1
        elif n == "Stonehorn Stag":
            tgt = self._pick_best_friendly_target(slot)
            if tgt:
                tgt.add_perm_buff(0, 2)
        elif n == "Terra Ranger":
            tgt = self._pick_best_enemy_target(slot, predicate=lambda e: e.has_kw("Evasive"), prefer_kill_dmg=2)
            if tgt and not self._consume_spellshield(tgt):
                self._damage_entity(opp_s, tgt, 2)
        elif n == "Rootdeep Weaver":
            for e in opp_pl.battlefield:
                if not self._consume_spellshield(e):
                    e.exhausted = True
                    e.stunned = True
        elif n == "Terra Warden":
            self._heal_nexus(slot, 2)
        elif n == "Ancient Moss-Drake":
            for e in pl.battlefield:
                if e is not ent and e.faction == "Terra" and e.cur_health > 0:
                    e.add_perm_buff(1, 2)
        elif n == "Terra Ancient":
            cnt = sum(1 for e in pl.battlefield if e.cur_health > 0)
            self._draw_cards(slot, cnt)
        elif n == "Aether Familiar":
            if any(e is not ent and e.faction == "Aether" and e.cur_health > 0 for e in pl.battlefield):
                self._draw_cards(slot, 1)
        elif n == "Rift Wisp":
            pl.energy += 1
        elif n == "Aether Scholar" or n == "Aether Drake":
            self._draw_cards(slot, 1)
        elif n == "Starlight Scholar":
            if len(pl.library) >= 2:
                k = min(3, len(pl.library))
                top = [pl.library.pop(0) for _ in range(k)]
                top.sort(key=lambda c: abs(c.cost - (pl.max_energy + 1)))
                pl.library = top + pl.library
        elif n == "Astral Conjuror":
            self._spawn_token(slot, "Spark", "Aether", 1, 1, ("Evasive",))
            self._spawn_token(slot, "Spark", "Aether", 1, 1, ("Evasive",))
        elif n == "Astral Drake":
            cands = sorted(
                self._targetable_enemies(slot),
                key=lambda e: (e.cur_health <= 2, e.eff_power),
                reverse=True,
            )[:2]
            for tgt in cands:
                if not self._consume_spellshield(tgt):
                    self._damage_entity(opp_s, tgt, 2)
        elif n == "Chronomancer Sage":
            tgt = self._pick_best_enemy_target(slot)
            if tgt and not self._consume_spellshield(tgt):
                tgt.perm_power = tgt.base_power
                tgt.perm_health = tgt.base_health
                tgt.cur_health = min(tgt.cur_health, tgt.base_health)
                tgt.temp_power = 0
                tgt.temp_health = 0
                tgt.keywords.clear()
                tgt.temp_keywords_added.clear()
        elif n == "Rift Titan":
            tgt = self._pick_best_enemy_target(slot, prefer_kill_dmg=3)
            if tgt and not self._consume_spellshield(tgt):
                self._damage_entity(opp_s, tgt, 3)
        elif n == "Astral Leviathan of the Deep Rift":
            for e in opp_pl.battlefield:
                if not self._consume_spellshield(e):
                    e.exhausted = True
                    e.stunned = True

    def _spell_dmg_bonus(self, slot: int) -> int:
        return sum(
            e.spec.spell_damage_bonus
            for e in self.players[slot].battlefield
            if not e.abilities_lost and e.cur_health > 0 and e.spec
        )

    def _apply_spell_effects(
        self,
        slot: int,
        sp: CardSpec,
        target_ent: Optional[Entity] = None,
        target_slot_ent: Optional[int] = None,
        target_nexus: Optional[int] = None,
        sacrifice_ent: Optional[Entity] = None,
    ) -> None:
        pl = self.players[slot]
        opp_s = self._opp(slot)
        opp_pl = self.players[opp_s]
        bonus = self._spell_dmg_bonus(slot)
        n = sp.name

        if n == "Blinding Radiance":
            if target_ent:
                if not self._consume_spellshield(target_ent):
                    target_ent.add_temp_buff(-2, 0)
            self._draw_cards(slot, 1)
        elif n == "Decree of the Sun":
            for s in (0, 1):
                for e in list(self.players[s].battlefield):
                    if e.eff_power >= 4:
                        if s == slot or not self._consume_spellshield(e):
                            e.cur_health = 0
        elif n == "Flare Strike" or n == "Radiant Strike":
            dmg = 2 + bonus
            if target_ent is not None and target_slot_ent is not None:
                if not self._consume_spellshield(target_ent):
                    self._damage_entity(target_slot_ent, target_ent, dmg, is_spell=True)
            else:
                self._damage_nexus(opp_s, dmg, source_slot=slot)
        elif n == "Solar Flare":
            for e in list(opp_pl.battlefield):
                if not self._consume_spellshield(e):
                    self._damage_entity(opp_s, e, 4 + bonus, is_spell=True)
        elif n == "Cinder Oath":
            if target_ent:
                target_ent.add_temp_buff(2, 0)
                target_ent.temp_keywords_added.add("Overwhelm")
        elif n == "Purge the Gloom":
            if target_ent is not None and target_slot_ent is not None:
                if target_slot_ent == slot or not self._consume_spellshield(target_ent):
                    if target_ent in self.players[target_slot_ent].battlefield:
                        self.players[target_slot_ent].battlefield.remove(target_ent)
                        if not target_ent.is_token and target_ent.spec:
                            self.players[target_slot_ent].void.append(target_ent.spec)
            elif opp_pl.relics:
                r = opp_pl.relics.pop(0)
                opp_pl.void.append(r.spec)
            self._draw_cards(slot, 1)
        elif n == "Daybreak Accord":
            self._spawn_token(slot, "Solari Knight", "Solari", 3, 3, ("Guard",))
            self._spawn_token(slot, "Solari Knight", "Solari", 3, 3, ("Guard",))
        elif n == "Verdict of Embers":
            if target_ent and not self._consume_spellshield(target_ent):
                self._damage_entity(opp_s, target_ent, 3 + bonus, is_spell=True)
                if target_ent.cur_health <= 0:
                    self._heal_nexus(slot, 2)
        elif n == "Brilliant Reversal":
            pl.prevent_nexus_3_turns = 2
        elif n == "Aegis Intervention":
            if target_ent:
                target_ent.temp_keywords_added.add("Spellshield")
        elif n == "Blessing of Dawn":
            if target_ent:
                target_ent.add_perm_buff(1, 2)
                target_ent.cur_health = min(target_ent.eff_max_health, target_ent.cur_health + 2)
        elif n == "Blinding Glare":
            if target_ent and not self._consume_spellshield(target_ent):
                target_ent.add_temp_buff(-target_ent.eff_power, 0)
        elif n == "Flash of Brilliance":
            if target_ent:
                target_ent.add_temp_buff(2, 0)
        elif n == "Sunstone Ritual":
            pl.energy += 2
            pl.cannot_attack_this_turn = True
        elif n == "Blinding Light":
            if target_ent and not self._consume_spellshield(target_ent):
                target_ent.add_temp_buff(-3, 0)
        elif n == "Consecrated Ground":
            for e in pl.battlefield:
                e.add_temp_buff(1, 0)
            for e in list(opp_pl.battlefield):
                if not self._consume_spellshield(e):
                    self._damage_entity(opp_s, e, 1 + bonus, is_spell=True)
        elif n == "Dawn's Reprieve":
            if target_ent:
                target_ent.prevent_dmg_turn = True
                target_ent.cur_health = 3
                target_ent.perm_health = max(target_ent.perm_health, 3)
        elif n == "Radiant Blessing":
            self._heal_nexus(slot, 4)
            self._draw_cards(slot, 1)
        elif n == "Righteous Fury":
            if target_ent:
                target_ent.add_temp_buff(2, 0)
                target_ent.temp_keywords_added.add("Overwhelm")
        elif n == "Sunbeam":
            if target_ent and not self._consume_spellshield(target_ent):
                self._damage_entity(opp_s, target_ent, 2 + bonus, is_spell=True)
        elif n == "Dawn's Arrival":
            self.prevent_all_combat_dmg_turn = True
        elif n == "Judgement of the Sun":
            if target_ent and not self._consume_spellshield(target_ent):
                self._damage_entity(opp_s, target_ent, 4 + bonus, is_spell=True)
                if target_ent.cur_health <= 0:
                    pl.energy += 2
        elif n == "Radiant Bulwark":
            pl.prevent_nexus_dmg_turn = True
            for e in pl.battlefield:
                e.prevent_dmg_turn = True
        elif n == "Radiant Cleansing":
            for e in pl.battlefield:
                e.stunned = False
                e.temp_keywords_lost.clear()
                e.next_turn_keywords_lost.clear()
                e.damaged_end_ping = 0
                e.double_dmg_taken_turn = False
                if e.temp_power < 0:
                    e.temp_power = 0
                if e.temp_health < 0:
                    e.temp_health = 0
                if e.perm_power < e.base_power:
                    e.perm_power = e.base_power
                if e.perm_health < e.base_health:
                    e.perm_health = e.base_health
            self._draw_cards(slot, 1)
        elif n == "Sunburst Riposte":
            if target_ent and target_ent.cur_health <= 4 and not self._consume_spellshield(target_ent):
                target_ent.cur_health = 0
        elif n == "Sunspire Armory":
            for e in pl.battlefield:
                e.add_perm_buff(1, 1)
                e.keywords.add("Guard")
        elif n == "Daybreak":
            for s in (0, 1):
                for e in list(self.players[s].battlefield):
                    if e.eff_power <= 3:
                        if s == slot or not self._consume_spellshield(e):
                            e.cur_health = 0
        elif n == "Hymn of the Zenith":
            self._heal_nexus(slot, 6)
            pl.energy += 2
        elif n == "Wrath of the Daystar":
            for e in list(opp_pl.battlefield):
                if not self._consume_spellshield(e):
                    self._damage_entity(opp_s, e, 3 + bonus, is_spell=True)
        elif n == "Solar Coronation":
            if target_ent:
                target_ent.add_perm_buff(4, 4)
                target_ent.keywords.add("Spellshield")
                target_ent.keywords.add("Charge")
        elif n == "Solar Eclipse":
            for e in list(opp_pl.battlefield):
                if not self._consume_spellshield(e):
                    e.abilities_lost = True
                    e.keywords.clear()
                    e.temp_keywords_added.clear()
                    e.next_turn_keywords_added.clear()
                    self._damage_entity(opp_s, e, 2 + bonus, is_spell=True)
        elif n == "Divine Verdict":
            if target_ent and not self._consume_spellshield(target_ent):
                heal_amt = target_ent.eff_power
                target_ent.cur_health = 0
                self._heal_nexus(slot, heal_amt)
        elif n == "Siphon Soul":
            if target_ent and not self._consume_spellshield(target_ent):
                self._damage_entity(opp_s, target_ent, 2 + bonus, is_spell=True)
            self._heal_nexus(slot, 2)
        elif n in ("Whispers of the Void", "Fading Memory"):
            spells = [c for c in opp_pl.hand if c.spec.card_type in ("Rite", "Flash")]
            if spells:
                dump = max(spells, key=lambda c: c.spec.cost)
                self._discard_card(opp_s, dump)
        elif n == "Grasping Shadows":
            if target_ent and target_ent.exhausted and not self._consume_spellshield(target_ent):
                target_ent.cur_health = 0
        elif n == "Eclipse Ritual":
            for s in (0, 1):
                for _ in range(2):
                    sac = self._pick_sacrifice_ally(s)
                    if sac:
                        sac.cur_health = 0
                        self._cleanup_dead()
            self._draw_cards(slot, 2)
        elif n == "Blackout Edict":
            for r in opp_pl.relics:
                r.exhausted = True
                r.stunned = True
        elif n == "Soul Tithe":
            if opp_pl.battlefield:
                lowest = min(opp_pl.battlefield, key=lambda e: (e.eff_power, e.cur_health))
                lowest.cur_health = 0
        elif n == "Veil of Misfortune":
            if target_ent and not self._consume_spellshield(target_ent):
                target_ent.add_temp_buff(-3, 0)
                if target_ent.eff_power <= 0:
                    target_ent.exhausted = True
        elif n == "Moonless Bargain":
            self._draw_cards(slot, 3)
            for _ in range(min(2, len(pl.hand))):
                dump = max(pl.hand, key=lambda c: c.spec.cost if c.spec.cost > pl.max_energy + 1 else -c.spec.cost)
                self._discard_card(slot, dump)
        elif n == "Unmake":
            if target_ent and not self._consume_spellshield(target_ent):
                target_ent.cur_health = 0
            self._damage_nexus(slot, 1, source_slot=slot, is_self_loss=True)
        elif n in ("Blood Offering", "Shadow Pact"):
            self._damage_nexus(slot, 3, source_slot=slot, is_self_loss=True)
            self._draw_cards(slot, 2)
        elif n == "Dark Ritual":
            sac = sacrifice_ent or self._pick_sacrifice_ally(slot)
            if sac:
                sac.cur_health = 0
                self._draw_cards(slot, 2)
        elif n == "Shadow Curse":
            if target_ent and not self._consume_spellshield(target_ent):
                target_ent.add_perm_buff(-2, -1)
        elif n == "Shadow Fade":
            if target_ent:
                target_ent.keywords.add("Stealth")
                target_ent.prevent_dmg_turn = True
        elif n == "Void Ripple":
            if target_ent and not self._consume_spellshield(target_ent):
                self._damage_entity(opp_s, target_ent, 1 + bonus, is_spell=True)
        elif n == "Void Touch":
            if target_ent:
                target_ent.temp_keywords_added.add("Lethal")
        elif n == "Grasp of the Void":
            if target_ent and not self._consume_spellshield(target_ent):
                target_ent.add_perm_buff(-2, -2)
        elif n == "Shadow Step":
            if target_ent and target_ent in pl.battlefield:
                pl.battlefield.remove(target_ent)
                if not target_ent.is_token and target_ent.spec:
                    pl.hand.append(HandCard(self._next_uid(), target_ent.spec))
        elif n == "Shroud of Darkness":
            for e in pl.battlefield:
                e.next_turn_keywords_added.add("Stealth")
        elif n in ("Soul Drain", "Soul Siphon"):
            if target_ent and not self._consume_spellshield(target_ent):
                self._damage_entity(opp_s, target_ent, 3 + bonus, is_spell=True)
            self._heal_nexus(slot, 3)
        elif n == "Soul Mirror":
            pl.prevent_nexus_dmg_turn = True
        elif n == "Venomous Riposte":
            if target_ent and not self._consume_spellshield(target_ent):
                self._damage_entity(opp_s, target_ent, 3 + bonus, is_spell=True)
        elif n == "Darkness Falls":
            for s in (0, 1):
                for e in self.players[s].battlefield:
                    e.temp_keywords_lost |= set(ALL_KEYWORDS)
        elif n == "Death's Embrace":
            sac = sacrifice_ent or self._pick_sacrifice_ally(slot)
            if sac and target_ent:
                dmg = max(0, sac.cur_health) + bonus
                sac.cur_health = 0
                if not self._consume_spellshield(target_ent):
                    self._damage_entity(opp_s, target_ent, dmg, is_spell=True)
        elif n == "Despair":
            if target_ent and not self._consume_spellshield(target_ent):
                target_ent.exhausted = True
                target_ent.stunned = True
        elif n == "Mind Rot":
            if opp_pl.hand:
                self._discard_card(opp_s, opp_pl.hand[self.rng.randrange(len(opp_pl.hand))])
        elif n == "Vanish into Nether":
            if target_ent and target_ent in pl.battlefield:
                target_ent.prevent_dmg_turn = True
                pl.battlefield.remove(target_ent)
                if not target_ent.is_token and target_ent.spec:
                    pl.hand.append(HandCard(self._next_uid(), target_ent.spec))
        elif n == "Abyssal Grasp":
            if target_ent and target_ent.eff_power >= 5 and not self._consume_spellshield(target_ent):
                target_ent.cur_health = 0
                pl.energy += 2
        elif n == "Creeping Darkness":
            for e in list(opp_pl.battlefield):
                if not self._consume_spellshield(e):
                    e.add_perm_buff(-1, -1)
        elif n == "Hex of Vulnerability":
            if target_ent and not self._consume_spellshield(target_ent):
                target_ent.double_dmg_taken_turn = True
        elif n == "Essence Drain":
            if target_ent and target_ent.eff_power <= 4 and not self._consume_spellshield(target_ent):
                target_ent.cur_health = 0
        elif n == "Nightfall Plague":
            killed = False
            for e in list(opp_pl.battlefield):
                if not self._consume_spellshield(e):
                    self._damage_entity(opp_s, e, 3 + bonus, is_spell=True)
                    if e.cur_health <= 0:
                        killed = True
            if killed:
                self._spawn_token(slot, "Shadow Wisp", "Umbri", 2, 2, ())
        elif n == "Eclipse Edict":
            for s in (0, 1):
                for e in list(self.players[s].battlefield):
                    if s == slot or not self._consume_spellshield(e):
                        e.cur_health = 0
        elif n == "Earthshatter":
            for s in (0, 1):
                for e in list(self.players[s].battlefield):
                    if e.faction != "Terra":
                        if s == slot or not self._consume_spellshield(e):
                            self._damage_entity(s, e, 3 + bonus, is_spell=True)
        elif n == "Nature's Bounty":
            if target_ent:
                target_ent.add_temp_buff(3, 3)
        elif n == "Seismic Stomp":
            cands = sorted(self._targetable_enemies(slot), key=lambda e: (not e.exhausted, e.eff_power), reverse=True)[:2]
            for e in cands:
                if not self._consume_spellshield(e):
                    e.exhausted = True
                    e.stunned = True
        elif n == "Primordial Growth":
            for _ in range(2):
                if pl.hand and pl.max_energy < MAX_ENERGY:
                    node = max(pl.hand, key=lambda c: c.spec.cost)
                    pl.hand.remove(node)
                    self._grant_glimmer_node(slot, node.spec)
            self._draw_cards(slot, 1)
        elif n == "Verdant Reclaim":
            rels = [v for v in pl.void if v.card_type == "Relic"]
            if rels:
                best = max(rels, key=lambda c: c.cost)
                pl.void.remove(best)
                pl.hand.append(HandCard(self._next_uid(), best))
        elif n == "Canopy Ambush":
            self._spawn_token(slot, "Beast", "Terra", 3, 3, ("Guard",))
        elif n == "Renewal Spring":
            self._heal_nexus(slot, 5)
            if any(e.has_kw("Guard") and e.cur_health > 0 for e in pl.battlefield):
                self._draw_cards(slot, 1)
        elif n == "Landslide Verdict":
            if opp_pl.relics:
                r = opp_pl.relics.pop(0)
                opp_pl.void.append(r.spec)
            tgt = self._pick_best_enemy_target(slot, predicate=lambda e: e.eff_power <= 3)
            if tgt and not self._consume_spellshield(tgt):
                tgt.cur_health = 0
        elif n == "Wildshape Surge":
            if target_ent:
                target_ent.add_temp_buff(4, 4)
                target_ent.temp_keywords_added.add("Overwhelm")
        elif n == "Barkskin Infusion":
            if target_ent:
                target_ent.add_perm_buff(0, 3)
                target_ent.keywords.add("Guard")
        elif n == "Briar Snare":
            if target_ent and not self._consume_spellshield(target_ent):
                target_ent.exhausted = True
                target_ent.prevent_dmg_turn = False
                # Marks attacker to deal 0 combat dmg this turn
                target_ent.add_temp_buff(-target_ent.eff_power, 0)
        elif n == "Feral Howl":
            if target_ent:
                target_ent.add_temp_buff(3, 0)
        elif n == "Healing Herbs":
            if target_ent is not None:
                target_ent.cur_health = min(target_ent.eff_max_health, target_ent.cur_health + 3)
            else:
                self._heal_nexus(slot, 3)
        elif n in ("Nourish the Soil", "Wild Growth"):
            if pl.library and pl.max_energy < MAX_ENERGY:
                self._grant_glimmer_node(slot, pl.library.pop(0))
        elif n == "Verdant Escape" or n == "Blink":
            if target_ent:
                target_ent.prevent_dmg_turn = True
        elif n == "Entangling Overgrowth":
            if target_ent and not self._consume_spellshield(target_ent):
                self._damage_entity(opp_s, target_ent, 2 + bonus, is_spell=True)
                target_ent.exhausted = True
                target_ent.stunned = True
        elif n == "Living Vines":
            self._spawn_token(slot, "Sapling", "Terra", 1, 1, ("Guard",))
            self._spawn_token(slot, "Sapling", "Terra", 1, 1, ("Guard",))
        elif n == "Nature's Blessing":
            if target_ent:
                target_ent.add_perm_buff(2, 2)
        elif n == "Primal Roar":
            for e in pl.battlefield:
                e.add_temp_buff(2, 0)
        elif n == "Root Snare":
            if target_ent and not self._consume_spellshield(target_ent):
                target_ent.add_temp_buff(-target_ent.eff_power, 0)
        elif n == "Spore Cloud":
            for e in opp_pl.battlefield:
                if not self._consume_spellshield(e):
                    e.add_temp_buff(-1, 0)
        elif n == "Stonehide Plating":
            if target_ent:
                target_ent.add_temp_buff(0, 4)
                target_ent.prevent_next_2_dmg = True
        elif n == "Regrowth":
            ents = [v for v in pl.void if v.card_type == "Entity"]
            if ents:
                best = max(ents, key=lambda c: (c.cost, c.power or 0))
                pl.void.remove(best)
                pl.hand.append(HandCard(self._next_uid(), best))
        elif n == "Tectonic Counter-Upheaval":
            if target_ent and not self._consume_spellshield(target_ent):
                self._damage_entity(opp_s, target_ent, 3 + bonus, is_spell=True)
                target_ent.exhausted = True
        elif n == "Tectonic Slam":
            for e in list(opp_pl.battlefield):
                dmg = (4 if e is target_ent else 1) + bonus
                if not self._consume_spellshield(e):
                    self._damage_entity(opp_s, e, dmg, is_spell=True)
        elif n == "Verdant Growth":
            self._spawn_token(slot, "Treant", "Terra", 2, 2, ("Guard",))
            self._spawn_token(slot, "Treant", "Terra", 2, 2, ("Guard",))
        elif n == "Natural Selection":
            for s in (0, 1):
                for e in list(self.players[s].battlefield):
                    if e.eff_power < e.cur_health:
                        if s == slot or not self._consume_spellshield(e):
                            e.cur_health = 0
        elif n == "Nature's Reclamation":
            if opp_pl.relics:
                r = opp_pl.relics.pop(0)
                opp_pl.void.append(r.spec)
                self._damage_nexus(opp_s, 3 + bonus, source_slot=slot)
        elif n == "Call of the Wild Herd":
            for _ in range(3):
                self._spawn_token(slot, "Direwolf", "Terra", 3, 3, ("Charge",))
        elif n == "Stampede":
            for e in pl.battlefield:
                e.add_temp_buff(2, 0)
                e.temp_keywords_added.add("Overwhelm")
        elif n == "Earthquake":
            for s in (0, 1):
                for e in list(self.players[s].battlefield):
                    if not e.has_kw("Evasive"):
                        if s == slot or not self._consume_spellshield(e):
                            self._damage_entity(s, e, 4 + bonus, is_spell=True)
        elif n in ("Arcane Intellect", "Flowbook"):
            self._draw_cards(slot, 2)
        elif n == "Chrono Shift":
            if target_ent is not None and target_slot_ent is not None:
                if target_slot_ent == slot or not self._consume_spellshield(target_ent):
                    if target_ent in self.players[target_slot_ent].battlefield:
                        self.players[target_slot_ent].battlefield.remove(target_ent)
                        if not target_ent.is_token and target_ent.spec and len(self.players[target_slot_ent].hand) < MAX_HAND_SIZE:
                            self.players[target_slot_ent].hand.append(HandCard(self._next_uid(), target_ent.spec))
        elif n == "The Infinite Loop":
            if pl.extra_turns < 2:
                pl.extra_turns += 1
        elif n == "Aetheric Blast":
            if target_ent and not self._consume_spellshield(target_ent):
                self._damage_entity(opp_s, target_ent, len(pl.hand) + bonus, is_spell=True)
        elif n == "Reality Fracture":
            for s in (0, 1):
                for e in list(self.players[s].battlefield):
                    self.players[s].battlefield.remove(e)
                    if not e.is_token and e.spec and len(self.players[s].hand) < MAX_HAND_SIZE:
                        self.players[s].hand.append(HandCard(self._next_uid(), e.spec))
        elif n == "Formula of Sparks" or n == "Rift Portal":
            self._spawn_token(slot, "Spark" if n == "Formula of Sparks" else "Rift Wisp", "Aether", 1, 1, ("Evasive",))
            self._spawn_token(slot, "Spark" if n == "Formula of Sparks" else "Rift Wisp", "Aether", 1, 1, ("Evasive",))
        elif n == "Displacement Field":
            if target_ent and target_ent.exhausted and target_ent in opp_pl.battlefield and not self._consume_spellshield(target_ent):
                opp_pl.battlefield.remove(target_ent)
                pl.temp_exiled.append((target_ent, opp_s))
        elif n == "Recursive Insight":
            self._draw_cards(slot, 3)
            for _ in range(min(2, len(pl.hand))):
                put = max(pl.hand, key=lambda c: c.spec.cost)
                pl.hand.remove(put)
                pl.library.append(put.spec)
        elif n == "Refracted Fate":
            if len(pl.library) >= 2:
                c1, c2 = pl.library.pop(0), pl.library.pop(0)
                s1 = (c1.cost <= pl.max_energy + 1, c1.cost)
                s2 = (c2.cost <= pl.max_energy + 1, c2.cost)
                keep, dump = (c1, c2) if s1 >= s2 else (c2, c1)
                pl.library.insert(0, keep)
                pl.void.append(dump)
            elif len(pl.library) == 1:
                pl.void.append(pl.library.pop(0))
        elif n == "Astral Insight":
            # Note: spells_cast_turn already incremented before resolution
            self._draw_cards(slot, 2 if pl.spells_cast_turn >= 2 else 1)
        elif n == "Mana Bolt":
            if target_ent and not self._consume_spellshield(target_ent):
                self._damage_entity(opp_s, target_ent, 2 + bonus, is_spell=True)
        elif n == "Aether Purge":
            if target_ent and not self._consume_spellshield(target_ent):
                target_ent.keywords.clear()
                target_ent.temp_keywords_added.clear()
                target_ent.next_turn_keywords_added.clear()
                self._damage_entity(opp_s, target_ent, 2 + bonus, is_spell=True)
        elif n == "Static Shock":
            cands = sorted(self._targetable_enemies(slot), key=lambda e: (e.cur_health <= 1 + bonus, e.eff_power), reverse=True)
            if len(cands) >= 2:
                for t in cands[:2]:
                    if not self._consume_spellshield(t):
                        self._damage_entity(opp_s, t, 1 + bonus, is_spell=True)
            elif len(cands) == 1:
                if not self._consume_spellshield(cands[0]):
                    self._damage_entity(opp_s, cands[0], 1 + bonus, is_spell=True)
                self._damage_nexus(opp_s, 1 + bonus, source_slot=slot)
            else:
                self._damage_nexus(opp_s, 1 + bonus, source_slot=slot)
        elif n == "Teleport":
            if target_ent and target_ent in pl.battlefield:
                pl.battlefield.remove(target_ent)
                if not target_ent.is_token and target_ent.spec:
                    pl.hand.append(HandCard(self._next_uid(), target_ent.spec))
                self._draw_cards(slot, 1)
        elif n == "Arcane Missiles Barrage":
            for _ in range(5):
                cands = [("nexus", None)] + [("ent", e) for e in opp_pl.battlefield if e.cur_health > 0 and not e.has_kw("Stealth")]
                kind, tgt = cands[self.rng.randrange(len(cands))]
                if kind == "nexus":
                    self._damage_nexus(opp_s, 1 + bonus, source_slot=slot)
                elif not self._consume_spellshield(tgt):
                    self._damage_entity(opp_s, tgt, 1 + bonus, is_spell=True)
        elif n == "Frost Nova":
            for e in opp_pl.battlefield:
                if not self._consume_spellshield(e):
                    e.exhausted = True
                    e.stunned = True
        elif n in ("Gravity Well", "Arcane Explosion"):
            for e in list(opp_pl.battlefield):
                if not self._consume_spellshield(e):
                    self._damage_entity(opp_s, e, 2 + bonus, is_spell=True)
                    if n == "Gravity Well" and e.cur_health > 0:
                        e.exhausted = True
        elif n == "Astral Convergence":
            if target_ent and not self._consume_spellshield(target_ent):
                self._damage_entity(opp_s, target_ent, 5 + bonus, is_spell=True)
                if target_ent.cur_health <= 0:
                    pl.energy += 3
        elif n == "Copycat":
            if target_ent:
                copy_ent = Entity(
                    uid=self._next_uid(),
                    spec=target_ent.spec,
                    name=target_ent.name,
                    faction=target_ent.faction,
                    cost=target_ent.cost,
                    power=1,
                    health=1,
                    keywords=target_ent.effective_keywords,
                    is_token=True,
                )
                self._enter_battlefield(slot, copy_ent)
        elif n == "Temporal Stasis Field":
            for e in opp_pl.battlefield:
                if not self._consume_spellshield(e):
                    e.exhausted = True
            self._draw_cards(slot, 1)
        elif n == "Dimensional Fracture":
            if target_ent and target_ent in opp_pl.battlefield and not self._consume_spellshield(target_ent):
                opp_pl.battlefield.remove(target_ent)
                if not target_ent.is_token and target_ent.spec:
                    opp_pl.void.append(target_ent.spec)
                self._damage_nexus(opp_s, 2 + bonus, source_slot=slot)
        elif n == "Mind Control":
            if target_ent and target_ent in opp_pl.battlefield and target_ent.eff_power <= 3 and not self._consume_spellshield(target_ent):
                opp_pl.battlefield.remove(target_ent)
                pl.battlefield.append(target_ent)
        elif n == "Time Loop Paradox":
            pl.copy_next_spell = True

    def _fire_spell_cast_watchers(self, caster_slot: int, sp: CardSpec) -> None:
        pl = self.players[caster_slot]
        opp_s = self._opp(caster_slot)
        opp_pl = self.players[opp_s]
        is_rite = sp.card_type == "Rite"
        is_flash = sp.card_type == "Flash"

        for e in list(pl.battlefield):
            if e.cur_health <= 0 or e.abilities_lost or not e.spec:
                continue
            sw = e.spec.has_spell_watch
            if not sw:
                continue
            if sw == "any":
                if e.name == "Stormweaver":
                    self._damage_nexus(opp_s, 1, source_slot=caster_slot)
                elif e.name == "Aether Mage":
                    cands = [("nexus", None)] + [("ent", x) for x in opp_pl.battlefield if x.cur_health > 0 and not x.has_kw("Stealth")]
                    kind, tgt = cands[self.rng.randrange(len(cands))]
                    if kind == "nexus":
                        self._damage_nexus(opp_s, 1, source_slot=caster_slot)
                    else:
                        self._damage_entity(opp_s, tgt, 1)
                elif e.name == "Riftblade Spellweaver":
                    cands = [x for x in opp_pl.battlefield if x.cur_health > 0 and not x.has_kw("Stealth")]
                    if cands:
                        self._damage_entity(opp_s, cands[self.rng.randrange(len(cands))], 2)
            elif sw == "rite" and is_rite:
                if e.name == "Solari Spellblade":
                    e.add_perm_buff(1, 1)
                elif e.name == "Hexbinder Apprentice":
                    tgt = self._pick_best_enemy_target(caster_slot)
                    if tgt:
                        tgt.add_temp_buff(-1, 0)
                elif e.name == "Umbri Bloodmage":
                    self._damage_nexus(opp_s, 1, source_slot=caster_slot)
            elif sw == "flash" and is_flash:
                if e.name == "Chrono Novice":
                    e.add_temp_buff(1, 0)
            elif sw == "second" and pl.spells_cast_turn == 2:
                e.exhausted = False

        for r in pl.relics:
            sw = r.spec.has_spell_watch
            if sw == "any":
                if r.name == "Mirrorgate" and pl.library:
                    top = pl.library[0]
                    if top.cost > pl.max_energy + 2:
                        pl.library.append(pl.library.pop(0))
                elif r.name == "Comet Array":
                    tgt = self._pick_best_enemy_target(caster_slot, prefer_kill_dmg=2)
                    if tgt and opp_pl.hp > 4:
                        self._damage_entity(opp_s, tgt, 2)
                    else:
                        self._damage_nexus(opp_s, 2, source_slot=caster_slot)
                elif r.name == "Mana Crystal" and not pl.mana_crystal_used_turn:
                    pl.mana_crystal_used_turn = True
                    pl.energy += 1
            elif sw == "flash" and is_flash and r.name == "Chronocore Prism":
                pl.energy += 1

        # Opponent spell-cast watchers (Starlight Sovereign)
        for e in opp_pl.battlefield:
            if not e.abilities_lost and e.cur_health > 0 and e.spec and e.spec.has_spell_watch == "enemy":
                self._draw_cards(opp_s, 1)

    def _try_counter_spell(self, caster_slot: int, sp: CardSpec) -> bool:
        """Returns True if the spell was cancelled by Mirror Shield or an off-turn counter Flash."""
        opp_s = self._opp(caster_slot)
        opp_pl = self.players[opp_s]
        caster_pl = self.players[caster_slot]

        # Mirror Shield Relic (auto-cancels first spell opponent casts each turn)
        if not opp_pl.mirror_shield_used_turn:
            for r in opp_pl.relics:
                if r.spec.cancel_first_enemy_spell:
                    opp_pl.mirror_shield_used_turn = True
                    return True

        # Check Aether Leviathan preventing spell casts? (Only during its attack, handled elsewhere)
        # Check defender hand for counter Flashes
        counters = [
            hc
            for hc in opp_pl.hand
            if hc.spec.counter_kind is not None
            and (
                hc.spec.counter_kind == "any"
                or hc.spec.counter_kind == "any_pay2"
                or (hc.spec.counter_kind == "flash" and sp.card_type == "Flash")
                or (hc.spec.counter_kind == "rite_pay2" and sp.card_type == "Rite")
            )
        ]
        if not counters or sp.cost < 2:
            # Don't waste Counterspell on a 1-cost minor spell unless Solar Reversal / lethal threat
            if not (sp.cost == 1 and sp.name in ("Void Ripple", "Flare Strike", "Mana Bolt") and opp_pl.hp <= 4):
                return False

        counters.sort(key=lambda hc: self._effective_cost(opp_s, hc))
        for hc in counters:
            cost = self._effective_cost(opp_s, hc)
            if cost > opp_pl.energy:
                continue
            opp_pl.energy -= cost
            opp_pl.hand.remove(hc)
            opp_pl.void.append(hc.spec)
            opp_pl.played_names.add(hc.spec.name)
            opp_pl.spells_cast_turn += 1
            self._fire_spell_cast_watchers(opp_s, hc.spec)

            ck = hc.spec.counter_kind
            if ck in ("rite_pay2", "any_pay2"):
                if caster_pl.energy >= 2:
                    caster_pl.energy -= 2
                    return False  # Paid the tax
                return True
            if hc.spec.name == "Solar Reversal":
                self._damage_nexus(caster_slot, 2, source_slot=opp_s)
            elif hc.spec.name == "Spore Cloud Counter":
                for e in list(caster_pl.battlefield):
                    self._damage_entity(caster_slot, e, 1)
            return True
        return False

    def _cast_spell(
        self,
        slot: int,
        hc: HandCard,
        target_ent: Optional[Entity] = None,
        target_slot_ent: Optional[int] = None,
        sacrifice_ent: Optional[Entity] = None,
    ) -> bool:
        pl = self.players[slot]
        sp = hc.spec
        cost = self._effective_cost(slot, hc)
        if cost > pl.energy:
            return False
        pl.energy -= cost
        pl.hand.remove(hc)
        pl.played_names.add(sp.name)
        pl.spells_cast_turn += 1

        if self._try_counter_spell(slot, sp):
            pl.void.append(sp)
            self._cleanup_dead()
            return True

        repeat = 2 if (pl.copy_next_spell and sp.name != "Time Loop Paradox") else 1
        if sp.name != "Time Loop Paradox":
            pl.copy_next_spell = False

        for _ in range(repeat):
            self._apply_spell_effects(slot, sp, target_ent=target_ent, target_slot_ent=target_slot_ent, sacrifice_ent=sacrifice_ent)

        self._fire_spell_cast_watchers(slot, sp)

        # Echo keyword: return copy costing 1 more (cap echo_bump <= 5 to avoid degenerate spam)
        if "Echo" in sp.keywords and hc.echo_bump < 5 and len(pl.hand) < MAX_HAND_SIZE:
            pl.hand.append(HandCard(self._next_uid(), sp, echo_bump=hc.echo_bump + 1))

        pl.void.append(sp)
        self._cleanup_dead()
        self._check_winner()
        return True

    def _play_entity_or_relic(self, slot: int, hc: HandCard) -> bool:
        pl = self.players[slot]
        sp = hc.spec
        cost = self._effective_cost(slot, hc)
        if cost > pl.energy:
            return False

        if sp.card_type == "Relic" and sp.is_attachment:
            tgt = self._pick_best_friendly_target(slot)
            if tgt is None:
                return False
            pl.energy -= cost
            pl.hand.remove(hc)
            pl.played_names.add(sp.name)
            dp, dh = sp.attach_buff
            tgt.add_perm_buff(dp, dh)
            for k in sp.attach_keywords:
                tgt.keywords.add(k)
            for k in sp.attach_temp_keywords:
                tgt.temp_keywords_added.add(k)
            if sp.attach_spell_untargetable:
                tgt.spell_untargetable_relic = True
            if sp.attach_heal_end:
                tgt.heal_end_phase = True
            if sp.attach_sac_on_nexus_dmg:
                tgt.sac_on_nexus_dmg = True
            tgt.attached_names.append(sp.name)
            for ally in pl.battlefield:
                if not ally.abilities_lost and ally.spec and ally.spec.has_relic_enter_watch:
                    ft = self._pick_best_friendly_target(slot)
                    if ft:
                        ft.add_perm_buff(1, 1)
            self._recompute_auras()
            return True

        if sp.card_type == "Relic":
            pl.energy -= cost
            pl.hand.remove(hc)
            pl.played_names.add(sp.name)
            pl.relics.append(Relic(self._next_uid(), sp, sp.name))
            for ally in pl.battlefield:
                if not ally.abilities_lost and ally.spec and ally.spec.has_relic_enter_watch:
                    ft = self._pick_best_friendly_target(slot)
                    if ft:
                        ft.add_perm_buff(1, 1)
            self._recompute_auras()
            return True

        # Entity
        pl.energy -= cost
        pl.hand.remove(hc)
        pl.played_names.add(sp.name)
        ent = Entity(
            uid=self._next_uid(),
            spec=sp,
            name=sp.name,
            faction=sp.faction,
            cost=sp.cost,
            power=sp.power or 0,
            health=sp.health or 1,
            keywords=sp.keywords,
        )
        self._enter_battlefield(slot, ent)
        self._resolve_deploy(slot, ent)
        self._cleanup_dead()
        self._check_winner()
        return True

    # ------------------------------------------------------------------
    # Combat + Off-Turn Flash Reaction Window
    # ------------------------------------------------------------------

    def _maybe_defender_combat_flash(
        self, defender_slot: int, attacker: Entity, target_ent: Optional[Entity] = None
    ) -> None:
        """Defender may cast 1 defensive/removal Flash during Attack Declaration."""
        def_pl = self.players[defender_slot]
        atk_slot = self._opp(defender_slot)
        atk_pl = self.players[atk_slot]
        if attacker.has_kw("Stealth") or attacker.spell_untargetable_relic:
            attacker_targetable = False
        else:
            attacker_targetable = True
        if atk_pl and any(
            not e.abilities_lost and e.spec and e.spec.no_spells_while_attacking and e is attacker
            for e in atk_pl.battlefield
        ):
            return

        flashes = [hc for hc in def_pl.hand if hc.spec.card_type == "Flash" and hc.spec.is_combat_flash and self._effective_cost(defender_slot, hc) <= def_pl.energy]
        if not flashes:
            return

        incoming = attacker.eff_power
        target_in_danger = bool(
            target_ent is not None
            and (incoming >= target_ent.cur_health or (incoming > 0 and attacker.has_kw("Lethal")))
        )

        for hc in sorted(flashes, key=lambda c: self._effective_cost(defender_slot, c)):
            n = hc.spec.name
            if n == "Sunburst Riposte" and attacker_targetable and attacker.cur_health <= 4 and incoming >= 2:
                self._cast_spell(defender_slot, hc, target_ent=attacker, target_slot_ent=atk_slot)
                return
            if n == "Venomous Riposte" and attacker_targetable and attacker.cur_health <= 3 and incoming >= 2:
                self._cast_spell(defender_slot, hc, target_ent=attacker, target_slot_ent=atk_slot)
                return
            if n == "Sunbeam" and attacker_targetable and attacker.cur_health <= 2:
                self._cast_spell(defender_slot, hc, target_ent=attacker, target_slot_ent=atk_slot)
                return
            if n in ("Briar Snare", "Root Snare", "Blinding Glare") and attacker_targetable and incoming >= 2:
                self._cast_spell(defender_slot, hc, target_ent=attacker, target_slot_ent=atk_slot)
                return
            if n == "Tectonic Counter-Upheaval" and attacker_targetable and incoming >= 2:
                self._cast_spell(defender_slot, hc, target_ent=attacker, target_slot_ent=atk_slot)
                return
            if n == "Chrono Shift" and attacker_targetable and (incoming >= 3 or attacker.cost >= 3):
                self._cast_spell(defender_slot, hc, target_ent=attacker, target_slot_ent=atk_slot)
                return
            if target_in_danger and target_ent is not None and n in ("Dawn's Reprieve", "Shadow Fade", "Blink", "Verdant Escape", "Stonehide Plating"):
                self._cast_spell(defender_slot, hc, target_ent=target_ent, target_slot_ent=defender_slot)
                return
            if n == "Dawn's Arrival" and incoming >= 3:
                self._cast_spell(defender_slot, hc)
                return
            if n == "Radiant Bulwark" and incoming >= 3:
                self._cast_spell(defender_slot, hc)
                return
            if n == "Soul Mirror" and incoming >= 3 and target_ent is None:
                self._cast_spell(defender_slot, hc)
                return
            if n == "Brilliant Reversal" and incoming >= 3 and target_ent is None:
                self._cast_spell(defender_slot, hc)
                return
            if n == "Canopy Ambush" and target_ent is None and not self._has_guard(def_pl) and not attacker.has_kw("Evasive") and incoming >= 2:
                self._cast_spell(defender_slot, hc)
                return

    def _maybe_end_step_flash(self, non_active_slot: int) -> None:
        """Spend leftover open Energy on proactive value Flashes at the end of opponent's turn."""
        pl = self.players[non_active_slot]
        if pl.energy <= 0 or not pl.hand:
            return
        opp_s = self._opp(non_active_slot)
        opp_pl = self.players[opp_s]
        for hc in list(pl.hand):
            if hc.spec.card_type != "Flash":
                continue
            cost = self._effective_cost(non_active_slot, hc)
            if cost > pl.energy:
                continue
            n = hc.spec.name
            if n in ("Refracted Fate", "Canopy Ambush", "Fading Memory"):
                self._cast_spell(non_active_slot, hc)
            elif n == "Chrono Shift":
                tgt = self._pick_best_enemy_target(non_active_slot)
                if tgt and tgt.cost >= 3:
                    self._cast_spell(non_active_slot, hc, target_ent=tgt, target_slot_ent=opp_s)
            elif n in ("Static Shock", "Siphon Soul"):
                tgt = self._pick_best_enemy_target(non_active_slot, prefer_kill_dmg=2)
                if tgt:
                    self._cast_spell(non_active_slot, hc, target_ent=tgt, target_slot_ent=opp_s)

    def _on_nexus_damage_triggers(self, slot: int, attacker: Entity) -> None:
        pl = self.players[slot]
        opp_s = self._opp(slot)
        opp_pl = self.players[opp_s]
        if attacker.sac_on_nexus_dmg and "Borrowed Face" in attacker.attached_names:
            attacker.attached_names.remove("Borrowed Face")
            attacker.sac_on_nexus_dmg = False
            attacker.keywords.discard("Stealth")
        if attacker.abilities_lost or not attacker.spec or not attacker.spec.has_nexus_dmg_trigger:
            return
        n = attacker.name
        if n == "Emberwing Courier":
            pl.energy = min(pl.max_energy, pl.energy + 1)
        elif n == "Gloam Reaper":
            if opp_pl.hand:
                self._discard_card(opp_s, opp_pl.hand[self.rng.randrange(len(opp_pl.hand))])
        elif n == "Bramble Stag":
            self._spawn_token(slot, "Sapling", "Terra", 1, 1, ())
        elif n == "Phasewing Drake":
            if opp_pl.relics:
                r = opp_pl.relics.pop(0)
                if len(opp_pl.hand) < MAX_HAND_SIZE:
                    opp_pl.hand.append(HandCard(self._next_uid(), r.spec))

    def _resolve_attack_entity(self, slot: int, atk: Entity, tgt: Entity) -> None:
        pl = self.players[slot]
        opp_s = self._opp(slot)
        opp_pl = self.players[opp_s]
        pl.attacked_this_turn = True

        # Pre-combat attack triggers
        if not atk.abilities_lost and atk.spec and atk.spec.has_attack_trigger:
            n = atk.name
            if n == "Lightsworn Archer":
                atk.temp_keywords_added.add("Evasive")
            elif n == "Solar Champion":
                pl.energy += 1
            elif n == "Shadow Initiate" and atk.has_kw("Stealth"):
                atk.add_temp_buff(2, 0)
            elif n == "Abyssal Horror":
                tgt.add_temp_buff(-2, 0)
            elif n == "Singularity Construct":
                for e in list(opp_pl.battlefield):
                    self._damage_entity(opp_s, e, 1, piercing=True)

        # Stealth breaks on attack
        if "Stealth" in atk.keywords:
            atk.keywords.discard("Stealth")
        atk.temp_keywords_added.discard("Stealth")
        atk.next_turn_keywords_added.discard("Stealth")

        self._maybe_defender_combat_flash(opp_s, atk, target_ent=tgt)
        if atk.cur_health <= 0 or tgt.cur_health <= 0 or self.prevent_all_combat_dmg_turn or tgt.prevent_dmg_turn:
            atk.exhausted = True
            self._cleanup_dead()
            self._check_winner()
            return

        # "whenever this entity is attacked" / struck triggers
        if not tgt.abilities_lost and tgt.spec:
            if tgt.spec.has_struck_trigger:
                dmg_back = 3 if tgt.name == "Brambleheart Behemoth" else (2 if tgt.name == "Thornback Boar" else 1)
                self._damage_entity(slot, atk, dmg_back)
        if tgt.has_kw("Guard"):
            for r in opp_pl.relics:
                if r.name == "Bramble Armor":
                    self._damage_entity(slot, atk, 1)

        # Boulderhide Charger strike bonus
        if not atk.abilities_lost and atk.name == "Boulderhide Charger":
            guards = sum(1 for e in pl.battlefield if e.has_kw("Guard") and e.cur_health > 0)
            if guards:
                atk.add_temp_buff(guards, 0)

        atk_dmg = atk.eff_power
        tgt_dmg = 0 if tgt.cannot_strike else tgt.eff_power
        atk_piercing = atk.has_kw("Piercing")
        tgt_piercing = tgt.has_kw("Piercing")

        # Simultaneous combat damage
        pre_tgt_hp = tgt.cur_health
        dealt_to_tgt = 0
        if atk_dmg > 0:
            dealt_to_tgt = self._damage_entity(
                opp_s,
                tgt,
                atk_dmg,
                is_combat=True,
                piercing=atk_piercing,
                attacker_slot=slot,
                attacker=atk,
            )
            if dealt_to_tgt > 0 and atk.has_kw("Lethal"):
                tgt.cur_health = 0
            if atk.has_kw("Overwhelm") and dealt_to_tgt > pre_tgt_hp:
                spill = dealt_to_tgt - pre_tgt_hp
                actual_spill = self._damage_nexus(opp_s, spill, source_slot=slot)
                if actual_spill > 0:
                    self._on_nexus_damage_triggers(slot, atk)
                    if atk.has_kw("Lifesteal"):
                        self._heal_nexus(slot, actual_spill)
            if dealt_to_tgt > 0 and atk.has_kw("Lifesteal"):
                self._heal_nexus(slot, min(dealt_to_tgt, pre_tgt_hp))

            if dealt_to_tgt > 0 and not atk.abilities_lost and atk.spec and atk.spec.has_any_dmg_trigger:
                if atk.name == "Gilded Pegasus":
                    self._spawn_token(slot, "Solari Recruit", "Solari", 1, 1, ())
                elif atk.name == "Spore Spitter" and tgt.cur_health > 0:
                    tgt.damaged_end_ping += 2
            if dealt_to_tgt > 0:
                for e in pl.battlefield:
                    if e.name == "Sunspire Acolyte" and e is atk:
                        self._heal_nexus(slot, 1)

        # Counterstrike
        if tgt_dmg > 0 and not (atk.spec and atk.spec.prevent_combat_dmg_attacking):
            pre_atk_hp = atk.cur_health
            dealt_to_atk = self._damage_entity(
                slot,
                atk,
                tgt_dmg,
                is_combat=True,
                piercing=tgt_piercing,
                attacker_slot=opp_s,
                attacker=tgt,
            )
            if dealt_to_atk > 0 and tgt.has_kw("Lethal"):
                atk.cur_health = 0
            if dealt_to_atk > 0 and tgt.has_kw("Lifesteal"):
                self._heal_nexus(opp_s, min(dealt_to_atk, pre_atk_hp))
            if dealt_to_atk > 0:
                if tgt.name == "Sunspire Acolyte":
                    self._heal_nexus(opp_s, 1)

        # Ebon Duelist strike/struck growth
        if atk.name == "Ebon Duelist" and atk_dmg > 0:
            atk.add_temp_buff(1, 0)
        if tgt.name == "Ebon Duelist" and tgt_dmg > 0:
            tgt.add_temp_buff(1, 0)

        # Soul Reaper on destroying Entity
        if tgt.cur_health <= 0 and atk.name == "Soul Reaper" and not atk.abilities_lost:
            self._heal_nexus(slot, 2)
        if atk.cur_health <= 0 and tgt.name == "Soul Reaper" and not tgt.abilities_lost:
            self._heal_nexus(opp_s, 2)

        atk.exhausted = True
        self._cleanup_dead()
        self._check_winner()

    def _resolve_attack_nexus(self, slot: int, atk: Entity) -> None:
        pl = self.players[slot]
        opp_s = self._opp(slot)
        opp_pl = self.players[opp_s]
        pl.attacked_this_turn = True

        if not atk.abilities_lost and atk.spec and atk.spec.has_attack_trigger:
            n = atk.name
            if n == "Lightsworn Archer":
                atk.temp_keywords_added.add("Evasive")
            elif n == "Solar Champion":
                pl.energy += 1
            elif n == "Shadow Initiate" and atk.has_kw("Stealth"):
                atk.add_temp_buff(2, 0)
            elif n == "Singularity Construct":
                for e in list(opp_pl.battlefield):
                    self._damage_entity(opp_s, e, 1, piercing=True)

        if "Stealth" in atk.keywords:
            atk.keywords.discard("Stealth")
        atk.temp_keywords_added.discard("Stealth")
        atk.next_turn_keywords_added.discard("Stealth")

        self._maybe_defender_combat_flash(opp_s, atk)
        if atk.cur_health <= 0 or self.prevent_all_combat_dmg_turn:
            atk.exhausted = True
            self._cleanup_dead()
            self._check_winner()
            return

        dmg = atk.eff_power
        if dmg > 0:
            actual = self._damage_nexus(opp_s, dmg, source_slot=slot)
            if actual > 0:
                if atk.has_kw("Lifesteal") or atk.name == "Sunspire Acolyte":
                    self._heal_nexus(slot, actual if atk.has_kw("Lifesteal") else 1)
                if atk.name == "Gilded Pegasus":
                    self._spawn_token(slot, "Solari Recruit", "Solari", 1, 1, ())
                self._on_nexus_damage_triggers(slot, atk)
        atk.exhausted = True
        self._cleanup_dead()
        self._check_winner()

    # ------------------------------------------------------------------
    # Turn Phases (Awakening -> Main/Combat -> End) + Symmetric Tactical AI
    # ------------------------------------------------------------------

    def _awakening_phase(self, slot: int) -> None:
        pl = self.players[slot]
        pl.energy = pl.max_energy
        pl.has_resonated = False
        pl.spells_cast_turn = 0
        pl.attacked_this_turn = False
        pl.created_node_this_turn = False
        pl.cannot_attack_this_turn = False
        pl.copy_next_spell = False
        pl.altar_used_turn = False
        pl.crypt_lantern_used_turn = False
        pl.mana_crystal_used_turn = False
        self.players[self._opp(slot)].mirror_shield_used_turn = False
        self.entity_destroyed_this_turn = False
        self.prevent_all_combat_dmg_turn = False

        for e in pl.battlefield:
            if e.stunned:
                e.stunned = False
            else:
                e.exhausted = False
            e.next_turn_keywords_added.clear()
            e.next_turn_keywords_lost.clear()

        for r in pl.relics:
            if r.stunned:
                r.stunned = False
            else:
                r.exhausted = False

        if pl.prevent_nexus_3_turns > 0:
            pl.prevent_nexus_3_turns -= 1

        # Draw 1 for turn
        self._draw_cards(slot, 1)
        if self._check_winner():
            return

        # Awakening Phase triggers
        for e in list(pl.battlefield):
            if e.abilities_lost or e.cur_health <= 0 or not e.spec or not e.spec.has_awakening:
                continue
            if e.name == "Graveglass Oracle" and pl.void:
                # Put lowest-impact card from Void on bottom of deck to draw 1
                dump = min(pl.void, key=lambda c: c.cost)
                pl.void.remove(dump)
                pl.library.append(dump)
                self._draw_cards(slot, 1)
            elif e.name == "Astral Cartographer" and len(pl.library) >= 2:
                k = min(2, len(pl.library))
                cards = [pl.library.pop(0) for _ in range(k)]
                cards.sort(key=lambda c: (c.cost <= pl.max_energy + 1, c.cost), reverse=True)
                pl.library.insert(0, cards[0])
                if len(cards) > 1:
                    pl.library.append(cards[1])
            elif e.name == "Aether Channeler":
                pl.energy += 1

        for r in pl.relics:
            if not r.spec.has_awakening:
                continue
            if r.name == "Sunforge Anvil" and pl.battlefield:
                tgt = pl.battlefield[self.rng.randrange(len(pl.battlefield))]
                tgt.add_perm_buff(1, 0)
            elif r.name == "Void Gate":
                self._spawn_token(slot, "Voidling", "Umbri", 1, 1, ())
            elif r.name == "Tome of the Void":
                self._draw_cards(slot, 1)
            elif r.name == "Hourglass of the Continuum" and pl.library:
                top = pl.library[0]
                if top.cost > pl.max_energy + 2:
                    pl.library.append(pl.library.pop(0))

        self._recompute_auras()

    def _end_phase(self, slot: int) -> None:
        pl = self.players[slot]
        opp_s = self._opp(slot)

        # End phase triggers on active player's cards
        for e in list(pl.battlefield):
            if e.cur_health <= 0:
                continue
            if e.heal_end_phase:
                e.cur_health = e.eff_max_health
            if e.abilities_lost or not e.spec or not e.spec.has_end_phase:
                continue
            if e.name == "Sun-Kissed Priest":
                self._heal_nexus(slot, 2)
            elif e.name == "Sunwell Guardian":
                self._heal_nexus(slot, 4)
            elif e.name == "Umbri Cultist":
                self._damage_nexus(slot, 1, source_slot=slot)
                self._damage_nexus(opp_s, 1, source_slot=slot)
            elif e.name == "Grove Herbalist":
                for ally in pl.battlefield:
                    ally.cur_health = min(ally.eff_max_health, ally.cur_health + 2)
            elif e.name == "Lithomancer of the Deep":
                self._spawn_token(slot, "Stone Golem", "Terra", 2, 4, ("Guard",))
            elif e.name == "Singularity Engine" and pl.spells_cast_turn >= 3:
                self._damage_nexus(opp_s, 5, source_slot=slot)

        for r in pl.relics:
            if not r.spec.has_end_phase:
                continue
            if r.name == "Lantern District" and pl.energy == 0:
                self._heal_nexus(slot, 1)
            elif r.name == "Glimmer Orchard" and pl.created_node_this_turn:
                self._draw_cards(slot, 1)
                if pl.hand:
                    dump = max(pl.hand, key=lambda c: c.spec.cost if c.spec.cost > pl.max_energy + 1 else -c.spec.cost)
                    self._discard_card(slot, dump)
            elif r.name == "Totem of the Earth Mother":
                self._spawn_token(slot, "Sapling", "Terra", 1, 1, ())
            elif r.name == "Grove Sanctuary":
                for ally in pl.battlefield:
                    ally.cur_health = ally.eff_max_health
            elif r.name == "Heart of the Forest":
                self._heal_nexus(slot, 1)
            elif r.name == "Book of Secrets" and not pl.attacked_this_turn:
                self._draw_cards(slot, 1)
            elif r.name == "Mnemonic Vault" and len(pl.hand) >= 7:
                dump = max(pl.hand, key=lambda c: c.spec.cost)
                self._discard_card(slot, dump)

        # Spore Spitter delayed end-phase ping
        for s in (0, 1):
            for e in list(self.players[s].battlefield):
                if e.damaged_end_ping > 0:
                    dmg = e.damaged_end_ping
                    e.damaged_end_ping = 0
                    self._damage_entity(s, e, dmg, piercing=True)

        # Return temporarily exiled entities (Displacement Field)
        for ent, orig_slot in pl.temp_exiled:
            self.players[orig_slot].battlefield.append(ent)
        pl.temp_exiled.clear()

        # Expire until-End-Phase effects on both players' boards
        for s in (0, 1):
            spl = self.players[s]
            spl.prevent_nexus_dmg_turn = False
            for e in spl.battlefield:
                e.temp_power = 0
                e.temp_health = 0
                e.temp_keywords_added.clear()
                e.temp_keywords_lost.clear()
                e.double_dmg_taken_turn = False
                e.prevent_dmg_turn = False
                e.prevent_next_2_dmg = False
                if e.cur_health > e.eff_max_health:
                    e.cur_health = e.eff_max_health

        # Max hand size enforcement unless Mnemonic Vault / Tome of the Void
        no_limit = any(r.spec.no_max_hand_size for r in pl.relics)
        while not no_limit and len(pl.hand) > MAX_HAND_SIZE:
            dump = max(pl.hand, key=lambda c: c.spec.cost)
            self._discard_card(slot, dump)

        self._cleanup_dead()
        self._check_winner()

    def _ai_choose_resonance(self, slot: int) -> None:
        pl = self.players[slot]
        if pl.has_resonated or not pl.hand or pl.max_energy >= MAX_ENERGY:
            return
        max_hand_cost = max(c.spec.cost for c in pl.hand)
        target_cap = max(8, min(MAX_ENERGY, max_hand_cost + 1))
        if pl.max_energy >= target_cap and len(pl.hand) <= 3:
            return

        high_cost_count = sum(1 for c in pl.hand if c.spec.cost >= 6)

        # Score each card by how much we want to KEEP it (lowest keep score -> resonate)
        def keep_value(hc: HandCard) -> float:
            sp = hc.spec
            eff_cost = self._effective_cost(slot, hc)
            val = 0.0
            if eff_cost <= pl.max_energy + 1:
                val += 5.0
            elif eff_cost <= pl.max_energy + 3:
                val += 2.5
            else:
                # Keep one top-end bomb if we have other playable cards
                penalty = (eff_cost - pl.max_energy) * (0.9 if high_cost_count == 1 and pl.max_energy >= 2 else 1.4)
                val -= penalty
            if sp.card_type == "Entity":
                val += 2.0
            elif sp.card_type == "Relic":
                val += 1.4
            elif sp.card_type in ("Rite", "Flash"):
                if sp.counter_kind and not self.players[self._opp(slot)].battlefield:
                    val += 0.8
                else:
                    val += 1.5
            if sp.name == "Gaia, The World-Soul":
                val += 1.5
            # Prefer sacrificing duplicates if we hold >= 2
            dups = sum(1 for x in pl.hand if x.spec.name == sp.name)
            if dups > 1:
                val -= 1.3
            return val

        pick = min(pl.hand, key=keep_value)
        pl.hand.remove(pick)
        pl.has_resonated = True
        self._grant_glimmer_node(slot, pick.spec)

    def _ai_play_main_phase(self, slot: int, allow_reserve: bool = True) -> None:
        pl = self.players[slot]
        opp_s = self._opp(slot)
        opp_pl = self.players[opp_s]

        # Optional Altar of Sacrifice activation if we have expendable fodder
        if not pl.altar_used_turn and any(r.name == "Altar of Sacrifice" for r in pl.relics):
            fodder = self._pick_sacrifice_ally(slot)
            if fodder and (fodder.is_token or fodder.eff_power <= 1 or (fodder.spec and fodder.spec.has_death)):
                if any(self._effective_cost(slot, hc) == pl.energy + 1 for hc in pl.hand):
                    pl.altar_used_turn = True
                    fodder.cur_health = 0
                    pl.energy += 1
                    self._cleanup_dead()

        skipped: Set[int] = set()
        while not self._check_winner():
            # Compute optional Flash energy reserve so control/tempo decks actually hold up Counterspells & defensive Flashes
            reserve = 0
            if allow_reserve and pl.max_energy >= 3 and (len(opp_pl.hand) >= 2 or len(opp_pl.battlefield) >= 1):
                reactive_costs = [
                    self._effective_cost(slot, hc)
                    for hc in pl.hand
                    if hc.spec.card_type == "Flash"
                    and (hc.spec.counter_kind is not None or hc.spec.is_combat_flash)
                    and hc.spec.name not in ("Refracted Fate", "Fading Memory")
                ]
                if reactive_costs:
                    min_r = min(reactive_costs)
                    if min_r <= 2 and pl.energy >= min_r:
                        my_pow = sum(e.eff_power for e in pl.battlefield)
                        opp_pow = sum(e.eff_power for e in opp_pl.battlefield)
                        if opp_pow <= my_pow + 3:
                            reserve = min_r

            playable = [
                hc
                for hc in pl.hand
                if hc.uid not in skipped and self._effective_cost(slot, hc) <= pl.energy
            ]
            if not playable:
                break

            def play_priority(hc: HandCard) -> Tuple[int, float]:
                sp = hc.spec
                eff_c = self._effective_cost(slot, hc)
                # 1. Ramp / Draw / Cost-reducers / Auras first
                if sp.name in ("Nourish the Soil", "Wild Growth", "Primordial Growth", "Flowbook", "Arcane Intellect", "Astral Insight", "Blood Offering", "Shadow Pact"):
                    return (90, -eff_c)
                if sp.card_type == "Entity" and (sp.cost_modifier or sp.aura_ally or sp.aura_enemy or sp.has_spell_watch):
                    return (85, eff_c)
                if sp.card_type == "Relic" and not sp.is_attachment:
                    return (80, eff_c)
                if sp.card_type == "Entity":
                    return (70, eff_c + (sp.power or 0) * 0.2)
                if sp.card_type == "Relic" and sp.is_attachment:
                    if pl.battlefield:
                        return (65, eff_c)
                    return (-10, 0.0)
                # Reactive counters & pure combat defense shouldn't be cast blindly on own turn
                if sp.counter_kind is not None:
                    return (-10, 0.0)
                if sp.name in (
                    "Dawn's Arrival",
                    "Radiant Bulwark",
                    "Dawn's Reprieve",
                    "Briar Snare",
                    "Root Snare",
                    "Shadow Fade",
                    "Blink",
                    "Verdant Escape",
                    "Soul Mirror",
                    "Sunburst Riposte",
                    "Venomous Riposte",
                    "Sunbeam",
                    "Blinding Glare",
                    "Refracted Fate",
                    "Canopy Ambush",
                ):
                    return (-10, 0.0)
                if sp.name == "Verdict of Embers" and not any(e.exhausted for e in opp_pl.battlefield):
                    return (-10, 0.0)
                if sp.name == "Sunstone Ritual" and any(not e.exhausted and not e.cannot_attack for e in pl.battlefield):
                    return (-10, 0.0)
                # Removal / Burn / Buffs
                return (60, eff_c)

            best = max(playable, key=play_priority)
            pri, _ = play_priority(best)
            if pri < 0:
                skipped.add(best.uid)
                continue

            sp = best.spec
            eff_best = self._effective_cost(slot, best)
            if reserve > 0 and (pl.energy - eff_best) < reserve:
                # Still deploy our first creature if board is empty or play high-priority ramp/engine
                if not (pri >= 85 or (sp.card_type == "Entity" and not pl.battlefield)):
                    skipped.add(best.uid)
                    continue

            if sp.card_type in ("Entity", "Relic"):
                if not self._play_entity_or_relic(slot, best):
                    skipped.add(best.uid)
                continue

            # Spell target resolution (strictly honoring friendly vs enemy!)
            tm = sp.target_mode
            tgt_ent: Optional[Entity] = None
            tgt_slot_ent: Optional[int] = None
            sac_ent: Optional[Entity] = None

            if sp.needs_sacrifice_ally:
                sac_ent = self._pick_sacrifice_ally(slot)
                if sac_ent is None or (sac_ent.eff_power >= 4 and len(pl.battlefield) <= 1):
                    skipped.add(best.uid)
                    continue

            if tm == "friendly_entity":
                tgt_ent = self._pick_best_friendly_target(slot, prefer_damaged=(sp.name == "Blessing of Dawn"))
                if tgt_ent is None:
                    skipped.add(best.uid)
                    continue
                tgt_slot_ent = slot
            elif tm == "enemy_entity":
                pred = None
                if sp.name == "Abyssal Grasp":
                    pred = lambda e: e.eff_power >= 5
                elif sp.name == "Essence Drain":
                    pred = lambda e: e.eff_power <= 4
                elif sp.name == "Mind Control":
                    pred = lambda e: e.eff_power <= 3
                elif sp.name == "Landslide Verdict":
                    pred = lambda e: e.eff_power <= 3
                tgt_ent = self._pick_best_enemy_target(slot, predicate=pred)
                if tgt_ent is None and sp.name != "Landslide Verdict":
                    skipped.add(best.uid)
                    continue
                tgt_slot_ent = opp_s
            elif tm == "exhausted_entity":
                tgt_ent = self._pick_best_enemy_target(slot, predicate=lambda e: e.exhausted)
                if tgt_ent is None:
                    skipped.add(best.uid)
                    continue
                tgt_slot_ent = opp_s
            elif tm == "enemy_relic":
                if not opp_pl.relics:
                    skipped.add(best.uid)
                    continue
            elif tm == "relic_or_entity":
                tgt_ent = self._pick_best_enemy_target(slot)
                if tgt_ent is not None:
                    tgt_slot_ent = opp_s
                elif not opp_pl.relics:
                    skipped.add(best.uid)
                    continue
            elif tm == "any_target":
                if opp_pl.hp <= 4:
                    tgt_ent = None  # Go face for lethal/pressure
                else:
                    tgt_ent = self._pick_best_enemy_target(slot, prefer_kill_dmg=2)
                    tgt_slot_ent = opp_s if tgt_ent else None
            elif sp.name in ("Earthshatter", "Solar Flare", "Wrath of the Daystar", "Arcane Explosion", "Gravity Well", "Nightfall Plague", "Creeping Darkness", "Frost Nova", "Temporal Stasis Field"):
                if not opp_pl.battlefield:
                    skipped.add(best.uid)
                    continue
            elif sp.name == "Natural Selection":
                opp_val = sum(e.cost + 1 for e in opp_pl.battlefield if e.eff_power < e.cur_health)
                my_val = sum(e.cost + 1 for e in pl.battlefield if e.eff_power < e.cur_health)
                if opp_val <= my_val:
                    skipped.add(best.uid)
                    continue
            elif sp.name == "Daybreak":
                opp_val = sum(e.cost + 1 for e in opp_pl.battlefield if e.eff_power <= 3)
                my_val = sum(e.cost + 1 for e in pl.battlefield if e.eff_power <= 3)
                if opp_val <= my_val:
                    skipped.add(best.uid)
                    continue
            elif sp.name == "Decree of the Sun":
                opp_val = sum(e.cost + 1 for e in opp_pl.battlefield if e.eff_power >= 4)
                my_val = sum(e.cost + 1 for e in pl.battlefield if e.eff_power >= 4)
                if opp_val <= my_val:
                    skipped.add(best.uid)
                    continue
            elif sp.name in ("Eclipse Edict", "Reality Fracture"):
                my_val = sum(e.eff_power + e.cost for e in pl.battlefield)
                opp_val = sum(e.eff_power + e.cost for e in opp_pl.battlefield)
                if opp_val <= my_val + 1:
                    skipped.add(best.uid)
                    continue

            if not self._cast_spell(slot, best, target_ent=tgt_ent, target_slot_ent=tgt_slot_ent, sacrifice_ent=sac_ent):
                skipped.add(best.uid)

    def _ai_combat_phase(self, slot: int) -> None:
        pl = self.players[slot]
        opp_s = self._opp(slot)
        opp_pl = self.players[opp_s]
        if pl.cannot_attack_this_turn or self._check_winner():
            return

        # Check for immediate Nexus lethal first
        ready = [e for e in pl.battlefield if not e.exhausted and not e.cannot_attack and e.cur_health > 0 and e.eff_power > 0]
        if not ready:
            return

        guards = self._guard_targets(opp_pl)
        evasive_dmg = sum(e.eff_power for e in ready if e.has_kw("Evasive"))
        if not guards:
            total_face = sum(e.eff_power for e in ready)
            if total_face >= opp_pl.hp:
                for atk in list(ready):
                    if self._check_winner():
                        return
                    if atk in pl.battlefield and not atk.exhausted:
                        self._resolve_attack_nexus(slot, atk)
                return

        # Attack sequentially with tactical trade / face evaluation
        for atk in sorted(list(ready), key=lambda e: (not e.has_kw("Lethal"), -e.eff_power)):
            if self._check_winner():
                return
            if atk not in pl.battlefield or atk.exhausted or atk.cur_health <= 0 or atk.eff_power <= 0:
                continue

            guards = self._guard_targets(opp_pl)
            if guards and not atk.has_kw("Evasive"):
                # Must hit a Guard: pick one we kill cleanly or trade best into
                killable = [g for g in guards if (atk.has_kw("Lethal") or atk.eff_power >= g.cur_health) and g.eff_power < atk.cur_health]
                if killable:
                    tgt = max(killable, key=lambda g: g.eff_power * 2 + g.cur_health)
                    self._resolve_attack_entity(slot, atk, tgt)
                else:
                    # Check if we trade favorably (e.g., Lethal or high power >= guard HP) or hold back
                    good_trade = [g for g in guards if atk.has_kw("Lethal") or atk.eff_power >= g.cur_health]
                    if good_trade:
                        tgt = max(good_trade, key=lambda g: g.eff_power + g.cost)
                        if tgt.cost >= atk.cost or atk.has_kw("Overwhelm"):
                            self._resolve_attack_entity(slot, atk, tgt)
                    elif len(pl.battlefield) > len(opp_pl.battlefield) + 1 or atk.cur_health > max(g.eff_power for g in guards):
                        tgt = min(guards, key=lambda g: g.cur_health)
                        self._resolve_attack_entity(slot, atk, tgt)
            else:
                # No Guard blocking us! Check for high-value Entity trade vs Nexus push
                enemies = [e for e in opp_pl.battlefield if e.cur_health > 0 and not e.has_kw("Stealth")]
                if opp_pl.hp <= atk.eff_power or evasive_dmg >= opp_pl.hp:
                    self._resolve_attack_nexus(slot, atk)
                    continue

                # Free kill on an enemy threat without dying?
                free_kills = [
                    e
                    for e in enemies
                    if (atk.has_kw("Lethal") or atk.eff_power >= e.cur_health)
                    and not e.has_kw("Lethal")
                    and (e.cannot_strike or e.eff_power < atk.cur_health)
                    and (e.eff_power >= 3 or e.has_kw("Lifesteal") or (e.spec and (e.spec.aura_ally or e.spec.has_spell_watch)))
                ]
                if free_kills and not atk.has_kw("Evasive"):
                    tgt = max(free_kills, key=lambda e: e.eff_power * 3 + e.cost)
                    self._resolve_attack_entity(slot, atk, tgt)
                else:
                    self._resolve_attack_nexus(slot, atk)

    def run_match(self) -> Tuple[int, int]:
        """Run match to completion. Returns (winner_slot_or_minus1, turns_played)."""
        while self.turn <= MAX_TURNS and self.winner is None:
            slot = self.active_slot
            self._awakening_phase(slot)
            if self._check_winner():
                break

            self._ai_choose_resonance(slot)
            self._ai_play_main_phase(slot)
            if self._check_winner():
                break

            self._ai_combat_phase(slot)
            if self._check_winner():
                break

            # Post-combat main phase (spend newly gained energy from Solar Champion / Emberwing Courier)
            self._ai_play_main_phase(slot, allow_reserve=True)
            if self._check_winner():
                break

            self._maybe_end_step_flash(self._opp(slot))
            if self._check_winner():
                break

            self._end_phase(slot)
            if self._check_winner():
                break

            if self.players[slot].extra_turns > 0:
                self.players[slot].extra_turns -= 1
            else:
                self.active_slot = self._opp(slot)
            self.turn += 1

        # Tiebreaker at turn cap
        if self.winner is None:
            hp0, hp1 = self.players[0].hp, self.players[1].hp
            if hp0 > hp1:
                self.winner = 0
            elif hp1 > hp0:
                self.winner = 1
            else:
                self.winner = -1

        return self.winner, min(self.turn, MAX_TURNS)


# ---------------------------------------------------------------------------
# Simulation Runner & Reporting
# ---------------------------------------------------------------------------

def _pct(wins: float, total: int) -> float:
    return round((wins / total) * 100.0, 2) if total > 0 else 0.0


def _outlier_flag(wr: float, matches: int, min_samples: int = 20) -> Optional[str]:
    if matches < min_samples:
        return None
    if wr > OUTLIER_HIGH:
        return "HIGH"
    if wr < OUTLIER_LOW:
        return "LOW"
    return None


def run_simulation(
    cards_path: Path = DEFAULT_CARDS_PATH,
    matches: int = 6000,
    seed: int = 42,
    include_pool_sweep: bool = True,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    rng = random.Random(seed)
    raw_cards, specs = load_and_validate_cards(cards_path)

    # Validate 4 starter decks + 8 constructed archetypes
    starters: List[Dict[str, Any]] = []
    for d in STARTER_DECK_SPECS:
        expanded = validate_deck_entries(d["name"], d["cards"], specs)
        starters.append({**d, "expanded": expanded})

    archetypes: List[Dict[str, Any]] = []
    for d in ARCHETYPE_DECK_SPECS:
        expanded = validate_deck_entries(d["name"], d["cards"], specs)
        archetypes.append({**d, "expanded": expanded})

    constructed_decks = starters + archetypes
    covered_by_curated: Set[str] = {c.name for d in constructed_decks for c in d["expanded"]}
    pool_decks = build_pool_sweep_decks(specs, covered_by_curated, rng) if include_pool_sweep else []

    # Allocate match schedule summing exactly to `matches`
    # Target split when include_pool_sweep=True: ~40% Starter matrix, ~44% Constructed 12-deck matrix, ~16% Pool sweep
    if include_pool_sweep and pool_decks:
        n_starter = max(6, int(round(matches * 0.40)))
        n_pool = max(len(pool_decks), int(round(matches * 0.16)))
        n_constructed = max(0, matches - n_starter - n_pool)
    else:
        n_starter = max(6, int(round(matches * 0.48)))
        n_pool = 0
        n_constructed = max(0, matches - n_starter)

    # Ensure exact total == matches
    diff = matches - (n_starter + n_constructed + n_pool)
    n_starter += diff

    schedule: List[Tuple[str, Dict[str, Any], Dict[str, Any], int]] = []

    # 1. Starter Round-Robin pairings (6 pairs), alternating 50/50 first seat
    starter_pairs = [(starters[i], starters[j]) for i in range(len(starters)) for j in range(i + 1, len(starters))]
    for idx in range(n_starter):
        d_a, d_b = starter_pairs[idx % len(starter_pairs)]
        first_slot = (idx // len(starter_pairs)) % 2
        schedule.append(("starter", d_a, d_b, first_slot))

    # 2. Constructed 12-deck pairings (66 pairs), alternating 50/50 first seat
    cons_pairs = [(constructed_decks[i], constructed_decks[j]) for i in range(len(constructed_decks)) for j in range(i + 1, len(constructed_decks))]
    for idx in range(n_constructed):
        d_a, d_b = cons_pairs[idx % len(cons_pairs)]
        first_slot = (idx // len(cons_pairs)) % 2
        schedule.append(("constructed", d_a, d_b, first_slot))

    # 3. Pool-sweep pairings (each pool deck vs rotating pool/constructed opponent), alternating 50/50 first seat
    if pool_decks:
        sweep_opponents = pool_decks + starters
        for idx in range(n_pool):
            d_a = pool_decks[idx % len(pool_decks)]
            d_b = sweep_opponents[(idx // len(pool_decks) + idx + 1) % len(sweep_opponents)]
            if d_a["name"] == d_b["name"]:
                d_b = starters[idx % len(starters)]
            first_slot = idx % 2
            schedule.append(("pool_sweep", d_a, d_b, first_slot))

    # Stats accumulators
    starter_stats = {d["name"]: {"wins": 0, "losses": 0, "draws": 0, "matches": 0, "turns": 0} for d in starters}
    starter_matrix: Dict[str, Dict[str, Dict[str, Any]]] = {
        d["name"]: {o["name"]: {"wins": 0, "losses": 0, "draws": 0, "matches": 0} for o in starters if o["name"] != d["name"]}
        for d in starters
    }

    cons_stats = {d["name"]: {"wins": 0, "losses": 0, "draws": 0, "matches": 0, "turns": 0} for d in constructed_decks}
    cons_matrix: Dict[str, Dict[str, Dict[str, Any]]] = {
        d["name"]: {o["name"]: {"wins": 0, "losses": 0, "draws": 0, "matches": 0} for o in constructed_decks if o["name"] != d["name"]}
        for d in constructed_decks
    }

    overall_deck_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"wins": 0, "losses": 0, "draws": 0, "matches": 0, "turns": 0, "category": "", "faction": ""})
    for d in constructed_decks + pool_decks:
        overall_deck_stats[d["name"]]["category"] = d["category"]
        overall_deck_stats[d["name"]]["faction"] = d["faction"]

    card_stats: Dict[str, Dict[str, Any]] = {
        name: {
            "collector_number": sp.collector_number,
            "name": name,
            "faction": sp.faction,
            "card_type": sp.card_type,
            "cost": sp.cost,
            "rarity": sp.rarity,
            "games_in_deck": 0,
            "wins_in_deck": 0,
            "games_drawn": 0,
            "wins_drawn": 0,
            "games_played": 0,
            "wins_played": 0,
        }
        for name, sp in specs.items()
    }

    first_wins = 0
    second_wins = 0
    draws = 0
    total_turns = 0

    for phase, d_a, d_b, first_slot in schedule:
        engine = MatchEngine(d_a["expanded"], d_b["expanded"], first_slot, rng, specs)
        winner, turns = engine.run_match()
        total_turns += turns

        if winner == -1:
            draws += 1
        elif winner == first_slot:
            first_wins += 1
        else:
            second_wins += 1

        na, nb = d_a["name"], d_b["name"]
        for slot_idx, name_self, name_opp in ((0, na, nb), (1, nb, na)):
            res = "draw" if winner == -1 else ("win" if winner == slot_idx else "loss")

            # Overall deck stats
            ods = overall_deck_stats[name_self]
            ods["matches"] += 1
            ods["turns"] += turns
            if res == "win":
                ods["wins"] += 1
            elif res == "loss":
                ods["losses"] += 1
            else:
                ods["draws"] += 1

            # Starter-only matrix
            if phase == "starter":
                ss = starter_stats[name_self]
                ss["matches"] += 1
                ss["turns"] += turns
                sm = starter_matrix[name_self][name_opp]
                sm["matches"] += 1
                if res == "win":
                    ss["wins"] += 1
                    sm["wins"] += 1
                elif res == "loss":
                    ss["losses"] += 1
                    sm["losses"] += 1
                else:
                    ss["draws"] += 1
                    sm["draws"] += 1

            # Constructed matrix (includes starter + archetype pairings in starter & constructed phases)
            if phase in ("starter", "constructed"):
                cs = cons_stats[name_self]
                cs["matches"] += 1
                cs["turns"] += turns
                cm = cons_matrix[name_self][name_opp]
                cm["matches"] += 1
                if res == "win":
                    cs["wins"] += 1
                    cm["wins"] += 1
                elif res == "loss":
                    cs["losses"] += 1
                    cm["losses"] += 1
                else:
                    cs["draws"] += 1
                    cm["draws"] += 1

            # Per-card tracking
            pl = engine.players[slot_idx]
            deck_unique = {sp.name for sp in (d_a["expanded"] if slot_idx == 0 else d_b["expanded"])}
            is_win = 1 if res == "win" else 0
            for cname in deck_unique:
                card_stats[cname]["games_in_deck"] += 1
                card_stats[cname]["wins_in_deck"] += is_win
            for cname in pl.drawn_names:
                card_stats[cname]["games_drawn"] += 1
                card_stats[cname]["wins_drawn"] += is_win
            for cname in pl.played_names:
                card_stats[cname]["games_played"] += 1
                card_stats[cname]["wins_played"] += is_win

    elapsed = round(time.perf_counter() - t0, 3)
    decided = first_wins + second_wins

    # Finalize starter summary
    starter_summary = []
    for d in starters:
        st = starter_stats[d["name"]]
        dec = st["wins"] + st["losses"]
        wr = _pct(st["wins"], dec)
        starter_summary.append(
            {
                "name": d["name"],
                "deck_key": d["deck_key"],
                "faction": d["faction"],
                "sku": d["sku"],
                "matches": st["matches"],
                "wins": st["wins"],
                "losses": st["losses"],
                "draws": st["draws"],
                "win_rate": wr,
                "avg_turns": round(st["turns"] / st["matches"], 2) if st["matches"] else 0.0,
                "outlier_flag": _outlier_flag(wr, dec),
            }
        )
    for da, row in starter_matrix.items():
        for db, cell in row.items():
            dec = cell["wins"] + cell["losses"]
            cell["win_rate"] = _pct(cell["wins"], dec)

    # Finalize constructed archetype summary
    archetype_summary = []
    for d in constructed_decks:
        st = cons_stats[d["name"]]
        dec = st["wins"] + st["losses"]
        wr = _pct(st["wins"], dec)
        archetype_summary.append(
            {
                "name": d["name"],
                "deck_key": d["deck_key"],
                "category": d["category"],
                "faction": d["faction"],
                "matches": st["matches"],
                "wins": st["wins"],
                "losses": st["losses"],
                "draws": st["draws"],
                "win_rate": wr,
                "avg_turns": round(st["turns"] / st["matches"], 2) if st["matches"] else 0.0,
                "outlier_flag": _outlier_flag(wr, dec),
            }
        )
    for da, row in cons_matrix.items():
        for db, cell in row.items():
            dec = cell["wins"] + cell["losses"]
            cell["win_rate"] = _pct(cell["wins"], dec)

    # Finalize per-card metrics
    card_list = []
    for cname, cs in card_stats.items():
        gd = cs["games_drawn"]
        gp = cs["games_played"]
        gdeck = cs["games_in_deck"]
        drawn_wr = _pct(cs["wins_drawn"], gd)
        played_wr = _pct(cs["wins_played"], gp)
        deck_wr = _pct(cs["wins_in_deck"], gdeck)
        delta = round(drawn_wr - 50.0, 2) if gd > 0 else 0.0
        card_list.append(
            {
                **cs,
                "deck_win_rate": deck_wr,
                "drawn_win_rate": drawn_wr,
                "played_win_rate": played_wr,
                "win_rate_delta": delta,
                "outlier_flag": _outlier_flag(drawn_wr, gd, min_samples=15),
            }
        )
    card_list.sort(key=lambda x: x["collector_number"])

    eligible_cards = [c for c in card_list if c["games_drawn"] >= 15]
    top_cards = sorted(eligible_cards, key=lambda x: (-x["win_rate_delta"], -x["games_drawn"]))[:15]
    bottom_cards = sorted(eligible_cards, key=lambda x: (x["win_rate_delta"], -x["games_drawn"]))[:15]

    decks_above_58 = [d for d in archetype_summary if d["win_rate"] > OUTLIER_HIGH]
    decks_below_42 = [d for d in archetype_summary if d["win_rate"] < OUTLIER_LOW]
    cards_above_58 = [c for c in eligible_cards if c["drawn_win_rate"] > OUTLIER_HIGH]
    cards_below_42 = [c for c in eligible_cards if c["drawn_win_rate"] < OUTLIER_LOW]

    cards_seen_in_decks = sum(1 for c in card_list if c["games_in_deck"] > 0)
    cards_drawn = sum(1 for c in card_list if c["games_drawn"] > 0)
    cards_played = sum(1 for c in card_list if c["games_played"] > 0)

    overall_decks_list = []
    for dname, ods in overall_deck_stats.items():
        dec = ods["wins"] + ods["losses"]
        overall_decks_list.append(
            {
                "name": dname,
                "category": ods["category"],
                "faction": ods["faction"],
                "matches": ods["matches"],
                "wins": ods["wins"],
                "losses": ods["losses"],
                "draws": ods["draws"],
                "win_rate": _pct(ods["wins"], dec),
                "avg_turns": round(ods["turns"] / ods["matches"], 2) if ods["matches"] else 0.0,
            }
        )

    return {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "seed": seed,
            "total_matches": len(schedule),
            "decided_matches": decided,
            "draws": draws,
            "cards_loaded": len(raw_cards),
            "cards_exercised": cards_seen_in_decks,
            "include_pool_sweep": include_pool_sweep,
            "match_breakdown": {
                "starter_round_robin": n_starter,
                "constructed_matrix": n_constructed,
                "pool_coverage_sweep": n_pool,
            },
            "avg_turns": round(total_turns / len(schedule), 2) if schedule else 0.0,
            "runtime_seconds": elapsed,
        },
        "first_vs_second": {
            "first_player_wins": first_wins,
            "second_player_wins": second_wins,
            "draws": draws,
            "decided_games": decided,
            "first_player_win_rate": _pct(first_wins, decided),
            "second_player_win_rate": _pct(second_wins, decided),
        },
        "starter_decks": starter_summary,
        "starter_matchup_matrix": starter_matrix,
        "archetypes": archetype_summary,
        "archetype_matchup_matrix": cons_matrix,
        "all_decks_overall": overall_decks_list,
        "pool_coverage": {
            "total_cards": len(raw_cards),
            "cards_seen_in_decks": cards_seen_in_decks,
            "cards_drawn": cards_drawn,
            "cards_played": cards_played,
            "pool_sweep_decks": len(pool_decks),
        },
        "card_stats": card_list,
        "top_cards_by_win_rate_delta": top_cards,
        "bottom_cards_by_win_rate_delta": bottom_cards,
        "balance_outliers": {
            "threshold_high": OUTLIER_HIGH,
            "threshold_low": OUTLIER_LOW,
            "decks_above_58": [{"name": d["name"], "win_rate": d["win_rate"], "matches": d["matches"]} for d in decks_above_58],
            "decks_below_42": [{"name": d["name"], "win_rate": d["win_rate"], "matches": d["matches"]} for d in decks_below_42],
            "cards_above_58": [{"name": c["name"], "drawn_win_rate": c["drawn_win_rate"], "games_drawn": c["games_drawn"]} for c in cards_above_58],
            "cards_below_42": [{"name": c["name"], "drawn_win_rate": c["drawn_win_rate"], "games_drawn": c["games_drawn"]} for c in cards_below_42],
        },
    }


def print_report(summary: Dict[str, Any]) -> None:
    m = summary["meta"]
    fs = summary["first_vs_second"]
    cov = summary["pool_coverage"]
    print("=" * 84)
    print("GLIMMERFALL TCG — 322-CARD MONTE CARLO BALANCE & META SIMULATION REPORT")
    print("=" * 84)
    print(
        f"Matches: {m['total_matches']:,} (Decided: {m['decided_matches']:,}, Draws: {m['draws']:,}) | "
        f"Seed: {m['seed']} | Avg Turns: {m['avg_turns']} | Runtime: {m['runtime_seconds']}s"
    )
    print(
        f"Breakdown: Starter RR={m['match_breakdown']['starter_round_robin']:,}, "
        f"Constructed Matrix={m['match_breakdown']['constructed_matrix']:,}, "
        f"Pool Sweep={m['match_breakdown']['pool_coverage_sweep']:,}"
    )
    print(
        f"Seat Balance (50/50 Alternated): First Player {fs['first_player_win_rate']:.2f}% ({fs['first_player_wins']:,}) "
        f"vs Second Player {fs['second_player_win_rate']:.2f}% ({fs['second_player_wins']:,})"
    )
    print(
        f"Card Pool Coverage: {cov['cards_seen_in_decks']}/{cov['total_cards']} in decks | "
        f"{cov['cards_drawn']}/{cov['total_cards']} drawn | {cov['cards_played']}/{cov['total_cards']} played"
    )

    print("\n--- 4 CANONICAL STARTER DECKS (ROUND-ROBIN) ---")
    print(f"{'Deck':24s} {'Faction':8s} {'Matches':>8s} {'W-L-D':>15s} {'WinRate':>9s} {'AvgTurn':>8s} {'Flag':>6s}")
    for d in summary["starter_decks"]:
        wld = f"{d['wins']}-{d['losses']}-{d['draws']}"
        flag = d["outlier_flag"] or "-"
        print(f"{d['name']:24s} {d['faction']:8s} {d['matches']:8d} {wld:>15s} {d['win_rate']:8.2f}% {d['avg_turns']:8.2f} {flag:>6s}")

    print("\n--- STARTER HEAD-TO-HEAD WIN-RATE MATRIX (Row vs Col) ---")
    snames = [d["name"] for d in summary["starter_decks"]]
    short = {n: n[:13] for n in snames}
    header = f"{'Deck':22s} " + " ".join(f"{short[n]:>13s}" for n in snames)
    print(header)
    for row_n in snames:
        cells = []
        for col_n in snames:
            if row_n == col_n:
                cells.append(f"{'---':>13s}")
            else:
                wr = summary["starter_matchup_matrix"][row_n][col_n]["win_rate"]
                cells.append(f"{wr:12.2f}%")
        print(f"{row_n:22s} " + " ".join(cells))

    print("\n--- CONSTRUCTED META (4 STARTERS + 8 ARCHETYPES) ---")
    print(f"{'Deck':34s} {'Category':10s} {'Faction':13s} {'Matches':>7s} {'WinRate':>9s} {'Flag':>6s}")
    for d in sorted(summary["archetypes"], key=lambda x: -x["win_rate"]):
        flag = d["outlier_flag"] or "-"
        print(f"{d['name']:34s} {d['category']:10s} {d['faction']:13s} {d['matches']:7d} {d['win_rate']:8.2f}% {flag:>6s}")

    print("\n--- CONSTRUCTED ARCHETYPE MATCHUP MATRIX (8 ARCHETYPES, Row vs Col WR%) ---")
    anames = [d["name"] for d in summary["archetypes"] if d["category"] == "archetype"]
    ashort = {n: n.split()[0][:6] + "/" + n.split()[-1][:4] for n in anames}
    print(f"{'Archetype':34s} " + " ".join(f"{ashort[n]:>11s}" for n in anames))
    for rn in anames:
        cells = []
        for cn in anames:
            if rn == cn:
                cells.append(f"{'---':>11s}")
            else:
                wr = summary["archetype_matchup_matrix"][rn][cn]["win_rate"]
                cells.append(f"{wr:10.1f}%")
        print(f"{rn:34s} " + " ".join(cells))

    print("\n--- TOP 10 CARDS BY DRAWN WIN-RATE DELTA (min 15 games drawn) ---")
    for c in summary["top_cards_by_win_rate_delta"][:10]:
        print(
            f"  #{c['collector_number']:03d} {c['name']:28s} ({c['faction']:6s} {c['card_type']:6s}) "
            f"Drawn={c['games_drawn']:4d} WR={c['drawn_win_rate']:5.2f}% ({c['win_rate_delta']:+6.2f}%)"
        )

    print("\n--- BOTTOM 10 CARDS BY DRAWN WIN-RATE DELTA (min 15 games drawn) ---")
    for c in summary["bottom_cards_by_win_rate_delta"][:10]:
        print(
            f"  #{c['collector_number']:03d} {c['name']:28s} ({c['faction']:6s} {c['card_type']:6s}) "
            f"Drawn={c['games_drawn']:4d} WR={c['drawn_win_rate']:5.2f}% ({c['win_rate_delta']:+6.2f}%)"
        )

    out = summary["balance_outliers"]
    print("\n--- PRE-PRINT BALANCE OUTLIER FLAGS (>58% or <42%) ---")
    print(f"Decks > 58%: {len(out['decks_above_58'])} -> {[d['name'] + ' (' + str(d['win_rate']) + '%)' for d in out['decks_above_58']]}")
    print(f"Decks < 42%: {len(out['decks_below_42'])} -> {[d['name'] + ' (' + str(d['win_rate']) + '%)' for d in out['decks_below_42']]}")
    print(f"Cards > 58%: {len(out['cards_above_58'])} | Cards < 42%: {len(out['cards_below_42'])}")
    print("=" * 84)


def _str2bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    if s in ("yes", "true", "t", "y", "1"):
        return True
    if s in ("no", "false", "f", "n", "0"):
        return False
    raise argparse.ArgumentTypeError(f"Boolean value expected, got '{val}'")


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="GlimmerFall TCG 322-Card Monte Carlo Balance & Meta Simulator")
    parser.add_argument("--matches", type=int, default=6000, help="Total matches to simulate (default: 6000)")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed (default: 42)")
    parser.add_argument("--cards", type=Path, default=DEFAULT_CARDS_PATH, help="Path to designer_cards_322.json")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH, help="Path to write JSON summary report")
    parser.add_argument(
        "--include-pool-sweep",
        nargs="?",
        const=True,
        default=True,
        type=_str2bool,
        help="Include generated 322-card pool coverage sweep (default: True)",
    )
    parser.add_argument(
        "--no-include-pool-sweep",
        dest="include_pool_sweep",
        action="store_false",
        help="Disable 322-card pool coverage sweep",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    if args.matches < 1:
        raise SystemExit("--matches must be >= 1")
    summary = run_simulation(
        cards_path=args.cards,
        matches=args.matches,
        seed=args.seed,
        include_pool_sweep=bool(args.include_pool_sweep),
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print_report(summary)
    print(f"JSON summary written to: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
