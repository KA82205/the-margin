"""The "What changed" record (run_2028.record_change): a day is written only when the chance the page shows, a whole
percent, differs from the day before's; with the forecast's own split of what moved it; a day whose chance comes back
loses its entry; and nothing breaks without a history.

    python tests/test_changes.py
"""
import json, os, sys, tempfile

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, HERE)
os.chdir(HERE)
import pandas as pd                                                         # noqa: E402
import run_2028 as R                                                        # noqa: E402

R.CHANGES = os.path.join(tempfile.mkdtemp(), 'changes.json')                # never the real file
POLL = lambda who, day, a, d: {'pollster': who, 'date': day, 'approve': a, 'disapprove': d, 'added': day}
YESTERDAY = {'approval': {'window': ['2026-10-29', '2026-11-28'], 'polls': [POLL('YouGov', '2026-11-16', 34, 62), POLL('Ipsos', '2026-11-16', 32, 66), POLL('The Honest Poll', '2026-10-29', 37, 62)]}}
TODAY = {'approval': {'window': ['2026-10-30', '2026-11-29'], 'polls': [POLL('YouGov', '2026-11-23', 33, 63), POLL('Ipsos', '2026-11-16', 32, 66), POLL('Verasight', '2026-11-25', 31, 66)]}}
R.nowcast = lambda prev=False: YESTERDAY if prev else TODAY                 # never the real Nowcast files


def history(p_dem, p_rep, date='2026-11-28'):
    return pd.DataFrame([{'date': '2026-11-27', 'p_dem': 0.69, 'p_rep': 0.305, 'p_model': 0.69, 'national': 52.0, 'ev_median': 300},
                         {'date': date, 'p_dem': p_dem, 'p_rep': p_rep, 'p_model': p_dem, 'national': 52.05, 'ev_median': 301}])


def forecast(p_dem, p_rep, split_from='2026-11-28', p_prev=0.6979):
    parts = [{'key': 'polls', 'name': 'National polls', 'd': 0.0}, {'key': 'approval', 'name': 'Presidential approval', 'd': 0.0032},
             {'key': 'models', 'name': "Tipping Point's models", 'd': 0.0048}, {'key': 'time', 'name': 'Time until the election', 'd': 0.00003}]
    return {'as_of': '2026-11-29', 'p_dem': p_dem, 'p_rep': p_rep, 'national': 52.12, 'ev_median': 302,
            'change': {'from': split_from, 'p_prev': p_prev, 'p': p_dem, 'other': 0.0, 'parts': parts, 'approval': [-31.2, -31.6], 'polls': [28, 28], 'state_polls': [1, 1]}}


def entries():
    return json.load(open(R.CHANGES)) if os.path.exists(R.CHANGES) else []


def test_shown_rounds_as_the_page_does():
    assert R.shown(0.6979, 0.2971) == 70 and R.shown(0.7059, 0.2891) == 71
    assert R.shown(0.705, 0.295) == 71 and R.shown(0.5, 0.5) == 50                       # halves round up, as Math.round does


def test_a_day_the_shown_chance_moves_is_recorded_with_what_moved_it():
    if os.path.exists(R.CHANGES): os.remove(R.CHANGES)
    R.record_change(forecast(0.7059, 0.2891), history(0.6979, 0.2971))
    (e,) = entries()
    assert e['date'] == '2026-11-29' and e['since'] == '2026-11-28' and e['shown'] == [70, 71] and e['national'] == [52.05, 52.12]
    assert [p['key'] for p in e['parts']] == ['approval', 'models'], 'parts that did not move, or moved by less than a twentieth of a point, are left out'
    assert abs(e['method']) < 0.0005 and e['approval'] == [-31.2, -31.6]


def test_a_day_the_shown_chance_holds_is_not_recorded():
    if os.path.exists(R.CHANGES): os.remove(R.CHANGES)
    R.record_change(forecast(0.7001, 0.2969), history(0.6979, 0.2971))
    assert entries() == []


def test_a_day_whose_chance_comes_back_loses_its_entry_and_others_stay():
    if os.path.exists(R.CHANGES): os.remove(R.CHANGES)
    json.dump([{'date': '2026-11-20', 'shown': [62, 69]}], open(R.CHANGES, 'w'))
    R.record_change(forecast(0.7059, 0.2891), history(0.6979, 0.2971))
    assert [e['date'] for e in entries()] == ['2026-11-20', '2026-11-29']
    R.record_change(forecast(0.6990, 0.2960), history(0.6979, 0.2971))                  # a later run the same day, back to 70%
    assert [e['date'] for e in entries()] == ['2026-11-20']


def test_a_split_from_another_day_is_not_given_as_the_reason():
    if os.path.exists(R.CHANGES): os.remove(R.CHANGES)
    R.record_change(forecast(0.7059, 0.2891, split_from='2026-11-26'), history(0.6979, 0.2971))
    (e,) = entries()
    assert e['parts'] is None and e['method'] is None and e['shown'] == [70, 71]


def test_the_approval_polls_that_came_in_and_left_are_named():
    a = R.approval_polls()
    assert [q['pollster'] for q in a['added']] == ['YouGov', 'Verasight'] and [q['pollster'] for q in a['dropped']] == ['YouGov', 'The Honest Poll']
    assert a['window'] == ['2026-10-30', '2026-11-29'] and a['window_days'] == 30, 'a pollster\'s newer poll shows as one in and one out; the old poll past the window as out'
    if os.path.exists(R.CHANGES): os.remove(R.CHANGES)
    R.record_change(forecast(0.7059, 0.2891), history(0.6979, 0.2971))
    assert entries()[0]['approval_polls'] == a
    R.record_change(forecast(0.7059, 0.2891, split_from='2026-11-26'), history(0.6979, 0.2971))
    assert entries()[0]['approval_polls'] is None, 'the polls are compared only across the day the split is from'


def test_no_history_writes_nothing():
    if os.path.exists(R.CHANGES): os.remove(R.CHANGES)
    R.record_change(forecast(0.7059, 0.2891), pd.DataFrame())
    assert entries() == []


if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn(); print('ok', name)
