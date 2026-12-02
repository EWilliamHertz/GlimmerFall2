"""
Physical-to-Digital Booster & Starter Deck Redemption Engine
for www.glimmerfalltcg.com (/redeem) + Collector Waitlist helpers.
"""

import hashlib
import re
import secrets
from typing import Any, Dict, List, Tuple

# Unambiguous uppercase alphanumeric alphabet (excludes 0/O, 1/I/L)
CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"

PRODUCT_TIERS: Dict[str, Dict[str, Any]] = {
    "awakening_booster": {
        "prefix": "AWK",
        "label": "Awakening Booster Pack",
        "digital_packs": 1,
        "glimmer": 100,
        "badges": ["First Edition Founder"],
        "sleeves": [],
        "cosmetics": ["founder_emblem"],
    },
    "starter_deck": {
        "prefix": "STR",
        "label": "Awakening Starter Deck",
        "digital_packs": 3,
        "glimmer": 300,
        "badges": ["First Edition Founder"],
        "sleeves": ["solari_sunburst"],
        "cosmetics": ["founder_emblem", "founder_aura"],
    },
    "founder_box": {
        "prefix": "FND",
        "label": "Founder Collector Box (30-Pack)",
        "digital_packs": 15,
        "glimmer": 1500,
        "badges": ["First Edition Founder", "Box Founder"],
        "sleeves": ["solari_sunburst"],
        "cosmetics": ["founder_emblem", "founder_aura", "emberwing_crest"],
    },
}

PRINT_RUN_GOAL_BOXES = 300


def normalize_code(raw: str) -> str:
    """Normalize user or QR-scanned code to GF-XXX-XXXX-XXXX format."""
    cleaned = re.sub(r"[^A-Za-z0-9]", "", (raw or "").strip().upper())
    # If full URL was scanned (e.g. https://www.glimmerfalltcg.com/redeem?code=GF-...)
    if "CODE=" in (raw or "").upper():
        m = re.search(r"[?&]code=([A-Za-z0-9-]+)", raw, re.IGNORECASE)
        if m:
            cleaned = re.sub(r"[^A-Za-z0-9]", "", m.group(1).upper())
    if len(cleaned) == 13 and cleaned.startswith("GF"):
        return f"{cleaned[:2]}-{cleaned[2:5]}-{cleaned[5:9]}-{cleaned[9:13]}"
    return (raw or "").strip().upper()


def hash_code(normalized_code: str) -> str:
    return hashlib.sha256(normalized_code.encode("utf-8")).hexdigest()


def _checksum_char(body: str) -> str:
    total = sum((idx + 1) * CODE_ALPHABET.index(ch) for idx, ch in enumerate(body) if ch in CODE_ALPHABET)
    return CODE_ALPHABET[total % len(CODE_ALPHABET)]


def generate_single_code(product_type: str) -> Tuple[str, str]:
    tier = PRODUCT_TIERS.get(product_type)
    if not tier:
        raise ValueError(f"Unsupported product_type: {product_type}")
    prefix = tier["prefix"]
    rand_part = "".join(secrets.choice(CODE_ALPHABET) for _ in range(7))
    check = _checksum_char(prefix + rand_part)
    segment_a = rand_part[:4]
    segment_b = rand_part[4:] + check
    code = f"GF-{prefix}-{segment_a}-{segment_b}"
    return code, hash_code(code)


def generate_batch_codes(product_type: str, quantity: int) -> List[Dict[str, str]]:
    if quantity < 1 or quantity > 1000:
        raise ValueError("Batch quantity must be between 1 and 1000.")
    seen = set()
    out: List[Dict[str, str]] = []
    while len(out) < quantity:
        code, chash = generate_single_code(product_type)
        if chash in seen:
            continue
        seen.add(chash)
        out.append(
            {
                "code": code,
                "code_hash": chash,
                "code_prefix": code[:7],
                "qr_url": f"https://www.glimmerfalltcg.com/redeem?code={code}",
            }
        )
    return out


def validate_email(email: str) -> str:
    clean = (email or "").strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", clean) or len(clean) > 180:
        raise ValueError("Please enter a valid email address.")
    return clean
