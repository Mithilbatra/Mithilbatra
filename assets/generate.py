#!/usr/bin/env python3
"""Builds the SVGs used by README.md. Edit the content below, then run: python3 assets/generate.py

`python3 assets/generate.py --github-stats DIR` fetches live GitHub and LeetCode numbers (needs GITHUB_TOKEN) and writes
DIR/github-stats.svg, DIR/contrib-heatmap.svg, DIR/contrib-skyline.svg and DIR/leetcode.svg.
"""
import base64
import json
import math
import os
import sys
import urllib.request
from calendar import day_name
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).parent
SANS = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"
BG, BG2, SURFACE, BORDER = '#161b22', '#0d1117', '#21262d', '#30363d'
FG, MUTED, COMMENT = '#e6edf3', '#6e7681', '#8b949e'
BLUE, CYAN, PURPLE, MAGENTA = '#7aa2f7', '#7dcfff', '#bb9af7', '#ff007c'
GREEN, YELLOW, ORANGE, RED = '#9ece6a', '#e0af68', '#ff9e64', '#f7768e'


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


GLOW = '<filter id="glow" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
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


def mono_line(segs, x0, y, cw):
    """Places each coloured segment on a fixed character grid so columns line up in any monospace font."""
    out, col = [], 0
    for seg in segs:
        text, color, bold = (seg + (False,))[:3]
        lead, core = len(text) - len(text.lstrip(' ')), text.strip(' ')
        if core:
            weight = ' font-weight="700"' if bold else ''
            out.append(f'<text class="mono" x="{x0 + (col + lead) * cw:.1f}" y="{y}" fill="{color}"{weight} textLength="{len(core) * cw:.1f}">{escape(core)}</text>')
        col += len(text)
    return ''.join(out), col


def json_line(key, vals, last=False):
    segs = [('  "' + key + '"', BLUE), (':' + ' ' * (9 - len(key)), FG), ('[', FG)]
    for i, v in enumerate(vals):
        segs.append((f'"{v}"', GREEN))
        if i < len(vals) - 1:
            segs.append((', ', FG))
    segs.append((']' + ('' if last else ','), FG))
    return segs


def terminal():
    W, FS, CW, LH, X0, TOP = 860, 14, 8.4, 22, 26, 70
    prompt = [('mithil', GREEN, True), ('@', FG), ('nit-delhi', CYAN, True), (' ~ ', BLUE), ('$ ', PURPLE)]
    script = [
        ('whoami', [[('Mithil Batra', FG, True), (' · CS undergrad @ NIT Delhi · CGPA 8.93', COMMENT)]]),
        ('cat role.txt', [[('Software Engineering Intern', FG), (' @ ', COMMENT), ('HSBC', RED, True), (' · Summer 2026', COMMENT)]]),
        ('ls ~/work', [[('backend/', BLUE, True), ('  full-stack/', BLUE, True), ('  machine-learning/', BLUE, True), ('  open-source/', BLUE, True), ('  dsa/', BLUE, True)]]),
        ('cat stack.json', [[('{', FG)],
                            json_line('backend', ['Java', 'Spring Boot', 'Node.js', 'REST', 'Microservices']),
                            json_line('frontend', ['Next.js', 'React', 'Tailwind CSS']),
                            json_line('ml', ['Python', 'scikit-learn', 'Pandas', 'OpenCV']),
                            json_line('cloud', ['GCP', 'AWS', 'Azure', 'Docker'], last=True),
                            [('}', FG)]]),
        ('cat oss.txt', [[('Merged into ', FG), ('Apache Fineract', CYAN, True), (' · ', COMMENT), ('Apache Polaris', CYAN, True),
                          (' · ', COMMENT), ('Floci', CYAN, True), (' · ', COMMENT), ('RabbitMQ', CYAN, True)]]),
        ('echo $MOTTO', [[('"Build it end to end."', YELLOW, True)]]),
    ]
    rows, typing, row, t = [], [], 0, 0.5  # rows: (time shown, markup); everything loops every T seconds
    for cmd, outs in script:
        y = TOP + row * LH
        p, pc = mono_line(prompt, X0, y, CW)
        c, _ = mono_line([(cmd, FG)], X0 + pc * CW, y, CW)
        n, start, i = len(cmd), t + 0.45, len(rows)
        dur, cx, shift = max(0.3, n * 0.055), X0 + pc * CW, f'transform:translateX({n * CW:.1f}px)'
        rows.append((t, f'{p}{c}'
                        f'<rect x="{cx:.1f}" y="{y - FS}" width="{n * CW + 4:.1f}" height="{LH}" fill="{BG}" style="{shift};animation-name:k{i}"/>'
                        f'<rect x="{cx:.1f}" y="{y - FS + 1}" width="{CW:.1f}" height="{FS + 3}" fill="{FG}" style="{shift};opacity:0;animation-name:k{i},v{i}"/>'))
        typing.append((i, n, t, start, dur))
        row, t = row + 1, start + dur + 0.3
        for segs in outs:
            rows.append((t, mono_line(segs, X0, TOP + row * LH, CW)[0]))
            row, t = row + 1, t + 0.07
        t += 0.35
    y = TOP + row * LH
    p, pc = mono_line(prompt, X0, y, CW)
    rows.append((t, f'{p}<rect class="blink" x="{X0 + pc * CW:.1f}" y="{y - FS + 1}" width="{CW:.1f}" height="{FS + 3}" fill="{FG}"/>'))
    T = t + 6
    at = lambda sec: f'{100 * sec / T:.2f}%'
    keys = [f'@keyframes s{i} {{ 0%, {at(t0)} {{ opacity: 0; }} {at(t0 + 0.01)}, 98% {{ opacity: 1; }} 100% {{ opacity: 0; }} }}' for i, (t0, _) in enumerate(rows)]
    for i, n, t0, start, dur in typing:
        keys.append(f'@keyframes k{i} {{ 0%, {at(start)} {{ transform: translateX(0); animation-timing-function: steps({n}, end); }} {at(start + dur)}, 100% {{ transform: translateX({n * CW:.1f}px); }} }}')
        keys.append(f'@keyframes v{i} {{ 0%, {at(t0)} {{ opacity: 0; }} {at(t0 + 0.01)}, {at(start + dur + 0.25)} {{ opacity: 1; }} {at(start + dur + 0.26)}, 100% {{ opacity: 0; }} }}')
    rows = [f'<g style="animation-name:s{i}">{markup}</g>' for i, (_, markup) in enumerate(rows)]
    H = TOP + row * LH + 24
    css = f'''
.mono {{ font-size: {FS}px; }}
.ttl {{ font-size: 12px; fill: {COMMENT}; }}
g, rect {{ animation-duration: {T:.2f}s; animation-iteration-count: infinite; animation-timing-function: linear; }}
{chr(10).join(keys)}
.blink {{ animation: blink 1s steps(1) infinite; }}
@keyframes blink {{ 50% {{ opacity: 0; }} }}
'''
    write('terminal.svg', W, H, 'Terminal: Mithil Batra, CS undergrad at NIT Delhi (CGPA 8.93), Software Engineering Intern at HSBC, works on backend, full-stack, machine learning and open source',
          '', css, window(W, H, 'mithil@nit-delhi: ~ — zsh', ''.join(rows)))


def window(w, h, title, body):
    """macOS-style terminal window shared by the terminal, heatmap and LeetCode cards. Needs a .ttl rule in the card's CSS."""
    return f'''<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="{BG}"/>
<rect x="1" y="1" width="{w - 2}" height="38" rx="12" fill="{BG2}"/><rect x="1" y="26" width="{w - 2}" height="13" fill="{BG2}"/>
<circle cx="24" cy="20" r="6.5" fill="{RED}"/><circle cx="46" cy="20" r="6.5" fill="{YELLOW}"/><circle cx="68" cy="20" r="6.5" fill="{GREEN}"/>
<text x="{w / 2}" y="24" text-anchor="middle" class="mono ttl">{title}</text>
{body}
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="none" stroke="{BORDER}" stroke-width="2"/>'''


def stats():
    W, H, GAP, TH, HC, BASE = 860, 160, 16, 140, 56, 88
    TW = (W - 3 * GAP) / 4
    tiles = [('1000', '+', 'DSA PROBLEMS SOLVED', YELLOW), ('99.467', '', 'JEE MAIN PERCENTILE', BLUE),
             ('8.93', '', 'CGPA · NIT DELHI', GREEN), ('5376', '', 'JEE ADVANCED AIR', PURPLE)]
    defs, body = [], []
    for i, (value, suffix, label, color) in enumerate(tiles):
        x = i * (TW + GAP)
        chars = value + suffix
        widths = [13 if ch == '.' else 28 for ch in chars]
        cx = x + TW / 2 - sum(widths) / 2
        body.append(f'<rect x="{x + 1:.1f}" y="11" width="{TW - 2:.1f}" height="{TH}" rx="14" fill="{BG}" stroke="{BORDER}" stroke-width="1.5"/>'
                    f'<rect x="{x + 24:.1f}" y="11" width="28" height="3" rx="1.5" fill="{color}"/>')
        col_delay = 0.3 + i * 0.25
        for j, (ch, cw) in enumerate(zip(chars, widths)):
            mid, cx = cx + cw / 2, cx + cw
            if ch.isdigit():
                d = int(ch)
                defs.append(f'<clipPath id="c{i}{j}"><rect x="{mid - cw / 2:.1f}" y="{BASE - 44}" width="{cw}" height="{HC}"/></clipPath>')
                strip = ''.join(f'<text x="{mid:.1f}" y="{BASE + k * HC}" text-anchor="middle">{k % 10}</text>' for k in range(20))
                body.append(f'<g clip-path="url(#c{i}{j})"><g class="roll" style="transform:translateY(-{(10 + d) * HC}px);animation-delay:{col_delay + j * 0.2:.2f}s">{strip}</g></g>')
            else:
                fill = f' fill="{color}"' if ch == '+' else ''
                body.append(f'<text x="{mid:.1f}" y="{BASE}" text-anchor="middle"{fill}>{ch}</text>')
        body.append(f'<text x="{x + TW / 2:.1f}" y="124" text-anchor="middle" class="lbl">{escape(label)}</text>')
    css = f'''
text {{ font-size: 44px; font-weight: 700; fill: {FG}; font-variant-numeric: tabular-nums; }}
.lbl {{ font-size: 13px; font-weight: 700; letter-spacing: 1.4px; fill: {COMMENT}; }}
.roll {{ animation: roll 2.4s cubic-bezier(.15,.75,.25,1) both; }}
@keyframes roll {{ from {{ transform: translateY(0); }} }}
'''
    write('stats.svg', W, H, '1000+ DSA problems solved · 99.467 JEE Main percentile · 8.93 CGPA at NIT Delhi · JEE Advanced AIR 5376', ''.join(defs), css, ''.join(body))


def footer():
    W, H = 1200, 170
    body = f'''
<text x="600" y="68" text-anchor="middle" font-size="34" font-weight="600" fill="{FG}">Thanks for visiting</text>
<text x="600" y="106" text-anchor="middle" font-size="22" fill="{COMMENT}">Open to conversations about backend systems, machine learning and building products end to end.</text>
<text x="600" y="142" text-anchor="middle" class="mono" font-size="18" fill="{BLUE}">mithil.batra05@gmail.com · linkedin.com/in/mithilbatra</text>'''
    write('footer.svg', W, H, 'Thanks for visiting. Open to conversations about backend systems, machine learning and building products end to end. mithil.batra05@gmail.com', CARD + BLUR, CARD_CSS, card(W, H, (200, 20), body))


# Each card needs a 1300×812 screenshot in assets/shots. url is what the browser frame shows: the live site, or localhost for self-hosted apps.
PROJECTS = [
    dict(file='hivemind', accent=YELLOW, kicker='01 · AI AGENTS', name='Hivemind', url='localhost:47213', shot='hivemind.jpg',
         desc=['Self-hosted orchestrator for coding agents:', 'plain-language tasks in, reviewed commits out.'],
         points=['Plans each task as a DAG of subtasks', 'Runs agents in isolated git worktrees', 'Tests, retries and a human approval gate'],
         stack=['Python', 'FastAPI', 'PostgreSQL', 'Redis', 'Next.js']),
    dict(file='algoforge', accent=PURPLE, kicker='02 · BACKEND · CODE JUDGE', name='AlgoForge', url='localhost:3000', shot='algoforge.jpg',
         desc=['Competitive programming platform with a real', 'sandboxed judge, timed OAs and an AI coach.'],
         points=['Code judged in disposable Docker sandboxes', 'Timed OA arena with deterministic scoring', 'AI hint coach that never writes the code'],
         stack=['Java', 'Spring Boot', 'Next.js', 'PostgreSQL', 'Docker']),
    dict(file='pitwall', accent=RED, kicker='03 · MACHINE LEARNING', name='Pit Wall', url='mithil-f1-pitwall.duckdns.org', shot='pitwall.jpg',
         desc=['F1 podium prediction and analytics dashboard', 'built on live FastF1 timing and telemetry data.'],
         points=['Walk-forward backtests across 3 seasons', 'Random Forest vs gradient boosting', 'Live FastF1 ingestion, daily retraining'],
         stack=['Python', 'Flask', 'scikit-learn', 'FastF1', 'Docker']),
    dict(file='twistlab', accent=CYAN, kicker='04 · 3D · WEB', name='TwistLab', url='mithilbatra.github.io/TwistLab', shot='twistlab.jpg',
         desc=['Seventeen twisty puzzles in 3D in the browser,', "from the 2×2 cube to the Rubik's Clock."],
         points=['Pieces generated from their real plane cuts', 'Algorithm player, lessons and a timer', 'Engine tested against known puzzle maths'],
         stack=['TypeScript', 'React', 'three.js', 'Zustand', 'Vitest']),
]


def browser(x, y, w, url, shot):
    """Browser window framing a real screenshot of the live site (16:10)."""
    ih = w * 10 / 16
    data = base64.b64encode((OUT / 'shots' / shot).read_bytes()).decode()
    return (f'<clipPath id="shot"><path d="M{x} {y + 34}h{w}v{ih - 12}a12 12 0 0 1-12 12H{x + 12}a12 12 0 0 1-12-12z"/></clipPath>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{ih + 34}" rx="12" fill="{BG2}" stroke="{BORDER}" stroke-width="1.5"/>'
            + ''.join(f'<circle cx="{x + 20 + i * 18}" cy="{y + 17}" r="5.5" fill="{c}"/>' for i, c in enumerate((RED, YELLOW, GREEN)))
            + f'<rect x="{x + w / 2 - 150}" y="{y + 7}" width="300" height="20" rx="10" fill="{SURFACE}"/>'
            f'<text x="{x + w / 2}" y="{y + 21}" text-anchor="middle" class="mono" font-size="13" fill="{COMMENT}">{escape(url)}</text>'
            f'<image x="{x}" y="{y + 34}" width="{w}" height="{ih}" preserveAspectRatio="xMidYMin slice" clip-path="url(#shot)" href="data:image/jpeg;base64,{data}"/>')


def project_card(p):
    W, H = 1200, 480
    a = p['accent']
    body = [f'<text x="56" y="92" class="mono" font-size="15" letter-spacing="3" fill="{a}">{escape(p["kicker"])}</text>',
            f'<text x="56" y="146" font-size="44" font-weight="700" fill="{FG}">{escape(p["name"])}</text>']
    body += [f'<text x="56" y="{190 + i * 30}" font-size="21" fill="{COMMENT}">{escape(line)}</text>' for i, line in enumerate(p['desc'])]
    for i, point in enumerate(p['points']):
        y = 284 + i * 36
        body.append(f'<circle cx="62" cy="{y - 7}" r="4.5" fill="{a}"/><text x="80" y="{y}" font-size="19" fill="{FG}">{escape(point)}</text>')
    x, y = 56, 392
    for name in p['stack']:
        w = len(name) * 9.4 + 32
        if x + w > 560:
            x, y = 56, y + 42
        body.append(f'<rect x="{x}" y="{y}" width="{w:.0f}" height="34" rx="17" fill="{a}" fill-opacity=".1" stroke="{a}" stroke-opacity=".45"/>'
                    f'<text x="{x + w / 2:.0f}" y="{y + 23}" text-anchor="middle" font-size="16" fill="{FG}">{escape(name)}</text>')
        x += w + 8
    body.append(browser(588, 44, 572, p['url'], p['shot']))
    label = f'{p["name"]}: {" ".join(p["desc"])} ' + '; '.join(p['points']) + '. Built with ' + ', '.join(p['stack']) + '.'
    write(f'project-{p["file"]}.svg', W, H, label, CARD + BLUR, '', card(W, H, (990, 240), ''.join(body), tint=a))


def projects():
    for p in PROJECTS:
        project_card(p)


STATS_QUERY = """query($login: String!) { user(login: $login) { login createdAt
  repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) { totalCount nodes { stargazerCount
    languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } } } }
  contributionsCollection { totalCommitContributions contributionCalendar { totalContributions
    weeks { contributionDays { date contributionCount contributionLevel } } } }
  pullRequests(states: MERGED) { totalCount } } }"""
CALENDAR_QUERY = """query($login: String!, $from: DateTime!, $to: DateTime!) { user(login: $login) {
  contributionsCollection(from: $from, to: $to) { contributionCalendar { weeks { contributionDays { date contributionCount } } } } } }"""


def graphql(token, query, variables):
    req = urllib.request.Request('https://api.github.com/graphql', json.dumps({'query': query, 'variables': variables}).encode(),
                                 {'Authorization': f'bearer {token}', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if 'errors' in data:
        raise SystemExit(f'GitHub API error: {data["errors"]}')
    return data['data']['user']


def fetch_stats(login, token):
    user = graphql(token, STATS_QUERY, {'login': login})
    now = datetime.now(timezone.utc)
    today, days = now.date().isoformat(), {}
    # The API serves at most one year of calendar per query, so fetch each calendar year since the account was created.
    for year in range(int(user['createdAt'][:4]), now.year + 1):
        to = min(f'{year}-12-31T23:59:59Z', now.strftime('%Y-%m-%dT%H:%M:%SZ'))
        cal = graphql(token, CALENDAR_QUERY, {'login': login, 'from': f'{year}-01-01T00:00:00Z', 'to': to})
        for week in cal['contributionsCollection']['contributionCalendar']['weeks']:
            days.update((d['date'], d['contributionCount']) for d in week['contributionDays'] if d['date'] <= today)
    user['days'] = sorted(days.items())
    return user


def streaks(days):
    """Total contributions, and the current and longest streaks as (days, first date, last date), from [(iso date, count)]
    sorted by date with no gaps. A last day (today) with no contributions yet does not break the current streak.

    >>> streaks([('2026-01-01', 2), ('2026-01-02', 1), ('2026-01-03', 0), ('2026-01-04', 3), ('2026-01-05', 0)])
    (6, (1, '2026-01-04', '2026-01-04'), (2, '2026-01-01', '2026-01-02'))
    >>> streaks([('2026-01-01', 1), ('2026-01-02', 0), ('2026-01-03', 0)])
    (1, (0, None, None), (1, '2026-01-01', '2026-01-01'))
    """
    longest, run = (0, None, None), (0, None, None)
    for date, count in days:
        run = (run[0] + 1, run[1] or date, date) if count else (0, None, None)
        longest = max(longest, run, key=lambda s: s[0])
    end = len(days) - 1 - (bool(days) and days[-1][1] == 0)
    start = end
    while start >= 0 and days[start][1]:
        start -= 1
    current = (end - start, days[start + 1][0], days[end][0]) if end > start else (0, None, None)
    return sum(c for _, c in days), current, longest


def day(iso):
    d = date.fromisoformat(iso)
    return f'{d:%b} {d.day}' + ('' if d.year == datetime.now(timezone.utc).year else f', {d.year}')


def span(streak):
    return day(streak[1]) if streak[1] == streak[2] else f'{day(streak[1])} – {day(streak[2])}'


def github_stats(user):
    W, H = 860, 334
    total_all, current, longest = streaks(user['days'])
    first = next((d for d, c in user['days'] if c), None)
    tiles = [(f'{total_all:,}', 'Total contributions', f'{day(first)} – Present' if first else ''),
             (current[0], 'Current streak', span(current) if current[0] else 'No streak right now'),
             (longest[0], 'Longest streak', span(longest) if longest[0] else '')]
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
    body = [f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="14" fill="{BG}" stroke="{BORDER}" stroke-width="1.5"/>']
    for i, (value, name, dates) in enumerate(tiles):
        cx = W * (2 * i + 1) // 6
        body.append(f'<text x="{cx}" y="64" text-anchor="middle" class="big">{value}</text>'
                    f'<text x="{cx}" y="90" text-anchor="middle" class="t{" cur" if i == 1 else ""}">{name}</text>'
                    f'<text x="{cx}" y="112" text-anchor="middle" class="p">{dates}</text>')
    body += [f'<line x1="{W // 3}" y1="34" x2="{W // 3}" y2="106" stroke="{BORDER}"/><line x1="{2 * W // 3}" y1="34" x2="{2 * W // 3}" y2="106" stroke="{BORDER}"/>',
             f'<line x1="32" y1="138" x2="{W - 32}" y2="138" stroke="{BORDER}"/>',
             # The activity and languages panel keeps its own coordinates, moved down below the streak strip.
             '<g transform="translate(0 124)">',
             f'<text x="32" y="42" class="h">GitHub activity</text><text x="452" y="42" class="h">Top languages</text>',
             f'<line x1="420" y1="28" x2="420" y2="182" stroke="{BORDER}"/>']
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
.big {{ font-size: 34px; font-weight: 700; fill: {FG}; font-variant-numeric: tabular-nums; }}
.t {{ font-size: 15px; font-weight: 600; fill: {COMMENT}; }}
.cur {{ fill: {BLUE}; }}
'''
    label = (f'GitHub activity: {total_all:,} total contributions, current streak {current[0]} day{"s" * (current[0] != 1)}, longest streak {longest[0]} days, '
             + ', '.join(f'{k} {v}' for k, v in rows) + '. Top languages: ' + ', '.join(n for n, _ in top))
    write('github-stats.svg', W, H, label, '', css, ''.join(body) + '</g>')


# The heatmap and LeetCode cards are adapted from github.com/Abhishek6122008's profile, in this profile's window and colours.
# Animations run "both" ways from a hidden start, so with reduced motion everything still shows.
TERM_CSS = f'''
text {{ font-family: {MONO}; }}
.ttl {{ font-size: 12px; fill: {COMMENT}; }}
.fin {{ animation: fin .6s ease-out both; }}
@keyframes fin {{ from {{ opacity: 0; }} }}
'''
LEVELS = {'NONE': 0, 'FIRST_QUARTILE': 1, 'SECOND_QUARTILE': 2, 'THIRD_QUARTILE': 3, 'FOURTH_QUARTILE': 4}
HEAT = [SURFACE, '#0e4429', '#006d32', '#26a641', '#39d353', '#69f0a0']  # GitHub's dark greens; the last marks the best day


def calendar_days(user):
    """Last year's contribution total and days up to today, as GitHub's own contribution graph shows them."""
    cal = user['contributionsCollection']['contributionCalendar']
    today = datetime.now(timezone.utc).date().isoformat()
    return cal['totalContributions'], [d for w in cal['weeks'] for d in w['contributionDays'] if d['date'] <= today]


def busiest_weekday(days):
    by_weekday = [0] * 7
    for d in days:
        by_weekday[date.fromisoformat(d['date']).weekday()] += d['contributionCount']
    return day_name[by_weekday.index(max(by_weekday))]


def heatmap(user):
    W, H, CELL, STEP = 860, 276, 11, 14  # fits the 54 weeks a year can span
    total, days = calendar_days(user)
    first = date.fromisoformat(days[0]['date'])
    start = first - timedelta(days=(first.weekday() + 1) % 7)  # back up to Sunday
    cols = (date.fromisoformat(days[-1]['date']) - start).days // 7 + 1
    grid_w = cols * STEP - (STEP - CELL)
    x0, y0 = (W - grid_w) / 2 + 12, 92
    best = max(days, key=lambda d: d['contributionCount'])
    cells, clip, months, last_month = [], [], [], None
    for d in days:
        dt = date.fromisoformat(d['date'])
        c, r = divmod((dt - start).days, 7)
        x, y = x0 + c * STEP, y0 + r * STEP
        n = d['contributionCount']
        lvl = 5 if n and n == best['contributionCount'] else LEVELS[d['contributionLevel']]
        cells.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" rx="2.5" fill="{HEAT[lvl]}" class="c" '
                     f'style="animation-delay:{(c + r * 1.5) * 0.018:.3f}s"><title>{n} on {d["date"]}</title></rect>')
        clip.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" rx="2.5"/>')
        if r == 0 and dt.month != last_month and dt.day <= 7 and c < cols - 2:
            months.append(f'<text x="{x:.1f}" y="{y0 - 9}" font-size="11" fill="{COMMENT}">{dt:%b}</text>')
            last_month = dt.month
    weekdays = ''.join(f'<text x="{x0 - 10}" y="{y0 + r * STEP + 10}" font-size="10" fill="{COMMENT}" text-anchor="end">{n}</text>'
                       for r, n in ((1, 'Mon'), (3, 'Wed'), (5, 'Fri')))
    lx, ly = x0 + grid_w - 6 * STEP - 40, y0 + 7 * STEP + 14
    legend = (f'<text x="{lx - 8}" y="{ly + 10}" font-size="11" fill="{COMMENT}" text-anchor="end">Less</text>'
              + ''.join(f'<rect x="{lx + i * STEP}" y="{ly}" width="{CELL}" height="{CELL}" rx="2.5" fill="{p}"/>' for i, p in enumerate(HEAT))
              + f'<text x="{lx + 6 * STEP + 4}" y="{ly + 10}" font-size="11" fill="{COMMENT}">More</text>')
    # Streaks are already on the stats card above, so this footer shows other numbers.
    stats = [(f'{total:,}', 'contributions', GREEN),
             (f'{sum(1 for d in days if d["contributionCount"])}', 'active days', CYAN),
             (busiest_weekday(days), 'busiest weekday', PURPLE),
             (f'{best["contributionCount"]}', f'best day · {date.fromisoformat(best["date"]):%b %d}', ORANGE)]
    foot, sx = [], x0
    for i, (v, label, color) in enumerate(stats):
        foot.append(f'<g class="fin" style="animation-delay:{1.6 + i * 0.15:.2f}s"><text x="{sx:.1f}" y="{H - 26}" font-size="15" font-weight="700" fill="{color}">{v}'
                    f'<tspan font-size="11" font-weight="400" fill="{COMMENT}" dx="6">{label}</tspan></text></g>')
        sx += (len(v) + len(label)) * 7.2 + 44
    defs = (f'<linearGradient id="sweep" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset="0.5" stop-color="#fff" stop-opacity="0.22"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<clipPath id="gridClip">{"".join(clip)}</clipPath>')
    css = TERM_CSS + '''
.c { transform-box: fill-box; transform-origin: center; animation: pop .45s cubic-bezier(.2,1.6,.4,1) both; }
@keyframes pop { from { opacity: 0; transform: scale(.2); } }
'''
    body = f'''<g transform="translate(0 6)">
<text x="{x0}" y="{y0 - 34}" font-size="13" fill="{FG}"><tspan fill="{GREEN}">$</tspan> git log --since="1 year ago" | heatmap</text>
{''.join(months)}{weekdays}
{''.join(cells)}
<g clip-path="url(#gridClip)"><rect x="{x0 - 160}" y="{y0}" width="160" height="{7 * STEP}" fill="url(#sweep)">
  <animate attributeName="x" values="{x0 - 160};{x0 + grid_w + 160}" begin="2.2s" dur="3.2s" repeatCount="indefinite"/></rect></g>
{legend}
{''.join(foot)}</g>'''
    label = f'Contribution heatmap for the last year: {total:,} contributions, best day {best["contributionCount"]} on {best["date"]}'
    write('contrib-heatmap.svg', W, H, label, defs, css, window(W, H, 'contributions.sh', body))


SKY_TOP = ['#1f2630', '#1a6b3c', '#1f9a4b', '#33c25a', '#5ae27a', '#9dffbe']
SKY_LEFT = ['#171d25', '#0f4a29', '#137034', '#22903f', '#36ad54', '#6fe597']
SKY_RIGHT = ['#12171e', '#0a3520', '#0d5226', '#196c30', '#26843f', '#4cc173']


def skyline(user):
    """Last year's contributions as an isometric city: one column per day, its height the square root of the day's count."""
    W, H, HMAX, INSET = 860, 476, 105, 0.1
    IX, IY, JX, JY = 11.2, 4.8, -11.2, 6.0  # screen steps for +1 week and +1 weekday
    total, days = calendar_days(user)
    first, last = date.fromisoformat(days[0]['date']), date.fromisoformat(days[-1]['date'])
    start = first - timedelta(days=(first.weekday() + 1) % 7)  # back up to Sunday
    cols = (last - start).days // 7 + 1
    peak = max(1, max(d['contributionCount'] for d in days))
    ox, oy = (W - (cols + 7) * IX) / 2 + 7 * IX - 10, 92

    def at(i, j, h=0.0):
        return ox + i * IX + j * JX, oy + i * IY + j * JY - h

    def poly(pts, fill):
        return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="{fill}"/>'

    # Painter's order: far columns first, so nearer ones are drawn over them.
    cells = sorted((divmod((date.fromisoformat(d['date']) - start).days, 7) + (d,) for d in days), key=lambda t: (t[0] + t[1], t[1]))
    out, beacon_at, a, b = [], None, INSET, 1 - INSET
    for i, j, d in cells:
        n = d['contributionCount']
        h = 3 + math.sqrt(n / peak) * HMAX if n else 0
        top = [at(i + a, j + a, h), at(i + b, j + a, h), at(i + b, j + b, h), at(i + a, j + b, h)]
        style, tip = f'style="animation-delay:{0.4 + i * 0.035 + j * 0.03:.2f}s"', f'<title>{n} contributions on {d["date"]}</title>'
        if not n:
            out.append(f'<g class="fin" {style}>{poly(top, SKY_TOP[0])}{tip}</g>')
            continue
        lvl = 5 if n == peak else LEVELS[d['contributionLevel']]
        left = [at(i + a, j + b, h), at(i + b, j + b, h), at(i + b, j + b), at(i + a, j + b)]
        right = [at(i + b, j + a, h), at(i + b, j + b, h), at(i + b, j + b), at(i + b, j + a)]
        out.append(f'<g class="b" {style}>{poly(left, SKY_LEFT[lvl])}{poly(right, SKY_RIGHT[lvl])}{poly(top, SKY_TOP[lvl])}{tip}</g>')
        if n == peak and beacon_at is None:
            beacon_at = (at(i + 0.5, j + 0.5, h), d)
    months, seen, ang = [], set(), math.degrees(math.atan2(IY, IX))
    for i, j, d in cells:
        dt = date.fromisoformat(d['date'])
        if j == 0 and dt.day <= 7 and (dt.year, dt.month) not in seen and i < cols - 2:
            seen.add((dt.year, dt.month))
            x, y = at(i + 0.2, 7.5)
            months.append(f'<text x="{x:.1f}" y="{y + 8:.1f}" font-size="10" fill="{COMMENT}" transform="rotate({ang:.1f} {x:.1f} {y + 8:.1f})">{dt:%b}</text>')
    beacon = ''
    if beacon_at:
        (bx, by), bd = beacon_at
        beacon = f'''<g class="fin" style="animation-delay:3.2s">
<rect x="{bx - 1.5:.1f}" y="{by - 46:.1f}" width="3" height="46" fill="url(#beam)"/>
<circle cx="{bx:.1f}" cy="{by - 48:.1f}" r="4" fill="{ORANGE}"><animate attributeName="r" values="3;6;3" dur="1.6s" repeatCount="indefinite"/></circle>
<circle cx="{bx:.1f}" cy="{by - 48:.1f}" r="4" fill="none" stroke="{ORANGE}"><animate attributeName="r" values="4;16" dur="1.6s" repeatCount="indefinite"/><animate attributeName="opacity" values="0.9;0" dur="1.6s" repeatCount="indefinite"/></circle>
<text x="{bx + 12:.1f}" y="{by - 52:.1f}" font-size="11" fill="{ORANGE}">peak {bd["contributionCount"]} · {date.fromisoformat(bd["date"]):%b %d}</text></g>'''
    _, current, longest = streaks([(d['date'], d['contributionCount']) for d in days])
    plural = lambda n: f'{n} day{"" if n == 1 else "s"}'
    rows = [('current streak', plural(current[0]), CYAN), ('longest streak', plural(longest[0]), PURPLE),
            ('active days', f'{sum(1 for d in days if d["contributionCount"])} / {len(days)}', GREEN),
            ('busiest weekday', busiest_weekday(days), ORANGE)]
    stats = ''.join(f'<g class="fin" style="animation-delay:{2.6 + k * 0.15:.2f}s"><text x="36" y="{366 + k * 22}" font-size="12" fill="{COMMENT}">{label}'
                    f'<tspan x="168" fill="{c}" font-weight="700">{v}</tspan></text></g>' for k, (label, v, c) in enumerate(rows))
    gx, gy = at(cols / 2, 3.5)
    defs = (f'<radialGradient id="glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="{GREEN}" stop-opacity="0.16"/>'
            f'<stop offset="1" stop-color="{GREEN}" stop-opacity="0"/></radialGradient>'
            f'<linearGradient id="beam" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{ORANGE}" stop-opacity="0.9"/>'
            f'<stop offset="1" stop-color="{ORANGE}" stop-opacity="0"/></linearGradient>' + grad('txt', [(0, GREEN), (1, CYAN)]))
    css = TERM_CSS + '''
.b { transform-box: fill-box; transform-origin: 50% 100%; animation: grow .9s cubic-bezier(.2,1.3,.4,1) both; }
@keyframes grow { from { transform: scaleY(0); } }
'''
    body = f'''<g transform="translate(0 6)">
<ellipse cx="{gx:.0f}" cy="{gy:.0f}" rx="380" ry="170" fill="url(#glow)"/>
<text x="36" y="62" font-size="13" fill="{FG}"><tspan fill="{GREEN}">$</tspan> ./skyline --user {escape(user['login'])} --3d</text>
{''.join(out)}
{''.join(months)}
{beacon}
<g class="fin" style="animation-delay:2.4s" text-anchor="end">
<text x="{W - 36}" y="98" font-size="44" font-weight="800" fill="url(#txt)">{total:,}</text>
<text x="{W - 36}" y="120" font-size="13" fill="{FG}">contributions in the last year</text>
<text x="{W - 36}" y="139" font-size="11" fill="{COMMENT}">{first:%b %Y} → {last:%b %Y}</text></g>
{stats}</g>'''
    label = f'3D skyline of the last year of contributions: {total:,} contributions, current streak {plural(current[0])}, longest {plural(longest[0])}'
    write('contrib-skyline.svg', W, H, label, defs, css, window(W, H, 'skyline.sh', body))


LEETCODE_USER = 'mithilbatra'
LC_QUERY = """query($u: String!) { allQuestionsCount { difficulty count }
  matchedUser(username: $u) { profile { ranking } submitStatsGlobal { acSubmissionNum { difficulty count } }
    problemsSolvedBeatsStats { difficulty percentage } userCalendar { streak totalActiveDays submissionCalendar } badges { displayName }
    languageProblemCount { languageName problemsSolved }
    tagProblemCounts { advanced { tagName problemsSolved } intermediate { tagName problemsSolved } fundamental { tagName problemsSolved } } }
  userContestRanking(username: $u) { attendedContestsCount rating topPercentage } }"""
LC, EASY, MEDIUM, HARD = '#ffa116', '#00b8a3', '#ffc01e', '#ff375f'
DIFFS = [('Easy', EASY), ('Medium', MEDIUM), ('Hard', HARD)]
CH = 6.6  # monospace advance at 11px


def fetch_leetcode(username):
    req = urllib.request.Request('https://leetcode.com/graphql', json.dumps({'query': LC_QUERY, 'variables': {'u': username}}).encode(),
                                 {'Content-Type': 'application/json', 'Referer': f'https://leetcode.com/u/{username}/', 'User-Agent': 'Mozilla/5.0 profile-cards'})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)['data']
    user = data['matchedUser']
    if not user:
        raise ValueError(f'LeetCode user {username!r} not found')
    cal = {datetime.fromtimestamp(int(ts), timezone.utc).date().isoformat(): n
           for ts, n in json.loads(user['userCalendar']['submissionCalendar'] or '{}').items()}
    today = datetime.now(timezone.utc).date()
    last_year = [(d.isoformat(), cal.get(d.isoformat(), 0)) for d in (today - timedelta(days=n) for n in range(365, -1, -1))]
    tags = {t['tagName']: t['problemsSolved'] for level in user['tagProblemCounts'].values() for t in level}
    langs = sorted(user['languageProblemCount'], key=lambda l: -l['problemsSolved'])
    return {'username': username,
            'solved': {s['difficulty']: s['count'] for s in user['submitStatsGlobal']['acSubmissionNum']},
            'total': {q['difficulty']: q['count'] for q in data['allQuestionsCount']},
            'beats': {b['difficulty']: b['percentage'] for b in user['problemsSolvedBeatsStats'] or [] if b['percentage'] is not None},
            'ranking': user['profile']['ranking'],
            'contest': data['userContestRanking'],
            'current_streak': streaks(last_year)[1][0],
            'max_streak': user['userCalendar']['streak'],
            'active_days': user['userCalendar']['totalActiveDays'],
            'badge': next((b['displayName'] for b in user['badges']), ''),
            'language': langs[0]['languageName'] if langs else '',
            'top_tags': sorted(tags.items(), key=lambda t: -t[1])[:8],
            'calendar': cal}


def lc_donut(lc, cx, cy, r):
    solved = [lc['solved'].get(d, 0) for d, _ in DIFFS]
    total, circ = sum(solved) or 1, 2 * math.pi * r
    gap = 3 if sum(1 for s in solved if s) > 1 else 0
    out, cum = [f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{BORDER}" stroke-width="10"/>'], 0.0
    for k, ((_, color), n) in enumerate(zip(DIFFS, solved)):
        seg = circ * n / total
        if seg > gap:
            out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="10" stroke-dasharray="0 {circ:.1f}" '
                       f'stroke-dashoffset="{-cum:.1f}" transform="rotate(-90 {cx} {cy})">'
                       f'<animate attributeName="stroke-dasharray" from="0 {circ:.1f}" to="{seg - gap:.1f} {circ:.1f}" begin="{0.6 + k * 0.45:.2f}s" dur="0.7s" fill="freeze" '
                       f'calcMode="spline" keySplines=".3 .7 .3 1" keyTimes="0;1"/></circle>')
        cum += seg
    out.append(f'<g class="fin" style="animation-delay:.4s" text-anchor="middle">'
               f'<text x="{cx}" y="{cy + 6}" font-size="34" font-weight="800" fill="{FG}">{lc["solved"].get("All", total)}</text>'
               f'<text x="{cx}" y="{cy + 26}" font-size="11" fill="{COMMENT}">solved</text></g>')
    return ''.join(out)


def lc_bars(lc, x, y, bw):
    out = []
    for k, (d, color) in enumerate(DIFFS):
        ry, beats = y + k * 52, lc['beats'].get(d)
        right = (f'<text x="{x + bw}" y="{ry}" font-size="11" fill="{COMMENT}" text-anchor="end">beats '
                 f'<tspan fill="{color}" font-weight="700">{beats:.1f}%</tspan></text>' if beats is not None else '')
        fill = bw * (beats if beats is not None else 100 * lc['solved'].get(d, 0) / max(1, lc['total'].get(d, 1))) / 100
        out.append(f'<g class="fin" style="animation-delay:{0.5 + k * 0.15:.2f}s">'
                   f'<text x="{x}" y="{ry}" font-size="13" font-weight="700" fill="{color}">{d}</text>'
                   f'<text x="{x + 72}" y="{ry}" font-size="15" font-weight="700" fill="{FG}">{lc["solved"].get(d, 0)}'
                   f'<tspan font-size="11" font-weight="400" fill="{COMMENT}"> / {lc["total"].get(d, 0):,}</tspan></text>{right}'
                   f'<rect x="{x}" y="{ry + 10}" width="{bw}" height="6" rx="3" fill="{BORDER}"/>'
                   f'<rect x="{x}" y="{ry + 10}" width="0" height="6" rx="3" fill="{color}">'
                   f'<animate attributeName="width" from="0" to="{fill:.1f}" begin="{0.9 + k * 0.2:.2f}s" dur="1.1s" fill="freeze" '
                   f'calcMode="spline" keySplines=".2 .8 .2 1" keyTimes="0;1"/></rect></g>')
    return ''.join(out)


def lc_contest(lc, x, y):
    c = lc['contest']
    if c and c['attendedContestsCount']:
        rows = [f'<text x="{x}" y="{y}" font-size="11" fill="{COMMENT}">contest rating</text>',
                f'<text x="{x}" y="{y + 40}" font-size="40" font-weight="800" fill="url(#lcGrad)">{round(c["rating"])}</text>',
                f'<text x="{x}" y="{y + 64}" font-size="12" fill="{FG}">top {c["topPercentage"]:g}%<tspan fill="{COMMENT}">  ·  {c["attendedContestsCount"]} contests</tspan></text>']
    else:
        rows = [f'<text x="{x}" y="{y}" font-size="11" fill="{COMMENT}">global rank</text>',
                f'<text x="{x}" y="{y + 40}" font-size="34" font-weight="800" fill="url(#lcGrad)">#{lc["ranking"]:,}</text>']
        if lc['badge']:
            rows.append(f'<text x="{x}" y="{y + 64}" font-size="12" fill="{LC}">&#9670; {escape(lc["badge"])}</text>')
    rows += [f'<text x="{x}" y="{y + 102}" font-size="20" font-weight="800" fill="{LC}">{lc["current_streak"]}d'
             f'<tspan font-size="11" font-weight="400" fill="{COMMENT}" dx="6">current streak</tspan></text>',
             f'<text x="{x}" y="{y + 124}" font-size="11" fill="{COMMENT}">{lc["max_streak"]}d best  ·  {lc["active_days"]} active days</text>']
    return ''.join(f'<g class="fin" style="animation-delay:{0.7 + k * 0.12:.2f}s">{r}</g>' for k, r in enumerate(rows))


def lc_weekly(lc, x0, base, width, hmax):
    cal = {date.fromisoformat(d): n for d, n in lc['calendar'].items()}
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=364)
    start -= timedelta(days=(start.weekday() + 1) % 7)  # back up to Sunday
    weeks = (today - start).days // 7 + 1
    counts = [sum(cal.get(start + timedelta(days=w * 7 + i), 0) for i in range(7)) for w in range(weeks)]
    peak, step = max(counts) or 1, width / weeks
    out, months, last = [], [], None
    for w, n in enumerate(counts):
        x, wk = x0 + w * step, start + timedelta(days=w * 7)
        tip = f'<title>{n} submissions · week of {wk:%b %d}</title>'
        if n:
            h = 4 + (hmax - 4) * n / peak
            out.append(f'<rect class="b" style="animation-delay:{1.2 + w * 0.02:.2f}s" x="{x:.1f}" y="{base - h:.1f}" width="{step - 3.5:.1f}" '
                       f'height="{h:.1f}" rx="2" fill="url(#barGrad)" opacity="{0.45 + 0.55 * n / peak:.2f}">{tip}</rect>')
        else:
            out.append(f'<rect x="{x:.1f}" y="{base - 2}" width="{step - 3.5:.1f}" height="2" rx="1" fill="{BORDER}">{tip}</rect>')
        for i in range(7):
            d = wk + timedelta(days=i)
            if d.day == 1 and d.month != last and w < weeks - 2:
                months.append(f'<text x="{x:.1f}" y="{base + 15}" font-size="10" fill="{COMMENT}">{d:%b}</text>')
                last = d.month
    return ''.join(out + months), sum(counts)


def lc_chips(lc, x, y, xmax):
    out = []
    for k, (tag, n) in enumerate(lc['top_tags']):
        w = (len(tag) + len(str(n))) * CH + 26
        if x + w > xmax:
            break
        out.append(f'<g class="fin" style="animation-delay:{2.2 + k * 0.08:.2f}s">'
                   f'<rect x="{x:.1f}" y="{y - 14}" width="{w:.1f}" height="20" rx="10" fill="{BG2}" stroke="{BORDER}"/>'
                   f'<text x="{x + 10:.1f}" y="{y}" font-size="11" fill="{FG}">{escape(tag)}<tspan dx="6" fill="{LC}">{n}</tspan></text></g>')
        x += w + 8
    return ''.join(out)


def leetcode(lc):
    W, H = 860, 406
    u = escape(lc['username'])
    badge = escape(lc['badge']) if lc['contest'] and lc['contest']['attendedContestsCount'] else ''  # else lc_contest shows it
    bars, subs = lc_weekly(lc, 36, 322, W - 72, 46)
    note = f'  ·  mostly {escape(lc["language"])}' if lc['language'] else ''
    defs = (grad('lcGrad', [(0, LC), (1, MEDIUM)]) + grad('barGrad', [(0, MEDIUM), (1, LC)], 0, 1)
            + f'<radialGradient id="halo" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="{LC}" stop-opacity="0.14"/>'
              f'<stop offset="1" stop-color="{LC}" stop-opacity="0"/></radialGradient>')
    css = TERM_CSS + '''
.b { transform-box: fill-box; transform-origin: 50% 100%; animation: grow .7s cubic-bezier(.2,1.3,.4,1) both; }
@keyframes grow { from { transform: scaleY(0); } }
'''
    body = f'''<g transform="translate(0 6)">
<text x="36" y="62" font-size="13" fill="{FG}"><tspan fill="{LC}">$</tspan> leetcode --user {u} --stats</text>
<text x="{W - 36}" y="62" font-size="11" fill="{COMMENT}" text-anchor="end">leetcode.com/u/{u}</text>
<circle cx="132" cy="168" r="96" fill="url(#halo)"/>
{lc_donut(lc, 132, 168, 60)}
{lc_bars(lc, 248, 118, 300)}
<line x1="582" y1="96" x2="582" y2="238" stroke="{BORDER}"/>
{lc_contest(lc, 610, 106)}
<g class="fin" style="animation-delay:1s"><text x="36" y="262" font-size="11" fill="{COMMENT}">submissions per week  ·  <tspan fill="{FG}">{subs:,}</tspan> in the last year{note}</text></g>
{bars}
{lc_chips(lc, 36, 378, W - 36 - ((len(lc['badge']) + 2) * CH + 16 if badge else 0))}
{f'<g class="fin" style="animation-delay:2.6s"><text x="{W - 36}" y="378" font-size="11" fill="{LC}" text-anchor="end">&#9670; {badge}</text></g>' if badge else ''}</g>'''
    s = lc['solved']
    label = (f'LeetCode: {s.get("All", 0)} problems solved ({s.get("Easy", 0)} easy, {s.get("Medium", 0)} medium, {s.get("Hard", 0)} hard), '
             f'current streak {lc["current_streak"]} days, best streak {lc["max_streak"]} days, {subs:,} submissions in the last year')
    write('leetcode.svg', W, H, label, defs, css, window(W, H, 'leetcode.sh', body))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--github-stats']:
        OUT = Path(sys.argv[2])
        OUT.mkdir(parents=True, exist_ok=True)
        user = fetch_stats(os.environ.get('GITHUB_REPOSITORY_OWNER', 'Mithilbatra'), os.environ['GITHUB_TOKEN'])
        github_stats(user)
        heatmap(user)
        skyline(user)
        try:
            leetcode(fetch_leetcode(LEETCODE_USER))
        except (OSError, ValueError, KeyError, TypeError) as e:  # LeetCode sometimes blocks CI runners
            print(f'LeetCode fetch failed ({e}); keeping the previous leetcode.svg')
    else:
        for build in (hero, terminal, stats, projects, footer):
            build()
    print('wrote', ', '.join(sorted(p.name for p in OUT.glob('*.svg'))))
