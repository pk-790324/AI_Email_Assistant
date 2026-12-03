
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import text

from app.config import APP_NAME
from app.database import Base, engine
from app import models
from app.redis_client import REDIS_URL, check_redis_connection
from app.api.email_routes import router as email_router
from langgraph.checkpoint.redis import RedisSaver
from app.config import APP_NAME
from app.agents.email_graph import build_email_graph
from app.api.gmail_routes import router as gmail_router
from app.api.auth_routes import router as auth_router
from app.services.encryption_service import encrypt_token
@asynccontextmanager
async def lifespan(app: FastAPI):

    Base.metadata.create_all(bind=engine)

    with RedisSaver.from_conn_string(REDIS_URL) as checkpointer:

        # Initialize Redis checkpoint indexes
        checkpointer.setup()

        # Compile graph with Redis persistence
        app.state.email_graph = build_email_graph(checkpointer)

        yield



app = FastAPI(
    title=APP_NAME,
    description="AI-powered Email Assistant",
    version="1.0.0",
    lifespan=lifespan
)


app.include_router(email_router)
app.include_router(
    gmail_router,
    prefix="/api"
)
app.include_router(
    auth_router,
    prefix="/api"
)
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
