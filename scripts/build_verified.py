#!/usr/bin/env python3
"""Build config/otp_verified.json — the working presets (default 150).

Definition of "working" (user's criterion: "if it sends a message via SMS
its good"): the site accepted the test phone number and either reached a
confirmation/OTP screen (SMS_LIKELY) or submitted the form with a phone
(FORM_SUBMITTED). The user's own known-good examples — milanlaser and
homie — are FORM_SUBMITTED and delivered real SMS to the phone, so
FORM_SUBMITTED counts.

Ranking (evidence strength for "sends an SMS"):
  1. SMS_LIKELY [sms]        page text says the code went to the phone
  2. SMS_LIKELY [code]       confirmation screen, channel unclear
  3. FORM_SUBMITTED           phone filled + form submitted
  4. SMS_LIKELY [email]      code went to email (not SMS)
  5. SMS_LIKELY [ambiguous]  captcha / class / access code

EXCLUDE (from otp_curate.py, with evidence) is respected: sites that send
to a non-US number (flipkart/mobikwik +91, careem +971, rappi +52) or
are screenshot-confirmed false positives (flyhomes, solidcore, hopper).

Usage:
  python3 scripts/build_verified.py          # print the ranked list
  python3 scripts/build_verified.py --write  # write config/otp_verified.json
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from otp_batch import SITES  # noqa: E402
from classify_sites import merge_results, classify  # noqa: E402

TARGET = 150

# Manually excluded, with evidence (carried from otp_curate.py):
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

# User-confirmed working (delivered real SMS to the phone) — pinned first.
USER_CONFIRMED = {"milanlaser", "homie"}
# chime reached a real OTP screen ("Enter the code sent to: +1 (555) 123-4567")
# in a targeted run; later attempts stall on a spinner, so its last status is
# not OTP even though the flow is real.
VERIFIED_EXTRA = {"chime"}
# bojangles: batch row is submitted_no_otp (the walker filled the wrong input
# first), but a targeted probe (scripts/probe_bojangles.py) reached the real
# code screen: "Enter the 6-digit code sent to +15551234567" with six OTP
# inputs. Counts as OTP-screen evidence like chime.
VERIFIED_EXTRA.add("bojangles")
# Re-probe (2026-12-10) confirmed phone/code screens showing the target number
# or an explicit "text/phone" channel: step-bank, tinder, lyft, mapquest,
# public. Pin them to the front of the deliverable.
VERIFIED_EXTRA.update({"step-bank", "tinder", "lyft", "mapquest", "public"})

# Tier order for the "working" ranking.
TIER_ORDER = {"sms": 0, "code": 1, "form": 2, "email": 3, "ambiguous": 4}


def tier_of(name, row):
    """Return (tier, kind) for a result row."""
    if name in USER_CONFIRMED or name in VERIFIED_EXTRA:
        return -1, "user"
    cat, kind = classify(row)
    if cat == "SMS_LIKELY":
        return TIER_ORDER.get(kind, 4), kind
    if cat == "FORM_SUBMITTED":
        return 2, "form"
    return None, cat  # NO_PHONE / ERROR -> not working


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true",
                    help="write config/otp_verified.json")
    ap.add_argument("--target", type=int, default=TARGET,
                    help="number of working presets to keep (default 150)")
    ap.add_argument("--all", action="store_true",
                    help="list every working site, not just the top --target")
    args = ap.parse_args()

    merged, files = merge_results()
    url_by_name = {n: u for n, u in SITES}

    working = []
    for name in sorted(merged):
        row = merged[name]
        if name not in url_by_name:
            continue  # not a preset
        if name in EXCLUDE:
            continue  # non-US number or screenshot-confirmed false positive
        tier, kind = tier_of(name, row)
        if tier is None:
            continue
        working.append((tier, kind, name))

    # Sort: tier first, then user-confirmed, then alphabetical by name.
    working.sort(key=lambda t: (t[0], t[2]))

    print(f"# merged {len(merged)} named results from {len(files)} files")
    print(f"# working (SMS-capable) sites: {len(working)}")
    from collections import Counter
    c = Counter(k for _, k, _ in working)
    for k in ("user", "sms", "code", "form", "email", "ambiguous"):
        if c.get(k):
            print(f"#   {k}: {c[k]}")

    show = working if args.all else working[:args.target]
    print(f"\n=== working presets ({len(show)}) ===")
    for tier, kind, name in show:
        print(f"  {name:24s} [{kind}] {url_by_name.get(name, '')}")

    if args.write:
        names = [name for _, _, name in show]
        out = ROOT / "config/otp_verified.json"
        out.write_text(json.dumps(names, indent=2) + "\n")
        print(f"\n# wrote {len(names)} to {out}")


if __name__ == "__main__":
    main()