#!/usr/bin/env python3
"""Builds the SVGs used by README.md. Edit the content below, then run: python3 assets/generate.py

`python3 assets/generate.py --github-stats DIR` fetches live GitHub numbers (needs GITHUB_TOKEN) and writes DIR/github-stats.svg.
"""
import base64
import json
import os
import sys
import urllib.request
from datetime import date, datetime, timezone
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
    body = f'''<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="{BG}"/>
<rect x="1" y="1" width="{W - 2}" height="38" rx="12" fill="{BG2}"/><rect x="1" y="26" width="{W - 2}" height="13" fill="{BG2}"/>
<circle cx="24" cy="20" r="6.5" fill="{RED}"/><circle cx="46" cy="20" r="6.5" fill="{YELLOW}"/><circle cx="68" cy="20" r="6.5" fill="{GREEN}"/>
<text x="{W / 2}" y="24" text-anchor="middle" class="mono ttl">mithil@nit-delhi: ~ — zsh</text>
{''.join(rows)}
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="none" stroke="{BORDER}" stroke-width="2"/>'''
    write('terminal.svg', W, H, 'Terminal: Mithil Batra, CS undergrad at NIT Delhi (CGPA 8.93), Software Engineering Intern at HSBC, works on backend, full-stack, machine learning and open source', '', css, body)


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


STATS_QUERY = """query($login: String!) { user(login: $login) { createdAt
  repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) { totalCount nodes { stargazerCount
    languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } } } }
  contributionsCollection { totalCommitContributions contributionCalendar { totalContributions } }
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


if __name__ == '__main__':
    if sys.argv[1:2] == ['--github-stats']:
        OUT = Path(sys.argv[2])
        OUT.mkdir(parents=True, exist_ok=True)
        github_stats(fetch_stats(os.environ.get('GITHUB_REPOSITORY_OWNER', 'Mithilbatra'), os.environ['GITHUB_TOKEN']))
    else:
        for build in (hero, terminal, stats, projects, footer):
            build()
    print('wrote', ', '.join(sorted(p.name for p in OUT.glob('*.svg'))))
