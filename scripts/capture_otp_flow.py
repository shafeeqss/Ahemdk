#!/usr/bin/env python3
"""Use Playwright to capture real SMS OTP API endpoints from signup pages."""

import json
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

PHONE = "15551234567"
E164 = "15551234567"

# Services to test (prioritized by popularity)
SERVICES = [
    ("Google", "https://accounts.google.com/signup"),
    ("Discord", "https://discord.com/signup"),
    ("Facebook", "https://facebook.com/signup"),
    ("Instagram", "https://instagram.com/signup"),
    ("Twitter/X", "https://x.com/signup"),
    ("WhatsApp", "https://web.whatsapp.com/"),
    ("Reddit", "https://www.reddit.com/signup/"),
    ("TikTok", "https://www.tiktok.com/signup"),
    ("Telegram", "https://telegram.org/dl"),
    ("LinkedIn", "https://www.linkedin.com/signup"),
    ("Uber", "https://www.uber.com/signup"),
    ("DoorDash", "https://www.doordash.com/auth/signup"),
    ("Amazon", "https://www.amazon.com/ap/signin"),
    ("Apple", "https://appleid.apple.com/account"),
    ("Spotify", "https://www.spotify.com/signup/"),
    ("Twitch", "https://www.twitch.com/signup"),
    ("Snapchat", "https://www.snapchat.com/signup"),
    ("Tinder", "https://tinder.com/"),
    ("Bumble", "https://bumble.com/"),
    ("Airbnb", "https://www.airbnb.com/"),
    ("YouTube", "https://www.youtube.com/signup"),
    ("Pinterest", "https://www.pinterest.com/signup/"),
    ("Medium", "https://medium.com/m/signin"),
    ("Slack", "https://slack.com/signup"),
    ("Signal", "https://signal.org/download/"),
]

def capture_otp_api(name, url, timeout=30):
    """Navigate to a signup page and capture phone OTP API calls."""
    api_calls = []
    phone_apis = []
    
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
        
        # Capture all network requests
        response_urls = []
        
        def on_response(response):
            url = response.url
            method = response.request.method
            status = response.status
            # Only capture POST requests to API-like endpoints
            if method == "POST" and ("/api/" in url or "/auth/" in url or "/verify/" in url or "/sms/" in url or "/phone/" in url or "/otp/" in url):
                response_urls.append({
                    "url": url,
                    "method": method,
                    "status": status,
                    "service": name
                })
        
        page.on("response", on_response)
        
        # Navigate to the signup page
        print(f"  Navigating to {name}...")
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=20000)
        except:
            pass
        
        # Wait for page to load
        time.sleep(3)
        
        # Take a screenshot for debugging
        page.screenshot(path=f"/tmp/otp-capture-{name.replace('/', '-')}.png")
        
        # Look for phone input and fill it
        phone_input = None
        selectors = [
            'input[type="tel"]',
            'input[name="phone"]',
            'input[name="phoneNumber"]',
            'input[name="phone_number"]',
            'input[name="phoneNumberInput"]',
            'input[placeholder*="phone"]',
            'input[placeholder*="Phone"]',
            'input[id*="phone"]',
            'input[data-testid*="phone"]',
        ]
        
        for sel in selectors:
            try:
                elements = page.locator(sel)
                if elements.count() > 0:
                    phone_input = sel
                    break
            except:
                continue
        
        if phone_input:
            print(f"    Found phone input: {phone_input}")
            try:
                page.locator(phone_input).fill(PHONE)
                time.sleep(1)
            except:
                pass
            
            # Look for "Send code" or "Continue" or "Next" buttons
            btn_selectors = [
                'button:has-text("Send")',
                'button:has-text("Continue")',
                'button:has-text("Next")',
                'button:has-text("Verify")',
                'button:has-text("Submit")',
                'input[type="submit"]',
                '[role="button"]:has-text("Send")',
                '[role="button"]:has-text("Continue")',
            ]
            
            for btn_sel in btn_selectors:
                try:
                    btn = page.locator(btn_sel)
                    if btn.count() > 0:
                        print(f"    Clicking button: {btn_sel}")
                        btn.first.click()
                        time.sleep(3)
                        break
                except:
                    continue
        else:
            print(f"    No phone input found, trying to look for phone section...")
            # Try to find any phone-related section
            try:
                phone_section = page.locator('text=/phone|Phone|PHONE/i')
                if phone_section.count() > 0:
                    phone_section.first.click()
                    time.sleep(2)
                    # Now try to fill phone input
                    for sel in selectors:
                        try:
                            elements = page.locator(sel)
                            if elements.count() > 0:
                                elements.first.fill(PHONE)
                                time.sleep(1)
                                break
                        except:
                            continue
            except:
                pass
        
        # Capture page content for analysis
        page_content = page.content()
        
        # Look for API URLs in the page source
        import re
        api_urls_in_page = set(re.findall(r'"(/api/[^"]+)"', page_content))
        api_urls_in_page.update(set(re.findall(r"'(/api/[^']+)'", page_content)))
        
        # Look for fetch/XHR patterns
        fetch_urls = set(re.findall(r'fetch\(["\']([^"\']+)["\']', page_content))
        api_urls_in_page.update(fetch_urls)
        
        # Look for XMLHttpRequest patterns
        xhr_urls = set(re.findall(r'open\(["\']POST["\'],\s*["\']([^"\']+)["\']', page_content))
        api_urls_in_page.update(xhr_urls)
        
        browser.close()
    
    return {
        "service": name,
        "url": url,
        "phone_input_found": phone_input is not None,
        "api_calls_captured": response_urls,
        "api_urls_in_page": sorted(api_urls_in_page),
        "fetch_urls": sorted(fetch_urls),
        "xhr_urls": sorted(xhr_urls),
    }

def test_captured_endpoint(api_url, name):
    """Test a captured API endpoint with curl."""
    if not api_url:
        return None
    
    # Try POST with phone number
    body = json.dumps({"phone": PHONE, "country": "US"})
    
    cmd = ["curl", "-s", "-X", "POST",
           "-H", "Content-Type: application/json",
           "-d", body,
           "--connect-timeout", "5", "--max-time", "10",
           "-w", "\n%{http_code}",
           api_url]
    
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=15)
        output = result.stdout.decode("utf-8", errors="replace")
        lines = output.strip().split("\n")
        code = lines[-1] if lines else "000"
        body_text = "\n".join(lines[:-1]) if len(lines) > 1 else ""
        return {"code": code, "body": body_text[:300]}
    except:
        return {"code": "000", "body": ""}

def main():
    results = []
    
    for name, url in SERVICES:
        print(f"\n{'='*60}")
        print(f"Capturing: {name}")
        print(f"URL: {url}")
        print(f"{'='*60}")
        
        result = capture_otp_api(name, url)
        results.append(result)
        
        # Print captured data
        if result["api_calls_captured"]:
            print(f"\n  📡 POST API calls captured:")
            for call in result["api_calls_captured"]:
                print(f"    {call['method']} {call['url']} -> {call['status']}")
        
        if result["api_urls_in_page"]:
            print(f"\n  🔍 API URLs in page source ({len(result['api_urls_in_page'])}):")
            for u in result["api_urls_in_page"]:
                print(f"    {u}")
        
        if result["fetch_urls"]:
            print(f"\n  🔍 fetch() URLs ({len(result['fetch_urls'])}):")
            for u in result["fetch_urls"]:
                print(f"    {u}")
        
        if result["xhr_urls"]:
            print(f"\n  🔍 XMLHttpRequest URLs ({len(result['xhr_urls'])}):")
            for u in result["xhr_urls"]:
                print(f"    {u}")
        
        print(f"\n  Phone input found: {result['phone_input_found']}")
        
        # Test captured endpoints
        if result["api_calls_captured"]:
            print(f"\n  🧪 Testing captured endpoints:")
            for call in result["api_calls_captured"]:
                test_result = test_captured_endpoint(call["url"], name)
                if test_result:
                    status = "✅" if test_result["code"].startswith("2") else "❌"
                    print(f"    {status} {call['url']} -> {test_result['code']}")
                    if test_result["code"].startswith("2"):
                        print(f"       Body: {test_result['body'][:200]}")
    
    # Save results
    with open("/tmp/otp_capture_results.json", "w") as f:
        json.dump(results, f, indent=2)
    
    print(f"\n\n{'='*60}")
    print(f"RESULTS SAVED TO /tmp/otp_capture_results.json")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
