#!/usr/bin/env python3
"""Build a large candidate list for mass_scan.py from the Tranco top-1M.

Deterministic, no AI. Filters:
  - TLD whitelist (consumer-facing TLDs only)
  - adult-content token blocklist
  - domains already scanned (every logs/**/results.jsonl + current SITES)

Output: data/mass_candidates.csv  (name,url), sorted by Tranco rank.

Usage:
  python3 scripts/build_mass_candidates.py --limit 20000
"""
import argparse
import csv
import glob
import json
import sys
import zipfile
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

TLDS = {"com", "net", "org", "us", "co", "io", "app", "shop", "store",
        "xyz", "site", "online", "live", "club", "biz", "info"}
ADULT = ("porn", "xxx", "xnxx", "xvideos", "hentai", "nude", "escort",
         "onlyfans", "cam4", "chaturbate", "stripchat", "brazzers")
SKIP_PREFIX = ("mail.", "smtp.", "ns1.", "ns2.", "cdn.", "static.",
               "assets.", "img.", "images.", "api.", "docs.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tranco", default="/tmp/otp-flooder/tranco.csv.zip")
    ap.add_argument("--limit", type=int, default=20000)
    ap.add_argument("--out", default=str(ROOT / "data/mass_candidates.csv"))
    args = ap.parse_args()

    # Every domain we have already touched (results url + preset urls).
    scanned = set()
    for f in glob.glob(str(ROOT / "logs/**/results.jsonl"), recursive=True):
        for line in open(f, errors="ignore"):
            try:
                u = json.loads(line).get("url") or ""
                if u:
                    scanned.add(urlparse(u).netloc.lower().removeprefix("www."))
            except Exception:
                pass
    try:
        from otp_batch import SITES
        for _, u in SITES:
            scanned.add(urlparse(u).netloc.lower().removeprefix("www."))
    except Exception as e:
        print(f"# warning: could not load SITES: {e}")

    rows, seen = [], set()
    with zipfile.ZipFile(args.tranco) as z:
        csvname = z.namelist()[0]
        with z.open(csvname) as fh:
            for raw in fh:
                try:
                    _, domain = raw.decode("utf-8", "ignore").strip().split(",")
                except ValueError:
                    continue
                domain = domain.lower()
                if domain in seen or domain in scanned:
                    continue
                if any(domain.startswith(p) for p in SKIP_PREFIX):
                    continue
                if any(a in domain for a in ADULT):
                    continue
                tld = domain.rsplit(".", 1)[-1]
                if tld not in TLDS:
                    continue
                if domain.count(".") != 1:  # registrable domains only
                    continue
                seen.add(domain)
                rows.append((domain, f"https://{domain}/"))
                if len(rows) >= args.limit:
                    break

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerows(rows)
    print(f"# wrote {len(rows)} candidates to {out} "
          f"(skipped {len(scanned)} already-scanned domains)")


if __name__ == "__main__":
    main()
