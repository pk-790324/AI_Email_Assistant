
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import text

from app.config import APP_NAME
from app.database import Base, engine
from app import models
from app.redis_client import check_redis_connection
from app.api.email_routes import router as email_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=APP_NAME,
    description="AI-powered Email Assistant",
    version="1.0.0",
    lifespan=lifespan
)


app.include_router(email_router)

@app.get("/")
def home():
    return {
        "message": "Welcome to AI Email Assistant!",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/health/database")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected"
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )


@app.get("/health/redis")
def redis_health():
    if not check_redis_connection():
        raise HTTPException(
            status_code=503,
            detail="Redis connection failed"
        )

    return {
        "status": "healthy",
        "redis": "connected"
    }
