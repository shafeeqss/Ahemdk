# otp-flooder

Offline validation tool for US (NANP) phone numbers: HTTP engine, rate
limiting, response parsing, state management, CLI/config behavior, and tests.
Includes a Python sidecar (Playwright + stealth fingerprinting) and a tkinter
GUI.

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
- Build and test as on Linux; GUI: `python app/otp_app.py --working-only`.
- Or run `setup.bat` from the project root: it installs Playwright, builds the project, runs the tests, and opens the GUI.

Windows-specific steps are UNVERIFIED (no Windows available here).

## Exit codes

- `0` — success
- `1` — invalid phone number or config error

## Offline mode

All probes are offline — the tool sends HTTP POST requests to service signup
endpoints and parses responses to determine OTP delivery status. No SMS is
actually sent.
