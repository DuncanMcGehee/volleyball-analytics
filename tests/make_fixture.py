"""Builds a tiny fake Sidearm box score page (made-up teams and players) for the tests."""

# (serve team label, score, play description)
PLAYS_SET_1 = [
    ("Visitors", "1-0", "[Vee, Sam] Service ace (Team)."),
    ("Visitors", "1-1", "[Vee, Sam] Kill by Hank, Ray (from Hall, Lee)."),
    ("Home U", "2-1", "[Hank, Ray] Attack error by Hank, Ray (from Hall, Lee)."),
    ("Home U", "2-2", "[Hank, Ray] Attack error by Vee, Sam (block by Hall, Lee; Hank, Ray)."),
    ("--", "", "Home U subs: Pat, Jo."),
    ("Home U", "2-3", "[Hank, Ray] Bad set by Vee, Sam."),
    ("Home U", "3-3", "[Hank, Ray] Service error."),
]


def _rows(plays):
    out = []
    for team, score, text in plays:
        out.append(f"<tr><td>{team}</td><td>{score}</td><td></td><td>{text}</td><td>{text}</td></tr>")
    return "".join(out)


def box_score_html():
    individual_row = "<tr><td>7</td><td>7 Hank, Ray</td><td>1</td>" + "".join(
        f"<td>{v}</td>" for v in
        ["5", "1", "12", ".333", "0", "0", "1", "2", "1-2", "0", "1", "0", "4", "0", "1", "6.5"]) + "</tr>"
    return f"""
<html><head><link rel="canonical" href="/sports/mens-volleyball/stats/2026/visitors/boxscore/999"/></head><body>
<dl><dt>Date:</dt><dd>2/3/2026</dd><dt>Site:</dt><dd>Testville</dd><dt>Attendance:</dt><dd>10</dd></dl>
<table><caption>Team Score By Period</caption><thead><tr><th>Team</th><th>1</th></tr></thead><tbody>
<tr><td><span class="hide-on-small-down">Visitors</span><span class="hide-on-medium">VIS</span></td><td>3</td></tr>
<tr><td><span class="boxscore-winner"></span><span class="hide-on-small-down">Home U</span><span class="hide-on-medium">HOME</span></td><td>3</td></tr>
</tbody></table>
<table><caption>Game Statistics By Set</caption><tr><th>Set</th><th>Visitors</th><th>Home U</th></tr>
<tr><td>K</td><td>E</td></tr>
<tr><td>Set # 1</td><td>1</td><td>1</td><td>4</td><td>0.0</td><td>0</td><td>2</td><td>5</td><td>-0.4</td></tr></table>
<table><caption>Home U - Individual</caption><tr><th>Attack</th></tr>{individual_row}</table>
<table><caption>Set #1 Plays</caption><tr><th>Serve Team</th></tr>{_rows(PLAYS_SET_1)}</table>
</body></html>"""
