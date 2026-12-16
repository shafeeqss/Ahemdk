#!/usr/bin/env python3
"""Ultra-fast TikTok OTP capture with aggressive timeouts."""

import json
import time
from playwright.sync_api import sync_playwright

PHONE = "+15551234567"
PHONE_RAW = "15551234567"

def main():
    all_network = []
    phone_filled = False
    clicked = False

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 768},
            locale="en-US",
        )
        page = context.new_page()

        # Capture ALL network requests
        page.on("response", lambda r: all_network.append({
            "url": r.url,
            "method": r.request.method,
            "status": r.status,
            "post_data": (r.request.post_data or b"").decode("utf-8", errors="replace")[:500] if r.request.post_data else "",
            "content_type": r.request.headers.get("content-type", ""),
        }))

        # Step 1: Go to TikTok signup
        print("Step 1: Navigate to TikTok signup...")
        try:
            page.goto("https://www.tiktok.com/signup", wait_until="domcontentloaded", timeout=8000)
        except Exception as e:
            print(f"  Goto failed: {e}")
        time.sleep(2)
        print(f"  Current URL: {page.url}")
        print(f"  Page title: {page.title()}")

        # Step 2: Try to fill phone directly
        print("Step 2: Try phone input selectors...")
        selectors = [
            'input[name="phone"]',
            'input[type="tel"]',
            'input[name="phoneNumber"]',
            'input[placeholder*="phone"]',
            'input[id*="phone"]',
        ]
        for sel in selectors:
            try:
                elements = page.locator(sel)
                count = elements.count()
                print(f"  Selector '{sel}': {count} elements")
                if count > 0:
                    elements.first.fill(PHONE)
                    phone_filled = True
                    print(f"  Filled: {sel}")
                    time.sleep(1)
                    break
            except Exception as e:
                print(f"  Selector '{sel}': error - {e}")

        # Step 3: Click Continue
        print("Step 3: Click Continue...")
        for text in ["Continue", "Next", "Send", "Get Code", "get code"]:
            try:
                btn = page.get_by_role("button", name=text, exact=False).first
                if btn.is_visible():
                    print(f"  Found visible button: {text}")
                    btn.click()
                    clicked = True
                    time.sleep(3)
                    break
            except Exception as e:
                pass

        if not clicked:
            # Try keyboard shortcut
            print("  Trying Ctrl+Enter...")
            try:
                page.keyboard.press("Control+Enter")
                time.sleep(3)
            except:
                pass

        print(f"\nFinal URL: {page.url}")
        print(f"Phone filled: {phone_filled}")
        print(f"Clicked: {clicked}")
        print(f"Total network requests: {len(all_network)}")

        # Find OTP-related APIs
        otp_apis = []
        for call in all_network:
            url = call["url"].lower()
            is_phone = any(kw in url for kw in ["phone", "otp", "sms", "verify", "code", "validation", "auth"])
            has_phone_data = PHONE_RAW.replace("15551234567", "").replace("1", "") in call["post_data"].lower() or "15551234567" in call["post_data"]
            is_post = call["method"] == "POST"
            
            if (is_phone and is_post) or (has_phone_data and is_post):
                otp_apis.append(call)
                print(f"\n  === POTENTIAL OTP API ===")
                print(f"  URL: {call['url']}")
                print(f"  Method: {call['method']}")
                print(f"  Status: {call['status']}")
                if call.get("post_data"):
                    print(f"  Body: {call['post_data'][:500]}")

        # Also show ALL POST requests
        print(f"\n  === ALL {len([c for c in all_network if c['method']=='POST'])} POST REQUESTS ===")
        for call in all_network:
            if call["method"] == "POST":
                print(f"  POST {call['url']} [{call['status']}]")
                if call.get("post_data"):
                    print(f"    Body: {call['post_data'][:200]}")

        browser.close()

    # Save results
    result = {
        "service": "TikTok",
        "final_url": page.url if 'page' in dir() else "",
        "phone_filled": phone_filled,
        "clicked": clicked,
        "total_network": len(all_network),
        "otp_apis": otp_apis,
        "all_post": [c for c in all_network if c["method"] == "POST"],
    }
    with open("/tmp/otp_tiktok_targeted.json", "w") as f:
        json.dump(result, f, indent=2, default=str)
    print(f"\nSaved to /tmp/otp_tiktok_targeted.json")

if __name__ == "__main__":
    main()
