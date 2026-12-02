import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import redemption as rd


def test_generate_and_normalize_codes():
    batch = rd.generate_batch_codes("founder_box", 15)
    assert len(batch) == 15
    hashes = {b["code_hash"] for b in batch}
    assert len(hashes) == 15

    sample = batch[0]["code"]
    assert sample.startswith("GF-FND-")
    # Plain lowercase without dashes normalizes back to exact code
    raw_no_dash = sample.replace("-", "").lower()
    assert rd.normalize_code(raw_no_dash) == sample
    # Full QR URL normalizes back to exact code
    assert rd.normalize_code(batch[0]["qr_url"]) == sample


def test_validate_email():
    assert rd.validate_email("  Collector@Example.COM ") == "collector@example.com"
    try:
        rd.validate_email("not-an-email")
        assert False, "Expected ValueError"
    except ValueError:
        pass
