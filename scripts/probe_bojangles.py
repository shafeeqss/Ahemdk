#!/usr/bin/env python3
"""Targeted probe: Bojangles -> Spendgo phone-code auth.

The batch walker hit a false start: it found a phone-ish input on the
homepage, filled that, and only reached the real auth screen after clicking
"log in". This probe drives the real path (homepage -> Sign In -> Spendgo
phone entry), dumps every input, fills the phone, clicks NEXT, and records
whether a code-entry / "code sent" screen appears.

Usage: python3 scripts/probe_bojangles.py
"""
import asyncio
import json

from playwright.async_api import async_playwright

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/125.0 Safari/537.36")
STEALTH = "Object.defineProperty(navigator,'webdriver',{get:()=>false});"
PHONE = "15551234567"
HOME = "https://www.bojangles.com/"


async def dump_inputs(page):
    out = []
    inputs = page.locator("input")
    try:
        n = min(await inputs.count(), 40)
    except Exception:
        return out
    for i in range(n):
        el = inputs.nth(i)
        try:
            out.append({
                "i": i,
                "type": (await el.get_attribute("type") or "").lower(),
                "name": (await el.get_attribute("name") or ""),
                "id": (await el.get_attribute("id") or ""),
                "ph": (await el.get_attribute("placeholder") or ""),
                "aria": (await el.get_attribute("aria-label") or ""),
                "value": await el.input_value(),
                "visible": await el.is_visible(),
            })
        except Exception as e:
            out.append({"i": i, "err": str(e)[:60]})
    return out


def is_phone_field(row):
    blob = " ".join(str(row.get(k) or "") for k in ("type", "name", "id", "ph", "aria")).lower()
    return row.get("visible") and ("tel" in blob or "phone" in blob or "mobile" in blob)


async def click_text(page, texts, roles=("button", "link")):
    for role in roles:
        for text in texts:
            loc = page.get_by_role(role, name=text, exact=False)
            try:
                n = min(await loc.count(), 8)
            except Exception:
                continue
            for j in range(n):
                el = loc.nth(j)
                try:
                    if await el.is_visible() and await el.is_enabled():
                        await el.click(timeout=3000)
                        return f"{role}:{text}"
                except Exception:
                    continue
    return None


async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"])
        ctx = await browser.new_context(
            viewport={"width": 1366, "height": 900}, locale="en-US",
            user_agent=UA, ignore_https_errors=True)
        await ctx.add_init_script(STEALTH)
        page = await ctx.new_page()
        await page.goto(HOME, wait_until="domcontentloaded", timeout=20000)
        try:
            await page.wait_for_load_state("networkidle", timeout=4000)
        except Exception:
            pass
        await page.wait_for_timeout(2000)
        # cookie banner first
        await click_text(page, ["accept all", "accept", "got it"])
        await page.wait_for_timeout(600)
        # sign-in entry points
        clicked = await click_text(page, ["sign in", "log in", "join", "sign up",
                                          "rewards", "create account"])
        print("entry click:", clicked)
        # wait for either the Spendgo URL or a visible phone input
        phone_row = None
        for sec in range(1, 16):
            await page.wait_for_timeout(1000)
            rows = await dump_inputs(page)
            vis = [r for r in rows if r.get("visible")]
            ph = [r for r in vis if is_phone_field(r)]
            if ph:
                phone_row = ph[0]
                print(f"t+{sec}s phone input appeared on {page.url}")
                break
            if sec in (2, 4, 8, 12):
                print(f"t+{sec}s url={page.url} visible_inputs={[r.get('name') or r.get('id') or r.get('type') for r in vis][:8]}")
        print("URL:", page.url)
        txt = (await page.inner_text("body"))[:400].replace("\n", " | ")
        print("TEXT:", txt)
        print("INPUTS:", json.dumps([r for r in await dump_inputs(page) if r.get("visible")], indent=1))
        if phone_row is None:
            await page.screenshot(path="/tmp/otp-flooder/bojangles_flow_nofield.png", full_page=True)
            await browser.close()
            return
        field = page.locator("input").nth(phone_row["i"])
        await field.click()
        await field.fill("")
        await field.type(PHONE, delay=60)
        await page.wait_for_timeout(400)
        print("value after type:", await field.input_value())
        clicked = await click_text(page, ["next", "continue", "send code", "get code", "log in"])
        print("submit click:", clicked)
        for sec in range(1, 13):
            await page.wait_for_timeout(1000)
            txt = await page.inner_text("body")
            low = txt.lower()
            if any(k in low for k in ("code", "verify", "sent", "check your", "passcode")):
                print(f"t+{sec}s URL:", page.url)
                print(f"t+{sec}s TEXT:", txt[:600].replace("\n", " | "))
                print(f"t+{sec}s INPUTS:", json.dumps(
                    [r for r in await dump_inputs(page) if r.get("visible")], indent=1))
                break
        else:
            print("t+12s no code copy; URL:", page.url)
            print("TEXT:", (await page.inner_text("body"))[:400].replace("\n", " | "))
        await page.screenshot(path="/tmp/otp-flooder/bojangles_flow.png", full_page=True)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
