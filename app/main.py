
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import text

from app.config import APP_NAME
from app.database import Base, engine, CHECKPOINT_DATABASE_URL
from app import models
from app.redis_client import REDIS_URL, check_redis_connection
from app.api.email_routes import router as email_router
from langgraph.checkpoint.postgres import PostgresSaver
from app.config import APP_NAME
from app.agents.email_graph import build_email_graph
from app.api.gmail_routes import router as gmail_router
from app.api.auth_routes import router as auth_router
from app.services.encryption_service import encrypt_token
from pathlib import Path
from fastapi.responses import HTMLResponse
@asynccontextmanager
async def lifespan(app: FastAPI):

    # Create application database tables
    Base.metadata.create_all(bind=engine)

    # Initialize PostgreSQL checkpointer
    with PostgresSaver.from_conn_string(
        CHECKPOINT_DATABASE_URL
    ) as checkpointer:

        # Create LangGraph checkpoint tables
        checkpointer.setup()

        # Compile graph with PostgreSQL persistence
        app.state.email_graph = build_email_graph(checkpointer)

        yield



app = FastAPI(
    title=APP_NAME,
    description="AI-powered Email Assistant",
    version="1.0.0",
    lifespan=lifespan
)
# Legal pages directory
LEGAL_DIR = Path(__file__).parent / "legal"


@app.get("/privacy", response_class=HTMLResponse)
def privacy_policy():
    file_path = LEGAL_DIR / "privacy.html"
    return HTMLResponse(
        content=file_path.read_text(encoding="utf-8")
    )


@app.get("/terms", response_class=HTMLResponse)
def terms_of_service():
    file_path = LEGAL_DIR / "terms.html"
    return HTMLResponse(
        content=file_path.read_text(encoding="utf-8")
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
@app.get("/", response_class=HTMLResponse)
def home():
    file_path = LEGAL_DIR / "home.html"

    return HTMLResponse(
        content=file_path.read_text(encoding="utf-8")
    )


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
