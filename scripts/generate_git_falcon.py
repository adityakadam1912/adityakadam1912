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
        sx=jet_x(fired)+28; sy=162; tx=x+6; ty=y+6
        shot_keys=';'.join(map(frac, (0, fired, fired+.03, impact-.04, impact, total)))
        motion_keys=';'.join(map(frac, (0, fired, impact, total)))
        impact_keys=';'.join(map(frac, (0, impact, impact+.06, impact+.40, total)))
        ring_keys=';'.join(map(frac, (0, impact, impact+.40, total)))
        out.append(f'''<g opacity="0"><animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{shot_keys}" dur="{total:.2f}s" repeatCount="indefinite"/><animateMotion path="M{sx:.2f},{sy} L{tx},{ty}" keyPoints="0;0;1;1" keyTimes="{motion_keys}" calcMode="linear" dur="{total:.2f}s" repeatCount="indefinite" rotate="auto"/><path d="M-17 0H-3" stroke="#5EEAD4" stroke-opacity=".55" stroke-width="2"/><path d="M-3 -2L4 0L-3 2Z" fill="#CFFCF6" stroke="#5EEAD4" stroke-width=".6"/></g>
<g transform="translate({tx} {ty})" opacity="0"><animate attributeName="opacity" values="0;0;.8;0;0" keyTimes="{impact_keys}" dur="{total:.2f}s" repeatCount="indefinite"/><circle r="3" fill="#E8FFFB"/><circle r="4" fill="none" stroke="#5EEAD4" stroke-width="1"><animate attributeName="r" values="3;3;10;10" keyTimes="{ring_keys}" dur="{total:.2f}s" repeatCount="indefinite"/></circle><path d="M-5 -5l-3 -3M5 -5l3 -3M-6 5l-3 3M5 5l3 3" stroke="#A5B4FC" stroke-width="1"/></g>''')
    # The instantaneous reset is entirely outside the rounded clip boundary.
    out.append(f'''<g>
<animateTransform attributeName="transform" type="translate" values="-85 154;1085 154" dur="{pass_duration:.2f}s" repeatCount="indefinite" calcMode="linear"/>
<g transform="scale(.8)">
<!-- Layered three-quarter stealth aircraft, nose pointing right. -->
<path d="M-38 15L-60 27L-38 22L-18 19L4 20L-10 27L-4 29L25 18L43 12L48 8L42 6L21 7L-5 1L-18 -5L-31 -8L-28 0L-43 3L-50 -1L-57 0L-48 10Z" fill="#080F1C" opacity=".45" transform="translate(1 5)"/>
<path d="M-15 6L-32 -11L-41 -12L-31 7L-52 15L-59 23L-33 19L-5 14Z" fill="url(#wing)" stroke="#75859B" stroke-opacity=".5" stroke-width=".8"/>
<path d="M-9 12L-31 30L-18 30L16 18L27 13Z" fill="url(#wing)" stroke="#8798AF" stroke-opacity=".45" stroke-width=".8"/>
<path d="M-42 8L-55 2L-61 3L-52 13L-60 20L-44 16L-27 15Z" fill="#364356" stroke="#718198" stroke-width=".7"/>
<path d="M-43 9L-49 -4L-43 -3L-33 9Z" fill="#59677D" stroke="#9BA9BB" stroke-opacity=".45" stroke-width=".7"/>
<path d="M-49 11L-54 8L-54 18L-46 16Z" fill="#5EEAD4" fill-opacity=".55"/><path d="M-57 12L-64 14L-57 16" fill="none" stroke="#5EEAD4" stroke-opacity=".5" stroke-width="1.3"/>
<path d="M-60 11L-78 10M-61 15L-84 15M-58 18L-73 20" stroke="#5EEAD4" stroke-opacity=".3" stroke-width="1" stroke-linecap="round"/>
<path d="M-44 7L-9 3L21 4L43 8L50 11L43 14L19 18L-14 18L-44 16Z" fill="url(#metal)" stroke="#9EAFC2" stroke-opacity=".65" stroke-width=".8"/>
<path d="M-8 6L10 4L22 6L29 9L16 11L-2 10Z" fill="url(#glass)" stroke="#B9C9DC" stroke-opacity=".65" stroke-width=".7"/>
<path d="M4 5L11 10M-38 11L-6 10M24 14L42 11" fill="none" stroke="#C7D2FE" stroke-opacity=".5" stroke-width=".8"/>
<path d="M-31 16L-15 17L-23 24L-31 26Z" fill="#252F44" stroke="#A5B4FC" stroke-opacity=".6" stroke-width=".7"/>
<path d="M-17 3L-25 -6L-20 -6L-8 4Z" fill="#55627B" stroke="#A5B4FC" stroke-opacity=".5" stroke-width=".7"/>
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
