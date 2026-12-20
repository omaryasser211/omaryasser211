#!/usr/bin/env python3
"""Generate assets/stats-card.svg and assets/langs-card.svg from public GitHub data.
Stdlib only. Uses GITHUB_TOKEN if present (higher rate limits), otherwise unauthenticated."""
import os, re, json, html, datetime, urllib.request, urllib.parse
from pathlib import Path

USER = os.environ.get("GH_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "omaryasser211"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
OUT.mkdir(exist_ok=True)
SANS = "'Segoe UI','Helvetica Neue',Arial,sans-serif"

def get(url, accept="application/vnd.github+json"):
    h = {"Accept": accept, "User-Agent": "profile-stats"}
    if TOKEN and "api.github.com" in url:
        h["Authorization"] = f"Bearer {TOKEN}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r:
        return r.read().decode("utf-8")

def jget(url):
    try:
        return json.loads(get(url))
    except Exception as e:
        print("WARN", url, e); return None

user = jget(f"https://api.github.com/users/{USER}") or {}
repos, page, repos_ok = [], 1, True
while True:
    chunk = jget(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&page={page}")
    if chunk is None: repos_ok = False; break
    repos += chunk
    if len(chunk) < 100: break
    page += 1
own = [r for r in repos if not r.get("fork")]
stars = sum(r.get("stargazers_count", 0) for r in own) if repos_ok else None

def count(url):
    d = jget(url)
    return d.get("total_count") if isinstance(d, dict) else None
since = (datetime.date.today() - datetime.timedelta(days=365)).isoformat()
prs = count(f"https://api.github.com/search/issues?q=author:{USER}+type:pr&per_page=1")
issues = count(f"https://api.github.com/search/issues?q=author:{USER}+type:issue&per_page=1")
commits = count(f"https://api.github.com/search/commits?q=author:{USER}+author-date:>={since}&per_page=1")
contrib = None
try:
    t = get(f"https://github.com/users/{USER}/contributions", accept="text/html")
    m = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", t, re.S)
    contrib = int(m.group(1).replace(",", "")) if m else None
except Exception as e:
    print("WARN contributions", e)

langs, langs_ok = {}, repos_ok
for r in own if repos_ok else []:
    d = jget(f"https://api.github.com/repos/{USER}/{r['name']}/languages")
    if d is None: langs_ok = False; continue
    for k, v in d.items(): langs[k] = langs.get(k, 0) + v
total = sum(langs.values()) or 1
top = [[k, round(v / total * 100, 1)] for k, v in sorted(langs.items(), key=lambda x: -x[1])[:6]] if (langs_ok and langs) else None

# ---- cache: keep last successful values so a rate-limited run never blanks the cards ----
CACHE = OUT / "stats.json"
try: cache = json.loads(CACHE.read_text(encoding="utf-8"))
except Exception: cache = {}
fresh = {"repos": user.get("public_repos"), "stars": stars, "followers": user.get("followers"), "following": user.get("following"),
         "commits": commits, "prs": prs, "issues": issues, "contrib": contrib, "langs": top}
for k, v in fresh.items():
    if v is not None: cache[k] = v
CACHE.write_text(json.dumps(cache, indent=1), encoding="utf-8")
g = cache.get
top = g("langs")

COLORS = {"Jupyter Notebook":"#DA5B0B","HTML":"#E34C26","Python":"#3572A5","TypeScript":"#3178C6","JavaScript":"#F1E05A","CSS":"#9D5BD2",
          "Shell":"#89E051","Dockerfile":"#2496ED","PLpgSQL":"#336790","TSQL":"#E38C00","Java":"#B07219","C++":"#F34B7D","SCSS":"#C6538C",
          "Cython":"#3FB950","Cypher":"#F59E0B","Makefile":"#427819","PowerShell":"#5391FE","Batchfile":"#C1F12E","Go":"#00ADD8"}
FALLBACK = ["#58A6FF","#FF7AC6","#8957E5","#F2C811","#3FB950","#F59E0B"]
E = lambda t: html.escape(str(t), quote=False)
fmt = lambda v: "—" if v is None else f"{v:,}"

DEFS = """<defs>
<linearGradient id="t" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#58a6ff"/><stop offset="0.5" stop-color="#8957e5"/><stop offset="1" stop-color="#ff7ac6"/></linearGradient>
</defs>"""
def title(txt, w):
    return (f'<text x="{w/2}" y="46" text-anchor="middle" font-family="{SANS}" font-size="20" font-weight="900" letter-spacing="6" fill="url(#t)">{E(txt)}</text>'
            f'<rect x="{w/2-95}" y="56" width="190" height="2.5" rx="1.2" fill="url(#t)"/>')
def wrap(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">{DEFS}'
            f'<rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="18" fill="#0d1117" stroke="#30363d" stroke-width="1.5"/>{body}</svg>')

# ---- stats card ----
items = [("Repositories", g("repos"), "#58a6ff"), ("Stars Earned", g("stars"), "#f2c811"),
         ("Followers", g("followers"), "#ff7ac6"), ("Following", g("following"), "#8957e5"),
         ("Commits (1y)", g("commits"), "#3fb950"), ("Pull Requests", g("prs"), "#58a6ff"),
         ("Issues", g("issues"), "#f59e0b"), ("Contributions (1y)", g("contrib"), "#ff7ac6")]
W, H = 440, 310
b = title("GITHUB STATS", W)
for i, (lab, val, col) in enumerate(items):
    x = 20 + (i % 2) * 206; y = 82 + (i // 2) * 54
    b += (f'<rect x="{x}" y="{y}" width="194" height="44" rx="10" fill="{col}" fill-opacity="0.08" stroke="{col}" stroke-opacity="0.45"/>'
          f'<rect x="{x}" y="{y+6}" width="4" height="32" rx="2" fill="{col}"/>'
          f'<text x="{x+16}" y="{y+27}" font-family="{SANS}" font-size="12" fill="#a8b3c4">{E(lab)}</text>'
          f'<text x="{x+182}" y="{y+29}" text-anchor="end" font-family="{SANS}" font-size="20" font-weight="800" fill="{col}">{E(fmt(val))}</text>')
(OUT / "stats-card.svg").write_text(wrap(W, H, b), encoding="utf-8")

# ---- languages card ----
b = title("TOP LANGUAGES", W)
if not top:
    b += f'<text x="{W/2}" y="170" text-anchor="middle" font-family="{SANS}" font-size="14" fill="#8b949e">Language data loads on the first Actions run</text>'
for i, (name, pct) in enumerate(top or []):
    y = 90 + i * 34; col = COLORS.get(name, FALLBACK[i % len(FALLBACK)])
    bw = max(4, 200 * pct / 100)
    b += (f'<text x="22" y="{y+5}" font-family="{SANS}" font-size="12.5" font-weight="700" fill="#e6edf3">{E(name)}</text>'
          f'<rect x="150" y="{y-4}" width="200" height="9" rx="4.5" fill="#161b22"/>'
          f'<rect x="150" y="{y-4}" width="{bw:.1f}" height="9" rx="4.5" fill="{col}"/>'
          f'<text x="418" y="{y+5}" text-anchor="end" font-family="{SANS}" font-size="11" fill="#8b949e">{pct:.1f}%</text>')
(OUT / "langs-card.svg").write_text(wrap(W, H, b), encoding="utf-8")
print("user:", USER, "| repos:", user.get("public_repos"), "stars:", stars, "followers:", user.get("followers"),
      "| commits1y:", commits, "prs:", prs, "issues:", issues, "contrib1y:", contrib)
print("cache:", cache)
