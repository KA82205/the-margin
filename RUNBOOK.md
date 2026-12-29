# Keeping the three sites running

This covers The Margin, Misery and Momentum and Tipping Point. Nothing here needs a computer of yours to be on, and nothing in
the normal course needs anyone to run a script. One thing is done by hand, every few weeks, in a browser: saving a page
from Civiqs and uploading it (see "What is done by hand"). A monitor watches all three every hour, puts right what it can,
and e-mails only what it cannot (see "Monitoring").

## What runs, and what starts it

| Site | Workflow | What it reads | What starts it |
|---|---|---|---|
| Tipping Point | `Update data and deploy site` | approval polls, national polls, the economy (FRED), state approval | the outside clock (minute 12 of each hour), GitHub's schedule (minute 17, often late), a `heartbeat`, a push (which is how a Civiqs page uploaded by hand is taken in), a run started by hand |
| Misery and Momentum | `Update` | approval polls and polls naming a third candidate on every run; the economy (FRED), the forecasters' survey and, in the January after an election, the list of members of Congress, when a release could be out and on the day's first run | the outside clock (minute 22), GitHub's schedule (minute 7, often late), a `heartbeat`, a run started by hand |
| The Margin | `Forecast` | the Tipping Point Nowcast (its models, national polls, approval) and state polls. Prediction markets and Misery and Momentum's keys count are read for comparison only, and FRED and the Survey of Professional Forecasters once a day for the Research tab's primaries and economy study | a notification from either of the other two, the outside clock (minute 42), GitHub's schedule (minute 37, often late), a `heartbeat`, a run started by hand |

Each run reads its sources, compares them with what the last result was made from, and stops there if nothing differs. Only
a run that found something new recalculates, saves, archives and deploys. The first run of each day always goes through.
For The Margin, "new" means something its forecast reads: a new keys count from Misery and Momentum does not start one; a move in prediction
markets refreshes the comparison and the price record without a new official forecast; and if either cannot be read the
run does not fail.

The order is one-way: Tipping Point and Misery and Momentum never read The Margin, and The Margin never notifies anyone. Two kinds
of message go to The Margin: `upstream-updated`, when one of the other two has published something new, and `heartbeat`,
which only means "check now". Every run of the other two sends The Margin a heartbeat if it has not started a run for 50
minutes. A message that arrives when nothing has changed ends as a run with nothing new.

[ops.html](https://ka82205.github.io/the-margin/ops.html) shows the monitor's latest report (see "Monitoring"): what needs a look, what is to be done by hand,
each part of each site with its last good check, last data read, last forecast and next update, every source with its
last good read and its newest figure, the dates ahead, and what cleared in the last thirty days. Below that it reads
GitHub's record live: each site's last runs and what started each.

**GitHub decides when a scheduled run starts.** A schedule is a request, not a promise. Before November 25, 2026 Tipping
Point asked for runs at 06:17 and 11:17 UTC and GitHub started them seven to ten hours late, every day. After the hourly
schedules went in on November 25, 2026, the first scheduled run started eight hours later. That is why the hourly check
does not rest on GitHub's schedule: an outside clock asks for it.

### The outside clock

Set up on November 25, 2026 at [cron-job.org](https://cron-job.org) (free). Three jobs, one a site, each asking GitHub once
an hour for that site's ordinary check: read the sources, stop if nothing is new. It cannot force a forecast.

| | Tipping Point | Misery and Momentum | The Margin |
|---|---|---|---|
| Every hour, at minute | 12 | 22 | 42 |
| URL | `https://api.github.com/repos/KA82205/tipping-point/actions/workflows/update.yml/dispatches` | `https://api.github.com/repos/KA82205/misery-and-momentum/actions/workflows/update.yml/dispatches` | `https://api.github.com/repos/KA82205/the-margin/actions/workflows/update.yml/dispatches` |

Misery and Momentum's repository was named `fifty-two-keys` until December 9, 2026. Its job's URL has to name
`misery-and-momentum`: GitHub forwards the old name when something reads, but not reliably when a request starts a run.

The same for all three:

- Request method: `POST`
- Request body: `{"ref":"main","inputs":{"check":"true","source":"clock"}}`
- Headers:
  - `Authorization` : `Bearer ` followed by the clock's token (the word Bearer, a space, the token)
  - `Accept` : `application/vnd.github+json`
  - `Content-Type` : `application/json`
  - `X-GitHub-Api-Version` : `2026-03-10`

A good answer is `200`. (Under the older API version the same request answered `204`.)

**What the record shows.** From the first hour after it was set up, November 26, 2026, the record was read twelve hours on: 12 runs of 12 at each site (04:12 to 15:12 UTC at Tipping Point, 04:22 to 15:22 at Fifty-Two Keys, 04:42 to 15:42 at The Margin), every one started four seconds after its minute and every one ended well. In the same twelve hours GitHub's own schedule, which asks for a run every hour, started one run at each site.
A run the clock starts is listed as "Check: outside clock", and [ops.html](https://ka82205.github.io/the-margin/ops.html)
shows the last one for each site. An accepted request is not an update: ops.html reads runs, saved updates and deployments
each on its own.

**The order of the minutes matters a little.** Tipping Point (12) and Misery and Momentum (22) check before The Margin (42), so
whatever they publish in an hour is there for The Margin to read in the same hour. They also tell The Margin directly when
they publish, so nothing waits for minute 42.

**GitHub's API version.** GitHub's REST API is versioned by date. The version these sites first used, `2022-11-28`, is
supported "for at least 24 months" after its successor `2026-03-10` came out in March 2026, so it can be withdrawn from
about March 2028, in the middle of the primaries. The three jobs name `2026-03-10`, and so do the messages Tipping Point
and Misery and Momentum send The Margin (`.github/workflows/update.yml` in each). When GitHub announces a version after
`2026-03-10`, the same two-year clock starts for it: change the header in the three jobs and in those two files.
ops.html reads GitHub without naming a version, which GitHub answers with its oldest supported one; it uses only fields
that have not changed.

**The token.** The clock has a token of its own, `forecast clock`, that can do one thing: start and stop workflow runs in
these three repositories (fine-grained, Actions: Read and write, nothing else). It cannot read or change a file, a setting
or a secret. It lives only in the three jobs. `DISPATCH_TOKEN`, the secret the sites use to tell The Margin, is a different
token and was not touched. Never paste either into a chat, an e-mail, a file or a commit.

**If a job starts failing.** cron-job.org e-mails when a job fails and switches a job off after 25 failures in a row.
`401`: the token has lapsed or was mistyped. `403` or `404`: the token does not cover that repository or lacks Actions:
Read and write. `422`: the body is not exactly as above. `400` mentioning the API version: GitHub has withdrawn the
version named in the header. While the clock is down nothing is lost: GitHub's own schedules still fire, late, and the
other two sites still wake The Margin whenever they run.

**To replace the token** (it lapses if it was given an expiry; GitHub e-mails a week before): GitHub, your picture at the
top right, Settings, Developer settings, Personal access tokens, Fine-grained tokens, Generate new token. Name
`forecast clock`; Repository access: Only select repositories, the three sites; Repository permissions: **Actions**, Read
and write, everything else "No access". Copy the token from GitHub's page straight into the `Authorization` header of each
job, after the word `Bearer` and a space. Use each job's test run: the answer should be `200`.

**To stop it:** delete the three jobs, then delete the token on GitHub.

## Monitoring

The monitor is `ops/monitor.py`, run by the workflow `Monitor` (`.github/workflows/monitor.yml`) in this repository. It
runs on GitHub's machines after each of The Margin's hourly checks, which the outside clock starts, at most once every 40
minutes; GitHub's own schedule (minute 52) is a second way in. It needs no computer of yours and no chat. It reads the
three sites as the public does, and GitHub's public record of their runs, and keeps what it must remember on the branch
`ops` of this repository (`state.json`; `status.json` is its report, which the dashboard reads and any program can:
<https://raw.githubusercontent.com/KA82205/the-margin/ops/status.json>). It never changes a forecast, a method, a model's
data or an archive.

| Area | What it checks |
|---|---|
| The hourly checks | Each site's last 40 runs, read step by step with their warnings, so a run listed as passed whose update step failed counts as failed. Whether a check has started in the last three hours; whether the outside clock started one; how the latest ended; runs that hang; messages to The Margin that were refused, and why |
| The Margin's other jobs | The seven health files (`api/health/`), each against how often its job runs and where the election calendar stands; jobs that have stopped being started |
| The sites | Each answers; each serves what its repository holds (a deployment that did not go through); no workflow is switched off; no repository nears GitHub's 60 days without activity |
| What each site publishes | The Margin: the manifest, the forecast, the Senate, House and governor files (`output_checks.py`: every chance, interval, total and race), `data/inputs.json` (when each source was last read), the archive. Misery and Momentum: `keys.json` (all 52 keys, the count, the run-ahead, held keys, D01, the survey, the economic series, the August 1, 2028 deadline), its update log, its nomination reading. Tipping Point: the live feed, the Nowcast (states, electoral votes, both models, approval, the economy, Civiqs), the watch for the authors' forecasts, and what each run's log says of each source |
| Freshness | The last good read of each source, kept apart from the date of the newest figure it holds (a monthly series is up to date with a figure two months old) |
| The method | The frozen method's numbers (40,000 simulated elections, the seed, the approval allowance of 15) and its settings; a large move in the forecast with no new input behind it |
| Archives | Every kept forecast in the three archives, by its content: a file changed or removed is reported until it is restored |
| Outside sources | Wikipedia's table of Lichtman's predictions, once a day; primarymodel.com once a day from January 2028 |
| Dates ahead | Each milestone through December 2028 (`ops/dates.py`): upcoming, watched, done or late |
| Itself | Checks that could not run, its own tests, GitHub's allowance of requests, GitHub's notices that something will be withdrawn |

**Severity.** ACTION: something is broken or overdue and a site is, or soon will be, worse for it. WATCH: worth knowing,
nothing broken yet. Both appear on the dashboard at once.

**Nothing here is a task.** The monitor opens its notifications and closes them itself; nobody has to open, answer or close
anything. It notifies only what matters to a person: something broken that has lasted past its own wait and was not put
right by itself (ACTION), and the one reminder of something only a person can do (the Civiqs page, WATCH at 28 days). Every
other WATCH, which needs nobody, is shown on the dashboard only.

**Notifications.** A notification is one GitHub issue in this repository, labelled `monitor` and `ACTION` or `WATCH`, that
mentions the owner (KA82205), so GitHub e-mails it and its app shows it. It says the site and the part, what failed, when it
began, the link, the likely cause, whether anything is being done about it, what still works, the simplest fix, and
whether anyone needs to do anything. After that: one comment if it gets worse or better, its text kept up to date without
a notification, and one comment when it clears, with the issue closed (after two runs without it, so a flicker does not
open and close it). If it comes back within a day the same issue is reopened. Each finding waits before notifying (a failed
check 90 minutes, a job's failure two hours), so a failure that passes by itself is never notified; the dashboard lists it
among what cleared. Closing an issue by hand is allowed and means "seen": it is not notified again unless it gets worse.
For an archived file that was changed on purpose, closing the issue accepts the change. The repository is public, so the
issues are too; they hold no secret and nothing personal.

**What it puts right by itself**, in this repository (its token reaches no other): a job that has stopped being started is
started; the hourly check is started if none has for three hours; GitHub Pages is asked to publish again when the site is
behind its repository; a workflow GitHub switched off for inactivity is switched back on (never one switched off by hand).
Each at most three times a day, two and then four hours apart, never while the job is running or waiting. Tipping Point
and Misery and Momentum put themselves right: each hourly check retries what failed in the last; Tipping Point deploys again
when its site is behind its repository, and Misery and Momentum asks GitHub Pages to build again; their messages to The Margin
are tried twice and say GitHub's answer when they fail.

### Who watches the monitor

The sites watch it as it watches them. Every hourly run of Tipping Point and of Misery and Momentum reads the monitor's report
(`status.json` on the branch `ops`); if it is more than three hours old they wake the monitor (with the same DISPATCH_TOKEN
they use to tell The Margin of a change). If it is seven hours old, Tipping Point's run is marked failed at 7 a.m., 1 p.m.
and 7 p.m. Eastern, so GitHub e-mails. A monitor run that cannot finish is marked failed at those hours too. Nothing needs
setting up.

The one thing this cannot notice is GitHub Actions stopping altogether, since all of it runs there; GitHub announces such
outages (githubstatus.com), and when it comes back the monitor reports whatever is still wrong. An alarm outside GitHub is
possible but not needed: a free check at healthchecks.io (Period 1 hour, Grace Time 2 hours), its ping URL saved as the
`HEALTHCHECK_URL` secret here; each monitor run then tells it that it ran. Healthchecks.io deletes accounts with no log-in
for a year.

### What each finding means

Each finding has a key, shown in its issue's last line and on the dashboard. `<site>` is `the-margin`, `tipping-point` or
`fifty-two-keys` (Misery and Momentum, whose repository is `misery-and-momentum`).

| Key | Severity | What it means | What to do |
|---|---|---|---|
| `all/clock`, `<site>/clock` | ACTION | The outside clock has not started a check for three hours, at all three sites or at one | cron-job.org, the job's history: 401, the clock's token was refused (make a new one, "The outside clock"); a job switched off, switch it on |
| `<site>/no-run` | ACTION | No check of any kind has started for three hours | As above; the monitor starts The Margin's itself. By hand: the repository, Actions, the workflow, Run workflow |
| `<site>/run-failed` | ACTION | The latest check failed and it has lasted (listed as failed, or listed as passed with its update step failed) | The issue says why. A test that failed needs a fix to the code (ask in a chat with the run's link). For the rest, "When a run ends as failed" |
| `<site>/stuck` | WATCH | A run has been going for more than 50 minutes | Nothing: its time limit ends it |
| `<site>/dispatch` | ACTION if refused, else WATCH | Messages to The Margin did not go through | Refused (401 or 403): replace `DISPATCH_TOKEN` ("Secrets"). Otherwise nothing: The Margin's own hourly check finds every change |
| `the-margin/<job>` | ACTION (WATCH for the after-election jobs' "not added yet" for six weeks, and for the FEC within two days) | A job's health file says its last run failed | The Senate, House and governor sections above list each error |
| `the-margin/<job>/overdue` | ACTION | A job has had no good run past its `overdue_after` day | The monitor starts it; if it lasts, its runs say why |
| `the-margin/<job>/not-started`, `the-margin/<job>/run-failed` | ACTION | One of the jobs after the hourly check was not started, or failed outside the forecast (getting the code, saving) | The monitor starts it; usually passing |
| `<site>/disabled/<workflow>` | ACTION | A workflow is switched off | Actions, the workflow, Enable workflow (the monitor does it for The Margin when GitHub switched it off) |
| `<site>/down` | ACTION | The site does not answer | Usually GitHub Pages (githubstatus.com); if it lasts, Settings, Pages |
| `<site>/behind` | ACTION | The site shows an older file than its repository holds: a deployment did not go through | Usually nothing: each site deploys again at its next check. By hand: Run workflow with check unticked |
| `<site>/served-unread`, `<site>/file/<file>` | ACTION | A published file is missing, cut short or not valid | If it lasts, run the site's workflow by hand; its log says why |
| `the-margin/forecast-date`, `fifty-two-keys/date`, `tipping-point/live-date`, `tipping-point/nowcast-date` | ACTION | A site's figures are dated older than yesterday (the Nowcast is not checked once it is fixed on purpose, from August 6, 2028; the live feed is, through Election Day) | The site's hourly check is failing or not starting: see its runs |
| `the-margin/forecast-invalid`, `the-margin/<office>-invalid`, `fifty-two-keys/invalid`, `tipping-point/nowcast-invalid`, `tipping-point/live-invalid` | ACTION | A published file does not add up (a chance outside 0 to 1, a total off, a race, state or key missing) | Should have been stopped before publishing: ask for a look in a chat |
| `the-margin/read/<source>` | ACTION (state polls, Tipping Point's Nowcast and live feed); WATCH (betting odds, the keys feed, markets, the Research tab's figures) | The Margin has not read the source well for longer than its rule allows | Usually passes; the hourly run's warnings name the source |
| `the-margin/tp-behind` | ACTION | The Margin's forecast uses a different national figure from the one Tipping Point publishes | Run The Margin's Forecast by hand; its log says why it did not run |
| `the-margin/markets/<provider>` | WATCH | A prediction market provider was not read for a day (the others were) | Nothing unless it lasts for days |
| `the-margin/lichtman-not-shown`, `the-margin/read/lichtman` | ACTION, WATCH | Lichtman's 2028 row is on Wikipedia and not shown two days on; or the table was not read | `lichtman.py` may need the table's new layout (ask in a chat) |
| `the-margin/norpoth`, `the-margin/norpoth-unread` | ACTION, WATCH | primarymodel.com appears to show the 2028 call, not entered yet; or the site could not be read | Enter the call ("Once, in early 2028"), or say it in a chat |
| `the-margin/method-frozen`, `the-margin/method-settings`, `tipping-point/method` | ACTION, WATCH, WATCH | The frozen method's numbers changed; or the model's settings, or how the Nowcast is made | Confirm it was meant and recorded in `data/methods.json`; if not, revert the commit |
| `the-margin/issue-polls` | WATCH; ACTION with no poll in the last 90 days | From July 31, 2028 to Election Day, when the forecast reads the polls on the issues: the newest is more than 60 days old, or they have not been read for more than three days | Nothing unless it lasts: the forecast goes on with the last poll, up to a year old. One can be added by hand to `data/issues/monthly.csv` ("When a run ends as failed") |
| `the-margin/large-move` | WATCH | The chance moved ten points or more in a day with no new input recorded | A look at the last two archived forecasts |
| `<site>/archive-changed/<folder>`, `the-margin/archive-mismatch` | ACTION, WATCH | A kept forecast was changed or removed; or the manifest and the archive disagree | Restore the file from the commit before (or close the issue if it was meant) |
| `fifty-two-keys/held` | WATCH | A key is held: its evidence is late or two sources disagree | Usually nothing ("Exceptions") |
| `fifty-two-keys/d01` | WATCH from January 10, 2027; ACTION from February 1 | D01 is not final after the new Congress met | Usually fills in during January; then ask for a look |
| `fifty-two-keys/survey`, `fifty-two-keys/releases` | WATCH | The forecasters' survey is overdue; an economic series runs further behind than usual | Nothing unless it lasts for months |
| `fifty-two-keys/read/<source>`, `fifty-two-keys/nominations-read` | ACTION (the nominations: WATCH before 2028) | Approval polls, the economic series or the nomination sources not read for days | The run fails once a day and names it ("When a run ends as failed") |
| `fifty-two-keys/deadline`, `fifty-two-keys/not-closed` | WATCH, ACTION | The closing date changed; or the count did not close on August 1, 2028 | Confirm; run the workflow by hand |
| `all/votehub-old` | WATCH (ACTION from May 15 to July 31, 2028) | VoteHub's approval feed has no poll newer than ten days, though it was read | Compare with VoteHub's site; June 2028 approval is scored from it by Misery and Momentum's keys |
| `tipping-point/civiqs` | WATCH at 28 days, ACTION at 35 | The Civiqs copy is getting old | Upload a new page ("Every few weeks: the Civiqs page") |
| `tipping-point/economy-old` | WATCH at four months behind, ACTION at five | The state economic indexes have not moved on | Check whether the Philadelphia Fed has published; the run log says why it was not read |
| `tipping-point/h2h-stale`, `tipping-point/h2h-old`, `tipping-point/source/<source>` | WATCH | The 2028 polls came from the last good copy, or none is recent; a source without a good read for a day | Usually passes |
| `tipping-point/watcher` | WATCH | The watch for the authors' forecasts has not looked for two days | Usually passes |
| `tipping-point/authors/<model>` | ACTION | The authors' own 2028 forecast appears to be out (PS: Political Science & Politics, 2028 and "forecast" in its title) and is not in | Hand the article over in a chat; it goes in with `pipeline/put_in.py` |
| `tipping-point/publication/<id>` | WATCH | Another publication by the authors mentions 2028 | A look: if it is not the forecast, nothing to do |
| `milestone/<name>` | ACTION or WATCH | A date passed without what should have happened by it (the long-range model's freeze, New Hampshire's results, the nominees, June approval, the final forecast) | The issue says what is missing |
| `<site>/inactive` | WATCH | No commit for 45 days: GitHub switches off scheduled workflows at 60 | Any commit resets it |
| `monitor/checks`, `monitor/tests`, `monitor/api-sunset`, `monitor/api-budget` | WATCH (the first two ACTION once they last a day) | The monitor could not run a check, its own tests failed, GitHub will withdraw something it reads, or few requests are left | The monitor needs a small fix (ask in a chat with the run's link) |

To try the monitor without notifying or saving anything: Actions, Monitor, Run workflow, tick "Look only". To stop it:
Actions, Monitor, the three dots, Disable workflow.

**Limits of the free services.** GitHub Actions is free for public repositories, but GitHub starts scheduled runs late or
not at all, switches off scheduled workflows after 60 days without a commit, allows each repository's workflows 1,000
requests to its API an hour (the monitor uses 30 to 100 a run) and a run six hours at most (the monitor stops at 15
minutes). GitHub Pages builds a site from a branch about ten times an hour at most and serves 100 GB a month. cron-job.org
switches a job off after 25 failures in a row. healthchecks.io's free plan has 20 checks and 100 log entries each, and
deletes an account with no log-in for a year. None of them has a contract; the monitor reports each one it can see failing,
and the sister sites watch the monitor; a total GitHub outage is the one thing none of it can see.

## The Senate jobs (The Margin)

| Job | Workflow | What it does | What starts it |
|---|---|---|---|
| The Senate forecast | `Senate forecast` (`senate.yml`) | reads Wikipedia and reruns the Senate forecast (`senate/live.py`) | the end of each run of `Forecast` (so every hour, through the outside clock), GitHub's schedule (minute 55), a run started by hand |
| Money raised | `Senate money` (`senate-money.yml`) | the FEC totals shown on the Senate tab, not used in the forecast (`senate/fec_live.py`, with the `FEC_API_KEY` secret) | the Senate forecast job, once its last run is a day old; GitHub's schedule (10:23 UTC); by hand |
| After each election | `Senate after the election` (`senate-after.yml`) | adds the election's races to the training data and refits the model (`senate/after_election.py`); does nothing between elections | the Senate forecast job, once its last run is a week old; GitHub's schedule (Mondays, 15:47 UTC); by hand |

The Senate forecast hangs on the presidential run, not on GitHub's schedule: on November 27, 2026, its first day, GitHub's
schedule did not start it once in four hours, and started one presidential run in fifteen.

**Each job's health** is a small file on the site that anyone, or any program, can read without signing in:
[senate-forecast.json](https://ka82205.github.io/the-margin/api/health/senate-forecast.json),
[senate-money.json](https://ka82205.github.io/the-margin/api/health/senate-money.json),
[senate-after.json](https://ka82205.github.io/the-margin/api/health/senate-after.json) (`senate/health.py`). Each gives
`ok`, `last_run`, `last_success`, `overdue_after`, `failing_since` and `error`. Something needs a look when `ok` is false,
or when today is later than `overdue_after` (the job has stopped running). A failed Senate run is listed on GitHub with a
green check and a warning, not as failed, so the health file is the place to look. The site keeps the last good figures
meanwhile.

| `error` says | What it means | What to do |
|---|---|---|
| What was read does not look right | A Wikipedia page the forecast reads changed shape or was vandalized, and the run's checks stopped it | Usually passes when the page is put right. If it lasts, the reader in `senate/` needs to learn the new layout |
| What was computed does not look right | The forecast's own numbers failed a check before anything was written (`output_checks.py`): a chance outside 0 to 1, a margin past 100 points, a forecast outside its 80% interval, a total out of range or a distribution that does not add up. The error names the numbers | Not a source problem: something in the model or an input it accepted went wrong. The run's log on GitHub shows the inputs; the last good forecast stays meanwhile |
| Wikipedia could not be read; a page could not be read | Wikipedia did not answer, or a page moved | Nothing if it passes. If it lasts, check that the page named still exists |
| The FEC could not be reached; stopped answering; failed N of M calls | The FEC's API was down, or refused the key | Nothing if it passes. If it lasts, check the key at api.data.gov and save a new one as `FEC_API_KEY` |
| FEC_API_KEY is not set | The secret is missing | Save it under Settings, Secrets and variables, Actions |
| not added yet | Seven weeks after an election some of its results could not be read | The message says what is missing; each week's run tries again |
| The run was stopped before it finished | It ran past its time limit | If it lasts, the run's log on GitHub says where it stopped |

## The House jobs (The Margin)

| Job | Workflow | What it does | What starts it |
|---|---|---|---|
| The House forecast | `House forecast` (`house.yml`) | reads Wikipedia's overview of the election, takes the national mood from the Senate forecast and reruns the House forecast (`house/live.py`) | the end of each run of `Senate forecast` (so every hour, after the presidential and Senate runs), GitHub's schedule (minute 25), a run started by hand |
| After each election | `House after the election` (`house-after.yml`) | once an election's results have settled (seven weeks) and Wikipedia has every district's result, adds its districts to the training data, refits the model and remakes the back-tests (`house/after_election.py`, `house/fit.py`); does nothing between elections | the House forecast job, once its last run is a week old; GitHub's schedule (Mondays, 16:17 UTC); by hand |

**Each job's health**, read as the Senate's:
[house-forecast.json](https://ka82205.github.io/the-margin/api/health/house-forecast.json),
[house-after.json](https://ka82205.github.io/the-margin/api/health/house-after.json).

| `error` says | What it means | What to do |
|---|---|---|
| What was read does not look right | The overview page changed shape, lost districts or was vandalized, and the run's checks stopped it | Usually passes when the page is put right. If it lasts, the reader in `house/wiki_house.py` needs to learn the new layout |
| What was computed does not look right | The forecast's own numbers failed a check before anything was written (`output_checks.py`), as for the Senate | As for the Senate |
| The Senate forecast's national mood is from ... days old | The Senate forecast has not worked for more than three days | Fix the Senate job first (its health file says why); the House recovers with it |
| not added yet | Seven weeks after an election, Wikipedia still lacks some results (shares, a runoff, the final seat count) | The message lists what is missing; each week's run tries again. Wikipedia's overview usually fills in within a few weeks |

2026 is not in the House model's fit yet: on November 28, 2026, Wikipedia's overview had vote shares for 227 of the 417
contested districts. The after-election job adds it once the page is complete (no earlier than December 22). Until then the
Back-tests tab shows 2026 forecast from 2018-2024 and scored on the winners (`python house/after_election.py --year 2026
--pages FILE --test --save`, with the pages saved by `tools/fetch_house_pages.py` through the samples workflow).

## The governor jobs (The Margin)

| Job | Workflow | What it does | What starts it |
|---|---|---|---|
| The governor forecast | `Governor forecast` (`governor.yml`) | reads Wikipedia's overviews and race pages of every governor race through the next even-year election (the odd-year races before it included), takes the national mood from the Senate forecast and reruns the forecast (`governor/gov_live.py`) | the end of each run of `Senate forecast`, GitHub's schedule (minute 35), a run started by hand |
| After each year's races | `Governors after the election` (`governor-after.yml`) | once a year's results have settled (seven weeks) and Wikipedia has every race's result, adds the races and their polls to the training data, refits the model and remakes the back-tests (`governor/gov_after.py`, `governor/gov_fit.py`) | the governor forecast job, once its last run is a week old; GitHub's schedule (Mondays, 16:37 UTC); by hand |

**Each job's health**, read as the Senate's:
[governor-forecast.json](https://ka82205.github.io/the-margin/api/health/governor-forecast.json),
[governor-after.json](https://ka82205.github.io/the-margin/api/health/governor-after.json). The errors are the House's
(above): a page that changed shape stops the run and keeps the last forecast; a Senate forecast more than three days old
stops it too; "not added yet" lists what Wikipedia still lacks. The checks also need every one of the 50 states accounted
for: those with a race, and those whose last election (read from the overview of the year it was held) chose their
governor.

2026's 36 races pass every check already; the after-election job adds them, with their polls, once seven weeks have
passed (December 22). Until then the Back-tests tab shows 2026 forecast from 2006-2024 (`python governor/gov_after.py
--year 2026 --pages FILE --test --save`).

## Secrets

Four secrets, all optional, set under each repository's Settings, Secrets and variables, Actions. Never put one in a file,
a commit, a message or a chat. The outside clock's token (above) is not a secret of any repository: it lives only in the
scheduling service.

**`FRED_API_KEY`** (Misery and Momentum; Tipping Point if it has one). A free key from fred.stlouisfed.org, My Account, API
Keys. Without it FRED's download links do not answer GitHub's servers and the economic figures are not refreshed; the run
says so and ends as failed.

**`DISPATCH_TOKEN`** (Misery and Momentum and Tipping Point). Lets a site tell The Margin the moment it has published something
new, and wake it when it has gone quiet. It is saved in both repositories and both have used it: Fifty-Two Keys at 19:01 UTC
and Tipping Point at 21:48 UTC on November 25, 2026. It is a fine-grained token with no expiry, limited to `the-margin`,
Contents: Read and write.

If it is ever revoked the two sites carry on, their logs say "No DISPATCH_TOKEN secret" or warn that The Margin could not be
told, and The Margin finds their changes at its own next run. To replace it: GitHub, Settings, Developer settings,
Fine-grained tokens, Generate new token; Only select repositories, `the-margin`; Repository permissions, Contents: Read and
write; then save it as `DISPATCH_TOKEN` under Settings, Secrets and
variables, Actions in `tipping-point` and in `misery-and-momentum`, and delete the old token.

Without the token nothing breaks. The Margin's own scheduled run is the fallback.

**`FEC_API_KEY`** (The Margin). A free key from api.data.gov, for the money each Senate candidate has raised, shown on
the Senate tab and not used in the forecast. Without it the money job stops, its health file says `FEC_API_KEY is not
set`, and the Senate tab keeps the last totals.

**`BLS_API_KEY`** (Misery and Momentum). Not needed. The second-source check asks the Bureau of Labor Statistics without a key,
which allows a few requests a day from each address; GitHub's servers share addresses, so on some days the Bureau may
answer that the allowance is used up. Then a held figure simply stays held until the next run. A free key from
bls.gov/developers, saved under this name, removes that limit.

## When a run ends as failed

A failed run means "somebody should look", not "the site is down". The page always shows the last good figures.

| The log says | What it means | What to do |
|---|---|---|
| A figure was held back | A new figure was outside its believable range or jumped too far, and its own publisher did not confirm it. It was not used | The run has already asked the publisher (the Bureau of Labor Statistics, the Bureau of Economic Analysis, the Census Bureau, the Federal Reserve Board, the University of Michigan, the Energy Information Administration, the Department of Labor), and the line says what it answered; a real figure passes by itself once the publisher gives it. If the publisher could not be reached and the figure is real, start the workflow by hand with the series name in the `trust` box. If it is wrong, do nothing: the next good figure replaces it |
| Held: a key's evidence is late or in dispute | A key should have been callable by now and its evidence is missing, or an entry and the rule disagree | `KEYS.md` says what each key needs. The key keeps its chance and is never counted as no |
| Not read for N days | A source has not answered | Usually passes. If it lasts, check whether the source moved |
| A newer survey should be out and has not been read | The forecasters' survey was not reached, or its table changed shape | Find the line starting `The outlook:` in the log. If the table changed, `outlook.py` needs to learn the new layout; until then the older outlook is used and labelled with its date |
| Stale input (The Margin) | The Nowcast has not been read for a day, or the state polls for two | Check that Tipping Point's page is up; the last copy is used meanwhile |
| The page left in pipeline/inbox was not used (Tipping Point) | A Civiqs page uploaded by hand failed a check: not the tracker, older than the copy held, or figures too far from it | `pipeline/inbox/LAST.md` in `tipping-point` gives the reason. The copy held is unchanged. Save the page again and upload it again |
| Prediction markets: a provider was not read | One of Polymarket, Kalshi or Manifold did not answer | Nothing: the others are used, the last reading stays, and the forecast does not depend on any of them |
| The economic figures for the Research tab were not read (The Margin) | FRED or the Philadelphia Fed did not answer, or what they gave failed a check in `misery.py`: history cut short, a figure out of range, months missing, a revision or a jump too large, a change of units; for the forecasters' survey, a latest survey missing a figure the estimate needs, an older survey than the one held, or a published median that changed. What failed keeps what it had; the rest is kept | Nothing for a day or two: it is tried again on the next day's first run, and the forecast never uses these figures. The manifest says when they were last read and what failed (`research.economy`). If it lasts, the reason names the series or the survey and the check; a check that stops a real figure (a shock larger than April 2020's) is widened in `misery.SERIES`, and a new layout of the survey's workbook is taught to `misery.spf_parse` |
| Lichtman's ratings were not read from Wikipedia (The Margin) | The page did not answer, or its table of his predictions ("The Keys to the White House") changed shape, or a fully rated row disagrees with its own count of false keys | Nothing the forecast uses; the last reading stays and the Research tab says when it was read. If the table's columns changed, adjust `ratings` in `lichtman.py` (the tests read a cut of the real table, `tests/lichtman_table.html`) |
| The PollyVote's 2028 forecast was not read (The Margin) | Its table was there but not in the shape of its 2024 one (two candidates, shares adding to 100, electoral votes adding to no more than 538), or the site did not answer. "No 2028 forecast yet" with a 404 is the ordinary state until it publishes one | Nothing the forecast uses; the last reading stays. If it has published 2028 somewhere else, or in a new layout, point `POLLYVOTE_URL` at it or teach `pollyvote` in `update.py` the layout (the tests hold its 2024 table) |
| The special elections to the House were not read from Wikipedia (The Margin) | The list of special elections did not answer or changed shape (`specials.py`) | Nothing the forecast uses: the last reading stays on the Research tab and the next day's run tries again. A special's page whose results boxes cannot be read shows as left out, with its reason |
| The polls of the 2028 nomination races were not read from Wikipedia (The Margin) | A page of the 2028 national polls did not answer, or its tables changed shape so that no poll could be read (`frontrunners.py`: a table needs a column of poll sources, one of dates and at least three candidates) | Nothing the forecast uses: the last reading stays on the Research tab and the next day's run tries again. If the tables changed, teach `polls` in `frontrunners.py` the new layout (the tests hold a cut of the real pages, `tests/fixtures/primary_polls_2028.json`) |
| Of the polls on the issues, a source was not read (The Margin) | The page of monthly Strength In Numbers/Verasight reports or Gallup's trend page did not answer or changed shape, or a report's dates or answers did not make sense (`issues.py`) | Until July 30, 2028, nothing the forecast uses. After it, the forecast goes on with the polls held: those of the last 90 days, or else the last one up to a year old. The next day's run tries again, and after a week without a good look the day's first run is marked failed. If a report is laid out in a new way, teach `report` in `issues.py` (the tests hold each layout so far), or add its line to `data/issues/monthly.csv` by hand, with the report's id from its address: the next hourly check uses it |
| Graefe's Issues and Leaders forecast of 2028 was not read (The Margin) | Its table was there but not in the shape of its 2024 one, or the site did not answer. "There is no ... yet" with a 404 is the ordinary state until he publishes it, in 2024 in February | Nothing the forecast uses. If he has published it somewhere else, point `GRAEFE_URL` in `update.py` at it |
| The repository changed while this run was working | Two runs overlapped. The later one's result was dropped | Nothing: the next run starts from the new state |
| What was computed does not look right (The Margin) | The presidential forecast's own numbers failed a check before it was kept or published (`output_checks.py`): a chance outside 0 to 1, a state outside its 80% interval, electoral votes not adding to 538, a distribution that does not add up. The run is marked failed at once | The forecast in place is the last good one. The log names the numbers; it means a fault in the model or an input it accepted, not a source that stopped answering |

To run any site again by hand: its repository, Actions, the workflow, Run workflow. Ticking `check` makes the run behave as
the hourly one does (stop if nothing is new); leaving it unticked runs everything.

## What is done by hand

One thing, every few weeks, and it takes a minute; and in 2028, a few lines for two Research studies. Nothing else is typed
in on any of the three sites.

### Every few weeks: the Civiqs page

Tipping Point takes the gaps in approval between states from Civiqs's tracker. Civiqs's site refuses automatic reads and
offers no data service, and no other free source publishes the same measure for fifty states (Morning Consult's is monthly,
pools three months and keeps its data behind a paid plan; YouGov has no regular state series). So the page is saved by hand:

1. Open <https://civiqs.com/results/approve_president_trump_2025>, press Ctrl+U (Cmd+Option+U on a Mac) to see the
   page's source, and save it (Ctrl+S). The source carries the figures to two decimals; the page saved as shown is read
   too, in whole percentages.
2. Open [pipeline/inbox in tipping-point](https://github.com/KA82205/tipping-point/tree/main/pipeline/inbox), choose
   **Add file**, **Upload files**, drop the saved file in, **Commit changes**.

The commit starts a run. It reads the page, checks it, rewrites the copy and its date, empties the inbox, runs the models
again, publishes Tipping Point and tells The Margin, which makes a new forecast if the Nowcast moved. About three minutes
end to end. `pipeline/inbox/LAST.md` says what happened; a page that fails a check changes nothing and marks the run
failed. Nothing breaks if the copy grows old: the date of the figures is shown on Tipping Point's page and on ops.html,
which marks it once it is more than five weeks old.

### Once, in early 2028: the Primary Model's call

The Research tab's "Can the primaries and the economy call it together?" and Misery and Momentum's forecast (the same
call, since December 2026; the site was called Fifty-Two Keys until then, and its repository is now `misery-and-momentum`) need Helmut Norpoth's Primary Model forecast for 2028, which he publishes after the early primaries
(primarymodel.com). The operations check reads primarymodel.com daily from January 2028 and asks for it once it appears;
until it is entered the study says the model has made no call, and Misery and Momentum's call keeps following the economy. When it is
out, set the line `PRIMARY_MODEL_NEXT = {2028: None}` in both `the-margin/misery.py` and `misery-and-momentum/economy_rules.py`
to `True` if it favors the Republicans' nominee (the party in power) or `False` if it favors the Democrats', and commit
both. The next run of each site shows it. Nothing in The Margin's forecast depends on it.

### From the summer of 2028: polls of who is the stronger leader

The Research tab's estimate from issues and leaders leaves the leaders even until both parties have nominees and a poll
sets the two side by side. The monthly Strength In Numbers/Verasight poll is read for that question once the nominees are
known; no other source publishes such polls in a form a program can read. So when a poll asks which of the two would be the
better or the stronger leader, add a line to `the-margin/data/issues/leaders.csv` (the last day of interviews, the
pollster, the Democrat's percentage, the Republican's, the address it was published at) and commit it. The next day's run
uses the polls of the last 90 days. Without any, the estimate goes on with the issues alone and says so. Nothing in The
Margin's forecast depends on it: of Graefe's two questions the forecast reads only the one about the issues.

### Once, on November 1, 2028: Misery and Momentum's official call

At noon Eastern on Wednesday, November 1, 2028, a week before Election Day, Misery and Momentum's call becomes the official
2028 call: the first hourly update after that moment writes it to `misery-and-momentum/data/official_call_2028.json`, once,
and nothing changes it after. Nothing to do. If the file is still missing on November 2 the operations check raises an
ACTION; starting the update (or any run that reaches `forecast.py`) writes it.

### Exceptions, each of which announces itself

| What | How you will know | What to do |
|---|---|---|
| Two sources contradict each other on a nomination key (E04 to E07), or the nominee is replaced after a convention | Misery and Momentum's keys feed shows the key as held with the reason; from 2028 the run fails once a day while it lasts | Usually nothing: the next run looks again, and New Hampshire's own count settles a dispute about New Hampshire when its site answers. If it does not clear, put the figure in by hand with its source (`data/outlook.json` for E04, `data/nh_primaries.csv` for New Hampshire); the entry is compared with the sources. A source that has simply not been updated holds nothing |
| A large, real move in an economic series on a day its publisher cannot be reached | Misery and Momentum's run fails once a day and names the series | Usually nothing: the next run asks the publisher again. To let it in after a look, start the workflow by hand with the series in the `trust` box |
| The authors of Tipping Point's models publish a 2028 forecast | Tipping Point's run carries a warning naming the article; `docs/watch.json` lists it | `python pipeline/put_in.py`, as Tipping Point's readme says |
| A token lapses, or GitHub withdraws an API version | GitHub e-mails you; the scheduling service e-mails when its jobs fail | See "The outside clock" above |

The "Source samples" workflow in `the-margin` and the "Nomination sources check" workflow in `misery-and-momentum` are started by
hand and change nothing: the first fetches a sample from each outside source onto a side branch, the second prints what the
nomination reader makes of the live pages for 2016, 2020, 2024 and 2028. Use them if a source seems to have changed shape.

## The method is frozen

The published forecast is `model.SET` in `the-margin/model.py` with the approval allowance in `data/inputs.json`
(`approval_drift`, 15): the version approved on November 25 and 26, 2026, with no weight for Fifty-Two Keys or prediction
markets, and, from December 28, 2026, with which party people trust on the issues over the last hundred days
(`issues_weight`). It is not changed before the election except to fix a fault or on evidence written up in `STATUS.md`. `PREVIOUS`, `CANDIDATE`,
`HYBRID` and `STRUCTURAL` beside it are run on every forecast and written to the data file and the archive, never to the
page, so that they can be scored beside the official one afterwards.

If it has to be changed: change the code, add a line to `data/methods.json` saying what changed and why, run
`python backtest.py` (this rewrites `data/backtest.csv`, which `tests/test_model.py` guards), then `python checks.py`,
`python interval_study.py --quick`, `python market_study.py`, `python status.py` and `python update.py --force`. The archive keeps every earlier forecast as it was, the page marks the
day on its history chart, and the next check publishes a forecast whose reason reads "the method".

The keys' rules in `misery-and-momentum` are locked (`locked_keys.csv`, `tests/test_model.py`). Tipping Point's two models follow their
authors' published methods and are not adjusted.

## Checking that everything still works

    the-margin        python tests/test_monitor.py (the monitor, against simulated failures)
                      python -m pytest tests && node tests/test_page.js && node tests/browser_hover.js && node tests/browser_page.js
                      (the Senate, each on its own: python tests/test_senate_live.py, test_wiki_2028.py,
                      test_after_election.py, test_fec_live.py, test_senate_health.py; the House: python tests/test_house.py; the governors:
                      python tests/test_governor.py; the checks every forecast makes of its own numbers before it is
                      published: python tests/test_output_checks.py; the presidential page's "What changed": python
                      tests/test_changes.py and node tests/changed_cases.js; the primaries and economy study: python
                      tests/test_misery.py and node tests/misery_cases.js; the Research tab's PollyVote and stock market
                      studies, after python research.py and python make_page.py: node tests/browser_pollyvote.js and
                      node tests/browser_stocks.js; the special elections study: python tests/test_specials.py and, after
                      python make_page.py, node tests/browser_specials.js; the early leaders study: python
                      tests/test_frontrunners.py and, after python make_page.py, node tests/browser_frontrunners.js;
                      the issues and leaders study: python tests/test_issues.py and, after python make_page.py, node
                      tests/browser_issues.js)
                      (the studies: python interval_study.py, market_study.py, method_change.py, keys_study.py, state_trend_study.py)
    misery-and-momentum python -m pytest tests
    tipping-point     python pipeline/tests/test_runs.py && python pipeline/tests/test_civiqs.py

Each workflow runs its repository's tests before it reads anything, and stops if one fails.

Every forecast The Margin has kept is in `docs/archive/` with the versions of the other two sites it was made from; the
Nowcast file itself is in `docs/archive/upstream/`. Misery and Momentum keeps its runs in `archive/` and its calls in
`data/key_calls.csv`; Tipping Point keeps its runs in `docs/record/`. None of these is ever rewritten.
