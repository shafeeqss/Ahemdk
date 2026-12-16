# Project guidance

## Scope

This project sends **real OTP SMS** to a target phone number by driving live
service signup/login endpoints.

- In scope: sending OTP SMS requests to a target number across sitepack sites,
  NANP/E.164 number validation, synthetic persona generation, stealth browser
  fingerprinting, proxy rotation, rate limiting, response parsing, state
  management, CLI/config/GUI behavior, tests.
- The HTTP engine and Playwright sidecar submit real requests; services deliver
  real OTP messages to the target phone.

## Project facts

- OTP SMS flooder: takes a phone number, normalizes it to E.164, and fires the
  signup/login flow for each selected service in `sitepack/`, reporting per-site
  OTP delivery status.
- Stack: C++20 core (CMake; libcurl, SQLite, nlohmann/json; hand-rolled NANP
  validation in `src/core/nanp_validation.cpp`), Python sidecar (Playwright +
  stealth fingerprinting), JSON-RPC UNIX socket, per-phone/per-IP state,
  tkinter desktop GUI in `app/otp_app.py`.
- Layout: src/{core,http,browser,engine,proxy,detect,registry,cli}, tests/,
  docs/ (Phase 0 analysis), config/, scripts/, sitepack/, presets/.

## Commands

- Build: `cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j$(nproc)`
- Test: run the C++ test suite under build/ (tests/ + src/tests/).
- GUI: `python3 app/otp_app.py --working-only`

## Workflow

1. REPRODUCE -> LOCATE -> PATCH -> VERIFY -> REPORT.
2. Verify with real command output; never claim verified without evidence.
