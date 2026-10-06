from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .config import settings
from .routers.upload import router as upload_router
from .routers.debug import router as debug_router
from .routers.structure import router as structure_router
from .routers.match import router as match_router
from .routers.generate import router as generate_router
from .routers.compile import router as compile_router
from .routers.jobs import router as jobs_router

app = FastAPI(
    title="Sketch2TikZ API",
    description="Pipeline converting photos of hand-drawn flowcharts/diagrams into compilable TikZ code using verified templates.",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static storage for direct file access
app.mount("/storage", StaticFiles(directory=settings.storage_dir), name="storage")

# Include routers
app.include_router(upload_router)
app.include_router(debug_router)
app.include_router(structure_router)
app.include_router(match_router)
app.include_router(generate_router)
app.include_router(compile_router)
app.include_router(jobs_router)

@app.get("/health")
def health_check():
    return {"status": "ok"}

