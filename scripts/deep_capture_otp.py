#!/usr/bin/env python3
"""Deep capture: navigate signup pages, fill phone, click send, capture the OTP API call."""

import json
import re
import time
from playwright.sync_api import sync_playwright

PHONE = "15551234567"

# Services most likely to have phone OTP during signup
SERVICES = [
    ("Google", "https://accounts.google.com/signup"),
    ("Discord", "https://discord.com/signup"),
    ("Instagram", "https://instagram.com/signup"),
    ("Twitter/X", "https://x.com/signup"),
    ("Facebook", "https://facebook.com/signup"),
    ("Reddit", "https://www.reddit.com/signup/"),
    ("TikTok", "https://www.tiktok.com/signup"),
    ("Uber", "https://www.uber.com/signup"),
    ("DoorDash", "https://www.doordash.com/auth/signup"),
    ("Airbnb", "https://www.airbnb.com/"),
    ("Amazon", "https://www.amazon.com/ap/signin"),
    ("Apple", "https://appleid.apple.com/account"),
    ("Spotify", "https://www.spotify.com/signup/"),
    ("Twitch", "https://www.twitch.com/signup"),
    ("Snapchat", "https://www.snapchat.com/signup"),
    ("Tinder", "https://tinder.com/"),
    ("Bumble", "https://bumble.com/"),
    ("YouTube", "https://www.youtube.com/signup"),
    ("Pinterest", "https://www.pinterest.com/signup/"),
    ("Medium", "https://medium.com/m/signin"),
    ("Slack", "https://slack.com/signup"),
    ("LinkedIn", "https://www.linkedin.com/signup"),
    ("WhatsApp", "https://web.whatsapp.com/"),
    ("Telegram", "https://telegram.org/dl"),
    ("Signal", "https://signal.org/download/"),
]

def deep_capture(name, url, timeout=45):
    """Navigate, fill phone, click send, capture the OTP API call."""
    captured_apis = []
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
        
        # Track all POST requests
        def on_response(response):
            url = response.url
            method = response.request.method
            status = response.status
            post_data = response.request.post_data
            if isinstance(post_data, bytes):
                post_data = post_data.decode("utf-8", errors="replace")
            content_type = ""
            try:
                content_type = response.request.headers.get("content-type", "")
            except:
                pass
            all_network.append({
                "url": url,
                "method": method,
                "status": status,
                "post_data": (post_data or "")[:500],
                "content_type": content_type,
            })
        
        page.on("response", on_response)
        
        # Navigate
        print(f"  Navigating to {name}...")
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=20000)
        except:
            pass
        time.sleep(3)
        
        # Take screenshot
        page.screenshot(path=f"/tmp/otp-deep-{name.replace('/', '-')}.png")
        
        # Get page text to understand the flow
        try:
            page_text = page.inner_text("body")[:500] if page.inner_text("body") else ""
        except:
            page_text = ""
        
        # Look for "phone or email" option (often signup starts with email)
        has_phone_option = any(kw in page_text.lower() for kw in ["phone", "phone number", "telephone", "tel"])
        has_email_option = any(kw in page_text.lower() for kw in ["email", "e-mail"])
        
        print(f"    Page has phone option: {has_phone_option}")
        print(f"    Page has email option: {has_email_option}")
        
        # Strategy: try to find and fill phone input
        # Many signup flows start with email, so we may need to click "use phone" first
        phone_selectors = [
            'input[type="tel"]',
            'input[name="phone"]',
            'input[name="phoneNumber"]',
            'input[name="phone_number"]',
            'input[name="phoneNumberInput"]',
            'input[placeholder*="phone"]',
            'input[placeholder*="Phone"]',
            'input[id*="phone"]',
            'input[data-testid*="phone"]',
            'input[name*="phone"]',
        ]
        
        for sel in phone_selectors:
            try:
                elements = page.locator(sel)
                if elements.count() > 0:
                    print(f"    Found phone input: {sel}")
                    elements.first.fill(PHONE)
                    phone_filled = True
                    time.sleep(1)
                    break
            except:
                continue
        
        if not phone_filled:
            # Try clicking "Use phone number" or similar link/button
            phone_link_selectors = [
                'text=Use phone number',
                'text=Use Phone',
                'text=phone number',
                'text=Phone number',
                'text=Phone Number',
                'text=use phone',
                'text="Use Phone"',
                'a:has-text("phone")',
                'button:has-text("phone")',
                '[role="link"]:has-text("phone")',
            ]
            
            for sel in phone_link_selectors:
                try:
                    btn = page.locator(sel)
                    if btn.count() > 0:
                        print(f"    Clicking phone option: {sel}")
                        btn.first.click()
                        time.sleep(3)
                        
                        # Now try to find phone input
                        for sel2 in phone_selectors:
                            try:
                                elements = page.locator(sel2)
                                if elements.count() > 0:
                                    print(f"    Found phone input after click: {sel2}")
                                    elements.first.fill(PHONE)
                                    phone_filled = True
                                    time.sleep(1)
                                    break
                            except:
                                continue
                        break
                except:
                    continue
        
        if phone_filled:
            # Look for "Send code", "Continue", "Next" button
            btn_selectors = [
                'button:has-text("Send")',
                'button:has-text("Continue")',
                'button:has-text("Next")',
                'button:has-text("Verify")',
                'button:has-text("Submit")',
                'button:has-text("Send code")',
                'button:has-text("Send Code")',
                'button:has-text("get code")',
                'button:has-text("Get Code")',
                'button:has-text("get OTP")',
                'button:has-text("Get OTP")',
                'button:has-text("send OTP")',
                'button:has-text("Send OTP")',
                'input[type="submit"]',
                '[role="button"]:has-text("Send")',
                '[role="button"]:has-text("Continue")',
                '[role="button"]:has-text("Next")',
            ]
            
            for sel in btn_selectors:
                try:
                    btn = page.locator(sel)
                    if btn.count() > 0:
                        print(f"    Clicking send button: {sel}")
                        btn.first.click()
                        clicked = True
                        time.sleep(5)  # Wait for the API call
                        break
                except:
                    continue
        
        # Also try Ctrl+Enter (common form submit)
        if not clicked:
            try:
                page.keyboard.press("Control+Enter")
                time.sleep(3)
            except:
                pass
        
        # Get final page state
        final_url = page.url
        try:
            final_text = page.inner_text("body")[:500] if page.inner_text("body") else ""
        except:
            final_text = ""
        
        # Take screenshot after interaction
        page.screenshot(path=f"/tmp/otp-deep-after-{name.replace('/', '-')}.png")
        
        browser.close()
    
    # Analyze captured network
    phone_apis = []
    for call in all_network:
        url = call["url"]
        # Filter for phone/OTP-related API calls
        if any(kw in url.lower() for kw in ["phone", "otp", "sms", "verify", "auth", "login", "signup", "register", "code"]):
            phone_apis.append(call)
    
    return {
        "service": name,
        "url": url,
        "final_url": final_url,
        "phone_filled": phone_filled,
        "clicked_send": clicked,
        "page_text_preview": page_text[:300],
        "final_text_preview": final_text[:300],
        "all_network": all_network,
        "phone_apis": phone_apis,
    }

def main():
    results = []
    
    for name, url in SERVICES:
        print(f"\n{'='*60}")
        print(f"Deep capture: {name}")
        print(f"URL: {url}")
        print(f"{'='*60}")
        
        result = deep_capture(name, url)
        results.append(result)
        
        # Print results
        if result["phone_filled"]:
            print(f"  ✅ Phone filled: {PHONE}")
        else:
            print(f"  ❌ Phone not filled")
        
        if result["clicked_send"]:
            print(f"  ✅ Send button clicked")
        else:
            print(f"  ❌ Send button not clicked")
        
        if result["phone_apis"]:
            print(f"\n  📡 Phone/OTP-related API calls ({len(result['phone_apis'])}):")
            for call in result["phone_apis"]:
                print(f"\n    URL: {call['url']}")
                print(f"    Method: {call['method']}")
                print(f"    Status: {call['status']}")
                if call["post_data"]:
                    print(f"    Body: {call['post_data'][:300]}")
                if call["content_type"]:
                    print(f"    Content-Type: {call['content_type']}")
        else:
            print(f"\n  📡 All POST calls ({len(result['all_network'])}):")
            for call in result["all_network"]:
                print(f"    {call['method']} {call['url']} -> {call['status']}")
                if call["post_data"]:
                    print(f"      Body: {call['post_data'][:200]}")
    
    # Save results
    with open("/tmp/otp_deep_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\n\n{'='*60}")
    print(f"RESULTS SAVED TO /tmp/otp_deep_results.json")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
