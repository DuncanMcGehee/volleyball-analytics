# Volleyball Analytics: what goes with winning a set?

A Python program that downloads public volleyball box scores, turns every rally into data, and reports which team statistics are most strongly linked to winning a set. It runs in the terminal and can also save charts.

I built it for my own team's season. I wanted to know whether hitting efficiency, serving, blocking, or avoiding errors matters most.

## Results

## Results

Analysis of 99 sets from the 2026 season (66 won, 33 lost). Each measure is compared with whether we won the set. All numbers are from our team's point of view.

### What went with winning

| Measure | Won sets | Lost sets | r | 95% interval |
| --- | --- | --- | --- | --- |
| Hitting % advantage (us minus them) | 0.22 | -0.14 | **+0.69** | +0.62 to +0.78 |
| Serve points won % | 0.42 | 0.28 | +0.58 | +0.47 to +0.68 |
| Side-out % | 0.75 | 0.60 | +0.55 | +0.43 to +0.67 |
| Our longest scoring run | 4.30 | 3.03 | +0.44 | +0.32 to +0.56 |
| Aces advantage | 0.65 | -0.55 | +0.41 | +0.24 to +0.56 |
| Our attack errors | 3.97 | 5.55 | -0.35 | -0.52 to -0.17 |
| Block points advantage | 1.00 | -0.33 | +0.31 | +0.13 to +0.48 |
| Our total errors | 8.97 | 10.48 | -0.23 | -0.42 to -0.04 |
| Our service errors | 4.67 | 4.55 | +0.03 | -0.18 to +0.24 |

![Correlation of each measure with winning a set](docs/correlations.png)

### Where our points came from (average per set)

| | Kills | Aces | Block pts | Opp. attack errors | Opp. service errors | Opp. other |
| --- | --- | --- | --- | --- | --- | --- |
| Won sets | 13.5 | 1.2 | 2.3 | 3.3 | 3.8 | 0.5 |
| Lost sets | 10.8 | 1.0 | 1.5 | 2.1 | 4.7 | 0.3 |

### What stood out

- **Hitting efficiency separated won sets from lost sets best.** In won sets we out-hit the opponent by 0.22 on average, and in lost sets we were behind by 0.14. It had the strongest link with winning (r = +0.69).
- **Attack errors mattered more than service errors.** We made about 1.6 more attack errors per set in lost sets. Service errors were nearly identical in won and lost sets (4.67 and 4.55, r = +0.03), so in this sample serving errors did not separate winning from losing.
- **Aces helped without a visible cost.** Our ace advantage was +0.65 in won sets and -0.55 in lost sets, while service errors stayed flat. That fits with serving aggressively, but this data can't prove it.
- **Kills and block points** were higher in won sets (13.5 vs 10.8 kills, 2.3 vs 1.5 block points).

### How to read these results

- These show association, not cause. A team that is winning also tends to hit better, and the data can't say which came first.
- Serve points won % and side-out % are rally win rates, so they overlap with the final score. They show where the sets were won, not what caused it.
- The measures overlap (hitting % and attack errors come from the same attacks), so a strong measure may be standing in for another.
- The intervals treat each set as independent, but sets within a match share an opponent and a day, so the true uncertainty is somewhat larger than shown. This is one team's season, so the results may not apply to other teams or seasons.

<details>
<summary>Full terminal output</summary>

```text
(paste the entire output of python analysis.py here)
```

</details>

## How it works

```
schedule page ──► scrape.py ──► boxscore_parser.py ──► data/*.csv ──► analysis.py ──► report + charts
 (public HTML)    downloads      reads tables and        matches,       correlations,
                  politely       play-by-play            sets,          confidence
                                                         rallies,       intervals
                                                         players
```

1. **`scrape.py`** reads a season schedule page, finds every completed match, and downloads each box score. It checks `robots.txt`, waits between requests, and saves every page in `data/raw/` so nothing is fetched twice.
2. **`boxscore_parser.py`** reads the HTML tables: scores by set, hitting stats per set, player stats, and the full play-by-play. It decides who won each rally from the score change, then classifies it (kill, attack error, block, ace, service error, other).
3. **`analysis.py`** works out, for each set, the measures below. It then compares them with winning that set.

| Measure | Meaning |
| --- | --- |
| Hitting % advantage | Our hitting % minus the opponent's |
| Side-out % | How often we win the rally when receiving |
| Serve points won % | How often we win the rally when serving |
| Aces and block points advantage | Our total minus the opponent's |
| Our service / attack / total errors | Points we gave away |
| Longest scoring run | Our best streak of consecutive points |

The report ranks the measures by correlation with winning, shows where our points came from in won sets versus lost sets, and draws a text chart in the terminal.

## Setup (Windows, PowerShell)

```powershell
git clone https://github.com/DuncanMcGehee/volleyball-analytics
cd volleyball-analytics
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run it

```powershell
# 1. Download the box scores and build the CSV files (takes a few minutes: it waits between requests)
python scrape.py --schedule-url https://abbeyathletics.com/sports/mens-volleyball/schedule/2026

# 2. See the report
python analysis.py

# Optional: compare whole matches, or save charts
python analysis.py --level match
python analysis.py --plots output
```

Useful options: `--limit 3` downloads only three matches to test, `--reparse` rebuilds the CSVs from pages already downloaded, and `--team "Name"` analyses a different team (use the name exactly as the site shows it).

## Design decisions

- **Rallies, not just totals.** The play-by-play shows who served, who won each point and why, so the analysis has hundreds of data points per match instead of one row of totals.
- **The score decides who won a rally.** The text description is only used to classify the play. After each match the scraper checks that the rallies add up to the final set scores, and warns if they don't.
- **Correlation with an honest interval.** Each measure gets a 95% bootstrap interval. Below 10 rows no interval is shown, because it would look more certain than it is.
- **No hidden classifier.** A play the parser doesn't recognise is kept as `other` and counted in the scraper's summary, so changes in the site's wording are visible.

## Limits

- One team's season is a small sample. The report warns when either side (won or lost) has fewer than 10 sets.
- The measures overlap: hitting percentage and errors both come from the same attacks. A strong measure may be standing in for another one.
- This shows association, not cause. A team that is winning also tends to have a better hitting percentage, and the data can't say which came first.
- The parser is written for Sidearm Sports sites. Other stat platforms need their own parser.

## Privacy and responsible scraping

- Box scores are public pages, but they name players. `data/` is in `.gitignore`, so downloaded pages and CSVs are never committed. Only the code and team-level results are published.
- The scraper identifies itself, obeys `robots.txt`, and waits 3 seconds between requests by default. Read a site's terms of use before scraping it.
- Set `SCRAPER_CONTACT` in your environment if you want to add your contact details to the request header.

## Tests

```powershell
python -m pytest
```

The tests use a small made-up box score (invented teams and players) to check that plays are classified correctly, rally winners come from the score, set counts are right, and the correlation and interval code behaves on clear and noisy data.

## Project structure

```
scrape.py             download pages and write CSVs
boxscore_parser.py    HTML in, plain Python data out (no network)
analysis.py           metrics, ranking, terminal report, charts
tests/                pytest tests and a fake box score builder
requirements.txt      pandas, numpy, beautifulsoup4, requests, matplotlib, pytest
```

## Future ideas

- Logistic regression to separate overlapping measures, once there are several seasons of data.
- Parse the opponent's play-by-play from other conference schools to compare team styles.
- A rotation view: which server and which rotation produce the longest scoring runs.
