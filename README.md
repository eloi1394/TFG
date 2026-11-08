# Equity tasks web app

A web application that gives a household a weekly plan of its chores, split the way its members agreed.
Final degree project (TFG), UOC.

| Folder | What it is |
|---|---|
| `backend/` | FastAPI API, SQLAlchemy models, Alembic migrations, tests |
| `frontend/` | Vue 3 + Vuetify application |
| `spikes/` | Throwaway experiments: CP-SAT spike, worked examples, browser test of the prototype |

## Run the app

From this folder, the first time:

```
python -m venv .venv
.venv/Scripts/python -m pip install -r backend/requirements.txt
cd frontend && npm install && npm run build && cd ..
cd backend && ../.venv/Scripts/alembic upgrade head
```

Then, from `backend/`:

```
../.venv/Scripts/python -m uvicorn app.main:app --port 8000
```

App: http://127.0.0.1:8000 · API docs: http://127.0.0.1:8000/api/docs

For frontend work with live reload, also run `npm run dev` in `frontend/` and open http://localhost:5173.

## Tests

From `backend/`: `../.venv/Scripts/python -m pytest`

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
