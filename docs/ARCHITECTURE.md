# Architecture — FastAPI Stack

A quick map of how the Python code is organized and the patterns you'll see. This document is the FastAPI counterpart to the MERN stack's `ARCHITECTURE.md`.

---

## Top-level structure

```
faststack/
├── courtsync-backend/              FastAPI API (Python 3.11+)
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── .env.example
│   └── src/
│       ├── main.py                 # Entry: FastAPI app, lifespan, CORS, routers
│       ├── config/
│       │   ├── settings.py         # pydantic-settings (env loader)
│       │   ├── db.py               # Motor client + init_beanie
│       │   └── redis.py            # Optional async Redis client
│       ├── models/                 # Beanie Documents (11 files)
│       ├── schemas/                # Pydantic request/response models
│       ├── routes/                 # FastAPI APIRouters (16 files)
│       ├── dependencies/
│       │   └── auth.py             # get_current_user, require_role
│       ├── middleware/
│       │   └── error_handler.py    # Global exception handler
│       ├── utils/                  # pricing, slots, hmac, send_email
│       └── seed.py                 # Run: python -m src.seed
│
├── courtsync-frontend/             Next.js 16 — IDENTICAL to merstack/courtsync-frontend/
│   └── src/                        (see merstack/docs/ARCHITECTURE.md frontend section)
│
└── docs/                           Documentation (this folder)
```

---

## Backend

### Request lifecycle

```
Request → CORS middleware → body parse (FastAPI) →
  APIRouter (e.g. venue.py) →
    get_current_user dependency (if protected) →
    require_role dependency (if role-gated) →
    handler (async) →
      Beanie operations against MongoDB →
      optional Redis for locks/cache →
    return {"success": True, "data": ...} →
  FastAPI serializes via response_model → JSON response →
  global exception handler (on raise) → {"success": False, "message": ...}
```

### Models (11 total)

Located in `src/models/`. Each file defines one Beanie `Document` class:

| Model | Purpose | Collection |
|---|---|---|
| `user.py` | Auth subject — players, owners, admins | `users` |
| `venue.py` | A facility with one or more courts | `venues` |
| `court.py` | A bookable court at a venue | `courts` |
| `slot.py` | A specific time slot on a specific court on a specific date | `slots` |
| `booking.py` | A player's reservation of a slot | `bookings` |
| `payment.py` | A payment record tied to a booking | `payments` |
| `split_payment.py` | Multi-payer booking | `splitpayments` |
| `review.py` | Venue review by a player | `reviews` |
| `notification.py` | In-app notification for a user | `notifications` |
| `mock_email.py` | "Sent" emails stored for dev inspection | `mockemails` |
| `holiday.py` | Holiday calendar entries used by dynamic pricing | `holidays` |

### Why Beanie (vs raw Motor or PyMongo)?

- **Pydantic-native** — DB documents are Pydantic models, so validation is free
- **Async** — all ops return awaitables, pairs with FastAPI's async handlers
- **Schema-as-class** — feels like Mongoose/Django models, easy mental model for students coming from those

Example:

```python
from beanie import Document, Indexed
from pydantic import EmailStr, Field

class User(Document):
    name: str
    email: EmailStr                    # NOTE: no unique index here by default — see BE-01
    password: str                      # Plaintext by default — see BE-01
    role: str = "player"
    avatar: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "users"                 # collection name
        # indexes = [IndexModel([("email", 1)], unique=True)]  # <-- missing on purpose
```

### Route organization

One router file per resource, mounted in `main.py`:

```python
# main.py
from src.routes import auth, venue, slot, booking, ...

app.include_router(auth.router,    prefix="/api/auth",    tags=["auth"])
app.include_router(venue.router,   prefix="/api/venues",  tags=["venues"])
app.include_router(booking.router, prefix="/api/bookings", tags=["bookings"])
# ... 16 routers total
```

Each route file is an `APIRouter`:

```python
# routes/venue.py
from fastapi import APIRouter, Depends, HTTPException
from src.dependencies.auth import get_current_user, require_role

router = APIRouter()

@router.get("/")
async def list_venues(city: str | None = None):
    filter_dict = {}
    # BUG: BE-05 — hardcoded to Mumbai, ignores query param
    filter_dict["address.city"] = "Mumbai"
    return {"success": True, "data": {"venues": await Venue.find(filter_dict).to_list()}}

@router.post("/", status_code=201)
async def create_venue(
    data: CreateVenueSchema,
    user=Depends(get_current_user),
    # BUG: BE-02 — missing role guard, players can create venues
):
    ...
```

### Auth dependencies

FastAPI uses **dependency injection** in place of Express middleware. `dependencies/auth.py` exports:

```python
# dependencies/auth.py
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")

async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    """Verifies JWT, returns the User document. Use on any protected route."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        user_id = payload.get("sub")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = await User.get(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

def require_role(*allowed_roles: str):
    """Factory: returns a dependency that requires user.role to match one of the allowed roles."""
    async def checker(user: User = Depends(get_current_user)):
        if user.role not in allowed_roles:
            raise HTTPException(status_code=403, detail="Forbidden")
        return user
    return checker
```

Usage:

```python
@router.post("/venues")
async def create_venue(
    data: CreateVenueSchema,
    user: User = Depends(require_role("owner", "admin"))  # Only owners/admins
):
    ...
```

### Error handling

All handlers raise `HTTPException` for expected errors (400/401/403/404). A global handler formats the response consistently:

```python
# middleware/error_handler.py
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError, HTTPException

def register_error_handlers(app: FastAPI):
    @app.exception_handler(HTTPException)
    async def http_exc(request: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"success": False, "message": exc.detail}
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exc(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={"success": False, "message": "Validation error", "errors": exc.errors()}
        )

    @app.exception_handler(Exception)
    async def generic_exc(request: Request, exc: Exception):
        # Non-operational errors surface as 500 with a safe generic message
        return JSONResponse(
            status_code=500,
            content={"success": False, "message": "Something went wrong"}
        )
```

### Utilities

`src/utils/`:

| File | Purpose |
|---|---|
| `pricing.py` | `calculate_price` (peak/weekend/holiday logic) + `calculate_refund` (tiered refund) |
| `generate_slots.py` | Given a court + venue + date range, generate slot documents |
| `hmac.py` | HMAC-SHA256 signing + verification for payment/split tokens |
| `send_email.py` | Stores email to MockEmail collection (mock SMTP) |

### Seed

`python -m src.seed` wipes collections and repopulates:

- 50 users (1 admin, 4 owners, 45 players)
- 10 venues across 3 cities
- 30 courts
- 500+ slots across 30 days
- 200 bookings (varied statuses)
- 200 payments
- 100 reviews
- 50 notifications
- 10 holidays
- 50 mock emails

See `SEED_DATA.md` for credentials.

---

## Frontend

Identical to the MERN frontend. See `merstack/docs/ARCHITECTURE.md` for the frontend architecture — it's unchanged here. The only difference is `NEXT_PUBLIC_API_URL` in `.env.local` points at the FastAPI backend port instead of the Express one (both run on port 5000 — can't run them simultaneously without changing one).

---

## Database patterns

### References

Beanie uses `Link[...]` for references. `fetch_all_links()` is the equivalent of Mongoose's `populate()`:

```python
from beanie import Link

class Booking(Document):
    user: Link[User]
    venue: Link[Venue]
    court: Link[Court]
    slot: Link[Slot]
    ...

# Fetch with links resolved:
booking = await Booking.find_one(Booking.id == some_id, fetch_links=True)
```

Avoid deep nested fetches — prefer separate `find` + combine in Python.

### Indexes

Defined in each `Document`'s `Settings` class:

```python
from pymongo import IndexModel, ASCENDING

class Slot(Document):
    ...
    class Settings:
        name = "slots"
        indexes = [
            IndexModel(
                [("court", ASCENDING), ("date", ASCENDING), ("startTime", ASCENDING)],
                unique=True
            ),
        ]
```

Indexes are created when `init_beanie(...)` runs at app startup.

### Transactions

MongoDB transactions work with Motor — pattern:

```python
async with await client.start_session() as session:
    async with session.start_transaction():
        await booking.insert(session=session)
        await slot.update(..., session=session)
        # Commits on exit if no exception
```

Used for multi-step writes that must succeed or fail atomically (onboarding, split-payment completion).

---

## External services (minimal)

### MongoDB Atlas — required

Shared with the MERN stack. Same free M0 tier works.

### Upstash Redis — optional

Used for distributed slot locking and rate limiting. Falls back to DB-based alternatives if `REDIS_URL` is blank.

### No payment gateway, no email service, no file storage

All mocked in-app. See `FEATURES.md`.

---

## Conventions & gotchas

### ObjectId comparison

MongoDB returns `bson.ObjectId`. Compare as strings:

```python
# ❌ wrong
if booking.user == user.id: ...

# ✅ right
if str(booking.user.ref.id) == str(user.id): ...
```

### Dates

- `Slot.date` is a string in `YYYY-MM-DD`
- Most other date fields (`created_at`, `updated_at`, `expires_at`) are Python `datetime` objects (UTC)

Frontend always displays dates in the user's local timezone. Use `date-fns` there.

### Currency

All prices are integers in INR (Indian Rupees — no decimals, no paise). Format with `Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })` on the frontend.

### Slot time format

`Slot.startTime` and `Slot.endTime` are strings in `HH:mm` (24-hour). When comparing or computing, parse to minutes — don't do raw string comparison for math.

### Async everywhere

Every DB call, route handler, and dependency is `async`. Never use synchronous PyMongo or blocking I/O inside a handler — it blocks the event loop.

### Environment variables

All env vars except `MONGODB_URI` and `JWT_SECRET` are optional in dev. See `.env.example`.

### Dependency injection, not middleware

FastAPI doesn't have Express-style `app.use(authenticate)` middleware for auth. Instead, every protected route lists `Depends(get_current_user)`. This is intentional — each route is explicit about what it needs.

---

## Testing (minimal for now)

No test harness ships with the project. When you add tests:

- `pytest` + `pytest-asyncio` for async tests
- `httpx.AsyncClient` to call the FastAPI app in tests
- `mongomock-motor` or a dedicated test Mongo URI

Most tickets are verified by manual reproduction + acceptance criteria.

---

## Where to add new things

| What you're adding | Where |
|---|---|
| New API endpoint | `courtsync-backend/src/routes/<resource>.py` |
| New Beanie model | `courtsync-backend/src/models/<resource>.py` |
| Request/response schema | `courtsync-backend/src/schemas/<resource>.py` |
| New dependency | `courtsync-backend/src/dependencies/<name>.py` |
| Utility function | `courtsync-backend/src/utils/<util>.py` |
| Env var | Add to `.env.example` with a placeholder AND document in README |

Follow the existing patterns — they're there for a reason.

---

## Coming from MERN?

| Express/Mongoose concept | FastAPI/Beanie equivalent |
|---|---|
| `app.use(middleware)` | `app.middleware("http")` or global `Depends` |
| `router.get('/path', auth, handler)` | `@router.get('/path')` + `Depends(get_current_user)` |
| `authorize('admin')` | `Depends(require_role('admin'))` |
| `req.user` | `user: User = Depends(get_current_user)` (parameter) |
| `res.json({...})` | `return {...}` (JSON-serialized automatically) |
| `next(new AppError(...))` | `raise HTTPException(status_code=..., detail=...)` |
| `Model.create(data)` | `await Document(**data).insert()` |
| `Model.findById(id)` | `await Document.get(id)` |
| `Model.populate()` | `Link[...]` field + `fetch_all_links=True` |
| Schema `unique: true` | `Settings.indexes = [IndexModel(..., unique=True)]` |
| Mongoose pre-save hook | Explicit function call or Beanie event handler |
| `express-rate-limit` | `slowapi` (FastAPI rate limiter) |

The bugs translate — same conceptual issue, different syntax.
