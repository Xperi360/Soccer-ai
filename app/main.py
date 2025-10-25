from fastapi import FastAPI
from .core.db import init_db
from .routers.auth import router as auth_router
from .routers.users import router as users_router
from .routers.listings import router as listings_router
from .routers.reservations import router as reservations_router

app = FastAPI(title="Rental App API", version="0.1.0")

@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.on_event("startup")
def on_startup() -> None:
    init_db()


app.include_router(auth_router)
app.include_router(users_router)
app.include_router(listings_router)
app.include_router(reservations_router)
