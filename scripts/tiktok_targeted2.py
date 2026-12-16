#!/usr/bin/env python3
"""Targeted TikTok OTP capture - click through signup flow."""
import json, time
from playwright.sync_api import sync_playwright

PHONE = "+15551234567"

def main():
    all_network = []
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            viewport={"width": 1366, "height": 768}, locale="en-US",
        )
        page = ctx.new_page()

        page.on("response", lambda r: all_network.append({
            "url": r.url, "method": r.request.method,
            "status": r.status,
            "post_data": (
                (r.request.post_data or b"").decode("utf-8", errors="replace")[:500]
                if isinstance(r.request.post_data, bytes)
                else (r.request.post_data or "")[:500],
            ),
        }))

        # Step 1: Go to TikTok signup
        print("Step 1: Navigate to TikTok signup...")
        page.goto("https://www.tiktok.com/signup", wait_until="domcontentloaded", timeout=10000)
        time.sleep(3)
        print(f"  URL: {page.url}")

        # Step 2: Look for email/phone toggle
        print("Step 2: Find email/phone toggle...")
        try:
            # TikTok has a "Use phone number" toggle
            phone_toggle = page.locator('text=Use phone number').first
            if phone_toggle.is_visible():
                print("  Found 'Use phone number' toggle")
                phone_toggle.click()
                time.sleep(2)
        except Exception as e:
            print(f"  Toggle error: {e}")

        # Step 3: Try to find phone input
        print("Step 3: Find phone input...")
        phone_found = False
        selectors = ['input[name="phone"]', 'input[type="tel"]', 'input[name="phoneNumber"]', 
                     'input[placeholder*="phone"]', 'input[id*="phone"]', 'input[name*="phone"]']
        for sel in selectors:
            try:
                elems = page.locator(sel)
                if elems.count() > 0 and elems.first.is_visible():
                    print(f"  Found: {sel}")
                    elems.first.fill(PHONE)
                    phone_found = True
                    time.sleep(1)
                    break
            except:
                pass
        if not phone_found:
            print("  No phone input found")

        # Step 4: Click Continue/Next
        print("Step 4: Click Continue...")
        for text in ["Continue", "Next", "Send", "Get Code"]:
            try:
                btn = page.get_by_role("button", name=text).first
                if btn.is_visible():
                    print(f"  Clicking: {text}")
                    btn.click()
                    time.sleep(3)
                    break
            except:
                pass

        # Step 5: Check for phone input again after navigation
        print("Step 5: Check for phone input after navigation...")
        for sel in selectors:
            try:
                elems = page.locator(sel)
                if elems.count() > 0 and elems.first.is_visible():
                    print(f"  Found after nav: {sel}")
                    elems.first.fill(PHONE)
                    phone_found = True
                    time.sleep(1)
                    break
            except:
                pass

        # Step 6: Try keyboard shortcut
        print("Step 6: Try Ctrl+Enter...")
        try:
            page.keyboard.press("Control+Enter")
            time.sleep(3)
        except:
            pass

        print(f"\nFinal URL: {page.url}")
        print(f"Phone filled: {phone_found}")
        print(f"Total network: {len(all_network)}")

        # Show POST requests with phone/validation in URL
        print("\n=== POST REQUESTS ===")
        for call in all_network:
            if call["method"] == "POST":
                url = call["url"]
                if any(kw in url.lower() for kw in ["phone", "otp", "sms", "verify", "code", "validation", "auth", "passport"]):
                    print(f"\n  URL: {url}")
                    print(f"  Status: {call['status']}")
                    if call.get("post_data"):
                        print(f"  Body: {call['post_data'][:500]}")

        browser.close()

    # Save
    with open("/tmp/otp_tiktok_targeted2.json", "w") as f:
        json.dump(all_network, f, indent=2, default=str)
    print(f"\nSaved {len(all_network)} network entries to /tmp/otp_tiktok_targeted2.json")

if __name__ == "__main__":
    main()
