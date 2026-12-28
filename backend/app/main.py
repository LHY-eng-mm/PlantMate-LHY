from contextlib import asynccontextmanager
from pathlib import Path
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .api import router, run_reminder_scan, run_care_lifecycle_scan, run_weather_risk_scan
from .services.dynamic_care import run_dynamic_care_adjust
from .core.config import get_settings
from .core.database import Base, engine
from . import models

settings = get_settings()
scheduler = BackgroundScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler.add_job(run_reminder_scan, "interval", minutes=5, id="care_reminder_scan", replace_existing=True)
    scheduler.add_job(run_care_lifecycle_scan, "interval", hours=6, id="care_lifecycle_scan", replace_existing=True)
    scheduler.add_job(run_dynamic_care_adjust, "interval", minutes=30, id="dynamic_care_adjust", replace_existing=True)
    scheduler.add_job(run_weather_risk_scan, "interval", minutes=30, id="weather_risk_scan", replace_existing=True)
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
Base.metadata.create_all(bind=engine)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")
app.include_router(router)