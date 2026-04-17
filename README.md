# CourtSync — FastAPI Stack (Python)

A full-stack badminton court booking platform, built as a **realistic buggy codebase** for students to learn by fixing. Same product as the MERN version, same database, same frontend — but the backend is **FastAPI + Beanie (MongoDB)** instead of Express + Mongoose.

Fork it, clone it, get it running, then pick up tickets one by one.

---

## What's inside

```
faststack/
├── courtsync-backend/          FastAPI + Beanie + Motor (MongoDB)
├── courtsync-frontend/         Next.js 16 (App Router) + Tailwind + Shadcn
└── docs/
    ├── API.md                  Full API reference — identical contract to MERN
    ├── FEATURES.md             Product features + user roles + main flows
    ├── ARCHITECTURE.md         FastAPI-specific code organization + patterns
    └── SEED_DATA.md            Seed accounts + sample data overview
```

---

## The stack

| Layer | Choice | Why |
|---|---|---|
| **Database** | MongoDB Atlas | Free tier, managed, shared with MERN stack |
| **Cache / Locks** | Upstash Redis | Optional — distributed slot locks, rate limits |
| **Backend** | FastAPI + Python 3.11+ | Async, type-safe, fastest-growing Python web framework |
| **ODM** | Beanie (Pydantic-based) | Async MongoDB documents with Pydantic validation |
| **Frontend** | Next.js 16 (App Router) | Identical to the MERN frontend — swap backends via env var |
| **Styling** | Tailwind + Shadcn UI | Dark premium theme, copy-paste from MERN |
| **Auth** | python-jose (JWT) + passlib[bcrypt] | Standard pattern |

---

## Prerequisites

- **Python 3.11+** — [python.org](https://www.python.org/downloads/) or [pyenv](https://github.com/pyenv/pyenv)
- **Node.js 20+** (for the frontend)
- **A MongoDB Atlas account** (free M0 cluster is enough) — [sign up](https://www.mongodb.com/cloud/atlas/register)
- **Git**

Recommended:
- **VS Code** with the Python + Pylance extensions
- **MongoDB Compass** for poking around the DB
- Chrome or Firefox with React DevTools

---

## First-time setup

### 1. Clone the repo

```bash
git clone <your-fork-url> faststack
cd faststack
```

### 2. Spin up MongoDB Atlas

Same instructions as the MERN stack — see `docs/SEED_DATA.md`. You can even point this backend at the same cluster as MERN — the collection shapes are identical.

### 3. Backend setup

```bash
cd courtsync-backend

# Create a virtual environment (optional but recommended)
python -m venv .venv
source .venv/bin/activate  # or `.\.venv\Scripts\activate` on Windows

# Install dependencies
pip install -r requirements.txt

# Copy env template
cp .env.example .env
```

Open `.env` and fill in at minimum:

```ini
MONGODB_URI=mongodb+srv://<user>:<pass>@<cluster>.mongodb.net/courtsync
JWT_SECRET=courtsync-dev-secret-change-me
FRONTEND_URL=http://localhost:3000
PORT=5000
```

Redis is optional — if you leave `REDIS_URL` blank, the backend logs a warning and continues.

Seed + run:

```bash
python -m src.seed               # populates sample data
uvicorn src.main:app --reload --port 5000
```

You should see:
```
INFO:     Uvicorn running on http://0.0.0.0:5000
🏸 CourtSync API ready
```

### 4. Frontend setup

In a new terminal:

```bash
cd courtsync-frontend
cp .env.example .env.local
```

Open `.env.local`:

```ini
NEXT_PUBLIC_API_URL=http://localhost:5000/api
```

Install and run:

```bash
npm install
npm run dev     # starts on port 3000
```

Open [http://localhost:3000](http://localhost:3000).

### 5. Log in with seeded accounts

Same accounts as the MERN stack:

| Role | Email | Password |
|---|---|---|
| Admin | `admin@courtsync.com` | `admin123` |
| Owner | `owner1@courtsync.com` | `owner123` |
| Player | `player1@courtsync.com` | `player123` |

---

## How to work on a ticket

Each ticket is a self-contained issue describing a bug, missing feature, or refactor. Your instructor / the DevLicense preview tool hands you tickets one at a time.

Typical workflow:

1. **Read the whole ticket first.**
2. **Reproduce the bug** before you touch any code
3. **Branch:** `git checkout -b fix/BE-04-slot-generator`
4. **Fix.** Stick to the files listed in `affectedFiles`
5. **Verify against the acceptance criteria**
6. **Commit with the ticket ID**
7. **Push + open a PR** with the ticket ID in the title

---

## Useful commands

### Backend

```bash
uvicorn src.main:app --reload --port 5000   # dev with auto-reload
uvicorn src.main:app --port 5000             # prod-style, no reload
python -m src.seed                            # wipe + reseed
python -m pytest                              # tests (if you add them)
python -m mypy src/                           # type check (if you install mypy)
```

### Frontend

```bash
npm run dev         # Turbopack dev server on :3000
npm run build       # production build
npm start           # serve the production build
npm run lint        # eslint
```

---

## Troubleshooting

<details>
<summary><strong>Backend won't connect to Mongo</strong></summary>

- Check `MONGODB_URI` in `.env` — it must include the database name at the end (`/courtsync`)
- Atlas Network Access — your current IP must be allowlisted
- Double-check the user password isn't escaped wrong (special chars need URL-encoding)
</details>

<details>
<summary><strong>ImportError on startup</strong></summary>

- Make sure your virtualenv is activated
- Re-run `pip install -r requirements.txt`
- Check Python version: `python --version` should be 3.11 or higher
</details>

<details>
<summary><strong>Seed fails with duplicate key errors</strong></summary>

The seed wipes existing collections first. If it still fails, manually drop the database via Atlas UI or Compass and re-run `python -m src.seed`.
</details>

<details>
<summary><strong>Frontend shows "Network Error" on every request</strong></summary>

- Backend must be running on port 5000
- `NEXT_PUBLIC_API_URL` in `.env.local` must point at it
- Browser devtools → Network tab → check if the request is going to the right URL and CORS is passing
</details>

<details>
<summary><strong>Port already in use</strong></summary>

Kill the stale process. On Windows: `netstat -ano | findstr :5000` → `taskkill /PID <pid> /F`. On Mac/Linux: `lsof -i :5000` → `kill -9 <pid>`.
</details>

---

## Docs

- **[docs/API.md](docs/API.md)** — All REST endpoints grouped by resource, with auth requirements (identical contract to MERN — same paths, same response shapes)
- **[docs/FEATURES.md](docs/FEATURES.md)** — What the app does, from a user perspective
- **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** — FastAPI-specific code organization, patterns, gotchas
- **[docs/SEED_DATA.md](docs/SEED_DATA.md)** — Seed accounts, sample data sizes, quick reference

---

## Why FastAPI?

This stack is for students who want to learn Python web development with modern async patterns. FastAPI is:

- **Fastest-growing Python web framework** — most job listings in 2024-2025 beyond Django
- **Type-safe** via Pydantic — catches contract mismatches at the boundary
- **Async by default** — every handler is `async def`, fits MongoDB's async Motor driver naturally
- **OpenAPI built-in** — `http://localhost:5000/docs` gives you interactive API docs for free

If you've done the MERN version already, you'll find this stack is **conceptually identical** (same routes, same DB, same frontend) but **syntactically different**. Great way to see two industry stacks side-by-side.

---

## A note on "bugs"

Some things in this codebase are intentionally broken or incomplete. Don't fix bugs you weren't assigned — other students are working on them. Stay inside your ticket's scope. If you spot something that looks weird outside your scope, note it and move on.

Happy shipping. 🏸🐍
