# RegTrace

Finds the commit that broke your tests, and explains the bug in plain English with an AI that runs on your own computer.

![The RegTrace login page, which shows what the system does](docs/images/login.webp)

RegTrace watches a GitHub repository. When a test that used to pass starts failing, it:

1. runs the tests offline in a Docker sandbox, so the code never reaches the internet or an online AI
2. tells real failures apart from flaky tests and environment changes
3. finds the commit that broke the test with `git bisect`
4. explains the cause with a local AI (Qwen2.5-Coder 1.5B through Ollama) and checks that answer
5. sends one Discord message to the author of the commit
6. keeps every case on the website, and marks it fixed when the test passes again

## Screens

**Regression cases:** every broken test, who broke it and whether it is fixed.

![The list of regression cases](docs/images/cases.webp)

| Case detail | Dashboard |
| --- | --- |
| ![A case with the guilty commit and the AI explanation](docs/images/case.webp) | ![The dashboard with bug types and errors per week](docs/images/dashboard.webp) |

## Results

Tested on 12 planted bugs: 10 real ones, 1 flaky test and 1 environment change.

| Measure | Result |
| --- | --- |
| Real failures told apart from flaky and environment ones | 12 of 12 |
| Right guilty commit and author | 10 of 10 |
| Right bug type | 9 of 10 |
| AI explanation fully right | 7 of 10 |
| Time from the failing commit to the explanation | about 24 seconds |

The commit always comes from really running the tests, never from the AI. Every AI answer is checked by normal code before it is shown. Every bug is listed in [docs/RESULTS.md](docs/RESULTS.md).

## Built with

Python, FastAPI, PostgreSQL, SQLAlchemy, Docker, Ollama, Bootstrap and Chart.js.

## Run it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop) and, for the AI explanations, [Ollama](https://ollama.com).

1. Get the AI model (about 1 GB). Without it, cases show the facts only.

   ```
   ollama pull qwen2.5-coder:1.5b
   ```

2. Copy `.env.example` to a new file named `.env`. Choose your own `POSTGRES_PASSWORD`, and set `SECRET_KEY` to any long random text.
3. Start everything:

   ```
   docker compose up --build
   ```

4. Fill the screens with sample data, in a second terminal:

   ```
   docker compose exec web python -m regtrace.seed
   ```

5. Open http://localhost:8000/dev/login and sign in as `ali` (team leader) or `mei` (member).

The development sign-in works only while `DEV_LOGIN=true` in `.env`. To sign in with GitHub and watch a real repository, register your own GitHub App with read-only access and fill in its values in `.env`.

## Use the system

1. **Install the GitHub App.** The repository owner installs your GitHub App on the repository
   (read-only: it can read the code, never change it). Private repositories cannot be read without it.
2. **Connect Repository.** Type the repository as `owner/name` and the branch to watch (usually `main`). You become
   the team leader. Everyone who has commits on that branch is added as a member. Connect it again later to add
   people who made their first commit since then, or to change the branch.
3. **My Profile.** Every member adds the email(s) they commit with and their Discord user ID, so a case can name
   them and the Discord message can mention them.
4. **Team Settings** (leader). Save the Discord webhook link (stored encrypted) and press **Send test message**.
5. **Push.** The watcher checks the watched branch every 60 seconds. A new commit is tested, and when a test that
   passed before now fails, a case opens: triage, bisect, AI explanation, Discord message. Only the watched branch
   counts: a push to another branch opens nothing until it is merged.

The 8 screens:

| Screen | What it is for |
| --- | --- |
| Login | Sign in with GitHub |
| Connect Repository | Add a repository to watch, change its branch, or remove it from RegTrace (leader only; nothing changes on GitHub) |
| Team Settings | Discord webhook, mentions on or off, test message, remove members |
| My Profile | Commit emails and Discord user ID |
| Report Regression | Report a failing test by hand, for example one that was already failing before the repository was connected |
| Regression Cases | All cases of the repository picked in the left list, with Open / Fixed / Closed tabs, search, filters and pages of 10 |
| Case Detail | The guilty commit, the AI explanation and how sure it is, every step of the search, Correct Bug Type |
| Dashboard | My errors and Team errors, with charts |

Good to know:

- **One copy per team.** Each laptop that runs RegTrace has its own database and watcher. Run it on one
  host machine; teammates just push to GitHub from anywhere.
- **Past cases.** When a repository is connected, the worker tests its last 50 commits (`HISTORY_COMMITS`) and
  opens the cases from before. This takes a few minutes, and new pushes wait until it is done. No Discord
  messages are sent for these old cases. Cases are numbered by date in each repository: case 1 is the oldest.
- **Evidence levels.** "Facts only": the AI answer failed a check and is not shown. "Unverified": the AI answer
  passed the checks. "Verified": putting back the old lines of the function the AI blamed makes the test pass.
- **Only the repository picked in the left list** is shown on every screen. Pick another one there.

## Run the tests

```
pip install -r requirements.txt
python -m pytest
```

Most tests use a temporary SQLite database. Tests that need Docker or `git` are skipped when those are missing.

## The planted-bug project and results

`planted/` builds **library-app**, a small project with known bugs (10 real bugs, 1 flaky test, 1 environment
change, 1 commit the bisector must skip), and its answer sheet:

```
python -m planted.build              build ../library-app next to this project
python -m planted.build --check      build, then prove every planted bug
python -m planted.score_bisect       triage and bisect every bug, write docs/BISECT_RESULTS.md (needs Docker)
python -m planted.score_ai           AI explanation for every bug, write docs/AI_RESULTS.md (needs Docker and Ollama)
python -m planted.results_sheet      join both into docs/RESULTS.md
```

The scripts write their reports to `docs/`. The results are in [docs/RESULTS.md](docs/RESULTS.md).

## How the code is organised

```
regtrace/
  config.py          settings read from .env
  db.py              database connection
  models.py          the tables
  states.py          case states, job states, bug types
  github_app.py      talking to GitHub as our read-only GitHub App
  secret_box.py      encrypts the Discord webhook links in the database
  watcher.py         checks GitHub for new pushes every 60 seconds
  worker.py          takes jobs and moves cases through the 8 steps
  seed.py            sample data for the screens
  pipeline/
    types.py         data passed between steps
    runner.py        1. run tests offline in Docker
    triage.py        2. real, flaky or environment changed
    bisector.py      3. git bisect to find the guilty commit
    context.py       4. collect evidence for the AI
    rules.py         5. bug-type rules
    explainer.py     6. local AI explanation via Ollama
    verifier.py      7. check the AI answer
    hunk_undo.py     7b. "verified": undo the blamed function and run the test again
    notifier.py      8. Discord message
    fixer.py         mark cases fixed
  web/
    app.py           the website
    routes_*.py      the screens (auth, team, report, cases)
    case_steps.py    each step of a case in plain English (Case Detail)
    case_status.py   open, fixed or closed, used by every screen
    dashboard.py     the numbers on the Dashboard
    past_cases.py    loading cases from past commits
    report_check.py  checks on the Report Regression form
    repo_removal.py  removing a repository from RegTrace
    local_time.py    times shown in Malaysia time (stored in UTC)
    templates/       the 8 screens + base layout
    static/          styles, scripts, and Bootstrap and Chart.js saved locally (works offline)
migrations/          Alembic table changes
sandbox/             image for running student tests
prompts/             AI prompts (explain_v2.txt is the one in use)
planted/             builds library-app, the project with planted bugs, and scores the results
docs/                table diagram, results
tests/               automatic tests
```

The tables and how they link are drawn in [docs/ERD.md](docs/ERD.md).

## About

Built from September to December 2026 at UCSI University, by a team of five. My part was the Discord message, tracking when a bug is fixed, and the planted bugs. I also worked on the case list, the case page, dark mode, and loading cases from past commits.
