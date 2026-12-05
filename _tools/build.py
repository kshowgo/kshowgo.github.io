#!/usr/bin/env python3
"""KShowGo site builder.

How to update the site:
  1. Edit _tools/shows.json (add, remove or change shows).
  2. Run:  python3 _tools/build.py
  3. Upload / push the whole folder. All pages, the sitemap and robots.txt are rebuilt.
Only the Python standard library is used.
"""
import json, os, html, datetime
from urllib.parse import quote, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = json.load(open(os.path.join(ROOT, "_tools", "shows.json"), encoding="utf-8"))
SITE, VENUES, ALL_SHOWS = DATA["site"], DATA["venues"], DATA["shows"]
KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).date()
SITE["updated"] = TODAY.isoformat()
# Shows whose last date is before today (KST) are left out of the list and the sitemap.
SHOWS = [s for s in ALL_SHOWS if datetime.date.fromisoformat(s["times"][-1][0]) >= TODAY]
BASE = SITE["url"].rstrip("/")
E = lambda s: html.escape(str(s), quote=True)
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
FULLMON = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def d(s):
    return datetime.date.fromisoformat(s)


def host(u):
    return urlparse(u).netloc.removeprefix("www.")


# Travelpayouts site script (ownership check + Drive). Official loader from the Travelpayouts dashboard.
TP_SCRIPT = ""
if SITE.get("travelpayouts_id"):
    _tp = E(SITE["travelpayouts_id"])
    TP_SCRIPT = ('<script nowprocket data-noptimize="1" data-cfasync="false" data-wpfc-render="false" seraph-accel-crit="1" data-no-defer="1" data-cmp-ab="2">\n'
                 '  (function () {\n      var script = document.createElement("script");\n      script.async = 1;\n      script.setAttribute("data-cmp-ab","2");\n'
                 f'      script.src = \'https://emrldtp.cc/NjEyMDU1.js?t={_tp}\';\n      document.head.appendChild(script);\n  }})();\n</script>')


def utc_stamp(dt):
    return dt.astimezone(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def cal_events(s):
    """(title, start, end, details) for the ticket sale alert and each show date. Times are aware datetimes."""
    v = VENUES[s["venue"]]
    out = []
    if s.get("alert"):
        st = datetime.datetime.fromisoformat(s["alert"]["until"])
        if st > datetime.datetime.now(KST):
            out.append(("sale", f"Tickets open: {s['who']}", st, st + datetime.timedelta(minutes=30), s["alert"]["text"] + " " + (s["links"][0][1] if s["links"] else "")))
    for day, t in s["times"]:
        hh, mm = (int(x) for x in t.split(":")) if t else (19, 0)
        st = datetime.datetime.combine(d(day), datetime.time(hh, mm), KST)
        out.append((day, f"{s['who']} concert in Seoul" if s["type"] == "Concert" else s["title"], st, st + datetime.timedelta(hours=3),
                    f"{s['title']} at {v['name']} ({v['addr_ko']})" + ("" if t else ". Start time not announced yet.")))
    return out


def gcal(ev, s):
    _, title, st, en, details = ev
    v = VENUES[s["venue"]]
    q = {"action": "TEMPLATE", "text": title, "dates": f"{utc_stamp(st)}/{utc_stamp(en)}",
         "details": details + f"\n{BASE}/shows/{s['slug']}.html", "location": f"{v['name']}, {v['addr']}"}
    return "https://calendar.google.com/calendar/render?" + "&".join(f"{k}={quote(str(x), safe='')}" for k, x in q.items())


def ics(s):
    v = VENUES[s["venue"]]
    esc = lambda t: str(t).replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//KShowGo//EN", "CALSCALE:GREGORIAN"]
    for i, ev in enumerate(cal_events(s)):
        key, title, st, en, details = ev
        lines += ["BEGIN:VEVENT", f"UID:{s['slug']}-{key}@kshowgo.github.io", f"DTSTAMP:{utc_stamp(datetime.datetime.now(KST))}",
                  f"DTSTART:{utc_stamp(st)}", f"DTEND:{utc_stamp(en)}", f"SUMMARY:{esc(title)}",
                  f"DESCRIPTION:{esc(details + ' ' + BASE + '/shows/' + s['slug'] + '.html')}", f"LOCATION:{esc(v['name'] + ', ' + v['addr'])}"]
        if key == "sale":
            lines += ["BEGIN:VALARM", "TRIGGER:-PT30M", "ACTION:DISPLAY", f"DESCRIPTION:{esc(title)}", "END:VALARM"]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def nice(s):
    x = d(s)
    return f"{DOW[x.weekday()]}, {MON[x.month-1]} {x.day}, {x.year}"


def span(show):
    a, b = d(show["times"][0][0]), d(show["times"][-1][0])
    if a == b:
        return f"{MON[a.month-1]} {a.day}, {a.year}"
    if a.month == b.month:
        return f"{MON[a.month-1]} {a.day}–{b.day}, {a.year}"
    if a.year == b.year:
        return f"{MON[a.month-1]} {a.day} – {MON[b.month-1]} {b.day}, {b.year}"
    return f"{MON[a.month-1]} {a.day}, {a.year} – {MON[b.month-1]} {b.day}, {b.year}"


def page(title, desc, path, body, depth=0, extra_head=""):
    up = "../" * depth
    canon = BASE + "/" + path
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{E(canon)}">
<meta name="google-site-verification" content="{E(SITE.get('google_verification', ''))}">
{TP_SCRIPT}
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{E(canon)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=Archivo:wght@400;600;700&display=swap">
<link rel="stylesheet" href="{up}style.css">
{extra_head}</head>
<body>
<nav aria-label="Main">
  <a class="logo" href="{up}index.html">KShowGo</a>
  <a href="{up}index.html#concerts">Concerts</a>
  <a href="{up}how-to-book.html">How to book</a>
  <a href="{up}how-to-book.html#faq">FAQ</a>
</nav>
{body}
<footer class="band">
  <div class="wrap">
    <p>KShowGo is an independent fan guide. It is not linked to any artist, agency, broadcaster or ticket site. Some links to travel sites may be affiliate links: if you book through them we may earn a small commission, at no extra cost to you. Details can change at any time, so always check the official notice before you book or travel.</p>
    <p>Last checked: {E(nice(SITE['updated']))} · <a href="{up}feedback.html">Feedback or report a mistake</a></p>
  </div>
</footer>
<script>
{{
  const now = new Date();
  for (const el of document.querySelectorAll("[data-end]")) {{
    const end = new Date(el.dataset.end + "T23:59:59+09:00");
    if (end < now) {{ el.classList.add("past"); const t = el.querySelector(".tag"); if (t) t.textContent = "Ended"; }}
  }}
  for (const el of document.querySelectorAll("[data-until]")) {{
    if (new Date(el.dataset.until) < now) el.remove();
  }}
  for (const el of document.querySelectorAll(".lt[data-at]")) {{
    const t = new Date(el.dataset.at);
    try {{
      const f = t.toLocaleString(undefined, {{weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short"}});
      el.textContent = "(that is " + f + " in your time zone)";
    }} catch (e) {{}}
  }}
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


def ticket(s, up=""):
    v = VENUES[s["venue"]]
    a = d(s["times"][0][0])
    alert = ""
    if s.get("alert"):
        alert = f'<p class="alert" data-until="{E(s["alert"]["until"])}">Tickets: {E(s["alert"]["text"])} <span class="lt" data-at="{E(s["alert"]["until"])}"></span></p>'
    return f"""<a class="ticket" href="{up}shows/{E(s['slug'])}.html" data-end="{E(s['times'][-1][0])}" data-m="{a.year}-{a.month}" data-t="{E(s['type'])}" data-q="{E((s['who'] + ' ' + s['title'] + ' ' + VENUES[s['venue']]['name']).lower())}">
  <div class="main">
    <span class="tag">{E(s['type'])}</span>
    <h3 class="who">{E(s['who'])}</h3>
    <p class="what">{E(s['title'])}</p>
    <div class="meta"><span>{E(v['name'])} <span class="ko">{E(v['ko'])}</span></span><span>{E(span(s))}</span></div>
    {alert}
  </div>
  <div class="stub"><span class="mon">{MON[a.month-1]}</span><span class="day">{a.day}</span><span class="go">Details</span></div>
</a>"""


def build_index():
    shows = sorted(SHOWS, key=lambda s: s["times"][0][0])
    months = []
    for s in shows:
        a = d(s["times"][0][0]); k = f"{a.year}-{a.month}"
        if k not in [m[0] for m in months]:
            months.append((k, f"{FULLMON[a.month-1]} {a.year}"))
    tabs = '<button type="button" data-k="all" aria-pressed="true">All shows</button>' + "".join(
        f'<button type="button" data-k="{E(k)}" aria-pressed="false">{E(l)}</button>' for k, l in months
    ) + '<button type="button" data-k="Year-end show" aria-pressed="false">Year-end shows</button>'
    alerts = [s for s in shows if s.get("alert") and datetime.datetime.fromisoformat(s["alert"]["until"]) > datetime.datetime.now(KST)]
    alert_html = ""
    if alerts:
        items = "".join(
            f'<li data-until="{E(s["alert"]["until"])}"><a href="shows/{E(s["slug"])}.html"><b>{E(s["who"])}</b></a>: {E(s["alert"]["text"])} <span class="lt" data-at="{E(s["alert"]["until"])}"></span></li>'
            for s in alerts)
        alert_html = f'<section class="band wrap soon"><h2>Ticket sales opening soon</h2><ul>{items}</ul><p class="note">All times are Korea time (KST, UTC+9).</p></section>'
    body = f"""<header class="hero band" id="concerts">
  <div class="wrap">
    <h1>Upcoming K-pop concerts in Korea</h1>
    <p class="lead">Concerts and year-end shows in Seoul, with the exact ticket site, prices, sale dates and the venue name in Korean. Plus a plain guide to booking without a Korean phone number.</p>
    <label class="search"><span>Search artist or venue</span><input type="search" id="q" placeholder="e.g. IVE, Taeyeon, KSPO DOME" autocomplete="off"></label>
    <div class="tabs" role="group" aria-label="Filter shows" id="tabs">{tabs}</div>
  </div>
  <div class="spacer"></div>
</header>
<main>
  <section class="wrap" aria-label="Concert list">
    <div class="list">{''.join(ticket(s) for s in shows)}<div class="empty" id="none" hidden>No shows match. Try another name, or <a href="feedback.html">tell us which show to add</a>.</div></div>
    <p class="note">Tap a show for times, prices, the ticket link and tips for foreign fans.</p>
  </section>
  {alert_html}
  <section class="band wrap cta">
    <h2>First time booking a Korean concert?</h2>
    <p class="lead">Which site to use, how to join a fan club, how to pay with an overseas card and what to bring on the day.</p>
    <a class="btn" href="how-to-book.html">Read the booking guide</a>
  </section>
</main>"""
    return page("K-pop Concerts in Seoul This Month: Dates, Tickets & How to Book | KShowGo",
                "K-pop concerts and year-end shows in Korea this month, with ticket sites, prices, sale dates and a booking guide for foreign fans.",
                "", body)


def trip_box(s):
    """Affiliate 'plan your trip' links. Only links that are filled in site.affiliates are shown."""
    A = SITE.get("affiliates", {})
    v = VENUES[s["venue"]]
    items = [
        ("airport_taxi", "Airport pickup to your hotel", "A driver meets you at Incheon Airport. Easiest with luggage or late flights."),
        ("arex", "Airport train to Seoul (AREX)", "The fastest cheap way from Incheon Airport to Seoul Station, about 45 minutes."),
        ("esim", "Korea eSIM with data", "Maps, tickets and translation on your phone from the moment you land."),
        (v.get("hotel", ""), f"Hotel next to {v['name']}", "Walk to the venue and skip the after-show crowd on the subway."),
        ("seoul_tours", "Things to do in Seoul", "Tours and passes for the days around the show."),
    ]
    rows = "".join(f'<a class="trip" href="{E(A[k])}" rel="sponsored noopener"><b>{E(t)}</b><span>{E(dsc)}</span></a>'
                   for k, t, dsc in items if k and A.get(k))
    if not rows:
        return ""
    return f'''<section class="tripbox"><h2>Plan your trip to the show</h2><div class="trips">{rows}</div>
    <p class="note">These are affiliate links: if you book, we may earn a small commission at no extra cost to you. It helps keep this guide free.</p></section>'''


def build_show(s):
    v = VENUES[s["venue"]]
    times = "".join(f"<tr><td>{E(nice(day))}</td><td class='num'>{E(t + ' KST') if t else 'Time TBA'}</td></tr>" for day, t in s["times"])
    prices = "".join(f"<tr><td>{E(a)}</td><td class='num'>{E(b)}</td></tr>" for a, b in s["prices"])
    sale = "".join(f"<tr><td>{E(a)}</td><td class='num'>{E(b)}</td></tr>" for a, b in s["sale"])
    links = "".join(f'<a class="btn{" ghost" if i else ""}" href="{E(u)}" rel="noopener">{E(t)}</a>' for i, (t, u) in enumerate(s["links"]))
    tips = "".join(f"<li>{E(t)}</li>" for t in s["tips"])
    alert = f'<p class="alert" data-until="{E(s["alert"]["until"])}">Tickets: {E(s["alert"]["text"])} <span class="lt" data-at="{E(s["alert"]["until"])}"></span></p>' if s.get("alert") and datetime.datetime.fromisoformat(s["alert"]["until"]) > datetime.datetime.now(KST) else ""
    others = [o for o in sorted(SHOWS, key=lambda o: o["times"][0][0]) if o["slug"] != s["slug"]][:3]
    ld = {
        "@context": "https://schema.org", "@type": "Event", "name": s["title"],
        "startDate": s["times"][0][0] + (("T" + s["times"][0][1] + ":00+09:00") if s["times"][0][1] else ""),
        "endDate": s["times"][-1][0],
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "eventStatus": "https://schema.org/EventScheduled",
        "location": {"@type": "Place", "name": v["name"], "address": v["addr"]},
        "description": s["lineup"],
    }
    head = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    body = f"""<header class="hero band small">
  <div class="wrap">
    <p class="crumb"><a href="../index.html">All concerts</a></p>
    <h1>{E(s['title'])}</h1>
    <p class="lead">{E(span(s))} · {E(v['name'])}, {E(v['addr'])}</p>
  </div>
</header>
<main class="band wrap detail" data-end="{E(s['times'][-1][0])}">
  <span class="tag">{E(s['type'])}</span>
  {alert}
  <p class="lead">{E(s['lineup'])}</p>
  <div class="grid">
    <section><h2>Show times</h2><table><tbody>{times}</tbody></table></section>
    <section><h2>Ticket prices</h2><table><tbody>{prices}</tbody></table><p class="note">Booking and delivery fees are extra.</p></section>
  </div>
  <section><h2>Where to buy</h2><p>{E(s['buy'])}</p><div class="btns">{links}</div></section>
  <section class="cal"><h2>Add to your calendar</h2>
    <p>Get a reminder for the ticket sale and the show, in your own time zone.</p>
    <div class="btns">{''.join(f'<a class="btn ghost" href="{E(gcal(ev, s))}" rel="noopener">{E("Ticket sale" if ev[0] == "sale" else nice(ev[0]))} · Google Calendar</a>' for ev in cal_events(s))}
    <a class="btn ghost" href="{E(s['slug'])}.ics">Apple / Outlook calendar (.ics)</a></div>
  </section>
  <section><h2>Ticket sale dates</h2><table><tbody>{sale}</tbody></table></section>
  {trip_box(s)}
  <section><h2>Tips for foreign fans</h2><ul class="tips">{tips}</ul><p><a href="../how-to-book.html">Full step-by-step booking guide</a></p></section>
  <section class="venue"><h2>Getting there</h2>
    <p><b>{E(v['name'])}</b></p>
    <p>Show this to a taxi driver: <span class="big-ko">{E(v['addr_ko'])}</span></p>
    <p>{E(v['subway'])}</p>
  </section>
  <section class="check"><h2>Is this info right?</h2>
    <p>Last checked on {E(nice(s['checked']))}. Sources: {' · '.join(f'<a href="{E(u)}" rel="noopener nofollow">{E(host(u))}</a>' for u in s['sources'])}</p>
    <p>Found a mistake or a broken link? <a href="../feedback.html#{E(s['slug'])}">Tell us here</a> (no account needed) and we will fix it, usually within a day.</p>
  </section>
  <section><h2>More shows</h2><div class="list mini">{''.join(ticket(o, '../') for o in others)}</div></section>
</main>"""
    desc = f"{s['title']}: {span(s)} at {v['name']}. Ticket site, prices, sale dates and booking tips for foreign fans."
    return page(f"{s['who']} Seoul {span(s)}: Tickets, Prices & How to Book | KShowGo", desc,
                f"shows/{s['slug']}.html", body, depth=1, extra_head=head)


def build_guide():
    body = open(os.path.join(ROOT, "_tools", "guide_body.html"), encoding="utf-8").read()
    return page("How to Buy K-pop Concert Tickets in Korea as a Foreigner (2026 Guide) | KShowGo",
                "Step-by-step guide for foreign fans: NOL World, Melon Ticket Global, YES24 and Ticketlink, fan club presales, overseas card payment and ID checks.",
                "how-to-book.html", body)


def build_feedback():
    form = SITE.get("feedback_form", "")
    if form:
        embed = form + ("&" if "?" in form else "?") + "embedded=true"
        box = f'''<iframe class="form" src="{E(embed)}" title="Feedback form" loading="lazy">Loading…</iframe>
  <p class="note">Form not showing? <a href="{E(form)}" rel="noopener">Open it in a new page</a>.</p>'''
    else:
        box = '<p><a class="btn" href="https://github.com/kshowgo/kshowgo.github.io/issues/new?title=Feedback" rel="noopener">Send feedback</a></p>'
    body = f'''<header class="hero band small"><div class="wrap">
    <h1>Feedback and mistakes</h1>
    <p class="lead">Wrong date, price or ticket link? A show we missed? An idea to make the site better? Tell us. No account or email needed. We read every message and fix mistakes, usually within a day.</p>
  </div></header>
<main class="band wrap">
  <p id="about" class="alert" hidden></p>
  {box}
</main>
<script>
{{ const h = decodeURIComponent(location.hash.slice(1)); const el = document.getElementById("about");
  if (h) {{ el.textContent = "You came from the page for: " + h.replace(/-/g, " ") + ". Please mention it in the form."; el.hidden = false; }} }}
</script>'''
    return page("Feedback and Report a Mistake | KShowGo", "Tell KShowGo about a wrong date, price or broken ticket link, or suggest a show to add.", "feedback.html", body)


def build_404():
    body = '<main class="band wrap"><h1>Page not found</h1><p class="lead">This show may have been removed.</p><a class="btn" href="/index.html">See all concerts</a></main>'
    return page("Page not found | KShowGo", "Page not found.", "404.html", body)


def write(rel, text):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    showdir = os.path.join(ROOT, "shows")
    if os.path.isdir(showdir):
        for f in os.listdir(showdir):
            if f.endswith((".html", ".ics")):
                os.remove(os.path.join(showdir, f))
    write("index.html", build_index())
    write("how-to-book.html", build_guide())
    write("404.html", build_404())
    write("feedback.html", build_feedback())
    urls = [BASE + "/", BASE + "/how-to-book.html"]
    for s in SHOWS:
        write(f"shows/{s['slug']}.html", build_show(s))
        write(f"shows/{s['slug']}.ics", ics(s))
        urls.append(f"{BASE}/shows/{s['slug']}.html")
    sm = "".join(f"<url><loc>{E(u)}</loc><lastmod>{E(SITE['updated'])}</lastmod></url>" for u in urls)
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n')
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
    gone = len(ALL_SHOWS) - len(SHOWS)
    print(f"Built {len(urls)} pages ({len(SHOWS)} upcoming shows, {gone} ended shows skipped). Date: {TODAY} KST")


if __name__ == "__main__":
    main()
