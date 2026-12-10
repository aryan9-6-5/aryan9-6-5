"""Builds assets/stats-light.svg and assets/stats-dark.svg from the GitHub API.

Run by .github/workflows/stats.yml every day. Needs GITHUB_TOKEN in the
environment. Uses only the Python standard library.
"""
import base64
import json
import os
import urllib.request

USER = os.environ.get("STATS_USER", "aryan9-6-5")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "assets")

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection { totalCommitContributions restrictedContributionsCount }
    pullRequests { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(data["errors"])
    u = data["data"]["user"]
    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            langs.setdefault(n, [0, e["node"]["color"] or "#888888"])
            langs[n][0] += e["size"]
    cc = u["contributionsCollection"]
    return {
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "prs": u["pullRequests"]["totalCount"],
        "repos": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        "langs": sorted(langs.items(), key=lambda kv: -kv[1][0])[:5],
    }


THEMES = {
    "light": dict(paper="#FAF8F5", ink="#1D1D1D", soft="#4A433D", red="#880403", edge="#1D1D1D", track="#ECE7E0"),
    "dark": dict(paper="#17120F", ink="#F3EDE4", soft="#C9BFB3", red="#F07A72", edge="#3A322C", track="#2A231E"),
}


def font_css():
    css = ""
    for k in ["NRB", "NRI", "IN", "INB", "JB"]:
        b64 = open(os.path.join(HERE, "fonts", f"{k}.b64")).read().strip()
        css += f"@font-face{{font-family:{k};src:url(data:font/woff2;base64,{b64}) format('woff2')}}"
    return css


def icon(name):
    p = os.path.join(HERE, "icons", name.replace(" ", "_") + ".svg")
    if not os.path.exists(p):
        return None
    return "data:image/svg+xml;base64," + base64.b64encode(open(p, "rb").read()).decode()


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def card(theme, s, css):
    c = THEMES[theme]
    def p(n, one, many):
        return (n, one if n == 1 else many)
    nums = [(lab, v) for v, lab in [p(s["commits"], "commit this year", "commits this year"), p(s["repos"], "repository", "repositories"),
                                     p(s["stars"], "star earned", "stars earned"), p(s["prs"], "pull request", "pull requests")]]
    g = ""
    for i, (label, val) in enumerate(nums):
        x = 40 + (i % 2) * 190
        y = 124 + (i // 2) * 92
        g += f'<text x="{x}" y="{y}" font-family="NRB" font-size="46" fill="{c["ink"]}" letter-spacing="-1">{val:,}</text>'
        g += f'<text x="{x + 2}" y="{y + 26}" font-family="IN" font-size="15" fill="{c["soft"]}">{label}</text>'
    total = sum(v[0] for _, v in s["langs"]) or 1
    bar, legend, x = "", "", 470.0
    for i, (name, (size, color)) in enumerate(s["langs"]):
        w = 370 * size / total
        bar += f'<rect x="{x:.1f}" y="96" width="{max(w, 2):.1f}" height="14" fill="{color}"/>'
        x += w
        ly = 148 + i * 26
        pct = 100 * size / total
        src = icon(name)
        if src:
            legend += f'<image x="469" y="{ly - 15}" width="18" height="18" href="{src}"/>'
        else:
            legend += f'<circle cx="478" cy="{ly - 6}" r="6" fill="{color}"/>'
        legend += f'<text x="496" y="{ly}" font-family="IN" font-size="15" fill="{c["ink"]}">{esc(name)}</text>'
        legend += f'<text x="840" y="{ly}" text-anchor="end" font-family="JB" font-size="14" fill="{c["soft"]}">{pct:.1f}%</text>'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="300" viewBox="0 0 880 300"><style>{css}</style>
<defs><clipPath id="b"><rect x="470" y="96" width="370" height="14" rx="7"/></clipPath></defs>
<rect x=".5" y=".5" width="879" height="299" rx="18" fill="{c["paper"]}" stroke="{c["edge"]}" stroke-opacity=".35"/>
<text x="40" y="56" font-family="NRI" font-size="28" fill="{c["red"]}">By the numbers</text>
<text x="470" y="56" font-family="NRI" font-size="28" fill="{c["red"]}">What I write in</text>
<line x1="430" y1="36" x2="430" y2="264" stroke="{c["edge"]}" stroke-opacity=".25" stroke-dasharray="5 7"/>
{g}
<rect x="470" y="96" width="370" height="14" rx="7" fill="{c["track"]}"/>
<g clip-path="url(#b)">{bar}</g>
{legend}
</svg>'''


def main():
    s = fetch()
    css = font_css()
    os.makedirs(OUT, exist_ok=True)
    for t in THEMES:
        with open(os.path.join(OUT, f"stats-{t}.svg"), "w") as f:
            f.write(card(t, s, css))
    print(json.dumps({k: v for k, v in s.items() if k != "langs"}), [n for n, _ in s["langs"]])


if __name__ == "__main__":
    main()
