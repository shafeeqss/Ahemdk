#!/usr/bin/env python3
"""build_working.py — extract the genuinely working SMS presets from all logs.

"Working" here = the site displayed a code screen that shows the target phone
(masked tail 4567) after the phone was entered. That is the strongest proof the
agent can produce on its own; actual SMS arrival still needs the handset.

Sources:
  - every logs/**/results.jsonl row
  - a small manual allowlist for sites proven by targeted probe / screenshot /
    user confirmation where the stored page_text was truncated before the
    number (bojangles probe, zpizza screenshot, homie/milanlaser user).

Writes config/working_sms.json: [{name,url,status,evidence,steps,source}]

Usage: python3 scripts/build_working.py [--write]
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

URL = {n: u for n, u in SITES}

# Proven by targeted probe / screenshot / user, but stored page_text was
# truncated before the number. Evidence is recorded in STATUS.md.
MANUAL = {
    "bojangles": "probe: 'Enter the 6-digit code sent to +15551234567' (6 OTP inputs)",
    "zpizza": "screenshot: Popmenu 'access code to your phone number ****-****-4567'",
    "homie": "user-confirmed real SMS",
    "milanlaser": "user-confirmed real SMS",
    "step-bank": "reprobe: 'Enter the code we sent to (555) 123-4567'",
    "tinder": "reprobe: 'We sent a one-time passcode to 15551234567'",
    "lyft": "screenshot: 'Code sent - check your text messages'",
    "mapquest": "screenshot: 'Check your phone / Enter the 8-digit code'",
    "public": "screenshot: 'Enter the 6 digit code we texted you' + number shown",
    "fancode.com": "reprobe: phone tail 4567 confirmed (mass log line 11072 had OTP status, no page_text)",
}

NON_US = {"flipkart"}  # +91 normalization; not a US sender
ADULT = {"fabswingers", "fabguys", "chaturbate", "stripchat"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "config/working_sms.json"))
    args = ap.parse_args()

    best = {}
    for f in glob.glob(str(ROOT / "logs/**/results.jsonl"), recursive=True):
        for line in open(f, errors="ignore"):
            try:
                r = json.loads(line)
            except Exception:
                continue
            name = r.get("name")
            if not name:
                continue
            pt = (r.get("page_text") or "")
            flat = pt.replace("\n", " ")
            # The phone tail on a code screen. Requires a "code" word or an
            # actual code input so search-result pages that merely echo the
            # number do not count.
            phone_shown = "4567" in pt
            code_word = "code" in pt.lower() or bool(r.get("code_input"))
            non_us = ("+91" in pt or "+88" in pt)
            ok = phone_shown and code_word and not non_us
            if not ok:
                continue
            m = re.search(r".{0,55}4567.{0,45}", flat)
            ev = (m.group(0) if m else flat[:100]).strip()[:120]
            rank = (bool(r.get("code_input")), r.get("status") == "OTP")
            if name not in best or rank > best[name][0]:
                best[name] = (rank, r.get("status"), ev, r.get("steps", [])[:6], f)

    rows = []
    for name, (rank, status, ev, steps, f) in sorted(best.items()):
        if name in NON_US or name in ADULT:
            continue
        rows.append({"name": name, "url": URL.get(name, ""), "status": status,
                     "evidence": ev, "steps": steps,
                     "source": str(Path(f).relative_to(ROOT))})
    for name, ev in MANUAL.items():
        if name in NON_US or name in ADULT:
            continue
        if any(x["name"] == name for x in rows):
            for x in rows:
                if x["name"] == name:
                    x["evidence"] = ev
            continue
        rows.append({"name": name, "url": URL.get(name, ""),
                     "status": "verified-manual", "evidence": ev,
                     "steps": [], "source": "STATUS.md probe/screenshot/user"})

    rows.sort(key=lambda x: x["name"])
    print(f"# working SMS presets (phone shown on code screen): {len(rows)}")
    for x in rows:
        print(f"  {x['name']:16s} [{x['status']:16s}] {x['evidence'][:80]}")
    if args.write:
        Path(args.out).write_text(json.dumps(rows, indent=2))
        print(f"\n# wrote {len(rows)} to {args.out}")


if __name__ == "__main__":
    main()
