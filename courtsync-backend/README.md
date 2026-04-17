# CourtSync FastAPI Backend

Python/FastAPI port of the CourtSync court-booking API. Drop-in replacement for
the Express backend in `merstack/courtsync-backend/` — same routes, same
response shapes, same port (5000), so the frontend works unchanged.

This is a **learning product**. It ships with ~25 intentionally injected bugs
that map to tickets `BE-01` through `BE-25`. Fork it, fix the tickets, learn
FastAPI.

## Stack

- FastAPI 0.115+
- Motor (async MongoDB driver)
- Beanie (Pydantic-based ODM — replaces Mongoose)
- python-jose for JWT, passlib[bcrypt] for password hashing
- Pydantic v2 + pydantic-settings

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate              # Windows
# source .venv/bin/activate         # macOS/Linux

pip install -r requirements.txt

cp .env.example .env
# edit .env — set MONGODB_URI and JWT_SECRET

python -m src.seed                  # seed database

uvicorn src.main:app --reload --port 5000
```

Open http://localhost:5000/docs for the auto-generated OpenAPI docs.

## Test credentials (after seeding)

| Role   | Email                     | Password   |
|--------|---------------------------|------------|
| Admin  | admin@courtsync.com       | admin123   |
| Owner  | owner1@courtsync.com      | owner123   |
| Player | player1@courtsync.com     | player123  |

## Docs

See the shared docs for the API contract and architecture patterns:

- `../../merstack/docs/API.md`
- `../../merstack/docs/ARCHITECTURE.md`

## Running one ticket

Pick a ticket (e.g. BE-01), read `tickets/mern-stack/backend/BE-01/ticket.json`,
find the bug in this code, write a fix, verify with the acceptance criteria.
