# Main FastAPI app for the MLOps Multi-Agent Pipeline.

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.datasets import router as datasets_router
from app.api.runs import router as pipeline_runs_router
from app.api.serving import router as serving_router
from app.db.session import init_db
from app.pipeline.checkpoints import close_checkpointer, get_checkpointer


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    get_checkpointer()
    yield
    close_checkpointer()


app = FastAPI(
    title="MLOps Multi-Agent Pipeline API",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (auth_router, datasets_router, pipeline_runs_router, serving_router):
    app.include_router(router)


@app.get("/health", include_in_schema=False)
def health_check() -> dict[str, str]:
    return {"status": "ok"}
