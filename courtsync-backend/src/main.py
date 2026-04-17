"""FastAPI application entrypoint.

Matches the Express `index.js`: same mount points, same health check, same
port default. Uses a lifespan context manager to init Beanie + (optional)
Redis.
"""

from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config import init_db, init_redis, settings
from src.config.db import close_db
from src.config.redis import close_redis
from src.middleware import register_error_handlers
from src.routes import (
    admin,
    analytics,
    auth,
    booking,
    court,
    export,
    mock,
    notification,
    onboarding,
    payment,
    review,
    search,
    slot,
    user,
    venue,
    wallet,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await init_redis()
    yield
    await close_redis()
    await close_db()


app = FastAPI(
    title="CourtSync API",
    description="Python/FastAPI port of the CourtSync court-booking API.",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — frontend at http://localhost:3000 by default.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url, "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global error → envelope handlers.
register_error_handlers(app)


# Mount every APIRouter at its /api/* prefix.
app.include_router(auth.router)
app.include_router(user.router)
app.include_router(venue.router)
app.include_router(court.router)
app.include_router(slot.router)
app.include_router(booking.router)
app.include_router(payment.router)
app.include_router(review.router)
app.include_router(notification.router)
app.include_router(wallet.router)
app.include_router(admin.router)
app.include_router(search.router)
app.include_router(analytics.router)
app.include_router(mock.router)
app.include_router(onboarding.router)
app.include_router(export.router)


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.main:app", host="0.0.0.0", port=settings.port, reload=True)
