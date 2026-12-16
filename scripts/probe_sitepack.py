#!/usr/bin/env python3
"""Live-probe every sitepack entry and classify the response.

Reads sitepack/default.json, POSTs the E.164 phone to each URL, and
classifies:
  REAL_JSON   -> JSON body containing the phone or a status/ok marker
  HTML_PAGE   -> text/html (landing page, false positive)
  REDIRECT    -> 3xx
  OTHER       -> anything else (403/404/405/binary/...)

Prints a table and writes the classification to /tmp/sitepack_probe.json.
"""
import json
import re
import sys
import urllib.request

PHONE = "+15551234567"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

PACK = sys.argv[1] if len(sys.argv) > 1 else "sitepack/default.json"
entries = json.load(open(PACK))

results = []
for e in entries:
    name = e.get("name", "?")
    url = e.get("url", "")
    method = e.get("method", "POST")
    headers = dict(e.get("headers", {}))
    headers.setdefault("User-Agent", UA)
    headers.setdefault("Content-Type", "application/json")

    # Body: use body_template if present, else a generic phone JSON.
    tpl = e.get("body_template")
    if tpl:
        body = json.dumps({k: str(v).replace("{{phone}}", PHONE.lstrip("+"))
                                 .replace("{{PHONE}}", PHONE) for k, v in tpl.items()})
    else:
        body = json.dumps({"phone": PHONE, "phone_number": PHONE})

    req = urllib.request.Request(url, data=body.encode(), headers=headers,
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            code = resp.status
            ctype = resp.headers.get("Content-Type", "")
            raw = resp.read(4096)
    except urllib.error.HTTPError as err:
        code = err.code
        ctype = err.headers.get("Content-Type", "") if err.headers else ""
        raw = err.read(512) if err.fp else b""
    except Exception as err:
        results.append((name, url, "ERR", repr(err)[:60]))
        continue

    text = raw.decode("utf-8", "replace")
    if "json" in ctype.lower() or text.lstrip().startswith(("{", "[")):
        if re.search(r"(status|code|success|ok|message)", text, re.I) or PHONE in text or "15551234567" in text:
            cls = "REAL_JSON"
        else:
            cls = "JSON_EMPTY"
    elif "html" in ctype.lower() or text.lstrip().startswith("<!"):
        cls = "HTML_PAGE"
    elif 300 <= code < 400:
        cls = "REDIRECT"
    else:
        cls = f"HTTP_{code}"

    results.append((name, url, cls, text[:80].replace("\n", " ")))

for name, url, cls, snippet in results:
    print(f"{cls:12s} {name:20s} {snippet}")

json.dump([{"name": n, "url": u, "class": c, "snippet": s}
           for n, u, c, s in results],
          open("/tmp/sitepack_probe.json", "w"), indent=1)
print(f"\n{len(results)} entries probed")
