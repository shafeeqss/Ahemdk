#!/usr/bin/env python3
"""Deep audit: follow signup flow to phone input on key sites using Playwright."""

import json
import asyncio
from playwright.async_api import async_playwright

# Load presets
with open("config/presets.json") as f:
    presets = json.load(f)
with open("sitepack/default.json") as f:
    sitepack = {s["name"]: s for s in json.load(f)}

# Sites that loaded OK but had no visible inputs — follow their signup flow
# Grouped by pattern
SITES_TO_DEEP_CHECK = {
    "dating": ["tinder", "bumble", "hinge", "okcupid", "cherry", "her"],
    "healthcare": ["healthtap", "teladoc", "calm", "headspace"],
    "education": ["coursera"],
    "gaming": ["roblox", "epicgames", "steam"],
    "finance": ["paypal", "robinhood", "revolut", "coinbase", "kraken"],
    "insurance": ["geico", "statefarm", "liberty", "policygenius", "metromile"],
    "services": ["angies", "thumbtack", "taskrabbit", "yelp"],
    "therapy": ["betterhelp", "lyra", "talkspace"],
    "rentals": ["zillow_rentals", "apartments", "craigslist", "vrbo", "airbnb"],
    "professional": ["linkedin", "zocdoc", "avvo"],
    "lifestyle": ["expedia", "doordash", "uber", "fitbit", "peloton"],
}

# Common signup button patterns
SIGNUP_BUTTONS = [
    {"role": "button", "name": "Sign up"},
    {"role": "button", "name": "Sign Up"},
    {"role": "button", "name": "Get started"},
    {"role": "button", "name": "Get Started"},
    {"role": "button", "name": "Join"},
    {"role": "button", "name": "Create account"},
    {"role": "button", "name": "Create Account"},
    {"role": "button", "name": "Sign up with phone"},
    {"text": "Sign up"},
    {"text": "Sign Up"},
    {"text": "Get started"},
    {"text": "Join"},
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
    'input[data-testid*="Phone"]',
    'input[name*="phone"]',
    'input[name*="Phone"]',
]

async def find_signup_button(page, timeout=5000):
    """Try to find and click a signup button."""
    for btn in SIGNUP_BUTTONS:
        try:
            if "role" in btn:
                el = page.get_by_role(btn["role"], name=btn["name"], exact=False)
                if await el.count() > 0:
                    await el.first.click()
                    return True
            elif "text" in btn:
                el = page.get_by_text(btn["text"], exact=False)
                if await el.count() > 0:
                    await el.first.click()
                    return True
        except:
            continue
    return False

async def find_phone_input(page, timeout=5000):
    """Check for phone input selectors. Returns list of found selectors."""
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
                            "selector": sel,
                            "visible": is_visible,
                            "tag": tag,
                            "type": is_input,
                            "name": name_attr,
                            "placeholder": placeholder,
                            "aria-label": aria_label,
                            "autocomplete": autocomplete,
                        })
                    except:
                        pass
        except:
            pass
    return found

async def deep_check_site(preset, browser, context):
    name = preset["name"]
    target = preset["target_site"]
    url = preset["url"]
    
    print(f"\n  [{name}] {target}")
    
    try:
        page = await context.new_page()
        
        # Navigate
        try:
            response = await page.goto(url, wait_until="domcontentloaded", timeout=10000)
            status = response.status if response else "N/A"
        except Exception as e:
            print(f"    NAV FAIL: {e}")
            await page.close()
            return {"name": name, "status": "nav_fail"}
        
        print(f"    HTTP {status}")
        
        # Phase 1: Check for phone input on homepage
        await page.wait_for_timeout(2000)
        phone_on_home = await find_phone_input(page)
        
        if phone_on_home:
            print(f"    ✓ Phone input on homepage: {len(phone_on_home)} found")
            for s in phone_on_home[:3]:
                print(f"      {s['selector']} type={s['type']} name={s['name']} "
                      f"placeholder={s['placeholder']} visible={s['visible']}")
            await page.close()
            return {"name": name, "status": "phone_homepage", "selectors": phone_on_home}
        
        # Phase 2: Click signup button
        clicked = await find_signup_button(page, timeout=3000)
        if clicked:
            print(f"    Clicked signup button")
            await page.wait_for_timeout(3000)
            
            phone_after_signup = await find_phone_input(page)
            if phone_after_signup:
                print(f"    ✓ Phone input after signup: {len(phone_after_signup)} found")
                for s in phone_after_signup[:3]:
                    print(f"      {s['selector']} type={s['type']} name={s['name']} "
                          f"placeholder={s['placeholder']} visible={s['visible']}")
                await page.close()
                return {"name": name, "status": "phone_after_signup", "selectors": phone_after_signup}
            
            # Phase 3: Try clicking "Log in" to see phone option
            try:
                login_btn = page.get_by_role("button", name="Log in", exact=False)
                if await login_btn.count() > 0:
                    await login_btn.first.click()
                    await page.wait_for_timeout(3000)
                    
                    phone_after_login = await find_phone_input(page)
                    if phone_after_login:
                        print(f"    ✓ Phone input after login: {len(phone_after_login)} found")
                        for s in phone_after_login[:3]:
                            print(f"      {s['selector']} type={s['type']} name={s['name']} "
                                  f"placeholder={s['placeholder']} visible={s['visible']}")
                        await page.close()
                        return {"name": name, "status": "phone_after_login", "selectors": phone_after_login}
            except:
                pass
            
            # Phase 4: Check what's visible now
            visible_inputs = await page.query_selector_all('input[type="text"], input[type="tel"], input[type="number"]')
            visible_count = 0
            input_details = []
            for el in visible_inputs[:20]:
                try:
                    if await el.is_visible():
                        visible_count += 1
                        inp_type = await el.get_attribute("type") or ""
                        inp_name = await el.get_attribute("name") or ""
                        inp_placeholder = await el.get_attribute("placeholder") or ""
                        inp_aria = await el.get_attribute("aria-label") or ""
                        input_details.append(f"<{inp_type}> name={inp_name} placeholder={inp_placeholder} aria={inp_aria}")
                except:
                    pass
            
            print(f"    ✗ No phone input, but {visible_count} visible inputs:")
            for d in input_details[:5]:
                print(f"      {d}")
            await page.close()
            return {"name": name, "status": "no_phone", "inputs": input_details}
        else:
            print(f"    ✗ No signup button found")
            await page.close()
            return {"name": name, "status": "no_signup_btn"}
            
    except Exception as e:
        print(f"    ERROR: {e}")
        return {"name": name, "status": "error", "error": str(e)}

async def main():
    print("Deep signup flow audit for preset sites...\n")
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
        for category, site_names in SITES_TO_DEEP_CHECK.items():
            print(f"\n{'='*40}")
            print(f"  CATEGORY: {category.upper()}")
            print(f"{'='*40}")
            
            for site_name in site_names:
                preset = next((p for p in presets if p["name"] == site_name), None)
                if preset:
                    result = await deep_check_site(preset, browser, context)
                    results[site_name] = result
        
        await browser.close()
    
    # Summary
    print("\n" + "=" * 80)
    print("DEEP AUDIT SUMMARY")
    print("=" * 80)
    
    phone_homepage = [k for k, v in results.items() if v["status"] == "phone_homepage"]
    phone_after_signup = [k for k, v in results.items() if v["status"] == "phone_after_signup"]
    phone_after_login = [k for k, v in results.items() if v["status"] == "phone_after_login"]
    no_phone = [k for k, v in results.items() if v["status"] == "no_phone"]
    nav_fail = [k for k, v in results.items() if v["status"] == "nav_fail"]
    no_signup = [k for k, v in results.items() if v["status"] == "no_signup_btn"]
    
    print(f"\nPhone on homepage: {len(phone_homepage)}")
    for k in phone_homepage:
        print(f"  ✓ {k}")
    
    print(f"\nPhone after signup: {len(phone_after_signup)}")
    for k in phone_after_signup:
        print(f"  ✓ {k}")
    
    print(f"\nPhone after login: {len(phone_after_login)}")
    for k in phone_after_login:
        print(f"  ✓ {k}")
    
    print(f"\nNo phone input (has other inputs): {len(no_phone)}")
    for k in no_phone:
        print(f"  ✗ {k}")
    
    print(f"\nNav failures: {len(nav_fail)}")
    for k in nav_fail:
        print(f"  ✗ {k}")
    
    print(f"\nNo signup button: {len(no_signup)}")
    for k in no_signup:
        print(f"  ✗ {k}")
    
    # Save results
    with open("/tmp/deep_audit_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nFull results saved to /tmp/deep_audit_results.json")

if __name__ == "__main__":
    asyncio.run(main())
