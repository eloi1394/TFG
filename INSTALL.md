# Installation and test guide

How to start the Equity tasks web app on your own computer and try it with ready-made demo households.
About 5 minutes with Docker. (For developers: [README.md](README.md).)

## 1. With Docker (recommended)

You only need [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows, macOS) or Docker
Engine with the Compose plugin (Linux). No Python or Node.

1. Get the code: `git clone https://github.com/eloi1394/TFG.git` and `cd TFG`, or unzip the delivered copy and
   open a terminal in its folder (the one with `docker-compose.yml`).
2. Start it:

   ```
   docker compose up --build
   ```

   The first time it builds the image (a few minutes). It's ready when the log shows
   `Uvicorn running on http://0.0.0.0:8000`.
3. Open http://localhost:8000 and log in with one of the demo accounts below.

To stop it, press Ctrl+C (or `docker compose down`). The data is kept in a Docker volume for the next start.

| To… | Run |
|---|---|
| Put the demo households back as they were at the start | `docker compose exec app python scripts/seed_demo.py --reset` (while it runs) |
| Delete everything, including accounts you created | `docker compose down -v` |
| Use another port, e.g. 8080 | change `"8000:8000"` to `"8080:8000"` in `docker-compose.yml` |
| Start without the demo households (your own household only) | `TFG_DEMO=0 docker compose up --build` (PowerShell: `$env:TFG_DEMO=0; docker compose up --build`) |

**Not for a public site as it is.** This setup uses a secret published in the repository and plain HTTP, and
creates demo accounts whose password is public. A real deployment sets `TFG_PRODUCTION=true`, its own
`TFG_SECRET` (32+ random characters) and `TFG_COOKIE_SECURE=true` behind HTTPS; the app refuses to start
otherwise, and the demo households can't be added there.

## 2. Demo accounts

Every demo account has the password **`demo-pass-123`**. It exists only for these demo households: don't use it
anywhere else. You can also sign up with any email and create your own household.

The demo weeks are dated from the day you start the app: the normal household has four closed weeks before
this one (for the history on Results) and its running week is this week.

| Household | Account | Role | What to try |
|---|---|---|---|
| **Normal week**: 3 people, 40 / 35 / 25 % | `ana@example.com` | admin | **Dashboard**: today's tasks, what's not done yet from earlier days, your progress and the household week (everyone's tasks, "Only me"); tick and untick yours. **Close week** from the bar at the top, then the results. **Results**: every closed week with its completion and whether the split held; open one for the drift from the agreed split and the missed tasks |
| | `ben@example.com`, `carla@example.com` | members | Tick your own tasks on the dashboard (not other people's). Members can't close the week or change tasks |
| **Overloaded week**: worked example 2 | `alex@example.com` | admin | **Plan → Generate plan**: Alex is away Monday to Wednesday, so Bo gets more than their free time on those days. The plan shows who is over and when, and **Confirm anyway** |
| | `bo@example.com` | member | See the plan before it's confirmed; set your free time |
| **Impossible week**: worked example 3 | `cris@example.com` | admin | **Plan → Generate plan**: no plan is possible, because the weekly shop is pinned to Dani on Saturday, when Dani isn't available. The screen says why and links to the task to fix it (e.g. allow Sunday too), then generate again |
| | `dani@example.com` | member | Change your free time for Saturday, then the admin generates again |

Try also: **Household** (rename, join code, roles, your colour, leave or delete), **Members & free time** (everyone's free time in one table, the split with its steppers) and
**Tasks** on the draft weeks (with the recommended tasks), and opening the app on a phone-sized window.

## 3. Without Docker

Needs Python 3.13 and Node 24 (other recent versions will probably work). Commands for Windows; on macOS or
Linux use `.venv/bin/` instead of `.venv/Scripts/`.

```
python -m venv .venv
.venv/Scripts/python -m pip install -r backend/requirements.lock
cd frontend
npm ci
npm run build
cd ../backend
../.venv/Scripts/alembic upgrade head
../.venv/Scripts/python scripts/seed_demo.py
../.venv/Scripts/python -m uvicorn app.main:app --port 8000
```

Then open http://localhost:8000. The database is the file `backend/dev.db`. To reset the demo households:
`../.venv/Scripts/python scripts/seed_demo.py --reset` (from `backend/`).

## 4. Running the tests

From `backend/`, with the setup of section 3:

```
../.venv/Scripts/python -m pytest
```

About 195 tests; each one uses its own empty temporary database. The browser scenario (a whole week with two
people in Chrome) is described in [README.md](README.md#browser-scenario).

## Troubleshooting

| Problem | Fix |
|---|---|
| `port is already allocated` / address in use | Something else uses port 8000: stop it, or change the port (table in section 1) |
| The page looks out of date after an update | Reload without the cache: Ctrl+Shift+R |
| "Generate plan" takes a few seconds | Normal: the planner searches for up to 10 seconds |
| A demo account says the password is wrong | Someone changed it or deleted the account: reset the demo households (section 1) |
