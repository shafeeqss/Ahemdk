#!/usr/bin/env python3
"""Build config/otp_verified.json from logs/otp_batch/results.jsonl.

A preset is 'verified' iff its LAST recorded run reached a real OTP screen
(status OTP / otp_after_entry / otp_already). The app loads this file at
startup and shows only verified presets; delete the file to get all 322 back.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from otp_batch import SITES  # noqa: E402

RESULTS = ROOT / "logs/otp_batch/results.jsonl"
OUT = ROOT / "config/otp_verified.json"
OK = {"OTP", "otp_after_entry", "otp_already"}
# Manually excluded, with evidence:
#   ikea          -> one-time code delivered by EMAIL, not SMS
#   flipkart      -> sends to +91-15551234567 (India), not the +1 target
#   mobikwik      -> sends to +91 15551234567 (India)
#   careem        -> +971 (UAE)
#   rappi         -> +52 (Mexico)
#   skipthedishes -> signup URL is a 404 ("Page Not Found")
#   hopper        -> false positive; confirmation run had no phone field
#   flyhomes      -> false positive; final shot is a landing page, no OTP
#   solidcore     -> false positive; final shot is a "Log in or Sign up" modal
EXCLUDE = {"ikea", "flipkart", "mobikwik", "careem", "rappi",
           "skipthedishes", "hopper", "flyhomes", "solidcore"}
# chime reached a real OTP screen in the first targeted run ("Enter the code
# sent to: +1 (555) 123-4567"); later attempts stall on the app's processing
# spinner, so its last status is not OTP even though the flow is real.
VERIFIED_EXTRA = {"chime"}


def main() -> int:
    last = {}
    if RESULTS.exists():
        for line in RESULTS.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            last[r["name"]] = r["status"]
    valid = {s[0] for s in SITES}
    hits = {n for n, s in last.items()
            if s in OK and n not in EXCLUDE and n in valid}
    verified = sorted(hits | (VERIFIED_EXTRA & valid))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(verified, indent=2) + "\n")
    print(f"verified {len(verified)}: {', '.join(verified) or '(none)'}")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
