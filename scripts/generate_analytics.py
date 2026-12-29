#!/usr/bin/env python3
"""Generate a GitHub profile analytics SVG from GitHub's GraphQL API."""
import calendar
import datetime as dt
import html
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
API = 'https://api.github.com/graphql'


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
    repos = []
    cursor = None
    while True:
        query = '''query($login:String!,$after:String){user(login:$login){repositories(first:30,after:$after,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){pageInfo{hasNextPage endCursor} nodes{id languages(first:100,orderBy:{field:SIZE,direction:DESC}){pageInfo{hasNextPage endCursor} edges{size node{name color}}}}}}}'''
        connection = graphql(query, {'login': LOGIN, 'after': cursor})['user']['repositories']
        for repo in connection['nodes']:
            languages = repo['languages']
            while True:
                repos.extend(languages['edges'])
                language_page = languages['pageInfo']
                if not language_page['hasNextPage']:
                    break
                language_cursor = language_page['endCursor']
                if not language_cursor:
                    raise ValueError('Invalid language pagination')
                query = '''query($id:ID!,$after:String!){node(id:$id){... on Repository{languages(first:100,after:$after,orderBy:{field:SIZE,direction:DESC}){pageInfo{hasNextPage endCursor} edges{size node{name color}}}}}}'''
                languages = graphql(query, {'id': repo['id'], 'after': language_cursor})['node']['languages']
                if languages['pageInfo']['hasNextPage'] and languages['pageInfo']['endCursor'] == language_cursor:
                    raise ValueError('Invalid language pagination')
        page = connection['pageInfo']
        if not page['hasNextPage']:
            break
        if not page['endCursor'] or page['endCursor'] == cursor:
            raise ValueError('Invalid repository pagination')
        cursor = page['endCursor']
    languages = {}
    for edge in repos:
        name, size = edge['node']['name'], edge['size']
        if not name or not isinstance(size, int) or size < 0:
            raise ValueError('Invalid language data')
        color = edge['node']['color'] or '#94A3B8'
        if not re.fullmatch(r'#[0-9a-fA-F]{6}', color):
            color = '#94A3B8'
        if name not in languages:
            languages[name] = [0, color]
        languages[name][0] += size
    return days, languages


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


def render(days, languages, today):
    total, current, longest = summarize(days, today)
    recent = [days[today - dt.timedelta(days=i)] for i in range(29, -1, -1)]
    ordered = sorted(((name, value[0], value[1]) for name, value in languages.items() if value[0]), key=lambda x: (-x[1], x[0]))
    total_bytes = sum(x[1] for x in ordered)
    if len(ordered) > 6:
        ordered = ordered[:5] + [('Other', sum(x[1] for x in ordered[5:]), '#94A3B8')]
    esc = html.escape
    parts = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="650" viewBox="0 0 1000 650" role="img" aria-labelledby="title desc">
<title id="title">GitHub Analytics</title><desc id="desc">Public contributions and language usage, updated {today.isoformat()} UTC.</desc>
<defs><pattern id="mesh" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="#FFFFFF" stroke-opacity=".09"/></pattern>
<radialGradient id="indigo"><stop stop-color="#5546B5" stop-opacity=".65"/><stop offset="1" stop-color="#5546B5" stop-opacity="0"/></radialGradient>
<radialGradient id="teal"><stop stop-color="#168579" stop-opacity=".43"/><stop offset="1" stop-color="#168579" stop-opacity="0"/></radialGradient>
<linearGradient id="line"><stop stop-color="#5EEAD4"/><stop offset="1" stop-color="#A5B4FC"/></linearGradient>
<linearGradient id="area" x1="0" y1="0" x2="0" y2="1" gradientUnits="objectBoundingBox"><stop stop-color="#5EEAD4" stop-opacity=".20"/><stop offset="1" stop-color="#5546B5" stop-opacity=".02"/></linearGradient>
<clipPath id="round"><rect width="1000" height="650" rx="12"/></clipPath><clipPath id="bar"><rect x="60" y="263" width="880" height="18" rx="9"/></clipPath></defs>
<g clip-path="url(#round)" font-family="Arial,sans-serif"><rect width="1000" height="650" fill="#10131E"/><ellipse cx="920" cy="20" rx="550" ry="700" fill="url(#indigo)"/><ellipse cx="40" cy="640" rx="520" ry="650" fill="url(#teal)"/><rect width="1000" height="650" fill="url(#mesh)"/>
<text x="500" y="53" text-anchor="middle" fill="#F1F5F9" font-size="30" font-weight="700">GitHub Analytics</text>''']
    for i, (label, value, color) in enumerate([('Total Contributions', total, '#5EEAD4'), ('Current Streak', current, '#A5B4FC'), ('Longest Streak', longest, '#5EEAD4')]):
        x = 60 + i * 298
        parts.append(f'<rect x="{x}" y="79" width="284" height="100" rx="10" fill="#10131E" fill-opacity=".72" stroke="#C7D2FE" stroke-opacity=".14"/><text x="{x+142}" y="122" text-anchor="middle" fill="{color}" font-size="30" font-weight="700">{value:,}</text><text x="{x+142}" y="151" text-anchor="middle" fill="#D8DFED" font-size="16">{label}</text>')
    parts.append(f'<text x="500" y="199" text-anchor="middle" fill="#C7D2FE" font-size="12">Contributions since {min(days).year} &#183; streaks in days</text>')
    parts.append('<text x="60" y="225" fill="#F1F5F9" font-size="21" font-weight="600">Language Distribution</text><text x="60" y="246" fill="#C7D2FE" font-size="13">Public, non-fork repositories · share of detected code bytes</text>')
    if total_bytes:
        parts.append('<g clip-path="url(#bar)">')
        pos = 60.0
        for name, size, color in ordered:
            width = 880 * size / total_bytes
            parts.append(f'<rect x="{pos:.4f}" y="263" width="{width:.4f}" height="18" fill="{color}"/>')
            pos += width
        parts.append('</g>')
        for i, (name, size, color) in enumerate(ordered):
            x, y = 60 + (i % 3) * 295, 309 + (i // 3) * 25
            label = f'{name} {100 * size / total_bytes:.1f}%'
            parts.append(f'<circle cx="{x+5}" cy="{y-4}" r="5" fill="{color}"/><text x="{x+18}" y="{y}" fill="#D8DFED" font-size="14">{esc(label)}</text>')
    else:
        parts.append('<text x="60" y="280" fill="#D8DFED" font-size="15">No detected language data in public repositories.</text>')
    parts.append('<text x="60" y="385" fill="#F1F5F9" font-size="21" font-weight="600">Contribution Activity</text><text x="60" y="407" fill="#C7D2FE" font-size="13">Last 30 days · daily contributions (UTC)</text>')
    max_y = max(4, math.ceil(max(recent) / 4) * 4)
    left, top, width, height = 100, 428, 820, 155
    for i in range(5):
        y = top + height - i * height / 4
        val = max_y * i // 4
        parts.append(f'<path d="M{left} {y:.2f}H{left+width}" stroke="#C7D2FE" stroke-opacity=".14"/><text x="{left-12}" y="{y+4:.2f}" text-anchor="end" fill="#C7D2FE" font-size="12">{val}</text>')
    points = [(left + width * i / 29, top + height - height * value / max_y) for i, value in enumerate(recent)]
    points_text = ' '.join(f'{x:.2f},{y:.2f}' for x, y in points)
    parts.append(f'<polygon points="{left},{top+height} {points_text} {left+width},{top+height}" fill="url(#area)"/><polyline points="{points_text}" fill="none" stroke="url(#line)" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
    for i in (0, 7, 14, 21, 29):
        date = today - dt.timedelta(days=29-i)
        x = left + width * i / 29
        parts.append(f'<text x="{x:.2f}" y="608" text-anchor="middle" fill="#C7D2FE" font-size="12">{calendar.month_abbr[date.month]} {date.day}</text>')
    parts.append(f'<text x="940" y="635" text-anchor="end" fill="#C7D2FE" font-size="11">Updated {today.isoformat()} UTC · streaks in days</text></g></svg>')
    return '\n'.join(parts) + '\n'


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    days, languages = fetch_data(today)
    svg = render(days, languages, today)
    ET.fromstring(svg)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=OUTPUT.parent, delete=False, newline='\n') as f:
            name = f.name
            f.write(svg)
        os.replace(name, OUTPUT)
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
