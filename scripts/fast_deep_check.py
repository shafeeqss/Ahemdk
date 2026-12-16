#!/usr/bin/env python3
"""Fast targeted deep check: follow signup flow to phone input on key sites."""

import json
import asyncio
from playwright.async_api import async_playwright

with open("config/presets.json") as f:
    presets = json.load(f)

# Most important sites to check
CRITICAL = [
    "tinder", "bumble", "hinge", "okcupid", "cherry", "her",  # dating
    "geico", "statefarm", "liberty", "policygenius",  # insurance
    "paypal", "robinhood", "revolut", "coinbase", "kraken",  # finance
    "betterhelp", "lyra", "talkspace",  # therapy
    "zillow_rentals", "apartments", "vrbo", "airbnb",  # rentals
    "linkedin", "zocdoc", "avvo",  # professional
    "expedia", "doordash", "uber", "fitbit", "peloton",  # lifestyle
    "healthtap", "teladoc", "calm", "headspace",  # healthcare
    "coursera", "roblox", "steam", "udemy", "khan", "edx",  # edu/gaming
    "angies", "thumbtack", "taskrabbit", "yelp",  # services
]

# Try these signup triggers in order
TRIGGERS = [
    # By role
    ("button", "Sign up", False),
    ("button", "Sign Up", False),
    ("button", "Get started", False),
    ("button", "Join", False),
    ("button", "Create account", False),
    ("button", "Sign up with phone", False),
    # By text
    ("text", "Sign up", False),
    ("text", "Sign Up", False),
    ("text", "Get started", False),
    ("text", "Join", False),
    ("text", "Create account", False),
    ("text", "Sign up with phone", False),
    # By aria
    ("button", "Sign up", True),
]

PHONE_SELECTORS = [
    'input[type="tel"]',
    'input[name="phone"]',
    'input[name="phoneNumber"]',
    'input[name="phone_number"]',
    'input[name="mobile"]',
    'input[name="telephone"]',
    'input[name="cell"]',
    'input[autocomplete="tel"]',
    'input[aria-label*="phone"]',
    'input[aria-label*="Phone"]',
    'input[data-testid*="phone"]',
    'input[name*="phone"]',
    'input[name*="Phone"]',
]

async def try_trigger(page, trigger):
    """Try a trigger. Returns True if clicked."""
    kind, text, exact = trigger
    try:
        if kind == "button":
            el = page.get_by_role("button", name=text, exact=exact)
            if await el.count() > 0:
                await el.first.click()
                return True
        elif kind == "text":
            el = page.get_by_text(text, exact=exact)
            if await el.count() > 0:
                await el.first.click()
                return True
        elif kind == "link":
            el = page.get_by_role("link", name=text, exact=exact)
            if await el.count() > 0:
                await el.first.click()
                return True
    except:
        pass
    return False

async def find_phone(page):
    """Find phone inputs. Returns list of found selectors."""
    found = []
    for sel in PHONE_SELECTORS:
        try:
            elements = await page.query_selector_all(sel)
            if elements:
                for el in elements:
                    try:
                        is_visible = await el.is_visible()
                        is_input = await el.get_attribute("type") or ""
                        name_attr = await el.get_attribute("name") or ""
                        placeholder = await el.get_attribute("placeholder") or ""
                        aria_label = await el.get_attribute("aria-label") or ""
                        autocomplete = await el.get_attribute("autocomplete") or ""
                        tag = await el.evaluate("el => el.tagName")
                        found.append({
                            "selector": sel, "visible": is_visible,
                            "tag": tag, "type": is_input, "name": name_attr,
                            "placeholder": placeholder, "aria-label": aria_label,
                            "autocomplete": autocomplete,
                        })
                    except:
                        pass
        except:
            pass
    return found

async def check_site(preset, browser, context):
    name = preset["name"]
    target = preset["target_site"]
    url = preset["url"]
    
    print(f"  [{name}] {target}")
    
    try:
        page = await context.new_page()
        
        # Navigate
        try:
            resp = await page.goto(url, wait_until="domcontentloaded", timeout=10000)
            status = resp.status if resp else "?"
        except:
            print(f"    NAV FAIL")
            await page.close()
            return {"name": name, "result": "nav_fail"}
        
        print(f"    HTTP {status}")
        
        # Wait for JS
        await page.wait_for_timeout(2000)
        
        # Phase 1: Check homepage for phone inputs
        phone = await find_phone(page)
        if phone:
            print(f"    ✓ PHONE on homepage ({len(phone)} found)")
            for s in phone[:3]:
                print(f"      {s['selector']} type={s['type']} name={s['name']} "
                      f"placeholder={s['placeholder']} visible={s['visible']}")
            await page.close()
            return {"name": name, "result": "phone_homepage", "selectors": phone}
        
        # Phase 2: Try signup triggers
        for trigger in TRIGGERS:
            clicked = await try_trigger(page, trigger)
            if clicked:
                print(f"    Triggered: {trigger}")
                await page.wait_for_timeout(3000)
                
                phone = await find_phone(page)
                if phone:
                    print(f"    ✓ PHONE after trigger ({len(phone)} found)")
                    for s in phone[:3]:
                        print(f"      {s['selector']} type={s['type']} name={s['name']} "
                              f"placeholder={s['placeholder']} visible={s['visible']}")
                    await page.close()
                    return {"name": name, "result": "phone_after_trigger", "selectors": phone}
                
                # Phase 3: Try "Log in" -> "Sign up with phone"
                try:
                    login_btn = page.get_by_role("button", name="Log in", exact=False)
                    if await login_btn.count() > 0:
                        await login_btn.first.click()
                        await page.wait_for_timeout(2000)
                        
                        # Look for phone option
                        phone_opt = page.get_by_text("phone", exact=False)
                        if await phone_opt.count() > 0:
                            await phone_opt.first.click()
                            await page.wait_for_timeout(2000)
                            
                            phone = await find_phone(page)
                            if phone:
                                print(f"    ✓ PHONE via login->phone ({len(phone)} found)")
                                for s in phone[:3]:
                                    print(f"      {s['selector']} type={s['type']} name={s['name']} "
                                          f"placeholder={s['placeholder']} visible={s['visible']}")
                                await page.close()
                                return {"name": name, "result": "phone_via_login", "selectors": phone}
                except:
                    pass
                
                # Phase 4: Check what inputs are visible
                inputs = await page.query_selector_all('input')
                visible = []
                for el in inputs[:30]:
                    try:
                        if await el.is_visible():
                            inp_type = await el.get_attribute("type") or ""
                            inp_name = await el.get_attribute("name") or ""
                            inp_placeholder = await el.get_attribute("placeholder") or ""
                            inp_aria = await el.get_attribute("aria-label") or ""
                            tag = await el.evaluate("el => el.tagName")
                            visible.append(f"<{tag} type={inp_type} name={inp_name} ph={inp_placeholder} aria={inp_aria}>")
                    except:
                        pass
                
                print(f"    ✗ No phone, {len(visible)} visible inputs:")
                for v in visible[:5]:
                    print(f"      {v}")
                await page.close()
                return {"name": name, "result": "no_phone", "inputs": visible}
        
        print(f"    ✗ No trigger found")
        await page.close()
        return {"name": name, "result": "no_trigger"}
        
    except Exception as e:
        print(f"    ERROR: {e}")
        return {"name": name, "result": "error", "error": str(e)}

async def main():
    print(f"Fast deep check: {len(CRITICAL)} critical sites\n")
    print("=" * 80)
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            locale="en-US",
            timezone_id="America/New_York",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        
        results = {}
        for site_name in CRITICAL:
            preset = next((p for p in presets if p["name"] == site_name), None)
            if preset:
                result = await check_site(preset, browser, context)
                results[site_name] = result
        
        await browser.close()
    
    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    
    for result, sites in [
        ("phone_homepage", "Phone on homepage"),
        ("phone_after_trigger", "Phone after signup trigger"),
        ("phone_via_login", "Phone via login->phone"),
        ("no_phone", "No phone (has other inputs)"),
        ("nav_fail", "Nav failure"),
        ("no_trigger", "No trigger found"),
    ]:
        matching = [k for k, v in results.items() if v["result"] == result]
        print(f"\n{result}: {len(matching)} - {sites}")
        for k in matching:
            print(f"  {'✓' if 'phone' in result else '✗'} {k}")
    
    # Save
    with open("/tmp/fast_deep_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to /tmp/fast_deep_results.json")

if __name__ == "__main__":
    asyncio.run(main())
