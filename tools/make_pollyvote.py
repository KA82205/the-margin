"""data/pollyvote.csv, from the PollyVote's own replication files on the Harvard Dataverse (CC0), for the Research tab's
study of combining forecasts:
    Data_vote_expectations_and_pollyvote.xlsx      doi:10.7910/DVN/27967   Graefe (2015), the last 100 days of 1992-2012
    PollyVote2012.xlsx                             doi:10.7910/DVN/POLLYVOTE2012   the 2012 forecast as it was published
    20241105_PollyVote_2024_data_final.xlsx        doi:10.7910/DVN/6XKQLA  every forecast in the 2024 PollyVote, to its last
                                                                            update on the morning of November 5, 2024
Put the three in one folder, then:

    python tools/make_pollyvote.py <that folder>

One row for each of the last 100 days before each election (days 1 is the last forecast), every figure the share of the
two-party vote for the party holding the White House, as PollyVote's files give it:
    pollyvote     the average, made the same way every year: the four parts through 2008 (polls, the Iowa Electronic Markets,
                  experts, models); in 2024 the average of polls, expectations, models and a naive forecast
    published     the forecast PollyVote published that day, where that is not the same: 2012 had index models as a fifth
                  part. Blank for 1992-2000, which PollyVote worked out afterward from forecasts published at the time
    polls         its combination of poll averages
    markets       the Iowa Electronic Markets (a week's average) through 2012; in 2024 the crowd forecasts (the Iowa
                  market, Metaculus and Polymarket)
    experts       its survey of experts (from 2004)
    models        the forecasting models published by political scientists and others, combined
    citizens      voters asked who they expect to win (vote expectation surveys), compiled from the surveys of the time;
                  part of the PollyVote itself only from 2016
    naive         2024 only: the forecast that expects a close race (the electoral cycle and an even split)
    expectations  2024 only: the part made of markets, experts and citizens
"""
import datetime as dt, os, sys
import openpyxl
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VE = {'PollyVote': 'pollyvote', 'PollyVote original': 'pollyvote', 'Polls': 'polls', 'IEM': 'markets', 'Experts': 'experts',
      'Models': 'models', 'Vote expectations': 'citizens'}          # the first column of each name is the combined one
P24 = {'Polls': 'polls', 'Expectations': 'expectations', 'Models': 'models', 'Naive': 'naive', 'Crowd': 'markets', 'Experts': 'experts', 'Citizens': 'citizens'}
COLS = ['year', 'days', 'pollyvote', 'published', 'polls', 'markets', 'experts', 'models', 'citizens', 'naive', 'expectations']


def number(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def day_of(x):
    if isinstance(x, dt.datetime): return x.date()
    if isinstance(x, (int, float)): return dt.date(1899, 12, 30) + dt.timedelta(days=int(x))      # an Excel day number
    return None


def main(folder):
    rows = []
    ve = openpyxl.load_workbook(os.path.join(folder, 'Data_vote_expectations_and_pollyvote.xlsx'), read_only=True, data_only=True)
    for y in (1992, 1996, 2000, 2004, 2008, 2012):
        sheet = list(ve[f'{y}_forecasts'].iter_rows(values_only=True)); head = sheet[2]
        col = {}
        for j, h in enumerate(head):
            if h in VE and VE[h] not in col: col[VE[h]] = j
        assert set(col) == {'pollyvote', 'polls', 'markets', 'experts', 'models', 'citizens'}, (y, col)
        for r in sheet[3:]:
            if isinstance(r[0], (int, float)) and 1 <= r[0] <= 100:
                rows.append(dict({k: number(r[j]) for k, j in col.items()}, year=y, days=int(r[0])))
    # 2012 as published: the Errors sheet, its own combination with index models as a fifth part
    er = list(openpyxl.load_workbook(os.path.join(folder, 'PollyVote2012.xlsx'), read_only=True, data_only=True)['Errors'].iter_rows(values_only=True))
    assert er[1][1] == 'Days to Election day' and er[1][4] == 'PollyVote', er[1]
    pub12 = {int(r[1]): number(r[4]) for r in er[2:] if isinstance(r[1], (int, float)) and 1 <= r[1] <= 100}
    for r in rows:
        if r['year'] in (2004, 2008): r['published'] = r['pollyvote']
        if r['year'] == 2012: r['published'] = pub12[r['days']]
    # 2024: the parts on each day, and their average (PollyVote's own: an equal say for polls, expectations, models, naive)
    wb = openpyxl.load_workbook(os.path.join(folder, '20241105_PollyVote_2024_data_final.xlsx'), read_only=True, data_only=True)
    got = {}
    for r in wb['data'].iter_rows(values_only=True):
        if r[0] == 'Parent' or r[1] not in P24 or number(r[7]) is None: continue
        if r[1] in ('Polls', 'Expectations', 'Models', 'Naive') and r[0] != 'PollyVote': continue
        if r[1] in ('Crowd', 'Experts', 'Citizens') and r[0] != 'Expectations': continue
        got.setdefault(P24[r[1]], {})[day_of(r[2])] = number(r[7])          # the Democrat's share: Kamala Harris, the party in power
    last = dt.date(2024, 11, 5)
    for k in range(1, 101):
        day = last - dt.timedelta(days=k - 1); v = {key: got[key].get(day) for key in P24.values()}
        four = [v['polls'], v['expectations'], v['models'], v['naive']]
        assert None not in four, (day, v)
        v['pollyvote'] = v['published'] = sum(four) / 4
        rows.append(dict(v, year=2024, days=k))
    out = pd.DataFrame(rows)[COLS].sort_values(['year', 'days'])
    final24 = out[(out.year == 2024) & (out.days == 1)].iloc[0]
    assert abs(final24.pollyvote - 50.4875) < 0.005, 'the 2024 average on its last day is the 50.49% PollyVote published that morning'
    assert abs(out[(out.year == 2012) & (out.days == 1)].published.iloc[0] - 51.018) < 0.005 and abs(out[(out.year == 2004) & (out.days == 1)].pollyvote.iloc[0] - 51.506) < 0.005
    out.round(4).to_csv(os.path.join(ROOT, 'data', 'pollyvote.csv'), index=False)
    print('data/pollyvote.csv', len(out), 'rows'); print(out[out.days == 1].round(2).to_string(index=False))


if __name__ == '__main__':
    main(sys.argv[1])
