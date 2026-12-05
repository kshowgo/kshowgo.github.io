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
import json, os, html, datetime, shutil
from urllib.parse import quote, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = json.load(open(os.path.join(ROOT, "_tools", "shows.json"), encoding="utf-8"))
I18N = json.load(open(os.path.join(ROOT, "_tools", "i18n.json"), encoding="utf-8"))
LANGS = list(I18N)  # first one ("en") lives at the site root, others under /<lang>/
SITE, VENUES, ALL_SHOWS = DATA["site"], DATA["venues"], DATA["shows"]
KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
TODAY = NOW.date()
SITE["updated"] = TODAY.isoformat()
# Shows whose last date is before today (KST) are left out of the list and the sitemap.
SHOWS = sorted([s for s in ALL_SHOWS if datetime.date.fromisoformat(s["times"][-1][0]) >= TODAY], key=lambda s: s["times"][0][0])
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
        out.append((day, f"{s['who']} concert in Seoul" if s["type"] == "Concert" else s["title"], st, st + datetime.timedelta(hours=3),
                    f"{s['title']} at {v['name']} ({v['addr_ko']})" + ("" if t else ". Start time not announced yet.")))
    return out


def gcal(ev, s, lang):
    _, title, st, en, details = ev
    v = VENUES[s["venue"]]
    q = {"action": "TEMPLATE", "text": title, "dates": f"{utc_stamp(st)}/{utc_stamp(en)}",
         "details": details + f"\n{BASE}{pre(lang)}shows/{s['slug']}.html", "location": f"{v['name']}, {v['addr']}"}
    return "https://calendar.google.com/calendar/render?" + "&".join(f"{k}={quote(str(x), safe='')}" for k, x in q.items())


def ics(s):
    v = VENUES[s["venue"]]
    esc = lambda t: str(t).replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//KShowGo//EN", "CALSCALE:GREGORIAN"]
    for key, title, st, en, details in cal_events(s):
        lines += ["BEGIN:VEVENT", f"UID:{s['slug']}-{key}@kshowgo.github.io", f"DTSTAMP:{utc_stamp(NOW)}",
                  f"DTSTART:{utc_stamp(st)}", f"DTEND:{utc_stamp(en)}", f"SUMMARY:{esc(title)}",
                  f"DESCRIPTION:{esc(details + ' ' + BASE + '/shows/' + s['slug'] + '.html')}", f"LOCATION:{esc(v['name'] + ', ' + v['addr'])}"]
        if key == "sale":
            lines += ["BEGIN:VALARM", "TRIGGER:-PT30M", "ACTION:DISPLAY", f"DESCRIPTION:{esc(title)}", "END:VALARM"]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


# ---------- page shell ----------

def page(lang, title, desc, path, body, extra_head=""):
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
<link rel="canonical" href="{E(canon)}">
{alts}<meta name="google-site-verification" content="{E(SITE.get('google_verification', ''))}">
{TP_SCRIPT}
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:type" content="website">
<meta property="og:locale" content="{E(L['og_locale'])}">
<meta property="og:url" content="{E(canon)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=Archivo:wght@400;600;700&display=swap">
<link rel="stylesheet" href="/style.css">
{extra_head}</head>
<body>
<nav aria-label="Main">
  <a class="logo" href="{p}">KShowGo</a>
  <a href="{p}#concerts">{E(L['nav_concerts'])}</a>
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
    <span class="tag">{E(tag(s, lang))}</span>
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
            rows += f'<a class="trip" href="{E(A[k])}" rel="sponsored noopener"><b>{E(t.replace("{venue}", v["name"]))}</b><span>{E(dsc)}</span></a>'
    if not rows:
        return ""
    return f'<section class="tripbox"><h2>{E(L["trip_h"])}</h2><div class="trips">{rows}</div>\n    <p class="note">{E(L["trip_note"])}</p></section>'


# ---------- pages ----------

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
  <section class="band wrap cta">
    <h2>{E(L['cta_h'])}</h2>
    <p class="lead">{E(L['cta_p'])}</p>
    <a class="btn" href="{p}how-to-book.html">{E(L['cta_btn'])}</a>
  </section>
</main>"""
    return page(lang, L["home_title"], L["home_desc"], "", body)


def build_show(s, lang):
    L, p, v = I18N[lang], pre(lang), VENUES[s["venue"]]
    times = "".join(f"<tr><td>{E(nice(day, lang))}</td><td class='num'>{E(t + ' KST') if t else E(L['time_tba'])}</td></tr>" for day, t in s["times"])
    prices = "".join(f"<tr><td>{E(a)}</td><td class='num'>{E(b)}</td></tr>" for a, b in tx(s, lang, "prices"))
    sale = "".join(f"<tr><td>{E(a)}</td><td class='num'>{E(b)}</td></tr>" for a, b in tx(s, lang, "sale"))
    links = "".join(f'<a class="btn{" ghost" if i else ""}" href="{E(u)}" rel="noopener">{E(t)}</a>' for i, (t, u) in enumerate(link_labels(s, lang)))
    tips = "".join(f"<li>{E(t)}</li>" for t in tx(s, lang, "tips"))
    cal = "".join(f'<a class="btn ghost" href="{E(gcal(ev, s, lang))}" rel="noopener">{E(L["cal_sale"] if ev[0] == "sale" else nice(ev[0], lang))} · Google Calendar</a>' for ev in cal_events(s))
    others = [o for o in SHOWS if o["slug"] != s["slug"]][:3]
    fb = f"{p}feedback.html#{E(s['slug'])}"
    ld = {
        "@context": "https://schema.org", "@type": "Event", "name": s["title"], "inLanguage": L["html_lang"],
        "startDate": s["times"][0][0] + (("T" + s["times"][0][1] + ":00+09:00") if s["times"][0][1] else ""),
        "endDate": s["times"][-1][0],
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "eventStatus": "https://schema.org/EventScheduled",
        "location": {"@type": "Place", "name": v["name"], "address": v["addr"]},
        "description": tx(s, lang, "lineup"),
    }
    head = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    body = f"""<header class="hero band small">
  <div class="wrap">
    <p class="crumb"><a href="{p}">{E(L['all_concerts'])}</a></p>
    <h1>{E(s['title'])}</h1>
    <p class="lead">{E(span(s, lang))} · {E(v['name'])}, {E(v['addr'])}</p>
  </div>
</header>
<main class="band wrap detail" data-end="{E(s['times'][-1][0])}">
  <span class="tag">{E(tag(s, lang))}</span>
  {alert_html(s, lang)}
  <p class="lead">{E(tx(s, lang, 'lineup'))}</p>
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
    fmt = {"who": s["who"], "title": s["title"], "span": span(s, lang), "venue": v["name"]}
    return page(lang, L["show_title"].format(**fmt), L["show_desc"].format(**fmt), f"shows/{s['slug']}.html", body, extra_head=head)


def build_guide(lang):
    L = I18N[lang]
    name = "guide_body.html" if lang == LANGS[0] else f"guide_body.{lang}.html"
    body = open(os.path.join(ROOT, "_tools", name), encoding="utf-8").read()
    return page(lang, L["guide_title"], L["guide_desc"], "how-to-book.html", body)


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
    return page(lang, L["fb_title"], L["fb_desc"], "feedback.html", body)


def build_404(lang):
    L = I18N[lang]
    body = f'<main class="band wrap"><h1>{E(L["nf_h1"])}</h1><p class="lead">{E(L["nf_p"])}</p><a class="btn" href="{pre(lang)}">{E(L["nf_btn"])}</a></main>'
    return page(lang, L["nf_title"], L["nf_title"], "404.html", body)


def write(rel, text):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    for lang in LANGS:
        root = "" if lang == LANGS[0] else lang + "/"
        showdir = os.path.join(ROOT, root, "shows")
        if os.path.isdir(showdir):
            shutil.rmtree(showdir)
    urls = []
    for lang in LANGS:
        root = "" if lang == LANGS[0] else lang + "/"
        write(root + "index.html", build_index(lang))
        write(root + "how-to-book.html", build_guide(lang))
        write(root + "feedback.html", build_feedback(lang))
        if lang == LANGS[0]:
            write("404.html", build_404(lang))
        urls += ["", "how-to-book.html"]
        for s in SHOWS:
            write(f"{root}shows/{s['slug']}.html", build_show(s, lang))
    for s in SHOWS:
        write(f"shows/{s['slug']}.ics", ics(s))
    # sitemap with hreflang alternates
    paths = ["", "how-to-book.html"] + [f"shows/{s['slug']}.html" for s in SHOWS]
    entries = ""
    for path in paths:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{E(I18N[l]["html_lang"])}" href="{E(BASE + pre(l) + path)}"/>' for l in LANGS)
        for l in LANGS:
            entries += f"<url><loc>{E(BASE + pre(l) + path)}</loc><lastmod>{E(SITE['updated'])}</lastmod>{alts}</url>\n"
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + entries + "</urlset>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
    gone = len(ALL_SHOWS) - len(SHOWS)
    print(f"Built {len(paths) * len(LANGS)} pages in {len(LANGS)} languages ({len(SHOWS)} upcoming shows, {gone} ended shows skipped). Date: {TODAY} KST")


if __name__ == "__main__":
    main()
