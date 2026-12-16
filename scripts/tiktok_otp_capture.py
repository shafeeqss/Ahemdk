#!/usr/bin/env python3
"""Targeted TikTok OTP capture: navigate to phone step, fill phone, click send, capture API."""

import json
import time
from playwright.sync_api import sync_playwright

PHONE = "+15551234567"
PHONE_RAW = "15551234567"

def capture(name, url, steps, timeout=60):
    """Navigate through custom steps, fill phone, click send, capture OTP API."""
    all_network = []
    phone_filled = False
    clicked = False
    current_url = url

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

        # Navigate to initial URL
        print(f"  Navigating to {name}...")
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=20000)
        except:
            pass
        time.sleep(3)

        # Execute custom steps
        for step in steps:
            step_type = step["type"]
            if step_type == "goto":
                print(f"    Goto: {step['url']}")
                try:
                    page.goto(step["url"], wait_until="domcontentloaded", timeout=15000)
                except:
                    pass
                time.sleep(step.get("wait", 3))
            elif step_type == "fill_phone":
                print(f"    Filling phone: {PHONE}")
                selectors = step.get("selectors", [
                    'input[type="tel"]',
                    'input[name="phone"]',
                    'input[name="phoneNumber"]',
                    'input[name="phone_number"]',
                    'input[placeholder*="phone"]',
                    'input[placeholder*="Phone"]',
                    'input[id*="phone"]',
                    'input[name*="phone"]',
                ])
                for sel in selectors:
                    try:
                        elements = page.locator(sel)
                        if elements.count() > 0:
                            print(f"      Found input: {sel}")
                            elements.first.fill(PHONE)
                            phone_filled = True
                            time.sleep(1)
                            break
                    except:
                        continue
            elif step_type == "click":
                print(f"    Click: {step['selector']}")
                try:
                    page.locator(step["selector"]).first.click()
                    time.sleep(step.get("wait", 3))
                except Exception as e:
                    print(f"      Error: {e}")
            elif step_type == "fill_field":
                print(f"    Fill field: {step['selector']} = {step['value'][:30]}")
                try:
                    page.locator(step["selector"]).first.fill(step["value"])
                    time.sleep(1)
                except:
                    pass
            elif step_type == "click_text":
                print(f"    Click text: {step['text']}")
                try:
                    page.get_by_role("button", name=step["text"]).first.click()
                    time.sleep(step.get("wait", 3))
                except:
                    try:
                        page.get_by_text(step["text"]).first.click()
                        time.sleep(step.get("wait", 3))
                    except:
                        pass
            elif step_type == "wait":
                time.sleep(step.get("duration", 3))
            elif step_type == "keyboard":
                print(f"    Keyboard: {step['keys']}")
                try:
                    page.keyboard.press(step["keys"])
                    time.sleep(3)
                except:
                    pass

        current_url = page.url
        page.screenshot(path=f"/tmp/otp-tiktok-final.png")

        browser.close()

    # Analyze for OTP API calls
    otp_apis = []
    for call in all_network:
        url = call["url"]
        method = call["method"]
        post_data = call.get("post_data", "") or ""
        # Look for phone OTP patterns
        is_phone_api = (
            any(kw in url.lower() for kw in ["phone", "otp", "sms", "verify", "code", "validation", "auth", "login"])
            and method == "POST"
        )
        has_phone_data = any(kw in post_data.lower() for kw in ["phone", "mobile", "number", "15551234567"])
        
        if is_phone_api or has_phone_data:
            otp_apis.append(call)

    return {
        "service": name,
        "initial_url": url,
        "final_url": current_url,
        "phone_filled": phone_filled,
        "clicked_send": clicked,
        "all_network": all_network,
        "otp_apis": otp_apis,
        "step_results": {s.get("type","?"): True for s in steps},
    }

def main():
    results = []

    # === TIKTOK: Phone-first flow ===
    print(f"\n{'='*60}")
    print("TARGETED TIKTOK CAPTURE")
    print(f"{'='*60}")
    
    steps = [
        {"type": "goto", "url": "https://www.tiktok.com/signup", "wait": 5},
        {"type": "fill_field", "selector": 'input[name="phone"]', "value": PHONE},
        {"type": "wait", "duration": 2},
        {"type": "click", "selector": 'button:has-text("Continue")', "wait": 5},
        {"type": "click", "selector": 'button:has-text("Next")', "wait": 5},
        {"type": "click", "selector": 'button:has-text("Send")', "wait": 5},
        {"type": "click", "selector": 'button:has-text("get code")', "wait": 5},
        {"type": "click", "selector": 'button:has-text("Get Code")', "wait": 5},
        {"type": "keyboard", "keys": "Control+Enter"},
        {"type": "wait", "duration": 3},
    ]
    
    result = capture("TikTok", "https://www.tiktok.com/signup", steps)
    results.append(result)
    
    print(f"\n  phone_filled={result['phone_filled']}")
    print(f"  final_url: {result['final_url']}")
    print(f"  OTP APIs found: {len(result['otp_apis'])}")
    for api in result["otp_apis"]:
        print(f"\n  === API ===")
        print(f"  URL: {api['url']}")
        print(f"  Method: {api['method']}")
        print(f"  Status: {api['status']}")
        if api.get("post_data"):
            print(f"  Body: {api['post_data'][:500]}")
        if api.get("content_type"):
            print(f"  Content-Type: {api['content_type']}")

    # === TIKTOK: Try email-first flow (then switch to phone) ===
    print(f"\n{'='*60}")
    print("TARGETED TIKTOK - Email first flow")
    print(f"{'='*60}")
    
    steps2 = [
        {"type": "goto", "url": "https://www.tiktok.com/signup", "wait": 5},
        {"type": "fill_field", "selector": 'input[name="email"]', "value": "YOUR_EMAIL"},
        {"type": "fill_field", "selector": 'input[name="password"]', "value": "Testpass123!"},
        {"type": "wait", "duration": 2},
        {"type": "click", "selector": 'button:has-text("Continue")', "wait": 5},
        {"type": "click", "selector": 'button:has-text("Next")', "wait": 5},
        {"type": "click_text", "text": "Use phone number", "wait": 5},
        {"type": "fill_field", "selector": 'input[name="phone"]', "value": PHONE},
        {"type": "wait", "duration": 2},
        {"type": "click", "selector": 'button:has-text("Continue")', "wait": 5},
        {"type": "click", "selector": 'button:has-text("Send")', "wait": 5},
        {"type": "keyboard", "keys": "Control+Enter"},
        {"type": "wait", "duration": 3},
    ]
    
    result2 = capture("TikTok-email-first", "https://www.tiktok.com/signup", steps2)
    results.append(result2)
    
    print(f"\n  phone_filled={result2['phone_filled']}")
    print(f"  final_url: {result2['final_url']}")
    print(f"  OTP APIs found: {len(result2['otp_apis'])}")
    for api in result2["otp_apis"]:
        print(f"\n  === API ===")
        print(f"  URL: {api['url']}")
        print(f"  Method: {api['method']}")
        print(f"  Status: {api['status']}")
        if api.get("post_data"):
            print(f"  Body: {api['post_data'][:500]}")

    # === DISCORD: Try phone-first flow ===
    print(f"\n{'='*60}")
    print("TARGETED DISCORD CAPTURE")
    print(f"{'='*60}")
    
    steps3 = [
        {"type": "goto", "url": "https://discord.com/signup", "wait": 5},
        {"type": "click_text", "text": "Use your phone number", "wait": 5},
        {"type": "fill_field", "selector": 'input[name="phone"]', "value": PHONE},
        {"type": "wait", "duration": 2},
        {"type": "click", "selector": 'button:has-text("Continue")', "wait": 5},
        {"type": "click", "selector": 'button:has-text("Send")', "wait": 5},
        {"type": "keyboard", "keys": "Control+Enter"},
        {"type": "wait", "duration": 3},
    ]
    
    result3 = capture("Discord-phone", "https://discord.com/signup", steps3)
    results.append(result3)
    
    print(f"\n  phone_filled={result3['phone_filled']}")
    print(f"  final_url: {result3['final_url']}")
    print(f"  OTP APIs found: {len(result3['otp_apis'])}")
    for api in result3["otp_apis"]:
        print(f"\n  === API ===")
        print(f"  URL: {api['url']}")
        print(f"  Method: {api['method']}")
        print(f"  Status: {api['status']}")
        if api.get("post_data"):
            print(f"  Body: {api['post_data'][:500]}")

    # === SAVE ===
    with open("/tmp/otp_targeted_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\n\n{'='*60}")
    print(f"RESULTS SAVED TO /tmp/otp_targeted_results.json")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
