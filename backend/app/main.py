from contextlib import asynccontextmanager

from fastapi import FastAPI


from app.core.config import settings
from app.db.session import close_database
from app.api.v1.ndr import router as ndr_router
from app.api.v1.shipments import router as shipments_router
from app.api.v1.agent import router as agent_router
from app.api.v1.recovery import router as recovery_router
from app.api.v1.ops import router as ops_router
from app.api.eval import router as eval_router

from fastapi.middleware.cors import CORSMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await close_database()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(ndr_router, prefix="/api/v1")
app.include_router(shipments_router, prefix="/api/v1")
app.include_router(recovery_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1")
app.include_router(ops_router, prefix="/api/v1")
app.include_router(eval_router)

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
    }