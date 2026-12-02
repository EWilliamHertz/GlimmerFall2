"""Unit and integration tests for card_engine/meta_simulator.py.

Runnable via both:
  python3 -m unittest backend/tests/test_meta_simulator.py
and:
  pytest backend/tests/test_meta_simulator.py
"""

from __future__ import annotations

import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
CARD_ENGINE_DIR = REPO_ROOT / "card_engine"
if str(CARD_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(CARD_ENGINE_DIR))

import meta_simulator as ms  # noqa: E402


class TestMetaSimulatorCatalogAndDecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.raw_cards, cls.specs = ms.load_and_validate_cards(ms.DEFAULT_CARDS_PATH)

    def test_loads_and_validates_all_322_cards(self) -> None:
        self.assertEqual(len(self.raw_cards), 322)
        self.assertEqual(len(self.specs), 322)
        for name, spec in self.specs.items():
            self.assertTrue(spec.handled, f"Card '{name}' was not handled by compiler")
            self.assertNotIn("\u2019", spec.description)
        # Verify curly apostrophe normalization on known cards
        for cname in ("Ravenous Echo", "Chrono Shift", "Phasewing Drake"):
            self.assertIn(cname, self.specs)
            self.assertNotIn("\u2019", self.specs[cname].description)
        # Verify all 11 keywords exist across the 322-card pool
        seen_kws = {kw for sp in self.specs.values() for kw in sp.keywords}
        self.assertEqual(seen_kws, set(ms.ALL_KEYWORDS))

    def test_starter_decks_and_archetypes_are_legal_40_card_decks(self) -> None:
        self.assertEqual(len(ms.STARTER_DECK_SPECS), 4)
        self.assertEqual(len(ms.ARCHETYPE_DECK_SPECS), 8)
        for deck_spec in ms.STARTER_DECK_SPECS + ms.ARCHETYPE_DECK_SPECS:
            expanded = ms.validate_deck_entries(deck_spec["name"], deck_spec["cards"], self.specs)
            self.assertEqual(len(expanded), 40)
            counts = {}
            for sp in expanded:
                counts[sp.name] = counts.get(sp.name, 0) + 1
            self.assertTrue(all(1 <= c <= 3 for c in counts.values()))

    def test_pool_sweep_covers_all_322_cards(self) -> None:
        covered = set()
        for deck_spec in ms.STARTER_DECK_SPECS + ms.ARCHETYPE_DECK_SPECS:
            for sp in ms.validate_deck_entries(deck_spec["name"], deck_spec["cards"], self.specs):
                covered.add(sp.name)
        pool_decks = ms.build_pool_sweep_decks(self.specs, covered, random.Random(42))
        self.assertGreater(len(pool_decks), 0)
        for pd in pool_decks:
            self.assertEqual(len(pd["expanded"]), 40)
            for sp in pd["expanded"]:
                covered.add(sp.name)
        self.assertEqual(len(covered), 322)


class TestMetaSimulatorMechanics(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _, cls.specs = ms.load_and_validate_cards(ms.DEFAULT_CARDS_PATH)

    def _make_engine(self, seed: int = 7) -> ms.MatchEngine:
        d1 = ms.validate_deck_entries(ms.STARTER_DECK_SPECS[0]["name"], ms.STARTER_DECK_SPECS[0]["cards"], self.specs)
        d2 = ms.validate_deck_entries(ms.STARTER_DECK_SPECS[1]["name"], ms.STARTER_DECK_SPECS[1]["cards"], self.specs)
        eng = ms.MatchEngine(d1, d2, first_slot=0, rng=random.Random(seed), specs_by_name=self.specs)
        eng.players[0].battlefield.clear()
        eng.players[1].battlefield.clear()
        eng.players[0].hand.clear()
        eng.players[1].hand.clear()
        eng.players[0].relics.clear()
        eng.players[1].relics.clear()
        eng.players[0].energy = 10
        eng.players[0].max_energy = 10
        eng.players[1].energy = 10
        eng.players[1].max_energy = 10
        return eng

    def test_friendly_buff_never_targets_enemy(self) -> None:
        eng = self._make_engine()
        enemy_ent = ms.Entity(
            eng._next_uid(),
            self.specs["Void Stalker"],
            "Void Stalker",
            "Umbri",
            2,
            2,
            2,
            ("Lethal",),
        )
        eng.players[1].battlefield.append(enemy_ent)
        lion_sp = self.specs["Golden Lion"]
        eng.players[0].hand.append(ms.HandCard(eng._next_uid(), lion_sp))
        played = eng._play_entity_or_relic(0, eng.players[0].hand[0])
        self.assertTrue(played)
        # Enemy Void Stalker must NOT be buffed by Golden Lion's deploy trigger
        self.assertEqual(enemy_ent.eff_power, 2)
        self.assertEqual(enemy_ent.cur_health, 2)

    def test_shield_piercing_lifesteal_overwhelm_and_stealth(self) -> None:
        eng = self._make_engine()
        # Shield absorbs first damage instance from normal attacker
        shielded = ms.Entity(eng._next_uid(), self.specs["Forest Burrower"], "Forest Burrower", "Terra", 1, 2, 1, ("Shield",))
        normal_atk = ms.Entity(eng._next_uid(), self.specs["Solari Vanguard"], "Solari Vanguard", "Solari", 1, 2, 1, ())
        eng.players[1].battlefield.append(shielded)
        eng.players[0].battlefield.append(normal_atk)
        eng._resolve_attack_entity(0, normal_atk, shielded)
        self.assertIn(shielded, eng.players[1].battlefield)
        self.assertFalse(shielded.has_kw("Shield"))

        # Piercing ignores Shield & damage reduction
        shielded2 = ms.Entity(eng._next_uid(), self.specs["Forest Burrower"], "Forest Burrower", "Terra", 1, 2, 1, ("Shield",))
        piercing_atk = ms.Entity(eng._next_uid(), self.specs["Duskveil Executioner"], "Duskveil Executioner", "Umbri", 3, 4, 2, ("Piercing",))
        eng.players[1].battlefield.append(shielded2)
        eng.players[0].battlefield.append(piercing_atk)
        eng._resolve_attack_entity(0, piercing_atk, shielded2)
        self.assertNotIn(shielded2, eng.players[1].battlefield)

        # Lifesteal heals Nexus & Overwhelm spills excess damage
        eng.players[0].hp = 20
        eng.players[1].hp = 30
        chump = ms.Entity(eng._next_uid(), self.specs["Sapling Defender"], "Sapling Defender", "Terra", 1, 0, 2, ("Guard",))
        chump.cannot_strike = True
        overwhelm_ls = ms.Entity(eng._next_uid(), self.specs["Sunfire Colossus"], "Sunfire Colossus", "Solari", 5, 6, 6, ("Overwhelm", "Lifesteal"))
        eng.players[1].battlefield.append(chump)
        eng.players[0].battlefield.append(overwhelm_ls)
        eng._resolve_attack_entity(0, overwhelm_ls, chump)
        self.assertEqual(eng.players[1].hp, 26)  # 6 - 2 = 4 spill damage
        self.assertEqual(eng.players[0].hp, 26)  # healed 2 (to chump) + 4 (spill) = 6

        # Stealth blocks targeting and breaks on attack
        stealthed = ms.Entity(eng._next_uid(), self.specs["Umbral Assassin"], "Umbral Assassin", "Umbri", 3, 4, 2, ("Stealth",))
        eng.players[1].battlefield.append(stealthed)
        self.assertNotIn(stealthed, eng._targetable_enemies(0))
        eng._resolve_attack_nexus(1, stealthed)
        self.assertFalse(stealthed.has_kw("Stealth"))
        self.assertIn(stealthed, eng._targetable_enemies(0))

    def test_echo_spellshield_and_counterspell(self) -> None:
        eng = self._make_engine()
        sovereign = ms.Entity(eng._next_uid(), self.specs["Starlight Sovereign"], "Starlight Sovereign", "Aether", 5, 4, 6, ("Spellshield",))
        eng.players[1].battlefield.append(sovereign)
        bolt = ms.HandCard(eng._next_uid(), self.specs["Mana Bolt"])
        eng.players[0].hand.append(bolt)
        eng._cast_spell(0, bolt, target_ent=sovereign, target_slot_ent=1)
        # Spellshield absorbs Mana Bolt, Echo returns Mana Bolt costing +1 (cost 2)
        self.assertFalse(sovereign.has_kw("Spellshield"))
        self.assertEqual(sovereign.cur_health, 6)
        self.assertTrue(any(c.spec.name == "Mana Bolt" and c.echo_bump == 1 for c in eng.players[0].hand))

        # Counterspell cancels enemy spell when defender has open Energy
        eng.players[1].hand.append(ms.HandCard(eng._next_uid(), self.specs["Counterspell"]))
        flare = ms.HandCard(eng._next_uid(), self.specs["Solar Flare"])
        eng.players[0].hand.append(flare)
        eng._cast_spell(0, flare)
        # Solar Flare should have been cancelled before hitting Starlight Sovereign
        self.assertEqual(sovereign.cur_health, 6)


class TestMetaSimulatorDeterminismAndCLI(unittest.TestCase):
    def test_deterministic_seed_reproducibility(self) -> None:
        s1 = ms.run_simulation(ms.DEFAULT_CARDS_PATH, matches=160, seed=77, include_pool_sweep=True)
        s2 = ms.run_simulation(ms.DEFAULT_CARDS_PATH, matches=160, seed=77, include_pool_sweep=True)
        self.assertEqual(s1["first_vs_second"], s2["first_vs_second"])
        self.assertEqual(
            [(d["name"], d["wins"], d["losses"], d["draws"]) for d in s1["starter_decks"]],
            [(d["name"], d["wins"], d["losses"], d["draws"]) for d in s2["starter_decks"]],
        )
        self.assertEqual(
            [(d["name"], d["wins"], d["losses"], d["draws"]) for d in s1["archetypes"]],
            [(d["name"], d["wins"], d["losses"], d["draws"]) for d in s2["archetypes"]],
        )

    def test_cli_runs_5000_matches_cleanly_with_valid_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "sim_out.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(CARD_ENGINE_DIR / "meta_simulator.py"),
                    "--matches",
                    "5000",
                    "--seed",
                    "42",
                    "--cards",
                    str(ms.DEFAULT_CARDS_PATH),
                    "--out",
                    str(out_path),
                    "--include-pool-sweep",
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(proc.returncode, 0, msg=f"STDERR:\n{proc.stderr}\nSTDOUT:\n{proc.stdout}")
            self.assertTrue(out_path.exists())
            data = json.loads(out_path.read_text(encoding="utf-8"))

            self.assertEqual(data["meta"]["total_matches"], 5000)
            self.assertEqual(data["meta"]["cards_loaded"], 322)
            self.assertEqual(data["meta"]["cards_exercised"], 322)
            self.assertGreater(data["meta"]["avg_turns"], 2.0)

            fs = data["first_vs_second"]
            self.assertEqual(fs["first_player_wins"] + fs["second_player_wins"], fs["decided_games"])
            self.assertEqual(fs["decided_games"] + fs["draws"], 5000)
            self.assertGreater(fs["first_player_win_rate"], 0.0)
            self.assertLess(fs["first_player_win_rate"], 100.0)

            # Check starter decks (sum of starter wins + losses/2 == starter matches * 2 / 2)
            self.assertEqual(len(data["starter_decks"]), 4)
            total_starter_wins = sum(d["wins"] for d in data["starter_decks"])
            total_starter_losses = sum(d["losses"] for d in data["starter_decks"])
            self.assertEqual(total_starter_wins, total_starter_losses)
            for d in data["starter_decks"]:
                self.assertGreater(d["win_rate"], 0.0)
                self.assertLess(d["win_rate"], 100.0)

            # Check all 12 constructed decks (4 starters + 8 archetypes)
            self.assertEqual(len(data["archetypes"]), 12)
            for d in data["archetypes"]:
                self.assertGreater(d["win_rate"], 0.0)
                self.assertLess(d["win_rate"], 100.0)

            # Check all 322 cards tracked
            self.assertEqual(len(data["card_stats"]), 322)
            self.assertEqual(data["pool_coverage"]["cards_seen_in_decks"], 322)
            self.assertGreater(data["pool_coverage"]["cards_drawn"], 300)


if __name__ == "__main__":
    unittest.main()
