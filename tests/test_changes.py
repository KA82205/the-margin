"""The record of what moved the chance (run_2028.record_change and run_2028.reasons): a day is written only when the chance the
page shows, a whole percent, differs from the day before's; with the forecast's own split of what moved it and what
changed in each input (approval and its polls and window, state approval, the economy, the polls of the race, the
candidates, the vice president, the authors' forecasts, the models, the site's own method); a day whose chance comes back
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
R.reason_inputs = lambda: None                                              # never the real files (each test that needs them gives its own)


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


def day(net=-31.2, polls=None, window=('2026-10-30', '2026-11-29'), pooled=False, wait=None, june=None, state=('Civiqs', '2026-11-26'), econ=('2026-09', {'AL': -0.17}, 0.55),
        h2h=None, people=('A Person',), tickets=None, vp=(2.3, False), sources=None, enns=52.14, desart=49.85, final=None, mode='nowcast'):
    """One day's inputs as reasons() reads them: The Margin's inputs and Tipping Point's Nowcast, made up."""
    nc = {'approval': {'approve': 32.5, 'disapprove': 32.5 - net, 'window': list(window), 'pooled': pooled, 'official_wait': wait, 'june': june or [],
                       'polls': polls if polls is not None else [POLL('YouGov', '2026-11-23', 33, 63), POLL('Ipsos', '2026-11-16', 32, 66)],
                       'state_data': {'name': state[0], 'as_of': state[1]}},
          'economy': {'through': econ[0], 'latest': econ[1], 'delta': econ[2]},
          'h2h': {'polls': h2h if h2h is not None else [{'pollster': 'Emerson', 'date': '2026-11-05', 'd': 'D Person', 'r': 'R Person', 'share': 50.2}], 'days': 180,
                  'window': ['2026-06-02', '2026-11-29'], 'people': [{'name': x} for x in people]},
          'tickets': tickets or {'dem': {}, 'rep': {}}, 'sitting_vp': 'JD Vance', 'vp': {'gap': vp[0], 'applied': vp[1], 'kind': 'approval'},
          'live': {'academic': {'fixed': bool(sources), 'sources': sources or {'enns': 'site run', 'desart': 'site run'}}}, 'desart_final': final,
          'models': {'enns': {'demPopular': enns}, 'desart': {'demPopular': desart}, 'polls': {'avg': 50.1}}, 'summary': {'demPopular': (enns + desart) / 2}, 'mode': mode}
    return {'net_approval': net}, nc


def two(old=None, new=None, so=None, sn=None, methods=None):
    (oi, onc), (ni, nc) = day(**(old or {})), day(**(new or {}))
    return {'oi': oi, 'ni': ni, 'onc': onc, 'nc': nc, 'so': so or {}, 'sn': sn or {}, 'methods': methods or []}


def test_nothing_changed_gives_only_the_days():
    assert R.reasons('2026-11-28', '2026-11-29', two()) == {'days': [710, 709]}


def test_an_old_approval_poll_ages_out():
    old = {'window': ('2026-10-29', '2026-11-28'), 'polls': [POLL('YouGov', '2026-11-23', 33, 63), POLL('The Honest Poll', '2026-10-29', 37, 62)]}
    r = R.reasons('2026-11-28', '2026-11-29', two(old, {'net': -31.6, 'polls': [POLL('YouGov', '2026-11-23', 33, 63)], 'enns': 52.24}))
    A = r['approval']
    assert A['net'] == [-31.2, -31.6] and [q['pollster'] for q in A['aged']] == ['The Honest Poll'] and not (A['added'] or A['renewed'] or A['left'] or A['revised'])
    assert A['window_days'] == 30 and r['models']['enns'] == [52.14, 52.24] and r['models']['desart'][0] == r['models']['desart'][1]


def test_approval_polls_in_replaced_revised_and_the_official_window():
    old = {'polls': [POLL('YouGov', '2026-11-16', 34, 62), POLL('Ipsos', '2026-11-16', 32, 66)]}
    new = {'net': -30.0, 'polls': [POLL('YouGov', '2026-11-23', 33, 63), POLL('Ipsos', '2026-11-16', 33, 65), POLL('Gallup', '2026-11-25', 36, 60)]}
    A = R.reasons('2026-11-28', '2026-11-29', two(old, new))['approval']
    assert [q['pollster'] for q in A['added']] == ['Gallup'] and [q['pollster'] for q in A['renewed']] == ['YouGov'] and A['aged'] == [] and A['left'] == []
    assert A['revised'] == [{'pollster': 'Ipsos', 'end': '2026-11-16', 'approve': [32, 33], 'disapprove': [66, 65]}]
    A = R.reasons('2028-06-19', '2028-06-20', two({}, {'pooled': True, 'window': ('2028-06-01', '2028-06-20'), 'mode': 'official'}))['approval']
    assert A['pooled'] == [False, True] and A['window'] == ['2028-06-01', '2028-06-20'] and A['official'] == [False, True]
    # Tipping Point pools its trailing window as the paper pools its own (December 2, 2026): not the official window.
    A = R.reasons('2026-12-01', '2026-12-02', two({'window': ('2026-11-01', '2026-12-01')}, {'pooled': True, 'window': ('2026-10-03', '2026-12-02')}))['approval']
    assert A['pooled'] == [False, True] and A['official'] == [False, False] and A['span'] == [30, 60] and A['window_days'] == 60
    A = R.reasons('2028-05-31', '2028-06-01', two({}, {'wait': {'pollsters': 4, 'needed': 10}}))['approval']
    assert A['official_wait'] == [None, {'pollsters': 4, 'needed': 10}]


def test_tipping_point_counting_polls_of_voters_again_is_a_change_of_method():
    """When Tipping Point changes how its approval average reads polls of voters, the polls that come in are that change:
    the day's reasons say so, from Tipping Point's own figures, beside the note in the method log."""
    note = {'date': '2026-12-02', 'what': 'The approval figure this forecast reads from Tipping Point now counts polls of voters. More.'}
    X = two({}, {'net': -26.1, 'polls': [POLL('YouGov', '2026-11-23', 33, 63), POLL('Ipsos', '2026-11-16', 32, 66), POLL('Morning Consult', '2026-11-29', 38.6, 57.7)]},
            methods=[note])
    X['onc']['approval']['populations'] = ['a']
    X['nc']['approval'].update(populations=None, gaps={'rv': {'approve': 2.42, 'disapprove': -0.65, 'polls': 134}})
    r = R.reasons('2026-12-01', '2026-12-02', X)
    assert r['approval']['basis'] == ['left out', 'adjusted'] and r['approval']['net'] == [-31.2, -26.1] and r['method'] == [note['what']]
    # the switch is seen even on a day nothing else in the average moved
    X = two(methods=[]); X['onc']['approval']['populations'] = ['a']; X['nc']['approval'].update(populations=None, gaps={'rv': {'approve': 2.4, 'disapprove': -0.7, 'polls': 130}})
    assert R.reasons('2026-12-01', '2026-12-02', X)['approval']['basis'] == ['left out', 'adjusted']
    # the paper's own sources, from every poll of all adults
    X = two(methods=[]); X['onc']['approval']['populations'] = ['a']; X['nc']['approval'].update(populations=['a'], basis='paper', sources=['Verasight', 'YouGov'])
    assert R.reasons('2026-12-01', '2026-12-02', X)['approval']['basis'] == ['left out', 'paper']
    # the same reading on both days is no change
    X = two({}, {'net': -30.0}); [X[k]['approval'].update(populations=None, gaps={'rv': {'approve': 2.4, 'disapprove': -0.7, 'polls': 130}}) for k in ('onc', 'nc')]
    assert 'basis' not in R.reasons('2026-12-02', '2026-12-03', X)['approval']


def test_june_approval_once_june_is_a_fact():
    june = [{'d': f'2028-06-{d:02d}', 'a': 40.0, 'dis': 52.0} for d in range(1, 31)]
    r = R.reasons('2028-07-07', '2028-07-08', two({'june': june}, {'june': june}))
    assert r['june_approval'] == [None, -12.0], 'June\'s figure counts from July 8, not before'


def test_state_approval_and_the_economy():
    r = R.reasons('2026-12-30', '2026-12-31', two({}, {'state': ('Civiqs', '2026-12-30'), 'econ': ('2026-10', {'AL': -0.1}, 0.55), 'enns': 52.3}))
    assert r['state_approval'] == {'source': ['Civiqs', 'Civiqs'], 'as_of': ['2026-11-26', '2026-12-30']}
    assert r['economy'] == {'through': ['2026-09', '2026-10'], 'revised': False, 'weight': [0.55, 0.55]}
    r = R.reasons('2026-12-30', '2026-12-31', two({}, {'econ': ('2026-09', {'AL': -0.2}, 0.6)}))
    assert r['economy']['revised'] and r['economy']['weight'] == [0.55, 0.6]


def test_the_polls_of_the_race():
    old = {'h2h': [{'pollster': 'Old', 'date': '2026-05-30', 'd': 'D', 'r': 'R', 'share': 47}, {'pollster': 'Kept', 'date': '2026-11-05', 'd': 'D', 'r': 'R', 'share': 50}]}
    new = {'h2h': [{'pollster': 'Kept', 'date': '2026-11-05', 'd': 'D', 'r': 'R', 'share': 50}, {'pollster': 'Emerson', 'date': '2026-12-02', 'd': 'D', 'r': 'R', 'share': 51}]}
    sp_old, sp_new = {'polls': []}, {'polls': [{'place': 'PA', 'pollster': 'Quinnipiac', 'end': '2026-12-03', 'pairings': ['D v R']}]}
    r = R.reasons('2026-12-02', '2026-12-03', two(old, new, sp_old, sp_new))
    NP = r['national_polls']
    assert [q['pollster'] for q in NP['added']] == ['Emerson'] and [q['pollster'] for q in NP['aged']] == ['Old'] and NP['left'] == [] and NP['window_days'] == 180
    assert r['state_polls'] == {'added': [{'place': 'PA', 'pollster': 'Quinnipiac', 'end': '2026-12-03'}], 'left': [], 'n': [0, 1]}


def test_candidates_running_mates_the_authors_and_the_long_range_forecast():
    r = R.reasons('2027-11-06', '2027-11-07', two({}, {'people': ('B Person',), 'tickets': {'dem': {'vp': 'X'}, 'rep': {}}, 'vp': (3.1, True),
                                                      'sources': {'enns': "authors' published forecast", 'desart': 'site run'}, 'final': {'national': 49.0}, 'enns': 53.0}))
    assert r['candidates'] == {'people': [['A Person'], ['B Person']], 'tickets_changed': True}
    assert r['vp'] == {'name': 'JD Vance', 'gap': [2.3, 3.1], 'applied': [False, True]} and r['desart_final'] == {'set': True}
    assert r['authors']['sources'][1]['enns'].startswith('authors') and r['models']['sources']['enns'].startswith('authors')


def test_the_sites_own_method_changes_since_the_day_before():
    M = [{'date': '2026-11-25', 'what': 'Older.'}, {'date': '2026-11-29', 'what': 'New.'}, {'date': '2026-11-30', 'what': 'Later.'}]
    assert R.reasons('2026-11-28', '2026-11-29', two(methods=M))['method'] == ['New.']


def test_the_record_keeps_the_reasons():
    if os.path.exists(R.CHANGES): os.remove(R.CHANGES)
    X = two({'polls': [POLL('YouGov', '2026-11-23', 33, 63), POLL('The Honest Poll', '2026-10-29', 37, 62)], 'window': ('2026-10-29', '2026-11-28')}, {'net': -31.6})
    orig = R.reason_inputs; R.reason_inputs = lambda: X
    try:
        R.record_change(forecast(0.7059, 0.2891), history(0.6979, 0.2971))
        assert [q['pollster'] for q in entries()[0]['reasons']['approval']['aged']] == ['The Honest Poll']
        R.record_change(forecast(0.7059, 0.2891, split_from='2026-11-26'), history(0.6979, 0.2971))
        assert entries()[0]['reasons'] is None, 'the reasons are compared only across the day the split is from'
    finally:
        R.reason_inputs = orig


def test_no_history_writes_nothing():
    if os.path.exists(R.CHANGES): os.remove(R.CHANGES)
    R.record_change(forecast(0.7059, 0.2891), pd.DataFrame())
    assert entries() == []


if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn(); print('ok', name)
