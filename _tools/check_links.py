#!/usr/bin/env python3
"""Check every ticket link and source URL in shows.json.

Prints one line per URL that did not answer with a normal page.
'BLOCKED' means the site refused an automatic check (403/429 or robots); open it with WebFetch
to confirm by hand. 'BROKEN' (404, 410, DNS failure) must be fixed or removed.
Exit code 1 if anything is BROKEN.
"""
import json, os, sys, urllib.request, urllib.error, socket

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(ROOT, "_tools", "shows.json"), encoding="utf-8"))
urls = {}
for s in d["shows"]:
    for label, u in s.get("links", []):
        urls.setdefault(u, []).append(f"{s['slug']} link '{label}'")
    for u in s.get("sources", []):
        urls.setdefault(u, []).append(f"{s['slug']} source")

broken = 0
for u, where in sorted(urls.items()):
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (link check)"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except (urllib.error.URLError, socket.timeout, ConnectionError) as e:
        code = f"ERR {getattr(e, 'reason', e)}"
    if code == 200:
        continue
    if code in (404, 410) or (isinstance(code, str) and "Name or service" in code):
        kind = "BROKEN"; broken += 1
    else:
        kind = "BLOCKED"
    print(f"{kind} {code} {u}  <- {', '.join(where)}")

print(f"Checked {len(urls)} URLs, {broken} broken.")
sys.exit(1 if broken else 0)
