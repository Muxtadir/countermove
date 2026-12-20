"""Opt-in, real requests against the local server. No credentials needed by this client."""

import argparse
import sys

import httpx

from . import fixtures
from .groq import MODEL

BASE = "http://127.0.0.1:8765"
LIVE = f"/api/deal/{fixtures.DEAL_ID}/live"
APPROVAL = {"approved": True, "provider": "groq"}
TRAVEL = {
    "brand": "Juniper Rail",
    "creator": "Nina Park",
    "as_of": "2027-07-08",
    "turns": [
        {
            "speaker": "brand",
            "text": (
                "Hi Nina, we loved your overnight train diary. For our autumn routes, could you publish "
                "one video on September 10, 2027? The budget is $7,350 for that video. Our first choice "
                "is 55 days of travel exclusivity starting on launch day. We can accept a minimum of 24 days "
                "of travel exclusivity with the same fee and post date. Would that work for you?"
            ),
        }
    ],
    "booking": {
        "brand": "Harbor Compass",
        "category": "travel",
        "fee": 11250,
        "launch": "2027-10-14",
        "exclusivity_days": 0,
    },
}


def inspect(client, name, path, body, expected, fee, floor, requested):
    response = client.post(path, json=body)
    if response.status_code != 200:
        detail = response.json().get("detail")
        # Never emit upstream content, messages or credentials.
        print(
            name,
            response.status_code,
            detail if isinstance(detail, str) and detail.startswith("Groq") else "Request failed",
            flush=True,
        )
        return False
    data = response.json()
    info = data.get("inference")
    assert data["provider"] == "groq" and info and info["model"] == MODEL
    assert info["http_status"] == 200 and info["elapsed_ms"] > 0
    assert data["is_live"] is (not info["cached"])
    best = data["feasibility"]["best"]
    days = best["exclusivity_days"] if best else None
    print(
        name,
        info,
        "days",
        days,
        "fee",
        best["fee"] if best else None,
        "blocker",
        data["diagnosis"]["blocker"],
        "rejected",
        data["rejected_quotes"],
        flush=True,
    )
    assert days == expected and data["feasibility"]["min_days"] == floor
    assert data["feasibility"]["requested_days"] == requested
    assert data["diagnosis"]["evidence"] and not data["rejected_quotes"]
    assert data["draft"]["input_version"] == data["input_version"]
    text = data["draft"]["brand_facing_text"]
    if expected:
        assert info["ai_wording"] and best["fee"] == fee
        assert f"{expected} days" in text and f"${fee:,}" in text
        assert not any(
            secret in text for secret in ("Fieldwork", "18,000", "Harbor Compass", "11,250")
        )
    else:
        assert not text and not info["ai_wording"] and data["feasibility"]["suppress_draft"]
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--approve",
        action="store_true",
        required=True,
        help="Authorize the synthetic Maya, legal update and Juniper Rail messages for Groq inference.",
    )
    args = parser.parse_args()
    with httpx.Client(base_url=BASE, trust_env=False, timeout=60) as client:
        health = client.get("/api/health").json()
        if not args.approve or health["provider"] != "groq" or health["model"] != MODEL:
            sys.exit("Groq is not active. No model requests sent.")
        if not inspect(client, "Maya", LIVE, {**APPROVAL, "step": 3}, 45, 12000, 30, 90):
            return 1
        cached = client.post(LIVE, json={**APPROVAL, "step": 3}).json()
        assert cached["inference"]["cached"] and not cached["is_live"]
        print("Maya repeat was cached.", flush=True)
        moved = client.post(
            LIVE, json={**APPROVAL, "step": 3, "signed_launch": "2027-02-10"}
        ).json()
        assert (
            moved["inference"]["cached"] and moved["feasibility"]["best"]["exclusivity_days"] == 40
        )
        assert moved["input_version"] != cached["input_version"]
        print("Moved booking recalculated locally to 40 days.", flush=True)
        if not inspect(client, "Maya legal", LIVE, {**APPROVAL, "step": 4}, None, 12000, 90, 90):
            return 1
        if not inspect(
            client, "Juniper", "/api/analyze", {**TRAVEL, "consent": APPROVAL}, 34, 7350, 24, 55
        ):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
