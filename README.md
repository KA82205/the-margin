# The Margin

A forecast of the 2028 presidential election: polling averages, structural models of the national vote and state leans,
run through a simulation of the Electoral College. It is back-tested on 2008 to 2024. The method was fixed on November 25,
2026 and is changed before the election only to fix a fault or on evidence written up first (`STATUS.md`); the one change of
that kind so far is of December 28, 2026 ("Changes of method" below). The logo is a plus-or-minus sign:
`docs/logo.svg`.

## Where it stands (November 26, 2026, the day the method was fixed)

| | |
|---|---|
| Democrats win the Electoral College | 69% (Republicans 30%; a 269 to 269 tie 0.6%) |
| Democratic electoral votes | 299; 80% prediction interval 222 to 389 |
| National vote | Democrats by 3.9 points; 80% prediction interval -4.0 to +11.7 |
| Democrats win the most votes | 75% |

The election is 713 days away and neither party has a nominee. Read it as a lean. The page carries the current numbers.

## The site

One self-contained page, `docs/index.html`, with eight tabs: **Presidency** (the map, the forecast day by day, the
national margin, the closest states, a profile of every state and district, `#states/PA` opening one directly, and
"What changed": on the latest day the chance shown moved, by how much and what moved it, from the forecast's own split
of the move in `data/changes.json`, written only on such days),
**Senate** (every race and the chamber, from `docs/api/senate.json`), **House** (all 435 districts and the chamber, from
`docs/api/house.json`), **Governors** (every race through the next even year and the governorships, from
`docs/api/governor.json`), **Polls** (every poll the sources hold for the president, the Senate, the House and the
governors, counted or not and why; `#polls/senate`, `#polls/house` and `#polls/governor` open one), **Model** (each of
the four models in full), **Back-tests** (each model against past results) and **Research** (a notebook of questions
about elections that stands apart from the forecast). Section headings share one device: a dark band across the
whole screen with a blue-to-red stripe under it, each color as wide as its share of the 538 electoral votes on the map. To add a contact link, set `CONTACT` at the top of `make_page.py`.

## Updates

`.github/workflows/update.yml` runs `python update.py` every hour. Most runs read the sources, find nothing new and
end there. A run

1. reads the Tipping Point Nowcast's file (national head-to-head polls, the two models' forecasts for the nation and each
   state, presidential approval among adults) and the state polls (below). The Fifty-Two Keys feed and the party odds from
   electionbettingodds.com are read too, for display only. On the day's first run, and on a run started by hand, so are
   FRED's consumer prices, unemployment, real GDP per capita and population, and the Philadelphia Fed's Survey of
   Professional Forecasters, for the Research tab's primaries and economy study only (`misery.py`, below), and new polls
   of which party would better handle the issues (`issues.py`), which the forecast uses over its last hundred days;
2. compares what it read with what the last forecast was made from (`data/fingerprint.json`: one short hash for the
   national polls, the Nowcast's forecasts, approval, the state polls, the method's settings, the day and, once they count,
   the polls on the issues). The time a
   source was read, and the time another site made its file, are not in the fingerprint;
3. stops if nothing differs: no new forecast is made, and nothing is saved unless something shown beside it moved or a
   source was read again (below);
4. otherwise reruns the forecast, keeps it in the archive if it differs from the last one kept, replaces the day's row in
   `data/history.csv`, rebuilds the page and commits, which republishes the site.

What counts as new: a poll added, changed or dropped; a move in the Nowcast's forecasts or its approval average; a change
to the method's settings; and the day itself. The first run of every day always goes through, so the day-by-day record has
every day and the poll weights, which depend on the date, keep up. A new Fifty-Two Keys count does not start a forecast. A move in
prediction markets refreshes the comparison beside the forecast and the record of prices; the official forecast is not made
again for it. Nor is it for a source read again, with nothing in it new, after the day's first run could not reach it: the
run saves the day of that reading (`data/inputs.json`, `read`), so the monitor never sees an outage that is already over.

**The archive** (`docs/archive/`, on the site at `archive/index.json`). Every forecast that differs from the last one
kept is written to a file of its own, named for the time it was made, and never opened for writing again. "Differs"
means a tenth of a point in the chance, a twentieth of a point in the national share, a different middle count of
electoral votes, or the same in any one state. `data/history.csv` is the day-by-day record: one row a day, the day's
latest. The archive is the record of every version in between.

**When the other sites change.** The Nowcast and the Fifty-Two Keys feed are read every hour, so a change in either
reaches this forecast within the hour. It can be immediate: both of those repositories send a `repository_dispatch`
event (`upstream-updated`) when they publish something new, if they hold a secret named `DISPATCH_TOKEN`. That needs a
personal access token with permission to start workflows in this repository, which only the owner can create; without
it the hourly run does the same job a little later. A run started that way looks again for up to four minutes, since
the other site's page can take a minute or two to show what it has just saved.

**When something cannot be read.** The last value is kept and the run goes on with a warning. The day's first run, and
a run started by hand, end as failed if an input has gone stale: the Nowcast not read since the day before, or the state
polls not read for two days. So a source that is down for an hour sends nothing, and one that stays down is reported once
a day. The Fifty-Two Keys feed, the prediction markets and the economic figures and forecasts for the Research tab cannot make a
run fail: if one is not read the log says so and the page shows the last copy (for the economic figures the manifest
records it too, under `research.economy`). A run that fails for any other reason is tried again the next hour and marked as failed at 7 a.m.,
1 p.m. and 7 p.m. Eastern only.

**"Every hour" is what is asked of GitHub, not what GitHub promises.** GitHub starts scheduled runs when it has room.
In November 2026 it was starting this account's scheduled runs hours late (the Tipping Point runs asked for at 6:17 and
11:17 UTC began 6 to 12 hours later). A late run loses nothing but time, since every run is complete in itself, but how
often the checks really happen is GitHub's doing. A run started from outside (the "Run workflow" button, the event the
other two sites can send, or a call to GitHub's API by a clock somewhere else) starts at once. "Run workflow" has a box
to make the run as the hourly check does.

On a new day the previous day's inputs are kept as `data/prev_inputs.json`, `data/prev_nowcast.js` and
`data/prev_state_polls.json`. The page's "Forecast updates" box comes from them. What moved is split between national
polls, state polls, approval, Tipping Point's models and time, each credited with its average effect over every order in
which the parts could be swapped in, so the order does not matter and the parts add up.

Units: the scripts work in points of the two-party vote share. The page shows every miss in points of margin, which is
twice that (a typical state miss of 1.8 points of share is 3.7 points of margin).

The Fifty-Two Keys count (`keys`, `keys_mean`, `keys_sd` in `data/inputs.json`) is read from that site's own feed,
`https://ka82205.github.io/misery-and-momentum/keys.json`, and shown on the page beside the forecast. It is not used in it.

**The June 2028 approval reading.** The approval equation wants net approval in June of the election year. The Margin
finds it for itself in the Nowcast's daily approval series: from July 8, 2028, once at least ten June days are there, their
average is the reading and the allowance for approval still moving closes. No other site has to report anything.

## State polls

`polls.py` keeps `data/state_polls.json`: every head-to-head poll of a single state for the 2028 general election that
the sources hold, each marked usable or not, with the reason.

- **PollResults.org** (`api.pollresults.org/v1.0/politics/results/president`) serves The New York Times's poll data
  under CC BY 4.0, 100 polls a page with a cursor to the next, no key needed. Every poll carries the state it was taken
  in (`US` for the country) and each question says whether it is a primary or the general election. The script follows
  the cursor to the last page and stops if a page brings nothing new or after 40 pages, and says which.
- **VoteHub** (`polling.votehub.com`, CC BY 4.0; it was `api.votehub.com` until December 2026) lists no presidential
  general-election polls. The poll types of its newest 500 polls are read on every run, and the run warns when one for the
  presidential general election appears.
- **RealClearPolling** listed national pairings only among its 2028 general-election races when it was checked
  (November 25, 2026). It is not read by the script, and its data are not openly licensed.
- If PollResults.org cannot be reached, the copy of its feed that Tipping Point saves is read.

A poll's place is read from the state field and, for Maine and Nebraska, from the fields that can name a district. A
place that cannot be read (a territory, a region, two fields that disagree) is listed and never used: nothing is
guessed, and nothing unreadable is taken for a national poll. One question of one poll is counted once, whether the
feed repeats it on another page or gives one sample under two labels. A poll is not usable if it names no candidates
(a generic ballot), names somebody who cannot be elected again, was paid for by a party or a campaign, or, while the
nominees are not known, was taken in the home state of one of the two people it asks about. Those are the rules the
national polls already follow. The usable pairings of one poll in one state are averaged into one line.

So "no state polls" now means one of three things, and the file says which: the source could not be reached, the
source has none, or it has some and none is usable. As of November 25, 2026 the feed holds five state polls (Alaska,
Nevada, North Carolina twice, Pennsylvania). One meets the rules, an Alaska poll from September 2025, too old to count.
Before this the forecast read only the Nowcast's national list, which is why it had found none.

Each state's page lists its polls and says which meet the rules. **The published forecast does not count state polls
yet.** Its rule (a state's polls against a starting point worth 1.5 polls, whatever the distance from the election)
would hand a state to a handful of polls taken two years out; see `REVIEW.md`. The candidate counts them under a
ceiling that falls with distance.

## Run it

```
python prep.py                  # builds data/ from the downloaded sources in raw/
python backtest.py              # the back-test of the published forecast, 2008-2024; writes data/backtest.csv
python backtest.py candidate    # the same for the candidate; writes data/backtest_candidate.csv
python checks.py                # ratings test, every setting changed in turn, calibration (a few minutes)
python research.py              # the Research tab's studies of record: polling error, the tilt, the movers, the primaries, the long-range model, Lichtman's keys, the PollyVote, the stock market, special elections, the early leaders in the nomination races, issues and leaders
python tools/make_specials.py <folder>/specials   # the record of special elections to the House, 1997-2026 (data/specials/specials.csv), from what tools/fetch_specials.py saved
python specials.py              # the specials held since the last November election, as Wikipedia has them today (update.py reads them once a day)
python senate/specials_test.py  # the specials as a share of the House and Senate forecasts' national mood (tested, not adopted)
python tools/make_frontrunners.py <folder>/primary_polls   # the record of national polls of the open nomination races, 1972-2024 (data/frontrunners/polls.csv), from what tools/fetch_primary_polls.py saved and data/frontrunners/extra_polls.csv
python frontrunners.py          # who leads the national polls of the 2028 nomination races, as Wikipedia has them today (update.py reads them once a day)
python tools/make_issues.py <folder>/issues   # the polls behind the issues and leaders study (data/issues/gallup.csv, monthly.csv), from what tools/fetch_issues_leaders.py saved
python issues.py                # its estimate of 2028 from the polls in hand (update.py looks for new ones once a day and make_page.py makes it again); reading a new report needs pip install pypdf
python issues_test.py           # Graefe's model in the national number of the back-test: a steady share (not adopted) and the issues' growing share (adopted); writes data/issues_test.json; five minutes, after python backtest.py recommended
python misery.py                # FRED's figures and the forecasters' survey for the primaries and economy study, read, checked and kept in data/economy/
python misery.py --offline      # the study's record (data/misery.json) from the figures in hand; make_page.py does this too
python state_model_check.py     # the state models' share of a state's starting point
python state_geography_check.py # the state models: their national level and their placing of the states, apart
python timeline.py              # what the polls have been worth at each distance, and the curves that follow
python validate_phase_in.py     # the phase-in of polls tested near the election, far from it, and under a flood
python review.py                # REVIEW.md, from the files the scripts above wrote
python status.py                # STATUS.md: where things stand, the hybrid's evidence, the ranges, the open decisions
python polls.py                 # the state polls; writes data/state_polls.json (--offline to rebuild from the saved feed)
python run_2028.py              # the forecast for the date in data/inputs.json; writes data/forecast_2028.json, data/history.csv
python update.py                # the update: read, compare, and if anything is new run_2028, archive, make_page
python make_page.py             # docs/index.html
python tests/test_model.py; python tests/test_polls.py; python tests/test_update.py
```

The tests run before every update. `tests/test_model.py` reruns the last-day forecasts of 2008 to 2024 and fails if any
differs from `data/backtest.csv`, so a change to the code cannot move the published forecast unnoticed. It also checks
the candidate's rules: polls counted once, the long-range model before and after its polls exist, and early state
polls held under their ceiling.

Needs numpy and pandas. `prep.py` expects the source files listed below in `raw/`; the cleaned copies it writes to
`data/` are included, so everything after `prep.py` runs as is. (`prep.py` also reads the Fifty-Two Keys and Tipping Point folders for results.)

## The model

Every number is the Democratic share of the two-party vote. All settings are at the top of `model.py` (`SET`). None is
fitted to the five elections the method is tested on.

1. **National polling average.** A poll's weight halves every (days to the election / 5) days, held between 7 and 30;
   grows with the square root of its sample; is halved for each newer poll from the same pollster; and is 1.0, 0.9 or 0.7
   for likely voters, registered voters or adults.
2. **A national starting point before polls** (`fundamentals.py`, `run_2028.official`). The plain average of the approval
   equation (the president's June net approval with a first-term term, after Abramowitz, fitted only on earlier
   elections) and Tipping Point's approval-and-economy model. Tipping Point's long-range model joins as a third equal
   part once the polls it is built on exist (November 7, 2027), phased in so that its polls are not counted twice.
   Fifty-Two Keys is not a part.
   Over the last hundred days, from July 30, 2028, **which party people trust more on the issues** takes a growing part of
   what these models count for: nothing at first, then a straight line to half of it on the last day (`model.issues_share`).
   It is the issues half of Andreas Graefe's Issues and Leaders model, his equation for the day before an election with the
   leaders held even, on the average of the last 90 days' polls (`issues.reading`). The polls of the race keep their weight,
   so the last day comes to about 61% polls, 19% the issues and 19% the three models. With no poll of the question in hand the
   models keep everything. While it counts, the same forecast without it is kept beside it (`without_issues` in
   `data/forecast_2028.json` and in the archive), to be scored after the election.
3. **National number.** Polls and the starting point are mixed by the calendar: polls count for what the polling average
   has been worth at each distance from an election (`timeline.py`: about 3% two years out, 11% at 250 days, 24% at 120,
   61% on the last day), and less again while the nominees are not known.
4. **States.** A state starts at the national number plus where it sits against the nation: half its lean (three quarters
   of how it voted against the nation last time, one quarter the time before), half where Tipping Point's two state models
   place it against their own national figure. Its own polls, each moved by the change in the national average since it was
   taken, pull it away from that start, under a ceiling that rises as the election nears (11% of a state two years out,
   43% at 120 days, all of it on the last day).
5. **Uncertainty.** A national error with fat tails, a regional error and a state error. Their sizes come from how far
   FiveThirtyEight's published polling averages of 1972-2016 stood from the result at each distance from the election,
   and from how far states have landed from their leans, using only elections before the one being forecast. A state's
   own error is sized from its record in the last five elections, pulled toward the common size, so some states' intervals
   are wider than others' (`interval_study.py`). For 2028 the starting point carries an allowance for approval still
   moving: fifteen points of net approval at the midterm, counted by the structural models' share of the national number,
   shrinking with the square root of the time left and closing when the June 2028 reading is in.
6. **Simulation.** 40,000 elections; Maine and Nebraska split by district. The headline is the share each side wins
   outright; a 269-269 tie is counted on its own. Simulated shares past 90 or under 10 are folded smoothly into the last
   ten points (`model.bound`); nothing between 10 and 90 is touched and no share is moved across 50. The 80% prediction interval shown
   for a place is the 10th to the 90th of every hundred simulated results.
7. **One set of simulated elections for everything shown.** The national vote, its range and the chance of winning the
   most votes are counted from each simulated election's own states, added up by the votes each state cast in 2024, so
   they cannot disagree with the states or the electoral count.
8. **Left out, after testing:** Fifty-Two Keys (`keys_study.py`: every measure was best without it), prediction markets
   (`market_study.py`: one election of state markets exists to test on, and on it they did not add), expert ratings
   (`checks.py`), trends in state leans and midterm results (`state_trend_study.py`), and Issues and Leaders as a steady
   part of the national number or with its leaders half (`issues_test.py`: at a steady quarter it was closer since 2008, mostly by
   pulling toward 50-50, and no closer over 1976 to 2024; the leaders half added nothing on the last day, the only one it
   can be tested on).

### Prediction markets

`markets.py` finds every open market on 2028 at Polymarket, Kalshi and Manifold by searching and by the pattern of their
names, reads a Democratic and a Republican price for each, scores each market on how much is staked, how recently it traded
and how tight its prices are (play money counts for half), and averages each provider's best market for each place. Prices
are kept in `docs/markets/` whenever they move. None of this enters the forecast. An experimental run
(`markets.informed`) weights the official simulated elections toward the markets and is shown beside the forecast; it never
moves a headline on its own, and its figures stay consistent with one another because whole elections are weighted. A move
in the markets alone refreshes the comparison without making a new official forecast.

### The other versions

`model.PREVIOUS` is the method published until November 25, 2026. `CANDIDATE`, `HYBRID` and `STRUCTURAL` are versions that
were tested against it. `RECOMMENDED` is today's method without the issues. All are run beside the official forecast every time and written to `data/forecast_2028.json`
(`candidate`) and `data/history.csv`, never to the page, so that they can be scored against the result in 2028.

`STATUS.md` (written by `status.py`) is the standing report: the method, the evidence, the state-level and approval
studies, what runs by itself and what is still done by hand. `RUNBOOK.md` says how the three sites are kept running.

## Changes of method

Forecasts kept before a change stay in `docs/archive/` exactly as they were made. `data/methods.json` holds the same list
for the page, which marks each change on the history chart.

- **November 25, 2026.** The headline is the share of simulated elections each side wins outright. Before, it was moved a
  quarter of the way toward betting markets (62% for the Democrats against the simulations' 60%) and a 269 to 269
  split counted as half a win for each side. Markets are now shown for comparison only; they are in no back-test. A tie is
  counted on its own.
- **November 25, 2026.** What approval may still move by before June 2028 now shrinks with the square root of the time
  left, and closes only when the June 2028 polls are in.
- **November 25, 2026.** The national number no longer uses Fifty-Two Keys. It starts from the approval equation and
  Tipping Point's approval-and-economy model (and its long-range model from November 2027), early polls count for what the
  record says they are worth, and Tipping Point's state models are used only for where they place each state. Democrats
  moved from 61% to 70% on the day: a change of method, not of the race. Tested in `keys_study.py` and `backtest.py`; the evidence is in `STATUS.md`.
- **November 25, 2026.** The approval allowance is 15 points, up from 10, and counts by the structural models' share of the
  national number. Each state's error is sized from its own record in the last five elections. `method_change.py` splits
  the day's changes into their parts; `STATUS.md` has the table.
- **November 25, 2026.** The chance of winning the most votes, and of the vote and the Electoral College disagreeing, are
  counted from each simulated election's own states, added up by the votes each state cast in 2024.
- **November 26, 2026.** Presentation only. The headline's two chances are each party's outright wins out of the simulated
  elections that do not end 269 to 269, rounded so that they add to 100, with the note "Winning probabilities exclude
  Electoral College ties." The forecast file, the API, the archive, the back-tests and every other figure keep the raw shares
  and the tie. The Model tab now explains the calculation step by step from the run's own figures; the prediction-market
  study moved to the Research tab. Polls, approval and nominees are read from Tipping Point's live feed (`live.js`), which is
  still written after its academic forecast is fixed on August 6, 2028.
- **November 26, 2026.** Presentation only. The Forecast tab's opening paragraph is written from the day's inputs; the
  forecast-updates box and the prediction-market comparison left the Forecast tab (the change attribution, the archive and
  the market record are all still made and kept; the comparison is now in the Research tab's markets study). The history
  chart was redrawn. The Model tab's projection of the national interval now uses the 80% multiplier of the t distribution
  the simulation draws from (1.143 standard deviations, not the normal 1.282), so its first point matches the simulation's
  own interval; the projected Election Day width is about ±3.6 points of margin, not the ±4.1 shown before. The simulation
  itself is unchanged.
- **November 26, 2026.** Presentation only. The Polls page is written from the data: each set-aside poll lists every rule
  it fails (from `polls.RULES`, the same rules that decide), each counted poll shows its share of its average and of the
  estimate it feeds in the forecast's own weights, and a poll that meets the rules but is too old to weigh anything says so.
  Names of people who cannot run are matched without middle initials ("Donald J. Trump"), keeping suffixes ("Donald Trump
  Jr." is someone else). On every saved poll and four nomination scenarios no decision changed. The history chart's curves
  are a monotone cubic through each day's recorded value, drawn for reading only.
- **December 28, 2026.** Which party people trust more on the issues enters the national number over the last hundred days, from
  July 30, 2028, out of the approval equation's and Tipping Point's part and never out of the polls': nothing at first, half of
  that part on the last day. Tested on past elections (`issues_test.py`, `shift` in `data/issues_test.json`), the first two
  records below with nothing taken from later ones. In the last two weeks the average miss on the two-party vote fell from 0.99 to 0.64 points in the
  main back-test (closer in 5 of 5 elections), from 0.96 to 0.73 since 1992 in a simpler version (7 of 8) and from 1.43 to 1.19
  since 1976 (10 of 12). In the longer records a plain 50-50 in its place gained about as much (0.73 and 1.24), so part of the
  gain there is only a pull toward the middle; in the main one it gained almost nothing (0.96), and with the whole of that part
  handed over the issues beat a 50-50 in all three (0.47 against 1.07, 0.64 against 0.89, 1.12 against 1.32). No more winners are called. Of nine schedules tried, every one helped in the last two weeks;
  the one taken was closer in every election of the main back-test, not the one with the smallest miss. Graefe's leaders half is
  left out: it added nothing. The forecast of the day did not move. The size of the national error is unchanged.

## Back-test, 2008-2024

Run as of 120, 90, 60, 30, 14, 7 and 1 days before each election, with only the polls that had finished, through the
same code as the live forecast and with every part the live forecast has: the polls, the fundamentals prior, the issues, the
state-level models and the error sizes, each from before the day.

| Election | Favored on the last day | Won | National margin: forecast, result, off by | Democratic electoral votes: forecast, range, result |
|---|---|---|---|---|
| 2008 | Democrats, 96% | Democrats | D+7.5, D+7.5, 0.1 | 350, 292 to 401, 365 |
| 2012 | Democrats, 78% | Democrats | D+3.3, D+3.8, 0.5 | 301, 247 to 350, 332 |
| 2016 | Democrats, 74% | Republicans (missed) | D+2.9, D+2.3, 0.6 | 301, 241 to 357, 232 (outside) |
| 2020 | Democrats, 92% | Democrats | D+6.9, D+4.5, 2.4 | 335, 273 to 395, 306 |
| 2024 | Republicans, 53% | Republicans | D+0.1, R+1.5, 1.6 | 267, 224 to 320, 226 |

- Last day: favored the winner in 4 of 5; typical state miss 1.8 points of share (3.6 of margin); 265 of 280 states and
  districts called; 91% of state results inside 80% prediction intervals, so the intervals are a little wide
  (`STATUS.md`, section 4, says why they are left so).
- The national margin was off by 1.0 points on average, in the Democrats' favor in three of the five, as the polls were.
- The electoral-vote forecast is the middle simulation with its 80% prediction interval. The result was inside the interval
  in 4 of the 5 years.
- This table is the official method. `python backtest.py previous` runs the method published until November 25, 2026 the same
  way (`data/backtest_previous.csv`); `STATUS.md` sets the two side by side at every distance.

### Checks on the choices (`checks.py`)

- **Expert ratings.** Cook Political Report's final ratings (2008-2020) and Sabato's Crystal Ball (2008-2024) were added to
  the last-day forecasts, each rating pointing to a share three points a step from a toss-up. At 15% the model called 263
  of 280 states and districts against 265 without them; the typical miss in close states went from 1.38 to 1.45 points.
  Heavier weights were no better (at 100%: 262 called, 2.26). In the closest states the raters mostly say toss-up. So ratings
  are not used for the presidency. The date of the Sabato ratings is not given in the file they come from.
- **Every other setting, changed one at a time** (the weight of a state's starting point, the half-life, the cut for repeat
  polls, the lean, the regional share, the tails): the typical state miss on the last day stayed between 1.78 and 1.88
  points and the count of calls between 264 and 266 of 280. Nothing here was tuned.
- **Are the chances honest?** Last-day state forecasts grouped by the chance given to the favorite: said 54%, won 38% (13
  forecasts); said 66%, won 85% (20); said 82%, won 91% (34); said 96%, won 98% (63); said 99.8%, won 100% (150). The
  model is a little less sure than it needs to be, except in the closest group, which is small.

- **The state-level models' share of a state's starting point** (`state_model_check.py`). For 2028 half of each
  state's starting point is the Tipping Point Nowcast's forecast of that state, which averages two state-level models
  (state approval and economy, after Enns and colleagues; long-range polls, after DeSart). Tipping Point's record of
  those models for 2008 to 2024 is in `data/state_models.csv`: the forecasts the authors published for 2020 and 2024,
  and for 2008 to 2016 each model refitted on the elections before. With every state poll taken away, the starting
  point missed the final margin by 4.67 points with no state model, 4.00 at half, 3.98 at 60%, 4.00 at 80% and 4.12
  with the state models alone (close states: 3.90, 3.32, 3.33, 3.40, 3.56). Half to four fifths is flat, so half stays.
  The approval model alone was best near 40% (4.20) and worse past half (5.18 alone; its 2020 forecast was too
  Democratic), so the average of the two is used. Using only where the models place a state against the nation, not
  their national level, was worse (4.41 at best). With polls in, the gain shrinks (last day: 3.75 to 3.66), because
  polls make up 55% of a close state's projection at 120 days and 80% on the last day. At 60% today's 2028 chance
  would be 62.1% and not 62.3%. `state_geography_check.py` takes this further and separates the models' national level
  from their placing of the states; `REVIEW.md` has the tables. In short: the approval model's placing is no better
  than the lean's, the combined model's is about equal, and most of the combined model's lead far from the election is
  its national level.
- **A primary equation.** Helmut Norpoth's Primary Model reads November from the early primaries. A third fundamentals
  equation was tried in that spirit: the party in office's candidate's share in New Hampshire less the challenger's, with
  first term, fitted on earlier elections and averaged with the other two (`fundamentals.PRIMARY`). In the back-test the
  national miss fell at every distance (last day: 1.72 to 1.47 points of margin; 120 days: 2.04 to 1.68), with no change
  in state calls or in the calibration score. But that rests on five elections, was better in three of them and worse in
  two (2012, 2024), and the gain is mostly 2008. Over the 13 elections since 1976 the fundamentals alone were worse with
  the primary equation than without it (a typical miss of 2.7 points of share against 2.0, better in 3 of 13; in 2020 it
  put Trump four points too high). So it is not used. The Research tab has the study.

### What the back-test cannot show

These are limits of the validation. Where something could not be rebuilt as it stood on the day, it is either used as
it finally stood or left out, and the results above should be read with that in mind.

- **The state-level models have one forecast a year on record, not one a day.** The approval model's forecast is made
  about 100 days out, so the test at 120 days sees it three weeks early. For 2008, 2012 and 2016 the models are refits on
  the elections before, with that year's final inputs; for 2020 and 2024 they are the forecasts the authors published.
  The approval model's 2020 entry was made with an earlier version of the model and read from a chart in the article.
- **Final figures, not first releases.** The approval equation's growth figure and the state models' inputs are as
  finally revised, not as first published. Old vintages of every series, and poll lists as they stood on each day, are not
  available free in one place, so the back-test is not a real-time one.
- **Betting odds and Fifty-Two Keys** are in no back-test of the official method and in no part of the forecast.
- **Two years out.** The back-test starts 120 days before each election (250 in `validate_phase_in.py`). Beyond that
  there are early polls for three elections only, of pairings picked in hindsight. Neither forecast's range at this
  distance is validated: the allowance for drift is a stated size, not a measured one.
- **Pollster quality and house effects** are not modelled. Every pollster counts the same apart from sample and recency.

## Sources

| Input | Source |
|---|---|
| Polls, 2008, 2012, 2016 | The Economist, `us-potus-model` (`data/all_polls_2008.csv`, `all_polls_2012.csv`, `all_polls.csv`) |
| Polls, 2020, 2024 | FiveThirtyEight `president_polls_historical.csv`, from the archive copy in `jcervas/Data` |
| Polling averages, 1972-2016 | FiveThirtyEight `data/polls/pres_pollaverages_1968-2016.csv` |
| Results and electoral votes | The Fifty-Two Keys data (state results 1952-2020) and official 2024 counts |
| June approval, 1948-2016 | The Economist, `abramowitz_data.csv`; 2020 and 2024 from Gallup |
| Regions | The Economist, `state_region_crosswalk.csv` |
| Expert ratings | Cook Political Report ratings 1988-2020 and Sabato's Crystal Ball ratings 2004-2024, from public course data (`cpr_ratings.csv`, `sabato_crystal_ball_ratings.csv`) |
| 2028 national head-to-head polls, state forecasts and approval | Tipping Point Nowcast, read every hour (approval is its average among all adults, every poll of the last 60 days counted by its sample size as the approval model's paper pools its own window, from the surveys that paper takes its own figures from: YouGov, Verasight, AP-NORC and Gallup). It reads its polls from VoteHub and PollResults.org, both CC BY 4.0 |
| 2028 state polls | PollResults.org (The New York Times's poll data, CC BY 4.0), read every hour; VoteHub's list of poll types is watched (`polls.py`) |
| Fifty-Two Keys count (shown, not used) | That site's feed, `keys.json`, read every hour |
| Polling averages for the timeline, 1972-2016 | FiveThirtyEight `data/polls/pres_pollaverages_1968-2016.csv` (`data/timeline.csv`) |
| State-level models, 2008-2024 | Tipping Point's record of the two models (`data/state_models.csv`) |
| Prediction markets (shown, not used) | Polymarket, Kalshi and Manifold, through their public services, and electionbettingodds.com; read every hour, kept in `docs/markets/` |
| What markets said of each state in 2024 (the market study only) | Polymarket's and Manifold's public price histories (`data/market_history_2024.csv`, read by `tools/market_history.py`) |
| House vote by state, 1998-2024 (the trend study only) | FiveThirtyEight `election_results_house.csv` (`data/house_by_state.csv`: districts both parties contested) |
| Consumer prices from 1913, real GDP per capita from 1947 and unemployment from 1948 (the Research tab's primaries and economy study only) | FRED, Federal Reserve Bank of St. Louis: `CPIAUCNS` and `UNRATE` (Bureau of Labor Statistics) and `A939RX0Q048SBEA` (Bureau of Economic Analysis), read once a day by `misery.py` and kept in `data/economy/`. The rules are from William Bosshardt's lesson "Economic Misery and Presidential Elections" (EconEdLink, Council for Economic Education) |
| Forecasts of unemployment, consumer prices and real GDP, 1968 to date (the primaries and economy study's estimate of 2027 and 2028 only) | The median forecasts of the Survey of Professional Forecasters, Federal Reserve Bank of Philadelphia (`medianLevel.xlsx`), read once a day by `misery.py` and kept in `data/economy/spf.csv`; with FRED's `CPIAUCSL` and `B230RC0Q173SBEA`. Each day the estimate moves is logged in `data/misery_estimates.csv`. For 2028 the rules are run as one model, with time for change and June approval added (not in the lesson): the party in power's record under each combination of the rules' calls, moved by the two additions as far as they moved past elections and tested leaving each election out, with approval as the forecast holds it and its allowance |
| Helmut Norpoth's Primary Model, 1952-2024 (the Research tab's primaries studies only) | The forecasts he published before each election from 1996, and before 1996 the model's fit to past elections as he reports it (primarymodel.com), kept in `research.py` and in `misery.py` (`PRIMARY_MODEL`). "Can the primaries and the economy call it together?" puts his calls beside Bosshardt's two rules: the party in power is favored only where both favor it (`misery.together`, in `data/misery.json`). His 2028 call is entered by hand once he publishes it (`RUNBOOK.md`) |
| DeSart's long-range model, 1996-2024 (the Research tab's study of it only) | His replication data for the 2021 and 2025 papers in *PS: Political Science & Politics*, Harvard Dataverse doi:10.7910/DVN/6GWHQB and doi:10.7910/DVN/HZGLY9, CC0 (`data/desart.csv`, made by `tools/fetch_desart.py` and `tools/make_desart.py`) |
| Allan Lichtman's ratings of his 13 keys, 1948-2024 (the Research tab's study of the keys only) | Wikipedia, "The Keys to the White House" (CC BY-SA 4.0): his retrospective ratings to 1980 and his predictions from 1984, in `data/lichtman13_wikipedia.csv` (the copy Fifty-Two Keys keeps, checked against the page on November 29, 2026). For 2028, the six of his keys that Fifty-Two Keys scores from published data (mandate, contest, sitting president, third party, short- and long-term economy) are read from its feed (`keys.json`) with each run and kept with the inputs. His own ratings of 2028 are read from the page's table of his predictions once a day (`lichtman.py`) and shown once they have stood unchanged for a day; until he rates a judgment key it is shown as not rated. None of it is read by the forecast |
| The PollyVote, 1992-2024 (the Research tab's study of combining forecasts only) | Its replication files on the Harvard Dataverse, CC0: Graefe (2015), doi:10.7910/DVN/27967, the last 100 days of 1992-2012 (1992-2000 worked out afterward); the 2012 forecast as published, doi:10.7910/DVN/POLLYVOTE2012; and every forecast in the 2024 PollyVote to its last update on the morning of November 5, 2024, doi:10.7910/DVN/6XKQLA (`data/pollyvote.csv`, made by `tools/make_pollyvote.py`). Its last forecasts of 2016 and 2020, whose daily files are not public, as reported at the time (Sabato's Crystal Ball, November 2016; the Christian Post, November 2, 2020), kept in `research.py`. Its 2028 forecast is looked for once a day where its 2024 one was kept (`update.POLLYVOTE_URL`) and shown once it is there. None of it is read by the forecast |
| Special elections to the House, 1997-2026 (the Research tab's study of them only) | FiveThirtyEight `election_results_house.csv` (CC BY 4.0) for the counts of 1998-2024, its rows of specials kept in `data/specials/fivethirtyeight_house_specials.csv`; Wikipedia (CC BY-SA 4.0) for the dates (its list of special elections to the House), the results of 1997 and from 2025, and each district's lean (Cook's PVI, as each House election's page lists it). The record: `data/specials/specials.csv`, made by `tools/make_specials.py` |
| Special elections held after the 2026 election (the same study, shown as they come) | Wikipedia's list of special elections to the House and each one's page (CC BY-SA 4.0), read once a day by `update.py` (`specials.py`); a result is shown once the same reading has stood on two days |
| National polls of the open nomination races, 1972-2024 (the Research tab's study of the early leaders only) | Wikipedia (CC BY-SA 4.0): its pages of each party's primaries and of their national polls, as rendered (`tools/fetch_primary_polls.py`, through the samples workflow). For the races and weeks it has no national polls for (1996's Republican race, 2004's Democratic race, the last weeks of 2000's Democratic race): Pew's and Gallup's published releases, TIME's report of its poll with CNN, and the polls PollingReport.com lists, each with its source in `data/frontrunners/extra_polls.csv`. The record: `data/frontrunners/polls.csv`, made by `tools/make_frontrunners.py`. None of it is read by the forecast |
| National polls of the 2028 nomination races (the same study, shown as they come) | Wikipedia's pages of the national polls of each party's 2028 primaries (CC BY-SA 4.0), read once a day by `update.py` (`frontrunners.py`); a reading is shown once each race's leader has stood on two days |
| Andreas Graefe's Issues and Leaders model, 1972-2024 (the Research tab's issues and leaders study only) | His papers in *Research & Politics*: each election's scores for the day before the vote (2016, doi:10.1177/2053168016679364; `data/issues/scores.csv`), and the equation, his published forecasts and the polling averages of the same days (2025, doi:10.1177/20531680251367314; `data/issues/published.csv`; its table 1 sets the 2020 polls against the wrong candidate's result, so the polls' misses are worked out in `research.py`). His own 2028 forecast is looked for once a day where the PollyVote kept the 2024 one (`GRAEFE_URL` in `update.py`) |
| Which party would better handle the most important problem, 1946 to date (the same study) | Gallup's trend, news.gallup.com/poll/1675, the readings of the three years before each election and all since the last one (`data/issues/gallup.csv`); and the monthly Strength In Numbers/Verasight poll of American adults, from its reports at gelliottmorris.com/p/poll (`data/issues/monthly.csv`: only the date, the sample and the three figures of that question). Both are read once a day by `update.py` (`issues.py`). The estimate of 2028 is made again each day, and each day it moves is logged in `data/issues/estimates.csv` |
| The S&P 500 at the end of July and of October, 1948-2024 (the Research tab's stock market study only) | S&P Dow Jones Indices, as Yahoo Finance publishes the index (`^GSPC`), read on November 30, 2026: the close on the last trading day of each month, before March 1957 the index's 90-stock forerunner (`data/stocks.csv`). The study sets each election's change beside the president's net approval in June from the approval study's table and scores it against the winner of the Electoral College (`research.py`, `stocks`). None of it is read by the forecast |
| House forecast: districts, leans, members and their plans (`house/`) | Wikipedia's overview of each House election (CC BY-SA 4.0), read every hour; the leans are the Cook Political Report's PVI as listed there |
| House back-tests: results 2012-2024 | FiveThirtyEight `election_results_house.csv` (CC BY 4.0), in `data/house/training.csv`; later elections from Wikipedia |
| House back-tests: leans for lines Cook had not published | The Downballot's presidential results by congressional district (the-downballot.com/data), used with credit; only one number a district is kept (`data/house/leans_alt.csv`) |
| Governor forecast: races, governors, their plans, candidates and race polls (`governor/`) | Wikipedia's overviews of each year's governor elections and each race's page (CC BY-SA 4.0), read every hour |
| Governor back-tests: results 2006-2024 and polls 2018-2024 | FiveThirtyEight `election_results_gubernatorial.csv` and `governor_polls_historical.csv` (CC BY 4.0; the polls from the archived copy in `jcervas/data`), in `data/governor/` |
| House district polls | 2018-2024: FiveThirtyEight `house_polls_historical.csv` (CC BY 4.0), from the archived copy in `jcervas/data`; from 2026: Wikipedia's state and district pages, read every hour |
| House back-tests: money (tested, not used) | The FEC's candidate summaries and reports (public domain) |
| Map | us-atlas 3.0.1 (ISC), Census cartographic boundaries |

The Margin is not affiliated with or endorsed by VoteHub, PollResults.org or The New York Times.

Polls sponsored by a party are left out of 2020 and 2024. For 2024, Biden-Trump polls are used until July 20 and
Harris-Trump polls from July 21. The source's 2020 figure for Maine's 2nd district is on the wrong side and is corrected.
