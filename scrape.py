"""Download volleyball box scores from a Sidearm Sports athletics site and save them as CSV files.

Examples
    python scrape.py --schedule-url https://abbeyathletics.com/sports/mens-volleyball/schedule/2026
    python scrape.py --schedule-file saved_schedule.html --base-url https://abbeyathletics.com
    python scrape.py --reparse          # rebuild the CSVs from pages already downloaded

Be a polite visitor: the script checks robots.txt, waits between requests, and keeps every page it
downloads in data/raw so it never fetches the same page twice. Check the site's terms of use first.
"""
import argparse
import os
import sys
import time
from pathlib import Path
from urllib import robotparser
from urllib.parse import urlparse

import pandas as pd
import requests

from boxscore_parser import parse_box_score, parse_schedule

OUR_TEAM = "Belmont Abbey"


def user_agent():
    contact = os.environ.get("SCRAPER_CONTACT", "")
    agent = "volleyball-analytics-student-project/1.0"
    return f"{agent} ({contact})" if contact else agent


_robots_cache = {}


def allowed_by_robots(url):
    """True if robots.txt allows us to fetch this URL (or if robots.txt can't be read)."""
    parts = urlparse(url)
    root = f"{parts.scheme}://{parts.netloc}"
    if root not in _robots_cache:
        parser = robotparser.RobotFileParser()
        parser.set_url(root + "/robots.txt")
        try:
            parser.read()
        except OSError:
            parser = None
        _robots_cache[root] = parser
    parser = _robots_cache[root]
    return True if parser is None else parser.can_fetch(user_agent(), url)


def fetch(url, delay):
    if not allowed_by_robots(url):
        raise PermissionError(f"robots.txt does not allow fetching {url}")
    time.sleep(delay)
    response = requests.get(url, headers={"User-Agent": user_agent()}, timeout=30)
    response.raise_for_status()
    return response.text


def check_scores(parsed):
    """Return a warning if the play-by-play does not add up to the final set scores."""
    last = {}
    for rally in parsed["rallies"]:
        last[rally["set"]] = (rally["visitor_score"], rally["home_score"])
    match = parsed["match"]
    for row in parsed["sets"]:
        if row["side"] != "visitor":
            continue
        home_row = next(r for r in parsed["sets"] if r["set"] == row["set"] and r["side"] == "home")
        expected = (row["points"], home_row["points"])
        if last.get(row["set"]) != expected:
            return (f"match {match['match_id']} set {row['set']}: "
                    f"play-by-play ends {last.get(row['set'])}, final score {expected}")
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--schedule-url", action="append", default=[], help="season schedule page (repeat for more seasons)")
    parser.add_argument("--schedule-file", action="append", default=[], help="a saved schedule page (HTML file)")
    parser.add_argument("--base-url", default="https://abbeyathletics.com", help="site address for saved schedule files")
    parser.add_argument("--delay", type=float, default=3.0, help="seconds to wait before each download")
    parser.add_argument("--limit", type=int, help="only download this many box scores (for testing)")
    parser.add_argument("--reparse", action="store_true", help="skip downloading and parse data/raw only")
    parser.add_argument("--team", default=OUR_TEAM, help="your team's name as it appears on the site")
    parser.add_argument("--out", default="data", help="output folder")
    args = parser.parse_args()

    out = Path(args.out)
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)

    if not args.reparse:
        games = []
        for url in args.schedule_url:
            base = "{0.scheme}://{0.netloc}".format(urlparse(url))
            games += parse_schedule(fetch(url, 0), base)
        for path in args.schedule_file:
            games += parse_schedule(Path(path).read_text(encoding="utf-8", errors="ignore"), args.base_url)
        if not games:
            sys.exit("No completed matches found. Give --schedule-url or --schedule-file.")
        if args.limit:
            games = games[:args.limit]
        print(f"{len(games)} box scores listed")
        for index, game in enumerate(games, 1):
            target = raw / (game["boxscore_url"].rstrip("/").split("/")[-1] + ".html")
            if target.exists():
                continue
            print(f"[{index}/{len(games)}] downloading {game['boxscore_url']}")
            try:
                target.write_text(fetch(game["boxscore_url"], args.delay), encoding="utf-8")
            except (requests.RequestException, PermissionError) as error:
                print(f"  skipped: {error}")

    matches, sets, players, rallies, warnings = [], [], [], [], []
    for page in sorted(raw.glob("*.html")):
        try:
            parsed = parse_box_score(page.read_text(encoding="utf-8", errors="ignore"), args.team)
        except ValueError as error:
            warnings.append(f"{page.name}: {error}")
            continue
        if not parsed["rallies"]:
            warnings.append(f"{page.name}: no play-by-play on this page, so it is left out of the rally analysis")
        warning = check_scores(parsed)
        if warning:
            warnings.append(warning)
        matches.append(parsed["match"])
        sets += parsed["sets"]
        players += parsed["players"]
        rallies += parsed["rallies"]

    if not matches:
        sys.exit("Nothing to save. Is data/raw empty?")
    for name, rows in (("matches", matches), ("sets", sets), ("players", players), ("rallies", rallies)):
        pd.DataFrame(rows).to_csv(out / f"{name}.csv", index=False)
    unknown = sum(1 for r in rallies if r["category"] == "other")
    print(f"Saved {len(matches)} matches, {len(sets) // 2} sets, {len(rallies)} rallies to {out}/")
    if unknown:
        print(f"Note: {unknown} plays had an unrecognised description (category 'other'). Check rallies.csv.")
    for warning in warnings:
        print("Warning:", warning)


if __name__ == "__main__":
    main()
