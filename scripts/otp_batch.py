#!/usr/bin/env python3
"""Batch phone-OTP runner — 322 live sites (150 phone-auth + 172 niche).

Flow template (proven on tinder.com 2026-12-06: Log in -> "Log in with phone
number" -> input[name=phone_number] -> Next -> "Enter your code ... We sent a
one-time passcode to 15551234567"):

  1. open homepage, settle (networkidle capped + pause)
  2. if a phone input is already on the page, use it
  3. else click a login/signup entry ("log in", "sign up", ...)
  4. else click a phone option ("log in with phone", "continue with phone", ...)
  5. fill the US number, click Next/Continue/Send code
  6. success only when the page shows an OTP screen

Evidence per site: logs/otp_batch/<nnn>_<name>/<step>.png + one JSON line in
logs/otp_batch/results.jsonl. Nothing is declared "sent" without an OTP screen
or the caller seeing the SMS.

Usage: python3 scripts/otp_batch.py [phone] [max_sites] [start_index]
"""
import json
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

# Import-safe defaults. main() calls parse_argv(), so importing this module
# (e.g. otp_fast.py pulling in SITES) never reads the importer's command line
# or touches the filesystem at import time.
PHONE = "15551234567"
MAX_SITES = 0
START = 0
NAMES = None

OUT = Path("logs/otp_batch")


def parse_argv():
    """Read the positional CLI: [phone] [max_sites] [start_index] [names]."""
    global PHONE, MAX_SITES, START, NAMES
    argv = sys.argv

    def arg_int(i):
        try:
            return int(argv[i]) if len(argv) > i else 0
        except ValueError:
            return 0

    PHONE = (argv[1] if len(argv) > 1
             and not argv[1].startswith("-") else "15551234567")
    MAX_SITES = arg_int(2)
    START = arg_int(3)
    NAMES = (set(argv[4].split(",")) if len(argv) > 4 and argv[4]
             and not argv[4].startswith("--") else None)
    OUT.mkdir(parents=True, exist_ok=True)

# The OTP screen, not the landing page. This is the lesson from the 52-preset
# run: a regex like "code|verify" matches homepage noise ("Skip to main
# content", cookie banners). Require a passcode/one-time-code phrase.
OTP_RE = re.compile(
    r"(?:enter (?:the |your )?(?:one[- ]time )?(?:code|passcode|pin)\b"
    r"|\bwe (?:just )?(?:sent|texted)\b[^.]{0,80}\b(?:code|passcode|pin)\b"
    r"|\bresend (?:the )?code\b"
    r"|\bdidn'?t get (?:a |the )?(?:code|text)\b"
    r"|\benter (?:the )?\d[- ]digit\b"
    r"|\b(?:code|passcode|pin)\b[^.]{0,30}\b(?:was|has been|is)\b"
    r"[^.]{0,10}\b(?:sent|texted)\b"
    r"|\b(?:sent|texted)\b[^.]{0,60}\bto your (?:phone|number|mobile)\b"
    r"|\bcheck your (?:phone|text messages|messages|texts)\b"
    r"|\bcode (?:is )?on its way\b"
    r"|\benter (?:the )?code (?:we|that we) (?:sent|texted)\b"
    r"|\benter (?:the )?otp\b"
    r"|\botp (?:was |has been )?(?:sent|texted)\b)",
    re.I)

ENTRY_TEXTS = ["log in", "sign in", "sign up", "get started", "join",
               "create account", "continue"]
PHONE_TEXTS = ["log in with phone", "sign in with phone",
               "continue with phone", "sign up with phone", "use phone",
               "with phone number", "phone number", "phone"]
SUBMIT_TEXTS = ["next", "continue", "send code", "get code", "send",
                "verify", "submit", "sign up", "log in", "create account",
                "register", "join", "get started", "confirm", "create"]

SITES = [
    # --- Dating / phone-first social (39) ---
    ("tinder", "https://tinder.com/?lang=en"),
    ("bumble", "https://bumble.com/get-started"),
    ("hinge", "https://hinge.com/"),
    ("okcupid", "https://www.okcupid.com/signup"),
    ("pof", "https://www.pof.com/signup.aspx"),
    ("match", "https://www.match.com/registration/"),
    ("zoosk", "https://www.zoosk.com/registration"),
    ("skout", "https://www.skout.com/join"),
    ("tagged", "https://www.tagged.com/register"),
    ("meetme", "https://www.meetme.com/register"),
    ("jaumo", "https://www.jaumo.com/en/signup"),
    ("lovoo", "https://www.lovoo.com/registration"),
    ("badoo", "https://badoo.com/signup/"),
    ("mamba", "https://mamba.ru/registration"),
    ("blackpeoplemeet", "https://www.blackpeoplemeet.com/registration/"),
    ("eharmony", "https://www.eharmony.com/registration/"),
    ("jdate", "https://www.jdate.com/registration/"),
    ("christianmingle", "https://www.christianmingle.com/registration/"),
    ("ourtime", "https://www.ourtime.com/registration/"),
    ("silversingles", "https://www.silversingles.com/registration/"),
    ("elitesingles", "https://www.elitesingles.com/registration/"),
    ("coffeemeetsbagel", "https://coffeemeetsbagel.com/"),
    ("theleague", "https://www.theleague.com/"),
    ("feeld", "https://feeld.co/"),
    ("thursday", "https://www.thursday.co/"),
    ("luxy", "https://www.luxy.com/"),
    ("seeking", "https://www.seeking.com/"),
    ("ashleymadison", "https://www.ashleymadison.com/"),
    ("adultfriendfinder", "https://adultfriendfinder.com/"),
    ("fetlife", "https://fetlife.com/"),
    ("kinkd", "https://kinkd.app/"),
    ("3fun", "https://www.3fun.com/"),
    ("pure", "https://pure.app/"),
    ("fruitz", "https://fruitz.io/"),
    ("once", "https://once.com/"),
    ("topface", "https://topface.com/"),
    ("datemyage", "https://www.datemyage.com/"),
    ("anastasiadate", "https://www.anastasiadate.com/"),
    ("loveswans", "https://www.loveswans.com/"),

    # --- Social / messaging (14) ---
    ("telegram", "https://web.telegram.org/a/"),
    ("instagram", "https://www.instagram.com/accounts/emailsignup/"),
    ("facebook", "https://www.facebook.com/reg/"),
    ("tiktok", "https://www.tiktok.com/signup"),
    ("x", "https://x.com/i/flow/signup"),
    ("vk", "https://vk.com/join"),
    ("snapchat", "https://accounts.snapchat.com/accounts/signup"),
    ("discord", "https://discord.com/register"),
    ("reddit", "https://www.reddit.com/register/"),
    ("pinterest", "https://www.pinterest.com/signup/"),
    ("linkedin", "https://www.linkedin.com/signup"),
    ("spotify", "https://www.spotify.com/signup"),
    ("twitch", "https://www.twitch.tv/signup"),
    ("zoom", "https://zoom.us/signup"),

    # --- Fintech / banking (19) ---
    ("venmo", "https://account.venmo.com/signup"),
    ("cashapp", "https://cash.app/signup"),
    ("chime", "https://www.chime.com/signup/"),
    ("varo", "https://www.varo.com/signup"),
    ("current", "https://current.com/signup"),
    ("dave", "https://dave.com/signup"),
    ("moneylion", "https://www.moneylion.com/signup"),
    ("sofi", "https://www.sofi.com/signup/"),
    ("acorns", "https://www.acorns.com/signup/"),
    ("stash", "https://www.stash.com/signup"),
    ("webull", "https://www.webull.com/signup"),
    ("public", "https://public.com/signup"),
    ("etoro", "https://www.etoro.com/register/"),
    ("revolut", "https://www.revolut.com/signup/"),
    ("klarna", "https://www.klarna.com/us/signup/"),
    ("affirm", "https://www.affirm.com/signup"),
    ("afterpay", "https://www.afterpay.com/en-US/sign-up"),
    ("zip", "https://zip.co/us/signup"),
    ("sezzle", "https://sezzle.com/signup"),

    # --- Delivery / food (17) ---
    ("doordash", "https://www.doordash.com/"),
    ("instacart", "https://www.instacart.com/signup"),
    ("gopuff", "https://www.gopuff.com/signup"),
    ("shipt", "https://www.shipt.com/signup"),
    ("postmates", "https://postmates.com/signup"),
    ("caviar", "https://trycaviar.com/signup"),
    ("favor", "https://favordelivery.com/signup"),
    ("dumpling", "https://dumpling.us/signup"),
    ("deliveroo", "https://deliveroo.com/signup"),
    ("skipthedishes", "https://www.skipthedishes.com/signup"),
    ("ritual", "https://ritual.com/signup"),
    ("waitr", "https://waitr.com/signup"),
    ("bitesquad", "https://bitesquad.com/signup"),
    ("saucey", "https://saucey.com/signup"),

    # --- Marketplace / local (6) ---
    ("nextdoor", "https://nextdoor.com/signup/"),
    ("offerup", "https://offerup.com/signup"),
    ("varagesale", "https://www.varagesale.com/signup"),
    ("wallapop", "https://wallapop.com/signup"),
    ("fivemiles", "https://5miles.com/signup"),
    ("letgo", "https://letgo.com/signup"),

    # --- Travel / cars (6) ---
    ("turo", "https://turo.com/signup"),
    ("getaround", "https://www.getaround.com/signup"),
    ("zipcar", "https://www.zipcar.com/signup"),
    ("trip", "https://www.trip.com/signup"),
    ("hopper", "https://www.hopper.com/signup"),
    ("airbnb", "https://www.airbnb.com/signup"),

    # --- Retail / payments (6) ---
    ("amazon", "https://www.amazon.com/ap/register"),
    ("walmart", "https://www.walmart.com/account/signup"),
    ("ebay", "https://www.ebay.com/reg"),
    ("temu", "https://www.temu.com/signup.html"),
    ("shein", "https://www.shein.com/user/auth/register"),
    ("paypal", "https://www.paypal.com/us/webapps/mpp/account-selection"),

    # --- Investing / crypto (3) ---
    ("robinhood", "https://robinhood.com/signup"),
    ("binance", "https://accounts.binance.com/en/register"),
    ("coinbase", "https://www.coinbase.com/signup"),

    # --- Rideshare (15) ---
    ("uber", "https://www.uber.com/us/en/signup/"),
    ("lyft", "https://www.lyft.com/rider/signup"),
    ("grab", "https://www.grab.com/"),
    ("gojek", "https://www.gojek.com/signup/"),
    ("ola", "https://www.olacabs.com/signup"),
    ("didi", "https://www.didiglobal.com/signup"),
    ("bolt", "https://bolt.eu/en/signup/"),
    ("careem", "https://www.careem.com/signup/"),
    ("freenow", "https://www.freenow.com/signup/"),
    ("gett", "https://gett.com/signup/"),
    ("via", "https://ridewithvia.com/signup/"),
    ("curb", "https://gocurb.com/signup/"),
    ("arro", "https://www.ridearro.com/signup/"),
    ("flywheel", "https://www.flywheel.com/signup/"),
    ("juno", "https://www.gojuno.com/signup/"),

    # --- International food (6) ---
    ("swiggy", "https://www.swiggy.com/signup"),
    ("zomato", "https://www.zomato.com/signup"),
    ("foodpanda", "https://www.foodpanda.com/signup"),
    ("glovo", "https://glovoapp.com/signup"),
    ("rappi", "https://www.rappi.com/signup"),
    ("ifood", "https://www.ifood.com.br/signup"),

    # --- India commerce (7) ---
    ("flipkart", "https://www.flipkart.com/account/login"),
    ("myntra", "https://www.myntra.com/login"),
    ("meesho", "https://www.meesho.com/signup"),
    ("snapdeal", "https://www.snapdeal.com/login"),
    ("paytm", "https://paytm.com/signup"),
    ("phonepe", "https://www.phonepe.com/signup"),
    ("mobikwik", "https://www.mobikwik.com/signup"),

    # --- Asia commerce / apps (12) ---
    ("alipay", "https://www.alipay.com/"),
    ("taobao", "https://www.taobao.com/"),
    ("jd", "https://www.jd.com/"),
    ("shopee", "https://shopee.com/signup"),
    ("lazada", "https://www.lazada.com/signup"),
    ("tokopedia", "https://www.tokopedia.com/signup"),
    ("bukalapak", "https://www.bukalapak.com/signup"),
    ("coupang", "https://www.coupang.com/signup"),
    ("toss", "https://toss.im/signup"),
    ("naver", "https://nid.naver.com/user2/join/joinIntro"),
    ("kakao", "https://accounts.kakao.com/weblogin/create_account"),
    ("line", "https://www.line.me/en/"),
]

try:  # optional niche candidate set (home services, gyms, etc.)
    from sites_niche import NICHE_SITES
except Exception:  # pragma: no cover - niche set is optional
    NICHE_SITES = []
SITES += NICHE_SITES

try:  # optional scavenged set (the 40-60 push: phone-first services)
    from sites_scav import SCAVENGED_SITES
except Exception:  # pragma: no cover - scavenged set is optional
    SCAVENGED_SITES = []
SITES += SCAVENGED_SITES

try:  # optional bulk set (~500-candidate scavenger; most won't work)
    from sites_bulk import BULK_SITES
except Exception:  # pragma: no cover - bulk set is optional
    BULK_SITES = []
SITES += BULK_SITES

try:  # optional bulk2 set (under-covered phone-first categories)
    from sites_bulk2 import BULK2_SITES
except Exception:  # pragma: no cover - bulk2 set is optional
    BULK2_SITES = []
SITES += BULK2_SITES

try:  # optional bulk3 set (old-bomber references + appointment scavenging)
    from sites_bulk3 import BULK3_SITES
except Exception:  # pragma: no cover - bulk3 set is optional
    BULK3_SITES = []
SITES += BULK3_SITES

try:  # extra high-OTP-probability candidates (2026-12-09)
    from sites_extra import EXTRA_SITES
except Exception:  # pragma: no cover - extra set is optional
    EXTRA_SITES = []
SITES += EXTRA_SITES

try:  # more phone-first candidates: food chains, auto, salon, ticketing (2026-12-09)
    from sites_more import MORE_SITES
except Exception:  # pragma: no cover - more set is optional
    MORE_SITES = []
SITES += MORE_SITES

try:  # second gap batch: auto parts, travel, pharmacy, retail (2026-12-10)
    from sites_more2 import MORE2_SITES
except Exception:  # pragma: no cover - more2 set is optional
    MORE2_SITES = []
SITES += MORE2_SITES

try:  # loyalty/QSR phone-auth batch (2026-12-10)
    from sites_more3 import MORE3_SITES
except Exception:  # pragma: no cover - more3 set is optional
    MORE3_SITES = []
SITES += MORE3_SITES

try:  # final fast-casual/restaurant batch (2026-12-10)
    from sites_more4 import MORE4_SITES
except Exception:  # pragma: no cover - more4 set is optional
    MORE4_SITES = []
SITES += MORE4_SITES

try:  # betting/fantasy/sweepstakes (2026-12-10)
    from sites_more5 import MORE5_SITES
except Exception:  # pragma: no cover - more5 set is optional
    MORE5_SITES = []
SITES += MORE5_SITES

try:  # telecom/insurance/grocery/travel (2026-12-10)
    from sites_more6 import MORE6_SITES
except Exception:  # pragma: no cover - more6 set is optional
    MORE6_SITES = []
SITES += MORE6_SITES

try:  # same classes as verified senders (2026-12-10)
    from sites_more7 import MORE7_SITES
except Exception:  # pragma: no cover - more7 set is optional
    MORE7_SITES = []
SITES += MORE7_SITES

# Dedup by name, first occurrence wins (base > niche > scav > bulk).
_seen_names = set()
_deduped = []
for _s in SITES:
    if _s[0] not in _seen_names:
        _seen_names.add(_s[0])
        _deduped.append(_s)
SITES = _deduped


def national_number(phone: str) -> str:
    """Digits for a site's phone field.

    US/CA (+1XXXXXXXXXX or 1XXXXXXXXXX) -> 10-digit national part, because the
    sites' country selector already shows +1. Anything else (international) is
    passed through as digits; the site's country selector must be changed by
    the caller/flow in that case."""
    digits = re.sub(r"[^\d]", "", phone)
    if len(digits) == 11 and digits.startswith("1"):
        return digits[1:]
    return digits


def txt(page, limit=4000):
    try:
        return (page.inner_text("body") or "")[:limit]
    except Exception:
        return ""


def otp_screen(page):
    t = txt(page)
    m = OTP_RE.search(t)
    return (bool(m), t[:300])


def visible_inputs(page):
    out = []
    try:
        for el in page.locator("input").all():
            try:
                if el.is_visible():
                    out.append(el)
            except Exception:
                pass
    except Exception:
        pass
    return out


def find_phone_input(page):
    for el in visible_inputs(page):
        try:
            t = (el.get_attribute("type") or "").lower()
            n = (el.get_attribute("name") or "").lower()
            i = (el.get_attribute("id") or "").lower()
            ph = (el.get_attribute("placeholder") or "").lower()
            if (t == "tel" or "phone" in n or "phone" in i or "phone" in ph
                    or "mobile" in n or "mobile" in ph):
                return el
        except Exception:
            pass
    return None


def click_any(page, texts, timeout=2500):
    for text in texts:
        for role in ("link", "button"):
            try:
                loc = page.get_by_role(role, name=text, exact=False)
                if loc.count() > 0:
                    loc.first.click(timeout=timeout)
                    return f"{role}:{text}"
            except Exception:
                pass
        try:
            loc = page.get_by_text(text, exact=False)
            if loc.count() > 0:
                loc.first.click(timeout=timeout)
                return f"text:{text}"
        except Exception:
            pass
    return None


def pick_page(ctx, page):
    """Follow the newest non-closed tab (auth often opens a popup)."""
    pages = [p for p in ctx.pages if not p.is_closed()]
    return pages[-1] if pages else page


def shot(page, site_dir, name):
    try:
        page.screenshot(path=str(site_dir / f"{name}.png"), timeout=15000)
    except Exception:
        pass


def run_site(browser, idx, site, phone=None):
    name, url = site
    fill_number = national_number(phone if phone else PHONE)
    site_dir = OUT / f"{idx:03d}_{name}"
    site_dir.mkdir(parents=True, exist_ok=True)
    res = {"idx": idx, "name": name, "url": url,
           "filled": fill_number, "status": "unknown", "steps": []}

    def step(msg):
        res["steps"].append(msg)
        print(f"[{idx:03d} {name}] {msg}", flush=True)

    ctx = browser.new_context(
        viewport={"width": 1366, "height": 900}, locale="en-US",
        user_agent=("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"))
    ctx.add_init_script(
        "Object.defineProperty(navigator,'webdriver',{get:()=>false});")
    page = ctx.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=25000)
        try:
            page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            pass
        time.sleep(1.2)
        page = pick_page(ctx, page)
        shot(page, site_dir, "1_home")

        # An OTP-ish text only ends the run when there is no phone field to
        # fill. Sites like Uber/X show "verification code by text" consent copy
        # next to the phone input; returning there skipped the actual send.
        ok, head = otp_screen(page)
        if ok and find_phone_input(page) is None:
            res["status"] = "otp_already"
            res["page_text"] = head
            return res

        pin = find_phone_input(page)
        if pin is None:
            clicked = click_any(page, ENTRY_TEXTS)
            step(f"entry click: {clicked}")
            time.sleep(2.0)
            page = pick_page(ctx, page)
            shot(page, site_dir, "2_entry")
            ok, head = otp_screen(page)
            if ok and find_phone_input(page) is None:
                res["status"] = "otp_after_entry"
                res["page_text"] = head
                return res
            pin = find_phone_input(page)

        if pin is None:
            clicked = click_any(page, PHONE_TEXTS)
            step(f"phone option click: {clicked}")
            time.sleep(2.0)
            page = pick_page(ctx, page)
            shot(page, site_dir, "3_phone_option")
            pin = find_phone_input(page)

        if pin is None:
            res["status"] = "no_phone_field"
            return res

        try:
            pin.click(timeout=3000)
            pin.fill(fill_number, timeout=3000)
            step(f"filled {fill_number}")
        except Exception as e:
            res["status"] = "fill_failed"
            res["error"] = str(e)[:200]
            return res
        shot(page, site_dir, "4_filled")

        clicked = click_any(page, SUBMIT_TEXTS)
        step(f"submit click: {clicked}")
        time.sleep(4.0)
        page = pick_page(ctx, page)
        shot(page, site_dir, "5_after_submit")

        ok, head = otp_screen(page)
        if ok:
            res["status"] = "OTP"
            res["page_text"] = head
            return res
        res["status"] = "submitted_no_otp"
        res["page_text"] = head
        return res
    except Exception as e:
        res["status"] = "error"
        res["error"] = f"{type(e).__name__}: {str(e)[:200]}"
        return res
    finally:
        try:
            ctx.close()
        except Exception:
            pass


def main():
    parse_argv()
    sites = [s for s in SITES if NAMES is None or s[0] in NAMES]
    if NAMES is None:
        sites = sites[START:]
        if MAX_SITES:
            sites = sites[:MAX_SITES]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=False,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"])
        for i, site in enumerate(sites, start=START + 1):
            r = run_site(browser, i, site)
            with open(OUT / "results.jsonl", "a") as f:
                f.write(json.dumps(r) + "\n")
            print(f"[{i:03d}] {r['name']}: {r['status']}", flush=True)
        browser.close()
    print("BATCH DONE", flush=True)


if __name__ == "__main__":
    main()
