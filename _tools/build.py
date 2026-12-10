#!/usr/bin/env python3
"""KShowGo site builder (multi-language).

How to update the site:
  1. Edit _tools/shows.json (add, remove or change shows, with translations in "tr").
  2. Run:  python3 _tools/validate.py && python3 _tools/build.py
  3. Push. All pages in every language, the sitemap and robots.txt are rebuilt.
Fixed interface text lives in _tools/i18n.json. The booking guide is _tools/guide_body.html (English)
and _tools/guide_body.<lang>.html for other languages.
Only the Python standard library is used.
"""
import json, os, re, html, datetime, shutil
from urllib.parse import quote, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = json.load(open(os.path.join(ROOT, "_tools", "shows.json"), encoding="utf-8"))
I18N = json.load(open(os.path.join(ROOT, "_tools", "i18n.json"), encoding="utf-8"))
LANGS = list(I18N)  # first one ("en") lives at the site root, others under /<lang>/
SITE, VENUES, ALL_SHOWS, ARTISTS = DATA["site"], DATA["venues"], DATA["shows"], DATA["artists"]
ART_SLUG = {name: slug for slug, name in ARTISTS.items()}
SPOTS = DATA["spots"]
KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
TODAY = NOW.date()
SITE["updated"] = TODAY.isoformat()
# Shows whose last date is before today (KST) are left out of the list and the sitemap.
SHOWS = sorted([s for s in ALL_SHOWS if datetime.date.fromisoformat(s["times"][-1][0]) >= TODAY], key=lambda s: s["times"][0][0])
# Pop-ups that have closed (KST) are left out, like ended shows.
POPUPS = sorted([x for x in SPOTS["popups"] if datetime.date.fromisoformat(x["end"]) >= TODAY], key=lambda x: x["end"])
BASE = SITE["url"].rstrip("/")
E = lambda s: html.escape(str(s), quote=True)


def d(s):
    return datetime.date.fromisoformat(s)


def host(u):
    return urlparse(u).netloc.removeprefix("www.")


def pre(lang):
    """URL prefix for a language: '/' for English, '/vi/' etc. for others."""
    return "/" if lang == LANGS[0] else f"/{lang}/"


# Travelpayouts site script (ownership check + Drive). Official loader from the Travelpayouts dashboard.
TP_SCRIPT = ""
if SITE.get("travelpayouts_id"):
    _tp = E(SITE["travelpayouts_id"])
    TP_SCRIPT = ('<script nowprocket data-noptimize="1" data-cfasync="false" data-wpfc-render="false" seraph-accel-crit="1" data-no-defer="1" data-cmp-ab="2">\n'
                 '  (function () {\n      var script = document.createElement("script");\n      script.async = 1;\n      script.setAttribute("data-cmp-ab","2");\n'
                 f'      script.src = \'https://emrldtp.cc/NjEyMDU1.js?t={_tp}\';\n      document.head.appendChild(script);\n  }})();\n</script>')


# GoatCounter visitor stats (no cookies). Dashboard: https://<code>.goatcounter.com
GC_SCRIPT = ""
if SITE.get("goatcounter"):
    GC_SCRIPT = f'<script data-goatcounter="https://{E(SITE["goatcounter"])}.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>'


# ---------- text helpers ----------

def tx(s, lang, field):
    """Show field in a language, falling back to English."""
    if lang != LANGS[0]:
        v = s.get("tr", {}).get(lang, {}).get(field)
        if v:
            return v
    return s[field]


def link_labels(s, lang):
    labels = s.get("tr", {}).get(lang, {}).get("links") if lang != LANGS[0] else None
    return [(labels[i] if labels and i < len(labels) else t, u) for i, (t, u) in enumerate(s["links"])]


def alert_text(s, lang):
    if lang != LANGS[0]:
        v = s.get("tr", {}).get(lang, {}).get("alert")
        if v:
            return v
    return s["alert"]["text"]


def subway(v, lang):
    return v.get("tr", {}).get(lang, {}).get("subway") or v["subway"]


def nice(s, lang):
    L, x = I18N[lang], d(s)
    dow = L["dow"][x.weekday()]
    if lang == "en":
        return f"{dow}, {L['mon'][x.month-1]} {x.day}, {x.year}"
    if lang == "vi":
        return f"{dow}, {x.day}/{x.month}/{x.year}"
    return f"{dow}, {x.day} {L['mon'][x.month-1]} {x.year}"


def span(show, lang):
    L = I18N[lang]
    a, b = d(show["times"][0][0]), d(show["times"][-1][0])
    M = L["mon"]
    if lang == "en":
        if a == b: return f"{M[a.month-1]} {a.day}, {a.year}"
        if a.month == b.month: return f"{M[a.month-1]} {a.day}–{b.day}, {a.year}"
        if a.year == b.year: return f"{M[a.month-1]} {a.day} – {M[b.month-1]} {b.day}, {b.year}"
        return f"{M[a.month-1]} {a.day}, {a.year} – {M[b.month-1]} {b.day}, {b.year}"
    if lang == "vi":
        if a == b: return f"{a.day}/{a.month}/{a.year}"
        if a.month == b.month: return f"{a.day}–{b.day}/{a.month}/{a.year}"
        if a.year == b.year: return f"{a.day}/{a.month} – {b.day}/{b.month}/{b.year}"
        return f"{a.day}/{a.month}/{a.year} – {b.day}/{b.month}/{b.year}"
    if a == b: return f"{a.day} {M[a.month-1]} {a.year}"
    if a.month == b.month: return f"{a.day}–{b.day} {M[a.month-1]} {a.year}"
    if a.year == b.year: return f"{a.day} {M[a.month-1]} – {b.day} {M[b.month-1]} {b.year}"
    return f"{a.day} {M[a.month-1]} {a.year} – {b.day} {M[b.month-1]} {b.year}"


def tag(s, lang):
    return I18N[lang].get("type_" + s["type"], s["type"])


def alert_live(s):
    return s.get("alert") and datetime.datetime.fromisoformat(s["alert"]["until"]) > NOW


# ---------- calendar ----------

def utc_stamp(dt):
    return dt.astimezone(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def cal_events(s):
    """(key, title, start, end, details) for the ticket sale alert and each show date."""
    v = VENUES[s["venue"]]
    out = []
    if alert_live(s):
        st = datetime.datetime.fromisoformat(s["alert"]["until"])
        out.append(("sale", f"Tickets open: {s['who']}", st, st + datetime.timedelta(minutes=30), s["alert"]["text"] + " " + (s["links"][0][1] if s["links"] else "")))
    for day, t in s["times"]:
        hh, mm = (int(x) for x in t.split(":")) if t else (19, 0)
        st = datetime.datetime.combine(d(day), datetime.time(hh, mm), KST)
        out.append((day, f"{s['who']} concert in {v.get('city', 'Seoul')}" if s["type"] == "Concert" else s["title"], st, st + datetime.timedelta(hours=3),
                    f"{s['title']} at {v['name']} ({v['addr_ko']})" + ("" if t else ". Start time not announced yet.")))
    return out


def gcal(ev, s, lang):
    _, title, st, en, details = ev
    v = VENUES[s["venue"]]
    q = {"action": "TEMPLATE", "text": title, "dates": f"{utc_stamp(st)}/{utc_stamp(en)}",
         "details": details + f"\n{BASE}{pre(lang)}shows/{s['slug']}.html", "location": f"{v['name']}, {v['addr']}"}
    return "https://calendar.google.com/calendar/render?" + "&".join(f"{k}={quote(str(x), safe='')}" for k, x in q.items())


def ics(shows, head=()):
    """One show's .ics, or the subscribable calendar.ics with every show (head adds calendar name lines)."""
    esc = lambda t: str(t).replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//KShowGo//EN", "CALSCALE:GREGORIAN", *head]
    for s, (key, title, st, en, details) in ((s, ev) for s in shows for ev in cal_events(s)):
        v = VENUES[s["venue"]]
        lines += ["BEGIN:VEVENT", f"UID:{s['slug']}-{key}@kshowgo.github.io", f"DTSTAMP:{utc_stamp(NOW)}",
                  f"DTSTART:{utc_stamp(st)}", f"DTEND:{utc_stamp(en)}", f"SUMMARY:{esc(title)}",
                  f"DESCRIPTION:{esc(details + ' ' + BASE + '/shows/' + s['slug'] + '.html')}", f"LOCATION:{esc(v['name'] + ', ' + v['addr'])}"]
        if key == "sale":
            lines += ["BEGIN:VALARM", "TRIGGER:-PT30M", "ACTION:DISPLAY", f"DESCRIPTION:{esc(title)}", "END:VALARM"]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


# ---------- page shell ----------

OG_IMAGE = SITE["url"].rstrip("/") + "/og.png"  # 1200x630 share image, also used as the Event image


def ld_tag(data):
    """JSON-LD <script> block (structured data that Google and AI search read)."""
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"


def page(lang, title, desc, path, body, extra_head="", noindex=False):
    """path is relative to the language root, e.g. '' or 'shows/x.html'."""
    L = I18N[lang]
    p = pre(lang)
    canon = BASE + p + path
    alts = "".join(f'<link rel="alternate" hreflang="{E(I18N[l]["html_lang"])}" href="{E(BASE + pre(l) + path)}">\n' for l in LANGS)
    alts += f'<link rel="alternate" hreflang="x-default" href="{E(BASE + "/" + path)}">\n'
    switch = "".join(
        f'<a href="{E(pre(l) + path)}" hreflang="{E(I18N[l]["html_lang"])}" lang="{E(I18N[l]["html_lang"])}"{" aria-current=\"true\"" if l == lang else ""}>{E(I18N[l]["lang_name"])}</a>'
        for l in LANGS)
    js = json.dumps({"ended": L["ended"], "your_time": L["your_time"], "fb_from": L["fb_from"]}, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="{E(L['html_lang'])}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
{'<meta name="robots" content="noindex">' + chr(10) if noindex else ''}<link rel="canonical" href="{E(canon)}">
{alts}<meta name="google-site-verification" content="{E(SITE.get('google_verification', ''))}">
{TP_SCRIPT}
{GC_SCRIPT}
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:type" content="website">
<meta property="og:locale" content="{E(L['og_locale'])}">
<meta property="og:url" content="{E(canon)}">
<meta property="og:site_name" content="KShowGo">
<meta property="og:image" content="{E(OG_IMAGE)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=Archivo:wght@400;600;700&display=swap">
<link rel="stylesheet" href="/style.css">
{extra_head}</head>
<body>
<nav aria-label="Main">
  <a class="logo" href="{p}">KShowGo</a>
  <a href="{p}#concerts">{E(L['nav_concerts'])}</a>
  <a href="{p}artists/">{E(L['nav_artists'])}</a>
  <a href="{p}seoul.html">{E(L['nav_seoul'])}</a>
  <a href="{p}how-to-book.html">{E(L['nav_book'])}</a>
  <a href="{p}how-to-book.html#faq">{E(L['nav_faq'])}</a>
</nav>
<div class="langbar" role="navigation" aria-label="{E(L['lang_label'])}"><span>{E(L['lang_label'])}:</span>{switch}</div>
{body}
<footer class="band">
  <div class="wrap">
    <p>{E(L['footer_about'])}</p>
    <p>{E(L['last_checked'])}: {E(nice(SITE['updated'], lang))} · <a href="{p}feedback.html">{E(L['feedback_link'])}</a></p>
  </div>
</footer>
<script>
{{
  const L = {js};
  const now = new Date();
  for (const el of document.querySelectorAll("[data-end]")) {{
    const end = new Date(el.dataset.end + "T23:59:59+09:00");
    if (end < now) {{ el.classList.add("past"); const t = el.querySelector(".tag"); if (t) t.textContent = L.ended; }}
  }}
  for (const el of document.querySelectorAll("[data-until]")) {{
    if (new Date(el.dataset.until) < now) el.remove();
  }}
  for (const el of document.querySelectorAll(".lt[data-at]")) {{
    try {{
      const f = new Date(el.dataset.at).toLocaleString(document.documentElement.lang, {{weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short"}});
      el.textContent = L.your_time.replace("{{t}}", f);
    }} catch (e) {{}}
  }}
  const fb = document.getElementById("about"), h = decodeURIComponent(location.hash.slice(1));
  if (fb && h) {{ fb.textContent = L.fb_from.replace("{{p}}", h.replace(/-/g, " ")); fb.hidden = false; }}
  const tabs = document.getElementById("tabs"), q = document.getElementById("q"), none = document.getElementById("none");
  let k = "all";
  const filter = () => {{
    const words = (q ? q.value : "").toLowerCase().trim().split(/\\s+/).filter(Boolean);
    let shown = 0;
    for (const t of document.querySelectorAll(".list:not(.mini) .ticket")) {{
      const ok = (k === "all" || t.dataset.m === k || t.dataset.t === k) && words.every(w => t.dataset.q.includes(w));
      t.hidden = !ok; if (ok) shown++;
    }}
    if (none) none.hidden = shown > 0;
  }};
  if (tabs) tabs.addEventListener("click", e => {{
    const b = e.target.closest("button"); if (!b) return;
    for (const x of tabs.querySelectorAll("button")) x.setAttribute("aria-pressed", x === b);
    k = b.dataset.k; filter();
  }});
  if (q) q.addEventListener("input", filter);
}}
</script>
</body>
</html>
"""


# ---------- pieces ----------

def alert_html(s, lang, el="p"):
    if not alert_live(s):
        return ""
    u = E(s["alert"]["until"])
    return f'<{el} class="alert" data-until="{u}">{E(I18N[lang]["tickets"])}: {E(alert_text(s, lang))} <span class="lt" data-at="{u}"></span></{el}>'


def ticket(s, lang):
    L, v = I18N[lang], VENUES[s["venue"]]
    a = d(s["times"][0][0])
    q = (s["who"] + " " + s["title"] + " " + v["name"] + " " + v["ko"]).lower()
    return f"""<a class="ticket" href="{pre(lang)}shows/{E(s['slug'])}.html" data-end="{E(s['times'][-1][0])}" data-m="{a.year}-{a.month}" data-t="{E(s['type'])}" data-q="{E(q)}">
  <div class="main">
    <span class="tag">{E(tag(s, lang))}</span> <span class="acc acc-{E(s['access'])}">{E(acc(s, lang)[0])}</span>
    <h3 class="who">{E(s['who'])}</h3>
    <p class="what">{E(s['title'])}</p>
    <div class="meta"><span>{E(v['name'])} <span class="ko">{E(v['ko'])}</span></span><span>{E(span(s, lang))}</span></div>
    {alert_html(s, lang)}
  </div>
  <div class="stub"><span class="mon">{E(L['mon'][a.month-1])}</span><span class="day">{a.day}</span><span class="go">{E(L['details'])}</span></div>
</a>"""


def trip_box(s, lang):
    """Affiliate 'plan your trip' links. Only links that are filled in site.affiliates are shown."""
    L, A, v = I18N[lang], SITE.get("affiliates", {}), VENUES[s["venue"]]
    items = [("airport_taxi", "trip_airport_taxi"), ("arex", "trip_arex"), ("esim", "trip_esim"),
             (v.get("hotel", ""), "trip_hotel"), ("seoul_tours", "trip_seoul_tours")]
    rows = ""
    for k, key in items:
        if k and A.get(k):
            t, dsc = L[key]
            rows += f'<a class="trip" href="{E(A[k])}" rel="sponsored noopener" data-goatcounter-click="aff-{E(k)}" data-goatcounter-title="{E(k)} ({lang}) {E(s['slug'])}"><b>{E(t.replace("{venue}", v["name"]))}</b><span>{E(dsc)}</span></a>'
    if not rows:
        return ""
    return f'<section class="tripbox"><h2>{E(L["trip_h"])}</h2><div class="trips">{rows}</div>\n    <p class="note">{E(L["trip_note"])}</p></section>'


# ---------- pages ----------

def sub_btns(feed):
    """Google + Apple/Outlook buttons that subscribe to a calendar feed path like /calendar.ics."""
    url = "webcal://" + host(BASE) + feed
    return (f'<p><a class="btn" href="https://calendar.google.com/calendar/render?cid={quote(url, safe="")}" rel="noopener">Google Calendar</a> '
            f'<a class="btn" href="{url}">Apple / Outlook</a></p>')


def acc(s, lang):
    return I18N[lang]["acc_" + s["access"]]


def build_index(lang):
    L, p = I18N[lang], pre(lang)
    months = []
    for s in SHOWS:
        a = d(s["times"][0][0]); k = f"{a.year}-{a.month}"
        if k not in [m[0] for m in months]:
            months.append((k, f"{L['fullmon'][a.month-1]} {a.year}"))
    tabs = f'<button type="button" data-k="all" aria-pressed="true">{E(L["all_shows"])}</button>' + "".join(
        f'<button type="button" data-k="{E(k)}" aria-pressed="false">{E(l)}</button>' for k, l in months
    ) + f'<button type="button" data-k="Year-end show" aria-pressed="false">{E(L["year_end_tab"])}</button>'
    alerts = [s for s in SHOWS if alert_live(s)]
    soon = ""
    if alerts:
        items = "".join(
            f'<li data-until="{E(s["alert"]["until"])}"><a href="{p}shows/{E(s["slug"])}.html"><b>{E(s["who"])}</b></a>: {E(alert_text(s, lang))} <span class="lt" data-at="{E(s["alert"]["until"])}"></span></li>'
            for s in alerts)
        soon = f'<section class="band wrap soon"><h2>{E(L["soon_h"])}</h2><ul>{items}</ul><p class="note">{E(L["kst_note"])}</p></section>'
    body = f"""<header class="hero band" id="concerts">
  <div class="wrap">
    <h1>{E(L['home_h1'])}</h1>
    <p class="lead">{E(L['home_lead'])}</p>
    <label class="search"><span>{E(L['search_label'])}</span><input type="search" id="q" placeholder="{E(L['search_ph'])}" autocomplete="off"></label>
    <div class="tabs" role="group" aria-label="{E(L['filter_label'])}" id="tabs">{tabs}</div>
  </div>
  <div class="spacer"></div>
</header>
<main>
  <section class="wrap" aria-label="{E(L['nav_concerts'])}">
    <div class="list">{''.join(ticket(s, lang) for s in SHOWS)}<div class="empty" id="none" hidden>{L['no_match'].replace('{fb}', p + 'feedback.html')}</div></div>
    <p class="note">{E(L['tap_note'])}</p>
  </section>
  {soon}
  <section class="band wrap sub">
    <h2>{E(L['sub_h'])}</h2>
    <p>{E(L['sub_p'])}</p>
    {sub_btns("/calendar.ics")}
  </section>
  <section class="band wrap cta">
    <h2>{E(L['cta_h'])}</h2>
    <p class="lead">{E(L['cta_p'])}</p>
    <a class="btn" href="{p}how-to-book.html">{E(L['cta_btn'])}</a>
  </section>
</main>"""
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": BASE + "/#website", "name": "KShowGo", "url": BASE + p, "inLanguage": L["html_lang"],
         "description": L["home_desc"]},
        {"@type": "ItemList", "name": L["home_h1"], "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "url": BASE + p + f"shows/{s['slug']}.html", "name": s["title"]}
            for i, s in enumerate(SHOWS)]}]}
    return page(lang, L["home_title"], L["home_desc"], "", body, extra_head=ld_tag(ld))


def won(v):
    """'₩143,000' -> 143000, or None when the value is not a plain won price."""
    m = re.fullmatch(r"₩\s*([\d,]+)", v.strip())
    return int(m.group(1).replace(",", "")) if m else None


def event_ld(s, lang):
    """One schema.org Event per show date, as Google asks for multi-day runs."""
    L, v = I18N[lang], VENUES[s["venue"]]
    url = BASE + pre(lang) + f"shows/{s['slug']}.html"
    place = {"@type": "Place", "name": v["name"],
             "address": {"@type": "PostalAddress", "streetAddress": re.sub(r"\s*\(.*?\)", "", v["addr"]), "addressCountry": "KR"}}
    offer = None
    nums = [n for n in (won(b) for _, b in s["prices"]) if n is not None]
    if nums:
        offer = {"@type": "AggregateOffer" if len(set(nums)) > 1 else "Offer", "priceCurrency": "KRW",
                 "url": s["links"][0][1] if s["links"] else url}
        if len(set(nums)) > 1:
            offer.update(lowPrice=min(nums), highPrice=max(nums), offerCount=len(nums))
        else:
            offer["price"] = nums[0]
    events = []
    for i, (day, t) in enumerate(s["times"]):
        ev = {"@type": "Event", "name": s["title"], "url": url, "image": [OG_IMAGE], "inLanguage": L["html_lang"],
              "startDate": day + (f"T{t}:00+09:00" if t else ""),
              "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
              "eventStatus": "https://schema.org/EventScheduled",
              "location": place, "description": tx(s, lang, "lineup")}
        if s["type"] in ("Concert", "Fan meeting"):
            ev["performer"] = {"@type": "PerformingGroup", "name": s["who"]}
        if offer:
            ev["offers"] = offer
        events.append(ev)
    return {"@context": "https://schema.org", "@graph": events}


def build_show(s, lang):
    L, p, v = I18N[lang], pre(lang), VENUES[s["venue"]]
    times = "".join(f"<tr><td>{E(nice(day, lang))}</td><td class='num'>{E(t + ' KST') if t else E(L['time_tba'])}</td></tr>" for day, t in s["times"])
    prices = "".join(f"<tr><td>{E(a)}</td><td class='num'>{E(b)}</td></tr>" for a, b in tx(s, lang, "prices"))
    sale = "".join(f"<tr><td>{E(a)}</td><td class='num'>{E(b)}</td></tr>" for a, b in tx(s, lang, "sale"))
    links = "".join(f'<a class="btn{" ghost" if i else ""}" href="{E(u)}" rel="noopener" data-goatcounter-click="ticket-{E(s["slug"])}">{E(t)}</a>' for i, (t, u) in enumerate(link_labels(s, lang)))
    tips = "".join(f"<li>{E(t)}</li>" for t in tx(s, lang, "tips"))
    cal = "".join(f'<a class="btn ghost" href="{E(gcal(ev, s, lang))}" rel="noopener">{E(L["cal_sale"] if ev[0] == "sale" else nice(ev[0], lang))} · Google Calendar</a>' for ev in cal_events(s))
    others = [o for o in SHOWS if o["slug"] != s["slug"]][:3]
    fb = f"{p}feedback.html#{E(s['slug'])}"
    head = ld_tag(event_ld(s, lang))
    body = f"""<header class="hero band small">
  <div class="wrap">
    <p class="crumb"><a href="{p}">{E(L['all_concerts'])}</a></p>
    <h1>{E(s['title'])}</h1>
    <p class="lead">{E(span(s, lang))} · {E(v['name'])}, {E(v['addr'])}</p>
  </div>
</header>
<main class="band wrap detail" data-end="{E(s['times'][-1][0])}">
  <span class="tag">{E(tag(s, lang))}</span>
  <p class="accbox acc-{E(s['access'])}"><span>{E(L['acc_h'])}</span> <b>{E(acc(s, lang)[0])}</b> {E(acc(s, lang)[1])}</p>
  {alert_html(s, lang)}
  <p class="lead">{E(tx(s, lang, 'lineup'))}</p>
  {f'<p><a href="{p}artists/{ART_SLUG[s["who"]]}.html">{E(L["art_link"].format(a=s["who"]))}</a></p>' if s["who"] in ART_SLUG else ''}
  <div class="grid">
    <section><h2>{E(L['show_times'])}</h2><table><tbody>{times}</tbody></table></section>
    <section><h2>{E(L['prices_h'])}</h2><table><tbody>{prices}</tbody></table><p class="note">{E(L['fees_note'])}</p></section>
  </div>
  <section><h2>{E(L['where_buy'])}</h2><p>{E(tx(s, lang, 'buy'))}</p><div class="btns">{links}</div></section>
  <section class="cal"><h2>{E(L['cal_h'])}</h2>
    <p>{E(L['cal_p'])}</p>
    <div class="btns">{cal}
    <a class="btn ghost" href="/shows/{E(s['slug'])}.ics">{E(L['cal_ics'])}</a></div>
  </section>
  <section><h2>{E(L['sale_h'])}</h2><table><tbody>{sale}</tbody></table></section>
  {trip_box(s, lang)}
  <section><h2>{E(L['tips_h'])}</h2><ul class="tips">{tips}</ul><p><a href="{p}how-to-book.html">{E(L['guide_link'])}</a></p></section>
  <section class="venue"><h2>{E(L['getting_h'])}</h2>
    <p><b>{E(v['name'])}</b></p>
    <p>{E(L['taxi'])} <span class="big-ko">{E(v['addr_ko'])}</span></p>
    <p>{E(subway(v, lang))}</p>
  </section>
  <section class="check"><h2>{E(L['check_h'])}</h2>
    <p>{E(L['checked_on'].replace('{d}', nice(s['checked'], lang)))} {E(L['sources'])} {' · '.join(f'<a href="{E(u)}" rel="noopener nofollow">{E(host(u))}</a>' for u in s['sources'])}</p>
    <p>{L['report'].replace('{fb}', fb)}</p>
  </section>
  <section><h2>{E(L['more_h'])}</h2><div class="list mini">{''.join(ticket(o, lang) for o in others)}</div></section>
</main>"""
    fmt = {"who": s["who"], "title": s["title"], "span": span(s, lang), "venue": v["name"], "city": v.get("city", "Seoul")}
    return page(lang, L["show_title"].format(**fmt), L["show_desc"].format(**fmt), f"shows/{s['slug']}.html", body, extra_head=head)


def art_shows(name):
    return [s for s in SHOWS if s["who"] == name]


def build_artist(slug, lang):
    L, p, name = I18N[lang], pre(lang), ARTISTS[slug]
    shows = art_shows(name)
    lst = "".join(ticket(s, lang) for s in shows) or f'<p class="lead">{E(L["art_none"])}</p>'
    body = f"""<header class="hero band small"><div class="wrap">
    <p class="crumb"><a href="{p}artists/">{E(L['nav_artists'])}</a></p>
    <h1>{E(L['art_h1'].format(a=name))}</h1>
    <p class="lead">{E(L['art_lead'])}</p>
  </div></header>
<main class="band wrap">
  <div class="list mini">{lst}</div>
  <section class="sub"><h2>{E(L['art_sub_h'].format(a=name))}</h2><p>{E(L['art_sub_p'].format(a=name))}</p>{sub_btns(f"/artists/{slug}.ics")}</section>
</main>"""
    return page(lang, L["art_title"].format(a=name), L["art_desc"].format(a=name), f"artists/{slug}.html", body)


def build_artists(lang):
    L, p = I18N[lang], pre(lang)
    items = ""
    for slug, name in sorted(ARTISTS.items(), key=lambda x: x[1].lower()):
        n = len(art_shows(name))
        items += f'<li><a href="{p}artists/{slug}.html"><b>{E(name)}</b></a> <span class="ko">{E(L["arts_n"].format(n=n) if n else L["arts_zero"])}</span></li>'
    body = f"""<header class="hero band small"><div class="wrap">
    <h1>{E(L['arts_h1'])}</h1>
    <p class="lead">{E(L['arts_lead'])}</p>
  </div></header>
<main class="band wrap"><ul class="artists">{items}</ul></main>"""
    return page(lang, L["arts_title"], L["arts_desc"], "artists/", body)


def spot(x, lang, popup):
    L = I18N[lang]
    t = x["tr"].get(lang, {}) if lang != LANGS[0] else x
    when = f'<span class="tag">{E(span({"times": [[x["start"]], [x["end"]]]}, lang))}</span>' if popup else ""
    rows = f'<p><b>{E(L["hours_l"])}:</b> {E(t["hours"] or L["hours_tba"])}</p>'
    if t["getting"]:
        rows += f'<p><b>{E(L["getting_l"])}:</b> {E(t["getting"])}</p>'
    src = " · ".join(f'<a href="{E(u)}" rel="noopener nofollow">{E(host(u))}</a>' for u in x["sources"])
    return f"""<article class="spot">
  {when}<h3>{E(x['name'])}</h3>
  <p class="what">{E(x['who'])} · {E(x['place'])}</p>
  <p>{E(t['note'])}</p>{rows}
  <p>{E(L['taxi'])} <span class="big-ko">{E(x['addr_ko'])}</span></p>
  <p class="note">{E(L['checked_on'].replace('{d}', nice(x['checked'], lang)))} {E(L['sources'])} {src}</p>
</article>"""


def build_seoul(lang):
    L, p = I18N[lang], pre(lang)
    pops = "".join(spot(x, lang, True) for x in POPUPS) or f'<p>{E(L["pop_none"])}</p>'
    places = "".join(spot(x, lang, False) for x in SPOTS["places"])
    terms = "".join(f'<li><b lang="ko">{E(k)}</b> ({E(m)})</li>' for k, m in L["bday_terms"])
    body = f"""<header class="hero band small"><div class="wrap">
    <h1>{E(L['seoul_h1'])}</h1>
    <p class="lead">{E(L['seoul_lead'])}</p>
    <p class="jump" aria-label="{E(L['jump'])}"><a href="#popups">{E(L['pop_h'])}</a> <a href="#stores">{E(L['place_h'])}</a> <a href="#birthday">{E(L['bday_h'])}</a></p>
  </div></header>
<main class="band wrap">
  <section id="popups"><h2>{E(L['pop_h'])}</h2><p class="note">{E(L['pop_p'])}</p><div class="spots">{pops}</div></section>
  <section id="stores"><h2>{E(L['place_h'])}</h2><p class="note">{E(L['place_p'])}</p><div class="spots">{places}</div></section>
  <section id="birthday"><h2>{E(L['bday_h'])}</h2>
    <p>{E(L['bday_p'])}</p><p>{E(L['bday_how'])}</p><ul class="tips">{terms}</ul>
    <p>{E(L['bday_tip'])}</p><p class="note">{E(L['bday_why'])}</p>
    <p>{L['report'].replace('{fb}', p + 'feedback.html#seoul')}</p></section>
</main>"""
    return page(lang, L["seoul_title"], L["seoul_desc"], "seoul.html", body)


def build_guide(lang):
    L = I18N[lang]
    name = "guide_body.html" if lang == LANGS[0] else f"guide_body.{lang}.html"
    body = open(os.path.join(ROOT, "_tools", name), encoding="utf-8").read()
    faq = re.findall(r"<details><summary>(.*?)</summary><p>(.*?)</p></details>", body, re.S)
    strip = lambda h: html.unescape(re.sub(r"<[^>]+>", "", h)).strip()
    head = ld_tag({"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": L["html_lang"], "mainEntity": [
        {"@type": "Question", "name": strip(q), "acceptedAnswer": {"@type": "Answer", "text": strip(a)}} for q, a in faq]}) if faq else ""
    return page(lang, L["guide_title"], L["guide_desc"], "how-to-book.html", body, extra_head=head)


def build_feedback(lang):
    L = I18N[lang]
    form = SITE.get("feedback_form", "")
    if form:
        embed = form + ("&" if "?" in form else "?") + "embedded=true"
        box = f'<iframe class="form" src="{E(embed)}" title="{E(L["fb_h1"])}" loading="lazy">…</iframe>\n  <p class="note">{L["fb_open"].replace("{u}", E(form))}</p>'
    else:
        box = '<p><a class="btn" href="https://github.com/kshowgo/kshowgo.github.io/issues/new?title=Feedback" rel="noopener">Send feedback</a></p>'
    body = f'''<header class="hero band small"><div class="wrap">
    <h1>{E(L["fb_h1"])}</h1>
    <p class="lead">{E(L["fb_lead"])}</p>
  </div></header>
<main class="band wrap">
  <p id="about" class="alert" hidden></p>
  {box}
</main>'''
    return page(lang, L["fb_title"], L["fb_desc"], "feedback.html", body, noindex=True)


def build_404(lang):
    L = I18N[lang]
    body = f'<main class="band wrap"><h1>{E(L["nf_h1"])}</h1><p class="lead">{E(L["nf_p"])}</p><a class="btn" href="{pre(lang)}">{E(L["nf_btn"])}</a></main>'
    return page(lang, L["nf_title"], L["nf_title"], "404.html", body, noindex=True)


def llms_txt():
    """Plain-text summary for AI assistants (llmstxt.org). English, rebuilt with every build."""
    out = [f"# KShowGo", "",
           "> Independent English guide for foreign fans to K-pop concerts, fan meetings and year-end shows in Korea: "
           "dates, venue, the exact ticket site, prices in won, ticket sale dates and booking tips. "
           f"Facts are checked against official ticket pages and news, and every show page lists its sources. Last updated {TODAY.isoformat()} (KST).",
           "", "Also in Vietnamese (/vi/) and Indonesian (/id/).", "",
           "## Guide", "", f"- [How to buy K-pop concert tickets in Korea as a foreigner]({BASE}/how-to-book.html): ticket sites, step by step, FAQ", "",
           "## Upcoming shows", ""]
    for s in SHOWS:
        v = VENUES[s["venue"]]
        price = "; ".join(f"{a} {b}" for a, b in s["prices"])
        out.append(f"- [{s['title']}]({BASE}/shows/{s['slug']}.html): {span(s, LANGS[0])}, {v['name']} ({v['addr']}). {s['type']}. Overseas fans: {I18N['en']['acc_' + s['access']][0]}. Prices: {price}. Facts checked {s['checked']}.")
    return "\n".join(out) + "\n"


def write(rel, text):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    for lang in LANGS:
        root = "" if lang == LANGS[0] else lang + "/"
        for sub in ("shows", "artists"):
            if os.path.isdir(os.path.join(ROOT, root, sub)):
                shutil.rmtree(os.path.join(ROOT, root, sub))
    urls = []
    for lang in LANGS:
        root = "" if lang == LANGS[0] else lang + "/"
        write(root + "index.html", build_index(lang))
        write(root + "how-to-book.html", build_guide(lang))
        write(root + "feedback.html", build_feedback(lang))
        write(root + "seoul.html", build_seoul(lang))
        if lang == LANGS[0]:
            write("404.html", build_404(lang))
        urls += ["", "how-to-book.html"]
        for s in SHOWS:
            write(f"{root}shows/{s['slug']}.html", build_show(s, lang))
        write(root + "artists/index.html", build_artists(lang))
        for slug in ARTISTS:
            write(f"{root}artists/{slug}.html", build_artist(slug, lang))
    for s in SHOWS:
        write(f"shows/{s['slug']}.ics", ics([s]))
    # The VTIMEZONE keeps a feed valid when an artist has no dates (a calendar needs at least one component).
    feed = ["X-WR-TIMEZONE:Asia/Seoul", "REFRESH-INTERVAL;VALUE=DURATION:PT12H", "X-PUBLISHED-TTL:PT12H", "BEGIN:VTIMEZONE", "TZID:Asia/Seoul",
            "BEGIN:STANDARD", "DTSTART:19700101T000000", "TZOFFSETFROM:+0900", "TZOFFSETTO:+0900", "TZNAME:KST", "END:STANDARD", "END:VTIMEZONE"]
    for slug, name in ARTISTS.items():
        write(f"artists/{slug}.ics", ics(art_shows(name), [f"X-WR-CALNAME:{name} in Korea (KShowGo)", *feed]))
    write("calendar.ics", ics(SHOWS, ["X-WR-CALNAME:KShowGo K-pop concerts in Korea", *feed]))
    # Subscribable feed: calendar apps re-download it, so new shows and ticket openings appear by themselves.

    # sitemap with hreflang alternates
    paths = ["", "how-to-book.html", "artists/", "seoul.html"] + [f"shows/{s['slug']}.html" for s in SHOWS] + [f"artists/{a}.html" for a in ARTISTS]
    # lastmod = the day the facts on that page were last checked, so Google can trust it
    # (a date that changes every day for every page gets ignored).
    newest = max([s["checked"] for s in SHOWS], default=SITE["updated"])
    mod = {"": newest, "how-to-book.html": newest, "artists/": newest,
           "seoul.html": max(x["checked"] for x in POPUPS + SPOTS["places"])} | {f"shows/{s['slug']}.html": s["checked"] for s in SHOWS}
    mod |= {f"artists/{a}.html": max([s["checked"] for s in art_shows(n)], default=newest) for a, n in ARTISTS.items()}
    entries = ""
    for path in paths:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{E(I18N[l]["html_lang"])}" href="{E(BASE + pre(l) + path)}"/>' for l in LANGS)
        for l in LANGS:
            entries += f"<url><loc>{E(BASE + pre(l) + path)}</loc><lastmod>{E(mod[path])}</lastmod>{alts}</url>\n"
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + entries + "</urlset>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
    write("llms.txt", llms_txt())
    gone = len(ALL_SHOWS) - len(SHOWS)
    print(f"Built {len(paths) * len(LANGS)} pages in {len(LANGS)} languages ({len(SHOWS)} upcoming shows, {gone} ended shows skipped). Date: {TODAY} KST")


if __name__ == "__main__":
    main()
