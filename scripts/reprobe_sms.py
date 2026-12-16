#!/usr/bin/env python3
"""reprobe_sms.py — re-drive selected sites and capture the FULL code screen.

Unlike the batch walker (which stores only 300 chars of page text), this dumps
the whole body after submit and checks whether the target phone tail (4567)
actually appears on the code screen. That converts "OTP screen seen" into
"this site sent a code to MY number" evidence.

Usage:
  python3 scripts/reprobe_sms.py --phone 15551234567 \
      --sites lyft,public,tinder,step-bank,jcrew,mapquest,porch,porch-com \
      --concurrency 2 --out logs/reprobe
"""
import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from otp_batch import OTP_RE, national_number  # noqa: E402
from otp_fast import (  # noqa: E402
    UA, STEALTH, CANDIDATES, SUBMIT_TEXTS,
    find_phone_input, click_any, fill_companions, accept_consent,
    otp_hit, code_input_present, wait_ready, dismiss_banner, pass_captcha,
)


async def probe(browser, name, url, fill, out: Path, sem):
    res = {"name": name, "url": url, "status": "unknown", "steps": []}
    t0 = time.monotonic()
    async with sem:
        ctx = None
        try:
            ctx = await browser.new_context(
                viewport={"width": 1366, "height": 900}, locale="en-US",
                user_agent=UA, ignore_https_errors=True)
            await ctx.add_init_script(STEALTH)
            page = await ctx.new_page()
            await page.goto(url, wait_until="domcontentloaded", timeout=15000)
            await wait_ready(page, 8.0)
            await dismiss_banner(page)

            pin = await find_phone_input(page, 2.0)
            if pin is None:
                for text in CANDIDATES:
                    clicked = await click_any(page, [text])
                    if clicked:
                        res["steps"].append(f"click:{clicked}")
                        await page.wait_for_timeout(1200)
                        pin = await find_phone_input(page, 1.5)
                        if pin is not None:
                            break
            if pin is None:
                cap = await pass_captcha(page)
                if cap:
                    res["steps"].append("captcha:" + "+".join(cap))
                    await page.wait_for_timeout(1500)
                    pin = await find_phone_input(page, 2.0)
            if pin is None:
                res["status"] = "no_phone_field"
                return res

            try:
                await pin.fill(fill, timeout=3000)
            except Exception as e:
                res["status"] = "fill_failed"
                res["error"] = str(e)[:140]
                return res
            comp = await fill_companions(page)
            if comp:
                res["steps"].append("companions:" + ",".join(comp[:4]))
            await accept_consent(page)
            clicked = await click_any(page, SUBMIT_TEXTS)
            res["steps"].append(f"submit:{clicked}")
            hit, _ = await otp_hit(page, wait_s=7.0)
            if not hit:
                try:
                    await pin.press("Enter")
                except Exception:
                    pass
                hit, _ = await otp_hit(page, wait_s=3.0)
            if not hit:
                clicked = await click_any(page, SUBMIT_TEXTS)
                if clicked:
                    res["steps"].append(f"submit2:{clicked}")
                hit, _ = await otp_hit(page, wait_s=3.0)

            try:
                body = (await page.inner_text("body"))[:12000]
            except Exception:
                body = ""
            code_ui = bool(OTP_RE.search(body)) or await code_input_present(page)
            phone_shown = "4567" in body
            res["final_url"] = page.url
            res["code_input"] = await code_input_present(page)
            res["phone_shown"] = phone_shown
            m = body.replace("\n", " ")
            i = m.find("4567")
            res["evidence"] = m[max(0, i - 70):i + 40] if i >= 0 else m[:140]
            if phone_shown and code_ui:
                res["status"] = "VERIFIED"
            elif code_ui:
                res["status"] = "otp_unproven"
            else:
                res["status"] = "submitted_no_otp"
            out.mkdir(parents=True, exist_ok=True)
            try:
                await page.screenshot(path=str(out / f"{name}.png"), timeout=8000)
            except Exception:
                pass
            return res
        except Exception as e:
            res["status"] = "error"
            res["error"] = f"{type(e).__name__}: {str(e)[:140]}"
            return res
        finally:
            res["ms"] = int((time.monotonic() - t0) * 1000)
            if ctx is not None:
                try:
                    await ctx.close()
                except Exception:
                    pass


async def main_async(args):
    names = [n.strip() for n in args.sites.split(",") if n.strip()]
    from otp_batch import SITES
    url = {n: u for n, u in SITES}
    # Mass/Tranco candidates are not in SITES; pull their URLs from the CSV.
    cand_csv = ROOT / "data/mass_candidates.csv"
    if cand_csv.exists():
        import csv
        with open(cand_csv, newline="") as fh:
            for row in csv.reader(fh):
                if len(row) >= 2 and row[0] and row[1]:
                    url.setdefault(row[0], row[1])
    todo = [(n, url.get(n, f"https://www.{n}.com/")) for n in names if n in url]
    missing = [n for n in names if n not in url]
    if missing:
        print(f"# unknown names skipped: {missing}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    fill = national_number(args.phone)
    sem = asyncio.Semaphore(args.concurrency)
    pw = await async_playwright().start()
    browser = await pw.chromium.launch(
        headless=True,
        args=["--no-sandbox", "--disable-gpu",
              "--disable-blink-features=AutomationControlled"])
    rows = []
    try:
        res = await asyncio.gather(*[probe(browser, n, u, fill, out, sem)
                                     for n, u in todo])
        rows = list(res)
    finally:
        await browser.close()
        await pw.stop()
    with open(out / "results.jsonl", "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    for r in sorted(rows, key=lambda x: x["name"]):
        print(f"{r['name']:16s} {r['status']:16s} "
              f"phone_shown={r.get('phone_shown')} | {r.get('evidence','')[:80]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phone", default="15551234567")
    ap.add_argument("--sites", required=True)
    ap.add_argument("--concurrency", type=int, default=2)
    ap.add_argument("--out", default=str(ROOT / "logs/reprobe"))
    args = ap.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
