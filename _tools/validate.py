#!/usr/bin/env python3
"""Check _tools/shows.json before building. Exits with code 1 and lists every problem."""
import json, os, re, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(ROOT, "_tools", "shows.json"), encoding="utf-8"))
errs = []
VENUE_KEYS = ["name", "ko", "addr", "addr_ko", "subway"]
SHOW_KEYS = ["slug", "who", "title", "type", "venue", "times", "lineup", "prices", "buy", "links", "sale", "tips", "sources", "checked"]
TYPES = {"Concert", "Year-end show", "Fan meeting", "Festival"}

for k, v in d["venues"].items():
    for f in VENUE_KEYS:
        if not v.get(f):
            errs.append(f"venue {k}: missing {f}")

seen = set()
for i, s in enumerate(d["shows"]):
    tag = s.get("slug", f"show #{i}")
    for f in SHOW_KEYS:
        if f not in s:
            errs.append(f"{tag}: missing {f}")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", s.get("slug", "")):
        errs.append(f"{tag}: slug must be lowercase letters, digits and hyphens")
    if s.get("slug") in seen:
        errs.append(f"{tag}: duplicate slug")
    seen.add(s.get("slug"))
    if s.get("type") not in TYPES:
        errs.append(f"{tag}: type must be one of {sorted(TYPES)}")
    if s.get("venue") not in d["venues"]:
        errs.append(f"{tag}: venue '{s.get('venue')}' is not in venues")
    times = s.get("times") or []
    if not times:
        errs.append(f"{tag}: times is empty")
    for t in times:
        try:
            datetime.date.fromisoformat(t[0])
        except Exception:
            errs.append(f"{tag}: bad date {t!r}")
        if t[1] and not re.fullmatch(r"\d{2}:\d{2}", t[1]):
            errs.append(f"{tag}: time must be HH:MM or empty, got {t[1]!r}")
    if [t[0] for t in times] != sorted(t[0] for t in times):
        errs.append(f"{tag}: times must be in date order")
    if not s.get("sources"):
        errs.append(f"{tag}: needs at least one source URL")
    for u in s.get("sources", []) + [l[1] for l in s.get("links", [])]:
        if not u.startswith("https://"):
            errs.append(f"{tag}: URL must start with https:// ({u})")
    for label, u in s.get("links", []):
        from urllib.parse import urlparse
        if urlparse(u).path.strip("/") in ("", "en", "English", "global/en"):
            errs.append(f"{tag}: link '{label}' goes to a site's home page. Link the show's own booking page")
    if s.get("alert"):
        try:
            datetime.datetime.fromisoformat(s["alert"]["until"])
        except Exception:
            errs.append(f"{tag}: alert.until must be like 2026-12-18T20:00:00+09:00")

if errs:
    print("Problems found:")
    print("\n".join(" - " + e for e in errs))
    sys.exit(1)
print(f"OK: {len(d['shows'])} shows, {len(d['venues'])} venues.")
