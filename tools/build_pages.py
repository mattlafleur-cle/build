#!/usr/bin/env python3
"""Builds the room pages, sitemap.xml, and event dates for buildowners.com.

Room facts live in ROOMS below. Edit them there, then run from the repo root:

    python3 tools/build_pages.py

The nav and footer are copied from index.html so every page stays in sync.
Event dates follow each room's regular rule (e.g. third Tuesday). Rerun this
every few months so the structured-data dates keep reaching ahead, and after
any cancellation or schedule change.
"""
import calendar
import datetime as dt
import html
import json
import re
from urllib.parse import quote_plus
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://buildowners.com"
TZ = ZoneInfo("America/New_York")
EVENTBRITE = "https://www.eventbrite.com/o/120744060089"
MONTHS_AHEAD = 6
# Every BUILD room runs 90 minutes; end times are derived from each start time.
DURATION = dt.timedelta(minutes=90)

ORG = {
    "@type": "Organization",
    "name": "BUILD",
    "alternateName": "Business United In Leadership Development",
    "url": SITE + "/",
}

AFF = {
    "name": "Akron Family Restaurant",
    "street": "250 W Market St",
    "city": "Akron",
    "zip": "44303",
    "phone": "330-376-0600",
}
OFFICE_EVOLUTION = {
    "name": "Office Evolution",
    "street": "4807 Rockside Rd, Ste 400",
    "city": "Independence",
    "zip": "44131",
    "phone": "216-465-7674",
}

ROOMS = [
    {
        "slug": "akron-breakfast",
        # Dated registration links: (label, url, last day to show). Each button hides itself after its
        # date. Rooms without any link to the Eventbrite organizer page.
        "rsvps": [
            ("RSVP for Jan 5", "https://buildowners.regfox.com/build-breakfast-akron", "2027-01-05"),
        ],
        "kind": "Breakfast",
        "city": "Akron",
        "h1": "Akron Business Networking Breakfast",
        "title": "Akron Business Networking Breakfast | BUILD",
        "desc": "A monthly breakfast for Akron business owners and leaders. First Tuesday, 8:00 to 9:30 AM, at Akron Family Restaurant. Real conversation, real introductions.",
        "nth": 1, "weekday": 1, "hour": 8, "minute": 0,
        "when": "First Tuesday of the month",
        "venue": AFF,
        "photo": "breakfast.jpg",
        "intro": "Start the month at a table of Akron business owners who have been where you are. One honest question, every voice heard, and introductions that actually happen.",
        "lat": 41.0814, "lon": -81.5190,
    },
    {
        "slug": "independence-breakfast",
        # Cancelled dates (YYYY-MM-DD). Dec 15, 2026 gives way to a special BUILD event that day.
        "skip": ["2026-12-15"],
        "rsvps": [
            ("RSVP for Jan 19", "https://buildowners.regfox.com/build-breakfast-independence", "2027-01-19"),
        ],
        "kind": "Breakfast",
        "city": "Independence",
        "h1": "Independence Business Networking Breakfast",
        "title": "Independence Business Networking Breakfast | BUILD",
        "desc": "A monthly breakfast for business owners and leaders in Independence and the south Cleveland suburbs. Third Tuesday, 8:00 to 9:30 AM, at Office Evolution.",
        "nth": 3, "weekday": 1, "hour": 8, "minute": 0,
        "when": "Third Tuesday of the month",
        "venue": OFFICE_EVOLUTION,
        "photo": "workshop.jpg",
        "intro": "A morning table just south of Cleveland for owners who are tired of carrying the business alone. Bring your hardest question and leave with people who can help.",
        "lat": 41.3820, "lon": -81.6395,
    },
    {
        "slug": "akron-lunch",
        # Cancelled dates (YYYY-MM-DD). Dec 15, 2026 gives way to a special BUILD event that day.
        "skip": ["2026-12-15"],
        "rsvps": [
            ("RSVP for Jan 19", "https://buildowners.regfox.com/build-akron-lunch", "2027-01-19"),
        ],
        "kind": "Lunch",
        "city": "Akron",
        "h1": "Akron Business Networking Lunch",
        "title": "Akron Business Networking Lunch | BUILD",
        "desc": "A monthly lunch for Akron business owners and leaders who cannot do mornings. Third Tuesday, 11:30 AM to 1:00 PM, at Akron Family Restaurant.",
        "nth": 3, "weekday": 1, "hour": 11, "minute": 30,
        "when": "Third Tuesday of the month",
        "venue": AFF,
        "photo": "lunch.jpg",
        "intro": "The same BUILD table, at midday, for Akron owners whose mornings belong to the job site, the shop floor, or the kids. Same format, same honesty, a lunch menu.",
        "lat": 41.0814, "lon": -81.5190,
    },
]


def clock(d):
    return f"{d.hour % 12 or 12}:{d.minute:02d}"


def time_range(room):
    """'8:00 to 9:30 AM', or '11:30 AM to 1:00 PM' when the room crosses noon."""
    start = dt.datetime(2000, 1, 1, room["hour"], room["minute"])
    end = start + DURATION
    ap = lambda d: "AM" if d.hour < 12 else "PM"
    if ap(start) == ap(end):
        return f"{clock(start)} to {clock(end)} {ap(end)}"
    return f"{clock(start)} {ap(start)} to {clock(end)} {ap(end)}"


def nth_weekday(year, month, nth, weekday):
    days = [d for d in calendar.Calendar().itermonthdates(year, month)
            if d.month == month and d.weekday() == weekday]
    return days[nth - 1]


def upcoming(room, start, months):
    out, y, m = [], start.year, start.month
    while len(out) < months:
        d = nth_weekday(y, m, room["nth"], room["weekday"])
        when = dt.datetime(d.year, d.month, d.day, room["hour"], room["minute"], tzinfo=TZ)
        # A date drops off once that day's meeting has ended.
        if d >= start and when + DURATION > dt.datetime.now(TZ) and d.isoformat() not in room.get("skip", []):
            out.append(when)
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def address_line(v):
    return f'{v["street"]}, {v["city"]}, OH {v["zip"]}'


def place(v):
    return {
        "@type": "Place",
        "name": v["name"],
        "address": {
            "@type": "PostalAddress",
            "streetAddress": v["street"],
            "addressLocality": v["city"],
            "addressRegion": "OH",
            "postalCode": v["zip"],
            "addressCountry": "US",
        },
    }


def maps_link(v):
    q = f'{v["name"]}, {address_line(v)}'
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(q)


def shared_chrome():
    idx = (ROOT / "index.html").read_text()
    nav = re.search(r'<nav class="nav".*?</nav>', idx, re.S).group(0)
    foot = re.search(r'<div class="stripes".*?</footer>', idx, re.S).group(0)
    fix = lambda s: s.replace('href="#', 'href="/#')
    return fix(nav), fix(foot)


FAQ_ROOM = [
    ("Who can come?",
     "Business owners and business leaders. You do not need to be a member, and you do not need to be invited. RSVP on Eventbrite so the room knows to expect you."),
    ("What happens at the table?",
     "Everyone introduces themselves with four quick answers: name, business, what you sell, and what you are looking for today. Then one real question goes in the middle of the table and the owners work it out together. It ends with a nugget round where everyone shares one takeaway or one offer to help."),
    ("Can I bring someone?",
     "Yes, please do. Every room asks members to bring another owner next time. The room works better when it grows."),
    ("What does it cost?",
     'Each room is listed on <a href="' + EVENTBRITE + '">Eventbrite</a>, and the current ticket details are shown there.'),
]


def room_page(room, nav, foot, others):
    v = room["venue"]
    dates = upcoming(room, dt.date.today(), MONTHS_AHEAD)
    url = f'{SITE}/{room["slug"]}/'
    events = [{
        "@context": "https://schema.org",
        "@type": "Event",
        "name": f'BUILD {room["kind"]} {room["city"]}',
        "description": room["desc"],
        "startDate": d.isoformat(),
        "endDate": (d + DURATION).isoformat(),
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "location": place(v),
        "image": [f'{SITE}/assets/{room["photo"]}'],
        "organizer": ORG,
        "url": url,
    } for d in dates]
    crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "BUILD", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Locations", "item": SITE + "/#locations"},
            {"@type": "ListItem", "position": 3, "name": room["h1"], "item": url},
        ],
    }
    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": re.sub("<[^>]+>", "", a)}}
                       for q, a in FAQ_ROOM],
    }
    ld = "\n".join(
        f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>'
        for x in [*events, crumbs, faq_ld])
    phone = (f'<p class="sub"><a href="tel:+1{v["phone"].replace("-", "")}">{v["phone"]}</a></p>'
             if v["phone"] else "")
    static_dates = "".join(f"<li>{d.strftime('%A, %B')} {d.day}, {d.year}</li>" for d in dates[:3])
    others_html = "".join(f'''
      <a href="/{o["slug"]}/">
        <span class="label">{o["kind"]}</span>
        <h3>{o["city"]}</h3>
        <p>{o["when"]} · <span class="nowrap">{o["time"]}</span><br>{o["venue"]["name"]}</p>
      </a>''' for o in others)
    faq_html = "".join(f"""
      <details><summary>{q}</summary><p>{a}</p></details>""" for q, a in FAQ_ROOM)

    upcoming_skips = [dt.date.fromisoformat(x) for x in room.get("skip", []) if dt.date.fromisoformat(x) >= dt.date.today()]
    skip_note = "".join(
        f'<p class="datenote" style="color:var(--gold)">No meeting on {d.strftime("%A, %B")} {d.day}, {d.year}.</p>\n    '
        for d in upcoming_skips)
    rsvp_html = "\n        ".join(
        f'<a class="btn" href="{html.escape(u)}" data-until="{until}" target="_blank" rel="noopener">{html.escape(label)}</a>'
        for label, u, until in room.get("rsvps", [])
    ) or f'<a class="btn" href="{EVENTBRITE}" target="_blank" rel="noopener">RSVP on Eventbrite</a>'
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{room["title"]}</title>
<meta name="description" content="{html.escape(room["desc"])}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:title" content="{html.escape(room["title"])}">
<meta property="og:description" content="{html.escape(room["desc"])}">
<meta property="og:image" content="{SITE}/assets/{room["photo"]}">
<meta property="og:url" content="{url}">
<meta name="theme-color" content="#231F20">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preload" href="/assets/montserrat.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/site.css">
{ld}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>

{nav}

<header class="roomhero">
  <div class="wrap">
    <div>
      <p class="crumbs"><a href="/">BUILD</a> &rsaquo; <a href="/#locations">Locations</a> &rsaquo; {room["city"]} {room["kind"]}</p>
      <p class="eyebrow">BUILD {room["kind"]} · {room["city"]}, Ohio</p>
      <h1>{room["h1"]}</h1>
      <p class="lead">{room["intro"]}</p>
      <div class="cta">
        <span class="rsvps">{rsvp_html}</span>
        <a class="btn ghost" href="{maps_link(v)}">Get directions</a>
      </div>
    </div>
    <img class="rphoto" src="/assets/{room["photo"]}" alt="Business owners at a BUILD room" width="800" height="600">
  </div>
</header>

<main id="main">

<section class="sec" style="padding-bottom:0">
  <div class="wrap">
    <div class="facts">
      <div class="fact">
        <span class="label">When</span>
        <p>{room["when"]}</p>
        <p class="sub">{room["time"]}</p>
      </div>
      <div class="fact">
        <span class="label">Where</span>
        <p>{v["name"]}</p>
        <p class="sub">{address_line(v)}</p>
        {phone}
      </div>
      <div class="fact">
        <span class="label">Next dates</span>
        <ul class="nextdates" id="nextDates" data-nth="{room["nth"]}" data-weekday="{room["weekday"]}" data-skip="{" ".join(room.get("skip", []))}" data-end-min="{room["hour"] * 60 + room["minute"] + int(DURATION.total_seconds() // 60)}">{static_dates}</ul>
      </div>
      <div class="fact">
        <span class="label">Who it's for</span>
        <p>Business owners and business leaders</p>
        <p class="sub">No membership needed to attend.</p>
      </div>
    </div>
    {skip_note}<p class="datenote">Dates follow the regular schedule. Holidays and changes are posted on <a href="{EVENTBRITE}" style="color:var(--gold)">Eventbrite</a>, so check there before you go.</p>
  </div>
</section>

<section class="sec">
  <div class="wrap">
    <div class="sechead">
      <div>
        <p class="eyebrow">What to expect</p>
        <h2 class="h2">Every BUILD room runs the same way.</h2>
      </div>
      <p class="lead">You are not there to hear a speaker. You are there to hear the room, and for the room to hear you.</p>
    </div>
    <div class="moves">
      <div class="move">
        <span class="label">First</span>
        <h3>Around the table</h3>
        <ol>
          <li>Your name</li>
          <li>The business you own</li>
          <li>The main thing you sell</li>
          <li>What you are looking for today</li>
        </ol>
      </div>
      <div class="move">
        <span class="label">Then</span>
        <h3>One real question</h3>
        <p>One question goes in the middle of the table, like <em>&ldquo;If you disappeared for thirty days, what would break first?&rdquo;</em> Then the room hears from the owners who have already solved it.</p>
      </div>
      <div class="move">
        <span class="label">Last</span>
        <h3>The nugget round</h3>
        <p>Everyone speaks before anyone leaves: one thing you will try, or one thing you can help with. The facilitator sends those introductions within a day.</p>
      </div>
    </div>
  </div>
</section>

<section class="sec" style="background:var(--ink-2)">
  <div class="wrap split">
    <div>
      <p class="eyebrow">Why owners come back</p>
      <h2 class="h2">Nobody builds it alone.</h2>
      <p>Most business owners spend the week alone in their own head. Not with a spouse, not with an employee, not with a vendor. A BUILD room is a table of people who have been there.</p>
      <p>BUILD exists to help business owners grow stronger businesses and stronger leaders through community, accountability, education, and strategic relationships.</p>
    </div>
    <ul class="ticks">
      <li>Peers who run businesses, not a sales pitch</li>
      <li>One honest question instead of a lecture</li>
      <li>Every person gets heard, every time</li>
      <li>Real introductions sent after the room</li>
      <li>Same day and time every month, so it fits your calendar</li>
    </ul>
  </div>
</section>

<section class="sec">
  <div class="wrap">
    <p class="eyebrow">Questions</p>
    <h2 class="h2">Before your first visit</h2>
    <div class="faq">{faq_html}
    </div>
  </div>
</section>

<section class="sec" style="background:var(--ink-2)">
  <div class="wrap">
    <p class="eyebrow">Other BUILD rooms</p>
    <h2 class="h2">Can't make this one?</h2>
    <div class="morerooms">{others_html}
      <a href="/#locations">
        <span class="label">More</span>
        <h3>All locations</h3>
        <p>See every room, including the ones coming soon.</p>
      </a>
    </div>
  </div>
</section>

</main>

{foot}

<script>
(function(){{
  var d = new Date(), today = d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0');
  document.querySelectorAll('[data-until]').forEach(function(a){{ if(a.getAttribute('data-until') < today) a.remove(); }});
  document.querySelectorAll('.rsvps').forEach(function(box){{ if(!box.querySelector('a')) box.innerHTML = '<a class="btn" href="https://www.eventbrite.com/o/120744060089" target="_blank" rel="noopener">RSVP on Eventbrite</a>'; }});
}})();
(function(){{
  var ul = document.getElementById('nextDates');
  if(!ul) return;
  var nth = +ul.getAttribute('data-nth'), wd = +ul.getAttribute('data-weekday');
  var skip = (ul.getAttribute('data-skip') || '').split(' ');
  var iso = function(d){{ return d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0'); }};
  var jsDay = (wd + 1) % 7;
  var endMin = +(ul.getAttribute('data-end-min') || 0);
  var clock = new Date();
  var now = new Date(); now.setHours(0,0,0,0);
  var out = [], y = now.getFullYear(), m = now.getMonth();
  while(out.length < 3){{
    var d = new Date(y, m, 1), count = 0;
    while(d.getMonth() === m){{
      if(d.getDay() === jsDay && ++count === nth) break;
      d.setDate(d.getDate() + 1);
    }}
    var ended = new Date(d.getTime() + endMin * 60000) <= clock;
    if(d >= now && !ended && skip.indexOf(iso(d)) < 0) out.push(d);
    if(++m > 11){{ m = 0; y++; }}
  }}
  ul.innerHTML = out.map(function(d){{
    return '<li>' + d.toLocaleDateString('en-US', {{weekday:'long', month:'long', day:'numeric', year:'numeric'}}) + '</li>';
  }}).join('');
}})();
</script>
</body>
</html>
'''


# One-off BUILD events. Each gets its own page at /<slug>/ and stays in the sitemap through its date.
# Facts match maplecreekadvisors.com/holiday-party/ (Matt, 2026-11-28). Keep the two pages in sync.
COMMONS = {
    "name": "The Business Commons of Cuyahoga Falls",
    "note": "A co-working space owned and operated by the Greater Akron Chamber, at the corner of Front Street and Stow Avenue",
    "street": "111 Stow Ave, Suite 200",
    "city": "Cuyahoga Falls",
    "zip": "44221",
}

HOLIDAY = {
    "slug": "holiday-party",
    "until": "2026-12-17",
    "title": "BUILD Holiday Party, December 17 in Cuyahoga Falls | BUILD",
    "desc": "A free holiday party for the BUILD community, co-hosted with Maple Creek Advisors. Thursday, December 17, 4:00 to 7:00 PM, at The Commons in Cuyahoga Falls.",
    "name": "BUILD Holiday Party",
    "start": dt.datetime(2026, 12, 17, 16, 0, tzinfo=TZ),
    "end": dt.datetime(2026, 12, 17, 19, 0, tzinfo=TZ),
    "rsvp_by": "December 14",
    "rsvp_url": "https://buildowners.regfox.com/holiday-party-2026",
    "venue": COMMONS,
}

MAILTO = "mailto:josh@maplecreekadvisors.com?cc=matt@maplecreekadvisors.com&subject="


def ics(ev, url):
    f = lambda d: d.strftime("%Y%m%dT%H%M%S")
    v = ev["venue"]
    loc = f'{v["name"]}\\, {v["street"]}\\, {v["city"]}\\, OH'
    return "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//BUILD//Events//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        "BEGIN:VTIMEZONE", "TZID:America/New_York",
        "BEGIN:STANDARD", "DTSTART:19701101T020000", "RRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU",
        "TZOFFSETFROM:-0400", "TZOFFSETTO:-0500", "TZNAME:EST", "END:STANDARD",
        "BEGIN:DAYLIGHT", "DTSTART:19700308T020000", "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU",
        "TZOFFSETFROM:-0500", "TZOFFSETTO:-0400", "TZNAME:EDT", "END:DAYLIGHT",
        "END:VTIMEZONE", "BEGIN:VEVENT",
        f'UID:{ev["slug"]}-{ev["start"]:%Y%m%d}@buildowners.com',
        "DTSTAMP:20261128T120000Z",
        f'DTSTART;TZID=America/New_York:{f(ev["start"])}',
        f'DTEND;TZID=America/New_York:{f(ev["end"])}',
        f'SUMMARY:{ev["name"]}',
        f"LOCATION:{loc}",
        f"DESCRIPTION:Holiday party for the BUILD community\\, co-hosted with Maple Creek Advisors. Details: {url}",
        f"URL:{url}",
        "END:VEVENT", "END:VCALENDAR", ""])


def holiday_page(ev, nav, foot):
    v = ev["venue"]
    url = f'{SITE}/{ev["slug"]}/'
    gcal = ("https://calendar.google.com/calendar/render?action=TEMPLATE&text=" + quote_plus(ev["name"])
            + f'&dates={ev["start"]:%Y%m%dT%H%M%S}/{ev["end"]:%Y%m%dT%H%M%S}&ctz=America/New_York'
            + "&location=" + quote_plus(f'{v["name"]}, {address_line(v)}')
            + "&details=" + quote_plus(f"Holiday party for the BUILD community, co-hosted with Maple Creek Advisors. Details: {url}"))
    rsvp = ev["rsvp_url"]
    sponsor = MAILTO + quote_plus("Holiday Party sponsorship").replace("+", "%20")
    event_ld = {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": ev["name"],
        "description": ev["desc"],
        "startDate": ev["start"].isoformat(),
        "endDate": ev["end"].isoformat(),
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "isAccessibleForFree": True,
        "location": place(v),
        "image": [f"{SITE}/assets/og-holiday-party.jpg"],
        "organizer": [ORG, {"@type": "Organization", "name": "Maple Creek Advisors", "url": "https://maplecreekadvisors.com/"}],
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD", "url": rsvp,
                   "availability": "https://schema.org/InStock", "validThrough": "2026-12-14T23:59:00-05:00"},
        "url": url,
    }
    crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "BUILD", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Holiday Party", "item": url},
        ],
    }
    ld = "\n".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in [event_ld, crumbs])
    t, d = html.escape(ev["title"]), html.escape(ev["desc"])
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{t}</title>
<meta name="description" content="{d}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:image" content="{SITE}/assets/og-holiday-party.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:url" content="{url}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#231F20">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preload" href="/assets/montserrat.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/site.css">
{ld}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>

{nav}

<header class="roomhero">
  <div class="wrap">
    <div>
      <p class="crumbs"><a href="/">BUILD</a> &rsaquo; Holiday Party</p>
      <p class="eyebrow">BUILD Holiday Party · Thursday, December 17</p>
      <h1>Celebrate the year with BUILD.</h1>
      <p class="lead">Business owners, leaders, and friends of BUILD: join us for an evening to celebrate the year together. Food, drinks, a few short words, and good company. Co-hosted with Maple Creek Advisors.</p>
      <p class="chipnote evbadge">Free · Please RSVP by {ev["rsvp_by"]}</p>
      <div class="cta" id="evcta">
        <a class="btn" href="{html.escape(rsvp)}" target="_blank" rel="noopener">RSVP</a>
        <a class="btn ghost" href="/{ev["slug"]}/build-holiday-party-2026-12-17.ics">Add to calendar</a>
        <a class="btn ghost" href="{html.escape(gcal)}" target="_blank" rel="noopener">Google Calendar</a>
      </div>
      <p class="evpast" id="evpast" hidden>This party has passed. Thank you to everyone who came. <a href="/#locations">Find your next BUILD room.</a></p>
    </div>
    <img class="evlogo" src="/assets/build-holiday.svg" alt="BUILD logo, holiday edition: Holiday Party 2026" width="640" height="330">
  </div>
</header>

<main id="main">

<section class="sec" style="padding-bottom:0">
  <div class="wrap">
    <div class="facts">
      <div class="fact">
        <span class="label">When</span>
        <p>Thursday, December 17, 2026</p>
        <p class="sub">4:00 to 7:00 PM</p>
      </div>
      <div class="fact">
        <span class="label">Where</span>
        <p>{v["name"]}</p>
        <p class="sub">{v["street"]}, {v["city"]}, OH</p>
        <p class="sub"><a href="{html.escape(maps_link(v))}" style="color:var(--gold)">Get directions</a></p>
      </div>
      <div class="fact">
        <span class="label">Cost</span>
        <p>Free</p>
        <p class="sub">Please RSVP by {ev["rsvp_by"]}.</p>
      </div>
      <div class="fact">
        <span class="label">Hosts</span>
        <p>BUILD</p>
        <p class="sub">Co-hosted with Maple Creek Advisors</p>
      </div>
    </div>
    <p class="datenote">{v["note"]}. Parking and arrival details are sent after you RSVP. Dress: holiday business casual.</p>
  </div>
</section>

<section class="sec">
  <div class="wrap">
    <div class="sechead">
      <div>
        <p class="eyebrow">What to expect</p>
        <h2 class="h2">An easy evening with good people.</h2>
      </div>
      <p class="lead">No agenda to prepare for. Come as you are, bring a friend, and enjoy the season.</p>
    </div>
    <div class="moves">
      <div class="move">
        <span class="label">Eat</span>
        <h3>Food and beverages</h3>
        <p>Plenty to eat and drink through the evening.</p>
      </div>
      <div class="move">
        <span class="label">Celebrate</span>
        <h3>Short remarks</h3>
        <p>A few words to celebrate the year together.</p>
      </div>
      <div class="move">
        <span class="label">Connect</span>
        <h3>Holiday mingling</h3>
        <p>Relaxed, festive time with owners and leaders from across the region.</p>
      </div>
    </div>
  </div>
</section>

<section class="sec" style="background:var(--ink-2)">
  <div class="wrap split">
    <div>
      <p class="eyebrow">Who is invited</p>
      <h2 class="h2">New to BUILD? You are invited.</h2>
      <p>BUILD members, the people and companies we work with, and friends of BUILD and Maple Creek Advisors are all welcome.</p>
      <p>BUILD is where business owners come so they never build alone, with breakfasts, lunches, happy hours, and workshops across Northeast Ohio. This party is the easiest way to meet the community, so bring a fellow owner with you.</p>
      <p><a class="btn ghost" href="/#locations">Find a BUILD room near you</a></p>
    </div>
    <div>
      <p class="eyebrow">Featured sponsors</p>
      <h2 class="h2">Sponsor the evening.</h2>
      <p>We are inviting one or two businesses to be featured sponsors of the party. Interested? Let us know.</p>
      <p><a class="btn ghost" href="{html.escape(sponsor)}">Ask about sponsoring</a></p>
    </div>
  </div>
</section>

<section class="sec">
  <div class="wrap">
    <p class="eyebrow">RSVP</p>
    <h2 class="h2">Let us know you are coming.</h2>
    <p class="lead">RSVP online so we can plan food and drinks for you. Please RSVP by {ev["rsvp_by"]}. The form opens in a new tab.</p>
    <div class="cta" style="margin-top:24px;display:flex;gap:14px;flex-wrap:wrap" id="evcta2">
      <a class="btn" href="{html.escape(rsvp)}" target="_blank" rel="noopener">RSVP now</a>
    </div>
  </div>
</section>

</main>

{foot}

<script>
(function(){{
  var d = new Date(), today = d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0');
  if (today > '{ev["until"]}') {{
    ['evcta','evcta2'].forEach(function(id){{ var el = document.getElementById(id); if (el) el.remove(); }});
    var b = document.querySelector('.evbadge'); if (b) b.remove();
    var p = document.getElementById('evpast'); if (p) p.hidden = false;
  }}
}})();
</script>
</body>
</html>
'''


# BUILD Happy Hours (Matt, 2026-11-30). Free; registration encouraged. Add a RegFox URL to a date's
# "rsvp" when it exists; until then the page and homepage card say registration opens soon.
HIHO = {
    "name": "HiHo Brewing Co.",
    "street": "1707 Front Street",
    "city": "Cuyahoga Falls",
    "zip": "44221",
}

HAPPY = {
    "slug": "cuyahoga-falls-happy-hour",
    "title": "Cuyahoga Falls Business Happy Hour | BUILD",
    "desc": "BUILD Happy Hours for Northeast Ohio business owners and leaders at HiHo Brewing Co. on Front Street in Cuyahoga Falls. Wednesdays, 4:00 to 6:00 PM. Free to attend.",
    "venue": HIHO,
    "start": (16, 0),
    "end": (18, 0),
    "dates": [
        {"date": "2027-01-20", "rsvp": None},
        {"date": "2027-02-03", "rsvp": None},
        {"date": "2027-03-03", "rsvp": None},
        {"date": "2027-04-07", "rsvp": None},
    ],
    "lat": 41.1339, "lon": -81.4846,
}


def long_date(d):
    return f"{d.strftime('%A, %B')} {d.day}, {d.year}"


def happy_page(ev, nav, foot, rooms):
    v = ev["venue"]
    url = f'{SITE}/{ev["slug"]}/'
    days = [(dt.date.fromisoformat(x["date"]), x["rsvp"]) for x in ev["dates"]]
    sh, sm = ev["start"]; eh, em = ev["end"]
    events = [{
        "@context": "https://schema.org",
        "@type": "Event",
        "name": "BUILD Happy Hour Cuyahoga Falls",
        "description": ev["desc"],
        "startDate": dt.datetime(d.year, d.month, d.day, sh, sm, tzinfo=TZ).isoformat(),
        "endDate": dt.datetime(d.year, d.month, d.day, eh, em, tzinfo=TZ).isoformat(),
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "isAccessibleForFree": True,
        "location": place(v),
        "image": [f"{SITE}/assets/happy-hour.jpg"],
        "organizer": ORG,
        "url": url,
    } for d, _ in days]
    crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "BUILD", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Locations", "item": SITE + "/#locations"},
            {"@type": "ListItem", "position": 3, "name": "Cuyahoga Falls Happy Hour", "item": url},
        ],
    }
    ld = "\n".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in [*events, crumbs])
    t, dsc = html.escape(ev["title"]), html.escape(ev["desc"])
    li = "".join(
        f'<li data-until="{d.isoformat()}">{long_date(d)}'
        + (f' · <a href="{html.escape(r)}" style="color:var(--gold)">RSVP</a>' if r else "")
        + "</li>"
        for d, r in days)
    rsvp_btns = "".join(
        f'<a class="btn" href="{html.escape(r)}" data-until="{d.isoformat()}" target="_blank" rel="noopener">RSVP for {d.strftime("%b")} {d.day}</a>'
        for d, r in days if r)
    others = "".join(f"""
      <a href="/{o["slug"]}/">
        <span class="label">{o["kind"]}</span>
        <h3>{o["city"]}</h3>
        <p>{o["when"]} · <span class="nowrap">{o["time"]}</span><br>{o["venue"]["name"]}</p>
      </a>""" for o in rooms)
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{t}</title>
<meta name="description" content="{dsc}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{dsc}">
<meta property="og:image" content="{SITE}/assets/happy-hour.jpg">
<meta property="og:url" content="{url}">
<meta name="theme-color" content="#231F20">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preload" href="/assets/montserrat.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/site.css">
{ld}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>

{nav}

<header class="roomhero">
  <div class="wrap">
    <div>
      <p class="crumbs"><a href="/">BUILD</a> &rsaquo; <a href="/#locations">Locations</a> &rsaquo; Cuyahoga Falls Happy Hour</p>
      <p class="eyebrow">BUILD Happy Hour · Cuyahoga Falls, Ohio</p>
      <h1>Cuyahoga Falls Business Happy Hour</h1>
      <p class="lead">Pure networking after work with Northeast Ohio business owners and leaders, at HiHo Brewing Co. on Front Street. Free to attend. Registration is encouraged so we know to expect you.</p>
      <div class="cta">
        <span class="rsvps hh">{rsvp_btns}</span>
        <span class="btn soon hhsoon" aria-disabled="true">Registration opens soon</span>
        <a class="btn ghost" href="{html.escape(maps_link(v))}">Get directions</a>
      </div>
    </div>
    <img class="rphoto" src="/assets/happy-hour.jpg" alt="Business owners at a BUILD happy hour" width="800" height="600">
  </div>
</header>

<main id="main">

<section class="sec" style="padding-bottom:0">
  <div class="wrap">
    <div class="facts">
      <div class="fact">
        <span class="label">When</span>
        <p>Wednesdays</p>
        <p class="sub">4:00 to 6:00 PM</p>
      </div>
      <div class="fact">
        <span class="label">Where</span>
        <p>{v["name"]}</p>
        <p class="sub">{address_line(v)}</p>
      </div>
      <div class="fact">
        <span class="label">Dates</span>
        <ul class="nextdates" id="hhDates">{li}</ul>
      </div>
      <div class="fact">
        <span class="label">Cost</span>
        <p>Free</p>
        <p class="sub">Registration encouraged. Online registration opens soon.</p>
      </div>
    </div>
  </div>
</section>

<section class="sec" style="background:var(--ink-2)">
  <div class="wrap split">
    <div>
      <p class="eyebrow">Who it's for</p>
      <h2 class="h2">Business owners and leaders.</h2>
      <p>No membership needed. Come straight from work, meet other owners from across the region, and bring a fellow owner with you.</p>
    </div>
    <ul class="ticks">
      <li>Free to attend</li>
      <li>Wednesdays, 4:00 to 6:00 PM</li>
      <li>HiHo Brewing Co., 1707 Front Street, Cuyahoga Falls</li>
      <li>Registration encouraged</li>
    </ul>
  </div>
</section>

<section class="sec">
  <div class="wrap">
    <p class="eyebrow">BUILD rooms</p>
    <h2 class="h2">Want a seat at the table too?</h2>
    <div class="morerooms">{others}
      <a href="/#locations">
        <span class="label">More</span>
        <h3>All locations</h3>
        <p>See every room, including the ones coming soon.</p>
      </a>
    </div>
  </div>
</section>

</main>

{foot}

<script>
(function(){{
  var d = new Date(), today = d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0');
  document.querySelectorAll('[data-until]').forEach(function(a){{ if(a.getAttribute('data-until') < today) a.remove(); }});
  var ul = document.getElementById('hhDates');
  if (ul && !ul.querySelector('li')) ul.innerHTML = '<li>New dates coming soon.</li>';
  var box = document.querySelector('.rsvps.hh'), soon = document.querySelector('.hhsoon');
  if (box && box.querySelector('a') && soon) soon.remove();
}})();
</script>
</body>
</html>
'''


def sitemap():
    today = dt.date.today().isoformat()
    urls = [SITE + "/"] + [f'{SITE}/{r["slug"]}/' for r in ROOMS]
    if HOLIDAY["until"] >= today:
        urls.append(f'{SITE}/{HOLIDAY["slug"]}/')
    if HAPPY["dates"][-1]["date"] >= today:
        urls.append(f'{SITE}/{HAPPY["slug"]}/')
    body = "".join(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n")


def main():
    nav, foot = shared_chrome()
    for r in ROOMS:
        r["time"] = time_range(r)
    for r in ROOMS:
        others = [o for o in ROOMS if o is not r]
        out = ROOT / r["slug"] / "index.html"
        out.parent.mkdir(exist_ok=True)
        out.write_text(room_page(r, nav, foot, others))
        print("wrote", out.relative_to(ROOT))
    hp = ROOT / HOLIDAY["slug"]
    hp.mkdir(exist_ok=True)
    (hp / "index.html").write_text(holiday_page(HOLIDAY, nav, foot))
    (hp / "build-holiday-party-2026-12-17.ics").write_text(ics(HOLIDAY, f'{SITE}/{HOLIDAY["slug"]}/'), newline="")
    print("wrote", (hp / "index.html").relative_to(ROOT))
    hh = ROOT / HAPPY["slug"]
    hh.mkdir(exist_ok=True)
    (hh / "index.html").write_text(happy_page(HAPPY, nav, foot, ROOMS))
    print("wrote", (hh / "index.html").relative_to(ROOT))
    (ROOT / "sitemap.xml").write_text(sitemap())
    print("wrote sitemap.xml")


if __name__ == "__main__":
    main()
