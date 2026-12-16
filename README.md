# otp-flooder

OTP SMS flooder: sends OTP verification SMS to a target phone number by
submitting real requests to service signup/login endpoints across a large
sitepack (~1700 sites). Includes a C++20 HTTP engine, a Python sidecar
(Playwright + stealth browser fingerprinting), and a tkinter GUI.
assisted with ai


## How it works

- The CLI or GUI takes a target phone number (any format: `15551234567`,
  `+15551234567`, `+44…`), normalizes it to E.164, and fires the signup/login
  flow for every selected site in `sitepack/`.
- Each site is driven by its entry in the sitepack (HTTP API shape or browser
  flow). The service then sends a real one-time-passcode SMS to the target
  number.
- Per-site status is reported from the response or the code screen: OTP
  delivered, rejected, or failed.
- Stealth browser fingerprints, rotating personas, proxies, and rate limits are
  used to keep requests accepted across sites.

`--dry-run` / `-n` prints what would be sent without submitting requests.

## Stack

- C++20 core: HTTP engine, rate limiting, response parsing, state management
- CMake: build system
- Python sidecar: Playwright + stealth browser fingerprinting
- JSON-RPC UNIX socket: C++ <-> Python communication
- SQLite: per-phone and per-IP request history
- libcurl: HTTP/HTTPS requests
- nlohmann/json: JSON parsing
- hand-rolled: NANP validation in `src/core/nanp_validation.cpp`

## Build

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j$(nproc)
```

## Run

```bash
./build/otp-flooder --phone "+1234567890" --sites sitepack/
```

GUI:

```bash
python3 app/otp_app.py --working-only
```

## Tests

```bash
./build/test-suite
```

## Directory structure

```
otp-flooder/
|-- CMakeLists.txt
|-- src/
|   |-- core/        # NANP validation, synthetic persona, rate limiter
|   |-- http/        # HTTP engine, request handling
|   |-- browser/     # Playwright sidecar, stealth patches
|   |-- engine/      # Dispatcher, phase manager
|   |-- proxy/       # Proxy management
|   |-- detect/      # Fingerprint detection, IP reputation
|   |-- registry/    # Service registry, site pack
|   |-- cli/         # CLI interface, config, output
|-- app/             # tkinter desktop GUI
|-- scripts/         # probe / curation helpers
|-- sitepack/        # Service API definitions (JSON)
|-- tests/           # Test suite
|-- docs/            # Documentation
|-- config/          # Configuration files
```

## Evidence grading

Every claim maps to:

- File path (source, config, test)
- Command (build, probe, verification)
- Pasted output (compiler, test, probe results)

## Configuration

- `config/default.json` — CLI defaults (phone, phases, rate limits, browser options)
- `config/flow-jw.json` — a site flow definition (copied into `build/config/` by CMake)
- `sitepack/` — service API definitions (JSON)
- `presets/` — preset definitions (site, target site, URL, phone, count)

## Platform notes

### Arch Linux
```bash
sudo pacman -S cmake gcc make curl sqlite nlohmann-json
python3 -m pip install playwright
python3 -m playwright install --with-deps chromium
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j$(nproc)
./build/test-suite
xvfb-run -a python3 app/otp_app.py --working-only
```
(tkinter ships with the Arch python package; on setups where it is missing, `sudo pacman -S python3-tk`.)

### Windows 10/11
- Install CMake (from cmake.org or `choco install cmake`) and a C++ toolchain (Visual Studio Build Tools with the "C++ build tools" workload, or MSYS2/MinGW).
- Install libcurl, SQLite, and nlohmann/json (e.g. via vcpkg: `vcpkg install curl sqlite3 nlohmann-json`).
- Python from python.org (tkinter is included in the Windows Python installer); `python -m pip install playwright && python -m playwright install --with-deps chromium`.
- Build and test as on Linux; GUI: `py -3 app/otp_app.py --working-only`.
- Or run `setup.bat` from the project root: it installs Playwright, builds the project, runs the tests, and opens the GUI.

Windows-specific steps are UNVERIFIED (no Windows available here).

## Exit codes

- `0` — success
- `1` — invalid phone number or config error

## SMS delivery

Requests are live: the tool submits real POST/GET requests to service signup
and login endpoints, and those services deliver actual OTP SMS messages to the
target phone number. Use `--dry-run` to preview activity without sending. Only
use this against numbers you own or have permission to test.
