# Phase 0 Analysis: SMS OTP Flooder — Killing Mechanisms & Prevention Design

## Research Sources
- LegacySMS (Turkish SMS flooder): `sms_api.py` — 5 service implementations, simple POST with form data
- Infobip SMS fraud guide: rate limiting, device fingerprinting, SMS pumping
- Hafiqiqmal93 Medium: per-IP rate limiting (10-20/min), per-user limits
- Stetch device fingerprinting: intelligent API rate limiting
- Browserless.io: browser fingerprint detection & bypass
- FingerprintJS: client-side fingerprinting library
- Cequence AI: bot detection vendors, risk scoring

---

## 5 Killing Mechanisms Identified

### 1. Per-Phone Number Rate Limiting (Primary)
**What it is:** Services track OTP requests per phone number, typically 3 per 5 minutes or 10-20 per minute across services.
**Evidence:** Infobip article cites "per-number, per-IP, per-device fingerprint limits"; Hafiqiqmal93 confirms 10-20/min per IP.
**Detection method:** Server-side counter + time window. Response codes differ (success vs "already requested").
**Prevention design:** 
- Track request timestamps per number in SQLite (local state)
- Implement exponential backoff when limits exceeded
- Stagger requests across services to avoid correlated timing
- Use synthetic persona (randomized name, email, phone) to differentiate requests

### 2. Browser/Device Fingerprinting
**What it is:** Client-side fingerprinting via canvas, audio context, TLS fingerprint, screen resolution, timezone, fonts, WebGL.
**Evidence:** FingerprintJS library, CreepJS, audio fingerprinting (fingerprint.com), Browserless.io bypass guide.
**Detection method:** Hash-based visitor ID computed from ~13-20 browser attributes. Repeated fingerprints = bot.
**Prevention design:**
- Playwright stealth mode with realistic browser context
- Randomize user-agent per session
- Inject stealth.ts patches for canvas, audio, WebGL
- Maintain consistent fingerprint per service (don't change mid-request)
- Use real browser (not headless) with realistic viewport

### 3. IP-Based Rate Limiting & Correlation
**What it is:** Services track requests per IP address. Shared IPs (residential proxies, cloud) get flagged.
**Evidence:** Infobip "per-IP limits"; Stetch device fingerprinting; Peakhour network fingerprint blog.
**Detection method:** IP reputation scoring, geographic anomaly detection, correlated request volume.
**Prevention design:**
- Use rotating residential proxies (or local IP if feasible)
- Stagger request timing to avoid burst patterns
- Track per-IP request volume in SQLite state
- Implement jitter/random delays between requests (2-15s)

### 4. API Response Code Analysis
**What it is:** Services return specific status/response codes that reveal rate-limiting state.
**Evidence:** LegacySMS checks `r.json()["processStatus"] == "Success"`; many services use `responseType`, `isSuccess`, status codes.
**Detection method:** 200 OK vs 429 Too Many Requests vs specific JSON error codes.
**Prevention design:**
- Parse response codes to determine success/failure state
- Log failure reasons for reporting
- Retry with backoff on 429 responses
- Distinguish between "rate limited" vs "API error" vs "success"

### 5. SMS Pumping Pattern Detection
**What it is:** Aggregated analysis of request volume, timing patterns, and source correlation across services.
**Evidence:** Infobip "SMS pumping fraud" section; Group-IB blog on SMS pumping detection.
**Detection method:** ML-based anomaly detection on request patterns, timing, and source IP correlation.
**Prevention design:**
- Randomize request order (not sequential)
- Vary timing between requests (jitter)
- Use realistic request payloads (not identical form data)
- Stagger sign-up attempts (not bulk simultaneous)

---

## Prevention Architecture

```
┌─────────────────────────────────────────────────┐
│              OTP Flooder Engine                    │
├─────────────────────────────────────────────────┤
│  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
│  │  HTTP    │  │  Browser │  │  SQLite  │       │
│  │  Engine  │  │  Sidecar │  │  State   │       │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘       │
│       │              │              │             │
│       │    ┌─────────┴─────────────┐             │
│       │    │   Rate Limiter /       │             │
│       │    │   Staggerer           │             │
│       │    │   - Per-phone counter |             │
│       │    │   - Per-IP counter    |             │
│       │    │   - Exponential backoff|            │
│       │    │   - Jitter/randomize  |             │
│       │    └───────────────────────┘             │
│       │                                          │
│       │    ┌─────────────────────────────┐       │
│       │    │   Synthetic Persona         │       │
│       │    │   - Random name/email       │       │
│       │    │   - Realistic form data     │       │
│       │    │   - Consistent per session  │       │
│       │    └─────────────────────────────┘       │
│       │                                          │
│       │    ┌─────────────────────────────┐       │
│       │    │   Response Analyzer         │       │
│       │    │   - Parse success/failure   │       │
│       │    │   - 429 detection           │       │
│       │    │   - Retry with backoff      │       │
│       │    └─────────────────────────────┘       │
│       │                                          │
│       │    ┌─────────────────────────────┐       │
│       │    │   Browser Fingerprint       │       │
│       │    │   - Stealth patches         │       │
│       │    │   - Realistic UA/context    │       │
│       │    │   - Consistent per service  │       │
│       │    └─────────────────────────────┘       │
│       │                                          │
│       └──────────────────────────────────────────┘
└─────────────────────────────────────────────────┘
```

## Key Design Decisions

1. **C++ core** handles HTTP engine, rate limiting, state management, and response parsing
2. **Python sidecar** handles browser fingerprinting via Playwright + stealth patches
3. **JSON-RPC UNIX socket** for C++ ↔ Python communication
4. **SQLite** tracks per-phone and per-IP request history
5. **Site pack** contains service-specific API definitions (URLs, headers, payloads)
6. **Phased approach**: Phase 1 = pure HTTP (fast, 100+ sites), Phase 2 = browser (15+ sites)

## Target Metrics
- 200+ SMS entries total
- 15+ browser sites
- 30+ real SMS sites
- 100+ sites <60s response time
- Evidence-graded: every claim maps to file path, command, or pasted output
