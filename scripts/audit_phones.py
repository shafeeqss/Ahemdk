#!/usr/bin/env python3
"""Audit all preset sites for phone number input selectors using Playwright."""

import json
import sys
import asyncio
from playwright.async_api import async_playwright

# Load presets
with open("config/presets.json") as f:
    presets = json.load(f)

# Load sitepack for body template reference
with open("sitepack/default.json") as f:
    sitepack = {s["name"]: s for s in json.load(f)}

# Phone-related selectors to check
PHONE_SELECTORS = [
    'input[type="tel"]',
    'input[name="phone"]',
    'input[name="phoneNumber"]',
    'input[name="phone_number"]',
    'input[name="mobile"]',
    'input[name="mobile_number"]',
    'input[name="telephone"]',
    'input[name="telephone_number"]',
    'input[name="cell"]',
    'input[name="cell_phone"]',
    'input[name="cellphone"]',
    'input[autocomplete="tel"]',
    'input[autocomplete="tel-national"]',
    'input[aria-label*="phone"]',
    'input[aria-label*="Phone"]',
    'input[aria-label*="mobile"]',
    'input[aria-label*="Mobile"]',
    'input[data-testid*="phone"]',
    'input[data-testid*="Phone"]',
    'input[data-test*="phone"]',
    'input[data-qa*="phone"]',
    'input[name*="phone"]',
    'input[name*="mobile"]',
    'input[name*="telephone"]',
    'input[name*="Phone"]',
    'input[name*="Mobile"]',
    'input[name*="Tel"]',
    'textarea[name*="phone"]',
    'textarea[name*="Phone"]',
]

# Also check for any visible text inputs that might be phone fields
ANY_INPUT = 'input[type="text"], input[type="tel"], input[type="number"]'

# Sites likely behind cloudflare or geo-blocks (skip with short timeout)
KNOWN_SLOW = {
    "Steam", "Airbnb", "Zillow Rentals", "Roblox", "Coinbase",
    "Kraken", "Robinhood", "Lyra Health", "BetterHelp", "Talkspace",
    "Policygenius", "Compare.com", "Insurify",
}

async def audit_site(preset, index, total, browser, context):
    name = preset["name"]
    target = preset["target_site"]
    url = preset["url"]
    
    print(f"\n[{index}/{len(presets)}] {name} ({target})")
    print(f"  URL: {url}")
    
    try:
        page = await context.new_page()
        
        # Navigate with short timeout
        try:
            response = await page.goto(url, wait_until="domcontentloaded", timeout=12000)
            status = response.status if response else "N/A"
        except Exception as e:
            print(f"  NAVIGATE: timeout/error ({e})")
            await page.close()
            return {
                "name": name,
                "target": target,
                "url": url,
                "status": "nav_fail",
                "phone_selectors": [],
                "any_visible_inputs": [],
            }
        
        print(f"  HTTP: {status}")
        
        # Wait for JS to render
        await page.wait_for_timeout(3000)
        
        # Check phone-specific selectors
        found_selectors = []
        for sel in PHONE_SELECTORS:
            try:
                elements = await page.query_selector_all(sel)
                if elements:
                    for el in elements:
                        is_visible = await el.is_visible()
                        is_input = await el.get_attribute("type") or ""
                        name_attr = await el.get_attribute("name") or ""
                        placeholder = await el.get_attribute("placeholder") or ""
                        aria_label = await el.get_attribute("aria-label") or ""
                        autocomplete = await el.get_attribute("autocomplete") or ""
                        tag = await el.evaluate("el => el.tagName")
                        found_selectors.append({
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
        
        # Check any text/tel/number inputs
        any_inputs = []
        try:
            all_inputs = await page.query_selector_all(ANY_INPUT)
            for el in all_inputs[:30]:  # cap at 30
                is_visible = await el.is_visible()
                is_input = await el.get_attribute("type") or ""
                name_attr = await el.get_attribute("name") or ""
                placeholder = await el.get_attribute("placeholder") or ""
                aria_label = await el.get_attribute("aria-label") or ""
                tag = await el.evaluate("el => el.tagName")
                if is_visible:
                    any_inputs.append({
                        "tag": tag,
                        "type": is_input,
                        "name": name_attr,
                        "placeholder": placeholder,
                        "aria-label": aria_label,
                    })
        except:
            pass
        
        # Get page title
        title = await page.title()
        
        await page.close()
        
        return {
            "name": name,
            "target": target,
            "url": url,
            "status": "ok",
            "title": title,
            "phone_selectors": found_selectors,
            "any_visible_inputs": any_inputs,
        }
    except Exception as e:
        print(f"  ERROR: {e}")
        return {
            "name": name,
            "target": target,
            "url": url,
            "status": "error",
            "error": str(e),
            "phone_selectors": [],
            "any_visible_inputs": [],
        }


async def main():
    print(f"Auditing {len(presets)} preset sites for phone number inputs...\n")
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
        
        results = []
        for i, preset in enumerate(presets, 1):
            result = await audit_site(preset, i, len(presets), browser, context)
            results.append(result)
        
        await browser.close()
    
    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    
    ok = [r for r in results if r["status"] == "ok"]
    nav_fail = [r for r in results if r["status"] == "nav_fail"]
    errors = [r for r in results if r["status"] == "error"]
    
    # Sites with phone selectors
    with_phone = [r for r in ok if r["phone_selectors"]]
    without_phone = [r for r in ok if not r["phone_selectors"] and r["any_visible_inputs"]]
    empty = [r for r in ok if not r["phone_selectors"] and not r["any_visible_inputs"]]
    
    print(f"\nTotal: {len(results)}")
    print(f"  OK: {len(ok)}")
    print(f"  Nav fail: {len(nav_fail)}")
    print(f"  Errors: {len(errors)}")
    print(f"\n  With phone selectors: {len(with_phone)}")
    print(f"  Without phone selectors (but has inputs): {len(without_phone)}")
    print(f"  Empty (no inputs): {len(empty)}")
    
    # Detailed results
    print("\n" + "-" * 80)
    print("SITES WITH PHONE INPUTS:")
    print("-" * 80)
    for r in with_phone:
        print(f"\n  {r['name']} ({r['target']})")
        print(f"    Title: {r.get('title', 'N/A')}")
        for s in r["phone_selectors"][:5]:  # cap per site
            print(f"    ✓ {s['selector']}")
            print(f"      tag=<{s['tag']}> type={s['type']} name={s['name']} "
                  f"placeholder={s['placeholder']} aria={s['aria-label']} "
                  f"autocomplete={s['autocomplete']} visible={s['visible']}")
        if len(r["phone_selectors"]) > 5:
            print(f"    ... and {len(r['phone_selectors']) - 5} more")
    
    print("\n" + "-" * 80)
    print("SITES WITHOUT PHONE INPUTS (but loaded OK):")
    print("-" * 80)
    for r in without_phone:
        print(f"\n  {r['name']} ({r['target']})")
        print(f"    Title: {r.get('title', 'N/A')}")
        print(f"    Inputs ({len(r['any_visible_inputs'])}):")
        for inp in r["any_visible_inputs"][:5]:
            print(f"      <{inp['tag']}> type={inp['type']} name={inp['name']} "
                  f"placeholder={inp['placeholder']} aria={inp['aria-label']}")
        if len(r["any_visible_inputs"]) > 5:
            print(f"      ... and {len(r['any_visible_inputs']) - 5} more")
    
    for r in empty:
        print(f"\n  {r['name']} ({r['target']}) - NO visible inputs at all")
    
    print("\n" + "-" * 80)
    print("NAV FAILURES:")
    print("-" * 80)
    for r in nav_fail:
        print(f"  {r['name']} ({r['target']})")
    
    if errors:
        print("\n" + "-" * 80)
        print("ERRORS:")
        print("-" * 80)
        for r in errors:
            print(f"  {r['name']} ({r['target']}): {r.get('error', 'unknown')}")
    
    # Save results to file for reference
    with open("/tmp/phone_audit_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nFull results saved to /tmp/phone_audit_results.json")


if __name__ == "__main__":
    asyncio.run(main())
