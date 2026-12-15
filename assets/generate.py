#!/usr/bin/env python3
"""Builds assets/hero.svg for README.md. Edit hero() below, then run: python3 assets/generate.py

`python3 assets/generate.py --github-stats DIR` fetches live GitHub numbers (needs GITHUB_TOKEN) and writes DIR/github-stats.svg.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).parent
SANS = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"
BG, BG2, SURFACE, BORDER = '#161b22', '#0d1117', '#21262d', '#30363d'
FG, MUTED, COMMENT = '#e6edf3', '#6e7681', '#8b949e'
BLUE, PURPLE, GREEN = '#7aa2f7', '#bb9af7', '#9ece6a'


def write(name, w, h, label, defs, css, body):
    label = escape(label, {'"': '&quot;'})
    (OUT / name).write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">
<title>{label}</title>
<defs>{defs}</defs>
<style>
text {{ font-family: {SANS}; }}
.mono {{ font-family: {MONO}; }}
{css}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
</style>
{body}
</svg>
''')


def grad(id_, stops, x2=1, y2=0):
    s = ''.join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops)
    return f'<linearGradient id="{id_}" x1="0" y1="0" x2="{x2}" y2="{y2}">{s}</linearGradient>'


BLUR = '<filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="60"/></filter>'
CARD = (grad('cardBg', [(0, BG2), (1, BG)], 1, 1)
        + '<pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#30363d"/></pattern>')


def card(w, h, glow_at, body, tint=BLUE):
    """Dark rounded panel with a dot grid and one soft, slowly drifting accent glow."""
    gx, gy = glow_at
    return (f'<defs><clipPath id="frame"><rect width="{w}" height="{h}" rx="16"/></clipPath></defs><g clip-path="url(#frame)">'
            f'<rect width="{w}" height="{h}" fill="url(#cardBg)"/><rect width="{w}" height="{h}" fill="url(#dots)" opacity=".55"/>'
            f'<circle class="drift" cx="{gx}" cy="{gy}" r="260" fill="{tint}" opacity=".16" filter="url(#blur)"/>'
            f'<circle class="drift" cx="{gx + 160}" cy="{gy + 200}" r="200" fill="{PURPLE}" opacity=".09" filter="url(#blur)" style="animation-delay:-6s"/>'
            f'{body}</g><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="16" fill="none" stroke="{BORDER}" stroke-width="2"/>')


CARD_CSS = """
.drift { animation: drift 14s ease-in-out infinite alternate; }
@keyframes drift { from { transform: translate(-40px, 10px); } to { transform: translate(40px, -10px); } }
.rise { animation: rise 1s cubic-bezier(.2,.8,.2,1) both; }
@keyframes rise { from { opacity: 0; transform: translateY(12px); } }
"""


def hero():
    W, H = 1200, 320
    body = f'''
<text x="1120" y="258" text-anchor="end" font-size="220" font-weight="800" letter-spacing="6" fill="url(#accentX)" fill-opacity=".32">MB</text>
<rect x="72" y="96" width="4" height="132" rx="2" fill="url(#accent)"/>
<g class="rise">
  <text x="100" y="162" font-size="76" font-weight="700" fill="{FG}" letter-spacing="-1">Mithil Batra</text>
  <text x="102" y="204" font-size="24" fill="{COMMENT}">Software Engineer · CSE @ NIT Delhi</text>
</g>
<text x="102" y="244" class="mono rise" font-size="17" letter-spacing="3" style="animation-delay:.25s"><tspan fill="{BLUE}">BACKEND</tspan><tspan fill="{MUTED}"> / </tspan><tspan fill="{PURPLE}">FULL-STACK</tspan><tspan fill="{MUTED}"> / </tspan><tspan fill="{GREEN}">MACHINE LEARNING</tspan></text>'''
    defs = CARD + BLUR + grad('accent', [(0, BLUE), (1, PURPLE)], 0, 1) + grad('accentX', [(0, BLUE), (1, PURPLE)])
    write('hero.svg', W, H, 'Mithil Batra — Software Engineer · CSE @ NIT Delhi', defs, CARD_CSS, card(W, H, (980, 160), body))


STATS_QUERY = """query($login: String!) { user(login: $login) {
  repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) { totalCount nodes { stargazerCount
    languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } } } }
  contributionsCollection { totalCommitContributions contributionCalendar { totalContributions } }
  pullRequests(states: MERGED) { totalCount } } }"""


def fetch_stats(login, token):
    req = urllib.request.Request('https://api.github.com/graphql', json.dumps({'query': STATS_QUERY, 'variables': {'login': login}}).encode(),
                                 {'Authorization': f'bearer {token}', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if 'errors' in data:
        raise SystemExit(f'GitHub API error: {data["errors"]}')
    return data['data']['user']


def github_stats(user):
    W, H = 860, 210
    repos = user['repositories']
    langs = {}
    for repo in repos['nodes']:
        for e in repo['languages']['edges']:
            name, color = e['node']['name'], e['node']['color'] or COMMENT
            size, _ = langs.get(name, (0, color))
            langs[name] = (size + e['size'], color)
    total = sum(size for size, _ in langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1][0])[:6]
    cc = user['contributionsCollection']
    rows = [('Contributions (last year)', cc['contributionCalendar']['totalContributions']),
            ('Commits (last year)', cc['totalCommitContributions']),
            ('Merged pull requests', user['pullRequests']['totalCount']),
            ('Public repositories', repos['totalCount'])]
    body = [f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="14" fill="{BG}" stroke="{BORDER}" stroke-width="1.5"/>',
            f'<text x="32" y="42" class="h">GitHub activity</text><text x="452" y="42" class="h">Top languages</text>',
            f'<line x1="420" y1="28" x2="420" y2="{H - 28}" stroke="{BORDER}"/>']
    for i, (label, value) in enumerate(rows):
        y = 84 + i * 32
        body.append(f'<text x="32" y="{y}" class="k">{label}</text><text x="388" y="{y}" text-anchor="end" class="v">{value:,}</text>')
    x = 452.0
    body.append(f'<clipPath id="bar"><rect x="452" y="62" width="376" height="10" rx="5"/></clipPath><g clip-path="url(#bar)">')
    for name, (size, color) in top:
        w = 376 * size / total
        body.append(f'<rect x="{x:.1f}" y="62" width="{w + 0.5:.1f}" height="10" fill="{color}"/>')
        x += w
    body.append(f'<rect x="{x:.1f}" y="62" width="{828 - x:.1f}" height="10" fill="{SURFACE}"/></g>')
    for i, (name, (size, color)) in enumerate(top):
        lx, ly = 452 + (i % 2) * 200, 106 + (i // 2) * 30
        body.append(f'<circle cx="{lx + 5}" cy="{ly - 5}" r="5" fill="{color}"/>'
                    f'<text x="{lx + 18}" y="{ly}" class="k">{escape(name)}<tspan class="p" dx="6">{100 * size / total:.1f}%</tspan></text>')
    css = f'''
.h {{ font-size: 18px; font-weight: 600; fill: {FG}; }}
.k {{ font-size: 15px; fill: {COMMENT}; }}
.v {{ font-size: 17px; font-weight: 600; fill: {FG}; font-variant-numeric: tabular-nums; }}
.p {{ font-size: 14px; fill: {MUTED}; font-variant-numeric: tabular-nums; }}
'''
    label = 'GitHub activity: ' + ', '.join(f'{k} {v}' for k, v in rows) + '. Top languages: ' + ', '.join(n for n, _ in top)
    write('github-stats.svg', W, H, label, '', css, ''.join(body))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--github-stats']:
        OUT = Path(sys.argv[2])
        OUT.mkdir(parents=True, exist_ok=True)
        github_stats(fetch_stats(os.environ.get('GITHUB_REPOSITORY_OWNER', 'Mithilbatra'), os.environ['GITHUB_TOKEN']))
    else:
        hero()
    print('wrote', ', '.join(sorted(p.name for p in OUT.glob('*.svg'))))
