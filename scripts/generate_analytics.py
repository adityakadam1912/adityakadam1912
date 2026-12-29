#!/usr/bin/env python3
"""Generate a GitHub profile analytics SVG from GitHub's GraphQL API."""
import calendar
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET

LOGIN = 'adityakadam1912'
OUTPUT = Path('assets/analytics.svg')
README = Path('README.md')
API = 'https://api.github.com/graphql'
IMAGE_URL = 'https://raw.githubusercontent.com/adityakadam1912/adityakadam1912/main/assets/analytics.svg'


def graphql(query, variables):
    token = os.environ.get('GITHUB_TOKEN')
    if not token:
        raise RuntimeError('GITHUB_TOKEN is required')
    request = urllib.request.Request(API, data=json.dumps({'query': query, 'variables': variables}).encode(),
        headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json', 'User-Agent': 'profile-analytics'}, method='POST')
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 429):
            remaining = exc.headers.get('X-RateLimit-Remaining', 'unknown')
            reset = exc.headers.get('X-RateLimit-Reset', 'unknown')
            retry_after = exc.headers.get('Retry-After', 'unknown')
            raise RuntimeError(f'GitHub authentication, permission, or rate-limit error (HTTP {exc.code}; remaining={remaining}, reset={reset}, retry-after={retry_after})') from exc
        raise RuntimeError(f'GitHub API request failed (HTTP {exc.code})') from exc
    if result.get('errors') or not result.get('data'):
        raise RuntimeError('GitHub GraphQL returned errors: ' + str(result.get('errors', 'missing data')))
    return result['data']


def fetch_data(today):
    user = graphql('query($login:String!){user(login:$login){contributionsCollection{contributionYears}}}', {'login': LOGIN})['user']
    if not user:
        raise ValueError('GitHub user not found')
    years = user['contributionsCollection']['contributionYears']
    if not isinstance(years, list):
        raise ValueError('Missing contribution years')
    first_year = min(years + [today.year, (today - dt.timedelta(days=29)).year])
    days = {}
    for year in range(first_year, today.year + 1):
        last = today if year == today.year else dt.date(year, 12, 31)
        query = '''query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){contributionsCollection(from:$from,to:$to){contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}'''
        variables = {'login': LOGIN, 'from': f'{year}-01-01T00:00:00Z', 'to': last.isoformat() + 'T23:59:59Z'}
        weeks = graphql(query, variables)['user']['contributionsCollection']['contributionCalendar']['weeks']
        for week in weeks:
            for item in week['contributionDays']:
                date = dt.date.fromisoformat(item['date'])
                if date.year == year and date <= last:
                    count = item['contributionCount']
                    if not isinstance(count, int) or count < 0:
                        raise ValueError('Invalid contribution count')
                    days[date] = count
        expected = (last - dt.date(year, 1, 1)).days + 1
        if sum(d.year == year for d in days) != expected:
            raise ValueError(f'Incomplete contribution calendar for {year}')
    return days


def summarize(days, today):
    if not days or today not in days:
        raise ValueError('Missing current contribution data')
    first = min(days)
    counts = []
    day = first
    while day <= today:
        if day not in days:
            raise ValueError('Gap in contribution data')
        counts.append(days[day])
        day += dt.timedelta(days=1)
    total = sum(counts)
    longest = run = 0
    for count in counts:
        run = run + 1 if count else 0
        longest = max(longest, run)
    # Today may still be in progress; a streak through yesterday remains current.
    end = len(counts) - 1 if counts[-1] else len(counts) - 2
    current = 0
    while end >= 0 and counts[end] > 0:
        current += 1
        end -= 1
    return total, current, longest


def tooltip_position(points, peak_index, left, top, width, height):
    """Choose a bounded position that covers as little of the plotted line as possible."""
    px, py = points[peak_index]
    box_w, box_h = 205, 56
    candidates = []
    for side in (-1, 1):
        for vertical in (-1, 1):
            x = px - box_w - 28 if side == -1 else px + 28
            y = py - box_h - 22 if vertical == -1 else py + 22
            x = max(left + 4, min(left + width - box_w - 4, x))
            y = max(top - 35, min(top + height - box_h - 5, y))
            # Sample each straight segment: points alone can miss a crossing.
            overlap = 0
            for (x1, y1), (x2, y2) in zip(points, points[1:]):
                for step in range(6):
                    ratio = step / 5
                    sx, sy = x1 + (x2-x1)*ratio, y1 + (y2-y1)*ratio
                    if x - 5 <= sx <= x + box_w + 5 and y - 5 <= sy <= y + box_h + 5:
                        overlap += 1
            distance = math.hypot(px - (x + box_w / 2), py - (y + box_h / 2))
            candidates.append((overlap, distance, x, y))
    _, _, x, y = min(candidates)
    return x, y


def render(days, today):
    total, current, longest = summarize(days, today)
    recent = [days[today - dt.timedelta(days=i)] for i in range(29, -1, -1)]
    parts = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="550" viewBox="0 0 1000 550" role="img" aria-labelledby="title desc">
<title id="title">GitHub Analytics</title><desc id="desc">Contributions and activity through {today.isoformat()} UTC.</desc>
<defs><pattern id="mesh" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="#FFFFFF" stroke-opacity=".09"/></pattern>
<radialGradient id="indigo"><stop stop-color="#5546B5" stop-opacity=".65"/><stop offset="1" stop-color="#5546B5" stop-opacity="0"/></radialGradient>
<radialGradient id="teal"><stop stop-color="#168579" stop-opacity=".43"/><stop offset="1" stop-color="#168579" stop-opacity="0"/></radialGradient>
<linearGradient id="line"><stop stop-color="#5EEAD4"/><stop offset=".5" stop-color="#60C8EE"/><stop offset="1" stop-color="#A5B4FC"/></linearGradient>
<linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#5EEAD4" stop-opacity=".24"/><stop offset="1" stop-color="#5546B5" stop-opacity=".02"/></linearGradient>
<linearGradient id="cardBorder"><stop stop-color="#5EEAD4" stop-opacity=".65"/><stop offset="1" stop-color="#A5B4FC" stop-opacity=".25"/></linearGradient>
<clipPath id="round"><rect width="1000" height="550" rx="12"/></clipPath></defs>
<g clip-path="url(#round)" font-family="Arial,sans-serif"><rect width="1000" height="550" fill="#10131E"/><ellipse cx="920" cy="20" rx="550" ry="590" fill="url(#indigo)"/><ellipse cx="40" cy="540" rx="520" ry="550" fill="url(#teal)"/><rect width="1000" height="550" fill="url(#mesh)"/>
<text x="500" y="53" text-anchor="middle" fill="#F1F5F9" font-size="30" font-weight="700">GitHub Analytics</text><path d="M465 67H535" stroke="url(#line)" stroke-width="3" stroke-linecap="round"/>''']
    for i, (label, value, color) in enumerate([('Total Contributions', total, '#5EEAD4'), ('Current Streak', current, '#A5B4FC'), ('Longest Streak', longest, '#5EEAD4')]):
        x = 60 + i * 298
        parts.append(f'<rect x="{x}" y="79" width="284" height="100" rx="10" fill="#10131E" fill-opacity=".72" stroke="url(#cardBorder)" stroke-opacity=".65"/><text x="{x+142}" y="122" text-anchor="middle" fill="{color}" font-size="30" font-weight="700">{value:,}</text><text x="{x+142}" y="151" text-anchor="middle" fill="#D8DFED" font-size="16">{label}</text>')
    parts.append(f'<text x="500" y="199" text-anchor="middle" fill="#C7D2FE" font-size="12">Contributions since {min(days).year} &#183; streaks in days</text>')
    parts.append('<text x="60" y="234" fill="#F1F5F9" font-size="21" font-weight="600">Contribution Activity</text><text x="60" y="255" fill="#C7D2FE" font-size="13">Last 30 days &#183; daily contributions (UTC)</text>')
    max_y = max(4, math.ceil(max(recent) / 4) * 4)
    left, top, width, height = 100, 302, 820, 173
    for i in range(5):
        y = top + height - i * height / 4
        value = max_y * i // 4
        parts.append(f'<path d="M{left} {y:.2f}H{left+width}" stroke="#C7D2FE" stroke-opacity=".14"/><text x="{left-12}" y="{y+4:.2f}" text-anchor="end" fill="#C7D2FE" font-size="12">{value}</text>')
    points = [(left + width * i / 29, top + height - height * value / max_y) for i, value in enumerate(recent)]
    points_text = ' '.join(f'{x:.2f},{y:.2f}' for x, y in points)
    parts.append(f'<polygon points="{left},{top+height} {points_text} {left+width},{top+height}" fill="url(#area)"/><polyline points="{points_text}" fill="none" stroke="url(#line)" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
    peak_index = max(range(len(recent)), key=lambda i: (recent[i], i))
    peak = recent[peak_index]
    px, py = points[peak_index]
    tx, ty = tooltip_position(points, peak_index, left, top, width, height)
    # Connect the nearest edge of the box to the peak with a small diagonal dotted line.
    anchor_x = tx + 205 if px >= tx + 102.5 else tx
    anchor_y = max(ty + 8, min(ty + 48, py - 12 if py > ty + 28 else py + 12))
    date = today - dt.timedelta(days=29-peak_index)
    date_label = f'{date.day} {calendar.month_abbr[date.month]} {date.year}'
    count_label = f'{peak:,} contribution' + ('' if peak == 1 else 's')
    parts.append(f'<path d="M{anchor_x:.2f} {anchor_y:.2f} L{px:.2f} {py:.2f}" fill="none" stroke="#5EEAD4" stroke-width="1.5" stroke-dasharray="2 5" stroke-linecap="round"/><circle cx="{px:.2f}" cy="{py:.2f}" r="11" fill="#5EEAD4" fill-opacity=".08"/><circle cx="{px:.2f}" cy="{py:.2f}" r="7" fill="#5EEAD4" fill-opacity=".16"/><circle cx="{px:.2f}" cy="{py:.2f}" r="4" fill="#5EEAD4"/><rect x="{tx:.2f}" y="{ty:.2f}" width="205" height="56" rx="10" fill="#101A23" stroke="#5EEAD4" stroke-opacity=".65"/><text x="{tx+14:.2f}" y="{ty+22:.2f}" fill="#5EEAD4" font-family="Consolas,monospace" font-size="12">best day &#183; {date_label}</text><text x="{tx+14:.2f}" y="{ty+43:.2f}" fill="#F1F5F9" font-size="17" font-weight="700">{count_label}</text>')
    for i in (0, 7, 14, 21, 29):
        date = today - dt.timedelta(days=29-i)
        x = left + width * i / 29
        parts.append(f'<text x="{x:.2f}" y="499" text-anchor="middle" fill="#C7D2FE" font-size="12">{calendar.month_abbr[date.month]} {date.day}</text>')
    parts.append(f'<text x="940" y="529" text-anchor="end" fill="#C7D2FE" font-size="11">Updated {today.isoformat()} UTC</text></g></svg>')
    return '\n'.join(parts) + '\n'


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    days = fetch_data(today)
    svg = render(days, today)
    ET.fromstring(svg)
    # GitHub and browsers can cache the same image URL across asset updates.
    # Keep the URL tied to the exact SVG content so every new image has a new key.
    revision = hashlib.sha256(svg.encode('utf-8')).hexdigest()[:16]
    readme = README.read_text(encoding='utf-8')
    pattern = r'(?<=src=")(?:\./assets/analytics\.svg|' + re.escape(IMAGE_URL) + r')(?:\?v=[0-9a-f]+)?(?=")'
    updated_readme, count = re.subn(pattern, f'{IMAGE_URL}?v={revision}', readme)
    if count != 1:
        raise ValueError('README must reference the analytics SVG exactly once')
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=OUTPUT.parent, delete=False, newline='\n') as f:
            name = f.name
            f.write(svg)
        os.replace(name, OUTPUT)
        if updated_readme != readme:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=README.parent, delete=False, newline='\n') as f:
                name = f.name
                f.write(updated_readme)
            os.replace(name, README)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)
    print('Updated', OUTPUT)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('Analytics update failed; existing SVG preserved:', exc, file=sys.stderr)
        sys.exit(1)
