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


BLUR = '<filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="60"/></filter>'


CARD_CSS = """
.rise { animation: rise 1s cubic-bezier(.2,.8,.2,1) both; }
@keyframes rise { from { opacity: 0; transform: translateY(12px); } }
"""


CUBE_COLORS = {(0, 1, 0): FG, (0, -1, 0): YELLOW, (1, 0, 0): RED, (-1, 0, 0): ORANGE, (0, 0, 1): GREEN, (0, 0, -1): BLUE}


def turn(v, axis, q):
    """Rotates an integer vector by q quarter turns (right-handed) about axis 0, 1 or 2 (x, y, z)."""
    v, (a, b) = list(v), [(1, 2), (2, 0), (0, 1)][axis]
    for _ in range(q % 4):
        v[a], v[b] = -v[b], v[a]
    return tuple(v)


def cube_states(moves):
    """Every sticker's colour, keyed by (cubie, face normal), before and after each R, U or F turn.

    >>> s = cube_states("R U R' U' " * 6)
    >>> len(s[0]), s[0] == s[-1] != s[1], s[1][((1, 1, 0), (0, 1, 0))] == GREEN  # R lifts the front column to the top
    (54, True, True)
    """
    span = (-1, 0, 1)
    state = {((x, y, z), n): CUBE_COLORS[n] for x in span for y in span for z in span for n in CUBE_COLORS
             if any(c and c == p for c, p in zip(n, (x, y, z)))}
    states = [state]
    for m in moves.split():
        axis, q = 'RUF'.index(m[0]), {'': -1, "'": 1, '2': 2}[m[1:]]
        state = {((turn(p, axis, q), turn(n, axis, q)) if p[axis] == 1 else (p, n)): c for (p, n), c in state.items()}
        states.append(state)
    return states


def cube_svg(cx, cy, a, moves=''):
    """Isometric Rubik's cube that plays the moves, then undoes them, on a loop. Returns (markup, css)."""
    P = lambda x, y, z: f'{cx + (x - z) * a * .866:.1f},{cy + (x + z) * a * .5 - y * a:.1f}'
    quad = lambda c, u, v, h: ' '.join(P(*(c[i] + su * h * u[i] + sv * h * v[i] for i in range(3))) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
    k = len(moves.split())
    undo = ' '.join(m[0] + {'': "'", "'": '', '2': '2'}[m[1:]] for m in reversed(moves.split()))
    states = cube_states(f'{moves} {undo}')[:max(1, 2 * k)]  # the last state is solved again, which the loop restart shows
    holds = [2.2] + [.42] * (k - 1) + [1.4] + [.42] * (k - 1) if k else [1]
    T = sum(holds)
    out, css = [], []
    for n, shade in (((1, 0, 0), .3), ((0, 1, 0), 0), ((0, 0, 1), .15)):
        axis = n.index(1)
        u, v = [tuple(int(j == i) for j in range(3)) for i in range(3) if i != axis]
        face = quad([1.5 * c for c in n], u, v, 1.5)
        out.append(f'<polygon points="{face}" fill="#0b0e14" stroke="#0b0e14" stroke-width="8" stroke-linejoin="round"/>')
        for p, m in states[0]:
            if m != n:
                continue
            seq, cls = [s[(p, n)] for s in states], ''
            if len(set(seq)) > 1:
                keys, t, prev = [], 0, None
                for col, d in zip(seq, holds):
                    if col != prev:
                        keys.append(f'{100 * t / T:.2f}% {{ fill: {col}; }}')
                    prev, t = col, t + d
                cls = f' class="c{len(css)}"'
                css.append(f'@keyframes c{len(css)} {{ {" ".join(keys)} }} .c{len(css)} {{ animation: c{len(css)} {T:.2f}s steps(1, end) infinite; }}')
            out.append(f'<polygon{cls} points="{quad([p[j] + .5 * n[j] for j in range(3)], u, v, .42)}" fill="{seq[0]}"/>')
        if shade:
            out.append(f'<polygon points="{face}" fill="#000" opacity="{shade}"/>')
    return ''.join(out), '\n'.join(css)


def hero():
    W, H, CW = 1200, 320, 11.4
    cube, cube_css = cube_svg(975, 172, 34, "R U' F R2 U F' R'")
    stars = ''.join(f'<circle class="tw" cx="{x}" cy="{y}" r="{r}" fill="{FG}" style="animation-delay:{d}s"/>' for x, y, r, d in
                    ((700, 84, 1.5, 0), (760, 262, 1, .8), (1128, 76, 1.5, 1.6), (1164, 236, 1, .4), (842, 64, 1, 2.1),
                     (1104, 292, 1.5, 1.2), (690, 188, 1, 2.6), (1176, 150, 1, .9), (808, 300, 1, 1.9)))
    cmd, n = mono_line([('$ ', PURPLE), ('./twistlab --scramble', FG)], 64, 270, CW)
    body = f'''<clipPath id="win"><rect x="1" y="39" width="{W - 2}" height="{H - 40}" rx="12"/></clipPath>
<g clip-path="url(#win)"><circle cx="975" cy="180" r="150" fill="{BLUE}" opacity=".16" filter="url(#blur)"/>{stars}</g>
<ellipse cx="975" cy="294" rx="96" ry="9" fill="#000" opacity=".4"/>{cube}
<g class="rise">
  <text x="64" y="104" class="mono" font-size="17" fill="{COMMENT}">// software engineer · CSE @ NIT Delhi</text>
  <text x="60" y="174" class="mono" font-size="66" font-weight="700" fill="{FG}">Mithil Batra</text>
</g>
<text x="64" y="218" class="mono rise" font-size="17" letter-spacing="3" style="animation-delay:.25s"><tspan fill="{BLUE}">BACKEND</tspan><tspan fill="{MUTED}"> / </tspan><tspan fill="{PURPLE}">FULL-STACK</tspan><tspan fill="{MUTED}"> / </tspan><tspan fill="{GREEN}">MACHINE LEARNING</tspan></text>
<g font-size="19" class="rise" style="animation-delay:.5s">{cmd}<rect class="blink" x="{64 + n * CW + 4:.1f}" y="254" width="{CW:.1f}" height="21" fill="{FG}"/></g>'''
    css = CARD_CSS + cube_css + f'''
.ttl {{ font-family: {MONO}; font-size: 16px; fill: {COMMENT}; }}
.tw {{ animation: tw 3s ease-in-out infinite; }}
@keyframes tw {{ 50% {{ opacity: .15; }} }}
.blink {{ animation: blink 1s steps(1) infinite; }}
@keyframes blink {{ 50% {{ opacity: 0; }} }}
'''
    write('hero.svg', W, H, "Mithil Batra: software engineer, CSE at NIT Delhi. Backend, full-stack and machine learning. A Rubik's cube scrambles and solves itself.",
          BLUR, css, window(W, H, 'mithil@github: ~', body))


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
    W, H, CW, LH = 1200, 296, 10.8, 32
    prompt = [('mithil', GREEN, True), ('@', FG), ('github', CYAN, True), (':~$ ', PURPLE)]
    lines = [[('# open to conversations about backend systems, ML and building products end to end', COMMENT)],
             prompt + [('./connect', FG)],
             [('  portfolio  ', COMMENT), ('mithil.me', BLUE)],
             [('  linkedin   ', COMMENT), ('linkedin.com/in/mithilbatra211205', BLUE)],
             [('  email      ', COMMENT), ('mithil.batra05@gmail.com', BLUE)],
             prompt + [('exit', FG)]]
    rows = []
    for i, segs in enumerate(lines):
        markup, n = mono_line(segs, 48, 92 + i * LH, CW)
        rows.append(f'<g class="fin" style="animation-delay:{.2 + i * .3:.1f}s">{markup}</g>')
    rows.append(f'<rect class="blink" x="{48 + n * CW + 4:.1f}" y="{92 + 5 * LH - 16}" width="{CW:.1f}" height="20" fill="{FG}"/>')
    cube, _ = cube_svg(1064, 172, 22)
    body = f'<clipPath id="win"><rect x="1" y="39" width="{W - 2}" height="{H - 40}" rx="12"/></clipPath><circle clip-path="url(#win)" cx="1064" cy="176" r="120" fill="{GREEN}" opacity=".12" filter="url(#blur)"/><ellipse cx="1064" cy="248" rx="62" ry="6" fill="#000" opacity=".4"/>{cube}<g font-size="18">{"".join(rows)}</g>'
    css = TERM_CSS + '.ttl { font-size: 16px; } .blink { animation: blink 1s steps(1) infinite; } @keyframes blink { 50% { opacity: 0; } }'
    write('footer.svg', W, H, 'Thanks for visiting. Open to conversations about backend systems, ML and building products end to end. Portfolio mithil.me, LinkedIn mithilbatra211205, email mithil.batra05@gmail.com',
          BLUR, css, window(W, H, 'mithil@github: ~', body))


# Icons in assets/icons come from skillicons.dev (github.com/tandpfun/skill-icons, MIT licence).
STACK = [('languages', 'Languages', GREEN, [('java', 'Java'), ('py', 'Python'), ('cpp', 'C++'), ('c', 'C'), ('ts', 'TypeScript'), ('js', 'JavaScript')]),
         ('backend', 'Backend & web', BLUE, [('spring', 'Spring Boot'), ('fastapi', 'FastAPI'), ('nodejs', 'Node.js'), ('nextjs', 'Next.js'), ('react', 'React'), ('threejs', 'three.js')]),
         ('data', 'Data & ML', PURPLE, [('postgres', 'PostgreSQL'), ('mysql', 'MySQL'), ('mongodb', 'MongoDB'), ('redis', 'Redis'), ('sklearn', 'scikit-learn'), ('opencv', 'OpenCV')]),
         ('cloud', 'Cloud & DevOps', YELLOW, [('gcp', 'GCP'), ('aws', 'AWS'), ('azure', 'Azure'), ('docker', 'Docker'), ('git', 'Git'), ('githubactions', 'Actions')])]


def stack():
    W, H = 600, 226
    for i, (file, title, color, tools) in enumerate(STACK, 1):
        slot = (W - 24) / len(tools)
        body = [f'<text x="28" y="80" font-size="17" font-weight="700" letter-spacing="1.5"><tspan fill="{COMMENT}">&gt; </tspan><tspan fill="{color}">{escape(title.upper())}</tspan></text>',
                f'<rect x="1" y="100" width="{W - 2}" height="1" fill="{BORDER}"/>']
        for j, (icon, name) in enumerate(tools):
            x = 12 + slot * (j + .5)
            data = base64.b64encode((OUT / 'icons' / f'{icon}.svg').read_bytes()).decode()
            body.append(f'<image x="{x - 26:.1f}" y="120" width="52" height="52" href="data:image/svg+xml;base64,{data}"/>'
                        f'<text x="{x:.1f}" y="198" text-anchor="middle" class="lbl">{escape(name)}</text>')
        css = TERM_CSS + f'.lbl {{ font-family: {SANS}; font-size: 15px; fill: {FG}; }}'
        write(f'stack-{file}.svg', W, H, f'{title}: ' + ', '.join(n for _, n in tools), '', css, window(W, H, f'~/stack/0{i}', ''.join(body)))


# Each card needs a 1300×812 screenshot in assets/shots.
PROJECTS = [
    dict(file='hivemind', accent=YELLOW, kicker='AI AGENTS', name='Hivemind', shot='hivemind.jpg',
         desc=['Self-hosted orchestrator for coding agents:', 'plain-language tasks in, reviewed commits out.'],
         stack=['Python', 'FastAPI', 'PostgreSQL', 'Redis', 'Next.js']),
    dict(file='algoforge', accent=PURPLE, kicker='BACKEND · CODE JUDGE', name='AlgoForge', shot='algoforge.jpg',
         desc=['Competitive programming platform with a real', 'sandboxed judge, timed OAs and an AI coach.'],
         stack=['Java', 'Spring Boot', 'Next.js', 'PostgreSQL', 'Docker']),
    dict(file='pitwall', accent=RED, kicker='MACHINE LEARNING', name='Pit Wall', shot='pitwall.jpg',
         desc=['F1 podium prediction and analytics dashboard', 'built on live FastF1 timing and telemetry data.'],
         stack=['Python', 'Flask', 'scikit-learn', 'FastF1', 'Docker']),
    dict(file='twistlab', accent=CYAN, kicker='3D · WEB', name='TwistLab', shot='twistlab.jpg',
         desc=['Seventeen twisty puzzles in 3D in the browser,', "from the 2×2 cube to the Rubik's Clock."],
         stack=['TypeScript', 'React', 'three.js', 'Zustand', 'Vitest']),
]


def project_card(i, p):
    W, H, a = 600, 430, p['accent']
    data = base64.b64encode((OUT / 'shots' / p['shot']).read_bytes()).decode()
    body = [f'<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BG}" stop-opacity="0"/><stop offset="1" stop-color="{BG}"/></linearGradient>',
            f'<clipPath id="strip"><rect x="2" y="39" width="{W - 4}" height="180"/></clipPath>',
            f'<image x="2" y="39" width="{W - 4}" height="180" preserveAspectRatio="xMidYMid slice" clip-path="url(#strip)" href="data:image/jpeg;base64,{data}"/>',
            f'<rect x="2" y="160" width="{W - 4}" height="60" fill="url(#fade)"/>',
            f'<text x="28" y="252" font-size="14" font-weight="700" letter-spacing="1.5" fill="{a}">&gt; {escape(p["kicker"])}</text>',
            f'<text x="28" y="292" class="sans" font-size="30" font-weight="700" fill="{FG}">{escape(p["name"])}</text>',
            f'<path d="M{W - 50} 290l14-14m-11 0h11v11" stroke="{a}" stroke-width="2.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>']
    body += [f'<text x="28" y="{326 + j * 24}" class="sans" font-size="17" fill="{COMMENT}">{escape(line)}</text>' for j, line in enumerate(p['desc'])]
    x = 28
    for name in p['stack']:
        w = len(name) * 7.8 + 20
        body.append(f'<rect x="{x:.1f}" y="376" width="{w:.1f}" height="28" rx="6" fill="{a}" fill-opacity=".1" stroke="{a}" stroke-opacity=".45"/>'
                    f'<text x="{x + w / 2:.1f}" y="395" text-anchor="middle" font-size="13" fill="{FG}">{escape(name)}</text>')
        x += w + 8
    css = TERM_CSS + f'.sans {{ font-family: {SANS}; }}'
    label = f'{p["name"]}: {" ".join(p["desc"])} Built with ' + ', '.join(p['stack']) + '.'
    write(f'project-{p["file"]}.svg', W, H, label, '', css, window(W, H, f'~/projects/0{i}', ''.join(body)))


def projects():
    for i, p in enumerate(PROJECTS, 1):
        project_card(i, p)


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
        for build in (hero, terminal, stats, projects, stack, footer):
            build()
    print('wrote', ', '.join(sorted(p.name for p in OUT.glob('*.svg'))))
