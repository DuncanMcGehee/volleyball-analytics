import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd

import analysis
from boxscore_parser import parse_box_score
from make_fixture import box_score_html


def _fixture_frames():
    parsed = parse_box_score(box_score_html(), our_team="Home U")
    return pd.DataFrame(parsed["sets"]), pd.DataFrame(parsed["rallies"]).assign(match_id="999")


def test_longest_run():
    assert analysis.longest_run(["A", "A", "B", "A", "A", "A", "B"], "A") == 3
    assert analysis.longest_run([], "A") == 0


def test_set_counts_from_our_point_of_view():
    sets, rallies = _fixture_frames()
    sets["match_id"] = "999"
    counts = analysis.build_set_counts(rallies, sets, "Home U")
    row = counts.iloc[0]
    assert row["points"] == 3 and row["opp_points"] == 3
    assert (row["aces"], row["opp_aces"]) == (0, 1)
    assert (row["kills"], row["opp_kills"]) == (1, 0)
    assert (row["attack_errors"], row["opp_attack_errors"]) == (1, 1)
    assert (row["stuff_blocks"], row["opp_stuff_blocks"]) == (1, 0)
    assert (row["service_errors"], row["opp_service_errors"]) == (1, 0)
    assert (row["other_errors"], row["opp_other_errors"]) == (0, 1)
    assert (row["serve_rallies"], row["receive_rallies"]) == (4, 2)
    assert (row["serve_won"], row["receive_won"]) == (2, 1)
    assert row["longest_run"] == 2


def test_correlation_detects_a_clear_link_and_ignores_noise():
    rng = np.random.default_rng(1)
    x = np.concatenate([rng.normal(1, 0.3, 30), rng.normal(0, 0.3, 30)])
    y = np.concatenate([np.ones(30), np.zeros(30)])
    r, low, high = analysis.bootstrap_r(x, y)
    assert r > 0.7 and low > 0.5
    noise = rng.normal(0, 1, 60)
    r, low, high = analysis.bootstrap_r(noise, y)
    assert low < 0 < high


def test_tiny_samples_get_no_interval():
    r, low, high = analysis.bootstrap_r([1, 2, 3, 4, 5], [0, 0, 1, 1, 1])
    assert not np.isnan(r) and np.isnan(low) and np.isnan(high)


def test_report_runs_on_synthetic_data():
    rng = np.random.default_rng(3)
    n = 40
    won = rng.integers(0, 2, n)
    df = pd.DataFrame({"won": won, "points": 20 + 5 * won, "opp_points": 22 - 2 * won})
    for column in analysis.METRICS:
        df[column] = rng.normal(0, 1, n) + (won if column == "hit_pct_diff" else 0)
    ranking = analysis.rank_metrics(df)
    assert ranking.iloc[0]["metric"] == "hit_pct_diff"
    text = analysis.format_report(df, ranking, None, "set", "Home U")
    assert "WHAT GOES WITH WINNING" in text and "Hitting %" in text
