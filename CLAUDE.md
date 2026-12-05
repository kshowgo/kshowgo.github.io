# KShowGo

English site for foreign K-pop fans: concerts in Korea, where to buy tickets, prices, sale dates and a booking guide.
Live at https://kshowgo.github.io (GitHub Pages, deploys automatically 1–2 minutes after a push to `main`).
The owner is a beginner. Claude does all edits and pushes straight to `main`. No pull requests.

## Files

- `_tools/shows.json`: the only data file. Every page is generated from it. Never edit the generated HTML by hand.
- `_tools/build.py`: builds `index.html`, `how-to-book.html`, `404.html`, `shows/*.html`, `sitemap.xml`, `robots.txt`. It stamps today's KST date and leaves out shows whose last date has passed.
- `_tools/validate.py`: checks `shows.json`. Run it before every build.
- `_tools/guide_body.html`: body of the booking guide page.
- `_tools/update-log.md`: one short entry per daily run, newest at the top.
- `_tools/` is not published (Jekyll skips folders that start with `_`).

## Show entry format (`shows.json` → `shows[]`)

| Field | Rule |
|---|---|
| `slug` | lowercase-hyphen, `artist-event-year`, never changed once published (it is the URL) |
| `who` | artist or event name as fans search it (e.g. `IVE`, `TAEYEON`) |
| `title` | official English title |
| `type` | `Concert`, `Year-end show`, `Fan meeting` or `Festival` |
| `venue` | key in `venues`. Add a new venue with all 5 fields if missing |
| `times` | `[["YYYY-MM-DD","HH:MM"], ...]` in KST, date order. Use `""` for an unknown time |
| `lineup` | one or two plain sentences |
| `prices` | `[["Seat", "₩000,000"], ...]` |
| `buy` | which site sells it and whether foreigners can use the global site |
| `links` | `[["Label", "https://..."]]` official ticket pages, global (English) page first |
| `sale` | `[["Stage", "Date and time KST"]]` fan club check, presale, general sale |
| `tips` | short, specific tips for foreign fans |
| `alert` | optional `{"text": "...", "until": "2026-12-18T20:00:00+09:00"}` for a ticket sale that has not opened yet. It shows in "Ticket sales opening soon" until `until` |
| `sources` | URLs where every fact above was checked. Required |
| `checked` | `YYYY-MM-DD` date the facts were last checked |

## Daily update routine

Runs every morning (KST). Do the steps in order.

1. **Research new shows.** Web search in Korean and English for concerts, fan meetings, festivals and year-end shows in Korea from today to about 3 months ahead. Focus on K-pop idols and acts foreign fans travel for. Good searches: `콘서트 개최 확정 KSPO돔`, `단독 콘서트 티켓 오픈 멜론티켓`, `팬미팅 개최 서울`, `NOL 티켓 콘서트 오픈`, `K-pop concert Seoul [month] [year]`. Check official ticket pages on ticket.melon.com, tkglobal.melon.com, nol.yanolja.com, world.nol.com, ticket.yes24.com, ticketlink.co.kr.
2. **Verify before adding.** Add a show only when the date, venue and ticket site are confirmed by an official ticket page, the agency or a news article. Every fact needs a URL in `sources`. If prices or times are unknown, write `Not announced yet` or leave the time `""`. Never guess.
3. **Update existing shows.** For each upcoming show, update ticket sale dates, `alert`, prices, sold-out news or changes. Remove an `alert` once its sale has opened. Update `checked`.
4. **Clean up.** Delete shows whose last date is more than 7 days ago. If a show is cancelled, delete it and say so in the log.
5. **Validate and build.** `python3 _tools/validate.py && python3 _tools/build.py`. Fix every problem it reports.
6. **Log.** Add an entry at the top of `_tools/update-log.md`: date, shows added, updated, removed, with one line each.
7. **Commit and push** to `main` with a message like `Daily update YYYY-MM-DD: +2 shows, 3 updated`. If nothing changed except the date, still push so the "Last checked" date stays fresh.
8. **Check the live site** 2 minutes later: fetch https://kshowgo.github.io and one new or changed show page and confirm the change is there.

Keep the site in plain, friendly English. Do not copy article text; write facts in your own words.
