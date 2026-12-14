"""Generate two GitHub Pages images from aggregate contribution counts only."""
import calendar
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path


def periods(now):
    for offset in range(11, -1, -1):
        year, month = divmod(now.year * 12 + now.month - 1 - offset, 12)
        start = datetime(year, month + 1, 1, tzinfo=timezone.utc)
        end = start + timedelta(days=calendar.monthrange(year, month + 1)[1], seconds=-1)
        yield start, min(end, now)


def fetch(windows):
    # The workflow token can only read this public repo and public profile data.
    fields = [f"""
        m{i}: contributionsCollection(from:"{windows[0][0]:%Y-%m-%dT%H:%M:%SZ}", to:"{end:%Y-%m-%dT%H:%M:%SZ}") {{
          restrictedContributionsCount
          contributionCalendar {{ totalContributions }}
          totalCommitContributions
          totalPullRequestContributions
        }}""" for i, (_, end) in enumerate(windows)]
    query = 'query { user(login:"Dwayne1337") {' + ''.join(fields) + '} }'
    response = json.loads(subprocess.check_output(['gh', 'api', 'graphql', '-f', 'query=' + query]))
    if response.get('errors'):
        raise RuntimeError('Incomplete contribution data')
    # GitHub can count boundary days twice across independent month queries.
    # Subtract consecutive cumulative totals with one shared start instead.
    rows = []
    previous = (0, 0)
    for i in range(len(windows)):
        current = response['data']['user'][f'm{i}']
        counts = (current['contributionCalendar']['totalContributions'],
                  current['restrictedContributionsCount'])
        rows.append((counts[0] - previous[0], counts[1] - previous[1]))
        previous = counts
    return rows, current['totalCommitContributions'], current['totalPullRequestContributions']


def render(windows, data, dark):
    rows, commits, pulls = data
    total, private = zip(*rows)
    public = [n - hidden for n, hidden in rows]
    if len(rows) != 12 or min(public + list(private)) < 0:
        raise ValueError('Invalid monthly totals')
    ink, muted, line, cyan, violet = (
        ('#f0f6fc', '#a5b1bf', '#30363d', '#4ec2d3', '#ac99ff') if dark else
        ('#1f2328', '#59636e', '#d1d9e0', '#087f90', '#7154c4'))
    now = windows[-1][1]
    dates = f'{windows[0][0]:%b %Y} – {now.day} {now:%b %Y}'
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="266" viewBox="0 0 840 266">',
        f'<title>{dates}. {sum(public):,} public and {sum(private):,} private contributions.</title>',
        '<g font-family="system-ui, sans-serif" font-size="14">',
        f'<text x="1" y="23" fill="{ink}" font-size="21" font-weight="600">{sum(total):,} contributions</text>',
        f'<text x="838" y="22" fill="{muted}" text-anchor="end">{dates}</text>',
    ]
    for y, label, values, color in [(103, 'Public', public, cyan), (185, 'Private', private, violet)]:
        peak = max(values)
        svg.extend([
            f'<text x="0" y="{y-23}" fill="{ink}" font-weight="600" font-size="30">{sum(values):,}</text>',
            f'<circle cx="6" cy="{y-7}" r="5" fill="{color}"/>',
            f'<text x="19" y="{y-2}" fill="{muted}">{label}</text>',
            f'<path d="M142 {y+.5}H840" stroke="{line}"/>',
        ])
        for i, value in enumerate(values):
            x = 172 + i * 58
            if value:
                h = max(1, round(48 * value / peak))
                svg.append(f'<rect x="{x-17}" y="{y-h}" width="34" height="{h}" rx="{min(3, h/2)}" fill="{color}"/>')
                svg.append(f'<text x="{x}" y="{y-h-5}" text-anchor="middle" fill="{ink}" font-size="13">{value:,}</text>')
            if y == 185:
                month = calendar.month_abbr[windows[i][0].month]
                svg.append(f'<text x="{x}" y="209" text-anchor="middle" fill="{muted}">{month}</text>')
    svg.extend([
        f'<path d="M0 226H840" stroke="{line}"/>',
        f'<text x="1" y="251" fill="{muted}">Public work · {commits:,} commits · {pulls:,} pull requests</text>',
        f'<text x="838" y="251" fill="{muted}" text-anchor="end">Separate scales · Updated {now:%H:%M} UTC</text>',
    ])
    return '\n'.join(svg + ['</g></svg>', ''])


if __name__ == '__main__':
    windows = list(periods(datetime.now(timezone.utc)))
    data = fetch(windows)
    out = Path('site')
    out.mkdir(exist_ok=True)
    for theme in ['dark', 'light']:
        (out / f'{theme}.svg').write_text(render(windows, data, theme == 'dark'), encoding='utf-8')
