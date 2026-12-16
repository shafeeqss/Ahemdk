#!/usr/bin/env python3
"""Scrape signup pages for phone OTP API endpoints and test them."""

import json
import re
import subprocess
import sys
import time
from urllib.parse import urljoin

PHONE = "15551234567"
E164 = "15551234567"

# Known API endpoint patterns to look for in page source
API_PATTERNS = [
    r'"/api/[^"]*phone[^"]*"',
    r'"/api/[^"]*otp[^"]*"',
    r'"/api/[^"]*sms[^"]*"',
    r'"/api/[^"]*verify[^"]*"',
    r'"/api/[^"]*auth[^"]*"',
    r'"/api/[^"]*signup[^"]*"',
    r'"/api/[^"]*register[^"]*"',
    r'"/api/[^"]*login[^"]*"',
    r'"/api/[^"]*session[^"]*"',
    r'"/api/[^"]*token[^"]*"',
    r'"/api/[^"]*code[^"]*"',
    r'"/api/[^"]*send[^"]*"',
    r'"/api/[^"]*challenge[^"]*"',
    r'"/api/[^"]*verification[^"]*"',
    r'"/api/[^"]*twilio[^"]*"',
    r'"/api/[^"]*phone_one[^"]*"',
]

# Common API base paths to try
API_BASES = [
    "/api/v9/",
    "/api/v10/",
    "/api/v8/",
    "/api/v1/",
    "/api/v2/",
    "/api/v3/",
    "/api/v4/",
    "/api/v5/",
    "/api/v6/",
    "/api/v7/",
    "/api/v11/",
    "/api/v12/",
]

def fetch_page(url):
    """Fetch a page and return its content."""
    try:
        result = subprocess.run(
            ["curl", "-s", "-L", "--connect-timeout", "10", "--max-time", "15", url],
            capture_output=True, timeout=20
        )
        return result.stdout.decode("utf-8", errors="replace")
    except:
        return ""

def extract_api_urls(page, base_url):
    """Extract API-related URLs from page source."""
    urls = set()
    for pattern in API_PATTERNS:
        for match in re.finditer(pattern, page):
            url = match.group(0).strip('"')
            if url.startswith('/'):
                url = urljoin(base_url, url)
            if '/api/' in url:
                urls.add(url)
    return urls

def test_endpoint(url, method="POST", body=None, headers=None):
    """Test an endpoint with curl and return HTTP status + response."""
    cmd = ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
           "-X", method,
           "--connect-timeout", "5", "--max-time", "10"]
    if headers:
        for k, v in headers.items():
            cmd.extend(["-H", f"{k}: {v}"])
    if body:
        cmd.extend(["-d", body])
    cmd.append(url)
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=15)
        code = result.stdout.decode().strip()
        return code, result.returncode
    except:
        return "000", -1

def test_endpoint_body(url, method="POST", body=None, headers=None):
    """Test an endpoint and return HTTP status + body."""
    cmd = ["curl", "-s", "-X", method,
           "--connect-timeout", "5", "--max-time", "10"]
    if headers:
        for k, v in headers.items():
            cmd.extend(["-H", f"{k}: {v}"])
    if body:
        cmd.extend(["-d", body])
    cmd.append(url)
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=15)
        code = result.stdout.decode().strip()
        body_text = result.stdout.decode("utf-8", errors="replace")
        return code, body_text
    except:
        return "000", ""

def discover_from_page(name, url):
    """Discover API endpoints from a signup page."""
    print(f"\n{'='*60}")
    print(f"Scanning: {name}")
    print(f"Page URL: {url}")
    print(f"{'='*60}")
    
    page = fetch_page(url)
    if not page:
        print("  No page content")
        return []
    
    found_urls = extract_api_urls(page, url)
    
    if not found_urls:
        print("  No API URLs found in page source")
        return []
    
    print(f"  Found {len(found_urls)} API URLs:")
    for u in sorted(found_urls):
        print(f"    {u}")
    
    return sorted(found_urls)

def test_known_endpoints(name, domain, phone):
    """Test common OTP endpoint patterns for a domain."""
    results = {}
    
    # Common OTP endpoint patterns
    endpoints = [
        f"https://{domain}/api/v9/phone/verify",
        f"https://{domain}/api/v10/phone/verify",
        f"https://{domain}/api/v8/phone/verify",
        f"https://{domain}/api/v1/phone/verify",
        f"https://{domain}/api/v1/sms/send",
        f"https://{domain}/api/v1/verify/sms",
        f"https://{domain}/api/v1/auth/sms",
        f"https://{domain}/api/v1/auth/send-otp",
        f"https://{domain}/api/v1/otp/send",
        f"https://{domain}/api/v1/phone/otp",
        f"https://{domain}/api/v1/phone/send-code",
        f"https://{domain}/api/v1/send-code",
        f"https://{domain}/api/v1/verify",
        f"https://{domain}/api/v1/auth/verify",
        f"https://{domain}/api/v1/auth/send",
        f"https://{domain}/api/v1/signup/phone",
        f"https://{domain}/api/v1/register/sms",
        f"https://{domain}/api/v1/twilio/send",
        f"https://{domain}/api/v1/otp",
        f"https://{domain}/api/v1/send",
        f"https://{domain}/api/v1/phone",
        f"https://{domain}/api/v1/auth",
    ]
    
    body = json.dumps({"phone": phone, "country": "US"})
    
    for ep in endpoints:
        code, _ = test_endpoint(ep, "POST", body)
        if code.startswith("2"):
            results[ep] = code
            print(f"  ✅ {ep} -> {code}")
    
    return results

def main():
    # Services to scan (focus on high-value ones first)
    services = [
        ("Discord", "https://discord.com/signup"),
        ("Google", "https://accounts.google.com/signup"),
        ("Facebook", "https://facebook.com/signup"),
        ("Instagram", "https://instagram.com/signup"),
        ("Twitter/X", "https://x.com/signup"),
        ("WhatsApp", "https://whatsapp.com/signup"),
        ("Reddit", "https://reddit.com/signup"),
        ("TikTok", "https://tiktok.com/signup"),
        ("Telegram", "https://telegram.org/signup"),
        ("Signal", "https://signal.org/signup"),
        ("Slack", "https://slack.com/signup"),
        ("LinkedIn", "https://www.linkedin.com/signup"),
        ("Snapchat", "https://www.snapchat.com/signup"),
        ("Twitch", "https://www.twitch.com/signup"),
        ("Spotify", "https://www.spotify.com/signup"),
        ("Uber", "https://www.uber.com/signup"),
        ("DoorDash", "https://www.doordash.com/signup"),
        ("Airbnb", "https://www.airbnb.com/signup"),
        ("Amazon", "https://www.amazon.com/ap/signin"),
        ("Apple", "https://appleid.apple.com/account"),
        ("LinkedIn", "https://www.linkedin.com/jobs/view/"),
        ("Pinterest", "https://www.pinterest.com/signup/"),
        ("YouTube", "https://www.youtube.com/signup"),
        ("Medium", "https://medium.com/m/signin"),
        ("Slack", "https://slack.com/signup"),
        ("Tinder", "https://tinder.com/"),
        ("Bumble", "https://bumble.com/"),
        ("WhatsApp", "https://web.whatsapp.com/signup"),
        ("Uber", "https://m.uber.com/"),
        ("DoorDash", "https://www.doordash.com/auth/signup"),
        ("Amazon", "https://www.amazon.com/ap/signin"),
    ]
    
    discovered = {}
    
    for name, url in services:
        # Discover from page
        found = discover_from_page(name, url)
        
        # Also try known OTP patterns
        domain = url.split("//")[1].split("/")[0]
        known = test_known_endpoints(name, domain, E164)
        
        if found or known:
            discovered[name] = {
                "page_url": url,
                "discovered": found,
                "working": known,
            }
        
        time.sleep(0.5)
    
    # Save results
    with open("/tmp/otp_discovery.json", "w") as f:
        json.dump(discovered, f, indent=2)
    
    print(f"\n\n{'='*60}")
    print(f"RESULTS SAVED TO /tmp/otp_discovery.json")
    print(f"{'='*60}")
    
    # Print summary
    working = {k: v["working"] for k, v in discovered.items() if v["working"]}
    print(f"\nWorking endpoints: {len(working)}")
    for name, eps in working.items():
        print(f"\n  {name}:")
        for ep, code in eps.items():
            print(f"    {ep} -> {code}")

if __name__ == "__main__":
    main()
