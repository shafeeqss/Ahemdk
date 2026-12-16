#!/usr/bin/env python3
"""Targeted deep check: follow signup flow to phone input, per-site timeout 30s."""

import json
import asyncio
from playwright.async_api import async_playwright

with open("config/presets.json") as f:
    presets = json.load(f)

# Most important sites
CRITICAL = [
    "tinder", "bumble", "hinge", "okcupid", "cherry", "her",
    "geico", "statefarm", "liberty", "policygenius",
    "paypal", "robinhood", "revolut", "coinbase", "kraken",
    "betterhelp", "lyra", "talkspace",
    "zillow_rentals", "apartments", "vrbo", "airbnb",
    "linkedin", "zocdoc", "avvo",
    "expedia", "doordash", "uber", "fitbit", "peloton",
    "healthtap", "teladoc", "calm", "headspace",
    "coursera", "roblox", "steam", "udemy", "khan", "edx",
    "angies", "thumbtack", "taskrabbit", "yelp",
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

async def find_phone(page):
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
    
    print(f"  [{name}] {url}")
    
    try:
        page = await context.new_page()
        
        # Navigate with 10s timeout
        try:
            resp = await asyncio.wait_for(
                page.goto(url, wait_until="domcontentloaded"),
                timeout=10
            )
            status = resp.status if resp else "?"
        except:
            print(f"    NAV FAIL")
            await page.close()
            return {"name": name, "result": "nav_fail"}
        
        print(f"    HTTP {status}")
        await page.wait_for_timeout(2000)
        
        # Phase 1: Check homepage for phone inputs
        phone = await find_phone(page)
        if phone:
            print(f"    ✓ PHONE on homepage ({len(phone)} found)")
            for s in phone[:3]:
                print(f"      {s['selector']} type={s['type']} name={s['name']} "
                      f"ph={s['placeholder']} visible={s['visible']}")
            await page.close()
            return {"name": name, "result": "phone_homepage", "selectors": phone}
        
        # Phase 2: Try signup triggers (each with 5s timeout)
        triggers = [
            ("button", "Sign up"), ("button", "Sign Up"),
            ("button", "Get started"), ("button", "Join"),
            ("button", "Create account"),
            ("text", "Sign up"), ("text", "Sign Up"),
            ("text", "Get started"), ("text", "Join"),
            ("text", "Create account"),
        ]
        
        for kind, text in triggers:
            try:
                if kind == "button":
                    el = page.get_by_role("button", name=text, exact=False)
                    count = await asyncio.wait_for(el.count(), timeout=3)
                else:
                    el = page.get_by_text(text, exact=False)
                    count = await asyncio.wait_for(el.count(), timeout=3)
                
                if count > 0:
                    print(f"    Trigger: {kind}='{text}'")
                    if kind == "button":
                        await el.first.click()
                    else:
                        await el.first.click()
                    await page.wait_for_timeout(3000)
                    
                    phone = await find_phone(page)
                    if phone:
                        print(f"    ✓ PHONE ({len(phone)} found)")
                        for s in phone[:3]:
                            print(f"      {s['selector']} type={s['type']} name={s['name']} "
                                  f"ph={s['placeholder']} visible={s['visible']}")
                        await page.close()
                        return {"name": name, "result": "phone_after_trigger", "selectors": phone}
                    
                    # Phase 3: Try "Log in" -> "Sign up with phone"
                    try:
                        login_btn = page.get_by_role("button", name="Log in", exact=False)
                        login_count = await asyncio.wait_for(login_btn.count(), timeout=3)
                        if login_count > 0:
                            await login_btn.first.click()
                            await page.wait_for_timeout(2000)
                            
                            phone_opt = page.get_by_text("phone", exact=False)
                            phone_count = await asyncio.wait_for(phone_opt.count(), timeout=3)
                            if phone_count > 0:
                                await phone_opt.first.click()
                                await page.wait_for_timeout(2000)
                                
                                phone = await find_phone(page)
                                if phone:
                                    print(f"    ✓ PHONE via login ({len(phone)} found)")
                                    for s in phone[:3]:
                                        print(f"      {s['selector']} type={s['type']} name={s['name']} "
                                              f"ph={s['placeholder']} visible={s['visible']}")
                                    await page.close()
                                    return {"name": name, "result": "phone_via_login", "selectors": phone}
                    except:
                        pass
                    
                    # Phase 4: Show what inputs are visible
                    inputs = await page.query_selector_all('input')
                    visible = []
                    for el in inputs[:30]:
                        try:
                            if await el.is_visible():
                                t = await el.get_attribute("type") or ""
                                n = await el.get_attribute("name") or ""
                                p = await el.get_attribute("placeholder") or ""
                                a = await el.get_attribute("aria-label") or ""
                                tg = await el.evaluate("el => el.tagName")
                                visible.append(f"<{tg} type={t} name={n} ph={p} aria={a}>")
                        except:
                            pass
                    
                    print(f"    ✗ No phone, {len(visible)} visible inputs:")
                    for v in visible[:5]:
                        print(f"      {v}")
                    await page.close()
                    return {"name": name, "result": "no_phone", "inputs": visible}
            except asyncio.TimeoutError:
                continue
            except:
                pass
        
        print(f"    ✗ No trigger found")
        await page.close()
        return {"name": name, "result": "no_trigger"}
        
    except Exception as e:
        print(f"    ERROR: {e}")
        return {"name": name, "result": "error", "error": str(e)}

async def main():
    print(f"Deep check: {len(CRITICAL)} sites (30s each)\n")
    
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
        for i, site_name in enumerate(CRITICAL, 1):
            preset = next((p for p in presets if p["name"] == site_name), None)
            if preset:
                print(f"[{i}/{len(CRITICAL)}]", end=" ")
                result = await check_site(preset, browser, context)
                results[site_name] = result
                print()
        
        await browser.close()
    
    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    
    for result, label in [
        ("phone_homepage", "Phone on homepage"),
        ("phone_after_trigger", "Phone after signup trigger"),
        ("phone_via_login", "Phone via login"),
        ("no_phone", "No phone (has other inputs)"),
        ("nav_fail", "Nav failure"),
        ("no_trigger", "No trigger found"),
    ]:
        matching = [k for k, v in results.items() if v["result"] == result]
        print(f"\n{result}: {len(matching)} - {label}")
        for k in matching:
            print(f"  {'✓' if 'phone' in result else '✗'} {k}")
    
    with open("/tmp/targeted_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to /tmp/targeted_results.json")

if __name__ == "__main__":
    asyncio.run(main())
