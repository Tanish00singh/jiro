import logging
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError, HTTPException
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Import database, config, caching, and routers
from backend.database import engine, get_db
from backend.config import settings
from backend.cache import ping_redis
from backend.limiter import limiter
from backend.ml import PriorityClassifier, DuplicateDetector

# Import routers
from backend.routers.auth import router as auth_router
from backend.routers.users import router as users_router
from backend.routers.projects import router as projects_router
from backend.routers.issues import router as issues_router
from backend.routers.comments import router as comments_router
from backend.routers.analytics import router as analytics_router

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: load ML modules once
    logger.info("Initializing ML models on startup...")
    app.state.priority_classifier = PriorityClassifier()
    app.state.duplicate_detector = DuplicateDetector()
    yield
    # Shutdown: clean up if needed
    logger.info("Shutting down application...")

app = FastAPI(
    title="Jira Clone API",
    description="FastAPI backend for Jira Clone issue tracker with ML modules",
    version="1.0.0",
    lifespan=lifespan
)

# SlowAPI setup
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS middleware
# Allow request from Vite frontend (http://localhost:5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Logging middleware for incoming requests
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response: Response = await call_next(request)
    duration = time.time() - start_time
    logger.info(
        f"Method: {request.method} | Path: {request.url.path} | "
        f"Status: {response.status_code} | Duration: {duration:.4f}s"
    )
    return response

# Global Exception Handlers returning {detail, code, status} shape
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "code": "HTTP_ERROR",
            "status": exc.status_code
        }
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": exc.errors(),
            "code": "VALIDATION_ERROR",
            "status": status.HTTP_422_UNPROCESSABLE_ENTITY
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled Exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An unexpected server error occurred",
            "code": "INTERNAL_SERVER_ERROR",
            "status": status.HTTP_500_INTERNAL_SERVER_ERROR
        }
    )

# Health endpoint
@app.get("/health", status_code=status.HTTP_200_OK)
async def health():
    """
    Check connectivity of Postgres database and Redis cache.
    """
    db_status = "ok"
    redis_status = "ok"

    # Ping DB
    try:
        async with AsyncSession(engine) as session:
            await session.execute(text("SELECT 1"))
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        db_status = "error"

    # Ping Redis
    is_redis_up = await ping_redis()
    if not is_redis_up:
        redis_status = "error"

    status_code = status.HTTP_200_OK if (db_status == "ok" and redis_status == "ok") else status.HTTP_503_SERVICE_UNAVAILABLE
    
    return JSONResponse(
        status_code=status_code,
        content={"db": db_status, "redis": redis_status}
    )

# Wire routers
app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(users_router, prefix="/api/v1", tags=["users"])
app.include_router(projects_router, prefix="/api/v1", tags=["projects"])
app.include_router(issues_router, prefix="/api/v1", tags=["issues"])
app.include_router(comments_router, prefix="/api/v1", tags=["comments"])
app.include_router(analytics_router, prefix="/api/v1", tags=["analytics"])
