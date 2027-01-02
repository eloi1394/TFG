# Equity tasks web app

A web application that gives a household a weekly plan of its chores, split the way its members agreed.
Final degree project (TFG), UOC.

This file is for developers: how to run, test and find your way in the code. To just try the app (Docker,
demo accounts), see [INSTALL.md](INSTALL.md).

## Structure

| Folder | What it is |
|---|---|
| `backend/app/routers/` | FastAPI endpoints: `households.py`, `weeks.py` (week, availability, plan, confirm, tick, close, results), `tasks.py` |
| `backend/app/services/` | The rules: one module per area (households, weeks, availability, tasks, planning, running). Routers only call these |
| `backend/app/solver/` | The CP-SAT planner. Plain Python data in and out (`data.py`), no FastAPI or SQLAlchemy imports |
| `backend/app/models.py`, `schemas.py` | SQLAlchemy tables, and the request / response shapes of the API |
| `backend/app/errors.py` | Errors the API returns as `{"detail": CODE}`: 403 forbidden, 404 not found, 409 rule broken |
| `backend/migrations/` | Alembic migrations |
| `backend/scripts/seed_demo.py` | Demo households and accounts (see [INSTALL.md](INSTALL.md)); `--reset` puts them back |
| `Dockerfile`, `docker-compose.yml` | One image: Node builds the frontend, Python serves it and the API |
| `backend/tests/` | pytest tests (see below) |
| `frontend/src/` | Vue 3 + Vuetify app: `views/` (one per page), `components/` (`ui/`: shared building blocks), `stores/` (Pinia), `theme.js` (colours and fonts), `navigation.js` (the menu), `router.js`, `api.js` |
| `frontend/tests/` | Vitest tests of the theme and the shared components |
| `e2e/` | Browser scenario: two people run a whole week in Chrome |
| `spikes/` | Throwaway experiments: CP-SAT spike, worked examples, browser test of the prototype |

The backend serves the built frontend (`frontend/dist/`) and the API under `/api` from the same port, so the
login cookie works without CORS.

## Run the app

From this folder, the first time:

```
python -m venv .venv
.venv/Scripts/python -m pip install -r backend/requirements.lock
cd frontend && npm install && npm run build && cd ..
cd backend && ../.venv/Scripts/alembic upgrade head
```

`backend/requirements.txt` lists the direct dependencies; `backend/requirements.lock` pins every package to the
version the tests passed with.

Then, from `backend/`:

```
../.venv/Scripts/python -m uvicorn app.main:app --port 8000
```

App: http://127.0.0.1:8000 · API docs: http://127.0.0.1:8000/api/docs

For frontend work with live reload, also run `npm run dev` in `frontend/` and open http://localhost:5173.

## API overview

All under `/api`. Everything except login and sign-up needs the login cookie; another household's data answers
404, as if it didn't exist.

| Area | Endpoints | Who |
|---|---|---|
| Account | `POST /auth/register`, `POST /auth/cookie/login`, `POST /auth/cookie/logout`, `GET/PATCH /users/me` | anyone / self |
| Household | `GET /households/me`, `POST /households`, `POST /households/join`, `PUT /households/me/color` (own colour), `POST /households/me/leave` | members |
| | `PATCH /households/me` (rename), `DELETE /households/me` (with its name), `POST /households/me/join-code` (new code), `PATCH/DELETE /households/me/members/{user_id}` (role / remove), `PUT /households/me/split` | admins |
| Recommended tasks | `GET /task-templates` | members |
| Weeks | `GET /weeks`, `GET /weeks/current` (the week in course), `GET /weeks/{id}`, `GET /weeks/{id}/setup`, `GET /weeks/history` (past weeks and streaks) | members |
| | `POST /weeks` (start the next week, also while one runs; `this_week` for the week under way) | admins |
| Free time | `GET /weeks/{id}/availability` (everyone's) | members |
| | `GET/PUT /weeks/{id}/availability/me` | each member, own only |
| Tasks | `GET /weeks/{id}/tasks` | members |
| | `POST /weeks/{id}/tasks`, `PUT/DELETE /weeks/{id}/tasks/{task_id}` | admins, draft week |
| Plan | `GET /weeks/{id}/plan` | members |
| | `POST /weeks/{id}/plan` (generate), `POST /weeks/{id}/confirm` (with the plan's `revision`) | admins, draft week |
| Running | `PUT /weeks/{id}/assignments/{assignment_id}` (tick) | the assigned member, confirmed week |
| | `POST /weeks/{id}/close` | admins, confirmed week |
| | `GET /weeks/{id}/results` | members |

A week goes draft → confirmed → closed. Any change to a draft week discards its plan; a confirmed week only
changes by ticking; a closed week never changes. A household has at most one week being prepared; the next week
can be prepared, and confirmed, while the current one runs (`GET /weeks/current` is the earliest open week).

## Tests

From `backend/`: `../.venv/Scripts/python -m pytest` (about 200 tests, under 3 minutes; the solver runs with 2
workers in tests, `TFG_SOLVER_WORKERS`).

| File | What it checks |
|---|---|
| `test_solver_rules.py`, `test_solver_worked_examples.py` | The planner on its own: shares, overload, infeasibility, the CA2 worked examples |
| `test_foundations.py`, `test_auth_household.py`, `test_household_settings.py`, `test_weeks_availability.py`, `test_tasks.py` | Each API area |
| `test_planning.py`, `test_confirm.py`, `test_running.py` | Generate, confirm, tick, close, results |
| `test_task_templates.py` | The recommended tasks: every catalogue entry is a valid task; the worked-example tasks keep their CA2 values; one added through the API |
| `test_outdated_plans.py` | R1: simultaneous generate, edits and confirm never save or confirm an outdated plan |
| `test_production_settings.py` | A production site needs its own secret and a secure cookie |
| `test_household_page.py` | The household page: rename, a new join code, colours, leaving (the split, the week being prepared, a confirmed week), removing a member and deleting |
| `test_history.py` | Past weeks (US26): the history list and the streaks, with real weeks and by hand |
| `test_rules.py` | The rules of CA2 section 2.3.4: which test checks each one (and the tests no other file has) |
| `test_seed_demo.py` | The demo data: runs twice without errors; each demo week gives its expected outcome |
| `test_permissions.py` | Every endpoint against: not logged in, no household, non-admin, another household. Fails if a new endpoint isn't added to the sweep |

### Frontend tests

From `frontend/`: `npm test` (Vitest with Vue Test Utils, about 180 tests in seconds).

| File | What it checks |
|---|---|
| `tests/theme.spec.js` | Every colour pair of `src/theme.js` used for text reaches 4.5:1 (shapes 3:1): NF4 |
| `tests/components.spec.js` | The shared components of `src/components/ui/`: text, screen reader labels, events |
| `tests/router.spec.js` | Every page, the redirects of the routes before U1, the menu entries, who may open what |
| `tests/dashboard.spec.js` | The dashboard's groups (today, not done yet, later) before, during and after the week; ticking; the household week and its filter |
| `tests/household.spec.js` | Household page: badge, members, join code and options by role, rename, colour, leaving |
| `tests/members.spec.js` | Members & free time: the week's table (my row editable, the others read-only, the missing ones marked), the share steppers |
| `tests/plan.spec.js` | Plan page: overload and share texts, the planner's status, progress, the donut, the summary before generating |
| `tests/tasks.spec.js` | Tasks page: the table and total, the recommended tasks, the starter on a first week only (admins) |
| `tests/history.spec.js` | Results: the list of closed weeks, the streaks, the trend bars and their table for screen readers |
| `tests/weekBar.spec.js` | The week bar in every state for an admin and a member, with one or two open weeks; its start and close dialogs |

### Browser scenario

`e2e/week_scenario.py` runs one week in Chrome with two people: sign-up, household, split, tasks, free time, an
impossible plan and its quick fix, an overloaded plan confirmed anyway, ticking, planning the next week while
this one runs, closing, results. Then every page again at phone (390 px) and tablet (768 px) width. It fails on
any browser console error, on any serious or critical accessibility issue that axe-core finds (WCAG 2.1 A and AA,
checked at every screenshot), on a page that scrolls sideways, and if the skip link isn't the first Tab stop.
It needs Chrome installed, Playwright (`pip install -r e2e/requirements.txt`) and `npm install` in `frontend/`
(axe-core is a development dependency there).
Run it against a throwaway database, never `dev.db`:

```
cd backend
set TFG_DATABASE_URL=sqlite+aiosqlite:///scenario.db
../.venv/Scripts/alembic upgrade head
../.venv/Scripts/python -m uvicorn app.main:app --port 8001
# in another terminal, from this folder:
.venv/Scripts/python e2e/week_scenario.py http://127.0.0.1:8001
```

Screenshots of each step go to `e2e/out/` (not in git).

## Spikes

From this folder:

- `.venv/Scripts/python spikes/cpsat_spike.py`: solver timing on mock households
- `.venv/Scripts/python spikes/worked_examples.py`: the feasible, overloaded and infeasible examples

## Settings

No setup is needed to run it locally: every setting has a development default.
Override them with environment variables. A real deployment must set at least `TFG_SECRET` and `TFG_COOKIE_SECURE`.

| Variable | Default | Purpose |
|---|---|---|
| `TFG_SECRET` | development-only value | Signs the login tokens. Must be long and random in production |
| `TFG_COOKIE_SECURE` | `false` | Set to `true` when served over HTTPS |
| `TFG_DATABASE_URL` | SQLite file `backend/dev.db` | Database connection |
| `TFG_SOLVER_WORKERS` | `8` | CP-SAT search workers |
