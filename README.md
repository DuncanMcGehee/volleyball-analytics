# Volleyball Analytics: what goes with winning a set?

A Python program that downloads public volleyball box scores, turns every rally into data, and reports which team statistics are most strongly linked to winning a set. It runs in the terminal and can also save charts.

I built it for my own team's season. I wanted to know whether hitting efficiency, serving, blocking, or avoiding errors matters most.

## Results

==============================================================================
WHAT GOES WITH WINNING? Belmont Abbey (sets)
==============================================================================
99 sets analysed: 66 won, 33 lost.

Where our points came from (average per set)
------------------------------------------------------------------------------
                   Kills         Aces    Block pts  Opp atk err  Opp srv err    Opp other
Won sets            13.5          1.2          2.3          3.3          3.8          0.5
Lost sets           10.8          1.0          1.5          2.1          4.7          0.3

How strongly each measure goes with winning (correlation r, 95% interval)
------------------------------------------------------------------------------
measure                                         won   lost      r  interval
Hitting % advantage (us - them)                0.22  -0.14  +0.69  [+0.62, +0.78]
Serve points won % (we win when serving)       0.42   0.28  +0.58  [+0.47, +0.68]
Side-out % (we win when receiving)             0.75   0.60  +0.55  [+0.43, +0.67]
Our longest scoring run                        4.30   3.03  +0.44  [+0.32, +0.56]
Aces advantage                                 0.65  -0.55  +0.41  [+0.24, +0.56]
Our attack errors                              3.97   5.55  -0.35  [-0.52, -0.17]
Block points advantage                         1.00  -0.33  +0.31  [+0.13, +0.48]
Our total errors                               8.97  10.48  -0.23  [-0.42, -0.04]
Our service errors                             4.67   4.55  +0.03  [-0.18, +0.24]

Chart: left of the bar goes with losing, right of it goes with winning
------------------------------------------------------------------------------
Hitting % advantage (us - them)                          |##############
Serve points won % (we win when serv                     |############
Side-out % (we win when receiving)                       |###########
Our longest scoring run                                  |#########
Aces advantage                                           |########
Our attack errors                                 #######|
Block points advantage                                   |######
Our total errors                                    #####|
Our service errors                                       |#

How to read this
------------------------------------------------------------------------------
- r runs from -1 to +1. Near 0 means little link to winning.
- If the interval includes 0, the link could be chance.
- Several measures overlap (hitting % and errors share the same attacks), so a strong
  measure may be standing in for another. This shows association, not cause.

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
