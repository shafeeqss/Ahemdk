#!/usr/bin/env python3
"""Test real SMS OTP endpoints for major services."""

import json
import subprocess
import sys
import time

PHONE = "15551234567"
E164 = "15551234567"

def test_endpoint(name, url, method="POST", body=None, headers=None, expect_200=True):
    """Test an endpoint and return (code, body)."""
    cmd = ["curl", "-s", "-X", method,
           "--connect-timeout", "5", "--max-time", "10",
           "-w", "\n%{http_code}"]
    if headers:
        for k, v in headers.items():
            cmd.extend(["-H", f"{k}: {v}"])
    if body:
        cmd.extend(["-d", body])
    cmd.append(url)
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=15)
        output = result.stdout.decode("utf-8", errors="replace")
        lines = output.strip().split("\n")
        code = lines[-1] if lines else "000"
        body_text = "\n".join(lines[:-1]) if len(lines) > 1 else ""
        
        status = "✅" if code.startswith("2") else "❌"
        print(f"  {status} {name}: {code}")
        if code.startswith("2") and expect_200:
            print(f"     Body: {body_text[:200]}")
        return code, body_text
    except:
        print(f"  ❌ {name}: TIMEOUT")
        return "000", ""

def test_discord():
    """Discord OTP flow: requires session from /api/v9/identifications"""
    print("\n=== Discord ===")
    # Discord's OTP endpoint is /api/v9/phone/verify or /api/v9/identifications
    # But it requires a session cookie from the signup flow
    
    # Try the known endpoint with session cookie
    code, body = test_endpoint(
        "v9/phone/verify",
        "https://discord.com/api/v9/phone/verify",
        "POST",
        json.dumps({"phone": PHONE, "country": "US"}),
        {"Content-Type": "application/json", "User-Agent": "DiscordClient/1.0"}
    )
    
    # Try v10
    code, body = test_endpoint(
        "v10/phone/verify",
        "https://discord.com/api/v10/phone/verify",
        "POST",
        json.dumps({"phone": PHONE, "country": "US"}),
        {"Content-Type": "application/json", "User-Agent": "DiscordClient/1.0"}
    )
    
    # Try with session
    code, body = test_endpoint(
        "v9/identifications (with session)",
        "https://discord.com/api/v9/identifications",
        "POST",
        json.dumps({"phone": PHONE, "country": "US", "consent": True}),
        {"Content-Type": "application/json", "User-Agent": "DiscordClient/1.0"}
    )

def test_google():
    """Google OTP flow: /accounts/VerifyPhone with challenge"""
    print("\n=== Google ===")
    # Google's phone verification typically goes through:
    # POST https://accounts.google.com/VerifyPhone
    # Requires: session cookie, GAPS token, challenge token
    
    # Try the direct endpoint
    code, body = test_endpoint(
        "VerifyPhone",
        "https://accounts.google.com/VerifyPhone",
        "POST",
        json.dumps({"PhoneNumber": PHONE}),
        {"Content-Type": "application/json"}
    )
    
    # Try the OTP send endpoint
    code, body = test_endpoint(
        "accounts/VerifyPhone/otp/send",
        "https://accounts.google.com/accounts/VerifyPhone/otp/send",
        "POST",
        json.dumps({"PhoneNumber": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_twitter():
    """Twitter/X OTP: needs specific headers and flow"""
    print("\n=== Twitter/X ===")
    # Twitter's real OTP flow:
    # 1. GET /2/user/signup_field_options to get fields
    # 2. POST /2/user/signup to create account -> returns session
    # 3. POST /2/internal/autoservice/phone/verify with session
    
    # Try the internal OTP endpoint
    code, body = test_endpoint(
        "internal/phone/verify",
        "https://x.com/2/internal/autoservice/phone/verify",
        "POST",
        json.dumps({"phone_number": PHONE}),
        {
            "Content-Type": "application/json",
            "X-Twitter-Active-User": "yes",
            "X-Twitter-Auth-Type": "OAuth2Session",
            "User-Agent": "TwitterAndroid/10.18.0"
        }
    )
    
    # Try the public API
    code, body = test_endpoint(
        "api/v1/phone/verify",
        "https://api.twitter.com/1.1/account/verify_credentials.json",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_instagram():
    """Instagram OTP: /api/v1/accounts/initiate_new_password_flow/"""
    print("\n=== Instagram ===")
    code, body = test_endpoint(
        "initiate_new_password_flow",
        "https://www.instagram.com/api/v1/accounts/initiate_new_password_flow/",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )
    
    # Try the OTP send endpoint
    code, body = test_endpoint(
        "sms/send",
        "https://www.instagram.com/api/v1/accounts/sms/send",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_facebook():
    """Facebook OTP: /api/graphql/"""
    print("\n=== Facebook ===")
    code, body = test_endpoint(
        "api/graphql",
        "https://www.facebook.com/api/graphql/",
        "POST",
        json.dumps({"variables": {"phone": PHONE}}),
        {"Content-Type": "application/json"}
    )

def test_whatsapp():
    """WhatsApp: uses web.whatsapp.com with specific flow"""
    print("\n=== WhatsApp ===")
    code, body = test_endpoint(
        "web/signup",
        "https://web.whatsapp.com/signup",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_reddit():
    """Reddit: /api/v1/verify/phone"""
    print("\n=== Reddit ===")
    code, body = test_endpoint(
        "api/verify/phone",
        "https://www.reddit.com/api/v1/verify/phone",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_tiktok():
    """TikTok: /api/sms/phone/send_code/"""
    print("\n=== TikTok ===")
    code, body = test_endpoint(
        "sms/phone/send_code",
        "https://www.tiktok.com/api/sms/phone/send_code/",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_telegram():
    """Telegram: uses MTProto, not REST API for SMS"""
    print("\n=== Telegram ===")
    code, body = test_endpoint(
        "api/v1/phone/verify",
        "https://telegram.org/api/v1/phone/verify",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )
    # Telegram's real flow uses MTProto (custom binary protocol)
    # Not available via simple HTTP POST

def test_slack():
    """Slack: /api/auth.test or /api/users.auth"""
    print("\n=== Slack ===")
    code, body = test_endpoint(
        "api/auth.test",
        "https://slack.com/api/auth.test",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )
    
    # Try the signup endpoint
    code, body = test_endpoint(
        "api/users.auth",
        "https://slack.com/api/users.auth",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_spotify():
    """Spotify: /api/auth/phone"""
    print("\n=== Spotify ===")
    code, body = test_endpoint(
        "api/auth/phone",
        "https://www.spotify.com/api/auth/phone",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_twitch():
    """Twitch: /api/helix/phone/verify"""
    print("\n=== Twitch ===")
    code, body = test_endpoint(
        "api/helix/phone/verify",
        "https://api.twitch.tv/helix/phone/verify",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_snapchat():
    """Snapchat: /api/v1/phone/verify"""
    print("\n=== Snapchat ===")
    code, body = test_endpoint(
        "api/v1/phone/verify",
        "https://api.snapchat.com/api/v1/phone/verify",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_tinder():
    """Tinder: /api/gencat/v1/auth/phone/verify"""
    print("\n=== Tinder ===")
    code, body = test_endpoint(
        "auth/phone/verify",
        "https://api.gensparkservices.com/v1/auth/phone/verify",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_uber():
    """Uber: /api/v1/otp/send"""
    print("\n=== Uber ===")
    code, body = test_endpoint(
        "api/v1/otp/send",
        "https://www.uber.com/api/v1/otp/send",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_doordash():
    """DoorDash: /api/v2/phone/verify"""
    print("\n=== DoorDash ===")
    code, body = test_endpoint(
        "api/v2/phone/verify",
        "https://www.doordash.com/api/v2/phone/verify",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_amazon():
    """Amazon: /ap/verifyPhone"""
    print("\n=== Amazon ===")
    code, body = test_endpoint(
        "ap/verifyPhone",
        "https://www.amazon.com/ap/verifyPhone",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_apple():
    """Apple: /account/api/v1/phone/verify"""
    print("\n=== Apple ===")
    code, body = test_endpoint(
        "account/api/v1/phone/verify",
        "https://appleid.apple.com/account/api/v1/phone/verify",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_pinterest():
    """Pinterest: /api/v1/phone/verify"""
    print("\n=== Pinterest ===")
    code, body = test_endpoint(
        "api/v1/phone/verify",
        "https://www.pinterest.com/api/v1/phone/verify",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_youtube():
    """YouTube: /accounts/VerifyPhone (same as Google)"""
    print("\n=== YouTube ===")
    code, body = test_endpoint(
        "accounts/VerifyPhone",
        "https://accounts.google.com/VerifyPhone",
        "POST",
        json.dumps({"PhoneNumber": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_medium():
    """Medium: /api/verify-phone"""
    print("\n=== Medium ===")
    code, body = test_endpoint(
        "api/verify-phone",
        "https://medium.com/api/verify-phone",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_signal():
    """Signal: /api/v1/phone/verify"""
    print("\n=== Signal ===")
    code, body = test_endpoint(
        "api/v1/phone/verify",
        "https://signal.org/api/v1/phone/verify",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_bumble():
    """Bumble: /api/v1/phone/verify"""
    print("\n=== Bumble ===")
    code, body = test_endpoint(
        "api/v1/phone/verify",
        "https://api.bumble.com/api/v1/phone/verify",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_airbnb():
    """Airbnb: /api/v3/phone/verify"""
    print("\n=== Airbnb ===")
    code, body = test_endpoint(
        "api/v3/phone/verify",
        "https://www.airbnb.com/api/v3/phone/verify",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def test_yelp():
    """Yelp: /api/v1/phone/verify"""
    print("\n=== Yelp ===")
    code, body = test_endpoint(
        "api/v1/phone/verify",
        "https://www.yelp.com/api/v1/phone/verify",
        "POST",
        json.dumps({"phone": PHONE}),
        {"Content-Type": "application/json"}
    )

def main():
    """Run all tests."""
    tests = [
        test_discord,
        test_google,
        test_twitter,
        test_instagram,
        test_facebook,
        test_whatsapp,
        test_reddit,
        test_tiktok,
        test_telegram,
        test_slack,
        test_spotify,
        test_twitch,
        test_snapchat,
        test_tinder,
        test_uber,
        test_doordash,
        test_amazon,
        test_apple,
        test_pinterest,
        test_youtube,
        test_medium,
        test_signal,
        test_bumble,
        test_airbnb,
        test_yelp,
    ]
    
    for test in tests:
        test()
        time.sleep(0.3)

if __name__ == "__main__":
    main()
