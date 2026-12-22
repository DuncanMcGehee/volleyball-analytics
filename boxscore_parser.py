"""Parse Sidearm Sports volleyball pages (schedule and box score) into plain Python data.

Everything here works on HTML text only, so it can be tested without a network
connection. The scraper (scrape.py) handles downloading.
"""
import re
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

# A player name on these pages always looks like "Last, First".
NAME = r"[^,()\[\]]+?,\s*[^,()\[\]]+?"
SCORE_RE = re.compile(r"^(\d+)-(\d+)$")

# Column order of the full "Individual" table, after the "#", "Player" and "SP" cells.
PLAYER_COLUMNS = [
    "kills", "attack_errors", "attack_attempts", "hit_pct",
    "assists", "set_errors",
    "aces", "service_errors", "ace_error_ratio",
    "block_solo", "block_assist", "block_errors",
    "digs", "ball_handling_errors", "reception_errors", "points",
]


def _text(element):
    return element.get_text(" ", strip=True) if element else ""


def _number(value, default=0.0):
    """Convert text like '.214', '17.0' or '' to a float."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- schedule

def parse_schedule(html, base_url="https://abbeyathletics.com"):
    """Return one dict per completed match on a season schedule page."""
    soup = BeautifulSoup(html, "html.parser")
    games = []
    for item in soup.select("li.sidearm-schedule-game"):
        link = item.select_one(".sidearm-schedule-game-links-boxscore a")
        result = _text(item.select_one(".sidearm-schedule-game-result"))
        parsed = re.match(r"([WL]),\s*(\d+)-(\d+)", result)
        if not link or not parsed:
            continue  # canceled, upcoming, or no box score
        outcome, sets_won, sets_lost = parsed.groups()
        classes = item.get("class", [])
        games.append({
            "game_id": item.get("data-game-id"),
            "date_text": _text(item.select_one(".sidearm-schedule-game-opponent-date")),
            "site": "home" if "sidearm-schedule-home-game" in classes else "away",
            "opponent": _text(item.select_one(".sidearm-schedule-game-opponent-name")),
            "result": outcome,
            "sets_won": int(sets_won),
            "sets_lost": int(sets_lost),
            "boxscore_url": urljoin(base_url, link["href"]),
        })
    return games


# ---------------------------------------------------------------- box score

def _team_sides(soup):
    """Read the 'Team Score By Period' table. The first row is the visitor, the second is home."""
    table = next((t for t in soup.find_all("table")
                  if "Team Score By Period" in _text(t.find("caption"))), None)
    if table is None:
        raise ValueError("Box score has no 'Team Score By Period' table")
    rows = table.find("tbody").find_all("tr")
    if len(rows) != 2:
        raise ValueError("Expected two team rows in the score table")
    teams = {}
    for side, row in zip(("visitor", "home"), rows):
        cells = row.find_all("td")
        name = _text(cells[0].select_one(".hide-on-small-down"))
        abbr = _text(cells[0].select_one(".hide-on-medium"))
        scores = [int(c.get_text(strip=True)) for c in cells[1:] if c.get_text(strip=True).isdigit()]
        teams[side] = {
            "name": name or abbr,
            "abbr": abbr or name,
            "set_points": scores,
            "winner": row.select_one(".boxscore-winner") is not None,
        }
    return teams


def _side_for_label(label, teams):
    """Match a team label (full name or abbreviation) to 'visitor' or 'home'."""
    label = label.strip().lower()
    for side, team in teams.items():
        if label in (team["name"].lower(), team["abbr"].lower()):
            return side
    for side, team in teams.items():  # looser match, e.g. "Cataw" for "Catawba"
        if team["name"].lower().startswith(label) or label.startswith(team["name"].lower()):
            return side
    return None


def _match_info(soup):
    info_text = " ".join(_text(dl) for dl in soup.find_all("dl"))
    date = re.search(r"Date:\s*(\d{1,2}/\d{1,2}/\d{4})", info_text)
    site = re.search(r"Site:\s*(.*?)\s*(?:Attendance:|$)", info_text)
    canonical = soup.find("link", rel="canonical")
    url = canonical["href"] if canonical else ""
    match_id = re.search(r"/boxscore/(\d+)", url)
    return {
        "match_id": match_id.group(1) if match_id else None,
        "date": datetime.strptime(date.group(1), "%m/%d/%Y").date().isoformat() if date else None,
        "site": site.group(1) if site else None,
    }


def _set_stat_rows(soup, teams):
    """Per-set kills, errors, attempts and hitting percentage for each team."""
    table = next((t for t in soup.find_all("table")
                  if "Game Statistics By Set" in _text(t.find("caption"))), None)
    stats = {}
    if table is None:
        return stats
    rows = table.find_all("tr")
    header = [_text(c) for c in rows[0].find_all(["th", "td"])]
    # header looks like ['Set', first_team, second_team]
    order = [_side_for_label(label, teams) for label in header[1:3]]
    for row in rows:
        cells = [_text(c) for c in row.find_all(["th", "td"])]
        label = re.match(r"Set\s*#\s*(\d+)", cells[0]) if cells else None
        if not label or len(cells) < 9:
            continue
        values = cells[1:9]
        for index, side in enumerate(order):
            k, e, ta, pct = values[index * 4:index * 4 + 4]
            stats[(int(label.group(1)), side)] = {
                "kills": int(_number(k)), "attack_errors": int(_number(e)),
                "attack_attempts": int(_number(ta)), "hit_pct": _number(pct),
            }
    return stats


def _players(soup, teams, match_id):
    players = []
    for table in soup.find_all("table"):
        caption = _text(table.find("caption"))
        if not caption.endswith("- Individual"):
            continue
        header = " ".join(_text(c) for c in table.find_all("th"))
        if "Attack" not in header:  # skip the short duplicate table for small screens
            continue
        side = _side_for_label(caption.replace("- Individual", "").strip(), teams)
        for row in table.find_all("tr"):
            cells = [_text(c) for c in row.find_all("td")]
            if len(cells) != 3 + len(PLAYER_COLUMNS) or not cells[0]:
                continue  # header rows, the totals row
            number, name = cells[0], re.sub(r"^\S+\s+", "", cells[1])
            record = {"match_id": match_id, "team": teams[side]["name"] if side else caption,
                      "number": number, "player": name, "sets_played": int(_number(cells[2]))}
            for column, value in zip(PLAYER_COLUMNS, cells[3:]):
                if column == "ace_error_ratio":
                    record[column] = value
                else:
                    record[column] = _number(value)
            players.append(record)
    return players


def _classify_play(description):
    """Turn a play description into (server, category, details)."""
    server = None
    text = description.strip()
    bracket = re.match(r"\[(.+?)\]\s*(.*)", text)
    if bracket:
        server, text = bracket.group(1), bracket.group(2)
    details = {"attacker": None, "setter": None, "blockers": None}

    attacker = re.search(rf"(?:Kill|Attack error) by ({NAME})(?=\s*[(,.]|$)", text)
    setter = re.search(rf"\(from ({NAME})\)", text)
    blockers = re.search(r"\(block by ([^)]+)\)", text)
    details["attacker"] = attacker.group(1) if attacker else None
    details["setter"] = setter.group(1) if setter else None
    details["blockers"] = blockers.group(1) if blockers else None
    details["block_error"] = bool(re.search(r"block error by", text))

    if text.startswith("Service ace"):
        category = "ace"
    elif text.startswith("Service error"):
        category = "service_error"
    elif text.startswith("Kill"):
        category = "kill"
    elif text.startswith("Attack error"):
        category = "attack_error"
    elif text.startswith("Bad set") or text.startswith("Ball handling"):
        category = "ball_handling_error"
    elif text.startswith("Reception error"):
        category = "reception_error"
    elif "Sanction" in text:
        category = "sanction"
    else:
        category = "other"
    return server, category, details


def _rallies(soup, teams, match_id):
    rallies = []
    for table in soup.find_all("table"):
        caption = _text(table.find("caption"))
        set_match = re.match(r"Set\s*#\s*(\d+)\s*Plays", caption)
        if not set_match:
            continue
        set_number = int(set_match.group(1))
        previous = (0, 0)
        rally_number = 0
        for row in table.find_all("tr"):
            cells = [_text(c) for c in row.find_all("td")]
            if len(cells) < 4 or not SCORE_RE.match(cells[1]):
                continue  # substitutions and other non-scoring rows
            visitor_score, home_score = (int(x) for x in cells[1].split("-"))
            serving_side = _side_for_label(cells[0], teams)
            if visitor_score == previous[0] + 1 and home_score == previous[1]:
                winner = "visitor"
            elif home_score == previous[1] + 1 and visitor_score == previous[0]:
                winner = "home"
            else:
                winner = None  # the score jumped, so the data is incomplete here
            previous = (visitor_score, home_score)
            rally_number += 1
            server, category, details = _classify_play(cells[3])
            rallies.append({
                "match_id": match_id, "set": set_number, "rally": rally_number,
                "serving_side": serving_side, "winner_side": winner,
                "visitor_score": visitor_score, "home_score": home_score,
                "server": server, "category": category,
                "attacker": details["attacker"], "setter": details["setter"],
                "blockers": details["blockers"], "block_error": details["block_error"],
                "description": cells[3],
            })
    return rallies


def parse_box_score(html, our_team="Belmont Abbey"):
    """Parse one box score page.

    Returns a dict with: match (one dict), sets (list), players (list), rallies (list).
    `our_team` is used to work out which side is us and to describe results from our view.
    """
    soup = BeautifulSoup(html, "html.parser")
    info = _match_info(soup)
    teams = _team_sides(soup)
    our_side = _side_for_label(our_team, teams)
    if our_side is None:
        raise ValueError(f"{our_team!r} was not found in this box score")
    their_side = "home" if our_side == "visitor" else "visitor"

    set_stats = _set_stat_rows(soup, teams)
    sets = []
    set_count = max(len(teams["visitor"]["set_points"]), len(teams["home"]["set_points"]))
    for index in range(set_count):
        points = {s: teams[s]["set_points"][index] for s in ("visitor", "home")}
        for side in ("visitor", "home"):
            other = "home" if side == "visitor" else "visitor"
            record = {
                "match_id": info["match_id"], "set": index + 1,
                "team": teams[side]["name"], "side": side,
                "points": points[side], "opponent_points": points[other],
                "won": int(points[side] > points[other]),
            }
            record.update(set_stats.get((index + 1, side), {}))
            sets.append(record)

    sets_won = sum(1 for s in sets if s["side"] == our_side and s["won"])
    sets_lost = sum(1 for s in sets if s["side"] == our_side and not s["won"])
    match = {
        **info,
        "visitor": teams["visitor"]["name"], "home": teams["home"]["name"],
        "our_side": our_side, "opponent": teams[their_side]["name"],
        "result": "W" if sets_won > sets_lost else "L",
        "sets_won": sets_won, "sets_lost": sets_lost,
    }

    rallies = _rallies(soup, teams, info["match_id"])
    for rally in rallies:
        for key in ("serving_side", "winner_side"):
            side = rally.pop(key)
            rally[key.replace("_side", "_team")] = teams[side]["name"] if side else None
    return {"match": match, "sets": sets,
            "players": _players(soup, teams, info["match_id"]), "rallies": rallies}
