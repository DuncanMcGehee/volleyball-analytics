import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

from boxscore_parser import _classify_play, parse_box_score, parse_schedule
from make_fixture import box_score_html

SCHEDULE = """
<ul><li class="sidearm-schedule-game sidearm-schedule-home-game" data-game-id="1">
<div class="sidearm-schedule-game-opponent-date"><span>Jan 15 (Thu)</span></div>
<div class="sidearm-schedule-game-opponent-name"><a>Catawba</a></div>
<div class="sidearm-schedule-game-result"><span>W,</span><span>3-2</span></div>
<ul><li class="sidearm-schedule-game-links-boxscore"><a href="/stats/boxscore/1">Box Score</a></li></ul></li>
<li class="sidearm-schedule-game" data-game-id="2">
<div class="sidearm-schedule-game-opponent-name"><a>Canceled U</a></div>
<div class="sidearm-schedule-game-result"><span>Canceled</span></div></li></ul>
"""


def test_schedule_keeps_only_completed_matches():
    games = parse_schedule(SCHEDULE, "https://example.com")
    assert len(games) == 1
    assert games[0]["opponent"] == "Catawba"
    assert (games[0]["result"], games[0]["sets_won"], games[0]["sets_lost"]) == ("W", 3, 2)
    assert games[0]["boxscore_url"] == "https://example.com/stats/boxscore/1"


@pytest.mark.parametrize("text, category, attacker", [
    ("[Vee, Sam] Service ace (Team).", "ace", None),
    ("[Vee, Sam] Service error.", "service_error", None),
    ("[Vee, Sam] Kill by Hank, Ray (from Hall, Lee).", "kill", "Hank, Ray"),
    ("[Vee, Sam] Kill by Hank, Ray (from Hall, Lee), block error by Pat, Jo.", "kill", "Hank, Ray"),
    ("[Vee, Sam] Attack error by Hank, Ray (block by Hall, Lee; Pat, Jo).", "attack_error", "Hank, Ray"),
    ("[Vee, Sam] Bad set by Hall, Lee.", "ball_handling_error", None),
    ("[Coach] Sanction (Home U)", "sanction", None),
    ("Something new nobody has seen.", "other", None),
])
def test_play_classification(text, category, attacker):
    _, found, details = _classify_play(text)
    assert found == category
    assert details["attacker"] == attacker


def test_block_details_are_captured():
    _, _, details = _classify_play("[Vee, Sam] Attack error by Hank, Ray (block by Hall, Lee; Pat, Jo).")
    assert details["blockers"] == "Hall, Lee; Pat, Jo"


def test_box_score_basics():
    parsed = parse_box_score(box_score_html(), our_team="Home U")
    match = parsed["match"]
    assert match["match_id"] == "999"
    assert match["date"] == "2026-02-03"
    assert match["opponent"] == "Visitors"
    assert match["our_side"] == "home"


def test_rally_winners_come_from_the_score():
    rallies = parse_box_score(box_score_html(), our_team="Home U")["rallies"]
    assert len(rallies) == 6  # the substitution row is skipped
    assert [r["winner_team"] for r in rallies] == [
        "Visitors", "Home U", "Visitors", "Home U", "Home U", "Visitors"]
    assert rallies[0]["serving_team"] == "Visitors"
    assert rallies[-1]["visitor_score"] == 3 and rallies[-1]["home_score"] == 3


def test_set_stats_and_players():
    parsed = parse_box_score(box_score_html(), our_team="Home U")
    home = next(s for s in parsed["sets"] if s["team"] == "Home U")
    assert (home["kills"], home["attack_errors"], home["attack_attempts"]) == (0, 2, 5)
    player = parsed["players"][0]
    assert player["player"] == "Hank, Ray" and player["kills"] == 5 and player["hit_pct"] == 0.333


def test_unknown_team_is_an_error():
    with pytest.raises(ValueError):
        parse_box_score(box_score_html(), our_team="Nobody State")
