from fastapi import FastAPI

from app.routers import rules, toggles, leases, notices, strikes

app = FastAPI(title="Military Housing Legal/Compliance Engine")

app.include_router(rules.router, prefix="/rules", tags=["rules"])
app.include_router(toggles.router, prefix="/toggles", tags=["toggles"])
app.include_router(leases.router, prefix="/leases", tags=["leases"])
app.include_router(notices.router, prefix="/notices", tags=["notices"])
app.include_router(strikes.router, prefix="/strikes", tags=["strikes"])