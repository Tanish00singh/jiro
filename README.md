# AI-Powered Jira Clone

[![CI Build Status](https://github.com/your-username/jira-clone/actions/workflows/test.yml/badge.svg)](#)

A modern, high-performance, and visually stunning Jira Clone featuring machine learning-assisted ticket prioritisation, semantic duplicate detection, and automated LLM-driven issue summarisation.

---

## Why this is different from Jira

1. **AI-Driven Prioritisation**: Automatically predicts ticket priority (LOW, MEDIUM, HIGH, CRITICAL) on creation with confidence scores using an integrated scikit-learn classifier.
2. **Duplicate Detection Warning**: Semantic analyzer flags potential duplicate tickets in the same project using TF-IDF and Cosine Similarity, warning developers before creating redundant tasks.
3. **Claude Issue Summariser**: Leverages Anthropic's Claude 3 API to dynamically compress lengthy descriptions and comment threads into concise, two-sentence summaries.
4. **Ultra-Premium Dark UI**: Built with custom HSL color systems, glassmorphism, micro-animations, and interactive drag-and-drop Kanban columns.

---

## Tech Stack

* **Backend**: FastAPI, SQLAlchemy 2.0 (Async), Alembic, Pydantic-Settings, SlowAPI (Rate Limiter)
* **Frontend**: React (Vite), Axios, Tailwind CSS v4, @hello-pangea/dnd, Recharts
* **Databases**: PostgreSQL (Main Data), Redis (Cache Layer)
* **AI/ML**: Scikit-Learn (Classification), Cosine Similarity, Anthropic Claude API
* **DevOps**: Docker, Docker Compose, GitHub Actions (CI)

---

## Architecture Diagram

```ascii
                  +----------------------------------+
                  |      Vite React Frontend         |
                  |  (Login, Kanban, Charts, Detail) |
                  +-----------------+----------------+
                                    | (Axios HTTPS)
                                    v
                  +-----------------+----------------+
                  |         FastAPI Backend          |
                  | (Auth, Routers, Logging, Rate)   |
                  +---+-------------+------------+---+
                      |             |            |
                      v             v            v
              +-------+------+  +---+---+   +----+----+
              |  PostgreSQL  |  | Redis |   |   ML    |
              | (Issue Data) |  | (Cache|   | Modules |
              +--------------+  +-------+   +----+----+
                                                 | (TF-IDF & Claude)
                                                 v
                                        +--------+-------+
                                        | Anthropic API  |
                                        | (Summariser)   |
                                        +----------------+
```

---

## Quick Start Setup

Start the entire application (Backend, Frontend, PostgreSQL, Redis) in three commands:

```bash
# 1. Copy the environment template
cp .env.example .env

# 2. Open .env and insert your ANTHROPIC_API_KEY (optional, fallback summary is automatic)

# 3. Spin up the full stack in Docker
docker compose up --build
```

* **Interactive Frontend**: [http://localhost:5173](http://localhost:5173)
* **Swagger OpenAPI Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
* **FastAPI Backend Health**: [http://localhost:8000/health](http://localhost:8000/health)

---

## Manual Execution (Local Dev)

If you wish to run the components manually without Docker Compose:

### 1. Start Database & Redis via Docker
```bash
docker compose up -d postgres
```
*(Ensure Docker Desktop is open and active)*

### 2. Backend setup
```bash
cd backend
python -m venv venv
venv\Scripts\activate   # Windows Powershell
pip install -r requirements.txt
python -m backend.ml.train  # Train priority classifier model

# Run migrations
alembic revision --autogenerate -m "initial tables"
alembic upgrade head

# Seed 50 issues
python -m seed

# Launch server
uvicorn main:app --reload --port 8000
```

### 3. Frontend setup
```bash
cd frontend
npm install
npm run dev
```

---

## Running Tests
Run backend integration and unit tests covering auth, projects, issues, and ML modules:
```bash
# Run pytest from backend directory
pytest -v
```

---

## Demo Video Placeholder
[![Watch the Demo](https://img.shields.io/badge/Demo_Video-Click_Here-blueviolet)](#)
