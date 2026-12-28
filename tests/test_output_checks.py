"""The checks each forecast makes of its own numbers before it is published (output_checks.py): the forecasts as they
stand pass, and each kind of fault stops them with a message naming it.
    python tests/test_output_checks.py
"""
import copy, glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
import output_checks as OC


def main():
    bad = []; check = lambda ok, msg: ok or bad.append(msg)
    load = lambda p: json.load(open(os.path.join(ROOT, p)))
    F = load('data/forecast_2028.json'); S = load(sorted(glob.glob(os.path.join(ROOT, 'data/senate/[0-9]*/forecast.json')))[-1])
    H = load('data/house/2028/forecast.json'); G = load('data/governor/2028/forecast.json')
    for name, fn, x in (('presidential', OC.presidential, F), ('Senate', OC.senate, S), ('House', OC.house, H), ('governor', OC.governor, G)):
        try: check(fn(x), f'the {name} forecast as it stands')
        except RuntimeError as e: bad.append(f'the {name} forecast as it stands failed: {e}')

    def fails(fn, x, change, want):
        y = copy.deepcopy(x); change(y)
        try:
            fn(y); bad.append(f'not caught: {want}')
        except RuntimeError as e:
            check('does not look right' in str(e) and want in str(e), f'{want}: the message was "{e}"')
    fails(OC.presidential, F, lambda y: y['states'][0].update(hi=y['states'][0]['mean'] - 3), 'outside its 80% interval')
    fails(OC.presidential, F, lambda y: y.update(p_dem=1.2), 'p_dem: a chance of 1.2')
    fails(OC.presidential, F, lambda y: y['states'].pop(), '55 states and districts')
    fails(OC.presidential, F, lambda y: y.update(ev_dist=[2 * v for v in y['ev_dist']]), 'the electoral-vote distribution: adds up to ')   # 2 but for the rounding of the day's figures
    fails(OC.presidential, F, lambda y: y.update(ev_lo=y['ev_mean'] + 10, ev_hi=y['ev_mean'] + 20), 'electoral votes, mean')
    fails(OC.presidential, F, lambda y: y['inputs'].update(issues_share=0.2, issues={'dem': 81.0}), 'what the issues point to: a share of 81.0')
    fails(OC.presidential, F, lambda y: y['inputs'].update(issues_share=0.2, issues=None), 'what the issues point to: a share of None')
    fails(OC.presidential, F, lambda y: y['inputs'].update(poll_share=0.9, issues_share=0.2, issues={'dem': 51.0}), 'together count for 1.100')
    fails(OC.senate, S, lambda y: y['races'][0].update(margin=130.0), 'a margin of 130.0')
    fails(OC.senate, S, lambda y: y['summary'].update(dem_caucus_mean=104), 'a count of 104')
    # a race the ballot has decided (two candidates of one party) has no margin, and passes
    y = copy.deepcopy(S); y['races'][0].update(fixed='D', margin=None, low80=None, high80=None, fundamentals_margin=None, p_dem=1.0)
    try: check(OC.senate(y), 'a decided race')
    except RuntimeError as e: bad.append(f'a decided race was stopped: {e}')
    fails(OC.house, H, lambda y: y['districts'].pop(), '434 districts')
    fails(OC.house, H, lambda y: y['districts'][5].update(low80=50.0, high80=40.0), 'outside its 80% interval')
    fails(OC.house, H, lambda y: y['districts'][7].update(p_member_runs=1.5), 'p_member_runs: a chance of 1.5')
    fails(OC.governor, G, lambda y: y['races'][0].update(margin=float('nan')), 'a margin of nan')
    fails(OC.governor, G, lambda y: y['summary'].update(dem_mean=61.0), 'a count of 61.0')
    fails(OC.governor, G, lambda y: y.update(distribution={'30': 0.4}), 'adds up to 0.4')
    print('\n'.join(bad) if bad else 'all output checks pass'); return not bad


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
