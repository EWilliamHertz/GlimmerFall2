import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import glimmer_pass as gp


def test_hmac_signing_deterministic():
    os.environ["GLIMMERFALL_SSO_SECRET"] = "test-secret-123"
    sig1 = gp.sign_payload({"accountId": "acc_1", "questId": "tcg_arena_win", "sourceWorld": "tcg"})
    sig2 = gp.sign_payload({"accountId": "acc_1", "questId": "tcg_arena_win", "sourceWorld": "tcg"})
    assert sig1 == sig2
    assert len(sig1) == 64


def test_valid_sleeves_contains_solari():
    assert "default" in gp.VALID_SLEEVES
    assert "solari_sunburst" in gp.VALID_SLEEVES
