# Equity tasks web app: one image, two stages (block 8 of the CA3 coding plan).
# 1. Node builds the Vue app.  2. Python runs FastAPI, which serves the API and the built app on one port.

FROM node:24-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TFG_DATABASE_URL=sqlite+aiosqlite:////data/tfg.db \
    TFG_SOLVER_WORKERS=4
WORKDIR /app/backend
COPY backend/requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY backend/ ./
COPY --from=frontend /app/frontend/dist /app/frontend/dist
VOLUME /data
EXPOSE 8000
# On every start: bring the database up to date, add the demo households only if TFG_DEMO=1 (docker-compose.yml
# sets it for trying the app; their accounts are public, so never on a real site), run the server.
ENV TFG_DEMO=0
CMD ["sh", "-c", "alembic upgrade head && if [ \"$TFG_DEMO\" = 1 ]; then python scripts/seed_demo.py; fi && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
