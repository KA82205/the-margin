# The three sites: the method as frozen, the evidence, and what runs by itself

Written by `status.py` on the forecast of 2026-12-28. Every figure in a table is read from a data file; misses are in
points of margin. `RUNBOOK.md` says how the sites are kept running. `REVIEW.md` holds the earlier research.

## 1. The official method

The Margin's forecast is made in this order. It gives no weight to Fifty-Two Keys or to prediction markets.

1. **A national starting point, before polls.** The average of the approval equation (net approval in June of the election
   year, growth, and time in office, fitted on 1948 to the election before), today D+3.7, and Tipping Point's
   approval-and-economy model, today D+3.7. Tipping Point's long-range model joins from November 7, 2027, when the
   polls it is built on exist. Together today: D+3.7.
2. **An allowance for approval still moving: 15 points of net approval** at the midterm, shrinking with the square root of
   the time left, closing only when The Margin itself finds ten June 2028 days in the Nowcast's approval series. It counts
   by the structural models' share of the national number, so it is not added to the part polls already carry. Today 94%
   of it is open.
   **Over the last hundred days, which party people trust more on the issues.** From July 30, 2028 it takes a growing part
   of what the models in step 1 count for: nothing at first, half on the last day. Today it points to D+8.7 and counts for
   0% (section 2).
3. **National polls, by the calendar:** what the record says polls at this distance have been worth. Today 3%, on 47
   polls (D+4.6). The national number is D+3.7.
4. **The states.** The national number plus where each state sits against the nation: half its lean in the last two elections,
   half where Tipping Point's two models place it. State polls move it by a share that grows with their number and the calendar.
5. **Each state's own error,** sized from how far that state has landed from its starting point in the last five elections,
   pulled toward the common size as if by four more elections. Small and lopsided states get wider intervals than large,
   close ones.
6. **40,000 simulated elections,** with one national error, a regional one and each state's own. Everything shown is
   counted from the same simulated elections: who wins, the electoral votes, each state's 80% prediction interval, the
   national vote, and the chance of winning the vote and losing the Electoral College.

| 2028, as of 2026-12-28 | |
|---|---|
| Democrats win the Electoral College | 67.8% |
| Republicans win | 31.6% |
| A 269 to 269 tie, counted for neither | 0.6% |
| National vote, from the simulated elections | D+3.6; 80% prediction interval D+11.4 to R+4.2 |
| Democrats win the most votes | 74% |
| Democratic electoral votes | 296; 80% prediction interval 221 to 384 |
| The national number less the states added up | -0.03 points |

**Where the change of November 25 came from** (`method_change.py`). The Democratic chance went from 60.9% to 69.7% that day.
Nothing had happened in the race. Run on the day's inputs with each change of method switched on and off in every combination,
on the same random draws, and each credited with its average effect over every order:

| Change | Points of Democratic chance |
|---|---|
| State models used for where they place each state, not for their forecast as it stands | +5.9 |
| Early polls counted for 3%, not 24% | +2.2 |
| Fifty-Two Keys taken out | +0.6 |
| The approval-and-economy model added | +0.2 |
| **Together** | **+8.8** |
| Later the same day: the approval allowance from 10 to 15, counted by the structural share | -1.7 |
| Later the same day: each state's error sized on its own recent record | +1.0 |

The two ends of the first block are the forecasts kept that day (60.8%, 69.7%). The largest part is not the one the
change was known for: Tipping Point's models carry their own, lower, national level, and using them only for where they
place each state removed that pull on every state at once. The headline had also been taken off betting markets earlier
that day (62% to 60%); that was a change to what was shown and is not split here. Every kept forecast is untouched in
`docs/archive/`; the first one under the new method is labelled "a new day" where it should read "the method", and
`docs/archive/notes.json` carries that correction without touching the forecast.

## 2. The evidence for the method

The official method against the one before it, on 2008 to 2024 (`backtest.py`):

|  | 120 days | 90 days | 60 days | 30 days | 14 days | 7 days | last day |
|---|---|---|---|---|---|---|---|
| National miss, official method | 1.06 | 1.09 | 1.04 | 1.90 | 1.64 | 1.17 | 1.04 |
| National miss, method before | 2.04 | 2.14 | 1.83 | 2.47 | 2.17 | 1.90 | 1.72 |
| State miss, official | 3.80 | 3.73 | 3.54 | 4.08 | 4.16 | 3.73 | 3.61 |
| State miss, before | 3.86 | 3.95 | 3.82 | 4.15 | 4.22 | 3.81 | 3.66 |
| Favored the winner, official | 4 of 5 | 4 of 5 | 4 of 5 | 4 of 5 | 4 of 5 | 4 of 5 | 4 of 5 |
| Favored the winner, before | 4 of 5 | 4 of 5 | 3 of 5 | 3 of 5 | 4 of 5 | 4 of 5 | 4 of 5 |
| Log loss for the winner, official | 0.38 | 0.50 | 0.49 | 0.57 | 0.63 | 0.50 | 0.48 |
| Log loss for the winner, before | 0.43 | 0.63 | 0.58 | 0.61 | 0.65 | 0.51 | 0.48 |

**The change of December 28, 2026: the issues over the last hundred days** (`issues_test.py`). Andreas Graefe's Issues and
Leaders model asks which party would better handle the problem people think is most important, and who is the stronger
leader. Here the first question alone takes a part of what the approval equation and Tipping Point's models count for: none
100 days out, then a straight line to half on the last day. The average miss on the two-party vote, in points of share, with
nothing taken from the election being forecast or a later one except where said:

|  | Without the issues | With them | Closer in | With a plain 50-50 in their place |
|---|---|---|---|---|
| The official back-test, 2008 to 2024, last two weeks | 0.99 | 0.64 | 5 of 5 | 0.96 |
| The official back-test, 2008 to 2024, 30 to 90 days | 0.72 | 0.67 | 3 of 5 | 0.70 |
| Polls and the approval equation only, 1992 to 2024, last two weeks | 0.96 | 0.73 | 7 of 8 | 0.73 |
| Polls and the approval equation only, 1992 to 2024, 30 to 90 days | 0.91 | 0.82 | 7 of 8 | 0.76 |
| The same, his equation fitted on all the other elections, 1976 to 2024, last two weeks | 1.43 | 1.19 | 10 of 12 | 1.24 |
| The same, his equation fitted on all the other elections, 1976 to 2024, 30 to 90 days | 1.83 | 1.79 | 8 of 12 | 1.70 |

Nine ways of growing the part were tried: a quarter, half or all of the models' side, starting 30, 60, 100 or 300 days out.
Every one brought the last two weeks' miss down in the official back-test. The one taken was closer in every election there;
handing over the whole side from 100 days had the smaller miss (0.47) but was closer in 4 of 5. Choosing among the nine for each
election from the others alone takes the miss of the last 90 days from 0.86 to 0.63, 0.94 to 0.79 and 1.63 to 1.58. In the two longer records a
plain 50-50 in the issues' place does about as well, so part of the gain there is only a pull toward the middle; in the
official back-test it does next to nothing, and with the whole side handed over the issues beat a 50-50 in all three
(0.47 against 1.07, 0.64 against 0.89, 1.12 against 1.32). Over the last two weeks the whole back-test called 792 of 840 states and districts
(791 without) and favored the winner 12 times of 15 either way. His whole model, the leaders measured, can be had only for the last
day, and adds nothing there: 0.87 points without it and 0.87 with it since 2008, 0.71 and 0.85 since 1992. The size of the national
error is left as it was. In the back-test the only recent poll was Gallup's of September, about 50 days old on the last
day; for 2028 there is one a month, from another pollster (Strength In Numbers/Verasight).

Why Fifty-Two Keys is out (`keys_study.py`, ten distances from 250 days to the last day):

| Mean over ten distances, 250 days to the last day | National miss | Of which toward the Democrats | State miss | Chance given to the winner | Brier score, winner | Log loss, winner | Favored the winner (of 5), fewest |
|---|---|---|---|---|---|---|---|
| Published | 2.15 | +2.01 | 3.93 | 67% | 0.182 | 0.538 | 3 |
| Hybrid: Keys as an equal part | 1.85 | +1.74 | 3.95 | 68% | 0.169 | 0.503 | 4 |
| Keys at half weight | 1.66 | +1.52 | 3.89 | 69% | 0.164 | 0.493 | 4 |
| Keys line fitted on the last ten elections | 1.71 | +1.59 | 3.91 | 69% | 0.164 | 0.492 | 4 |
| **No Keys (recommended)** | 1.45 | +1.22 | 3.85 | 69% | 0.159 | 0.480 | 4 |
| No Keys in the vote; the count used as a sign of the winner | 1.45 | +1.22 | 3.85 | 68% | 0.205 | 0.598 | 3 |

Five elections; ten distances from one election are not ten elections. The approval-and-economy model's forecast is the one
its authors' method gives about 100 days out, used at every distance, which flatters the early distances.

## 3. Prediction markets: read, kept, shown, not weighted

**What was built** (`markets.py`). Every check finds each provider's open markets on 2028 by searching and by the pattern of
their names: the national winner by party, every state, the District, the districts of Maine and Nebraska, the popular vote,
and the markets on margins, electoral votes and nominations. Nothing is listed by hand, and a market that opens next year
is picked up the day it opens. Each market is scored from 0 to 1 on how much is staked, how recently it traded and how
tight its prices are; play money is scored on traders, not volume, and counts for half. For each place the best market of
each provider is averaged by quality, different providers for different states as their markets warrant. Exchanges trade
on the same news, so together they count for the best of them and a quarter of the rest, never the sum; Election Betting
Odds, an average of the same exchanges, is shown on its own line and not counted again. Two real-money exchanges more than
25 points apart on one question are not averaged. Prices go into `docs/markets/` whenever they move; the record began on
November 26, 2026 (UTC). A move in the markets alone refreshes the comparison and does not make a new official forecast.

Read 2026-12-28T16:16Z: Polymarket 52, Kalshi 61, Manifold 61 markets; 56 of the 56 states and districts priced.

| Democrats win, 2026-12-28T16:16Z |  |  |
|---|---|---|
| Official forecast | 67.8% | no markets |
| Polymarket | 66.5% | $3,141,582 traded |
| Kalshi | 70.2% | $1,189,718 traded |
| Manifold | 67.3% | 118 traders, play money |
| Markets together, by quality | 68.3% |  |
| Market-informed run (experimental) | 68.6% | 49 prices; 79% of the simulated elections effectively kept |
| Market-informed, national markets only | 68.3% | 2 prices |
| Market-informed, state markets only | 69.7% | 47 prices |
| Market-informed, national and state markets, at half strength | 68.2% | 49 prices |

**The experimental run** (`markets.informed`). It never moves a headline. It weights the official simulated elections so
that each priced event's chance moves toward the market's by half the market's quality on the log-odds scale; a thin market
moves next to nothing. Whole elections are weighted, so the chance of winning, ties, each state, the electoral votes, the
national vote and its interval stay consistent. If fewer than a quarter of the elections would effectively remain, every
pull is halved. A winning chance does not fix a margin: nothing is said about any margin except through which simulated
elections count for more.

**What history can say** (`market_study.py`). State markets with a readable price history exist for one election, 2024.
On the states Polymarket priced, at nine distances from 200 days to the last day:

| 2024, mean over nine distances | Log loss | Brier score | States called | Chance given to the winner | Better than the forecast at |
|---|---|---|---|---|---|
| The forecast alone | 0.100 | 0.026 | 47.1 | 65% |  |
| Polymarket alone | 0.128 | 0.032 | 46.1 | 56% | 2 of 9 |
| Manifold alone | 0.178 | 0.050 | 44.3 |  | 0 of 9 |
| Half and half with Polymarket, state by state | 0.106 | 0.027 | 47.0 |  | 2 of 9 |
| Weighted elections: national price only | 0.103 | 0.028 | 46.9 | 61% | 3 of 9 |
| Weighted elections: state prices only | 0.104 | 0.027 | 47.0 | 61% | 3 of 9 |
| Weighted elections: national and state prices | 0.104 | 0.027 | 47.0 | 60% | 3 of 9 |
| Weighted elections: both, at half strength | 0.101 | 0.027 | 47.1 | 62% | 3 of 9 |

The forecast scored better than the markets on the whole and the markets better in the last two weeks; every way of mixing
them in landed between and was better than the forecast at 3 of 9 distances. That is one election, in which the states
shared one national miss, and the forecast's early figures are flattered by final data. Not checkable at all: any earlier
election at state level, any distance beyond about 250 days, and the quality rule itself (the record gives each market's
final volume, not its volume on the day).

**Recommendation: no weight.** The evidence does not show markets adding to the forecast, and could not show it either
way. The official forecast stays statistical. The market-informed run is made beside it on every forecast and kept, so by
November 2028 there is a record to judge on. The largest disagreement today is Texas: markets 46%, forecast 14%.

## 4. Prediction intervals

**What was found** (`interval_study.py`; states, 2008 to 2024, as the method now stands):

| Days out | 50% interval held | 80% held | 90% held | 95% held | Width of the 80% interval | Interval score | Missed on the Republican side | On the Democratic side |
|---|---|---|---|---|---|---|---|---|
| 250 | 78% | 93% | 97% | 99% | 20.6 | 2.23 | 5% | 2% |
| 200 | 77% | 93% | 97% | 98% | 20.1 | 2.17 | 6% | 1% |
| 150 | 76% | 92% | 97% | 99% | 19.9 | 2.14 | 6% | 2% |
| 120 | 72% | 92% | 97% | 99% | 19.1 | 2.12 | 6% | 2% |
| 90 | 71% | 92% | 96% | 98% | 19.1 | 2.13 | 6% | 1% |
| 60 | 75% | 93% | 96% | 99% | 18.5 | 2.04 | 5% | 2% |
| 30 | 62% | 89% | 95% | 97% | 16.6 | 2.11 | 8% | 3% |
| 14 | 62% | 87% | 96% | 98% | 16.7 | 2.12 | 13% | 0% |
| 7 | 63% | 91% | 97% | 98% | 16.1 | 1.95 | 9% | 0% |
| last day | 64% | 91% | 96% | 98% | 15.4 | 1.89 | 8% | 1% |

The intervals hold more than they claim: the 80% interval held 91% of state results on the last day and more further out.
The national vote fell inside its 80% interval every time and the electoral votes in 90% of cases. Misses fall on the
Republican side far more often than the Democratic: the polls' miss of 2016, 2020 and 2024.

**The parts, and whether any is counted twice.**

| Part | Size, and what was checked |
|---|---|
| National error | The error a mix of polls and structural models has made at each distance since 1976. On the last day about 3.4 points of margin against a realized 2.0 over five elections; five values cannot tell 2.0 from 3.4 |
| Approval still moving | 15 points of net approval, which is 4.3 points of margin today. Counted by the structural share, so it does not sit on top of the drift the polls' own error already holds. The record's structural error is measured with June approval known, so the allowance is not in it twice |
| Two years out, checked independently | The approval equation run with the midterm's approval in place of June's missed by 11.07 points over 13 elections and 6.48 since 2000; approval moving accounts for 5.81 and 4.68. The forecast allows about 6.4 in all and 4.3 for approval: in line with the record since 2000, well under the longer one |
| Economic and candidate uncertainty | Not separate terms. They are inside the record's error for the structural models; candidates enter through the spread between poll pairings, which lowers the polls' weight and adds no width |
| State polls | Each state's poll error is measured against the national average, so the national miss is not in it twice |
| Regional error | 40% of each state's own error is shared with its region; it changes how states move together, not how wide one state's interval is |
| State's own error | Was one size for all, measured since 1980. Now each state's own, from the last five elections (below) |
| Model disagreement | The two structural models are averaged; their gap is not added as width |
| Prediction markets | Not in the forecast |

**The one thing that was too wide, and is changed.** A state's error was sized on every election since 1980 with one figure
for all states. States moved about more then than since 2000, and some states are steadily harder to place than others
(small and lopsided ones miss by about 7.4 points, large and close ones by about 5.4; a state's size of miss in one half
of the record predicts its size in the other, correlation 0.26). Eight ways of sizing it were written down and run
through the whole simulation, each using only earlier elections:

| Way of sizing a state's error | Interval score | Better than the earlier sizing in | 50% held | 80% held | 95% held | Width of the 80% | 80% held, by election, last day | Narrowest and widest state |
|---|---|---|---|---|---|---|---|---|
| Until November 25, 2026: every election since 1980, one size for all states | 2.173 | 0 of 5 | 74% | 94% | 98% | 19.6 | 92%, 96%, 82%, 92%, 98% | 14.0 to 18.0 |
| Last 5 elections, one size | 2.111 | 5 of 5 | 71% | 92% | 98% | 18.2 | 90%, 94%, 82%, 90%, 94% | 12.6 to 16.6 |
| As published: last 5 elections, each state its own, pulled as if by 4 | 2.091 | 5 of 5 | 70% | 91% | 98% | 18.2 | 90%, 96%, 80%, 92%, 94% | 12.3 to 20.2 |
| Last 5, pulled as if by 2 | 2.087 | 5 of 5 | 70% | 91% | 98% | 18.2 | 90%, 96%, 78%, 92%, 94% | 12.2 to 21.3 |
| Last 5, pulled as if by 8 | 2.096 | 5 of 5 | 71% | 91% | 98% | 18.2 | 90%, 96%, 80%, 92%, 94% | 12.4 to 19.0 |
| Last 3 elections, pulled as if by 4 | 2.086 | 5 of 5 | 70% | 91% | 98% | 17.8 | 88%, 94%, 80%, 88%, 96% | 11.8 to 19.2 |
| Last 7 elections, pulled as if by 4 | 2.116 | 5 of 5 | 72% | 92% | 99% | 18.9 | 90%, 96%, 82%, 92%, 94% | 13.5 to 20.4 |
| Every election since 1980, each state its own, pulled as if by 4 | 2.15 | 4 of 5 | 74% | 92% | 99% | 19.6 | 90%, 96%, 82%, 94%, 96% | 13.5 to 22.9 |

Sizing each state on its own recent record, pulled toward the common size, scored better in all five elections and is
adopted. Intervals are about 7% narrower on average, and no longer the same for every state.

**Why not narrower still.** Scaling the national and state errors down, choosing the scales on four elections and scoring
on the fifth, brings average coverage to the nominal 80% and improves the score in four elections:

| Left out | National error scaled by | State error scaled by | Interval score | As published | 80% held | As published | 95% held | As published |
|---|---|---|---|---|---|---|---|---|
| 2008 | 0.6 | 0.7 | 2.49 | 2.513 | 76% | 89% | 90% | 98% |
| 2012 | 0.6 | 0.8 | 1.683 | 1.934 | 91% | 98% | 98% | 100% |
| 2016 | 0.6 | 0.6 | 2.947 | 2.635 | 57% | 76% | 72% | 95% |
| 2020 | 0.6 | 0.8 | 1.619 | 1.809 | 84% | 96% | 98% | 100% |
| 2024 | 0.6 | 0.8 | 1.284 | 1.565 | 95% | 98% | 100% | 100% |

and in the fifth, 2016, the 80% intervals would have held 57% and the 95% intervals 72%. Every held-out choice
also put the national scale at the lowest value on offer, which says the five national misses were small, not that the
next one will be. Fifty states share an election's national miss, so this is five tests, and one of the five says the
width was needed. The remaining over-coverage is left in. That is a judgment between two risks and is stated as one.

**Cannot be validated yet:** anything about intervals more than 250 days out for states (the back-test has no polls that
early and runs the structural models on final figures), and the shape of the allowance's shrinking between now and June 2028.

## 5. The states: Texas, Florida, and whether trends or midterms would help

Closed, and not reopened. The framework is kept: no rule for a state's lean beat the one in use by more than chance would,
trends do not persist (correlation -0.06 between a state's move in one election and the next), and midterm House results
did not help. `state_trend_study.py` and `data/state_trend_study.json` hold the study.

|  | Texas | Florida |
|---|---|---|
| 2020 result | R+5.7 | R+3.4 |
| 2024 result | R+13.9 | R+13.2 |
| 2020 against the nation | R+10.2 | R+7.9 |
| 2024 against the nation | R+12.4 | R+11.7 |
| Lean used (three parts 2024, one part 2020) | R+11.8 | R+10.8 |
| Approval-and-economy model, against its own national figure | R+11.6 | R+8.2 |
| Long-range model, against its own national figure | R+12.4 | R+9.8 |
| The two models together | R+12.0 | R+8.9 |
| Presidential approval in the state | 35.5% | 37.4% |
| State economy index | -0.25 | -0.30 |
| Starting point against the nation: half lean, half the models | R+11.9 | R+9.9 |
| National number | D+3.7 | D+3.7 |
| State polls for 2028 | none | none |
| Forecast | R+8.2 | R+6.2 |
| Democrats win it | 14 in 100 | 20 in 100 |
| If the last election alone set the lean | R+12.4 | R+11.7 |
| If a quarter of the 2020 to 2024 move were carried forward | R+12.9 | R+12.7 |

## 6. Running by itself

Each site checks its sources every hour, stops if nothing is new, and otherwise recalculates, archives and publishes. A new
official forecast is made only for what the forecast reads; a move in prediction markets alone refreshes the comparison.

| Seen in production, November 25 and 26, 2026 (UTC) | |
|---|---|
| Runs started by GitHub's own schedule, which asks for one an hour | Two at each site in the first 22 hours, about nine hours apart: near 01:50 and near 11:00 UTC on November 26. It works, late and seldom, and is kept only as the fallback |
| Tipping Point and Fifty-Two Keys notify The Margin; it runs within a minute | 19:01, 21:48, 22:29, 23:06 |
| The outside clock's hourly checks, on their minutes | November 26, 04:12 to 15:42 UTC, the first twelve hours of the schedule: 12 runs of 12 at each site, each started four seconds after its minute (12 at Tipping Point, 22 at Fifty-Two Keys, 42 at The Margin), all ended well. Most found nothing new and saved nothing, as they should |
| Prediction markets read at three providers, kept, and shown | November 26, 03:18: Polymarket 51, Kalshi 62 and Manifold 61 markets; all 56 states and districts priced; the national race at all three |
| The nomination reader on the live pages of 2016, 2020 and 2024 | November 26, 05:02, with the sources in their new order: the locked table's answers for all three; 2028: "not yet" for all four keys. New Hampshire's own site turned every request away (HTTP 403), which the reader reported and stepped past |
| New Hampshire's own count read to the vote | From the Secretary of State's 2024 workbooks as its site served them to a browser: Trump 176,391 of 324,731; Biden 79,100 write-ins of 123,996. Each column of counties adds up to its total |
| Second sources answering, every series | November 26, 05:06: the Bureau of Labor Statistics, the University of Michigan, the Energy Information Administration, the Department of Labor, the Census Bureau (housing starts), the Federal Reserve Board (industrial production) and the second copy of share prices all gave FRED's figures |
| A page uploaded to Tipping Point's inbox is taken in, published, and The Margin told | November 26, 04:58 to 05:00: a test page carrying the copy already held. Read, checked, the inbox emptied, the site deployed, The Margin started within a minute. No figure changed |
| The sites' messages to each other under GitHub's newer API version | 04:57, 04:59 and 05:06: Tipping Point and Fifty-Two Keys told The Margin, which ran each time |
| The official method published and kept | `docs/archive/`, with the settings of each forecast |

A monitor checks all three sites every hour on GitHub's machines (`ops/monitor.py`; RUNBOOK.md, Monitoring): whether their
checks start and how each ended, read step by step; whether their sources answer and how fresh their figures are; whether
every file they publish is there and adds up; whether each site is deployed and answers; and the dates ahead. What needs a
look becomes one GitHub issue, closed when it clears; Tipping Point and Fifty-Two Keys watch the monitor in turn and wake it
if it goes quiet. [ops.html](https://ka82205.github.io/the-margin/ops.html) shows its latest report, and below it GitHub's record of
runs read live. A request that was accepted is not counted as an update: runs, commits and deployments are read each on
its own.

The outside clock is in place (`RUNBOOK.md`): three jobs at cron-job.org ask each site for its hourly check, Tipping Point
at minute 12, Fifty-Two Keys at 22, The Margin at 42, with a token that can only start runs. GitHub's own schedules stay
on as the fallback. The jobs and the sites' own messages name GitHub's API version `2026-03-10`; the older one can be
withdrawn from about March 2028.

## 7. What is done by hand

**One thing, every few weeks.** Tipping Point's state approval comes from Civiqs, which refuses automatic reads (its rules
file included) and offers no data service. No free source publishes the same measure for fifty states:
Morning Consult's state tracker is monthly, pools three months of interviews and keeps its data behind a paid plan; YouGov
has no regular state series. Putting another measure into the approval model would change an academic model, so Civiqs
stays, and the copy is refreshed by saving its page in a browser and uploading the file to `pipeline/inbox` in
`tipping-point`. That upload is all: the run it starts checks the page, updates the copy, recalculates, publishes and
tells The Margin. ops.html shows the date of the copy and marks it after five weeks.

**Everything else is read.** All 52 keys are read or worked out by rule; the nominees are read; polls, approval, the
economy, the forecasters' outlook, seats in Congress and prediction markets are read; odds are counted from the record.

**Left to a person, because they are exceptions and not routine:**

| What | When it would arise | What happens until then |
|---|---|---|
| Sources that contradict each other on a nomination key | Two sources that both have the result give the key different answers, and New Hampshire's own count has not settled it; or a nominee is replaced after a convention. A source that has not been updated is a delay and holds nothing | The key stays open with the reason; never counted as no. An entry by hand settles it and is compared with the sources |
| A large, real move in an economic series | Only on a day the series' own publisher cannot be reached: every series now has a second source | The run fails once a day and names the series; the next run asks again, and `trust` lets it in after a look |
| A forecast published by the authors of Tipping Point's models | If one appears. Crossref is searched daily and the run says so when one does | The site runs its own reading of the method. Putting a published table in is one command; it is not automatic because a table in an article cannot be read safely unseen |
| Helmut Norpoth's 2028 Primary Model forecast (the Research tab's "Can the primaries and the economy call it together?" only) | Early 2028, after the primaries; nothing reads it or announces it | The study says the model has made no call; one line in `misery.py` enters it (`RUNBOOK.md`) |
| Tokens and GitHub's API version | The clock's token, if given an expiry; a version GitHub withdraws | GitHub e-mails before a token lapses and the scheduling service e-mails when a job fails; GitHub's own schedules and the sites' notifications carry on |
| A change to a frozen method | A fault, a source that dies, or new evidence | Recorded in `data/methods.json` |

## 8. Limits that cannot be removed

- **Five elections.** Every back-test rests on 2008 to 2024. The choices made rest on differences that pointed one way in
  every election; differences that did not were left alone.
- **Back-tests are not real time.** They use final economic figures and one forecast a year from the approval-and-economy
  model. Old vintages of every series and poll lists as they stood each day are not available free in one place.
- **No nominees.** Every 2028 poll pairs people who may never face each other. Polls count for 3% of the national number.
- **Markets are thin.** Most state markets have a few thousand dollars or a few dozen traders in them. They are scored for
  it, and the scoring rule is a stated judgment with no record to test it on.
- **The 2028 nomination pages do not exist with results in them yet.** The reader gives the right answers for 2016, 2020 and
  2024 on today's live pages. That it will on 2028's cannot be shown before 2028. If a page changes shape the key stays open
  and says why.
- **New Hampshire's own site refuses most requests from where the sites run.** Its count is first in the order of
  sources and is read to the vote when the site answers, which it did in one of four runs from GitHub's machines and
  every time from a browser. The reader asks once a day at most and does not work around a refusal. When refused it uses
  The Green Papers' copy of the same certified figures, so no key waits on it.
- **The parties publish no roll call a program can find ahead of time.** The conventions' votes are read as The Green
  Papers records them, checked against Wikipedia.
- **Third parties.** GitHub decides when schedules run. PollResults.org, VoteHub, FRED, the Philadelphia Fed, the statistical
  agencies, Wikipedia, The Green Papers, New Hampshire's Secretary of State, Civiqs, cron-job.org, Polymarket, Kalshi, Manifold and Crossref can change or close. Each has a check that
  reports when it stops answering and a last good copy to fall back on; none has a contract.
- **Accessibility was checked by program.** All three sites pass the WCAG 2 A and AA rules a program can test, in light
  and dark, at desktop and phone widths. Nobody has gone through them with a screen reader.

## 9. Frozen

From November 26, 2026 the method is not changed before the election except to fix a fault, replace a source that has
died, or act on evidence strong enough to be written up here first. One change of the last kind has been made: the issues over
the last hundred days (December 28, 2026; section 2). A change is recorded in `data/methods.json` with what
it changed. Data, polls and the calendar move the forecast; the code that turns them into a forecast does not. Congress is
not forecast.
