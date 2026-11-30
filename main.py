from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from backend.routes import router
from database.seed import seed_database
from database.migrations import migrate_database

app = FastAPI(title="TRAVEL MAP RUSSIA")
app.add_middleware(SessionMiddleware, secret_key="travel-map-development-key")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(router)

@app.get("/tour/{attraction_id}")
async def tour_page(attraction_id: int):
    return FileResponse("frontend/tour.html")

@app.get("/account")
async def account_page():
    return FileResponse("frontend/account.html")

@app.get("/profile")
async def profile_page():
    return FileResponse("frontend/profile.html")

@app.get("/region/{region_id}")
async def region_page(region_id: int):
    return FileResponse("frontend/region.html")

@app.get("/planner/{region_id}")
async def planner_page(region_id: int):
    return FileResponse("frontend/planner.html")

@app.get("/trips")
async def trips_page():
    return FileResponse("frontend/trips.html")

app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")

@app.on_event("startup")
async def startup():
    await migrate_database()
    await seed_database()

