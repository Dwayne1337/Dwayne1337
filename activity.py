"""Refresh the public activity graphic with Python 3 and a signed-in GitHub CLI."""
from datetime import datetime, timezone
from pathlib import Path
import calendar
import json
import subprocess

now = datetime.now(timezone.utc).replace(microsecond=0)
months = []
for offset in range(11, -1, -1):
    year, month = divmod(now.year * 12 + now.month - 1 - offset, 12)
    months.append(datetime(year, month + 1, 1, tzinfo=timezone.utc))


def contributions():
    fields = []
    for i, start in enumerate(months):
        end = months[i + 1] if i < 11 else now
        fields.append(f"""
        m{i}: contributionsCollection(from:"{start:%Y-%m-%dT%H:%M:%SZ}", to:"{end:%Y-%m-%dT%H:%M:%SZ}") {{
          commitContributionsByRepository(maxRepositories:100) {{
            repository {{ isPrivate }}
            contributions(first: 100) {{ nodes {{ occurredAt commitCount }} }}
          }}
          pullRequestContributions(first:100) {{
            pageInfo {{ hasNextPage }}
            nodes {{ occurredAt pullRequest {{ repository {{ isPrivate }} }} }}
          }}
        }}""")
    query = 'query { user(login:"Dwayne1337") {' + ''.join(fields) + '} }'
    response = json.loads(subprocess.check_output(['gh', 'api', 'graphql', '-f', 'query=' + query]))
    if response.get('errors'):
        raise RuntimeError(response['errors'])
    commits, pulls = [], []
    for i, start in enumerate(months):
        data = response['data']['user'][f'm{i}']
        repos = data['commitContributionsByRepository']
        prs = data['pullRequestContributions']
        if len(repos) == 100 or prs['pageInfo']['hasNextPage']:
            raise ValueError('Contribution limit reached. Paginate before rendering.')
        prefix = start.strftime('%Y-%m')
        commits.append(sum(day['commitCount'] for repo in repos if not repo['repository']['isPrivate']
                           for day in repo['contributions']['nodes'] if day['occurredAt'].startswith(prefix)))
        pulls.append(sum(1 for pr in prs['nodes'] if not pr['pullRequest']['repository']['isPrivate']
                         and pr['occurredAt'].startswith(prefix)))
    return commits, pulls


def render(commits, pulls, dark):
    ink, muted, line, cyan, blue = (
        ('#f0f6fc', '#a5b1bf', '#30363d', '#4ec2d3', '#a999ff') if dark else
        ('#1f2328', '#59636e', '#d1d9e0', '#087f90', '#7154c4'))
    dates = f'{months[0]:%b %Y} – {now.day} {now:%b %Y}'
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="214" viewBox="0 0 840 214">',
        f'<title>Public GitHub activity, {dates}. {sum(commits)} commits, {sum(pulls)} pull requests opened.</title>',
        '<g font-family="system-ui, sans-serif" font-size="14">',
        f'<text x="0" y="21" fill="{ink}" font-size="17" font-weight="600">Public activity</text>',
        f'<text x="838" y="21" fill="{muted}" text-anchor="end">{dates}</text>',
    ]
    for y, label, values, color in [(95, 'Commits', commits, cyan), (174, 'Pull requests', pulls, blue)]:
        svg.extend([
            f'<text x="0" y="{y-23}" fill="{ink}" font-weight="600" font-size="32">{sum(values):,}</text>',
            f'<text x="1" y="{y-2}" fill="{muted}">{label}</text>',
            f'<path d="M142 {y+.5}H840" stroke="{line}"/>',
        ])
        for i, value in enumerate(values):
            x = 172 + i * 58
            if value:
                h = max(1, round(43 * value / max(values)))
                svg.append(f'<rect x="{x-17}" y="{y-h}" width="34" height="{h}" rx="{min(2, h/2)}" fill="{color}"/>')
                svg.append(f'<text x="{x}" y="{y-h-5}" text-anchor="middle" fill="{ink}" font-size="13">{value}</text>')
            if y == 174:
                month = calendar.month_abbr[months[i].month]
                svg.append(f'<text x="{x}" y="198" text-anchor="middle" fill="{muted}">{month}</text>')
    return '\n'.join(svg + ['</g></svg>', ''])


if __name__ == '__main__':
    counts = contributions()
    print(counts)
    for theme in ['dark', 'light']:
        Path(__file__).with_name('assets').joinpath(f'{theme}.svg').write_text(render(*counts, theme == 'dark'))
