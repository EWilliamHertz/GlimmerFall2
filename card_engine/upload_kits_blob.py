#!/usr/bin/env python3
"""
Uploads the 3 generated English-only Launch & Business Kit `.docx` files in `/kits/`
to Vercel Blob (`https://blob.vercel-storage.com/glimmerfall/kits/<filename>`),
verifies HTTP 200 + OOXML integrity on each public download URL, and writes
`kits/blob_urls.json`.

Token lookup order:
  1. Environment variables (`TCG_BLOB_READ_WRITE_TOKEN`, `BLOB_READ_WRITE_TOKEN`)
  2. Fallback parser for `/home/ewilliamhe/.env.txt`
Secret values are NEVER printed or logged.
"""

import datetime
import hashlib
import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests

ENGINE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ENGINE_DIR.parent
KITS_DIR = PROJECT_ROOT / "kits"
ENV_FALLBACK_PATH = Path("/home/ewilliamhe/.env.txt")
OUT_MANIFEST = KITS_DIR / "blob_urls.json"

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PREFERRED_STORE_HOST = "wqnuijtdmorxprhl.public.blob.vercel-storage.com"

KIT_FILES = [
    ("press_kit", "GlimmerFall_Press_Kit_OnePager.docx"),
    ("lgs_wholesale_kit", "GlimmerFall_LGS_Wholesale_Pitch_Kit.docx"),
    ("kickstarter_blueprint", "GlimmerFall_Kickstarter_Campaign_Blueprint.docx"),
]


def _load_env_file(path: Path) -> Dict[str, str]:
    env: Dict[str, str] = {}
    if not path.exists():
        return env
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def get_candidate_tokens() -> List[Tuple[str, str]]:
    """Return list of (key_name, token_value) preferring TCG_BLOB_READ_WRITE_TOKEN."""
    file_env = _load_env_file(ENV_FALLBACK_PATH)
    candidates: List[Tuple[str, str]] = []
    seen_values = set()
    for key in ("TCG_BLOB_READ_WRITE_TOKEN", "BLOB_READ_WRITE_TOKEN"):
        val = (os.environ.get(key) or file_env.get(key) or "").strip()
        if val and val not in seen_values:
            candidates.append((key, val))
            seen_values.add(val)
    return candidates


def put_blob(pathname: str, data: bytes, token: str) -> Dict:
    endpoint = f"https://blob.vercel-storage.com/{pathname}"
    headers = {
        "Authorization": f"Bearer {token}",
        "x-api-version": "7",
        "content-type": DOCX_MIME,
        "x-add-random-suffix": "0",
        "x-allow-overwrite": "1",
    }
    resp = requests.put(endpoint, headers=headers, data=data, timeout=45)
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Upload failed ({resp.status_code}) for {pathname}: {resp.text[:300]}")
    payload = resp.json()
    if "url" not in payload:
        raise RuntimeError(f"Missing 'url' in Vercel Blob response for {pathname}")
    return payload


def select_active_token(candidates: List[Tuple[str, str]], probe_key: str, probe_filename: str, probe_bytes: bytes) -> Tuple[str, str, Dict]:
    """
    Pick the token that targets the active TCG Blob store (`wqnuijtdmorxprhl...`)
    and yields a live HTTP 200 public URL.
    """
    if not candidates:
        raise RuntimeError("No BLOB_READ_WRITE_TOKEN or TCG_BLOB_READ_WRITE_TOKEN found in env or /home/ewilliamhe/.env.txt")

    fallback_result: Optional[Tuple[str, str, Dict]] = None
    last_err: Optional[Exception] = None

    for key_name, token in candidates:
        pathname = f"glimmerfall/kits/{probe_filename}"
        try:
            payload = put_blob(pathname, probe_bytes, token)
            url = payload["url"]
            head = requests.head(url, timeout=20, allow_redirects=True)
            if head.status_code == 200:
                if PREFERRED_STORE_HOST in url:
                    return key_name, token, payload
                if fallback_result is None:
                    fallback_result = (key_name, token, payload)
        except Exception as exc:  # noqa: BLE001
            last_err = exc

    if fallback_result is not None:
        return fallback_result
    raise RuntimeError(f"All candidate Blob tokens failed probe upload for {probe_key}: {last_err}")


def verify_public_docx_url(url: str, expected_size: int, expected_sha256: str):
    head_resp = requests.head(url, timeout=20, allow_redirects=True)
    if head_resp.status_code != 200:
        raise RuntimeError(f"HEAD {url} returned HTTP {head_resp.status_code}")

    get_resp = requests.get(url, timeout=30, allow_redirects=True)
    if get_resp.status_code != 200:
        raise RuntimeError(f"GET {url} returned HTTP {get_resp.status_code}")

    content = get_resp.content
    if len(content) != expected_size:
        raise RuntimeError(f"Size mismatch for {url}: expected {expected_size}, got {len(content)}")
    if content[:4] != b"PK\x03\x04":
        raise RuntimeError(f"Invalid OOXML/ZIP header from {url}")
    actual_sha = hashlib.sha256(content).hexdigest()
    if actual_sha != expected_sha256:
        raise RuntimeError(f"SHA-256 mismatch for {url}")


def main():
    candidates = get_candidate_tokens()
    manifest: Dict[str, Dict] = {}

    first_key, first_filename = KIT_FILES[0]
    first_path = KITS_DIR / first_filename
    if not first_path.exists():
        raise FileNotFoundError(f"Missing kit file: {first_path}. Run generate_launch_kits_docx.py first.")
    first_bytes = first_path.read_bytes()

    chosen_key_name, chosen_token, first_payload = select_active_token(
        candidates, first_key, first_filename, first_bytes
    )
    print(f"[BLOB] Active token key selected: {chosen_key_name}")

    for idx, (kit_key, filename) in enumerate(KIT_FILES):
        fpath = KITS_DIR / filename
        if not fpath.exists():
            raise FileNotFoundError(f"Missing kit file: {fpath}")
        data = fpath.read_bytes()
        sha256 = hashlib.sha256(data).hexdigest()
        size_bytes = len(data)

        if idx == 0:
            payload = first_payload
        else:
            payload = put_blob(f"glimmerfall/kits/{filename}", data, chosen_token)

        public_url = payload["url"]
        verify_public_docx_url(public_url, size_bytes, sha256)

        manifest[kit_key] = {
            "filename": filename,
            "url": public_url,
            "size_bytes": size_bytes,
            "sha256": sha256,
            "uploaded_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
        }
        print(f"[BLOB OK 200] {filename} -> {public_url} ({size_bytes:,} bytes)")

    OUT_MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[MANIFEST] Wrote {OUT_MANIFEST}")


if __name__ == "__main__":
    main()
