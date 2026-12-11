"""Build the README stats card: GitHub numbers, languages and the contribution calendar, drawn in ASCII.

It matches the banner: monospace text on a dark card that turns light with GitHub's light
theme, and the same characters the banner's cross is drawn with.

Usage: GITHUB_TOKEN=... python3 scripts/stats.py <login> profile/stats.svg
"""
import json
import os
import sys
import urllib.request
from datetime import date
from html import escape

login, out = sys.argv[1], sys.argv[2]
token = os.environ["GITHUB_TOKEN"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    pullRequests { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      nodes {
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}
"""


def graphql(query, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.load(resp)
    if "errors" in body:
        raise SystemExit(f"GitHub API error: {body['errors']}")
    return body["data"]


user = graphql(QUERY, {"login": login})["user"]
cc = user["contributionsCollection"]
cal = cc["contributionCalendar"]
days = [d for w in cal["weeks"] for d in w["contributionDays"]]

# Streaks: today without contributions yet does not break the current streak.
current = 0
for i, d in enumerate(reversed(days)):
    if d["contributionCount"] > 0:
        current += 1
    elif i > 0:
        break
longest = run = 0
for d in days:
    run = run + 1 if d["contributionCount"] > 0 else 0
    longest = max(longest, run)

# Languages by bytes across public repositories the account owns.
sizes = {}
for repo in user["repositories"]["nodes"]:
    for edge in repo["languages"]["edges"]:
        sizes[edge["node"]["name"]] = sizes.get(edge["node"]["name"], 0) + edge["size"]
total = sum(sizes.values()) or 1
langs = sorted(sizes.items(), key=lambda kv: -kv[1])[:6]

# ---------------------------------------------------------------- drawing

W = 1200
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
PAD = 56
RAMP = " .:=#0"  # no contributions → most contributions, as in the banner
parts = []


def text(x, y, s, cls="muted", size=15, anchor="start"):
    parts.append(
        f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{size}" text-anchor="{anchor}">{escape(s)}</text>'
    )


y = 64
text(PAD, y, "~/stats", size=13, cls="muted label")

# Numbers in four columns.
y += 50
numbers = [
    (f"{cc['totalCommitContributions'] + cc['restrictedContributionsCount']:,}", "commits, last year"),
    (f"{user['pullRequests']['totalCount']:,}", "pull requests"),
    (f"{current}", "day streak" if current == 1 else "days streak"),
    (f"{longest}", "longest streak, days"),
]
colw = (W - 2 * PAD) / len(numbers)
for i, (value, label) in enumerate(numbers):
    x = PAD + i * colw
    text(x, y, value, cls="ink", size=40)
    text(x, y + 28, label, size=14)

# The contribution calendar, one character per day, Sunday on top as on GitHub.
y += 86
text(PAD, y, f"{cal['totalContributions']:,} contributions, last 12 months", size=13, cls="muted label")
peak = max((d["contributionCount"] for d in days), default=0) or 1
weeks = cal["weeks"]
CELL_X = (W - 2 * PAD) / len(weeks)
CELL_Y = 21
top = y + 30
for wi, week in enumerate(weeks):
    for day in week["contributionDays"]:
        weekday = date.fromisoformat(day["date"]).isoweekday() % 7
        n = day["contributionCount"]
        ch = "·" if n == 0 else RAMP[1 + min(len(RAMP) - 2, int((n / peak) ** 0.5 * (len(RAMP) - 1)))]
        text(PAD + wi * CELL_X, top + weekday * CELL_Y, ch, cls="faint" if n == 0 else "art", size=16)
y = top + 6 * CELL_Y + 28
text(W - PAD, y, "less  · . : = # 0  more", size=12, anchor="end")

# Languages as bars, in two columns.
y += 40
text(PAD, y, "languages", size=13, cls="muted label")
BAR, CHAR = 26, 9.0
half = (W - 2 * PAD) / 2
rows = (len(langs) + 1) // 2
for i, (name, size) in enumerate(langs):
    col, row = divmod(i, rows)
    x, ly = PAD + col * half, y + 34 + row * 28
    share = size / total
    filled = max(1, round(share * BAR))
    text(x, ly, name, cls="ink", size=15)
    text(x + 130, ly, "█" * filled, cls="art", size=15)
    text(x + 130 + filled * CHAR, ly, "░" * (BAR - filled), cls="faint", size=15)
    text(x + 130 + BAR * CHAR + 18, ly, f"{share * 100:4.1f}%", size=15)
y += 34 + (rows - 1) * 28

H = int(y + 44)
svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">
  <title id="t">GitHub stats for {escape(login)}</title>
  <desc id="d">{escape(numbers[0][0])} commits in the last year, {escape(numbers[1][0])} pull requests, a {current} day streak and a longest streak of {longest} days. Top languages: {escape(", ".join(n for n, _ in langs))}.</desc>
  <style>
    svg {{ --bg:#0A0A0A; --ink:#F2F2F2; --muted:#8A8A8A; --faint:#3A3A3A; --art:#EDEDED; }}
    @media (prefers-color-scheme: light) {{
      svg {{ --bg:#FAFAFA; --ink:#111111; --muted:#666666; --faint:#C9C9C9; --art:#1A1A1A; }}
    }}
    text {{ font-family:{MONO}; white-space:pre; }}
    .ink {{ fill:var(--ink); }} .muted {{ fill:var(--muted); }} .faint {{ fill:var(--faint); }} .art {{ fill:var(--art); }}
    .label {{ letter-spacing:3px; }}
  </style>
  <rect width="{W}" height="{H}" rx="14" fill="var(--bg)"/>
  {chr(10).join('  ' + p for p in parts)}
</svg>
"""
with open(out, "w") as f:
    f.write(svg)
print(out, f"{len(svg) // 1024} KiB", numbers, langs)
