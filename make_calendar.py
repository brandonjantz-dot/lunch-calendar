"""Build a subscribable calendar (lunch.ics) from a Nutrislice lunch menu."""
import datetime as dt
import json
import os
import urllib.request

# "district/school-name", kept in a GitHub secret so the public code doesn't name the school
district, school = os.environ["MENU_SOURCE"].strip().strip("/").split("/")
MENU_TYPE = "lunch"
WEEKS_BACK, WEEKS_AHEAD = 2, 8
SKIP_IN_TITLE = ("milk",)  # words to leave out of the event title


def fetch_week(day):
    url = (f"https://{district}.api.nutrislice.com/menu/api/weeks/school/{school}/"
           f"menu-type/{MENU_TYPE}/{day:%Y/%m/%d}/?format=json")
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def escape(text):
    for old, new in (("\\", "\\\\"), (";", "\\;"), (",", "\\,"), ("\n", "\\n")):
        text = text.replace(old, new)
    return text


def fold(line):
    """Calendar files limit lines to 75 bytes; continuation lines start with a space."""
    parts, current = [], ""
    for char in line:
        if len((current + char).encode()) > 75:
            parts.append(current)
            current = " "
        current += char
    return "\r\n".join(parts + [current])


def collect_menus(today):
    menus = {}
    for offset in range(-WEEKS_BACK, WEEKS_AHEAD + 1):
        for day in fetch_week(today + dt.timedelta(weeks=offset))["days"]:
            names = [(item.get("food") or {}).get("name", "").strip()
                     for item in day.get("menu_items") or []]
            names = list(dict.fromkeys(n for n in names if n))  # drop blanks and repeats
            if names:
                menus[day["date"]] = names
    return menus


def build_calendar(menus):
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//lunch-menu//EN",
             "X-WR-CALNAME:School Lunch"]
    for date, names in sorted(menus.items()):
        start = dt.date.fromisoformat(date)
        main = [n for n in names if not any(w in n.lower() for w in SKIP_IN_TITLE)]
        lines += ["BEGIN:VEVENT", f"UID:{date}@lunch-menu", f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
                  f"DTEND;VALUE=DATE:{start + dt.timedelta(days=1):%Y%m%d}",
                  "SUMMARY:" + escape("Lunch: " + ", ".join(main or names)),
                  "DESCRIPTION:" + escape("\n".join(names)),
                  "TRANSP:TRANSPARENT", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(line) for line in lines) + "\r\n"


if __name__ == "__main__":
    menus = collect_menus(dt.date.today())
    os.makedirs("public", exist_ok=True)
    with open("public/lunch.ics", "w", encoding="utf-8", newline="") as f:
        f.write(build_calendar(menus))
    print(f"Wrote {len(menus)} lunch days")
