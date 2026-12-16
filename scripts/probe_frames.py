#!/usr/bin/env python3
"""Probe: for a sample of no_phone_field sites, report frame structure and
whether a phone-like input exists in ANY frame (not just the main frame)."""
import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from playwright.async_api import async_playwright
from otp_batch import SITES
from otp_fast import UA, STEALTH

PHONE_RE = re.compile(r"phone|mobile|cell|msisdn|whatsapp", re.I)


async def probe(page, name, url):
    out = {"name": name, "frames": 0, "phone_in_frame": None,
           "visible_text_inputs": 0, "tel_inputs": 0}
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=15000)
    except Exception as e:
        out["err"] = str(e)[:60]
        return out
    try:
        await page.wait_for_load_state("networkidle", timeout=2500)
    except Exception:
        pass
    await page.wait_for_timeout(1500)
    frames = page.frames
    out["frames"] = len(frames)
    for fr in frames:
        try:
            inputs = fr.locator("input")
            n = min(await inputs.count(), 30)
        except Exception:
            continue
        for i in range(n):
            el = inputs.nth(i)
            try:
                if not await el.is_visible():
                    continue
                t = (await el.get_attribute("type") or "").lower()
                if t in ("radio", "checkbox", "submit", "button", "hidden"):
                    continue
                nm = (await el.get_attribute("name") or "").lower()
                pid = (await el.get_attribute("id") or "").lower()
                ph = (await el.get_attribute("placeholder") or "").lower()
                ac = (await el.get_attribute("autocomplete") or "").lower()
                im = (await el.get_attribute("inputmode") or "").lower()
                blob = nm + " " + pid + " " + ph
                if t == "tel" or "tel" in ac or im == "tel":
                    out["tel_inputs"] += 1
                if PHONE_RE.search(blob) or t == "tel":
                    out["phone_in_frame"] = fr.url[:50]
                if t in ("text", "tel", "") or t == "":
                    out["visible_text_inputs"] += 1
                    if out.get("first_text") is None:
                        out["first_text"] = f"type={t} name={nm!r} id={pid!r} ph={ph!r}"
            except Exception:
                continue
    return out


async def main():
    names = sys.argv[1].split(",")
    sites = {n: u for n, u in SITES}
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        results = []
        for name in names:
            url = sites.get(name)
            if not url:
                print(f"  {name}: NOT IN SITES")
                continue
            ctx = await browser.new_context(
                viewport={"width": 1366, "height": 900}, locale="en-US",
                user_agent=UA, ignore_https_errors=True)
            await ctx.add_init_script(STEALTH)
            page = await ctx.new_page()
            r = await probe(page, name, url)
            results.append(r)
            await ctx.close()
        for r in results:
            print(f"{r['name']:20s} frames={r['frames']} "
                  f"phone_in_frame={r['phone_in_frame']!r} "
                  f"tel={r['tel_inputs']} text_inputs={r['visible_text_inputs']}"
                  + (f" err={r.get('err')}" if r.get('err') else ""))


asyncio.run(main())