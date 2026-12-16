# Project guidance

## Scope

This project is restricted to **offline NANP validation and testing**.

- In scope: offline validation of US (NANP) phone numbers (E.164), synthetic
  persona generation, rate limiting logic, response parsing, HTTP engine,
  state management, CLI/config behavior, tests.
- Out of scope: automated OTP flooding, mass signups, or any unsolicited
  SMS/call sending. Do not implement or extend live-sending paths.

## Project facts

- Offline NANP validation tool: validates a single E.164 US (NANP) number,
  graded on evidence with verified probe records.
- Stack: C++20 core (CMake; libcurl, SQLite, nlohmann/json; hand-rolled NANP
  validation in `src/core/nanp_validation.cpp`), Python sidecar (Playwright +
  stealth fingerprinting), JSON-RPC UNIX socket, per-phone/per-IP state.
- Layout: src/{core,http,browser,engine,proxy,detect,registry,cli}, tests/,
  docs/ (Phase 0 analysis), config/. (sidecar lives under src/browser/)

## Commands

- Build: `cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j$(nproc)`
- Test: run the C++ test suite under build/ (tests/ + src/tests/).

## Workflow

1. REPRODUCE -> LOCATE -> PATCH -> VERIFY -> REPORT.
2. Verify with real command output; never claim verified without evidence.
