"""The dates ahead, through the 2028 election, and what should have happened by each. A milestone is shown as upcoming,
watched (its window is open), done, or late; a late one is a finding. Some arrive by themselves; a few need a person
(the authors' own forecasts, Norpoth's call), and those are listed as manual actions when they arrive.

Also here, the two outside sources the monitor reads itself, once a day:
    Wikipedia's table of Lichtman's predictions   is a 2028 row published, and has The Margin shown it within two days?
    primarymodel.com (from January 2028)          has Norpoth published his 2028 call, and has it been entered?
"""
import datetime as dt, os, json, re, sys
from .base import OWNER, Finding, day, raw, repo_url, say_day, site_file
from .web import Failed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # the repository: output_checks.py, lichtman.py

D = dt.date


def _primaries(ctx):
    try:
        return ctx.web.json(raw('fifty-two-keys', 'data/primaries.json'))
    except Failed:
        return None


def _sources(ctx):
    L = ctx.data.get('live') or {}; N = ctx.data.get('nowcast') or {}
    return ((L.get('academic') or {}).get('sources')) or N.get('model_sources') or {}


NORPOTH_FILES = (('the-margin', 'misery.py'), ('fifty-two-keys', 'economy_rules.py'))     # where the 2028 call is entered: The Margin's study, and Misery and Momentum's forecast


def _norpoth_entered(ctx):
    """Norpoth's 2028 call as entered in both files, or None until both have it (and say the same)."""
    said = []
    for repo, path in NORPOTH_FILES:
        try:
            t = ctx.web.text(raw(repo, path))
        except Failed:
            return None
        m = re.search(r'PRIMARY_MODEL_NEXT\s*=\s*\{\s*2028\s*:\s*(None|True|False)\s*\}', t)
        if not m or m.group(1) == 'None': return None
        said.append(m.group(1) == 'True')
    return said[0] if len(set(said)) == 1 else None


def m_midterm(ctx):
    if ctx.today < D(2026, 12, 22): return 'upcoming', ''
    oks = [c for c in ctx.components if c['site'] == 'the-margin' and c['name'].endswith('after the election')]
    if oks and all(c.get('ok') for c in oks): return 'done', 'the after-election jobs report success'
    return 'watched', 'some results not in yet (each job\'s health file says what is missing)'


def m_d01(ctx):
    d01 = ((ctx.data.get('keys') or {}).get('calls') or {}).get('D01') or {}
    if d01.get('final'): return 'done', 'D01 is final'
    return ('watched' if ctx.today >= D(2027, 1, 10) else 'upcoming'), 'waiting for the list of the new Congress\'s members'


def m_desart_freeze(ctx):
    N = ctx.data.get('nowcast') or {}
    if (N.get('desart_final') or {}).get('frozen'): return 'done', 'the long-range model runs on the October 2027 polls'
    if ctx.today < D(2027, 11, 7): return 'upcoming', ''
    if ctx.today >= D(2027, 11, 12):
        ctx.add(Finding('milestone/desart-freeze', 'ACTION', 'tipping-point', 'Nowcast (the two academic models)', 'The long-range model has not been fixed on the October 2027 polls (due November 7, 2027)',
                        since='2027-11-07', link=repo_url('tipping-point', '/actions/workflows/update.yml'),
                        cause='The October polls could not be read fresh on the freeze day; the run retries hourly ("will retry" in its log).',
                        working='The Nowcast still runs on the polls as they stand.', fix='The run log says what could not be read.', you='Yes: ask for a look in a chat.'))
        return 'late', 'not fixed yet'
    return 'watched', 'the run retries until the October polls are read fresh'


def m_author(model, start, expect):
    def check(ctx):
        if _sources(ctx).get(model) == "authors' forecast": return 'done', 'put in'
        if ctx.today < start: return 'upcoming', f'expected about {expect}'
        return 'watched', 'Crossref is searched daily; a find is reported at once'
    return check


def m_norpoth(ctx):
    if ctx.today < D(2027, 12, 1): return 'upcoming', 'primarymodel.com is watched from January 2028'
    entered = _norpoth_entered(ctx)
    if entered is not None: return 'done', 'entered: ' + ('favors the party in power' if entered else 'favors the challengers')
    if ctx.today < D(2028, 1, 1): return 'upcoming', 'primarymodel.com is watched from January 2028'
    return 'watched', norpoth(ctx)


def m_nh(ctx):
    if ctx.today < D(2028, 2, 15): return 'upcoming', ''
    try:
        t = ctx.web.text(raw('fifty-two-keys', 'data/nh_primaries.csv'))
    except Failed:
        return 'watched', 'the file could not be read'
    if re.search(r'^2028,', t, re.M): return 'done', 'New Hampshire\'s 2028 results are in'
    if ctx.today >= D(2028, 3, 31):
        ctx.add(Finding('milestone/nh', 'WATCH', 'fifty-two-keys', 'Nominations', "New Hampshire's 2028 primary results are not in data/nh_primaries.csv yet",
                        link=repo_url('fifty-two-keys', '/blob/main/data/nh_primaries.csv'), cause="New Hampshire's own site refuses most reads; The Green Papers' copy is the fallback.",
                        fix='RUNBOOK.md, Exceptions: an entry by hand with its source settles it.', you='A look.'))
        return 'late', 'not in yet'
    return 'watched', ''


def m_primaries(ctx):
    P = _primaries(ctx)
    if P is None: return 'watched', 'the nomination reading could not be read'
    chk = P.get('checked'); old = ctx.days_old(chk)
    limit = 3 if ctx.today >= D(2028, 1, 1) else 9
    if old is not None and old > limit and ctx.today <= D(2028, 8, 1):
        ctx.add(Finding('fifty-two-keys/nominations-read', 'ACTION' if ctx.today >= D(2028, 1, 1) else 'WATCH', 'fifty-two-keys', 'Nominations',
                        f'The nomination sources were last read {say_day(chk)} (read weekly until 2028, then daily)', since=chk,
                        link=repo_url('fifty-two-keys', '/blob/main/data/primaries.json'), cause=str(P.get('last_failure') or 'The weekly read did not happen or failed.')[:200],
                        working='The nomination keys keep their last reading; they are never counted as no for a missing source.', fix='The run log\'s "Nominations:" line says what failed.'))
    keys = P.get('keys') or {}
    said = ', '.join(f"{k} {v.get('state')}" for k, v in sorted(keys.items()))
    if ctx.today < D(2028, 1, 15): return 'upcoming', f'read every Monday; last {say_day(chk)}'
    return 'watched', said


def m_nominees(ctx):
    K = (ctx.data.get('keys') or {}).get('calls') or {}
    L = ctx.data.get('live') or {}; T = L.get('tickets') or {}
    named = all(((T.get(s) or {}).get('president') or {}).get('name') for s in ('dem', 'rep'))
    settled = all((K.get(k) or {}).get('status') == 'settled' for k in ('E04', 'E05', 'E06', 'E07'))
    if named and settled: return 'done', 'both nominees known on both sites'
    if ctx.today < D(2028, 3, 1): return 'upcoming', ''
    if ctx.today >= D(2028, 8, 31):
        ctx.add(Finding('milestone/nominees', 'ACTION', 'all', 'Nominations', 'After both conventions the nominees are not set on every site',
                        detail=f"Tipping Point tickets named: {named}; Misery and Momentum's E04 to E07 settled: {settled}", link=site_file('tipping-point', 'live.js'),
                        cause='The nominee reader (Wikipedia, The Green Papers) has not caught up, or a source changed shape.', you='Yes: ask for a look in a chat.'))
        return 'late', 'not set yet'
    return 'watched', f"Tipping Point names both: {'yes' if named else 'no'}; Misery and Momentum nomination keys settled: {'yes' if settled else 'no'}"


def m_june(ctx):
    L = ctx.data.get('live') or {}; A = L.get('approval') or {}
    if ctx.today < D(2028, 6, 1): return 'upcoming', ''
    june = A.get('june') or []
    if A.get('mode') == 'official' or len(june) >= 10: return 'done', f"{len(june)} June days in the series; mode {A.get('mode')}"
    if ctx.today >= D(2028, 6, 25):
        sev = 'ACTION' if ctx.today >= D(2028, 7, 5) else 'WATCH'
        ctx.add(Finding('milestone/june-approval', sev, 'tipping-point', 'Approval', f"June 2028 approval: {len(june)} days in the series and the official window not in use",
                        link=site_file('tipping-point', 'live.js'), cause="Fewer than two of the paper's surveys have a June poll yet.", working='The trailing 60-day average, pooled the same way, stands in.',
                        fix='Usually nothing: it switches once two of the surveys have June polls.'))
        return 'late' if sev == 'ACTION' else 'watched', 'waiting for June polls'
    return 'watched', f"{len(june)} June days so far"


def m_close(ctx):
    c = (ctx.data.get('keys') or {}).get('count') or {}
    if c.get('closed'): return 'done', 'the count is closed'
    return ('upcoming' if ctx.today < D(2028, 8, 1) else 'late'), f"{(ctx.data.get('keys') or {}).get('horizon', {}).get('days_to_close', '?')} days to go"


def m_official(ctx):
    """Misery and Momentum locks its official 2028 call at the first update after noon Eastern on November 1, 2028
    (misery-and-momentum/forecast.py writes data/official_call_2028.json once)."""
    if ctx.today < D(2028, 11, 1): return 'upcoming', 'noon Eastern, November 1, 2028'
    try:
        o = ctx.web.json(raw('fifty-two-keys', 'data/official_call_2028.json'))
    except Failed:
        o = None
    if o and o.get('call'): return 'done', 'the official call: the ' + ('Democrats' if o['call'] == 'D' else 'Republicans')
    if ctx.today >= D(2028, 11, 2):
        ctx.add(Finding('milestone/official-call', 'ACTION', 'fifty-two-keys', 'Forecast', "Misery and Momentum's official 2028 call was due at noon Eastern on November 1, 2028 and is not locked",
                        since='2028-11-01', link=repo_url('fifty-two-keys', '/actions/workflows/update.yml'),
                        cause='No update has run since the moment, or the runs since then failed before the forecast step.',
                        working='The site still shows the call as it stands; only the lock is missing.',
                        fix='The next update that runs through forecast.py locks it (data/official_call_2028.json).', you='Yes: start the update, or ask in a chat.'))
        return 'late', 'not locked yet'
    return 'watched', 'locked by the first update after noon Eastern'


def m_issues(ctx):
    """The polls on the issues count in The Margin's last hundred days (model.issues_share): is there a recent one, and are
    they being read?"""
    M_ = ctx.data.get('margin') or {}; I = (M_.get('forecast') or {}).get('inputs') or {}; polls = (I.get('issues') or {}).get('polls') or []
    last = max((p.get('last') or '' for p in polls), default=None) or None; read = ((M_.get('inputs') or {}).get('read') or {}).get('issues')
    if ctx.today <= D(2028, 7, 30): return 'upcoming', f'latest poll to {say_day(last)}' if last else 'no poll in hand'
    if ctx.today > D(2028, 11, 7): return 'done', f"{100 * (I.get('issues_share') or 0):.0f}% of the national number at the end"
    old, unread = ctx.days_old(last), ctx.days_old(read)
    if last is None or old > 60 or unread is None or unread > 3:
        ctx.add(Finding('the-margin/issue-polls', 'ACTION' if last is None or old > 90 else 'WATCH', 'the-margin', 'Presidential forecast',
                        f'The polls on the issues: the latest is to {say_day(last) if last else "no day in the last year"}, last looked for with success {say_day(read)}', since=last,
                        link=repo_url('the-margin', '/blob/main/data/issues/monthly.csv'), cause='The monthly Strength In Numbers/Verasight poll has not asked the question, or its page or Gallup\'s was not read.',
                        working='The forecast averages the polls of the last 90 days, or else uses the last one up to a year old; with none, the approval equation and Tipping Point\'s models keep the whole of their part.',
                        fix='RUNBOOK.md, "Of the polls on the issues, a source was not read": a poll can be added by hand in data/issues/monthly.csv.', you='A look, if it lasts.'))
    return 'watched', f"{100 * (I.get('issues_share') or 0):.0f}% of the national number; latest poll to {say_day(last)}"


def m_freeze(ctx):
    if ctx.data.get('tp_frozen'): return 'done', 'the academic forecast is fixed; the live feed keeps updating'
    if ctx.today < D(2028, 8, 6): return 'upcoming', ''
    if ctx.today >= D(2028, 8, 14):
        ctx.add(Finding('milestone/tp-freeze', 'ACTION', 'tipping-point', 'Nowcast (the two academic models)', 'The final forecast was due by August 13, 2028 and has not been posted',
                        since='2028-08-06', link=repo_url('tipping-point', '/actions/workflows/update.yml'), cause='A source could not be read cleanly, or June\'s economic figures are later than a week.',
                        fix='The run log\'s "final forecast was NOT published" line says why.', you='Yes: ask for a look in a chat.'))
        return 'late', ''
    return 'watched', 'posted on the publish day, or up to a week later if June\'s state economic figures are late'


def m_election(ctx):
    if ctx.today < D(2028, 11, 7): return 'upcoming', 'The Margin and Tipping Point\'s live feed keep updating through it'
    as_of = ((ctx.data.get('margin') or {}).get('forecast') or {}).get('as_of')
    return ('done' if as_of and day(as_of) >= D(2028, 11, 7) else 'watched'), f'forecast of {say_day(as_of)}'


def m_results(year):
    def check(ctx):
        start = D(year, 12, 22) if year == 2026 else D(year, 12, 21) if year == 2027 else D(year, 12, 26)
        if ctx.today < start: return 'upcoming', 'seven weeks after the election'
        return m_midterm(ctx) if year == 2026 else ('watched', 'the after-election jobs add them as the results settle')
    return check


def m_reminder(text):
    def check(ctx):
        return 'reminder', text
    return check


MILESTONES = [
    ('2026-12-22', 'the-margin', "The 2026 Senate, House and governor results go into the models (seven weeks after the election)", m_results(2026)),
    ('2027-01-10', 'fifty-two-keys', 'D01 (House seats) becomes final once the new Congress\'s members are listed', m_d01),
    ('2027-10-09', 'the-margin', 'Louisiana votes for governor (if nobody wins more than half, a runoff follows on November 20)', lambda ctx: ('upcoming' if ctx.today < D(2027, 10, 9) else 'done', 'in the governor forecast')),
    ('2027-10-15', 'monitor', 'Log in to healthchecks.io once: it deletes accounts with no log-in for a year', m_reminder('a yearly log-in keeps the outside alarm')),
    ('2027-11-02', 'the-margin', 'Kentucky and Mississippi elect governors', lambda ctx: ('upcoming' if ctx.today < D(2027, 11, 2) else 'done', 'in the governor forecast')),
    ('2027-11-07', 'tipping-point', "Tipping Point fixes the long-range model on October 2027's polls; it joins The Margin's national number", m_desart_freeze),
    ('2027-11-15', 'tipping-point', "Jay DeSart's own 2028 forecast (expected about a year before the election)", m_author('desart', D(2027, 9, 1), 'November 2027')),
    ('2027-12-21', 'the-margin', 'The 2027 governor results go into the model', m_results(2027)),
    ('2028-01-01', 'the-margin', "Norpoth's Primary Model call for 2028 (after the early primaries; entered by hand)", m_norpoth),
    ('2028-01-15', 'fifty-two-keys', 'The 2028 primaries begin; the nomination sources are read daily', m_primaries),
    ('2028-02-15', 'fifty-two-keys', "New Hampshire's official primary results", m_nh),
    ('2028-03-01', 'all', "GitHub may withdraw its API version 2022-11-28 from about now; the clock and the sites use 2026-03-10 (RUNBOOK.md)", m_reminder('nothing to do unless GitHub announces a newer version')),
    ('2028-06-01', 'all', "June 2028 approval: Tipping Point's official window; The Margin's approval allowance closes after ten June days", m_june),
    ('2028-06-15', 'all', 'Both parties\' nominees known (a majority of pledged delegates); both sites name them', m_nominees),
    ('2028-07-30', 'tipping-point', "Enns and colleagues' own 2028 forecast (about 100 days before the election)", m_author('enns', D(2028, 7, 1), 'late July 2028')),
    ('2028-07-30', 'the-margin', "Which party people trust on the issues starts to count in The Margin's national number, and grows to Election Day", m_issues),
    ('2028-08-01', 'fifty-two-keys', "Misery and Momentum: the keys' count closes on the figures published by this day", m_close),
    ('2028-08-06', 'tipping-point', "Tipping Point posts its final forecast and fixes it; its live feed keeps supplying The Margin", m_freeze),
    ('2028-10-15', 'monitor', 'Log in to healthchecks.io once more (a year after the last)', m_reminder('a yearly log-in keeps the outside alarm')),
    ('2028-11-01', 'fifty-two-keys', "Misery and Momentum makes its official 2028 call (noon Eastern) and locks it", m_official),
    ('2028-11-07', 'all', 'Election Day: The Margin keeps updating through it', m_election),
    ('2028-12-26', 'the-margin', 'The 2028 results go into the Senate, House and governor models', m_results(2028)),
]


def milestones(ctx):
    for date, site, what, check in MILESTONES:
        if 'healthchecks' in what and not ctx.data.get('deadman'): continue        # only if the optional outside alarm is used
        try:
            state, note = check(ctx)
        except Exception as e:                           # noqa: BLE001  one milestone never stops the rest
            state, note = 'unknown', f'could not be checked ({type(e).__name__})'
        ctx.milestones.append({'date': date, 'site': site, 'what': what, 'state': state, 'note': note})
    for date, site, what, check in MILESTONES:
        if check.__name__ == 'check' and 'healthchecks' in what and ctx.data.get('deadman') and D.fromisoformat(date) <= ctx.today <= D.fromisoformat(date) + dt.timedelta(days=45):
            ctx.manual.append({'what': 'Log in to healthchecks.io', 'severity': 'WATCH', 'due': date, 'why': 'Free accounts with no log-in for a year are deleted, which would end the outside alarm.',
                               'how': 'Open healthchecks.io and sign in; nothing else.'})


# ------------------------------------------------------------------------------------------- outside sources, daily
def daily(ctx, key):
    """True once per Eastern day for this key (a check that should not ask an outside site every hour)."""
    seen = ctx.state.setdefault('seen', {}).setdefault('daily', {})
    if seen.get(key) == str(ctx.today): return False
    seen[key] = str(ctx.today); return True


def lichtman(ctx):
    """Wikipedia's table of Lichtman's predictions, read with The Margin's own reader. A 2028 row that The Margin has not
    shown two days after it first appeared is reported (The Margin shows a row once it has read it on two days)."""
    rec = ctx.seen('lichtman') or {}
    if daily(ctx, 'lichtman'):
        sys.path.insert(0, ROOT)
        try:
            import lichtman as LI
            page = ctx.web.json(LI.URL, fresh=False)['parse']; got = LI.ratings(page['text'])
            rec = {'read': str(ctx.today), 'row': got, 'first': rec.get('first') if (rec.get('row') == got and got) else (str(ctx.today) if got else None)}
            ctx.remember('lichtman', rec)
        except Exception as e:                           # noqa: BLE001
            rec = dict(rec, failed=f'{type(e).__name__}: {str(e)[:120]}', failed_on=str(ctx.today)); ctx.remember('lichtman', rec)
    shown = (ctx.data.get('lichtman_wiki') or {}).get('shown')
    if rec.get('row') and shown != rec['row'] and rec.get('first') and (ctx.today - D.fromisoformat(rec['first'])).days >= 2:
        ctx.add(Finding('the-margin/lichtman-not-shown', 'ACTION', 'the-margin', 'Research data', f"Lichtman's 2028 predictions are on Wikipedia since {say_day(rec['first'])} and not yet on The Margin",
                        since=rec['first'], link='https://en.wikipedia.org/wiki/The_Keys_to_the_White_House', cause="The Margin's daily read of the table failed, or its table changed shape.",
                        fix="The hourly run's log has a line \"Lichtman's ratings\"; lichtman.py may need to learn the new layout.", you='Yes: ask for a look in a chat.'))


NORPOTH = 'https://primarymodel.com/'


def norpoth(ctx):
    """From January 2028, primarymodel.com once a day, until the call is entered in misery.py and in Misery and Momentum's economy_rules.py (the misery-and-momentum repository)."""
    rec = ctx.seen('norpoth') or {}
    if daily(ctx, 'norpoth'):
        try:
            text = re.sub(r'<[^>]+>', ' ', ctx.web.text(NORPOTH, fresh=False)); text = re.sub(r'\s+', ' ', text)
            hit = re.search(r'[^.]{0,160}\b2028\b[^.]{0,200}?(\d{2,3}(?:\.\d)?\s*%|certain|\bcertainty\b)[^.]{0,120}', text, re.I)
            rec = {'read': str(ctx.today), 'found': hit.group(0).strip()[:300] if hit else None, 'first': rec.get('first') or (str(ctx.today) if hit else None)}
        except Failed as e:
            rec = dict(rec, failed=str(e)[:160], failed_on=str(ctx.today))
        ctx.remember('norpoth', rec)
    if rec.get('found'):
        ctx.manual.append({'what': "Enter Norpoth's 2028 Primary Model call", 'severity': 'ACTION', 'why': rec['found'],
                           'how': "Set PRIMARY_MODEL_NEXT = {2028: True} in the-margin/misery.py and in misery-and-momentum/economy_rules.py if it favors the party in power's nominee, False if the challengers', and commit both (RUNBOOK.md). Or say it in a chat."})
        ctx.add(Finding('the-margin/norpoth', 'ACTION', 'the-margin', 'Research data', "primarymodel.com appears to show Norpoth's 2028 call, and it is not entered yet",
                        detail=rec['found'], since=rec.get('first'), link=NORPOTH, cause='Published; it is entered by hand (one line in each of two files).',
                        working="The Margin: its Research tab only. Misery and Momentum: its call keeps following the economy, and a call for the party in power cannot be confirmed, until it is in.",
                        fix="Set PRIMARY_MODEL_NEXT in the-margin/misery.py and misery-and-momentum/economy_rules.py (RUNBOOK.md, Once, in early 2028).", you='Yes: one line in each, or say the call in a chat.'))
        return 'a 2028 call appears to be out: ' + rec['found'][:80]
    if rec.get('failed_on') and rec.get('failed_on') == str(ctx.today) and ctx.days_old(rec.get('read')) and ctx.days_old(rec.get('read')) > 3:
        ctx.add(Finding('the-margin/norpoth-unread', 'WATCH', 'the-margin', 'Research data', f"primarymodel.com has not been read since {say_day(rec.get('read'))}", link=NORPOTH,
                        cause=rec.get('failed', ''), fix='Look at the site by hand now and then until the call is out.'))
    return 'nothing for 2028 yet' + (f" (read {say_day(rec.get('read'))})" if rec.get('read') else '')
