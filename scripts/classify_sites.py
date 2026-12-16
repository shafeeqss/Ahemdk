#!/usr/bin/env python3
"""Classify every candidate site by HTML inspection and emit a filterable list.

This is the "automatic program" the user asked for: it reads every run's
results.jsonl, merges them (best evidence wins per site), and classifies each
site using HTML signals only (page_text / code_input) -- no screenshots.
Screenshots stay available as a fallback for ambiguous sites.

Categories:
  SMS_LIKELY      reached a confirmation/OTP screen (thinks it can send SMS)
  FORM_SUBMITTED  filled + submitted, no OTP screen detected
  NO_PHONE        no phone field found on any reachable screen
  ERROR           goto/fill failed
  UNSCANNED       in SITES but no result row anywhere

Usage:
  python3 scripts/classify_sites.py            # print grouped list + coverage
  python3 scripts/classify_sites.py --json     # also write config/otp_candidates.json
"""
import argparse
import glob
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from otp_batch import SITES  # noqa: E402

# A confirmation/OTP screen: the site is asking for a code it sent.
CODE_RE = re.compile(
    r"enter[^.]{0,40}code|verification code|one[- ]time|"
    r"we sent[^.]{0,40}code|code was sent|sent to[^.]{0,40}code|"
    r"type the code|enter the code|resend code|didn't get[^.]{0,30}code|"
    r"\botp\b|passcode|security code|confirmation code", re.I)
# SMS-specific hints (the code went to a phone, not email).
SMS_HINT_RE = re.compile(r"\bsms\b|text message|texted|sent to \+1|"
                         r"15551234567|your phone", re.I)
# Ambiguous "code" that is not an SMS OTP: captcha / class / access codes /
# location search ("zip code", "postal code").
AMBIG_RE = re.compile(r"code shown|class code|access code|group id|"
                      r"promo code|coupon code|discount code|referral code|"
                      r"enter below code|above text box|code below|"
                      r"enter the code below|type the code below|"
                      r"zip code|postal code|area code", re.I)
# Email-delivered code (confirmation screen, but to email not SMS).
EMAIL_HINT_RE = re.compile(r"sent to [^ ]*@|@example\.com|check your (email|inbox)|"
                           r"email address|verify your email", re.I)

OK_STATUS = {"OTP", "otp_after_entry", "otp_already"}

# Status strength for best-evidence merging. A transient failure in a later run
# (captcha, cookie wall, SSL blip) must not drop a site that proved it can send
# in an earlier one, so the strongest status ever observed wins; ties break by
# newest run.
STATUS_RANK = {"OTP": 5, "otp_after_entry": 5, "otp_after_click": 5,
               "otp_already": 5, "submitted_no_otp": 3,
               "no_phone_field": 1, "error": 0, "fill_failed": 0}


def signal_excerpt(page_text):
    """Pull the confirmation sentence out of page_text for human filtering."""
    if not page_text:
        return ""
    m = CODE_RE.search(page_text)
    if not m:
        return ""
    start = max(0, m.start() - 20)
    return page_text[start:m.end() + 40].replace("\n", " ").strip()[:100]


def classify(row):
    """Return (category, kind) for one result row, using HTML signals only."""
    status = row.get("status", "")
    pt = row.get("page_text") or ""
    code_input = bool(row.get("code_input"))
    has_code = bool(CODE_RE.search(pt)) or code_input

    if status in OK_STATUS or has_code:
        # Reached a confirmation screen. Sub-classify the delivery channel.
        if AMBIG_RE.search(pt):
            kind = "ambiguous"      # captcha / class / access code
        elif SMS_HINT_RE.search(pt):
            kind = "sms"            # code went to the phone
        elif EMAIL_HINT_RE.search(pt):
            kind = "email"          # code went to email
        else:
            kind = "code"           # confirmation screen, channel unclear
        return "SMS_LIKELY", kind
    if status == "submitted_no_otp":
        return "FORM_SUBMITTED", ""
    if status == "no_phone_field":
        return "NO_PHONE", ""
    return "ERROR", ""


def merge_results():
    """Merge every results.jsonl under logs/otp_batch; best evidence wins per
    name. A transient failure in a later run never drops a site that proved it
    can send earlier; equal-strength rows break by newest run (mtime order)."""
    files = sorted(glob.glob(str(ROOT / "logs/otp_batch/**/results.jsonl"),
                             recursive=True),
                   key=lambda p: Path(p).stat().st_mtime)
    merged = {}
    for f in files:
        try:
            lines = open(f).read().splitlines()
        except Exception:
            continue
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            name = row.get("name")
            if not name:
                continue
            prev = merged.get(name)
            if (prev is None
                    or STATUS_RANK.get(row.get("status", ""), 0)
                    >= STATUS_RANK.get(prev.get("status", ""), 0)):
                merged[name] = row
    return merged, files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true",
                    help="write config/otp_candidates.json")
    ap.add_argument("--all", action="store_true",
                    help="list every category, not just SMS_LIKELY")
    args = ap.parse_args()

    merged, files = merge_results()
    site_names = {n for n, _ in SITES}
    url_by_name = {n: u for n, u in SITES}

    cats = {"SMS_LIKELY": [], "FORM_SUBMITTED": [], "NO_PHONE": [],
            "ERROR": [], "UNSCANNED": []}
    for name in sorted(site_names):
        row = merged.get(name)
        if row is None:
            cats["UNSCANNED"].append((name, url_by_name.get(name, ""), ""))
            continue
        cat, kind = classify(row)
        cats[cat].append((name, url_by_name.get(name, row.get("url", "")),
                          kind or signal_excerpt(row.get("page_text"))))

    print(f"# merged {len(merged)} named results from {len(files)} files")
    print(f"# SITES total: {len(site_names)}")
    for cat in ("SMS_LIKELY", "FORM_SUBMITTED", "NO_PHONE", "ERROR",
                "UNSCANNED"):
        print(f"# {cat}: {len(cats[cat])}")

    show = ["SMS_LIKELY"] if not args.all else list(cats)
    for cat in show:
        rows = cats[cat]
        if not rows:
            continue
        print(f"\n=== {cat} ({len(rows)}) ===")
        for name, url, sig in rows:
            tag = f"  [{sig}]" if sig else ""
            print(f"  {name:24s} {url}{tag}")

    if args.json:
        out = ROOT / "config/otp_candidates.json"
        out.write_text(json.dumps(
            {cat: [{"name": n, "url": u, "signal": s} for n, u, s in rows]
             for cat, rows in cats.items()}, indent=1))
        print(f"\n# wrote {out}")


if __name__ == "__main__":
    main()