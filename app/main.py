# main.py - IEEE Backend FastAPI Application
import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError
import uvicorn
from dotenv import load_dotenv

load_dotenv()

from app.database.connection import engine, Base, get_db
from app.database.migrations import run_migrations
from app.routes.auth_routes import router as auth_router
from app.routes.membership_routes import router as membership_router
from app.routes.dashboard_routes import router as dashboard_router
from app.routes.admin_routes import router as admin_router

# Import all models to ensure relationships are properly set up
from app.models import (
    User,
    Event,
    EventRegistration,
    ExecutiveProfile,
    RefreshToken,
    PasswordReset,
    LoginAttempt,
    OTPCode,
    MembershipCode
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    logger.info("Starting IEEE RGIPT Backend application...")
    
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created/verified")
        
        # Run migrations to add new columns
        try:
            run_migrations()
        except Exception as migration_error:
            logger.warning(f"Migration warning (may be expected): {migration_error}")
        
        logger.info("Application startup completed successfully")
    except Exception as e:
        logger.error(f"Failed to initialize application: {e}")
        raise
    
    yield
    
    logger.info("Shutting down IEEE RGIPT Backend application...")

app = FastAPI(
    title="IEEE RGIPT Backend",
    description="IEEE RGIPT Student Branch Backend API",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        os.getenv("FRONTEND_URL", "http://localhost:3000"),
        "*",  # Temporary for testing
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.error(f"HTTP {exc.status_code}: {exc.detail} - {request.url}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "status_code": exc.status_code}
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for error in exc.errors():
        clean_error = {
            "type": error.get("type", ""),
            "loc": [str(item) for item in error.get("loc", [])],
            "msg": str(error.get("msg", "")),
            "input": str(error.get("input", "")) if error.get("input") is not None else None
        }
        errors.append(clean_error)
    
    error_messages = []
    for error in errors:
        field_path = " -> ".join(error["loc"])
        error_type = error.get("type", "")
        error_msg = error.get("msg", "")
        
        if "email" in field_path:
            if error_type == "missing":
                error_messages.append("Email is required")
            else:
                error_messages.append("Please enter a valid email address")
        elif "password" in field_path:
            if error_type == "missing":
                error_messages.append("Password is required")
            else:
                error_messages.append("Password must contain at least one uppercase letter, one number, one special character, and be at least 6 characters long")
        else:
            error_messages.append(f"{field_path}: {error_msg}")
    
    error_response = {
        "success": False,
        "message": "Validation failed",
        "errors": error_messages,
        "detail": "Please check your input data and try again"
    }
    
    logger.error(f"Validation error: {error_messages} - {request.url}")
    
    return JSONResponse(
        status_code=422,
        content=error_response
    )

@app.exception_handler(SQLAlchemyError)
async def database_exception_handler(request: Request, exc: SQLAlchemyError):
    logger.error(f"Database error: {exc} - {request.url}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Database error occurred"}
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc} - {request.url}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "status_code": 500}
    )

# Include routers
app.include_router(auth_router, prefix="/auth", tags=["Authentication"])
app.include_router(membership_router, tags=["Admin"])
app.include_router(dashboard_router, tags=["Dashboard"])
app.include_router(admin_router, tags=["Admin"])

# Health check endpoints
@app.get("/health")
async def health_check():
    """Basic health check"""
    return {
        "status": "healthy", 
        "service": "IEEE RGIPT Backend",
        "version": "1.0.0"
    }

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Welcome to IEEE RGIPT Backend API",
        "version": "1.0.0",
        "docs": "/docs"
    }

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=True
    )

