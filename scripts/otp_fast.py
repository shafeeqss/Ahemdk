#!/usr/bin/env python3
"""Fast concurrent phone-OTP runner (async Playwright).

One Chromium, N concurrent contexts, event-driven waits (no fixed sleeps in the
hot path). Same flow and OTP-screen criterion as otp_batch.py, ~10x wall time.

Each site prints one JSON line on stdout:
  {"idx": 1, "name": "tinder", "status": "OTP", ...}

Usage:
  python3 scripts/otp_fast.py PHONE [--sites all|a,b,c] [--niche]
                              [--n N] [--concurrency 10] [--stagger SEC]
                              [--otp-wait SEC] [--headed] [--out DIR]
"""
import argparse
import asyncio
import json
import re
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

from otp_batch import SITES, OTP_RE, national_number
try:
    from sites_niche import NICHE_SITES
except Exception:  # pragma: no cover
    NICHE_SITES = []

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/125.0 Safari/537.36")
STEALTH = "Object.defineProperty(navigator,'webdriver',{get:()=>false});"

ENTRY_TEXTS = ["log in", "sign in", "sign up", "get started", "join",
               "create account", "continue"]
PHONE_TEXTS = ["log in with phone", "sign in with phone", "continue with phone",
               "sign up with phone", "use phone", "with phone number",
               "text message", "sms", "text me"]
# Specific-first: "send code"/"verify"/"register" are unambiguous submit
# labels; generic "continue"/"next" come last so they never shadow a
# specific button that happens to appear earlier in the DOM.
SUBMIT_TEXTS = ["send code", "get code", "verify", "register",
                "create account", "submit", "sign up", "log in",
                "continue", "next"]
# Order-flow affordances: food/grocery/flower chains hide the phone field
# behind ORDER/CHECKOUT (culvers proved the category can deliver SMS).
ORDER_TEXTS = ["order now", "order online", "checkout", "order"]
# Store/location confirmation: after a zip fill the site shows a store
# ("Goleta, California" + SELECT LOCATION); the phone field sits behind it.
STORE_TEXTS = ["select location", "use this location", "select store",
               "confirm location", "use my location", "find a location"]
# Ordered click targets for the persistent loop: entry points first, then
# phone-specific options, then order-flow, then generic continue/next/phone.
CANDIDATES = ENTRY_TEXTS + PHONE_TEXTS + ORDER_TEXTS + [
    "get started", "continue", "next", "phone", "mobile",
    "use phone number", "sign in with phone number", "text me a code"]
BANNER_TEXTS = ["accept all", "accept", "got it", "agree", "allow all",
                "i agree", "ok"]
# Synthetic persona for companion fields: multi-field forms (home services,
# Meta accounts, delivery signup) reject a phone-only fill.
PERSONA = {
    "name": "David Brown",
    "first": "David",
    "last": "Brown",
    "email": "user@example.com",
    "zip": "93117",
    "password": "SmsVerify26!",
}
# Option texts to pick on visible <select>s: country, gender, birthday.
SELECT_WANTS = ("united states", "female", "may", "14")

# When False, shot() is a no-op: HTML inspection (page_text / code_input) is
# the fast verifier and screenshots are only taken on demand. Set by --no-shots.
TAKE_SHOTS = True


async def find_phone_input(page, timeout_s=4.0):
    end = time.monotonic() + timeout_s
    while True:
        inputs = page.locator("input")
        try:
            n = min(await inputs.count(), 30)
        except Exception:
            n = 0
        for i in range(n):
            el = inputs.nth(i)
            try:
                if not await el.is_visible():
                    continue
                t = (await el.get_attribute("type") or "").lower()
                if t in ("radio", "checkbox", "submit", "button", "image",
                         "hidden", "file", "color", "range"):
                    continue
                nm = (await el.get_attribute("name") or "").lower()
                pid = (await el.get_attribute("id") or "").lower()
                ph = (await el.get_attribute("placeholder") or "").lower()
                ac = (await el.get_attribute("autocomplete") or "").lower()
                im = (await el.get_attribute("inputmode") or "").lower()
                al = (await el.get_attribute("aria-label") or "").lower()
                # Skip birthday fields (Google uses type=tel for day/year).
                if nm in ("day", "month", "year", "birthday", "dob"):
                    continue
                # Floating labels (Instagram/Meta, Apple) carry the field name in
                # a <label>, not in name/id/placeholder. Scan associated labels
                # and aria-label so combined "Mobile number or email" fields match.
                lbl = ""
                try:
                    lbl = await el.evaluate(
                        "e => (e.labels && e.labels[0]) ? e.labels[0].textContent : ''")
                except Exception:
                    lbl = ""
                blob = nm + " " + pid + " " + ph + " " + al + " " + (lbl or "").lower()
                if (t == "tel" or "tel" in ac or im == "tel"
                        or "phone" in blob or "mobile" in blob
                        or "cell" in blob or "msisdn" in blob
                        or "whatsapp" in blob or "identifier" in blob):
                    return el
            except Exception:
                continue
        if time.monotonic() >= end:
            return None
        await asyncio.sleep(0.25)


async def dismiss_banner(page):
    """Click cookie/consent banners that cover or block the form."""
    for text in BANNER_TEXTS:
        try:
            loc = page.get_by_role("button", name=text, exact=False)
            if await loc.count() > 0:
                await loc.first.click(timeout=1200)
                await page.wait_for_timeout(300)
        except Exception:
            pass


async def click_any(page, texts, per_timeout_ms=1800, max_matches=8):
    """Click the first visible, enabled match among `texts`.

    Iterates matches instead of trusting .first: the first DOM match is often
    a hidden duplicate (mobile menu, A/B variant, offscreen nav) that swallows
    the click timeout while a visible sibling sits further down.

    Buttons are tried before links: a form's own submit button ("Next",
    "Sign up") is preferred over a nav link with the same text, which would
    navigate away instead of submitting the form.
    """
    for role in ("button", "link"):
        for text in texts:
            try:
                loc = page.get_by_role(role, name=text, exact=False)
                n = min(await loc.count(), max_matches)
                for i in range(n):
                    el = loc.nth(i)
                    try:
                        if not await el.is_visible():
                            continue
                        await el.click(timeout=per_timeout_ms)
                        return f"{role}:{text}"
                    except Exception:
                        continue
            except Exception:
                pass
    try:
        for text in texts:
            loc = page.get_by_text(text, exact=False)
            n = min(await loc.count(), max_matches)
            for i in range(n):
                el = loc.nth(i)
                try:
                    if not await el.is_visible():
                        continue
                    await el.click(timeout=per_timeout_ms)
                    return f"text:{text}"
                except Exception:
                    continue
    except Exception:
        pass
    return None


async def accept_consent(page):
    """Tick terms/privacy/consent checkboxes that block the submit button."""
    try:
        boxes = page.locator("input[type=checkbox]")
        n = min(await boxes.count(), 10)
        for i in range(n):
            el = boxes.nth(i)
            try:
                if not await el.is_visible() or await el.is_checked():
                    continue
                label = await el.evaluate(
                    "e => (e.labels && e.labels[0] ? e.labels[0].innerText : '')"
                    " + ' ' + (e.getAttribute('aria-label') || '')")
            except Exception:
                continue
            if re.search(r"agree|terms|privacy|consent|policy|18|adult",
                         label or "", re.I):
                try:
                    await el.check(timeout=1500)
                except Exception:
                    pass
    except Exception:
        pass


async def fill_companions(page):
    """Fill name/email/zip/password inputs alongside the phone so
    multi-field forms pass validation. Returns the filled field labels."""
    filled = []
    try:
        inputs = page.locator("input")
        n = min(await inputs.count(), 40)
    except Exception:
        return filled
    for i in range(n):
        el = inputs.nth(i)
        try:
            if not await el.is_visible():
                continue
            t = (await el.get_attribute("type") or "").lower()
            if t in ("radio", "checkbox", "submit", "button", "image",
                     "hidden", "file", "color", "range"):
                continue
            nm = (await el.get_attribute("name") or "").lower()
            pid = (await el.get_attribute("id") or "").lower()
            ph = (await el.get_attribute("placeholder") or "").lower()
            ac = (await el.get_attribute("autocomplete") or "").lower()
            blob = nm + " " + pid + " " + ph + " " + ac
            # Birthday fields (Google account creation uses type=tel for
            # day/year). Fill them before the tel exclusion below.
            if nm in ("day", "month", "year", "birthday", "dob"):
                val = {"day": "14", "month": "5", "year": "1990",
                       "birthday": "05/14/1990", "dob": "05/14/1990"}[nm]
                try:
                    await el.fill(val, timeout=1500)
                    filled.append(nm)
                except Exception:
                    pass
                continue
            if ("phone" in blob or "mobile" in blob or "cell" in blob
                    or "msisdn" in blob or "whatsapp" in blob
                    or t == "tel"):
                continue  # the phone field itself
            val = None
            if t == "email" or "email" in blob or "e-mail" in blob:
                val = PERSONA["email"]
            elif "first" in blob and "name" in blob:
                val = PERSONA["first"]
            elif "last" in blob and "name" in blob:
                val = PERSONA["last"]
            elif ("name" in blob and "screen" not in blob
                    and "sort" not in blob and "user" not in blob):
                val = PERSONA["name"]
            elif t == "password" or "password" in blob:
                val = PERSONA["password"]
            elif ("zip" in blob or "postal" in blob or "postcode" in blob):
                val = PERSONA["zip"]
            elif t == "date" or "birthday" in blob or "birth" in blob:
                val = "05/14/1990"
            if val is not None:
                try:
                    await el.fill(val, timeout=1500)
                    filled.append((blob.strip() or t or "input")[:40])
                except Exception:
                    pass
        except Exception:
            continue
    return filled


async def fill_selects(page):
    """Pick persona options on visible <select>s (country US, gender,
    birthday month/day). Returns the picked option texts."""
    picked = []
    try:
        sels = page.locator("select")
        n = min(await sels.count(), 12)
    except Exception:
        return picked
    for i in range(n):
        sel = sels.nth(i)
        try:
            if not await sel.is_visible():
                continue
            opts = await sel.locator("option").all()
            texts = []
            for o in opts:
                try:
                    texts.append(((await o.inner_text()) or "").strip())
                except Exception:
                    texts.append("")
            for want in SELECT_WANTS:
                idx = next((j for j, t in enumerate(texts)
                            if t.lower() == want), None)
                if idx is None:
                    idx = next((j for j, t in enumerate(texts)
                                if want in t.lower()), None)
                if idx is not None:
                    val = await opts[idx].get_attribute("value")
                    try:
                        if val:
                            await sel.select_option(value=val)
                        else:
                            await sel.select_option(index=idx)
                        picked.append(texts[idx][:20])
                        break
                    except Exception:
                        pass
        except Exception:
            continue
    return picked


# Combobox label -> option text to pick.  Used by pick_comboboxes for
# custom dropdowns (Material Design, etc.) that are not native <select>s.
COMBOBOX_WANTS = {
    "month": "may",
    "gender": "female",
    "sex": "female",
    "country": "united states",
    "day": "14",
    "year": "1990",
}
# Option texts that mean the combobox already has a value selected.
COMBOBOX_DONE = {
    "may", "january", "february", "march", "april", "june", "july",
    "august", "september", "october", "november", "december",
    "female", "male", "united states", "+1",
}


async def pick_comboboxes(page):
    """Select values in custom combobox dropdowns (Month, Gender, Country).

    Handles role=combobox elements that open a listbox of role=option items
    (Material Design, custom JS dropdowns).  Native <select>s are handled by
    fill_selects; this covers the custom-widget case.
    """
    picked = []
    try:
        combos = page.get_by_role("combobox")
        n = min(await combos.count(), 10)
    except Exception:
        return picked
    for i in range(n):
        el = combos.nth(i)
        try:
            if not await el.is_visible():
                continue
            txt = ((await el.inner_text()) or "").strip().lower()
            if not txt or txt in COMBOBOX_DONE:
                continue  # already has a value, or empty
            want = None
            for label, val in COMBOBOX_WANTS.items():
                if label in txt:
                    want = val
                    break
            if want is None:
                continue
            # Open the dropdown: click the combobox or its parent.
            opened = False
            for target in (el, el.locator("xpath=..")):
                try:
                    await target.click(force=True, timeout=2000)
                    opened = True
                    break
                except Exception:
                    continue
            if not opened:
                continue
            await page.wait_for_timeout(600)
            # Click the matching option in the opened listbox.
            opt = page.get_by_role("option", name=want, exact=False)
            nopt = min(await opt.count(), 5)
            for j in range(nopt):
                o = opt.nth(j)
                try:
                    if await o.is_visible():
                        await o.click(timeout=1500)
                        picked.append(txt)
                        break
                except Exception:
                    continue
        except Exception:
            continue
    return picked


async def pick_country(page):
    """Set a country-code selector to United States (+1).

    Handles three shapes seen in the wild: a native <select> (fill_selects
    already covers it), a custom dropdown button showing "+971"-style text,
    and a modal with a search box. Returns the picked label or None.
    """
    picked = None
    try:
        loc = page.get_by_text(re.compile(r"^\s*\+\d{1,4}\s*$"))
        n = min(await loc.count(), 6)
        for i in range(n):
            el = loc.nth(i)
            try:
                if not await el.is_visible():
                    continue
                await el.click(timeout=1500)
                await page.wait_for_timeout(700)
                break
            except Exception:
                continue
        # Search box inside the opened dropdown/modal, if any.
        for ph in ("search", "country"):
            try:
                search = page.get_by_placeholder(re.compile(ph, re.I))
                if await search.count() > 0:
                    await search.first.fill("United States", timeout=1500)
                    await page.wait_for_timeout(700)
                    break
            except Exception:
                continue
        # Click the United States / +1 result.
        result = page.get_by_text(re.compile(r"united states|\+1\b", re.I))
        n2 = min(await result.count(), 8)
        for j in range(n2):
            r = result.nth(j)
            try:
                if await r.is_visible():
                    await r.click(timeout=1500)
                    picked = "united states"
                    break
            except Exception:
                continue
    except Exception:
        pass
    return picked


async def walk_form(page, res, max_steps=3):
    """Fill visible form fields, submit, and re-probe for a phone field.

    Multi-step forms (phone on a later step) and email-first forms (fill
    email -> continue -> phone appears) never expose the phone field on the
    first screen, so the plain find->fill->submit path misses them. Returns
    (pin, otp_head): pin is the phone locator if one appeared, otp_head is
    the OTP page text if an OTP screen appeared without a phone field.
    """
    tried = set()
    last_url = None
    for step in range(max_steps):
        comp = await fill_companions(page)
        picked = await fill_selects(page)
        combo = await pick_comboboxes(page)
        if comp or picked or combo:
            res["steps"].append("walk:" + ",".join((comp + picked + combo)[:4]))
        await accept_consent(page)
        texts = [t for t in SUBMIT_TEXTS + STORE_TEXTS if t not in tried]
        clicked = await click_any(page, texts)
        if clicked:
            res["steps"].append(f"walk{step}:submit:{clicked}")
            # Mark this text as tried so the next iteration moves on to a
            # different submit target (e.g. "sign up" nav link -> "next" form
            # button on multi-step signups).
            tried.add(clicked.split(":", 1)[1] if ":" in clicked else clicked)
        await page.wait_for_timeout(1300)
        # If the URL changed the page navigated to a new step — reset tried
        # so the same submit text ("next") can be clicked again on the new
        # page. Multi-step forms reuse the same button per step.
        cur_url = page.url
        if cur_url != last_url:
            tried.clear()
            last_url = cur_url
        pin = await find_phone_input(page, 1.5)
        if pin is not None:
            return pin, None
        hit, head = await otp_hit(page, wait_s=2.0)
        if hit:
            return None, head
    return None, None


async def pass_captcha(page):
    """Best-effort human checks: press-&-hold buttons and robot checkboxes."""
    done = []
    try:
        # Press & hold: target the interactive pill, not the heading that
        # shares its text. get_by_text .first would grab the heading ("Press
        # & Hold to confirm you are a human"), whose box is not the button.
        btn = None
        for loc in (page.get_by_role("button", name="press & hold"),
                    page.get_by_role("link", name="press & hold")):
            try:
                if await loc.count() > 0:
                    btn = loc.first
                    break
            except Exception:
                continue
        if btn is None:
            loc = page.get_by_text("press & hold", exact=False)
            if await loc.count() > 0:
                btn = loc.last  # the button follows the heading in the DOM
        if btn is not None:
            box = await btn.bounding_box()
            if box:
                await page.mouse.move(box["x"] + box["width"] / 2,
                                     box["y"] + box["height"] / 2)
                await page.mouse.down()
                await page.wait_for_timeout(2600)
                await page.mouse.up()
                done.append("hold")
    except Exception:
        pass
    # reCAPTCHA v2/v3 checkbox lives in a child frame; page.get_by_text only
    # sees the main frame, so iterate every frame and click the label.
    try:
        frames = [page.main_frame] + list(page.frames)
        seen_frames = set()
        for fr in frames:
            if fr is None or id(fr) in seen_frames:
                continue
            seen_frames.add(id(fr))
            try:
                loc = fr.get_by_text("i'm not a robot", exact=False)
                if await loc.count() > 0:
                    await loc.first.click(timeout=1500)
                    done.append("robot")
                    break
            except Exception:
                continue
    except Exception:
        pass
    return done


WEAK_OTP_RE = re.compile(
    r"\bverif(?:y|ication) code\b|\bone[- ]time (?:pass)?code\b", re.I)


async def code_input_present(page):
    """True when the page has a visible code/passcode input."""
    try:
        inputs = page.locator("input")
        n = min(await inputs.count(), 40)
        singles = 0
        for i in range(n):
            el = inputs.nth(i)
            try:
                if not await el.is_visible():
                    continue
                ac = (await el.get_attribute("autocomplete") or "").lower()
                nm = (await el.get_attribute("name") or "").lower()
                pid = (await el.get_attribute("id") or "").lower()
                ph = (await el.get_attribute("placeholder") or "").lower()
                im = (await el.get_attribute("inputmode") or "").lower()
                ml = (await el.get_attribute("maxlength") or "")
                typ = (await el.get_attribute("type") or "").lower()
                blob = nm + " " + pid + " " + ph
                if "one-time-code" in ac:
                    return True
                # Fields that merely contain the word "code" but are not OTPs.
                if any(k in blob for k in (
                        "zip", "postal", "country", "promo", "coupon",
                        "gift", "discount", "referral", "area", "search",
                        "postcode", "sort code", "swift")):
                    continue
                digitish = (im == "numeric"
                            or (ml.isdigit() and 4 <= int(ml) <= 8)
                            or (typ == "tel"
                                and ml.isdigit() and 4 <= int(ml) <= 8))
                strong = any(k in blob for k in (
                    "otp", "one-time", "onetime", "passcode",
                    "verification code", "security code", "sms code",
                    "auth code", "confirmation code", "digit code"))
                if strong:
                    return True
                # A bare "code"/"pin" only counts if the field is digit-shaped.
                if digitish and any(k in blob for k in ("code", "pin")):
                    return True
                if im == "numeric" and ml.isdigit() and 4 <= int(ml) <= 8:
                    return True
                if ml == "1" and typ in ("", "tel", "number", "text"):
                    singles += 1
            except Exception:
                continue
        return singles >= 4
    except Exception:
        return False


async def otp_hit(page, wait_s=0.0):
    end = time.monotonic() + wait_s
    while True:
        try:
            t = (await page.inner_text("body"))[:6000]
        except Exception:
            t = ""
        strong = OTP_RE.search(t)
        weak = WEAK_OTP_RE.search(t)
        if strong or (weak and await code_input_present(page)):
            return True, t[:300]
        if time.monotonic() >= end:
            return False, t[:300]
        await asyncio.sleep(0.4)


async def shot(page, path):
    if not TAKE_SHOTS:
        return
    try:
        path = Path(path)
        if not path.suffix:
            path = Path(str(path) + ".png")
        await page.screenshot(path=str(path), timeout=8000)
    except Exception:
        pass


async def wait_ready(page, timeout_s=8.0):
    """Wait for an SPA to render something interactive before probing.
    Bot-check interstitials ("Performing security verification", "Confirm
    you're human") do not count as ready: keep waiting for the real page."""
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        try:
            n = await page.locator(
                "input:visible, button:visible, a:visible").count()
        except Exception:
            n = 0
        try:
            t = (await page.inner_text("body")) or ""
        except Exception:
            t = ""
        botwall = re.search(
            r"security verification|verifying\.\.\.|confirm you're human"
            r"|press & hold|checking if the site connection", t, re.I)
        if n > 0 and len(t.strip()) > 40 and not botwall:
            return
        await asyncio.sleep(0.5)


async def run_site(browser, sem, idx, site, phone, out_root, otp_wait=6.0):
    name, url = site
    fill = national_number(phone)
    res = {"idx": idx, "name": name, "url": url, "filled": fill,
           "status": "unknown", "steps": []}
    t0 = time.monotonic()
    async with sem:
        ctx = await browser.new_context(
            viewport={"width": 1366, "height": 900}, locale="en-US",
            user_agent=UA, ignore_https_errors=True)
        await ctx.add_init_script(STEALTH)
        try:
            # Order flows gate the store list on geolocation ("Location access
            # disabled" otherwise); granting it lets the walker proceed.
            await ctx.grant_permissions(["geolocation"],
                                        origin="https://*")
        except Exception:
            pass
        page = await ctx.new_page()
        site_dir = out_root / name  # key by name: no stale cross-run evidence
        site_dir.mkdir(parents=True, exist_ok=True)
        try:
            for attempt in range(2):
                try:
                    await page.goto(url, wait_until="domcontentloaded",
                                    timeout=15000)
                    break
                except Exception:
                    if attempt == 1:
                        raise
                    await page.wait_for_timeout(1500)
            try:
                await page.wait_for_load_state("networkidle", timeout=2500)
            except Exception:
                pass
            await wait_ready(page, 8.0)
            await shot(page, site_dir / "1_home")
            await dismiss_banner(page)

            hit, head = await otp_hit(page)
            if hit and await find_phone_input(page, 0.5) is None:
                res["status"], res["page_text"] = "otp_already", head
                return res

            pin = await find_phone_input(page, 2.0)
            if pin is None:
                # Persistent loop: click candidate affordances one at a time,
                # re-probing for a phone input after each. Interstitials
                # ("How will you use Venmo?"), phone tabs and consent walls
                # all sit between the homepage and the phone field.
                for text in CANDIDATES:
                    clicked = await click_any(page, [text])
                    if clicked:
                        res["steps"].append(f"click:{clicked}")
                        await page.wait_for_timeout(1300)
                        await shot(page, site_dir / f"s{len(res['steps'])}")
                        pin = await find_phone_input(page, 1.5)
                        if pin is not None:
                            break
                    hit, head = await otp_hit(page)
                    if hit and await find_phone_input(page, 0.3) is None:
                        res["status"], res["page_text"] = "otp_after_click", head
                        return res

            if pin is None:
                # Last resort: human-check interstitials (press & hold,
                # robot checkbox) can hide the form behind them.
                cap = await pass_captcha(page)
                if cap:
                    res["steps"].append(f"captcha:{'+'.join(cap)}")
                    await page.wait_for_timeout(1500)
                    pin = await find_phone_input(page, 2.0)

            if pin is None:
                # Multi-step / email-first forms: fill what is visible,
                # submit, and re-probe. The phone field may sit on a later
                # step or appear after an email login.
                pin, head = await walk_form(page, res)
                if head is not None:
                    res["status"], res["page_text"] = "OTP", head
                    return res

            if pin is None:
                res["status"] = "no_phone_field"
                try:
                    res["page_text"] = (await page.inner_text("body"))[:300]
                except Exception:
                    res["page_text"] = ""
                return res

            picked = await fill_selects(page)
            if picked:
                res["steps"].append("selects:" + ",".join(picked[:4]))
                await page.wait_for_timeout(600)
                pin = await find_phone_input(page, 2.0) or pin

            try:
                await pin.fill(fill, timeout=3000)
            except Exception as e:
                res["status"] = "fill_failed"
                res["error"] = str(e)[:160]
                return res
            comp = await fill_companions(page)
            if comp:
                res["steps"].append("companions:" + ",".join(comp[:4]))
            await accept_consent(page)
            ctry = await pick_country(page)
            if ctry:
                res["steps"].append("country:" + ctry)
            cap = await pass_captcha(page)
            if cap:
                res["steps"].append("captcha:" + "+".join(cap))
            await page.wait_for_timeout(600)
            await shot(page, site_dir / "4_filled")

            clicked = await click_any(page, SUBMIT_TEXTS)
            res["steps"].append(f"submit:{clicked}")
            hit, head = await otp_hit(page, wait_s=otp_wait)
            if not hit:
                # Retry once: Enter in the phone field, then submit again.
                try:
                    await pin.press("Enter")
                except Exception:
                    pass
                hit, head = await otp_hit(page, wait_s=3.0)
            if not hit:
                clicked = await click_any(page, SUBMIT_TEXTS)
                if clicked:
                    res["steps"].append(f"submit2:{clicked}")
                hit, head = await otp_hit(page, wait_s=3.0)
            await shot(page, site_dir / "5_final")
            res["final_url"] = page.url
            res["code_input"] = await code_input_present(page)
            if hit:
                res["status"], res["page_text"] = "OTP", head
            else:
                res["status"], res["page_text"] = "submitted_no_otp", head
            return res
        except Exception as e:
            res["status"] = "error"
            res["error"] = f"{type(e).__name__}: {str(e)[:160]}"
            return res
        finally:
            res["ms"] = int((time.monotonic() - t0) * 1000)
            try:
                await ctx.close()
            except Exception:
                pass


async def main_async(args):
    phone = args.phone
    if args.bulk3:
        from sites_bulk3 import BULK3_SITES
        sites = list(BULK3_SITES)
    elif args.bulk2:
        from sites_bulk2 import BULK2_SITES
        sites = list(BULK2_SITES)
    elif args.bulk:
        from sites_bulk import BULK_SITES
        sites = list(BULK_SITES)
    elif args.niche:
        sites = list(NICHE_SITES)
    elif args.extra:
        from sites_extra import EXTRA_SITES
        sites = list(EXTRA_SITES)
    elif args.more:
        from sites_more import MORE_SITES
        sites = list(MORE_SITES)
    elif args.more2:
        from sites_more2 import MORE2_SITES
        sites = list(MORE2_SITES)
    elif args.more3:
        from sites_more3 import MORE3_SITES
        sites = list(MORE3_SITES)
    elif args.more4:
        from sites_more4 import MORE4_SITES
        sites = list(MORE4_SITES)
    elif args.more5:
        from sites_more5 import MORE5_SITES
        sites = list(MORE5_SITES)
    elif args.more6:
        from sites_more6 import MORE6_SITES
        sites = list(MORE6_SITES)
    elif args.more7:
        from sites_more7 import MORE7_SITES
        sites = list(MORE7_SITES)
    elif args.sites and args.sites != "all":
        names = set(args.sites.split(","))
        sites = [s for s in SITES if s[0] in names]
        for unknown in sorted(names - {s[0] for s in sites}):
            print(f"# skipped unknown site: {unknown}", flush=True)
    else:
        sites = list(SITES)
    if args.n > 0:
        sites = sites[:args.n]
    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    results_path = out_root / "results.jsonl"
    sem = asyncio.Semaphore(args.concurrency)
    t0 = time.monotonic()
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=not args.headed,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"])
        async def delayed(idx, site):
            if args.stagger:
                await asyncio.sleep(args.stagger * (idx - 1))
            return await run_site(browser, sem, idx, site, phone, out_root,
                                  args.otp_wait)

        tasks = [delayed(i, s) for i, s in enumerate(sites, start=1)]

        async def emit(task):
            res = await task
            with open(results_path, "a") as f:
                f.write(json.dumps(res) + "\n")
            print(json.dumps(res), flush=True)
            return res

        done = 0
        for coro in asyncio.as_completed(tasks):
            await emit(coro)
            done += 1
            print(f"# progress {done}/{len(sites)} "
                  f"({time.monotonic() - t0:.1f}s)", flush=True)
        await browser.close()
    print(f"# BATCH DONE {len(sites)} sites in {time.monotonic() - t0:.1f}s",
          flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phone")
    ap.add_argument("--sites", default="all")
    ap.add_argument("--niche", action="store_true",
                    help="run the niche candidate set from sites_niche.py")
    ap.add_argument("--bulk", action="store_true",
                    help="run the bulk candidate set from sites_bulk.py")
    ap.add_argument("--bulk2", action="store_true",
                    help="run the bulk2 candidate set from sites_bulk2.py")
    ap.add_argument("--bulk3", action="store_true",
                    help="run the bulk3 candidate set from sites_bulk3.py")
    ap.add_argument("--extra", action="store_true",
                    help="run the extra candidate set from sites_extra.py")
    ap.add_argument("--more", action="store_true",
                    help="run the more candidate set from sites_more.py")
    ap.add_argument("--more2", action="store_true",
                    help="run the second gap batch from sites_more2.py")
    ap.add_argument("--more3", action="store_true",
                    help="run the loyalty/QSR batch from sites_more3.py")
    ap.add_argument("--more4", action="store_true",
                    help="run the fast-casual batch from sites_more4.py")
    ap.add_argument("--more5", action="store_true",
                    help="run the betting/fantasy batch from sites_more5.py")
    ap.add_argument("--more6", action="store_true",
                    help="run the telecom/insurance/grocery batch from sites_more6.py")
    ap.add_argument("--more7", action="store_true",
                    help="run the verified-class batch from sites_more7.py")
    ap.add_argument("--n", type=int, default=0)
    ap.add_argument("--concurrency", type=int, default=10)
    ap.add_argument("--stagger", type=float, default=0.0,
                    help="seconds between successive site starts")
    ap.add_argument("--otp-wait", type=float, default=6.0,
                    help="seconds to wait for the OTP screen after submit")
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--no-shots", action="store_true",
                    help="skip screenshots; verify via HTML inspection only "
                         "(faster). Use --headed + shots for ambiguous sites.")
    ap.add_argument("--out", default="logs/otp_batch")
    args = ap.parse_args()
    global TAKE_SHOTS
    TAKE_SHOTS = not args.no_shots
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
