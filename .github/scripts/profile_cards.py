"""Builds the GitHub Stats and Top Languages cards for this profile README.

Runs in GitHub Actions with the built-in GITHUB_TOKEN and writes two SVG files
into cards/. Uses only the Python standard library. If the API call fails, it
exits with an error and leaves the existing cards as they are.
"""
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

USERNAME = os.environ.get("USERNAME", "jawad-bilal")
TOKEN = os.environ.get("GH_TOKEN", "")
OUT = os.environ.get("OUT_DIR", "cards")

BG, BORDER = "#0b0d11", "#1c2420"
ACCENT, TEXT, MUTED = "#8fb5a5", "#e8ebe6", "#9aa39f"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"

QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar { totalContributions }
    }
  }
}
"""


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors") or not (data.get("data") or {}).get("user"):
        sys.exit(f"GitHub API error: {data.get('errors')}")
    return data["data"]["user"]


def frame(width, height, title, inner):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">\n'
        f"<title>{escape(title)}</title>\n"
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="8" '
        f'fill="{BG}" stroke="{BORDER}"/>\n'
        f'<text x="25" y="36" fill="{ACCENT}" font-family="{FONT}" font-size="18" '
        f'font-weight="600">{escape(title)}</text>\n{inner}</svg>\n'
    )


def stats_card(u):
    repos = u["repositories"]
    c = u["contributionsCollection"]
    stars = sum(n["stargazerCount"] for n in repos["nodes"])
    rows = [
        ("Contributions in the last year", c["contributionCalendar"]["totalContributions"]),
        ("Commits in the last year", c["totalCommitContributions"] + c["restrictedContributionsCount"]),
        ("Pull requests", c["totalPullRequestContributions"]),
        ("Public repositories", repos["totalCount"]),
        ("Stars earned", stars),
    ]
    inner = ""
    for i, (label, value) in enumerate(rows):
        y = 74 + i * 26
        inner += (
            f'<circle cx="31" cy="{y - 5}" r="4" fill="{ACCENT}"/>'
            f'<text x="45" y="{y}" fill="{TEXT}" font-family="{FONT}" font-size="14">{escape(label)}</text>'
            f'<text x="440" y="{y}" fill="{TEXT}" font-family="{FONT}" font-size="14" '
            f'font-weight="600" text-anchor="end">{value:,}</text>\n'
        )
    name = u.get("name") or USERNAME
    return frame(467, 200, f"{name}'s GitHub Stats", inner)


def langs_card(u, top=6):
    totals = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]
            t = totals.setdefault(n["name"], [0, n["color"] or ACCENT])
            t[0] += e["size"]
    ranked = sorted(totals.items(), key=lambda kv: kv[1][0], reverse=True)[:top]
    total = sum(v[0] for _, v in ranked) or 1
    width, bar_w = 350, 300
    inner = f'<clipPath id="bar"><rect x="25" y="52" width="{bar_w}" height="8" rx="4"/></clipPath><g clip-path="url(#bar)">'
    x = 25.0
    for name, (size, color) in ranked:
        w = bar_w * size / total
        inner += f'<rect x="{x:.2f}" y="52" width="{w + 0.5:.2f}" height="8" fill="{color}"/>'
        x += w
    inner += "</g>\n"
    for i, (name, (size, color)) in enumerate(ranked):
        col, row = i % 2, i // 2
        cx, cy = 30 + col * 155, 86 + row * 24
        inner += (
            f'<circle cx="{cx}" cy="{cy - 4}" r="5" fill="{color}"/>'
            f'<text x="{cx + 12}" y="{cy}" fill="{TEXT}" font-family="{FONT}" font-size="13">'
            f'{escape(name)} <tspan fill="{MUTED}">{100 * size / total:.1f}%</tspan></text>\n'
        )
    if not ranked:
        inner = f'<text x="25" y="80" fill="{MUTED}" font-family="{FONT}" font-size="13">No public code yet</text>'
    height = 86 + ((len(ranked) + 1) // 2) * 24
    return frame(width, max(height, 120), "Most Used Languages", inner)


def main():
    if os.environ.get("SAMPLE_JSON"):
        with open(os.environ["SAMPLE_JSON"]) as f:
            user = json.load(f)
    else:
        user = fetch()
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "stats.svg"), "w") as f:
        f.write(stats_card(user))
    with open(os.path.join(OUT, "top-langs.svg"), "w") as f:
        f.write(langs_card(user))
    print("Cards written to", OUT)


if __name__ == "__main__":
    main()
