"""How the monitor reads: GitHub's API and the three sites' pages, each request tried up to three times with a growing
pause between tries. A busy or failing server (HTTP 429 or 5xx) or no answer at all is tried again; any other answer is
returned as it is, for the caller to judge. The monitor only reads, except for the few calls its caller makes on purpose:
issues that notify, and runs it starts to recover from a missed one.

The token is GitHub's own for the workflow (GITHUB_TOKEN). It is sent only to api.github.com and never printed.
"""
import json, time, urllib.error, urllib.request

API = 'https://api.github.com'
AGENT = 'the-margin-monitor/1.0 (+https://ka82205.github.io/the-margin/ops.html)'
RETRY = (429, 500, 502, 503, 504)


class Failed(Exception):
    """A request that did not get the answer wanted. status: the HTTP status, or None when nothing answered."""
    def __init__(self, url, status, why):
        super().__init__(f'{status or "no answer"} from {url.split("?")[0]}: {why}')
        self.url, self.status, self.why = url, status, why


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):          # a log is a redirect to storage that must not see the token
        return None


class Web:
    def __init__(self, token=None, tries=3, pause=2.0, timeout=30, sleep=time.sleep, clock=time.time):
        self.token, self.tries, self.pause, self.timeout, self.sleep, self.clock = token, tries, pause, timeout, sleep, clock
        self.calls, self.api_left, self.sunset = 0, None, set()

    def request(self, url, method='GET', body=None, headers=None, follow=True):
        """(status, bytes, headers) for one request, tried again on 429, 5xx and no answer, the pause tripling each time
        (2, 6, 18 seconds), or as long as the server asks (Retry-After, up to a minute)."""
        h = {'User-Agent': AGENT}; h.update(headers or {})
        data = None if body is None else json.dumps(body).encode()
        if data is not None: h['Content-Type'] = 'application/json'
        opener = urllib.request.build_opener() if follow else urllib.request.build_opener(_NoRedirect)
        wait = self.pause
        for attempt in range(self.tries):
            self.calls += 1
            try:
                with opener.open(urllib.request.Request(url, data=data, method=method, headers=h), timeout=self.timeout) as r:
                    return r.status, r.read(), r.headers
            except urllib.error.HTTPError as e:
                hd = e.headers or {}
                if e.code in (301, 302, 303, 307, 308) and not follow:
                    return e.code, b'', hd
                limited = e.code == 403 and str(hd.get('X-RateLimit-Remaining', '')) == '0'
                if (e.code not in RETRY and not limited) or attempt == self.tries - 1:
                    try: payload = e.read()
                    except Exception: payload = b''          # noqa: BLE001
                    return e.code, payload, hd
                ra = str(hd.get('Retry-After', ''))
                self.sleep(min(float(ra), 60.0) if ra.isdigit() else wait)
            except Exception as e:                           # noqa: BLE001  no answer: refused, reset, timed out
                if attempt == self.tries - 1:
                    raise Failed(url, None, f'{type(e).__name__}: {e}') from None
                self.sleep(wait)
            wait *= 3
        raise Failed(url, None, 'no answer')                 # not reached

    # ------------------------------------------------------------------------------------------------ GitHub's API
    def gh(self, path, method='GET', body=None, ok=(200, 201, 204), text=False):
        url = path if path.startswith('http') else API + path
        h = {'Accept': 'application/vnd.github+json'}
        if self.token: h['Authorization'] = f'Bearer {self.token}'
        status, data, hd = self.request(url, method, body, h)
        left = hd.get('X-RateLimit-Remaining') if hd else None
        if left is not None and str(left).isdigit(): self.api_left = int(left)
        if hd and (hd.get('Sunset') or hd.get('Deprecation')): self.sunset.add(url.split('?')[0])
        if status not in ok:
            raise Failed(url, status, _why(data))
        if text: return data.decode('utf-8', 'replace')
        return json.loads(data) if data else None

    def gh_log(self, path):
        """A job's log: GitHub answers with a redirect to storage, which is followed without the token."""
        h = {'Accept': 'application/vnd.github+json'}
        if self.token: h['Authorization'] = f'Bearer {self.token}'
        status, data, hd = self.request(API + path, headers=h, follow=False)
        if status in (301, 302, 303, 307, 308) and hd.get('Location'):
            status, data, hd = self.request(hd['Location'])
        if status != 200:
            raise Failed(API + path, status, _why(data))
        return data.decode('utf-8', 'replace')

    # ------------------------------------------------------------------------------------------------- web pages
    def page(self, url, fresh=True):
        """(status, text) of a page. fresh: a query that no cache has seen, so the copy is the one being served now."""
        if fresh: url += ('&' if '?' in url else '?') + f'monitor={int(self.clock())}'
        status, data, _ = self.request(url, headers={'Cache-Control': 'no-cache'})
        return status, data.decode('utf-8', 'replace')

    def text(self, url, fresh=True):
        status, body = self.page(url, fresh)
        if status != 200: raise Failed(url, status, body[:200])
        return body

    def json(self, url, fresh=True):
        body = self.text(url, fresh)
        try:
            return json.loads(body)
        except ValueError as e:
            raise Failed(url, 200, f'not valid JSON ({e})') from None


def _why(data):
    try:
        return (json.loads(data) or {}).get('message') or ''
    except Exception:                                        # noqa: BLE001
        return (data or b'')[:200].decode('utf-8', 'replace')
