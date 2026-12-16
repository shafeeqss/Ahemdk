#!/usr/bin/env python3
"""mass_scan.py — deterministic, low-resource phone-OTP scanner.

No AI in the loop. One Chromium, N contexts, images/fonts/media blocked,
screenshots only when an OTP screen is hit. Resumable: rerunning skips every
name already present in <out>/results.jsonl.

Statuses (same criterion as otp_fast/classify_sites):
  OTP               code/confirmation screen appeared after phone submit
  otp_after_entry   OTP screen appeared after clicking an entry link
  otp_already       OTP screen exists on the landing page (no phone needed)
  submitted_no_otp  phone filled + form submitted, no code screen observed
  no_phone_field    no phone input found after entry clicks + one walk step
  fill_failed       phone input found but fill() failed
  timeout           per-site hard timeout
  error             navigation/render failure (net::..., HTTP2, DNS)

Outputs (all under --out, default logs/mass/):
  results.jsonl   one JSON row per site (appended, flushed per row)
  status.json     counts + ETA (atomic rewrite every 20 rows)
  progress.log    human-readable progress lines
  otp_shots/      screenshot per OTP hit

Usage:
  python3 scripts/mass_scan.py --phone 15551234567 --limit 20000
  tail -f logs/mass/progress.log
  cat logs/mass/status.json
"""
import argparse
import asyncio
import csv
import json
import signal
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from otp_batch import national_number  # noqa: E402
from otp_fast import (  # noqa: E402  (reuse the validated helpers)
    UA, STEALTH, SUBMIT_TEXTS,
    find_phone_input, click_any, fill_companions, accept_consent,
    otp_hit, code_input_present, wait_ready, dismiss_banner,
)

ENTRY = ["sign in", "log in", "sign up", "join", "create account",
         "rewards", "continue", "order now"]
BLOCK = {"image", "media", "font"}
OTP_STATUSES = {"OTP", "otp_after_entry", "otp_already"}


async def route_handler(route):
    try:
        if route.request.resource_type in BLOCK:
            await route.abort()
        else:
            await route.continue_()
    except Exception:
        try:
            await route.continue_()
        except Exception:
            pass


async def probe_site(browser, name, url, phone_fill, shots_dir, otp_shots):
    res = {"name": name, "url": url, "status": "unknown", "steps": []}
    ctx = None
    try:
        ctx = await browser.new_context(
            viewport={"width": 1280, "height": 800}, locale="en-US",
            user_agent=UA, ignore_https_errors=True)
        await ctx.add_init_script(STEALTH)
        await ctx.route("**/*", route_handler)
        try:
            await ctx.grant_permissions(["geolocation"], origin="https://*")
        except Exception:
            pass
        page = await ctx.new_page()
        await page.goto(url, wait_until="domcontentloaded", timeout=12000)
        await wait_ready(page, 3.0)
        await dismiss_banner(page)

        hit, head = await otp_hit(page)
        if hit and await find_phone_input(page, 0.4) is None:
            res["status"], res["page_text"] = "otp_already", head
            return res

        pin = await find_phone_input(page, 1.2)
        if pin is None:
            for text in ENTRY:
                clicked = await click_any(page, [text], per_timeout_ms=1200)
                if clicked:
                    res["steps"].append(f"click:{clicked}")
                    await page.wait_for_timeout(600)
                    pin = await find_phone_input(page, 1.0)
                    if pin is not None:
                        break
                hit, head = await otp_hit(page)
                if hit and await find_phone_input(page, 0.2) is None:
                    res["status"], res["page_text"] = "otp_after_entry", head
                    return res

        if pin is None:
            # one cheap walk step: fill visible companions, submit once
            comp = await fill_companions(page)
            if comp:
                res["steps"].append("companions:" + ",".join(comp[:3]))
            await accept_consent(page)
            clicked = await click_any(page, SUBMIT_TEXTS[:6], per_timeout_ms=1200)
            if clicked:
                res["steps"].append(f"walk:{clicked}")
                await page.wait_for_timeout(1800)
                pin = await find_phone_input(page, 1.2)
            hit, head = await otp_hit(page)
            if hit and pin is None:
                res["status"], res["page_text"] = "OTP", head
                return res

        if pin is None:
            res["status"] = "no_phone_field"
            try:
                res["page_text"] = (await page.inner_text("body"))[:240]
            except Exception:
                res["page_text"] = ""
            return res

        try:
            await pin.fill(phone_fill, timeout=2500)
        except Exception as e:
            res["status"] = "fill_failed"
            res["error"] = str(e)[:140]
            return res
        comp = await fill_companions(page)
        if comp:
            res["steps"].append("companions:" + ",".join(comp[:3]))
        await accept_consent(page)
        clicked = await click_any(page, SUBMIT_TEXTS)
        res["steps"].append(f"submit:{clicked}")
        hit, head = await otp_hit(page, wait_s=6.0)
        if not hit:
            try:
                await pin.press("Enter")
            except Exception:
                pass
            hit, head = await otp_hit(page, wait_s=2.0)
        if not hit:
            clicked = await click_any(page, SUBMIT_TEXTS, per_timeout_ms=1200)
            if clicked:
                res["steps"].append(f"submit2:{clicked}")
            hit, head = await otp_hit(page, wait_s=2.5)

        res["final_url"] = page.url
        res["code_input"] = await code_input_present(page)
        res["page_text"] = head
        if hit:
            res["status"] = "OTP"
            if otp_shots:
                try:
                    shots_dir.mkdir(parents=True, exist_ok=True)
                    await page.screenshot(
                        path=str(shots_dir / f"{name}.png"), timeout=8000)
                except Exception:
                    pass
        else:
            res["status"] = "submitted_no_otp"
        return res
    except Exception as e:
        res["status"] = "error"
        res["error"] = f"{type(e).__name__}: {str(e)[:140]}"
        return res
    finally:
        if ctx is not None:
            try:
                await ctx.close()
            except Exception:
                pass


def load_done(path):
    done = set()
    if path.exists():
        for line in open(path, errors="ignore"):
            try:
                done.add(json.loads(line)["name"])
            except Exception:
                pass
    return done


def load_candidates(path):
    out = []
    with open(path, newline="") as fh:
        for row in csv.reader(fh):
            if len(row) >= 2 and row[0] and row[1]:
                out.append((row[0], row[1]))
    return out


async def main_async(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    results_path = out / "results.jsonl"
    status_path = out / "status.json"
    progress_path = out / "progress.log"
    shots_dir = out / "otp_shots"

    cands = load_candidates(args.candidates)
    done = load_done(results_path)
    todo = [c for c in cands if c[0] not in done]
    if args.limit > 0:
        todo = todo[:args.limit]
    total = len(todo)
    print(f"# {len(cands)} candidates, {len(done)} already done, "
          f"{total} to scan", flush=True)
    if not todo:
        return

    phone_fill = national_number(args.phone)
    stop = asyncio.Event()
    loop = asyncio.get_event_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass

    res_fh = open(results_path, "a", buffering=1)
    prog_fh = open(progress_path, "a", buffering=1)
    started = time.monotonic()
    started_wall = time.time()
    counts = {"OTP": 0, "otp_after_entry": 0, "otp_already": 0,
              "submitted_no_otp": 0, "no_phone_field": 0, "fill_failed": 0,
              "timeout": 0, "error": 0}
    done_n = [0]

    def write_status():
        elapsed = max(time.monotonic() - started, 1e-6)
        rate = done_n[0] / elapsed  # sites/sec
        eta_h = ((total - done_n[0]) / rate / 3600.0) if rate else -1
        payload = {
            "started": time.strftime("%Y-%m-%d %H:%M:%S",
                                     time.localtime(started_wall)),
            "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
            "total": total, "done": done_n[0],
            "remaining": total - done_n[0],
            "elapsed_s": round(elapsed, 1),
            "rate_per_min": round(rate * 60, 2),
            "eta_hours": round(eta_h, 2) if eta_h >= 0 else None,
            "counts": counts,
        }
        tmp = status_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2))
        tmp.replace(status_path)

    async def emit(res):
        res_fh.write(json.dumps(res) + "\n")
        st = res.get("status", "unknown")
        counts[st] = counts.get(st, 0) + 1
        done_n[0] += 1
        prog_fh.write(f"{done_n[0]:6d}/{total} {res['name'][:40]:40s} "
                      f"{st:16s} {res.get('ms', 0)}ms\n")
        if done_n[0] % 20 == 0 or done_n[0] == total:
            write_status()
        if done_n[0] % 20 == 0:
            el = time.monotonic() - started
            rate = done_n[0] / el
            print(f"# {done_n[0]}/{total} {rate * 60:.1f}/min "
                  f"otp={counts['OTP'] + counts['otp_after_entry'] + counts['otp_already']}",
                  flush=True)

    pw = await async_playwright().start()
    browser = await pw.chromium.launch(
        headless=True,
        args=["--no-sandbox", "--disable-gpu",
              "--disable-blink-features=AutomationControlled",
              "--js-flags=--max-old-space-size=512"])

    queue = asyncio.Queue()
    for c in todo:
        queue.put_nowait(c)

    max_hours = args.max_hours
    hard_stop_at = started + max_hours * 3600 if max_hours > 0 else None

    async def worker(wid):
        while not stop.is_set():
            if hard_stop_at and time.monotonic() >= hard_stop_at:
                stop.set()
                break
            try:
                name, url = queue.get_nowait()
            except asyncio.QueueEmpty:
                break
            t0 = time.monotonic()
            try:
                res = await asyncio.wait_for(
                    probe_site(browser, name, url, phone_fill, shots_dir,
                               args.otp_shots),
                    timeout=args.site_timeout)
            except asyncio.TimeoutError:
                res = {"name": name, "url": url, "status": "timeout",
                       "page_text": "", "steps": []}
            except Exception as e:
                res = {"name": name, "url": url, "status": "error",
                       "error": f"{type(e).__name__}: {str(e)[:120]}",
                       "steps": []}
            res["ms"] = int((time.monotonic() - t0) * 1000)
            await emit(res)

    write_status()
    workers = [asyncio.create_task(worker(i)) for i in range(args.concurrency)]
    try:
        await asyncio.gather(*workers)
    finally:
        stop.set()
        write_status()
        try:
            await browser.close()
        except Exception:
            pass
        try:
            await pw.stop()
        except Exception:
            pass
        res_fh.close()
        prog_fh.close()
        print(f"# stopped after {done_n[0]}/{total}; counts={counts}",
              flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phone", default="15551234567")
    ap.add_argument("--candidates", default=str(ROOT / "data/mass_candidates.csv"))
    ap.add_argument("--out", default=str(ROOT / "logs/mass"))
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--site-timeout", type=float, default=45.0)
    ap.add_argument("--max-hours", type=float, default=0)
    ap.add_argument("--no-otp-shots", dest="otp_shots", action="store_false")
    args = ap.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
