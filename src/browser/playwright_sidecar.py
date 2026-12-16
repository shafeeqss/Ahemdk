#!/usr/bin/env python3
"""Playwright sidecar harness (STEP-0 browser engine).

Owned by the C++ CLI: the CLI is the JSON-RPC driver over a Unix socket; the
harness is the browser engine. The CLI logs both directions to
logs/browser-rpc.log; the harness writes phase screenshots to
logs/flow/step0/. This file is copied into build/ by the CMake step so it is
on-disk at run time.

Protocol: newline-delimited JSON-RPC 2.0 over a Unix SOCK_STREAM socket.
Methods: launch, goto, click, fill, submit, confirm, screenshot, stop.
Each reply is a JSON-RPC result object plus, for screenshots, a "path" field.
"""
import json
import os
import socket
import sys
import time
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sys.stderr.write("playwright module missing\n")
    sys.exit(2)

CONFIG_PATH = "/tmp/otp-flooder/browser_config.json"
SOCKET_PATH = "/tmp/otp-flooder/sidecar.sock"

# Stealth JS patches (mirrors src/browser/stealth.cpp). Injected as init script
# so they exist before the site can read navigator.webdriver.
STEALTH_INIT_SCRIPT = """
() => {
  try {
    Object.defineProperty(navigator, 'webdriver', { get: () => false });
    Object.defineProperty(navigator, 'chrome', { get: () => ({ rj: 1 }) });
    Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4] });
    Object.defineProperty(navigator, 'headless', { get: () => false });
  } catch (e) { /* non-fatal */ }
}
"""


def read_config():
    cfg = {"user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
           "viewport": [1366, 768], "stealth": True}
    try:
        with open(CONFIG_PATH) as f:
            j = json.load(f)
        if "user_agent" in j: cfg["user_agent"] = j["user_agent"]
        if "viewport" in j: cfg["viewport"] = j["viewport"]
        if "stealth" in j: cfg["stealth"] = bool(j["stealth"])
    except FileNotFoundError:
        pass
    return cfg


def first_match(page, selectors):
    """Return the first selector that resolves to an element, or None."""
    for sel in selectors:
        try:
            loc = page.locator(sel)
            if loc.count() > 0:
                return sel
        except Exception:
            continue
    return None


def _click_once(page, spec):
    role = spec.get("role")
    name = spec.get("name")
    fallbacks = spec.get("fallbacks", [])
    if role and name:
        try:
            btn = page.get_by_role(role, name=name)
            if btn.count() > 0:
                btn.first.click()
                return f"role={role} name={name}"
        except Exception:
            pass
    for sel in fallbacks:
        try:
            loc = page.locator(sel)
            if loc.count() > 0:
                loc.first.click()
                return f"selector={sel}"
        except Exception:
            continue
    return None


def click_role_or_selector(page, spec, deadline_s=5.0):
    """Click by role+name, then by fallback selectors. Returns matched path.

    SPAs mount their signup/login buttons seconds after domcontentloaded, so a
    single-pass lookup misses them; poll until something matches or the deadline
    passes."""
    end = time.time() + deadline_s
    while True:
        matched = _click_once(page, spec)
        if matched or time.time() >= end:
            return matched
        time.sleep(0.3)


def _fill_once(page, spec):
    sel = spec.get("selector")
    val = spec.get("value")
    try:
        loc = page.locator(sel)
        if loc.count() > 0:
            loc.first.fill(val)
            return f"filled={sel}"
    except Exception:
        pass
    return None


def fill_field(page, spec, deadline_s=5.0):
    """Same retry rationale as click_role_or_selector: the field may mount
    later than domcontentloaded (modal after click, lazy-rendered form)."""
    end = time.time() + deadline_s
    while True:
        matched = _fill_once(page, spec)
        if matched or time.time() >= end:
            return matched
        time.sleep(0.3)


def confirm_text(page, spec):
    """Confirm success by regex on page text. Returns (ok, matched)."""
    regex = spec.get("regex")
    timeout_ms = spec.get("timeout_ms", 20000)
    deadline = time.time() + timeout_ms / 1000.0
    while time.time() < deadline:
        txt = page.inner_text("body") or ""
        import re
        if re.search(regex, txt, re.IGNORECASE):
            return True, txt[:200]
        time.sleep(0.4)
    return False, ""


def screenshot(page, path):
    d = Path(path)
    d.parent.mkdir(parents=True, exist_ok=True)
    # Playwright 1.65.2: Page.screenshot() is keyword-only (self, *, ...) and
    # timeout is in milliseconds. Pass path= keyword; timeout=15000 ms = 15 s.
    page.screenshot(path=str(path), full_page=True, timeout=15000)
    return str(path)


def parse_socket_arg(argv):
    """The CLI directs the socket path; default is a fixed local path."""
    path = SOCKET_PATH
    for i, a in enumerate(argv):
        if a == "--socket" and i + 1 < len(argv):
            path = argv[i + 1]
    return Path(path)


def run():
    socket_path = parse_socket_arg(sys.argv[1:])
    cfg = read_config()
    pw = sync_playwright().start()
    browser = pw.chromium.launch(
        headless=not cfg["stealth"],
        args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
    )
    context = browser.new_context(
        user_agent=cfg["user_agent"],
        viewport={"width": cfg["viewport"][0], "height": cfg["viewport"][1]},
        locale="en-US",
    )
    if cfg["stealth"]:
        context.add_init_script(STEALTH_INIT_SCRIPT)
    page = context.new_page()

    # Wait until the browser is actually ready before accepting RPCs.
    # Chromium can take 10-30s to fully initialize after launch().
    ready = False
    for _ in range(120):  # up to 60 seconds
        try:
            page.evaluate("1 + 1")
            ready = True
            break
        except Exception:
            time.sleep(0.5)
    if not ready:
        sys.stderr.write("harness: browser not ready after 60s\n")
        pw.stop()
        sys.exit(1)

    # Unix socket server: one client (the CLI). The CLI picks the path.
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(str(socket_path))
    srv.listen(1)

    def reply(fd, obj):
        data = (json.dumps(obj) + "\n").encode()
        try:
            fd.sendall(data)
        except Exception:
            pass

    def handle(req, srv_fd):
        m = req.get("method")
        p = req.get("params", {})
        sys.stderr.write(f"harness: handling method={m}\n")
        try:
            if m == "launch":
                return {"status": "ok"}
            elif m == "goto":
                page.goto(p["url"], wait_until="domcontentloaded", timeout=20000)
                # SPAs render their UI seconds after the DOM is ready; let them
                # settle so the caller's click/fill land on a live page.
                try:
                    page.wait_for_load_state("networkidle", timeout=6000)
                except Exception:
                    pass
                time.sleep(1.0)
                return {"status": "ok", "url": p["url"]}
            elif m == "click":
                matched = click_role_or_selector(page, p)
                return {"status": "ok", "matched": matched}
            elif m == "fill":
                matched = fill_field(page, p)
                return {"status": "ok", "matched": matched}
            elif m == "submit":
                matched = click_role_or_selector(page, p)
                return {"status": "ok", "matched": matched}
            elif m == "confirm":
                ok, txt = confirm_text(page, p)
                return {"status": "ok", "confirmed": ok, "text": txt}
            elif m == "screenshot":
                path = screenshot(page, p["path"])
                sys.stderr.write(f"harness: screenshot saved to {path}\n")
                return {"status": "ok", "path": path}
            elif m == "stop":
                reply(srv_fd, {"status": "ok", "stopped": True})
                browser.close()
                srv.close()          # close listener so accept() stops refusing
                return {"status": "ok"}
            else:
                return {"status": "ok", "unknown_method": m}
        except Exception as e:
            sys.stderr.write(f"handle error: {e}\n")
            return {"status": "error", "detail": repr(e)}

    # Accept each CLI connection, service its single request, reply, then read
    # for the next line (EOF) and break. The CLI (rpc_send) opens a fresh
    # connection per request, so each connection carries exactly one request
    # line. Breaking after the first line (instead of draining buffered bytes)
    # avoids the symmetric recv/EOF deadlock that left replies stranded.
    running = True
    while running:
        fd = None
        try:
            fd, _ = srv.accept()
            buf = b""
            while True:
                chunk = fd.recv(65536)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if not line.strip():
                        continue
                    try:
                        req = json.loads(line)
                    except json.JSONDecodeError:
                        reply(fd, {"status": "ok", "parsed": False})
                        continue
                    rep = handle(req, fd)
                    reply(fd, rep)
                    # If stop was handled, srv is closed; break inner loop
                    if not running:
                        break
                if not running:
                    break
        except OSError:
            break
        finally:
            if fd is not None:
                try:
                    fd.close()
                except Exception:
                    pass
    srv.close()
    pw.stop()


if __name__ == "__main__":
    run()
