#!/usr/bin/env python3
"""Build the Git Falcon animation from GitHub's real contribution calendar."""
import datetime as dt
import hashlib
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import xml.etree.ElementTree as ET

from generate_analytics import graphql, LOGIN

OUTPUT = Path('assets/git-falcon.svg')
README = Path('README.md')
IMAGE_URL = 'https://raw.githubusercontent.com/adityakadam1912/adityakadam1912/main/assets/git-falcon.svg'
LEVELS = {'NONE': 0, 'FIRST_QUARTILE': 1, 'SECOND_QUARTILE': 2, 'THIRD_QUARTILE': 3, 'FOURTH_QUARTILE': 4}
COLORS = {1: '#0e4429', 2: '#006d32', 3: '#26a641', 4: '#39d353'}


def fetch_calendar(today):
    first = today - dt.timedelta(days=364)
    query = '''query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){contributionsCollection(from:$from,to:$to){contributionCalendar{weeks{contributionDays{date contributionCount contributionLevel}}}}}}'''
    result = graphql(query, {'login': LOGIN, 'from': first.isoformat()+'T00:00:00Z', 'to': today.isoformat()+'T23:59:59Z'})
    user = result.get('user')
    if not user:
        raise ValueError('GitHub user not found')
    days = {}
    for week in user['contributionsCollection']['contributionCalendar']['weeks']:
        for day in week['contributionDays']:
            date = dt.date.fromisoformat(day['date'])
            if first <= date <= today:
                count, name = day['contributionCount'], day['contributionLevel']
                if not isinstance(count, int) or count < 0 or name not in LEVELS:
                    raise ValueError('Invalid contribution data')
                level = LEVELS[name]
                if bool(count) != bool(level):
                    raise ValueError('Contribution count and level disagree')
                if date in days:
                    raise ValueError('Duplicate calendar date')
                days[date] = (count, level)
    if len(days) != 365 or any(first + dt.timedelta(days=i) not in days for i in range(365)):
        raise ValueError('Incomplete contribution calendar')
    return days


def render(days, today):
    first = today - dt.timedelta(days=364)
    if len(days) != 365 or any(first + dt.timedelta(days=i) not in days for i in range(365)):
        raise ValueError('Expected a complete rolling 365-day calendar')
    start_sunday = first - dt.timedelta(days=(first.weekday()+1)%7)
    blocks = []
    for day in sorted(days):
        count, level = days[day]
        if not isinstance(count, int) or count < 0 or level not in range(5) or bool(count) != bool(level):
            raise ValueError('Invalid calendar entry')
        col = (day-start_sunday).days // 7
        row = (day.weekday()+1)%7
        blocks.append((day, count, level, 79 + col*16, 214 + row*16))
    # GitHub's fourth quartile is the brightest green; level 1 is the darkest.
    targets = sorted((b for b in blocks if b[2]), key=lambda b: (b[2], b[0]))
    interval, travel, pass_duration = 0.68, 0.48, 24.0
    # A fixed-speed, left-to-right pass. A new pass starts only after the jet
    # has moved completely beyond the clip; no calendar reset occurs here.
    launches = []
    next_launch = 1.8
    for _ in targets:
        phase = next_launch % pass_duration
        if phase > 20.8:
            next_launch = (math.floor(next_launch / pass_duration) + 1) * pass_duration + 1.8
        launches.append(next_launch)
        next_launch += interval
    last_impact = launches[-1] + travel if launches else 0.0
    total = max(pass_duration, math.ceil((last_impact + 2.0) / pass_duration) * pass_duration)
    restore_end = total - .1
    restore_start = max(last_impact + .25, total - 1.5)
    def jet_x(t):
        return -85 + 1170 * ((t % pass_duration) / pass_duration)
    def frac(t):
        return f'{t/total:.7f}'
    out=[f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="385" viewBox="0 0 1000 385" role="img" aria-labelledby="title desc">
<title id="title">Git Falcon</title><desc id="desc">A decorative animated view of the rolling GitHub contribution calendar through {today.isoformat()} UTC.</desc>
<defs>
<pattern id="mesh" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="#fff" stroke-opacity=".09"/></pattern>
<radialGradient id="indigo"><stop stop-color="#5546B5" stop-opacity=".65"/><stop offset="1" stop-color="#5546B5" stop-opacity="0"/></radialGradient>
<radialGradient id="teal"><stop stop-color="#168579" stop-opacity=".43"/><stop offset="1" stop-color="#168579" stop-opacity="0"/></radialGradient>
<linearGradient id="metal" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#A9B5C8"/><stop offset=".34" stop-color="#46546A"/><stop offset=".65" stop-color="#212B3D"/><stop offset="1" stop-color="#93A4BA"/></linearGradient>
<linearGradient id="wing" x1="0" y1="0" x2="0.85" y2="1"><stop stop-color="#8D9CB2"/><stop offset=".5" stop-color="#313D50"/><stop offset="1" stop-color="#111B2A"/></linearGradient>
<linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#A5B4FC"/><stop offset=".4" stop-color="#36455C"/><stop offset="1" stop-color="#0A1420"/></linearGradient>
<linearGradient id="fuselageTop" x1="0" y1="0" x2=".28" y2="1"><stop stop-color="#CBD5E1"/><stop offset=".16" stop-color="#8495AD"/><stop offset=".42" stop-color="#43516A"/><stop offset=".68" stop-color="#68768B"/><stop offset="1" stop-color="#253344"/></linearGradient>
<linearGradient id="fuselageSide" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#77869B"/><stop offset=".2" stop-color="#36445A"/><stop offset=".72" stop-color="#172334"/><stop offset="1" stop-color="#0A1422"/></linearGradient>
<linearGradient id="wingSurface" x1=".1" y1="0" x2=".8" y2="1"><stop stop-color="#8FA0B9"/><stop offset=".3" stop-color="#596783"/><stop offset=".65" stop-color="#29374C"/><stop offset="1" stop-color="#182536"/></linearGradient>
<linearGradient id="wingEdge" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#62748B"/><stop offset="1" stop-color="#142031"/></linearGradient>
<linearGradient id="canopy" x1="0" y1="0" x2=".9" y2="1"><stop stop-color="#D4E7EF"/><stop offset=".12" stop-color="#8096AD"/><stop offset=".32" stop-color="#34485E"/><stop offset=".6" stop-color="#0A1928"/><stop offset="1" stop-color="#27364A"/></linearGradient>
<linearGradient id="nozzle" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#A0AFC0"/><stop offset=".32" stop-color="#435367"/><stop offset=".7" stop-color="#101A28"/><stop offset="1" stop-color="#64758A"/></linearGradient>
<linearGradient id="thrust" x1="1" y1="0" x2="0" y2="0"><stop stop-color="#E4FFFA" stop-opacity=".95"/><stop offset=".24" stop-color="#5EEAD4" stop-opacity=".65"/><stop offset="1" stop-color="#5EEAD4" stop-opacity="0"/></linearGradient>
<linearGradient id="accent"><stop stop-color="#5EEAD4"/><stop offset="1" stop-color="#A5B4FC"/></linearGradient>
<clipPath id="rounded"><rect width="1000" height="385" rx="12"/></clipPath>
</defs>
<g clip-path="url(#rounded)" font-family="Arial,sans-serif">
<rect width="1000" height="385" fill="#10131E"/><ellipse cx="920" cy="20" rx="550" ry="420" fill="url(#indigo)"/><ellipse cx="40" cy="375" rx="520" ry="360" fill="url(#teal)"/><rect width="1000" height="385" fill="url(#mesh)"/>
<text x="500" y="50" font-size="30" font-weight="700" fill="#F1F5F9" text-anchor="middle">Git Falcon</text><path d="M465 64H535" stroke="url(#accent)" stroke-width="3" stroke-linecap="round"/>
<text x="500" y="93" fill="#C7D2FE" font-size="14" text-anchor="middle">A year of contributions &#183; {first.isoformat()} to {today.isoformat()}</text>
<!-- Every animation shares the same repeat period. -->''']
    for idx, (day,count,level,x,y) in enumerate(blocks):
        out.append(f'<rect x="{x}" y="{y}" width="12" height="12" rx="2" fill="#3B4B5C" stroke="#A8B8C8" stroke-opacity=".16" stroke-width=".5"/>')
    for n, (day,count,level,x,y) in enumerate(targets):
        fired=launches[n]; impact=fired+travel
        fade_end=impact+0.20
        keys=';'.join([frac(0),frac(impact),frac(fade_end),frac(restore_start),frac(restore_end),frac(total)])
        out.append(f'<rect x="{x}" y="{y}" width="12" height="12" rx="2" fill="{COLORS[level]}"><title>{day.isoformat()}: {count} contributions</title><animate attributeName="opacity" values="1;1;0;0;1;1" keyTimes="{keys}" dur="{total:.2f}s" repeatCount="indefinite"/></rect>')
        sx=jet_x(fired)+34; sy=162; tx=x+6; ty=y+6
        shot_keys=';'.join(map(frac, (0, fired, fired+.03, impact-.04, impact, total)))
        motion_keys=';'.join(map(frac, (0, fired, impact, total)))
        impact_keys=';'.join(map(frac, (0, impact, impact+.06, impact+.40, total)))
        ring_keys=';'.join(map(frac, (0, impact, impact+.40, total)))
        out.append(f'''<g opacity="0"><animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{shot_keys}" dur="{total:.2f}s" repeatCount="indefinite"/><animateMotion path="M{sx:.2f},{sy} L{tx},{ty}" keyPoints="0;0;1;1" keyTimes="{motion_keys}" calcMode="linear" dur="{total:.2f}s" repeatCount="indefinite" rotate="auto"/><path d="M-16 0H-5" stroke="#5EEAD4" stroke-opacity=".48" stroke-width="1.5" stroke-linecap="round"/><path d="M-5 -1.7L2 -1.7L5 0L2 1.7L-5 1.7Z" fill="#9AAABD" stroke="#D9E8EE" stroke-width=".45"/><path d="M-5 -1L-8 0L-5 1Z" fill="#8FF9E9"/></g>
<g transform="translate({tx} {ty})" opacity="0"><animate attributeName="opacity" values="0;0;.8;0;0" keyTimes="{impact_keys}" dur="{total:.2f}s" repeatCount="indefinite"/><circle r="3" fill="#E8FFFB"/><circle r="4" fill="none" stroke="#5EEAD4" stroke-width="1"><animate attributeName="r" values="3;3;10;10" keyTimes="{ring_keys}" dur="{total:.2f}s" repeatCount="indefinite"/></circle><path d="M-5 -5l-3 -3M5 -5l3 -3M-6 5l-3 3M5 5l3 3" stroke="#A5B4FC" stroke-width="1"/></g>''')
    # The instantaneous reset is entirely outside the rounded clip boundary.
    out.append(f'''<g>
<animateTransform attributeName="transform" type="translate" values="-85 154;1085 154" dur="{pass_duration:.2f}s" repeatCount="indefinite" calcMode="linear"/>
<g transform="scale(.98)">
<!-- A fictional aircraft rendered with separate upper, lower and edge surfaces. -->
<path d="M-52 17L-27 7L4 10L36 12L51 16L27 21L-7 23L-35 26L-56 24Z" fill="#07101B" opacity=".34" transform="translate(1 6)"/>
<!-- Distant wing, with the visible trailing-edge thickness. -->
<path d="M-18 7L-36 -15L-43 -17L-37 4L-52 11L-57 17L-35 15L-7 12Z" fill="url(#wingSurface)" stroke="#ACBAD0" stroke-opacity=".35" stroke-width=".55"/>
<path d="M-57 17L-35 15L-7 12L-8 15L-35 19L-56 20Z" fill="#1A2737"/>
<path d="M-38 -12L-32 5L-16 8M-53 15L-31 12L-20 10" fill="none" stroke="#C7D2FE" stroke-opacity=".25" stroke-width=".5"/>
<!-- Paired outward-canted vertical stabilizers. -->
<path d="M-35 7L-45 -13L-39 -14L-26 5Z" fill="url(#wingSurface)" stroke="#AABBD0" stroke-opacity=".55" stroke-width=".6"/>
<path d="M-45 -13L-42 -13L-34 3L-35 7Z" fill="#B1BED0" fill-opacity=".42"/>
<path d="M-20 8L-27 -10L-21 -11L-9 7Z" fill="url(#fuselageSide)" stroke="#9CAEC2" stroke-opacity=".45" stroke-width=".6"/>
<path d="M-26 -8L-21 -9L-12 6" fill="none" stroke="#A5B4FC" stroke-opacity=".3" stroke-width=".55"/>
<!-- Exhaust housings, metallic nozzle rings and restrained afterburner. -->
<path d="M-44 7L-55 8L-58 17L-44 17Z" fill="url(#nozzle)" stroke="#8F9CAF" stroke-opacity=".55" stroke-width=".6"/>
<path d="M-56 9L-59 9L-59 16L-56 17Z" fill="#111D2B" stroke="#8093A9" stroke-width=".55"/>
<path d="M-57 10L-58 10L-58 15L-57 16Z" fill="#5EEAD4" opacity=".8"/>
<path d="M-58 10L-76 12L-81 13L-76 14L-58 16Z" fill="url(#thrust)"><animate attributeName="opacity" values=".55;.85;.65;.9;.55" dur=".72s" repeatCount="indefinite"/></path>
<path d="M-60 10L-75 9M-62 15L-81 16M-60 18L-72 20" stroke="#5EEAD4" stroke-opacity=".26" stroke-width=".7" stroke-linecap="round"/>
<path d="M-53 8L-54 17M-50 8L-51 17" stroke="#C4D3DD" stroke-opacity=".28" stroke-width=".55"/>
<!-- Main fuselage: lower side, nose chine, upper spine and intakes. -->
<path d="M-47 10L-22 7L9 8L33 11L49 14L52 15L47 18L25 22L-12 23L-43 20L-48 17Z" fill="url(#fuselageSide)" stroke="#111D2B" stroke-width=".65"/>
<path d="M-47 10L-21 4L7 4L31 8L49 13L52 15L27 16L7 17L-22 16L-47 15Z" fill="url(#fuselageTop)" stroke="#A9B9CA" stroke-opacity=".65" stroke-width=".65"/>
<path d="M-45 13L-19 9L12 10L29 12L48 14L27 16L3 15L-23 14Z" fill="#8292A8" fill-opacity=".16"/>
<path d="M-41 16L-23 13L-10 14L-16 19L-37 20Z" fill="#142132" stroke="#71849B" stroke-opacity=".45" stroke-width=".45"/>
<path d="M-39 17L-25 15L-19 16L-23 18L-37 19Z" fill="#0A1523"/>
<path d="M-19 20L1 20L15 18L7 22L-16 23Z" fill="#A5B4FC" fill-opacity=".12"/>
<!-- Near swept wing, leading edge, thickness and control surfaces. -->
<path d="M-16 13L-36 31L-25 32L8 22L28 16L8 13Z" fill="url(#wingSurface)" stroke="#AABACD" stroke-opacity=".55" stroke-width=".65"/>
<path d="M-36 31L-25 32L8 22L28 16L27 19L8 25L-25 35L-34 34Z" fill="url(#wingEdge)" stroke="#0C1928" stroke-width=".45"/>
<path d="M-31 30L-20 30L3 23M-15 28L-6 25M-1 24L7 21" fill="none" stroke="#C7D2FE" stroke-opacity=".35" stroke-width=".55"/>
<path d="M-34 31L-23 31L-3 25" fill="none" stroke="#5EEAD4" stroke-opacity=".23" stroke-width=".55"/>
<path d="M-31 27L-18 17L-6 16L-19 27Z" fill="#A5B4FC" fill-opacity=".1"/>
<!-- Canopy frame, glass reflections and cockpit sill. -->
<path d="M-10 7L-4 3L8 2L18 4L26 8L29 10L16 12L-2 12L-10 10Z" fill="#172437" stroke="#A7B6C9" stroke-opacity=".8" stroke-width=".7"/>
<path d="M-8 7L-3 4L7 3L16 5L24 8L26 9L14 10L-2 10Z" fill="url(#canopy)"/>
<path d="M-3 4L7 3L13 4L8 5L-2 6Z" fill="#F1FAFF" fill-opacity=".4"/>
<path d="M5 4L10 10M-8 11L16 12L25 10" fill="none" stroke="#C6D5E1" stroke-opacity=".55" stroke-width=".55"/>
<!-- Fine seams, service hatches and leading-edge highlights. -->
<path d="M-45 11L-30 9L-20 9M-14 15L-5 14L5 15M21 14L34 13L46 14M-15 20L-5 21L4 20M-37 8L-31 7" fill="none" stroke="#D1DFEA" stroke-opacity=".35" stroke-width=".55"/>
<path d="M-30 9L-27 12M-12 13L-10 16M3 14L5 17M30 11L31 14" stroke="#121D2C" stroke-opacity=".7" stroke-width=".55"/>
<path d="M-42 10L-21 5L7 5M31 9L48 13" fill="none" stroke="#DCEAF5" stroke-opacity=".45" stroke-width=".55"/>
<path d="M-39 18L-34 18M-31 19L-27 18M13 18L18 17" stroke="#5EEAD4" stroke-opacity=".32" stroke-width=".55"/>
</g></g>
<text x="79" y="360" font-size="12" fill="#C7D2FE">Less</text><rect x="112" y="350" width="11" height="11" rx="2" fill="#3B4B5C"/><rect x="128" y="350" width="11" height="11" rx="2" fill="#0e4429"/><rect x="144" y="350" width="11" height="11" rx="2" fill="#006d32"/><rect x="160" y="350" width="11" height="11" rx="2" fill="#26a641"/><rect x="176" y="350" width="11" height="11" rx="2" fill="#39d353"/><text x="194" y="360" font-size="12" fill="#C7D2FE">More</text>
<text x="920" y="360" font-size="11" fill="#C7D2FE" text-anchor="end">Decorative animation &#183; updated {today.isoformat()} UTC</text>
</g></svg>''')
    return '\n'.join(out)+'\n'


def main():
    today=dt.datetime.now(dt.timezone.utc).date()
    days=fetch_calendar(today)
    svg=render(days,today)
    ET.fromstring(svg)
    revision=hashlib.sha256(svg.encode('utf-8')).hexdigest()[:16]
    readme=README.read_text(encoding='utf-8')
    pattern=r'(?<=src=")'+re.escape(IMAGE_URL)+r'(?:\?v=[0-9a-f]+)?(?=")'
    new,count=re.subn(pattern,IMAGE_URL+'?v='+revision,readme)
    if count != 1: raise ValueError('README must reference Git Falcon exactly once')
    for path,content in ((OUTPUT,svg),(README,new)):
        temp=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='\n',dir=path.parent,delete=False) as f:
                temp=f.name;f.write(content)
            os.replace(temp,path)
        finally:
            if temp and os.path.exists(temp):os.unlink(temp)
    print(f'Updated {OUTPUT} with {sum(bool(v[0]) for v in days.values())} active days')


if __name__=='__main__':
    try:main()
    except Exception as exc:
        print('Git Falcon update failed; existing asset preserved:',exc,file=sys.stderr);sys.exit(1)
