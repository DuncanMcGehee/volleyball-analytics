"""What goes with winning a set? Reads the CSV files made by scrape.py and prints a report.

    python analysis.py                      # report in the terminal
    python analysis.py --level match        # compare whole matches instead of sets
    python analysis.py --plots output       # also save PNG charts

The report shows association, not cause: with one team's season the sample is small, so every
number comes with a confidence interval and a warning when the sample is thin.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

OUR_TEAM = "Belmont Abbey"

# metric: (label, True if a higher value is better for us)
METRICS = {
    "hit_pct_diff": ("Hitting % advantage (us - them)", True),
    "sideout_pct": ("Side-out % (we win when receiving)", True),
    "serve_win_pct": ("Serve points won % (we win when serving)", True),
    "aces_diff": ("Aces advantage", True),
    "stuff_blocks_diff": ("Block points advantage", True),
    "own_service_errors": ("Our service errors", False),
    "own_attack_errors": ("Our attack errors", False),
    "own_errors_total": ("Our total errors", False),
    "longest_run": ("Our longest scoring run", True),
}

COUNT_COLUMNS = [
    "points", "opp_points", "serve_rallies", "serve_won", "receive_rallies", "receive_won",
    "aces", "opp_aces", "service_errors", "opp_service_errors", "kills", "opp_kills",
    "attack_errors", "opp_attack_errors", "stuff_blocks", "opp_stuff_blocks",
    "other_errors", "opp_other_errors", "hit_k", "hit_e", "hit_ta", "opp_hit_k", "opp_hit_e", "opp_hit_ta",
]

OTHER_ERROR_CATEGORIES = ["ball_handling_error", "reception_error", "sanction"]
MIN_FOR_INTERVAL = 10  # fewer rows than this and the report shows no interval


def load_data(folder):
    folder = Path(folder)
    try:
        return tuple(pd.read_csv(folder / f"{name}.csv", dtype={"match_id": str})
                     for name in ("matches", "sets", "rallies"))
    except FileNotFoundError as error:
        raise SystemExit(f"{error.filename} not found. Run scrape.py first.")


def longest_run(winners, team):
    best = run = 0
    for winner in winners:
        run = run + 1 if winner == team else 0
        best = max(best, run)
    return best


def build_set_counts(rallies, sets, team=OUR_TEAM):
    """One row per set, counting everything from our team's point of view."""
    rows = []
    for (match_id, set_no), group in rallies.groupby(["match_id", "set"]):
        us = group["winner_team"] == team
        them = group["winner_team"].notna() & ~us
        served = group["serving_team"] == team
        blocked = group["blockers"].notna()
        cat = group["category"]
        both = sets[(sets["match_id"] == match_id) & (sets["set"] == set_no)]
        mine = both[both["team"] == team].iloc[0]
        theirs = both[both["team"] != team].iloc[0]
        rows.append({
            "match_id": match_id, "set": set_no, "won": int(mine["won"]),
            "points": int(us.sum()), "opp_points": int(them.sum()),
            "serve_rallies": int(served.sum()), "serve_won": int((served & us).sum()),
            "receive_rallies": int((~served).sum()), "receive_won": int((~served & us).sum()),
            "aces": int(((cat == "ace") & us).sum()), "opp_aces": int(((cat == "ace") & them).sum()),
            "service_errors": int(((cat == "service_error") & them).sum()),
            "opp_service_errors": int(((cat == "service_error") & us).sum()),
            "kills": int(((cat == "kill") & us).sum()), "opp_kills": int(((cat == "kill") & them).sum()),
            "attack_errors": int(((cat == "attack_error") & them).sum()),
            "opp_attack_errors": int(((cat == "attack_error") & us).sum()),
            "stuff_blocks": int(((cat == "attack_error") & blocked & us).sum()),
            "opp_stuff_blocks": int(((cat == "attack_error") & blocked & them).sum()),
            "other_errors": int((cat.isin(OTHER_ERROR_CATEGORIES) & them).sum()),
            "opp_other_errors": int((cat.isin(OTHER_ERROR_CATEGORIES) & us).sum()),
            "hit_k": mine.get("kills", 0), "hit_e": mine.get("attack_errors", 0),
            "hit_ta": mine.get("attack_attempts", 0),
            "opp_hit_k": theirs.get("kills", 0), "opp_hit_e": theirs.get("attack_errors", 0),
            "opp_hit_ta": theirs.get("attack_attempts", 0),
            "longest_run": longest_run(group["winner_team"], team),
        })
    return pd.DataFrame(rows)


def add_metrics(counts):
    """Turn raw counts into the rates and differences used in the report."""
    df = counts.copy()

    def ratio(numerator, denominator):
        return (numerator / denominator.replace(0, np.nan)).astype(float)

    df["hit_pct"] = ratio(df["hit_k"] - df["hit_e"], df["hit_ta"])
    df["opp_hit_pct"] = ratio(df["opp_hit_k"] - df["opp_hit_e"], df["opp_hit_ta"])
    df["hit_pct_diff"] = df["hit_pct"] - df["opp_hit_pct"]
    df["sideout_pct"] = ratio(df["receive_won"], df["receive_rallies"])
    df["serve_win_pct"] = ratio(df["serve_won"], df["serve_rallies"])
    df["aces_diff"] = df["aces"] - df["opp_aces"]
    df["stuff_blocks_diff"] = df["stuff_blocks"] - df["opp_stuff_blocks"]
    df["own_service_errors"] = df["service_errors"]
    df["own_attack_errors"] = df["attack_errors"]
    df["own_errors_total"] = df["service_errors"] + df["attack_errors"] + df["other_errors"]
    return df


def aggregate_to_matches(set_counts):
    """Add up the sets of each match. The run length is the best of any set."""
    sums = {c: "sum" for c in COUNT_COLUMNS}
    grouped = set_counts.groupby("match_id").agg({**sums, "longest_run": "max", "won": "sum", "set": "count"})
    grouped["won"] = (grouped["won"] > grouped["set"] - grouped["won"]).astype(int)
    return grouped.reset_index()


def bootstrap_r(x, y, rounds=2000, seed=7):
    """Pearson r plus a 95% bootstrap interval. Returns (r, low, high), or NaNs if it can't be worked out."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    keep = ~(np.isnan(x) | np.isnan(y))
    x, y = x[keep], y[keep]
    if len(x) < 4 or x.std() == 0 or y.std() == 0:
        return np.nan, np.nan, np.nan
    r = float(np.corrcoef(x, y)[0, 1])
    if len(x) < MIN_FOR_INTERVAL:
        return r, np.nan, np.nan  # an interval from a handful of rows would mislead
    rng = np.random.default_rng(seed)
    samples = []
    for _ in range(rounds):
        idx = rng.integers(0, len(x), len(x))
        if x[idx].std() == 0 or y[idx].std() == 0:
            continue
        samples.append(np.corrcoef(x[idx], y[idx])[0, 1])
    if len(samples) < rounds // 2:
        return r, np.nan, np.nan
    low, high = np.percentile(samples, [2.5, 97.5])
    return r, float(low), float(high)


def rank_metrics(df):
    """Rank each metric by how strongly it goes with winning."""
    rows = []
    won, lost = df[df["won"] == 1], df[df["won"] == 0]
    for column, (label, _) in METRICS.items():
        r, low, high = bootstrap_r(df[column], df["won"])
        rows.append({
            "metric": column, "label": label,
            "avg_won": won[column].mean(), "avg_lost": lost[column].mean(),
            "r": r, "ci_low": low, "ci_high": high,
        })
    ranking = pd.DataFrame(rows)
    ranking["strength"] = ranking["r"].abs()
    return ranking.sort_values("strength", ascending=False, na_position="last").reset_index(drop=True)


def point_sources(rallies, sets, team=OUR_TEAM):
    """Where our points came from, per set, averaged over sets we won and sets we lost."""
    rows = []
    for (match_id, set_no), group in rallies.groupby(["match_id", "set"]):
        mine = group[group["winner_team"] == team]
        cat = mine["category"]
        blocked = mine["blockers"].notna()
        flag = sets[(sets["match_id"] == match_id) & (sets["set"] == set_no) & (sets["team"] == team)]["won"].iloc[0]
        rows.append({
            "won": int(flag), "Kills": int((cat == "kill").sum()), "Aces": int((cat == "ace").sum()),
            "Block pts": int(((cat == "attack_error") & blocked).sum()),
            "Opp atk err": int(((cat == "attack_error") & ~blocked).sum()),
            "Opp srv err": int((cat == "service_error").sum()),
            "Opp other": int(cat.isin(OTHER_ERROR_CATEGORIES).sum()),
        })
    return pd.DataFrame(rows).groupby("won").mean().round(1)


# ------------------------------------------------------------------ report

def bar(value, scale=1.0, width=20):
    """Text bar centred on zero: negative to the left, positive to the right."""
    if pd.isna(value):
        return " " * width + "|" + "n/a"
    cells = int(round(min(abs(value) / scale, 1) * width))
    left = "#" * cells if value < 0 else ""
    right = "#" * cells if value > 0 else ""
    return f"{left:>{width}}|{right:<{width}}"


def format_report(df, ranking, sources, level, team):
    unit = "sets" if level == "set" else "matches"
    n_won, n_lost = int(df["won"].sum()), int((1 - df["won"]).sum())
    lines = [
        "=" * 78,
        f"WHAT GOES WITH WINNING? {team} ({unit})",
        "=" * 78,
        f"{len(df)} {unit} analysed: {n_won} won, {n_lost} lost.",
    ]
    if min(n_won, n_lost) < 10:
        lines.append(f"WARNING: only {min(n_won, n_lost)} {unit} on the smaller side. "
                     "Treat these numbers as hints, not conclusions.")
    if sources is not None and level == "set":
        lines += ["", "Where our points came from (average per set)", "-" * 78]
        labels = {1: "Won sets", 0: "Lost sets"}
        lines.append(f"{'':<11}" + "".join(f"{c:>13}" for c in sources.columns))
        for flag in (1, 0):
            if flag in sources.index:
                lines.append(f"{labels[flag]:<11}" + "".join(f"{v:>13}" for v in sources.loc[flag]))
    lines += ["", "How strongly each measure goes with winning (correlation r, 95% interval)", "-" * 78,
              f"{'measure':<44}{'won':>7}{'lost':>7}{'r':>7}  interval"]
    for _, row in ranking.iterrows():
        interval = "n/a (too few rows)" if pd.isna(row["ci_low"]) else f"[{row['ci_low']:+.2f}, {row['ci_high']:+.2f}]"
        r_text = "n/a" if pd.isna(row["r"]) else f"{row['r']:+.2f}"
        lines.append(f"{row['label']:<44}{row['avg_won']:>7.2f}{row['avg_lost']:>7.2f}{r_text:>7}  {interval}")
    lines += ["", "Chart: left of the bar goes with losing, right of it goes with winning", "-" * 78]
    for _, row in ranking.iterrows():
        lines.append(f"{row['label'][:36]:<37}{bar(row['r'])}")
    lines += ["", "How to read this", "-" * 78,
              "- r runs from -1 to +1. Near 0 means little link to winning.",
              "- If the interval includes 0, the link could be chance.",
              "- Several measures overlap (hitting % and errors share the same attacks), so a strong",
              "  measure may be standing in for another. This shows association, not cause."]
    return "\n".join(lines)


def save_plots(df, ranking, folder):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    ordered = ranking.dropna(subset=["r"]).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 5))
    colors = ["#2e7d32" if r > 0 else "#c62828" for r in ordered["r"]]
    ax.barh(ordered["label"], ordered["r"], color=colors)
    lows = (ordered["r"] - ordered["ci_low"]).fillna(0)
    highs = (ordered["ci_high"] - ordered["r"]).fillna(0)
    ax.errorbar(ordered["r"], ordered["label"], xerr=[lows, highs], fmt="none", ecolor="black", capsize=3)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_xlabel("Correlation with winning (r), with 95% interval")
    ax.set_title("What goes with winning")
    fig.tight_layout()
    fig.savefig(folder / "correlations.png", dpi=150)
    plt.close(fig)

    top = ranking.dropna(subset=["r"]).iloc[0]["metric"] if ranking["r"].notna().any() else "hit_pct_diff"
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.scatter(df[top], df["points"] - df["opp_points"], c=df["won"].map({1: "#2e7d32", 0: "#c62828"}))
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xlabel(METRICS[top][0])
    ax.set_ylabel("Point margin")
    ax.set_title("Green = won, red = lost")
    fig.tight_layout()
    fig.savefig(folder / "top_measure_scatter.png", dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", default="data", help="folder with the CSV files from scrape.py")
    parser.add_argument("--level", choices=["set", "match"], default="set")
    parser.add_argument("--team", default=OUR_TEAM)
    parser.add_argument("--plots", help="folder to save PNG charts into")
    args = parser.parse_args()

    _, sets, rallies = load_data(args.data)
    counts = build_set_counts(rallies, sets, args.team)
    table = aggregate_to_matches(counts) if args.level == "match" else counts
    df = add_metrics(table)
    ranking = rank_metrics(df)
    sources = point_sources(rallies, sets, args.team)
    print(format_report(df, ranking, sources, args.level, args.team))
    if args.plots:
        save_plots(df, ranking, args.plots)
        print(f"\nCharts saved to {args.plots}/")


if __name__ == "__main__":
    main()
