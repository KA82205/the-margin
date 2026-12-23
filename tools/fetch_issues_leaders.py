"""What the Research tab's study of issues and leaders is made from. Started through the samples workflow (samples.yml,
script tools/fetch_issues_leaders.py), since these sites cannot be reached from everywhere the code is worked on:

    python tools/fetch_issues_leaders.py <folder> [gallup] [monthly] [pollyvote]      all three parts if none is named

    <folder>/issues/gallup.html      Gallup's page of its "most important problem" trends
    <folder>/issues/monthly/         the monthly Strength In Numbers/Verasight reports and the page that lists them
    <folder>/issues/pollyvote/       the PollyVote's page for the model and the charts of its 2024 forecast
    <folder>/issues/_log.json        what was read, and what was not and why

tools/make_issues.py makes data/issues/ from the first two.
"""
import json, os, re, sys, time, urllib.parse, urllib.request

GALLUP = 'https://news.gallup.com/poll/1675/most-important-problem.aspx'
MONTHLY = 'https://www.gelliottmorris.com/p/poll'
POLLYVOTE = 'https://www.pollyvote.com/pollyvote-election-forecasting/models/prospective-models/issues-and-leaders-model/'
CHARTS = {'latest': 'https://datawrapper.dwcdn.net/DqOZr/1/', 'daily': 'https://datawrapper.dwcdn.net/8P1AH/3/'}
UA = 'Mozilla/5.0 (compatible; the-margin/1.0; +https://github.com/KA82205/the-margin)'
LOG = {}


def get(url, tries=2):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*'}), timeout=120) as r:
                return r.read(), r.headers.get('Content-Type')
        except Exception:                                          # noqa: BLE001  a second try before giving up
            if attempt == tries - 1: raise
            time.sleep(4)


def keep(path, url):
    try:
        body, kind = get(url)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f: f.write(body)
        LOG[path] = {'url': url, 'type': kind, 'bytes': len(body)}
        return body
    except Exception as e:                                         # noqa: BLE001  reported; the others go on
        LOG[path] = {'url': url, 'error': f'{type(e).__name__}: {str(e)[:200]}'}
    finally:
        print(path, LOG[path], flush=True); time.sleep(0.6)


def main(out, *names):
    d = os.path.join(out, 'issues'); want = lambda part: not names or part in names
    if want('gallup'): keep(f'{d}/gallup.html', GALLUP)
    if want('monthly'):
        body = keep(f'{d}/monthly/page.html', MONTHLY)
        for link in dict.fromkeys(re.findall(r'/api/v1/file/([0-9a-f-]{36})\.pdf', (body or b'').decode('utf-8', 'replace'))):
            keep(f'{d}/monthly/{link}.pdf', f'https://www.gelliottmorris.com/api/v1/file/{link}.pdf')
    if want('pollyvote'):
        keep(f'{d}/pollyvote/page.html', POLLYVOTE)
        for name, url in CHARTS.items():
            keep(f'{d}/pollyvote/{name}.html', url); keep(f'{d}/pollyvote/{name}.csv', urllib.parse.urljoin(url, 'dataset.csv'))
    os.makedirs(d, exist_ok=True); json.dump(LOG, open(f'{d}/_log.json', 'w'), indent=1)
    print(sum('error' not in v for v in LOG.values()), 'read,', sum('error' in v for v in LOG.values()), 'not')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'samples', *sys.argv[2:])
